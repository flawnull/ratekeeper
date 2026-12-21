`timescale 1 ns / 1 ps

module qae_score_stage4 (
    input [366:0] model_inp,
    output [290:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [16:0] v0; assign v0[16:0] = model_inp[16:0]; // 20.0
    wire [18:0] v1; assign v1[18:0] = model_inp[35:17]; // 20.0
    wire [19:0] v2; shift_adder #(17, 19, 0, 0, 20, -2, 0) op_2 (v0[16:0], v1[18:0], v2[19:0]); // 21.0
    wire [18:0] v3; assign v3[18:0] = model_inp[54:36]; // 20.0
    wire [18:0] v4; assign v4[18:0] = model_inp[73:55]; // 20.0
    wire [19:0] v5; shift_adder #(19, 19, 0, 0, 20, 0, 0) op_5 (v3[18:0], v4[18:0], v5[19:0]); // 21.0
    wire [10:0] v6; assign v6[10:0] = model_inp[84:74]; // 20.0
    wire [18:0] v7; multiplier #(11, 11, 1, 1, 19) op_7 (v6[10:0], v6[10:0], v7[18:0]); // 22.0
    wire [21:0] v8; shift_adder #(20, 20, 0, 0, 22, 2, 0) op_8 (v2[19:0], v5[19:0], v8[21:0]); // 22.0
    wire [10:0] v9; assign v9[10:0] = model_inp[95:85]; // 20.0
    wire [19:0] v10; multiplier #(11, 11, 1, 1, 20) op_10 (v9[10:0], v9[10:0], v10[19:0]); // 22.0
    wire [10:0] v11; assign v11[10:0] = model_inp[106:96]; // 20.0
    wire [18:0] v12; multiplier #(11, 11, 1, 1, 19) op_12 (v11[10:0], v11[10:0], v12[18:0]); // 22.0
    wire [11:0] v13; assign v13[11:0] = model_inp[118:107]; // 20.0
    wire [20:0] v14; multiplier #(12, 12, 1, 1, 21) op_14 (v13[11:0], v13[11:0], v14[20:0]); // 22.0
    wire [22:0] v15; shift_adder #(19, 22, 0, 0, 23, -2, 0) op_15 (v7[18:0], v8[21:0], v15[22:0]); // 23.0
    wire [20:0] v16; shift_adder #(19, 21, 0, 0, 21, 0, 0) op_16 (v12[18:0], v14[20:0], v16[20:0]); // 23.0
    wire [22:0] v17; shift_adder #(20, 21, 0, 0, 23, -2, 0) op_17 (v10[19:0], v16[20:0], v17[22:0]); // 24.0
    wire [11:0] v18; assign v18[11:0] = model_inp[130:119]; // 20.0
    wire [21:0] v19; multiplier #(12, 12, 1, 1, 22) op_19 (v18[11:0], v18[11:0], v19[21:0]); // 24.0
    wire [11:0] v20; assign v20[11:0] = model_inp[142:131]; // 20.0
    wire [21:0] v21; multiplier #(12, 12, 1, 1, 22) op_21 (v20[11:0], v20[11:0], v21[21:0]); // 24.0
    wire [11:0] v22; assign v22[11:0] = model_inp[154:143]; // 20.0
    wire [20:0] v23; multiplier #(12, 12, 1, 1, 21) op_23 (v22[11:0], v22[11:0], v23[20:0]); // 24.0
    wire [11:0] v24; assign v24[11:0] = model_inp[166:155]; // 20.0
    wire [21:0] v25; multiplier #(12, 12, 1, 1, 22) op_25 (v24[11:0], v24[11:0], v25[21:0]); // 24.0
    wire [12:0] v26; assign v26[12:0] = model_inp[179:167]; // 20.0
    wire [23:0] v27; multiplier #(13, 13, 1, 1, 24) op_27 (v26[12:0], v26[12:0], v27[23:0]); // 25.0
    wire [23:0] v28; shift_adder #(23, 23, 0, 0, 24, 0, 0) op_28 (v15[22:0], v17[22:0], v28[23:0]); // 25.0
    wire [22:0] v29; shift_adder #(22, 22, 0, 0, 23, 0, 0) op_29 (v19[21:0], v21[21:0], v29[22:0]); // 25.0
    wire [22:0] v30; shift_adder #(21, 22, 0, 0, 23, 0, 0) op_30 (v23[20:0], v25[21:0], v30[22:0]); // 25.0
    wire [12:0] v31; assign v31[12:0] = model_inp[192:180]; // 20.0
    wire [22:0] v32; multiplier #(13, 13, 1, 1, 23) op_32 (v31[12:0], v31[12:0], v32[22:0]); // 25.0
    wire [13:0] v33; assign v33[13:0] = model_inp[206:193]; // 20.0
    wire [13:0] v34; assign v34[13:0] = model_inp[220:207]; // 20.0
    wire [13:0] v35; assign v35[13:0] = model_inp[234:221]; // 20.0
    wire [13:0] v36; assign v36[13:0] = model_inp[248:235]; // 20.0
    wire [13:0] v37; assign v37[13:0] = model_inp[262:249]; // 20.0
    wire [16:0] v38; assign v38[16:0] = model_inp[279:263]; // 20.0
    wire [17:0] v39; assign v39[17:0] = model_inp[297:280]; // 20.0
    wire [15:0] v40; assign v40[15:0] = model_inp[313:298]; // 20.0
    wire [16:0] v41; assign v41[16:0] = model_inp[330:314]; // 20.0
    wire [15:0] v42; assign v42[15:0] = model_inp[346:331]; // 20.0
    wire [19:0] v43; assign v43[19:0] = model_inp[366:347]; // 20.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[13:0] = v33[13:0];
    assign model_out[37:14] = v28[23:0];
    assign model_out[60:38] = v29[22:0];
    assign model_out[83:61] = v30[22:0];
    assign model_out[106:84] = v32[22:0];
    assign model_out[120:107] = v34[13:0];
    assign model_out[134:121] = v35[13:0];
    assign model_out[148:135] = v36[13:0];
    assign model_out[172:149] = v27[23:0];
    assign model_out[186:173] = v37[13:0];
    assign model_out[203:187] = v38[16:0];
    assign model_out[221:204] = v39[17:0];
    assign model_out[237:222] = v40[15:0];
    assign model_out[254:238] = v41[16:0];
    assign model_out[270:255] = v42[15:0];
    assign model_out[290:271] = v43[19:0];

endmodule
