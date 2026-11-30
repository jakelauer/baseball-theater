"""WAR v2.1: who moved from v2 to v2.1, by step and by role (our own values only).

Player-seasons (stints summed, each built only from that team's games). v2 and v2.1 share
runs-to-wins and replacement, so every change is credit: steps 2-5 move runs between teammates,
step 1 moves runs from the batting side of a game to the fielding side (its league sum is 0).
Retrosheet-rule seasons 2015-2025 without 2020; Statcast seasons (2024-25) with the Statcast
rule and framing on both sides. Top and bottom ten of 2025.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/war-v21/moved21.py
Writes results/moved_by_role.csv, results/moved_by_step.csv, results/moved_2025_top_bottom10.csv, results/moved.json.
"""
from __future__ import annotations

import glob
import json
import pathlib
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v21  # noqa: E402
from v21 import v2  # noqa: E402

WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
PK = ["season", "player"]


def names() -> pd.Series:
	with zipfile.ZipFile(WAR / "retrosheet" / "biodata.zip") as z:
		b = pd.read_csv(z.open("biofile0.csv"), usecols=["id", "usename", "lastname"], dtype=str)
	return (b.usename.fillna("") + " " + b.lastname.fillna("")).set_axis(b.id)


def sprint() -> pd.Series:
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
	reg = reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
	parts = []
	for y in range(2016, 2026):
		s = pd.read_csv(WAR / "savant" / f"sprint_{y}.csv", encoding="utf-8-sig")
		parts.append(pd.DataFrame({"season": y, "player": s.player_id.map(reg), "sprint": pd.to_numeric(s.sprint_speed, errors="coerce")}))
	return pd.concat(parts).dropna().drop_duplicates(PK).set_index(PK).sprint


def stats(d: pd.Series) -> dict:
	d = d.dropna()
	return {"n": int(len(d)), "sd": round(float(d.std()), 3), "mean": round(float(d.mean()), 3), "share_over_0.5": round(float((d.abs() > 0.5).mean()), 3), "share_over_1.0": round(float((d.abs() > 1.0).mean()), 3), "max_abs": round(float(d.abs().max()), 2)}


def comps(t: pd.DataFrame) -> pd.DataFrame:
	g = t.groupby(PK)[["war", "raa", "o_bat", "o_dp", "o_advb", "o_run", "f_range", "f_cat", "f_mdp", "f_mof", "f_merr", "f_mpot", "pit", "p_own", "p_mfld", "p_mbat", "p_wp", "fld"]].sum()
	g["batting"] = g.o_bat + g.o_dp + g.o_advb
	g["running"] = g.o_run
	g["fielding"] = g.f_range + g.f_mdp + g.f_mof + g.f_merr + g.f_mpot + g.p_own + g.p_mfld
	g["catcher"] = g.f_cat
	g["pitching"] = g.pit - g.p_own - g.p_mfld
	return g


