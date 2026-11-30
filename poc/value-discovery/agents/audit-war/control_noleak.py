"""Leak-free re-run of the headline comparison: no park factors (they pool half-B games), no
schedule adjustment (it uses opponents' full seasons), raw BaseRuns target of half B.
Everything team-specific in the WAR then comes from half A only; what remains season-wide is
league-level (linear weights, RE table, league means, replacement shares), shared by all teams.
Run from worktree root: python3 -I poc/value-discovery/agents/audit-war/control_noleak.py [park]
(with "park": same seed and setup but the study's park factors kept, to isolate the park effect)
"""
from __future__ import annotations

import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import control_rebuild as cr  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

PARK = len(sys.argv) > 1 and sys.argv[1] == "park"
if not PARK:
	cr.assemble.park_factors = lambda g: (pd.Series(dtype=float, index=pd.MultiIndex.from_arrays([[], []], names=["season", "hometeam"])), set())
RNG = np.random.default_rng(777)
VERS = {"ours: sequencing-neutral": ("war_pos_seq", "war_pit_seq"), "fWAR design": ("war_pos_lw", "war_pit_fip"), "rWAR design": ("war_pos_lw", "war_pit_ra"),
	"CONTROL team-average of ours": ("war_pos_teamavg", "war_pit_teamavg")}

b = cr.assemble.Baselines()
assert PARK or float(b.pit.pf.sub(1).abs().max()) == 0.0
comp = cr.targets.components(range(1998, 2026))
games = b.g[["season", "gid"]]
rows = []
for r in range(4):
	pick = games.groupby("season").gid.transform(lambda s: RNG.permutation(len(s)) % 2).to_numpy()
	halves = [set(games.gid[pick == 0]), set(games.gid[pick == 1])]
	built = [cr.with_controls(cr.assemble.build(b, h), 0, 0, b) for h in halves]
	tg = [cr.adjust.half_targets(b, comp, h) for h in halves]
	for d in (0, 1):
		a, bb, t = built[d], built[1 - d], tg[1 - d]
		pt_b = bb[["season", "team", "player", "pa", "outs"]]
		sc = 162 / t.g
		cols = {}
		for name, (wp, wq) in VERS.items():
			for k in cr.GRID:
				cols[f"{name}|pos|{k}"] = cr.project(a, pt_b, wp, "pa", k).reindex(t.index) * sc
				cols[f"{name}|pit|{k}"] = cr.project(a, pt_b, wq, "outs", k).reindex(t.index) * sc
		frame = pd.concat([t[["bsr"]], pd.DataFrame(cols)], axis=1)
		rows.append(frame.reset_index())
	print("split", r, flush=True)
f = pd.concat(rows, ignore_index=True)
train, test = (f.season <= 2014).to_numpy(), f.season.isin(cr.TEST).to_numpy()
y = f.bsr.to_numpy()
e = {}
for n in VERS:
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
out = {n: {"rmse": round(float(pt[n]), 3), "minus_ours": f"{pt[n] - pt[ref]:+.2f} ({np.percentile(bs[n] - bs[ref], 2.5):+.2f}, {np.percentile(bs[n] - bs[ref], 97.5):+.2f})"} for n in VERS}
out["setup"] = ("WITH park factors (same seed)," if PARK else "no park,") + " no schedule, raw BaseRuns target of half B; 4 splits x 2 directions; 300 test team-seasons"
(HERE / "results" / ("control_noleak_withpark.json" if PARK else "control_noleak.json")).write_text(json.dumps(out, indent="\t") + "\n")
print(json.dumps(out, indent=1))
