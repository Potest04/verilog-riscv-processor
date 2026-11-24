`timescale 1ns/1ps
module regfile_tb;
    reg clk=0,write=0;
    always #5 clk=~clk;
    reg [4:0] r1=0,r2=0,wr=0;
    reg [31:0] wd=0;
    wire [31:0] q1,q2,s1,s2;
    wire [16:0] p1,p2;
    reg [31:0] expected [0:31];
    integer i,j,k,checks=0;
    reg [31:0] rng=32'h00002af8;
    regfile dut(.clk(clk),.readReg1(r1),.readReg2(r2),.writeReg(wr),
        .writeData(wd),.write(write),.readData1(q1),.readData2(q2));
    regfile #(.DATAWIDTH(17)) narrow(.clk(clk),.readReg1(r1),.readReg2(r2),
        .writeReg(wr),.writeData(wd[16:0]),.write(write),.readData1(p1),.readData2(p2));
    regfile #(.BYPASS(0),.ZERO_REGISTER(1)) stored(.clk(clk),.readReg1(r1),.readReg2(r2),
        .writeReg(wr),.writeData(wd),.write(write),.readData1(s1),.readData2(s2));
    function [31:0] step;
        input [31:0] x;
        reg [31:0] y;
        begin y=x^(x<<13); y=y^(y>>17); step=y^(y<<5); end
    endfunction
    task check_ports;
        reg [31:0] e1,e2,t1,t2;
        begin
            e1=(write && r1==wr)?wd:expected[r1];
            e2=(write && r2==wr)?wd:expected[r2];
            t1=(r1==0)?0:expected[r1]; t2=(r2==0)?0:expected[r2];
            checks=checks+6;
            if(q1!==e1 || q2!==e2 || p1!==e1[16:0] || p2!==e2[16:0] || s1!==t1 || s2!==t2)
                $fatal(1,"regfile read/forward/parameter mismatch iteration %0d",i);
        end
    endtask
    initial begin
        for(i=0;i<32;i=i+1) expected[i]=0;
        // All addresses initialized, then write each address including 0 and 31.
        for(i=0;i<32;i=i+1) begin
            @(negedge clk); r1=i; r2=31-i; #1; check_ports;
        end
        for(i=0;i<32;i=i+1) begin
            @(negedge clk); wr=i; r1=i; r2=i; wd=32'h81234500+i; write=1;
            #1; check_ports; @(posedge clk); expected[wr]=wd;
            #1; check_ports;
        end
        for(i=0;i<1000;i=i+1) begin
            @(negedge clk); rng=step(rng); wr=rng[4:0]; r1=rng[9:5]; r2=rng[14:10];
            write=rng[15]; rng=step(rng); wd=rng;
            if(i%3==0) r1=wr;
            if(i%7==0) r2=wr;
            #1; check_ports;
            @(posedge clk); if(write) expected[wr]=wd;
            #1; check_ports;
        end
        @(negedge clk); write=0;
        for(j=0;j<32;j=j+1) for(k=0;k<32;k=k+1) begin
            r1=j;r2=k;#1;check_ports;
        end
        $display("PASS regfile_tb: %0d checks, all read pairs, 17/32-bit instances",checks); $finish;
    end
    initial begin #100000; $fatal(1,"regfile watchdog"); end
endmodule
