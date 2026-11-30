"""Seam 1 (and seam 5's offensive side): batter vs runner credit on advancement plays, checked against
the runner's measured sprint speed.

For each advancement opportunity (first-to-third or -home on a single, second-to-home on a single,
first-to-home on a double, tag-ups from third and from second on a caught fly), the play's leftover
L = dRE - mean dRE of that opportunity type in that base-out state is what the runner/batter split shares.
L is regressed on physical or recorded descriptors that belong to one player each:
  runner part  : focal runner's sprint speed (Statcast, same season)
  batter part  : batter's sprint speed and the batted ball (Retrosheet location code incl. depth, hit type)
  fielder part : the fielding outfielder's measured arm strength (2020+, where Savant publishes it)
  other runners: speeds of the other runners on the play (a runner-side part, but not the focal runner's)
Each part's share of the explained variance (cov(part, prediction) / var(prediction)) is the runner share
that minimises credit landing on the wrong player (derivation in RESULT.md). Pre-declared split: the
coefficients are fitted on odd seasons and the shares measured on even seasons (2020 left out).
Player-season checks then ask whether each rule's credit lines up with the receiving player's speed and not
with the other player's descriptors. Run from the worktree root (one core, ~2 GB)."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import lib  # noqa: E402

OUT = lib.HERE / "results"
OUT.mkdir(exist_ok=True)


def opportunities(d: pd.DataFrame) -> pd.DataFrame:
	"""One row per focal runner per opportunity, with the play's leftover L."""
	hit_none = (d.single + d.double + d.triple + d.hr + d.roe) == 0
	caught_fly = (d.fly == 1) & hit_none & (d.db == 0) & (d.outs_pre < 2) & (d.nerr == 0)
	defs = {
		"1B_r1": (d.single == 1) & d.br1_pre.notna(), "1B_r2": (d.single == 1) & d.br2_pre.notna(),
		"2B_r1": (d.double == 1) & d.br1_pre.notna(), "tag_r3": caught_fly & d.br3_pre.notna(),
		"tag_r2": caught_fly & d.br2_pre.notna() & d.br3_pre.isna(),
	}
	rows = []
	for k, m in defs.items():
		base = k[-1]
		x = d[m].copy()
		x["opp"] = k
		x["runner"] = x[f"br{base}_pre"]
		x["rdest"] = x[f"d{base}"]
		x["others"] = [[r for r in rr if isinstance(r, str) and r != f] for rr, f in zip(x[["br1_pre", "br2_pre", "br3_pre"]].to_numpy(), x.runner)]
		rows.append(x)
	o = pd.concat(rows, ignore_index=True)
	o["L"] = o.dre - o.groupby(["season", "opp", "s_pre"]).dre.transform("mean")
	return o


