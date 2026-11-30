"""Step 1: turn Retrosheet play-by-play into one row per (play, person on the bases).

Run from the worktree root:  python3 poc/value-discovery/agents/owner-xbases/build.py
Writes scratch/long_<year>.parquet (runner and batter rows) and scratch/plays_<year>.parquet.

For every play we record, for the batter (slot 0) and each runner (slot 1..3):
where he ended up, bases gained, whether he was put out, and which bucket the
bases belong to:
  steal  = his own stolen base / caught stealing / pickoff / indifference
  gift   = wild pitch, passed ball, balk, error on a non-batting play
  adv_pa = advancement on the play that ends the plate appearance (hits, outs, errors)
"""
import sys
import zipfile
import numpy as np
import pandas as pd

WARDATA = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
OUT = "poc/value-discovery/agents/owner-xbases/scratch"

COLS = ["gid", "event", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "bathand", "pithand",
	"pa", "single", "double", "triple", "hr", "hbp", "walk", "iw", "k", "xi", "roe", "bip", "hittype", "wp", "pb", "bk", "oa", "di",
	"sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3", "k_safe",
	"e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9", "outs_pre", "outs_post",
	"br1_pre", "br2_pre", "br3_pre", "br1_post", "br2_post", "br3_post", "run_b", "run1", "run2", "run3", "lob_id1", "lob_id2", "lob_id3",
	"f2", "f3", "f4", "f5", "f6", "firstf", "loc", "date", "gametype", "runs"]


def evclass(d):
	"""Batting-event class that does NOT depend on errors or on how far runners went."""
	ht = d.hittype.fillna("U").astype(str)
	bb = np.where(ht.str.startswith("B"), "B", np.where(ht == "G", "G", np.where(ht == "F", "F", np.where(ht == "L", "L", np.where(ht == "P", "P", "U")))))
	ev = np.where(d.hr == 1, "HR", np.where(d.triple == 1, "3B", np.where(d.double == 1, "2B",
		np.where(d.single == 1, np.char.add("1B", bb), np.where(d.k == 1, "K", np.where(d.iw == 1, "IW", np.where(d.walk == 1, "BB",
		np.where(d.hbp == 1, "HBP", np.where(d.xi == 1, "XI", np.where(d.bip == 1, np.char.add("OUT", bb), "OTH"))))))))))
	ev = np.where(d.pa == 1, ev, "NOPA")
	return ev


