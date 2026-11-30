"""Question 3: do strikeout-heavy or contact-heavy teams beat or miss their credited WAR total?

Residual = target minus the team's per-stint WAR total (wins per 162; positive = the team did better
than its players were credited for). Systems: v2, v2.1. Targets: N2x (neutral BaseRuns+, which prices
every out alike), N0 (neutral PythagenPat on REAL runs), actual wins.

Style features (season-centred, in units of the fit-era SD across team-seasons):
  offence  k_off (K per PA), iso_off ((TB - H) / AB), contact_off ((AB - K) / AB)
  staff    k_def, iso_def (allowed)
Pre-declared regressions: K alone; ISO alone; K + ISO ("K given power"), each side; all four.
Fit 1998-2014, confirm 2015-2025 without 2020, 2023-2025 shown. Intervals: 1,000 bootstraps of team-seasons.
Held-out share: coefficients frozen from the fit era, share of the residual's variance removed after.

Also: (b) the team sums of the player-level out-type gap and out-mix terms (q2_player.py) as candidate
missing credit (a true missing credit has slope 1 against the real-runs residual);
(c) run distribution: does team K rate or the share of runs scored on homers predict lumpier scoring
(variance / mean of runs per game) or actual-minus-Pythagorean wins.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/k-contact/q3_team.py
Writes results/q3_team.json, results/q3_style_slopes.csv
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from lib import AG, RES, SCR, SEED, ci, load_pa, ols  # noqa: E402

rng = np.random.default_rng(SEED)
KEY = ["season", "team"]
NB = 1000


def features() -> pd.DataFrame:
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	cols = ["ab", "h", "tb", "hr", "walk", "hbp", "k", "pa", "a_ab", "a_h", "a_tb", "a_hr", "a_k", "a_pa", "rs", "ra", "gdp", "a_gdp", "roe", "a_roe"]
	g = tg.groupby(KEY)
	f = g[cols].sum()
	f["g"] = g.size()
	f["k_off"], f["iso_off"], f["contact_off"] = f.k / f.pa, (f.tb - f.h) / f.ab, (f.ab - f.k) / f.ab
	f["k_def"], f["iso_def"] = f.a_k / f.a_pa, (f.a_tb - f.a_h) / f.a_ab
	f["rs_disp"], f["ra_disp"] = g.rs.var() / g.rs.mean(), g.ra.var() / g.ra.mean()
	f["rs_pg"], f["ra_pg"] = f.rs / f.g, f.ra / f.g
	x = ((f.rs + f.ra) / f.g) ** 0.287
	f["pyth162"] = 162 * f.rs ** x / (f.rs ** x + f.ra ** x)
	p = load_pa(cols=["season", "batteam", "pitteam", "ev0", "runs"])
	hr = p[p.ev0 == "HR"]
	f["hr_run_share"] = (hr.groupby(["season", "batteam"]).runs.sum().rename_axis(KEY) / f.rs).reindex(f.index)
	f["hr_run_share_def"] = (hr.groupby(["season", "pitteam"]).runs.sum().rename_axis(KEY) / f.ra).reindex(f.index)
	return f


def fit_block(y: np.ndarray, X: np.ndarray) -> np.ndarray:
	return ols(np.column_stack([np.ones(len(y)), X]), y)


def reg(T: pd.DataFrame, ycol: str, xcols: list[str]) -> dict:
	out = {}
	fit = T[T.era == "fit"]
	b_fit = fit_block(fit[ycol].to_numpy(), fit[xcols].to_numpy())
	for name, sel in (("fit 1998-2014", T.era == "fit"), ("test 2015-2025", T.era == "test"), ("2023-2025", T.season >= 2023)):
		x = T[sel]
		y, X = x[ycol].to_numpy(), x[xcols].to_numpy()
		b = fit_block(y, X)
		bs = np.array([fit_block(y[k], X[k]) for k in (rng.integers(0, len(y), len(y)) for _ in range(NB))])
		r = {"n": int(len(y)), "sd_resid": round(float(y.std()), 3)}
		for i, c in enumerate(xcols):
			r[c] = {"slope": round(float(b[i + 1]), 3), "ci": ci(bs[:, i + 1])}
		pred = np.column_stack([np.ones(len(y)), X]) @ b_fit
		share = 1 - ((y - pred) ** 2).mean() / (y ** 2).mean()
		sb = []
		for _ in range(NB):
			k = rng.integers(0, len(y), len(y))
			sb.append(1 - ((y[k] - pred[k]) ** 2).mean() / (y[k] ** 2).mean())
		r["share_removed_with_fit_era_coefs"] = {"share": round(float(share), 4), "ci": ci(sb)}
		out[name] = r
	return out


def main() -> None:
	T = pd.read_parquet(SCR / "team_pred.parquet").set_index(KEY)
	f = features()
	T = T.join(f.drop(columns=["g"]))
	ps = pd.read_parquet(SCR / "ps.parquet")
	tsum = ps.groupby(["season", "team"])[["typegap", "style", "mix", "sit", "pa"]].sum()
	for c in ("typegap", "style", "mix", "sit"):
		x = tsum[c] - tsum.pa * (tsum[c].groupby(level="season").transform("sum") / tsum.pa.groupby(level="season").transform("sum"))
		T["w_" + c] = (x.reindex(T.index) * T.conv * 162 / T.g)
	T = T.reset_index()
	T = T[T.season != 2020].copy()
	T["era"] = np.where(T.season <= 2014, "fit", "test")
	feats = ["k_off", "iso_off", "contact_off", "k_def", "iso_def", "hr_run_share", "hr_run_share_def"]
	raw_sd = {}
	for c in feats + ["rs_disp", "ra_disp", "rs_pg", "ra_pg"]:
		T[c + "_c"] = T[c] - T.groupby("season")[c].transform("mean")
		sd = T.loc[T.era == "fit", c + "_c"].std()
		raw_sd[c] = round(float(sd), 4)
		T["z_" + c] = T[c + "_c"] / sd
	out = {"n": {"fit": int((T.era == "fit").sum()), "test": int((T.era == "test").sum()), "2023-2025": int((T.season >= 2023).sum())}, "fit_era_sd_of_feature": raw_sd,
		"corr_k_iso_offence": {e: round(float(np.corrcoef(T[T.era == e].z_k_off, T[T.era == e].z_iso_off)[0, 1]), 3) for e in ("fit", "test")}}
	rows, style = [], {}
	sets = {"K offence alone": ["z_k_off"], "contact offence alone": ["z_contact_off"], "ISO offence alone": ["z_iso_off"], "K given power, offence": ["z_k_off", "z_iso_off"],
		"K staff alone": ["z_k_def"], "K given power, staff": ["z_k_def", "z_iso_def"], "all four": ["z_k_off", "z_iso_off", "z_k_def", "z_iso_def"]}
	for sysn in ("v2", "v21"):
		for tgt in ("N2x", "N0", "real_162"):
			T[f"res_{sysn}_{tgt}"] = T[tgt] - T[sysn]
			for sname, xc in sets.items():
				r = reg(T, f"res_{sysn}_{tgt}", xc)
				style[f"{sysn} | {tgt} | {sname}"] = r
				for era, v in r.items():
					for c in xc:
						rows.append({"system": sysn, "target": tgt, "model": sname, "era": era, "feature": c[2:], "wins_per_sd": v[c]["slope"], "lo": v[c]["ci"][0], "hi": v[c]["ci"][1],
							"heldout_share_removed": v["share_removed_with_fit_era_coefs"]["share"], "share_lo": v["share_removed_with_fit_era_coefs"]["ci"][0], "share_hi": v["share_removed_with_fit_era_coefs"]["ci"][1], "n": v["n"]})
	out["style_regressions"] = style
	# Post hoc (declared after seeing the staff-K slope): since 2015 the WAR totals over-spread teams (slope 0.91),
	# and K rate goes with team quality. Add the system's own predicted wins as a control.
	ctrl = {}
	for sysn in ("v2", "v21"):
		T["q_" + sysn] = (T[sysn] - 81.0) / 10.0
		for tgt in ("N2x", "N0", "real_162"):
			for sname, xc in (("K staff + own predicted wins", ["z_k_def", "q_" + sysn]), ("K offence + own predicted wins", ["z_k_off", "q_" + sysn]), ("all four + own predicted wins", ["z_k_off", "z_iso_off", "z_k_def", "z_iso_def", "q_" + sysn])):
				r = reg(T, f"res_{sysn}_{tgt}", xc)
				ctrl[f"{sysn} | {tgt} | {sname}"] = {era: {c: v[c] for c in xc} for era, v in r.items()}
	out["style_regressions_controlling_team_quality_posthoc"] = ctrl
	out["corr_k_with_predicted_wins"] = {e: {"k_off": round(float(np.corrcoef(T[T.era == e].z_k_off, T[T.era == e].v2)[0, 1]), 3), "k_def": round(float(np.corrcoef(T[T.era == e].z_k_def, T[T.era == e].v2)[0, 1]), 3)} for e in ("fit", "test")}
	for k, v in ctrl.items():
		print(k, {era[:4]: {c: (x["slope"], x["ci"]) for c, x in r.items() if c.startswith("z_k")} for era, r in v.items()})
	print(out["corr_k_with_predicted_wins"])
	pd.DataFrame(rows).to_csv(RES / "q3_style_slopes.csv", index=False)
	# (b) candidate missing credit from the player-level terms: slope 1 expected if it is real team value
	cand = {}
	for c in ("w_typegap", "w_mix", "w_style", "w_sit"):
		cand[c] = {"sd_wins_fit": round(float(T.loc[T.era == "fit", c].std()), 3), "sd_wins_test": round(float(T.loc[T.era == "test", c].std()), 3)}
		for sysn in ("v2", "v21"):
			for tgt in ("N2x", "N0", "real_162"):
				cand[c][f"{sysn} | {tgt}"] = {k: {"slope": v[c]["slope"], "ci": v[c]["ci"]} for k, v in reg(T, f"res_{sysn}_{tgt}", [c]).items()}
	out["team_sums_of_player_terms_as_missing_credit"] = cand
	# (c) run distribution and wins per run
	T["luck"] = T.real_162 - T.pyth162
	rd = {}
	rd["scoring lumpiness (var/mean of runs per game) on K, HR-run share, runs per game: offence"] = reg(T, "rs_disp_c", ["z_k_off", "z_hr_run_share", "z_rs_pg"])
	rd["same, K alone + runs per game"] = reg(T, "rs_disp_c", ["z_k_off", "z_rs_pg"])
	rd["same, staff (runs allowed)"] = reg(T, "ra_disp_c", ["z_k_def", "z_hr_run_share_def", "z_ra_pg"])
	rd["actual minus Pythagorean wins on offence K"] = reg(T, "luck", ["z_k_off"])
	rd["actual minus Pythagorean wins on offence HR-run share"] = reg(T, "luck", ["z_hr_run_share"])
	rd["actual minus Pythagorean wins on offence K + HR-run share + staff K + staff HR-run share"] = reg(T, "luck", ["z_k_off", "z_hr_run_share", "z_k_def", "z_hr_run_share_def"])
	rd["actual minus Pythagorean wins on scoring lumpiness (own, allowed)"] = reg(T, "luck", ["z_rs_disp", "z_ra_disp"])
	out["run_distribution"] = rd
	lg = T.groupby("season").agg(k=("k_off", "mean"), hr_run_share=("hr_run_share", "mean"), rs_disp=("rs_disp", "mean"), rs_pg=("rs_pg", "mean"))
	out["league_by_era"] = {e: {c: round(float(lg[(lg.index >= a) & (lg.index <= b)][c].mean()), 4) for c in lg.columns} for e, (a, b) in {"1998-2014": (1998, 2014), "2015-2022": (2015, 2022), "2023-2025": (2023, 2025)}.items()}
	(RES / "q3_team.json").write_text(json.dumps(out, indent=1))
	t = pd.DataFrame(rows)
	print(t[t.model.isin(["K offence alone", "K given power, offence", "K staff alone", "K given power, staff"])].drop(columns=["share_lo", "share_hi", "n"]).to_string())
	print(json.dumps(cand, indent=0)[:6000])
	for k, v in rd.items():
		print(k)
		for era, r in v.items():
			print("  ", era, {c: (x["slope"], x["ci"]) if "slope" in x else x for c, x in r.items() if isinstance(x, dict)})
	print(out["league_by_era"], out["corr_k_iso_offence"], raw_sd)


if __name__ == "__main__":
	main()
