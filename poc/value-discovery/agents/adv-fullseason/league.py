"""Adversarial re-check, stage 3: is a league-quality tilt like Baseball-Reference's (AL teams +3.5, NL -3
wins per 162 through 2012) supported by interleague results? And how much league tilt do the neutral target
and our WAR carry? Aggregates only (league-era means). Run from the worktree root after build_games.py and
with agents/full-season/scratch/team.parquet present:
  python3 -I poc/value-discovery/agents/adv-fullseason/league.py
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import recheck as r  # noqa: E402  (my own module)

AL = {"ANA", "BAL", "BOS", "CHA", "CLE", "DET", "KCA", "MIN", "NYA", "OAK", "SEA", "TBA", "TEX", "TOR", "ATH"}


def is_al(team: pd.Series, season: pd.Series) -> pd.Series:
	return team.isin(AL) | ((team == "HOU") & (season >= 2013))


def main() -> None:
	tg = pd.read_parquet(HERE / "scratch" / "team_game.parquet", columns=["season", "team", "opp", "win", "runs", "a_runs"])
	tg = tg[tg.season != 2020]
	tg["al"], tg["oal"] = is_al(tg.team, tg.season), is_al(tg.opp, tg.season)
	il = tg[tg.al & ~tg.oal]
	out = {}
	eras = {"1998-2012": (1998, 2012), "2013-2019": (2013, 2019), "2021-2025": (2021, 2025)}
	rng = np.random.default_rng(11)
	for lab, (a, b) in eras.items():
		d = il[il.season.between(a, b)]
		p = d.win.mean()
		# bootstrap over seasons x AL teams (team-season clusters)
		grp = d.groupby(["season", "team"]).agg(w=("win", "sum"), n=("win", "size"))
		idx = rng.integers(0, len(grp), (2000, len(grp)))
		ps = grp.w.to_numpy()[idx].sum(1) / grp.n.to_numpy()[idx].sum(1)
		# log5: if the average AL team beats the average NL team with prob p, against an even mix of both
		# leagues (an MLB-average opponent) it wins about .5 + (p - .5) / 2; per 162 games that is the tilt.
		tilt = lambda q: 162 * (q - 0.5) / 2
		out[lab] = {"interleague games": int(len(d)), "AL win pct vs NL": round(float(p), 3), "AL run diff per game vs NL": round(float((d.runs - d.a_runs).mean()), 3),
			"implied AL tilt vs MLB-average schedule, wins/162 (NL is the mirror)": [round(tilt(p), 2), round(tilt(np.percentile(ps, 2.5)), 2), round(tilt(np.percentile(ps, 97.5)), 2)]}
	ts, tgg, mb, mp = r.team_table()
	t, _b, _p = r.systems(ts)
	t = r.targets(t, tgg, mp)
	t["al"] = is_al(t.team, t.season)
	for lab, (a, b) in eras.items():
		m = t.season.between(a, b) & (t.season != 2020)
		g = lambda c: round(float(t[c][m & t.al].mean() - t[c][m & ~t.al].mean()), 2)
		out[lab]["AL minus NL mean, wins/162: real, neutral target, neutral MY terms, raw BaseRuns, ours, B-R published"] = [g("real"), g("T_neutral"), g("T_neutral_mine"), g("T_bsr"), g("P_ours_seq_sa"), g("P_br")]
	(HERE / "results" / "league.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))



def rescore() -> dict:
	"""Neutral target with the league gap set to what interleague records imply, per era; rescored, test seasons."""
	tg = pd.read_parquet(HERE / "scratch" / "team_game.parquet", columns=["season", "team", "opp", "win"])
	tg["al"], tg["oal"] = is_al(tg.team, tg.season), is_al(tg.opp, tg.season)
	ts, tgg, mb, mp = r.team_table()
	t, _b, _p = r.systems(ts)
	t = r.targets(t, tgg, mp)
	t["al"] = is_al(t.team, t.season)
	eras = [(1998, 2012), (2013, 2019), (2021, 2025)]
	t["T_lg"] = t.T_neutral
	for a, b in eras:
		d = tg[tg.season.between(a, b) & tg.al & ~tg.oal]
		gap_il = 162 * (d.win.mean() - 0.5)  # implied AL minus NL gap vs an MLB-average schedule (2 x the per-team tilt)
		m = t.season.between(a, b)
		gap_t = t.T_neutral[m & t.al].mean() - t.T_neutral[m & ~t.al].mean()
		t.loc[m & t.al, "T_lg"] += (gap_il - gap_t) / 2
		t.loc[m & ~t.al, "T_lg"] -= (gap_il - gap_t) / 2
	res = {}
	for lab, m in (("test 2015-2025 no 2020", (t.season >= 2015) & (t.season != 2020)), ("fit 1998-2014", t.season <= 2014)):
		res[lab] = {k: round(r.rmse((t[c] - t.T_lg)[m]), 2) for k, c in (("ours", "P_ours_seq_sa"), ("B-R", "P_br"), ("FG second-hand (to 2023)", "P_fg"))} if True else None
		mm = m & (t.season <= 2023)
		res[lab]["FG second-hand (to 2023)"] = round(r.rmse((t.P_fg - t.T_lg)[mm]), 2)
		res[lab]["ours on the FG seasons"] = round(r.rmse((t.P_ours_seq_sa - t.T_lg)[mm]), 2)
	return res


if __name__ == "__main__":
	main()
	x = rescore()
	p = HERE / "results" / "league.json"
	j = json.loads(p.read_text())
	j["rmse vs neutral target with interleague-implied league gap"] = x
	p.write_text(json.dumps(j, indent="\t") + "\n")
	print(x)
