"""N1, batter level: does a hitter do better the more he has seen this pitcher before?

Run from the worktree root after build.py:
    python3 poc/value-discovery/agents/r2-familiarity/batter.py
Unit: one plate appearance. Outcome: dre (run value, + = hitter). Fixed effects swept out:
pitcher-season, batter-season, park-season. Controls: month, times through the order in this
game, home/away. Dose: the batter's PAs against this pitcher earlier this season, before today
(prior_s), and in earlier seasons (career minus this season; only from 2003 so five seasons of
history exist). Starters and relievers are fitted separately; for relievers, also "has this club
already seen him this season" (his k-th appearance against them). Fit 1998-2014, replicate
2015-2025 without 2020. Writes results/batter_models.csv.
"""
import sys
import numpy as np
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fe import codes, demean, dummies, ols_pre  # noqa: E402

HERE = Path("poc/value-discovery/agents/r2-familiarity")
COLS = ["season", "site", "batter", "pitcher", "dre", "month", "sp", "tto", "home_bat", "ppp", "prior_s", "prior_c", "app_look", "look"]
rows = []


def rec(model, period, r, keys, n):
	for k in keys:
		b, s = r[k]
		rows.append(dict(model=model, period=period, term=k, beta=b, se=s, lo=b - 1.96 * s, hi=b + 1.96 * s, n=n))
		print(f"  {model:34s} {period:9s} {k:16s} {b:+.5f} ({b - 1.96 * s:+.5f}, {b + 1.96 * s:+.5f})", flush=True)


for role in ["starter", "reliever"]:
	P = pd.read_parquet(HERE / "scratch/pa.parquet", columns=COLS, filters=[("sp", "==", 1 if role == "starter" else 0)])
	P = P[(P["season"] != 2020) & (P["ppp"] == 0)].reset_index(drop=True)
	for c in ["batter", "pitcher", "site"]:
		P[c] = P[c].cat.codes.astype(np.int32)
	for per, m in {"1998-2014": P["season"] <= 2014, "2015-2025": P["season"] >= 2015}.items():
		d = P[m].reset_index(drop=True)
		n = len(d)
		print(role, per, "PAs", n, flush=True)
		cols = {"dre": d["dre"].to_numpy(float)}
		ps = d["prior_s"].to_numpy()
		for lo, hi in [(1, 2), (3, 5), (6, 9), (10, 999)]:
			cols[f"seas {lo}-{hi if hi < 999 else '+'}"] = ((ps >= lo) & (ps <= hi)).astype(float)
		pc = (d["prior_c"] - d["prior_s"]).to_numpy()
		for lo, hi in [(1, 5), (6, 15), (16, 9999)]:
			cols[f"prev {lo}-{hi if hi < 9999 else '+'}"] = ((pc >= lo) & (pc <= hi)).astype(float)
		cols["club seen"] = (d["app_look"] >= 2).to_numpy(float)
		cols["club seen, bat new"] = ((d["app_look"] >= 2) & (ps == 0)).to_numpy(float)
		for v, lev, pre in [(d["month"], [5, 6, 7, 8, 9], "month"), (d["tto"].clip(upper=3), [1, 2, 3], "tto")]:
			M, nm = dummies(v.to_numpy(), lev, pre)
			for j, c in enumerate(nm):
				cols[c] = M[:, j]
		cols["home_bat"] = d["home_bat"].to_numpy(float)
		ctrl = [c for c in cols if c.startswith(("month", "tto", "home"))]
		clus = codes(d["pitcher"], d["season"])
		fes = [clus, codes(d["batter"], d["season"]), codes(d["site"], d["season"])]
		names = list(cols)
		Z = demean(np.column_stack([cols[c] for c in names]), fes)

		def fit(xs):
			r, _ = ols_pre(Z[:, 0], Z[:, [names.index(x) for x in xs]], clus, xs)
			return r
		sn = [c for c in names if c.startswith("seas")]
		rec(f"B1 {role}: this-season dose", per, fit(sn + ctrl), sn, n)
		if per == "1998-2014":
			ok = (d["season"] >= 2003).to_numpy()
			Z2 = Z  # demeaned on all rows; refit on 2003+ rows only (approximation, FE sets nested by season)
			r, _ = ols_pre(Z2[ok, 0], Z2[ok][:, [names.index(x) for x in sn + [c for c in names if c.startswith("prev")] + ctrl]], clus[ok],
						   sn + [c for c in names if c.startswith("prev")] + ctrl)
			rec(f"B2 {role}: + earlier seasons (2003+)", per, r, [c for c in names if c.startswith(("seas", "prev"))], int(ok.sum()))
		else:
			pn = [c for c in names if c.startswith("prev")]
			rec(f"B2 {role}: + earlier seasons", per, fit(sn + pn + ctrl), sn + pn, n)
		if role == "reliever":
			rec(f"B3 {role}: club has seen him", per, fit(["club seen"] + ctrl), ["club seen"], n)
			rec(f"B4 {role}: club seen, split by batter", per, fit(["club seen", "club seen, bat new"] + sn + ctrl), ["club seen", "club seen, bat new"], n)
		else:
			rec(f"B4 {role}: club seen, split by batter", per, fit(["club seen", "club seen, bat new"] + sn + ctrl), ["club seen", "club seen, bat new"], n)
		del Z, d
	del P

pd.DataFrame(rows).to_csv(HERE / "results/batter_models.csv", index=False)
print("done")
