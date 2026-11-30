"""N1: the second look. Does a starter allow more runs the 2nd+ time a club sees him in a season?

Run from the worktree root after build.py:
    python3 poc/value-discovery/agents/r2-familiarity/look.py
Unit: one plate appearance (PA) against a starting pitcher. Outcome: run value of the PA (dre,
the change in run expectancy plus runs scored; positive = good for the hitter). Fixed effects
swept out: pitcher-season, opponent club-season (or pitcher-team x club-season pair), park-season.
Controls: month, the starter's n-th start of the season, days of rest, times through the order
in this game, home/away. Fit 1998-2014; replicate 2015-2025 without 2020. Writes
results/look_*.csv (our own coefficients only).
"""
import sys
import numpy as np
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fe import codes, dummies, ols_fe  # noqa: E402

HERE = Path("poc/value-discovery/agents/r2-familiarity")
RES = HERE / "results"
RES.mkdir(exist_ok=True)
COLS = ["season", "gid", "site", "batteam", "pitteam", "batter", "pitcher", "dre", "k", "walk", "hbp", "hr",
        "month", "sp", "tto", "look", "start_no", "days_prev", "days_rest", "home_bat", "ppp", "prior_s"]
P = pd.read_parquet(HERE / "scratch/pa.parquet", columns=COLS, filters=[("sp", "==", 1)])
P = P[(P["season"] != 2020) & (P["ppp"] == 0)].reset_index(drop=True)
for c in ["batter", "pitcher", "batteam", "pitteam", "site", "gid"]:
	P[c] = P[c].cat.codes.astype(np.int32)
P["bb"] = ((P["walk"] > 0) | (P["hbp"] > 0)).astype(float)
P["kk"] = (P["k"] > 0).astype(float)
P["hrr"] = (P["hr"] > 0).astype(float)
P["lk"] = P["look"].clip(upper=4).astype(int)
P["rep"] = (P["look"] >= 2).astype(float)
dp = P["days_prev"]
P["dpb"] = np.select([P["rep"] == 0, dp <= 10, dp <= 30, dp <= 60], [0, 1, 2, 3], 4)
P["snb"] = np.minimum((P["start_no"] - 1) // 5, 5).astype(int)  # starts 1-5, 6-10, ..., 26+
dr = P["days_rest"]
P["drb"] = np.select([dr.isna(), dr <= 4, dr == 5], [0, 1, 2], 3)
P["ttob"] = P["tto"].clip(upper=3).astype(int)


def controls(d):
	cols, names = [], []
	for v, lev, pre in [(d["month"], [5, 6, 7, 8, 9], "month"), (d["snb"], [1, 2, 3, 4, 5], "startbin"),
						(d["drb"], [0, 2, 3], "rest"), (d["ttob"], [1, 2, 3], "tto")]:
		m, n = dummies(v.to_numpy(), lev, pre)
		cols.append(m)
		names += n
	cols.append(d["home_bat"].to_numpy(float)[:, None])
	names.append("home_bat")
	return np.column_stack(cols), names


def fit(d, main, mnames, fe_kind="opp", y="dre"):
	C, cn = controls(d)
	X = np.column_stack([main, C])
	ps = codes(d["pitcher"], d["season"])
	if fe_kind == "opp":
		fes = [ps, codes(d["batteam"], d["season"]), codes(d["site"], d["season"])]
	elif fe_kind == "pair":
		fes = [ps, codes(d["pitteam"], d["batteam"], d["season"]), codes(d["site"], d["season"])]
	else:
		fes = [ps]
	r, _ = ols_fe(d[y].to_numpy(float), X, fes, ps, mnames + cn)
	return r


rows = []


def rec(model, period, r, keys, y="dre", n=None):
	for k in keys:
		b, s = r[k]
		rows.append(dict(model=model, period=period, outcome=y, term=k, beta=b, se=s, lo=b - 1.96 * s, hi=b + 1.96 * s, n=n))
		print(f"  {model:28s} {period:9s} {y:4s} {k:18s} {b:+.5f} ({b - 1.96 * s:+.5f}, {b + 1.96 * s:+.5f})", flush=True)


periods = {"1998-2014": P["season"] <= 2014, "2015-2025": P["season"] >= 2015}
for per, m in periods.items():
	d = P[m].reset_index(drop=True)
	n = len(d)
	print(per, "PAs", n, "starts", d.groupby(["gid", "pitcher"]).ngroups, flush=True)
	# A0: raw probe replica (pitcher-season FE only, no controls)
	ps = codes(d["pitcher"], d["season"])
	r0, _ = ols_fe(d["dre"].to_numpy(float), d[["rep"]].to_numpy(float), [ps, codes(d["batteam"], d["season"])], ps, ["rep"])
	rec("A0 probe (p-s, opp-s FE)", per, r0, ["rep"], n=n)
	# A1: full controls, look dummies
	L, ln = dummies(d["lk"].to_numpy(), [2, 3, 4], "look")
	r1 = fit(d, L, ln)
	rec("A1 look dummies + controls", per, r1, ln + ["month=9", "startbin=5", "tto=2"], n=n)
	r1b = fit(d, d[["rep"]].to_numpy(float), ["rep"])
	rec("A1b repeat + controls", per, r1b, ["rep"], n=n)
	# A2: pair-season FE (division/rival structure absorbed)
	r2 = fit(d, d[["rep"]].to_numpy(float), ["rep"], fe_kind="pair")
	rec("A2 repeat, pair-season FE", per, r2, ["rep"], n=n)
	# A3: days since the previous meeting
	D, dn = dummies(d["dpb"].to_numpy(), [1, 2, 3, 4], "gap")
	r3 = fit(d, D, dn)
	rec("A3 by days since last look", per, r3, dn, n=n)
	# A4: by trip through the order (is it there on the first trip?)
	T = np.column_stack([d["rep"] * (d["ttob"] == t) for t in range(4)]).astype(float)
	tn = [f"rep x tto{t}" for t in range(4)]
	r4 = fit(d, T, tn)
	rec("A4 repeat by trip", per, r4, tn, n=n)
	# A5: components
	for yv in ["kk", "bb", "hrr"]:
		r5 = fit(d, d[["rep"]].to_numpy(float), ["rep"], y=yv)
		rec("A5 component", per, r5, ["rep"], y=yv, n=n)
	# A6: hitters vs club: within repeat looks, did this batter face him earlier this season?
	seen = (d["prior_s"] > 0).astype(float)
	H = np.column_stack([d["rep"] * (1 - seen), d["rep"] * seen])
	r6 = fit(d, H, ["rep, batter new", "rep, batter seen"])
	rec("A6 hitter vs club", per, r6, ["rep, batter new", "rep, batter seen"], n=n)
	print("  share of repeat-look PAs where the batter had faced him before:", round(float(seen[d["rep"] == 1].mean()), 3))
	del d

pd.DataFrame(rows).to_csv(RES / "look_models.csv", index=False)
print("wrote", RES / "look_models.csv")
