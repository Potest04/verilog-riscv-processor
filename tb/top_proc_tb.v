`timescale 1ns/1ps
module top_proc_tb;
    parameter [31:0] BASE=32'h00400000;
    reg clk=0, rst=1;
    always #5 clk=~clk;
    wire [31:0] instr, dReadData, PC, dAddress, dWriteData, WriteBackData;
    wire MemRead, MemWrite;
    reg preload=1;
    top_proc #(.INITIAL_PC(BASE)) dut(.clk(clk),.rst(rst),
        .instr(preload ? 32'h00000013 : instr),.dReadData(dReadData),
        .PC(PC),.dAddress(dAddress),.dWriteData(dWriteData),
        .MemRead(MemRead),.MemWrite(MemWrite),.WriteBackData(WriteBackData));
    rom #(.BASE(BASE)) imem(.clk(clk),.address(PC),.data(instr));
    ram dmem(.clk(clk),.MemRead(MemRead),.MemWrite(MemWrite),
        .address(dAddress),.writeData(dWriteData),.readData(dReadData));
    reg [31:0] expv [0:46];
    reg [31:0] prevregs [0:31];
    reg [31:0] shadowmem [0:4095];
    integer fd, rc, count, n, phase, j, k, csv, checks=0;
    task check32;
        input [31:0] actual, expected;
        input [255:0] label;
        begin
            checks=checks+1;
            if(actual !== expected)
                $fatal(1,"%0s instruction=%0d phase=%0d PC=%h actual=%h expected=%h",
                       label,n,phase,PC,actual,expected);
        end
    endtask
    initial begin
        $dumpfile("top_proc.vcd"); $dumpvars(0,dut);
        fd=$fopen("directed.golden","r");
        if(!fd) $fatal(1,"Cannot open golden trace");
        rc=$fscanf(fd,"%d",count);
        if(rc!=1 || count<1) $fatal(1,"Bad golden count");
        csv=$fopen("cycles.csv","w");
        $fdisplay(csv,"time_ns,instruction,phase,pc,instr,address,write_data,writeback,memread,memwrite,regwrite,loadpc");
        for(j=0;j<32;j=j+1) prevregs[j]=0;
        for(j=0;j<4096;j=j+1) shadowmem[j]=0;
        // Interrupt execution at each stage; synchronous reset wins at every edge.
        repeat(2) @(posedge clk);
        #1; check32(PC,BASE,"reset PC"); check32(dut.state,0,"reset IF");
        for(k=0;k<5;k=k+1) begin
            @(negedge clk); rst=0;
            repeat(k) @(posedge clk);
            if(k>0) @(negedge clk); else #1;
            check32(dut.state,k,"reset test stage");
            rst=1;
            #1; check32(MemRead|MemWrite|dut.RegWrite|dut.loadPC,0,"reset side effects");
            @(posedge clk); #1;
            check32(PC,BASE,"reset restart"); check32(dut.state,0,"reset state");
        end
        @(negedge clk); rst=0; preload=0;
        for(n=0;n<count;n=n+1) begin
            for(j=0;j<47;j=j+1) begin
                rc=$fscanf(fd,"%h",expv[j]);
                if(rc!=1) $fatal(1,"Truncated golden trace at instruction %0d field %0d",n,j);
            end
            for(phase=0;phase<5;phase=phase+1) begin
                #1;
                check32(PC,expv[0],"PC held until WB");
                check32(dut.state,phase,"five-state sequence");
                check32(MemRead,(phase==3)?expv[8]:0,"MemRead stage");
                check32(MemWrite,(phase==3)?expv[9]:0,"MemWrite stage");
                check32(dut.RegWrite,(phase==4)?expv[3]:0,"RegWrite stage");
                check32(dut.loadPC,phase==4,"loadPC stage");
                for(j=0;j<32;j=j+1)
                    check32(dut.dp.rf.registers[j],prevregs[j],"no early register writes");
                if(phase>=1) begin
                    check32(instr,expv[1],"registered ROM instruction");
                    check32(dut.ALUSrc,expv[10],"ALUSrc");
                    check32(dut.MemToReg,expv[11],"MemToReg");
                    if(expv[14]) begin
                        check32(dut.ALUCtrl,expv[12],"ALU decode");
                        check32(dAddress,expv[6],"ALU/address");
                        check32(dWriteData,expv[7],"store operand");
                        check32(dut.Zero,expv[13],"Zero");
                    end
                    if(phase==4 && expv[3]) check32(WriteBackData,expv[5],"writeback");
                end
                $fdisplay(csv,"%0d,%0d,%0d,%08h,%08h,%08h,%08h,%08h,%0d,%0d,%0d,%0d",
                    $time,n,phase,PC,instr,dAddress,dWriteData,WriteBackData,
                    MemRead,MemWrite,dut.RegWrite,dut.loadPC);
                @(posedge clk); #1;
                if(phase==3 && expv[9]) shadowmem[expv[6]>>2]=expv[7];
                if(phase==4) begin
                    check32(PC,expv[2],"retired PC / branch target");
                    for(j=0;j<32;j=j+1) prevregs[j]=expv[15+j];
                end else check32(PC,expv[0],"PC after non-WB edge");
                for(j=0;j<32;j=j+1)
                    check32(dut.dp.rf.registers[j],prevregs[j],"register scoreboard");
                // Check every word after each memory commit, and after WB.
                if(phase==3 || phase==4)
                    for(j=0;j<4096;j=j+1)
                        check32(dmem.memory[j],shadowmem[j],"memory scoreboard");
                @(negedge clk);
            end
        end
        $fclose(fd); $fclose(csv);
        $display("PASS top_proc_tb: %0d retirements, %0d checked values, BASE=%h",count,checks,BASE);
        $finish;
    end
    initial begin #1000000; $fatal(1,"Watchdog: processor test did not finish"); end
endmodule

module top_proc_relocated_tb;
    top_proc_tb #(.BASE(32'h00001000)) bench();
endmodule
