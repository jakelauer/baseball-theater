"""Re-derivation of outliers' Gap E claims with my own code:
  (1) Gap E (N2x - v2 credited) repeats year to year at r 0.30;
  (2) 'pricing' (each team's events through a BaseRuns-type formula vs through linear weights) alone explains
      41% of held-out Gap E.
My BaseRuns+ is written from the standard Smyth form with steals, caught stealing, double plays and reached-on-error
added [memory]; it is not target-principles' code, so agreement tests the idea, not the code. Linear weights: season
mean run-expectancy change by event (dre), steals and caught stealing at their season means, scaled per season to
league runs. Both above the season's average team; offence minus defence; wins via the PythagenPat slope.
"""
import pathlib
import numpy as np, pandas as pd
from scipy.optimize import brentq
rng = np.random.default_rng(20261130)
HERE = pathlib.Path(__file__).resolve().parent
EV = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events")
rows = {"o": [], "d": []}
for y in range(1998, 2026):
	d = pd.read_parquet(EV / f"{y}.parquet", columns=["pa", "ev0", "gdp", "dre", "runs", "batteam", "pitteam", "sb2", "sb3", "sbh", "cs2", "cs3", "csh"])
	pa = d[d.pa == 1]; npa = d[d.pa == 0]
	lw = pa.groupby("ev0").dre.mean()
	sbm = npa.dre[(npa.sb2 + npa.sb3 + npa.sbh) > 0].mean(); csm = npa.dre[(npa.cs2 + npa.cs3 + npa.csh) > 0].mean()
	for side, key in (("o", "batteam"), ("d", "pitteam")):
		c = pd.get_dummies(pa.ev0).groupby(pa[key]).sum()
		c["gdp"] = pa.groupby(key).gdp.sum(); c["n_pa"] = pa.groupby(key).size()
		c["sb"] = npa.groupby(key)[["sb2", "sb3", "sbh"]].sum().sum(axis=1); c["cs"] = npa.groupby(key)[["cs2", "cs3", "csh"]].sum().sum(axis=1)
		c["lwraw"] = (pd.get_dummies(pa.ev0).mul(pa.ev0.map(lw), axis=0).sum(axis=1)).groupby(pa[key]).sum() + c.sb * sbm + c.cs * csm
		c["runs"] = d.groupby(key).runs.sum()
		rows[side].append(c.add_prefix(side + "_").assign(season=y).rename_axis("team").reset_index())
o = pd.concat(rows["o"]); dd = pd.concat(rows["d"])
t = o.merge(dd, on=["season", "team"]).fillna(0)
def bsr(c, p, m):
	H = c[p + "1B"] + c[p + "2B"] + c[p + "3B"] + c[p + "HR"]; TB = c[p + "1B"] + 2 * c[p + "2B"] + 3 * c[p + "3B"] + 4 * c[p + "HR"]
	BB = c[p + "BB"] + c[p + "HBP"] + c[p + "IBB"]
	AB = c[p + "n_pa"] - BB - c[p + "SF"] - c[p + "SH"] - c.get(p + "XI", 0)
	A = H + BB + c[p + "ROE"] - c[p + "HR"] - c[p + "cs"] - c[p + "gdp"]
	B = m * (1.4 * TB - 0.6 * H - 3 * c[p + "HR"] + 0.1 * BB + 0.9 * (c[p + "sb"] - c[p + "cs"] - c[p + "gdp"]) + 0.5 * c[p + "ROE"])
	C = AB - H - c[p + "ROE"] + c[p + "cs"] + c[p + "gdp"] + c[p + "SF"] + c[p + "SH"]
	return A * B / (B + C) + c[p + "HR"]
out = []
for y, q in t.groupby("season"):
	q = q.copy()
	m = brentq(lambda mm: bsr(q, "o_", mm).sum() - q.o_runs.sum(), 0.3, 3.0)
	for p in ("o_", "d_"):
		q[p + "bsr"] = bsr(q, p, m)
		k = (q[p + "runs"].sum() - q[p + "lwraw"].sum()) / q[p + "n_pa"].sum()
		q[p + "lw"] = q[p + "lwraw"] + k * q[p + "n_pa"]
		q[p + "price"] = (q[p + "bsr"] - q[p + "bsr"].mean()) - (q[p + "lw"] - q[p + "lw"].mean())
	out.append(q)
