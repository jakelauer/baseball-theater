"""Runner as a magnet (H1, P9, P10, H2): pickoff throws drawn, and whether the runner
on first changes the batter's outcome, controlling for batter, pitcher and state.

Threat measure (out of sample): the runner's steal-ATTEMPT effect from the crossed
attempt model fit on the OTHER day parity of the same era (odd-day PAs get the
even-day estimate and vice versa). Throw-draw measure: same, from a crossed model of
pickoff throws per opportunity (2003+ only: throws are not marked 2000-2002).
Batter outcome model: y = context + batter + pitcher (ridge) + slope * threat, via
Frisch-Waugh residualization; cluster bootstrap over runners.
Run from the worktree root after steal.py. Writes out/magnet.txt.
"""
import os, json
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
log = open(f"{OUT}/magnet.txt", "w")
def P(*a):
	print(*a, flush=True); print(*a, file=log); log.flush()

d = pd.read_parquet(f"{SCR}/steal_opps_rv.parquet")
tr = json.load(open(f"{SCR}/steal_tune_train.json"))["train"]
CTX = ["season", "outs_pre", "r3", "inn_b", "sc_b"]
COLS = {"runner": "runner", "pitcher": "pitcher", "catcher": "f2", "batter": "batter", "bteam": "bt_s"}
FA = {k: (c, tr["lam_att"][k]) for k, c in COLS.items()}
MIN_A = {"runner": 40, "pitcher": 80, "catcher": 300, "batter": 80, "bteam": 400}
ERAS = {"train": TRAIN, "test": TEST}
THR_ERAS = {"train": [y for y in TRAIN if y >= 2003], "test": TEST}

# ---------- 1. throws drawn
thr_eff = {}
for era, ys in THR_ERAS.items():
	sub = d[d.season.isin(ys) & (d.has_pitches == 1)].reset_index(drop=True)
	vc = varcomp(sub, "thr", None, {k: (c, 1) for k, c in COLS.items()}, CTX, MIN_A)
	var_e = np.var(sub.thr)
	lam = {k: (var_e / v[0] if v[0] > 1e-12 else 1e7) for k, v in vc.items()}
	P(f"[{era} throws to first per opportunity] mean {sub.thr.mean():.3f}, n={len(sub)}")
	for k, v in vc.items():
		P(f"  {k:8s} tau={np.sqrt(max(v[0],0)):.4f} raw odd/even r={v[1]:.3f} levels={v[2]} lambda={lam[k]:.0f}")
	ft = {k: (c, lam[k]) for k, c in COLS.items()}
	sh, ea, eb = split_half(sub, "thr", None, ft, CTX, MIN_A)
	P("  tuned odd/even r: " + ", ".join(f"{k} {v[0]:.2f} (n={v[1]})" for k, v in sh.items()))
	thr_eff[era] = (ea["runner"], eb["runner"])
	full_t, _, _ = fit(sub, "thr", None, ft, CTX)
	full_a, _, _ = fit(sub, "att", None, FA, CTX)
	full_s, _, _ = fit(sub[sub.att == 1], "sb", None, {k: (c, tr["lam_sb"][k]) for k, c in COLS.items()}, CTX)
	n = sub.groupby("pitcher").size(); keep = n[n >= 300].index
	x = pd.DataFrame({"t": full_t["pitcher"], "a": full_a["pitcher"], "s": full_s["pitcher"]}).reindex(keep).dropna()
	P(f"  pitchers (>=300 opp, n={len(x)}): corr(throw effect, attempt effect) {x.t.corr(x.a):.2f}; corr(throw effect, success-allowed effect) {x.t.corr(x.s):.2f}")
	n = sub.groupby("runner").size(); keep = n[n >= 300].index
	x = pd.DataFrame({"t": full_t["runner"], "a": full_a["runner"]}).reindex(keep).dropna()
	P(f"  runners (>=300 opp, n={len(x)}): corr(throws drawn, attempt rate) {x.t.corr(x.a):.2f}")

# ---------- 2. out-of-sample threat per runner (attempt effect from the other parity)
threat = {}
for era, ys in ERAS.items():
	sub = d[d.season.isin(ys)].reset_index(drop=True)
	odd = odd_day(sub) == 1
	threat[(era, 1)] = fit(sub[~odd], "att", None, FA, CTX)[0]["runner"]  # used for odd-day rows
	threat[(era, 0)] = fit(sub[odd], "att", None, FA, CTX)[0]["runner"]

