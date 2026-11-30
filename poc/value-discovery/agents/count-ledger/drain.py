"""Count ledger, step 3: pitch drain (H5 / P16) and bullpen hangover (H6).

Run from the worktree root:  python3 poc/value-discovery/agents/count-ledger/drain.py
Reads scratch/pa_<year>.parquet. Prints a log; writes results/drain_*.csv.

Question: if hitters make a starter throw extra pitches early, does he face fewer batters,
and are the batters who then face the bullpen instead better or worse off?

Unit: one start (a game-side). "Early" = the starter's first 9 batters (once through the
order; a fixed number of batters, so the window itself does not depend on results).
All regressions are within pitcher-season (each starter compared with his own other
starts that year). Intervals: bootstrap over pitcher-seasons.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("poc/value-discovery/agents/count-ledger")
SCR, RES = HERE / "scratch", HERE / "results"
RNG = np.random.default_rng(20261130)
NBOOT = 300
COLS = ["season", "gid", "date", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "ev0", "lw", "np_rough", "bat_f"]


NAMES = {}  # 2025 batter code -> (Retrosheet id, team), for the leaderboard only


def load() -> pd.DataFrame:
	"""All PAs, with ids turned into small integers season by season to save memory
	(every grouping below is within a season, so codes need not match across seasons)."""
	parts = []
	for f in sorted(SCR.glob("pa_*.parquet")):
		x = pd.read_parquet(f, columns=COLS)
		yr = int(x.season.iloc[0])
		if yr == 2025:
			codes, ids = pd.factorize(x.batter)
			NAMES.update({int(c): i for c, i in enumerate(ids)})
			NAMES["team"] = dict(enumerate(pd.factorize(x.batteam)[1]))
		x["isk"] = x.ev0 == "K"
		x["isbb"] = x.ev0.isin(["BB", "HBP"])
		for c in ("gid", "batter", "pitcher", "batteam", "pitteam", "ev0"):
			x[c] = pd.factorize(x[c])[0].astype(np.int32)
		x["season"] = x.season.astype(np.int16)
		parts.append(x)
	d = pd.concat(parts, ignore_index=True)
	del parts
	d["lwc"] = d.lw - d.groupby("season").lw.transform("mean")
	d["gs"] = d.season.astype(np.int64) * 100000 + d.gid * 2 + d.top_bot
	d["seq"] = d.groupby("gs").cumcount()
	d["starter"] = d.groupby("gs").pitcher.transform("first")
	d["is_st"] = d.pitcher == d.starter
	d["np_exp"] = d.groupby(["season", "ev0"]).np_rough.transform("mean")
	d["np_exc"] = d.np_rough - d.np_exp
	d["np_c"] = d.np_rough - d.groupby("season").np_rough.transform("mean")
	# batter traits from his other games that season (leave this game out), shrunk toward zero
	g = d.groupby(["season", "batter"])
	gg = d.groupby(["season", "batter", "gid"])
	n_all, n_g = g.lwc.transform("size"), gg.lwc.transform("size")
	d["bq"] = (g.lwc.transform("sum") - gg.lwc.transform("sum")) / (n_all - n_g + 50)
	npc = d.np_c.fillna(0)
	d["bp"] = (npc.groupby([d.season, d.batter]).transform("sum") - npc.groupby([d.season, d.batter, d.gid]).transform("sum")) / (n_all - n_g + 20)
	d["adj"] = d.lwc - d.bq  # result of the PA relative to what this batter usually does
	return d


def cluster_fit(df: pd.DataFrame, y: str, xcols: list[str], zcols: list[str] | None = None):
	"""Least squares (or two-stage least squares when zcols differ from xcols) on data
	already demeaned within cluster; returns coefficients and cluster-bootstrap intervals."""
	zcols = zcols or xcols
	X, Z, Y = df[xcols].to_numpy(float), df[zcols].to_numpy(float), df[y].to_numpy(float)
	cid = pd.factorize(df.cl)[0]
	nc = cid.max() + 1
	k = X.shape[1]
	ZX = np.zeros((nc, k, k))
	ZY = np.zeros((nc, k))
	for a in range(k):
		ZY[:, a] = np.bincount(cid, Z[:, a] * Y, nc)
		for b in range(k):
			ZX[:, a, b] = np.bincount(cid, Z[:, a] * X[:, b], nc)
	beta = np.linalg.solve(ZX.sum(0), ZY.sum(0))
	bs = []
	for _ in range(NBOOT):
		ix = RNG.integers(0, nc, nc)
		bs.append(np.linalg.solve(ZX[ix].sum(0), ZY[ix].sum(0)))
	lo, hi = np.percentile(np.array(bs), [2.5, 97.5], axis=0)
	return beta, lo, hi


def demean(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
	out = df[["cl"]].copy()
	for c in cols:
		out[c] = df[c] - df.groupby("cl")[c].transform("mean")
	return out


def main():
	d = load()
	print("PAs:", len(d), "seasons", d.season.min(), "-", d.season.max())
	early = d[d.seq < 9]
	st = d.groupby("gs").agg(season=("season", "first"), starter=("starter", "first"), bf=("is_st", "sum"))
	e = early.groupby("gs").agg(n9=("seq", "size"), st9=("is_st", "sum"), x=("np_rough", "sum"), miss=("np_rough", lambda s: s.isna().sum()),
								xe=("np_exc", "sum"), lw9=("lwc", "sum"), k9=("isk", "sum"), bb9=("isbb", "sum"), z=("bp", "mean"), q=("bq", "mean"))
	late = d[(d.seq >= 9) & (d.seq < 36) & (d.inning <= 9)]
	l = late.groupby("gs").agg(late_lw=("lwc", "sum"), late_n=("seq", "size"), late_pen=("is_st", lambda s: (~s).sum()), late_adj=("adj", "sum"))
	lq = late.groupby("gs").bq.mean().rename("q_late")
	# second time through (starter nearly always still in: no swap yet) and third time on
	l2 = d[(d.seq >= 9) & (d.seq < 18)].groupby("gs").agg(adj2=("adj", "sum"), pen2=("is_st", lambda s: (~s).sum()))
	l3 = late[late.seq >= 18].groupby("gs").agg(adj3=("adj", "sum"))
	s = st.join(e).join(l).join(lq).join(l2).join(l3)
	s[["adj2", "pen2", "adj3"]] = s[["adj2", "pen2", "adj3"]].fillna(0)
	del early, late, e, l, l2, l3
	s["ptot"] = d[d.is_st].groupby("gs").np_rough.sum()
	s = s[(s.st9 == 9) & (s.miss == 0) & s.late_n.notna()].copy()
	s["cl"] = s.season.astype(np.int64) * 100000 + s.starter
	s = s[s.groupby("cl").bf.transform("size") >= 5]
	s["era"] = np.where(s.season <= 2014, "fit", "test")
	s = s[s.season != 2020]
	print("starts used:", s.groupby("era").size().to_dict(), " pitcher-seasons:", s.groupby("era").cl.nunique().to_dict())
	print(s.groupby("era")[["bf", "x", "ptot", "late_n", "late_pen"]].mean().round(2))
	rows = []
	print("share of second-time-through PAs taken by the bullpen:", s.groupby("era").pen2.mean().div(9).round(3).to_dict())
	vars_ = ["adj2", "adj3", "bf", "x", "xe", "lw9", "k9", "bb9", "z", "q", "q_late", "late_lw", "late_pen", "late_adj", "ptot"]
	for era in ("fit", "test"):
		m = demean(s[s.era == era], vars_)
		print(f"\n== {era} era: within pitcher-season SD of early pitches {m.x.std():.2f}, of outcome-neutral early pitches {m.xe.std():.2f}, of lineup trait z*9 {9 * m.z.std():.2f}")
		specs = [
			("A  BF on early pitches + early results", "bf", ["x", "lw9"], None),
			("B  BF on outcome-neutral early pitches + results, K, BB", "bf", ["xe", "lw9", "k9", "bb9"], None),
			("C  BF on early pitches, instrument = lineup's pitch-seeing in other games; control lineup quality", "bf", ["x", "q"], ["z", "q"]),
			("D  late PAs vs bullpen on outcome-neutral early pitches", "late_pen", ["xe", "lw9", "k9", "bb9"], None),
			("E  later offence runs (PAs 10-36) on outcome-neutral early pitches", "late_lw", ["xe", "lw9", "k9", "bb9", "q_late"], None),
			("F  later offence runs on early pitches, instrumented; control lineup quality", "late_lw", ["x", "q", "q_late"], ["z", "q", "q_late"]),
			("G  later batter-adjusted runs on outcome-neutral early pitches", "late_adj", ["xe", "lw9", "k9", "bb9"], None),
			("H  later batter-adjusted runs on early pitches, instrumented", "late_adj", ["x", "q", "q_late"], ["z", "q", "q_late"]),
			("I  batter-adjusted runs, PAs 10-18 only (starter still in), outcome-neutral early pitches", "adj2", ["xe", "lw9", "k9", "bb9"], None),
			("J  batter-adjusted runs, PAs 19-36 only, outcome-neutral early pitches", "adj3", ["xe", "lw9", "k9", "bb9"], None),
			("K  batter-adjusted runs, PAs 10-18 only, instrumented", "adj2", ["x", "q", "q_late"], ["z", "q", "q_late"]),
			("L  batter-adjusted runs, PAs 19-36 only, instrumented", "adj3", ["x", "q", "q_late"], ["z", "q", "q_late"]),
		]
		for name, y, xc, zc in specs:
			b, lo, hi = cluster_fit(m, y, xc, zc)
			print(f"{name}: per pitch {b[0]:+.4f} ({lo[0]:+.4f}, {hi[0]:+.4f})")
			rows.append(dict(era=era, spec=name, coef=b[0], lo=lo[0], hi=hi[0], n=len(m)))
	pd.DataFrame(rows).round(5).to_csv(RES / "drain_regressions.csv", index=False)

	keep = ["season", "gid", "date", "gs", "seq", "is_st", "pitcher", "batter", "batteam", "pitteam", "adj", "np_rough", "np_c"]
	d = d[keep].copy()
	import gc
	gc.collect()
	# ---- the gap: is the bullpen PA better or worse for the offence than the starter PA it replaces?
	d["tto"] = np.where(d.is_st, np.minimum(d.seq // 9 + 1, 4), 0)  # 0 = reliever
	d["era"] = np.where(d.season <= 2014, "fit", "test")
	dd = d[d.season != 2020]
	print("\nbatter-adjusted runs per PA for the offence by who is pitching (x1000):")
	print((dd.groupby(["era", "tto"]).adj.agg(["mean", "size"]).assign(mean=lambda t: t["mean"] * 1000)).round(2).to_string())
	# pitcher rates from other games (leave-game-out, shrunk to the role mean with 100 PA)
	d["role"] = np.where(d.is_st, "s", "r")
	g = d.groupby(["season", "pitcher", "role"])
	gg = d.groupby(["season", "pitcher", "role", "gid"])
	rm = d.groupby(["season", "role"]).adj.transform("mean")
	d["prate"] = (g.adj.transform("sum") - gg.adj.transform("sum") + 100 * rm) / (g.adj.transform("size") - gg.adj.transform("size") + 100)
	tto_pen = d[d.is_st].groupby(["season", "tto"]).adj.mean() - d[d.is_st].groupby("season").adj.mean()
	# the swap PAs: the first three PAs after the starter leaves; what the starter would have been: his own
	# other-game rate plus the league times-through-the-order penalty at that point
	d["bf"] = d.groupby("gs").is_st.transform("sum")
	sw = d[(~d.is_st) & (d.seq < d.bf + 3) & (d.seq >= 9) & (d.season != 2020)].copy()
	strate = d[d.is_st].groupby("gs").prate.first().rename("st_rate")
	sw = sw.join(strate, on="gs")
	sw["tto_exit"] = np.minimum(sw.seq // 9 + 1, 4)
	sw["pen"] = [tto_pen.get((a, b), 0.0) for a, b in zip(sw.season, sw.tto_exit)]
	sw["gap_other"] = sw.prate - (sw.st_rate + sw.pen)
	sw["gap_noTTO"] = sw.prate - sw.st_rate
	gaps = []
	for era, q in sw.groupby("era"):
		byg = q.groupby("gs")[["gap_other", "gap_noTTO", "adj"]].mean()
		for c in ("gap_other", "gap_noTTO"):
			v = byg[c].to_numpy()
			bs = [v[RNG.integers(0, len(v), len(v))].mean() for _ in range(NBOOT)]
			print(f"{era}: {c} per swapped PA = {v.mean():+.5f} ({np.percentile(bs, 2.5):+.5f}, {np.percentile(bs, 97.5):+.5f}) runs to the offence; n starts {len(v)}")
			gaps.append(dict(era=era, kind=c, gap=v.mean(), lo=np.percentile(bs, 2.5), hi=np.percentile(bs, 97.5), n=len(v)))
	pd.DataFrame(gaps).round(5).to_csv(RES / "drain_gap.csv", index=False)
	print("gap by season (gap_other x1000):")
	print((sw.groupby("season").gap_other.mean() * 1000).round(1).to_dict())

	# ---- hitters: pitches seen per PA against starters, above league, and what the drain is worth
	reg = pd.DataFrame(rows)
	gp = pd.DataFrame(gaps)
	out = []
	for era in ("fit", "test"):
		delta = reg[(reg.era == era) & reg.spec.str.startswith("B")].iloc[0]
		gap = gp[(gp.era == era) & (gp.kind == "gap_other")].iloc[0]
		h = d[(d.era == era) & d.is_st & (d.season != 2020) & d.np_rough.notna()]
		hs = h.groupby(["season", "batter"]).agg(pa_st=("np_c", "size"), exc=("np_c", "mean"), team=("batteam", "first"))
		pa_all = d.groupby(["season", "batter"]).size().rename("pa")
		hs = hs.join(pa_all)
		hs = hs[hs.pa >= 400]
		hs["share_st"] = hs.pa_st / hs.pa
		hs["pa_moved_per600"] = 600 * hs.share_st * hs.exc * -delta.coef
		hs["drain_runs_per600"] = hs.pa_moved_per600 * gap.gap
		print(f"\n{era}: batters >=400 PA n={len(hs)}; pitches/PA above league vs starters: sd {hs.exc.std():.3f}, p95 {hs.exc.quantile(.95):.3f}, max {hs.exc.max():.3f}")
		print(f"   delta = {delta.coef:+.4f} batters faced per pitch, gap = {gap.gap:+.5f} runs per swapped PA")
		print(f"   PAs moved to the bullpen per 600 PA: p95 {hs.pa_moved_per600.quantile(.95):.2f}, max {hs.pa_moved_per600.max():.2f}")
		print(f"   drain runs per 600 PA: p95 {hs.drain_runs_per600.quantile(.95):+.3f}, max {hs.drain_runs_per600.max():+.3f}, p5 {hs.drain_runs_per600.quantile(.05):+.3f}")
		hi_gap = gap.hi if abs(gap.hi) > abs(gap.lo) else gap.lo
		print(f"   generous bound (delta at its largest, gap at its interval end {hi_gap:+.5f}): max {600 * (hs.share_st * hs.exc).max() * -delta.lo * hi_gap:+.3f} runs per 600 PA")
		for lab in ("G", "H"):
			rf = reg[(reg.era == era) & reg.spec.str.startswith(lab)].iloc[0]
			scale = 1.0 if lab == "G" else 1 / 3.9  # an instrumented early pitch comes with ~3.9 lineup pitches over the game
			top = 600 * hs.exc.quantile(.95)
			print(f"   reduced form {lab}: runs to teammates per 600 PA for a p95 pitch-seer (+{hs.exc.quantile(.95):.2f} pitches/PA): {top * rf.coef * scale:+.2f} ({top * rf.lo * scale:+.2f}, {top * rf.hi * scale:+.2f})")
		if era == "test":
			b = hs.loc[2025].nlargest(10, "exc").reset_index()[["batter", "team", "pa", "exc", "pa_moved_per600", "drain_runs_per600"]]
			b["batter"] = b.batter.map(NAMES)
			b["team"] = b.team.map(NAMES["team"])
			b.round(3).to_csv(RES / "leaders_2025_pitch_drain.csv", index=False)
			print(b.round(3).to_string(index=False))

	# ---- H6 bullpen hangover: yesterday's bullpen pitches -> today's bullpen results (same team)
	pen = d[~d.is_st].groupby(["season", "pitteam", "gid", "date"]).agg(pen_pit=("np_rough", "sum"), pen_pa=("adj", "size"), pen_adj=("adj", "sum")).reset_index()
	allg = d.groupby(["season", "pitteam", "gid", "date"]).agg(all_pa=("adj", "size"), all_adj=("adj", "sum")).reset_index()
	tg = allg.merge(pen, how="left", on=["season", "pitteam", "gid", "date"]).fillna({"pen_pit": 0, "pen_pa": 0, "pen_adj": 0})
	tg["day"] = pd.to_datetime(tg.date.astype(str), format="%Y%m%d")
	daily = tg.groupby(["season", "pitteam", "day"]).pen_pit.sum().reset_index()
	daily["day"] = daily.day + pd.Timedelta(days=1)
	tg = tg.merge(daily.rename(columns={"pen_pit": "prev_pit"}), on=["season", "pitteam", "day"], how="inner")
	tg["cl"] = tg.season.astype(np.int64) * 100 + tg.pitteam
	tg["era"] = np.where(tg.season <= 2014, "fit", "test")
	tg = tg[(tg.season != 2020)]
	hrows = []
	for era in ("fit", "test"):
		t = tg[tg.era == era].copy()
		t["pen_rate_x_pa"] = t.pen_adj
		# model: pen_adj = pen_pa * (a_team + b * prev_pit) ; fit by least squares with team-season slopes on pen_pa
		t["x1"] = t.pen_pa * t.prev_pit
		# remove team-season specific rate: regress pen_adj and x1 on pen_pa within cluster
		for c in ("pen_adj", "x1", "all_adj", "prev_pit"):
			base = "pen_pa" if c in ("pen_adj", "x1") else None
			if base:
				num = (t[c] * t.pen_pa).groupby(t.cl).transform("sum")
				den = (t.pen_pa ** 2).groupby(t.cl).transform("sum")
				t[c + "_d"] = t[c] - num / den * t.pen_pa
			else:
				t[c + "_d"] = t[c] - t.groupby("cl")[c].transform("mean")
		b, lo, hi = cluster_fit(t, "pen_adj_d", ["x1_d"])
		b2, lo2, hi2 = cluster_fit(t, "all_adj_d", ["prev_pit_d"])
		print(f"\nhangover {era}: n team-games with a game the day before {len(t)}; mean bullpen pitches the day before {t.prev_pit.mean():.1f} (sd {t.prev_pit.std():.1f})")
		print(f"   bullpen runs allowed per PA per 10 bullpen pitches yesterday: {10 * b[0]:+.5f} ({10 * lo[0]:+.5f}, {10 * hi[0]:+.5f})")
		print(f"   whole-game runs allowed per 10 bullpen pitches yesterday: {10 * b2[0]:+.4f} ({10 * lo2[0]:+.4f}, {10 * hi2[0]:+.4f})")
		hrows.append(dict(era=era, n=len(t), pen_per_pa_per10=10 * b[0], lo=10 * lo[0], hi=10 * hi[0], game_per10=10 * b2[0], glo=10 * lo2[0], ghi=10 * hi2[0]))
	pd.DataFrame(hrows).round(5).to_csv(RES / "hangover.csv", index=False)


if __name__ == "__main__":
	main()
