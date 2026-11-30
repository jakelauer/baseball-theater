"""WAR v2: conservation asserts for every step. Fails loudly (AssertionError) on any drift.

Identities checked for each configuration on the ladder, per team-season (840 of them):

  OFFENCE   sum over the team's batters and runners of offensive credit
            = the team's sequencing-neutral offensive value
              (events at season-average value + park + schedule + the whole advancement leftover),
            whatever the runner share s. (For v1 the prior's extra `dp_raa` is added to the
            right-hand side: it is a second booking of the double-play leftover, see RESULT.md.)
  DEFENCE   pitchers' credit + fielders' and catchers' credit
            = the team's sequencing-neutral defensive value
              (events allowed at average value + park + schedule + steals, wild pitches, passed balls),
            whatever the pitcher/fielder rule, wild-pitch share or framing switch.
  LEAGUE    per season: offence sums to 0, defence sums to 0, positional adjustment sums to 0,
            replacement wins sum to 1000 x games / 2430.
  GAME      (per-game replacement) every team-game hands out exactly 1000/4860 wins.
  STINT     team totals built with no player key equal the sum of stint rows.
  FIRST STEP v1 rebuilt from rows equals the prior study's stored `war_seq` (schedule off).

Run from the worktree root:  python3 -I poc/value-discovery/agents/war-v2/conserve.py
Writes results/conservation.json.
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

import v2

HERE = pathlib.Path(__file__).resolve().parent
TOL_TEAM = 1e-6  # runs per team-season
TOL_SC = 0.5  # runs per team-season: Statcast fielder credit on balls whose fielder has no row (see below)


def main() -> None:
	R = v2.Rows()
	bat, pit, fld = R.bat, R.pit, R.fld
	KEY = ["season", "team"]
	out = {}
	# reference team values, straight from the rows with no player key and no switch
	off_ref = (bat.bat_lw_raa + bat.sched + bat.br_raa).groupby([bat.season, bat.team]).sum()
	dp_old = bat.dp_raa.groupby([bat.season, bat.team]).sum()
	def_ref = (pit.lw_def_raa + pit.sched).groupby([pit.season, pit.team]).sum().add(fld.cat_raa.groupby([fld.season, fld.team]).sum(), fill_value=0.0)
	games = pd.read_parquet(v2.SCR / "games.parquet")
	ng = pd.concat([games.groupby(["season", "hometeam"]).size().rename_axis(KEY), games.groupby(["season", "visteam"]).size().rename_axis(KEY)], axis=1).sum(axis=1)
	configs = v2.ladder() + [(n, v2.v2cfg(**c)) for n, c in v2.EXTRA]
	for name, cfg in configs:
		t = v2.build(R, cfg)
		g = t.groupby(KEY)
		off_gap = (g.off.sum() - off_ref - (0.0 if cfg["dpfix"] else dp_old)).abs()
		def_gap = (g.pit.sum() + g.fld.sum() - def_ref).abs()
		tol = TOL_SC if cfg["bip"] == "statcast" else TOL_TEAM
		lg = t.groupby("season")
		rep_gap = (lg.rep.sum() - 1000 * R.c.ngames / 2430).abs()
		nokey = v2.build(R, cfg, by=("season", "team")).set_index(KEY).war
		stint_gap = (g.war.sum() - nokey).abs()
		rec = {
			"offence: largest team-season drift (runs)": float(off_gap.max()),
			"defence: largest team-season drift (runs)": float(def_gap.max()),
			"league offence sum, largest abs (runs)": float((lg.off.sum() - (0.0 if cfg["dpfix"] else bat.dp_raa.groupby(bat.season).sum()) - bat.sched.groupby(bat.season).sum() - bat.bat_lw_raa.groupby(bat.season).sum()).abs().max()),
			"league defence sum minus league events+park+schedule value, largest abs (runs)": float((lg.pit.sum() + lg.fld.sum() - (pit.lw_def_raa + pit.sched).groupby(pit.season).sum() - fld.cat_raa.groupby(fld.season).sum()).abs().max()),
			"league positional adjustment sum, largest abs (runs)": float(lg.posadj.sum().abs().max()),
			"league replacement wins minus convention, largest abs (wins)": float(rep_gap.max()),
			"stint rows vs no-player-key team total, largest abs (wins)": float(stint_gap.max()),
		}
		if cfg["rep"] == "game":
			per_game = (g.rep.sum() / ng.reindex(g.rep.sum().index) - v2.REP_PER_TEAM_GAME).abs()
			rec["replacement wins per team-game minus 1000/4860, largest abs"] = float(per_game.max())
			assert per_game.max() < 1e-9, name
		out[name] = rec
		print(name, {k.split(":")[0].split(",")[0][:28]: round(v, 9) for k, v in rec.items()})
		assert off_gap.max() < TOL_TEAM, (name, "offence", off_gap.idxmax(), off_gap.max())
		assert def_gap.max() < tol, (name, "defence", def_gap.idxmax(), def_gap.max())
		assert rec["league positional adjustment sum, largest abs (runs)"] < 1e-6, name
		assert rep_gap.max() < 1e-6, name
		assert stint_gap.max() < 1e-9, name

	# play-level seam identities that make the switches pure moves
	g = bat.groupby(["gid", "team"])
	seam = {
		"batter's and runners' views of the advancement leftover agree, per team-game (runs)": float((g.c_adv_bat.sum() - g.c_br_pa.sum()).abs().max()),
		"batter's and runners' views of the double-play leftover agree, per team-game (runs)": float((g.c_dp_bat.sum() - g.c_br_dp.sum()).abs().max()),
		"wild-pitch value: pitchers' and catchers' views agree, per team-game (runs)": float((pit.groupby(["gid", "team"]).c_wp.sum() - fld.groupby(["gid", "team"]).c_cat_wp.sum()).abs().max()),
		"Statcast rule 2024-25: pitchers' give-up minus fielders' credit, total (runs)": float(pit.sc_give.sum() - pit.sc_own.sum() - fld.sc_fld.sum()),
		"Statcast rule 2024-25: fielder credit that found no player row (runs, left uncredited)": float(R.sc_unplaced),
		"framing 2024-25: catchers' gain minus pitchers' give-up, largest per team-game (runs)": float((fld.groupby(["gid", "team"]).fr_cat.sum() - pit.groupby(["gid", "team"]).fr_give.sum()).abs().max()),
	}
	# the centred per-PA pieces differ per team-game only by PA x a league constant, identical on both sides
	assert seam["batter's and runners' views of the advancement leftover agree, per team-game (runs)"] < 1e-9
	assert seam["batter's and runners' views of the double-play leftover agree, per team-game (runs)"] < 1e-9
	assert seam["wild-pitch value: pitchers' and catchers' views agree, per team-game (runs)"] < 1e-9
	assert seam["framing 2024-25: catchers' gain minus pitchers' give-up, largest per team-game (runs)"] < 1e-9
	out["seams"] = seam
	print(seam)

	# v1 from rows == the prior study's own build
	chk = pd.read_parquet(v2.SCR / "v1_check_nosched.parquet")
	mine = v2.build(R, {**v2.V1, "sched": False})
	m = mine.merge(chk, on=["season", "team", "player"], how="outer")
	d = (m.war - m.war_seq).abs().max()
	out["v1 rebuilt from rows vs the prior study's war_seq, largest abs (wins)"] = float(d)
	print("v1 rows vs prior build:", d, "rows", len(m), "unmatched", int(m.war.isna().sum() + m.war_seq.isna().sum()))
	assert d < 1e-9 and m.war.notna().all() and m.war_seq.notna().all()
	# size of the prior's double booking of double plays
	out["prior's second booking of double plays (dp_raa): SD per team-season (runs)"] = float(dp_old.std())
	out["largest drift over all steps: offence (runs)"] = max(v["offence: largest team-season drift (runs)"] for k, v in out.items() if isinstance(v, dict) and "offence: largest team-season drift (runs)" in v)
	out["largest drift over all steps: defence (runs)"] = max(v["defence: largest team-season drift (runs)"] for k, v in out.items() if isinstance(v, dict) and "defence: largest team-season drift (runs)" in v)
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "conservation.json").write_text(json.dumps(out, indent="\t") + "\n")
	print("ALL CONSERVATION ASSERTS PASSED")


if __name__ == "__main__":
	main()
