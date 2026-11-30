"""Small feasibility checks for the attribution-machinery brainstorm (training seasons only).

Run from the worktree root: python3 poc/value-discovery/agents/brain-machinery/explore1.py
Reads the prior study's processed events (read-only). Prints base rates; writes nothing.
Seasons 2010-2014 unless stated (all inside the 1998-2014 fitting window).
"""
import zlib
import numpy as np
import pandas as pd

W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
YEARS = range(2010, 2015)
cols = ["season", "gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "pa", "bip", "bbt", "ev0", "s_pre", "dre",
	"score_v", "score_h", "f2", "f6", "f8", "bat_f"]
e = pd.concat([pd.read_parquet(f"{W}/events/{y}.parquet", columns=cols) for y in YEARS], ignore_index=True)
# deterministic odd/even game split from the game id
gh = {g: zlib.crc32(g.encode()) & 1 for g in e.gid.unique()}
e["h"] = e.gid.map(gh).astype(np.int8)
pa = e[e.pa == 1].copy()
pa["lw"] = pa.groupby(["season", "ev0"]).dre.transform("mean")
print("PAs", len(pa))


def halfcov(df, key, val, wt, minw):
	"""Covariance between the two game-halves of a per-opportunity rate, groups with >= minw opportunities in each half."""
	g = df.groupby(key + ["h"]).agg(v=(val, "sum"), w=(wt, "sum")).unstack("h")
	g = g.dropna()
	g = g[(g[("w", 0)] >= minw) & (g[("w", 1)] >= minw)]
	a = g[("v", 0)] / g[("w", 0)]
	b = g[("v", 1)] / g[("w", 1)]
	return len(g), float(np.cov(a, b)[0, 1]), float(np.corrcoef(a, b)[0, 1])


# ---- A. Ball-in-play residual ("pot") by batted-ball type: team vs pitcher signal
bip = pa[(pa.bip == 1) & pa.bbt.isin(["G", "F", "L"])].copy()
bip["pot"] = -(bip.dre - bip.groupby(["season", "bbt", "s_pre"]).dre.transform("mean"))
bip["one"] = 1.0
tm = bip.groupby(["season", "pitteam", "bbt", "h"]).pot.mean().rename("tmean")
bip = bip.join(tm, on=["season", "pitteam", "bbt", "h"])
bip["pot_rel"] = bip.pot - bip.tmean  # pitcher relative to his own team, same half, same type
print("\nA. pot per BIP by type: split-half covariance (x1e4) and r")
for t in ["G", "F", "L"]:
	b = bip[bip.bbt == t]
	nt, ct, rt = halfcov(b, ["season", "pitteam"], "pot", "one", 300)
	npp, cp, rp = halfcov(b, ["season", "pitteam", "pitcher"], "pot_rel", "one", 60)
	print(f"  {t}: team n={nt} cov={ct*1e4:.2f} r={rt:.2f} | pitcher-vs-team n={npp} cov={cp*1e4:.2f} r={rp:.2f} | team share of signal={ct/(ct+max(cp,0)):.2f}  mean|pot| sd={b.pot.std():.3f}")

# ---- B. Half innings batted minus fielded, per team-season
hi = e.drop_duplicates(["gid", "inning", "top_bot"])
bat = hi.groupby(["season", "batteam"]).size()
fld = hi.groupby(["season", "pitteam"]).size()
d = (bat - fld).rename("d")
tt = pd.read_parquet(f"{W}/team_targets.parquet").set_index(["season", "team"])
x = tt.join(d.rename_axis(["season", "team"]), how="inner")
print("\nB. half-innings batted minus fielded: sd=%.1f, corr with wins=%.2f, slope per win=%.3f" % (x.d.std(), np.corrcoef(x.d, x.w)[0, 1], np.polyfit(x.w, x.d, 1)[0]))

# ---- C. Is a plate appearance additive in batter and pitcher quality?
q = pa[pa.bat_f != 1]
for hh in (0, 1):
	src = q[q.h == hh]
	bq = src.groupby(["season", "batter"]).lw.agg(["mean", "size"])
	pq = src.groupby(["season", "pitcher"]).lw.agg(["mean", "size"])
	bq = bq[bq["size"] >= 150]
	pq = pq[pq["size"] >= 150]
	bq["bt"] = pd.qcut(bq["mean"], 3, labels=["Bweak", "Bmid", "Bgood"])
	pq["pt"] = pd.qcut(pq["mean"], 3, labels=["Pgood", "Pmid", "Pbad"])
	tgt = q[q.h == 1 - hh].join(bq.bt, on=["season", "batter"]).join(pq.pt, on=["season", "pitcher"]).dropna(subset=["bt", "pt"])
	tab = tgt.pivot_table(index="bt", columns="pt", values="lw", aggfunc="mean", observed=True)
	cnt = tgt.pivot_table(index="bt", columns="pt", values="lw", aggfunc="size", observed=True)
	inter = tab.loc["Bgood", "Pbad"] - tab.loc["Bgood", "Pgood"] - tab.loc["Bweak", "Pbad"] + tab.loc["Bweak", "Pgood"]
	se = tgt.lw.std() * np.sqrt((1 / cnt.loc[["Bgood", "Bweak"], ["Pbad", "Pgood"]]).to_numpy().sum())
	print(f"\nC. quality from half {hh}, outcomes in other half (runs per PA):\n", tab.round(4).to_string(), f"\n  interaction contrast (good-vs-weak batter gap, bad minus good pitcher) = {inter:.4f} +- {se:.4f}")

