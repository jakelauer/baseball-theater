"""WAR v2, stage 2: one compact row per player-game with every piece v1 and v2 need.

Uses the prior study's code unchanged (`poc/war/assemble.Baselines`, `adjust.schedule_terms`)
pointed at the read-only data, so league baselines, park terms, schedule terms, fielding
ratings and positional adjustments are exactly the prior study's. Adds the stage 1 pieces,
centred on the league the same way the prior centres baserunning (per plate appearance,
per batter faced). Everything downstream (v2.py) is row-level arithmetic on these tables, so
any grouping (stint, month, single game) gives numbers that add up.

Also checks that the v1 arithmetic rebuilt from these rows equals the stored
`player_season.parquet` `war_seq` (schedule off), and writes the season constants.

Run from the worktree root:  python3 -I poc/value-discovery/agents/war-v2/s2_rows.py
Writes scratch/rows_{bat,pit,fld}.parquet, scratch/season_consts.parquet (about 2 minutes, ~2.5 GB).
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
WT = HERE.parents[3]
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SCR = HERE / "scratch"
sys.path.insert(0, str(WT / "poc" / "war"))

import assemble  # noqa: E402

assemble.DATA = WAR
import adjust  # noqa: E402

adjust.DATA = WAR
K = ["gid", "team", "player"]


def main() -> None:
	b = assemble.Baselines()
	info = adjust.schedule_terms(b)
	print("schedule coefficients (fitted 1998-2014 by the prior study):", info["coefficients used"])
	bat, pit, fld = b.bat, b.pit, b.fld

	xb = pd.read_parquet(SCR / "extras_bat.parquet").drop(columns="season")
	n0 = len(bat)
	bat = bat.merge(xb, on=K, how="left")
	assert len(bat) == n0 and bat.br_pa.notna().all(), "every batter/runner row must have its stage 1 pieces"
	chk = (bat.br_pa + bat.br_dp + bat.br_np + bat.br_alone - bat.br).abs().max()
	print("leftover pieces add back to the prior's `br`, max abs diff per player-game: %.2e" % chk)
	assert chk < 1e-9
	for c in ("br_pa", "br_dp", "br_np", "br_alone", "adv_bat", "dp_bat"):
		m = bat.groupby("season")[c].sum() / bat.groupby("season").pa.sum()
		bat["c_" + c] = bat[c] - bat.pa * bat.season.map(m)
	assert (bat.c_br_pa + bat.c_br_dp + bat.c_br_np + bat.c_br_alone - bat.br_raa).abs().max() < 1e-9
	tg_pa = bat.groupby(["gid", "team"]).pa_np.transform("sum")
	bat["rep_gshare"] = bat.pa_np / tg_pa
	bat[["season", "gid", "team", "player", "lg", "pa", "pa_np", "pa_dh", "bat_lw_raa", "dp_raa", "br_raa", "sched", "c_br_pa", "c_br_dp", "c_br_np", "c_br_alone", "c_adv_bat", "c_dp_bat", "c_lw_hr", "rep_gshare"]].to_parquet(SCR / "rows_bat.parquet", index=False)

	xp = pd.read_parquet(SCR / "extras_pit.parquet").drop(columns="season")
	n0 = len(pit)
	pit = pit.merge(xp, on=K, how="left")
	assert len(pit) == n0 and pit.wp_def.notna().all()
	m = pit.groupby("season").wp_def.sum() / pit.groupby("season").bf.sum()
	pit["c_wp"] = pit.wp_def - pit.bf * pit.season.map(m)
	pit["raw_p"] = (assemble.SP_REP * pit.sp_outs + assemble.RP_REP * pit.rp_outs) / 27.0
	pit["rep_gshare"] = pit.raw_p / pit.groupby(["gid", "team"]).raw_p.transform("sum")
	pit[["season", "gid", "team", "player", "lg", "bf", "outs", "sp_outs", "rp_outs", "starter", "bip", "lw_def_raa", "bipres_lw_raa", "sched", "c_wp", "n_wp", "res_G", "res_F", "res_L", "res_O", "raw_p", "rep_gshare"]].to_parquet(SCR / "rows_pit.parquet", index=False)

	xc = pd.read_parquet(SCR / "extras_cat.parquet").drop(columns="season")
	xc["pos"] = 2
	n0 = len(fld)
	fld = fld.merge(xc, on=K + ["pos"], how="left")
	assert len(fld) == n0
	fld[["cat_wp", "cat_nwp"]] = fld[["cat_wp", "cat_nwp"]].fillna(0.0)
	c = fld[fld.pos == 2]
	m = c.groupby("season").cat_wp.sum() / c.groupby("season").pa_on.sum()
	fld["c_cat_wp"] = np.where(fld.pos == 2, fld.cat_wp - fld.pa_on * fld.season.map(m), 0.0)
	fld[["season", "gid", "team", "player", "lg", "pos", "outs", "pa_on", "tz_adj", "cat_raa", "pos_adj", "bip_on_range", "c_cat_wp"]].to_parquet(SCR / "rows_fld.parquet", index=False)

	# season constants. Half innings: outs / 3. `b_struct` is the average number of half innings a
	# team pitches beyond those it bats, per home win (a home team that leads does not bat in the
	# last inning); it is a count from the schedule's shape, not fitted to wins or to any WAR.
	tg = pd.read_parquet(SCR / "team_game_outs.parquet")
	g = b.g.set_index("gid")
	tg = tg[tg.gid.isin(g.index)]
	hw = (g.hruns > g.vruns)
	tg["home_win"] = tg.gid.map(hw).to_numpy() & tg.home.to_numpy()
	tg["road_loss"] = tg.gid.map(hw).to_numpy() & ~tg.home.to_numpy()
	tg["d_hi"] = (tg.outs_pit - tg.outs_bat) / 3.0
	s = tg.groupby("season")
	runs = b.g.groupby("season").apply(lambda d: (d.vruns + d.hruns).sum(), include_groups=False)
	const = pd.DataFrame({
		"rpw": b.rpw, "rpg": b.rpg, "ngames": b.ngames, "lg_rpa": b.lg_rpa,
		"r_hi": runs / (s.outs_bat.sum() / 3.0),
		"b_struct": tg[tg.home_win].groupby("season").d_hi.mean(),
		"b_road": -tg[tg.road_loss].groupby("season").d_hi.mean(),
		"kappa": assemble.load_kappa(), "phi": assemble.load_phi(),
	})
	const.index.name = "season"
	const.reset_index().to_parquet(SCR / "season_consts.parquet", index=False)
	tg.to_parquet(SCR / "team_game_outs.parquet", index=False)
	print(const.loc[[1998, 2014, 2025], ["rpw", "r_hi", "b_struct", "b_road", "kappa", "phi"]].round(4).to_string())

	# v1 reproduction check from the prior's own build (schedule off) against the stored table
	ps = assemble.build(b)
	old = pd.read_parquet(WAR / "player_season.parquet", columns=["season", "team", "player", "war_seq"])
	mm = ps[["season", "team", "player", "war_seq"]].merge(old, on=["season", "team", "player"], suffixes=("", "_stored"))
	print("prior build vs stored player_season war_seq: rows %d, max abs diff %.2e" % (len(mm), (mm.war_seq - mm.war_seq_stored).abs().max()))
	ps[["season", "team", "player", "war_seq", "off_lw", "fld_seq", "pit_seq", "posadj", "rep_pos", "rep_pit", "t_res", "t_tz", "t_bip", "t_bipon"]].to_parquet(SCR / "v1_check_nosched.parquet", index=False)
	b.g[["gid", "season", "date", "number", "hometeam", "visteam", "hruns", "vruns"]].to_parquet(SCR / "games.parquet", index=False)


if __name__ == "__main__":
	main()
