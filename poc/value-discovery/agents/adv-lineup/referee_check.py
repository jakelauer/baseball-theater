"""Adversarial re-run of lineup-card's lineup-card referee (offence side + baserunning + starter's BIP residual).

Run from the worktree root:  python3 poc/value-discovery/agents/adv-lineup/referee_check.py

Written independently of lineup-card's code. Differences on purpose: a different fold hash (md5, not crc32),
my own league baselines (no park term; home/away is absorbed by putting home in the fixed-effect cell),
my own starter extraction. Same idea: per team-game, x = sum over the starting nine of
(rate from the other folds of the season, shrunk) x (league-average PA for that lineup slot);
y = team-game outcome; both demeaned within team-season-fold-home cells; slope and fit at slope 1.
Ballast chosen on 1998-2014; scored on 2015-2025; 2020 dropped. Bootstrap over team-seasons (paired).
Writes results/referee_check.json.
"""
from __future__ import annotations

import hashlib
import json
import pathlib

import numpy as np
import pandas as pd

W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = pathlib.Path(__file__).resolve().parent
RES = HERE / "results"
RES.mkdir(exist_ok=True)
NF = 5
KB = (100, 200, 400, 800, 1600, 3200)
OUT: dict = {}


def fold(g: pd.Series) -> np.ndarray:
	u = pd.Series(g.unique())
	m = dict(zip(u, [int(hashlib.md5(x.encode()).hexdigest(), 16) % NF for x in u]))
	return g.map(m).to_numpy()


def load():
	gi = pd.read_csv(W / "retrosheet" / "gameinfo.zip", usecols=["gid", "gametype", "season", "hometeam"], low_memory=False, encoding="latin-1")
	gi = gi[(gi.gametype == "regular") & gi.season.between(1998, 2025) & (gi.season != 2020)]
	reg = set(gi.gid)
	b = pd.read_parquet(W / "credit" / "bat.parquet", columns=["gid", "team", "player", "season", "pa", "pa_p", "bat_lw", "bat_exp", "re_bat", "br", "re_run", "gdp", "dpopp"])
	b = b[b.gid.isin(reg)].reset_index(drop=True)
	isp = b.pa_p > b.pa / 2
	npb = b[~isp]
	per = lambda c: b.season.map(npb.groupby("season")[c].sum() / npb.groupby("season").pa.sum())
	dpr = b.season.map(npb.groupby("season").gdp.sum() / npb.groupby("season").dpopp.sum())
	c = pd.DataFrame({"gid": b.gid, "team": b.team, "player": b.player, "season": b.season, "pa": b.pa.astype(float)})
	c["lw"] = b.bat_lw - b.pa * per("bat_lw")
	c["dp"] = -0.37 * (b.gdp - b.dpopp * dpr)
	c["br"] = b.br - b.pa * per("br")
	c["bres"] = (b.re_bat - b.bat_exp) - b.pa * per("re_bat") + b.pa * per("bat_exp")  # batter-of-the-play residual
	c["run_np"] = b.re_run - b.pa * per("re_run")                                      # non-PA running events (both credit rules give these to the runner)
	c["brun_pa"] = c.br - c.run_np                                                     # runner's share of PA-play residuals
	c["ours"] = c.lw + c.dp + c.br
	c["re24"] = (b.re_bat + b.re_run) - b.pa * (per("re_bat") + per("re_run"))
	c["brbat"] = c.lw + c.dp + c.bres + c.run_np
	c["nobr"] = c.lw + c.dp
	c.loc[isp.to_numpy(), ["lw", "dp", "br", "bres", "run_np", "brun_pa", "ours", "re24", "brbat", "nobr"]] = 0.0  # pitchers batting: not a lineup choice
	# team-game table
	tg = c.groupby(["gid", "team", "season"], as_index=False)[["pa", "ours", "re24", "brbat", "br", "bres", "run_np", "brun_pa"]].sum()
	gr = pd.read_csv(W / "retrosheet" / "gameinfo.zip", usecols=["gid", "visteam", "hometeam", "vruns", "hruns"], low_memory=False, encoding="latin-1").drop_duplicates("gid")
	tg = tg.merge(gr, on="gid")
	tg["home"] = (tg.team == tg.hometeam).astype(int)
	tg["runs"] = np.where(tg.home == 1, tg.hruns, tg.vruns).astype(float)
	tg["opp"] = np.where(tg.home == 1, tg.visteam, tg.hometeam)
	tg["fold"] = fold(tg.gid)
	# starters: first PA seen in each lineup slot
	st = []
	for y in sorted(tg.season.unique()):
		e = pd.read_parquet(W / "events" / f"{y}.parquet", columns=["gid", "batteam", "pitteam", "batter", "lp", "bat_f", "pa", "pitcher", "pithand"])
		e = e[e.gid.isin(reg)]
		f = e[(e.pa == 1) & e.lp.between(1, 9)].drop_duplicates(["gid", "batteam", "lp"])
		w = f.pivot(index=["gid", "batteam"], columns="lp", values="batter")
		w.columns = [f"b{int(k)}" for k in w.columns]
		pz = f.pivot(index=["gid", "batteam"], columns="lp", values="bat_f")
		pz.columns = [f"p{int(k)}" for k in pz.columns]
		x = w.join(pz).reset_index()
		st.append(x)
		print(y, end=" ", flush=True)
	print()
	st = pd.concat(st, ignore_index=True).rename(columns={"batteam": "team"})
	tg = tg.merge(st, on=["gid", "team"], how="inner")
	# opposing starter's hand
	hands = []
	for y in sorted(tg.season.unique()):
		e = pd.read_parquet(W / "events" / f"{y}.parquet", columns=["gid", "batteam", "pithand"])
		hands.append(e.drop_duplicates(["gid", "batteam"]))
	h = pd.concat(hands).rename(columns={"batteam": "team", "pithand": "opp_hand"})
	tg = tg.merge(h, on=["gid", "team"], how="left")
	return c, tg