# ---- F. How fixed is the defence behind a pitcher?
y = e[(e.season == 2014) & (e.bip == 1)]
for pos in ["f2", "f6", "f8"]:
	modal = y.groupby("pitteam")[pos].agg(lambda s: s.value_counts().index[0]).rename("m")
	z = y.join(modal, on="pitteam")
	z["with"] = (z[pos] == z.m)
	team_share = z.groupby("pitteam")["with"].mean()
	pp = z.groupby(["pitteam", "pitcher"])["with"].agg(["mean", "size"])
	pp = pp[pp["size"] >= 300]
	pp["without"] = pp["size"] * (1 - pp["mean"])
	print(f"\nF. 2014 {pos}: team share of BIP with modal fielder mean={team_share.mean():.2f} (min {team_share.min():.2f}); pitchers>=300 BIP n={len(pp)}, median BIP WITHOUT him={pp.without.median():.0f}, share of pitchers with >=100 without={np.mean(pp.without>=100):.2f}")

# ---- G. Does the linear-weights team total over-spread? (1998-2014)
ps = pd.read_parquet(f"{W}/player_season.parquet", columns=["season", "team", "off_lw", "pit_seq", "fld_seq", "bat_lw_raa", "br_raa", "dp_raa", "posadj"])
ps = ps[ps.season <= 2014]
ts = ps.groupby(["season", "team"]).sum().join(tt)
for c in ("rs", "ra", "bsr_rs", "bsr_ra"):
	ts[c + "_aa"] = ts[c] - ts.groupby("season")[c].transform("mean") * ts.g / ts.groupby("season").g.transform("mean")
ts["off"] = ts.bat_lw_raa + ts.br_raa + ts.dp_raa
ts["dfn"] = ts.pit_seq + ts.fld_seq


def slope(yv, xv):
	b = np.polyfit(xv, yv, 1)[0]
	rng = np.random.default_rng(7)
	bs = []
	n = len(xv)
	for _ in range(500):
		i = rng.integers(0, n, n)
		bs.append(np.polyfit(xv.to_numpy()[i], yv.to_numpy()[i], 1)[0])
	return b, np.percentile(bs, 2.5), np.percentile(bs, 97.5)


print("\nG. team-seasons 1998-2014 n=%d. Slope of (target above average) on (summed credited runs):" % len(ts))
print("  BaseRuns scored on offence credit: %.3f (%.3f, %.3f)" % slope(ts.bsr_rs_aa, ts.off))
print("  real runs scored on offence credit: %.3f (%.3f, %.3f)" % slope(ts.rs_aa, ts.off))
print("  BaseRuns prevented on defence credit: %.3f (%.3f, %.3f)" % slope(-ts.bsr_ra_aa, ts.dfn))
print("  real runs prevented on defence credit: %.3f (%.3f, %.3f)" % slope(-ts.ra_aa, ts.dfn))
print("  real run diff on total credit: %.3f (%.3f, %.3f)" % slope(ts.rs_aa - ts.ra_aa, ts.off + ts.dfn))
print("  sd off=%.1f dfn=%.1f corr(off,dfn)=%.2f; sd of gap (real diff - credit)=%.1f; corr(gap, credit)=%.2f" % (ts.off.std(), ts.dfn.std(), np.corrcoef(ts.off, ts.dfn)[0, 1], (ts.rs_aa - ts.ra_aa - ts.off - ts.dfn).std(), np.corrcoef(ts.rs_aa - ts.ra_aa - ts.off - ts.dfn, ts.off + ts.dfn)[0, 1]))
print("  role variance across team-seasons (runs^2): bat=%.0f running=%.0f dp=%.0f pitch=%.0f field=%.0f" % (ts.bat_lw_raa.var(), ts.br_raa.var(), ts.dp_raa.var(), ts.pit_seq.var(), ts.fld_seq.var()))
