"""Build per team-game tables for the target study (run from the worktree root).

One row per (game, team): runs for and against, the win, the batting line the team made
and the batting line it allowed (split into starter and bullpen), balls in play, air balls,
park factor and opponent. Also per (season, team, player) playing time, for roster
continuity between seasons.

Reads only $WARDATA (read-only). Writes scratch/team_game.parquet and scratch/pt.parquet.
"""
from __future__ import annotations

import pathlib
import zipfile

import numpy as np
import pandas as pd

WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path(__file__).resolve().parent / "scratch"
OUT.mkdir(exist_ok=True)
YEARS = range(1998, 2026)

COLS = ["season", "gid", "batteam", "pitteam", "batter", "pitcher", "pa", "bip", "bbt", "ev0",
		"single", "double", "triple", "hr", "walk", "hbp", "k", "runs", "outs_pre", "br1_pre", "br2_pre", "br3_pre",
		"gdp", "roe", "wp", "pb", "bk", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "dre", "dwe"]


def games() -> pd.DataFrame:
	"""Regular-season games with scores (same filter as poc/war/assemble.py)."""
	with zipfile.ZipFile(WARDATA / "retrosheet" / "gameinfo.zip") as z:
		g = pd.read_csv(z.open("gameinfo.csv"), usecols=["gid", "visteam", "hometeam", "site", "date", "number", "gametype", "vruns", "hruns", "season"], low_memory=False, encoding="latin-1")
	g = g[(g.gametype == "regular") & (g.season >= 1998) & g.vruns.notna()].copy()
	return g.sort_values(["date", "number", "gid"]).reset_index(drop=True)


def park_factors(g: pd.DataFrame) -> pd.Series:
	"""Copy of poc/war/assemble.py park_factors: 3-year home/road run ratio, regressed 10%."""
	g = g.assign(runs=g.vruns + g.hruns)
	main_site = g.groupby(["season", "hometeam"]).site.agg(lambda s: s.value_counts().index[0])
	home = g.groupby(["season", "hometeam"]).runs.agg(["sum", "size"])
	road = g.groupby(["season", "visteam"]).runs.agg(["sum", "size"])
	out = {}
	for (season, team) in home.index:
		hs = hn = rs = rn = 0.0
		for y in (season - 1, season, season + 1):
			if (y, team) in home.index and main_site.get((y, team)) == main_site[(season, team)]:
				hs += home.loc[(y, team), "sum"]; hn += home.loc[(y, team), "size"]
				rs += road.loc[(y, team), "sum"]; rn += road.loc[(y, team), "size"]
		raw = (hs / hn) / (rs / rn)
		full = raw * 30 / (29 + raw)
		out[(season, team)] = 1 + 0.9 * (full - 1)
	pf = pd.Series(out)
	on_main = g.site.to_numpy() == g.set_index(["season", "hometeam"]).index.map(main_site).to_numpy()
	pfg = pd.Series(pf.reindex(pd.MultiIndex.from_arrays([g.season, g.hometeam])).to_numpy(), index=g.gid)
	return pfg.where(on_main, 1.0).fillna(1.0)


def side_lines(d: pd.DataFrame, by: list[str]) -> pd.DataFrame:
	d = d.assign(
		h=d.single + d.double + d.triple + d.hr,
		tb=d.single + 2 * d.double + 3 * d.triple + 4 * d.hr,
		ab=1 - (d.walk + d.hbp + d.ev0.isin(["SH", "SF", "XI"]).astype(int)).clip(upper=1),
		bip_n=d.bip.astype(int) * (1 - d.hr),  # balls in play excluding the rare inside-the-park HR
		bip_h=(d.single + d.double + d.triple) * d.bip.astype(int),
		air=((d.bbt.isin(["F", "L"]) & (d.bip == 1)) | (d.hr == 1)).astype(int),
		bbt_known=d.bbt.isin(["F", "L", "G", "P"]).astype(int),
		risp=((d.br2_pre.notna() & (d.br2_pre != "")) | (d.br3_pre.notna() & (d.br3_pre != ""))).astype(int),
	)
	d = d[d.pa == 1]
	cols = ["ab", "h", "tb", "single", "double", "triple", "hr", "walk", "hbp", "k", "bip_n", "bip_h", "air", "bbt_known", "pa", "risp"]
	return d.groupby(by)[cols].sum()


