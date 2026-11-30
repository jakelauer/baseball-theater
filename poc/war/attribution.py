"""The attribution tests: do a team's players' WAR add up to how good the team was?

The owner's question (2026-11-30): WAR is reflective, not predictive; it should be better
than the others at attribution, such that a group of players' WAR "predicts" their team's
record. Summing a system's WAR over the very games it was computed from is partly
arithmetic (a system that counts balls in play matches a target that counts balls in
play). So the headline test here is non-circular:

A1  Within-season split. Deal each season's games at random into two halves. Compute every
    player's WAR from half A only. Apply his rate to the playing time he had in half B,
    sum by team, and compare with how good the team was in half B -- expected wins from
    BaseRuns on half B's batting lines, PythagenPat on half B's runs, and (in aggregate
    only) half B's real wins. Then swap the halves. Repeat for several random splits.
    Half B's luck is not in the WAR, and no system shares arithmetic with the target.
    The published rWAR and fWAR cannot be recomputed on half the games, so their DESIGNS
    are represented by our replicas built from the same data (neutral batting + FIP
    pitching; neutral batting + runs allowed less team fielding).
A2  Real wins in aggregate: across all team-seasons, the slope of real wins on
    (replacement wins + summed WAR) and the error of ten-bin means, for the real rWAR and
    fWAR and for ours under different runs-per-win and scale choices.

Fitted on training seasons (1998-2014) only: the ballast that pulls a half-season rate
toward replacement level, and one intercept and two slopes per system. Scored on
2015-2025 (2020 left out). Intervals: bootstrap over team-seasons, after averaging each
team-season's squared error over splits and directions.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import predictive
import sources
from assemble import DATA, RES, TRAIN_END, Baselines, build, load_kappa, load_phi, team_table
from targets import baseruns, components

RNG = np.random.default_rng(71)
TEST = [y for y in range(2015, 2026) if y != 2020]
GRID = (25, 50, 100, 200, 400, 800)
REP = 1000 / 4860

# name -> (position-player column, pitcher column)
VERSIONS = {
	"fWAR design (neutral batting, FIP pitching, full fielding)": ("war_pos_lw", "war_pit_fip"),
	"rWAR design (neutral batting, runs allowed less team fielding)": ("war_pos_lw", "war_pit_ra"),
	"ours: sequencing-neutral": ("war_pos_seq", "war_pit_seq"),
	"ours: context (RE24)": ("war_pos_ctx", "war_pit_ctx"),
	"ours: context + reliever leverage": ("war_pos_ctx", "war_pit_lev"),
	"ours: context + half timing": ("war_pos_t50", "war_pit_t50"),
	"ours: context + full timing (WPA)": ("war_pos_t100", "war_pit_t100"),
	"ours: carry-over weighted components": ("war_pos_predA", "war_pit_predA"),
	# one-change alternatives, to test where credit belongs
	"alt: context, batter gets the whole play (runners only steals etc.)": ("war_pos_ball", "war_pit_ctx"),
	"alt: seq-neutral, nobody credited for baserunning": ("war_pos_seq_nobr", "war_pit_seq"),
	"alt: seq-neutral, fielders get nothing, pitcher keeps balls in play": ("war_pos_seq_nofld", "war_pit_seq_nodef"),
	"alt: seq-neutral, fielders get full plays-made rating": ("war_pos_seq_fullfld", "war_pit_ra_seq"),
	"alt: seq-neutral batting with FIP pitching": ("war_pos_seq", "war_pit_fip"),
	"alt: neutral batting with seq-neutral pitching": ("war_pos_lw", "war_pit_seq"),
}
PHI_ALTS = (0.0, 1.0)


def add_pred(ps: pd.DataFrame, b: Baselines) -> pd.DataFrame:
	"""Carry-over weighted version (weights fitted on training seasons, results/c3_predictive_weights.json)."""
	w = json.loads((RES / "c3_predictive_weights.json").read_text())["A"]
	ps = predictive.derive(ps, b)
	kappa, rpw = load_kappa(), ps.season.map(b.rpw)
	ps["war_pos_predA"] = kappa * (sum(x * ps[c] for c, x in w["hitters"].items()) + ps.posadj) / rpw + ps.rep_pos
	ps["war_pit_predA"] = kappa * sum(x * ps[c] for c, x in w["pitchers"].items()) / rpw + ps.rep_pit
	# pitcher who is charged the team's full plays-made fielding, sequencing-neutral
	ps["war_pit_ra_seq"] = kappa * (ps.lw_def_raa - ps.bip * (ps.t_tz / ps.t_bip.replace(0, np.nan)).fillna(0.0)) / rpw + ps.rep_pit
	return ps


def half_targets(b: Baselines, comp: pd.DataFrame, gids: set[str]) -> pd.DataFrame:
	"""Team results in a set of games, per 162: real, PythagenPat, BaseRuns."""
	g = b.g[b.g.gid.isin(gids)]
	c = comp[comp.gid.isin(gids)]
	cols = ["ab", "h", "tb", "hr", "walk", "hbp"]
	off, dfn = c.groupby(["season", "batteam"])[cols].sum(), c.groupby(["season", "pitteam"])[cols].sum()
	h = pd.DataFrame({"season": g.season, "team": g.hometeam, "w": (g.hruns > g.vruns).astype(int), "g": 1, "rs": g.hruns, "ra": g.vruns})
	v = pd.DataFrame({"season": g.season, "team": g.visteam, "w": (g.vruns > g.hruns).astype(int), "g": 1, "rs": g.vruns, "ra": g.hruns})
	t = pd.concat([h, v]).groupby(["season", "team"]).sum()
	t["bsr_rs"], t["bsr_ra"] = baseruns(off).reindex(t.index), baseruns(dfn).reindex(t.index)
	scale = t.rs.groupby("season").transform("sum") / t.bsr_rs.groupby("season").transform("sum")
	t["bsr_rs"] *= scale; t["bsr_ra"] *= scale
	pat = lambda rs, ra: 162 * rs ** (((rs + ra) / t.g) ** 0.287) / (rs ** (((rs + ra) / t.g) ** 0.287) + ra ** (((rs + ra) / t.g) ** 0.287))
	return pd.DataFrame({"real": 162 * t.w / t.g, "pyth": pat(t.rs, t.ra), "bsr": pat(t.bsr_rs, t.bsr_ra), "g": t.g})


def project(a: pd.DataFrame, pt_b: pd.DataFrame, war: str, pt: str, k: float) -> pd.Series:
	"""Team total, per 162 team games, of (half-B playing time x half-A WAR rate with k ballast)."""
	rate = (a.groupby(["season", "player"])[war].sum() / (a.groupby(["season", "player"])[pt].sum() + k)).rename("rate")
	x = pt_b.join(rate, on=["season", "player"])
	x["proj"] = x[pt] * x.rate.fillna(0.0)
	return x.groupby(["season", "team"]).proj.sum()


def a1(b: Baselines, n_splits: int) -> None:
	comp = components(range(1998, 2026))
	rows = []
	games = b.g[["season", "gid"]]
	for r in range(n_splits):
		pick = games.groupby("season").gid.transform(lambda s: RNG.permutation(len(s)) % 2).to_numpy()
		halves = [set(games.gid[pick == 0]), set(games.gid[pick == 1])]
		built = [add_pred(build(b, h), b) for h in halves]
		alts = {phi: [build(b, h, phi=phi) for h in halves] for phi in PHI_ALTS} if r < 3 else {}
		tg = [half_targets(b, comp, h) for h in halves]
		for d in (0, 1):
			a, bb, t = built[d], built[1 - d], tg[1 - d]
			pt_b = bb[["season", "team", "player", "pa", "outs"]]
			scale = (162 / t.g)
			out = {"split": r, "dir": d}
			frame = t[["real", "pyth", "bsr"]].copy()
			for name, (wp, wq) in VERSIONS.items():
				for k in GRID:
					frame[f"{name}|pos|{k}"] = project(a, pt_b, wp, "pa", k).reindex(t.index) * scale
					frame[f"{name}|pit|{k}"] = project(a, pt_b, wq, "outs", k).reindex(t.index) * scale
			for phi, bl in alts.items():
				name = f"alt: seq-neutral, fielders' share of the pot = {phi}"
				for k in GRID:
					frame[f"{name}|pos|{k}"] = project(bl[d], pt_b, "war_pos_seq", "pa", k).reindex(t.index) * scale
					frame[f"{name}|pit|{k}"] = project(bl[d], pt_b, "war_pit_seq", "outs", k).reindex(t.index) * scale
			frame["split"], frame["dir"] = r, d
			rows.append(frame.reset_index())
		print("split", r, "done", flush=True)
	pd.concat(rows, ignore_index=True).to_parquet(DATA / "attribution_splits.parquet", index=False)


def a1_score() -> None:
	f = pd.read_parquet(DATA / "attribution_splits.parquet")
	names = sorted({c.split("|")[0] for c in f.columns if "|" in c}, key=lambda n: (n.startswith("alt"), n))
	train, test = f.season <= TRAIN_END, f.season.isin(TEST)
	refs = ["fWAR design (neutral batting, FIP pitching, full fielding)", "rWAR design (neutral batting, runs allowed less team fielding)"]
	tables, settings = {}, {}
	for target, label in (("bsr", "BaseRuns expected wins in the other half"), ("pyth", "PythagenPat on the other half's real runs"), ("real", "real wins in the other half (secondary)")):
		y = f[target].to_numpy()
		err = {}
		for n in names:
			cols = [f"{n}|pos|{GRID[0]}", f"{n}|pit|{GRID[0]}"]
			have = f[cols[0]].notna().to_numpy()
			best = []
			for part in ("pos", "pit"):
				cands = [(np.corrcoef(f[f"{n}|{part}|{k}"][train & have], y[train & have])[0, 1], k) for k in GRID]
				best.append(max(cands)[1])
			X = np.column_stack([np.ones(len(f)), f[f"{n}|pos|{best[0]}"], f[f"{n}|pit|{best[1]}"]])
			ok = train & have
			beta, *_ = np.linalg.lstsq(X[ok], y[ok], rcond=None)
			err[n] = (X @ beta - y) ** 2
			settings[f"{target} | {n}"] = {"ballast_pa": best[0], "ballast_outs": best[1], "const_pos_pit": [round(float(v), 3) for v in beta]}
		e = pd.DataFrame(err)
		e["season"], e["team"] = f.season, f.team
		rows = []
		base = e[test.to_numpy()]
		for n in names:
			sub = base.dropna(subset=[n])
			ts = sub.groupby(["season", "team"])[[n] + refs].mean()
			arr = ts.to_numpy()
			idx = RNG.integers(0, len(arr), (2000, len(arr)))
			bs = np.sqrt(arr[idx].mean(axis=1))
			pt = np.sqrt(arr.mean(axis=0))
			row = {"version": n, "rmse": round(float(pt[0]), 2), "lo": round(float(np.percentile(bs[:, 0], 2.5)), 2), "hi": round(float(np.percentile(bs[:, 0], 97.5)), 2), "team_seasons": len(arr)}
			for j, short in ((1, "fWAR_design"), (2, "rWAR_design")):
				dd = bs[:, 0] - bs[:, j]
				row[f"vs_{short}"] = f"{pt[0] - pt[j]:+.2f} ({np.percentile(dd, 2.5):+.2f}, {np.percentile(dd, 97.5):+.2f})"
			seq = "ours: sequencing-neutral"
			ts2 = sub.groupby(["season", "team"])[[n, seq]].mean().to_numpy()
			i2 = RNG.integers(0, len(ts2), (2000, len(ts2)))
			b2 = np.sqrt(ts2[i2].mean(axis=1))
			row["vs_ours_seq"] = f"{np.sqrt(ts2[:, 0].mean()) - np.sqrt(ts2[:, 1].mean()):+.2f} ({np.percentile(b2[:, 0] - b2[:, 1], 2.5):+.2f}, {np.percentile(b2[:, 0] - b2[:, 1], 97.5):+.2f})"
			rows.append(row)
		tab = pd.DataFrame(rows)
		tables[label] = tab
		tab.to_csv(RES / f"a1_split__{target}.csv", index=False)
		print("\nA1 target:", label); print(tab.to_string())
	(RES / "a1_settings.json").write_text(json.dumps(settings, indent="\t") + "\n")


def a3(b: Baselines) -> None:
	"""Real wins in aggregate, full seasons: calibration of replacement wins + summed WAR."""
	teams = team_table(b).set_index(["season", "team"])
	y = teams.w * 162 / teams.g
	r = sources.rwar().groupby(["season", "team"])[["war_pos", "war_pit"]].sum().sum(axis=1)
	f = sources.fwar().groupby(["season", "team"])[["war_pos", "war_pit"]].sum().sum(axis=1)
	ps = add_pred(build(b), b)
	ps1 = build(b, kappa=1.0)
	rpw = ps1.season.map(b.rpw)
	ps1["seq10"] = (ps1.war_seq - ps1.rep_pos - ps1.rep_pit) * rpw / 10 + ps1.rep_pos + ps1.rep_pit
	fg = ps1.season.map(9 * (b.rpg / 18) * 1.5 + 3)
	ps1["seqfg"] = (ps1.war_seq - ps1.rep_pos - ps1.rep_pit) * rpw / fg + ps1.rep_pos + ps1.rep_pit
	tot = lambda d, c: d.groupby(["season", "team"])[c].sum()
	# Rolling scale: each season's runs-to-wins scale is fitted on the eight seasons before it
	# only, so it follows the game without looking ahead.
	ps1["waa"] = ps1.war_seq - ps1.rep_pos - ps1.rep_pit
	tw = teams.join(tot(ps1, "waa").rename("waa"))
	tw["d"] = tw.w - tw.g / 2
	roll = {}
	for yr in sorted(set(teams.index.get_level_values("season"))):
		past = tw[(tw.index.get_level_values("season") < yr) & (tw.index.get_level_values("season") >= yr - 8)]
		roll[yr] = float((past.waa * past.d).sum() / (past.waa ** 2).sum()) if len(past) >= 90 else load_kappa()
	ps1["seqroll"] = ps1.waa * ps1.season.map(roll) + ps1.rep_pos + ps1.rep_pit
	print("rolling scale by season:", {k: round(v, 3) for k, v in roll.items() if k >= 2012})
	sysd = {
		"rWAR (real)": r, "fWAR (real)": f,
		"ours: sequencing-neutral, scale 0.93 (as built)": tot(ps, "war_seq"), "ours: sequencing-neutral, no scale (PythagenPat runs per win)": tot(ps1, "war_seq"),
		"ours: sequencing-neutral, scale refitted each year on the previous eight seasons": tot(ps1, "seqroll"),
		"ours: sequencing-neutral, flat 10 runs per win": tot(ps1, "seq10"), "ours: sequencing-neutral, FanGraphs runs per win": tot(ps1, "seqfg"),
		"ours: context (RE24), scale 0.93": tot(ps, "war_ctx"), "ours: context + full timing (WPA)": tot(ps, "war_t100"),
		"fWAR design replica (no scale)": tot(ps, "war_fip"), "rWAR design replica (no scale)": tot(ps, "war_ra"),
	}
	season = teams.index.get_level_values("season")
	rows = []
	for label, mask in (("1998-2014", season <= TRAIN_END), ("2015-2023 held out", pd.Index(season).isin([s for s in TEST if s <= 2023]))):
		for name, tw in sysd.items():
			p = (((0.5 - REP) * teams.g + tw.reindex(teams.index)) * 162 / teams.g)[mask]
			yy = y[mask]
			ok = p.notna()
			p, yy = p[ok], yy[ok]
			slope, icpt = np.polyfit(p, yy, 1)
			idx = RNG.integers(0, len(p), (2000, len(p)))
			bs = [np.polyfit(p.to_numpy()[i], yy.to_numpy()[i], 1)[0] for i in idx]
			bins = pd.qcut(p, 10, labels=False)
			gap = p.groupby(bins).mean() - yy.groupby(bins).mean()
			rows.append({"seasons": label, "system": name, "team_seasons": len(p), "slope_real_on_predicted": round(float(slope), 3), "slope_lo": round(float(np.percentile(bs, 2.5)), 3), "slope_hi": round(float(np.percentile(bs, 97.5)), 3),
				"bin_mean_error_wins": round(float(np.sqrt((gap ** 2).mean())), 2), "top_bin_gap": round(float(gap.iloc[-1]), 2), "bottom_bin_gap": round(float(gap.iloc[0]), 2), "sd_predicted": round(float(p.std()), 2), "sd_real": round(float(yy.std()), 2)})
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / "a2_real_wins_aggregate.csv", index=False)
	print("\nA2"); print(tab.to_string())


if __name__ == "__main__":
	base = Baselines()
	what = sys.argv[1] if len(sys.argv) > 1 else "all"
	if what in ("all", "a1"):
		a1(base, int(sys.argv[2]) if len(sys.argv) > 2 else 6)
	if what in ("all", "a1", "score"):
		a1_score()
	if what in ("all", "a3"):
		a3(base)
