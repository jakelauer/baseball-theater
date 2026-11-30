"""Decompose the post-2015 drop in real wins per PythagenPat win into named steps.

Run from the worktree root after build_games.py:
    python3 -I poc/value-discovery/agents/r2-drift/drift.py
Each estimator E_k is an expected-wins figure per team-season. slope_k = sum(x*(E_k-G/2))/sum(x^2)
with x = PythagenPat wins above .500 (E0), so slopes are additive along the chain and the
last one (real wins) is the published 1.00 / 0.93. Intervals: bootstrap over team-seasons, seed 7.
2020 is excluded everywhere. Nothing is fitted on 2015-2025.
"""
import json
import pathlib
import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
RNG = np.random.default_rng(7)
NB = 2000
g = pd.read_parquet(HERE / "scratch" / "team_game.parquet")
g = g[g.season != 2020].reset_index(drop=True)
g["win9"] = (g.rs9 > g.ra9) + 0.5 * (g.rs9 == g.ra9)
g["half2"] = (g.date % 10000) >= 801


def pp(rs, ra, n, mult=1.0):
	x = ((rs + ra) / n) ** 0.287 * mult
	return n * rs**x / (rs**x + ra**x)


def ustat(a, b):
	"""P(a_i > b_j) + .5 P(=) over i != j (unbiased for independent draws)."""
	n = len(a)
	if n < 2:
		return np.nan
	d = a[:, None] - b[None, :]
	s = (d > 0).sum() + 0.5 * (d == 0).sum()
	dd = a - b
	s -= (dd > 0).sum() + 0.5 * (dd == 0).sum()
	return s / (n * (n - 1))


# opponent quality: opponent's season PythagenPat pct from games not against this team
tot = g.groupby(["season", "team"])[["rs", "ra"]].sum()
pair = g.groupby(["season", "team", "opp"])[["rs", "ra"]].sum().reset_index()
pair = pair.merge(tot.rename(columns={"rs": "trs", "ra": "tra"}), left_on=["season", "opp"], right_index=True)
# opponent's runs excluding games vs team: opp scored (tra_of_team vs opp) = pair.ra ; opp allowed = pair.rs
pair["oq"] = (pair.trs - pair.ra) / (pair.tra - pair.rs)
g = g.merge(pair[["season", "team", "opp", "oq"]], on=["season", "team", "opp"])
# own starter tier: starter's runs allowed by his team per start in his OTHER starts that season (leave one out), min 5 starts else 'thin'
st = g.groupby(["season", "team", "sp"]).ra9.agg(["sum", "count"]).rename(columns={"sum": "sra", "count": "sn"})
g = g.join(st, on=["season", "team", "sp"])
g["sp_loo"] = np.where(g.sn >= 5, (g.sra - g.ra9) / (g.sn - 1).clip(lower=1), np.nan)
ost = st.rename(columns={"sra": "osra", "sn": "osn"})
g = g.merge(ost, left_on=["season", "opp", "opp_sp"], right_index=True, how="left")
g["osp_loo"] = np.where(g.osn >= 5, (g.osra - g.rs9) / (g.osn - 1).clip(lower=1), np.nan)


def tiers(s, k):
	r = s.rank(pct=True)
	return np.where(s.isna(), k, np.minimum((r * k).fillna(0).astype(int), k - 1))


rows = []
for (y, t), d in g.groupby(["season", "team"], sort=True):
	n = len(d)
	rec = dict(season=y, team=t, G=n, W=d.win.sum(), W9=d.win9.sum(), RS=d.rs.sum(), RA=d.ra.sum(), RS9=d.rs9.sum(), RA9=d.ra9.sum(),
		rs_dec=d.rs_dec.sum(), ra_dec=d.ra_dec.sum(), rs_ppp=d.rs_ppp.sum(), ra_ppp=d.ra_ppp.sum(), n_ext=d.extras.sum(), w_ext=(d.win[d.extras]).sum(),
		var_rs=d.rs9.var(), var_ra=d.ra9.var(), cov=np.cov(d.rs9, d.ra9)[0, 1], var_m=(d.rs9 - d.ra9).var())
	a, b = d.rs9.to_numpy(), d.ra9.to_numpy()
	rec["U"] = n * ustat(a, b)
	strata = {
		"opp3": tiers(d.oq, 3),
		"home": d.home.to_numpy().astype(int),
		"opp3home": tiers(d.oq, 3) * 2 + d.home.to_numpy(),
		"half": d.half2.to_numpy().astype(int),
		"opp3homehalf": tiers(d.oq, 3) * 4 + d.home.to_numpy() * 2 + d.half2.to_numpy(),
		"sp4": tiers(d.sp_loo, 4),
		"osp4": tiers(d.osp_loo, 4),
		"sp4osp4": tiers(d.sp_loo, 4) * 5 + tiers(d.osp_loo, 4),
		"all": (tiers(d.oq, 2) * 2 + d.home.to_numpy()) * 9 + tiers(d.sp_loo, 2) * 3 + tiers(d.osp_loo, 2),
	}
	for k, lab in strata.items():
		s = 0.0
		for v in np.unique(lab):
			m = lab == v
			if m.sum() >= 2:
				s += m.sum() * ustat(a[m], b[m])
			else:
				s += d.win9.to_numpy()[m].sum()  # singleton stratum: no expectation available, use the result (adds nothing to the step)
		rec["U_" + k] = s
	# own-starter one-way ANOVA on runs allowed (unbiased between-starter variance of the per-game mean)
	grp = d.groupby("sp").ra9.agg(["mean", "count", "var"])
	k = len(grp)
	if k > 1:
		msw = (grp["var"].fillna(0) * (grp["count"] - 1)).sum() / (n - k)
		msb = (grp["count"] * (grp["mean"] - b.mean()) ** 2).sum() / (k - 1)
		n0 = (n - (grp["count"] ** 2).sum() / n) / (k - 1)
		rec["vb_sp"] = (msb - msw) / n0
	rec["n_sp"] = k
	rows.append(rec)
