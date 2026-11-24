`timescale 1ns/1ps
module calc(input clk, btnc, btnl, btnu, btnr, btnd,
            input [15:0] sw, output [15:0] led);
    reg [15:0] accumulator;
    wire [3:0] alu_op;
    wire [31:0] result;
    wire zero;
    calc_enc enc(.btnl(btnl), .btnc(btnc), .btnr(btnr), .alu_op(alu_op));
    alu alu_inst(.op1({{16{accumulator[15]}},accumulator}),
        .op2({{16{sw[15]}},sw}), .alu_op(alu_op), .result(result), .zero(zero));
    always @(posedge clk) begin
        if (btnu) accumulator <= 16'b0;
        else if (btnd) accumulator <= result[15:0];
    end
    assign led = accumulator;
endmodule
