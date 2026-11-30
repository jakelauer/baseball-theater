"""Independent re-derivation of r3-test-shape's exchange rates (HR 10.81 vs walk 11.13 runs per win, 1998-2014) and coasting
(hitters up 6+ in innings 7+: -0.005 runs per PA, position players pitching removed, 2015-2025 ex 2020).
Source: prior study's events ($WARDATA/events; dre, dwe = change in the batting team's win expectancy). Own code.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/adv-r3tests/exch_coast_check.py"""
import json, pathlib
import numpy as np, pandas as pd

W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path("poc/value-discovery/agents/adv-r3tests/results")
rng = np.random.default_rng(20261130)
COLS = ["gid", "inning", "top_bot", "batter", "pitcher", "bat_f", "pa", "single", "double", "triple", "hr", "walk", "iw", "hbp", "k", "roe", "gdp", "s_pre", "dre", "dwe", "score_v", "score_h"]
fr = []
for y in range(1998, 2026):
	if y == 2020:
		continue
	d = pd.read_parquet(W / "events" / f"{y}.parquet", columns=COLS)
	d = d[d.pa == 1].copy(); d["season"] = y
	d["cls"] = np.select([d.hr == 1, d.triple == 1, d.double == 1, d.single == 1, d.iw == 1, (d.walk == 1) | (d.hbp == 1), d.roe == 1, d.gdp == 1, d.k == 1],
		["hr", "3b", "2b", "1b", "iw", "bb", "roe", "gdp", "k"], "out")
	lead = np.where(d.top_bot == 0, d.score_v - d.score_h, d.score_h - d.score_v)
	d["lead"] = lead
	for c in ("gid", "batter", "pitcher"):
		d[c] = d[c].astype("category")
	fr.append(d.drop(columns=["score_v", "score_h", "single", "double", "triple", "hr", "walk", "hbp", "k", "roe", "gdp"]))
d = pd.concat(fr, ignore_index=True); del fr
for c in ("gid", "batter", "pitcher"):
	d[c] = d[c].astype(str).astype("category")
res = {}
# ---- exchange rates, 1998-2014: event vs a non-strikeout out in the same cell (inning 1-8/9+, half, lead clipped +-4, base-out state)
e = d[d.season <= 2014].copy()
e["cell"] = (np.minimum(e.inning, 9) * 2 + e.top_bot).astype(int) * 1000 + (np.clip(e.lead, -4, 4) + 4).astype(int) * 30 + e.s_pre.astype(int)
cm = e.groupby(["cell", "cls"]).agg(r=("dre", "mean"), w=("dwe", "mean"), n=("dre", "size")).reset_index()
outc = cm[cm.cls == "out"].set_index("cell")[["r", "w"]].rename(columns={"r": "r0", "w": "w0"})
cm = cm.join(outc, on="cell").dropna()
cm["dr"] = cm.r - cm.r0; cm["dw"] = cm.w - cm.w0
X = {}
for k in ("hr", "3b", "2b", "1b", "bb"):
	g = cm[cm.cls == k]
	X[k] = round(float((g.n * g.dr).sum() / (g.n * g.dw).sum()), 2)
res["runs per win 1998-2014 (gain over a non-K out, same cell, weighted by event counts)"] = X
# bootstrap over games for HR minus walk
gids = e.gid.cat.codes.to_numpy(); ng = gids.max() + 1
grp = rng.integers(0, 50, ng)[gids]
diffs = []
for j in range(50):
	f_ = e[grp != j]
	c2 = f_.groupby(["cell", "cls"]).agg(r=("dre", "mean"), w=("dwe", "mean"), n=("dre", "size")).reset_index()
	o2 = c2[c2.cls == "out"].set_index("cell")[["r", "w"]].rename(columns={"r": "r0", "w": "w0"})
	c2 = c2.join(o2, on="cell").dropna(); c2["dr"] = c2.r - c2.r0; c2["dw"] = c2.w - c2.w0
	v = {k: (c2[c2.cls == k].n * c2[c2.cls == k].dr).sum() / (c2[c2.cls == k].n * c2[c2.cls == k].dw).sum() for k in ("hr", "bb")}
	diffs.append(v["hr"] - v["bb"])
