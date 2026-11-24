`timescale 1ns/1ps
module datapath_tb;
    reg clk=0,rst=1,PCSrc=0,ALUSrc=1,RegWrite=0,MemToReg=0,loadPC=0;
    always #5 clk=~clk;
    reg [31:0] instr=0,dReadData=0;
    reg [3:0] ALUCtrl=2;
    wire [31:0] PC,dAddress,dWriteData,WriteBackData;
    wire Zero;
    integer checks=0;
    datapath #(.INITIAL_PC(32'h100)) dut(.clk(clk),.rst(rst),.instr(instr),
        .PCSrc(PCSrc),.ALUSrc(ALUSrc),.RegWrite(RegWrite),.MemToReg(MemToReg),
        .ALUCtrl(ALUCtrl),.loadPC(loadPC),.PC(PC),.Zero(Zero),
        .dAddress(dAddress),.dWriteData(dWriteData),.dReadData(dReadData),.WriteBackData(WriteBackData));
    task eq;
        input [31:0] actual,expected;
        begin checks=checks+1;if(actual!==expected)
            $fatal(1,"datapath actual=%h expected=%h check=%0d",actual,expected,checks);
        end
    endtask
    initial begin
        @(posedge clk);#1;eq(PC,32'h100);
        @(negedge clk);rst=0;instr=32'h80000093;RegWrite=1; // addi x1,x0,-2048
        #1;eq(dAddress,32'hfffff800);
        @(posedge clk);#1;eq(dut.rf.registers[1],32'hfffff800);eq(PC,32'h100);
        @(negedge clk);RegWrite=0;instr=32'h7ff08113; // addi x2,x1,2047
        #1;eq(dAddress,32'hffffffff);
        @(negedge clk);instr=32'h8000a023; // sw x0,-2048(x1)
        #1;eq(dAddress,32'hfffff000);eq(dWriteData,0);
        @(negedge clk);MemToReg=1;dReadData=32'hdeadbeef;RegWrite=1;instr=32'h00002103;
        #1;eq(WriteBackData,32'hdeadbeef);
        @(posedge clk);#1;eq(dut.rf.registers[2],32'hdeadbeef);
        @(negedge clk);RegWrite=0;MemToReg=0;ALUSrc=0;ALUCtrl=6;instr=32'h001080b3;
        #1;eq(dAddress,0);eq(Zero,1);eq(dWriteData,32'hfffff800);
        // PC hold, sequential increment, and B immediate signed endpoints.
        @(posedge clk);#1;eq(PC,32'h100);
        @(negedge clk);loadPC=1;
        @(posedge clk);#1;eq(PC,32'h104);
        @(negedge clk);PCSrc=1;instr=32'h80000063; // BEQ offset -4096
        @(posedge clk);#1;eq(PC,32'hfffff104);
        @(negedge clk);instr=32'h7e000fe3; // BEQ offset +4094
        @(posedge clk);#1;eq(PC,32'h00000102);
        @(negedge clk);rst=1;RegWrite=1;MemToReg=1;dReadData=123;instr=32'h00000113;
        #1;eq(PC,32'h102);
        @(posedge clk);#1;eq(PC,32'h100);eq(dut.rf.registers[2],32'hdeadbeef);
        $display("PASS datapath_tb: %0d checks; controls, immediates, PC hold/reset",checks);$finish;
    end
    initial begin #10000;$fatal(1,"datapath watchdog");end
endmodule
