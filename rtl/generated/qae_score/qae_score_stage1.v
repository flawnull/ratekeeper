`timescale 1 ns / 1 ps

module qae_score_stage1 (
    input [339:0] model_inp,
    output [468:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [23:0] v0; assign v0[23:0] = model_inp[23:0]; // 5.0
    wire [23:0] v1; assign v1[23:0] = model_inp[47:24]; // 5.0
    wire [24:0] v2; shift_adder #(24, 24, 1, 1, 25, 0, 1) op_2 (v0[23:0], v1[23:0], v2[24:0]); // 6.0
    wire [24:0] v3; shift_adder #(25, 14, 1, 0, 25, 0, 0) op_3 (v2[24:0], 14'b11001100000000, v3[24:0]); // 6.0
    wire [23:0] v4; assign v4[23:0] = v3[23:0] & {24{~v3[24]}}; // 6.0
    wire [15:0] v5; assign v5[15:0] = v4[23:8]; // 6.0
    wire [15:0] v6; shift_adder #(16, 14, 0, 0, 16, 0, 1) op_6 (v5[15:0], 14'b11111111111111, v6[15:0]); // 6.0
    wire [22:0] v7; assign v7[22:0] = model_inp[70:48]; // 5.0
    wire [21:0] v8; assign v8[21:0] = model_inp[92:71]; // 5.0
    wire [24:0] v9; shift_adder #(23, 22, 1, 1, 25, -2, 0) op_9 (v7[22:0], v8[21:0], v9[24:0]); // 6.0
    wire [24:0] v10; shift_adder #(25, 12, 1, 0, 25, 0, 0) op_10 (v9[24:0], 12'b111001000000, v10[24:0]); // 6.0
    wire [23:0] v11; assign v11[23:0] = v10[23:0] & {24{~v10[24]}}; // 6.0
    wire [14:0] v12; assign v12[14:0] = v11[23:9]; // 6.0
    wire [15:0] v13; shift_adder #(15, 11, 0, 0, 16, 0, 1) op_13 (v12[14:0], 11'b11111111111, v13[15:0]); // 6.0
    wire [13:0] v14; assign v14[13:0] = 'b11111111111111; // 7.0
    wire [13:0] v15; mux #(16, 14, 0, 0, 14, 0, 0) op_15 (v6[15], v5[15:0], v14[13:0], v15[13:0]); // 7.0
    wire [10:0] v16; assign v16[10:0] = 'b11111111111; // 7.0
    wire [10:0] v17; mux #(15, 11, 0, 0, 11, 0, 0) op_17 (v13[15], v12[14:0], v16[10:0], v17[10:0]); // 7.0
    wire [16:0] v18; shift_adder #(14, 14, 0, 0, 17, -2, 1) op_18 (v15[13:0], v15[13:0], v18[16:0]); // 8.0
    wire [17:0] v19; shift_adder #(11, 11, 0, 0, 18, -6, 0) op_19 (v17[10:0], v17[10:0], v19[17:0]); // 8.0
    wire [16:0] v20; shift_adder #(11, 11, 0, 0, 17, -5, 1) op_20 (v17[10:0], v17[10:0], v20[16:0]); // 8.0
    wire [16:0] v21; shift_adder #(11, 11, 0, 0, 17, 5, 0) op_21 (v17[10:0], v17[10:0], v21[16:0]); // 8.0
    wire [14:0] v22; shift_adder #(11, 14, 0, 0, 15, -2, 1) op_22 (v17[10:0], v15[13:0], v22[14:0]); // 8.0
    wire [14:0] v23; shift_adder #(14, 11, 0, 0, 15, 3, 1) op_23 (v15[13:0], v17[10:0], v23[14:0]); // 8.0
    wire [17:0] v24; shift_adder #(11, 11, 0, 0, 18, -6, 1) op_24 (v17[10:0], v17[10:0], v24[17:0]); // 8.0
    wire [15:0] v25; shift_adder #(14, 11, 0, 0, 16, 4, 0) op_25 (v15[13:0], v17[10:0], v25[15:0]); // 8.0
    wire [19:0] v26; shift_adder #(14, 18, 0, 0, 20, 2, 0) op_26 (v15[13:0], v19[17:0], v26[19:0]); // 9.0
    wire [16:0] v27; shift_adder #(14, 17, 0, 1, 17, -1, 1) op_27 (v15[13:0], v20[16:0], v27[16:0]); // 9.0
    wire [20:0] v28; shift_adder #(17, 18, 0, 0, 21, -3, 1) op_28 (v21[16:0], v19[17:0], v28[20:0]); // 9.0
    wire [8:0] v29; assign v29[8:0] = model_inp[101:93]; // 5.0
    wire [16:0] v30; multiplier #(9, 9, 1, 1, 17) op_30 (v29[8:0], v29[8:0], v30[16:0]); // 9.0
    wire [8:0] v31; assign v31[8:0] = model_inp[110:102]; // 5.0
    wire [16:0] v32; multiplier #(9, 9, 1, 1, 17) op_32 (v31[8:0], v31[8:0], v32[16:0]); // 9.0
    wire [8:0] v33; assign v33[8:0] = model_inp[119:111]; // 5.0
    wire [16:0] v34; multiplier #(9, 9, 1, 1, 17) op_34 (v33[8:0], v33[8:0], v34[16:0]); // 9.0
    wire [8:0] v35; assign v35[8:0] = model_inp[128:120]; // 5.0
    wire [16:0] v36; multiplier #(9, 9, 1, 1, 17) op_36 (v35[8:0], v35[8:0], v36[16:0]); // 9.0
    wire [8:0] v37; assign v37[8:0] = model_inp[137:129]; // 5.0
    wire [16:0] v38; multiplier #(9, 9, 1, 1, 17) op_38 (v37[8:0], v37[8:0], v38[16:0]); // 9.0
    wire [8:0] v39; assign v39[8:0] = model_inp[146:138]; // 5.0
    wire [16:0] v40; multiplier #(9, 9, 1, 1, 17) op_40 (v39[8:0], v39[8:0], v40[16:0]); // 9.0
    wire [8:0] v41; assign v41[8:0] = model_inp[155:147]; // 5.0
    wire [16:0] v42; multiplier #(9, 9, 1, 1, 17) op_42 (v41[8:0], v41[8:0], v42[16:0]); // 9.0
    wire [19:0] v43; shift_adder #(15, 18, 1, 1, 20, 1, 0) op_43 (v23[14:0], v24[17:0], v43[19:0]); // 9.0
    wire [19:0] v44; shift_adder #(20, 11, 1, 0, 20, 0, 1) op_44 (v43[19:0], 11'b11010000000, v44[19:0]); // 9.0
    wire [18:0] v45; assign v45[18:0] = v44[18:0] & {19{~v44[19]}}; // 9.0
    wire [11:0] v46; assign v46[11:0] = v45[18:7]; // 9.0
    wire [25:0] v47; shift_adder #(16, 17, 0, 1, 26, 8, 0) op_47 (v25[15:0], v18[16:0], v47[25:0]); // 9.0
    wire [19:0] v48; shift_adder #(14, 18, 0, 0, 20, -5, 0) op_48 (v15[13:0], v19[17:0], v48[19:0]); // 9.0
    wire [18:0] v49; shift_adder #(17, 18, 1, 0, 19, 0, 1) op_49 (v27[16:0], 18'b101001001000000000, v49[18:0]); // 9.0
    wire [17:0] v49_neg; negative #(19, 18, 1) op_neg_49 (v49, v49_neg);
    wire [16:0] v50; assign v50[16:0] = v49_neg[17:1]; // 9.0
    wire [20:0] v51; shift_adder #(17, 20, 1, 0, 21, -2, 1) op_51 (v18[16:0], v26[19:0], v51[20:0]); // 10.0
    wire [20:0] v52; shift_adder #(21, 17, 1, 1, 21, 3, 1) op_52 (v28[20:0], v18[16:0], v52[20:0]); // 10.0
    wire [20:0] v53; shift_adder #(21, 15, 1, 0, 21, 0, 1) op_53 (v52[20:0], 15'b100110100000000, v53[20:0]); // 10.0
    wire [19:0] v54; assign v54[19:0] = v53[19:0] & {20{~v53[20]}}; // 10.0
    wire [10:0] v55; assign v55[10:0] = v54[19:9]; // 10.0
    wire [10:0] v56; shift_adder #(11, 10, 0, 0, 11, 0, 1) op_56 (v55[10:0], 10'b1111111111, v56[10:0]); // 10.0
    wire [21:0] v57; shift_adder #(15, 17, 1, 1, 22, 4, 1) op_57 (v22[14:0], v27[16:0], v57[21:0]); // 10.0
    wire [20:0] v58; shift_adder #(22, 17, 1, 0, 21, 0, 1) op_58 (v57[21:0], 17'b10001111000000000, v58[20:0]); // 10.0
    wire [19:0] v59; assign v59[19:0] = v58[19:0] & {20{~v58[20]}}; // 10.0
    wire [7:0] v60; assign v60[7:0] = v59[19:12]; // 10.0
    wire [7:0] v61; shift_adder #(8, 7, 0, 0, 8, 0, 1) op_61 (v60[7:0], 7'b1111111, v61[7:0]); // 10.0
    wire [9:0] v62; assign v62[9:0] = model_inp[165:156]; // 5.0
    wire [18:0] v63; multiplier #(10, 10, 1, 1, 19) op_63 (v62[9:0], v62[9:0], v63[18:0]); // 10.0
    wire [9:0] v64; assign v64[9:0] = model_inp[175:166]; // 5.0
    wire [18:0] v65; multiplier #(10, 10, 1, 1, 19) op_65 (v64[9:0], v64[9:0], v65[18:0]); // 10.0
    wire [9:0] v66; assign v66[9:0] = model_inp[185:176]; // 5.0
    wire [18:0] v67; multiplier #(10, 10, 1, 1, 19) op_67 (v66[9:0], v66[9:0], v67[18:0]); // 10.0
    wire [9:0] v68; assign v68[9:0] = model_inp[195:186]; // 5.0
    wire [18:0] v69; multiplier #(10, 10, 1, 1, 19) op_69 (v68[9:0], v68[9:0], v69[18:0]); // 10.0
    wire [9:0] v70; assign v70[9:0] = model_inp[205:196]; // 5.0
    wire [18:0] v71; multiplier #(10, 10, 1, 1, 19) op_71 (v70[9:0], v70[9:0], v71[18:0]); // 10.0
    wire [17:0] v72; shift_adder #(17, 17, 0, 0, 18, 0, 0) op_72 (v32[16:0], v34[16:0], v72[17:0]); // 10.0
    wire [17:0] v73; shift_adder #(17, 17, 0, 0, 18, 0, 0) op_73 (v36[16:0], v38[16:0], v73[17:0]); // 10.0
    wire [17:0] v74; shift_adder #(17, 17, 0, 0, 18, 0, 0) op_74 (v40[16:0], v42[16:0], v74[17:0]); // 10.0
    wire [9:0] v75; assign v75[9:0] = model_inp[215:206]; // 5.0
    wire [18:0] v76; multiplier #(10, 10, 1, 1, 19) op_76 (v75[9:0], v75[9:0], v76[18:0]); // 10.0
    wire [9:0] v77; assign v77[9:0] = model_inp[225:216]; // 5.0
    wire [18:0] v78; multiplier #(10, 10, 1, 1, 19) op_78 (v77[9:0], v77[9:0], v78[18:0]); // 10.0
    wire [8:0] v79; assign v79[8:0] = model_inp[234:226]; // 5.0
    wire [12:0] v80; shift_adder #(9, 12, 1, 0, 13, -1, 1) op_80 (v79[8:0], v46[11:0], v80[12:0]); // 10.0
    wire [25:0] v81; shift_adder #(26, 15, 1, 1, 26, 4, 1) op_81 (v47[25:0], v23[14:0], v81[25:0]); // 10.0
    wire [25:0] v82; shift_adder #(26, 17, 1, 0, 26, 0, 1) op_82 (v81[25:0], 17'b10111000000000000, v82[25:0]); // 10.0
    wire [24:0] v83; assign v83[24:0] = v82[24:0] & {25{~v82[25]}}; // 10.0
    wire [15:0] v84; assign v84[15:0] = v83[24:9]; // 10.0
    wire [15:0] v85; shift_adder #(16, 14, 0, 0, 16, 0, 1) op_85 (v84[15:0], 14'b11111111111111, v85[15:0]); // 10.0
    wire [20:0] v86; shift_adder #(20, 20, 0, 0, 21, 0, 0) op_86 (v48[19:0], v26[19:0], v86[20:0]); // 10.0
    wire [21:0] v87; shift_adder #(21, 13, 0, 0, 22, 0, 1) op_87 (v86[20:0], 13'b1100010000000, v87[21:0]); // 10.0
    wire [20:0] v88; assign v88[20:0] = v87[20:0] & {21{~v87[21]}}; // 10.0
    wire [12:0] v89; assign v89[12:0] = v88[20:8]; // 10.0
    wire [12:0] v90; shift_adder #(13, 12, 0, 0, 13, 0, 1) op_90 (v89[12:0], 12'b111111111111, v90[12:0]); // 10.0
    wire [6:0] v91; assign v91[6:0] = model_inp[241:235]; // 5.0
    wire [19:0] v92; shift_adder #(7, 17, 0, 0, 20, -12, 1) op_92 (v91[6:0], v50[16:0], v92[19:0]); // 10.0
    wire [10:0] v93; assign v93[10:0] = model_inp[252:242]; // 5.0
    wire [10:0] v94; assign v94[10:0] = model_inp[263:253]; // 5.0
    wire [10:0] v95; assign v95[10:0] = model_inp[274:264]; // 5.0
    wire [10:0] v96; assign v96[10:0] = model_inp[285:275]; // 5.0
    wire [9:0] v97; assign v97[9:0] = model_inp[295:286]; // 5.0
    wire [10:0] v98; assign v98[10:0] = model_inp[306:296]; // 5.0
    wire [10:0] v99; assign v99[10:0] = model_inp[317:307]; // 5.0
    wire [10:0] v100; assign v100[10:0] = model_inp[328:318]; // 5.0
    wire [10:0] v101; assign v101[10:0] = model_inp[339:329]; // 5.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[20:0] = v51[20:0];
    assign model_out[37:21] = v27[16:0];
    assign model_out[48:38] = v55[10:0];
    assign model_out[59:49] = v56[10:0];
    assign model_out[67:60] = v60[7:0];
    assign model_out[75:68] = v61[7:0];
    assign model_out[94:76] = v63[18:0];
    assign model_out[113:95] = v65[18:0];
    assign model_out[132:114] = v67[18:0];
    assign model_out[151:133] = v69[18:0];
    assign model_out[162:152] = v93[10:0];
    assign model_out[173:163] = v94[10:0];
    assign model_out[184:174] = v95[10:0];
    assign model_out[195:185] = v96[10:0];
    assign model_out[212:196] = v30[16:0];
    assign model_out[230:213] = v72[17:0];
    assign model_out[248:231] = v73[17:0];
    assign model_out[266:249] = v74[17:0];
    assign model_out[285:267] = v76[18:0];
    assign model_out[304:286] = v78[18:0];
    assign model_out[320:305] = v84[15:0];
    assign model_out[336:321] = v85[15:0];
    assign model_out[349:337] = v89[12:0];
    assign model_out[362:350] = v90[12:0];
    assign model_out[372:363] = v97[9:0];
    assign model_out[383:373] = v98[10:0];
    assign model_out[402:384] = v71[18:0];
    assign model_out[413:403] = v99[10:0];
    assign model_out[424:414] = v100[10:0];
    assign model_out[435:425] = v101[10:0];
    assign model_out[448:436] = v80[12:0];
    assign model_out[468:449] = v92[19:0];

endmodule
