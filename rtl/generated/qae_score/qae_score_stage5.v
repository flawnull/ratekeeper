`timescale 1 ns / 1 ps

module qae_score_stage5 (
    input [120:0] model_inp,
    output [73:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [12:0] v0; assign v0[12:0] = model_inp[12:0]; // 25.0
    wire [23:0] v1; multiplier #(13, 13, 1, 1, 24) op_1 (v0[12:0], v0[12:0], v1[23:0]); // 26.0
    wire [22:0] v2; assign v2[22:0] = model_inp[35:13]; // 25.0
    wire [34:0] v3; assign v3[34:0] = model_inp[70:36]; // 25.0
    wire [34:0] v4; shift_adder #(23, 35, 0, 0, 35, -2, 0) op_4 (v2[22:0], v3[34:0], v4[34:0]); // 26.0
    wire [34:0] v5; shift_adder #(24, 35, 0, 0, 35, -8, 0) op_5 (v1[23:0], v4[34:0], v5[34:0]); // 27.0
    wire [14:0] v6; assign v6[14:0] = model_inp[85:71]; // 25.0
    wire [27:0] v7; multiplier #(15, 15, 1, 1, 28) op_7 (v6[14:0], v6[14:0], v7[27:0]); // 27.0
    wire [14:0] v8; assign v8[14:0] = model_inp[100:86]; // 25.0
    wire [27:0] v9; multiplier #(15, 15, 1, 1, 28) op_9 (v8[14:0], v8[14:0], v9[27:0]); // 27.0
    wire [28:0] v10; shift_adder #(28, 28, 0, 0, 29, 0, 0) op_10 (v7[27:0], v9[27:0], v10[28:0]); // 28.0
    wire [35:0] v11; shift_adder #(35, 29, 0, 0, 36, 4, 0) op_11 (v5[34:0], v10[28:0], v11[35:0]); // 29.0
    wire [19:0] v12; assign v12[19:0] = model_inp[120:101]; // 25.0
    wire [37:0] v13; multiplier #(20, 20, 1, 1, 38) op_13 (v12[19:0], v12[19:0], v13[37:0]); // 30.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[35:0] = v11[35:0];
    assign model_out[73:36] = v13[37:0];

endmodule
