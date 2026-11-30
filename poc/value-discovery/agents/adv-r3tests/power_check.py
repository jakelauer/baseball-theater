"""Power checks for the nulls of r3-test-choices (hold -> double plays; third-base coach) and r3-test-fit (K1, K2).
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/adv-r3tests/power_check.py
Part A (parametric): from each test's reported estimate and 95% interval, the standard error, then the detection rate
  of a planted effect of the size claimed (5,000 simulated estimates ~ Normal(planted, SE), two-sided 5%).
Part B (real data, K1): own team-season build of D = real runs beyond event-class linear weights (prior study's dre),
  on-base and isolated power, season-centred z-scores; plant beta * z_obp * z_iso into D and record how often a
  regression with a robust standard error detects it, resampling team-seasons (1,000 draws per size)."""
import json, pathlib
import numpy as np, pandas as pd
from scipy.stats import norm

W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path("poc/value-discovery/agents/adv-r3tests/results"); OUT.mkdir(exist_ok=True)
rng = np.random.default_rng(20261130)
res = {}


def se_from(lo, hi):
	return (hi - lo) / 3.92


def power(planted, se, n=5000):
	est = rng.normal(planted, se, n)
	return round(float(np.mean(np.abs(est / se) > 1.96)), 3)


A = {}
# hold trait -> DP per grounder, test 2015-2025: -0.025 (-0.167, +0.100); fit-era effect -0.141; proposer's quartile gap of
# 4 points of DP rate across quartiles of H (SD 0.040; top-bottom quartile means differ by ~2.54 SD = 0.10 units) -> 0.39 per unit
se = se_from(-0.167, 0.100)
A["hold->DP (test era)"] = {"SE": round(se, 4), "power at fit-era size -0.141": power(-0.141, se), "power at proposer's 4-point quartile gap (-0.39/unit)": power(-0.39, se),
	"effect detectable at 80% power (per unit H)": round(2.80 * se, 3), "same, in DP points per SD of H": round(2.80 * se * 0.040 * 100, 2)}
# coach follows-the-coach r 0.11 (-0.08, 0.31), 124 pairs; hypothesis "the repeatable club effect is the coach" => r ~ same-coach r 0.16
se = se_from(-0.08, 0.31)
sim = []
for _ in range(5000):
	x = rng.standard_normal(124); y = 0.16 * x + np.sqrt(1 - 0.16 ** 2) * rng.standard_normal(124)
	r = np.corrcoef(x, y)[0, 1]; z = np.arctanh(r) * np.sqrt(121)
	sim.append(abs(z) > 1.96)
A["third-base coach follows-the-coach"] = {"SE of r": round(se, 3), "power if the coach carries all of the same-coach repeatability (r 0.16), 124 pairs": round(float(np.mean(sim)), 3),
	"r detectable at 80% power": round(2.80 * se, 3)}
# same-coach vs coach-changed difference 0.07 (-0.09, 0.22)
se = se_from(-0.09, 0.22)
A["third-base coach: same minus changed coach year-to-year r"] = {"SE": round(se, 3), "power at 0.16 (all repeatability is the coach)": power(0.16, se)}
# K2 Statcast grounders: product +0.0026 (-0.0100, +0.0139) log-odds; team-season SD scales linearly: 0.15 runs at 0.0026
se = se_from(-0.0100, 0.0139); per = 0.15 / 0.0026
A["K2 Statcast grounders"] = {"SE (log-odds)": round(se, 5), "coefficient giving the protocol's 0.5-run team-season SD": round(0.5 / per, 4),
	"power at that size": power(0.5 / per, se), "power at 1.0 run SD": power(1.0 / per, se), "team-season SD detectable at 80% power (runs)": round(2.80 * se * per, 2)}
se = se_from(-0.0338, 0.0181); per = 0.11 / 0.0082
A["K2 Statcast fly balls"] = {"power at 0.5-run SD": power(0.5 / per, se), "SD detectable at 80% (runs)": round(2.80 * se * per, 2)}
# K2 Retrosheet grounders, runs per ball: fit -0.0010 (-0.0019,-0.0001) = 0.59 runs SD; held out -0.0007 (-0.0021, +0.0007)
per = 0.59 / 0.0010
for lab, lo, hi in (("fit", -0.0019, -0.0001), ("held out", -0.0021, 0.0007)):
	se = se_from(lo, hi)
	A[f"K2 Retrosheet grounders runs, {lab}"] = {"power at 0.5-run SD": power(0.5 / per, se), "SD detectable at 80% (runs)": round(2.80 * se * per, 2)}
