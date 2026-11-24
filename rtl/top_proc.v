`timescale 1ns/1ps
module top_proc #(parameter [31:0] INITIAL_PC=32'h00400000)(
    input clk, rst, input [31:0] instr, dReadData,
    output [31:0] PC, dAddress, dWriteData,
    output MemRead, MemWrite, output [31:0] WriteBackData);
    localparam [2:0] IF=0, ID=1, EX=2, MEM=3, WB=4;
    reg [2:0] state;
    reg [3:0] ALUCtrl;
    reg valid_alu;
    wire [6:0] opcode = instr[6:0];
    wire [2:0] funct3 = instr[14:12];
    wire [6:0] funct7 = instr[31:25];
    wire is_r = opcode == 7'h33;
    wire is_i = opcode == 7'h13;
    wire is_lw = opcode == 7'h03 && funct3 == 3'b010;
    wire is_sw = opcode == 7'h23 && funct3 == 3'b010;
    wire is_beq = opcode == 7'h63 && funct3 == 3'b000;
    wire ALUSrc = is_i || is_lw || is_sw;
    wire MemToReg = is_lw;
    wire Zero;
    wire PCSrc = is_beq && Zero;
    wire loadPC = !rst && state == WB;
    wire RegWrite = !rst && state == WB && (valid_alu || is_lw);
    assign MemRead = !rst && state == MEM && is_lw;
    assign MemWrite = !rst && state == MEM && is_sw;
    always @(posedge clk) begin
        if (rst) state <= IF;
        else case (state)
            IF: state <= ID;
            ID: state <= EX;
            EX: state <= MEM;
            MEM: state <= WB;
            WB: state <= IF;
            default: state <= IF;
        endcase
    end
    always @* begin
        ALUCtrl = 4'b0010;
        valid_alu = 1'b0;
        if (is_beq) ALUCtrl = 4'b0110;
        if (is_r || is_i) begin
            valid_alu = 1'b1;
            case (funct3)
                3'b000: begin
                    if (is_i || funct7 == 7'h00) ALUCtrl = 4'b0010;
                    else if (funct7 == 7'h20) ALUCtrl = 4'b0110;
                    else valid_alu = 1'b0;
                end
                3'b001: begin ALUCtrl = 4'b1001;
                    if (funct7 != 0) valid_alu = 1'b0; end
                3'b010: begin ALUCtrl = 4'b0100;
                    if (is_r && funct7 != 0) valid_alu = 1'b0; end
                3'b100: begin ALUCtrl = 4'b0101;
                    if (is_r && funct7 != 0) valid_alu = 1'b0; end
                3'b101: begin
                    if (funct7 == 0) ALUCtrl = 4'b1000;
                    else if (funct7 == 7'h20) ALUCtrl = 4'b1010;
                    else valid_alu = 1'b0;
                end
                3'b110: begin ALUCtrl = 4'b0001;
                    if (is_r && funct7 != 0) valid_alu = 1'b0; end
                3'b111: begin ALUCtrl = 4'b0000;
                    if (is_r && funct7 != 0) valid_alu = 1'b0; end
                default: valid_alu = 1'b0;
            endcase
        end
    end
    datapath #(.INITIAL_PC(INITIAL_PC)) dp(
        .clk(clk), .rst(rst), .instr(instr), .PCSrc(PCSrc), .ALUSrc(ALUSrc),
        .RegWrite(RegWrite), .MemToReg(MemToReg), .ALUCtrl(ALUCtrl),
        .loadPC(loadPC), .PC(PC), .Zero(Zero), .dAddress(dAddress),
        .dWriteData(dWriteData), .dReadData(dReadData), .WriteBackData(WriteBackData));
endmodule
