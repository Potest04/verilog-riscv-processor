`timescale 1ns/1ps
module regfile #(
    parameter DATAWIDTH=32,
    parameter BYPASS=1,
    parameter ZERO_REGISTER=0
)(input clk, input [4:0] readReg1, readReg2, writeReg,
  input [DATAWIDTH-1:0] writeData, input write,
  output reg [DATAWIDTH-1:0] readData1, readData2);
    reg [DATAWIDTH-1:0] registers [0:31];
    integer i;
    initial begin
        for (i=0; i<32; i=i+1) registers[i] = {DATAWIDTH{1'b0}};
    end
    always @(posedge clk) begin
        if (write && (!ZERO_REGISTER || writeReg != 0))
            registers[writeReg] <= writeData;
    end
    always @* begin
        readData1 = registers[readReg1];
        readData2 = registers[readReg2];
        if (BYPASS && write) begin
            if (readReg1 == writeReg) readData1 = writeData;
            if (readReg2 == writeReg) readData2 = writeData;
        end
        if (ZERO_REGISTER && readReg1 == 0) readData1 = {DATAWIDTH{1'b0}};
        if (ZERO_REGISTER && readReg2 == 0) readData2 = {DATAWIDTH{1'b0}};
    end
endmodule
