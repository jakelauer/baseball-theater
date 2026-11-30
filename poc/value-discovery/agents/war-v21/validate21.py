"""WAR v2.1: play-level validation of the changed seams against independent Savant records, same games.

Every check compares credit built from a season's plays with a measurement (or Savant model) of
the same season; no rate is carried anywhere. Savant numbers are never a WAR.

  A  outfielders' new advancement charge (mirror, outfield piece) vs their arm strength (throw speed)
  B  infielders' double-play mirror: odd/even-game reliability; vs outs above average
  C  runner and batter shares vs sprint speed, v2 (0.45) vs v2.1 (0.85; per-play in 2024-25)
  D  catcher wild-pitch / passed-ball credit vs Savant blocks above expected and pitch difficulty
  E  steal shares: catcher credit vs Savant catcher throwing runs, pitcher credit vs Savant
     pitcher running-game runs (both Savant models; a fixed share is judged by RMS gap, which the
     adversaries showed is partly a luck-sharing criterion)
  F  starters' pitching credit vs the contact they allowed (war-v2's check 1), v2 vs v2.1
  G  Statcast fielder credit vs outs above average under the three park modes (players and teams)

Intervals: 1,000 bootstrap draws over player-seasons (team-seasons for G-team), seed 20261130.
Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/war-v21/validate21.py
"""
from __future__ import annotations

import glob
import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(HERE))
import v21  # noqa: E402
from v21 import v2  # noqa: E402

WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SAV = AG / "play-validate-run" / "scratch" / "savant"
RNG = np.random.default_rng(20261130)
PK = ["season", "player"]
YEARS = [y for y in range(2016, 2026) if y != 2020]
CAL = dict(calib="v1", rep="pa")  # runs are compared; calibration irrelevant


def register() -> pd.Series:
	reg = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(WAR / "register" / "people-*.csv")))])
	return reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro


