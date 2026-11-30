"""Re-derivation of by-quality's C3 ('runs scored or allowed after the game was decided explain 46% of v2's
held-out tilt'), with my own decided-state runs from the play-by-play (we_pre_bat >= .95 or <= .05 before the play).
Design mirrors theirs: remove decided runs at a per-run price, refit one wins-per-credit constant on 1998-2014 real
wins for each variant, score slope and top tenth on 2015-2025. Applied to v2 AND to P0 (own Pythag on real runs) to
see whether the effect is specific to WAR or belongs to any runs-to-wins mapping.
"""
import pathlib
import numpy as np, pandas as pd
rng = np.random.default_rng(20261130)
HERE = pathlib.Path(__file__).resolve().parent
EV = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events")
rows = []
for y in range(1998, 2026):
	if y == 2020: continue
	d = pd.read_parquet(EV / f"{y}.parquet", columns=["batteam", "pitteam", "we_pre_bat", "runs"])
	dec = (d.we_pre_bat >= 0.95) | (d.we_pre_bat <= 0.05)
	s = d[dec].groupby("batteam").runs.sum().rename("g_rs"); a = d[dec].groupby("pitteam").runs.sum().rename("g_ra")
	x = pd.concat([s, a], axis=1).fillna(0); x["season"] = y; x.index.name = "team"; rows.append(x.reset_index())
gr = pd.concat(rows)
t = pd.read_parquet(HERE.parent / "by-quality/scratch/teams.parquet", columns=["season", "team", "g", "real", "P0", "v2", "rs", "ra", "g_rs_dec", "g_ra_dec"])
t = t[t.season != 2020].merge(gr, on=["season", "team"])
print("corr of my decided RD with by-quality's: %.3f; mean decided runs scored per team-season mine %.0f theirs %.0f" % (np.corrcoef(t.g_rs - t.g_ra, t.g_rs_dec - t.g_ra_dec)[0, 1], t.g_rs.mean(), t.g_rs_dec.mean()))
rpg = t.groupby("season").apply(lambda q: (q.rs.sum() + q.ra.sum()) / q.g.sum()).rename("rpg"); t = t.join(rpg, on="season")
xexp = t.rpg ** 0.287
t["wpr"] = xexp / (2 * t.rpg)
t["grd_w"] = t.wpr * (t.g_rs - t.g_ra) * 162 / t.g
def pyth(rs, ra, g):
	x = ((rs + ra) / g) ** 0.287; return 162 * rs ** x / (rs ** x + ra ** x)
t["P0_nog"] = pyth(t.rs - t.g_rs, t.ra - t.g_ra, t.g)
variants = {
	"v2 refitted": t.v2 - 81,
	"v2 minus decided runs": t.v2 - 81 - t.grd_w,
	"P0 refitted": t.P0 - 81,
	"P0 on runs outside decided states": t.P0_nog - 81,
	"P0 minus decided runs (linear price)": t.P0 - 81 - t.grd_w,
}
t = t.reset_index(drop=True)
fit = t.season <= 2014; te = ~fit
NTE = int(te.sum())
BOOT = [rng.integers(0, NTE, NTE) for _ in range(1000)]  # paired draws, shared by every variant
def stats(q, pred):
	r = q.real - pred; dec = pd.qcut(pred.rank(method="first"), 10, labels=False)
	return np.polyfit(pred, r, 1)[0], r[dec == 9].mean(), r[dec == 0].mean()
res = {}
for name, x in variants.items():
	k = np.sum((t.real[fit] - 81) * x[fit]) / np.sum(x[fit] ** 2)
	pred = 81 + k * x
	q = t[te].reset_index(drop=True); pq = pred[te].reset_index(drop=True)
	sl, tp, bt = stats(q, pq)
	bs = []
	for i in BOOT:
		bs.append(stats(q.iloc[i].reset_index(drop=True), pq.iloc[i].reset_index(drop=True)))
	bs = np.array(bs); res[name] = (sl, bs[:, 0])
	print(f"{name:38s} k {k:.3f} | held-out slope {sl:+.3f} | top tenth {tp:+.2f} ({np.percentile(bs[:,1],2.5):+.2f}, {np.percentile(bs[:,1],97.5):+.2f}) | bottom {bt:+.2f}")
print("(bootstrap draws are paired across variants; held-out n = %d)" % te.sum())
for a, b in (("v2 refitted", "v2 minus decided runs"), ("P0 refitted", "P0 on runs outside decided states"), ("P0 refitted", "P0 minus decided runs (linear price)")):
	ch = res[b][0] - res[a][0]; chb = res[b][1] - res[a][1]
	print(f"slope change {a} -> {b}: {ch:+.3f} ({np.percentile(chb,2.5):+.3f}, {np.percentile(chb,97.5):+.3f}) = {ch/-res[a][0]*100:.0f}% of the refitted slope")
