"""Golden assets for FOUR GAN images computed together (batch 4) on dla_engine_chip.

The chip's 4x4 array computes C = A x B with B holding FOUR input columns, so one
weight tile (4 neuron rows x 256) serves four images at once: column j of B is
image j's activation vector, column j of C is image j's four neuron sums.  Until
now every host program used only B column 0 (batch 1, 12 of 16 PEs idle).

The arithmetic per image is exactly scripts/gen_g300_int8_assets.py (imported
here, not copied): each image keeps its OWN latent scale and requantisation
constants, because the host requantises each C column separately.  So batch 4
costs no accuracy: lane j's pixels are bit-identical to running image j alone.

Lane 0 is the latent the committed single-image goldens were made from (saved
sample seed 4, found by matching zq); the script checks that its zq, constants
and 784 pixels equal tb/data/g300_int8/g300_zq.memh, rtl/g300_quant_params.vh
and tb/data/g300_int8/g300_int8_expected.memh.  Lanes 1-3 are other saved seeds.

Writes tb/data/g300_batch4/:
  zq4.memh        4 x 64 int8, lane-major (lane*64 + k)
  quant4.memh     6 x 4 signed 64-bit: MA0[0..3], MB0[0..3], MA2[0..3], MB2[0..3], MW4[0..3], MB4[0..3]
  expected4.memh  4 x 784 int8, lane-major (lane*784 + pixel)
  lanes.txt       which latent each lane is
Usage:  python3 scripts/gen_g300_batch4_assets.py [--seeds 1 2 3]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import gen_g300_int8_assets as g  # noqa: E402

OUT = ROOT / "tb" / "data" / "g300_batch4"


def run_one(z_real):
    """Return (zq, consts dict, pixels) for one latent, same math as gen_g300_int8_assets.main()."""
    m = json.loads((g.WDIR / "weights_manifest.json").read_text())["tensors"]
    sW0, sB0 = m["G300_0_weight"]["scale"], m["G300_0_bias"]["scale"]
    sW2, sB2 = m["G300_2_weight"]["scale"], m["G300_2_bias"]["scale"]
    sW4, sB4 = m["G300_4_weight"]["scale"], m["G300_4_bias"]["scale"]
    W0 = g.read_memh_signed(g.WDIR / "G300_0_weight.memh", 8)
    b0 = g.read_memh_signed(g.WDIR / "G300_0_bias.memh", 8)
    W2 = g.read_memh_signed(g.WDIR / "G300_2_weight.memh", 8)
    b2 = g.read_memh_signed(g.WDIR / "G300_2_bias.memh", 8)
    W4 = g.read_memh_signed(g.WDIR / "G300_4_weight.memh", 8)
    b4 = g.read_memh_signed(g.WDIR / "G300_4_bias.memh", 8)
    lut = g.read_memh_signed(g.FP_DIR / "g300_tanh_lut_fp.memh", 24)
    S, S4 = g.REQUANT_SHIFT, g.REQUANT_SHIFT_L4

    sZ = max(abs(v) for v in z_real) / 127.0
    zq = [max(-127, min(127, round(v / sZ))) for v in z_real]
    acc0 = [sum(W0[i * 64 + k] * zq[k] for k in range(64)) for i in range(256)]
    h0r = [max(0.0, sW0 * sZ * acc0[i] + sB0 * b0[i]) for i in range(256)]
    sH0 = max(h0r) / 127.0
    MA0, MB0 = g.make_mult(sW0 * sZ / sH0, S), g.make_mult(sB0 / sH0, S)
    h0q = [g.requant_relu(acc0[i], b0[i], MA0, MB0, S) for i in range(256)]
    acc2 = [sum(W2[i * 256 + k] * h0q[k] for k in range(256)) for i in range(256)]
    h2r = [max(0.0, sW2 * sH0 * acc2[i] + sB2 * b2[i]) for i in range(256)]
    sH2 = max(h2r) / 127.0
    MA2, MB2 = g.make_mult(sW2 * sH0 / sH2, S), g.make_mult(sB2 / sH2, S)
    h2q = [g.requant_relu(acc2[i], b2[i], MA2, MB2, S) for i in range(256)]
    MW4 = g.make_mult(sW4 * sH2 * (1 << g.FP_SHIFT), S4)
    MB4 = g.make_mult(sB4 * (1 << g.FP_SHIFT), S4)
    pix = []
    for i in range(784):
        a4 = sum(W4[i * 256 + k] * h2q[k] for k in range(256))
        p = g.round_shift_signed(a4 * MW4 + b4[i] * MB4, S4)
        p = max(-g.TANH_MAX_FP, min(g.TANH_MAX_FP, p))
        pix.append(g.tanh_to_pixel(lut[(p + g.TANH_MAX_FP) >> g.LUT_SHIFT]))
    return zq, dict(MA0=MA0, MB0=MB0, MA2=MA2, MB2=MB2, MW4=MW4, MB4=MB4), pix


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, nargs=3, default=[0, 6, 8], help="saved latents for lanes 1-3")
    a = ap.parse_args()

    lanes = []
    for s in [4] + a.seeds:                       # seed 4 = the committed single-image golden

        p = ROOT / "tb" / "data" / "g300_samples" / f"g300_output{s}_latent.txt"
        lanes.append((p.name, [float(x) for x in p.read_text().split()]))

    res = [run_one(z) for _, z in lanes]

    # ---- self-check lane 0 against the committed single-image assets ----
    zq0 = g.read_memh_signed(ROOT / "tb" / "data" / "g300_int8" / "g300_zq.memh", 8)
    px0 = g.read_memh_signed(ROOT / "tb" / "data" / "g300_int8" / "g300_int8_expected.memh", 8)
    vh = (ROOT / "rtl" / "g300_quant_params.vh").read_text()
    c0 = {k: int(v) for k, v in re.findall(r"G300_(MA0|MB0|MA2|MB2|MW4|MB4) = 64'sd(-?\d+)", vh)}
    assert res[0][0] == zq0, "lane 0 zq differs from tb/data/g300_int8/g300_zq.memh"
    assert res[0][1] == c0, f"lane 0 constants differ from rtl/g300_quant_params.vh: {res[0][1]} vs {c0}"
    assert res[0][2] == px0, "lane 0 pixels differ from tb/data/g300_int8/g300_int8_expected.memh"
    assert len({tuple(r[2]) for r in res}) == 4, "two lanes produce the same image: a lane mix-up would go unseen"

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "zq4.memh").write_text("".join(g.to_hex_signed(v, 8) + "\n" for r in res for v in r[0]))
    (OUT / "expected4.memh").write_text("".join(g.to_hex_signed(v, 8) + "\n" for r in res for v in r[2]))
    (OUT / "quant4.memh").write_text("".join(g.to_hex_signed(r[1][k], 64) + "\n"
                                             for k in ("MA0", "MB0", "MA2", "MB2", "MW4", "MB4") for r in res))
    (OUT / "lanes.txt").write_text("".join(f"lane {i}: {n}\n" for i, (n, _) in enumerate(lanes)))
    for i, (n, _) in enumerate(lanes):
        print(f"lane {i}: {n}  consts {res[i][1]}  pixel range [{min(res[i][2])}, {max(res[i][2])}]")
    print("self-check: lane 0 = the committed single-image zq, constants and 784 pixels; 4 distinct images")
    print("wrote", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
