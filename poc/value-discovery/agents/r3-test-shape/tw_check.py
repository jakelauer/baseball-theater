"""Calibration and top-tenth check of the team game-wins measure (TW, shape.py) beside v2 and C2-style removal.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-shape/tw_check.py"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
T = pd.read_parquet(HERE / "scratch" / "team_shape.parquet")
rng = np.random.default_rng(20261130)
out = {}
for lab, m in (("1998-2014", T.season <= 2014), ("2015-2025 ex 2020", (T.season >= 2015) & (T.season != 2020))):
	x = T[m]
	row = {}
	for k in ("v2", "TW", "TL"):
		p, y = x[k].to_numpy(), x.real.to_numpy()
		s = lambda i: float(((p[i] - 81) * (y[i] - 81)).sum() / ((p[i] - 81) ** 2).sum())
		bs = [s(rng.integers(0, len(p), len(p))) for _ in range(2000)]
		top = np.argsort(p)[-len(p) // 10:]
		bot = np.argsort(p)[: len(p) // 10]
		row[k] = {"calibration slope [est, 95%]": [round(s(np.arange(len(p))), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
			"top tenth actual - pred": round(float((y[top] - p[top]).mean()), 2), "bottom tenth actual - pred": round(float((y[bot] - p[bot]).mean()), 2),
			"RMSE vs real": round(float(np.sqrt(np.mean((p - y) ** 2))), 3)}
	a, b = (x.TW - x.real).to_numpy(), (x.v2 - x.real).to_numpy()
	d = lambda i: float(np.sqrt(np.mean(a[i] ** 2)) - np.sqrt(np.mean(b[i] ** 2)))
	bs = [d(rng.integers(0, len(a), len(a))) for _ in range(2000)]
	row["TW minus v2, RMSE vs real [est, 95%]"] = [round(d(np.arange(len(a))), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
	row["corr of team ceiling (TW - TL) with v2 wins above .500"] = round(float(np.corrcoef(x.team_ceiling, x.v2)[0, 1]), 3)
	out[lab] = row
(HERE / "results" / "tw_check.json").write_text(json.dumps(out, indent="\t") + "\n")
print(json.dumps(out, indent=1))
