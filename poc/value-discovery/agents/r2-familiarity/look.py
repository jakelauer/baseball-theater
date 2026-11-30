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
from fe import codes, demean, dummies, ols_pre  # noqa: E402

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


def fe_sets(d, kind):
	ps = codes(d["pitcher"], d["season"])
	if kind == "opp":
		return ps, [ps, codes(d["batteam"], d["season"]), codes(d["site"], d["season"])]
	if kind == "pair":  # pitching club x batting club x season x home side: absorbs the rivalry and (nearly) the park
		return ps, [ps, codes(d["pitteam"], d["batteam"], d["season"], d["home_bat"])]
	return ps, [ps, codes(d["batteam"], d["season"])]


class Swept:
	"""All columns a period needs, demeaned once per fixed-effect design, then sliced per model."""

	def __init__(self, cols: dict, fes, cluster):
		self.names = list(cols)
		self.M = demean(np.column_stack([np.asarray(v, float) for v in cols.values()]), fes)
		self.cl = cluster

	def fit(self, y, xs):
		ix = [self.names.index(x) for x in xs]
		r, _ = ols_pre(self.M[:, self.names.index(y)], self.M[:, ix], self.cl, xs)
		return r


rows = []


def rec(model, period, r, keys, y="dre", n=None):
	for k in keys:
		b, s = r[k]
		rows.append(dict(model=model, period=period, outcome=y, term=k, beta=b, se=s, lo=b - 1.96 * s, hi=b + 1.96 * s, n=n))
		print(f"  {model:28s} {period:9s} {y:4s} {k:18s} {b:+.5f} ({b - 1.96 * s:+.5f}, {b + 1.96 * s:+.5f})", flush=True)


periods = {"1998-2014": P["season"] <= 2014, "2015-2025": P["season"] >= 2015}
A2_ONLY = "--a2" in sys.argv
want = [a for a in sys.argv[1:] if not a.startswith("--")] or list(periods)
periods = {k: v for k, v in periods.items() if k in want}
for per, m in periods.items():
	d = P[m].reset_index(drop=True)
	n = len(d)
	print(per, "PAs", n, "starts", d.groupby(["gid", "pitcher"]).ngroups, flush=True)
	C, cn = controls(d)
	cols = {"dre": d["dre"], "kk": d["kk"], "bb": d["bb"], "hrr": d["hrr"], "rep": d["rep"]}
	for L in [2, 3, 4]:
		cols[f"look={L}"] = d["lk"] == L
	for g in [1, 2, 3, 4]:
		cols[f"gap={g}"] = d["dpb"] == g
	for t in range(4):
		cols[f"rep x tto{t}"] = d["rep"] * (d["ttob"] == t)
	seen = (d["prior_s"] > 0).astype(float)
	cols["rep, batter new"] = d["rep"] * (1 - seen)
	cols["rep, batter seen"] = d["rep"] * seen
	for j, c in enumerate(cn):
		cols[c] = C[:, j]
	if A2_ONLY:
		cols = {}
	ps, fes = fe_sets(d, "probe")
	if A2_ONLY:
		ps, fes = fe_sets(d, "pair")
		S = Swept({"dre": d["dre"], "rep": d["rep"], **{c: C[:, j] for j, c in enumerate(cn)}}, fes, ps)
		rec("A2 repeat, pair-season FE", per, S.fit("dre", ["rep"] + cn), ["rep"], n=n)
		pd.DataFrame(rows).to_csv(RES / f"look_models_{per}_a2.csv", index=False)
		rows.clear()
		continue
	r0 = Swept({"dre": d["dre"], "rep": d["rep"]}, fes, ps).fit("dre", ["rep"])
	rec("A0 probe (p-s, opp-s FE)", per, r0, ["rep"], n=n)
	ps, fes = fe_sets(d, "opp")
	S = Swept(cols, fes, ps)
	ln = ["look=2", "look=3", "look=4"]
	rec("A1 look dummies + controls", per, S.fit("dre", ln + cn), ln + ["month=9", "startbin=5", "tto=2"], n=n)
	rec("A1b repeat + controls", per, S.fit("dre", ["rep"] + cn), ["rep"], n=n)
	dn = ["gap=1", "gap=2", "gap=3", "gap=4"]
	rec("A3 by days since last look", per, S.fit("dre", dn + cn), dn, n=n)
	tn = [f"rep x tto{t}" for t in range(4)]
	rec("A4 repeat by trip", per, S.fit("dre", tn + cn), tn, n=n)
	for yv in ["kk", "bb", "hrr"]:
		rec("A5 component", per, S.fit(yv, ["rep"] + cn), ["rep"], y=yv, n=n)
	hn = ["rep, batter new", "rep, batter seen"]
	rec("A6 hitter vs club", per, S.fit("dre", hn + cn), hn, n=n)
	print("  share of repeat-look PAs where the batter had faced him before:", round(float(seen[d["rep"] == 1].mean()), 3))
	del S
	ps, fes = fe_sets(d, "pair")
	S = Swept({"dre": d["dre"], "rep": d["rep"], **{c: C[:, j] for j, c in enumerate(cn)}}, fes, ps)
	rec("A2 repeat, pair-season FE", per, S.fit("dre", ["rep"] + cn), ["rep"], n=n)
	del S, d
	pd.DataFrame(rows).to_csv(RES / f"look_models_{per}.csv", index=False)
	rows.clear()
	print("wrote", per, flush=True)
