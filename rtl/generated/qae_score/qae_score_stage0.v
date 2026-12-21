`timescale 1 ns / 1 ps

module qae_score_stage0 (
    input [246:0] model_inp,
    output [370:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [8:0] v0; assign v0[8:0] = model_inp[8:0]; // 0.0
    wire [9:0] v1; assign v1[9:0] = model_inp[18:9]; // 0.0
    wire [10:0] v2; assign v2[10:0] = model_inp[29:19]; // 0.0
    wire [8:0] v3; assign v3[8:0] = model_inp[38:30]; // 0.0
    wire [9:0] v4; assign v4[9:0] = model_inp[48:39]; // 0.0
    wire [10:0] v5; assign v5[10:0] = model_inp[59:49]; // 0.0
    wire [8:0] v6; assign v6[8:0] = model_inp[68:60]; // 0.0
    wire [9:0] v7; assign v7[9:0] = model_inp[78:69]; // 0.0
    wire [10:0] v8; assign v8[10:0] = model_inp[89:79]; // 0.0
    wire [8:0] v9; assign v9[8:0] = model_inp[98:90]; // 0.0
    wire [9:0] v10; assign v10[9:0] = model_inp[108:99]; // 0.0
    wire [10:0] v11; assign v11[10:0] = model_inp[119:109]; // 0.0
    wire [8:0] v12; assign v12[8:0] = model_inp[128:120]; // 0.0
    wire [9:0] v13; assign v13[9:0] = model_inp[138:129]; // 0.0
    wire [10:0] v14; assign v14[10:0] = model_inp[149:139]; // 0.0
    wire [8:0] v15; assign v15[8:0] = model_inp[158:150]; // 0.0
    wire [9:0] v16; assign v16[9:0] = model_inp[168:159]; // 0.0
    wire [10:0] v17; assign v17[10:0] = model_inp[179:169]; // 0.0
    wire [8:0] v18; assign v18[8:0] = model_inp[188:180]; // 0.0
    wire [9:0] v19; assign v19[9:0] = model_inp[198:189]; // 0.0
    wire [10:0] v20; assign v20[10:0] = model_inp[209:199]; // 0.0
    wire [8:0] v21; assign v21[8:0] = model_inp[218:210]; // 0.0
    wire [9:0] v22; assign v22[9:0] = model_inp[228:219]; // 0.0
    wire [10:0] v23; assign v23[10:0] = model_inp[239:229]; // 0.0
    wire [6:0] v24; assign v24[6:0] = model_inp[246:240]; // 0.0
    wire [10:0] v25; shift_adder #(9, 10, 1, 1, 11, 0, 0) op_25 (v6[8:0], v10[9:0], v25[10:0]); // 1.0
    wire [11:0] v26; shift_adder #(9, 10, 1, 1, 12, 1, 0) op_26 (v9[8:0], v4[9:0], v26[11:0]); // 1.0
    wire [15:0] v27; shift_adder #(11, 9, 0, 1, 16, -3, 1) op_27 (v2[10:0], v18[8:0], v27[15:0]); // 1.0
    wire [14:0] v28; shift_adder #(11, 11, 0, 0, 15, 3, 0) op_28 (v14[10:0], v23[10:0], v28[14:0]); // 1.0
    wire [14:0] v29; shift_adder #(11, 11, 0, 0, 15, -3, 0) op_29 (v23[10:0], v11[10:0], v29[14:0]); // 1.0
    wire [12:0] v30; shift_adder #(11, 11, 0, 0, 13, 1, 0) op_30 (v20[10:0], v5[10:0], v30[12:0]); // 1.0
    wire [13:0] v31; shift_adder #(11, 11, 0, 0, 14, -2, 1) op_31 (v5[10:0], v5[10:0], v31[13:0]); // 1.0
    wire [13:0] v32; shift_adder #(10, 9, 1, 1, 14, 4, 1) op_32 (v7[9:0], v21[8:0], v32[13:0]); // 1.0
    wire [12:0] v33; shift_adder #(11, 10, 0, 1, 13, 2, 0) op_33 (v8[10:0], v19[9:0], v33[12:0]); // 1.0
    wire [9:0] v34; shift_adder #(9, 9, 1, 1, 10, 0, 0) op_34 (v3[8:0], v0[8:0], v34[9:0]); // 1.0
    wire [11:0] v35; shift_adder #(9, 10, 1, 1, 12, 1, 0) op_35 (v18[8:0], v22[9:0], v35[11:0]); // 1.0
    wire [11:0] v36; shift_adder #(9, 10, 1, 1, 12, 1, 0) op_36 (v12[8:0], v13[9:0], v36[11:0]); // 1.0
    wire [13:0] v37; shift_adder #(11, 9, 0, 1, 14, -1, 1) op_37 (v11[10:0], v15[8:0], v37[13:0]); // 1.0
    wire [11:0] v38; shift_adder #(9, 7, 1, 0, 12, 3, 0) op_38 (v3[8:0], v24[6:0], v38[11:0]); // 1.0
    wire [13:0] v39; shift_adder #(11, 11, 0, 0, 14, -2, 1) op_39 (v2[10:0], v2[10:0], v39[13:0]); // 1.0
    wire [14:0] v40; shift_adder #(11, 11, 0, 0, 15, 3, 1) op_40 (v8[10:0], v20[10:0], v40[14:0]); // 1.0
    wire [12:0] v41; shift_adder #(9, 9, 1, 1, 13, 3, 0) op_41 (v0[8:0], v0[8:0], v41[12:0]); // 1.0
    wire [21:0] v42; shift_adder #(11, 9, 0, 1, 22, -10, 1) op_42 (v23[10:0], v9[8:0], v42[21:0]); // 1.0
    wire [13:0] v43; shift_adder #(9, 10, 1, 1, 14, -4, 0) op_43 (v21[8:0], v22[9:0], v43[13:0]); // 1.0
    wire [11:0] v44; shift_adder #(11, 12, 1, 1, 12, 0, 0) op_44 (v25[10:0], v26[11:0], v44[11:0]); // 2.0
    wire [14:0] v45; shift_adder #(11, 15, 0, 0, 15, -1, 0) op_45 (v11[10:0], v28[14:0], v45[14:0]); // 2.0
    wire [16:0] v46; shift_adder #(15, 13, 0, 0, 17, 4, 0) op_46 (v29[14:0], v30[12:0], v46[16:0]); // 2.0
    wire [16:0] v47; shift_adder #(14, 14, 1, 1, 17, -2, 0) op_47 (v31[13:0], v32[13:0], v47[16:0]); // 2.0
    wire [15:0] v48; shift_adder #(13, 10, 1, 1, 16, -2, 0) op_48 (v33[12:0], v34[9:0], v48[15:0]); // 2.0
    wire [16:0] v49; shift_adder #(10, 12, 1, 1, 17, 5, 0) op_49 (v1[9:0], v35[11:0], v49[16:0]); // 2.0
    wire [15:0] v50; shift_adder #(12, 11, 1, 0, 16, 3, 1) op_50 (v36[11:0], v14[10:0], v50[15:0]); // 2.0
    wire [14:0] v51; shift_adder #(14, 12, 1, 1, 15, 2, 0) op_51 (v37[13:0], v38[11:0], v51[14:0]); // 2.0
    wire [12:0] v52; shift_adder #(10, 11, 1, 1, 13, -2, 0) op_52 (v19[9:0], v25[10:0], v52[12:0]); // 2.0
    wire [16:0] v53; shift_adder #(16, 15, 1, 1, 17, 1, 0) op_53 (v27[15:0], v40[14:0], v53[16:0]); // 2.0
    wire [17:0] v54; shift_adder #(13, 15, 1, 1, 18, 2, 0) op_54 (v41[12:0], v40[14:0], v54[17:0]); // 2.0
    wire [22:0] v55; shift_adder #(14, 22, 1, 1, 23, -1, 0) op_55 (v37[13:0], v42[21:0], v55[22:0]); // 2.0
    wire [17:0] v56; shift_adder #(14, 12, 1, 1, 18, -3, 1) op_56 (v39[13:0], v35[11:0], v56[17:0]); // 2.0
    wire [17:0] v57; shift_adder #(14, 12, 1, 1, 18, -4, 0) op_57 (v43[13:0], v38[11:0], v57[17:0]); // 2.0
    wire [15:0] v58; shift_adder #(12, 16, 1, 1, 16, 0, 1) op_58 (v44[11:0], v27[15:0], v58[15:0]); // 3.0
    wire [18:0] v59; shift_adder #(15, 17, 0, 0, 19, -3, 0) op_59 (v45[14:0], v46[16:0], v59[18:0]); // 3.0
    wire [17:0] v60; shift_adder #(17, 16, 1, 1, 18, 1, 0) op_60 (v47[16:0], v48[15:0], v60[17:0]); // 3.0
    wire [17:0] v61; shift_adder #(11, 17, 0, 1, 18, -5, 1) op_61 (v17[10:0], v49[16:0], v61[17:0]); // 3.0
    wire [15:0] v62; shift_adder #(16, 15, 1, 1, 16, 0, 0) op_62 (v50[15:0], v51[14:0], v62[15:0]); // 3.0
    wire [14:0] v63; shift_adder #(14, 13, 1, 1, 15, 0, 0) op_63 (v39[13:0], v52[12:0], v63[14:0]); // 3.0
    wire [18:0] v64; shift_adder #(11, 17, 0, 1, 19, -6, 0) op_64 (v8[10:0], v47[16:0], v64[18:0]); // 3.0
    wire [17:0] v65; shift_adder #(10, 15, 1, 0, 18, 2, 1) op_65 (v1[9:0], v45[14:0], v65[17:0]); // 3.0
    wire [23:0] v66; shift_adder #(18, 23, 1, 1, 24, 1, 0) op_66 (v54[17:0], v55[22:0], v66[23:0]); // 3.0
    wire [23:0] v67; shift_adder #(18, 18, 1, 1, 24, -6, 1) op_67 (v56[17:0], v57[17:0], v67[23:0]); // 3.0
    wire [21:0] v68; shift_adder #(16, 19, 1, 0, 22, 2, 0) op_68 (v58[15:0], v59[18:0], v68[21:0]); // 4.0
    wire [18:0] v69; shift_adder #(18, 18, 1, 1, 19, 0, 0) op_69 (v60[17:0], v61[17:0], v69[18:0]); // 4.0
    wire [17:0] v70; shift_adder #(16, 18, 1, 1, 18, 0, 0) op_70 (v62[15:0], v61[17:0], v70[17:0]); // 4.0
    wire [15:0] v71; shift_adder #(10, 15, 1, 1, 16, 1, 0) op_71 (v4[9:0], v63[14:0], v71[15:0]); // 4.0
    wire [18:0] v72; shift_adder #(9, 19, 1, 1, 19, -2, 1) op_72 (v21[8:0], v64[18:0], v72[18:0]); // 4.0
    wire [17:0] v73; shift_adder #(18, 17, 1, 1, 18, 0, 1) op_73 (v65[17:0], v53[16:0], v73[17:0]); // 4.0
    wire [24:0] v74; shift_adder #(24, 24, 1, 1, 25, 0, 0) op_74 (v66[23:0], v67[23:0], v74[24:0]); // 4.0
    wire [24:0] v75; shift_adder #(22, 19, 1, 1, 25, -3, 1) op_75 (v68[21:0], v69[18:0], v75[24:0]); // 5.0
    wire [19:0] v76; shift_adder #(18, 16, 1, 1, 20, -2, 0) op_76 (v70[17:0], v71[15:0], v76[19:0]); // 5.0
    wire [24:0] v77; shift_adder #(18, 25, 1, 1, 25, -4, 0) op_77 (v73[17:0], v74[24:0], v77[24:0]); // 5.0
    wire [18:0] v78; shift_adder #(19, 18, 1, 1, 19, 1, 1) op_78 (v72[18:0], v65[17:0], v78[18:0]); // 5.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[19:0] = v76[19:0];
    assign model_out[38:20] = v72[18:0];
    assign model_out[57:39] = v78[18:0];
    assign model_out[73:58] = v71[15:0];
    assign model_out[98:74] = v75[24:0];
    assign model_out[123:99] = v77[24:0];
    assign model_out[132:124] = v21[8:0];
    assign model_out[141:133] = v18[8:0];
    assign model_out[151:142] = v16[9:0];
    assign model_out[161:152] = v22[9:0];
    assign model_out[172:162] = v23[10:0];
    assign model_out[182:173] = v19[9:0];
    assign model_out[193:183] = v20[10:0];
    assign model_out[202:194] = v12[8:0];
    assign model_out[212:203] = v13[9:0];
    assign model_out[221:213] = v15[8:0];
    assign model_out[232:222] = v17[10:0];
    assign model_out[239:233] = v24[6:0];
    assign model_out[248:240] = v0[8:0];
    assign model_out[258:249] = v4[9:0];
    assign model_out[268:259] = v10[9:0];
    assign model_out[277:269] = v6[8:0];
    assign model_out[288:278] = v14[10:0];
    assign model_out[297:289] = v9[8:0];
    assign model_out[306:298] = v3[8:0];
    assign model_out[316:307] = v7[9:0];
    assign model_out[326:317] = v1[9:0];
    assign model_out[337:327] = v8[10:0];
    assign model_out[348:338] = v11[10:0];
    assign model_out[359:349] = v5[10:0];
    assign model_out[370:360] = v2[10:0];

endmodule
