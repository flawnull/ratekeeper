`timescale 1 ns / 1 ps

module qae_score_stage4 (
    input [132:0] model_inp,
    output [120:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [12:0] v0; assign v0[12:0] = model_inp[12:0]; // 20.0
    wire [22:0] v1; multiplier #(13, 13, 1, 1, 23) op_1 (v0[12:0], v0[12:0], v1[22:0]); // 23.0
    wire [11:0] v2; assign v2[11:0] = model_inp[24:13]; // 20.0
    wire [21:0] v3; multiplier #(12, 12, 1, 1, 22) op_3 (v2[11:0], v2[11:0], v3[21:0]); // 24.0
    wire [31:0] v4; assign v4[31:0] = model_inp[56:25]; // 20.0
    wire [33:0] v5; shift_adder #(32, 23, 0, 0, 34, -2, 0) op_5 (v4[31:0], v1[22:0], v5[33:0]); // 24.0
    wire [12:0] v6; assign v6[12:0] = model_inp[69:57]; // 20.0
    wire [22:0] v7; multiplier #(13, 13, 1, 1, 23) op_7 (v6[12:0], v6[12:0], v7[22:0]); // 25.0
    wire [34:0] v8; shift_adder #(22, 34, 0, 0, 35, -10, 0) op_8 (v3[21:0], v5[33:0], v8[34:0]); // 25.0
    wire [12:0] v9; assign v9[12:0] = model_inp[82:70]; // 20.0
    wire [14:0] v10; assign v10[14:0] = model_inp[97:83]; // 20.0
    wire [14:0] v11; assign v11[14:0] = model_inp[112:98]; // 20.0
    wire [19:0] v12; assign v12[19:0] = model_inp[132:113]; // 20.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[12:0] = v9[12:0];
    assign model_out[35:13] = v7[22:0];
    assign model_out[70:36] = v8[34:0];
    assign model_out[85:71] = v10[14:0];
    assign model_out[100:86] = v11[14:0];
    assign model_out[120:101] = v12[19:0];

endmodule
