"""Seam 5: outfield arms. On the advancement opportunities of advance.py where an outfielder fielded the ball
(2020-2025, where Savant publishes measured arm strength), compare rules for crediting the outfielder:
  R1 kills only       : runner outs on the bases started by his throw (Retrosheet brout = his position)
  R2 holds and kills  : minus the whole play leftover L on balls he fielded
  R3 adjusted         : minus the part of L left after the runner's speed, the batted ball and the outs
against his measured arm strength (should line up) and against the speed of the runners and the quality of
the balls he faced (should not). Seasons pooled except 2020; the R3 adjustment is fitted on odd seasons only,
and the correlations are reported for even seasons and all seasons. Run from the worktree root."""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import advance  # noqa: E402
import lib  # noqa: E402


def main() -> None:
	yrs = [2021, 2022, 2023, 2024, 2025]
	d = lib.load(yrs, cols=["gid", "date", "season", "batter", "single", "double", "triple", "hr", "roe", "fly", "db", "d1", "d2", "d3", "outs_pre", "nerr",
		"br1_pre", "br2_pre", "br3_pre", "dre", "s_pre", "loc", "hittype", "firstf", "f7", "f8", "f9", "brout1", "brout2", "brout3"])
	o = advance.opportunities(d)
	del d
	o = o[o.firstf.between(7, 9)].reset_index(drop=True)
	sp = lib.speed().drop_duplicates(["pid", "season"]).set_index(["pid", "season"]).spd
	o["rs"] = sp.reindex(pd.MultiIndex.from_arrays([o.runner, o.season])).to_numpy()
	o["rs_miss"] = o.rs.isna().astype(float)
	o["rs"] = (o.rs - o.groupby("season").rs.transform("mean")).fillna(0)
	o["of"] = np.where(o.firstf == 7, o.f7, np.where(o.firstf == 8, o.f8, o.f9))
	base = o.opp.str[-1].astype(int)
	bo = np.select([base == 1, base == 2, base == 3], [o.brout1, o.brout2, o.brout3])
	o["kill"] = ((o.rdest == 0) & (bo == o.firstf)).astype(float)
	arm = lib.savant_board("arm")
	arm["armv"] = pd.to_numeric(arm.arm_of, errors="coerce").fillna(pd.to_numeric(arm.arm_overall, errors="coerce"))
	arm = arm.dropna(subset=["armv"]).drop_duplicates(["pid", "season"]).set_index(["pid", "season"]).armv
	o["arm"] = arm.reindex(pd.MultiIndex.from_arrays([o["of"], o.season])).to_numpy()
	# residual leftover after runner speed, ball and outs (fit on odd seasons)
	Db = lib.dummies(o, ["loc", "hittype"], 30)
	X = np.hstack([np.ones((len(o), 1)), o[["rs", "rs_miss"]].to_numpy(), Db, lib.dummies(o, ["opp", "outs_pre"], 1)])
	fit = o.season.isin([2021, 2023, 2025]).to_numpy()
	b = lib.ols(X[fit], o.L.to_numpy()[fit])
	o["Lres"] = o.L - X @ b
	o["ballq"] = Db @ b[3:3 + Db.shape[1]]  # the batted ball's part (the batter's)
	kv = float(o[o.kill == 1].L.mean())
	rep = {"n_opps_of": int(len(o)), "kill_rate": float(o.kill.mean()), "mean_L_on_kill": kv}
	f = o.groupby(["of", "season"]).agg(n=("L", "size"), kills=("kill", "sum"), L=("L", "sum"), Lres=("Lres", "sum"), rq=("rs", "mean"), bq=("ballq", "mean"), arm=("arm", "first"))
	f = f[(f.n >= 25) & f.arm.notna()]
	f["R1"] = f.kills * (-kv) / f.n
	f["R2"] = -f.L / f.n
	f["R3"] = -f.Lres / f.n
	rep["n_of_seasons"] = int(len(f))
	ff = f.reset_index()
	for r in ("R1", "R2", "R3"):
		for lab, rows in (("all", np.ones(len(ff), bool)), ("even", ff.season.isin([2022, 2024]).to_numpy())):
			x = ff[rows]
			rep[f"{r}_{lab}"] = {
				"corr_arm": lib.wcorr(x[r], x.arm, x.n),
				"ci_corr_arm": lib.cluster_boot(x["of"].to_numpy(), lambda ix: lib.wcorr(x[r].to_numpy()[ix], x.arm.to_numpy()[ix], x.n.to_numpy()[ix]), B=300),
				"corr_runner_speed_faced": lib.wcorr(x[r], x.rq, x.n),
				"corr_ball_quality_faced": lib.wcorr(x[r], x.bq, x.n),
			}
		rep[f"sd_runs_season_{r}"] = float((f[r] * f.n).std())
	# odd/even-day reliability of each rule's per-opportunity credit (is it a trait at all?)
	o["oddday"] = (pd.to_numeric(o.date) % 2).astype(int)
	o["R2p"], o["R3p"] = -o.L, -o.Lres
	o["R1p"] = o.kill * (-kv)
	h = o.groupby(["of", "season", "oddday"]).agg(n=("L", "size"), R1=("R1p", "sum"), R2=("R2p", "sum"), R3=("R3p", "sum")).unstack("oddday")
	h = h[(h[("n", 0)] >= 15) & (h[("n", 1)] >= 15)]
	for r in ("R1", "R2", "R3"):
		rep[f"oddeven_r_{r}"] = lib.wcorr(h[(r, 0)] / h[("n", 0)], h[(r, 1)] / h[("n", 1)])
	# arm dose-response: runner advance and kill rate by arm tier, adjusted residual
	tiers = pd.qcut(o.arm, 5, labels=False)
	rep["arm_quintile_mph"] = [float(o.arm[tiers == q].mean()) for q in range(5)]
	rep["arm_quintile_kill_rate"] = [float(o.kill[tiers == q].mean()) for q in range(5)]
	rep["arm_quintile_mean_Lres"] = [float(o.Lres[tiers == q].mean()) for q in range(5)]
	rep["arm_quintile_n"] = [int((tiers == q).sum()) for q in range(5)]
	gq = (o.of + o.season.astype(str)).to_numpy()
	ok = tiers.notna().to_numpy()
	oo = o[ok].reset_index(drop=True)
	tq = tiers[ok].to_numpy()
	rep["ci_Lres_top_minus_bottom_quintile"] = lib.cluster_boot(gq[ok], lambda ix: float(oo.Lres.to_numpy()[ix][tq[ix] == 4].mean() - oo.Lres.to_numpy()[ix][tq[ix] == 0].mean()), B=300)
	nm = lib.register().set_index("key_retro")
	top = f.sort_values("R3", ascending=False)
	rep["top10_R3_runs"] = [(f"{nm.name_first.get(p, '')} {nm.name_last.get(p, '')}", int(s), round(float(v * n), 1), float(a)) for (p, s), v, n, a in zip(top.index[:10], top.R3[:10], top.n[:10], top.arm[:10])]
	(lib.HERE / "results" / "arms.json").write_text(json.dumps(rep, indent=1, default=float))
	print(json.dumps(rep, indent=1, default=float))


if __name__ == "__main__":
	main()
