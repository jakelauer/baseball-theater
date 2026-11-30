"""residual-team step 5: test the top theories; share of each residual explained, with intervals.

Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/residual-team/theories.py
Writes results/theories.json and scratch/tsx.parquet (team-season table with the new terms).

T1  MIRROR. v2 books the offence's "leftover" on plate-appearance plays (double plays hit into or
    avoided, runner advancement beyond the usual for that event and base-out state) but books no
    mirror on the defence. Term, no fitting: minus the opponents' leftover in this team's games,
    in three pieces (dp, adv, alone). Tested with coefficient fixed at 1 and with the coefficient
    estimated (a correct mirror should have slope 1 against a real-runs target).
T2  SYNERGY. Runs are not linear in events; v2 values events at league-average weights. Term, no
    fitting: BaseRuns+ of the team's events minus its first-order (linear) expansion around the
    league-average team, offence and defence.
T3  YARDSTICK. BaseRuns+ treats all outs alike and ignores advancement, so part of the "sequencing"
    layers and of R1x is the target's blind spot, not a missing credit. Shown by the own-leftover
    term (already credited by v2) explaining L2o, and by slopes against the real-runs residual.
T4  BULLPEN deployment -> L1 (actual minus Pythagorean) and R2.
T5  STABILITY / depth (players used, bench share, lineup and rotation stability) -> R2, with a
    reverse-causation check (first-half luck -> second-half churn).
T6  LINEUP ORDER -> L2o.   T7  SCHEDULE, rest, travel, weather -> R2 / L1 / R1x.
Fit era 1998-2014, confirm 2015-2025 without 2020. Intervals: bootstrap over team-seasons, seed fixed.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import lib

sys.path.insert(0, str(lib.AG / "target-principles"))
import ladder as tp  # noqa: E402

KEY = lib.KEY
EV = ["h", "tb", "hr", "walk", "hbp", "ab", "sb", "cs", "gdp", "roe", "wpx"]


def bsr(v: np.ndarray, m: np.ndarray) -> np.ndarray:
	h, tb, hr, bb, hbp, ab, sb, cs, gdp, roe, wpx = (v[:, i] for i in range(11))
	return tp.baseruns_plus(h, tb, hr, bb + hbp, ab, sb, cs, gdp, roe, wpx, m)


def synergy(tg: pd.DataFrame, lg: tp.League) -> pd.DataFrame:
	"""Runs per game: BaseRuns+ minus its linear expansion around the season's league-average team."""
	out = {}
	g = tg.groupby(KEY)
	n = g.size()
	season = n.index.get_level_values("season")
	m = season.map(lg.multx).to_numpy(dtype=float)
	for side, p in (("off", ""), ("def", "a_")):
		e = (g[[p + k for k in EV]].sum().to_numpy(dtype=float)) / n.to_numpy()[:, None]
		tot = tg.groupby("season")[[p + k for k in EV]].sum()
		ng = tg.groupby("season").size()
		bar = (tot.to_numpy(dtype=float) / ng.to_numpy()[:, None])
		bar = pd.DataFrame(bar, index=tot.index).reindex(season).to_numpy()
		f0 = bsr(bar, m)
		lin = np.zeros(len(e))
		for k in range(len(EV)):
			h = np.zeros_like(bar)
			h[:, k] = 1e-4
			grad = (bsr(bar + h, m) - bsr(bar - h, m)) / 2e-4
			lin += grad * (e[:, k] - bar[:, k])
		out["syn_" + side] = bsr(e, m) - f0 - lin
	return pd.DataFrame(out, index=n.index)


