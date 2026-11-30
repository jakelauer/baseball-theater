"""WAR v2.1: the known stories, v2 vs v2.1 (war-v2's stories.py, re-pointed at build21).

  * Jake Arrieta 2015 by half (first half = games through 12 July [memory]); credit as it happened.
  * Manny Ramirez and CC Sabathia 2008, per stint (each stint only from that team's games).
  * Pete Crow-Armstrong and Cal Raleigh 2025, Retrosheet rule and Statcast rule + framing.
Our own values only.  Run from the worktree root:
  nice -n 19 python3 -I poc/value-discovery/agents/war-v21/stories21.py   -> results/stories.json
"""
from __future__ import annotations

import json
import pathlib
import sys

import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v21  # noqa: E402
from v21 import v2  # noqa: E402

COLS = ["pa", "outs", "war", "waa", "rep", "o_bat", "o_dp", "o_advb", "o_run", "f_range", "f_cat", "f_mdp", "f_mof", "f_merr", "f_mpot", "pit", "p_own", "p_mfld", "p_mbat", "p_give", "p_wp", "posadj"]


def line(t: pd.DataFrame) -> dict:
	s = t[COLS].sum()
	return {"PA": int(s.pa), "outs pitched": int(s.outs), "WAR": round(float(s.war), 2), "replacement wins": round(float(s.rep), 2),
		"batting runs (events + double plays + his share of advancement)": round(float(s.o_bat + s.o_dp + s.o_advb), 1), "running runs": round(float(s.o_run), 1),
		"fielding runs on balls in play (incl. his own as pitcher)": round(float(s.f_range + s.p_own), 1),
		"mirror runs as a fielder (double plays, arm, errors, pot; incl. as pitcher)": round(float(s.f_mdp + s.f_mof + s.f_merr + s.f_mpot + s.p_mfld), 1),
		"catcher runs (steals, wild pitches, passed balls, framing, battery mirror)": round(float(s.f_cat), 1),
		"pitching runs": round(float(s.pit - s.p_own - s.p_mfld), 1), "of which battery mirror": round(float(s.p_mbat), 1), "of which running game / wild pitches vs prior split": round(float(s.p_wp), 1), "of which given up to fielders": round(float(s.p_give), 1)}


def main() -> None:
	cfgs = {"v2": v21.V2, "v2.1": v21.v21cfg(), "v2 + Statcast rule + framing": {**v21.V2, **v21.SC}, "v2.1 + Statcast rule + framing": v21.v21cfg(**v21.SC)}
	games = pd.read_parquet(v2.SCR / "games.parquet").set_index("gid")
	out = {}
	R = v21.Rows21(seasons=[2015])
	a = {}
	for k in ("v2", "v2.1"):
		t = v21.build21(R, cfgs[k], by=("season", "team", "player", "gid"), parts=True)
		t = t[t.player == "arrij001"].copy()
		t["date"] = t.gid.map(games.date).astype(int)
		f, s = t[t.date <= 20150712], t[t.date > 20150712]
		a[k] = {"first half": {"starts": int((f.outs > 0).sum()), **line(f)}, "second half": {"starts": int((s.outs > 0).sum()), **line(s)}, "season": line(t)}
		for hh in ("first half", "second half"):
			a[k][hh]["WAR per 180 IP"] = round(a[k][hh]["WAR"] / a[k][hh]["outs pitched"] * 540, 2)
	out["Arrieta 2015 (CHN)"] = a
	R = v21.Rows21(seasons=[2008])
	st = {}
	for pid, nm in (("ramim002", "Manny Ramirez 2008"), ("sabac001", "CC Sabathia 2008")):
		st[nm] = {}
		for k in ("v2", "v2.1"):
			t = v21.build21(R, cfgs[k], parts=True)
			t = t[t.player == pid]
			st[nm][k] = {team: line(t[t.team == team]) for team in t.team}
	out["2008 stints"] = st
	R = v21.Rows21(seasons=[2025])
	tabs = {k: v21.build21(R, c, parts=True) for k, c in cfgs.items()}
	out["2025"] = {nm: {k: line(t[t.player == pid]) for k, t in tabs.items()} for pid, nm in (("crowp001", "Pete Crow-Armstrong 2025"), ("ralec001", "Cal Raleigh 2025"))}
	(HERE / "results" / "stories.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
