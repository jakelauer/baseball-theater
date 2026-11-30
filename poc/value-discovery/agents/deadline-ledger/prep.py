"""Trade-deadline ledger (protocol P3, ideas C10/C11), stage 1: build every table the tests need.

Run from the worktree root:  python3 -I poc/value-discovery/agents/deadline-ledger/prep.py

It reuses the prior study's credit machinery (poc/war/assemble.py `build`, poc/war/adjust.py
schedule terms) read-only, on the read-only $WARDATA tables, and writes only to this
agent's scratch/ folder:

  pg.parquet        player-game playing time (PA, outs, BF) with team and date
  moves.parquet     every mid-season team change (arrival and departure rows)
  events.parquet    the concentrated team-season "deadline events" (pivot date D)
  tg.parquet        team-game components for neutral BaseRuns targets
  pre.parquet       each player's pre-D credit, per (season, cutoff), for three systems
  preteam.parquet   each team's pre-D credit per PT (for the team-smear control)
  full.parquet      full-season player-team-season build (stints, Q1)
  stay.parquet      full-season builds split at each season's median move date (stayers, Q1)
  oddeven.parquet   odd/even-game builds per season (split-half reliability)

Every WAR here is schedule-adjusted and park-adjusted, as the prior study's carried-forward
version is, and the target removes the same park and schedule terms.
"""
from __future__ import annotations