def main() -> None:
	d = lib.load(cols=["gid", "date", "season", "batter", "single", "double", "triple", "hr", "roe", "fly", "db", "d1", "d2", "d3", "outs_pre", "nerr",
		"br1_pre", "br2_pre", "br3_pre", "dre", "s_pre", "loc", "hittype", "firstf", "f7", "f8", "f9"])
	o = opportunities(d)
	del d
	sp = lib.speed().set_index(["pid", "season"]).spd
	mean_sp = sp.groupby(level="season").mean()
	key = lambda ids: pd.MultiIndex.from_arrays([ids, o.season])  # noqa: E731
	o["rs"] = sp.reindex(key(o.runner)).to_numpy()
	o["bs"] = sp.reindex(key(o.batter)).to_numpy()
	o["rs_miss"] = o.rs.isna().astype(float)
	o["bs_miss"] = o.bs.isna().astype(float)
	o["rs"] = o.rs.fillna(o.season.map(mean_sp)) - o.season.map(mean_sp)
	o["bs"] = o.bs.fillna(o.season.map(mean_sp)) - o.season.map(mean_sp)
	ex = o[["others", "season"]].explode("others").dropna(subset=["others"])
	ex["v"] = sp.reindex(pd.MultiIndex.from_arrays([ex.others, ex.season])).to_numpy() - ex.season.map(mean_sp).to_numpy()
	o["os"] = ex.v.groupby(level=0).sum().reindex(o.index).fillna(0).to_numpy()
	o["nothers"] = o.others.map(len).astype(float)
	# outfield arm (Savant arm strength, mph), for the fielder who first touched the ball if an outfielder
	arm = lib.savant_board("arm")
	arm["armv"] = pd.to_numeric(arm.arm_of, errors="coerce").fillna(pd.to_numeric(arm.arm_overall, errors="coerce"))
	arm = arm.dropna(subset=["armv"]).drop_duplicates(["pid", "season"]).set_index(["pid", "season"]).armv
	fpid = np.where(o.firstf == 7, o.f7, np.where(o.firstf == 8, o.f8, np.where(o.firstf == 9, o.f9, None)))
	o["arm"] = arm.reindex(pd.MultiIndex.from_arrays([fpid, o.season])).to_numpy()
	arm_years = sorted(arm.index.get_level_values("season").unique())
	o["arm_miss"] = o.arm.isna().astype(float)
	o["arm"] = (o.arm - o.groupby("season").arm.transform("mean")).fillna(0)
	o["loc"] = o["loc"].fillna("na")
	report = {"n_opps": o.opp.value_counts().to_dict(), "arm_years": [int(y) for y in arm_years]}

	res = {}
	cached = OUT / "advance_decomp.json"
	if cached.exists():
		report = json.loads(cached.read_text())
	for k in [] if cached.exists() else ["1B_r1", "1B_r2", "2B_r1", "tag_r3", "tag_r2", "ALL"]:
		x = o if k == "ALL" else o[o.opp == k]
		x = x.reset_index(drop=True)
		for arm_on in (False, True):
			xx = x[x.season.isin(arm_years)].reset_index(drop=True) if arm_on else x
			res[(k, arm_on)] = decompose(xx, arm_on, by_opp=(k == "ALL"))
			print(k, arm_on, json.dumps(res[(k, arm_on)]["shares"]), flush=True)
	if not cached.exists():
		report["decomp"] = {f"{k}|arm={a}": v for (k, a), v in res.items()}
		(OUT / "advance_decomp.json").write_text(json.dumps(report, indent=1, default=float))
	report["player"] = player_checks(o)
	(OUT / "advance.json").write_text(json.dumps(report, indent=1, default=float))
	print(json.dumps(report["player"], indent=1, default=float))


def design(x: pd.DataFrame, arm_on: bool, by_opp: bool):
	"""Columns grouped by whose part they are."""
	ctx = ["opp"] if by_opp else []
	ball = lib.dummies(x, ["loc", "hittype"] + (["opp"] if by_opp else []), 30)  # batted ball (batter); opp mix is context
	if arm_on:  # "no measured arm" mostly means an infielder fielded it: that is where the ball went, so it is the ball's
		ball = np.c_[ball, x.arm_miss]
	parts = {
		"runner": np.c_[x.rs, x.rs_miss] if not by_opp else np.c_[x.rs, x.rs_miss, lib.dummies(x, ["opp"], 1) * x.rs.to_numpy()[:, None]],
		"batter_speed": np.c_[x.bs, x.bs_miss],
		"ball": ball,
		"other_runners": np.c_[x.os, x.nothers],
		"outs": lib.dummies(x, ["outs_pre"], 1),
	}
	if arm_on:
		parts["arm"] = x[["arm"]].to_numpy()
	return parts


