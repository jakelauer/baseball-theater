"""Circularity check of the bullpen-deployment lead (by-quality T3: 'explains 8-10% of residual A';
residual-team T3 'about 6%'; outliers O4 'refuted').
Deployment term per team-season = sum over the team's relief plate appearances of (leverage - 1) x the pitcher's
run-prevention rate per batter (linear-weight runs; positive = good), centred per league-season, in wins.
 'same-PA rate'   : the rate from all his PAs that season (as by-quality, which used v2 credit): it contains the
                    very high-leverage outcomes being weighted.
 'low-leverage rate': the rate from only his PAs with leverage < 1 that season: no high-leverage outcome is used.
 'prior-season rate': his rate the season before (any team): a rate carried over, no outcome of this season.
If deployment is a real uncredited source, the leave-out versions keep most of the link to residual A.
"""
import pathlib
import numpy as np, pandas as pd
rng = np.random.default_rng(20261130)
HERE = pathlib.Path(__file__).resolve().parent
EV = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events")
parts = []; rates = {}
for y in range(1998, 2026):
	d = pd.read_parquet(EV / f"{y}.parquet", columns=["gid", "pa", "ev0", "dre", "li", "pitcher", "pitteam", "inning", "top_bot"])
	d = d[d.pa == 1].copy()
	d["lw"] = -d.groupby("ev0").dre.transform("mean")          # runs prevented by the pitcher on this PA
	d["lw"] -= d.lw.mean()
	# starter = first pitcher of each team in each game
	first = d.groupby(["gid", "pitteam"]).pitcher.transform("first")
	d["rel"] = d.pitcher != first
	g = d.groupby("pitcher")
	full = g.lw.mean(); lo = d[d.li < 1].groupby("pitcher").lw.agg(["mean", "size"])
	rates[y] = full
	r = d[d.rel].copy()
	r["r_full"] = r.pitcher.map(full)
	r["r_lo"] = r.pitcher.map(lo["mean"].where(lo["size"] >= 20))
	r["r_prior"] = r.pitcher.map(rates.get(y - 1, pd.Series(dtype=float)))
	r["w"] = r.li - 1
	agg = {}
	for c in ("r_full", "r_lo", "r_prior"):
		ok = r[c].notna()
		agg[c] = (r.w * r[c].fillna(0) * ok).groupby(r.pitteam).sum()
		agg[c + "_cov"] = ok.groupby(r.pitteam).mean()
	a = pd.DataFrame(agg); a["season"] = y; a.index.name = "team"; parts.append(a.reset_index())
dep = pd.concat(parts)
t = pd.read_parquet(HERE.parent / "by-quality/scratch/teams.parquet", columns=["season", "team", "g", "real", "v2", "lg", "rs", "ra"])
t = t[t.season != 2020].merge(dep, on=["season", "team"])
rpg = t.groupby("season").apply(lambda q: (q.rs.sum() + q.ra.sum()) / q.g.sum()).rename("rpg"); t = t.join(rpg, on="season")
t["wpr"] = t.rpg ** 0.287 / (2 * t.rpg)
t["resA"] = t.real - t.v2
for c in ("r_full", "r_lo", "r_prior"):
	t[c + "_w"] = (t[c] - t.groupby(["season", "lg"])[c].transform("mean")) * t.wpr * 162 / t.g
print("coverage of relief PAs with a rate: full %.2f, low-leverage %.2f, prior season %.2f" % (t.r_full_cov.mean(), t.r_lo_cov.mean(), t.r_prior_cov.mean()))
for era, q in (("1998-2014", t[t.season <= 2014]), ("2015-2025", t[t.season >= 2015])):
	for c in ("r_full_w", "r_lo_w", "r_prior_w"):
		rr = np.corrcoef(q[c], q.resA)[0, 1]
		bs = [np.corrcoef(q[c].to_numpy()[i], q.resA.to_numpy()[i])[0, 1] for i in (rng.integers(0, len(q), len(q)) for _ in range(1000))]
		b = np.polyfit(q[c], q.resA, 1)[0]
		print(f"{era} {c:10s}: SD {q[c].std():.2f} wins, corr with residual A {rr:+.3f} ({np.percentile(bs,2.5):+.3f}, {np.percentile(bs,97.5):+.3f}), share r^2 {rr**2*100:.1f}%, slope {b:.2f}")
