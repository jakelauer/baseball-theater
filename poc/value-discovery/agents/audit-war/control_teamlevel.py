"""Negative control 1, from the prior study's own stored split file (no rebuild).

In adjust_splits.parquet, the row (split r, dir 0) holds half 1's targets and (split r, dir 1)
holds half 0's. So for each scored row, the OTHER direction's target is the same team's
half-A expected wins. A predictor built from that alone has no player attribution at all.
We score it exactly as adjust.py's score() scores the WAR versions (train 1998-2014 fit,
test 2015-2025 minus 2020, mean squared error per team-season over splits/dirs, paired
bootstrap over team-seasons).
Run from worktree root: python3 -I poc/value-discovery/agents/audit-war/control_teamlevel.py
"""
import json
import pathlib
import numpy as np
import pandas as pd

WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path(__file__).resolve().parent / "results"
OUT.mkdir(exist_ok=True)
GRID = (25, 50, 100, 200, 400, 800)
TEST = [y for y in range(2015, 2026) if y != 2020]
RNG = np.random.default_rng(20261130)

f = pd.read_parquet(WAR / "adjust_splits.parquet")
other = f[["season", "team", "split", "dir", "bsr", "bsr_neutral", "real"]].copy()
other["dir"] = 1 - other["dir"]
other = other.rename(columns={"bsr": "A_bsr", "bsr_neutral": "A_bsr_neutral", "real": "A_real"})
f = f.merge(other, on=["season", "team", "split", "dir"], how="left")
assert f.A_bsr.notna().all()
train, test = (f.season <= 2014).to_numpy(), f.season.isin(TEST).to_numpy()
out = {}
for target in ("bsr", "bsr_neutral"):
	y = f[target].to_numpy()
	preds = {}
	for n in ["ours: sequencing-neutral, schedule-adjusted", "fWAR design, schedule-adjusted", "rWAR design, schedule-adjusted", "ours: context (RE24), schedule-adjusted"]:
		best = [max((np.corrcoef(f[f"{n}|{p}|{k}"][train], y[train])[0, 1], k) for k in GRID)[1] for p in ("pos", "pit")]
		preds[n] = np.column_stack([np.ones(len(f)), f[f"{n}|pos|{best[0]}"], f[f"{n}|pit|{best[1]}"]])
	preds["CONTROL: team half-A expected wins (same kind as target), no players"] = np.column_stack([np.ones(len(f)), f["A_" + target]])
	preds["CONTROL: team half-A raw BaseRuns wins, no players"] = np.column_stack([np.ones(len(f)), f["A_bsr"]])
	preds["CONTROL: team half-A REAL wins, no players"] = np.column_stack([np.ones(len(f)), f["A_real"]])
	preds["CONTROL: constant (every team .500)"] = np.ones((len(f), 1))
	e = {}
	for n, X in preds.items():
		beta, *_ = np.linalg.lstsq(X[train], y[train], rcond=None)
		e[n] = (X @ beta - y) ** 2
	e = pd.DataFrame(e)[test].assign(season=f.season[test].to_numpy(), team=f.team[test].to_numpy()).groupby(["season", "team"]).mean()
	arr = e.to_numpy()
	idx = RNG.integers(0, len(arr), (2000, len(arr)))
	bs = pd.DataFrame(np.sqrt(arr[idx].mean(axis=1)), columns=e.columns)
	pt = np.sqrt(e.mean())
	ref = "ours: sequencing-neutral, schedule-adjusted"
	res = {}
	for n in e.columns:
		d = bs[n] - bs[ref]
		res[n] = {"rmse": round(float(pt[n]), 3), "minus_ours_seq": f"{pt[n] - pt[ref]:+.2f} ({np.percentile(d, 2.5):+.2f}, {np.percentile(d, 97.5):+.2f})"}
	res["team_seasons"] = len(arr)
	out[target] = res
(OUT / "control_teamlevel.json").write_text(json.dumps(out, indent="\t") + "\n")
print(json.dumps(out, indent=1))
