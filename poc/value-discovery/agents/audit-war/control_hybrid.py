"""Decompose ours' margin over the two designs: team TOTALS or the split WITHIN the team?

Hybrids, per side (position players by PA, pitchers by outs), in half A:
  "<design> split, ours' totals"  = design value + (ours team total - design team total) x playing-time share
  "ours split, <design> totals"   = ours value   + (design team total - ours team total) x playing-time share
If "<design> split, ours' totals" scores like ours, the margin is about what the team total
counts, not who on the team gets it. Same splits/scoring as control_rebuild.py (own seed).
Run from worktree root: python3 -I poc/value-discovery/agents/audit-war/control_hybrid.py
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import control_rebuild as cr  # noqa: E402  (sets up poc/war imports and data paths)
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

RNG = np.random.default_rng(424242)
OURS = {"pos": "war_pos_seq", "pit": "war_pit_seq"}
DES = {"fWAR": {"pos": "war_pos_lw", "pit": "war_pit_fip"}, "rWAR": {"pos": "war_pos_lw", "pit": "war_pit_ra"}}
PT = {"pos": "pa", "pit": "outs"}


def hybrids(a: pd.DataFrame) -> pd.DataFrame:
	a = a.copy()
	key = ["season", "team"]
	for side in ("pos", "pit"):
		P = a.groupby(key)[PT[side]].transform("sum").replace(0, np.nan)
		share = (a[PT[side]] / P).fillna(0.0)
		To = a.groupby(key)[OURS[side]].transform("sum")
		for d, cols in DES.items():
			Td = a.groupby(key)[cols[side]].transform("sum")
			a[f"h_{d}split_ourstot_{side}"] = a[cols[side]] + (To - Td) * share
			a[f"h_oursplit_{d}tot_{side}"] = a[OURS[side]] + (Td - To) * share
	return a


VERS = {"ours: sequencing-neutral": ("war_pos_seq", "war_pit_seq"), "fWAR design": ("war_pos_lw", "war_pit_fip"), "rWAR design": ("war_pos_lw", "war_pit_ra")}
for d in DES:
	VERS[f"{d} design's split, ours' team totals"] = (f"h_{d}split_ourstot_pos", f"h_{d}split_ourstot_pit")
	VERS[f"ours' split, {d} design's team totals"] = (f"h_oursplit_{d}tot_pos", f"h_oursplit_{d}tot_pit")


def main(n_splits: int = 4) -> None:
	t0 = time.time()
	b = cr.assemble.Baselines()
	cr.adjust.schedule_terms(b)
	cr.adjust.toggle(b, +1)
	comp = cr.targets.components(range(1998, 2026))
	games = b.g[["season", "gid"]]
	rows = []
	for r in range(n_splits):
		pick = games.groupby("season").gid.transform(lambda s: RNG.permutation(len(s)) % 2).to_numpy()
		halves = [set(games.gid[pick == 0]), set(games.gid[pick == 1])]
		built = [hybrids(cr.assemble.build(b, h)) for h in halves]
		tg = [cr.adjust.neutral_targets(b, comp, h) for h in halves]
		for d in (0, 1):
			a, bb, t = built[d], built[1 - d], tg[1 - d]
			pt_b = bb[["season", "team", "player", "pa", "outs"]]
			cols = {}
			sc = 162 / t.g
			for name, (wp, wq) in VERS.items():
				for k in cr.GRID:
					cols[f"{name}|pos|{k}"] = cr.project(a, pt_b, wp, "pa", k).reindex(t.index) * sc
					cols[f"{name}|pit|{k}"] = cr.project(a, pt_b, wq, "outs", k).reindex(t.index) * sc
			frame = pd.concat([t[["bsr", "bsr_neutral"]], pd.DataFrame(cols)], axis=1)
			frame["split"], frame["dir"] = r, d
			rows.append(frame.reset_index())
		print("split", r, round(time.time() - t0), "s", flush=True)
	f = pd.concat(rows, ignore_index=True)
	names = list(VERS)
	train, test = (f.season <= 2014).to_numpy(), f.season.isin(cr.TEST).to_numpy()
	y = f.bsr_neutral.to_numpy()
	e = {}
	for n in names:
		best = [max((np.corrcoef(f[f"{n}|{p}|{k}"][train], y[train])[0, 1], k) for k in cr.GRID)[1] for p in ("pos", "pit")]
		X = np.column_stack([np.ones(len(f)), f[f"{n}|pos|{best[0]}"], f[f"{n}|pit|{best[1]}"]])
		beta, *_ = np.linalg.lstsq(X[train], y[train], rcond=None)
		e[n] = (X @ beta - y) ** 2
	e = pd.DataFrame(e)[test].assign(season=f.season[test].to_numpy(), team=f.team[test].to_numpy()).groupby(["season", "team"]).mean()
	arr = e.to_numpy()
	idx = RNG.integers(0, len(arr), (2000, len(arr)))
	bs = pd.DataFrame(np.sqrt(arr[idx].mean(axis=1)), columns=e.columns)
	pt = np.sqrt(e.mean())
	ref = "ours: sequencing-neutral"
	out = {n: {"rmse": round(float(pt[n]), 3), "minus_ours": f"{pt[n] - pt[ref]:+.2f} ({np.percentile(bs[n] - bs[ref], 2.5):+.2f}, {np.percentile(bs[n] - bs[ref], 97.5):+.2f})"} for n in names}
	out["target"] = "neutral BaseRuns expected wins, other half; 4 splits x 2 directions; 300 test team-seasons"
	(HERE / "results" / "control_hybrid.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
