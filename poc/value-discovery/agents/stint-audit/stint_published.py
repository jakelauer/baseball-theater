"""Stint audit, part 3: are the published rows attached to the right team, and the one
season-level input (Statcast OAA) that had to be split across stints.

Run from the worktree root:  python3 -I poc/value-discovery/agents/stint-audit/stint_published.py

P1  Playing time check. If the sites' per-stint rows are attached to the team the player
    played for, their PA and innings-pitched outs summed by team should match Retrosheet's
    team totals (taken from our per-game credit, already proven per game). Reports the
    team-season differences, split into team-seasons with and without traded players.
P2  Statcast OAA (appendix C of REPORT.md, evaluate_player.p4_fielding): the Savant leaderboard
    has one row per player-season, so the prior code split a traded fielder's season OAA
    runs across his teams by fielding outs. Reports how much OAA that touches, and the
    team-level slope with the traded fielders' apportioned OAA removed (a bound on how much
    the approximation can matter).
Only aggregate numbers are written (results/stint_published.json).
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[4]
WAR = ROOT / "poc" / "war"
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(WAR))
import sources  # noqa: E402

sources.DATA = WARDATA
RNG = np.random.default_rng(7)


def main() -> None:
	out = {}
	ps = pd.read_parquet(WARDATA / "player_season.parquet", columns=["season", "team", "player", "pa", "outs", "fld_outs", "tz_adj", "pot_raa"])
	ours = ps.groupby(["season", "team"])[["pa", "outs"]].sum()
	traded_teams = set(map(tuple, ps[ps.groupby(["season", "player"]).team.transform("nunique") > 1][["season", "team"]].drop_duplicates().to_numpy()))
	for name, df, hi in (("rWAR (bbref daily files)", sources.rwar(), 2025), ("fWAR (JEFFBAGWELL)", sources.fwar(), 2023)):
		df = df[df.season <= hi]
		t = df.groupby(["season", "team"])[["pa", "ipouts"]].sum().join(ours, how="inner", rsuffix="_retro")
		dpa = df.groupby(["season", "team"]).pa.sum().reindex(t.index) - ours.pa.reindex(t.index)
		dout = df.groupby(["season", "team"]).ipouts.sum().reindex(t.index) - ours.outs.reindex(t.index)
		tr = pd.Index(t.index).isin(list(traded_teams))
		out[f"P1 {name}: site playing time summed by team minus Retrosheet team totals"] = {
			"team-seasons": int(len(t)),
			"PA: mean abs diff (all / with traded players / without)": [round(float(dpa.abs().mean()), 2), round(float(dpa[tr].abs().mean()), 2), round(float(dpa[~tr].abs().mean()), 2)],
			"PA: share of team-seasons within 10 PA": round(float((dpa.abs() <= 10).mean()), 3),
			"outs: mean abs diff (all / traded / not)": [round(float(dout.abs().mean()), 2), round(float(dout[tr].abs().mean()), 2), round(float(dout[~tr].abs().mean()), 2)],
			"outs: share within 3 outs": round(float((dout.abs() <= 3).mean()), 3),
			"largest |PA diff|": round(float(dpa.abs().max()), 0), "largest |outs diff|": round(float(dout.abs().max()), 0),
		}

	# ---- P2 OAA
	reg = sources.register()
	mlbam = reg.dropna(subset=["key_mlbam"]).set_index("key_mlbam").key_retro
	parts = []
	for f in sorted((WARDATA / "savant").glob("oaa_*.csv")):
		o = pd.read_csv(f)
		o["season"] = int(f.stem.split("_")[1])
		parts.append(o[["player_id", "season", "fielding_runs_prevented"]])
	oaa = pd.concat(parts)
	oaa["player"] = oaa.player_id.map(mlbam)
	share = ps[["season", "team", "player", "fld_outs"]].copy()
	share["w"] = share.fld_outs / share.groupby(["season", "player"]).fld_outs.transform("sum")
	share["n_teams"] = share.groupby(["season", "player"]).team.transform("nunique")
	x = share.merge(oaa, on=["season", "player"])
	x["oaa_runs"] = pd.to_numeric(x.fielding_runs_prevented, errors="coerce") * x.w
	team = ps.groupby(["season", "team"]).agg(pot=("pot_raa", "sum")).reset_index()
	all_oaa = x.groupby(["season", "team"]).oaa_runs.sum().rename("oaa_all")
	one_team = x[x.n_teams == 1].groupby(["season", "team"]).oaa_runs.sum().rename("oaa_single_team_only")
	team = team.merge(all_oaa.reset_index(), on=["season", "team"], how="left").merge(one_team.reset_index(), on=["season", "team"], how="left")
	t = team[(team.season >= 2016) & (team.season != 2020)].dropna(subset=["oaa_all"]).fillna({"oaa_single_team_only": 0.0})

	def slope(col: str) -> list[float]:
		xx, yy = t[col].to_numpy(), t.pot.to_numpy()
		idx = RNG.integers(0, len(xx), (2000, len(xx)))
		bs = [np.polyfit(xx[i], yy[i], 1)[0] for i in idx]
		return [round(float(np.polyfit(xx, yy, 1)[0]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]

	mt = x[x.n_teams > 1]
	out["P2 Statcast OAA split across stints by fielding outs (appendix C)"] = {
		"OAA player-seasons matched": int(x.groupby(["season", "player"]).ngroups),
		"of which multi-team (season OAA apportioned)": int(mt.groupby(["season", "player"]).ngroups),
		"share of total |OAA runs| that was apportioned": round(float(mt.oaa_runs.abs().sum() / x.oaa_runs.abs().sum()), 3),
		"team-seasons 2016-2025 ex 2020": int(len(t)),
		"slope of team pot on summed OAA runs, as in REPORT (est, lo, hi)": slope("oaa_all"),
		"same, apportioned OAA of traded fielders dropped": slope("oaa_single_team_only"),
	}
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "stint_published.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
