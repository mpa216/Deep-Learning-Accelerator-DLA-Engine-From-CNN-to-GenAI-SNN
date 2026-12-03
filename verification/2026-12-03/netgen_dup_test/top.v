module top (a, y, VDD, VSS);
  input a; output y; inout VDD; inout VSS;
  wire w;
  inv1 u1 (.A(a), .Y(w), .VDD(VDD), .VSS(VSS));
  inv1 u2 (.A(w), .Y(y), .VDD(VDD), .VSS(VSS));
endmodule