def decompose(x: pd.DataFrame, arm_on: bool, by_opp: bool, B: int = 200) -> dict:
	parts = design(x, arm_on, by_opp)
	names = list(parts)
	X = np.hstack([np.ones((len(x), 1))] + [parts[n] for n in names]).astype(np.float64)
	idx = np.cumsum([1] + [parts[n].shape[1] for n in names])
	y = x.L.to_numpy()
	fit = x.season.isin([2017, 2019, 2021, 2023, 2025]).to_numpy()
	ev = x.season.isin([2016, 2018, 2022, 2024]).to_numpy()

	def shares(bfit, rows):
		comp = {n: X[rows, idx[i]:idx[i + 1]] @ bfit[idx[i]:idx[i + 1]] for i, n in enumerate(names)}
		yh = sum(comp.values())
		vy = np.var(yh)
		out = {n: float(np.cov(c, yh)[0, 1] / vy) for n, c in comp.items()}
		out["R2_test"] = float(1 - np.var(y[rows] - yh - (y[rows] - yh).mean()) / np.var(y[rows]))
		# runner share among the two players this seam splits (focal runner vs batter incl. ball)
		rb = out["runner"] + 0  # other runners and outs are not this runner's or batter's; arm is the defence's
		bb = out["batter_speed"] + out["ball"]
		out["s_star_runner_vs_batter"] = float(rb / (rb + bb))
		return out, comp

	b = lib.ols(X[fit], y[fit])
	sh, comp = shares(b, ev)
	coef = {"runner_per_ftps": float(b[idx[names.index("runner")]]), "batter_speed_per_ftps": float(b[idx[names.index("batter_speed")]])}
	if arm_on:
		coef["arm_per_mph"] = float(b[idx[names.index("arm")]])
	# bootstrap over games, by blocks: games are dealt into 400 random blocks; each block's X'X and X'y are
	# precomputed, and a replicate resamples blocks (fit side) and refits; shares are measured on the test games
	# of the drawn blocks
	rng = np.random.default_rng(1)
	gcode = pd.factorize(x.gid)[0]
	blk = rng.integers(0, 400, gcode.max() + 1)[gcode]
	K = X.shape[1]
	XtX = np.zeros((400, K, K))
	Xty = np.zeros((400, K))
	for k in range(400):
		m = fit & (blk == k)
		XtX[k] = X[m].T @ X[m]
		Xty[k] = X[m].T @ y[m]
	bs = []
	for _ in range(B):
		w = np.bincount(rng.integers(0, 400, 400), minlength=400).astype(float)
		bb_ = np.linalg.solve(np.tensordot(w, XtX, 1) + 1e-8 * np.eye(K), w @ Xty)
		sh_b, _ = shares(bb_, ev & (w[blk] > 0))
		bs.append([sh_b["s_star_runner_vs_batter"], sh_b["runner"], sh_b["ball"] + sh_b["batter_speed"], sh_b.get("arm", np.nan), bb_[idx[names.index("runner")]]])
	bs = np.array(bs)
	ci = {k: [float(np.nanpercentile(bs[:, i], 2.5)), float(np.nanpercentile(bs[:, i], 97.5))] for i, k in enumerate(["s_star", "runner", "batter", "arm", "runner_coef"])}
	return {"n_fit": int(fit.sum()), "n_test": int(ev.sum()), "shares": sh, "coef": coef, "ci": ci, "sd_L": float(y.std())}