def main() -> None:
	g = games()
	pfg = park_factors(g)
	parts, pts = [], []
	for y in YEARS:
		d = pd.read_parquet(WARDATA / "events" / f"{y}.parquet", columns=COLS)
		d = d[d.gid.isin(set(g.gid))]
		# starter = first pitcher of each team in each game (events are in game order)
		first = d.groupby(["gid", "pitteam"]).pitcher.transform("first")
		d["rel"] = (d.pitcher != first).astype(int)
		off = side_lines(d, ["gid", "batteam"])
		off.index.names = ["gid", "team"]
		dfn = side_lines(d, ["gid", "pitteam"]).add_prefix("a_")
		dfn.index.names = ["gid", "team"]
		pen = side_lines(d[d.rel == 1], ["gid", "pitteam"])[["pa", "ab", "h", "tb", "hr", "walk", "hbp", "k"]].add_prefix("p_")
		pen.index.names = ["gid", "team"]
		pen_runs = d[d.rel == 1].groupby(["gid", "pitteam"]).runs.sum().rename("p_runs")
		pen_runs.index.names = ["gid", "team"]
		# events BaseRuns' basic form ignores (baserunning, reached on error, double plays, wild
		# pitches) and the RE24 / WPA sums, over ALL rows (steals and wild pitches are not PAs)
		d = d.assign(sb=d.sb2 + d.sb3 + d.sbh, cs=d.cs2 + d.cs3 + d.csh, wpx=d.wp + d.pb + d.bk)
		ext = ["sb", "cs", "gdp", "roe", "wpx", "dre", "dwe"]
		eo = d.groupby(["gid", "batteam"])[ext].sum()
		eo.index.names = ["gid", "team"]
		ed = d.groupby(["gid", "pitteam"])[ext].sum().add_prefix("a_")
		ed.index.names = ["gid", "team"]
		x = off.join(dfn, how="outer").join(eo, how="left").join(ed, how="left").join(pen, how="left").join(pen_runs, how="left").fillna(0).reset_index()
		x["season"] = y
		parts.append(x)
		pa = d[d.pa == 1]
		pts.append(pd.concat([
			pa.groupby(["season", "batteam", "batter"]).size().rename("n").reset_index().rename(columns={"batteam": "team", "batter": "pid"}),
			pa.groupby(["season", "pitteam", "pitcher"]).size().rename("n").reset_index().rename(columns={"pitteam": "team", "pitcher": "pid"}),
		]))
		print(y, len(x), flush=True)
	tg = pd.concat(parts, ignore_index=True)
	gi = g.set_index("gid")
	home = gi.hometeam.reindex(tg.gid).to_numpy() == tg.team.to_numpy()
	tg["opp"] = np.where(home, gi.visteam.reindex(tg.gid).to_numpy(), gi.hometeam.reindex(tg.gid).to_numpy())
	tg["rs"] = np.where(home, gi.hruns.reindex(tg.gid).to_numpy(), gi.vruns.reindex(tg.gid).to_numpy())
	tg["ra"] = np.where(home, gi.vruns.reindex(tg.gid).to_numpy(), gi.hruns.reindex(tg.gid).to_numpy())
	tg["win"] = (tg.rs > tg.ra).astype(float) + 0.5 * (tg.rs == tg.ra)
	tg["home"] = home.astype(int)
	tg["date"] = gi.date.reindex(tg.gid).to_numpy()
	tg["number"] = gi.number.reindex(tg.gid).to_numpy()
	tg["pf"] = pfg.reindex(tg.gid).to_numpy()
	tg = tg.sort_values(["season", "team", "date", "number", "gid"]).reset_index(drop=True)
	tg["gnum"] = tg.groupby(["season", "team"]).cumcount() + 1
	tg["odd"] = tg.gnum % 2
	tg.to_parquet(OUT / "team_game.parquet", index=False)
	pd.concat(pts, ignore_index=True).groupby(["season", "team", "pid"]).n.sum().reset_index().to_parquet(OUT / "pt.parquet", index=False)
	print(tg.shape, tg.groupby("season").bbt_known.sum().div(tg.groupby("season").pa.sum()).round(3).to_dict())


if __name__ == "__main__":
	main()
