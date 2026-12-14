`timescale 1 ns / 1 ps

module qae_score_wrapper (
   input clk,
    // verilator lint_off UNUSEDSIGNAL
    input [399:0] model_inp,
    // verilator lint_on UNUSEDSIGNAL
    output [23:0] model_out
);
    wire [246:0] packed_inp;
    wire [23:0] packed_out;

    assign packed_inp[8:0] = model_inp[8:0];
    assign packed_inp[18:9] = model_inp[25:16];
    assign packed_inp[29:19] = model_inp[46:36];
    assign packed_inp[38:30] = model_inp[56:48];
    assign packed_inp[48:39] = model_inp[73:64];
    assign packed_inp[59:49] = model_inp[94:84];
    assign packed_inp[68:60] = model_inp[104:96];
    assign packed_inp[78:69] = model_inp[121:112];
    assign packed_inp[89:79] = model_inp[142:132];
    assign packed_inp[98:90] = model_inp[152:144];
    assign packed_inp[108:99] = model_inp[169:160];
    assign packed_inp[119:109] = model_inp[190:180];
    assign packed_inp[128:120] = model_inp[200:192];
    assign packed_inp[138:129] = model_inp[217:208];
    assign packed_inp[149:139] = model_inp[238:228];
    assign packed_inp[158:150] = model_inp[248:240];
    assign packed_inp[168:159] = model_inp[265:256];
    assign packed_inp[179:169] = model_inp[286:276];
    assign packed_inp[188:180] = model_inp[296:288];
    assign packed_inp[198:189] = model_inp[313:304];
    assign packed_inp[209:199] = model_inp[334:324];
    assign packed_inp[218:210] = model_inp[344:336];
    assign packed_inp[228:219] = model_inp[361:352];
    assign packed_inp[239:229] = model_inp[382:372];
    assign packed_inp[246:240] = model_inp[395:389];

    qae_score op (
        .clk(clk),
        .model_inp(packed_inp),
        .model_out(packed_out)
    );

    assign model_out[23:0] = packed_out[23:0];

endmodule
