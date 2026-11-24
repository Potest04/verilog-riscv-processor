`timescale 1ns/1ps
module calc_tb;
    reg clk=0,btnc=0,btnl=0,btnu=1,btnr=0,btnd=0;
    reg [15:0] sw=0;
    wire [15:0] led;
    wire [3:0] code;
    reg [3:0] codes [0:7];
    integer i,checks=0,csv;
    calc dut(.clk(clk),.btnc(btnc),.btnl(btnl),.btnu(btnu),.btnr(btnr),.btnd(btnd),.sw(sw),.led(led));
    calc_enc enc(.btnl(btnl),.btnc(btnc),.btnr(btnr),.alu_op(code));
    always #5 clk=~clk;
    task expect_led;
        input [15:0] value;
        begin checks=checks+1;
            if(led!==value) $fatal(1,"calculator led=%h expected=%h",led,value);
        end
    endtask
    task operation;
        input [2:0] buttons;
        input [15:0] switches,value;
        reg [15:0] old;
        begin
            @(negedge clk); old=led; {btnl,btnc,btnr}=buttons; sw=switches; btnd=0;
            #1; expect_led(old);
            @(posedge clk); #1; expect_led(old); // hold without enable
            @(negedge clk); btnd=1;
            #1; expect_led(old); // synchronous update only
            @(posedge clk); #1; expect_led(value);
            $fdisplay(csv,"%0d,%03b,%04h,%04h",$time,buttons,switches,led);
            @(negedge clk); btnd=0;
        end
    endtask
    initial begin
        $dumpfile("calc.vcd"); $dumpvars(0,calc_tb.dut);
        csv=$fopen("calculator.csv","w");
        $fdisplay(csv,"time_ns,buttons,switches,accumulator");
        codes[0]=0;codes[1]=1;codes[2]=2;codes[3]=6;
        codes[4]=4;codes[5]=9;codes[6]=10;codes[7]=5;
        @(posedge clk); #1; expect_led(0);
        @(negedge clk); btnu=0;
        for(i=0;i<8;i=i+1) begin
            {btnl,btnc,btnr}=i;#1;checks=checks+1;
            if(code!==codes[i]) $fatal(1,"structural encoder buttons=%b code=%h expected=%h",i,code,codes[i]);
        end
        operation(3'b010,16'h354a,16'h354a);
        operation(3'b011,16'h1234,16'h2316);
        operation(3'b001,16'h1001,16'h3317);
        operation(3'b000,16'hf0f0,16'h3010);
        operation(3'b111,16'h1fa2,16'h2fb2);
        operation(3'b010,16'h6aa2,16'h9a54);
        operation(3'b101,16'h0004,16'ha540);
        operation(3'b110,16'h0001,16'hd2a0);
        operation(3'b100,16'h46ff,16'h0001);
        // reset priority, sign extension, modulo result and shift amount mask
        @(negedge clk);btnu=1;btnd=1; #1;expect_led(1);
        @(posedge clk);#1;expect_led(0);
        @(negedge clk);btnu=0;btnd=0;
        operation(3'b010,16'hffff,16'hffff);
        operation(3'b110,16'h0020,16'hffff);
        operation(3'b010,16'h0001,16'h0000);
        $fclose(csv);
        $display("PASS calc_tb: %0d checks including complete PDF sequence",checks);$finish;
    end
    initial begin #10000;$fatal(1,"calculator watchdog");end
endmodule
