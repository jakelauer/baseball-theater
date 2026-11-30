"""Idea 4, exploratory lead (declared after f4/f4c): do defence- and offence-style rates still in outliers' table
explain the franchise part of U? Same share-removed statistic and franchise bootstrap as f4c. Writes results/f4d.json
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from lib import AG, RES, SCR, SEED, ci
from f4c_shares import share_removed

rng = np.random.default_rng(SEED + 1)
T = pd.read_parquet(SCR / "f4_team.parquet")
m = pd.read_parquet(AG / "outliers/scratch/merged_est.parquet")
sty = ["k_allowed", "bb_allowed", "hr_allowed", "gdp_allowed", "sb_allowed", "babip_allowed_rel", "runs_per_br", "d_runs_per_br"]
T = T.merge(m[["season", "team"] + sty], on=["season", "team"])
for c in sty:
	T[c] = T[c] - T.groupby("season")[c].transform("mean")
out = {}
for name, cols in (("defence style (K, BB, HR, GDP, SB allowed)", sty[:5]), ("BABIP allowed and runs per baserunner, both sides", sty[5:])):
	obs = share_removed(T, cols)
	bs = []
	frs = T.fr.unique()
	for _ in range(300):
		pick = rng.choice(frs, len(frs))
		bs.append(share_removed(pd.concat([T[T.fr == f].assign(fr=f"{f}_{j}") for j, f in enumerate(pick)]), cols))
	out[name] = {"share of franchise variance removed": round(float(obs), 3), "ci": ci(bs)}
(RES / "f4d.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
