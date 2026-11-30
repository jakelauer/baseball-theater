"""WAR v2: the known-stories check, plus one outside check of the 2025 fielding credit.

  * Jake Arrieta 2015 by half (first half = games through 12 July, the last day before the
    All-Star break [memory]): credit follows what happened in each half; no rate is carried.
  * Manny Ramirez and CC Sabathia 2008, per stint (each stint built only from that team's games).
  * Pete Crow-Armstrong and Cal Raleigh 2025 under v1, v2 (Retrosheet rule), v2 with the
    Statcast ball-in-play rule, and with the framing term.
  * Outside check: 2024-25 fielders' ball-in-play credit under each rule against Statcast outs
    above average (a physical record that knows where fielders started; never a WAR).

Our own values only. Run from the worktree root:
  python3 poc/value-discovery/agents/war-v2/stories.py     -> results/stories.json
"""
from __future__ import annotations

import glob
import json
import pathlib

import numpy as np
import pandas as pd

import v2

HERE = pathlib.Path(__file__).resolve().parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RNG = np.random.default_rng(20261130)
COLS = ["pa", "outs", "off", "fld", "posadj", "pit", "rep", "waa", "war", "o_bat", "o_dp", "o_advb", "o_run", "f_range", "f_cat", "p_give", "p_own", "p_wp", "p_fr"]


def line(t: pd.DataFrame) -> dict:
	s = t[COLS].sum()
	return {"PA": int(s.pa), "outs pitched": int(s.outs), "WAR": round(float(s.war), 2), "wins above average": round(float(s.waa), 2), "replacement wins": round(float(s.rep), 2),
		"batting runs (events + double plays + his share of advancement)": round(float(s.o_bat + s.o_dp + s.o_advb), 1), "running runs": round(float(s.o_run), 1),
		"fielding runs on balls in play": round(float(s.f_range + s.p_own), 1), "catcher runs (steals, passed balls, wild pitches, framing)": round(float(s.f_cat), 1),
		"position runs": round(float(s.posadj), 1), "pitching runs": round(float(s.pit - s.p_own), 1), "of which given up to fielders": round(float(s.p_give), 1)}


def main() -> None:
	out = {}
	cfgs = {"v1": v2.V1, "v2": v2.v2cfg(), "v2 + Statcast rule": v2.v2cfg(bip="statcast"), "v2 + Statcast rule + framing": v2.v2cfg(bip="statcast", framing=True)}
	games = pd.read_parquet(v2.SCR / "games.parquet").set_index("gid")

	# ---- Arrieta 2015
	R = v2.Rows(seasons=[2015])
	a = {}
	for k in ("v1", "v2"):
		t = v2.build(R, cfgs[k], by=("season", "team", "player", "gid"), parts=True)
		t = t[t.player == "arrij001"].copy()
		t["date"] = t.gid.map(games.date).astype(int)
		first = t[t.date <= 20150712]
		second = t[t.date > 20150712]
		a[k] = {"first half": {"starts": int((first.outs > 0).sum()), **line(first)}, "second half": {"starts": int((second.outs > 0).sum()), **line(second)}, "season": line(t)}
		for h in ("first half", "second half"):
			a[k][h]["WAR per 180 IP"] = round(a[k][h]["WAR"] / a[k][h]["outs pitched"] * 540, 2)
		# what a carried first-half rate would have said about the second half (shown only as the thing v2 does NOT do)
		a[k]["first-half rate x second-half innings (a rate carried over, not credit)"] = round(a[k]["first half"]["WAR"] / a[k]["first half"]["outs pitched"] * a[k]["second half"]["outs pitched"], 2)
	out["Arrieta 2015 (CHN)"] = a

	# ---- 2008 stints
	R = v2.Rows(seasons=[2008])
	st = {}
	for pid, nm in (("ramim002", "Manny Ramirez 2008"), ("sabac001", "CC Sabathia 2008")):
		st[nm] = {}
		for k in ("v1", "v2"):
			t = v2.build(R, cfgs[k], parts=True)
			t = t[t.player == pid]
			st[nm][k] = {team: line(t[t.team == team]) for team in t.team}
			for team, d in st[nm][k].items():
				d["WAR per 600 PA" if d["PA"] > 100 else "WAR per 200 IP"] = round(d["WAR"] / d["PA"] * 600, 2) if d["PA"] > 100 else round(d["WAR"] / d["outs pitched"] * 600, 2)
	out["2008 stints"] = st

	# ---- 2025
	R = v2.Rows(seasons=[2025])
	y = {}
	tabs = {k: v2.build(R, c, parts=True) for k, c in cfgs.items()}
	for pid, nm in (("crowp001", "Pete Crow-Armstrong 2025"), ("ralec001", "Cal Raleigh 2025")):
		y[nm] = {k: line(t[t.player == pid]) for k, t in tabs.items()}
	out["2025"] = y

	# ---- outside check: fielders' ball-in-play credit vs Statcast OAA, 2024-25 regulars (2000+ outs at positions 3-9)
	R = v2.Rows(seasons=[2024, 2025])
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
	reg = reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
	o = pd.concat([pd.read_csv(WAR / "savant" / f"oaa_{yy}.csv", encoding="utf-8-sig").assign(season=yy) for yy in (2024, 2025)])
	o["player"] = o.player_id.map(reg)
	oaa = o.groupby(["season", "player"]).fielding_runs_prevented.sum()
	f = R.fld[R.fld.pos >= 3]
	phi = float(R.c.phi.iloc[0])
	g = f.assign(prior=phi * (f.tz_adj + f.slack)).groupby(["season", "player"])[["prior", "sc_fld", "outs"]].sum().join(oaa, how="inner")
	g = g[g.outs >= 2000]
	x = g.fielding_runs_prevented.to_numpy()

	def cs(col: str) -> dict:
		v = g[col].to_numpy()
		bs = [np.corrcoef(v[i], x[i])[0, 1] for i in (RNG.integers(0, len(g), len(g)) for _ in range(1000))]
		return {"correlation": round(float(np.corrcoef(v, x)[0, 1]), 3), "95% interval": [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
			"runs credited per run of OAA (slope)": round(float(np.polyfit(x, v, 1)[0]), 3), "SD of credit (runs)": round(float(v.std()), 2)}

	d = g.sc_fld.to_numpy() - x
	out["2024-25 fielders vs Statcast outs above average (regular fielder-seasons)"] = {"n": int(len(g)), "v1 and v2 Retrosheet rule (location-free rating, 46.5% of team pot)": cs("prior"), "v2 Statcast rule (fielder play in full, park-adjusted)": cs("sc_fld"),
		"SD of (Statcast-rule credit minus OAA runs)": round(float(d.std()), 2), "largest disagreement (runs)": round(float(np.abs(d).max()), 1)}
	(HERE / "results" / "stories.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
