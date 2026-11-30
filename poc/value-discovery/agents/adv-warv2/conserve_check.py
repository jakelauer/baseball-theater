"""adv-warv2: conservation and the double-play double count, independently.

(A) Double play. From the event files, my own double-play part of each plate appearance's leftover:
    mean run value by (event class, state, grounded into DP or not) minus mean by (event class, state),
    pooled over seasons, written by my code (not war-v2's s1). Summed per team-season and centred per PA,
    compared with the prior's `dp_raa` (the second booking) and with the prior's runner leftover `br`.
(B) v2 player credit for five seasons built from war-v2's row tables by MY implementation of SPEC.md
    (not v2.build), then team offence / defence identities, and a comparison of my player totals with
    war-v2's build for the same seasons.
(C) The offence/defence asymmetry: the leftover a team's runners earn is credited to them but never
    debited to the defence that allowed it. Size per team-season.

Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-warv2/conserve_check.py
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SCR2 = AG / "war-v2" / "scratch"
SEAS = [2005, 2012, 2019, 2024, 2025]
K = ["season", "team"]


def dp_part() -> pd.DataFrame:
	cols = ["season", "gid", "batteam", "pa", "ev", "s_pre", "gdp", "dre", "br1_pre", "outs_pre"]
	d = pd.concat([pd.read_parquet(W / "events" / f"{y}.parquet", columns=cols) for y in range(1998, 2026)], ignore_index=True)
	d = d[d.pa == 1]
	m_es = d.groupby(["ev", "s_pre"]).dre.transform("mean")
	m_esg = d.groupby(["ev", "s_pre", "gdp"]).dre.transform("mean")
	d["dpx"] = m_esg - m_es
	t = d.groupby(["season", "batteam"]).agg(dpx=("dpx", "sum"), pa=("pa", "sum"), gdp=("gdp", "sum")).rename_axis(K)
	t["dpx_c"] = t.dpx - t.pa * t.groupby("season").dpx.transform("sum") / t.groupby("season").pa.transform("sum")
	return t


def main() -> None:
	out = {}
	# ---- (A)
	t = dp_part()
	ps = pd.read_parquet(W / "player_season.parquet", columns=K + ["dp_raa", "br_raa"]).groupby(K).sum()
	t = t.join(ps)
	x, y = t.dpx_c.to_numpy(), t.dp_raa.to_numpy()
	out["A double play"] = {
		"team-seasons": int(len(t)),
		"SD per team-season: prior's dp_raa (second booking)": round(float(y.std()), 2),
		"SD per team-season: my DP part of the leftover (inside the runners' br)": round(float(x.std()), 2),
		"correlation of the two": round(float(np.corrcoef(x, y)[0, 1]), 3),
		"slope of dp_raa on my DP part": round(float(np.polyfit(x, y, 1)[0]), 3),
		"correlation of my DP part with the runners' whole br_raa": round(float(np.corrcoef(x, t.br_raa)[0, 1]), 3),
	}
	# ---- (B) my implementation of SPEC.md on war-v2's rows
	bat = pd.read_parquet(SCR2 / "rows_bat.parquet")
	bat = bat[bat.season.isin(SEAS)]
	pit = pd.read_parquet(SCR2 / "rows_pit.parquet")
	pit = pit[pit.season.isin(SEAS)]
	fld = pd.read_parquet(SCR2 / "rows_fld.parquet")
	fld = fld[fld.season.isin(SEAS)]
	phi = 0.465
	s = 0.45
	off = bat.bat_lw_raa + bat.sched + bat.c_dp_bat + (1 - s) * bat.c_adv_bat + s * bat.c_br_pa + bat.c_br_np + bat.c_br_alone
	ref_off = bat.bat_lw_raa + bat.sched + bat.br_raa
	tb = pd.DataFrame({"season": bat.season, "team": bat.team, "off": off, "ref": ref_off}).groupby(K).sum()
	# defence, Retrosheet rule (per play): pitcher gives phi x his own bip result; fielders get phi x (tz_adj + team slack)
	tres = pit.groupby(K).bipres_lw_raa.sum()
	ttz = fld.groupby(K).tz_adj.sum()
	tbon = fld.groupby(K).bip_on_range.sum()
	kf = pd.MultiIndex.from_arrays([fld.season, fld.team])
	slack = (kf.map(tres - ttz).to_numpy()) * fld.bip_on_range / kf.map(tbon).to_numpy()
	f_rng = phi * (fld.tz_adj + np.nan_to_num(slack))
	p_v2 = pit.lw_def_raa + pit.sched - phi * pit.bipres_lw_raa - 0.5 * pit.c_wp
	f_v2 = f_rng + fld.cat_raa + 0.5 * fld.c_cat_wp
	td = pd.concat([pd.DataFrame({"season": pit.season, "team": pit.team, "d": p_v2}), pd.DataFrame({"season": fld.season, "team": fld.team, "d": f_v2})]).groupby(K).d.sum()
	ref_def = (pit.lw_def_raa + pit.sched).groupby([pit.season, pit.team]).sum() + fld.cat_raa.groupby([fld.season, fld.team]).sum()
	# Statcast rule + framing, 2024-25
	sc = {}
	for yv in (2024, 2025):
		fsc = pd.read_parquet(SCR2 / f"sc_fld_{yv}.parquet")
		psc = pd.read_parquet(SCR2 / f"sc_pit_{yv}.parquet")
		frc = pd.read_parquet(SCR2 / f"fr_cat_{yv}.parquet")
		frp = pd.read_parquet(SCR2 / f"fr_pit_{yv}.parquet")
		sc[yv] = {"fielders incl. pitcher-as-fielder total": round(float(fsc.sc_fld.sum()), 6), "pitchers give-up total": round(float(psc.sc_give.sum()), 6),
			"team max |fielders - give-up| (runs)": float((fsc.groupby("team").sc_fld.sum() - psc.groupby("team").sc_give.sum()).abs().max()),
			"framing team max |cat - pit|": float((frc.groupby("team").fr_cat.sum() - frp.groupby("team").fr_give.sum()).abs().max()),
			"framing total": round(float(frc.fr_cat.sum()), 6),
			"framing rows: catcher rows with no fld row (my join)": int((~frc.set_index(["gid", "team", "player"]).index.isin(fld[fld.pos == 2].set_index(["gid", "team", "player"]).index)).sum()),
			"Statcast fielder rows with no fld/pit row (my join)": None}
		fk = set(zip(fld.gid, fld.team, fld.player, fld.pos))
		pk = set(zip(pit.gid, pit.team, pit.player))
		miss = [(r.pos == 1 and (r.gid, r.team, r.player) not in pk) or (r.pos > 1 and (r.gid, r.team, r.player, r.pos) not in fk) for r in fsc.itertuples()]
		sc[yv]["Statcast fielder rows with no fld/pit row (my join)"] = [int(np.sum(miss)), int(len(fsc)), round(float(fsc.sc_fld[np.array(miss)].sum()), 3), round(float(fsc.sc_fld[np.array(miss)].abs().sum()), 3)]
	out["B conservation (my SPEC implementation, seasons %s)" % SEAS] = {
		"team offence: max |mine - (events + park + schedule + whole leftover)| (runs)": float((tb.off - tb.ref).abs().max()),
		"team defence (per-play rule): max |mine - (events allowed + park + sched + battery)| (runs)": float((td - ref_def.reindex(td.index)).abs().max()),
		"Statcast/framing": sc}
	# compare with war-v2's build (black box) for these seasons, player-stint level, offence and pitching runs
	sys.path.insert(0, str(AG / "war-v2"))
	import v2  # noqa: E402
	R = v2.Rows(seasons=SEAS)
	tab = v2.build(R, {**v2.v2cfg(), "calib": "v1", "rep": "pa"}).set_index(["season", "team", "player"])
	mo = pd.DataFrame({"season": bat.season, "team": bat.team, "player": bat.player, "off": off}).groupby(["season", "team", "player"]).off.sum()
	mp = pd.DataFrame({"season": pit.season, "team": pit.team, "player": pit.player, "p": p_v2}).groupby(["season", "team", "player"]).p.sum()
	mf = pd.DataFrame({"season": fld.season, "team": fld.team, "player": fld.player, "f": f_v2}).groupby(["season", "team", "player"]).f.sum()
	out["B mine vs war-v2 build, player-stint max abs (runs)"] = {"offence": float((mo - tab.off.reindex(mo.index)).abs().max()), "pitching": float((mp - tab.pit.reindex(mp.index)).abs().max()), "fielding": float((mf - tab.fld.reindex(mf.index)).abs().max())}
	# ---- (C) asymmetry: leftover earned by the opponents' runners, never charged to this defence
	allb = pd.read_parquet(SCR2 / "rows_bat.parquet", columns=["season", "gid", "team", "br_raa", "c_br_np", "c_br_pa", "c_adv_bat", "c_dp_bat", "c_br_alone"])
	allb["lo"] = allb.br_raa - allb.c_br_np  # batted-ball leftover only (steals etc. are charged to the battery)
	gt = allb.groupby(["season", "gid", "team"]).lo.sum().reset_index()
	gt["opp"] = gt.groupby("gid").lo.transform("sum") - gt.lo
	ts = gt.groupby(K)[["lo", "opp"]].sum()
	out["C leftover not charged to any defence"] = {"SD per team-season, batted-ball leftover earned (credited to the offence)": round(float(ts.lo.std()), 2),
		"SD per team-season, batted-ball leftover allowed (charged to nobody)": round(float(ts.opp.std()), 2),
		"corr(earned, allowed)": round(float(np.corrcoef(ts.lo, ts.opp)[0, 1]), 3)}
	(HERE / "results" / "conserve_check.json").write_text(json.dumps(out, indent="\t", default=str) + "\n")
	print(json.dumps(out, indent=1, default=str))
	ts.to_parquet(HERE / "scratch" / "leftover_allowed.parquet")


if __name__ == "__main__":
	main()
