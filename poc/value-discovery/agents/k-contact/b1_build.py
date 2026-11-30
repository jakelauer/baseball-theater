"""Stage 1: one row per plate appearance, 1998-2025, with the strikeout-versus-contact ledger pieces.

Joins the prior study's processed plays ($WARDATA/events, run expectancy per play) to the raw
Retrosheet rows (pitch counts, hit type, who was out) by row position (checked on gid + batter).

Per plate appearance:
  fam    K  strikeout
         G / F / P / L  a ball in play that was NOT a hit: grounder, outfield fly, infield fly
                        (a fly or pop first handled by an infielder: Retrosheet's "P" label is not
                        used consistently over the years), liner. Outs, sacrifice flies, reaching on
                        an error and fielder's choices are all inside the family.
         B  bunt (sacrifice or not), kept apart: a different, chosen act
         H / W / O  hit, walk or hit batter, other (interference ...)
  plain  the run-expectancy change of a "plain out": same runners, one more out
  extra  dre - plain, the part of the play that is NOT just an out
  piece  the single ledger piece the whole `extra` of the play is booked to (exclusive):
         contact: dp (two or more outs), roe (nobody out, error), fc0 (nobody out, no error),
                  fcout (one out, batter safe: a runner was retired instead), adv_score (one out,
                  batter out, a run scored), adv_move (one out, batter out, runners moved or were
                  doubled off without... no run), none (extra == 0)
         strikeout: k_dp (strike him out, throw him out), k_safe (batter reached on the dropped
                  third strike), k_sb (a steal on the pitch), k_wp (wild pitch / passed ball moved
                  runners), k_oth (anything else), none

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/k-contact/b1_build.py
Writes scratch/pa_<year>.parquet (about 4 minutes).
"""
from __future__ import annotations

import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lib import SCR, WAR, YEARS  # noqa: E402

RAW = ["gid", "batter", "gametype", "nump", "hittype", "k_safe", "sf", "sh", "bunt", "fc", "othout", "br1_post", "br2_post", "br3_post",
	"run_b", "tp", "othdp", "count", "loc", "vis_home"]
EVC = ["season", "gid", "date", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bat_f", "bathand", "pithand", "pa", "bip",
	"gdp", "wp", "pb", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3", "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre",
	"runs", "firstf", "bbt", "ev0", "ev", "s_pre", "s_post", "re_pre", "dre", "dwe", "li", "extra", "single", "double", "triple", "hr", "roe", "k",
	"walk", "iw", "hbp", "f2"] + [f"e{i}" for i in range(1, 10)]


def season(y: int) -> pd.DataFrame:
	with zipfile.ZipFile(WAR / "retrosheet" / f"{y}plays.zip") as z:
		with z.open(z.namelist()[0]) as f:
			r = pd.read_csv(f, usecols=RAW, low_memory=False, encoding="latin-1")
	r = r[r.gametype == "regular"].reset_index(drop=True)
	e = pd.read_parquet(WAR / "events" / f"{y}.parquet", columns=EVC)
	assert len(r) == len(e) and (r.gid.to_numpy() == e.gid.to_numpy()).all() and (r.batter.to_numpy() == e.batter.to_numpy()).all(), y
	re = np.zeros(25)
	re[:24] = e.groupby("s_pre").re_pre.first().reindex(range(24)).to_numpy()
	d = e.copy()
	for c in ("nump", "hittype", "k_safe", "sf", "sh", "bunt", "fc", "br1_post", "br2_post", "br3_post", "run_b", "count"):
		d[c] = r[c].to_numpy()
	d = d[d.pa == 1].reset_index(drop=True)
	bases = (d.s_pre // 3).to_numpy()
	outs = d.outs_pre.to_numpy()
	s_plain = np.where(outs + 1 >= 3, 24, bases * 3 + outs + 1)
	d["plain"] = re[s_plain] - d.re_pre.to_numpy()
	d["extra"] = d.dre - d.plain
	dout = (d.outs_post - d.outs_pre).to_numpy()
	err = d[[f"e{i}" for i in range(1, 10)]].sum(axis=1).to_numpy() > 0
	ht = d.hittype.fillna("U").astype(str)
	isk = (d.ev0 == "K").to_numpy()
	hit = d.ev0.isin(["1B", "2B", "3B", "HR"]).to_numpy()
	walk = d.ev0.isin(["BB", "IBB", "HBP"]).to_numpy()
	nonhit_bip = d.ev0.isin(["OUT", "FC", "ROE", "SF", "SH"]).to_numpy()
	bunt = nonhit_bip & ((d.bunt == 1) | (d.sh == 1) | ht.str.startswith("B")).to_numpy()
	inf = d.firstf.between(1, 6).to_numpy()
	air = ht.isin(["F", "P"]).to_numpy()
	fam = np.select([isk, hit, walk, bunt, nonhit_bip & (ht == "G").to_numpy(), nonhit_bip & air & inf, nonhit_bip & air, nonhit_bip & (ht == "L").to_numpy(), nonhit_bip],
		["K", "H", "W", "B", "G", "P", "F", "L", "U"], default="O")
	d["fam"] = fam
	bid = d.batter.to_numpy()
	bat_safe = (d.br1_post.to_numpy() == bid) | (d.br2_post.to_numpy() == bid) | (d.br3_post.to_numpy() == bid) | d.run_b.notna().to_numpy()
	ex = d.extra.to_numpy()
	nz = np.abs(ex) > 1e-12
	con = np.isin(fam, ["G", "F", "P", "L", "U", "B"])
	sb = (d.sb2 + d.sb3 + d.sbh).to_numpy() > 0
	wpb = (d.wp + d.pb).to_numpy() > 0
	piece = np.full(len(d), "none", dtype=object)
	piece[con & (dout >= 2)] = "dp"
	piece[con & (dout == 0) & err] = "roe"
	piece[con & (dout == 0) & ~err] = "fc0"
	piece[con & (dout == 1) & bat_safe] = "fcout"
	piece[con & (dout == 1) & ~bat_safe & nz & (d.runs.to_numpy() > 0)] = "adv_score"
	piece[con & (dout == 1) & ~bat_safe & nz & (d.runs.to_numpy() == 0)] = "adv_move"
	piece[isk & (dout >= 2)] = "k_dp"
	piece[isk & (dout == 0)] = "k_safe"
	k1 = isk & (dout == 1) & nz
	piece[k1] = "k_oth"
	piece[k1 & wpb] = "k_wp"
	piece[k1 & sb & ~bat_safe] = "k_sb"
	d["piece"] = piece
	d["bat_safe"] = bat_safe
	d["err"] = err
	d["dout"] = dout
	drop = [f"e{i}" for i in range(1, 10)] + ["br1_post", "br2_post", "br3_post", "run_b", "hittype", "pa", "sh", "bunt", "fc"]
	return d.drop(columns=drop)


def main() -> None:
	SCR.mkdir(exist_ok=True)
	for y in YEARS:
		d = season(y)
		d.to_parquet(SCR / f"pa_{y}.parquet", index=False)
		k, c = d[d.fam == "K"], d[d.fam.isin(["G", "F", "P", "L"])]
		print(y, len(d), "K %.4f  contact non-hit %.4f  | fam" % (k.dre.mean(), c.dre.mean()), d.fam.value_counts().to_dict(), "nump K %.2f C %.2f" % (k.nump.mean(), c.nump.mean()), flush=True)


if __name__ == "__main__":
	main()