def mirror() -> pd.DataFrame:
	"""Per team-season: own leftover on PA plays (already credited to hitters/runners) and the
	opponents' leftover in the same games (credited to no defender), runs."""
	b = pd.read_parquet(lib.AG / "war-v2" / "scratch" / "rows_bat.parquet", columns=["season", "gid", "team", "c_dp_bat", "c_br_pa", "c_br_alone", "c_br_np"])
	t = b.groupby(["season", "gid", "team"], as_index=False)[["c_dp_bat", "c_br_pa", "c_br_alone", "c_br_np"]].sum()
	o = t.rename(columns={"team": "opp", "c_dp_bat": "a_dp", "c_br_pa": "a_adv", "c_br_alone": "a_alone", "c_br_np": "a_np"})
	x = t.merge(o, on=["season", "gid"])
	x = x[x.team != x.opp]
	assert len(x) == len(t)
	x.to_parquet(lib.SCR / "leftover_game.parquet")
	return x.groupby(KEY)[["c_dp_bat", "c_br_pa", "c_br_alone", "a_dp", "a_adv", "a_alone", "a_np"]].sum()


def rmse(x: np.ndarray) -> float:
	return float(np.sqrt(np.mean(x ** 2)))


def paired(e0: np.ndarray, e1: np.ndarray, nb: int = 2000) -> list[float]:
	"""RMSE(after) - RMSE(before) with a 95% interval; negative = closer after."""
	f = lambda i: rmse(e1[i]) - rmse(e0[i])
	lo, hi = lib.boot_ci(f, len(e0), nb)
	return [round(f(np.arange(len(e0))), 3), round(lo, 3), round(hi, 3)]


def share_fixed(y: np.ndarray, term: np.ndarray, nb: int = 2000) -> dict:
	"""Share of the residual y removed by subtracting `term` with coefficient 1 (nothing fitted):
	of its mean square and of its variance; plus the slope of y on the term."""
	def ms(i):
		return 1 - np.mean((y[i] - term[i]) ** 2) / np.mean(y[i] ** 2)

	def sl(i):
		t = term[i] - term[i].mean()
		return float((t * (y[i] - y[i].mean())).sum() / (t * t).sum())

	al = np.arange(len(y))
	return {"share_of_mean_square": [round(ms(al), 4)] + [round(v, 4) for v in lib.boot_ci(ms, len(y), nb)], "slope_of_residual_on_term": [round(sl(al), 3)] + [round(v, 3) for v in lib.boot_ci(sl, len(y), nb)],
		"rmse_before": round(rmse(y), 3), "rmse_after": round(rmse(y - term), 3), "r": round(float(np.corrcoef(y, term)[0, 1]), 3), "sd_term": round(float(term.std()), 3)}


def group(d: pd.DataFrame, layer: str, cols: list[str], fit: np.ndarray, conf: np.ndarray, controls: tuple[str, ...] = ("q",)) -> dict:
	"""Out-of-era share of `layer` explained by a group of candidates beyond the controls
	(season x league means removed from everything; controls fitted in both models)."""
	grp = d.season.astype(str) + "_" + d.al.astype(int).astype(str)
	dm = lambda c: (d[c] - d[c].groupby(grp).transform("mean")).to_numpy(dtype=float)
	y = dm(layer)
	Z = np.column_stack([dm(c) for c in controls]) if controls else np.zeros((len(y), 0))
	X = np.column_stack([dm(c) for c in cols])
	ok = np.isfinite(X).all(axis=1) & np.isfinite(Z).all(axis=1) & np.isfinite(y)
	# remove the controls (fitted on the fit era) from y first, so the share is the candidates' own
	Z1 = np.column_stack([np.ones(len(y)), Z])
	bz, *_ = np.linalg.lstsq(Z1[fit & ok], y[fit & ok], rcond=None)
	y2 = np.where(ok, y - Z1 @ bz, np.nan)
	r = lib.share_out(y2, np.column_stack([X, Z]), fit, conf)
	r["candidates"] = cols
	return r