T = pd.DataFrame(rows)
T["E0"] = pp(T.RS, T.RA, T.G)
T["E0b"] = pp(T.RS9, T.RA9, T.G)
T["x"] = T.E0 - T.G / 2
T["pre"] = T.season <= 2014
T.to_parquet(HERE / "scratch" / "team_season.parquet")

CHAIN = ["E0", "E0b", "U", "U_opp3home", "U_all", "W9", "W"]
ALT = ["U_opp3", "U_home", "U_half", "U_opp3homehalf", "U_sp4", "U_osp4", "U_sp4osp4"]


def slopes(d, cols):
	x = d.x.to_numpy()
	return np.array([(x * (d[c] - d.G / 2)).sum() / (x * x).sum() for c in cols])


def boot(cols):
	pre, post = T[T.pre], T[~T.pre]
	sp, so = slopes(pre, cols), slopes(post, cols)
	bs = []
	for _ in range(NB):
		a = pre.iloc[RNG.integers(0, len(pre), len(pre))]
		b = post.iloc[RNG.integers(0, len(post), len(post))]
		bs.append(np.r_[slopes(a, cols), slopes(b, cols)])
	bs = np.array(bs)
	k = len(cols)
	return sp, so, bs[:, :k], bs[:, k:]


res = {}
sp, so, bp, bo = boot(CHAIN + ALT)
ci = lambda v: [round(float(q), 4) for q in np.percentile(v, [2.5, 97.5])]
print("n pre, post:", int(T.pre.sum()), int((~T.pre).sum()))
print("\nSlope of each estimator on PythagenPat wins above .500")
for i, c in enumerate(CHAIN + ALT):
	dd = bo[:, i] - bp[:, i]
	res[c] = dict(pre=round(sp[i], 4), post=round(so[i], 4), pre_ci=ci(bp[:, i]), post_ci=ci(bo[:, i]), diff=round(so[i] - sp[i], 4), diff_ci=ci(dd))
	print(f"{c:16s} pre {sp[i]:.3f} post {so[i]:.3f}  diff {so[i]-sp[i]:+.3f} {ci(dd)}")
print("\nSteps along the chain (post-minus-pre change in slope contributed by each step)")
steps = {}
names = {"E0b": "extra-inning runs inside the formula", "U": "shape of per-game run distributions (lumpiness, one-sided game-strength mixture)",
	"U_opp3home": "opponent tier x home/away mixture", "U_all": "+ own and opposing starter tiers", "W9": "within-stratum pairing in regulation (score-dependent play, luck)", "W": "extra-inning results"}
for i in range(1, len(CHAIN)):
	a, b = i - 1, i
	d0 = (so[b] - so[a]) - (sp[b] - sp[a])
	dd = (bo[:, b] - bo[:, a]) - (bp[:, b] - bp[:, a])
	steps[CHAIN[b]] = dict(name=names[CHAIN[b]], pre=round(sp[b] - sp[a], 4), post=round(so[b] - so[a], 4), diff=round(d0, 4), ci=ci(dd))
	print(f"{CHAIN[a]:>10s} -> {CHAIN[b]:10s} pre {sp[b]-sp[a]:+.3f} post {so[b]-so[a]:+.3f} diff {d0:+.3f} {ci(dd)}  {names[CHAIN[b]]}")
res["steps"] = steps
for c in ALT:
	i = (CHAIN + ALT).index(c)
	d0 = (so[i] - so[2]) - (sp[i] - sp[2])
	dd = (bo[:, i] - bo[:, 2]) - (bp[:, i] - bp[:, 2])
	print(f"   alt U -> {c:16s} pre {sp[i]-sp[2]:+.3f} post {so[i]-so[2]:+.3f} diff {d0:+.4f} {ci(dd)}")
	res["alt_" + c] = dict(pre=round(sp[i] - sp[2], 4), post=round(so[i] - so[2], 4), diff=round(d0, 4), ci=ci(dd))