b = pd.read_parquet(f"{SCR}/bat_opps.parquet")
b = b[b.season != 2020].reset_index(drop=True)
b["era"] = np.where(b.season <= 2014, "train", "test")
b["odd"] = odd_day(b)
b["threat"] = np.nan
b["tdraw"] = np.nan
for era in ERAS:
	for par in (0, 1):
		m = (b.era == era) & (b.odd == par)
		b.loc[m, "threat"] = b.loc[m, "runner"].map(threat[(era, par)]).values
		if era in thr_eff:
			te = thr_eff[era][1 - par] if par == 1 else thr_eff[era][0]
			# ea = odd-day fit, eb = even-day fit: odd rows take the even-day estimate
			te = thr_eff[era][1] if par == 1 else thr_eff[era][0]
			b.loc[m, "tdraw"] = b.loc[m, "runner"].map(te).values
b["threat"] = b.threat.fillna(0.0)
b["tdraw"] = b.tdraw.fillna(0.0)
val = b.groupby(["season", "ev0"]).dre.transform("mean")
b["yval"] = val
b["hit"] = b.ev0.isin(["1B", "2B", "3B", "HR"]).astype(float)
b["bb"] = (b.walk == 1).astype(float)
b["kk"] = (b.k == 1).astype(float)
b["hand"] = b.bathand + b.pithand
base = b["loc"].fillna("").str.replace(r"[SMDLX+\-]", "", regex=True)
b["right"] = base.isin(["3", "34", "4"]) & ~b["loc"].fillna("").str.contains("M")
BF = {"batter": ("batter", 300.0), "pitcher": ("pitcher", 300.0)}
BCTX = ["season", "outs_pre", "r3", "inn_b", "sc_b", "hand"]


def slope(df, y, x, label, B=300):
	ey, fy, _ = fit(df, y, None, BF, BCTX)
	ex, fx, _ = fit(df, x, None, BF, BCTX)
	ry = df[y].to_numpy(float) - fy; rx = df[x].to_numpy(float) - fx
	g = pd.DataFrame({"r": df.runner.values, "xy": rx * ry, "xx": rx * rx}).groupby("r").sum()
	s0 = g.xy.sum() / g.xx.sum()
	rng = np.random.default_rng(3)
	bs = [ (lambda ix: g.xy.values[ix].sum() / g.xx.values[ix].sum())(rng.integers(0, len(g), len(g))) for _ in range(B)]
	lo, hi = np.percentile(bs, [2.5, 97.5])
	P(f"  {label}: slope {s0:+.4f} per unit of {x} [{lo:+.4f}, {hi:+.4f}]  (n={len(df)}, runners={len(g)})")
	return s0, lo, hi


for era in ERAS:
	sub = b[b.era == era].reset_index(drop=True)
	sd_t = sub.groupby("runner").threat.first().std()
	P(f"\n[{era}] PAs with runner on first, second open: {len(sub)}; SD of runner threat across runners {sd_t:.4f} attempts/opp")
	out = {}
	for y in ["yval", "hit", "bb", "kk"]:
		out[y] = slope(sub, y, "threat", f"batter {y}")
	# size: top-threat runner (+2 SD) vs average, per season of PAs behind him
	pas = sub.groupby(["season", "runner"]).size().groupby("season").apply(lambda s: s.nlargest(150).median()).median()
	P(f"  size: a +2 SD threat runner changes batters' run value by {out['yval'][0]*2*sd_t*pas:+.2f} runs/season "
	  f"[{out['yval'][1]*2*sd_t*pas:+.2f}, {out['yval'][2]*2*sd_t*pas:+.2f}] over {pas:.0f} PAs behind him")
	if era in thr_eff or True:
		sub2 = sub[sub.season >= 2003].reset_index(drop=True)
		if sub2.tdraw.std() > 0:
			slope(sub2, "yval", "tdraw", "batter yval on runner's throw-draw rate")
	# hole maker: ground balls in play
	gb = sub[(sub.bip == 1) & (sub.ground == 1)].reset_index(drop=True)
	for h in ["L", "R"]:
		g2 = gb[gb.bathand == h].reset_index(drop=True)
		slope(g2, "hit", "threat", f"hole maker: {h}HB grounder hit rate")
		g2 = g2.assign(rs=g2.right.astype(float))
		slope(g2, "rs", "threat", f"hole maker: {h}HB grounder right-side share")
	# runner identity as a factor in batter outcome (reliability)
	vc = varcomp(sub, "yval", None, {"runner": ("runner", 1), "batter": ("batter", 1), "pitcher": ("pitcher", 1)}, BCTX,
	             {"runner": 150, "batter": 150, "pitcher": 150})
	P(f"  runner as a factor in the batter's run value: tau={np.sqrt(max(vc['runner'][0],0)):.4f} runs/PA, raw odd/even r={vc['runner'][1]:.2f} (n={vc['runner'][2]}); "
	  f"batter tau={np.sqrt(max(vc['batter'][0],0)):.4f}")
