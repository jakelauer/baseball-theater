"""WAR v2: does each credit move land where an independent physical record says it should?

The team-total grade (grade.py) cannot see moves between teammates. These checks can, and
they use the same games the credit was built from (no rate is carried anywhere):

  1. Pitcher vs fielders. Savant publishes, per pitcher-season, the wOBA his contact
     "deserved" from exit velocity and launch angle (est_woba) beside what happened (woba).
     A pitcher's credit should track the contact he allowed; the part of his results that
     contact does not explain (results minus contact) should mostly leave him. Compared: v1
     (team-average refund), v2 (per play), and for 2025 the Statcast rule.
  2. Double plays. The double-play leftover seen from the batter's side should follow the
     BATTER's sprint speed; seen from the runners' side (where v1 booked it) it should not.
  3. Runner credit against sprint speed, v1 and v2.
  4. Catchers. Savant's blocking runs (actual passed balls + wild pitches against expected
     from pitch difficulty; play-validate-run's download, read-only, skipped if absent)
     against the catcher's non-plate-appearance credit with and without half the wild pitches.

All Savant numbers are physical measurements, never a WAR. Intervals: bootstrap over
player-seasons, 1,000 draws, seed 20261130. 2020 left out.

Run from the worktree root:  python3 poc/value-discovery/agents/war-v2/validate.py -> results/validate.json
"""
from __future__ import annotations

import glob
import json
import pathlib

import numpy as np
import pandas as pd

import v2

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RNG = np.random.default_rng(20261130)
PK = ["season", "player"]
YEARS = [y for y in range(2016, 2026) if y != 2020]


def register() -> pd.Series:
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
	return reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro


