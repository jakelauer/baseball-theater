"""Validation of the steal models with the train-era (1998-2014) ridge strengths:
tuned odd/even reliability (train and test), year-to-year mover tests (crossed vs
naive), same-pitcher-different-catcher tests, deterrence-vs-success decomposition in
runs, a roster-change (rates carried over) test comparing credit rules, and a 2025
leaderboard. Run from the worktree root after steal.py. Writes out/steal_val.txt.
"""
import os, sys, json
import numpy as np, pandas as pd
from lib import *

OUT = "poc/value-discovery/agents/battery-running/out"
log = open(f"{OUT}/steal_val.txt", "a")
def P(*a):
	print(*a, flush=True); print(*a, file=log); log.flush()

d = pd.read_parquet(f"{SCR}/steal_opps_rv.parquet")
tr = json.load(open(f"{SCR}/steal_tune_train.json"))["train"]
CTX = ["season", "outs_pre", "r3", "inn_b", "sc_b"]
COLS = {"runner": "runner", "pitcher": "pitcher", "catcher": "f2", "batter": "batter", "bteam": "bt_s"}
def F(key):
	return {k: (c, tr[key][k]) for k, c in COLS.items()}
MIN_A = {"runner": 40, "pitcher": 80, "catcher": 300, "batter": 80, "bteam": 400}
MIN_S = {"runner": 8, "pitcher": 10, "catcher": 30, "batter": 10, "bteam": 30}
seasons = sorted(d.season.unique())
att = d[d.att == 1].reset_index(drop=True)
stage = sys.argv[1] if len(sys.argv) > 1 else "all"

if stage in ("all", "rel"):
	for era, ys in [("train", TRAIN), ("test", TEST)]:
		for lab, df, key, mins, y in [("attempt", d, "lam_att", MIN_A, "att"), ("success", att, "lam_sb", MIN_S, "sb"), ("runs", d, "lam_rv", MIN_A, "rv")]:
			sub = df[df.season.isin(ys)].reset_index(drop=True)
			sh, _, _ = split_half(sub, y, None, F(key), CTX, mins)
			P(f"{era} tuned odd/even r, {lab}: " + ", ".join(f"{k} {v[0]:.2f} (n={v[1]})" for k, v in sh.items()))

if stage in ("all", "move"):
	for lab, df, key, y, mn in [("attempt", d, "lam_att", "att", (300, 60)), ("success", att, "lam_sb", "sb", (25, 8)), ("runs", d, "lam_rv", "rv", (300, 60))]:
		fits = season_fits(df, y, None, F(key), CTX, seasons)
		pd.to_pickle(fits, f"{SCR}/steal_fits_{y}.pkl")
		for fac, col, m in [("catcher", "f2", mn[0]), ("pitcher", "pitcher", mn[1])]:
			mt, _ = mover_test(df, None, fits, fac, col, m)
			P(f"year-to-year {lab} {fac} crossed: " + "; ".join(f"{k} r={v[0]:.2f} [{v[1][0]:.2f},{v[1][1]:.2f}] n={v[2]}" for k, v in mt.items()))
			nf = season_fits(df, y, None, {fac: (col, tr[key][fac])}, ["season"], seasons)
			mt, _ = mover_test(df, None, nf, fac, col, m)
			P(f"year-to-year {lab} {fac} naive  : " + "; ".join(f"{k} r={v[0]:.2f} [{v[1][0]:.2f},{v[1][1]:.2f}] n={v[2]}" for k, v in mt.items()))
		for grp, tgt, mc in [("pitcher", "catcher", 15 if y != "sb" else 4), ("catcher", "pitcher", 15 if y != "sb" else 4)]:
			sl = within_test(df, y, None, F(key), CTX, fits, grp=grp, tgt=tgt, min_cell=mc)
			P(f"within {grp}-season, different {tgt}s ({lab}): slope {sl[0]:.2f} [{sl[1][0]:.2f},{sl[1][1]:.2f}] ({sl[2]} {grp}-seasons, {sl[3]} cells)")
