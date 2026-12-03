"""Stage 5: the 2026 Cubs (CHN), and every 2026 team on the same measures (our own numbers only).

Is the "great defence, bad pitching" description true in the data, and what does v2.1 do with it?
  credit (v2.1, runs above average; per stint, so only what was earned in that team's games):
    pitchers  pitching credit (events allowed at linear weights, their share of balls in play,
              park + schedule, their battery pieces, framing taken away in the Statcast configuration)
    fielders  range (plays made, or Statcast fielder play) + the defensive mirror on positions 3-9
    catchers  catcher credit (running game, wild pitches and passed balls, framing, their mirror)
  independent measures (not from the v2.1 split):
    OAA       Statcast outs above average, fielding runs prevented, team sum of player rows
              (players listed for two teams in 2026 are left out; share reported)
    conv      outs made minus out chances on tracked balls in play, from the cross-fitted ball model
              (play-validate-bip's stages: exit velocity, launch angle, direction; no fielder
              positions), per defensive team: "outs above expected from the ball alone"
    contact   allowed: mean exit velocity, hard-hit share (95+ mph), Savant expected wOBA on contact
    K, BB     strikeout and walk shares of batters faced (from the feed-built plays)
Ranks are 1 = best for the defence.

Run from the worktree root (after p3_grade.py 2026):
  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/p5_cubs.py
Writes results/teams_2026.csv (our own derived numbers for all 30 teams) and results/cubs_2026.json.
"""
from __future__ import annotations

import gzip
import io
import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
RUN = HERE / "scratch" / "run_2026"
sys.path.insert(0, str(HERE))
from p4_history import oaa_team  # noqa: E402

TEAM = "CHN"


