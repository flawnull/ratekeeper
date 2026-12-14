`timescale 1 ns / 1 ps

module qae_score_stage0 (
    input [246:0] model_inp,
    output [339:0] model_out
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
    wire [14:0] v25; shift_adder #(11, 11, 0, 0, 15, 3, 0) op_25 (v8[10:0], v20[10:0], v25[14:0]); // 1.0
    wire [10:0] v26; shift_adder #(10, 10, 1, 1, 11, 0, 1) op_26 (v1[9:0], v4[9:0], v26[10:0]); // 1.0
    wire [11:0] v27; shift_adder #(9, 10, 1, 1, 12, 1, 0) op_27 (v6[8:0], v7[9:0], v27[11:0]); // 1.0
    wire [11:0] v28; shift_adder #(9, 10, 1, 1, 12, 1, 0) op_28 (v3[8:0], v22[9:0], v28[11:0]); // 1.0
    wire [14:0] v29; shift_adder #(11, 11, 0, 0, 15, -3, 1) op_29 (v2[10:0], v23[10:0], v29[14:0]); // 1.0
    wire [10:0] v30; shift_adder #(9, 9, 1, 1, 11, 1, 1) op_30 (v15[8:0], v18[8:0], v30[10:0]); // 1.0
    wire [11:0] v31; shift_adder #(9, 9, 1, 1, 12, 2, 0) op_31 (v3[8:0], v12[8:0], v31[11:0]); // 1.0
    wire [9:0] v32; shift_adder #(9, 9, 1, 1, 10, 0, 0) op_32 (v0[8:0], v21[8:0], v32[9:0]); // 1.0
    wire [12:0] v33; shift_adder #(11, 11, 0, 0, 13, 1, 0) op_33 (v17[10:0], v20[10:0], v33[12:0]); // 1.0
    wire [16:0] v34; shift_adder #(11, 11, 0, 0, 17, 5, 1) op_34 (v5[10:0], v11[10:0], v34[16:0]); // 1.0
    wire [13:0] v35; shift_adder #(11, 11, 0, 0, 14, 2, 0) op_35 (v2[10:0], v5[10:0], v35[13:0]); // 1.0
    wire [16:0] v36; shift_adder #(11, 11, 0, 0, 17, -5, 0) op_36 (v2[10:0], v8[10:0], v36[16:0]); // 1.0
    wire [17:0] v37; shift_adder #(11, 11, 0, 0, 18, 6, 1) op_37 (v2[10:0], v23[10:0], v37[17:0]); // 1.0
    wire [12:0] v38; shift_adder #(7, 9, 0, 1, 13, 3, 0) op_38 (v24[6:0], v21[8:0], v38[12:0]); // 1.0
    wire [11:0] v39; shift_adder #(10, 9, 1, 1, 12, -1, 0) op_39 (v22[9:0], v18[8:0], v39[11:0]); // 1.0
    wire [10:0] v40; shift_adder #(10, 9, 1, 1, 11, 1, 0) op_40 (v4[9:0], v9[8:0], v40[10:0]); // 1.0
    wire [12:0] v41; shift_adder #(10, 10, 1, 1, 13, 2, 0) op_41 (v16[9:0], v19[9:0], v41[12:0]); // 1.0
    wire [10:0] v42; shift_adder #(10, 10, 1, 1, 11, 0, 0) op_42 (v10[9:0], v1[9:0], v42[10:0]); // 1.0
    wire [14:0] v43; shift_adder #(11, 11, 0, 0, 15, 3, 0) op_43 (v5[10:0], v5[10:0], v43[14:0]); // 1.0
    wire [13:0] v44; shift_adder #(11, 11, 0, 0, 14, -2, 0) op_44 (v8[10:0], v8[10:0], v44[13:0]); // 1.0
    wire [20:0] v45; shift_adder #(11, 10, 0, 1, 21, -8, 1) op_45 (v8[10:0], v7[9:0], v45[20:0]); // 1.0
    wire [10:0] v46; shift_adder #(10, 10, 1, 1, 11, 0, 0) op_46 (v10[9:0], v16[9:0], v46[10:0]); // 1.0
    wire [12:0] v47; shift_adder #(11, 9, 0, 1, 13, 1, 0) op_47 (v14[10:0], v21[8:0], v47[12:0]); // 1.0
    wire [11:0] v48; shift_adder #(11, 7, 0, 0, 12, 0, 0) op_48 (v11[10:0], v24[6:0], v48[11:0]); // 1.0
    wire [10:0] v49; shift_adder #(9, 10, 1, 1, 11, 0, 0) op_49 (v9[8:0], v13[9:0], v49[10:0]); // 1.0
    wire [14:0] v50; shift_adder #(9, 10, 1, 1, 15, 4, 0) op_50 (v6[8:0], v4[9:0], v50[14:0]); // 1.0
    wire [9:0] v51; shift_adder #(9, 7, 1, 0, 10, 1, 0) op_51 (v3[8:0], v24[6:0], v51[9:0]); // 1.0
    wire [18:0] v52; shift_adder #(15, 11, 0, 1, 19, -3, 0) op_52 (v25[14:0], v26[10:0], v52[18:0]); // 2.0
    wire [20:0] v53; shift_adder #(12, 11, 1, 0, 21, 8, 1) op_53 (v27[11:0], v8[10:0], v53[20:0]); // 2.0
    wire [19:0] v54; shift_adder #(12, 15, 1, 1, 20, 4, 1) op_54 (v28[11:0], v29[14:0], v54[19:0]); // 2.0
    wire [13:0] v55; shift_adder #(11, 12, 1, 1, 14, -2, 0) op_55 (v30[10:0], v31[11:0], v55[13:0]); // 2.0
    wire [15:0] v56; shift_adder #(10, 13, 1, 0, 16, 2, 0) op_56 (v32[9:0], v33[12:0], v56[15:0]); // 2.0
    wire [16:0] v57; shift_adder #(17, 14, 1, 0, 17, 1, 0) op_57 (v34[16:0], v35[13:0], v57[16:0]); // 2.0
    wire [20:0] v58; shift_adder #(17, 18, 0, 1, 21, 3, 0) op_58 (v36[16:0], v37[17:0], v58[20:0]); // 2.0
    wire [13:0] v59; shift_adder #(13, 12, 1, 1, 14, 1, 0) op_59 (v38[12:0], v39[11:0], v59[13:0]); // 2.0
    wire [13:0] v60; shift_adder #(12, 11, 1, 1, 14, -2, 0) op_60 (v27[11:0], v40[10:0], v60[13:0]); // 2.0
    wire [14:0] v61; shift_adder #(13, 11, 1, 1, 15, -2, 0) op_61 (v41[12:0], v42[10:0], v61[14:0]); // 2.0
    wire [17:0] v62; shift_adder #(15, 12, 0, 1, 18, -2, 1) op_62 (v43[14:0], v28[11:0], v62[17:0]); // 2.0
    wire [20:0] v63; shift_adder #(14, 21, 0, 1, 21, -4, 0) op_63 (v44[13:0], v45[20:0], v63[20:0]); // 2.0
    wire [18:0] v64; shift_adder #(18, 17, 1, 1, 19, 1, 0) op_64 (v37[17:0], v34[16:0], v64[18:0]); // 2.0
    wire [15:0] v65; shift_adder #(11, 13, 1, 1, 16, 3, 1) op_65 (v46[10:0], v47[12:0], v65[15:0]); // 2.0
    wire [17:0] v66; shift_adder #(11, 11, 1, 0, 18, 5, 1) op_66 (v49[10:0], v17[10:0], v66[17:0]); // 2.0
    wire [16:0] v67; shift_adder #(15, 10, 1, 1, 17, 6, 0) op_67 (v50[14:0], v51[9:0], v67[16:0]); // 2.0
    wire [20:0] v68; shift_adder #(19, 21, 1, 1, 21, -2, 0) op_68 (v52[18:0], v53[20:0], v68[20:0]); // 3.0
    wire [21:0] v69; shift_adder #(20, 14, 1, 1, 22, -2, 1) op_69 (v54[19:0], v55[13:0], v69[21:0]); // 3.0
    wire [17:0] v70; shift_adder #(16, 17, 1, 1, 18, -1, 0) op_70 (v56[15:0], v57[16:0], v70[17:0]); // 3.0
    wire [21:0] v71; shift_adder #(21, 14, 1, 1, 22, 3, 0) op_71 (v58[20:0], v59[13:0], v71[21:0]); // 3.0
    wire [15:0] v72; shift_adder #(14, 15, 1, 1, 16, 0, 0) op_72 (v60[13:0], v61[14:0], v72[15:0]); // 3.0
    wire [21:0] v73; shift_adder #(18, 21, 1, 1, 22, -3, 0) op_73 (v62[17:0], v63[20:0], v73[21:0]); // 3.0
    wire [20:0] v74; shift_adder #(19, 16, 1, 1, 21, -1, 1) op_74 (v64[18:0], v65[15:0], v74[20:0]); // 3.0
    wire [14:0] v75; shift_adder #(14, 12, 1, 0, 15, 2, 1) op_75 (v55[13:0], v48[11:0], v75[14:0]); // 3.0
    wire [17:0] v76; shift_adder #(14, 18, 1, 1, 18, -1, 0) op_76 (v60[13:0], v66[17:0], v76[17:0]); // 3.0
    wire [18:0] v77; shift_adder #(19, 17, 1, 1, 19, 1, 0) op_77 (v52[18:0], v67[16:0], v77[18:0]); // 3.0
    wire [21:0] v78; shift_adder #(21, 22, 1, 1, 22, 0, 0) op_78 (v68[20:0], v69[21:0], v78[21:0]); // 4.0
    wire [21:0] v79; shift_adder #(18, 20, 1, 1, 22, 2, 1) op_79 (v70[17:0], v54[19:0], v79[21:0]); // 4.0
    wire [23:0] v80; shift_adder #(22, 16, 1, 1, 24, -2, 0) op_80 (v71[21:0], v72[15:0], v80[23:0]); // 4.0
    wire [22:0] v81; shift_adder #(22, 21, 1, 1, 23, 1, 1) op_81 (v73[21:0], v74[20:0], v81[22:0]); // 4.0
    wire [17:0] v82; shift_adder #(15, 18, 1, 1, 18, 0, 0) op_82 (v75[14:0], v76[17:0], v82[17:0]); // 4.0
    wire [21:0] v83; shift_adder #(19, 21, 1, 1, 22, 1, 0) op_83 (v77[18:0], v74[20:0], v83[21:0]); // 4.0
    wire [23:0] v84; shift_adder #(22, 22, 1, 1, 24, 2, 0) op_84 (v78[21:0], v79[21:0], v84[23:0]); // 5.0
    wire [21:0] v85; shift_adder #(18, 22, 1, 1, 22, -1, 0) op_85 (v82[17:0], v83[21:0], v85[21:0]); // 5.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[23:0] = v84[23:0];
    assign model_out[47:24] = v80[23:0];
    assign model_out[70:48] = v81[22:0];
    assign model_out[92:71] = v85[21:0];
    assign model_out[101:93] = v6[8:0];
    assign model_out[110:102] = v21[8:0];
    assign model_out[119:111] = v12[8:0];
    assign model_out[128:120] = v18[8:0];
    assign model_out[137:129] = v9[8:0];
    assign model_out[146:138] = v0[8:0];
    assign model_out[155:147] = v15[8:0];
    assign model_out[165:156] = v4[9:0];
    assign model_out[175:166] = v19[9:0];
    assign model_out[185:176] = v16[9:0];
    assign model_out[195:186] = v1[9:0];
    assign model_out[205:196] = v13[9:0];
    assign model_out[215:206] = v22[9:0];
    assign model_out[225:216] = v10[9:0];
    assign model_out[234:226] = v3[8:0];
    assign model_out[241:235] = v24[6:0];
    assign model_out[252:242] = v23[10:0];
    assign model_out[263:253] = v20[10:0];
    assign model_out[274:264] = v14[10:0];
    assign model_out[285:275] = v17[10:0];
    assign model_out[295:286] = v7[9:0];
    assign model_out[306:296] = v11[10:0];
    assign model_out[317:307] = v2[10:0];
    assign model_out[328:318] = v5[10:0];
    assign model_out[339:329] = v8[10:0];

endmodule
