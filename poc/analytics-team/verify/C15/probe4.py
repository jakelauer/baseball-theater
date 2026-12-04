"""C15 attack: does the swing-count pattern contradict a physical signal? In one model per season, per-mph slopes for
readings with <=3 and >=4 swings; the physical model (the builder's reliability table) predicts slope(>=4) = ratio x
slope(<=3). Joint game-day bootstrap of D = slope(>=4) - ratio * slope(<=3); pooled by inverse variance.
  python3 poc/analytics-team/verify/C15/probe4.py
"""
import os, sys

sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics-team/pocs/C15")
import numpy as np
import pandas as pd
from scipy.stats import norm
import c15

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch")
SHR = {1: 0.094, 2: 0.172, 3: 0.237, 4: 0.293, 6: 0.384, 8: 0.453}
lam = lambda n: np.interp(np.clip(n, 1, 8), list(SHR), list(SHR.values()))
CTL = ("sofar_z", "form30_z", "night_z")
out = []
for s in (2024, 2023):
    P = pd.read_parquet(f"{D}/P_{s}.parquet").dropna(subset=["rel", "y", *CTL])
    sh = (P.nsw <= 3).to_numpy(float)
    ratio = lam(P.nsw[P.nsw >= 4]).mean() / lam(P.nsw[P.nsw <= 3]).mean()
    X = np.column_stack([np.ones(len(P)), sh, P.rel * sh, P.rel * (1 - sh)] + [P[c] for c in CTL])
    b, dr = c15.ols_day_boot(X, P.y.to_numpy(float), P.day.to_numpy(), n_boot=2000)
    d, dd = (b[3] - ratio * b[2]) * 1000, (dr[:, 3] - ratio * dr[:, 2]) * 1000
    diff, ddf = (b[3] - b[2]) * 1000, (dr[:, 3] - dr[:, 2]) * 1000
    print(f"{s}: per mph <=3 {b[2]*1000:+.2f} (se {dr[:,2].std()*1000:.2f}), >=4 {b[3]*1000:+.2f} (se {dr[:,3].std()*1000:.2f}); "
          f"physical ratio {ratio:.2f}; D = {d:+.2f} (se {dd.std():.2f}, z {d/dd.std():+.2f}); plain difference {diff:+.2f} (se {ddf.std():.2f})")
    out.append((d, dd.std(), diff, ddf.std()))
for j, nm in ((0, "D vs physical shape"), (2, "plain >=4 minus <=3")):
    e = np.array([o[j] for o in out]); se = np.array([o[j + 1] for o in out]); w = 1 / se ** 2
    pe, ps = (w * e).sum() / w.sum(), np.sqrt(1 / w.sum())
    print(f"pooled {nm}: {pe:+.2f} +/- {ps:.2f} per mph, z {pe/ps:+.2f}, two-sided p {2*norm.sf(abs(pe/ps)):.3f}")
