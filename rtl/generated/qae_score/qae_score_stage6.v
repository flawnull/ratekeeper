`timescale 1 ns / 1 ps

module qae_score_stage6 (
    input [73:0] model_inp,
    output [23:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [35:0] v0; assign v0[35:0] = model_inp[35:0]; // 30.0
    wire [37:0] v1; assign v1[37:0] = model_inp[73:36]; // 30.0
    wire [47:0] v2; shift_adder #(36, 38, 0, 0, 48, -12, 0) op_2 (v0[35:0], v1[37:0], v2[47:0]); // 31.0
    wire [23:0] v3; assign v3[23:0] = v2[47:24]; // 31.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[23:0] = v3[23:0];

endmodule
