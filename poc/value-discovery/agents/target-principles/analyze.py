"""Target study: how repeatable is each layer each target strips, and which target best matches
real wins once luck is averaged out. Run from the worktree root after build.py. Seeded.

Writes results.out (text) next to this file. Training seasons 1998-2014, test 2015-2025;
2020 (60 games) is excluded from every statistic.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import ladder as L  # noqa: E402

WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RNG = np.random.default_rng(7)
B = 1000
FRANCHISE = {"MON": "WAS", "FLO": "MIA", "OAK": "ATH"}
OUT_LINES: list[str] = []


def say(*a) -> None:
	s = " ".join(str(x) for x in a)
	print(s, flush=True)
	OUT_LINES.append(s)


def sb(r):
	"""Spearman-Brown: reliability of a full season from the correlation of two halves."""
	return 2 * r / (1 + r)


def boot_ci(n, stat, reps=B):
	vals = []
	for _ in range(reps):
		i = RNG.integers(0, n, n)
		vals.append(stat(i))
	return np.nanpercentile(vals, [2.5, 97.5])


def resid(y, X):
	X = np.column_stack([np.ones(len(y)), X])
	beta, *_ = np.linalg.lstsq(X, y, rcond=None)
	return y - X @ beta


def split_reliability(h: pd.DataFrame, cols: list[str], label: str, controls: dict | None = None) -> pd.DataFrame:
	"""h has index (season, team, odd). Correlation of odd vs even halves across team-seasons,
	each half demeaned by season; full-season reliability by Spearman-Brown, bootstrap CI."""
	rows = []
	for period, (a, b) in {"train 98-14": (1998, 2014), "test 15-25": (2015, 2025), "all": (1998, 2025)}.items():
		d = h[(h.index.get_level_values("season") >= a) & (h.index.get_level_values("season") <= b) & (h.index.get_level_values("season") != 2020)]
		o = d.xs(1, level="odd")
		e = d.xs(0, level="odd").reindex(o.index)
		for c in cols:
			x, y = o[c].to_numpy(), e[c].to_numpy()
			if controls and c in controls:
				x = resid(x, o[controls[c]].to_numpy())
				y = resid(y, e[controls[c]].to_numpy())
			x = x - pd.Series(x).groupby(o.index.get_level_values("season")).transform("mean").to_numpy()
			y = y - pd.Series(y).groupby(o.index.get_level_values("season")).transform("mean").to_numpy()
			r = np.corrcoef(x, y)[0, 1]
			lo, hi = boot_ci(len(x), lambda i: sb(np.corrcoef(x[i], y[i])[0, 1]))
			rows.append({"set": label, "period": period, "layer": c, "n": len(x), "r_half": round(r, 3), "rel_full": round(sb(r), 3), "ci": f"[{lo:.2f}, {hi:.2f}]"})
	return pd.DataFrame(rows)


def continuity(pt: pd.DataFrame) -> pd.Series:
	pt = pt.assign(fr=pt.team.replace(FRANCHISE))
	prev = pt[["season", "fr", "pid"]].assign(season=pt.season + 1, was=1).drop_duplicates()
	m = pt.merge(prev, on=["season", "fr", "pid"], how="left")
	m["was"] = m.was.fillna(0)
	c = (m.n * m.was).groupby([m.season, m.fr]).sum() / m.n.groupby([m.season, m.fr]).sum()
	return c  # share of season-t playing time by players who were with the franchise in t-1


def main() -> None:
	tg = pd.read_parquet(HERE / "scratch" / "team_game.parquet")
	lg = L.League(tg)
	full = L.targets(tg, lg, ["season", "team"])
	halves = L.targets(tg, lg, ["season", "team", "odd"])
	road = L.targets(tg[tg.home == 0], lg, ["season", "team", "odd"])
	keep = full.index.get_level_values("season") != 2020
	say("team-seasons", int(keep.sum()), "(2020 excluded); team-games", len(tg))

	# ---------- 1. sizes of the layers ----------
	say("\n== 1a. Layer sizes, full seasons (SD across team-seasons, wins per 162) ==")
	say(full.loc[keep, ["real", "P0", "P2x", "P2", "P4", "N2x", "N2", "N4"] + L.LAYERS + ["L2o_basic", "L2d_basic"]].std().round(2).to_string())
	k = full[keep]
	rm = lambda a, b: round(float(np.sqrt(((a - b) ** 2).mean())), 1)
	say("runs RMSE per team-season vs real runs: basic BaseRuns scored/allowed", rm(k.bsr_rs, k.rs), rm(k.bsr_ra, k.ra), "; BaseRuns+", rm(k.plus_rs, k.rs), rm(k.plus_ra, k.ra))
	say("identity checks: corr(team RE24 sum, runs scored) =", round(np.corrcoef(k.o_re24, k.rs)[0, 1], 3),
		"(RE24 = runs minus the run expectancy of each inning's start, so an RE24 target is real runs less an innings count);",
		"max |(W - G/2) - team WPA| =", round(float(((k.real * k.g / 162 - k.g / 2) - (k.o_wpa - k.d_wpa)).abs().max()), 2), "wins")

	# ---------- 1b. split-half reliability ----------
	controls = {"L1": ["rd_abs", "env"], "L2o": ["o_obp", "o_slg"], "L2d": ["d_obp", "d_slg"], "L2o_basic": ["o_obp", "o_slg"], "L2d_basic": ["d_obp", "d_slg"]}
	extra = ["L2o_basic", "L2d_basic", "pen_saved", "o_babip", "d_babip", "o_hrair", "d_hrair", "o_k", "o_run", "d_run", "o_roe", "d_roe"]
	rel = pd.concat([
		split_reliability(halves, L.LAYERS + extra, "all games"),
		split_reliability(road, L.STRIP + ["L2o_basic", "L2d_basic"], "road games only"),
		split_reliability(halves, ["L1", "L2o", "L2d", "L2o_basic", "L2d_basic"], "formula inputs partialled out", controls),
	])
	say("\n== 1b. Odd/even split-half reliability (r of halves; rel_full = Spearman-Brown full-season signal share; bootstrap 95% CI over team-seasons) ==")
	say(rel.to_string(index=False))

	# ---------- 1c. year to year, with roster continuity ----------
	pt = pd.read_parquet(HERE / "scratch" / "pt.parquet")
	cont = continuity(pt)
	f = full.copy()
	f["fr"] = f.index.get_level_values("team").map(lambda t: FRANCHISE.get(t, t))
	f = f.reset_index().set_index(["season", "fr"])
	nxt = f.copy()
	nxt.index = pd.MultiIndex.from_arrays([nxt.index.get_level_values(0) - 1, nxt.index.get_level_values(1)], names=["season", "fr"])
	pair = f.join(nxt, rsuffix="_n", how="inner")
	pair["cont"] = cont.reindex(pd.MultiIndex.from_arrays([pair.index.get_level_values(0) + 1, pair.index.get_level_values(1)])).to_numpy()
	pair = pair[(pair.index.get_level_values(0) != 2020) & (pair.index.get_level_values(0) != 2019)]
	say("\n== 1c. Year-to-year correlation of each layer (same franchise, t vs t+1; 2019->20 and 2020->21 dropped) ==")
	say("roster continuity (share of t+1 PA+BF by players with the franchise in t): median", round(pair.cont.median(), 3))
	hi = pair.cont >= pair.cont.median()
	rows = []
	for c in L.LAYERS + ["L2o_basic", "L2d_basic", "pen_saved", "o_babip", "d_babip", "o_hrair", "d_hrair"]:
		for lab, msk in (("all", np.ones(len(pair), bool)), ("high continuity", hi.to_numpy())):
			x = pair[c].to_numpy()[msk]; y = pair[c + "_n"].to_numpy()[msk]
			lo, up = boot_ci(len(x), lambda i: np.corrcoef(x[i], y[i])[0, 1])
			rows.append({"layer": c, "set": lab, "n": len(x), "r_yoy": round(np.corrcoef(x, y)[0, 1], 3), "ci": f"[{lo:.2f}, {up:.2f}]"})
	say(pd.DataFrame(rows).to_string(index=False))

	# ---------- 1d. known exceptions ----------
	say("\n== 1d. Known exceptions: bullpen and the real-vs-Pythag gap; hitting with runners on ==")
	h = halves[halves.index.get_level_values("season") != 2020]
	o, e = h.xs(1, level="odd"), h.xs(0, level="odd")
	e = e.reindex(o.index)
	for (lab, yname, xname) in (("L1 (one half) vs bullpen runs saved (other half)", "L1", "pen_saved"),
								("L1 (one half) vs bullpen K rate (other half)", "L1", "pen_k"),
								("L2o offence sequencing (one half) vs team K rate (other half)", "L2o", "o_k"),
								("L2o (one half) vs share of PA with RISP (other half)", "L2o", "risp_share"),
								("L2o_basic (one half) vs team steal/CS/GDP rate (other half)", "L2o_basic", "o_run"),
								("L3o (one half) vs team steal/CS/GDP rate (other half)", "L3o", "o_run")):
		x = np.concatenate([o[xname], e[xname]]); y = np.concatenate([e[yname], o[yname]])
		n = len(x) // 2
		def st(i, x=x, y=y, n=n):
			j = np.concatenate([i, i + n])
			return np.corrcoef(x[j], y[j])[0, 1]
		lo, up = boot_ci(n, st)
		slope = np.polyfit(x, y, 1)[0]
		say(f"{lab}: r={np.corrcoef(x, y)[0, 1]:.3f} [{lo:.2f}, {up:.2f}], slope={slope:.4f} wins/162 per unit, n={n} team-seasons x 2 directions")
	x, y = full.loc[keep, "pen_saved"], full.loc[keep, "L1"]
	say(f"same full season: corr(L1, bullpen runs saved) = {np.corrcoef(x, y)[0, 1]:.3f}; slope {np.polyfit(x, y, 1)[0]*10:.3f} wins per 10 runs saved")

	# ---------- 4 (built here, used in 2). blended target ----------
	r_tr = rel[(rel.set == "all games") & (rel.period == "train 98-14")].set_index("layer").rel_full.clip(0, 1)
	w = {c: float(r_tr[c]) for c in L.STRIP}
	say("\n== 4. Blended target weights (train 1998-2014 full-season split-half reliability, clipped to [0,1]) ==")
	say(w)
	r_rd = rel[(rel.set == "road games only") & (rel.period == "train 98-14")].set_index("layer").rel_full.clip(0, 1)
	wr = {c: float(r_rd[c]) for c in L.STRIP}
	say("road-only weights (sensitivity: home-park effects removed from the repeatable share):", wr)
	for d in (full, halves):
		d["BLENDR"] = d.P4 + sum(wr[c] * d[c] for c in wr)
		d["BLEND"] = d.P4 + sum(w[c] * d[c] for c in w)
		d["NBLEND"] = d.N4 + sum(w[c] * d[c] for c in w)
		# a version that keeps BIP and HR layers in full but regresses conversion/sequencing only
		d["P2SEQ"] = d.P2x + w["L1"] * d.L1 + w["L2o"] * d.L2o + w["L2d"] * d.L2d
		d["N2SEQ"] = d.N2x + w["L1"] * d.L1 + w["L2o"] * d.L2o + w["L2d"] * d.L2d
	say("BLEND  = P4 + sum_i w_i * L_i  (i = every luck-candidate layer L1..L4dh); NBLEND = same on N4 (park+schedule removed)")
	say("P2SEQ  = P2x + w_L1*L1 + w_L2o*L2o + w_L2d*L2d (BaseRuns+, with the conversion/order layers kept by their signal share); N2SEQ same on N2x")

	# ---------- 2. formula-neutral checks on targets ----------
	T = ["P0", "P2x", "P2", "P2SEQ", "P4", "BLEND", "BLENDR", "N0", "N2x", "N2", "N2SEQ", "N4", "NBLEND"]
	say("\n== 2a. Same-season match to real wins (wins/162), and pooled calibration slope of real on target (OLS) ==")
	rows = []
	for per, msk in (("all", keep), ("test 15-25", keep & (full.index.get_level_values("season") >= 2015))):
		d = full[msk]
		for t in T:
			res = d.real - d[t]
			rows.append({"period": per, "target": t, "sd_target": round(d[t].std(), 2), "rmse_vs_real": round(float(np.sqrt((res ** 2).mean())), 2), "slope_real_on_T": round(np.polyfit(d[t], d.real, 1)[0], 3)})
	say(pd.DataFrame(rows).to_string(index=False))

	say("\n== 2b. Franchise windows: RMSE of mean(real - target) over k consecutive seasons; fit RMSE^2 = a/k + b (b = persistent miss) ==")
	fr = full[keep].copy()
	fr["fr"] = fr.index.get_level_values("team").map(lambda t: FRANCHISE.get(t, t))
	fr = fr.reset_index().sort_values(["fr", "season"])
	franchises = fr.fr.unique()
	ks = [1, 2, 3, 4, 5, 7, 10]

	def window_stats(frame, t):
		out = {}
		for k in ks:
			vals = []
			for _, g in frame.groupby("fr"):
				dv = (g.real - g[t]).to_numpy()
				if len(dv) >= k:
					c = np.convolve(dv, np.ones(k) / k, mode="valid")
					vals.append(c)
			v = np.concatenate(vals)
			out[k] = float(np.mean(v ** 2))
		kk = np.array(ks, float); yy = np.array([out[k] for k in ks])
		A = np.column_stack([1 / kk, np.ones_like(kk)])
		a, b = np.linalg.lstsq(A, yy, rcond=None)[0]
		return out, a, b

	rows = []
	byfr = {f_: g for f_, g in fr.groupby("fr")}
	for t in ["P0", "P2x", "P2", "P2SEQ", "P4", "BLEND", "BLENDR"]:
		out, a, b = window_stats(fr, t)
		boots = []
		for _ in range(300):
			pick = RNG.choice(franchises, len(franchises))
			fb = pd.concat([byfr[p].assign(fr=f"{p}_{i}") for i, p in enumerate(pick)])
			boots.append(window_stats(fb, t)[2])
		lo, hi_ = np.percentile(boots, [2.5, 97.5])
		rows.append({"target": t, **{f"k{k}": round(np.sqrt(out[k]), 2) for k in ks}, "a(noise/season)": round(np.sqrt(max(a, 0)), 2), "b": round(b, 2), "b_ci": f"[{lo:.1f}, {hi_:.1f}]", "sqrt(b)": round(np.sqrt(max(b, 0)), 2)})
	say(pd.DataFrame(rows).to_string(index=False))
	say("(windows over 1998-2025 with 2020 skipped; 30 franchises; bootstrap over franchises, 300 reps)")

	say("\n== 2c. Target from one half -> real win% in the OTHER half (odd<->even), correlation; and target in season t -> real in t+1 ==")
	rows = []
	hs = halves[halves.index.get_level_values("season") != 2020]
	o, e = hs.xs(1, level="odd"), hs.xs(0, level="odd").reindex(hs.xs(1, level="odd").index)
	base = None
	for per, (a_, b_) in (("train 98-14", (1998, 2014)), ("test 15-25", (2015, 2025))):
		m = (o.index.get_level_values("season") >= a_) & (o.index.get_level_values("season") <= b_)
		oo, ee = o[m], e[m]
		n = len(oo)
		yreal = np.concatenate([ee.real, oo.real])
		for t in ["real"] + T:
			x = np.concatenate([oo[t], ee[t]])
			r = np.corrcoef(x, yreal)[0, 1]
			if t == "P2":
				base = x
			rows.append({"period": per, "target": t, "r_other_half_real": round(r, 3), "_x": x, "_y": yreal, "_n": n})
		# paired bootstrap of r(T) - r(P2)
		for row in rows:
			if row["period"] != per or "diff_vs_P2_ci" in row:
				continue
			x, y, n = row["_x"], row["_y"], row["_n"]
			xb = [r_["_x"] for r_ in rows if r_["period"] == per and r_["target"] == "P2"][0]
			def st(i, x=x, y=y, xb=xb, n=n):
				j = np.concatenate([i, i + n])
				return np.corrcoef(x[j], y[j])[0, 1] - np.corrcoef(xb[j], y[j])[0, 1]
			lo, up = boot_ci(n, st, 500)
			row["diff_vs_P2_ci"] = f"[{lo:+.3f}, {up:+.3f}]"
	say(pd.DataFrame([{k: v for k, v in r.items() if not k.startswith("_")} for r in rows]).to_string(index=False))

	rows = []
	for lab, msk in (("all", np.ones(len(pair), bool)), ("high continuity", hi.to_numpy())):
		pp = pair[msk]
		for t in ["real", "P0", "P2x", "P2", "P4"]:
			rows.append({"set": lab, "target_t": t, "n": len(pp), "r_with_real_t+1": round(np.corrcoef(pp[t], pp["real_n"])[0, 1], 3)})
	say(pd.DataFrame(rows).to_string(index=False))
	(HERE / "results.out").write_text("\n".join(OUT_LINES) + "\n")


if __name__ == "__main__":
	main()
