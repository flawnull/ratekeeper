`timescale 1 ns / 1 ps

module qae_score_stage5 (
    input [290:0] model_inp,
    output [120:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [13:0] v0; assign v0[13:0] = model_inp[13:0]; // 25.0
    wire [24:0] v1; multiplier #(14, 14, 1, 1, 25) op_1 (v0[13:0], v0[13:0], v1[24:0]); // 26.0
    wire [23:0] v2; assign v2[23:0] = model_inp[37:14]; // 25.0
    wire [22:0] v3; assign v3[22:0] = model_inp[60:38]; // 25.0
    wire [24:0] v4; shift_adder #(24, 23, 0, 0, 25, 2, 0) op_4 (v2[23:0], v3[22:0], v4[24:0]); // 26.0
    wire [22:0] v5; assign v5[22:0] = model_inp[83:61]; // 25.0
    wire [22:0] v6; assign v6[22:0] = model_inp[106:84]; // 25.0
    wire [23:0] v7; shift_adder #(23, 23, 0, 0, 24, 0, 0) op_7 (v5[22:0], v6[22:0], v7[23:0]); // 26.0
    wire [13:0] v8; assign v8[13:0] = model_inp[120:107]; // 25.0
    wire [24:0] v9; multiplier #(14, 14, 1, 1, 25) op_9 (v8[13:0], v8[13:0], v9[24:0]); // 26.0
    wire [13:0] v10; assign v10[13:0] = model_inp[134:121]; // 25.0
    wire [24:0] v11; multiplier #(14, 14, 1, 1, 25) op_11 (v10[13:0], v10[13:0], v11[24:0]); // 27.0
    wire [13:0] v12; assign v12[13:0] = model_inp[148:135]; // 25.0
    wire [24:0] v13; multiplier #(14, 14, 1, 1, 25) op_13 (v12[13:0], v12[13:0], v13[24:0]); // 27.0
    wire [23:0] v14; assign v14[23:0] = model_inp[172:149]; // 25.0
    wire [25:0] v15; shift_adder #(24, 25, 0, 0, 26, -2, 0) op_15 (v14[23:0], v4[24:0], v15[25:0]); // 27.0
    wire [24:0] v16; shift_adder #(24, 25, 0, 0, 25, 0, 0) op_16 (v7[23:0], v9[24:0], v16[24:0]); // 27.0
    wire [13:0] v17; assign v17[13:0] = model_inp[186:173]; // 25.0
    wire [24:0] v18; multiplier #(14, 14, 1, 1, 25) op_18 (v17[13:0], v17[13:0], v18[24:0]); // 27.0
    wire [16:0] v19; assign v19[16:0] = model_inp[203:187]; // 25.0
    wire [30:0] v20; multiplier #(17, 17, 1, 1, 31) op_20 (v19[16:0], v19[16:0], v20[30:0]); // 28.0
    wire [17:0] v21; assign v21[17:0] = model_inp[221:204]; // 25.0
    wire [32:0] v22; multiplier #(18, 18, 1, 1, 33) op_22 (v21[17:0], v21[17:0], v22[32:0]); // 28.0
    wire [25:0] v23; shift_adder #(25, 25, 0, 0, 26, 0, 0) op_23 (v11[24:0], v13[24:0], v23[25:0]); // 28.0
    wire [27:0] v24; shift_adder #(25, 26, 0, 0, 28, -2, 0) op_24 (v1[24:0], v15[25:0], v24[27:0]); // 28.0
    wire [15:0] v25; assign v25[15:0] = model_inp[237:222]; // 25.0
    wire [28:0] v26; multiplier #(16, 16, 1, 1, 29) op_26 (v25[15:0], v25[15:0], v26[28:0]); // 28.0
    wire [16:0] v27; assign v27[16:0] = model_inp[254:238]; // 25.0
    wire [30:0] v28; multiplier #(17, 17, 1, 1, 31) op_28 (v27[16:0], v27[16:0], v28[30:0]); // 28.0
    wire [30:0] v29; shift_adder #(25, 25, 0, 0, 31, 6, 0) op_29 (v16[24:0], v18[24:0], v29[30:0]); // 28.0
    wire [33:0] v30; shift_adder #(31, 33, 0, 0, 34, -2, 0) op_30 (v20[30:0], v22[32:0], v30[33:0]); // 29.0
    wire [32:0] v31; shift_adder #(28, 29, 0, 0, 33, 4, 0) op_31 (v24[27:0], v26[28:0], v31[32:0]); // 29.0
    wire [31:0] v32; shift_adder #(31, 31, 0, 0, 32, 0, 0) op_32 (v28[30:0], v29[30:0], v32[31:0]); // 29.0
    wire [15:0] v33; assign v33[15:0] = model_inp[270:255]; // 25.0
    wire [29:0] v34; multiplier #(16, 16, 1, 1, 30) op_34 (v33[15:0], v33[15:0], v34[29:0]); // 29.0
    wire [33:0] v35; shift_adder #(26, 33, 0, 0, 34, -8, 0) op_35 (v23[25:0], v31[32:0], v35[33:0]); // 30.0
    wire [32:0] v36; shift_adder #(32, 30, 0, 0, 33, 2, 0) op_36 (v32[31:0], v34[29:0], v36[32:0]); // 30.0
    wire [19:0] v37; assign v37[19:0] = model_inp[290:271]; // 25.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[33:0] = v30[33:0];
    assign model_out[67:34] = v35[33:0];
    assign model_out[87:68] = v37[19:0];
    assign model_out[120:88] = v36[32:0];

endmodule
