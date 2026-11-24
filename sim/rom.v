`timescale 1ns/1ps
// Replacement verification ROM; the course processor ROM was not supplied.
// Byte addresses, 32-bit hexadecimal words, registered output (one clock).
module rom #(parameter [31:0] BASE=32'h00400000,
             parameter WORDS=4096, parameter FILE="directed.data")(
    input clk, input [31:0] address, output reg [31:0] data);
    reg [31:0] memory [0:WORDS-1];
    integer i;
    initial begin
        data=32'h00000013;
        for(i=0;i<WORDS;i=i+1) memory[i]=32'h00000013;
        $readmemh(FILE,memory);
    end
    always @(posedge clk) begin
        if (address >= BASE && ((address-BASE)>>2) < WORDS && address[1:0]==0)
            data <= memory[(address-BASE)>>2];
        else data <= 32'h00000013;
    end
endmodule
