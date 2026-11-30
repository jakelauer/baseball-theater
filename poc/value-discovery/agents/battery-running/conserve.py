"""Conserving credit rule for the running game (rule M) and how far it moves credit
from the prior study's 50/50 split.
Rule M, per steal-of-second opportunity i (offense-positive run value rv_i, league-
season mean m): the defense as a whole is charged rv_i - m (as now). Inside it the
pitcher takes b_p + s*u_i and the catcher b_c + (1-s)*u_i, where b_p, b_c are their
crossed-model effects for the season, u_i = rv_i - m - b_p - b_c is everything else
(runner, batter, situation, luck), and s = 0.60 is the estimated per-opportunity
pitcher share of the battery's true variance. Pitcher + catcher = rv_i - m exactly.
Deterrence enters only through b (fewer attempts -> lower b), never on top.
Also sprint-speed sanity check of runner effects. Writes out/conserve.txt."""
import glob
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
log = open(f"{OUT}/conserve.txt", "w")
def P(*a):
	print(*a, flush=True); print(*a, file=log); log.flush()

S = 0.60
d = pd.read_parquet(f"{SCR}/steal_opps_rv.parquet")
d = d[d.season != 2020].reset_index(drop=True)
fr = pd.read_pickle(f"{SCR}/steal_fits_rv.pkl")
out = []
for s in sorted(fr):
	x = d[d.season == s].copy()
	m = x.rv.mean()
	bp = x.pitcher.map(fr[s]["pitcher"]).fillna(0); bc = x.f2.map(fr[s]["catcher"]).fillna(0)
	u = x.rv - m - bp - bc
	x["cp_M"] = -(bp + S * u); x["cc_M"] = -(bc + (1 - S) * u)
	x["cp_50"] = -0.5 * (x.rv - m); x["cc_50"] = -0.5 * (x.rv - m)
	out.append(x)
x = pd.concat(out)
t = x.groupby("pt_s")[["cp_M", "cc_M", "cp_50", "cc_50", "rv"]].sum()
gap = (t.cp_M + t.cc_M) - (t.cp_50 + t.cc_50)
P(f"conservation: max |team-season battery total, rule M minus 50/50| = {gap.abs().max():.2e} runs over {len(t)} team-seasons")
for fac, col, mn in [("catcher", "f2", 600), ("pitcher", "pitcher", 120)]:
	k = "cc" if fac == "catcher" else "cp"
	g = x.groupby(["season", col]).agg(n=("rv", "size"), M=(k + "_M", "sum"), H=(k + "_50", "sum"))
	g = g[g.n >= mn]
	P(f"{fac}s (>= {mn} opp/season, n={len(g)}): SD of running-game credit: 50/50 {g.H.std():.2f}, rule M {g.M.std():.2f}; "
	  f"SD of the change {(g.M - g.H).std():.2f} runs/season; corr(50/50, M) {g.H.corr(g.M):.2f}")
# sprint speed sanity for runner attempt / success effects
fa = pd.read_pickle(f"{SCR}/steal_fits_att.pkl"); fs = pd.read_pickle(f"{SCR}/steal_fits_sb.pkl")
fs_ = glob.glob("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/register/people-*.csv")
reg = pd.concat([pd.read_csv(f, usecols=["key_retro", "key_mlbam"], dtype=str) for f in fs_]).dropna().set_index("key_mlbam").key_retro
n = d.groupby(["season", "runner"]).size()
rows = []
for y in [2016, 2017, 2018, 2019, 2021, 2022, 2023, 2024, 2025]:
	s = pd.read_csv(f"/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/savant/sprint_{y}.csv", encoding="utf-8-sig")
	s["runner"] = s.player_id.astype(str).map(reg)
	s["a"] = s.runner.map(fa[y]["runner"]); s["b"] = s.runner.map(fs[y]["runner"])
	s["n"] = [n.get((y, r), 0) for r in s.runner]
	rows.append(s[s.n >= 50][["sprint_speed", "a", "b"]])
r = pd.concat(rows).dropna().astype(float)
P(f"sanity (not a yardstick): runner attempt effect vs Statcast sprint speed r={r.a.corr(r.sprint_speed):.2f}; success effect r={r.b.corr(r.sprint_speed):.2f} (n={len(r)} runner-seasons, >=50 opp)")
