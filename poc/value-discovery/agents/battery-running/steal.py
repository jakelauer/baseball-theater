"""Steals of second: deterrence (attempts per opportunity), success, pickoffs and the
combined running-game run value per opportunity, as a crossed ridge model
  y = context + runner + pitcher + catcher + batter + batting team-season.
Estimates true-effect variances by odd/even-day split halves (train 1998-2014,
then again on test 2015-2025 without 2020), the pitcher/catcher shares with
bootstrap intervals, reliability, year-to-year mover tests, the
same-pitcher-different-catcher test, and a 2025 leaderboard.
Run from the worktree root. Writes out/steal.txt and out/steal_*.csv.
"""
import json, sys
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
import os; os.makedirs(OUT, exist_ok=True)
log = open(f"{OUT}/steal.txt", "a")
def P(*a):
	print(*a); print(*a, file=log); log.flush()

d = pd.read_parquet(f"{SCR}/steal_opps.parquet")
d = d[d.season != 2020].reset_index(drop=True)
# ---------- run values of SB2 / CS2 / pickoff by era and outs (pure running rows)
rv = {}
for era, ys in [("train", TRAIN), ("test", TEST)]:
	r = load(ys, ["season", "pa", "br1_pre", "br2_pre", "br3_pre", "sb2", "cs2", "pko1", "wp", "pb", "bk", "outs_pre", "dre"],
	         filt=lambda x: x[(x.pa == 0) & x.br1_pre.notna() & x.br2_pre.isna() & x.br3_pre.isna() & (x.wp == 0) & (x.pb == 0) & (x.bk == 0)])
	for nm, m in [("sb", (r.sb2 == 1) & (r.cs2 == 0)), ("cs", (r.cs2 == 1) & (r.sb2 == 0)), ("pk", (r.pko1 == 1) & (r.cs2 == 0) & (r.sb2 == 0))]:
		rv[(era, nm)] = r[m].groupby("outs_pre").dre.mean()
	P(era, "run values by outs:", {k[1]: v.round(3).to_dict() for k, v in rv.items() if k[0] == era})
d["era"] = np.where(d.season <= 2014, "train", "test")
vsb = np.where(d.era == "train", d.outs_pre.map(rv[("train", "sb")]), d.outs_pre.map(rv[("test", "sb")]))
vcs = np.where(d.era == "train", d.outs_pre.map(rv[("train", "cs")]), d.outs_pre.map(rv[("test", "cs")]))
vpk = np.where(d.era == "train", d.outs_pre.map(rv[("train", "pk")]), d.outs_pre.map(rv[("test", "pk")]))
d["rv"] = d.att * np.where(d.sb == 1, vsb, vcs) + d.pk * vpk
d["dsc"] = vsb - vcs
d.to_parquet(f"{SCR}/steal_opps_rv.parquet", index=False)

CTX = ["season", "outs_pre", "r3", "inn_b", "sc_b"]
FAC = {"runner": "runner", "pitcher": "pitcher", "catcher": "f2", "batter": "batter", "bteam": "bt_s"}
MIN_A = {"runner": 40, "pitcher": 80, "catcher": 300, "batter": 80, "bteam": 400}
MIN_S = {"runner": 8, "pitcher": 10, "catcher": 30, "batter": 10, "bteam": 30}
res = {}


def tune(df, y, mins, label, facs=FAC):
	p = np.average(df[y]); var_e = np.var(df[y])
	vc = varcomp(df, y, None, {k: (c, 1) for k, c in facs.items()}, CTX, mins)
	lam = {k: (var_e / v[0] if v[0] > 1e-12 else 1e7) for k, v in vc.items()}
	P(f"\n[{label}] mean {p:.4f}  n={len(df)}")
	for k, v in vc.items():
		P(f"  {k:8s} tau={np.sqrt(max(v[0], 0)):.5f}  raw split-half r={v[1]:.3f}  levels={v[2]}  lambda={lam[k]:.0f}")
	return vc, lam


ERAS = {"train": TRAIN, "test": TEST, "rule2023": [2023, 2024, 2025]}
for era in (sys.argv[1:] or ERAS):
	ys = ERAS[era]
	res = {}
	df = d[d.season.isin(ys)].reset_index(drop=True)
	vca, lama = tune(df, "att", MIN_A, f"{era} attempt per opportunity")
	att = df[df.att == 1].reset_index(drop=True)
	vcs_, lams = tune(att, "sb", MIN_S, f"{era} success per attempt")
	vcp, lamp = tune(df, "pk", MIN_A, f"{era} pickoff out per opportunity")
	vcr, lamr = tune(df, "rv", MIN_A, f"{era} running-game runs per opportunity (offense +)")
	ttl = {}
	for lab, vc in [("attempt", vca), ("success", vcs_), ("pickoff", vcp), ("runs", vcr)]:
		s, ci = share(vc["pitcher"], vc["catcher"])
		P(f"  {era} {lab}: pitcher share {s:.2f} [{ci[0]:.2f}, {ci[1]:.2f}]  (tau_p={np.sqrt(max(vc['pitcher'][0],0)):.5f}, tau_c={np.sqrt(max(vc['catcher'][0],0)):.5f})")
		ttl[lab] = (s, list(ci))
	# runs per season: typical full-time catcher and rotation starter opportunities
	cn = df.groupby(["season", "f2"]).size().groupby("season").apply(lambda s: s.nlargest(30).median()).median()
	pn = df.groupby(["season", "pitcher"]).size().groupby("season").apply(lambda s: s.nlargest(150).median()).median()
	rn = df.groupby(["season", "runner"]).size().groupby("season").apply(lambda s: s.nlargest(150).median()).median()
	for k, n in [("catcher", cn), ("pitcher", pn), ("runner", rn)]:
		P(f"  {era} SD of true {k} running-game effect: {np.sqrt(max(vcr[k][0],0)) * n:.2f} runs/season at {n:.0f} opportunities")
	res[era] = dict(lam_att=lama, lam_sb=lams, lam_pk=lamp, lam_rv=lamr, shares=ttl, cn=cn, pn=pn, rn=rn)
	json.dump(res, open(f"{SCR}/steal_tune_{era}.json", "w"), default=float, indent=1)