t = pd.concat(out)
tm = pd.read_parquet(HERE.parent / "by-quality/scratch/teams.parquet", columns=["season", "team", "g", "real", "N2x", "N0", "v2", "rs", "ra"])
t = tm.merge(t[["season", "team", "o_price", "d_price", "o_bsr", "o_runs"]], on=["season", "team"])
t = t[t.season != 2020].copy()
rpg = t.groupby("season").apply(lambda q: (q.rs.sum() + q.ra.sum()) / q.g.sum()).rename("rpg"); t = t.join(rpg, on="season")
t["wpr"] = t.rpg ** 0.287 / (2 * t.rpg)
t["price_w"] = (t.o_price - t.d_price) * t.wpr * 162 / t.g
t["gapE"] = t.N2x - t.v2
print("SD Gap E %.2f wins; SD pricing %.2f wins; corr %.2f" % (t.gapE.std(), t.price_w.std(), np.corrcoef(t.gapE, t.price_w)[0, 1]))
fit = t.season <= 2014; te = ~fit
def r2_heldout(X, y):
	Xf = np.column_stack([np.ones(fit.sum())] + [x[fit] for x in X]); b = np.linalg.lstsq(Xf, y[fit], rcond=None)[0]
	Xt = np.column_stack([np.ones(te.sum())] + [x[te] for x in X]); e = y[te] - Xt @ b
	return 1 - np.mean(e ** 2) / np.mean((y[te] - y[te].mean()) ** 2), b, e
y = t.gapE.to_numpy()
r2, b, e = r2_heldout([t.price_w.to_numpy()], y)
yt = y[te]; et = e
bs = []
for _ in range(1000):
	i = rng.integers(0, len(yt), len(yt)); bs.append(1 - np.mean(et[i] ** 2) / np.mean((yt[i] - yt[i].mean()) ** 2))
print("pricing alone: coefficient %.2f; held-out R2 %.3f (%.3f, %.3f)  [outliers: 0.41 (0.32, 0.49), coef 0.60]" % (b[1], r2, np.percentile(bs, 2.5), np.percentile(bs, 97.5)))
r2q, bq, _ = r2_heldout([t.v2.to_numpy()], y); print("quality alone held-out R2 %.3f  [outliers 0.245]" % r2q)
r2b, _, _ = r2_heldout([t.price_w.to_numpy(), t.v2.to_numpy()], y); print("pricing + quality held-out R2 %.3f" % r2b)
# year to year of Gap E and of the remainder after pricing
FR = {"MON": "WAS", "FLO": "MIA", "OAK": "ATH"}
t["fr"] = t.team.replace(FR); t["rem"] = y - np.column_stack([np.ones(len(t)), t.price_w]) @ b
nx = t[["season", "fr", "gapE", "rem", "price_w"]].copy(); nx["season"] -= 1
p = t.merge(nx, on=["season", "fr"], suffixes=("", "_n"))
for c in ("gapE", "price_w", "rem"):
	rr = np.corrcoef(p[c], p[c + "_n"])[0, 1]
	bs = [np.corrcoef(p[c].to_numpy()[i], p[c + "_n"].to_numpy()[i])[0, 1] for i in (rng.integers(0, len(p), len(p)) for _ in range(1000))]
	print(f"year-to-year r {c}: {rr:.3f} ({np.percentile(bs,2.5):.3f}, {np.percentile(bs,97.5):.3f}) n {len(p)}")
# same for the real-runs version of Gap E
t["gapE0"] = t.N0 - t.v2
p = t.merge(t[["season", "fr", "gapE0"]].assign(season=lambda q: q.season - 1), on=["season", "fr"], suffixes=("", "_n"))
print("year-to-year r of N0 - v2: %.3f" % np.corrcoef(p.gapE0, p.gapE0_n)[0, 1])
