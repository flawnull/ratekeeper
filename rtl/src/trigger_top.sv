// Level-1 anomaly trigger: anomaly score, threshold, and per-lumisection
// counters, behind a register bus.
//
// Event path. One event per clock at most. The generated scorer
// (rtl/generated/qae_score) returns each event's score QAE_LATENCY cycles
// later; the event's valid bit and the lumisection strobe travel through
// delay lines of the same length, so every decision and every counter sees
// events in the order they arrived.
//
// Lumisections. ls_strobe marks the start of a lumisection, in a cycle
// without an event. When the strobe leaves the delay line, the live
// counters are latched into the LS_* registers and cleared, and the
// threshold written to THRESHOLD_NEXT becomes active. ls_number, the CMS
// lumisection number the timing system sends with the strobe, travels with
// it and is reported in LIVE_LS_NUMBER and, once closed, LS_NUMBER; the
// supervisor keys its records by it, so they survive a reset of this board.
// A threshold change
// therefore takes effect exactly at a lumisection boundary, which is the
// interval of validity the supervisor records in the conditions database,
// and LS_THRESHOLD reports the threshold that was in force for the
// lumisection just closed.
//
// Register bus. One access per cycle; read data and the error flag are
// valid the cycle after the access. Writing a read-only register or
// accessing an unmapped address sets bus_err and changes nothing.
//
// Reset puts the trigger in its safe state: disabled, threshold at its
// maximum, so it accepts nothing until it is configured.
`timescale 1ns / 1ps

module trigger_top (
    input logic clk,
    input logic rst,  // synchronous, active high

    input logic                               evt_valid,
    input logic [QAE_LANES*QAE_LANE_BITS-1:0] evt_features,
    input logic                               ls_strobe,
    input logic [31:0]                        ls_number,

    output logic                      l1a_valid,
    output logic                      l1a,
    output logic [QAE_SCORE_BITS-1:0] l1a_score,

    input  logic        bus_en,
    input  logic        bus_we,
    input  logic [ 7:0] bus_addr,
    input  logic [31:0] bus_wdata,
    output logic [31:0] bus_rdata,
    output logic        bus_err
);
  `include "qae_score_params.svh"

  // Register map (word addresses). Mirrored in l1emu/src/emu/registers.hpp
  // and supervisor/internal/ipbus/registers.go.
  localparam logic [7:0] ADDR_MAGIC = 8'h00;  // RO "RKTR"
  localparam logic [7:0] ADDR_VERSION = 8'h01;  // RO
  localparam logic [7:0] ADDR_CTRL = 8'h02;  // RW bit 0: enable
  localparam logic [7:0] ADDR_THRESHOLD_NEXT = 8'h03;  // RW, takes effect at the next lumisection
  localparam logic [7:0] ADDR_THRESHOLD_ACTIVE = 8'h04;  // RO
  localparam logic [7:0] ADDR_LS_SEQ = 8'h05;  // RO, lumisection boundaries since reset
  localparam logic [7:0] ADDR_LS_EVENTS = 8'h06;  // RO, events in the last closed lumisection
  localparam logic [7:0] ADDR_LS_ACCEPTS = 8'h07;  // RO, accepts in the last closed lumisection
  localparam logic [7:0] ADDR_LS_THRESHOLD = 8'h08;  // RO, threshold in force during it
  localparam logic [7:0] ADDR_LIVE_EVENTS = 8'h09;  // RO
  localparam logic [7:0] ADDR_LIVE_ACCEPTS = 8'h0A;  // RO
  localparam logic [7:0] ADDR_LATENCY = 8'h0B;  // RO, scorer latency in clock cycles
  localparam logic [7:0] ADDR_LS_NUMBER = 8'h0C;  // RO, number of the last closed lumisection
  localparam logic [7:0] ADDR_LIVE_LS_NUMBER = 8'h0D;  // RO, number of the lumisection in progress

  localparam logic [31:0] MAGIC = 32'h524B_5452;  // "RKTR"
  localparam logic [31:0] VERSION = 32'h0001_0000;
  localparam logic [QAE_SCORE_BITS-1:0] THRESHOLD_SAFE = '1;
  localparam logic [31:0] COUNT_MAX = '1;

  // ---------------------------------------------------------------- scorer

  logic [QAE_SCORE_BITS-1:0] score;
  qae_score_wrapper u_score (
      .clk(clk),
      .model_inp(evt_features),
      .model_out(score)
  );

  // The enable bit travels with each event, so a CTRL write applies to the
  // events that arrive after it, not to those already in the scorer.
  logic enable;
  logic [QAE_LATENCY-1:0] valid_line, strobe_line, enable_line;
  always_ff @(posedge clk) begin
    if (rst) begin
      valid_line  <= '0;
      strobe_line <= '0;
      enable_line <= '0;
    end else begin
      valid_line  <= {valid_line[QAE_LATENCY-2:0], evt_valid};
      strobe_line <= {strobe_line[QAE_LATENCY-2:0], ls_strobe};
      enable_line <= {enable_line[QAE_LATENCY-2:0], enable};
    end
  end
  wire valid_out = valid_line[QAE_LATENCY-1];
  wire strobe_out = strobe_line[QAE_LATENCY-1];
  wire enabled_out = enable_line[QAE_LATENCY-1];

  // The lumisection number rides along with its strobe.
  logic [31:0] number_line[QAE_LATENCY];
  always_ff @(posedge clk) begin
    number_line[0] <= ls_number;
    for (int i = 1; i < QAE_LATENCY; i++) number_line[i] <= number_line[i-1];
  end

  // ---------------------------------------------------------------- decision and counters

  logic [QAE_SCORE_BITS-1:0] threshold_next, threshold_active, ls_threshold;
  logic [31:0] live_events, live_accepts, ls_events, ls_accepts, ls_seq;
  logic [31:0] ls_number_closed, ls_number_live;

  wire accept = valid_out && enabled_out && (score >= threshold_active);

  function automatic logic [31:0] saturating_inc(input logic [31:0] count, input logic inc);
    saturating_inc = (inc && count != COUNT_MAX) ? count + 32'd1 : count;
  endfunction

  always_ff @(posedge clk) begin
    if (rst) begin
      threshold_active <= THRESHOLD_SAFE;
      ls_threshold <= THRESHOLD_SAFE;
      live_events <= '0;
      live_accepts <= '0;
      ls_events <= '0;
      ls_accepts <= '0;
      ls_seq <= '0;
      ls_number_closed <= '0;
      ls_number_live <= '0;
    end else if (strobe_out) begin
      ls_number_closed <= ls_number_live;
      ls_number_live <= number_line[QAE_LATENCY-1];
      ls_events <= live_events;
      ls_accepts <= live_accepts;
      ls_threshold <= threshold_active;
      ls_seq <= ls_seq + 32'd1;
      threshold_active <= threshold_next;
      // A strobe never shares a cycle with an event (see the module comment).
      live_events <= '0;
      live_accepts <= '0;
    end else begin
      live_events <= saturating_inc(live_events, valid_out);
      live_accepts <= saturating_inc(live_accepts, accept);
    end
  end

  always_ff @(posedge clk) begin
    if (rst) begin
      l1a_valid <= 1'b0;
      l1a <= 1'b0;
      l1a_score <= '0;
    end else begin
      l1a_valid <= valid_out;
      l1a <= accept;
      l1a_score <= score;
    end
  end

  // ---------------------------------------------------------------- register bus

  // A threshold write keeps only the score's width; the upper bits are ignored.
  /* verilator lint_off UNUSEDSIGNAL */
  wire unused_wdata_bits = &{1'b0, bus_wdata[31:QAE_SCORE_BITS]};
  /* verilator lint_on UNUSEDSIGNAL */

  wire is_write = bus_en && bus_we;
  wire is_read = bus_en && !bus_we;

  always_ff @(posedge clk) begin
    if (rst) begin
      enable <= 1'b0;
      threshold_next <= THRESHOLD_SAFE;
    end else if (is_write) begin
      if (bus_addr == ADDR_CTRL) enable <= bus_wdata[0];
      if (bus_addr == ADDR_THRESHOLD_NEXT) threshold_next <= bus_wdata[QAE_SCORE_BITS-1:0];
    end
  end

  logic [31:0] read_value;
  logic read_ok, write_ok;
  always_comb begin
    read_ok = 1'b1;
    unique case (bus_addr)
      ADDR_MAGIC: read_value = MAGIC;
      ADDR_VERSION: read_value = VERSION;
      ADDR_CTRL: read_value = {31'd0, enable};
      ADDR_THRESHOLD_NEXT: read_value = {{(32 - QAE_SCORE_BITS) {1'b0}}, threshold_next};
      ADDR_THRESHOLD_ACTIVE: read_value = {{(32 - QAE_SCORE_BITS) {1'b0}}, threshold_active};
      ADDR_LS_SEQ: read_value = ls_seq;
      ADDR_LS_EVENTS: read_value = ls_events;
      ADDR_LS_ACCEPTS: read_value = ls_accepts;
      ADDR_LS_THRESHOLD: read_value = {{(32 - QAE_SCORE_BITS) {1'b0}}, ls_threshold};
      ADDR_LIVE_EVENTS: read_value = live_events;
      ADDR_LIVE_ACCEPTS: read_value = live_accepts;
      ADDR_LATENCY: read_value = QAE_LATENCY[31:0];
      ADDR_LS_NUMBER: read_value = ls_number_closed;
      ADDR_LIVE_LS_NUMBER: read_value = ls_number_live;
      default: begin
        read_value = '0;
        read_ok = 1'b0;
      end
    endcase
    write_ok = (bus_addr == ADDR_CTRL) || (bus_addr == ADDR_THRESHOLD_NEXT);
  end

  always_ff @(posedge clk) begin
    if (rst) begin
      bus_rdata <= '0;
      bus_err <= 1'b0;
    end else begin
      bus_rdata <= is_read ? read_value : '0;
      bus_err <= (is_read && !read_ok) || (is_write && !write_ok);
    end
  end

endmodule
