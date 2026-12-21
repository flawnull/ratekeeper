`timescale 1 ns / 1 ps

module qae_score_stage3 (
    input [335:0] model_inp,
    output [366:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [9:0] v0; assign v0[9:0] = model_inp[9:0]; // 15.0
    wire [16:0] v1; multiplier #(10, 10, 1, 1, 17) op_1 (v0[9:0], v0[9:0], v1[16:0]); // 19.0
    wire [10:0] v2; assign v2[10:0] = model_inp[20:10]; // 15.0
    wire [18:0] v3; multiplier #(11, 11, 1, 1, 19) op_3 (v2[10:0], v2[10:0], v3[18:0]); // 20.0
    wire [10:0] v4; assign v4[10:0] = model_inp[31:21]; // 15.0
    wire [18:0] v5; multiplier #(11, 11, 1, 1, 19) op_5 (v4[10:0], v4[10:0], v5[18:0]); // 20.0
    wire [10:0] v6; assign v6[10:0] = model_inp[42:32]; // 15.0
    wire [18:0] v7; multiplier #(11, 11, 1, 1, 19) op_7 (v6[10:0], v6[10:0], v7[18:0]); // 20.0
    wire [10:0] v8; assign v8[10:0] = model_inp[53:43]; // 15.0
    wire [10:0] v9; assign v9[10:0] = model_inp[64:54]; // 15.0
    wire [10:0] v10; assign v10[10:0] = model_inp[75:65]; // 15.0
    wire [11:0] v11; assign v11[11:0] = model_inp[87:76]; // 15.0
    wire [11:0] v12; assign v12[11:0] = model_inp[99:88]; // 15.0
    wire [11:0] v13; assign v13[11:0] = model_inp[111:100]; // 15.0
    wire [11:0] v14; assign v14[11:0] = model_inp[123:112]; // 15.0
    wire [11:0] v15; assign v15[11:0] = model_inp[135:124]; // 15.0
    wire [12:0] v16; assign v16[12:0] = model_inp[148:136]; // 15.0
    wire [12:0] v17; assign v17[12:0] = model_inp[161:149]; // 15.0
    wire [13:0] v18; assign v18[13:0] = model_inp[175:162]; // 15.0
    wire [13:0] v19; assign v19[13:0] = model_inp[189:176]; // 15.0
    wire [13:0] v20; assign v20[13:0] = model_inp[203:190]; // 15.0
    wire [13:0] v21; assign v21[13:0] = model_inp[217:204]; // 15.0
    wire [13:0] v22; assign v22[13:0] = model_inp[231:218]; // 15.0
    wire [16:0] v23; assign v23[16:0] = model_inp[248:232]; // 15.0
    wire [17:0] v24; assign v24[17:0] = model_inp[266:249]; // 15.0
    wire [15:0] v25; assign v25[15:0] = model_inp[282:267]; // 15.0
    wire [16:0] v26; assign v26[16:0] = model_inp[299:283]; // 15.0
    wire [15:0] v27; assign v27[15:0] = model_inp[315:300]; // 15.0
    wire [19:0] v28; assign v28[19:0] = model_inp[335:316]; // 15.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[16:0] = v1[16:0];
    assign model_out[35:17] = v3[18:0];
    assign model_out[54:36] = v5[18:0];
    assign model_out[73:55] = v7[18:0];
    assign model_out[84:74] = v8[10:0];
    assign model_out[95:85] = v9[10:0];
    assign model_out[106:96] = v10[10:0];
    assign model_out[118:107] = v11[11:0];
    assign model_out[130:119] = v12[11:0];
    assign model_out[142:131] = v13[11:0];
    assign model_out[154:143] = v14[11:0];
    assign model_out[166:155] = v15[11:0];
    assign model_out[179:167] = v16[12:0];
    assign model_out[192:180] = v17[12:0];
    assign model_out[206:193] = v18[13:0];
    assign model_out[220:207] = v19[13:0];
    assign model_out[234:221] = v20[13:0];
    assign model_out[248:235] = v21[13:0];
    assign model_out[262:249] = v22[13:0];
    assign model_out[279:263] = v23[16:0];
    assign model_out[297:280] = v24[17:0];
    assign model_out[313:298] = v25[15:0];
    assign model_out[330:314] = v26[16:0];
    assign model_out[346:331] = v27[15:0];
    assign model_out[366:347] = v28[19:0];

endmodule