def corr_ci(x, y) -> list[float]:
	x, y = np.asarray(x, float), np.asarray(y, float)
	bs = [np.corrcoef(x[i], y[i])[0, 1] for i in (RNG.integers(0, len(x), len(x)) for _ in range(1000))]
	return [round(float(np.corrcoef(x, y)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def diff_ci(x1, x2, y) -> list[float]:
	x1, x2, y = (np.asarray(v, float) for v in (x1, x2, y))
	bs = [np.corrcoef(x2[i], y[i])[0, 1] - np.corrcoef(x1[i], y[i])[0, 1] for i in (RNG.integers(0, len(y), len(y)) for _ in range(1000))]
	return [round(float(np.corrcoef(x2, y)[0, 1] - np.corrcoef(x1, y)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def slope(x, y) -> float:
	return round(float(np.polyfit(np.asarray(x, float), np.asarray(y, float), 1)[0]), 3)


def board(name: str, cols: dict, idcol: str = "player_id") -> pd.DataFrame:
	reg = register()
	out = []
	for y in YEARS:
		f = SAV / f"{name}_{y}.csv"
		if not f.exists() or f.stat().st_size < 1000:
			continue
		s = pd.read_csv(f, encoding="utf-8-sig")
		x = pd.DataFrame({"season": y, "player": pd.to_numeric(s[idcol], errors="coerce").map(reg)})
		for k, c in cols.items():
			x[k] = pd.to_numeric(s[c], errors="coerce")
		out.append(x)
	return pd.concat(out).dropna(subset=["player"]).drop_duplicates(PK).set_index(PK)


def main() -> None:
	R = v21.Rows21(seasons=YEARS)
	out = {}
	fld = R.fld
	# ---------------- A. outfield arms
	arm = board("arm", {"arm_of": "arm_of", "throws_of": "total_throws_of"})
	of = fld[fld.pos.between(7, 9)].groupby(PK)[["c_of", "pa_on", "outs"]].sum()
	a = of.join(arm, how="inner")
	a = a[(a.outs >= 1500) & a.arm_of.notna()]
	a["rate"] = a.c_of / a.pa_on * 1000
	oaa = pd.concat([pd.read_csv(WAR / "savant" / f"oaa_{y}.csv", encoding="utf-8-sig").assign(season=y) for y in YEARS])
	oaa["player"] = oaa.player_id.map(register())
	oaa = oaa.groupby(PK).fielding_runs_prevented.sum()
	a = a.join(oaa, how="left")
	out["A. outfielders: advancement charge (mirror) vs arm strength"] = {
		"outfielder-seasons (1,500+ outs in the outfield, 2016-25 ex 2020)": int(len(a)),
		"mirror outfield piece per 1,000 PA on the field vs arm strength (mph)": corr_ci(a.rate, a.arm_of),
		"same, season total runs vs arm strength": corr_ci(a.c_of, a.arm_of),
		"runs per season per mph of arm (slope)": slope(a.arm_of, a.c_of),
		"SD of the outfield piece per season (runs)": round(float(a.c_of.std()), 2),
		"same piece vs outs above average (range; should be weaker than arm)": corr_ci(a.c_of[a.fielding_runs_prevented.notna()], a.fielding_runs_prevented.dropna()),
	}
	# ---------------- B. double-play mirror on infielders
	inf = fld[fld.pos.isin([4, 6, 5, 3])].copy()
	inf["odd"] = (inf.gid.str[3:].rank(method="dense").astype(int) % 2) == 1  # alternate calendar game slots
	gb = inf.groupby(PK + ["odd"])[["c_dp", "outs"]].sum().unstack("odd")
	gb.columns = [f"{a}_{b}" for a, b in gb.columns]
	gb = gb[(gb.outs_True + gb.outs_False) >= 2000]
	r_half = np.corrcoef(gb.c_dp_True, gb.c_dp_False)[0, 1]
	mi = inf[inf.pos.isin([4, 6])].groupby(PK)[["c_dp", "outs"]].sum()
	mi = mi[mi.outs >= 2000].join(oaa, how="inner")
	out["B. infielders: double-play mirror"] = {"infielder-seasons (1B/2B/3B/SS, 2,000+ outs)": int(len(gb)), "odd vs even games correlation": round(float(r_half), 3), "season reliability (Spearman-Brown)": round(float(2 * r_half / (1 + r_half)), 3),
		"SD per season (runs)": round(float((gb.c_dp_True + gb.c_dp_False).std()), 2),
		"2B and SS (2,000+ outs) vs outs above average": corr_ci(mi.c_dp, mi.fielding_runs_prevented), "n 2B/SS": int(len(mi))}
	# ---------------- C. runners and batters vs sprint speed
	t2 = v21.build21(R, {**v21.V2, **CAL}, by=tuple(PK), parts=True).set_index(PK)
	t21 = v21.build21(R, v21.v21cfg(**CAL), by=tuple(PK), parts=True).set_index(PK)
	t21np = v21.build21(R, v21.v21cfg(**CAL, perplay=False), by=tuple(PK), parts=True).set_index(PK)
	reg = register()
	sps = []
	for y in YEARS:
		s = pd.read_csv(WAR / "savant" / f"sprint_{y}.csv", encoding="utf-8-sig")
		sps.append(pd.DataFrame({"season": y, "player": s.player_id.map(reg), "sprint": pd.to_numeric(s.sprint_speed, errors="coerce")}))
	sp = pd.concat(sps).dropna().drop_duplicates(PK).set_index(PK).sprint
	h = pd.DataFrame({"pa": t2.pa_np, "run2": t2.o_run, "run21": t21.o_run, "advb2": t2.o_advb, "advb21": t21.o_advb, "advb21np": t21np.o_advb, "run21np": t21np.o_run}).join(sp, how="inner")
	h = h[h.pa >= 300]
	z = h.sprint.to_numpy()
	sc = h[h.index.get_level_values("season").isin([2024, 2025])]
	out["C. runner and batter credit vs own sprint speed (hitters 300+ PA)"] = {"n": int(len(h)),
		"runner credit, v2 (0.45)": corr_ci(h.run2, z), "runner credit, v2.1 (0.85; per-play 2024-25)": corr_ci(h.run21, z), "v2.1 minus v2": diff_ci(h.run2, h.run21, z),
		"batter's share of advancement, v2 (0.55 of it)": corr_ci(h.advb2, z), "batter's share, v2.1": corr_ci(h.advb21, z),
		"SD runner credit v2 / v2.1 (runs)": [round(float(h.run2.std()), 2), round(float(h.run21.std()), 2)], "SD batter's share v2 / v2.1 (runs)": [round(float(h.advb2.std()), 2), round(float(h.advb21.std()), 2)],
		"2024-25 only (n)": int(len(sc)), "2024-25 batter's share: fixed 0.15 vs per-play rule, corr with own speed": [corr_ci(sc.advb21np, sc.sprint), corr_ci(sc.advb21, sc.sprint)],
		"2024-25 runner credit: fixed 0.85 vs per-play rule, corr with own speed": [corr_ci(sc.run21np, sc.sprint), corr_ci(sc.run21, sc.sprint)],
		"2024-25 per-play vs fixed 0.85: SD of the change per hitter (runs)": round(float((sc.run21 + sc.advb21 - sc.run21np - sc.advb21np).std()), 2) if len(sc) else None,
		"2024-25 per-play vs fixed 0.85: SD of the batter-share change per hitter (runs)": round(float((sc.advb21 - sc.advb21np).std()), 2) if len(sc) else None}
	# ---------------- D. catchers and blocking
	bl = board("blocking", {"pitches": "pitches", "x_pbwp": "x_pbwp", "n_pbwp": "n_pbwp"})
	c = fld[fld.pos == 2].groupby(PK)[["c_npb", "c_nwp", "c_bpb", "c_bwp", "c_nst", "c_bst", "c_npocs", "c_bpocs", "pa_on"]].sum()
	g = bl.join(c, how="inner")
	g = g[g.pitches >= 1500]
	rate = g.x_pbwp.groupby("season").transform("sum") / g.pitches.groupby("season").transform("sum")
	own = 0.26 * (g.x_pbwp - g.n_pbwp).to_numpy()  # blocks above expected, runs (0.26 runs per event, as war-v2)
	dif = 0.26 * (-(g.x_pbwp - rate * g.pitches)).to_numpy()
	rules = {"v2: passed balls + half of wild pitches (non-PA only)": g.c_npb + 0.5 * g.c_nwp,
		"v2 + mirror (the PA-play wild pitches and passed balls under v2's split)": g.c_npb + 0.5 * g.c_nwp + g.c_bpb + 0.5 * g.c_bwp,
		"v2.1: 0.15 of wild pitches and passed balls, mirror included": 0.15 * (g.c_npb + g.c_nwp + g.c_bpb + g.c_bwp),
		"scorer (passed balls only), for reference": g.c_npb}
	tab = {}
	for k, v in rules.items():
		v = v.to_numpy()
		co = np.linalg.lstsq(np.column_stack([own, dif, np.ones(len(v))]), v, rcond=None)[0]
		tab[k] = {"runs per run of his own blocking": round(float(co[0]), 2), "runs per run of pitch difficulty (ideal 0)": round(float(co[1]), 2),
			"correlation with own blocking": corr_ci(v, own), "RMS gap to his own blocking (runs)": round(float(np.sqrt(np.mean((v - own) ** 2))), 2), "SD (runs)": round(float(v.std()), 2)}
	out["D. catcher wild-pitch / passed-ball credit vs Savant blocking (catcher-seasons 1,500+ pitches, 2018-25 ex 2020)"] = {"n": int(len(g)), "SD of own blocking (runs)": round(float(own.std()), 2), **tab}
	# ---------------- E. steal shares
	ct = board("cthrow", {"cat_runs": "catcher_stealing_runs", "att": "sb_attempts"})
	ce = c.join(ct, how="inner")
	ce = ce[ce.att >= 30]
	pr = board("prg", {"pit_runs": "runs_prevented_on_running_attr", "init": "n_init"})
	pp = R.pit.groupby(PK)[["c_nst", "c_bst", "c_npocs", "c_bpocs"]].sum().join(pr, how="inner")
	pp = pp[pp.init >= 100]
	est = {}
	for cs, pk_p in ((0.5, False), (0.5, True), (0.4, False), (0.4, True), (0.35, True)):
		pp_c = 0.0 if pk_p else 0.5  # catcher's share of pickoff-caught-stealing plays
		cc = cs * (ce.c_nst + ce.c_bst) + pp_c * (ce.c_npocs + ce.c_bpocs)
		pc = (1 - cs) * (pp.c_nst + pp.c_bst) + (1 - pp_c) * (pp.c_npocs + pp.c_bpocs)
		lab = f"catcher share {cs}, pickoff-caught-stealing " + ("to the pitcher" if pk_p else "split") + (" (v2)" if (cs, pk_p) == (0.5, False) else " (v2.1)" if (cs, pk_p) == (0.4, True) else "")
		est[lab] = {
			"catcher: corr with Savant catcher throwing runs": corr_ci(cc, ce.cat_runs), "catcher: runs per Savant run (slope)": slope(ce.cat_runs, cc), "catcher RMS gap (runs)": round(float(np.sqrt(np.mean((cc - ce.cat_runs) ** 2))), 2),
			"pitcher: corr with Savant running-game runs": corr_ci(pc, pp.pit_runs), "pitcher: runs per Savant run (slope)": slope(pp.pit_runs, pc), "pitcher RMS gap (runs)": round(float(np.sqrt(np.mean((pc - pp.pit_runs) ** 2))), 2)}
	out["E. steal shares vs Savant running-game models (catchers 30+ attempts, pitchers 100+ runner-on opportunities)"] = {"catcher-seasons": int(len(ce)), "pitcher-seasons": int(len(pp)), **est}
	# ---------------- F. starters vs contact allowed
	xs = []
	for y in YEARS:
		s = pd.read_csv(WAR / "savant" / f"xstats_pitcher_{y}.csv", encoding="utf-8-sig")
		xs.append(pd.DataFrame({"season": y, "player": s.player_id.astype(int).map(reg), "xpa": s.pa, "woba": s.woba, "xwoba": s.est_woba}))
	x = pd.concat(xs).dropna().drop_duplicates(PK).set_index(PK)
	x["lg"] = (x.xwoba * x.xpa).groupby("season").transform("sum") / x.xpa.groupby("season").transform("sum")
	x["contact"] = -(x.xwoba - x.lg) * x.xpa / 1.2
	t21q = v21.build21(R, v21.v21cfg(**CAL, mirror_q=0.15), by=tuple(PK), parts=True).set_index(PK)
	m = x.join(pd.DataFrame({"sp_outs": t2.sp_outs, "p2": t2.pit, "p21": t21.pit, "p21q": t21q.pit, "mfld": t21q.p_mfld - t21.p_mfld}), how="inner")
	m = m[m.sp_outs >= 300]
	out["F. starters: pitching credit vs contact allowed (Savant expected wOBA), 100+ IP as a starter"] = {"n": int(len(m)), "v2": corr_ci(m.p2, m.contact), "v2.1": corr_ci(m.p21, m.contact), "v2.1 minus v2": diff_ci(m.p2, m.p21, m.contact),
		"v2.1 with the mirror variant (pitcher 0.15 of non-double-play mirror)": corr_ci(m.p21q, m.contact), "the variant's extra pitcher piece vs contact": corr_ci(m.mfld, m.contact)}
	# ---------------- G. Statcast fielders vs OAA by park mode
	Rs = v21.Rows21(seasons=[2024, 2025])
	f = Rs.fld[Rs.fld.pos >= 3]
	g2 = f.groupby(PK)[["scf_none", "scf_season", "scf_pooled", "outs"]].sum().join(oaa, how="inner")
	g2 = g2[g2.outs >= 2000]
	o = g2.fielding_runs_prevented
	G = {"regular fielder-seasons 2024-25": int(len(g2))}
	for mode in ("none", "season", "pooled"):
		G[f"players, park {mode}"] = {"corr with OAA": corr_ci(g2["scf_" + mode], o), "slope": slope(o, g2["scf_" + mode]), "SD of credit minus OAA (runs)": round(float((g2["scf_" + mode] - o).std()), 2)}
	G["players: pooled minus season, corr"] = diff_ci(g2.scf_season, g2.scf_pooled, o)
	out["G. Statcast fielder credit vs outs above average, by park mode"] = G
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "validate.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
