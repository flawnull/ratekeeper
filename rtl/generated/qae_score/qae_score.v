`timescale 1 ns / 1 ps

module qae_score (
    input clk,
    input [246:0] model_inp,
    output reg [23:0] model_out
);

    reg [246:0] stage0_inp;
    reg [370:0] stage1_inp;
    reg [718:0] stage2_inp;
    reg [335:0] stage3_inp;
    reg [366:0] stage4_inp;
    reg [290:0] stage5_inp;
    reg [120:0] stage6_inp;
    wire [370:0] stage0_out;
    wire [718:0] stage1_out;
    wire [335:0] stage2_out;
    wire [366:0] stage3_out;
    wire [290:0] stage4_out;
    wire [120:0] stage5_out;
    wire [23:0] stage6_out;

    qae_score_stage0 stage0 (.model_inp(stage0_inp), .model_out(stage0_out));
    qae_score_stage1 stage1 (.model_inp(stage1_inp), .model_out(stage1_out));
    qae_score_stage2 stage2 (.model_inp(stage2_inp), .model_out(stage2_out));
    qae_score_stage3 stage3 (.model_inp(stage3_inp), .model_out(stage3_out));
    qae_score_stage4 stage4 (.model_inp(stage4_inp), .model_out(stage4_out));
    qae_score_stage5 stage5 (.model_inp(stage5_inp), .model_out(stage5_out));
    qae_score_stage6 stage6 (.model_inp(stage6_inp), .model_out(stage6_out));

    always @(posedge clk) begin
        stage0_inp <= model_inp;
        stage1_inp <= stage0_out;
        stage2_inp <= stage1_out;
        stage3_inp <= stage2_out;
        stage4_inp <= stage3_out;
        stage5_inp <= stage4_out;
        stage6_inp <= stage5_out;
        model_out <= stage6_out;
    end
endmodule
