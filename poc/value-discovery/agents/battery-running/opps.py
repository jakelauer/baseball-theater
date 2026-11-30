"""Turn the per-row tables into analysis tables (all seasons), written to scratch/:

steal_opps.parquet  one row per PA that starts with a runner on first and second open.
    att  = the runner on first tried to steal second in this PA (SB2 or CS2 while
           second was open); sb = he made it; pk = picked off first (out, no CS).
    thr  = pitcher throws to first during the PA while that runner was on first.
    pout = pitchouts in those rows. Runner, pitcher, catcher (f2), batter, batting
    team, outs, runner on third, inning bucket, score bucket of the first row.
wpb_cells.parquet   (season, date, gid, pitcher, catcher) sums over rows with any
    runner on base: real pitches, WP, PB, blocked ('*') marks.
dp_opps.parquet     ground balls in play (no bunts) with a runner on first, <2 outs.
bat_opps.parquet    completed PAs with runner on first, second open, with the batter's
    event class (prior study's `ev0`) for a context-free outcome value.
"""
import numpy as np, pandas as pd
from lib import SCR, load

WAR = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
YEARS = range(1998, 2026)


def ctx(d):
	d["inn_b"] = np.select([d.inning <= 6, d.inning <= 8], [0, 1], 2).astype(np.int8)
	diff = np.where(d.top_bot == 0, d.score_v - d.score_h, d.score_h - d.score_v)
	d["sc_b"] = np.clip(diff, -4, 4).astype(np.int8)
	d["r3"] = d.br3_pre.notna().astype(np.int8)
	d["bt_s"] = d.batteam + d.season.astype(str)
	d["pt_s"] = d.pitteam + d.season.astype(str)
	return d


steal, wpb, dp, bat = [], [], [], []
for y in YEARS:
	d = load([y])
	ev = pd.read_parquet(f"{WAR}/events/{y}.parquet", columns=["ev0", "s_pre"])
	d["ev0"] = ev.ev0.values
	d = ctx(d)
	# ---- steal opportunities (PA level)
	first = d.groupby("pa_id").head(1)
	o = first[first.br1_pre.notna() & first.br2_pre.isna()][
	    ["pa_id", "season", "date", "gid", "br1_pre", "pitcher", "f2", "batter", "bathand", "pithand", "bt_s", "pt_s",
	     "outs_pre", "r3", "inn_b", "sc_b", "has_pitches"]].rename(columns={"br1_pre": "runner"})
	rows = d[d.pa_id.isin(o.pa_id)]
	live = rows[rows.br2_pre.isna() & rows.br1_pre.notna()]
	live = live.merge(o[["pa_id", "runner"]], on="pa_id")
	live = live[live.br1_pre == live.runner]
	g = live.assign(att=((live.sb2 + live.cs2) > 0).astype(int), sb=live.sb2.astype(int),
	                pk=((live.pko1 > 0) & (live.cs2 == 0)).astype(int)).groupby("pa_id")
	agg = g.agg(att=("att", "max"), sb=("sb", "max"), pk=("pk", "max"), thr=("thr1", "sum"), pout=("pout", "sum"),
	            npit=("npit", "sum"), going=("going", "sum"))
	o = o.merge(agg, on="pa_id", how="left").fillna({"att": 0, "sb": 0, "pk": 0, "thr": 0, "pout": 0, "npit": 0, "going": 0})
	steal.append(o)
	# ---- WP/PB cells
	on = d[(d.br1_pre.notna() | d.br2_pre.notna() | d.br3_pre.notna())]
	c = on.groupby(["season", "date", "gid", "pitcher", "f2", "pt_s"], as_index=False).agg(
	    npit=("npit", "sum"), wp=("wp", "sum"), pb=("pb", "sum"), blk=("blk", "sum"), hp=("has_pitches", "min"))
	wpb.append(c)
	# ---- DP opportunities
	q = d[(d.pa == 1) & (d.bip == 1) & (d.ground == 1) & (d.bunt == 0) & (d.sh == 0) & d.br1_pre.notna() & (d.outs_pre < 2)]
	dp.append(q[["season", "date", "gid", "br1_pre", "batter", "pitcher", "f4", "f6", "outs_pre", "r3", "bathand", "pithand",
	             "gdp", "othdp", "dre", "bt_s", "pt_s"]].assign(r2=q.br2_pre.notna().astype(np.int8)).rename(columns={"br1_pre": "runner"}))
	# ---- batter outcomes with a runner on first, second open
	b = d[(d.pa == 1) & d.br1_pre.notna() & d.br2_pre.isna()]
	bat.append(b[["season", "date", "gid", "br1_pre", "batter", "pitcher", "bathand", "pithand", "outs_pre", "r3", "inn_b",
	              "sc_b", "ev0", "ground", "bip", "single", "loc", "dre", "k", "walk", "bt_s", "pt_s"]].rename(columns={"br1_pre": "runner"}))
	print(y, len(o), len(c), len(q), len(b), flush=True)

for name, L in [("steal_opps", steal), ("wpb_cells", wpb), ("dp_opps", dp), ("bat_opps", bat)]:
	pd.concat(L, ignore_index=True).to_parquet(f"{SCR}/{name}.parquet", index=False)
