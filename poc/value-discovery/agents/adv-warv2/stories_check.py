"""adv-warv2: known stories under v2, from war-v2's row tables with MY implementation of SPEC.md
(Retrosheet rule; Statcast rule + framing for 2025), including my own runs-to-wins constants and
per-team-game replacement shares. Also the 2025 v2 top 10 (our own values only).

Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-warv2/stories_check.py
"""
from __future__ import annotations

import importlib.util
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
SCR2 = AG / "war-v2" / "scratch"
REPG = 1000.0 / 4860.0
SEAS = [2008, 2015, 2025]
PHI, S, WPC = 0.465, 0.45, 0.5


def consts() -> pd.DataFrame:
	sp = importlib.util.spec_from_file_location("tr", HERE / "team_regrade.py")
	tr = importlib.util.module_from_spec(sp)
	sp.loader.exec_module(tr)
	return tr.season_consts(tr.games())


def main() -> None:
	c = consts()
	conv = 1.0 / (c.rpw + c.r_hi * c.b)
	bat = pd.read_parquet(SCR2 / "rows_bat.parquet")
	bat = bat[bat.season.isin(SEAS)].copy()
	pit = pd.read_parquet(SCR2 / "rows_pit.parquet")
	pit = pit[pit.season.isin(SEAS)].copy()
	fld = pd.read_parquet(SCR2 / "rows_fld.parquet")
	fld = fld[fld.season.isin(SEAS)].copy()
	# positional league adjustment (my own): pos_adj + DH, minus league-season shortfall per non-pitcher PA
	lg_f = fld.groupby(["season", "lg"]).pos_adj.sum()
	lg_dh = (bat.pa_dh * -17.5 / 700).groupby([bat.season, bat.lg]).sum()
	lg_pa = bat.groupby(["season", "lg"]).pa_np.sum()
	L = (lg_f.add(lg_dh, fill_value=0)) / lg_pa
	bat["posadj"] = bat.pa_dh * -17.5 / 700 - bat.pa_np * pd.MultiIndex.from_arrays([bat.season, bat.lg]).map(L).to_numpy()
	bat["off"] = bat.bat_lw_raa + bat.sched + bat.c_dp_bat + (1 - S) * bat.c_adv_bat + S * bat.c_br_pa + bat.c_br_np + bat.c_br_alone
	bat["rep"] = REPG * 0.57 * bat.pa_np / bat.groupby(["gid", "team"]).pa_np.transform("sum")
	raw = (0.12 * pit.sp_outs + 0.03 * pit.rp_outs) / 27
	pit["rep"] = REPG * 0.43 * raw / raw.groupby([pit.gid, pit.team]).transform("sum")
	tres = pit.groupby(["season", "team"]).bipres_lw_raa.sum()
	ft = fld.groupby(["season", "team"])[["tz_adj", "bip_on_range"]].sum()
	kf = pd.MultiIndex.from_arrays([fld.season, fld.team])
	slack = kf.map(tres - ft.tz_adj).to_numpy() * fld.bip_on_range / kf.map(ft.bip_on_range).to_numpy()
	fld["rng"] = PHI * (fld.tz_adj + np.nan_to_num(slack))
	pit["pitr"] = pit.lw_def_raa + pit.sched - PHI * pit.bipres_lw_raa - WPC * pit.c_wp
	fld["catr"] = fld.cat_raa + WPC * fld.c_cat_wp
	# Statcast + framing for 2025 (war-v2's per-ball pieces, my join)
	K = ["gid", "team", "player"]
	y = 2025
	scf = pd.read_parquet(SCR2 / f"sc_fld_{y}.parquet")
	scp = pd.read_parquet(SCR2 / f"sc_pit_{y}.parquet")
	frc = pd.read_parquet(SCR2 / f"fr_cat_{y}.parquet")
	frp = pd.read_parquet(SCR2 / f"fr_pit_{y}.parquet")
	pit = pit.merge(scp[K + ["sc_give"]], on=K, how="left").merge(scf[scf.pos == 1][K + ["sc_fld"]].rename(columns={"sc_fld": "sc_own"}), on=K, how="left").merge(frp[K + ["fr_give"]], on=K, how="left")
	fld = fld.merge(scf[scf.pos > 1][K + ["pos", "sc_fld"]], on=K + ["pos"], how="left").merge(frc[K + ["fr_cat"]].assign(pos=2), on=K + ["pos"], how="left")
	for t, cols in ((pit, ["sc_give", "sc_own", "fr_give"]), (fld, ["sc_fld", "fr_cat"])):
		t[cols] = t[cols].fillna(0.0)
	is25p, is25f = pit.season == 2025, fld.season == 2025
	pit["pitr_sc"] = np.where(is25p, pit.lw_def_raa + pit.sched - pit.sc_give + pit.sc_own - WPC * pit.c_wp - pit.fr_give, pit.pitr)
	fld["rng_sc"] = np.where(is25f, fld.sc_fld, fld.rng)
	fld["catr_sc"] = fld.catr + fld.fr_cat
	games = pd.read_parquet(SCR2 / "games.parquet")[["gid", "date"]]

	def table(sc: bool) -> pd.DataFrame:
		b = pd.DataFrame({"season": bat.season, "gid": bat.gid, "team": bat.team, "player": bat.player, "runs": bat.off + bat.posadj, "rep": bat.rep, "pa": bat.pa})
		p = pd.DataFrame({"season": pit.season, "gid": pit.gid, "team": pit.team, "player": pit.player, "runs": pit.pitr_sc if sc else pit.pitr, "rep": pit.rep, "pa": 0})
		f = pd.DataFrame({"season": fld.season, "gid": fld.gid, "team": fld.team, "player": fld.player, "runs": (fld.rng_sc + fld.catr_sc if sc else fld.rng + fld.catr) + fld.pos_adj, "rep": 0.0, "pa": 0})
		x = pd.concat([b, p, f])
		x["war"] = x.runs * x.season.map(conv).to_numpy() + x.rep
		return x.merge(games, on="gid", how="left")

	out = {}
	x = table(False)
	xs = table(True)
	for pid, yr in (("arrij001", 2015), ("ramim002", 2008), ("sabac001", 2008)):
		r = x[(x.player == pid) & (x.season == yr)]
		out[f"{pid} {yr} per stint (Retrosheet rule)"] = r.groupby("team").war.sum().round(2).to_dict()
		if pid == "arrij001":
			d = pd.to_datetime(r.date.astype(str))
			out["arrij001 2015 halves (<= 2015-07-12)"] = {"first": round(float(r.war[d <= "2015-07-12"].sum()), 2), "second": round(float(r.war[d > "2015-07-12"].sum()), 2)}
	ids = {k: v for k, v in (("crow", "crowp001"), ("raleigh", "ralec001"))}
	for k, pid in ids.items():
		out[f"{pid} 2025"] = {"retrosheet rule": round(float(x[(x.player == pid) & (x.season == 2025)].war.sum()), 2), "statcast + framing": round(float(xs[(xs.player == pid) & (xs.season == 2025)].war.sum()), 2)}
	top = xs[xs.season == 2025].groupby("player").war.sum().sort_values(ascending=False).head(10).round(2)
	out["2025 v2 (Statcast + framing) top 10, retro ids"] = top.to_dict()
	out["2025 league total v2 WAR"] = round(float(xs[xs.season == 2025].war.sum()), 2)
	(HERE / "results" / "stories_check.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
