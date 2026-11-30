"""Anatomy of the two pieces that carry the drift: run-distribution shape and same-game pairing.

Run from the worktree root after build_games.py:  python3 -I poc/value-discovery/agents/r2-drift/drift2.py
Regulation runs only, 2020 excluded. Era means are over team-seasons; intervals bootstrap team-seasons (seed 11).
"""
import json
import pathlib
import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
RNG = np.random.default_rng(11)
g = pd.read_parquet(HERE / "scratch" / "team_game.parquet")
g = g[g.season != 2020].copy()
g["rsL"], g["raL"] = g.rs9 - g.rs6, g.ra9 - g.ra6
g["m6"] = g.rs6 - g.ra6
g["rsc"], g["rac"] = g.rs - g.rs_dec, g.ra - g.ra_dec
# park run environment: mean runs per team-game at that site-season, leaving this game out
ps = g.groupby(["season", "site"]).rs9.agg(["sum", "count"])
g = g.join(ps, on=["season", "site"])
g["env"] = np.where(g["count"] > 20, (g["sum"] - g.rs9 - g.ra9) / (g["count"] - 2), np.nan)
g["env"] = g.env.fillna(g.groupby("season").rs9.transform("mean"))


def cv(a, b):
	return np.cov(a, b)[0, 1]


rows = []
for (y, t), d in g.groupby(["season", "team"]):
	lead = d.m6 >= 4
	trail = d.m6 <= -4
	close = d.m6.abs() <= 1
	rows.append(dict(season=y, team=t, pre=y <= 2014, mean=d.rs9.mean() / 2 + d.ra9.mean() / 2,
		var_rs=d.rs9.var(), var_ra=d.ra9.var(), cov99=cv(d.rs9, d.ra9),
		cov66=cv(d.rs6, d.ra6), cov6L=cv(d.rs6, d.raL) + cv(d.rsL, d.ra6), covLL=cv(d.rsL, d.raL),
		cov_m6_mL=cv(d.m6, d.rsL - d.raL), var_env=d.env.var(), cov_comp=cv(d.rsc, d.rac), cov_dec=cv(d.rs, d.ra) - cv(d.rsc, d.rac),
		hr_share=d.rs_hr.sum() / d.rs.sum(),
		n_lead=lead.sum(), n_trail=trail.sum(),
		late_ra_lead=d.raL[lead].sum(), late_rs_lead=d.rsL[lead].sum(), late_ra_trail=d.raL[trail].sum(), late_rs_trail=d.rsL[trail].sum(),
		late_r_close=(d.rsL[close].sum() + d.raL[close].sum()) / 2, n_close=close.sum()))
T = pd.DataFrame(rows)
cols = ["mean", "var_rs", "var_ra", "cov99", "cov66", "cov6L", "covLL", "cov_m6_mL", "var_env", "cov_comp", "cov_dec", "hr_share"]
res = {}
print("Era means over team-seasons (regulation runs unless noted); diff CI by bootstrap")
for c in cols:
	a, b = T[T.pre][c].to_numpy(), T[~T.pre][c].to_numpy()
	bs = [RNG.choice(b, len(b)).mean() - RNG.choice(a, len(a)).mean() for _ in range(2000)]
	lo, hi = np.percentile(bs, [2.5, 97.5])
	res[c] = dict(pre=round(a.mean(), 4), post=round(b.mean(), 4), diff=round(b.mean() - a.mean(), 4), ci=[round(lo, 4), round(hi, 4)])
	print(f"{c:10s} pre {a.mean():7.3f} post {b.mean():7.3f} diff {b.mean()-a.mean():+.3f} ({lo:+.3f}, {hi:+.3f})")
# late-inning runs per game by state after six, pooled by era
print("\nRuns in innings 7-9 per game, by margin after six innings (pooled games)")
for lab, d in [("1998-2014", T[T.pre]), ("2015-2025", T[~T.pre])]:
	o = dict(lead4_allowed=d.late_ra_lead.sum() / d.n_lead.sum(), lead4_scored=d.late_rs_lead.sum() / d.n_lead.sum(),
		trail4_allowed=d.late_ra_trail.sum() / d.n_trail.sum(), trail4_scored=d.late_rs_trail.sum() / d.n_trail.sum(), close_each=d.late_r_close.sum() / d.n_close.sum())
	res["late_" + lab] = {k: round(float(v), 4) for k, v in o.items()}
	print(lab, res["late_" + lab])
# what the margin variance would be at the old covariance / old lumpiness
v = T.groupby("pre")[["var_rs", "var_ra", "cov99", "mean"]].mean()
pre, post = v.loc[True], v.loc[False]
vm_pre, vm_post = pre.var_rs + pre.var_ra - 2 * pre.cov99, post.var_rs + post.var_ra - 2 * post.cov99
# PythagenPat expectation: runs per win ~ RPG^0.713, so margin SD should scale the same way
exp_sd = np.sqrt(vm_pre) * (post["mean"] / pre["mean"]) ** 0.713
print(f"\nmargin SD pre {np.sqrt(vm_pre):.3f}, post {np.sqrt(vm_post):.3f}; PythagenPat's run-level scaling expects post {exp_sd:.3f}: excess {np.sqrt(vm_post)/exp_sd-1:+.3%}")
# split of the excess variance: marginal variances (lumpiness) vs covariance
exp_var = exp_sd ** 2
scale = exp_var / vm_pre
d_marg = (post.var_rs + post.var_ra) - scale * (pre.var_rs + pre.var_ra)
d_cov = -2 * (post.cov99 - scale * pre.cov99)
print(f"excess margin variance {vm_post-exp_var:.3f} = marginal variances {d_marg:.3f} + covariance {d_cov:.3f}")
res["margin"] = dict(sd_pre=float(np.sqrt(vm_pre)), sd_post=float(np.sqrt(vm_post)), sd_expected=float(exp_sd), excess_var=float(vm_post - exp_var), from_marginals=float(d_marg), from_cov=float(d_cov))
# per-season series for the record
s = T.groupby("season")[["cov99", "cov66", "cov6L", "var_env", "hr_share", "var_rs", "mean"]].mean().round(3)
s["var_over_mean"] = (s.var_rs / s["mean"]).round(3)
s.to_csv(HERE / "results" / "season_series.csv")
print(s.to_string())
json.dump(res, open(HERE / "results" / "drift2.json", "w"), indent=1, default=float)
