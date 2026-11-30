"""adv-kcontact stage 1: independent per-PA table from RAW Retrosheet (no import of k-contact's lib.py,
no use of the prior study's events parquet). Own run-expectancy table per season.

RE(state) = mean runs scored from the start of a PA in that base-out state to the end of the half-inning,
estimated per season on half-innings that end with 3 outs (walk-offs / truncated innings excluded from the
estimate, but every PA is still valued). Run value of a PA = RE(post) - RE(pre) + runs on the play
(RE(3 outs) = 0).

Own classes (from Retrosheet flags, not ev codes):
  K    k == 1
  H    single/double/triple/hr
  W    walk / iw / hbp
  BU   bunt == 1 or sh == 1 (non-hit)
  C    any other non-hit ball in play (bip == 1): outs, sacrifice flies, reach on error, fielder's choice
  O    everything else (interference ...)
Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-kcontact/a1_build.py
Writes scratch/pa_<year>.parquet
"""
import pathlib
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
COLS = ["gid", "inning", "top_bot", "batteam", "batter", "pitcher", "bat_f", "pa", "single", "double", "triple", "hr", "sh", "sf", "hbp", "walk",
	"k", "iw", "roe", "fc", "bip", "bunt", "gdp", "othdp", "tp", "wp", "pb", "k_safe", "outs_pre", "outs_post", "br1_pre", "br2_pre", "br3_pre",
	"br1_post", "br2_post", "br3_post", "run_b", "runs", "hittype", "firstf", "nump", "strikes", "balls", "pitches", "date", "gametype", "sb2", "sb3", "sbh"]


def season(y):
	with zipfile.ZipFile(WAR / "retrosheet" / f"{y}plays.zip") as z:
		with z.open(z.namelist()[0]) as f:
			r = pd.read_csv(f, usecols=COLS, low_memory=False, encoding="latin-1")
	r = r[r.gametype == "regular"].reset_index(drop=True)
	r["hi"] = r.gid + "_" + r.inning.astype(str) + "_" + r.top_bot.astype(str)
	b = (r.br1_pre.notna().astype(int) + 2 * r.br2_pre.notna().astype(int) + 4 * r.br3_pre.notna().astype(int))
	r["s_pre"] = b * 3 + r.outs_pre
	bp = (r.br1_post.notna().astype(int) + 2 * r.br2_post.notna().astype(int) + 4 * r.br3_post.notna().astype(int))
	r["s_post"] = np.where(r.outs_post >= 3, 24, bp * 3 + r.outs_post.clip(upper=2))
	# runs from the start of this row to end of half inning
	tot = r.groupby("hi").runs.transform("sum")
	before = r.groupby("hi").runs.cumsum() - r.runs
	r["rest"] = tot - before
	ended = r.groupby("hi").outs_post.transform("max") >= 3
	p = r[(r.pa == 1)]
	re = p[ended[p.index]].groupby("s_pre").rest.mean().reindex(range(24)).to_numpy()
	re = np.append(re, 0.0)
	r = r[r.pa == 1].reset_index(drop=True)
	r["re_pre"] = re[r.s_pre]
	r["rv"] = re[r.s_post] - r.re_pre + r.runs
	hit = (r.single + r.double + r.triple + r.hr) > 0
	cls = np.select([r.k == 1, hit, (r.walk + r.iw + r.hbp) > 0, (r.bip == 1) & ((r.bunt == 1) | (r.sh == 1)), r.bip == 1], ["K", "H", "W", "BU", "C"], "O")
	r["cls"] = cls
	r["dout"] = r.outs_post - r.outs_pre
	bid = r.batter
	r["bat_safe"] = (r.br1_post == bid) | (r.br2_post == bid) | (r.br3_post == bid) | r.run_b.notna()
	r["season"] = y
	r["re_tab"] = [re.tolist()] * 0 + [None] * len(r) if False else 0.0
	keep = ["season", "gid", "date", "batteam", "batter", "pitcher", "bat_f", "s_pre", "s_post", "re_pre", "rv", "runs", "cls", "roe", "fc", "sf", "gdp", "dout",
		"bat_safe", "k_safe", "wp", "pb", "hittype", "firstf", "nump", "strikes", "balls", "pitches", "sb2", "sb3", "sbh", "hr", "iw"]
	pd.DataFrame({"s": range(25), "re": re}).assign(season=y).to_parquet(SCR / f"re_{y}.parquet", index=False)
	return r[keep]


if __name__ == "__main__":
	SCR.mkdir(exist_ok=True)
	for y in range(1998, 2026):
		d = season(y)
		d.to_parquet(SCR / f"pa_{y}.parquet", index=False)
		print(y, len(d), d.cls.value_counts().to_dict(), "K %.4f C %.4f" % (d.rv[d.cls == "K"].mean(), d.rv[d.cls == "C"].mean()), flush=True)