def player_checks(o: pd.DataFrame) -> dict:
	"""Player-season level, all seasons except 2020: does each rule's credit follow the receiver's speed?

	The batter-side physical part is summarised by bq = the batted-ball part of L (the ball dummies fitted on
	all opportunities, odd seasons), i.e. how much the ball itself was worth for advancement."""
	o = o[o.season != 2020].reset_index(drop=True)
	parts = design(o, False, True)
	names = list(parts)
	X = np.hstack([np.ones((len(o), 1))] + [parts[n] for n in names])
	idx = np.cumsum([1] + [parts[n].shape[1] for n in names])
	fm = o.season.isin([2017, 2019, 2021, 2023, 2025]).to_numpy()
	b = lib.ols(X[fm], o.L.to_numpy()[fm])
	part = {n: X[:, idx[i]:idx[i + 1]] @ b[idx[i]:idx[i + 1]] for i, n in enumerate(names)}
	o["a_hat"] = part["runner"]
	o["b_hat"] = part["ball"] + part["batter_speed"]
	sp = lib.speed().set_index(["pid", "season"]).spd
	run = o.groupby(["runner", "season"]).agg(n=("L", "size"), L=("L", "sum"), a=("a_hat", "sum"), bq=("b_hat", "mean"))
	bat = o.groupby(["batter", "season"]).agg(n=("L", "size"), L=("L", "sum"), b=("b_hat", "sum"), rq=("rs", "mean"), rmiss=("rs_miss", "mean"))
	run["spd"] = sp.reindex(run.index).to_numpy()
	bat["spd"] = sp.reindex(bat.index).to_numpy()
	r = run[(run.n >= 20) & run.spd.notna()]
	bt = bat[(bat.n >= 20) & (bat.rmiss < 0.5)]
	out = {
		"n_runner_seasons": int(len(r)), "n_batter_seasons": int(len(bt)),
		"corr_runnerL_per_opp_vs_own_speed": lib.wcorr(r.L / r.n, r.spd, r.n),
		"corr_runnerL_per_opp_vs_ball_quality_of_his_batters": lib.wcorr(r.L / r.n, r.bq, r.n),
		"corr_batterL_per_opp_vs_speed_of_runners_ahead": lib.wcorr(bt.L / bt.n, bt.rq, bt.n),
		"corr_batterL_per_opp_vs_own_ball_part": lib.wcorr(bt.L / bt.n, bt.b / bt.n, bt.n),
		"corr_batterL_per_opp_vs_own_speed": lib.wcorr(bt.L / bt.n, bt.spd, bt.n),
	}
	# odd/even-day reliability of runner leftover per opportunity: is it a repeatable trait?
	o["oddday"] = (pd.to_numeric(o.date) % 2).astype(int)
	h = o.groupby(["runner", "season", "oddday"]).agg(n=("L", "size"), L=("L", "sum")).unstack("oddday")
	h = h[(h[("n", 0)] >= 10) & (h[("n", 1)] >= 10)]
	out["oddeven_r_runnerL_per_opp"] = lib.wcorr(h[("L", 0)] / h[("n", 0)], h[("L", 1)] / h[("n", 1)])
	hb = o.groupby(["batter", "season", "oddday"]).agg(n=("L", "size"), L=("L", "sum")).unstack("oddday")
	hb = hb[(hb[("n", 0)] >= 10) & (hb[("n", 1)] >= 10)]
	out["oddeven_r_batterL_per_opp"] = lib.wcorr(hb[("L", 0)] / hb[("n", 0)], hb[("L", 1)] / hb[("n", 1)])
	# misattribution per player-season under each runner share s (systematic part only: a_hat, b_hat)
	ply = pd.DataFrame({"rL": run.L, "ra": run.a, "rb": run.bq * run.n}).join(pd.DataFrame({"bL": bat.L, "bb": bat.b}).rename_axis(run.index.names), how="outer").fillna(0)
	o_sys_r = o.groupby(["runner", "season"])[["a_hat", "b_hat"]].sum().sum(axis=1)
	o_sys_b = o.groupby(["batter", "season"])[["a_hat", "b_hat"]].sum().sum(axis=1).rename_axis(["runner", "season"])
	ply["sys_r"] = o_sys_r.reindex(ply.index).fillna(0)
	ply["sys_b"] = o_sys_b.reindex(ply.index).fillna(0)
	ply["true"] = ply.ra + ply.bb
	ply["tot_n"] = run.n.reindex(ply.index).fillna(0) + bat.n.reindex(ply.index.rename(["batter", "season"])).fillna(0).to_numpy()
	reg = ply[ply.tot_n >= 60]
	mis = {}
	for s in [0.0, 0.25, 0.5, 0.75, 1.0]:
		cred = s * reg.sys_r + (1 - s) * reg.sys_b
		mis[str(s)] = float(np.sqrt(np.mean((cred - reg.true) ** 2)))
	out["rms_misattributed_runs_per_player_season_by_runner_share"] = mis
	grid = np.round(np.arange(0, 1.0001, 0.05), 2)
	M = np.stack([(s * reg.sys_r + (1 - s) * reg.sys_b - reg.true).to_numpy() ** 2 for s in grid], 1)
	out["best_runner_share_player_level"] = float(grid[M.mean(0).argmin()])
	pid = reg.index.get_level_values(0).to_numpy()
	rng = np.random.default_rng(9)
	u, inv = np.unique(pid, return_inverse=True)
	S = np.zeros((len(u), len(grid)))
	np.add.at(S, inv, M)
	best = [grid[(np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u)) @ S).argmin()] for _ in range(1000)]
	out["ci_best_runner_share_player_level"] = [float(np.percentile(best, 2.5)), float(np.percentile(best, 97.5))]
	for lab, yrs in (("odd", [2017, 2019, 2021, 2023, 2025]), ("even", [2016, 2018, 2022, 2024])):
		mm = reg.index.get_level_values(1).isin(yrs)
		out[f"best_runner_share_player_level_{lab}"] = float(grid[M[mm].mean(0).argmin()])
	out["n_players_misattr"] = int(len(reg))
	# how many runs move between players when the rule changes from s=1 to s=0.5 (actual L, not just systematic)
	mv = 0.5 * (reg.rL - reg.bL)
	out["sd_runs_moved_s1_to_s05"] = float(mv.std())
	out["p95_abs_runs_moved_s1_to_s05"] = float(mv.abs().quantile(0.95))
	out["sd_runner_L_season"] = float(reg.rL.std())
	out["sd_batter_L_season"] = float(reg.bL.std())
	# owner's runner-presence credit (prior study, slot / base-open weights): speed and contamination checks
	pr = pd.read_parquet(lib.WAR / "presence.parquet")
	pr = pr[pr.season >= 2016].groupby(["player", "season"])[["p_adv", "opp"]].sum()
	pr = pr[pr.opp >= 40]
	pr["spd"] = sp.reindex(pr.index).to_numpy()
	pr["bq"] = run.bq.reindex(pr.index.rename(["runner", "season"])).to_numpy()
	pr = pr.dropna()
	out["presence_n"] = int(len(pr))
	out["corr_presence_per_opp_vs_own_speed"] = lib.wcorr(pr.p_adv / pr.opp, pr.spd, pr.opp)
	out["corr_presence_per_opp_vs_ball_quality_of_his_batters"] = lib.wcorr(pr.p_adv / pr.opp, pr.bq, pr.opp)
	# bootstrap the two key player-level correlations over players
	rr = r.reset_index()
	g = rr.runner.to_numpy()
	lo_hi = lib.cluster_boot(g, lambda ix: lib.wcorr((rr.L / rr.n).to_numpy()[ix], rr.spd.to_numpy()[ix], rr.n.to_numpy()[ix]), B=300)
	out["ci_corr_runnerL_vs_own_speed"] = lo_hi
	bb = bt.reset_index()
	out["ci_corr_batterL_vs_runner_speed"] = lib.cluster_boot(bb.batter.to_numpy(), lambda ix: lib.wcorr((bb.L / bb.n).to_numpy()[ix], bb.rq.to_numpy()[ix], bb.n.to_numpy()[ix]), B=300)
	out["ci_corr_runnerL_vs_ball_quality"] = lib.cluster_boot(g, lambda ix: lib.wcorr((rr.L / rr.n).to_numpy()[ix], rr.bq.to_numpy()[ix], rr.n.to_numpy()[ix]), B=300)
	# top/bottom 10 runner-seasons by leftover (our own derived stat) for the sanity check
	nm = lib.register().set_index("key_retro")
	top = r.assign(name=[f"{nm.name_first.get(p, '')} {nm.name_last.get(p, '')}" for p, _ in r.index]).sort_values("L")
	out["top10_runner_L"] = [(n, int(s), round(L, 1), round(sp_, 1)) for (p, s), n, L, sp_ in zip(top.index[::-1][:10], top.name[::-1][:10], top.L[::-1][:10], top.spd[::-1][:10])]
	out["bottom10_runner_L"] = [(n, int(s), round(L, 1), round(sp_, 1)) for (p, s), n, L, sp_ in zip(top.index[:10], top.name[:10], top.L[:10], top.spd[:10])]
	return out


if __name__ == "__main__":
	main()
