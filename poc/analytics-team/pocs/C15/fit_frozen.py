"""Freeze C15's outcome-free constants from development swings only (2023 from July, and 2024).

Writes poc/analytics-team/pocs/C15/frozen.json: the league 10th-percentile bat speed (the competitive floor for a
batter with under 150 earlier swings), the 20 adjustment coefficients (fitted on competitive development swings),
and the league share of correct swing-and-take decisions (the side arm's shrinkage target). No outcome is read.
Run from the worktree root:  python3 poc/analytics-team/pocs/C15/fit_frozen.py
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import c15

P = c15.load_pitches(list(c15.DEV_SEASONS))
S = c15.swing_rows(P)
league_q10 = float(np.quantile(S.bat_speed.to_numpy(float), c15.THR_Q))
S = S.assign(floor=c15.competitive_floor(S, league_q10))
C = S[S.bat_speed >= S.floor]
X = c15.adj_design(C); y = C.bat_speed.to_numpy(float)
beta = c15.ols(X, y)
r2 = 1 - np.var(y - X @ beta) / np.var(y)
inz = (P.px.abs() <= c15.ZONE_HALF_W) & (P.pz >= P.sz_bot - c15.BALL_R) & (P.pz <= P.sz_top + c15.BALL_R)
D = P[(P.cls != "hbp") & P.cls.notna() & P.px.notna() & P.pz.notna() & P.sz_top.notna()]
league_correct = float((D.cls.isin(c15.SWING) == inz[D.index]).mean())
names = ["const"] + [f"count_{b}-{s}" for b in range(4) for s in range(3)][1:] + [
    "speed-90", "(speed-90)^2", "inside", "inside^2", "zrel", "zrel^2", "breaking", "offspeed"]
out = dict(note="Fitted on development swings only (2023 July-Sept, 2024). Never refit before judging.",
           league_q10=league_q10, beta=[float(b) for b in beta], beta_names=names, adj_r2=float(r2),
           league_correct=league_correct,
           n_swings_with_bat_speed={int(k): int(v) for k, v in S.groupby("season").size().items()},
           n_competitive={int(k): int(v) for k, v in C.groupby("season").size().items()})
with open(c15.FROZEN, "w") as f: json.dump(out, f, indent=1)
print(json.dumps({k: v for k, v in out.items() if k != "beta"}, indent=1))
print("count coefs (rel 0-0):", {n: round(b, 2) for n, b in zip(names[1:12], beta[1:12])})
print("speed slope per mph:", round(beta[12], 4))
