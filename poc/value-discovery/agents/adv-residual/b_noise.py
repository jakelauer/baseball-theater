"""Check of residual-team's 'noise share' of R2 (actual wins - credited wins), my code.
Three independent estimates of the noise share of var(R2) across team-seasons:
 (a) analytic game bootstrap: R2 is a plain sum over games, so the resampling variance is g * var(game residual);
 (b) odd/even-game split-half reliability, Spearman-Brown to a full season (signal share = reliability);
 (c) consistency bound: a year-to-year correlation cannot exceed the within-season reliability unless the noise
     share is overstated (or the trait is more stable across seasons than within, which is implausible).
Per-game v2 WAR rows are by-quality's scratch (built from war-v2's player-game rows; stint-exact by construction).
"""
import numpy as np, pandas as pd
rng = np.random.default_rng(20261130)
g = pd.read_parquet("../by-quality/scratch/team_game_war.parquet", columns=["season", "team", "gid", "war_v2", "rep_v2", "win", "date"])
g = g[g.season != 2020].copy()
g["res"] = g.win - g.rep_v2 - g.war_v2
g = g.sort_values(["season", "team", "date", "gid"])
g["k"] = g.groupby(["season", "team"]).cumcount()
ts = g.groupby(["season", "team"]).agg(n=("res", "size"), s=("res", "sum"), v=("res", "var"))
ts["R2"] = ts.s * 162 / ts.n
ts["boot_var"] = ts.n * ts.v * (162 / ts.n) ** 2
h = g.assign(odd=g.k % 2).groupby(["season", "team", "odd"]).res.agg(["sum", "size"]).unstack()
ts["R2_odd"] = h[("sum", 1)] * 162 / h[("size", 1)]; ts["R2_even"] = h[("sum", 0)] * 162 / h[("size", 0)]
ts = ts.reset_index()
fr = {"MON": "WAS", "FLO": "MIA", "ANA": "ANA", "OAK": "ATH"}
ts["fr"] = ts.team.replace(fr)
def report(q, lab, centre):
	R = q.R2 - (q.groupby("season").R2.transform("mean") if centre else 0)
	tot = R.var(); boot = q.boot_var.mean()
	ro = np.corrcoef(q.R2_odd, q.R2_even)[0, 1]; sb = 2 * ro / (1 + ro)
	print(f"{lab} (season-centred={centre}): SD {np.sqrt(tot):.2f}, boot noise SD {np.sqrt(boot):.2f}, noise share {boot/tot:.2f}; odd/even r {ro:.3f} -> full-season signal share {sb:.2f} (noise {1-sb:.2f})")
for centre in (False, True):
	report(ts, "all", centre)
	report(ts[ts.season <= 2014], "fit", centre)
	report(ts[ts.season >= 2015], "confirm", centre)
# year-to-year with franchise codes
nx = ts[["season", "fr", "R2"]].copy(); nx["season"] -= 1
p = ts.merge(nx, on=["season", "fr"], suffixes=("", "_n"))
yy = np.corrcoef(p.R2, p.R2_n)[0, 1]
bs = []
for _ in range(1000):
	i = rng.integers(0, len(p), len(p)); bs.append(np.corrcoef(p.R2.to_numpy()[i], p.R2_n.to_numpy()[i])[0, 1])
print(f"year-to-year r of R2: {yy:.3f} ({np.percentile(bs,2.5):.3f}, {np.percentile(bs,97.5):.3f}), n {len(p)}")
# bootstrap interval for the split-half signal share
bs = []
for _ in range(1000):
	i = rng.integers(0, len(ts), len(ts)); ro = np.corrcoef(ts.R2_odd.to_numpy()[i], ts.R2_even.to_numpy()[i])[0, 1]; bs.append(2 * ro / (1 + ro))
print(f"split-half signal share pooled: 95% ({np.percentile(bs,2.5):.2f}, {np.percentile(bs,97.5):.2f})")
