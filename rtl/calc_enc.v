`timescale 1ns/1ps
module calc_enc(input btnl, btnc, btnr, output [3:0] alu_op);
    wire nc, nl, nr, a, b, c, d, e, f, g, h, j;
    not (nc, btnc), (nl, btnl), (nr, btnr);
    and (a, nc, btnr), (b, btnl, btnr);
    or  (alu_op[0], a, b);
    and (c, nl, btnc), (d, btnc, nr);
    or  (alu_op[1], c, d);
    and (e, btnc, btnr), (f, btnl, nc), (g, f, nr);
    or  (alu_op[2], e, g);
    and (h, btnl, nc), (j, h, btnr);
    wire k, m;
    and (k, btnl, btnc), (m, k, nr);
    or  (alu_op[3], j, m);
endmodule
