"""Idea 1, team level: the shape of the TEAM's game credit, and one conserving way to split it.

The team's v2 credit in a game, C (every player's runs above average in that game, sequencing-neutral inside
the game), is priced with the rest-of-game curve fitted on 1998-2014 only (shape.curves): game wins V(C).
f(C) = V(C) - v2's flat wins per run x C is the part v2 does not pay. It is a team quantity. To show what a
player version would look like, f is split by Aumann-Shapley (for a function of a sum this is proportional:
player i gets c_i x f(C) / C, so the split adds up exactly), and each season's league mean of f is taken out
by playing time in the game (PA + outs). This split depends on the player's teammates in that game, so it is
NOT context-neutral: it is shown to size the question for the owner, not proposed for WAR.
Tests: team year-to-year r; player-season size, odd/even and year-to-year r; movers against stayers
(stability assumption: a mover's own shape trait, if any, carries over; teammates change).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-shape/shape_team.py
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import shape as sh  # noqa: E402  (curves, GRID; argv-free when imported)

SCR, RES, WAR = sh.SCR, sh.RES, sh.WAR


def r_corr(a, b) -> float:
	return round(float(np.corrcoef(a, b)[0, 1]), 3)


def main() -> None:
	pg = pd.read_parquet(SCR / "pg.parquet", columns=["season", "gid", "team", "player", "off", "fld", "pit", "pa", "outs"])
	gm = pd.read_parquet(SCR / "games.parquet")
	T = pd.read_parquet(SCR / "team.parquet").set_index(["season", "team"])
	wpr = T.groupby(level="season").wpr.first()
	consts = pd.read_parquet(sh.V2SCR / "season_consts.parquet").set_index("season")
	f = np.sqrt(consts.rpg / float(consts.rpg.loc[1998:2014].mean()))
	pg["c"] = pg.off + pg.fld + pg.pit
	pg["u"] = pg.pa + pg.outs
	tg = pg.groupby(["season", "gid", "team"]).agg(C=("c", "sum"), U=("u", "sum")).reset_index().merge(gm.assign(margin=(gm.rs - gm.ra).astype(float))[["gid", "team", "margin"]], on=["gid", "team"])
	Vs, sl = sh.curves(tg.C.to_numpy(), tg.margin.to_numpy(), tg.season.to_numpy(), f)
	V = np.empty(len(tg))
	for s, idx in tg.groupby("season").indices.items():
		V[idx] = np.interp(tg.C.to_numpy()[idx], sh.GRID, Vs[s])
	tg["fC"] = V - tg.season.map(wpr).to_numpy() * tg.C
	tg["m"] = tg.groupby("season").fC.transform("mean")
	tg["ratio"] = np.where(tg.C.abs() > 0.05, tg.fC / tg.C.where(tg.C.abs() > 0.05, 1.0), 0.0)
	# for |C| <= 0.05 use the slope of f at 0 (the limit of f(C)/C)
	small = tg.C.abs() <= 0.05
	tg.loc[small, "ratio"] = tg.loc[small, "season"].map(pd.Series(sl) - wpr).to_numpy()
	pg = pg.merge(tg[["gid", "team", "ratio", "m", "U", "fC", "C"]], on=["gid", "team"])
	pg["as"] = pg.c * pg.ratio - pg.m * pg.u / pg.U.replace(0, np.nan)
	pg["as"] = pg["as"].fillna(0.0)
	# conservation check: player pieces add up to each team-game's centred f
	chk = pg.groupby(["gid", "team"])["as"].sum() - tg.set_index(["gid", "team"]).eval("fC - m").reindex(pg.groupby(["gid", "team"])["as"].sum().index)
	out = {"largest team-game conservation error (wins)": float(chk.abs().max())}
	ts = tg.assign(ts=tg.fC - tg.m).groupby(["season", "team"]).ts.sum()
	ty = ts.reset_index()
	ty = ty.merge(ty.assign(season=ty.season + 1), on=["season", "team"], suffixes=("", "_prev"))
	out["team shape: SD wins per team-season, year-to-year r (same franchise)"] = [round(float(ts.std()), 3), r_corr(ty.ts, ty.ts_prev)]
	pg["k"] = pg.groupby(["season", "team", "player"]).cumcount() % 2
	ps = pg.groupby(["season", "team", "player"]).agg(u=("u", "sum"), c=("c", "sum"), sh_=("as", "sum")).reset_index()
	oe = pg.groupby(["season", "team", "player", "k"])["as"].sum().unstack().rename(columns={0: "h0", 1: "h1"}).reset_index()
	ps = ps.merge(oe, on=["season", "team", "player"])
	big = ps[ps.u >= 400]
	pss = big.groupby(["season", "player"]).agg(sh_=("sh_", "sum"), team=("team", "first"), nteam=("team", "size")).reset_index()
	yy = pss.merge(pss.assign(season=pss.season - 1), on=["season", "player"], suffixes=("", "_n"))
	yy = yy[(yy.nteam == 1) & (yy.nteam_n == 1)]
	mov = yy.team != yy.team_n
	out["player-season split (Aumann-Shapley, teammate-dependent), stints with 400+ PA+outs"] = {
		"n": int(len(big)), "SD wins": round(float(big.sh_.std()), 3), "corr with his own v2 credit": r_corr(big.sh_, big.c),
		"odd/even r (raw)": r_corr(big.h0, big.h1), "year-to-year r, stayers / movers": [r_corr(yy.sh_[~mov], yy.sh__n[~mov]), r_corr(yy.sh_[mov], yy.sh__n[mov])], "pairs stayers / movers": [int((~mov).sum()), int(mov.sum())]}
	ppl = pd.read_csv(WAR / "retrosheet" / "allplayers.zip", usecols=["id", "last", "first"], dtype=str).drop_duplicates("id").set_index("id")
	nm = lambda i: f"{ppl.loc[i, 'first']} {ppl.loc[i, 'last']}" if i in ppl.index else i
	b25 = big[big.season == 2025].sort_values("sh_")
	out["2025, split team shape (wins): top 5 / bottom 5"] = [[nm(r.player), r.team, round(r.sh_, 2)] for r in pd.concat([b25.tail(5)[::-1], b25.head(5)]).itertuples()]
	t25 = ts.loc[2025].sort_values()
	out["2025 teams, team shape (wins): top 3 / bottom 3"] = [[k, round(float(v), 2)] for k, v in pd.concat([t25.tail(3)[::-1], t25.head(3)]).items()]
	(RES / "shape_team.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
