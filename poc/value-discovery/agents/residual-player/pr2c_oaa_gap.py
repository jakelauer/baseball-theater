"""P-R2a: what is in the gap between fielders' credit and Statcast OAA (0.73 runs per run, 2024-25)?

Run from the worktree root:
    nice -n 19 python3 poc/value-discovery/agents/residual-player/pr2c_oaa_gap.py

Uses war-v2's Statcast-rule fielder credit per game (scratch/sc_fld_<y>.parquet: fielder play in full,
park-adjusted) and its fielder rows for outs; Savant OAA (fielding_runs_prevented) per player-season.
Same population as war-v2's check: fielder-seasons with 2,000+ outs at positions 3-9.
Decomposition of slope < 1 (credit = b * OAA + e):
  - by position group (first base, other infield, outfield): where does the shortfall sit?
  - reverse slope (OAA on credit) and correlation: if both measured the same plays with independent
    errors, b < 1 means OAA carries spread our credit does not (b = r * sd_credit / sd_OAA).
  - credit spread vs OAA spread: is our credit compressed (a smaller SD) or just noisier?
Bootstrap 2,000 over fielder-seasons.
"""
import glob
from pathlib import Path
import numpy as np
import pandas as pd

LAB = Path("poc/value-discovery/agents")
WAR = Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = LAB / "residual-player"
RNG = np.random.default_rng(3)
reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
reg = reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
o = pd.concat([pd.read_csv(WAR / "savant" / f"oaa_{y}.csv", encoding="utf-8-sig").assign(season=y) for y in (2024, 2025)])
o["player"] = o.player_id.map(reg)
oaa = o.groupby(["season", "player"]).agg(oaa=("fielding_runs_prevented", "sum"), pos_oaa=("primary_pos_formatted", "first"))
rows = pd.read_parquet(LAB / "war-v2/scratch/rows_fld.parquet", columns=["season", "gid", "team", "player", "pos", "outs"], filters=[("season", ">=", 2024)])
sc = pd.concat([pd.read_parquet(LAB / f"war-v2/scratch/sc_fld_{y}.parquet") for y in (2024, 2025)])
f = rows.merge(sc, on=["gid", "team", "player", "pos"], how="left").fillna({"sc_fld": 0})
f = f[f.pos >= 3]
g = f.groupby(["season", "player"]).agg(sc=("sc_fld", "sum"), outs=("outs", "sum"))
pos = f.groupby(["season", "player", "pos"]).outs.sum().reset_index().sort_values("outs").drop_duplicates(["season", "player"], keep="last").set_index(["season", "player"]).pos
g = g.join(pos.rename("mainpos")).join(oaa, how="inner")
g = g[g.outs >= 2000]
g["grp"] = np.select([g.mainpos == 3, g.mainpos <= 6], ["1B", "2B/3B/SS"], "OF")


def summ(q):
	x, y = q.oaa.to_numpy(), q.sc.to_numpy()
	out = []
	for i in [np.arange(len(q))] + [RNG.integers(0, len(q), len(q)) for _ in range(2000)]:
		xx, yy = x[i], y[i]
		c = np.cov(xx, yy)
		out.append((c[0, 1] / c[0, 0], c[0, 1] / c[1, 1], c[0, 1] / np.sqrt(c[0, 0] * c[1, 1]), np.sqrt(c[1, 1] / c[0, 0])))
	o = np.array(out)
	pt, lo, hi = o[0], np.percentile(o[1:], 2.5, axis=0), np.percentile(o[1:], 97.5, axis=0)
	return dict(n=len(q), slope_credit_on_oaa=pt[0], s_lo=lo[0], s_hi=hi[0], reverse_slope=pt[1], rv_lo=lo[1], rv_hi=hi[1], r=pt[2], r_lo=lo[2], r_hi=hi[2],
				sd_ratio=pt[3], sdr_lo=lo[3], sdr_hi=hi[3], sd_oaa=q.oaa.std(), sd_credit=q.sc.std(), mean_gap=(q.sc - q.oaa).mean())


res = [dict(group="all", **summ(g))] + [dict(group=k, **summ(q)) for k, q in g.groupby("grp")]
t = pd.DataFrame(res)
# share of the slope shortfall (1 - b) by group, weighted by each group's share of OAA variance
tot_var = g.oaa.var() * (len(g) - 1)
for k, q in g.groupby("grp"):
	xx = q.oaa - g.oaa.mean(); yy = q.sc - g.sc.mean()
	t.loc[t.group == k, "share_of_cov_shortfall"] = (np.sum(xx * xx) - np.sum(xx * yy)) / (tot_var - np.sum((g.oaa - g.oaa.mean()) * (g.sc - g.sc.mean())))
t.round(3).to_csv(HERE / "results/pr2_oaa_gap.csv", index=False)
pd.set_option("display.width", 250)
print(t.round(3).to_string())

# ---- what is the unshared part? residual = credit - b * OAA (b from all)
b = t.loc[t.group == "all", "slope_credit_on_oaa"].iloc[0]
team = f.groupby(["season", "player", "team"]).outs.sum().reset_index().sort_values("outs").drop_duplicates(["season", "player"], keep="last").set_index(["season", "player"]).team
g = g.join(team.rename("team"))
g["resid"] = g.sc - b * g.oaa
g = g.reset_index()


def icc(q, col):
	"""Share of the column's variance shared by team-mates (same team-season), one-way ANOVA estimator."""
	k = q.groupby(["season", "team"])[col]
	n = k.transform("size")
	q = q[n >= 2]
	k = q.groupby(["season", "team"])[col]
	grand = q[col].mean()
	ssb = (k.transform("mean") - grand).pow(2).sum(); ssw = (q[col] - k.transform("mean")).pow(2).sum()
	G = k.ngroups; N = len(q); n0 = (N - (k.size() ** 2).sum() / N) / (G - 1)
	msb, msw = ssb / (G - 1), ssw / (N - G)
	return (msb - msw) / (msb + (n0 - 1) * msw)


obs = {c: icc(g, c) for c in ("resid", "oaa", "sc")}
perm = {c: [] for c in obs}
for _ in range(500):
	q = g.copy(); q["team"] = RNG.permutation(q.team.to_numpy())
	for c in obs:
		perm[c].append(icc(q, c))
print("team-mate share of variance (ICC) with permutation 95% band:")
icc_rows = []
for c in obs:
	icc_rows.append(dict(series=c, icc=obs[c], null_lo=np.percentile(perm[c], 2.5), null_hi=np.percentile(perm[c], 97.5)))
	print(c, round(obs[c], 3), np.round(np.percentile(perm[c], [2.5, 97.5]), 3))
# year to year of the residual (player persistence) for players in both seasons
p = g[g.season == 2024].merge(g[g.season == 2025], on="player", suffixes=("_24", "_25"))
for c in ("resid", "oaa", "sc"):
	x, z = p[c + "_24"].to_numpy(), p[c + "_25"].to_numpy()
	bs = [np.corrcoef(x[i], z[i])[0, 1] for i in (RNG.integers(0, len(x), len(x)) for _ in range(2000))]
	icc_rows.append(dict(series=c + " y2y r 2024-25", icc=np.corrcoef(x, z)[0, 1], null_lo=np.percentile(bs, 2.5), null_hi=np.percentile(bs, 97.5), n=len(p)))
	print(c, "y2y", round(np.corrcoef(x, z)[0, 1], 3), np.round(np.percentile(bs, [2.5, 97.5]), 3), len(p))
pd.DataFrame(icc_rows).round(3).to_csv(HERE / "results/pr2_oaa_residual_structure.csv", index=False)
