`timescale 1ns/1ps
module reset_tb;
    reg clk=0,rst=1;
    always #5 clk=~clk;
    reg [31:0] instr=32'h07b00093; // addi x1,x0,123
    wire [31:0] PC,addr,wd,rd,wb;
    wire mr,mw;
    reg [31:0] saved [0:31];
    reg [31:0] savedmem, savedpc;
    integer kind,stage,j,checks=0;
    top_proc #(.INITIAL_PC(32'h12340000)) dut(.clk(clk),.rst(rst),.instr(instr),
        .dReadData(rd),.PC(PC),.dAddress(addr),.dWriteData(wd),
        .MemRead(mr),.MemWrite(mw),.WriteBackData(wb));
    ram dmem(.clk(clk),.MemRead(mr),.MemWrite(mw),.address(addr),.writeData(wd),.readData(rd));
    initial begin
        repeat(2) @(posedge clk);
        @(negedge clk);rst=0;
        repeat(5) @(posedge clk);
        #1;
        if(dut.dp.rf.registers[1]!==32'd123) $fatal(1,"reset test seed failed");
        for(kind=0;kind<3;kind=kind+1) for(stage=0;stage<5;stage=stage+1) begin
            @(negedge clk);rst=1;
            @(posedge clk);#1;
            @(negedge clk);
            case(kind)
                0:instr=32'h00108093; // addi x1,x1,1
                1:instr=32'h00002103; // lw x2,0(x0)
                2:instr=32'h00102023; // sw x1,0(x0)
            endcase
            rst=0;
            repeat(stage) @(posedge clk);
            if(stage>0) @(negedge clk); else #1;
            checks=checks+1;
            if(dut.state!==stage[2:0]) $fatal(1,"reset stimulus stage mismatch");
            for(j=0;j<32;j=j+1) saved[j]=dut.dp.rf.registers[j];
            savedmem=dmem.memory[0];savedpc=PC;
            rst=1;#1;
            checks=checks+2;
            if(mr!==0 || mw!==0 || dut.RegWrite!==0 || dut.loadPC!==0)
                $fatal(1,"reset did not suppress active controls kind=%0d stage=%0d",kind,stage);
            if(PC!==savedpc) $fatal(1,"PC reset was not synchronous");
            @(posedge clk);#1;
            checks=checks+34;
            if(PC!==32'h12340000 || dut.state!==0) $fatal(1,"reset state/PC mismatch");
            for(j=0;j<32;j=j+1)
                if(dut.dp.rf.registers[j]!==saved[j]) $fatal(1,"register written during reset");
            if(dmem.memory[0]!==savedmem) $fatal(1,"memory written during reset");
        end
        $display("PASS reset_tb: %0d checks; ALU/LW/SW interrupted in all five states",checks);$finish;
    end
    initial begin #10000;$fatal(1,"reset watchdog");end
endmodule
