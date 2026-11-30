"""Adversarial re-derivation of r3-test-shape's team-game win curve ("team ceiling"): 24% of var(actual - N0) removed held out,
RMSE vs actual 4.90 -> 4.17, top-tenth over-credit -3.4 -> -0.2.
Credit: war-v2's own player-game credit, built with war-v2's `build` (agents/war-v2/v2.py, imported read-only) at team-game level.
Targets: per-stint team targets cached by r3-test-shape from target-principles (scratch/team.parquet: g, real, N0, N2x, v2).
Everything else (curve, sums, decompositions, alternatives) is written here. Run from the worktree root:
  nice -n 19 python3 poc/value-discovery/agents/adv-r3tests/shape_check.py
Questions: (1) reproduce; (2) is it more than game-level run distribution? Compare with
  - SIGN: a game counts as won when the team's sequencing-neutral game credit is positive (no curve, nothing fitted);
  - UNPAIRED: the same curve applied to every pairing of the team's offence credit in one game with its run prevention
    credit in another game of the same season (keeps each side's game-to-game distribution, drops which games they fell in);
  - RUNDIST: no credit at all, only the team's actual runs-scored and runs-allowed game distributions, unpaired:
    P(runs scored in a random game > runs allowed in another random game), ties half.
(3) how much of the gain comes from the margin credit's closeness to the actual margin (sequencing removed only)."""
import json, pathlib, sys
import numpy as np, pandas as pd

AG = pathlib.Path("poc/value-discovery/agents")
OUT = AG / "adv-r3tests" / "results"; OUT.mkdir(exist_ok=True)
sys.path.insert(0, str(AG / "war-v2"))
import v2  # noqa: E402

rng = np.random.default_rng(20261130)
R = v2.Rows(); cfg = v2.v2cfg()
tab = v2.build(R, cfg, by=("season", "gid", "team"))
del R
tab["c"] = tab.off + tab.fld + tab.pit
tab["cdef"] = tab.fld + tab.pit
gm = pd.read_parquet(AG / "war-v2/scratch/games.parquet")
h = pd.DataFrame({"gid": gm.gid, "team": gm.hometeam, "rs": gm.hruns, "ra": gm.vruns})
a = pd.DataFrame({"gid": gm.gid, "team": gm.visteam, "rs": gm.vruns, "ra": gm.hruns})
g2 = pd.concat([h, a], ignore_index=True)
tab = tab.merge(g2, on=["gid", "team"], how="left")
miss = int(tab.rs.isna().sum())
tab["margin"] = (tab.rs - tab.ra).astype(float)
tab["win"] = (tab.rs > tab.ra) + 0.5 * (tab.rs == tab.ra)
T = pd.read_parquet(AG / "r3-test-shape/scratch/team.parquet").set_index(["season", "team"])
consts = pd.read_parquet(AG / "war-v2/scratch/season_consts.parquet").set_index("season")
f = np.sqrt(consts.rpg / float(consts.rpg.loc[1998:2014].mean()))
out = {"team-games": int(len(tab)), "team-games without a score": miss}
# check: v2's team-season war from my team-game build equals r3-test-shape's v2 column
w = tab.groupby(["season", "team"]).war.sum()
v2pred = (0.5 - v2.REP_WINPCT) * 162 + w * 162 / T.g.reindex(w.index)
out["max |my v2 team pred - theirs|"] = float((v2pred - T.v2.reindex(w.index)).abs().max())
out["actual wins from my game table vs their real (max abs per 162)"] = float(((tab.groupby(["season", "team"]).win.sum() * 162 / T.g.reindex(w.index)) - T.real.reindex(w.index)).abs().max())
fit = tab.season <= 2014
r_ref = ((tab.margin - tab.c)[fit] / tab.season[fit].map(f)).to_numpy()
r_ref = r_ref[np.isfinite(r_ref)]
out["rest-of-game (margin - credit) SD, fit seasons, scaled"] = round(float(r_ref.std()), 3)
r_ref = rng.choice(r_ref, 30000, replace=False)
grid = np.linspace(-30, 30, 3001)


def Wf(m):
	return np.clip((m + 1.0) / 2.0, 0.0, 1.0)


def vcurve(scale):
	rr = r_ref * scale
	return np.array([Wf(rr + x).mean() for x in grid])


curves = {s: vcurve(f.loc[s]) for s in sorted(tab.season.unique())}


def G_of(x, s):
	return np.interp(x, grid, curves[s])


tab["G"] = 0.0
for s, idx in tab.groupby("season").indices.items():
	tab.loc[tab.index[idx], "G"] = G_of(tab.c.to_numpy()[idx], s)
tab["SIGN"] = (tab.c > 0).astype(float)
wpr = T.wpr.groupby(level="season").first()
tab["L"] = tab.c * tab.season.map(wpr)
# UNPAIRED: for each team-season, average over all (i, j) of G(off_i + def_j)
unp = {}
rdist = {}
for (s, t), idx in tab.groupby(["season", "team"]).indices.items():
	o = tab.off.to_numpy()[idx]; d_ = tab.cdef.to_numpy()[idx]
	M = (o[:, None] + d_[None, :]).ravel()
	unp[(s, t)] = G_of(M, s).mean() * len(idx)
	rs = tab.rs.to_numpy()[idx]; ra = tab.ra.to_numpy()[idx]
	cmp_ = (rs[:, None] > ra[None, :]).mean() + 0.5 * (rs[:, None] == ra[None, :]).mean()
	rdist[(s, t)] = cmp_ * len(idx)