# ---- variance budget of game margins (regulation runs), era means over team-seasons
T["rpg9"] = (T.RS9 + T.RA9) / T.G
vb = T.groupby("pre")[["rpg9", "var_rs", "var_ra", "cov", "var_m", "vb_sp", "n_sp"]].mean().rename(index={True: "1998-2014", False: "2015-2025"})
vb["sd_m"] = np.sqrt(vb.var_m)
vb["pp_rpw"] = 2 * vb.rpg9 ** (1 - 0.287)
print("\nVariance budget (means over team-seasons, regulation runs)\n", vb.round(3).T)
res["variance_budget"] = vb.round(4).to_dict()

# ---- exponent drift: best-fit multiplier on the PythagenPat exponent, real wins, by era and by 5-year block; and wins-free (fit to U)
def bestmult(d, target):
	grid = np.arange(0.80, 1.201, 0.0025)
	sse = [((pp(d.RS, d.RA, d.G, m) - d[target]) ** 2).sum() for m in grid]
	return float(grid[int(np.argmin(sse))])
print("\nBest multiplier on the PythagenPat exponent: vs real wins | vs wins-free U (regulation runs)")
ex = {}
for lab, d in [("1998-2014", T[T.pre]), ("2015-2025", T[~T.pre]), ("1998-2003", T[T.season <= 2003]), ("2004-2009", T[T.season.between(2004, 2009)]), ("2010-2014", T[T.season.between(2010, 2014)]),
	("2015-2019", T[T.season.between(2015, 2019)]), ("2021-2025", T[T.season >= 2021])]:
	d9 = d.assign(RS=d.RS9, RA=d.RA9)
	ex[lab] = dict(real=bestmult(d, "W"), wins_free=bestmult(d9, "U"), real9=bestmult(d9, "W9"))
	print(f"  {lab}: real {ex[lab]['real']:.3f}  wins-free U {ex[lab]['wins_free']:.3f}  regulation result on regulation runs {ex[lab]['real9']:.3f}")
res["exponent_mult"] = ex

# ---- competitive imbalance: same slope restricted to matched-quality teams, and by |x| band
print("\nSlope of real wins on PythagenPat by team-quality band (|x| in wins)")
band = {}
for lo, hi in [(0, 8), (8, 16), (16, 60), (0, 12), (0, 60)]:
	o = []
	for era, d in [("pre", T[T.pre]), ("post", T[~T.pre])]:
		d = d[d.x.abs().between(lo, hi)]
		o += [len(d), slopes(d, ["W"])[0], slopes(d, ["U"])[0]]
	band[f"{lo}-{hi}"] = [round(float(v), 3) for v in o]
	print(f"  |x| {lo:2d}-{hi:2d}: pre n={o[0]} real {o[1]:.3f} U {o[2]:.3f} | post n={o[3]} real {o[4]:.3f} U {o[5]:.3f}")
res["bands"] = band
print("SD of x: pre", round(T[T.pre].x.std(), 2), "post", round(T[~T.pre].x.std(), 2))

# ---- garbage time and position players pitching: PythagenPat on trimmed runs, exponent multiplier fitted <=2014
print("\nTrimmed-run PythagenPat (multiplier fitted on 1998-2014 only): slope of real wins on it")
tr = {}
for lab, rs, ra in [("all runs", T.RS, T.RA), ("minus runs off position players", T.RS - T.rs_ppp, T.RA - T.ra_ppp), ("minus decided-state runs (WE>=.95/<=.05)", T.RS - T.rs_dec, T.RA - T.ra_dec), ("regulation runs", T.RS9, T.RA9)]:
	d = T.assign(RS=rs, RA=ra)
	m = bestmult(d[d.pre], "W")
	e = pp(d.RS, d.RA, d.G, m) - d.G / 2
	w = d.W - d.G / 2
	f = lambda k: float((e[k] * w[k]).sum() / (e[k] ** 2).sum())
	bsd = []
	ip, io = np.where(d.pre)[0], np.where(~d.pre)[0]
	ev, wv = e.to_numpy(), w.to_numpy()
	for _ in range(NB):
		a, b = RNG.choice(ip, len(ip)), RNG.choice(io, len(io))
		bsd.append((ev[b] * wv[b]).sum() / (ev[b] ** 2).sum() - (ev[a] * wv[a]).sum() / (ev[a] ** 2).sum())
	tr[lab] = dict(mult=m, pre=round(f(d.pre), 4), post=round(f(~d.pre), 4), diff_ci=ci(bsd))
	print(f"  {lab:42s} mult {m:.3f} pre {f(d.pre):.3f} post {f(~d.pre):.3f} diff {f(~d.pre)-f(d.pre):+.3f} {ci(bsd)}")
res["trimmed"] = tr
# extra innings: win pct of the better team in extras
for era, d in [("pre", T[T.pre]), ("post15-19", T[T.season.between(2015, 2019)]), ("post21-25", T[T.season >= 2021])]:
	q = d.x / d.G
	sl = ((d.w_ext - d.n_ext / 2) * q).sum() / (d.n_ext * q * q).sum()
	print(f"extras {era}: games/team {d.n_ext.mean():.1f}; extra-inning win pct gained per point of PythagenPat pct: {sl:.3f}")
	res["extras_" + era] = round(float(sl), 3)
json.dump(res, open(HERE / "results" / "drift.json", "w"), indent=1, default=float)
