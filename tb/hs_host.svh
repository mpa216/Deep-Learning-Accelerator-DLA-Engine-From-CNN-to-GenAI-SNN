// ============================================================================
// hs_host.svh -- behavioural Mode B host (an FPGA with ODDR outputs), included
// INSIDE a testbench module.  The enclosing module must declare
//     reg  lsclk_p, lsclk_n, lmosi_p, lmosi_n, lcsn_p, lcsn_n;   // LVDS pair drivers
//     wire MISO_OUT, wb_done_OUT;                                 // chip outputs
//
// Link (rtl/hs_link.v): lane 0 = LCLK (forwarded clock), lane 1 = DATA (DDR),
// lane 2 = FRAME_N.  The host launches every data / frame bit a quarter LCLK
// period after an LCLK edge, so each bit is centred on the edge that samples it
// (bit 2i on rising edge i, bit 2i+1 on the falling edge after it; FRAME_N on
// rising edges).  Optional uniform edge jitter on the clock and on every data
// transition.  MISO is sampled hs_sdly after each host LCLK rising edge (the
// trained phase of a real host); every response byte = start bit + 8 bits MSB first.
// ============================================================================
real    hs_T     = 10.0;    // LCLK period in ns: 10 = 100 MHz = 200 Mb/s, 20 = 50 MHz = 100 Mb/s
real    hs_jit   = 0.0;     // +- uniform jitter on every clock edge and data transition (ns)
real    hs_sdly  = 8.5;     // MISO sample point after the host's LCLK rising edge (< hs_T)
reg     hs_run   = 1'b0;    // LCLK running
reg     hs_lclk  = 1'b0;
integer hs_frames = 0, hs_tx_bits = 0;

function real hs_rj(input integer dummy);
    integer u;                              // signed: ($urandom % 2001) - 1000 alone is unsigned
    begin
        u = $urandom % 2001;
        hs_rj = (hs_jit == 0.0) ? 0.0 : ((u - 1000) / 1000.0) * hs_jit;
    end
endfunction

// ---- LCLK generator: stops only while low ----
always begin
    if (hs_run || hs_lclk) begin
        #(hs_T / 2.0 + hs_rj(0));
        if (hs_run || hs_lclk) begin
            hs_lclk = ~hs_lclk;
            lsclk_p = hs_lclk; lsclk_n = ~hs_lclk;
        end
    end else
        #(1.0);
end

task automatic hs_lanes_idle;           // DATA low, FRAME_N high, LCLK low
    begin
        lsclk_p = 1'b0; lsclk_n = 1'b1;
        lmosi_p = 1'b0; lmosi_n = 1'b1;
        lcsn_p  = 1'b1; lcsn_n  = 1'b0;
    end
endtask

task automatic hs_lclk_start(input real period);
    begin
        hs_T = period;
        hs_run = 1'b1;
        repeat (16) @(posedge hs_lclk);  // >= 8 idle periods before the first frame (link reset release)
    end
endtask

task automatic hs_lclk_stop;
    begin
        repeat (8) @(posedge hs_lclk);   // >= 4 idle periods after the last frame
        hs_run = 1'b0;
        @(negedge hs_lclk);
        #(hs_T);
    end
endtask

