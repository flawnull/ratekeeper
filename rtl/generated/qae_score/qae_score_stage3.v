`timescale 1 ns / 1 ps

module qae_score_stage3 (
    input [132:0] model_inp,
    output [132:0] model_out
);

    // verilator lint_off UNUSEDSIGNAL
    // Explicit quantization operation will drop bits if exists

    wire [12:0] v0; assign v0[12:0] = model_inp[12:0]; // 15.0
    wire [11:0] v1; assign v1[11:0] = model_inp[24:13]; // 15.0
    wire [31:0] v2; assign v2[31:0] = model_inp[56:25]; // 15.0
    wire [12:0] v3; assign v3[12:0] = model_inp[69:57]; // 15.0
    wire [12:0] v4; assign v4[12:0] = model_inp[82:70]; // 15.0
    wire [14:0] v5; assign v5[14:0] = model_inp[97:83]; // 15.0
    wire [14:0] v6; assign v6[14:0] = model_inp[112:98]; // 15.0
    wire [19:0] v7; assign v7[19:0] = model_inp[132:113]; // 15.0

    // verilator lint_on UNUSEDSIGNAL

    assign model_out[12:0] = v0[12:0];
    assign model_out[24:13] = v1[11:0];
    assign model_out[56:25] = v2[31:0];
    assign model_out[69:57] = v3[12:0];
    assign model_out[82:70] = v4[12:0];
    assign model_out[97:83] = v5[14:0];
    assign model_out[112:98] = v6[14:0];
    assign model_out[132:113] = v7[19:0];

endmodule