def build(year):
	with zipfile.ZipFile(f"{WARDATA}/retrosheet/{year}plays.zip") as z:
		d = pd.read_csv(z.open(f"{year}plays.csv"), usecols=COLS, low_memory=False, encoding="latin-1")
	d = d[d.gametype == "regular"].drop(columns=["gametype"]).reset_index(drop=True)
	e = pd.read_parquet(f"{WARDATA}/events/{year}.parquet", columns=["gid", "batter", "dre", "re_pre"])
	assert len(e) == len(d) and (e.gid.values == d.gid.values).all() and (e.batter.values == d.batter.values).all()
	d["dre"] = e.dre.values
	d["season"] = year
	d["pid_play"] = year * 1_000_000 + np.arange(len(d))
	# odd/even game split: alternate games in date order
	g = d[["gid", "date"]].drop_duplicates("gid").sort_values(["date", "gid"]).reset_index(drop=True)
	g["half"] = (np.arange(len(g)) % 2).astype(np.int8)
	d = d.merge(g[["gid", "half"]], on="gid", how="left")
	d["ev"] = evclass(d)
	d["bases"] = (d.br1_pre.notna() * 1 + d.br2_pre.notna() * 2 + d.br3_pre.notna() * 4).astype(np.int8)
	d["nerr"] = d[[f"e{i}" for i in range(1, 10)]].sum(axis=1)
	d["therr"] = d.event.str.contains(r"E\d/TH", regex=True).fillna(False)
	d["bad"] = ((d.nerr > 0) | (d.wp == 1) | (d.pb == 1) | (d.bk == 1)).astype(np.int8)
	stealrow = (d[["sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3", "oa", "di"]].sum(axis=1) > 0)
	d["stealrow"] = stealrow.astype(np.int8)

	rows = []
	for b in (0, 1, 2, 3):
		if b == 0:
			m = (d.pa == 1) & (d.bases > 0)  # batter rows only kept when someone is on base
			pid = d.batter
			scored = d.run_b.notna()
		else:
			pid = d[f"br{b}_pre"]
			m = pid.notna()
			scored = d[f"run{b}"].notna()
		x = d.loc[m]
		p = pid[m]
		sc = scored[m].values
		# stranded at the third out: Retrosheet clears the post-play bases, so use the left-on-base ids (he stays put)
		lob = (p.values == x.lob_id1.values) | (p.values == x.lob_id2.values) | (p.values == x.lob_id3.values)
		dest = np.where(sc, 4, np.where(p.values == x.br3_post.values, 3, np.where(p.values == x.br2_post.values, 2, np.where(p.values == x.br1_post.values, 1, np.where(lob, max(b, 1), 0)))))
		# guard: a runner cannot go backwards; treat rare coding oddities as staying put
		out = (dest == 0).astype(np.int8) if b > 0 else ((dest == 0)).astype(np.int8)
		gain = np.where(dest == 0, 0, np.maximum(dest - b, 0)).astype(np.int8)
		r = pd.DataFrame({"pid_play": x.pid_play.values, "slot": np.int8(b), "pid": p.values, "dest": dest.astype(np.int8), "gain": gain, "out": out})
		if b > 0:
			sbf = x[["sb2", "sb3", "sbh"][b - 1]].values > 0
			csf = (x[["cs2", "cs3", "csh"][b - 1]].values > 0) | (x[f"pko{b}"].values > 0)
			pa = x.pa.values == 1
			bad = x.bad.values == 1
			srow = x.stealrow.values == 1
			steal_b = np.where(sbf, np.minimum(gain, 1), 0)
			steal_o = np.where(csf & (out == 1), 1, 0)
			rem_b = gain - steal_b
			rem_o = out - steal_o
			# non-batting rows: remaining movement is a gift if a WP/PB/BK/error is on the row, else it rides with the steal bucket
			nopa_gift = (~pa) & (bad | ~srow)
			r["steal_b"] = (steal_b + np.where((~pa) & ~nopa_gift, rem_b, 0)).astype(np.int8)
			r["steal_o"] = (steal_o + np.where((~pa) & ~nopa_gift, rem_o, 0)).astype(np.int8)
			r["gift_b"] = np.where(nopa_gift, rem_b, 0).astype(np.int8)
			r["gift_o"] = np.where(nopa_gift, rem_o, 0).astype(np.int8)
			r["adv_b"] = np.where(pa, rem_b, 0).astype(np.int8)
			r["adv_o"] = np.where(pa, rem_o, 0).astype(np.int8)
		else:
			for c in ("steal_b", "steal_o", "gift_b", "gift_o"):
				r[c] = np.int8(0)
			r["adv_b"] = gain
			r["adv_o"] = out
		rows.append(r)
	long = pd.concat(rows, ignore_index=True)
	keep = ["pid_play", "season", "gid", "date", "half", "inning", "batteam", "pitteam", "batter", "pitcher", "bathand", "pithand", "pa", "ev", "bases", "outs_pre",
		"bad", "nerr", "therr", "wp", "pb", "bk", "roe", "k_safe", "stealrow", "dre", "runs", "f2", "f3", "f4", "f5", "f6", "firstf", "hittype", "loc",
		"br1_pre", "br2_pre", "br3_pre", "e1", "e2", "e3", "e4", "e5", "e6"]
	plays = d[keep].copy()
	for c in ("pa", "wp", "pb", "bk", "roe", "k_safe", "nerr", "outs_pre", "inning", "firstf", "e1", "e2", "e3", "e4", "e5", "e6"):
		plays[c] = plays[c].fillna(0).astype(np.int8)
	plays["therr"] = plays.therr.astype(np.int8)
	plays["dre"] = plays.dre.astype(np.float32)
	long.to_parquet(f"{OUT}/long_{year}.parquet", index=False)
	plays.to_parquet(f"{OUT}/plays_{year}.parquet", index=False)
	print(year, len(d), len(long), flush=True)


if __name__ == "__main__":
	years = [int(a) for a in sys.argv[1:]] or list(range(1998, 2026))
	for y in years:
		build(y)