def main() -> None:
	lib.RES.mkdir(exist_ok=True)
	d = lib.load()
	tg = pd.read_parquet(lib.SCR / "tg.parquet")
	lg = tp.League(tg)
	d = d.join(synergy(tg, lg), on=KEY).join(mirror(), on=KEY)
	w = d.conv * 162 / d.g  # wins per 162 per run of a season total
	# league-season centring: a mirror term is zero-sum across the league by season
	for c in ("a_dp", "a_adv", "a_alone", "c_dp_bat", "c_br_pa", "c_br_alone"):
		d[c] = d[c] - d.groupby("season")[c].transform("mean")
	d["m_dp"], d["m_adv"], d["m_alone"] = -w * d.a_dp, -w * d.a_adv, -w * d.a_alone
	d["m_all"] = d.m_dp + d.m_adv + d.m_alone
	d["own_left"] = w * (d.c_br_pa + d.c_br_alone)  # own advancement leftover (credited already), wins
	d["own_dp"] = w * d.c_dp_bat
	d["s_off"] = d.conv * 162 * (d.syn_off - d.groupby("season").syn_off.transform("mean"))
	d["s_def"] = -d.conv * 162 * (d.syn_def - d.groupby("season").syn_def.transform("mean"))
	d["s_all"] = d.s_off + d.s_def
	d.to_parquet(lib.SCR / "tsx.parquet")
	fit, conf = lib.fit_mask(d), lib.confirm_mask(d)
	out: dict = {}
	eras = (("1998-2014", fit), ("2015-2025", conf))

	# ---------------- T1 mirror
	t1 = {"sd of the term, wins per 162 (all seasons ex 2020)": {c: round(float(d.loc[d.ok, c].std()), 3) for c in ("m_dp", "m_adv", "m_alone", "m_all")},
		"sd in runs per season": {c: round(float(d.loc[d.ok, c].std() / (d.loc[d.ok, "conv"].mean())), 1) for c in ("m_dp", "m_adv", "m_alone", "m_all")}}
	for era, m in eras:
		e = {}
		for tgt in ("R1x", "R10", "R2", "G_def", "L2d"):
			y = d.loc[m, tgt].to_numpy()
			e[tgt] = {c: share_fixed(y, d.loc[m, c].to_numpy()) for c in ("m_all", "m_dp", "m_adv", "m_alone")}
			e[tgt]["rmse change with all three added [diff, lo, hi]"] = paired(y, y - d.loc[m, "m_all"].to_numpy())
		# multiple regression: the three pieces together against the real-runs residual (slope 1 = a true mirror)
		for tgt in ("R10", "R1x", "R2"):
			y = d.loc[m, tgt].to_numpy()
			X = d.loc[m, ["m_dp", "m_adv", "m_alone"]].to_numpy()
			def co(i, X=X, y=y):
				b, *_ = np.linalg.lstsq(np.column_stack([np.ones(len(i)), X[i]]), y[i], rcond=None)
				return b[1:]
			b = co(np.arange(len(y)))
			rng = np.random.default_rng(lib.SEED)
			bs = np.array([co(rng.integers(0, len(y), len(y))) for _ in range(1000)])
			e[tgt]["joint slopes [dp, adv, alone] with 95% intervals"] = [[round(float(b[k]), 3), round(float(np.percentile(bs[:, k], 2.5)), 3), round(float(np.percentile(bs[:, k], 97.5)), 3)] for k in range(3)]
		q = d.loc[m, "q"].to_numpy()
		real = d.loc[m, "real"].to_numpy() - 81
		q2 = q + d.loc[m, "m_all"].to_numpy()
		e["calibration slope real on pred: before, after"] = [round(float((q * real).sum() / (q * q).sum()), 4), round(float((q2 * real).sum() / (q2 * q2).sum()), 4)]
		t1[era] = e
	# reliability of the term itself and of what is left
	h = pd.read_parquet(lib.SCR / "leftover_game.parquet").merge(tg[["gid", "team", "odd"]], on=["gid", "team"])
	hh = h[h.season != 2020].groupby(KEY + ["odd"])[["a_dp", "a_adv", "a_alone"]].sum().unstack("odd")
	t1["odd/even r of the opponents' leftover (team defence trait?)"] = {c: round(float(np.corrcoef(hh[(c, 0)], hh[(c, 1)])[0, 1]), 3) for c in ("a_dp", "a_adv", "a_alone")}
	nxt = d[["season", "fr", "m_dp", "m_adv", "m_alone", "R1x", "m_all", "s_all"]].copy()
	nxt["season"] -= 1
	yy = d[d.ok].merge(nxt, on=["season", "fr"], suffixes=("", "_n"))
	yy = yy[~yy.season.isin([2019, 2020])]
	t1["year-to-year r"] = {c: round(float(np.corrcoef(yy[c], yy[c + "_n"])[0, 1]), 3) for c in ("m_dp", "m_adv", "m_alone")}
	r_after = (yy.R1x - yy.m_all - yy.s_all, yy.R1x_n - yy.m_all_n - yy.s_all_n)
	t1["year-to-year r of R1x: before, after mirror, after mirror + synergy"] = [round(float(np.corrcoef(yy.R1x, yy.R1x_n)[0, 1]), 3), round(float(np.corrcoef(yy.R1x - yy.m_all, yy.R1x_n - yy.m_all_n)[0, 1]), 3), round(float(np.corrcoef(*r_after)[0, 1]), 3)]
	out["T1_mirror"] = t1

	# ---------------- T2 synergy
	t2 = {"sd of the term, wins per 162": {c: round(float(d.loc[d.ok, c].std()), 3) for c in ("s_off", "s_def", "s_all")}}
	for era, m in eras:
		e = {}
		for tgt, term in (("R1x", "s_all"), ("R10", "s_all"), ("G_off", "s_off"), ("G_def", "s_def"), ("R2", "s_all")):
			e[f"{tgt} ~ {term}"] = share_fixed(d.loc[m, tgt].to_numpy(), d.loc[m, term].to_numpy())
		y = (d.loc[m, "R1x"] - d.loc[m, "m_all"]).to_numpy()
		e["R1x after mirror ~ s_all"] = share_fixed(y, d.loc[m, "s_all"].to_numpy())
		q = d.loc[m, "q"].to_numpy()
		sl = lambda v: round(float((q * v).sum() / (q * q).sum()), 4)
		e["slope on team quality: R1x, after mirror, after mirror + synergy"] = [sl(d.loc[m, "R1x"].to_numpy()), sl(y), sl(y - d.loc[m, "s_all"].to_numpy())]
		e["slope on team quality: R10, after mirror, after mirror + synergy"] = [sl(d.loc[m, "R10"].to_numpy()), sl((d.loc[m, "R10"] - d.loc[m, "m_all"]).to_numpy()), sl((d.loc[m, "R10"] - d.loc[m, "m_all"] - d.loc[m, "s_all"]).to_numpy())]
		t2[era] = e
	out["T2_synergy"] = t2

	# ---------------- combined: team accounting after T1 (+T2), same grading as war-v2
	comb = {}
	for era, m in eras:
		row = {}
		for tgt in ("R1x", "R10", "R2"):
			y = d.loc[m, tgt].to_numpy()
			a = y - d.loc[m, "m_all"].to_numpy()
			b = a - d.loc[m, "s_all"].to_numpy()
			row[tgt] = {"rmse v2": round(rmse(y), 3), "v2 + mirror": round(rmse(a), 3), "v2 + mirror + synergy": round(rmse(b), 3), "mirror change": paired(y, a), "mirror + synergy change": paired(y, b)}
		comb[era] = row
	out["combined_team_accounting"] = comb

	# ---------------- T3 yardstick blind spots
	t3 = {}
	for era, m in eras:
		e = {"L2o ~ own advancement leftover (already credited by v2)": share_fixed(d.loc[m, "L2o"].to_numpy(), d.loc[m, "own_left"].to_numpy()),
			"L2o ~ own double-play leftover (BaseRuns+ already counts GDP)": share_fixed(d.loc[m, "L2o"].to_numpy(), d.loc[m, "own_dp"].to_numpy()),
			"L2d ~ mirror advancement + alone": share_fixed(d.loc[m, "L2d"].to_numpy(), (d.loc[m, "m_adv"] + d.loc[m, "m_alone"]).to_numpy()),
			"G_off ~ minus own advancement leftover": share_fixed(d.loc[m, "G_off"].to_numpy(), -d.loc[m, "own_left"].to_numpy())}
		t3[era] = e
	rem = "R1x_rem"
	d[rem] = d.R1x - d.m_all - d.s_all
	t3["R1x after mirror and synergy ~ batting/pitching style the yardstick cannot see (fitted)"] = group(d, rem, ["k_bat", "air_bat", "hr_bat", "bb_bat", "gdp_bat", "sb_att", "k_pit", "air_pit", "hr_pit", "bb_pit", "gdp_pit", "xinn_share"], fit, conf, controls=())
	d["R10_rem"] = d.R10 - d.m_all - d.s_all
	t3["same candidates against the real-runs residual R10 after mirror and synergy (fitted)"] = group(d, "R10_rem", ["k_bat", "air_bat", "hr_bat", "bb_bat", "gdp_bat", "sb_att", "k_pit", "air_pit", "hr_pit", "bb_pit", "gdp_pit", "xinn_share"], fit, conf, controls=())
	out["T3_yardstick"] = t3

	# ---------------- T4 bullpen deployment
	t4 = {}
	d["pen_align_c"] = (d.pen_align_wins - d.groupby("season").pen_align_wins.transform("mean")) * 162 / d.g
	for era, m in eras:
		mm = m & d.pen_align_c.notna().to_numpy()
		t4[era] = {tgt: share_fixed(d.loc[mm, tgt].to_numpy(), d.loc[mm, "pen_align_c"].to_numpy()) for tgt in ("L1", "R2")}
	t4["fitted, L1 ~ alignment"] = group(d, "L1", ["pen_align_wins"], fit, conf)
	t4["fitted, L1 ~ alignment + bullpen quality + back-to-back share + reliever innings share"] = group(d, "L1", ["pen_align_wins", "pen_saved", "b2b_share", "rp_share"], fit, conf)
	t4["fitted, R2 ~ same four"] = group(d, "R2", ["pen_align_wins", "pen_saved", "b2b_share", "rp_share"], fit, conf)
	out["T4_bullpen"] = t4

	# ---------------- T5 stability / depth
	stab = ["n_players", "bench_pa_share", "lineup_conc", "top5_start_share", "continuity", "war_hhi", "neg_war"]
	t5 = {"fitted, R2 ~ stability group": group(d, "R2", stab, fit, conf), "fitted, L1 ~ stability group": group(d, "L1", stab, fit, conf), "fitted, R1x ~ stability group": group(d, "R1x", stab, fit, conf)}
	out["T5_stability"] = t5

	# ---------------- T6 lineup order, T7 schedule
	out["T6_lineup_order"] = {"fitted, L2o ~ top-two on-base gap + order slope": group(d, "L2o", ["top2_obp_gap", "order_slope"], fit, conf), "fitted, R2 ~ same": group(d, "R2", ["top2_obp_gap", "order_slope"], fit, conf)}
	sch = ["miles_pg", "tzshift_pg", "offday_share", "norest_travel_share", "dh_share", "day_share", "temp_home", "wind_all", "roof", "interleague_share"]
	out["T7_schedule_travel_weather"] = {f"fitted, {t} ~ ten schedule / travel / weather candidates": group(d, t, sch, fit, conf) for t in ("R2", "L1", "R1x", "L2o", "L2d")}
	(lib.RES / "theories.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
