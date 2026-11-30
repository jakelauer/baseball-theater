"""Feasibility check for 'count-battle' credit (idea 4) and a follow-up on team over-spread (idea 12).

Run from the worktree root: python3 poc/value-discovery/agents/brain-machinery/explore2.py
Season 2014 Retrosheet plays only (inside the fitting window). Prints; writes nothing.
Event run values here are rough fixed linear weights [memory], good enough for a base rate.
"""
import zipfile
import zlib
import numpy as np
import pandas as pd

W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
use = ["gid", "batter", "pitcher", "pitches", "pa", "single", "double", "triple", "hr", "walk", "iw", "hbp", "k", "roe", "gametype"]
with zipfile.ZipFile(f"{W}/retrosheet/2014plays.zip") as z:
	with z.open("2014plays.csv") as f:
		head = pd.read_csv(f, nrows=0).columns.tolist()
use = [c for c in use if c in head]
with zipfile.ZipFile(f"{W}/retrosheet/2014plays.zip") as z:
	with z.open("2014plays.csv") as f:
		d = pd.read_csv(f, usecols=use, dtype={"pitches": str}, low_memory=False)
if "gametype" in d:
	d = d[d.gametype.astype(str).str.lower().str.startswith("reg")]
d = d[(d.pa == 1) & d.pitches.notna() & (d.iw != 1)].copy()
d["y"] = -0.27 + 0.58 * (d.walk + d.hbp) + 0.73 * d.single + 1.03 * d.double + 1.31 * d.triple + 1.67 * d.hr + 0.73 * d.roe
BALL, STRIKE, FOUL = set("BIPV"), set("CSMQT"), set("FLOR")


def path(s):
	"""Counts (balls, strikes) the plate appearance passed through, starting 0-0, before each pitch."""
	b = k = 0
	out = [(0, 0)]
	for ch in s:
		if ch in BALL:
			b += 1
		elif ch in STRIKE:
			k += 1
		elif ch in FOUL:
			if k < 2 or ch in "LO":
				k += 1
		else:
			continue
		if b >= 4 or k >= 3:
			break
		out.append((b, k))
	return out


d["path"] = d.pitches.map(path)
d["last"] = d.path.str[-1]
# value of a count = mean final value of every PA that passed through it
ex = d[["path", "y"]].explode("path")
V = ex.groupby("path").y.mean()
print("PAs", len(d), " value of a count (runs):")
print("  " + "  ".join(f"{b}-{k}:{V[(b, k)]:+.3f}" for b in range(4) for k in range(3)))
d["v0"] = V[(0, 0)]
d["vlast"] = d["last"].map(V)
d["battle"] = d.vlast - d.v0  # resolved by reaching the final count
d["finish"] = d.y - d.vlast  # resolved by the last pitch
print("variance of PA value: total=%.4f  count battle=%.4f (%.0f%%)  finishing pitch=%.4f" % (d.y.var(), d.battle.var(), 100 * d.battle.var() / d.y.var(), d.finish.var()))
d["h"] = d.gid.map(lambda g: zlib.crc32(g.encode()) & 1)
for who, minn in (("pitcher", 200), ("batter", 200)):
	g = d.groupby([who, "h"]).agg(battle=("battle", "mean"), finish=("finish", "mean"), y=("y", "mean"), n=("y", "size")).unstack("h").dropna()
	g = g[(g[("n", 0)] >= minn) & (g[("n", 1)] >= minn)]
	r = {c: np.corrcoef(g[(c, 0)], g[(c, 1)])[0, 1] for c in ("battle", "finish", "y")}
	sd = {c: g[(c, 0)].std() for c in ("battle", "finish")}
	print(f"{who}s with >={minn} PA in each half: n={len(g)}  split-half r: battle={r['battle']:.2f} finish={r['finish']:.2f} whole PA={r['y']:.2f}; sd per PA battle={sd['battle']:.4f} finish={sd['finish']:.4f}; r(battle half0, finish half1)={np.corrcoef(g[('battle', 0)], g[('finish', 1)])[0, 1]:.2f}")
