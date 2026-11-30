"""Stage 1 of the full-season team-accounting test: one row per team-season, 1998-2025.

For every team-season this collects, from full regular seasons only:
  * targets: real wins and runs, BaseRuns runs for and against, the park and schedule terms
    of the prior study (same factors the players' WAR uses), and the outs the team batted
    and fielded (for the innings baseline);
  * our systems, summed over the team's player-stints (WAR earned in that team's games
    only): run sub-totals and WAR, without and with the schedule adjustment;
  * the published Baseball-Reference WAR per stint with its run sub-totals;
  * the second-hand FanGraphs WAR per stint (JEFFBAGWELL file, through 2023).

Uses the prior study's code (poc/war) unchanged, pointed at the read-only data. The output
holds per-team sums of published WAR, so it goes to scratch/ (git-ignored) and is never
committed. Run from the worktree root:
  python3 -I poc/value-discovery/agents/full-season/build.py
"""
from __future__ import annotations

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
WT = HERE.parents[3]
sys.path.insert(0, str(WT / "poc" / "war"))
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import assemble  # noqa: E402
import targets  # noqa: E402
import sources  # noqa: E402

assemble.DATA = WAR
targets.DATA = WAR
sources.DATA = WAR
import adjust  # noqa: E402

adjust.DATA = WAR
KEY = ["season", "team"]
# Tiebreaker games ("game 163"): the sites count them as regular season, Retrosheet and our
# WAR do not (agents/stint-audit/RESULT.md, P1). The sites' totals for these team-seasons
# cover one extra game, so their replacement wins and per-162 scaling use g + 1.
TIEBREAK = {(1998, "SFN"), (1998, "CHN"), (1999, "NYN"), (1999, "CIN"), (2007, "SDN"), (2007, "COL"), (2008, "MIN"), (2008, "CHA"),
	(2009, "DET"), (2009, "MIN"), (2013, "TBA"), (2013, "TEX"), (2018, "MIL"), (2018, "CHN"), (2018, "COL"), (2018, "LAN")}
OURS = ["pa", "pa_np", "bf", "outs", "off_lw", "off_ctx", "br_raa", "fld_seq", "fld_ctx", "fld_full", "cat_raa", "pit_seq", "pit_ctx", "pit_fip", "pit_ra",
	"lw_def_raa", "fip_def_raa", "ctx_base_raa", "pot_raa", "posadj", "rep_pos", "rep_pit", "war_seq", "war_ctx", "war_fip", "war_ra", "war_neutral"]


