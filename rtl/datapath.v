`timescale 1ns/1ps
module datapath #(parameter [31:0] INITIAL_PC=32'h00400000)(
    input clk, rst, input [31:0] instr,
    input PCSrc, ALUSrc, RegWrite, MemToReg,
    input [3:0] ALUCtrl, input loadPC,
    output reg [31:0] PC, output Zero,
    output [31:0] dAddress, dWriteData,
    input [31:0] dReadData, output [31:0] WriteBackData);
    wire [31:0] readData1, readData2;
    wire [31:0] imm_i = {{20{instr[31]}}, instr[31:20]};
    wire [31:0] imm_s = {{20{instr[31]}}, instr[31:25], instr[11:7]};
    wire [31:0] imm_b = {{19{instr[31]}}, instr[31], instr[7],
                         instr[30:25], instr[11:8], 1'b0};
    wire [31:0] immediate = (instr[6:0] == 7'b0100011) ? imm_s : imm_i;
    wire [31:0] operand2 = ALUSrc ? immediate : readData2;
    // Stored reads avoid combinational writeback -> ALU -> writeback feedback.
    regfile #(.DATAWIDTH(32), .BYPASS(0), .ZERO_REGISTER(1)) rf(
        .clk(clk), .readReg1(instr[19:15]), .readReg2(instr[24:20]),
        .writeReg(instr[11:7]), .writeData(WriteBackData),
        .write(RegWrite && !rst), .readData1(readData1), .readData2(readData2));
    alu alu_inst(.op1(readData1), .op2(operand2), .alu_op(ALUCtrl),
                 .zero(Zero), .result(dAddress));
    assign dWriteData = readData2;
    assign WriteBackData = MemToReg ? dReadData : dAddress;
    always @(posedge clk) begin
        if (rst) PC <= INITIAL_PC;
        else if (loadPC) PC <= PCSrc ? PC + imm_b : PC + 32'd4;
    end
endmodule
