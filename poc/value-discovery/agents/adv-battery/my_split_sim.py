"""Reconcile per-play share (0.35-0.40 catcher) with the player-season loss optimum (0.75 catcher) using a plain variance model.
Model per opportunity: y = bp + bc + e. Season sums: catcher N~900 opps over ~8 pitchers; pitcher n~170 over ~2 catchers.
Rule A (constant share s of y to the catcher, 1-s to the pitcher). Truth = each player's own summed effect.
Loss = RMS error of season credit vs own summed effect, pooled over player-seasons (catchers and pitchers weighted by headcount).
All variances from MY estimates (train): tau_p 0.0035, tau_c 0.0028 (runs/opp), sigma from the data."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/adv-battery")
from mylib import *
exec(open("poc/value-discovery/agents/adv-battery/my_steal.py").read().split("for name, yrs")[0])
o = opps(list(range(2003, 2015))); sig2 = o.rv.var(); print("sigma (runs/opp)", np.sqrt(sig2).round(4), "mean rv", o.rv.mean().round(5))
reg_c = o.groupby(["season", "f2"]).size(); reg_p = o.groupby(["season", "pitcher"]).size()
Nc = reg_c[reg_c >= 400]; Np = reg_p[reg_p >= 80]
print("catcher regulars", len(Nc), "mean opps", Nc.mean().round(0), "| pitcher regulars", len(Np), "mean opps", Np.mean().round(0))
tp2, tc2 = .0035 ** 2, .0028 ** 2
def loss(s, N_c=900, n_p=170, n_pitch_per_c=8, n_c_per_p=2, share_w=(60, 360)):
    # catcher error: s*(sum bp + e) + (s-1)*N bc ; sum bp over ~8 pitchers each N/8
    vc = s**2 * (n_pitch_per_c * (N_c / n_pitch_per_c)**2 * tp2 + N_c * sig2) + (1 - s)**2 * N_c**2 * tc2
    # pitcher gets (1-s): error (1-s)(sum bc + e) - s*n*bp... (own part is (1-s_p)*... careful: credit=(1-s)*sum y; truth=n*bp)
    vp = (1 - s)**2 * (n_c_per_p * (n_p / n_c_per_p)**2 * tc2 + n_p * sig2) + (s)**2 * n_p**2 * tp2
    return vc, vp, np.sqrt((share_w[0] * vc + share_w[1] * vp) / sum(share_w))
S = np.round(np.arange(0, 1.01, .05), 2)
print("s(catcher share) | RMS catcher | RMS pitcher | pooled RMS (runs/season)")
for s in S:
    vc, vp, pool = loss(s); print(f"  {s:.2f}   {np.sqrt(vc):.2f}   {np.sqrt(vp):.2f}   {pool:.3f}")
best = lambda f: S[np.argmin([f(s) for s in S])]
print("best s: catchers alone", best(lambda s: loss(s)[0]), "| pitchers alone", best(lambda s: loss(s)[1]), "| pooled 60 catchers + 360 pitchers", best(lambda s: loss(s)[2]),
      "| pooled equal weights", best(lambda s: loss(s, share_w=(1, 1))[2]))
