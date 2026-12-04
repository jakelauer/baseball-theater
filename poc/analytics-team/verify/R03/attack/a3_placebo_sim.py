"""R03 attack a3: can the registered two-back placebo see the confound it stands guard against? (synthetic; no data)

  python3 poc/analytics-team/verify/R03/attack/a3_placebo_sim.py

World with NO reaction to the foul: each plate appearance has a latent stickiness (how often the battery repeats a
class). A pitch's class repeats the last one with probability lam, else is drawn from the pitcher's mix. Loud fouls
are more likely in low-stickiness ("mixing") plate appearances, tuned so that the primary contrast, stratified like
R03 (class x previous-pitch-same), is about -6 points. The registered placebo (two back same class, same strata),
the transition placebo (two back same as one back) and the switch-rate placebo are then read off the same world.
Seeded. One core, seconds.
"""
import numpy as np, pandas as pd

rng = np.random.default_rng(7)
N = 600_000; MIX = np.array([0.5, 0.35, 0.15])
for spread in (0.10, 0.20):
    lam = np.clip(rng.normal(0.25, spread, N), 0, 0.9)           # PA stickiness
    k = rng.integers(2, 7, N)                                     # the foul is pitch k (0-based), so k >= 2 pitches precede it
    seq = np.zeros((N, 8), int); seq[:, 0] = rng.choice(3, N, p=MIX)
    for j in range(1, 8):
        rep = rng.random(N) < lam; new = rng.choice(3, N, p=MIX); seq[:, j] = np.where(rep, seq[:, j - 1], new)
    idx = np.arange(N)
    cls, pv1, pv2, nx = seq[idx, k], seq[idx, k - 1], seq[idx, k - 2], seq[idx, k + 1]
    # earlier switch rate: transitions strictly before the previous pitch
    sw = np.array([(seq[i, 1:k[i] - 0] != seq[i, :k[i] - 1]).mean() if k[i] >= 2 else np.nan for i in range(20000)])
    z = (0.25 - lam) / spread
    for beta in (0.6, 1.2):
        p_loud = 0.13 * np.exp(beta * z) / np.mean(np.exp(beta * z))
        loud = rng.random(N) < np.clip(p_loud, 0, 1)
        d = pd.DataFrame({"st": cls * 2 + (pv1 == cls), "loud": loud, "rep": nx == cls, "pre2": pv2 == cls, "tr12": pv2 == pv1})
        def strat(col, sub=None):
            x = d if sub is None else d[sub]
            t = x.groupby(["st", "loud"])[col].agg(["mean", "size"]).unstack()
            w = t[("size", True)] * t[("size", False)] / (t[("size", True)] + t[("size", False)])
            return 100 * ((t[("mean", True)] - t[("mean", False)]) * w).sum() / w.sum()
        sub = slice(0, 20000); ds = d.iloc[sub].assign(sw=sw)
        swg = 100 * (ds[ds.loud].sw.mean() - ds[~ds.loud].sw.mean())
        print(f"stickiness sd {spread:.2f}, selection {beta:.1f}: primary {strat('rep'):+.2f}  registered placebo {strat('pre2'):+.2f} "
              f"(pre1=1: {strat('pre2', d.st % 2 == 1):+.2f}, pre1=0: {strat('pre2', d.st % 2 == 0):+.2f})  "
              f"transition placebo {strat('tr12'):+.2f}  switch-rate placebo {swg:+.2f} (raw, 20k PAs)")
