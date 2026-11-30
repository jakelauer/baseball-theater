"""WAR v2: who moved. The owner's point: it matters who gets the credit.

Compares each player's WAR under v1 (the prior study's carried-forward version) and v2,
per player-season (stints summed, each stint built only from that team's games), and
separates two things that are easy to confuse:
  * calibration (runs-to-wins and replacement shares): changes everybody's number a little
    and changes team totals;
  * credit moves (double plays, runner share, per-play pitcher/fielder split, wild pitches;
    and for 2025 the Statcast ball-in-play rule and provisional framing): move runs between
    teammates and leave every team total exactly where it was.

For Statcast seasons (2025) "v2" means v2 with the Statcast ball-in-play rule and the
framing term; the Retrosheet-only v2 and the no-framing version are shown beside it.

Run from the worktree root:  python3 poc/value-discovery/agents/war-v2/moved.py
Writes results/moved_summary.csv, results/moved_2025_top_bottom10.csv, results/moved.json.
Leaderboards hold our own values only.
"""
from __future__ import annotations

import glob
import json
import pathlib
import zipfile

import numpy as np
import pandas as pd

import v2

HERE = pathlib.Path(__file__).resolve().parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
PK = ["season", "player"]


def names() -> pd.Series:
	with zipfile.ZipFile(WAR / "retrosheet" / "biodata.zip") as z:
		b = pd.read_csv(z.open("biofile0.csv"), usecols=["id", "usename", "lastname"], dtype=str)
	return (b.usename.fillna("") + " " + b.lastname.fillna("")).set_axis(b.id)


def sprint() -> pd.DataFrame:
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
	reg = reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
	parts = []
	for y in range(2016, 2026):
		s = pd.read_csv(WAR / "savant" / f"sprint_{y}.csv", encoding="utf-8-sig")
		parts.append(pd.DataFrame({"season": y, "player": s.player_id.map(reg), "sprint": pd.to_numeric(s.sprint_speed, errors="coerce")}))
	return pd.concat(parts).dropna().drop_duplicates(PK).set_index(PK).sprint


def stats(d: pd.Series) -> dict:
	d = d.dropna()
	return {"n": int(len(d)), "sd": round(float(d.std()), 3), "mean": round(float(d.mean()), 3), "share_over_0.5": round(float((d.abs() > 0.5).mean()), 3), "share_over_1.0": round(float((d.abs() > 1.0).mean()), 3),
		"p05": round(float(d.quantile(0.05)), 2), "p95": round(float(d.quantile(0.95)), 2), "max_abs": round(float(d.abs().max()), 2)}


