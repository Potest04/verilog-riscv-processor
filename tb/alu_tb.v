`timescale 1ns/1ps
module alu_tb;
    reg [31:0] a,b;
    reg [3:0] op;
    wire [31:0] result;
    wire zero;
    integer fd,rc,count,i,checks=0;
    reg [31:0] expected, expected_zero;
    alu dut(.op1(a),.op2(b),.alu_op(op),.result(result),.zero(zero));
    initial begin
        fd=$fopen("alu.golden","r");
        if(!fd) $fatal(1,"Missing ALU vectors");
        rc=$fscanf(fd,"%d",count);
        if(rc!=1 || count<1) $fatal(1,"Bad ALU vector count");
        for(i=0;i<count;i=i+1) begin
            rc=$fscanf(fd,"%h %h %h %h %h",a,b,op,expected,expected_zero);
            if(rc!=5) $fatal(1,"Malformed ALU vector %0d",i);
            #1;
            if(result !== expected || zero !== expected_zero[0])
                $fatal(1,"ALU vector %0d: a=%h b=%h op=%h result=%h expected=%h zero=%b",i,a,b,op,result,expected,zero);
            checks=checks+2;
        end
        $fclose(fd);
        $display("PASS alu_tb: %0d vectors, %0d checks",count,checks); $finish;
    end
    initial begin #1000000; $fatal(1,"ALU watchdog"); end
endmodule