diffs = np.array(diffs); jk = np.sqrt((len(diffs) - 1) / len(diffs) * ((diffs - diffs.mean()) ** 2).sum())
res["HR minus walk, runs per win, delete-a-group jackknife SE (50 game groups)"] = [round(X["hr"] - X["bb"], 3), round(float(jk), 3)]
del e, cm
# ---- coasting, both eras: PA value = league-season class mean dre (IBB dropped); batter-season + pitcher-season effects by
# alternating means (5 sweeps, shrinkage 150 PA as theirs); then mean residual for lead >= 6 in innings 7+
d = d[d.cls != "iw"].copy()
d["lw"] = d.groupby(["season", "cls"]).dre.transform("mean")
# position players pitching (their rule): pitcher-seasons whose games as a pitcher are <= 20% of his games, with 20+ other games
bg = d[d.bat_f != 1].groupby(["season", "batter"], observed=True).gid.nunique().rename("bg").reset_index().rename(columns={"batter": "pitcher"})
pg_ = d.groupby(["season", "pitcher"], observed=True).gid.nunique().rename("pg").reset_index()
pp = pg_.merge(bg, on=["season", "pitcher"], how="inner")
pp = pp[(pp.bg >= 20) & (pp.pg <= 0.2 * (pp.pg + pp.bg))]
pp["pitcher"] = pp.pitcher.astype(str)
key = d.season.astype(str) + "_" + d.pitcher.astype(str)
d["ppp"] = key.isin(set(pp.season.astype(str) + "_" + pp.pitcher))
out = {}
for lab, m in (("fit 1998-2014", d.season <= 2014), ("held out 2015-2025 ex 2020", d.season >= 2015)):
	x = d[m].copy()
	x["bk"] = pd.factorize(x.season.astype(str) + x.batter.astype(str))[0]; x["pk"] = pd.factorize(x.season.astype(str) + x.pitcher.astype(str))[0]
	x["mu"] = x.groupby("season").lw.transform("mean")
	y = (x.lw - x.mu).to_numpy(); bk = x.bk.to_numpy(); pk = x.pk.to_numpy()
	b = np.zeros(bk.max() + 1); p = np.zeros(pk.max() + 1)
	nb = np.bincount(bk); npk = np.bincount(pk)
	for _ in range(5):
		b = np.bincount(bk, y - p[pk]) / (nb + 150)
		p = np.bincount(pk, y - b[bk]) / (npk + 150)
	x["res"] = y - b[bk] - p[pk]
	cell = (x.lead >= 6) & (x.inning >= 7)
	row = {}
	for nm, mm in (("all", np.ones(len(x), bool)), ("position players pitching removed", ~x.ppp.to_numpy())):
		xx = x[mm]; c = cell[mm]
		# contrast: up 6+ late minus all other PAs in innings 7+ (same inning group)
		late = xx.inning >= 7
		gk = xx.gid.cat.codes.to_numpy()
		A = np.bincount(gk, xx.res * c, minlength=gk.max() + 1); An = np.bincount(gk, c.astype(float), minlength=gk.max() + 1)
		Bs = np.bincount(gk, xx.res * (late & ~c), minlength=gk.max() + 1); Bn = np.bincount(gk, (late & ~c).astype(float), minlength=gk.max() + 1)
		f = lambda i: A[i].sum() / An[i].sum() - Bs[i].sum() / Bn[i].sum()
		bs = [f(rng.integers(0, len(A), len(A))) for _ in range(300)]
		row[nm] = {"up 6+ late minus other late PAs (runs per PA)": round(float(f(np.arange(len(A)))), 4), "ci": [round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)], "PAs in cell": int(c.sum())}
		Tt = np.bincount(gk, xx.res, minlength=gk.max() + 1); Tn = np.bincount(gk, minlength=gk.max() + 1).astype(float)
		g0 = lambda i: A[i].sum() / An[i].sum() - Tt[i].sum() / Tn[i].sum()
		bs = [g0(rng.integers(0, len(A), len(A))) for _ in range(300)]
		row[nm]["up 6+ late minus all PAs"] = [round(float(g0(np.arange(len(A)))), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]
		tie = (xx.lead == 0) & late
		Cc = np.bincount(gk, xx.res * tie, minlength=gk.max() + 1); Cn = np.bincount(gk, tie.astype(float), minlength=gk.max() + 1)
		row[nm]["tied late minus all PAs"] = round(float(Cc.sum() / Cn.sum() - Tt.sum() / Tn.sum()), 4)
	out[lab] = row
res["coasting"] = out
res["position-player pitcher PAs faced, by era"] = {"fit": int(d[(d.season <= 2014) & d.ppp].shape[0]), "held out": int(d[(d.season >= 2015) & d.ppp].shape[0])}
(OUT / "exch_coast_check.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