import copy
import os
import pathlib
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = pathlib.Path.cwd()
sys.path.insert(0, str(ROOT / "poc" / "war"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import assemble  # noqa: E402

WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
assemble.DATA = WARDATA
import targets  # noqa: E402

targets.DATA = WARDATA
import adjust  # noqa: E402

OUT = ROOT / "poc" / "value-discovery" / "agents" / "deadline-ledger" / "scratch"
OUT.mkdir(parents=True, exist_ok=True)
SEASONS = [y for y in range(1998, 2026) if y != 2020]
MIN_W = 0.01      # a move counts if the player held >=1% of the team's PA or outs in that stint
WINDOW = 21       # days
CONC = 0.60       # share of PT-weighted moves that must fall in the window
GAP = 3           # days dropped either side of the pivot
MIN_GAMES = 20    # pre and post games each
# system -> (position-player WAR column, pitcher WAR column)
SYSTEMS = {"ours": ("war_pos_seq", "war_pit_seq"), "fgd": ("war_pos_lw", "war_pit_fip"), "brd": ("war_pos_lw", "war_pit_ra")}
KEEP = ["pa", "outs", "bf", "fld_outs", "bat_lw_raa", "br_raa", "fip_def_raa", "runs", "fld_seq", "fld_full", "rep_pos", "rep_pit",
	"war_pos_seq", "war_pit_seq", "war_pos_lw", "war_pit_fip", "war_pit_ra"]


def season_slice(b: assemble.Baselines, s: int) -> assemble.Baselines:
	"""A shallow copy of the baselines restricted to one season (build() is then fast and its
	replacement-level scaling, which uses len(b.g), is relative to that season)."""
	x = copy.copy(b)
	x.g = b.g[b.g.season == s]
	x.bat, x.pit, x.fld = b.bat[b.bat.season == s], b.pit[b.pit.season == s], b.fld[b.fld.season == s]
	return x


def run_build(bs: assemble.Baselines, gids: set[str] | None) -> pd.DataFrame:
	ps = assemble.build(bs, gids)
	return ps[["season", "team", "player"] + KEEP]


def player_games(b: assemble.Baselines) -> pd.DataFrame:
	bat = b.bat.groupby(["season", "gid", "team", "player"])[["pa"]].sum()
	pit = b.pit.groupby(["season", "gid", "team", "player"])[["outs", "bf"]].sum()
	pg = bat.join(pit, how="outer").fillna(0.0).reset_index()
	pg["date"] = pd.to_datetime(pg.gid.map(b.g.set_index("gid").date).astype(str), format="%Y%m%d")
	return pg


def find_moves_fast(pg: pd.DataFrame) -> pd.DataFrame:
	"""Contiguous team stints per player-season; each boundary gives an arrival at the new team
	and a departure from the old one, both dated by the first game with the new team. Weight =
	his share of that team's PA plus his share of its outs, before the move (departure) or
	after it (arrival)."""
	d = pg.groupby(["season", "player", "team"]).date.agg(["min", "max"]).reset_index().sort_values(["season", "player", "min"])
	nxt = d.groupby(["season", "player"])[["team", "min"]].shift(-1)
	ok = nxt.team.notna()
	bnd = d[ok].assign(to_team=nxt.team[ok], move_date=nxt["min"][ok])
	bnd = bnd[bnd["max"] < bnd.move_date]
	dep = bnd[["season", "player", "team", "move_date", "to_team"]].rename(columns={"move_date": "date", "to_team": "other"}).assign(kind="dep")
	arr = bnd[["season", "player", "to_team", "move_date", "team"]].rename(columns={"to_team": "team", "move_date": "date", "team": "other"}).assign(kind="arr")
	mv = pd.concat([dep, arr], ignore_index=True)
	# share weights: departure = his share of the team's PA/outs before the move; arrival = after
	x = pg.merge(mv[["season", "team", "player", "kind", "date"]].rename(columns={"date": "mdate"}), on=["season", "team", "player"])
	x = x[((x.kind == "dep") & (x.date < x.mdate)) | ((x.kind == "arr") & (x.date >= x.mdate))]
	me = x.groupby(["season", "team", "player", "kind", "mdate"])[["pa", "outs"]].sum().reset_index()
	tday = pg.groupby(["season", "team", "date"])[["pa", "outs"]].sum().reset_index().sort_values("date")
	tday[["cpa", "couts"]] = tday.groupby(["season", "team"])[["pa", "outs"]].cumsum()
	tot = tday.groupby(["season", "team"])[["cpa", "couts"]].max().rename(columns={"cpa": "tpa", "couts": "touts"})
	me = me.join(tot, on=["season", "team"])
	# cumulative team PT strictly before the move date
	me = me.sort_values("mdate")
	me = pd.merge_asof(me, tday[["season", "team", "date", "cpa", "couts"]].rename(columns={"date": "mdate"}).assign(mdate=lambda z: z.mdate + pd.Timedelta(days=1)),
		on="mdate", by=["season", "team"], direction="backward")
	me[["cpa", "couts"]] = me[["cpa", "couts"]].fillna(0.0)
	dep_den_pa, dep_den_o = me.cpa, me.couts
	arr_den_pa, arr_den_o = me.tpa - me.cpa, me.touts - me.couts
	isdep = me.kind == "dep"
	me["w"] = me.pa / np.where(isdep, dep_den_pa, arr_den_pa).clip(1) + me.outs / np.where(isdep, dep_den_o, arr_den_o).clip(1)
	mv = mv.merge(me[["season", "team", "player", "kind", "mdate", "w"]].rename(columns={"mdate": "date"}), on=["season", "team", "player", "kind", "date"], how="left")
	mv["w"] = mv.w.fillna(0.0)
	return mv


def deadline_events(mv: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
	"""One row per kept team-season: pivot date D and the window. Moves that count are those
	with weight >= MIN_W; the best 21-day window must hold >= 60% of their weight."""
	gd = pd.concat([g[["season", "hometeam", "date"]].rename(columns={"hometeam": "team"}), g[["season", "visteam", "date"]].rename(columns={"visteam": "team"})])
	gd["date"] = pd.to_datetime(gd.date.astype(str), format="%Y%m%d")
	out = []
	big = mv[mv.w >= MIN_W]
	for (s, t), m in big.groupby(["season", "team"]):
		if s not in SEASONS:
			continue
		m = m.sort_values("date")
		W = m.w.sum()
		best, bstart = -1.0, None
		for d0 in m.date.unique():
			inw = m[(m.date >= d0) & (m.date < d0 + pd.Timedelta(days=WINDOW))].w.sum()
			if inw > best + 1e-12:
				best, bstart = inw, d0
		if best < CONC * W:
			continue
		inw = m[(m.date >= bstart) & (m.date < bstart + pd.Timedelta(days=WINDOW))]
		c = inw.w.cumsum() / inw.w.sum()
		D = inw.date[c >= 0.5].iloc[0]
		dates = gd[(gd.season == s) & (gd.team == t)].date
		npre, npost = int((dates < D - pd.Timedelta(days=GAP)).sum()), int((dates > D + pd.Timedelta(days=GAP)).sum())
		if npre < MIN_GAMES or npost < MIN_GAMES:
			continue
		out.append({"season": s, "team": t, "D": D, "wstart": bstart, "wend": bstart + pd.Timedelta(days=WINDOW - 1), "w_total": W, "w_window": best, "n_moves_window": len(inw), "npre": npre, "npost": npost})
	return pd.DataFrame(out)


def team_game_components(b: assemble.Baselines) -> pd.DataFrame:
	c = targets.components(range(1998, 2026))
	cols = ["ab", "h", "tb", "hr", "walk", "hbp"]
	off = c.rename(columns={"batteam": "team"}).drop(columns="pitteam").set_index(["season", "gid", "team"])[cols].add_prefix("o_")
	dfn = c.rename(columns={"pitteam": "team"}).drop(columns="batteam").set_index(["season", "gid", "team"])[cols].add_prefix("d_")
	tg = off.join(dfn, how="outer").fillna(0.0)
	bb, pp = b.bat, b.pit
	park_b = (bb.pa * bb.season.map(b.lg_rpa) * (bb.pf - 1)).groupby([bb.season, bb.gid, bb.team]).sum().rename("park_b")
	park_p = (pp.bf * pp.season.map(b.lg_rpa) * (pp.pf - 1)).groupby([pp.season, pp.gid, pp.team]).sum().rename("park_p")
	sb = bb.groupby(["season", "gid", "team"]).sched.sum().rename("sb")
	sp = pp.groupby(["season", "gid", "team"]).sched.sum().rename("sp")
	tg = tg.join(park_b).join(park_p).join(sb).join(sp).fillna(0.0).reset_index()
	g = b.g.set_index("gid")
	home = tg.gid.map(g.hometeam)
	tg["rs"] = np.where(tg.team == home, tg.gid.map(g.hruns), tg.gid.map(g.vruns))
	tg["ra"] = np.where(tg.team == home, tg.gid.map(g.vruns), tg.gid.map(g.hruns))
	tg["win"] = (tg.rs > tg.ra).astype(int)
	tg["date"] = pd.to_datetime(tg.gid.map(g.date).astype(str), format="%Y%m%d")
	# season BaseRuns multiplier so league BaseRuns = league runs (as poc/war/targets.py)
	mult = {}
	for y, d in tg.groupby("season"):
		o = d[[f"o_{k}" for k in cols]].sum().set_axis(cols)
		lo, hi = 0.5, 2.0
		for _ in range(60):
			mid = (lo + hi) / 2
			if targets.baseruns(pd.DataFrame([o]), mid).iloc[0] * 1.0 < d.rs.sum():
				lo = mid
			else:
				hi = mid
		mult[y] = (lo + hi) / 2
	tg["m"] = tg.season.map(mult)
	return tg


def main() -> None:
	b = assemble.Baselines()
	print("schedule", adjust.schedule_terms(b)["coefficients used"], flush=True)
	adjust.toggle(b, +1)  # schedule-adjusted WAR from here on (the carried-forward version)
	pg = player_games(b)
	pg.to_parquet(OUT / "pg.parquet", index=False)
	mv = find_moves_fast(pg)
	mv.to_parquet(OUT / "moves.parquet", index=False)
	ev = deadline_events(mv, b.g)
	ev.to_parquet(OUT / "events.parquet", index=False)
	print("moves", len(mv), "events", len(ev), flush=True)
	tg = team_game_components(b)
	tg.to_parquet(OUT / "tg.parquet", index=False)
	print("tg", len(tg), flush=True)

	gdate = pd.to_datetime(b.g.date.astype(str), format="%Y%m%d")
	pre, preteam, full, stay, oe = [], [], [], [], []
	for s in SEASONS:
		bs = season_slice(b, s)
		sd = gdate[b.g.season == s]
		gid_s = b.g.gid[b.g.season == s]
		f = run_build(bs, None)
		full.append(f)
		# pre-D builds, one per distinct cutoff in this season
		cuts = sorted(set(ev.D[ev.season == s]))
		for D in cuts:
			gids = set(gid_s[sd < D - pd.Timedelta(days=GAP)])
			ps = run_build(bs, gids)
			ps["D"] = D
			preteam.append(ps.groupby(["season", "team", "D"])[["pa", "outs"] + [c for c in KEEP if c.startswith("war_")]].sum().reset_index())
			pre.append(ps)
		# stayers' split at the season's median move date (C10 mover-vs-stayer comparison)
		mvs = mv[(mv.season == s) & (mv.w >= MIN_W)]
		Dm = mvs.date.median() if len(mvs) else pd.Timestamp(f"{s}-07-15")
		for side, gids in (("pre", set(gid_s[sd < Dm])), ("post", set(gid_s[sd >= Dm]))):
			ps = run_build(bs, gids)
			ps["side"], ps["Dm"] = side, Dm
			stay.append(ps)
		# odd/even games for split-half reliability (games ordered by date, then number, then gid)
		order = np.arange(len(gid_s))
		for par in (0, 1):
			ps = run_build(bs, set(gid_s[order % 2 == par]))
			ps["par"] = par
			oe.append(ps)
		print(s, "cuts", len(cuts), flush=True)
	pd.concat(pre, ignore_index=True).to_parquet(OUT / "pre.parquet", index=False)
	pd.concat(preteam, ignore_index=True).to_parquet(OUT / "preteam.parquet", index=False)
	pd.concat(full, ignore_index=True).to_parquet(OUT / "full.parquet", index=False)
	pd.concat(stay, ignore_index=True).to_parquet(OUT / "stay.parquet", index=False)
	pd.concat(oe, ignore_index=True).to_parquet(OUT / "oddeven.parquet", index=False)
	print("done", flush=True)


if __name__ == "__main__":
	main()
