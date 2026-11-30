"""Adversarial check of r3-test-fit's exploratory lead: "defence style removes 43% (16, 94) of the franchise piece of U".
Independent code (own variance-components estimator). Inputs read-only: r3-test-fit/scratch/f4_team.parquet (U, franchise),
outliers/scratch/merged_est.parquet (style rates). Run from the worktree root:
  nice -n 19 python3 poc/value-discovery/agents/adv-r3tests/fit_style_null.py
Nulls: (a) franchise-permutation: each franchise gets another franchise's whole style series (keeps persistence,
cross-correlation and season alignment, breaks any link to U); (b) within-franchise year shuffle (keeps franchise means).
Also the held-out version: slope fitted 1998-2014, franchise share measured on 2015-2025 rows only."""
import json, pathlib
import numpy as np, pandas as pd

AG = pathlib.Path("poc/value-discovery/agents")
OUT = AG / "adv-r3tests" / "results"; OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(20261130)
T = pd.read_parquet(AG / "r3-test-fit/scratch/f4_team.parquet", columns=["season", "team", "fr", "U"])
m = pd.read_parquet(AG / "outliers/scratch/merged_est.parquet")
STY = ["k_allowed", "bb_allowed", "hr_allowed", "gdp_allowed", "sb_allowed"]
T = T.merge(m[["season", "team"] + STY], on=["season", "team"]).sort_values(["fr", "season"]).reset_index(drop=True)
for c in STY:
	T[c] = T[c] - T.groupby("season")[c].transform("mean")


def between_var(u, fr):
	"""One-way random-effects variance of the franchise component (ANOVA moments, unbalanced form)."""
	d = pd.DataFrame({"u": u, "f": fr})
	g = d.groupby("f").u
	n = g.size().to_numpy(float); mu = g.mean().to_numpy(); v = g.var(ddof=1).to_numpy()
	N, k = n.sum(), len(n)
	sw = ((n - 1) * v).sum() / (N - k)
	gm = (n * mu).sum() / N
	sb = (n * (mu - gm) ** 2).sum() / (k - 1)
	n0 = (N - (n ** 2).sum() / N) / (k - 1)
	return (sb - sw) / n0


def share(df, X, fitmask, evalmask):
	A = np.column_stack([np.ones(len(df)), X])
	b = np.linalg.lstsq(A[fitmask], df.U.to_numpy()[fitmask], rcond=None)[0]
	adj = df.U.to_numpy() - X @ b[1:]
	e = evalmask
	t0 = between_var(df.U.to_numpy()[e], df.fr.to_numpy()[e])
	return 1 - between_var(adj[e], df.fr.to_numpy()[e]) / t0


X = T[STY].fillna(0).to_numpy(float)
fit = (T.season <= 2014).to_numpy(); allm = np.ones(len(T), bool); test = ((T.season >= 2015) & (T.season != 2020)).to_numpy()
res = {"n_team_seasons": int(len(T)), "n_franchises": int(T.fr.nunique()),
	"tau2_U_all": round(float(between_var(T.U, T.fr)), 4),
	"share removed, slope fit 1998-2014, franchise share over all seasons (their statistic)": round(float(share(T, X, fit, allm)), 3),
	"share removed, slope fit 1998-2014, franchise share on 2015-2025 ex 2020 only": round(float(share(T, X, fit, test)), 3),
	"tau2_U_test_only": round(float(between_var(T.U[test], T.fr[test])), 4)}
frs = T.fr.unique(); idx_by = {f: np.flatnonzero(T.fr.to_numpy() == f) for f in frs}
seasons_by = {f: T.season.to_numpy()[idx_by[f]] for f in frs}
# (a) franchise permutation, aligned by season (all franchises cover the same seasons; check)
same_cov = all(np.array_equal(seasons_by[f], seasons_by[frs[0]]) for f in frs)
null_a, null_a_test = [], []
for _ in range(2000):
	p = rng.permutation(frs)
	Xp = np.empty_like(X)
	for f, g in zip(frs, p):
		Xp[idx_by[f]] = X[idx_by[g]]
	null_a.append(share(T, Xp, fit, allm)); null_a_test.append(share(T, Xp, fit, test))
null_b = []
for _ in range(1000):
	Xp = np.empty_like(X)
	for f in frs:
		ii = idx_by[f]; Xp[ii] = X[rng.permutation(ii)]
	null_b.append(share(T, Xp, fit, allm))
q = lambda a: [round(float(np.percentile(a, x)), 3) for x in (50, 90, 95, 99)]
obs = res["share removed, slope fit 1998-2014, franchise share over all seasons (their statistic)"]
obs_t = res["share removed, slope fit 1998-2014, franchise share on 2015-2025 ex 2020 only"]
res["franchise coverage identical"] = bool(same_cov)
res["null (a) franchise-permuted style: median, p90, p95, p99"] = q(null_a)
res["null (a) p-value of observed"] = round(float(np.mean(np.array(null_a) >= obs)), 4)
res["null (a), held-out statistic: median, p90, p95, p99"] = q(null_a_test)
res["null (a) held-out p-value"] = round(float(np.mean(np.array(null_a_test) >= obs_t)), 4)
res["null (b) years shuffled within franchise: median, p90, p95"] = q(null_b)[:3]
res["null (b) share of draws >= observed"] = round(float(np.mean(np.array(null_b) >= obs)), 4)
# one variable at a time (which carries it)
res["one at a time (all-season statistic)"] = {c: round(float(share(T, X[:, [i]], fit, allm)), 3) for i, c in enumerate(STY)}
(OUT / "fit_style_null.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
