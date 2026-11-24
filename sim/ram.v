`timescale 1ns/1ps
// Replacement verification RAM. Read output holds from MEM through WB.
module ram #(parameter WORDS=4096)(
    input clk, MemRead, MemWrite, input [31:0] address, writeData,
    output reg [31:0] readData);
    reg [31:0] memory [0:WORDS-1];
    integer i;
    initial begin
        readData=0;
        for(i=0;i<WORDS;i=i+1) memory[i]=0;
    end
    always @(posedge clk) begin
        if (MemRead || MemWrite) begin
            if (address[1:0]!=0 || (address>>2)>=WORDS)
                $fatal(1,"RAM access outside aligned memory: %h",address);
            if (MemWrite) memory[address>>2] <= writeData;
            if (MemRead) readData <= memory[address>>2];
        end
    end
endmodule
