"""Negative controls and cheap fixes on the prior study's headline split test, rebuilt.

Uses the prior study's own code (poc/war/assemble.py, attribution.py, adjust.py) unchanged,
pointed at the read-only data, with our own seeded random game splits. For each split and
direction it scores, against half B's NEUTRAL BaseRuns expected wins (adjust.py's target):

  ours / fWAR design / rWAR design   as in adjust.py (schedule-adjusted)
  TEAMAVG    every player gets his team's half-A total of "ours", shared by playing time
             (position side by PA, pitching side by outs). No player attribution at all.
  MIRROR     each player's half-A rate reflected around his team's mean rate: the team
             total is unchanged but the best player becomes the worst. A deliberately
             WRONG attribution.
  PT-ONLY    a constant rate per PA and per out: playing time in half B and nothing else.
  ...-fixedPT the same versions with half-B playing time rescaled so every team has the
             league's PA and outs per game (removes a half-B outcome leak through PA counts).
  fWAR design, team-constrained fielding: FIP pitching, fielders get ALL of the team's
             ball-in-play residual (an upper bound on a better fielding metric).

Run from worktree root: python3 -I poc/value-discovery/agents/audit-war/control_rebuild.py [n_splits]
"""
from __future__ import annotations

import json
import pathlib
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
WT = HERE.parents[3]
sys.path.insert(0, str(WT / "poc" / "war"))
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import assemble  # noqa: E402
import targets  # noqa: E402

assemble.DATA = WAR
targets.DATA = WAR
import adjust  # noqa: E402
from attribution import GRID, TEST, project  # noqa: E402

RNG = np.random.default_rng(20261130)
OUT = HERE / "results"
OUT.mkdir(exist_ok=True)
SCR = HERE / "scratch"


def with_controls(a: pd.DataFrame, phi: float, kappa: float, b) -> pd.DataFrame:
	a = a.copy()
	key = ["season", "team"]
	for side, col, pt in (("pos", "war_pos_seq", "pa"), ("pit", "war_pit_seq", "outs")):
		T = a.groupby(key)[col].transform("sum")
		P = a.groupby(key)[pt].transform("sum").replace(0, np.nan)
		share = (a[pt] / P).fillna(0.0)
		a[f"war_{side}_teamavg"] = T * share
		a[f"war_{side}_mirror"] = 2 * T * share - a[col]
	a["war_pos_ptonly"] = a.pa * 0.01
	a["war_pit_ptonly"] = a.outs * 0.01
	# fWAR design with fielders taking the whole team ball-in-play residual (phi = 1, team-constrained)
	rpw = a.season.map(b.rpw)
	slack = (a.t_res - a.t_tz) * a.bip_on_range / a.t_bipon.replace(0, np.nan)
	fld_all = a.tz_adj + slack.fillna(0.0) + a.cat_raa
	a["war_pos_lw_teamfld"] = (a.off_lw + fld_all + a.posadj) / rpw + a.rep_pos
	return a


VERS = {
	"ours: sequencing-neutral": ("war_pos_seq", "war_pit_seq"),
	"fWAR design": ("war_pos_lw", "war_pit_fip"),
	"rWAR design": ("war_pos_lw", "war_pit_ra"),
	"CONTROL team-average of ours": ("war_pos_teamavg", "war_pit_teamavg"),
	"CONTROL mirrored (wrong) attribution of ours": ("war_pos_mirror", "war_pit_mirror"),
	"CONTROL playing time only": ("war_pos_ptonly", "war_pit_ptonly"),
	"fWAR design, team-constrained fielding": ("war_pos_lw_teamfld", "war_pit_fip"),
}