function [7:0] hs_crc8(input [7:0] c, input [7:0] d);
    integer i;
    reg [7:0] x;
    begin
        x = c ^ d;
        for (i = 0; i < 8; i = i + 1)
            x = x[7] ? ((x << 1) ^ 8'h07) : (x << 1);
        hs_crc8 = x;
    end
endfunction

// ---- frame buffer and transmitter ----
reg [7:0] hs_fb [0:4095];
integer   hs_fl = 0;
reg [7:0] hs_pl [0:4095];               // payload staging for hs_wr
reg       hs_bad_crc = 1'b0;            // test hook: send the next frame with a wrong CRC

task automatic hs_send;                  // hs_fb[0 .. hs_fl-1] as one frame
    integer i, b;
    reg [7:0] by;
    begin
        for (i = 0; i < hs_fl; i = i + 1) begin
            by = hs_fb[i];
            for (b = 7; b >= 1; b = b - 2) begin
                @(negedge hs_lclk); #(hs_T / 4.0 + hs_rj(0));
                lmosi_p = by[b];   lmosi_n = ~by[b];
                lcsn_p  = 1'b0;    lcsn_n  = 1'b1;          // FRAME_N low
                @(posedge hs_lclk); #(hs_T / 4.0 + hs_rj(0));
                lmosi_p = by[b-1]; lmosi_n = ~by[b-1];
            end
        end
        @(negedge hs_lclk); #(hs_T / 4.0 + hs_rj(0));
        lcsn_p = 1'b1; lcsn_n = 1'b0;                       // FRAME_N high
        lmosi_p = 1'b0; lmosi_n = 1'b1;
        repeat (6) @(posedge hs_lclk);                      // >= 4 idle periods (end token)
        hs_frames  = hs_frames + 1;
        hs_tx_bits = hs_tx_bits + 8 * hs_fl;
    end
endtask

task automatic hs_hdr(input [3:0] cmd, input stride4, input [9:0] addr, input [15:0] len_m1);
    begin
        hs_fb[0] = {cmd, stride4, 1'b0, addr[9:8]};
        hs_fb[1] = addr[7:0];
        hs_fb[2] = len_m1[15:8];
        hs_fb[3] = len_m1[7:0];
        hs_fl    = 4;
    end
endtask

task automatic hs_crc_append;
    integer i;
    reg [7:0] c;
    begin
        c = 8'd0;
        for (i = 0; i < hs_fl; i = i + 1) c = hs_crc8(c, hs_fb[i]);
        hs_fb[hs_fl] = hs_bad_crc ? ~c : c;
        hs_fl = hs_fl + 1;
        hs_bad_crc = 1'b0;
    end
endtask

// ---- MISO receiver ----
reg       hs_strig = 1'b0;
reg [7:0] hs_rb [0:255];
integer   hs_rn = 0, hs_rcnt = 0, hs_rx_bits = 0;
reg       hs_rbusy = 1'b0, hs_listen = 1'b0;
reg [7:0] hs_rsh;

always @(posedge hs_lclk) hs_strig <= #(hs_sdly) ~hs_strig;

always @(hs_strig) if (hs_listen) begin
    hs_rx_bits = hs_rx_bits + 1;
    if (!hs_rbusy) begin
        if (MISO_OUT === 1'b1) begin hs_rbusy = 1'b1; hs_rcnt = 0; end
    end else begin
        hs_rsh  = {hs_rsh[6:0], (MISO_OUT === 1'b1)};
        hs_rcnt = hs_rcnt + 1;
        if (hs_rcnt == 8) begin
            if (hs_rn < 256) hs_rb[hs_rn] = hs_rsh;
            hs_rn    = hs_rn + 1;
            hs_rbusy = 1'b0;
        end
    end
end

reg [23:0] hs_words [0:15];

task automatic hs_get_resp(input integer nwords, output reg ok);   // nwords x 3 bytes + CRC
    integer i, guard;
    reg [7:0] c;
    begin
        guard = 0;
        while (hs_rn < 3 * nwords + 1 && guard < 20000) begin @(posedge hs_lclk); guard = guard + 1; end
        c = 8'd0;
        for (i = 0; i < 3 * nwords; i = i + 1) c = hs_crc8(c, hs_rb[i]);
        ok = (hs_rn == 3 * nwords + 1) && (c == hs_rb[3 * nwords]);
        for (i = 0; i < nwords; i = i + 1)
            hs_words[i] = {hs_rb[3*i], hs_rb[3*i+1], hs_rb[3*i+2]};
        hs_listen = 1'b0;
        repeat (4) @(posedge hs_lclk);
    end
endtask

// ---- operations ----
task automatic hs_wr(input sel_b, input [9:0] addr, input integer n, input stride4);  // payload in hs_pl
    integer i;
    begin
        hs_hdr(sel_b ? 4'h2 : 4'h1, stride4, addr, n - 1);
        for (i = 0; i < n; i = i + 1) hs_fb[4 + i] = hs_pl[i];
        hs_fl = 4 + n;
        hs_crc_append();
        hs_send();
    end
endtask

task automatic hs_start;
    begin hs_hdr(4'h3, 1'b0, 10'd0, 16'd0); hs_crc_append(); hs_send(); end
endtask

task automatic hs_clr;
    begin hs_hdr(4'h6, 1'b0, 10'd0, 16'd0); hs_crc_append(); hs_send(); end
endtask

task automatic hs_rdc(input [3:0] addr, input integer nwords, output reg ok);
    begin
        hs_rn = 0; hs_rbusy = 1'b0; hs_listen = 1'b1;
        hs_hdr(4'h4, 1'b0, {6'd0, addr}, nwords - 1); hs_crc_append(); hs_send();
        hs_get_resp(nwords, ok);
    end
endtask

task automatic hs_rdst(output reg ok);
    begin
        hs_rn = 0; hs_rbusy = 1'b0; hs_listen = 1'b1;
        hs_hdr(4'h5, 1'b0, 10'd0, 16'd3); hs_crc_append(); hs_send();
        hs_get_resp(4, ok);
    end
endtask

task automatic hs_wait_tile;             // START was sent: wb_done falls, then rises again
    begin
        wait (wb_done_OUT === 1'b0);
        wait (wb_done_OUT === 1'b1);
    end
endtask
