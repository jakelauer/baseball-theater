"""Biggest 2025 movers, prior-study context adjustments (v1) vs this study's v2 set.

Run from the worktree root, after park.py and schedule.py:
  python3 poc/value-discovery/agents/context-v2/movers.py

v1 (the prior study's design): one run park factor (runs per game, 3 seasons, 10% regression)
plus a team-level schedule term with the prior study's coefficients (0.62 batters, 0.60
pitchers), re-implemented here on this study's value scale.
v2 (this study's candidate): hierarchical component park factor by batter side applied to
the matchup's own event mix (park_v2h), plus the pitcher-level / batter-level opponent term
with the batter's (pitcher's) whole team left out, at the coefficients fitted on 1998-2014.
Change = runs added to the player's own value by switching from v1 to v2 (our values only).
Batters: adjusted value = raw - park - schedule. Pitchers (credit = minus value allowed):
adjusted credit = credit + park + schedule.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from schedule import centre, load, loo_rating, team_rate  # noqa: E402
from park import names  # noqa: E402

PRIOR_C = {"bat": 0.62, "pit": 0.60}


def main() -> None:
	pa = load()
	coef = json.loads((HERE / "schedule_results.json").read_text())["coefficients fitted on 1998-2014 (1 = take the term at face value)"]
	kp = json.loads((HERE / "schedule_results.json").read_text())["shrinkage"]["pitchers (value allowed)"]["k (PA)"]
	kb = json.loads((HERE / "schedule_results.json").read_text())["shrinkage"]["batters"]["k (PA)"]
	m = (pa.season == 2025).to_numpy()
	xb1 = centre(np.nan_to_num(team_rate(pa, "pitteam", "batteam")), pa.season)
	xp1 = centre(np.nan_to_num(team_rate(pa, "batteam", "pitteam")), pa.season)
	xb2 = centre(np.nan_to_num(loo_rating(pa, "pitcher", "batteam", kp)), pa.season)
	xp2 = centre(np.nan_to_num(loo_rating(pa, "batter", "pitteam", kb)), pa.season)
	pk = pd.read_parquet(HERE / "scratch" / "park_terms.parquet", columns=["park_prior", "park_v2h"])
	d = pd.DataFrame({"batter": pa.batter, "pitcher": pa.pitcher, "batteam": pa.batteam, "pitteam": pa.pitteam, "isp": pa.isp,
		"park1": pk.park_prior.to_numpy(), "park2": pk.park_v2h.to_numpy(),
		"sb1": PRIOR_C["bat"] * xb1, "sb2": coef["batters"]["v2"] * xb2, "sp1": PRIOR_C["pit"] * xp1, "sp2": coef["pitchers"]["v2"] * xp2})[m]
	nm = names()
	b = d[~d.isp].groupby("batter").agg(pa=("park1", "size"), team=("batteam", lambda s: "/".join(sorted(set(s)))), park1=("park1", "sum"), park2=("park2", "sum"), sb1=("sb1", "sum"), sb2=("sb2", "sum"))
	b = b[b.pa >= 300]
	b["park_change"] = -(b.park2 - b.park1)
	b["sched_change"] = -(b.sb2 - b.sb1)
	b["total_change"] = b.park_change + b.sched_change
	b["name"] = b.index.map(nm)
	b = b.sort_values("total_change")
	cols = ["name", "team", "pa", "park_change", "sched_change", "total_change"]
	pd.concat([b.head(10), b.tail(10)])[cols].round(2).to_csv(HERE / "lb_v1_to_v2_movers_2025_hitters.csv")
	p = d.groupby("pitcher").agg(bf=("park1", "size"), team=("pitteam", lambda s: "/".join(sorted(set(s)))), park1=("park1", "sum"), park2=("park2", "sum"), sp1=("sp1", "sum"), sp2=("sp2", "sum"))
	p = p[p.bf >= 300]
	p["park_change"] = p.park2 - p.park1
	p["sched_change"] = p.sp2 - p.sp1
	p["total_change"] = p.park_change + p.sched_change
	p["name"] = p.index.map(nm)
	p = p.sort_values("total_change")
	pd.concat([p.head(10), p.tail(10)])[["name", "team", "bf", "park_change", "sched_change", "total_change"]].round(2).to_csv(HERE / "lb_v1_to_v2_movers_2025_pitchers.csv")
	out = {"hitters 300+ PA (2025)": {"n": int(len(b)), "sd of total change, runs": round(float(b.total_change.std()), 2), "sd park part": round(float(b.park_change.std()), 2), "sd schedule part": round(float(b.sched_change.std()), 2), "share with |change| > 2 runs": round(float((b.total_change.abs() > 2).mean()), 3)},
		"pitchers 300+ BF (2025)": {"n": int(len(p)), "sd of total change, runs": round(float(p.total_change.std()), 2), "sd park part": round(float(p.park_change.std()), 2), "sd schedule part": round(float(p.sched_change.std()), 2), "share with |change| > 2 runs": round(float((p.total_change.abs() > 2).mean()), 3)}}
	# leaderboards of our own context stats, 2025 hitters: runs the park added (v2h) and runs the
	# opposition faced added (v2 schedule term); positive = context flattered him
	b["park_runs_v2h"] = b.park2
	b["opp_runs_v2"] = b.sb2
	lb = []
	for c in ("park_runs_v2h", "opp_runs_v2"):
		x = b.sort_values(c)
		lb.append(pd.concat([x.head(10), x.tail(10)])[["name", "team", "pa", c]].rename(columns={c: "runs"}).round(2).assign(stat=c))
	pd.concat(lb).to_csv(HERE / "lb_context_2025_hitters.csv")
	print(pd.concat(lb).to_string())
	(HERE / "movers_results.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))
	print(pd.concat([b.head(10), b.tail(10)])[cols].round(2).to_string())
	print(pd.concat([p.head(10), p.tail(10)])[["name", "team", "bf", "park_change", "sched_change", "total_change"]].round(2).to_string())


if __name__ == "__main__":
	main()
