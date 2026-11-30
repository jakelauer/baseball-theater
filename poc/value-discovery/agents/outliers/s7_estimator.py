"""Outliers step 7: is the repeatable rest of Gap E the two run estimators disagreeing?

The target counts runs with BaseRuns+ (every out the same; walks and errors like singles without
the advance; steals, caught stealing, double plays, wild pitches added). WAR counts them with the
season's linear weights from run expectancy (a strikeout worth less than a ball-in-play out, an
intentional walk less than a walk, each hit type its own value). Same events, different prices.
EST = (BaseRuns+ runs - linear-weight runs) of a team's own events, each above its season's mean
team, in wins per 162 at v2's rate; offence + defence (defence sign flipped). Raw, before park and
schedule. If EST explains the rest of Gap E, that rest is the target's arithmetic, not missing credit.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/outliers/s7_estimator.py
Writes results/estimator.json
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
import ladder as tp  # noqa: E402

SCR, RES = HERE / "scratch", HERE / "results"
KEY = ["season", "team"]
RNG = np.random.default_rng(20261130)
LWF = pathlib.Path(__file__).resolve().parents[4] / "poc" / "war" / "results" / "linear_weights_by_season.csv"


def boot_r(a, b, nb=1000):
	ok = np.isfinite(a) & np.isfinite(b)
	a, b = a[ok], b[ok]
	bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (RNG.integers(0, len(a), len(a)) for _ in range(nb))]
	return [round(float(np.corrcoef(a, b)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	lg = tp.League(tg)
	lw = pd.read_csv(LWF).set_index("season")
	agg = tg.groupby(KEY)[tp.LINE + ["a_" + c for c in tp.LINE]].sum()
	s = agg.index.get_level_values(0)
	mx = s.map(lg.multx).to_numpy()
	g = tg.groupby(KEY).size().to_numpy(float)
	cc = pd.read_parquet(AG / "war-v2" / "scratch" / "season_consts.parquet").set_index("season")
	conv = s.map(1.0 / (cc.rpw + cc.r_hi * cc.b_struct)).to_numpy()
	out = pd.DataFrame(index=agg.index)
	for side, p, sign in (("o", "", 1), ("d", "a_", -1)):
		c = {k: agg[p + k].to_numpy(float) for k in tp.LINE}
		br = tp._plus(c, mx)
		outs = c["ab"] - c["h"] - c["k"] - c["roe"]  # ball-in-play outs (sacrifices and other outs not in the line)
		W = lambda k: s.map(lw[k]).to_numpy()
		lwr = (W("1B") * c["single"] + W("2B") * c["double"] + W("3B") * c["triple"] + W("HR") * c["hr"] + W("BB") * c["walk"] + W("HBP") * c["hbp"]
			+ W("K") * c["k"] + W("OUT") * outs + W("ROE") * c["roe"])
		dfm = pd.DataFrame({"br": br / g, "lw": lwr / g, "s": s})
		dfm["br_rel"] = dfm.br - dfm.groupby("s").br.transform("mean")
		dfm["lw_rel"] = dfm.lw - dfm.groupby("s").lw.transform("mean")
		out[f"EST_{side}"] = sign * conv * (dfm.br_rel - dfm.lw_rel).to_numpy() * 162
		out[f"k_{side}"] = c["k"] / c["pa"]
	out["EST"] = out.EST_o + out.EST_d
	m = pd.read_parquet(SCR / "merged_dl.parquet").merge(out.reset_index(), on=KEY)
	fit, test = (m.season <= 2014).to_numpy(), (m.season >= 2015).to_numpy()
	js = {"SD (wins/162)": {k: round(float(m[k].std()), 3) for k in ("EST_o", "EST_d", "EST")},
		"corr [r, lo, hi]": {"EST_o vs E_off": boot_r(m.EST_o.to_numpy(), m.E_off.to_numpy()), "EST_d vs E_def": boot_r(m.EST_d.to_numpy(), m.E_def.to_numpy()), "EST vs gapE": boot_r(m.EST.to_numpy(), m.gapE.to_numpy()),
			"EST vs step-5 remainder": boot_r(m.EST.to_numpy(), m.resid_6.to_numpy()), "EST_d vs defence strikeout rate": boot_r(m.EST_d.to_numpy(), m.k_d.to_numpy()), "EST_o vs offence strikeout rate": boot_r(m.EST_o.to_numpy(), m.k_o.to_numpy())}}
	y = m.gapE.to_numpy()
	res = {}
	for name, cols in (("EST", ["EST"]), ("EST + quality", ["EST", "quality"]), ("EST + quality + L_seq + sched_gap + W_park", ["EST", "quality", "L_seq", "sched_gap", "W_park"]),
			("... + D_dp", ["EST", "quality", "L_seq", "sched_gap", "W_park", "D_dp"]), ("... + O_adv", ["EST", "quality", "L_seq", "sched_gap", "W_park", "D_dp", "O_adv"])):
		X = np.column_stack([np.ones(len(m))] + [m[c].to_numpy(float) for c in cols])
		b = np.linalg.lstsq(X[fit], y[fit], rcond=None)[0]
		e = y - X @ b
		yt, et = y[test], e[test]
		bs = []
		for _ in range(1000):
			i = RNG.integers(0, len(yt), len(yt))
			bs.append(1 - np.sum(et[i] ** 2) / np.sum((yt[i] - yt[i].mean()) ** 2))
		z = m[KEY].copy()
		z["e"] = e
		n = z.copy()
		n["season"] -= 1
		zz = z.merge(n, on=KEY, suffixes=("", "_n"))
		zz = zz[zz.season != 2019]
		res[name] = {"coef": dict(zip(["const"] + cols, [round(float(v), 3) for v in b])), "heldout R2 [lo, hi]": [round(1 - float(np.sum(et ** 2) / np.sum((yt - yt.mean()) ** 2)), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
			"remainder SD": round(float(np.std(e)), 3), "remainder year-to-year r": boot_r(zz.e.to_numpy(), zz.e_n.to_numpy()), "remainder franchise share (shuffled ~0.04)": round(float(z.groupby("team").e.transform("mean").var() / z.e.var()), 3)}
		m["final_resid"] = e
	js["models (fit 1998-2014, test 2015-2025)"] = res
	fm = m.groupby("team").final_resid.mean()
	js["franchise mean remainder (last model): 5 lowest, 5 highest"] = {**fm.nsmallest(5).round(2).to_dict(), **fm.nlargest(5).round(2).to_dict()}
	L = pd.read_csv(RES / "lists.csv")
	tab = {}
	for lst in ("gapE_top", "gapE_bottom"):
		k = L[L.list == lst][KEY].merge(m, on=KEY)
		tab[lst] = {"mean gapE": round(float(k.gapE.mean()), 2), "mean EST": round(float(k.EST.mean()), 2), "mean remainder (last model)": round(float(k.final_resid.mean()), 2),
			"teams [gapE, EST_o, EST_d, remainder]": {f"{int(r.season)} {r.team}": [round(r.gapE, 1), round(r.EST_o, 1), round(r.EST_d, 1), round(r.final_resid, 1)] for _, r in k.iterrows()}}
	js["gapE outliers"] = tab
	m.to_parquet(SCR / "merged_est.parquet")
	(RES / "estimator.json").write_text(json.dumps(js, indent="\t") + "\n")
	print(json.dumps(js, indent=1))


if __name__ == "__main__":
	main()