def run(n_splits: int) -> None:
	t0 = time.time()
	b = assemble.Baselines()
	print("baselines", round(time.time() - t0), "s", flush=True)
	adjust.schedule_terms(b)
	adjust.toggle(b, +1)
	comp = targets.components(range(1998, 2026))
	phi, kappa = assemble.load_phi(), assemble.load_kappa()
	games = b.g[["season", "gid"]]
	gpt = b.g.assign(n=1)
	rows, diag = [], []
	for r in range(n_splits):
		pick = games.groupby("season").gid.transform(lambda s: RNG.permutation(len(s)) % 2).to_numpy()
		halves = [set(games.gid[pick == 0]), set(games.gid[pick == 1])]
		built = [with_controls(assemble.build(b, h), phi, kappa, b) for h in halves]
		tg = [adjust.neutral_targets(b, comp, h) for h in halves]
		for d in (0, 1):
			a, bb, t = built[d], built[1 - d], tg[1 - d]
			# diagnostic: how much of the team ball-in-play residual does the plays-made rating capture (half A)
			tm = a.groupby(["season", "team"])[["t_res", "t_tz"]].first()
			diag.append(tm.assign(split=r, dir=d).reset_index())
			pt_b = bb[["season", "team", "player", "pa", "outs"]].copy()
			# fixed playing time: rescale each team's half-B PA and outs to the league per-game rate
			tpa = pt_b.groupby(["season", "team"])[["pa", "outs"]].transform("sum")
			g_b = t.g.reindex(pd.MultiIndex.from_frame(pt_b[["season", "team"]])).to_numpy()
			lg = pt_b.groupby("season")[["pa", "outs"]].sum().div(t.g.groupby("season").sum(), axis=0)
			pt_fx = pt_b.copy()
			for c in ("pa", "outs"):
				pt_fx[c] = pt_b[c] / tpa[c] * g_b * pt_b.season.map(lg[c]).to_numpy()
			frame = t[["bsr", "bsr_neutral"]].copy()
			sc = 162 / t.g
			for tag, ptt in (("", pt_b), (" [fixed PT]", pt_fx)):
				for name, (wp, wq) in VERS.items():
					for k in GRID:
						frame[f"{name}{tag}|pos|{k}"] = project(a, ptt, wp, "pa", k).reindex(t.index) * sc
						frame[f"{name}{tag}|pit|{k}"] = project(a, ptt, wq, "outs", k).reindex(t.index) * sc
			frame["split"], frame["dir"] = r, d
			rows.append(frame.reset_index())
		print("split", r, round(time.time() - t0), "s", flush=True)
	pd.concat(rows, ignore_index=True).to_parquet(SCR / "control_splits.parquet", index=False)
	pd.concat(diag, ignore_index=True).to_parquet(SCR / "control_diag.parquet", index=False)


def score() -> None:
	f = pd.read_parquet(SCR / "control_splits.parquet")
	names = sorted({c.split("|")[0] for c in f.columns if "|" in c})
	train, test = (f.season <= 2014).to_numpy(), f.season.isin(TEST).to_numpy()
	out = {}
	for target in ("bsr_neutral", "bsr"):
		y = f[target].to_numpy()
		e, settings = {}, {}
		for n in names:
			best = [max((np.corrcoef(f[f"{n}|{p}|{k}"][train], y[train])[0, 1], k) for k in GRID)[1] for p in ("pos", "pit")]
			X = np.column_stack([np.ones(len(f)), f[f"{n}|pos|{best[0]}"], f[f"{n}|pit|{best[1]}"]])
			beta, *_ = np.linalg.lstsq(X[train], y[train], rcond=None)
			e[n] = (X @ beta - y) ** 2
			settings[n] = {"ballast": best, "beta": [round(float(v), 3) for v in beta]}
		e = pd.DataFrame(e)[test].assign(season=f.season[test].to_numpy(), team=f.team[test].to_numpy()).groupby(["season", "team"]).mean()
		arr = e.to_numpy()
		idx = RNG.integers(0, len(arr), (2000, len(arr)))
		bs = pd.DataFrame(np.sqrt(arr[idx].mean(axis=1)), columns=e.columns)
		# season-cluster bootstrap (10 test seasons) as a cruder, more conservative check
		seasons = e.index.get_level_values("season").to_numpy()
		us = np.unique(seasons)
		cl = []
		for _ in range(2000):
			pick = RNG.choice(us, len(us))
			m = np.concatenate([np.flatnonzero(seasons == s) for s in pick])
			cl.append(np.sqrt(arr[m].mean(axis=0)))
		cl = pd.DataFrame(cl, columns=e.columns)
		pt = np.sqrt(e.mean())
		res = {}
		for n in names:
			ref = "ours: sequencing-neutral" + (" [fixed PT]" if "[fixed PT]" in n else "")
			d1, d2 = bs[n] - bs[ref], cl[n] - cl[ref]
			res[n] = {"rmse": round(float(pt[n]), 3),
				"minus_ours_same_PT": f"{pt[n] - pt[ref]:+.2f} (team-season boot {np.percentile(d1, 2.5):+.2f}, {np.percentile(d1, 97.5):+.2f}; season boot {np.percentile(d2, 2.5):+.2f}, {np.percentile(d2, 97.5):+.2f})",
				"fit": settings[n]}
		res["team_seasons"] = len(arr)
		out[target] = res
	dg = pd.read_parquet(SCR / "control_diag.parquet")
	out["diag: corr(team plays-made rating, team ball-in-play residual), half seasons"] = round(float(np.corrcoef(dg.t_tz, dg.t_res)[0, 1]), 3)
	out["diag: slope of residual on rating"] = round(float(np.polyfit(dg.t_tz, dg.t_res, 1)[0]), 3)
	(OUT / "control_rebuild.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps({k: (v if not isinstance(v, dict) else {n: (x["rmse"], x["minus_ours_same_PT"]) if isinstance(x, dict) else x for n, x in v.items()}) for k, v in out.items()}, indent=1))


if __name__ == "__main__":
	if len(sys.argv) < 2 or sys.argv[1] != "score":
		run(int(sys.argv[1]) if len(sys.argv) > 1 else 4)
	score()