def main() -> None:
	R = v2.Rows()
	lad = dict(v2.ladder())
	V1 = v2.V1
	V2 = v2.v2cfg()
	cfgs = {
		"v1": V1,
		"v2": V2,
		"v2sc": v2.v2cfg(bip="statcast"),
		"v2scfr": v2.v2cfg(bip="statcast", framing=True),
		# credit rules of v2 on v1's calibration: isolates the moves between teammates
		"credit": {**V2, "calib": "v1", "rep": "pa"},
		"credit_sc": {**V2, "calib": "v1", "rep": "pa", "bip": "statcast"},
		"credit_scfr": {**V2, "calib": "v1", "rep": "pa", "bip": "statcast", "framing": True},
		"only_run75": {**V1, "dpfix": True, "s": 0.75},
		# one seam at a time on v1's calibration (each is a pure move; b0 also removes the double booking)
		"only_dp": {**V1, "dpfix": True},
		"only_run": {**V1, "dpfix": True, "s": 0.45},
		"only_bip": {**V1, "bip": "play"},
		"only_wp": {**V1, "wp_c": 0.5},
		"only_calib": {**V1, "calib": "struct", "rep": "game"},
		"only_type": {**V1, "bip": "type"},
	}
	T = {}
	for k, cfg in cfgs.items():
		t = v2.build(R, cfg, parts=(k in ("v1", "v2", "v2sc", "v2scfr")))
		T[k] = t
	base = T["v1"].groupby(PK)[["pa", "pa_np", "bf", "outs", "sp_outs", "rp_outs", "fld_outs"]].sum()
	war = pd.DataFrame({k: t.groupby(PK).war.sum() for k, t in T.items()}).reindex(base.index)
	raa = pd.DataFrame({k: t.groupby(PK).raa.sum() for k, t in T.items()}).reindex(base.index)
	pos = v2.main_pos(R).reindex(base.index).fillna(0.0)
	sp = sprint().reindex(base.index)
	hr = R.bat.groupby(PK).c_lw_hr.sum().reindex(base.index)
	season = base.index.get_level_values("season")
	ok_season = season != 2020

	d = pd.DataFrame(index=base.index)
	d["total"] = war.v2 - war.v1
	d["credit"] = war.credit - war.v1  # wins, v1 scale
	d["calibration"] = war.only_calib - war.v1
	d["dp_runs"] = raa.only_dp - raa.v1
	d["runner_share_runs"] = raa.only_run - raa.only_dp
	d["runner_share_0.75_runs"] = raa.only_run75 - raa.only_dp
	d["bip_runs"] = raa.only_bip - raa.v1
	d["wp_runs"] = raa.only_wp - raa.v1
	d["bytype_vs_perplay_runs"] = raa.only_type - raa.only_bip

	hitters = (base.pa_np >= 300)
	roles = {
		"all player-seasons with 300+ PA or 150+ outs pitched": (hitters | (base.outs >= 150)),
		"hitters, 300+ PA": hitters,
		"starters, 100+ IP as a starter": base.sp_outs >= 300,
		"relievers, 40+ relief IP and under 10 as a starter": (base.rp_outs >= 120) & (base.sp_outs < 30),
		"catchers, 2000+ outs caught": pos.get(2, 0) >= 2000,
		"shortstops and centre fielders, 2500+ outs there": (pos.get(6, 0) + pos.get(8, 0)) >= 2500,
		"other fielders (not C, SS, CF), 2500+ outs in the field": (pos.drop(columns=[c for c in (2, 6, 8) if c in pos.columns]).sum(axis=1) >= 2500),
		"fast runners, sprint 29+ ft/s, 300+ PA (2016+)": hitters & (sp >= 29.0),
		"slow runners, sprint under 26 ft/s, 300+ PA (2016+)": hitters & (sp < 26.0),
		"sluggers, top tenth of home-run value among 400+ PA": (base.pa_np >= 400) & (hr >= hr[base.pa_np >= 400].quantile(0.9)),
	}
	rows = []
	for period, pm in (("2015-2025 ex 2020", ok_season & (season >= 2015)), ("1998-2014", season <= 2014)):
		for role, m in roles.items():
			mm = (m & pm).to_numpy()
			if mm.sum() < 20:
				continue
			for col, unit in (("total", "wins"), ("calibration", "wins"), ("credit", "wins"), ("dp_runs", "runs"), ("runner_share_runs", "runs"), ("runner_share_0.75_runs", "runs"), ("bip_runs", "runs"), ("wp_runs", "runs"), ("bytype_vs_perplay_runs", "runs")):
				rows.append({"seasons": period, "role": role, "change": col, "unit": unit, **stats(d[col][mm])})
	summ = pd.DataFrame(rows)
	summ.to_csv(HERE / "results" / "moved_summary.csv", index=False)
	pd.set_option("display.width", 250)
	pd.set_option("display.max_colwidth", 70)
	print(summ[(summ.seasons == "2015-2025 ex 2020") & summ.change.isin(["total", "calibration", "credit"])].to_string(index=False))
	print(summ[(summ.seasons == "2015-2025 ex 2020") & ~summ.change.isin(["total", "calibration", "credit"])].to_string(index=False))

	# Statcast seasons (2024-25): change vs the Retrosheet-only v2, by role
	y = season == 2025
	y2 = pd.Series(season.isin([2024, 2025]), index=base.index)
	sc = pd.DataFrame(index=base.index)
	sc["statcast_vs_v2_wins"] = war.v2sc - war.v2
	sc["framing_wins"] = war.v2scfr - war.v2sc
	sc["total_v1_to_v2_statcast_and_framing"] = war.v2scfr - war.v1
	sc["credit_only_v1_to_v2_statcast_and_framing"] = war.credit_scfr - war.v1
	rows25 = []
	for role, m in roles.items():
		mm = (m & y2).to_numpy()
		if mm.sum() < 8:
			continue
		for col in sc.columns:
			rows25.append({"role": role, "change": col, **stats(sc[col][mm])})
	s25 = pd.DataFrame(rows25)
	s25.to_csv(HERE / "results" / "moved_statcast_seasons_by_role.csv", index=False)
	print(s25.to_string(index=False))

	# top 10 gainers and losers, 2025 (v1 -> v2 with the Statcast rule and framing), our own values only
	nm = names()
	comp = {}
	for k in ("v1", "v2scfr"):
		g = T[k][T[k].season == 2025].groupby("player")[["off", "fld", "pit", "posadj", "rep", "war", "o_bat", "o_dp", "o_advb", "o_run", "f_range", "f_cat", "p_give", "p_own", "p_wp"]].sum()
		comp[k] = g
	a, b = comp["v1"], comp["v2scfr"]
	lb = pd.DataFrame({
		"name": a.index.map(nm), "war_v1": a.war, "war_v2": b.war, "change": b.war - a.war,
		"war_v2_retrosheet_rule": war.v2[y].droplevel(0).reindex(a.index), "war_v2_statcast_no_framing": war.v2sc[y].droplevel(0).reindex(a.index),
		"d_batting_runs": (b.o_bat + b.o_dp + b.o_advb) - (a.o_bat + a.o_dp + a.o_advb), "d_running_runs": b.o_run - a.o_run,
		"d_fielding_runs": b.fld - a.fld, "d_pitching_runs": b.pit - a.pit, "d_replacement_wins": b.rep - a.rep,
	})
	lb = lb.sort_values("change", ascending=False)
	top = pd.concat([lb.head(10).assign(end="gainers"), lb.tail(10).assign(end="losers")]).round(2)
	top.to_csv(HERE / "results" / "moved_2025_top_bottom10.csv")
	print(top.to_string())
	# and by credit only (calibration held at v1): the pure "who gets the credit" list
	cr = (war.credit_scfr - war.v1)[y].droplevel(0).sort_values(ascending=False)
	cl = pd.concat([cr.head(10), cr.tail(10)]).rename("credit_only_change_wins").to_frame()
	cl.insert(0, "name", cl.index.map(nm))
	cl.round(2).to_csv(HERE / "results" / "moved_2025_credit_only_top_bottom10.csv")
	print(cl.round(2).to_string())

	js = {
		"correlation of v1 and v2 WAR, player-seasons 2015-2025 ex 2020 with 300+ PA or 150+ outs": round(float(np.corrcoef(war.v1[(roles["all player-seasons with 300+ PA or 150+ outs pitched"] & ok_season & (season >= 2015))], war.v2[(roles["all player-seasons with 300+ PA or 150+ outs pitched"] & ok_season & (season >= 2015))])[0, 1]), 4),
		"2024-25 correlation of v2 (Retrosheet rule) and v2 with the Statcast rule and framing, same players": round(float(np.corrcoef(war.v2[y2 & roles["all player-seasons with 300+ PA or 150+ outs pitched"]], war.v2scfr[y2 & roles["all player-seasons with 300+ PA or 150+ outs pitched"]])[0, 1]), 4),
		"league total WAR by version, 2025": {k: round(float(war[k][y].sum()), 3) for k in ("v1", "v2", "v2sc", "v2scfr")},
	}
	(HERE / "results" / "moved.json").write_text(json.dumps(js, indent="\t") + "\n")
	print(js)


if __name__ == "__main__":
	main()