# K1 their real-runs on-base x power: fit -0.57 (-2.17, +1.30), held out +0.23 (-2.21, +3.24); BaseRuns' own +0.61 / +0.43
for lab, lo, hi, br in (("fit", -2.17, 1.30, 0.61), ("held out", -2.21, 3.24, 0.43)):
	se = se_from(lo, hi)
	A[f"K1 on-base x power, {lab} (their intervals)"] = {"SE": round(se, 2), "power at BaseRuns' built-in size": power(br, se), "power at 2 runs": power(2.0, se), "detectable at 80% (runs per SD^2)": round(2.80 * se, 2)}
res["A parametric"] = A

# ---- Part B: own K1 build
fr = []
for y in range(1998, 2026):
	d = pd.read_parquet(W / "events" / f"{y}.parquet", columns=["gid", "batteam", "pa", "single", "double", "triple", "hr", "walk", "iw", "hbp", "k", "roe", "gdp", "dre", "runs"])
	d = d[d.pa == 1]
	d["season"] = y
	d["cls"] = np.select([d.hr == 1, d.triple == 1, d.double == 1, d.single == 1, d.iw == 1, d.walk == 1, d.hbp == 1, d.roe == 1, d.k == 1, d.gdp == 1],
		["hr", "3b", "2b", "1b", "iw", "bb", "hbp", "roe", "k", "gdp"], "out")
	d["lw"] = d.groupby("cls").dre.transform("mean")
	t = d.groupby("batteam").agg(dre=("dre", "sum"), lw=("lw", "sum"), pa=("pa", "sum"), g=("gid", "nunique"), h=("single", "sum"), d2=("double", "sum"), d3=("triple", "sum"),
		hr=("hr", "sum"), bb=("walk", "sum"), hbp=("hbp", "sum")).reset_index()
	t["season"] = y
	fr.append(t)
T = pd.concat(fr, ignore_index=True)
T = T[T.season != 2020]
T["D"] = (T.dre - T.lw) * 162 / T.g
hits = T.h + T.d2 + T.d3 + T.hr
T["obp"] = (hits + T.bb + T.hbp) / T.pa
ab = T.pa - T.bb - T.hbp  # approximate at-bats (sacrifices ignored)
T["iso"] = (T.d2 + 2 * T.d3 + 3 * T.hr) / ab
for c in ("obp", "iso"):
	T["z_" + c] = T.groupby("season")[c].transform(lambda s: (s - s.mean()) / s.std())
T["z_x"] = T.z_obp * T.z_iso
T["z_x"] = T.z_x - T.groupby("season").z_x.transform("mean")


def fit(df):
	X = np.column_stack([np.ones(len(df)), df.z_obp, df.z_iso, df.z_x]); y = df.Dp.to_numpy()
	XtX = np.linalg.inv(X.T @ X); b = XtX @ X.T @ y; e = y - X @ b
	V = XtX @ (X.T * e ** 2) @ X @ XtX
	return b[3], np.sqrt(V[3, 3])


B = {"SD of D (runs per 162)": round(float(T.D.std()), 2)}
for lab, m in (("fit 1998-2014", T.season <= 2014), ("held out 2015-2025 ex 2020", T.season >= 2015)):
	g = T[m].assign(Dp=T[m].D)
	b, s = fit(g)
	row = {"team-seasons": int(len(g)), "observed coefficient (runs per SD^2)": round(float(b), 2), "robust SE": round(float(s), 2)}
	g = g.assign(D=g.D - b * g.z_x)  # a world with no interaction, then plant one
	for beta in (0.5, 1.0, 2.0, 3.0, 5.0):
		hit = 0
		for _ in range(1000):
			i = rng.integers(0, len(g), len(g)); gg = g.iloc[i]
			gg = gg.assign(Dp=gg.D + beta * gg.z_x)
			bb, ss = fit(gg)
			hit += abs((bb - 0.0) / ss) > 1.96 and np.sign(bb) == np.sign(beta)
		row[f"detection rate, planted {beta} runs per SD^2"] = round(hit / 1000, 3)
	B[lab] = row
res["B K1 planted effect, own build"] = B
(OUT / "power_check.json").write_text(json.dumps(res, indent=1))
print(json.dumps(res, indent=1))
