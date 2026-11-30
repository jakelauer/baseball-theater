"""Build compact per-season row tables for the battery / running-game study.

Run from the worktree root:  python3 poc/value-discovery/agents/battery-running/build.py
Reads raw Retrosheet plays (regular season, game order, the same row order as the
prior study's events parquet, so its run-expectancy columns can be attached 1:1).
Per row it derives, from the `pitches` string, the part of the PA's pitch sequence
thrown in that row's starting base-out state:
  npit   real pitches (B C F H I K L M O P Q R S T U V X Y)
  thr1   pitcher pickoff throws to first ('1' not preceded by '+')
  thr2   pitcher throws to second ('2' not preceded by '+')
  blk    pitches the catcher blocked ('*' marker)
  going  pitches with a runner going ('>' marker)
  pout   pitchouts ('P')
Writes scratch/rows_<season>.parquet.
"""
import os, sys, zipfile
import numpy as np, pandas as pd

WAR = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
OUT = "poc/value-discovery/agents/battery-running/scratch"
RAW = ["gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bathand", "pithand",
       "pitches", "pa", "ground", "bip", "single", "double", "triple", "hr", "walk", "k", "hbp", "roe",
       "gdp", "othdp", "wp", "pb", "bk", "sb2", "sb3", "cs2", "cs3", "pko1", "pko2", "outs_pre",
       "br1_pre", "br2_pre", "br3_pre", "f2", "f4", "f6", "loc", "event", "date", "gametype", "sh", "bunt"]
EVC = ["dre", "re_pre", "score_v", "score_h", "half"]
PITCH = set("BCFHIKLMOPQRSTUVXY")


def parse(prev, s):
	"""Return the increment of pitch string s after the prefix prev (same PA)."""
	if prev and s.startswith(prev):
		return s[len(prev):]
	return s


def counts(inc):
	np_ = t1 = t2 = blk = go = po = 0
	pc = ""
	for ch in inc:
		if ch in PITCH:
			np_ += 1
			if ch == "P":
				po += 1
		elif ch == "1" and pc != "+":
			t1 += 1
		elif ch == "2" and pc != "+":
			t2 += 1
		elif ch == "*":
			blk += 1
		elif ch == ">":
			go += 1
		pc = ch
	return np_, t1, t2, blk, go, po


def season(y):
	with zipfile.ZipFile(f"{WAR}/retrosheet/{y}plays.zip") as z:
		with z.open(z.namelist()[0]) as f:
			d = pd.read_csv(f, usecols=RAW, low_memory=False, encoding="latin-1", dtype={"pitches": str, "loc": str})
	d = d[d.gametype == "regular"].drop(columns=["gametype"]).reset_index(drop=True)
	e = pd.read_parquet(f"{WAR}/events/{y}.parquet", columns=["gid", "batter"] + EVC)
	assert len(e) == len(d) and (e.gid.values == d.gid.values).all() and (e.batter.values == d.batter.values).all(), y
	for c in EVC:
		d[c] = e[c].values
	# PA id: a PA ends on a pa==1 row; rows before it in the same half-inning belong to it
	pa = d.pa.fillna(0).astype(int).values
	hi = (d.gid + d.inning.astype(str) + d.top_bot.astype(str)).values
	newhi = np.r_[True, hi[1:] != hi[:-1]]
	prev_end = np.r_[True, pa[:-1] == 1]
	start = newhi | prev_end
	d["pa_id"] = np.cumsum(start)
	ps = d.pitches.fillna("").values
	out = np.zeros((len(d), 6), dtype=np.int16)
	prev = ""
	for i in range(len(d)):
		if start[i]:
			prev = ""
		out[i] = counts(parse(prev, ps[i]))
		prev = ps[i]
	for j, c in enumerate(["npit", "thr1", "thr2", "blk", "going", "pout"]):
		d[c] = out[:, j]
	d["has_pitches"] = (d.pitches.fillna("").str.len() > 0).astype(np.int8)
	d["season"] = y
	d = d.drop(columns=["pitches"])
	for c in ["ground", "bip", "single", "double", "triple", "hr", "walk", "k", "hbp", "roe", "gdp", "othdp", "wp", "pb", "bk",
	          "sb2", "sb3", "cs2", "cs3", "pko1", "pko2", "outs_pre", "pa", "inning", "top_bot", "sh", "bunt"]:
		d[c] = d[c].fillna(0).astype(np.int8)
	d.to_parquet(f"{OUT}/rows_{y}.parquet", index=False)
	return len(d), d.has_pitches.mean()


if __name__ == "__main__":
	ys = [int(a) for a in sys.argv[1:]] or range(1998, 2026)
	for y in ys:
		n, cov = season(y)
		print(y, n, f"pitch-string coverage {cov:.3f}", flush=True)
