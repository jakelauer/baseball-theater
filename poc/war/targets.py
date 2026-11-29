"""Expected-win targets for the team tests, built from team statistics.

A single team-season's real win total carries a lot of luck (one-run games, bullpen
timing, the order hits came in). So, at the owner's direction, the team tests score every
WAR system against expected wins instead, and use three targets so that no result hangs
on one model:

  pyth    PythagenPat on the runs the team really scored and allowed. Strips the luck of
          turning runs into wins; keeps the luck of turning hits into runs.
  bsr     PythagenPat on BaseRuns: the runs a team's batting line (and the batting line
          its pitchers allowed) would normally produce. Also strips sequencing ("cluster")
          luck. BaseRuns (David Smyth): A = H + BB + HBP - HR, B = m x (1.4 TB - 0.6 H - 3 HR
          + 0.1 (BB + HBP)), C = AB - H, D = HR, runs = A x B / (B + C) + D, with m set each
          season so the league's BaseRuns equal its real runs.
  third   third-order style: the BaseRuns version, then corrected for the team's parks and
          for the quality of the opponents it actually played (their BaseRuns scored and
          allowed per game against everyone else's league average).

Output: data/team_targets.parquet with expected wins per team-season for each target.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from assemble import DATA, Baselines, team_table


def components(years: range) -> pd.DataFrame:
	"""Batting-line totals per game and side: one row per (gid, team batting, team pitching)."""
	parts = []
	for y in years:
		d = pd.read_parquet(DATA / "events" / f"{y}.parquet", columns=["season", "gid", "batteam", "pitteam", "pa", "ev0", "single", "double", "triple", "hr", "walk", "hbp"])
		d = d[d.pa == 1]
		d["h"] = d.single + d.double + d.triple + d.hr
		d["tb"] = d.single + 2 * d.double + 3 * d.triple + 4 * d.hr
		d["ab"] = 1 - (d.walk + d.hbp + d.ev0.isin(["SH", "SF", "XI"]).astype(int)).clip(upper=1)
		parts.append(d.groupby(["season", "gid", "batteam", "pitteam"])[["ab", "h", "tb", "hr", "walk", "hbp"]].sum().reset_index())
	return pd.concat(parts, ignore_index=True)


def baseruns(c: pd.DataFrame, m: float | pd.Series = 1.0) -> pd.Series:
	a = c.h + c.walk + c.hbp - c.hr
	b = m * (1.4 * c.tb - 0.6 * c.h - 3 * c.hr + 0.1 * (c.walk + c.hbp))
	return a * b / (b + c.ab - c.h) + c.hr


def pythagenpat(rs: pd.Series, ra: pd.Series, g: pd.Series) -> pd.Series:
	x = ((rs + ra) / g) ** 0.287
	return g * rs ** x / (rs ** x + ra ** x)


def main() -> None:
	b = Baselines()
	t = team_table(b)
	c = components(range(1998, 2026))
	cols = ["ab", "h", "tb", "hr", "walk", "hbp"]
	off = c.groupby(["season", "batteam"])[cols].sum()
	dfn = c.groupby(["season", "pitteam"])[cols].sum()
	lg = c.groupby("season")[cols].sum()
	runs = t.groupby("season").rs.sum()
	# season multiplier on B so league BaseRuns equal league runs (solved by bisection)
	mult = {}
	for y in lg.index:
		lo, hi = 0.5, 2.0
		for _ in range(50):
			mid = (lo + hi) / 2
			if baseruns(off.loc[y], mid).sum() < runs[y]:
				lo = mid
			else:
				hi = mid
		mult[y] = (lo + hi) / 2
	m_off = pd.Series(off.index.get_level_values("season").map(mult), index=off.index)
	t = t.set_index(["season", "team"])
	t["bsr_rs"] = baseruns(off, m_off).reindex(t.index)
	t["bsr_ra"] = baseruns(dfn, pd.Series(dfn.index.get_level_values("season").map(mult), index=dfn.index)).reindex(t.index)

	# third-order style: parks and opponents. An opponent's quality is measured only in its
	# games against everybody else, so a team's own strength cannot leak into its correction.
	g = b.g
	pf = g.gid.map(b.pf_game)
	sides = pd.concat([
		pd.DataFrame({"season": g.season, "team": g.hometeam, "opp": g.visteam, "pf": pf}),
		pd.DataFrame({"season": g.season, "team": g.visteam, "opp": g.hometeam, "pf": pf}),
	])
	pair_n = sides.groupby(["season", "team", "opp"]).size().rename("n")
	pair_off = c.groupby(["season", "batteam", "pitteam"])[cols].sum()  # (opp batting, team pitching)
	pair_def = c.groupby(["season", "pitteam", "batteam"])[cols].sum()  # (opp pitching, team batting)
	pr = pair_n.reset_index()
	key_opp = pd.MultiIndex.from_frame(pr[["season", "opp"]])
	key_pair = pd.MultiIndex.from_frame(pr[["season", "opp", "team"]])
	mm = pr.season.map(mult).to_numpy()
	games_opp = t.g.reindex(key_opp).to_numpy() - pr.n.to_numpy()
	o_off = pd.DataFrame(off.reindex(key_opp).to_numpy() - pair_off.reindex(key_pair).fillna(0).to_numpy(), columns=cols)
	o_def = pd.DataFrame(dfn.reindex(key_opp).to_numpy() - pair_def.reindex(key_pair).fillna(0).to_numpy(), columns=cols)
	pr["opp_rs"] = baseruns(o_off, mm).to_numpy() / games_opp
	pr["opp_ra"] = baseruns(o_def, mm).to_numpy() / games_opp
	lg_pg = (t.bsr_rs.groupby("season").sum() / t.g.groupby("season").sum())
	wavg = lambda col: (pr[col] * pr.n).groupby([pr.season, pr.team]).sum() / pr.n.groupby([pr.season, pr.team]).sum()
	sched = pd.DataFrame({"pf": sides.groupby(["season", "team"]).pf.mean(), "opp_rs": wavg("opp_rs"), "opp_ra": wavg("opp_ra")})
	lgs = pd.Series(sched.index.get_level_values("season").map(lg_pg), index=sched.index)
	# opponents who score more than average inflate a team's runs allowed, and so on
	t["third_rs"] = t.bsr_rs / sched.pf / (sched.opp_ra / lgs)
	t["third_ra"] = t.bsr_ra / sched.pf / (sched.opp_rs / lgs)
	t["w_pyth"] = pythagenpat(t.rs, t.ra, t.g)
	t["w_bsr"] = pythagenpat(t.bsr_rs, t.bsr_ra, t.g)
	t["w_third"] = pythagenpat(t.third_rs, t.third_ra, t.g)
	for col in ("w_pyth", "w_bsr", "w_third"):  # expected wins must add up to games played / 2 in each season
		t[col] += (t.g / 2 - t[col]).groupby("season").transform("mean")
	t.reset_index().to_parquet(DATA / "team_targets.parquet", index=False)
	d = t[t.index.get_level_values("season") >= 2015]
	print("multiplier range", round(min(mult.values()), 3), round(max(mult.values()), 3))
	print(d[["w", "w_pyth", "w_bsr", "w_third"]].corr().round(3))
	print("RMSE of BaseRuns vs real runs per team-season:", round(float(np.sqrt(((t.bsr_rs - t.rs) ** 2).mean())), 1))
	print("sd of wins/162:", {k: round(float((d[k] * 162 / d.g).std()), 2) for k in ("w", "w_pyth", "w_bsr", "w_third")})


if __name__ == "__main__":
	main()
