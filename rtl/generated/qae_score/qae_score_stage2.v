`timescale 1 ns / 1 ps

module qae_score_stage2 (
    input [468:0] model_inp,
    output [132:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [20:0] v0; assign v0[20:0] = model_inp[20:0]; // 10.0
    wire [16:0] v1; assign v1[16:0] = model_inp[37:21]; // 10.0
    wire [22:0] v2; shift_adder #(21, 17, 1, 1, 23, 5, 1) op_2 (v0[20:0], v1[16:0], v2[22:0]); // 11.0
    wire [22:0] v3; shift_adder #(23, 16, 1, 0, 23, 0, 1) op_3 (v2[22:0], 16'b1111110000000000, v3[22:0]); // 11.0
    wire [21:0] v4; assign v4[21:0] = v3[21:0] & {22{~v3[22]}}; // 11.0
    wire [10:0] v5; assign v5[10:0] = v4[21:11]; // 11.0
    wire [10:0] v6; shift_adder #(11, 9, 0, 0, 11, 0, 1) op_6 (v5[10:0], 9'b111111111, v6[10:0]); // 11.0
    wire [9:0] v7; assign v7[9:0] = 'b1111111111; // 11.0
    wire [10:0] v8; assign v8[10:0] = model_inp[48:38]; // 10.0
    wire [10:0] v9; assign v9[10:0] = model_inp[59:49]; // 10.0
    wire [9:0] v10; mux #(11, 10, 0, 0, 10, 0, 0) op_10 (v9[10], v8[10:0], v7[9:0], v10[9:0]); // 11.0
    wire [6:0] v11; assign v11[6:0] = 'b1111111; // 11.0
    wire [7:0] v12; assign v12[7:0] = model_inp[67:60]; // 10.0
    wire [7:0] v13; assign v13[7:0] = model_inp[75:68]; // 10.0
    wire [6:0] v14; mux #(8, 7, 0, 0, 7, 0, 0) op_14 (v13[7], v12[7:0], v11[6:0], v14[6:0]); // 11.0
    wire [18:0] v15; assign v15[18:0] = model_inp[94:76]; // 10.0
    wire [18:0] v16; assign v16[18:0] = model_inp[113:95]; // 10.0
    wire [19:0] v17; shift_adder #(19, 19, 0, 0, 20, 0, 0) op_17 (v15[18:0], v16[18:0], v17[19:0]); // 11.0
    wire [18:0] v18; assign v18[18:0] = model_inp[132:114]; // 10.0
    wire [18:0] v19; assign v19[18:0] = model_inp[151:133]; // 10.0
    wire [19:0] v20; shift_adder #(19, 19, 0, 0, 20, 0, 0) op_20 (v18[18:0], v19[18:0], v20[19:0]); // 11.0
    wire [10:0] v21; assign v21[10:0] = model_inp[162:152]; // 10.0
    wire [21:0] v22; multiplier #(11, 11, 0, 0, 22) op_22 (v21[10:0], v21[10:0], v22[21:0]); // 11.0
    wire [10:0] v23; assign v23[10:0] = model_inp[173:163]; // 10.0
    wire [21:0] v24; multiplier #(11, 11, 0, 0, 22) op_24 (v23[10:0], v23[10:0], v24[21:0]); // 11.0
    wire [10:0] v25; assign v25[10:0] = model_inp[184:174]; // 10.0
    wire [21:0] v26; multiplier #(11, 11, 0, 0, 22) op_26 (v25[10:0], v25[10:0], v26[21:0]); // 11.0
    wire [10:0] v27; assign v27[10:0] = model_inp[195:185]; // 10.0
    wire [21:0] v28; multiplier #(11, 11, 0, 0, 22) op_28 (v27[10:0], v27[10:0], v28[21:0]); // 11.0
    wire [16:0] v29; assign v29[16:0] = model_inp[212:196]; // 10.0
    wire [17:0] v30; assign v30[17:0] = model_inp[230:213]; // 10.0
    wire [17:0] v31; shift_adder #(17, 18, 0, 0, 18, 0, 0) op_31 (v29[16:0], v30[17:0], v31[17:0]); // 11.0
    wire [17:0] v32; assign v32[17:0] = model_inp[248:231]; // 10.0
    wire [17:0] v33; assign v33[17:0] = model_inp[266:249]; // 10.0
    wire [18:0] v34; shift_adder #(18, 18, 0, 0, 19, 0, 0) op_34 (v32[17:0], v33[17:0], v34[18:0]); // 11.0
    wire [18:0] v35; assign v35[18:0] = model_inp[285:267]; // 10.0
    wire [18:0] v36; assign v36[18:0] = model_inp[304:286]; // 10.0
    wire [19:0] v37; shift_adder #(19, 19, 0, 0, 20, 0, 0) op_37 (v35[18:0], v36[18:0], v37[19:0]); // 11.0
    wire [13:0] v38; assign v38[13:0] = 'b11111111111111; // 11.0
    wire [15:0] v39; assign v39[15:0] = model_inp[320:305]; // 10.0
    wire [15:0] v40; assign v40[15:0] = model_inp[336:321]; // 10.0
    wire [13:0] v41; mux #(16, 14, 0, 0, 14, 0, 0) op_41 (v40[15], v39[15:0], v38[13:0], v41[13:0]); // 11.0
    wire [11:0] v42; assign v42[11:0] = 'b111111111111; // 11.0
    wire [12:0] v43; assign v43[12:0] = model_inp[349:337]; // 10.0
    wire [12:0] v44; assign v44[12:0] = model_inp[362:350]; // 10.0
    wire [11:0] v45; mux #(13, 12, 0, 0, 12, 0, 0) op_45 (v44[12], v43[12:0], v42[11:0], v45[11:0]); // 11.0
    wire [8:0] v46; assign v46[8:0] = 'b111111111; // 12.0
    wire [8:0] v47; mux #(11, 9, 0, 0, 9, 0, 0) op_47 (v6[10], v5[10:0], v46[8:0], v47[8:0]); // 12.0
    wire [9:0] v48; assign v48[9:0] = model_inp[372:363]; // 10.0
    wire [12:0] v49; shift_adder #(10, 10, 1, 0, 13, 1, 1) op_49 (v48[9:0], v10[9:0], v49[12:0]); // 12.0
    wire [10:0] v50; assign v50[10:0] = model_inp[383:373]; // 10.0
    wire [11:0] v51; shift_adder #(11, 7, 0, 0, 12, 0, 1) op_51 (v50[10:0], v14[6:0], v51[11:0]); // 12.0
    wire [20:0] v52; shift_adder #(20, 20, 0, 0, 21, 0, 0) op_52 (v17[19:0], v20[19:0], v52[20:0]); // 12.0
    wire [22:0] v53; shift_adder #(22, 22, 0, 0, 23, 0, 0) op_53 (v22[21:0], v24[21:0], v53[22:0]); // 12.0
    wire [22:0] v54; shift_adder #(22, 22, 0, 0, 23, 0, 0) op_54 (v26[21:0], v28[21:0], v54[22:0]); // 12.0
    wire [18:0] v55; assign v55[18:0] = model_inp[402:384]; // 10.0
    wire [18:0] v56; shift_adder #(19, 18, 0, 0, 19, 0, 0) op_56 (v55[18:0], v31[17:0], v56[18:0]); // 12.0
    wire [19:0] v57; shift_adder #(19, 20, 0, 0, 20, 0, 0) op_57 (v34[18:0], v37[19:0], v57[19:0]); // 12.0
    wire [10:0] v58; assign v58[10:0] = model_inp[413:403]; // 10.0
    wire [14:0] v59; shift_adder #(11, 14, 0, 0, 15, -3, 1) op_59 (v58[10:0], v41[13:0], v59[14:0]); // 12.0
    wire [10:0] v60; assign v60[10:0] = model_inp[424:414]; // 10.0
    wire [14:0] v61; shift_adder #(11, 12, 0, 0, 15, -3, 1) op_61 (v60[10:0], v45[11:0], v61[14:0]); // 12.0
    wire [10:0] v62; assign v62[10:0] = model_inp[435:425]; // 10.0
    wire [12:0] v63; shift_adder #(11, 9, 0, 0, 13, -1, 1) op_63 (v62[10:0], v47[8:0], v63[12:0]); // 13.0
    wire [30:0] v64; shift_adder #(21, 23, 0, 0, 31, 8, 0) op_64 (v52[20:0], v53[22:0], v64[30:0]); // 13.0
    wire [20:0] v65; shift_adder #(19, 20, 0, 0, 21, 0, 0) op_65 (v56[18:0], v57[19:0], v65[20:0]); // 13.0
    wire [30:0] v66; shift_adder #(23, 21, 0, 0, 31, -8, 0) op_66 (v54[22:0], v65[20:0], v66[30:0]); // 14.0
    wire [31:0] v67; shift_adder #(31, 31, 0, 0, 32, 0, 0) op_67 (v64[30:0], v66[30:0], v67[31:0]); // 15.0
    wire [12:0] v68; assign v68[12:0] = model_inp[448:436]; // 10.0
    wire [19:0] v69; assign v69[19:0] = model_inp[468:449]; // 10.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[12:0] = v68[12:0];
    assign model_out[24:13] = v51[11:0];
    assign model_out[56:25] = v67[31:0];
    assign model_out[69:57] = v49[12:0];
    assign model_out[82:70] = v63[12:0];
    assign model_out[97:83] = v59[14:0];
    assign model_out[112:98] = v61[14:0];
    assign model_out[132:113] = v69[19:0];

endmodule