def main() -> None:
	t = pd.read_parquet(RUN / "teams.parquet").set_index("team")
	out = {}
	cols = {}
	for cfg in ("v2.1", "v2.1 Statcast rule + framing"):
		p = cfg + " | "
		c = pd.DataFrame(index=t.index)
		c["pitchers"] = t[p + "pit"]
		c["fielders"] = t[p + "f_range"] + t[p + "f_mirror"]
		c["catchers"] = t[p + "f_cat"]
		c["run prevention"] = c.pitchers + c.fielders + c.catchers
		c["offence"] = t[p + "off"]
		c["position"] = t[p + "posadj"]
		c["fielders: range"] = t[p + "f_range"]
		c["fielders: mirror"] = t[p + "f_mirror"]
		c["pitchers: framing given up"] = t[p + "p_fr"]
		c["wins credited"] = t["pred " + cfg] * t.g / 162
		cols[cfg] = c
	# independent measures
	oaa, share = oaa_team(2026, HERE / "scratch" / "raw" / "boards" / "oaa_2026.csv.gz")
	ind = pd.DataFrame(index=t.index)
	ind["OAA runs"] = oaa.reindex(t.index)
	st = pd.read_parquet(RUN / "v2" / "stages_2026.parquet")
	st = st[st.inpark]
	ind["outs above expected (ball model)"] = (st.made.astype(float) - st.p).groupby(st.pitteam).sum().reindex(t.index)
	b = pd.read_parquet(RUN / "v2" / "bip_2026.parquet", columns=["pitteam", "launch_speed", "estimated_woba_using_speedangle"])
	b = b.dropna(subset=["launch_speed"])
	ind["exit velocity allowed (mph)"] = b.groupby("pitteam").launch_speed.mean().reindex(t.index)
	ind["hard-hit share allowed"] = (b.launch_speed >= 95).groupby(b.pitteam).mean().reindex(t.index)
	ind["xwOBA on contact allowed"] = b.groupby("pitteam").estimated_woba_using_speedangle.mean().reindex(t.index)
	e = pd.read_parquet(RUN / "events" / "2026.parquet", columns=["pitteam", "pa", "k", "walk", "iw", "hbp", "hr"])
	e = e[e.pa == 1]
	ind["K share"] = e.groupby("pitteam").k.mean().reindex(t.index)
	ind["BB share"] = e.groupby("pitteam").walk.mean().reindex(t.index)
	ind["BABIP allowed"] = t.d_babip
	tab = pd.concat([t[["real", "N0", "N2x"]].mul(t.g / 162, axis=0).rename(columns={"real": "actual wins", "N0": "expected wins N0", "N2x": "expected wins N2x"}),
		cols["v2.1"].add_prefix("v2.1 | "), cols["v2.1 Statcast rule + framing"].add_prefix("v2.1 SC | "), ind], axis=1)
	tab["runs allowed"] = t.ra
	tab["runs scored"] = t.rs
	tab.round(3).to_csv(HERE / "results" / "teams_2026.csv")
	# ranks (1 = best for the defence / team)
	hib = [c for c in tab.columns if not any(s in c for s in ("exit velocity", "hard-hit", "xwOBA", "BB share", "BABIP", "runs allowed"))]
	rk = pd.concat([tab[hib].rank(ascending=False), tab[[c for c in tab.columns if c not in hib]].rank(ascending=True)], axis=1)[tab.columns]
	c = tab.loc[TEAM]
	out["OAA: share of |fielding runs prevented| on players listed for two teams (left out)"] = round(share, 3)
	out["Cubs 2026"] = {k: {"value": round(float(v), 3), "rank of 30": int(rk.loc[TEAM, k])} for k, v in c.items()}
	out["Cubs: wins credited minus actual / N0 / N2x"] = {cfg: {"actual": round(float(c[f"{cfg} | wins credited"] - c["actual wins"]), 2), "N0": round(float(c[f"{cfg} | wins credited"] - c["expected wins N0"]), 2),
		"N2x": round(float(c[f"{cfg} | wins credited"] - c["expected wins N2x"]), 2)} for cfg in ("v2.1", "v2.1 SC")}
	# league spread, for scale
	out["league SD of components (runs)"] = {k: round(float(tab[k].std()), 1) for k in tab.columns if k.startswith(("v2.1 |", "v2.1 SC |")) and "wins" not in k}
	# correlations of our fielding credit with the independent measures, 30 teams
	out["2026 team correlations"] = {f"{a} vs {b_}": round(float(np.corrcoef(tab[a], tab[b_])[0, 1]), 3) for a, b_ in (
		("v2.1 | fielders", "OAA runs"), ("v2.1 SC | fielders", "OAA runs"), ("v2.1 | fielders", "outs above expected (ball model)"), ("v2.1 SC | fielders", "outs above expected (ball model)"),
		("OAA runs", "outs above expected (ball model)"), ("v2.1 | pitchers", "xwOBA on contact allowed"), ("v2.1 SC | pitchers", "xwOBA on contact allowed"), ("v2.1 | pitchers", "K share"))}
	# the Cubs' own players: top contributors to each part (our values)
	pl = pd.read_parquet(RUN / "players_v2.1_Statcast_rule_and_framing.parquet")
	pl = pl[pl.team == TEAM]
	pl["fielders"] = pl.f_range + pl.f_mdp + pl.f_mof + pl.f_merr + pl.f_mpot
	out["Cubs players, Statcast configuration (runs; top 6 each)"] = {
		"fielding (range + mirror)": {p: round(float(v), 1) for p, v in pl.set_index("player").fielders.sort_values(ascending=False).head(6).items()},
		"pitching (most negative first)": {p: round(float(v), 1) for p, v in pl[pl.outs > 0].set_index("player").pit.sort_values().head(6).items()},
		"catchers": {p: round(float(v), 1) for p, v in pl[pl.f_cat != 0].set_index("player").f_cat.sort_values(ascending=False).head(4).items()}}
	(HERE / "results" / "cubs_2026.json").write_text(json.dumps(out, indent="\t") + "\n")
	pd.set_option("display.width", 250)
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