class Boot:
	def __init__(self, ts, mask, n=2000, seed=7):
		self.mask = mask
		self.u, self.inv = np.unique(ts[mask], return_inverse=True)
		rng = np.random.default_rng(seed)
		self.W = np.stack([np.bincount(rng.integers(0, len(self.u), len(self.u)), minlength=len(self.u)) for _ in range(n)]).astype(float)

	def s(self, v):
		return np.bincount(self.inv, weights=v[self.mask], minlength=len(self.u))

	def fit(self, x, y):
		sxx, sxy, syy = self.s(x * x), self.s(x * y), self.s(y * y)
		b = sxy.sum() / sxx.sum()
		bb = (self.W @ sxy) / (self.W @ sxx)
		r1 = 1 - (syy - 2 * sxy + sxx).sum() / syy.sum()
		r1b = 1 - (self.W @ (syy - 2 * sxy + sxx)) / (self.W @ syy)
		return {"b": b, "ci": np.percentile(bb, [2.5, 97.5]), "r1": r1, "r1b": r1b, "bb": bb}

	def multi(self, X, y):
		p = X.shape[1]
		A = np.stack([self.s(X[:, i] * X[:, j]) for i in range(p) for j in range(p)], 1)
		cc = np.stack([self.s(X[:, i] * y) for i in range(p)], 1)
		b = np.linalg.solve(A.sum(0).reshape(p, p), cc.sum(0))
		bb = np.linalg.solve((self.W @ A).reshape(-1, p, p), (self.W @ cc)[:, :, None])[:, :, 0]
		return b, np.percentile(bb, [2.5, 97.5], axis=0)


def demean(v, cell):
	_, inv = np.unique(cell, return_inverse=True)
	return v - (np.bincount(inv, weights=v) / np.bincount(inv))[inv]


def f2(r):
	return f"{r['b']:+.2f} ({r['ci'][0]:+.2f}, {r['ci'][1]:+.2f})"


