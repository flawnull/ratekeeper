`timescale 1 ns / 1 ps

module qae_score_stage6 (
    input [120:0] model_inp,
    output [23:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [33:0] v0; assign v0[33:0] = model_inp[33:0]; // 30.0
    wire [33:0] v1; assign v1[33:0] = model_inp[67:34]; // 30.0
    wire [34:0] v2; shift_adder #(34, 34, 0, 0, 35, 0, 0) op_2 (v0[33:0], v1[33:0], v2[34:0]); // 31.0
    wire [19:0] v3; assign v3[19:0] = model_inp[87:68]; // 30.0
    wire [37:0] v4; multiplier #(20, 20, 1, 1, 38) op_4 (v3[19:0], v3[19:0], v4[37:0]); // 31.0
    wire [32:0] v5; assign v5[32:0] = model_inp[120:88]; // 30.0
    wire [46:0] v6; shift_adder #(33, 38, 0, 0, 47, -14, 0) op_6 (v5[32:0], v4[37:0], v6[46:0]); // 32.0
    wire [47:0] v7; shift_adder #(35, 47, 0, 0, 48, -12, 0) op_7 (v2[34:0], v6[46:0], v7[47:0]); // 33.0
    wire [23:0] v8; assign v8[23:0] = v7[47:24]; // 33.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[23:0] = v8[23:0];

endmodule
