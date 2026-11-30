"""Outliers step 4: Gap E (neutral expected wins - v2 credited) repeats, so it is a lead. What is in it?

Candidates, each a piece the target and WAR handle differently:
  quality   over-spread: credited runs above average more extreme than neutral BaseRuns+ (calibration)
  seq       WAR's play-state leftovers follow real runs, the target does not (L_seq = Pythag - BaseRuns+)
  sched     the target divides by full opponent strength; WAR's schedule term uses fitted 0.60-0.62 shares
  park      the target divides runs by the park factor; WAR debits PA x league runs/PA x (pf - 1)
  side      offence vs run-prevention part of the runs gap
Each is fitted 1998-2014 and scored 2015-2025 (ex 2020); residual repeatability (odd/even days,
year to year, franchise) is shown after each control. Seed 20261130.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/outliers/s4_gapE.py
Writes results/gapE_sources.json
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "target-principles"))
sys.path.insert(0, str(AG / "war-v2"))
import ladder as tp  # noqa: E402
import v2  # noqa: E402

SCR, RES = HERE / "scratch", HERE / "results"
KEY = ["season", "team"]
RNG = np.random.default_rng(20261130)


def boot_r(a, b, nb=1000):
	m = np.isfinite(a) & np.isfinite(b)
	a, b = a[m], b[m]
	bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (RNG.integers(0, len(a), len(a)) for _ in range(nb))]
	return [round(float(np.corrcoef(a, b)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def pieces(tg: pd.DataFrame, lg: tp.League, keys: list[str]) -> pd.DataFrame:
	"""Neutral BaseRuns+ runs per side and the park-only / schedule-only versions of expected wins."""
	t = tg.join(lg.opp_rating, on=["season", "team", "opp"])
	agg = t.groupby(keys)[tp.LINE + ["a_" + c for c in tp.LINE]].sum()
	s = agg.index.get_level_values(0)
	mx = s.map(lg.multx).to_numpy()
	c = {k: agg[k].to_numpy(float) for k in tp.LINE}
	ca = {k: agg["a_" + k].to_numpy(float) for k in tp.LINE}
	op, dp = tp._plus(c, mx), tp._plus(ca, mx)
	lgpg = s.map(lg.lg_pg).to_numpy()
	g = t.groupby(keys).size().to_numpy(float)
	pf = t.groupby(keys).pf.mean().to_numpy()
	so, sd = t.groupby(keys).o_ra.mean().to_numpy() / lgpg, t.groupby(keys).o_rs.mean().to_numpy() / lgpg
	out = pd.DataFrame(index=agg.index)
	out["N2x"] = tp.pyth(op / (pf * so), dp / (pf * sd), g)
	out["parkonly"] = tp.pyth(op / pf, dp / pf, g)
	out["P2x"] = tp.pyth(op, dp, g)
	out["W_sched"] = out.N2x - out.parkonly  # what the schedule step of the target moves
	out["W_park"] = out.parkonly - out.P2x
	out["n_rs162"] = (op / (pf * so) / g - lgpg) * 162
	out["n_ra162"] = (dp / (pf * sd) / g - lgpg) * 162
	out["opp_o"], out["opp_d"] = so, sd
	return out


def main() -> None:
	d = pd.read_parquet(SCR / "merged.parquet")
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	lg = tp.League(tg)
	pc = pieces(tg, lg, KEY).reset_index()
	d = d.merge(pc[KEY + ["W_sched", "W_park", "n_rs162", "n_ra162", "opp_o", "opp_d"]], on=KEY)
	# WAR's own schedule and park terms, from war-v2's component parts (runs, team total)
	R = v2.Rows()
	cfg = v2.ladder()[-1][1]
	sched_b = R.bat.groupby(KEY).sched.sum()
	sched_p = R.pit.groupby(KEY).sched.sum()
	cc = pd.read_parquet(AG / "war-v2" / "scratch" / "season_consts.parquet").set_index("season")
	conv = d.season.map(1.0 / (cc.rpw + cc.r_hi * cc.b_struct)).to_numpy()
	d["war_sched_w"] = (d.set_index(KEY).index.map(sched_b + sched_p).to_numpy()) * conv * 162 / d.g
	# runs gap by side: offence = neutral runs scored above league - credited offence; defence likewise
	d["E_off"] = conv * (d.n_rs162 - d.t_off * 162 / d.g)
	d["E_def"] = conv * (-d.n_ra162 - (d.t_pit + d.t_fld) * 162 / d.g)
	d["E_pos"] = -conv * d.t_posadj * 162 / d.g
	d["E_check"] = d.E_conv + d.E_off + d.E_def + d.E_pos - d.gapE
	d["q_off"] = d.t_off * 162 / d.g * conv
	d["q_def"] = (d.t_pit + d.t_fld) * 162 / d.g * conv
	d["sched_gap"] = d.W_sched - d.war_sched_w  # schedule wins the target removes minus those WAR removes
	m = d[d.season != 2020].reset_index(drop=True)
	fit, test = (m.season <= 2014).to_numpy(), (m.season >= 2015).to_numpy()
	js = {"identity check: max |E_conv + E_off + E_def + E_pos - gapE|": float(m.E_check.abs().max()),
		"SD (wins/162)": {k: round(float(m[k].std()), 3) for k in ("gapE", "E_off", "E_def", "E_conv", "W_sched", "war_sched_w", "sched_gap", "W_park", "L_seq")},
		"corr with gapE [r, lo, hi]": {k: boot_r(m[k].to_numpy(float), m.gapE.to_numpy(float)) for k in ("E_off", "E_def", "E_conv", "q_off", "q_def", "quality", "L_seq", "L_ctx", "W_sched", "war_sched_w", "sched_gap", "W_park", "pf")},
		"corr of E_off with q_off; E_def with q_def": [boot_r(m.E_off.to_numpy(), m.q_off.to_numpy()), boot_r(m.E_def.to_numpy(), m.q_def.to_numpy())]}
	# nested models, fit 1998-2014, scored 2015-2025
	y = m.gapE.to_numpy()
	models = {"quality": ["quality"], "offence and defence quality": ["q_off", "q_def"], "+ L_seq": ["q_off", "q_def", "L_seq"], "+ schedule gap": ["q_off", "q_def", "L_seq", "sched_gap"],
		"+ park step": ["q_off", "q_def", "L_seq", "sched_gap", "W_park"]}
	res = {}
	resid = {}
	for name, cols in models.items():
		X = np.column_stack([np.ones(len(m))] + [m[c].to_numpy(float) for c in cols])
		b = np.linalg.lstsq(X[fit], y[fit], rcond=None)[0]
		e = y - X @ b
		yt, et = y[test], e[test]
		bs = []
		for _ in range(1000):
			i = RNG.integers(0, len(yt), len(yt))
			bs.append(1 - np.sum(et[i] ** 2) / np.sum((yt[i] - yt[i].mean()) ** 2))
		res[name] = {"coef": dict(zip(["const"] + cols, [round(float(v), 4) for v in b])), "heldout R2 [lo, hi]": [round(1 - float(np.sum(et ** 2) / np.sum((yt - yt.mean()) ** 2)), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
			"heldout RMSE": round(float(np.sqrt(np.mean(et ** 2))), 3)}
		resid[name] = e
	js["models (fit 1998-2014, test 2015-2025)"] = res
	js["gapE RMSE on test with nothing"] = round(float(np.sqrt(np.mean(y[test] ** 2))), 3)
	# repeatability of what is left after each model: year to year and franchise
	rep = {}
	for name, e in {"raw": y, **resid}.items():
		z = m[KEY].copy()
		z["e"] = e
		n = z.copy()
		n["season"] -= 1
		zz = z.merge(n, on=KEY, suffixes=("", "_n"))
		zz = zz[zz.season != 2019]
		fr = z.groupby("team").e.transform("mean").var() / z.e.var()
		rep[name] = {"year-to-year r [r, lo, hi]": boot_r(zz.e.to_numpy(), zz.e_n.to_numpy()), "franchise share (shuffled ~0.04)": round(float(fr), 3)}
	js["repeatability of the remainder"] = rep
	# by era: slope of gapE on quality
	for lab, msk in (("1998-2005", m.season <= 2005), ("2006-2014", (m.season >= 2006) & (m.season <= 2014)), ("2015-2019", (m.season >= 2015) & (m.season <= 2019)), ("2021-2025", m.season >= 2021)):
		q, g_ = m.quality[msk].to_numpy(), m.gapE[msk].to_numpy()
		js.setdefault("slope of gapE on quality by era", {})[lab] = round(float(np.polyfit(q, g_, 1)[0]), 3)
	# franchise means of the remainder after the fullest model
	z = m[KEY].copy()
	z["e"] = resid["+ park step"]
	fm = z.groupby("team").e.mean()
	js["franchise mean remainder after the fullest model: 5 lowest, 5 highest"] = {**fm.nsmallest(5).round(2).to_dict(), **fm.nlargest(5).round(2).to_dict()}
	# the gapE outlier teams: share of each one's gapE the fullest model explains
	L = pd.read_csv(RES / "lists.csv")
	X = np.column_stack([np.ones(len(m))] + [m[c].to_numpy(float) for c in models["+ park step"]])
	b = np.linalg.lstsq(X[fit], y[fit], rcond=None)[0]
	m["fitted"] = X @ b
	m["fit_quality"] = np.column_stack([np.ones(len(m)), m.quality]) @ np.linalg.lstsq(np.column_stack([np.ones(len(m)), m.quality])[fit], y[fit], rcond=None)[0]
	sh = {}
	for lst in ("gapE_top", "gapE_bottom"):
		k = L[L.list == lst][KEY].merge(m, on=KEY)
		sh[lst] = {"mean gapE": round(float(k.gapE.mean()), 2), "mean explained by quality alone": round(float(k.fit_quality.mean()), 2), "mean explained by fullest model": round(float(k.fitted.mean()), 2),
			"teams": {f"{int(r.season)} {r.team}": [round(r.gapE, 1), round(r.fit_quality, 1), round(r.fitted, 1), round(r.E_off, 1), round(r.E_def, 1), round(r.sched_gap, 1), round(r.W_park, 1)] for _, r in k.iterrows()}}
	js["gapE outliers: [gapE, explained by quality, by fullest model, E_off, E_def, schedule gap, park step]"] = sh
	(RES / "gapE_sources.json").write_text(json.dumps(js, indent="\t") + "\n")
	m.to_parquet(SCR / "merged_e.parquet")
	print(json.dumps(js, indent=1))


if __name__ == "__main__":
	main()