def corr_ci(x: np.ndarray, y: np.ndarray) -> list[float]:
	bs = [np.corrcoef(x[i], y[i])[0, 1] for i in (RNG.integers(0, len(x), len(x)) for _ in range(1000))]
	return [round(float(np.corrcoef(x, y)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def slope_ci(x: np.ndarray, y: np.ndarray) -> list[float]:
	f = lambda a, b: float(np.polyfit(a, b, 1)[0])
	bs = [f(x[i], y[i]) for i in (RNG.integers(0, len(x), len(x)) for _ in range(1000))]
	return [round(f(x, y), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def diff_ci(x1: np.ndarray, x2: np.ndarray, y: np.ndarray) -> list[float]:
	"""corr(x2, y) - corr(x1, y), paired bootstrap."""
	bs = [np.corrcoef(x2[i], y[i])[0, 1] - np.corrcoef(x1[i], y[i])[0, 1] for i in (RNG.integers(0, len(y), len(y)) for _ in range(1000))]
	return [round(float(np.corrcoef(x2, y)[0, 1] - np.corrcoef(x1, y)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	reg = register()
	R = v2.Rows(seasons=YEARS)
	out = {}
	cal = dict(calib="v1", rep="pa")  # runs are compared, so calibration is irrelevant here
	t1 = v2.build(R, v2.V1, by=tuple(PK), parts=True).set_index(PK)
	t2 = v2.build(R, {**v2.v2cfg(), **cal}, by=tuple(PK), parts=True).set_index(PK)
	t3 = v2.build(R, {**v2.v2cfg(bip="statcast"), **cal}, by=tuple(PK), parts=True).set_index(PK)

	# ---- 1. pitchers against contact allowed
	xs = []
	for y in YEARS:
		s = pd.read_csv(WAR / "savant" / f"xstats_pitcher_{y}.csv", encoding="utf-8-sig")
		xs.append(pd.DataFrame({"season": y, "player": s.player_id.astype(int).map(reg), "xpa": s.pa, "woba": s.woba, "xwoba": s.est_woba}))
	x = pd.concat(xs).dropna().drop_duplicates(PK).set_index(PK)
	x["lg"] = (x.xwoba * x.xpa).groupby("season").transform("sum") / x.xpa.groupby("season").transform("sum")
	x["contact"] = -(x.xwoba - x.lg) * x.xpa / 1.2  # runs saved by the contact allowed (wOBA scale about 1.2 [memory])
	x["beyond"] = -(x.woba - x.xwoba) * x.xpa / 1.2  # runs saved beyond what contact explains: fielders, placement, luck
	m = x.join(pd.DataFrame({"sp_outs": t1.sp_outs, "pit1": t1.pit, "pit2": t2.pit, "pit3": t3.pit - t3.p_own, "give1": -t1.p_give, "give2": -t2.p_give, "give3": -t3.p_give}), how="inner")
	m = m[m.sp_outs >= 300]
	r = {"starter-seasons (100+ IP as a starter, 2016-2025 ex 2020)": int(len(m))}
	for k, lab in (("1", "v1 (team-average refund)"), ("2", "v2 (per play, 0.465)")):
		r[lab] = {"correlation of pitching credit with contact allowed": corr_ci(m["pit" + k].to_numpy(), m.contact.to_numpy()),
			"runs of beyond-contact results still on the pitcher, per run (slope)": slope_ci(m.beyond.to_numpy(), m["pit" + k].to_numpy()),
			"correlation of what he gives up to fielders with his beyond-contact results": corr_ci(m["give" + k].to_numpy(), m.beyond.to_numpy())}
	r["v2 minus v1: correlation with contact allowed"] = diff_ci(m.pit1.to_numpy(), m.pit2.to_numpy(), m.contact.to_numpy())
	m24 = m[m.index.get_level_values("season").isin([2024, 2025])]
	r["2024-25: Statcast rule minus per-play rule, correlation with contact allowed"] = diff_ci(m24.pit2.to_numpy(), m24.pit3.to_numpy(), m24.contact.to_numpy())
	m25 = m[m.index.get_level_values("season").isin([2024, 2025])]
	r["2024-25 only, starter-seasons"] = int(len(m25))
	for k, lab in (("1", "2024-25 v1"), ("2", "2024-25 v2 (per play)"), ("3", "2024-25 v2 Statcast rule")):
		r[lab] = {"correlation of pitching credit with contact allowed": corr_ci(m25["pit" + k].to_numpy(), m25.contact.to_numpy()),
			"runs of beyond-contact results still on the pitcher, per run (slope)": slope_ci(m25.beyond.to_numpy(), m25["pit" + k].to_numpy())}
	out["1. pitcher credit against Statcast contact allowed"] = r

	# ---- 2 and 3. double plays and runner credit against sprint speed
	sp = []
	for y in YEARS:
		s = pd.read_csv(WAR / "savant" / f"sprint_{y}.csv", encoding="utf-8-sig")
		sp.append(pd.DataFrame({"season": y, "player": s.player_id.map(reg), "sprint": pd.to_numeric(s.sprint_speed, errors="coerce")}))
	sp = pd.concat(sp).dropna().drop_duplicates(PK).set_index(PK).sprint
	b = R.bat.groupby(PK)[["pa_np", "c_dp_bat", "c_br_dp", "c_br_pa", "c_adv_bat"]].sum()
	h = b.join(sp, how="inner").join(pd.DataFrame({"run1": t1.o_run, "run2": t2.o_run}))
	h = h[h.pa_np >= 300]
	z = h.sprint.to_numpy()
	out["2. double-play leftover against the player's own sprint speed"] = {"hitter-seasons, 300+ PA": int(len(h)),
		"booked on him as the BATTER (v2)": corr_ci(h.c_dp_bat.to_numpy(), z), "booked on him as a RUNNER (v1)": corr_ci(h.c_br_dp.to_numpy(), z),
		"SD per season, batter view / runner view (runs)": [round(float(h.c_dp_bat.std()), 2), round(float(h.c_br_dp.std()), 2)]}
	out["3. runner credit against own sprint speed"] = {"v1 (whole advancement leftover)": corr_ci(h.run1.to_numpy(), z), "v2 (0.45 of it)": corr_ci(h.run2.to_numpy(), z),
		"advancement leftover on his own batted balls (the batter's 0.55) against his own sprint speed": corr_ci(h.c_adv_bat.to_numpy(), z),
		"SD of runner credit per season v1 / v2 (runs)": [round(float(h.run1.std()), 2), round(float(h.run2.std()), 2)]}

	# ---- 4. catchers against Savant blocking
	files = sorted(glob.glob(str(AG / "play-validate-run" / "scratch" / "savant" / "blocking_*.csv")))
	if files:
		bl = []
		for f in files:
			y = int(pathlib.Path(f).stem.split("_")[1])
			if y in YEARS:
				s = pd.read_csv(f, encoding="utf-8-sig")
				bl.append(pd.DataFrame({"season": y, "player": s.player_id.map(reg), "pitches": s.pitches, "block_runs": s.catcher_blocking_runs, "above": s.x_pbwp - s.n_pbwp, "x_pbwp": s.x_pbwp, "n_pbwp": s.n_pbwp}))
		bl = pd.concat(bl)
		for col in ("pitches", "block_runs", "above", "x_pbwp", "n_pbwp"):
			bl[col] = pd.to_numeric(bl[col], errors="coerce").astype(float)
		bl = bl.dropna().drop_duplicates(PK).set_index(PK)
		c = R.fld[R.fld.pos == 2].groupby(PK)[["cat_raa", "c_cat_wp", "pa_on"]].sum()
		g = bl.join(c, how="inner")
		g = g[g.pitches >= 1500]
		# pitch difficulty faced: expected PB+WP above the league rate for his pitch count
		rate = g.x_pbwp.groupby("season").transform("sum") / g.pitches.groupby("season").transform("sum")
		g["difficulty"] = -(g.x_pbwp - rate * g.pitches)  # in events, defence view: fewer expected = easier pitches
		own = g.above.to_numpy()
		out["4. catcher wild-pitch / passed-ball credit against Savant blocking (blocks above expected)"] = {"catcher-seasons, 1,500+ pitches": int(len(g)), "seasons": sorted(set(int(v) for v in g.index.get_level_values("season"))),
			"wild-pitch value while he caught (the piece v2 shares), correlation with his own blocking": corr_ci(g.c_cat_wp.to_numpy(), own),
			"same piece, correlation with pitch difficulty faced": corr_ci(g.c_cat_wp.to_numpy(), g.difficulty.to_numpy()),
			"v1 catcher credit (steals half + passed balls), correlation with his own blocking": corr_ci(g.cat_raa.to_numpy(), own),
			"v2 catcher credit (+ half of wild pitches), correlation with his own blocking": corr_ci((g.cat_raa + 0.5 * g.c_cat_wp).to_numpy(), own),
			"v2 minus v1": diff_ci(g.cat_raa.to_numpy(), (g.cat_raa + 0.5 * g.c_cat_wp).to_numpy(), own),
			"SD of the move per catcher-season (runs)": round(float((0.5 * g.c_cat_wp).std()), 2)}
		# 5. which fixed rule puts the least credit on the wrong man, on the catcher's side? Passed-ball and
		# wild-pitch value while he caught, straight from the plays (centred per plate appearance caught),
		# against Savant's own blocking in runs (blocks above expected x 0.26 runs [read: agents/battery-running/out/wpb.txt]).
		ev = []
		for y in sorted(set(int(v) for v in g.index.get_level_values("season"))):
			d = pd.read_parquet(WAR / "events" / f"{y}.parquet", columns=["pa", "wp", "pb", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "di", "dre", "f2"])
			ispa = (d.pa == 1).to_numpy()
			steal = ((d.sb2 + d.sb3 + d.sbh + d.cs2 + d.cs3 + d.csh + d.di) > 0).to_numpy() & ~ispa
			pb = (d.pb > 0).to_numpy() & ~ispa & ~steal
			wp = (d.wp > 0).to_numpy() & ~ispa & ~steal & ~pb
			e = pd.DataFrame({"season": y, "player": d.f2, "pbv": np.where(pb, -d.dre, 0.0), "wpv": np.where(wp, -d.dre, 0.0), "n": ispa.astype(int)}).groupby(["season", "player"]).sum()
			for col in ("pbv", "wpv"):
				e[col] -= e.n * e[col].sum() / e.n.sum()
			ev.append(e)
		e = pd.concat(ev).join(g[["above", "difficulty"]], how="inner")
		own, dif = 0.26 * e.above.to_numpy(), 0.26 * e.difficulty.to_numpy()
		rules = {"scorer: passed balls only (v1)": e.pbv, "passed balls + half of wild pitches (v2)": e.pbv + 0.5 * e.wpv, "passed balls + a quarter of wild pitches": e.pbv + 0.25 * e.wpv,
			"15% of both pooled (battery-running's per-pitch share)": 0.15 * (e.pbv + e.wpv), "30% of both pooled": 0.3 * (e.pbv + e.wpv), "half of both pooled": 0.5 * (e.pbv + e.wpv), "all of both": e.pbv + e.wpv}
		tab = {}
		for k, v in rules.items():
			v = v.to_numpy()
			co = np.linalg.lstsq(np.column_stack([own, dif, np.ones(len(v))]), v, rcond=None)[0]
			tab[k] = {"runs credited per run of his own blocking": round(float(co[0]), 2), "runs credited per run of pitch difficulty (should be 0)": round(float(co[1]), 2),
				"typical gap between credit and his own blocking (RMS runs per catcher-season)": round(float(np.sqrt(np.mean((v - own) ** 2))), 2)}
		out["5. fixed wild-pitch / passed-ball rules on the catcher's side (7 rules compared after the rule was chosen; Savant blocking is a model)"] = {"catcher-seasons": int(len(e)), "SD of his own blocking (runs)": round(float(own.std()), 2), **tab}
	else:
		out["4. catcher wild-pitch / passed-ball credit against Savant blocking (blocks above expected)"] = "skipped: play-validate-run's Savant blocking download is not on disk"
	(HERE / "results" / "validate.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
