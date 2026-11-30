"""Pitch drain, step 5c (+ a direct look at the mirror): roster-change and portability tests.

Run from the worktree root (after credit.py):  python3 poc/value-discovery/agents/pitch-drain/evidence.py

1. Portability: does a hitter's pitches-drained rate travel with him to a new club?  Year-to-year
   correlation for hitters who changed teams versus hitters who stayed (300+ PA with one club each year).
   ASSUMPTION (stated as the lab requires): a year-to-year comparison assumes the player is the same
   player in both years; it rewards stable traits.  It is evidence that the stat belongs to the hitter
   rather than to his teammates or park, not evidence that the credit is the right size.
2. With or without him: inside one team-season, games the club's top drainer started versus games he
   sat.  Uses what the lineup ACTUALLY drained in each set of games (no carried-over rate): the change
   in the opposing starter's batters faced and the opposing bullpen's pitches per pitch of extra drain,
   set against the per-pitch figures the credit uses (hitters.py E1).  Then the opponent's runs allowed
   the next day.
3. The mirror, looked at directly: tomorrow's runs allowed on today's starter outs.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import RES, SCR, era_of, fe_fit

pd.set_option("display.width", 220)


def main():
	rows = []
	h = pd.read_parquet(SCR / "hitter_stint.parquet")
	# ---- 1. portability
	one = h.groupby(["season", "batter"]).bt.transform("size") == 1
	a = h[one & (h.pa >= 300)].assign(rate=lambda x: x.d_direct / x.pa, ob=lambda x: x.d_onbase / x.pa)[["season", "batter", "bt", "rate", "ob"]]
	b = a.assign(season=a.season - 1)
	m = a.merge(b, on=["season", "batter"], suffixes=("", "_next"))
	m = m[(m.season != 2020) & (m.season != 2019)]
	m["moved"] = m.bt != m.bt_next
	rng = np.random.default_rng(20261130)
	print("== 1. Portability: year-to-year correlation of pitches drained per PA (300+ PA, one club each year)")
	for lab, q in (("stayed", m[~m.moved]), ("changed clubs", m[m.moved])):
		for c, cn in (("rate", "direct"), ("ob", "on-base channel")):
			x, y = q[c].to_numpy(), q[c + "_next"].to_numpy()
			r = np.corrcoef(x, y)[0, 1]
			bs = []
			for _ in range(500):
				i = rng.integers(0, len(x), len(x))
				bs.append(np.corrcoef(x[i], y[i])[0, 1])
			slope = np.polyfit(x, y, 1)[0]
			print(f"  {lab:14s} {cn:16s} n={len(q):5d}  r={r:.3f} ({np.percentile(bs, 2.5):.3f},{np.percentile(bs, 97.5):.3f})  slope {slope:.3f}")
			rows.append(dict(test="portability", group=lab, what=cn, n=len(q), est=r, lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5)))

	# ---- 2. with or without the club's top drainer
	tg = pd.read_parquet(SCR / "tg.parquet", columns=["g", "pt", "opp", "season", "day", "gnum", "st_bf", "st_outs", "pen_np", "np_all", "ra", "off_q", "st_q", "is_home", "pf", "era"])
	nxt = tg.groupby(["pt", "day"]).ra.first()
	tg["ra_next"] = nxt.reindex(pd.MultiIndex.from_arrays([tg.pt, tg.day + 1])).to_numpy()
	# the same, only when tomorrow's opponent is a different club (otherwise the hitter himself is usually batting again tomorrow)
	onx = tg.groupby(["pt", "day"]).opp.first().reindex(pd.MultiIndex.from_arrays([tg.pt, tg.day + 1])).to_numpy()
	tg["ra_next_new"] = np.where(onx != tg.opp.to_numpy(), tg.ra_next, np.nan)
	pa = pd.read_parquet(SCR / "pa_drain.parquet", columns=["season", "g", "bt", "pt", "batter", "is_st", "npc"])
	pa["npc_st"] = pa.npc * pa.is_st
	gsum = pa.groupby(["g", "bt"]).agg(drain=("npc", "sum"), drain_st=("npc_st", "sum")).reset_index()
	hh = h[h.pa >= 400].assign(rate=lambda x: x.d_direct / x.pa)
	topd = hh.loc[hh.groupby(["season", "bt"]).rate.idxmax(), ["season", "bt", "batter", "rate", "pa"]]
	print(f"\n== 2. With or without the club's top drainer (400+ PA; mean rate {topd.rate.mean():+.3f} pitches/PA above average; {len(topd)} team-seasons)")
	inn = pa.merge(topd[["season", "bt", "batter"]], on=["season", "bt", "batter"]).groupby(["g", "bt"]).size().rename("npa_top").reset_index()
	t = tg.merge(gsum, left_on=["g", "opp"], right_on=["g", "bt"]).merge(inn, on=["g", "bt"], how="left")
	t["npa_top"] = t.npa_top.fillna(0)
	t = t[(t.npa_top >= 3) | (t.npa_top == 0)].copy()
	t["in_top"] = (t.npa_top >= 3).astype(float)
	t["cl"] = t.season.astype(np.int64) * 100 + t.bt
	t = t.merge(topd[["season", "bt"]], on=["season", "bt"])
	t = t.dropna(subset=["off_q", "st_q"])
	ctl = ["off_q", "st_q", "is_home", "pf"]
	for era in ("fit", "test"):
		q = t[t.era == era]
		print(f"-- {era}: {len(q)} team-games, he sat in {int((q.in_top == 0).sum())} ({(q.in_top == 0).mean():.3f})")
		for y, nm in (("drain", "lineup's pitches drained in the game (actual)"), ("np_all", "pitches the opponent threw"), ("st_bf", "opposing starter's batters faced"),
					  ("pen_np", "opposing bullpen pitches"), ("ra_next", "opponent's runs allowed next day"),
					  ("ra_next_new", "opponent's runs allowed next day, against a different club")):
			qq = q.dropna(subset=[y])
			bb, lo, hi = fe_fit(qq, y, ["in_top"] + ctl, "cl")
			print(f"   in minus out, {nm}: {bb[0]:+.3f} ({lo[0]:+.3f},{hi[0]:+.3f})")
			rows.append(dict(test="with/without " + era, group="in-out", what=nm, n=len(qq), est=bb[0], lo=lo[0], hi=hi[0]))
		for y, x, nm in (("pen_np", "np_all", "bullpen pitches per extra pitch the opponent threw (direct + on-base channels together)"),
						 ("st_bf", "np_all", "starter batters faced per extra pitch the opponent threw"),
						 ("ra_next_new", "np_all", "opponent's next-day runs allowed (different club) per extra pitch thrown")):
			qq = q.dropna(subset=[y])
			bb, lo, hi = fe_fit(qq, y, [x] + ctl, "cl", zcols=["in_top"] + ctl)
			print(f"   ratio (instrument = he played), {nm}: {bb[0]:+.4f} ({lo[0]:+.4f},{hi[0]:+.4f})")
			rows.append(dict(test="with/without " + era, group="ratio", what=nm, n=len(qq), est=bb[0], lo=lo[0], hi=hi[0]))

	# ---- 3. the mirror directly
	print("\n== 3. Mirror, direct: a team's runs allowed tomorrow per extra out by today's starter (fixed effect team-season)")
	tg["cl"] = tg.season.astype(np.int64) * 100 + tg.pt
	tg["margin_dummy"] = 0.0
	for era in ("fit", "test"):
		q = tg[(tg.era == era)].dropna(subset=["ra_next", "st_q", "off_q"])
		bb, lo, hi = fe_fit(q, "ra_next", ["st_outs", "is_home"], "cl")
		print(f"   {era}: {bb[0]:+.5f} ({lo[0]:+.5f},{hi[0]:+.5f}) runs per out; the ledger's figure is about -0.0026 (5.5 pitches x 0.00048)")
		rows.append(dict(test="mirror direct " + era, group="", what="next-day runs allowed per starter out", n=len(q), est=bb[0], lo=lo[0], hi=hi[0]))
	pd.DataFrame(rows).round(5).to_csv(RES / "evidence.csv", index=False)


if __name__ == "__main__":
	main()