S = tab.groupby(["season", "team"])[["G", "SIGN", "L", "win"]].sum()
S["UNP"] = pd.Series(unp); S["RDIST"] = pd.Series(rdist)
S = S.reindex(T.index)


def per162_centred(x):
	y = x * 162 / T.g
	return 81 + y - y.groupby(level="season").transform("mean")


P = pd.DataFrame(index=T.index)
for k in ("G", "SIGN", "L", "UNP", "RDIST"):
	P[k] = per162_centred(S[k])
P["real"] = T.real; P["N0"] = T.N0; P["N2x"] = T.N2x; P["v2"] = T.v2
P = P.reset_index()
P["gap"] = P.real - P.N0
tr = (P.season <= 2014).to_numpy(); te = ((P.season >= 2015) & (P.season != 2020)).to_numpy()


def rmse(x):
	return float(np.sqrt(np.mean(np.asarray(x) ** 2)))


def boot_diff(a, b, n=2000):
	bs = []
	for _ in range(n):
		i = rng.integers(0, len(a), len(a)); bs.append(rmse(a[i]) - rmse(b[i]))
	return [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


res = {}
for lab, m in (("1998-2014", tr), ("2015-2025 ex 2020", te)):
	x = P[m]; row = {"team-seasons": int(m.sum()), "SD(actual - N0)": round(float(x.gap.std()), 3)}
	for k in ("G", "SIGN", "UNP", "RDIST"):
		term = (x[k] - x.L).to_numpy()  # the shape term, as added to v2 (TW - TL in their notation)
		gg = x.gap.to_numpy()
		row[k] = {"share of var(actual - N0) removed, added at slope 1": round(1 - float(np.var(gg - term) / np.var(gg)), 3),
			"RMSE vs actual: v2 + term / v2": [round(rmse(x.v2 + term - x.real), 3), round(rmse(x.v2 - x.real), 3)],
			"RMSE vs actual, v2+term minus v2 [95%]": [round(rmse(x.v2 + term - x.real) - rmse(x.v2 - x.real), 3)] + boot_diff((x.v2 + term - x.real).to_numpy(), (x.v2 - x.real).to_numpy()),
			"RMSE vs N0 and N2x: v2 + term": [round(rmse(x.v2 + term - x.N0), 3), round(rmse(x.v2 + term - x.N2x), 3)]}
		pred = (x.v2 + term).to_numpy(); y = x.real.to_numpy()
		top = np.argsort(pred)[-len(pred) // 10:]; bot = np.argsort(pred)[: len(pred) // 10]
		row[k]["top tenth actual - pred / bottom tenth"] = [round(float((y[top] - pred[top]).mean()), 2), round(float((y[bot] - pred[bot]).mean()), 2)]
		row[k]["calibration slope (real-81 on pred-81)"] = round(float(((pred - 81) * (y - 81)).sum() / ((pred - 81) ** 2).sum()), 3)
	pv = x.v2.to_numpy(); y = x.real.to_numpy(); top = np.argsort(pv)[-len(pv) // 10:]
	row["v2 alone: top tenth actual - pred"] = round(float((y[top] - pv[top]).mean()), 2)
	# decomposition of the curve term: distribution part (UNPAIRED - L) + pairing part (G - UNPAIRED)
	dist = (x.UNP - x.L).to_numpy(); pair = (x.G - x.UNP).to_numpy(); gg = x.gap.to_numpy()
	row["slopes of (actual - N0) on distribution part and pairing part (joint OLS)"] = [round(float(v), 3) for v in np.linalg.lstsq(np.column_stack([np.ones(len(gg)), dist, pair]), gg, rcond=None)[0][1:]]
	row["share removed by distribution part alone / pairing part alone (slope 1)"] = [round(1 - float(np.var(gg - dist) / np.var(gg)), 3), round(1 - float(np.var(gg - pair) / np.var(gg)), 3)]
	row["corr(curve term, RDIST - N0) (credit-free run-distribution signal)"] = round(float(np.corrcoef((x.G - x.L), (x.RDIST - x.N0))[0, 1]), 3)
	gg = x.gap.to_numpy(); rd = (x.RDIST - x.N0).to_numpy()
	row["credit-free RDIST - N0: share of var(actual - N0) removed at slope 1, and corr"] = [round(1 - float(np.var(gg - rd) / np.var(gg)), 3), round(float(np.corrcoef(rd, gg)[0, 1]), 3)]
	row["RMSE vs actual: RDIST alone / N0 alone"] = [round(rmse(x.RDIST - x.real), 3), round(rmse(x.N0 - x.real), 3)]
	res[lab] = row
# year-to-year r of the term (team level)
P["term"] = P.G - P.L; P["pair"] = P.G - P.UNP; P["dist"] = P.UNP - P.L
nx = P[["season", "team", "term", "pair", "dist"]].copy(); nx["season"] -= 1
mm = P.merge(nx, on=["season", "team"], suffixes=("", "_n")); mm = mm[~mm.season.isin([2019, 2020])]
res["year-to-year r: whole term, distribution part, pairing part"] = [round(float(np.corrcoef(mm[c], mm[c + "_n"])[0, 1]), 3) for c in ("term", "dist", "pair")]
out["results"] = res
(OUT / "shape_check.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
