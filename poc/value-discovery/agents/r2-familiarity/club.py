"""N1: is it the hitters' own familiarity, or the club's scouting? And blowout exposure per hitter.

Run from the worktree root after build.py:
    python3 poc/value-discovery/agents/r2-familiarity/club.py
Test 1: only PAs where THIS batter has never faced this pitcher this season (prior_s = 0). Among
them, does it matter whether his CLUB has already seen the pitcher this season (a team-mate's
earlier meeting: scouting, video, dugout talk)? Fixed effects: pitcher-season, batter-season,
park-season; controls month, times through the order, home/away. Starters and relievers apart.
Test 2: exposure of regular hitters (400+ PA) to PAs at a margin of 6+ runs, in runs, using the
blowout coefficient from ppp.py's 1998-2014 fit. Writes results/club_models.csv.
"""
import sys
import numpy as np
import pandas as pd
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from fe import codes, demean, dummies, ols_pre  # noqa: E402

HERE = Path("poc/value-discovery/agents/r2-familiarity")
COLS = ["season", "site", "batter", "pitcher", "dre", "month", "sp", "tto", "home_bat", "ppp", "prior_s", "prior_c", "app_look", "score_v", "score_h"]
P = pd.read_parquet(HERE / "scratch/pa.parquet", columns=COLS)
P = P[(P["season"] != 2020) & (P["ppp"] == 0)].reset_index(drop=True)
for c in ["batter", "pitcher", "site"]:
	P[c] = P[c].cat.codes.astype(np.int32)
rows = []
for role, spv in [("starter", 1), ("reliever", 0)]:
	for per, lo, hi in [("1998-2014", 1998, 2014), ("2015-2025", 2015, 2025)]:
		d = P[(P["sp"] == spv) & P["season"].between(lo, hi) & (P["prior_s"] == 0)].reset_index(drop=True)
		cols = [d["dre"].to_numpy(float), (d["app_look"] >= 2).to_numpy(float), ((d["prior_c"] > 0)).to_numpy(float)]
		names = ["club seen", "met in earlier seasons"]
		for v, lev, pre in [(d["month"].to_numpy(), [5, 6, 7, 8, 9], "m"), (d["tto"].clip(upper=3).to_numpy(), [1, 2, 3], "t")]:
			M, nm = dummies(v, lev, pre)
			cols.append(M)
			names += nm
		cols.append(d["home_bat"].to_numpy(float))
		names.append("home")
		cl = codes(d["pitcher"], d["season"])
		Z = demean(np.column_stack(cols), [cl, codes(d["batter"], d["season"]), codes(d["site"], d["season"])])
		r, _ = ols_pre(Z[:, 0], Z[:, 1:], cl, names)
		for k in ["club seen", "met in earlier seasons"]:
			b, s = r[k]
			rows.append(dict(role=role, period=per, term=k, beta=b, lo=b - 1.96 * s, hi=b + 1.96 * s, n=len(d), share=float(cols[1 + names.index(k)].mean())))
			print(f"{role:8s} {per} batter new this season: {k:24s} {b:+.5f} ({b - 1.96 * s:+.5f}, {b + 1.96 * s:+.5f})  n={len(d)}", flush=True)
		del Z, d
pd.DataFrame(rows).to_csv(HERE / "results/club_models.csv", index=False)

# blowout exposure (margin >= 6) per regular hitter, valued at the fit-era coefficient
B = pd.read_csv(HERE / "results/blowout_models.csv")
fit = B[B["period"] == "1998-2014"].set_index("term")["beta"]
P["mb"] = np.select([(P["score_v"] - P["score_h"]).abs() <= 2, (P["score_v"] - P["score_h"]).abs() <= 5, (P["score_v"] - P["score_h"]).abs() <= 8], [0.0, fit["margin=1"], fit["margin=2"]], fit["margin=3"])
h = P.groupby(["season", "batter"]).agg(pa=("dre", "size"), ctx=("mb", "sum")).reset_index()
h = h[h["pa"] >= 400]
h["ctx_c"] = h["ctx"] - h["pa"] * h.groupby("season")["ctx"].transform("sum") / h.groupby("season")["pa"].transform("sum")
print("\nblowout context per regular hitter (runs, centred on the season's regulars): SD", round(float(h["ctx_c"].std()), 2),
	  "min", round(float(h["ctx_c"].min()), 2), "max", round(float(h["ctx_c"].max()), 2), "n", len(h))
