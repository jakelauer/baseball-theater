"""Stage 6: validate the feed path against Retrosheet on 2025 (both sources exist).

Design (pre-declared): the "2025h" season is Retrosheet's 2025 with a seeded random sample of games
replaced by their feed-built rows (p0_feed.py hybrid). Both seasons then go through the same code
(p1_pipeline.py), so their run-expectancy tables, weights and league baselines are nearly the same,
and any gap on the sampled games is the conversion's. Compared on those games only:
  inputs  per team-game: plate appearances, outs, runs, each event class, steals, wild pitches,
          errors, double plays, and the sum of RE24 (`dre`)
  credit  v2.1 (Retrosheet-style rules; the 2025 per-play runner rule is switched off on both
          sides, since it needs the Statcast join, which this check does not rebuild) per team-game
          and summed per team over the sampled games, by component, in runs and wins
  players the same, per player (Retrosheet ids on both sides through the Chadwick register)

Run from the worktree root (after p0_feed.py 2025 2025h, p1_pipeline.py 2025h):
  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/p6_validate.py
Writes results/validate_2025.json.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
sys.path.insert(0, str(AG / "war-v21"))
import v21  # noqa: E402
from v21 import v2  # noqa: E402

RUN = HERE / "scratch" / "run_2025h"
EVC = ["pa", "outs", "runs", "single", "double", "triple", "hr", "walk", "iw", "hbp", "k", "roe", "fc", "sh", "sf", "gdp", "sb", "cs", "wp", "pb", "bk", "pko", "err", "bip", "dre"]


def ev_lines(e: pd.DataFrame) -> pd.DataFrame:
	e = e.assign(outs=e.outs_post - e.outs_pre if "outs_post" in e else 0, sb=e.sb2 + e.sb3 + e.sbh, cs=e.cs2 + e.cs3 + e.csh, pko=e.pko1 + e.pko2 + e.pko3,
		err=e[[f"e{i}" for i in range(1, 10)]].sum(axis=1))
	return e.groupby(["gid", "batteam"])[EVC].sum()


def summ(a: pd.Series, b: pd.Series) -> dict:
	a, b = a.align(b, join="outer", fill_value=0.0)
	d = a - b
	return {"n": int(len(d)), "mean diff": round(float(d.mean()), 4), "RMS diff": round(float(np.sqrt((d ** 2).mean())), 4), "largest abs diff": round(float(d.abs().max()), 4),
		"SD of the Retrosheet values": round(float(b.std()), 4), "correlation": round(float(np.corrcoef(a, b)[0, 1]), 5) if len(a) > 2 and b.std() > 0 else None}


def main() -> None:
	sample = set(pd.read_parquet(RUN / "sample_games.parquet").gid)
	out = {"sampled games (feed-built, replacing Retrosheet's)": len(sample), "check": json.loads((RUN / "check_2025.json").read_text())}
	# ---- inputs
	cols = ["gid", "batteam", "pa", "outs_pre", "runs", "single", "double", "triple", "hr", "walk", "iw", "hbp", "k", "roe", "ev0", "gdp", "sb2", "sb3", "sbh", "cs2", "cs3", "csh",
		"wp", "pb", "bk", "pko1", "pko2", "pko3", "bip", "dre", "bathand"] + [f"e{i}" for i in range(1, 10)]
	eh = pd.read_parquet(RUN / "events" / "2025.parquet", columns=cols + ["s_post"])
	er = pd.read_parquet(WAR / "events" / "2025.parquet", columns=cols + ["s_post"])
	for e in (eh, er):
		e["outs_post"] = np.where(e.s_post == 24, 3, e.s_post % 3)
		for c in ("fc", "sh", "sf"):  # the processed plays keep these only in the event class
			e[c] = ((e.pa == 1) & (e.ev0 == c.upper())).astype(int)
	eh, er = eh[eh.gid.isin(sample)], er[er.gid.isin(sample)]
	out["batter hand codes on sampled plate appearances (feed, Retrosheet)"] = {h: [int(((eh.pa == 1) & (eh.bathand == h)).sum()), int(((er.pa == 1) & (er.bathand == h)).sum())] for h in ("L", "R", "B")}
	lh, lr = ev_lines(eh), ev_lines(er)
	out["inputs per team-game (feed minus Retrosheet)"] = {c: summ(lh[c], lr[c]) for c in EVC}
	out["inputs, totals over the sampled games (feed, Retrosheet)"] = {c: [round(float(lh[c].sum()), 2), round(float(lr[c].sum()), 2)] for c in EVC}
	out["share of team-games with every count equal (dre aside)"] = round(float((lh[EVC[:-1]].reindex(lr.index) == lr[EVC[:-1]]).all(axis=1).mean()), 4)
	# ---- credit: Retrosheet run (war-v2.1's own tables) vs hybrid run
	cfg = v21.v21cfg(perplay=False)
	R1 = v21.Rows21(seasons=[2025])
	t1 = v21.build21(R1, cfg, by=("season", "gid", "team", "player"))
	c1 = R1.c.loc[2025]
	del R1
	v2.SCR, v21.SCR = RUN / "v2", RUN / "v21"
	v2.SC_YEARS = v2.FR_YEARS = ()  # the hybrid run has no Statcast tables; the Retrosheet-rule configuration never reads them
	R2 = v21.Rows21()
	for mode in ("none", "season", "pooled"):
		R2.pit["scg_" + mode] = R2.pit["sco_" + mode] = 0.0
		R2.fld["scf_" + mode] = 0.0
	t2 = v21.build21(R2, cfg, by=("season", "gid", "team", "player"))
	c2 = R2.c.loc[2025]
	del R2
	out["season constants (Retrosheet, hybrid)"] = {k: [round(float(c1[k]), 5), round(float(c2[k]), 5)] for k in ("rpw", "r_hi", "b_struct", "lg_rpa")}
	t1, t2 = t1[t1.gid.isin(sample)], t2[t2.gid.isin(sample)]
	comps = ["off", "pit", "fld", "posadj", "raa", "rep", "waa", "war"]
	g1, g2 = t1.groupby(["gid", "team"])[comps].sum(), t2.groupby(["gid", "team"])[comps].sum()
	out["v2.1 per team-game (hybrid minus Retrosheet; runs, rep/waa/war in wins)"] = {c: summ(g2[c], g1[c]) for c in comps}
	s1, s2 = t1.groupby("team")[comps].sum(), t2.groupby("team")[comps].sum()
	out["v2.1 per team over the sampled games (hybrid minus Retrosheet)"] = {c: summ(s2[c], s1[c]) for c in comps}
	gpt = t1.groupby("team").gid.nunique()
	out["sampled games per team (min, median, max)"] = [int(gpt.min()), float(gpt.median()), int(gpt.max())]
	# scaled to a full season: the per-team gap over the sample, per 162 games
	d = (s2.war - s1.war.reindex(s2.index)) * 162 / gpt.reindex(s2.index)
	out["v2.1 WAR gap per team, scaled to 162 games (wins): RMS, largest"] = [round(float(np.sqrt((d ** 2).mean())), 3), round(float(d.abs().max()), 3)]
	p1, p2 = t1.groupby("player")[comps + ["pa", "outs"]].sum(), t2.groupby("player")[comps + ["pa", "outs"]].sum()
	both = p1.index.intersection(p2.index)
	out["players: in Retrosheet only / hybrid only / both"] = [int(len(p1.index.difference(p2.index))), int(len(p2.index.difference(p1.index))), int(len(both))]
	reg = p1.loc[both][(p1.loc[both].pa >= 100) | (p1.loc[both].outs >= 150)].index
	out["players with 100+ PA or 150+ outs in the sampled games"] = int(len(reg))
	out["v2.1 per player over the sampled games (hybrid minus Retrosheet), regulars"] = {c: summ(p2.loc[reg, c], p1.loc[reg, c]) for c in ("off", "pit", "fld", "war")}
	dd = (p2.loc[reg, "war"] - p1.loc[reg, "war"]).abs().sort_values(ascending=False)
	out["largest player WAR gaps (wins), regulars"] = {k: round(float(v), 3) for k, v in dd.head(8).items()}
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "validate_2025.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