def main() -> None:
	R = v21.Rows21()
	lad = v21.ladder()
	T = {n: v21.build21(R, c, parts=True) for n, c in lad}
	for n, c in lad:
		T[n + " SC"] = v21.build21(R, {**c, **v21.SC}, parts=True)
	T["v2 SC"] = T[lad[0][0] + " SC"]
	T["v2.1 SC"] = v21.build21(R, v21.v21cfg(**v21.SC), parts=True)
	base = T[lad[0][0]].groupby(PK)[["pa_np", "outs", "sp_outs", "rp_outs", "fld_outs"]].sum()
	raa = pd.DataFrame({n: t.groupby(PK).raa.sum() for n, t in T.items()}).reindex(base.index)
	war = pd.DataFrame({n: t.groupby(PK).war.sum() for n, t in T.items()}).reindex(base.index)
	pos = v2.main_pos(R).reindex(base.index).fillna(0.0)
	sp = sprint().reindex(base.index)
	season = base.index.get_level_values("season")
	hitters = base.pa_np >= 300
	roles = {
		"all with 300+ PA or 50+ IP": hitters | (base.outs >= 150),
		"hitters 300+ PA": hitters,
		"starters 100+ IP": base.sp_outs >= 300,
		"relievers 40+ IP": (base.rp_outs >= 120) & (base.sp_outs < 30),
		"catchers 2000+ outs caught": pos.get(2, 0) >= 2000,
		"shortstops and centre fielders 2500+ outs": (pos.get(6, 0) + pos.get(8, 0)) >= 2500,
		"outfielders 2500+ outs (LF, CF, RF)": (pos.get(7, 0) + pos.get(8, 0) + pos.get(9, 0)) >= 2500,
		"second basemen and shortstops 2500+ outs": (pos.get(4, 0) + pos.get(6, 0)) >= 2500,
		"fast runners 29+ ft/s, 300+ PA": hitters & (sp >= 29.0),
		"slow runners under 26 ft/s, 300+ PA": hitters & (sp < 26.0),
	}
	v2n, v21n = lad[0][0], lad[-1][0]
	rows, srows = [], []
	retro = (season >= 2015) & (season != 2020)
	scs = season.isin([2024, 2025])
	for role, m in roles.items():
		mm = (m & retro).to_numpy()
		rows.append({"seasons": "2015-2025 ex 2020, Retrosheet rule", "role": role, "change": "v2 -> v2.1 (wins)", **stats((war[v21n] - war[v2n])[mm])})
		mm2 = (m & scs).to_numpy()
		rows.append({"seasons": "2024-25, Statcast rule + framing", "role": role, "change": "v2 -> v2.1 (wins)", **stats((war["v2.1 SC"] - war["v2 SC"])[mm2])})
		for (a, _), (b, _) in zip(lad[:-1], lad[1:]):
			srows.append({"seasons": "2015-2025 ex 2020", "role": role, "step": b, "unit": "runs", **stats((raa[b] - raa[a])[mm])})
			srows.append({"seasons": "2024-25, Statcast rule + framing", "role": role, "step": b, "unit": "runs", **stats((raa[b + " SC"] - raa[a + " SC"])[mm2])})
	pd.DataFrame(rows).to_csv(HERE / "results" / "moved_by_role.csv", index=False)
	pd.DataFrame(srows).to_csv(HERE / "results" / "moved_by_step.csv", index=False)
	pd.set_option("display.width", 250)
	print(pd.DataFrame(rows).to_string(index=False))
	st = pd.DataFrame(srows)
	st["step"] = st.step.str[:2]
	for per in st.seasons.unique():
		print(per)
		print(st[st.seasons == per].pivot_table(index="role", columns="step", values="sd").round(2).to_string())
		print(st[st.seasons == per].pivot_table(index="role", columns="step", values="mean").round(2).to_string())
	# 2025 top / bottom ten, Statcast rule + framing on both sides
	nm = names()
	a = comps(T["v2 SC"][T["v2 SC"].season == 2025]).droplevel(0)
	b = comps(T["v2.1 SC"][T["v2.1 SC"].season == 2025]).droplevel(0)
	lb = pd.DataFrame({"name": a.index.map(nm), "war_v2": a.war, "war_v21": b.war, "change": b.war - a.war,
		"d_batting_runs": b.batting - a.batting, "d_running_runs": b.running - a.running, "d_fielding_runs": b.fielding - a.fielding,
		"d_catcher_runs": b.catcher - a.catcher, "d_pitching_runs": b.pitching - a.pitching})
	lb = lb.sort_values("change", ascending=False)
	top = pd.concat([lb.head(10).assign(end="gainers"), lb.tail(10).assign(end="losers")]).round(2)
	top.to_csv(HERE / "results" / "moved_2025_top_bottom10.csv")
	print(top.to_string())
	reg = roles["all with 300+ PA or 50+ IP"]
	js = {"correlation of v2 and v2.1 WAR, 2015-2025 ex 2020, 300+ PA or 50+ IP": round(float(np.corrcoef(war[v2n][reg & retro], war[v21n][reg & retro])[0, 1]), 4),
		"same, 2024-25 with the Statcast rule and framing": round(float(np.corrcoef(war["v2 SC"][reg & scs], war["v2.1 SC"][reg & scs])[0, 1]), 4),
		"league WAR total 2025, v2 SC / v2.1 SC": [round(float(war["v2 SC"][season == 2025].sum()), 2), round(float(war["v2.1 SC"][season == 2025].sum()), 2)],
		"2025 leaders, v2.1 with Statcast rule and framing (our own values)": {nm.get(p, p): round(float(v), 2) for p, v in b.war.sort_values(ascending=False).head(10).items()}}
	(HERE / "results" / "moved.json").write_text(json.dumps(js, indent="\t") + "\n")
	print(js)


if __name__ == "__main__":
	main()
