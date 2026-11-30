"""Cross-check of the framing shrink against Savant's own catcher framing leaderboard (its 'original call' setting).
Only spreads and correlations are printed; no per-player Savant values are written anywhere."""
import numpy as np, pandas as pd
from parse_pages import blobs
from lib import RNG, boot_r, fmt_r
S = {}
for y in (2024, 2025, 2026):
    b = blobs(f"sav_framing_{y}.csv"); d = pd.DataFrame(b["data"]); d["per"] = d.rv_tot / d.pitches * 5500; S[y] = d
    bs = [[x.rv_tot.std(), x.per.std()] for x in (d.sample(len(d), replace=True, random_state=int(RNG.integers(1 << 31))) for _ in range(2000))]
    lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
    print(f"{y} (call setting: {b['serverParams'].get('call')}): {len(d)} qualified catchers; framing runs SD {d.rv_tot.std():.2f} [{lo[0]:.2f}, {hi[0]:.2f}]; per 5,500 called pitches SD {d.per.std():.2f} [{lo[1]:.2f}, {hi[1]:.2f}]; best {d.rv_tot.max():.0f}, worst {d.rv_tot.min():.0f}")
for a, b in ((2024, 2025), (2025, 2026)):
    j = S[a].merge(S[b], on="id", suffixes=("_a", "_b")); print(a, "->", b, "Savant framing rate year to year", fmt_r(boot_r(j.per_a, j.per_b)))
print("ratio 2026 / 2025: total runs SD %.2f, rate SD %.2f" % (S[2026].rv_tot.std() / S[2025].rv_tot.std(), S[2026].per.std() / S[2025].per.std()))
