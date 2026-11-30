"""DP breaker (H10): ground balls in play, runner on first, fewer than two outs.
  P(GDP) = context + runner + batter + pitcher + second baseman + shortstop (ridge).
Variance components by odd/even day (train 1998-2014, test 2015-2025 ex 2020), tuned
reliability, the 2016 slide rule check (2010-2015 vs 2016-2022), runner effect vs
Statcast sprint speed (sanity only), size in runs/season, 2025 leaderboard.
Run from the worktree root. Writes out/dp.txt.
"""
import glob
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
log = open(f"{OUT}/dp.txt", "w")
def P(*a):
	print(*a, flush=True); print(*a, file=log); log.flush()

d = pd.read_parquet(f"{SCR}/dp_opps.parquet")
d = d[d.season != 2020].reset_index(drop=True)
d["y"] = d.gdp.astype(float)
d["hand"] = d.bathand + d.pithand
d["st"] = d.outs_pre.astype(str) + d.r2.astype(str) + d.r3.astype(str)
CTX = ["season", "st", "hand"]
COLS = {"runner": "runner", "batter": "batter", "pitcher": "pitcher", "f4": "f4", "f6": "f6"}
MIN = {"runner": 30, "batter": 30, "pitcher": 40, "f4": 150, "f6": 150}
dv = d.groupby("y").dre.mean()
DV = dv[0.0] - dv[1.0]
P(f"mean run value: non-DP grounder {dv[0.0]:+.3f}, DP {dv[1.0]:+.3f}; a DP avoided is worth {DV:.3f} runs to the offense")
lams = {}
for era, ys in [("train", TRAIN), ("test", TEST), ("pre2016", list(range(2010, 2016))), ("post2016", [2016, 2017, 2018, 2019, 2021, 2022])]:
	sub = d[d.season.isin(ys)].reset_index(drop=True)
	vc = varcomp(sub, "y", None, {k: (c, 1) for k, c in COLS.items()}, CTX, MIN)
	ve = np.var(sub.y)
	lam = {k: (ve / v[0] if v[0] > 1e-12 else 1e7) for k, v in vc.items()}
	lams[era] = lam
	P(f"\n[{era}] DP rate {sub.y.mean():.3f}, n={len(sub)}")
	for k, v in vc.items():
		P(f"  {k:8s} tau={np.sqrt(max(v[0],0)):.4f} raw odd/even r={v[1]:.3f} levels={v[2]} lambda={lam[k]:.0f}")
	rn = sub.groupby(["season", "runner"]).size().groupby("season").apply(lambda s: s.nlargest(150).median()).median()
	bn = sub.groupby(["season", "batter"]).size().groupby("season").apply(lambda s: s.nlargest(150).median()).median()
	P(f"  SD true runner effect {np.sqrt(max(vc['runner'][0],0))*rn*DV:.2f} runs/season ({rn:.0f} chances); batter {np.sqrt(max(vc['batter'][0],0))*bn*DV:.2f} ({bn:.0f})")
	if era in ("train", "test"):
		ft = {k: (c, lams["train"][k]) for k, c in COLS.items()}
		sh, _, _ = split_half(sub, "y", None, ft, CTX, MIN)
		P("  tuned odd/even r (train lambdas): " + ", ".join(f"{k} {v[0]:.2f} (n={v[1]})" for k, v in sh.items()))
ft = {k: (c, lams["train"][k]) for k, c in COLS.items()}
fits = season_fits(d, "y", None, ft, CTX, sorted(d.season.unique()))
# year-to-year runner
rows = []
n = d.groupby(["season", "runner"]).size()
for s in fits:
	if s + 1 in fits:
		a, bb = fits[s]["runner"], fits[s + 1]["runner"]
		for p in a.index.intersection(bb.index):
			if n.get((s, p), 0) >= 25 and n.get((s + 1, p), 0) >= 25:
				rows.append((a[p], bb[p], 2 / (1 / n[(s, p)] + 1 / n[(s + 1, p)])))
fr = pd.DataFrame(rows, columns=["a", "b", "w"])
P(f"\nyear-to-year runner DP effect r={wcorr(fr.a, fr.b, fr.w):.2f} (n={len(fr)} pairs, >=25 chances each season)")
# sprint speed sanity (2016-2025)
reg = names_ids = None
fs = glob.glob("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/register/people-*.csv")
reg = pd.concat([pd.read_csv(f, usecols=["key_retro", "key_mlbam"], dtype=str) for f in fs]).dropna()
x = reg.set_index("key_mlbam").key_retro
sp_ = []
for y in range(2016, 2026):
	if y == 2020:
		continue
	s = pd.read_csv(f"/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/savant/sprint_{y}.csv", encoding="utf-8-sig")
	s["runner"] = s.player_id.astype(str).map(x)
	s["eff"] = s.runner.map(fits[y]["runner"])
	s["n"] = [n.get((y, r), 0) for r in s.runner]
	sp_.append(s[s.n >= 25][["sprint_speed", "eff"]].dropna())
sp_ = pd.concat(sp_)
P(f"runner DP effect vs Statcast sprint speed (2016-25, sanity only): r={sp_.eff.corr(sp_.sprint_speed.astype(float)):.2f} (n={len(sp_)} runner-seasons)")
nm = names()
e = fits[2025]["runner"]; c25 = n.xs(2025, level="season")
t = pd.DataFrame({"name": e.index.map(nm), "chances": c25.reindex(e.index), "dp_runs": (-e * c25.reindex(e.index) * DV).round(2)}).dropna()
t = t[t.chances >= 25].sort_values("dp_runs")
P("\n2025 runner DP-breaker runs (crossed model; + = fewer DPs than expected), top/bottom 10:\n" + pd.concat([t.tail(10)[::-1], t.head(10)]).to_string())