def main() -> None:
	c, tg = load()
	tg = tg.reset_index(drop=True)
	n = len(tg)
	tg["ts"] = pd.factorize(tg.season.astype(str) + tg.team)[0]
	cell = (tg.ts * NF + tg.fold) * 2 + tg.home
	cell_ts = tg.ts * 2 + tg.home  # team-season (+home) only: lineup-card's "P2 as written" analogue
	tr = (tg.season <= 2014).to_numpy()
	te = ~tr
	OUT["n"] = {"team_games": n, "train": int(tr.sum()), "test": int(te.sum()), "test_team_seasons": int(tg.ts[te].nunique())}
	# player-season-fold sums
	c["fold"] = fold(c.gid)
	pidx = pd.Index(pd.unique(c.player))
	c["pi"] = pidx.get_indexer(c.player)
	seasons = sorted(tg.season.unique())
	smap = {y: i for i, y in enumerate(seasons)}
	c["si"] = c.season.map(smap)
	NP, NS = len(pidx), len(seasons)

	def cube(col):
		a = np.zeros((NS, NP, NF))
		np.add.at(a, (c.si.to_numpy(), c.pi.to_numpy(), c.fold.to_numpy()), c[col].to_numpy())
		return a.sum(-1, keepdims=True) - a  # out-of-fold
	PA = cube("pa")
	# exposure: league-season mean PA of the starter in each slot (from the starter's own row; a constant per season-slot)
	gi_s = tg.season.map(smap).to_numpy()
	B = np.column_stack([pidx.get_indexer(tg[f"b{j}"].fillna("")) for j in range(1, 10)])
	P = np.column_stack([tg[f"p{j}"].to_numpy() for j in range(1, 10)])
	pa_g = c.groupby(["gid", "player"]).pa.sum()
	exp = np.zeros((NS, 9))
	for j in range(9):
		v = pa_g.reindex(pd.MultiIndex.from_arrays([tg.gid, tg[f"b{j + 1}"].fillna("")])).fillna(0).to_numpy()
		exp[:, j] = pd.Series(v).groupby(gi_s).mean().to_numpy()
	fo = tg.fold.to_numpy()
	ok = (B >= 0)
	OUT["starter_match_rate"] = float(ok.mean())

	def X(V, k, m, which=None):
		R = (V + k * m) / (PA + k)
		x = np.zeros(n)
		for j in range(9):
			r = R[gi_s, np.where(ok[:, j], B[:, j], 0), fo]
			use = ok[:, j] & (P[:, j] != 1)
			if which is not None:
				use &= which[:, j]
			x += np.where(use, r * exp[gi_s, j], 0.0)
		return x

	def prior(V):
		tot_v, tot_pa = V.sum(-1) / (NF - 1), PA.sum(-1) / (NF - 1)  # each fold counted NF-1 times in the out-of-fold cube
		ntr = sum(1 for y in seasons if y <= 2014)
		msk = (tot_pa[:ntr] > 0) & (tot_pa[:ntr] < 150)
		return float(tot_v[:ntr][msk].sum() / tot_pa[:ntr][msk].sum())

	Y = {"ours_target": tg.ours.to_numpy(), "re24_target": tg.re24.to_numpy(), "real_runs": tg.runs.to_numpy()}
	Yd = {k: demean(v.astype(float), cell) for k, v in Y.items()}
	bt = Boot(tg.ts.to_numpy(), te)
	r1 = lambda x, y, m: 1 - ((y[m] - x[m]) ** 2).sum() / (y[m] ** 2).sum()
	V = {k: cube(k) for k in ["ours", "re24", "brbat", "nobr", "br", "bres", "run_np", "brun_pa"]}
	M = {k: prior(v) for k, v in V.items()}
	OUT["prior_per_600"] = {k: round(600 * v, 2) for k, v in M.items()}
	# --- 1. systems on three targets; ballast chosen on train against each system's own target choice = ours_target
	sysx, tune = {}, {}
	for k in ["ours", "re24", "brbat", "nobr"]:
		kk = max(KB, key=lambda kb: r1(demean(X(V[k], kb, M[k]), cell), Yd["ours_target"], tr))
		tune[k] = kk
		sysx[k] = demean(X(V[k], kk, M[k]), cell)
	OUT["ballast_train"] = tune
	res = {}
	for tname, y in Yd.items():
		ref = bt.fit(sysx["ours"], y)
		res[tname] = {}
		for k, x in sysx.items():
			r = bt.fit(x, y)
			d = r["r1b"] - ref["r1b"]
			res[tname][k] = {"slope": f2(r), "fit_at1_pct": round(100 * r["r1"], 3), "d_fit_vs_ours_pct": f"{100 * (r['r1'] - ref['r1']):+.3f} ({100 * np.percentile(d, 2.5):+.3f}, {100 * np.percentile(d, 97.5):+.3f})"}
	OUT["systems_by_target"] = res
	# --- 2. sensitivity of the headline slope: ballast and prior
	sens = {}
	for kb in KB:
		for lab, mm in (("lowPT_prior", M["ours"]), ("prior_0", 0.0)):
			r = bt.fit(demean(X(V["ours"], kb, mm), cell), Yd["ours_target"])
			sens[f"k{kb}_{lab}"] = f2(r) + f"; fit {100 * r['r1']:.3f}%"
	OUT["ours_slope_by_ballast_and_prior"] = sens
	# --- 3. the fold-effect artefact, on TRAINING seasons only (was it visible without touching the test seasons?)
	btr = Boot(tg.ts.to_numpy(), tr, n=500)
	xr = X(V["ours"], tune["ours"], M["ours"])
	yv = Y["ours_target"].astype(float)
	OUT["artefact_train"] = {"team_season_FE_only": f2(btr.fit(demean(xr, cell_ts), demean(yv, cell_ts))), "team_season_fold_FE": f2(btr.fit(demean(xr, cell), demean(yv, cell)))}
	OUT["artefact_test"] = {"team_season_FE_only": f2(bt.fit(demean(xr, cell_ts), demean(yv, cell_ts))), "team_season_fold_FE": f2(bt.fit(demean(xr, cell), demean(yv, cell)))}
	# --- 4. placebo: shuffle teammates within team-season (each player carries a random teammate's rate, consistently)
	pl = []
	B0 = B.copy()
	for seed in range(1, 11):
		rng = np.random.default_rng(seed)
		df = pd.DataFrame({"ts": np.repeat(tg.ts.to_numpy(), 9), "p": B0.ravel()})
		u = df.drop_duplicates().copy()
		u["q"] = u.groupby("ts").p.transform(lambda s: rng.permutation(s.to_numpy()))
		B = df.merge(u, on=["ts", "p"], how="left").q.to_numpy().reshape(-1, 9)
		pl.append(bt.fit(demean(X(V["ours"], tune["ours"], M["ours"]), cell), Yd["ours_target"])["b"])
	B = B0
	OUT["placebo_shuffled_slopes"] = {"mean": round(float(np.mean(pl)), 3), "min": round(float(np.min(pl)), 3), "max": round(float(np.max(pl)), 3)}
	# --- 5. endogeneity: who starts vs opposing starter's hand (platoon); cells x opp hand; and stratified
	cell_h = cell * 2 + (tg.opp_hand == "L").to_numpy().astype(int)
	xh = demean(X(V["ours"], tune["ours"], M["ours"]), cell_h)
	OUT["platoon"] = {"cell_x_opp_hand": f2(bt.fit(xh, demean(yv, cell_h)))}
	for hnd in ("L", "R"):
		msk = (tg.opp_hand == hnd).to_numpy()
		b2 = Boot(tg.ts.to_numpy(), te & msk)
		xx, yy = np.zeros(n), np.zeros(n)
		xx[msk] = demean(X(V["ours"], tune["ours"], M["ours"])[msk], cell[msk]); yy[msk] = demean(yv[msk], cell[msk])
		OUT["platoon"][f"vs_{hnd}HP_only"] = f2(b2.fit(xx, yy)) + f"; n={int((te & msk).sum())}"
	# --- 5b. how much of the referee is playing time, not credit? The shrunk rate is
	#     (V + k m)/(PA + k) = [V/(PA + k)] + [k m/(PA + k)]: a credit part and a pure playing-time part.
	kb = tune["ours"]
	Rpt = (kb * M["ours"]) / (PA + kb)  # depends only on how much the player played in other folds

	def Xr(R):
		x = np.zeros(n)
		for j in range(9):
			r = R[gi_s, np.where(ok[:, j], B[:, j], 0), fo]
			x += np.where(ok[:, j] & (P[:, j] != 1), r * exp[gi_s, j], 0.0)
		return x
	x_pt = demean(Xr(Rpt), cell)
	x_cr = demean(Xr(V["ours"] / (PA + kb)), cell)
	r_pt = bt.fit(x_pt, Yd["ours_target"])
	b, ci = bt.multi(np.column_stack([x_cr, x_pt]), Yd["ours_target"])
	r_all = bt.fit(x_cr + x_pt, Yd["ours_target"])
	OUT["playing_time_part"] = {"pt_only_slope": f2(r_pt), "pt_only_fit_at1_pct": round(100 * r_pt["r1"], 3), "full_fit_at1_pct": round(100 * r_all["r1"], 3),
		"joint_credit_part": f"{b[0]:+.2f} ({ci[0, 0]:+.2f}, {ci[1, 0]:+.2f})", "joint_pt_part": f"{b[1]:+.2f} ({ci[0, 1]:+.2f}, {ci[1, 1]:+.2f})",
		"sd_credit_part": round(float(x_cr[te].std()), 3), "sd_pt_part": round(float(x_pt[te].std()), 3)}
	# same split for the RE24 system, against the real-runs target: does ours beat RE24 on the credit part alone?
	for tname in ("ours_target", "real_runs"):
		y = Yd[tname]
		ra = bt.fit(x_cr, y); rb = bt.fit(demean(Xr(V["re24"] / (PA + kb)), cell), y)
		OUT.setdefault("credit_part_only", {})[tname] = {"ours": f2(ra), "re24": f2(rb), "corr_ours_re24_credit_part": round(float(np.corrcoef(x_cr[te], demean(Xr(V["re24"] / (PA + kb)), cell)[te])[0, 1]), 3)}
	# --- 6. regulars vs fill-ins
	ts_ = tg.ts.to_numpy()
	ngames = np.bincount(ts_)
	cnt = pd.DataFrame({"ts": np.repeat(ts_, 9), "p": B.ravel()}).value_counts()
	share = cnt / ngames[cnt.index.get_level_values(0)]
	regset = set(share[share > 0.6].index)
	isreg = np.array([[(t, p) in regset for p in row] for t, row in zip(ts_, B)])
	xa = demean(X(V["ours"], tune["ours"], M["ours"], isreg), cell)
	xb = demean(X(V["ours"], tune["ours"], M["ours"], ~isreg), cell)
	b, ci = bt.multi(np.column_stack([xa, xb]), Yd["ours_target"])
	OUT["regulars_vs_fillins"] = {"regulars": f"{b[0]:+.2f} ({ci[0, 0]:+.2f}, {ci[1, 0]:+.2f})", "fill_ins": f"{b[1]:+.2f} ({ci[0, 1]:+.2f}, {ci[1, 1]:+.2f})",
		"sd_x_regulars": round(float(xa[te].std()), 3), "sd_x_fillins": round(float(xb[te].std()), 3)}
	# with prior 0 (league average), so the fill-ins' level is not set by the low-playing-time prior
	xa0 = demean(X(V["ours"], tune["ours"], 0.0, isreg), cell); xb0 = demean(X(V["ours"], tune["ours"], 0.0, ~isreg), cell)
	b, ci = bt.multi(np.column_stack([xa0, xb0]), Yd["ours_target"])
	OUT["regulars_vs_fillins_prior0"] = {"regulars": f"{b[0]:+.2f} ({ci[0, 0]:+.2f}, {ci[1, 0]:+.2f})", "fill_ins": f"{b[1]:+.2f} ({ci[0, 1]:+.2f}, {ci[1, 1]:+.2f})"}
	# --- 7. baserunning: conservation identity and the runner/batter split
	g = tg
	OUT["conservation_br_vs_batter_rule_max_abs_team_game"] = float((g.br - (g.bres + g.run_np)).abs().max())
	OUT["conservation_runner_PA_share_vs_batter_PA_residual"] = float((g.brun_pa - g.bres).abs().max())
	ybr = demean(g.br.to_numpy(), cell)
	bx = {}
	for k in ["br", "bres", "run_np", "brun_pa"]:
		kk = max(KB, key=lambda kb: r1(demean(X(V[k], kb, M[k]), cell), ybr, tr))
		bx[k] = (kk, demean(X(V[k], kk, M[k]), cell))
	OUT["br_ballast_train"] = {k: v[0] for k, v in bx.items()}
	OUT["br_single"] = {k: f2(bt.fit(v[1], ybr)) for k, v in bx.items()}
	b, ci = bt.multi(np.column_stack([bx["br"][1], bx["bres"][1] + 0]), ybr)
	OUT["br_joint_runner_total_vs_batter_PA_residual"] = {"runner (all running)": f"{b[0]:+.2f} ({ci[0, 0]:+.2f}, {ci[1, 0]:+.2f})", "batter PA residual": f"{b[1]:+.2f} ({ci[0, 1]:+.2f}, {ci[1, 1]:+.2f})"}
	# the contested piece only: PA-play residuals, credited to the runners vs to the batter; non-PA running is common to both rules
	b, ci = bt.multi(np.column_stack([bx["brun_pa"][1], bx["bres"][1], bx["run_np"][1]]), ybr)
	OUT["br_joint_contested_piece"] = {"runner share of PA residuals": f"{b[0]:+.2f} ({ci[0, 0]:+.2f}, {ci[1, 0]:+.2f})", "batter PA residual": f"{b[1]:+.2f} ({ci[0, 1]:+.2f}, {ci[1, 1]:+.2f})", "non-PA running (both rules)": f"{b[2]:+.2f} ({ci[0, 2]:+.2f}, {ci[1, 2]:+.2f})"}
	# fixed common ballast for both contested predictors (so ballast choice cannot decide the contest)
	for kb in (400, 800, 1600):
		xa_ = demean(X(V["brun_pa"], kb, M["brun_pa"]), cell); xb_ = demean(X(V["bres"], kb, M["bres"]), cell)
		b, ci = bt.multi(np.column_stack([xa_, xb_, bx["run_np"][1]]), ybr)
		OUT.setdefault("br_contested_common_ballast", {})[kb] = f"runner {b[0]:+.2f} ({ci[0, 0]:+.2f}, {ci[1, 0]:+.2f}); batter {b[1]:+.2f} ({ci[0, 1]:+.2f}, {ci[1, 1]:+.2f})"
	# stability of each per-PA rate: odd/even fold reliability over player-seasons with 200+ PA in each half
	c["half"] = c.fold % 2
	gp = c[c.season >= 2015].groupby(["season", "player", "half"])[["pa", "br", "bres", "run_np", "brun_pa", "lw"]].sum().unstack("half")
	m2 = (gp[("pa", 0)] >= 200) & (gp[("pa", 1)] >= 200)
	rel = {}
	for k in ["br", "bres", "run_np", "brun_pa", "lw"]:
		a, bq = gp[(k, 0)][m2] / gp[("pa", 0)][m2], gp[(k, 1)][m2] / gp[("pa", 1)][m2]
		rel[k] = round(float(np.corrcoef(a, bq)[0, 1]), 3)
	rel["n_player_seasons"] = int(m2.sum())
	OUT["split_half_reliability_per_pa_2015_2025"] = rel
	(RES / "referee_check.json").write_text(json.dumps(OUT, indent="\t", default=float) + "\n")
	print(json.dumps(OUT, indent=1, default=float))


if __name__ == "__main__":
	main()
