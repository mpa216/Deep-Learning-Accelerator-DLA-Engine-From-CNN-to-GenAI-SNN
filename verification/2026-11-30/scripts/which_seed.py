"""Which saved latent produced the committed single-image goldens (tb/data/g300_int8/g300_zq.memh)?"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import gen_g300_int8_assets as g  # noqa: E402

zq0 = g.read_memh_signed(ROOT / "tb/data/g300_int8/g300_zq.memh", 8)
cands = {"g300_latent_fp.memh": [v / (1 << g.FP_SHIFT) for v in g.read_memh_signed(g.FP_DIR / "g300_latent_fp.memh", 24)]}
for s in range(10):
    p = ROOT / f"tb/data/g300_samples/g300_output{s}_latent.txt"
    cands[f"seed {s}"] = [float(x) for x in p.read_text().split()]
for name, z in cands.items():
    sZ = max(abs(v) for v in z) / 127.0
    zq = [max(-127, min(127, round(v / sZ))) for v in z]
    print(f"{name:22s} match={zq == zq0}  diff={sum(a != b for a, b in zip(zq, zq0))}")
