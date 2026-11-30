"""Build a slim per-season play table from raw Retrosheet (read-only) for the four 'choices' tests.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-choices/build.py
Writes scratch/plays_<year>.parquet (git-ignored). Regular season only.
Adds: rte (runs from this event to the end of the half inning, inclusive), s_pre/s_post (0..23 base-out state, 24 = inning over),
od_id / od_pit (the nominal on-deck hitter from the lineup card at the time of the play, and whether he is the pitcher)."""
import zipfile, sys
import numpy as np, pandas as pd

W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
OUT = "poc/value-discovery/agents/r3-test-choices/scratch"
COLS = ["gid", "event", "inning", "top_bot", "site", "batteam", "pitteam", "score_v", "score_h", "batter", "pitcher", "lp", "bat_f", "bathand", "pithand",
	"pitches", "pa", "single", "double", "triple", "hr", "sh", "sf", "hbp", "walk", "k", "roe", "fc", "bip", "bunt", "ground", "fly", "line", "iw", "gdp", "othdp",
	"wp", "pb", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3", "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post",
	"run_b", "run1", "run2", "run3", "runs", "brout_b", "brout1", "brout2", "brout3", "firstf", "loc", "hittype", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "date", "gametype"] \
	+ [f"l{i}" for i in range(1, 10)] + [f"lf{i}" for i in range(1, 10)]

def one(year):
	z = zipfile.ZipFile(f"{W}/retrosheet/{year}plays.zip")
	d = pd.read_csv(z.open(z.namelist()[0]), usecols=COLS, low_memory=False)
	d = d[d.gametype == "regular"].reset_index(drop=True)
	d["season"] = year
	d["seq"] = np.arange(len(d))
	hk = d.gid + "_" + d.inning.astype(str) + "_" + d.top_bot.astype(str)
	d["hkey"] = pd.factorize(hk)[0]
	# runs from this event to the end of the half inning
	tot = d.groupby("hkey").runs.transform("sum")
	before = d.groupby("hkey").runs.cumsum() - d.runs
	d["rte"] = (tot - before).astype(float)
	b = d.br1_pre.notna().astype(int) + 2 * d.br2_pre.notna().astype(int) + 4 * d.br3_pre.notna().astype(int)
	d["s_pre"] = (d.outs_pre * 8 + b).astype(int)
	bp = d.br1_post.notna().astype(int) + 2 * d.br2_post.notna().astype(int) + 4 * d.br3_post.notna().astype(int)
	d["s_post"] = np.where(d.outs_post >= 3, 24, d.outs_post * 8 + bp).astype(int)
	# nominal on-deck hitter from the lineup card at the time of this play
	L = d[[f"l{i}" for i in range(1, 10)]].to_numpy(object)
	LF = d[[f"lf{i}" for i in range(1, 10)]].to_numpy(float)
	nxt = (d.lp.to_numpy().astype(int) % 9)  # zero-based index of next slot
	ok = (d.lp.to_numpy() >= 1) & (d.lp.to_numpy() <= 9)
	r = np.arange(len(d))
	d["od_id"] = np.where(ok, L[r, nxt], None)
	d["od_pit"] = np.where(ok, LF[r, nxt] == 1, False)
	nx2 = (nxt + 1) % 9
	d["od2_id"] = np.where(ok, L[r, nx2], None)
	d["od2_pit"] = np.where(ok, LF[r, nx2] == 1, False)
	d = d.drop(columns=[f"l{i}" for i in range(1, 10)] + [f"lf{i}" for i in range(1, 10)] + ["gametype"])
	for c in ["event", "pitches", "loc", "hittype", "site", "batteam", "pitteam", "bathand", "pithand"]:
		d[c] = d[c].astype("string")
	d.to_parquet(f"{OUT}/plays_{year}.parquet", index=False)
	print(year, len(d), flush=True)

if __name__ == "__main__":
	ys = [int(a) for a in sys.argv[1:]] or range(1998, 2026)
	for y in ys:
		one(y)
