`timescale 1 ns / 1 ps

module qae_score_stage2 (
    input [718:0] model_inp,
    output [335:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [10:0] v0; assign v0[10:0] = model_inp[10:0]; // 10.0
    wire [7:0] v1; assign v1[7:0] = model_inp[18:11]; // 10.0
    wire [16:0] v2; shift_adder #(11, 8, 0, 1, 17, -4, 1) op_2 (v0[10:0], v1[7:0], v2[16:0]); // 11.0
    wire [18:0] v3; assign v3[18:0] = model_inp[37:19]; // 10.0
    wire [14:0] v4; assign v4[14:0] = model_inp[52:38]; // 10.0
    wire [19:0] v5; shift_adder #(19, 15, 1, 1, 20, 3, 0) op_5 (v3[18:0], v4[14:0], v5[19:0]); // 11.0
    wire [19:0] v6; shift_adder #(20, 14, 1, 0, 20, 0, 1) op_6 (v5[19:0], 14'b11000011000000, v6[19:0]); // 11.0
    wire [10:0] v7; assign v7[10:0] = v6[19:9]; // 11.0
    wire [10:0] v8; shift_adder #(11, 9, 1, 0, 11, 0, 1) op_8 (v7[10:0], 9'b111111111, v8[10:0]); // 11.0
    wire [20:0] v9; assign v9[20:0] = model_inp[73:53]; // 10.0
    wire [14:0] v10; assign v10[14:0] = model_inp[88:74]; // 10.0
    wire [20:0] v11; shift_adder #(21, 15, 1, 0, 21, 3, 1) op_11 (v9[20:0], v10[14:0], v11[20:0]); // 11.0
    wire [20:0] v12; shift_adder #(21, 14, 1, 0, 21, 0, 1) op_12 (v11[20:0], 14'b11110111000000, v12[20:0]); // 11.0
    wire [10:0] v13; assign v13[10:0] = v12[20:10]; // 11.0
    wire [10:0] v14; shift_adder #(11, 9, 1, 0, 11, 0, 1) op_14 (v13[10:0], 9'b111111111, v14[10:0]); // 11.0
    wire [11:0] v15; assign v15[11:0] = 'b111111111111; // 11.0
    wire [13:0] v16; assign v16[13:0] = model_inp[102:89]; // 10.0
    wire [13:0] v17; assign v17[13:0] = model_inp[116:103]; // 10.0
    wire [12:0] v18; mux #(14, 12, 1, 0, 13, 0, 0) op_18 (v17[13], v16[13:0], v15[11:0], v18[12:0]); // 11.0
    wire [18:0] v19; assign v19[18:0] = model_inp[135:117]; // 10.0
    wire [13:0] v20; assign v20[13:0] = model_inp[149:136]; // 10.0
    wire [18:0] v21; shift_adder #(19, 14, 1, 1, 19, 0, 1) op_21 (v19[18:0], v20[13:0], v21[18:0]); // 11.0
    wire [18:0] v22; shift_adder #(19, 12, 1, 0, 19, 0, 1) op_22 (v21[18:0], 12'b101101000000, v22[18:0]); // 11.0
    wire [12:0] v23; assign v23[12:0] = v22[18:6]; // 11.0
    wire [8:0] v24; assign v24[8:0] = model_inp[158:150]; // 10.0
    wire [9:0] v25; assign v25[9:0] = model_inp[168:159]; // 10.0
    wire [10:0] v26; shift_adder #(9, 10, 1, 1, 11, 0, 1) op_26 (v24[8:0], v25[9:0], v26[10:0]); // 11.0
    wire [9:0] v27; assign v27[9:0] = model_inp[178:169]; // 10.0
    wire [9:0] v28; assign v28[9:0] = model_inp[188:179]; // 10.0
    wire [10:0] v29; shift_adder #(10, 10, 1, 1, 11, 0, 1) op_29 (v27[9:0], v28[9:0], v29[10:0]); // 11.0
    wire [8:0] v30; assign v30[8:0] = model_inp[197:189]; // 10.0
    wire [8:0] v31; assign v31[8:0] = model_inp[206:198]; // 10.0
    wire [10:0] v32; shift_adder #(9, 9, 1, 1, 11, -1, 1) op_32 (v30[8:0], v31[8:0], v32[10:0]); // 11.0
    wire [17:0] v33; assign v33[17:0] = model_inp[224:207]; // 10.0
    wire [15:0] v34; assign v34[15:0] = model_inp[240:225]; // 10.0
    wire [17:0] v35; shift_adder #(18, 16, 1, 0, 18, 0, 1) op_35 (v33[17:0], v34[15:0], v35[17:0]); // 11.0
    wire [17:0] v36; shift_adder #(18, 14, 1, 0, 18, 0, 1) op_36 (v35[17:0], 14'b10000100000000, v36[17:0]); // 11.0
    wire [9:0] v37; assign v37[9:0] = v36[17:8]; // 11.0
    wire [19:0] v38; assign v38[19:0] = model_inp[260:241]; // 10.0
    wire [15:0] v39; assign v39[15:0] = model_inp[276:261]; // 10.0
    wire [19:0] v40; shift_adder #(20, 16, 1, 1, 20, 2, 1) op_40 (v38[19:0], v39[15:0], v40[19:0]); // 11.0
    wire [19:0] v41; shift_adder #(20, 15, 1, 0, 20, 0, 1) op_41 (v40[19:0], 15'b100001110000000, v41[19:0]); // 11.0
    wire [11:0] v42; assign v42[11:0] = v41[19:8]; // 11.0
    wire [16:0] v43; assign v43[16:0] = model_inp[293:277]; // 10.0
    wire [18:0] v44; shift_adder #(17, 16, 1, 0, 19, -2, 1) op_44 (v43[16:0], v34[15:0], v44[18:0]); // 11.0
    wire [18:0] v45; shift_adder #(19, 13, 1, 0, 19, 0, 1) op_45 (v44[18:0], 13'b1110001000000, v45[18:0]); // 11.0
    wire [10:0] v46; assign v46[10:0] = v45[18:8]; // 11.0
    wire [10:0] v47; assign v47[10:0] = model_inp[304:294]; // 10.0
    wire [10:0] v48; assign v48[10:0] = model_inp[315:305]; // 10.0
    wire [16:0] v49; shift_adder #(11, 11, 0, 1, 17, -4, 1) op_49 (v47[10:0], v48[10:0], v49[16:0]); // 11.0
    wire [18:0] v50; assign v50[18:0] = model_inp[334:316]; // 10.0
    wire [12:0] v51; assign v51[12:0] = model_inp[347:335]; // 10.0
    wire [18:0] v52; shift_adder #(19, 13, 1, 0, 19, 3, 1) op_52 (v50[18:0], v51[12:0], v52[18:0]); // 11.0
    wire [18:0] v53; shift_adder #(19, 14, 1, 0, 19, 0, 1) op_53 (v52[18:0], 14'b11110010000000, v53[18:0]); // 11.0
    wire [10:0] v54; assign v54[10:0] = v53[18:8]; // 11.0
    wire [17:0] v55; assign v55[17:0] = model_inp[365:348]; // 10.0
    wire [17:0] v56; assign v56[17:0] = model_inp[383:366]; // 10.0
    wire [18:0] v57; shift_adder #(18, 18, 1, 1, 19, 0, 0) op_57 (v55[17:0], v56[17:0], v57[18:0]); // 11.0
    wire [18:0] v58; shift_adder #(19, 13, 1, 0, 19, 0, 1) op_58 (v57[18:0], 13'b1010100000000, v58[18:0]); // 11.0
    wire [11:0] v59; assign v59[11:0] = v58[18:7]; // 11.0
    wire [16:0] v60; assign v60[16:0] = model_inp[400:384]; // 10.0
    wire [19:0] v61; shift_adder #(19, 17, 1, 1, 20, 0, 1) op_61 (v50[18:0], v60[16:0], v61[19:0]); // 11.0
    wire [18:0] v62; shift_adder #(20, 14, 1, 0, 19, 0, 1) op_62 (v61[19:0], 14'b10010110000000, v62[18:0]); // 11.0
    wire [10:0] v63; assign v63[10:0] = v62[18:8]; // 11.0
    wire [11:0] v64; assign v64[11:0] = 'b111111111111; // 11.0
    wire [13:0] v65; assign v65[13:0] = model_inp[414:401]; // 10.0
    wire [13:0] v66; assign v66[13:0] = model_inp[428:415]; // 10.0
    wire [12:0] v67; mux #(14, 12, 1, 0, 13, 0, 0) op_67 (v66[13], v65[13:0], v64[11:0], v67[12:0]); // 11.0
    wire [20:0] v68; assign v68[20:0] = model_inp[449:429]; // 10.0
    wire [20:0] v69; shift_adder #(21, 14, 1, 1, 21, 4, 1) op_69 (v68[20:0], v20[13:0], v69[20:0]); // 11.0
    wire [20:0] v70; shift_adder #(21, 14, 1, 0, 21, 0, 1) op_70 (v69[20:0], 14'b11010100000000, v70[20:0]); // 11.0
    wire [11:0] v71; assign v71[11:0] = v70[20:9]; // 11.0
    wire [11:0] v72; shift_adder #(12, 10, 1, 0, 12, 0, 1) op_72 (v71[11:0], 10'b1111111111, v72[11:0]); // 11.0
    wire [19:0] v73; assign v73[19:0] = model_inp[469:450]; // 10.0
    wire [20:0] v74; assign v74[20:0] = model_inp[490:470]; // 10.0
    wire [25:0] v75; shift_adder #(20, 21, 1, 1, 26, 5, 0) op_75 (v73[19:0], v74[20:0], v75[25:0]); // 11.0
    wire [25:0] v76; shift_adder #(26, 17, 1, 0, 26, 0, 1) op_76 (v75[25:0], 17'b10011100000000000, v76[25:0]); // 11.0
    wire [16:0] v77; assign v77[16:0] = v76[25:9]; // 11.0
    wire [15:0] v78; shift_adder #(17, 14, 1, 0, 16, 0, 1) op_78 (v77[16:0], 14'b11111111111111, v78[15:0]); // 11.0
    wire [6:0] v79; assign v79[6:0] = model_inp[497:491]; // 10.0
    wire [16:0] v80; assign v80[16:0] = model_inp[514:498]; // 10.0
    wire [19:0] v81; shift_adder #(7, 17, 0, 0, 20, -12, 1) op_81 (v79[6:0], v80[16:0], v81[19:0]); // 11.0
    wire [8:0] v82; assign v82[8:0] = 'b111111111; // 12.0
    wire [9:0] v83; mux #(11, 9, 1, 0, 10, 0, 0) op_83 (v8[10], v7[10:0], v82[8:0], v83[9:0]); // 12.0
    wire [8:0] v84; assign v84[8:0] = 'b111111111; // 12.0
    wire [9:0] v85; mux #(11, 9, 1, 0, 10, 0, 0) op_85 (v14[10], v13[10:0], v84[8:0], v85[9:0]); // 12.0
    wire [8:0] v86; assign v86[8:0] = model_inp[523:515]; // 10.0
    wire [13:0] v87; shift_adder #(9, 13, 1, 1, 14, 0, 1) op_87 (v86[8:0], v18[12:0], v87[13:0]); // 12.0
    wire [9:0] v88; assign v88[9:0] = model_inp[533:524]; // 10.0
    wire [12:0] v89; shift_adder #(10, 13, 1, 1, 13, 0, 1) op_89 (v88[9:0], v23[12:0], v89[12:0]); // 12.0
    wire [9:0] v90; assign v90[9:0] = model_inp[543:534]; // 10.0
    wire [11:0] v91; shift_adder #(10, 10, 1, 1, 12, 1, 1) op_91 (v90[9:0], v37[9:0], v91[11:0]); // 12.0
    wire [8:0] v92; assign v92[8:0] = model_inp[552:544]; // 10.0
    wire [11:0] v93; shift_adder #(9, 12, 1, 1, 12, 0, 1) op_93 (v92[8:0], v42[11:0], v93[11:0]); // 12.0
    wire [10:0] v94; assign v94[10:0] = model_inp[563:553]; // 10.0
    wire [15:0] v95; shift_adder #(11, 11, 0, 1, 16, -3, 1) op_95 (v94[10:0], v46[10:0], v95[15:0]); // 12.0
    wire [8:0] v96; assign v96[8:0] = model_inp[572:564]; // 10.0
    wire [11:0] v97; shift_adder #(9, 11, 1, 1, 12, 0, 1) op_97 (v96[8:0], v54[10:0], v97[11:0]); // 12.0
    wire [8:0] v98; assign v98[8:0] = model_inp[581:573]; // 10.0
    wire [11:0] v99; shift_adder #(9, 12, 1, 1, 12, 0, 1) op_99 (v98[8:0], v59[11:0], v99[11:0]); // 12.0
    wire [9:0] v100; assign v100[9:0] = model_inp[591:582]; // 10.0
    wire [12:0] v101; shift_adder #(10, 11, 1, 1, 13, 1, 1) op_101 (v100[9:0], v63[10:0], v101[12:0]); // 12.0
    wire [9:0] v102; assign v102[9:0] = model_inp[601:592]; // 10.0
    wire [13:0] v103; shift_adder #(10, 13, 1, 1, 14, 0, 1) op_103 (v102[9:0], v67[12:0], v103[13:0]); // 12.0
    wire [9:0] v104; assign v104[9:0] = 'b1111111111; // 12.0
    wire [10:0] v105; mux #(12, 10, 1, 0, 11, 0, 0) op_105 (v72[11], v71[11:0], v104[9:0], v105[10:0]); // 12.0
    wire [13:0] v106; assign v106[13:0] = 'b11111111111111; // 12.0
    wire [14:0] v107; mux #(17, 14, 1, 0, 15, 0, 0) op_107 (v78[15], v77[16:0], v106[13:0], v107[14:0]); // 12.0
    wire [10:0] v108; assign v108[10:0] = model_inp[612:602]; // 10.0
    wire [13:0] v109; shift_adder #(11, 10, 0, 1, 14, -1, 1) op_109 (v108[10:0], v83[9:0], v109[13:0]); // 13.0
    wire [10:0] v110; assign v110[10:0] = model_inp[623:613]; // 10.0
    wire [13:0] v111; shift_adder #(11, 10, 0, 1, 14, -1, 1) op_111 (v110[10:0], v85[9:0], v111[13:0]); // 13.0
    wire [10:0] v112; assign v112[10:0] = model_inp[634:624]; // 10.0
    wire [13:0] v113; shift_adder #(11, 11, 0, 1, 14, -1, 1) op_113 (v112[10:0], v105[10:0], v113[13:0]); // 13.0
    wire [10:0] v114; assign v114[10:0] = model_inp[645:635]; // 10.0
    wire [15:0] v115; shift_adder #(11, 15, 0, 1, 16, -3, 1) op_115 (v114[10:0], v107[14:0], v115[15:0]); // 13.0
    wire [9:0] v116; assign v116[9:0] = model_inp[655:646]; // 10.0
    wire [10:0] v117; assign v117[10:0] = model_inp[666:656]; // 10.0
    wire [10:0] v118; assign v118[10:0] = model_inp[677:667]; // 10.0
    wire [10:0] v119; assign v119[10:0] = model_inp[688:678]; // 10.0
    wire [11:0] v120; assign v120[11:0] = model_inp[700:689]; // 10.0
    wire [17:0] v121; assign v121[17:0] = model_inp[718:701]; // 10.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[9:0] = v116[9:0];
    assign model_out[20:10] = v117[10:0];
    assign model_out[31:21] = v118[10:0];
    assign model_out[42:32] = v119[10:0];
    assign model_out[53:43] = v26[10:0];
    assign model_out[64:54] = v29[10:0];
    assign model_out[75:65] = v32[10:0];
    assign model_out[87:76] = v120[11:0];
    assign model_out[99:88] = v91[11:0];
    assign model_out[111:100] = v93[11:0];
    assign model_out[123:112] = v97[11:0];
    assign model_out[135:124] = v99[11:0];
    assign model_out[148:136] = v89[12:0];
    assign model_out[161:149] = v101[12:0];
    assign model_out[175:162] = v87[13:0];
    assign model_out[189:176] = v103[13:0];
    assign model_out[203:190] = v109[13:0];
    assign model_out[217:204] = v111[13:0];
    assign model_out[231:218] = v113[13:0];
    assign model_out[248:232] = v2[16:0];
    assign model_out[266:249] = v121[17:0];
    assign model_out[282:267] = v95[15:0];
    assign model_out[299:283] = v49[16:0];
    assign model_out[315:300] = v115[15:0];
    assign model_out[335:316] = v81[19:0];

endmodule
