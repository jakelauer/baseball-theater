"""Stint audit, part 2: the other-half tests (REPORT 4.3 and 4.4) with the half-A rate kept
inside the team stint.

In poc/war/attribution.py `project()` a player's half-A rate is his WAR over his half-A
playing time summed over ALL his teams that season (grouped by season, player), then
multiplied by his half-B playing time for each team (per stint). For a traded player the
rate applied to his team-B games therefore includes what he did for team A: a rate carried
over across teams, which the owner's rule allows only when labelled as such.

This script re-runs the test on the same random splits two ways:
  pooled   the original: rate by (season, player)
  stint    rate by (season, team, player): only games with the team being scored
and reports old vs new errors and paired differences. Everything else (ballast grid,
training fit on 1998-2014, scoring on 2015-2025 ex 2020, neutral target) is copied from
poc/war/adjust.py and attribution.py, which are imported, not edited.

Run from the worktree root:  python3 -I poc/value-discovery/agents/stint-audit/stint_split_rerun.py [n_splits]
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[4]
WAR = ROOT / "poc" / "war"
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(WAR))

import assemble  # noqa: E402
import targets  # noqa: E402

assemble.DATA = WARDATA
targets.DATA = WARDATA
import adjust  # noqa: E402
import attribution  # noqa: E402

GRID, TEST, TRAIN_END = attribution.GRID, attribution.TEST, assemble.TRAIN_END
RNG = np.random.default_rng(20261130)
VERSIONS = {
	"fWAR design": ("war_pos_lw", "war_pit_fip"),
	"rWAR design": ("war_pos_lw", "war_pit_ra"),
	"ours: sequencing-neutral": ("war_pos_seq", "war_pit_seq"),
	"ours: context (RE24)": ("war_pos_ctx", "war_pit_ctx"),
	"alt: seq-neutral, nobody credited for baserunning": ("war_pos_seq_nobr", "war_pit_seq"),
	"alt: seq-neutral, fielders get nothing": ("war_pos_seq_nofld", "war_pit_seq_nodef"),
	"alt: neutral batting with seq-neutral pitching": ("war_pos_lw", "war_pit_seq"),
}


def project_stint(a: pd.DataFrame, pt_b: pd.DataFrame, war: str, pt: str, k: float) -> pd.Series:
	"""As attribution.project, but the rate comes only from half-A games with the same team."""
	g = a.groupby(["season", "team", "player"])
	rate = (g[war].sum() / (g[pt].sum() + k)).rename("rate")
	x = pt_b.join(rate, on=["season", "team", "player"])
	x["proj"] = x[pt] * x.rate.fillna(0.0)
	return x.groupby(["season", "team"]).proj.sum()


def run(n_splits: int) -> pd.DataFrame:
	b = assemble.Baselines()
	sched = adjust.schedule_terms(b)
	comp = targets.components(range(1998, 2026))
	games = b.g[["season", "gid"]]
	rows = []
	for r in range(n_splits):
		t0 = time.time()
		pick = games.groupby("season").gid.transform(lambda s: RNG.permutation(len(s)) % 2).to_numpy()
		halves = [set(games.gid[pick == 0]), set(games.gid[pick == 1])]
		plain = [assemble.build(b, h) for h in halves]
		adjust.toggle(b, +1)
		adj = [assemble.build(b, h) for h in halves]
		adjust.toggle(b, -1)
		tg = [adjust.neutral_targets(b, comp, h) for h in halves]
		for d in (0, 1):
			t = tg[1 - d]
			pt_b = plain[1 - d][["season", "team", "player", "pa", "outs"]]
			frame = t[["bsr", "bsr_neutral"]].copy()
			sc = 162 / t.g
			for tag, src in (("raw", plain[d]), ("sched", adj[d])):
				for name, (wp, wq) in VERSIONS.items():
					for mode, fn in (("pooled", attribution.project), ("stint", project_stint)):
						for k in GRID:
							frame[f"{name}|{tag}|{mode}|pos|{k}"] = fn(src, pt_b, wp, "pa", k).reindex(t.index) * sc
							frame[f"{name}|{tag}|{mode}|pit|{k}"] = fn(src, pt_b, wq, "outs", k).reindex(t.index) * sc
			frame["split"], frame["dir"] = r, d
			rows.append(frame.reset_index())
		print("split", r, "%.0fs" % (time.time() - t0), flush=True)
	return pd.DataFrame(), pd.concat(rows, ignore_index=True), sched


def score(f: pd.DataFrame) -> pd.DataFrame:
	"""Same fit as adjust.score: per version, ballast by best training correlation, then an
	intercept and two slopes fitted on training seasons; RMSE on held-out team-seasons
	(averaged over splits and directions first); paired bootstrap over team-seasons."""
	train, test = (f.season <= TRAIN_END).to_numpy(), f.season.isin(TEST).to_numpy()
	out = []
	for tag, target in (("raw", "bsr"), ("sched", "bsr_neutral")):
		y = f[target].to_numpy()
		e = {}
		for name in VERSIONS:
			for mode in ("pooled", "stint"):
				n = f"{name}|{tag}|{mode}"
				best = [max((np.corrcoef(f[f"{n}|{part}|{k}"][train], y[train])[0, 1], k) for k in GRID)[1] for part in ("pos", "pit")]
				X = np.column_stack([np.ones(len(f)), f[f"{n}|pos|{best[0]}"], f[f"{n}|pit|{best[1]}"]])
				beta, *_ = np.linalg.lstsq(X[train], y[train], rcond=None)
				e[(name, mode)] = (X @ beta - y) ** 2
		e = pd.DataFrame(e)[test].assign(season=f.season[test].to_numpy(), team=f.team[test].to_numpy()).groupby(["season", "team"]).mean()
		arr = e.to_numpy()
		idx = RNG.integers(0, len(arr), (2000, len(arr)))
		bs = pd.DataFrame(np.sqrt(arr[idx].mean(axis=1)), columns=e.columns)
		pt = np.sqrt(e.mean())
		ci = lambda d: f"({np.percentile(d, 2.5):+.2f}, {np.percentile(d, 97.5):+.2f})"
		for name in VERSIONS:
			row = {"target": "neutral BaseRuns, schedule-adjusted WAR" if tag == "sched" else "raw BaseRuns, no schedule adjustment", "version": name,
				"rmse_pooled_rate (original)": round(float(pt[(name, "pooled")]), 3), "rmse_stint_rate": round(float(pt[(name, "stint")]), 3),
				"stint_minus_pooled": f"{pt[(name, 'stint')] - pt[(name, 'pooled')]:+.3f} {ci(bs[(name, 'stint')] - bs[(name, 'pooled')])}"}
			for ref in ("fWAR design", "rWAR design", "ours: sequencing-neutral"):
				if ref == name:
					continue
				for mode in ("pooled", "stint"):
					row[f"{mode}: vs {ref}"] = f"{pt[(name, mode)] - pt[(ref, mode)]:+.2f} {ci(bs[(name, mode)] - bs[(ref, mode)])}"
			out.append(row)
		out[-1]["team_seasons"] = len(arr)
	return pd.DataFrame(out)


if __name__ == "__main__":
	n = int(sys.argv[1]) if len(sys.argv) > 1 else 4
	scratch = HERE / "scratch" / "stint_splits.parquet"
	if "score" not in sys.argv:
		_, f, sched = run(n)
		scratch.parent.mkdir(exist_ok=True)
		f.to_parquet(scratch, index=False)
	f = pd.read_parquet(scratch)
	tab = score(f)
	(HERE / "results").mkdir(exist_ok=True)
	tab.to_csv(HERE / "results" / "stint_split_rerun.csv", index=False)
	pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
	print(tab.to_string())
	print(json.dumps({"splits": n, "team_seasons_scored": int(f[f.season.isin(TEST)].groupby(["season", "team"]).ngroups)}))
