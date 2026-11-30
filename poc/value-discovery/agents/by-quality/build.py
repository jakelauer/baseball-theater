"""by-quality, stage 1: one row per team-season with every system's predicted wins (per stint),
the targets, and the team traits used as axes. Also a per-player-stint table for v2.

Reuses (imported, not copied):
  * war-v2's v2.py (player-game rows, the switchable ladder) for ours v1, v2 and v2 variants;
  * target-principles' ladder.py for the targets N2x, N0, N2 and real wins (team_game table);
  * full-season's scratch/team.parquet for the per-stint sums of published Baseball-Reference
    and second-hand FanGraphs WAR (scratch only; never committed);
  * r2-drift's scratch/team_game.parquet for decided-state ("garbage time") runs, runs off
    position players pitching, and runs on home runs.

Every system's prediction = a replacement team (.2942 x 162) + the WAR earned in that team's
games, per 162 (stint rows; nothing earned elsewhere). Output goes to scratch/ (it holds
per-team sums of published WAR, so it is never committed).

Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/by-quality/build.py
"""
from __future__ import annotations

import io
import pathlib
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "war-v2"))
sys.path.insert(0, str(AG / "target-principles"))
import v2  # noqa: E402
import ladder as tp  # noqa: E402

WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
KEY = ["season", "team"]
SCR = HERE / "scratch"


def main() -> None:
	SCR.mkdir(exist_ok=True)
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), KEY)[["g", "real", "P0", "N0", "N2x", "N2"]].copy()
	del tg
	R = v2.Rows()
	g = T.g
	season = T.index.get_level_values("season")
	c = R.c
	cfgs = {
		"v1": v2.ladder()[0][1],
		"v2": v2.v2cfg(),
		"v2 runs-to-wins as v1 (a1 off)": v2.v2cfg(calib="v1"),
		"v2 replacement per PA (a2 off)": v2.v2cfg(rep="pa"),
		"v2 a1 and a2 off": v2.v2cfg(calib="v1", rep="pa"),
		"v2 double plays as v1 (b0 off)": v2.v2cfg(dpfix=False),
		"v2 no schedule term": v2.v2cfg(sched=False),
	}
	out = T.copy()
	for name, cfg in cfgs.items():
		tab = v2.build(R, cfg)
		out[name] = v2.team_pred(tab, g).reindex(T.index)
		if name == "v2":
			tt = tab.groupby(KEY)[["raa", "rep", "war", "waa", "off", "pit", "fld", "posadj", "pa", "outs", "sp_outs", "rp_outs"]].sum().reindex(T.index)
			out = out.join(tt.add_prefix("v2c_"))
			# per-player-stint table (WAR earned in that team's games only)
			pl = tab[["season", "team", "player", "war", "waa", "rep", "pa", "outs", "sp_outs", "rp_outs", "off", "pit", "fld"]].copy()
			# half-inning-free version (raa / runs per win, no structural term) for the known-cause step
			raa = tt.raa
			out["v2 no half-inning correction"] = 81.0 + (raa / season.map(c.rpw).to_numpy() + tt.rep - v2.REP_PER_TEAM_GAME * g) * 162 / g
		del tab
	# player stint dates: first and last game of each (season, team, player) in any role
	dts = []
	for tb in (R.bat, R.pit, R.fld):
		d = tb[["season", "team", "player", "gid"]].copy()
		d["date"] = d.gid.str[3:11].astype(int)
		dts.append(d.groupby(["season", "team", "player"]).date.agg(["min", "max"]))
	dd = pd.concat(dts).groupby(level=[0, 1, 2]).agg({"min": "min", "max": "max"}).rename(columns={"min": "first", "max": "last"})
	pl = pl.join(dd, on=["season", "team", "player"])
	# team's league (from the batting rows)
	lg = R.bat.groupby(KEY).lg.agg(lambda s: s.mode().iloc[0])
	out["lg"] = lg.reindex(T.index)
	del R
	# competitors, per-stint sums from full-season's loader
	fs = pd.read_parquet(AG / "full-season" / "scratch" / "team.parquet").set_index(KEY).reindex(T.index)
	out["B-R published"] = (0.5 - v2.REP_WINPCT) * 162 + (fs.rb_WAR + fs.rp_WAR) * 162 / fs.g_site
	out["FanGraphs second-hand"] = ((0.5 - v2.REP_WINPCT) * 162 + (fs.f_pos + fs.f_pit) * 162 / fs.g_site).where(season <= 2023)
	out["rs"], out["ra"] = fs.rs, fs.ra
	# game-level extras from r2-drift
	r2 = pd.read_parquet(AG / "r2-drift" / "scratch" / "team_game.parquet")
	agg = r2.groupby(KEY)[["rs", "ra", "rs_dec", "ra_dec", "rs_ppp", "ra_ppp", "rs_hr", "extras"]].sum().add_prefix("g_")
	out = out.join(agg)
	out["c_rpw"] = season.map(c.rpw).to_numpy()
	out["c_struct"] = season.map(c.rpw + c.r_hi * c.b_struct).to_numpy()
	out["pf"] = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet", columns=["season", "team", "pf"]).groupby(KEY).pf.mean().reindex(T.index)
	# deadline standing (31 July), from game results
	r2 = r2[["season", "team", "date", "win"]].copy()
	r2["date"] = r2.date.astype(int)
	md = r2.date % 10000
	pre = r2[md <= 731].groupby(KEY).agg(w31=("win", "sum"), g31=("win", "size"))
	out = out.join(pre)
	# roster age (PA- and outs-weighted) from biodata
	with zipfile.ZipFile(WARDATA / "retrosheet" / "biodata.zip") as z:
		bio = pd.read_csv(io.BytesIO(z.read("biofile0.csv")), usecols=["id", "birthdate"], dtype={"birthdate": "string"})
	bio = bio.dropna()
	bio = bio[bio.birthdate.str.len() == 8]
	bd = pd.to_datetime(bio.birthdate, format="%Y%m%d", errors="coerce")
	bio = pd.Series(bd.to_numpy(), index=bio.id).dropna()
	bio = bio[~bio.index.duplicated()]
	pl["birth"] = pl.player.map(bio)
	pl["age"] = (pd.to_datetime(pl.season.astype(str) + "-07-01") - pl.birth).dt.days / 365.25
	pl.to_parquet(SCR / "players_v2.parquet", index=False)
	out.reset_index().to_parquet(SCR / "teams.parquet", index=False)
	print(out.shape, "team-seasons;", len(pl), "player stints;", "age missing", float(pl.age.isna().mean()))
	print(out[["real", "N2x", "N0", "v1", "v2", "B-R published", "FanGraphs second-hand"]].describe().round(2))


if __name__ == "__main__":
	main()
