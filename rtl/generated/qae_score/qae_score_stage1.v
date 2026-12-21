`timescale 1 ns / 1 ps

module qae_score_stage1 (
    input [370:0] model_inp,
    output [718:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [19:0] v0; assign v0[19:0] = model_inp[19:0]; // 5.0
    wire [18:0] v1; assign v1[18:0] = model_inp[38:20]; // 5.0
    wire [22:0] v2; shift_adder #(20, 19, 1, 1, 23, 4, 1) op_2 (v0[19:0], v1[18:0], v2[22:0]); // 6.0
    wire [18:0] v3; assign v3[18:0] = model_inp[57:39]; // 5.0
    wire [15:0] v4; assign v4[15:0] = model_inp[73:58]; // 5.0
    wire [19:0] v5; shift_adder #(19, 16, 1, 1, 20, -1, 1) op_5 (v3[18:0], v4[15:0], v5[19:0]); // 6.0
    wire [24:0] v6; assign v6[24:0] = model_inp[98:74]; // 5.0
    wire [24:0] v7; shift_adder #(25, 23, 1, 1, 25, 0, 0) op_7 (v6[24:0], v2[22:0], v7[24:0]); // 7.0
    wire [24:0] v8; shift_adder #(25, 14, 1, 0, 25, 0, 0) op_8 (v7[24:0], 14'b11110110000000, v8[24:0]); // 7.0
    wire [23:0] v9; assign v9[23:0] = v8[23:0] & {24{~v8[24]}}; // 7.0
    wire [14:0] v10; assign v10[14:0] = v9[23:9]; // 7.0
    wire [15:0] v11; shift_adder #(15, 11, 0, 0, 16, 0, 1) op_11 (v10[14:0], 11'b11111111111, v11[15:0]); // 7.0
    wire [24:0] v12; assign v12[24:0] = model_inp[123:99]; // 5.0
    wire [24:0] v13; shift_adder #(25, 20, 1, 1, 25, 0, 0) op_13 (v12[24:0], v5[19:0], v13[24:0]); // 7.0
    wire [24:0] v14; shift_adder #(25, 14, 1, 0, 25, 0, 0) op_14 (v13[24:0], 14'b10101000000000, v14[24:0]); // 7.0
    wire [23:0] v15; assign v15[23:0] = v14[23:0] & {24{~v14[24]}}; // 7.0
    wire [14:0] v16; assign v16[14:0] = v15[23:9]; // 7.0
    wire [14:0] v17; shift_adder #(15, 13, 0, 0, 15, 0, 1) op_17 (v16[14:0], 13'b1111111111111, v17[14:0]); // 7.0
    wire [10:0] v18; assign v18[10:0] = 'b11111111111; // 8.0
    wire [10:0] v19; mux #(15, 11, 0, 0, 11, 0, 0) op_19 (v11[15], v10[14:0], v18[10:0], v19[10:0]); // 8.0
    wire [12:0] v20; assign v20[12:0] = 'b1111111111111; // 8.0
    wire [12:0] v21; mux #(15, 13, 0, 0, 13, 0, 0) op_21 (v17[14], v16[14:0], v20[12:0], v21[12:0]); // 8.0
    wire [13:0] v22; shift_adder #(11, 13, 0, 0, 14, 0, 1) op_22 (v19[10:0], 13'b1111100000000, v22[13:0]); // 8.0
    wire [5:0] v23; assign v23[5:0] = v22[13:8]; // 8.0
    wire [13:0] v24; shift_adder #(11, 13, 0, 0, 14, 0, 1) op_24 (v19[10:0], 13'b1000010000000, v24[13:0]); // 8.0
    wire [7:0] v25; assign v25[7:0] = v24[13:6]; // 8.0
    wire [11:0] v26; shift_adder #(11, 10, 0, 0, 12, 0, 1) op_26 (v19[10:0], 10'b1001010000, v26[11:0]); // 8.0
    wire [7:0] v27; assign v27[7:0] = v26[11:4]; // 8.0
    wire [13:0] v28; shift_adder #(13, 13, 0, 0, 14, 0, 0) op_28 (v21[12:0], 13'b1000000000000, v28[13:0]); // 8.0
    wire [14:0] v28_neg; negative #(14, 15, 0) op_neg_28 (v28, v28_neg);
    wire [7:0] v29; assign v29[7:0] = v28_neg[14:7]; // 8.0
    wire [13:0] v30; shift_adder #(11, 11, 0, 0, 14, -2, 1) op_30 (v19[10:0], v19[10:0], v30[13:0]); // 9.0
    wire [14:0] v31; shift_adder #(13, 11, 0, 0, 15, -1, 0) op_31 (v21[12:0], v19[10:0], v31[14:0]); // 9.0
    wire [13:0] v32; shift_adder #(11, 13, 0, 0, 14, -1, 1) op_32 (v19[10:0], v21[12:0], v32[13:0]); // 9.0
    wire [6:0] v33; assign v33[6:0] = v32[13:7]; // 9.0
    wire [18:0] v34; shift_adder #(11, 11, 0, 0, 19, -7, 1) op_34 (v19[10:0], v19[10:0], v34[18:0]); // 9.0
    wire [13:0] v35; shift_adder #(11, 11, 0, 0, 14, -2, 0) op_35 (v19[10:0], v19[10:0], v35[13:0]); // 9.0
    wire [15:0] v36; shift_adder #(13, 13, 0, 0, 16, -2, 1) op_36 (v21[12:0], v21[12:0], v36[15:0]); // 9.0
    wire [15:0] v37; shift_adder #(13, 13, 0, 0, 16, -2, 0) op_37 (v21[12:0], v21[12:0], v37[15:0]); // 9.0
    wire [16:0] v38; shift_adder #(11, 13, 0, 0, 17, -5, 1) op_38 (v19[10:0], v21[12:0], v38[16:0]); // 9.0
    wire [8:0] v39; assign v39[8:0] = model_inp[132:124]; // 5.0
    wire [9:0] v40; shift_adder #(9, 6, 1, 1, 10, 0, 1) op_40 (v39[8:0], v23[5:0], v40[9:0]); // 9.0
    wire [8:0] v41; assign v41[8:0] = model_inp[141:133]; // 5.0
    wire [10:0] v42; shift_adder #(9, 8, 1, 1, 11, -1, 1) op_42 (v41[8:0], v25[7:0], v42[10:0]); // 9.0
    wire [9:0] v43; assign v43[9:0] = model_inp[151:142]; // 5.0
    wire [10:0] v44; shift_adder #(10, 8, 1, 1, 11, 0, 1) op_44 (v43[9:0], v27[7:0], v44[10:0]); // 9.0
    wire [9:0] v45; assign v45[9:0] = model_inp[161:152]; // 5.0
    wire [10:0] v46; shift_adder #(10, 8, 1, 1, 11, 0, 1) op_46 (v45[9:0], v29[7:0], v46[10:0]); // 9.0
    wire [14:0] v47; shift_adder #(14, 14, 1, 0, 15, 0, 1) op_47 (v30[13:0], 14'b10000100000000, v47[14:0]); // 9.0
    wire [7:0] v48; assign v48[7:0] = v47[14:7]; // 9.0
    wire [17:0] v49; shift_adder #(11, 11, 0, 0, 18, -6, 1) op_49 (v19[10:0], v19[10:0], v49[17:0]); // 9.0
    wire [13:0] v50; shift_adder #(13, 11, 0, 0, 14, 0, 0) op_50 (v21[12:0], v19[10:0], v50[13:0]); // 9.0
    wire [16:0] v51; shift_adder #(13, 13, 0, 0, 17, -3, 1) op_51 (v21[12:0], v21[12:0], v51[16:0]); // 9.0
    wire [14:0] v52; shift_adder #(13, 11, 0, 0, 15, 3, 0) op_52 (v21[12:0], v19[10:0], v52[14:0]); // 9.0
    wire [13:0] v53; shift_adder #(11, 13, 0, 0, 14, -1, 0) op_53 (v19[10:0], v21[12:0], v53[13:0]); // 9.0
    wire [14:0] v54; shift_adder #(11, 13, 0, 0, 15, -3, 1) op_54 (v19[10:0], v21[12:0], v54[14:0]); // 9.0
    wire [15:0] v55; shift_adder #(14, 15, 1, 0, 16, -2, 1) op_55 (v30[13:0], v31[14:0], v55[15:0]); // 10.0
    wire [15:0] v56; shift_adder #(16, 10, 1, 0, 16, 0, 1) op_56 (v55[15:0], 10'b1110000000, v56[15:0]); // 10.0
    wire [7:0] v57; assign v57[7:0] = v56[15:8]; // 10.0
    wire [10:0] v58; assign v58[10:0] = model_inp[172:162]; // 5.0
    wire [17:0] v59; shift_adder #(11, 7, 0, 1, 18, -5, 1) op_59 (v58[10:0], v33[6:0], v59[17:0]); // 10.0
    wire [14:0] v60; shift_adder #(14, 13, 0, 0, 15, 0, 1) op_60 (v35[13:0], v21[12:0], v60[14:0]); // 10.0
    wire [20:0] v61; shift_adder #(16, 14, 1, 1, 21, 6, 0) op_61 (v36[15:0], v30[13:0], v61[20:0]); // 10.0
    wire [20:0] v62; shift_adder #(16, 16, 1, 0, 21, 4, 0) op_62 (v36[15:0], v37[15:0], v62[20:0]); // 10.0
    wire [20:0] v63; shift_adder #(21, 10, 1, 0, 21, 0, 1) op_63 (v62[20:0], 10'b1001000000, v63[20:0]); // 10.0
    wire [13:0] v64; assign v64[13:0] = v63[20:7]; // 10.0
    wire [13:0] v65; shift_adder #(14, 12, 1, 0, 14, 0, 1) op_65 (v64[13:0], 12'b111111111111, v65[13:0]); // 10.0
    wire [18:0] v66; shift_adder #(16, 14, 1, 1, 19, 4, 0) op_66 (v36[15:0], v30[13:0], v66[18:0]); // 10.0
    wire [17:0] v67; shift_adder #(14, 17, 1, 1, 18, -1, 0) op_67 (v30[13:0], v38[16:0], v67[17:0]); // 10.0
    wire [17:0] v68; shift_adder #(18, 14, 1, 0, 18, 0, 1) op_68 (v67[17:0], 14'b10110110000000, v68[17:0]); // 10.0
    wire [9:0] v69; assign v69[9:0] = v68[17:8]; // 10.0
    wire [17:0] v70; shift_adder #(14, 15, 1, 0, 18, -4, 1) op_70 (v30[13:0], v31[14:0], v70[17:0]); // 10.0
    wire [17:0] v71; shift_adder #(18, 14, 1, 0, 18, 0, 1) op_71 (v70[17:0], 14'b11000010000000, v71[17:0]); // 10.0
    wire [9:0] v72; assign v72[9:0] = v71[17:8]; // 10.0
    wire [16:0] v73; shift_adder #(11, 14, 0, 1, 17, -4, 1) op_73 (v19[10:0], v30[13:0], v73[16:0]); // 10.0
    wire [15:0] v74; shift_adder #(17, 14, 1, 0, 16, 0, 1) op_74 (v73[16:0], 14'b10010010000000, v74[15:0]); // 10.0
    wire [8:0] v75; assign v75[8:0] = v74[15:7]; // 10.0
    wire [9:0] v76; assign v76[9:0] = model_inp[182:173]; // 5.0
    wire [11:0] v77; shift_adder #(10, 8, 1, 1, 12, -1, 1) op_77 (v76[9:0], v48[7:0], v77[11:0]); // 10.0
    wire [17:0] v78; shift_adder #(18, 11, 1, 0, 18, 3, 1) op_78 (v49[17:0], v19[10:0], v78[17:0]); // 10.0
    wire [19:0] v79; shift_adder #(14, 19, 1, 1, 20, -3, 0) op_79 (v30[13:0], v34[18:0], v79[19:0]); // 10.0
    wire [16:0] v80; shift_adder #(11, 14, 0, 1, 17, -4, 0) op_80 (v19[10:0], v30[13:0], v80[16:0]); // 10.0
    wire [17:0] v81; shift_adder #(14, 14, 0, 1, 18, 3, 0) op_81 (v50[13:0], v30[13:0], v81[17:0]); // 10.0
    wire [17:0] v82; shift_adder #(18, 12, 1, 0, 18, 0, 1) op_82 (v81[17:0], 12'b100010100000, v82[17:0]); // 10.0
    wire [10:0] v83; assign v83[10:0] = v82[17:7]; // 10.0
    wire [18:0] v84; shift_adder #(14, 14, 1, 0, 19, -5, 1) op_84 (v30[13:0], v35[13:0], v84[18:0]); // 10.0
    wire [17:0] v85; shift_adder #(14, 16, 1, 0, 18, -2, 0) op_85 (v30[13:0], v37[15:0], v85[17:0]); // 10.0
    wire [20:0] v86; shift_adder #(17, 14, 1, 0, 21, -4, 1) op_86 (v51[16:0], v35[13:0], v86[20:0]); // 10.0
    wire [20:0] v87; shift_adder #(21, 10, 1, 0, 21, 0, 1) op_87 (v86[20:0], 10'b1101000000, v87[20:0]); // 10.0
    wire [13:0] v88; assign v88[13:0] = v87[20:7]; // 10.0
    wire [13:0] v89; shift_adder #(14, 12, 1, 0, 14, 0, 1) op_89 (v88[13:0], 12'b111111111111, v89[13:0]); // 10.0
    wire [20:0] v90; shift_adder #(15, 14, 0, 0, 21, -5, 1) op_90 (v52[14:0], v50[13:0], v90[20:0]); // 10.0
    wire [19:0] v91; shift_adder #(14, 19, 0, 1, 20, -2, 0) op_91 (v53[13:0], v34[18:0], v91[19:0]); // 10.0
    wire [20:0] v92; shift_adder #(16, 16, 1, 1, 21, -4, 1) op_92 (v36[15:0], v36[15:0], v92[20:0]); // 10.0
    wire [16:0] v93; shift_adder #(14, 15, 0, 1, 17, 1, 0) op_93 (v35[13:0], v54[14:0], v93[16:0]); // 10.0
    wire [16:0] v94; shift_adder #(17, 17, 1, 0, 17, 0, 0) op_94 (v93[16:0], 17'b10100010000000000, v94[16:0]); // 10.0
    wire [10:0] v95; assign v95[10:0] = model_inp[193:183]; // 5.0
    wire [8:0] v96; assign v96[8:0] = model_inp[202:194]; // 5.0
    wire [9:0] v97; assign v97[9:0] = model_inp[212:203]; // 5.0
    wire [8:0] v98; assign v98[8:0] = model_inp[221:213]; // 5.0
    wire [10:0] v99; assign v99[10:0] = model_inp[232:222]; // 5.0
    wire [6:0] v100; assign v100[6:0] = model_inp[239:233]; // 5.0
    wire [8:0] v101; assign v101[8:0] = model_inp[248:240]; // 5.0
    wire [9:0] v102; assign v102[9:0] = model_inp[258:249]; // 5.0
    wire [9:0] v103; assign v103[9:0] = model_inp[268:259]; // 5.0
    wire [8:0] v104; assign v104[8:0] = model_inp[277:269]; // 5.0
    wire [10:0] v105; assign v105[10:0] = model_inp[288:278]; // 5.0
    wire [8:0] v106; assign v106[8:0] = model_inp[297:289]; // 5.0
    wire [8:0] v107; assign v107[8:0] = model_inp[306:298]; // 5.0
    wire [9:0] v108; assign v108[9:0] = model_inp[316:307]; // 5.0
    wire [9:0] v109; assign v109[9:0] = model_inp[326:317]; // 5.0
    wire [10:0] v110; assign v110[10:0] = model_inp[337:327]; // 5.0
    wire [10:0] v111; assign v111[10:0] = model_inp[348:338]; // 5.0
    wire [10:0] v112; assign v112[10:0] = model_inp[359:349]; // 5.0
    wire [10:0] v113; assign v113[10:0] = model_inp[370:360]; // 5.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[10:0] = v95[10:0];
    assign model_out[18:11] = v57[7:0];
    assign model_out[37:19] = v34[18:0];
    assign model_out[52:38] = v60[14:0];
    assign model_out[73:53] = v61[20:0];
    assign model_out[88:74] = v31[14:0];
    assign model_out[102:89] = v64[13:0];
    assign model_out[116:103] = v65[13:0];
    assign model_out[135:117] = v66[18:0];
    assign model_out[149:136] = v30[13:0];
    assign model_out[158:150] = v96[8:0];
    assign model_out[168:159] = v69[9:0];
    assign model_out[178:169] = v97[9:0];
    assign model_out[188:179] = v72[9:0];
    assign model_out[197:189] = v98[8:0];
    assign model_out[206:198] = v75[8:0];
    assign model_out[224:207] = v78[17:0];
    assign model_out[240:225] = v37[15:0];
    assign model_out[260:241] = v79[19:0];
    assign model_out[276:261] = v36[15:0];
    assign model_out[293:277] = v80[16:0];
    assign model_out[304:294] = v99[10:0];
    assign model_out[315:305] = v83[10:0];
    assign model_out[334:316] = v84[18:0];
    assign model_out[347:335] = v21[12:0];
    assign model_out[365:348] = v49[17:0];
    assign model_out[383:366] = v85[17:0];
    assign model_out[400:384] = v51[16:0];
    assign model_out[414:401] = v88[13:0];
    assign model_out[428:415] = v89[13:0];
    assign model_out[449:429] = v90[20:0];
    assign model_out[469:450] = v91[19:0];
    assign model_out[490:470] = v92[20:0];
    assign model_out[497:491] = v100[6:0];
    assign model_out[514:498] = v94[16:0];
    assign model_out[523:515] = v101[8:0];
    assign model_out[533:524] = v102[9:0];
    assign model_out[543:534] = v103[9:0];
    assign model_out[552:544] = v104[8:0];
    assign model_out[563:553] = v105[10:0];
    assign model_out[572:564] = v106[8:0];
    assign model_out[581:573] = v107[8:0];
    assign model_out[591:582] = v108[9:0];
    assign model_out[601:592] = v109[9:0];
    assign model_out[612:602] = v110[10:0];
    assign model_out[623:613] = v111[10:0];
    assign model_out[634:624] = v112[10:0];
    assign model_out[645:635] = v113[10:0];
    assign model_out[655:646] = v40[9:0];
    assign model_out[666:656] = v42[10:0];
    assign model_out[677:667] = v44[10:0];
    assign model_out[688:678] = v46[10:0];
    assign model_out[700:689] = v77[11:0];
    assign model_out[718:701] = v59[17:0];

endmodule
