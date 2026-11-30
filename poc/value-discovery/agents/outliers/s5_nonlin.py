"""Outliers step 5: how much of Gap E's runs part is BaseRuns' curve itself (team context of runs)?

Linear weights give every event the league-average value. BaseRuns+ gives an event more value on a
team that puts more men on base (and a pitching staff that allows few baserunners gets more value from
each out). For each team side: nonlinear part = BaseRuns+(team events) - its linearisation at the
season's average team (the exact gradient, taken numerically), converted to wins at v2's rate and
divided by the same park x opponent factor the target uses. If Gap E's runs part is mostly this, the
miss is the target's arithmetic (the "team context" of an event), not an uncredited player skill.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/outliers/s5_nonlin.py
Writes results/nonlin.json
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
IND = ["single", "double", "triple", "hr", "walk", "hbp", "o", "sb", "cs", "gdp", "roe", "wpx"]


def F(x: dict, m):
	h = x["single"] + x["double"] + x["triple"] + x["hr"]
	tb = x["single"] + 2 * x["double"] + 3 * x["triple"] + 4 * x["hr"]
	return tp.baseruns_plus(h, tb, x["hr"], x["walk"] + x["hbp"], h + x["o"], x["sb"], x["cs"], x["gdp"], x["roe"], x["wpx"], m)


def boot_r(a, b, nb=1000):
	bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (RNG.integers(0, len(a), len(a)) for _ in range(nb))]
	return [round(float(np.corrcoef(a, b)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	lg = tp.League(tg)
	tg["o"], tg["a_o"] = tg.ab - tg.h, tg.a_ab - tg.a_h
	agg = tg.groupby(KEY)[[p + k for p in ("", "a_") for k in IND]].sum()
	s = agg.index.get_level_values(0)
	mx = s.map(lg.multx).to_numpy()
	nl = {}
	for side, p in (("o", ""), ("d", "a_")):
		x = {k: agg[p + k].to_numpy(float) for k in IND}
		mean = {k: pd.Series(x[k]).groupby(s.to_numpy()).transform("mean").to_numpy() for k in IND}
		f0 = F(mean, mx)
		lin = f0.copy()
		for k in IND:
			eps = 1.0
			up = dict(mean)
			up[k] = mean[k] + eps
			lin = lin + (F(up, mx) - f0) / eps * (x[k] - mean[k])
		nl[side] = F(x, mx) - lin
	d = pd.read_parquet(SCR / "merged_e.parquet").set_index(KEY)
	cc = pd.read_parquet(AG / "war-v2" / "scratch" / "season_consts.parquet").set_index("season")
	idx = d.index
	g = d.g.to_numpy()
	conv = idx.get_level_values(0).map(1.0 / (cc.rpw + cc.r_hi * cc.b_struct)).to_numpy()
	pf = d.pf.to_numpy()
	for side, sign, opp in (("o", 1, "opp_o"), ("d", -1, "opp_d")):
		v = pd.Series(nl[side], index=agg.index).reindex(idx).to_numpy()
		d[f"NL_{side}"] = sign * conv * v / (pf * d[opp].to_numpy()) * 162 / g
	d["NL"] = d.NL_o + d.NL_d
	d["E_off_rest"] = d.E_off - d.NL_o
	d["E_def_rest"] = d.E_def - d.NL_d
	d["E_rest"] = d.gapE - d.NL - d.E_conv
	m = d.reset_index()
	m = m[m.season != 2020].reset_index(drop=True)
	fit, test = (m.season <= 2014).to_numpy(), (m.season >= 2015).to_numpy()
	js = {"SD (wins/162)": {k: round(float(m[k].std()), 3) for k in ("gapE", "NL_o", "NL_d", "NL", "E_off", "E_off_rest", "E_def", "E_def_rest", "E_rest")},
		"corr [r, lo, hi]": {"NL_o vs E_off": boot_r(m.NL_o.to_numpy(), m.E_off.to_numpy()), "NL_d vs E_def": boot_r(m.NL_d.to_numpy(), m.E_def.to_numpy()), "NL vs gapE": boot_r(m.NL.to_numpy(), m.gapE.to_numpy()),
			"NL vs quality": boot_r(m.NL.to_numpy(), m.quality.to_numpy()), "E_rest vs quality": boot_r(m.E_rest.to_numpy(), m.quality.to_numpy()), "E_rest vs L_seq": boot_r(m.E_rest.to_numpy(), m.L_seq.to_numpy()),
			"E_rest vs sched_gap": boot_r(m.E_rest.to_numpy(), m.sched_gap.to_numpy())}}
	# share of gapE variance: held-out regression gapE ~ NL (+ the step-4 terms)
	y = m.gapE.to_numpy()
	out = {}
	for name, cols in (("NL", ["NL"]), ("NL + E_conv", ["NL", "E_conv"]), ("NL + E_conv + L_seq + sched_gap + W_park", ["NL", "E_conv", "L_seq", "sched_gap", "W_park"]),
			("... + quality", ["NL", "E_conv", "L_seq", "sched_gap", "W_park", "quality"])):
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
		out[name] = {"coef": dict(zip(["const"] + cols, [round(float(v), 3) for v in b])), "heldout R2 [lo, hi]": [round(1 - float(np.sum(et ** 2) / np.sum((yt - yt.mean()) ** 2)), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)],
			"remainder year-to-year r": boot_r(zz.e.to_numpy(), zz.e_n.to_numpy()), "remainder franchise share (shuffled ~0.04)": round(float(z.groupby("team").e.transform("mean").var() / z.e.var()), 3),
			"remainder SD": round(float(np.std(e)), 3)}
		m[f"resid_{len(cols)}"] = e
	js["models (fit 1998-2014, test 2015-2025)"] = out
	fm = m.groupby("team").resid_6.mean()
	js["franchise mean remainder (full model): 5 lowest, 5 highest"] = {**fm.nsmallest(5).round(2).to_dict(), **fm.nlargest(5).round(2).to_dict()}
	L = pd.read_csv(RES / "lists.csv")
	tab = {}
	for lst in ("gapE_top", "gapE_bottom"):
		k = L[L.list == lst][KEY].merge(m, on=KEY)
		tab[lst] = {"mean gapE": round(float(k.gapE.mean()), 2), "mean NL (BaseRuns curve)": round(float(k.NL.mean()), 2), "mean E_conv": round(float(k.E_conv.mean()), 2), "mean remainder after full model": round(float(k.resid_6.mean()), 2),
			"teams [gapE, NL_o, NL_d, E_conv, L_seq, sched_gap, remainder]": {f"{int(r.season)} {r.team}": [round(r.gapE, 1), round(r.NL_o, 1), round(r.NL_d, 1), round(r.E_conv, 1), round(r.L_seq, 1), round(r.sched_gap, 1), round(r.resid_6, 1)] for _, r in k.iterrows()}}
	js["gapE outliers"] = tab
	# MIN: the most persistent franchise. Its defence-side traits vs league (z), all seasons
	tr = pd.read_parquet(SCR / "merged.parquet")
	tg2 = tg.groupby(KEY)[["a_k", "a_walk", "a_hr", "a_pa", "a_gdp", "a_sb", "a_roe", "a_bip_h", "a_bip_n", "k", "walk", "pa"]].sum()
	rates = pd.DataFrame({"k_allowed": tg2.a_k / tg2.a_pa, "bb_allowed": tg2.a_walk / tg2.a_pa, "hr_allowed": tg2.a_hr / tg2.a_pa, "gdp_allowed": tg2.a_gdp / tg2.a_pa, "sb_allowed": tg2.a_sb / tg2.a_pa}).reset_index()
	m = m.merge(rates, on=KEY)
	for k in ("k_allowed", "bb_allowed", "hr_allowed", "gdp_allowed", "sb_allowed"):
		js.setdefault("corr of the full-model remainder with defence rates (all)", {})[k] = boot_r(m[k].to_numpy(), m.resid_6.to_numpy())
	zt = {k: round(float(((m[k] - m.groupby("season")[k].transform("mean")) / m[k].std())[m.team == "MIN"].mean()), 2) for k in ("k_allowed", "bb_allowed", "hr_allowed", "gdp_allowed", "sb_allowed")}
	js["Minnesota 1998-2025 mean z (within season) of defence rates"] = zt
	(RES / "nonlin.json").write_text(json.dumps(js, indent="\t") + "\n")
	m.to_parquet(SCR / "merged_nl.parquet")
	print(json.dumps(js, indent=1))


if __name__ == "__main__":
	main()
