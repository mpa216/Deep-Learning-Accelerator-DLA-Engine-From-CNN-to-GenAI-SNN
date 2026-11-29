#!/usr/bin/env python3
"""make_4col_tb.py -- a chip-level test that uses ALL FOUR B columns and reads ALL 16 C words.

Every existing pad-level and gate-level test (d3004n4 fixture) writes B only at addr = k*N (column 0) and reads C only at
row*N, so B SRAM columns 1-3, 12 of the 16 PEs and 12 of the 16 C words are never exercised through the pads or at gate
level. This writes (from the worktree root):
  verification/2026-11-28/tb/d3004n4x4_b.memh         four B columns, b4[col*K + k] (col 0 = the d3004n4 input,
                                                        col 1 = +127/-128 alternating, col 2 = seeded pseudo-random,
                                                        col 3 = col 0 reversed and negated)
  verification/2026-11-28/tb/d3004n4x4_expected.memh  16 raw accumulators exp16[row*N + col] = sum_k W[row][k] * B[k][col]
  verification/2026-11-28/tb/dla_engine_chip_4col_tb.sv
       = tb/dla_engine_chip_lvds_tb.sv (CMOS -> LVDS -> CMOS on one chip, link-switch and pad-pull checks, -DGLS aware)
         with the B load widened to four columns and the read-back to 16 words; every edit is an exact, asserted
         text substitution, so the rest of the reference testbench is unchanged.
Self-check: column 0 + the d3004n4 bias must equal the existing d3004n4 goldens (-34139 / 59877 / -36996 / -23021).
"""
import os

N, K = 4, 256
OUT = "verification/2026-11-28/tb"
os.makedirs(OUT, exist_ok=True)


def s8(h):
    v = int(h, 16)
    return v - 256 if v > 127 else v


def rd(path):
    return [ln.strip() for ln in open(path) if ln.strip() and not ln.startswith("//")]


W = [s8(h) for h in rd("tb/data/d3004n4_weights.memh")]          # W[row*K + k]
x0 = [s8(h) for h in rd("tb/data/d3004n4_input.memh")]
bias = [s8(h) for h in rd("tb/data/d3004n4_bias.memh")]
gold = [int(h, 16) - (1 << 24) if int(h, 16) >= (1 << 23) else int(h, 16) for h in rd("tb/data/d3004n4_expected.memh")]
assert len(W) == N * K and len(x0) == K and len(bias) == N and len(gold) == N

seed = 20261128
def lcg():
    global seed
    seed = (1103515245 * seed + 12345) % (1 << 31)
    return (seed >> 8) % 256 - 128

cols = [x0,
        [127 if k % 2 == 0 else -128 for k in range(K)],
        [lcg() for _ in range(K)],
        [min(127, -x0[K - 1 - k]) for k in range(K)]]
exp16 = [sum(W[r * K + k] * cols[c][k] for k in range(K)) for r in range(N) for c in range(N)]
for r in range(N):                                            # self-check against the signed-off d3004n4 goldens
    assert exp16[r * N] + bias[r] == gold[r], (r, exp16[r * N] + bias[r], gold[r])
assert all(-(1 << 23) <= v < (1 << 23) for v in exp16)       # fits the 24-bit accumulator

with open(f"{OUT}/d3004n4x4_b.memh", "w") as f:
    for c in range(N):
        for k in range(K):
            f.write("%02x\n" % (cols[c][k] & 0xFF))
with open(f"{OUT}/d3004n4x4_expected.memh", "w") as f:
    for v in exp16:
        f.write("%06x\n" % (v & 0xFFFFFF))

src = open("tb/dla_engine_chip_lvds_tb.sv").read()
subs = [
    ("module dla_engine_chip_lvds_tb;", "module dla_engine_chip_4col_tb;"),
    ("    reg signed [23:0] expected_val [0:N-1];\n",
     "    reg signed [23:0] expected_val [0:N-1];\n"
     "    reg signed [7:0]  b4 [0:(N*K)-1];        // four B columns, b4[col*K + k]  (verification/2026-11-28)\n"
     "    reg signed [23:0] exp16 [0:(N*N)-1];     // raw accumulators exp16[row*N + col], no bias\n"),
    ("        integer row, k, src, mism;\n", "        integer row, k, src, mism, col;\n"),
    ("            for (k = 0; k < K; k = k + 1)\n                do_write(2'b01, k * N, input_vec[k]);\n",
     "            for (k = 0; k < K; k = k + 1)\n                for (col = 0; col < N; col = col + 1)\n"
     "                    do_write(2'b01, k * N + col, b4[col * K + k]);   // all four B columns\n"),
    ("""                do_read(row * N, result);
                bias_ext = {{16{bias[src][7]}}, bias[src]};
                result   = result + bias_ext;
                if (result !== expected_val[src]) begin
                    mism = mism + 1;
                    $display("  %s row %0d: got %0d expected %0d  MISMATCH", label, row, result, expected_val[src]);
                end else
                    $display("  %s row %0d: got %0d = expected %0d", label, row, result, expected_val[src]);
            end
            if (mism != 0) begin
                errors = errors + mism;
                $display("%s: FAIL (%0d of %0d rows)", label, mism, N);
            end else
                $display("%s: PASS (%0d rows bit-exact)", label, N);""",
     """                for (col = 0; col < N; col = col + 1) begin                  // all 16 C words
                    do_read(row * N + col, result);
                    if (result !== exp16[src * N + col]) begin
                        mism = mism + 1;
                        $display("  %s C[%0d][%0d]: got %0d expected %0d  MISMATCH", label, row, col, result, exp16[src * N + col]);
                    end else
                        $display("  %s C[%0d][%0d]: got %0d = expected %0d", label, row, col, result, exp16[src * N + col]);
                end
            end
            if (mism != 0) begin
                errors = errors + mism;
                $display("%s: FAIL (%0d of %0d words)", label, mism, N * N);
            end else
                $display("%s: PASS (%0d words bit-exact)", label, N * N);"""),
    ('        $readmemh("tb/data/d3004n4_expected.memh", expected_val);\n',
     '        $readmemh("tb/data/d3004n4_expected.memh", expected_val);\n'
     '        $readmemh("verification/2026-11-28/tb/d3004n4x4_b.memh", b4);\n'
     '        $readmemh("verification/2026-11-28/tb/d3004n4x4_expected.memh", exp16);\n'),
    ('$display("PASS: d3004n4 bit-exact over CMOS, LVDS and CMOS again;',
     '$display("PASS: all 16 C words (4 B columns x 4 A rows) bit-exact over CMOS, LVDS and CMOS again;'),
]
for old, new in subs:
    n = src.count(old)
    assert n == 1, f"substitution target found {n} times: {old[:60]!r}"
    src = src.replace(old, new)
hdr = ("// GENERATED by verification/2026-11-28/scripts/make_4col_tb.py from tb/dla_engine_chip_lvds_tb.sv: the same test with\n"
       "// all four B columns written and all 16 C words read back (raw accumulators, no bias).\n")
open(f"{OUT}/dla_engine_chip_4col_tb.sv", "w").write(hdr + src)
print("exp16 (row-major C[row][col]):", exp16)
print("self-check vs d3004n4 goldens: OK; files in", OUT)