def main() -> None:
	b = assemble.Baselines()
	adjust.schedule_terms(b)
	t = assemble.team_table(b).set_index(KEY)

	# --- BaseRuns runs, exactly as adjust.neutral_targets builds them (season-scaled to real runs)
	comp = targets.components(range(1998, 2026))
	cols = ["ab", "h", "tb", "hr", "walk", "hbp"]
	off, dfn = comp.groupby(["season", "batteam"])[cols].sum(), comp.groupby(["season", "pitteam"])[cols].sum()
	rs, ra = targets.baseruns(off).reindex(t.index), targets.baseruns(dfn).reindex(t.index)
	scale = t.rs.groupby("season").transform("sum") / rs.groupby("season").transform("sum")
	t["B_rs"], t["B_ra"] = rs * scale, ra * scale
	del comp
	bb, pp = b.bat, b.pit
	t["park_b"] = (bb.pa * bb.season.map(b.lg_rpa) * (bb.pf - 1)).groupby([bb.season, bb.team]).sum().reindex(t.index)
	t["park_p"] = (pp.bf * pp.season.map(b.lg_rpa) * (pp.pf - 1)).groupby([pp.season, pp.team]).sum().reindex(t.index)
	t["sched_b"] = bb.groupby(KEY).sched.sum().reindex(t.index)
	t["sched_p"] = pp.groupby(KEY).sched.sum().reindex(t.index)
	# cross-check against the prior study's own function (per-162 wins)
	nt = adjust.neutral_targets(b, targets.components(range(1998, 2026)), set(b.g.gid))
	t["chk_bsr"], t["chk_neutral"], t["chk_park_only"] = nt.bsr.reindex(t.index), nt.bsr_neutral.reindex(t.index), nt.bsr_park_only.reindex(t.index)

	# --- outs fielded and outs batted (the opponent's fielded outs in the same games)
	go = pp.groupby(["gid", "team"]).outs.sum().reset_index()
	tot = go.groupby("gid").outs.transform("sum")
	go["outs_bat"] = tot - go.outs
	go["season"] = go.gid.map(b.g.set_index("gid").season)
	o = go.groupby(KEY)[["outs", "outs_bat"]].sum().rename(columns={"outs": "outs_def"})
	t = t.join(o)
	t["rpg"] = t.index.get_level_values("season").map(b.rpg)  # both teams
	t["rpw"] = t.index.get_level_values("season").map(b.rpw)
	t["lg_rpa"] = t.index.get_level_values("season").map(b.lg_rpa)

	# --- our systems, without and with the schedule adjustment, per team (stint rows summed)
	for tag, sign in (("ns", 0), ("sa", 1)):
		if sign:
			adjust.toggle(b, +1)
		ps = assemble.build(b)
		if sign:
			adjust.toggle(b, -1)
		s = ps.groupby(KEY)[OURS].sum()
		s["t_res"], s["t_tz"], s["t_pot"] = ps.groupby(KEY).t_res.first(), ps.groupby(KEY).t_tz.first(), ps.groupby(KEY).t_pot.first()
		t = t.join(s.add_suffix("_" + tag))
	del ps

	# --- published Baseball-Reference WAR, per stint, with run sub-totals
	num = lambda f: pd.read_csv(WAR / "bbref" / f, na_values="NULL", encoding="latin-1", low_memory=False)
	bat, pit = num("war_daily_bat.txt"), num("war_daily_pitch.txt")
	bat = bat[(bat.year_ID >= 1998) & (bat.year_ID <= 2025) & bat.lg_ID.isin(["AL", "NL"])].copy()
	pit = pit[(pit.year_ID >= 1998) & (pit.year_ID <= 2025) & pit.lg_ID.isin(["AL", "NL"])].copy()
	for d in (bat, pit):
		d["team"] = sources._retro_team(d.team_ID)
		d["season"] = d.year_ID
	# the fielding number that is really inside WAR: runs above average minus every other part
	bat["field_eff"] = bat.runs_above_avg - (bat.runs_bat + bat.runs_br + bat.runs_dp + bat.runs_position + bat.runs_position_p)
	rb = bat.groupby(KEY)[["PA", "runs_bat", "runs_br", "runs_dp", "runs_field", "field_eff", "runs_position", "runs_position_p", "runs_replacement", "runs_above_avg", "WAA", "WAR", "WAR_rep"]].sum().add_prefix("rb_")
	ppf = pit.PPF_custom.fillna(pit.PPF) / 100.0
	pit["park_runs"] = pit.xRA_final * (1 - 1 / ppf)  # runs the park adds to what an average pitcher would allow
	pit["sprp"] = pit.xRA_sprp_adj.fillna(0.0)
	pit["extras"] = pit.xRA_extras_adj.fillna(0.0)
	rp = pit.groupby(KEY)[["IPouts", "RA", "xRA", "xRA_def_pitcher", "sprp", "extras", "xRA_final", "park_runs", "runs_above_avg", "runs_above_avg_adj", "WAA", "WAA_adj", "WAR", "WAR_rep"]].sum().add_prefix("rp_")
	t = t.join(rb).join(rp)

	# --- second-hand FanGraphs WAR per stint (through 2023)
	f = sources.fwar()
	fs = f.groupby(KEY).agg(f_pos=("war_pos", "sum"), f_pit=("war_pit", "sum"), f_avgpos=("avg_pos", "sum"), f_ra9pit=("ra9_pit", "sum"), f_brpit_snap=("br_pit_snapshot", "sum"))
	t = t.join(fs)
	t["g_site"] = t.g + np.array([1 if k in TIEBREAK else 0 for k in t.index])
	(HERE / "scratch").mkdir(exist_ok=True)
	t.reset_index().to_parquet(HERE / "scratch" / "team.parquet", index=False)
	print(t.shape, "team-seasons written")
	print("neutral target cross-check, max abs diff (wins/162):", float(np.abs(pyth(t.B_rs - t.park_b + t.sched_b, t.B_ra - t.park_p - t.sched_p, t.g) - t.chk_neutral).max()))


def pyth(rs: pd.Series, ra: pd.Series, g: pd.Series) -> pd.Series:
	"""PythagenPat expected wins per 162 games."""
	x = ((rs + ra) / g) ** 0.287
	return 162 * rs ** x / (rs ** x + ra ** x)


if __name__ == "__main__":
	main()
