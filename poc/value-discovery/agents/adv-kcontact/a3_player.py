"""adv-kcontact player-level checks (own code, own data from a1_build.py).

Part A. Do hitters strike out less when it matters? Per hitter: K rate with a man on third and fewer than
two outs minus his K rate in all other states, net of the league's same difference that season.
Sample: non-pitcher batters, no intentional walks, no bunts. Reliability: odd/even games (the hitter's
own game sequence). Pooled per hitter over each era (careers), so the sample is large. True-skill SD =
sqrt(cov(odd, even)) (each half measures the same true difference). Bootstrap over hitters.
Positive control: overall K rate, same design.

Part B. The out-type gap: the season-average run value of a ground out / fly out / liner (out class =
non-hit ball in play, no error, not sacrifice fly, not fielder's choice) minus the flat out price.
Per regular (400+ PA, ex 2020) runs per 600 PA; odd/even r; year-to-year r for movers and stayers.
Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-kcontact/a3_player.py
"""
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
rng = np.random.default_rng(11)
NB = 500


def r_(a, b):
	m = np.isfinite(a) & np.isfinite(b)
	return float(np.corrcoef(a[m], b[m])[0, 1])


def pct(x):
	return [round(float(np.percentile(x, 2.5)), 4), round(float(np.percentile(x, 97.5)), 4)]


def load():
	cols = ["season", "gid", "batteam", "batter", "bat_f", "s_pre", "cls", "rv", "roe", "sf", "fc", "hittype", "iw"]
	d = pd.concat([pd.read_parquet(SCR / f"pa_{y}.parquet", columns=cols) for y in range(1998, 2026) if y != 2020], ignore_index=True)
	d = d[d.bat_f != 1]
	g = d.groupby(["season", "batter"]).gid.transform(lambda s: pd.factorize(s)[0])
	d["odd"] = (g % 2).astype(np.int8)
	d["era"] = np.where(d.season <= 2014, "fit 1998-2014", "test 2015-2025")
	return d


def partA(d):
	x = d[(d.iw == 0) & (d.cls != "BU")].copy()
	x["k"] = (x.cls == "K").astype(float)
	x["r3"] = (((x.s_pre // 3) & 4) > 0) & ((x.s_pre % 3) < 2)
	lg = x.groupby(["season", "r3"]).k.mean().unstack()
	x["lgk"] = np.where(x.r3, x.season.map(lg[True]), x.season.map(lg[False]))
	x["kd"] = x.k - x.lgk  # K above league for that season and state group
	out = {}
	for era in ("fit 1998-2014", "test 2015-2025"):
		y = x[x.era == era]
		a = y.groupby(["batter", "odd", "r3"]).agg(n=("k", "size"), e=("kd", "sum")).unstack(["odd", "r3"])
		n = a["n"].fillna(0)
		e = a["e"].fillna(0)
		ok = (n[(0, True)] >= 60) & (n[(1, True)] >= 60) & (n[(0, False)] >= 300) & (n[(1, False)] >= 300)
		n, e = n[ok], e[ok]
		dif = {h: (e[(h, True)] / n[(h, True)] - e[(h, False)] / n[(h, False)]).to_numpy() for h in (0, 1)}
		ov = {h: ((e[(h, True)] + e[(h, False)]) / (n[(h, True)] + n[(h, False)])).to_numpy() for h in (0, 1)}
		N = len(dif[0])

		def stats(k):
			a0, a1, o0, o1 = dif[0][k], dif[1][k], ov[0][k], ov[1][k]
			c = np.cov(a0, a1)[0, 1]
			return [np.corrcoef(a0, a1)[0, 1], np.sign(c) * np.sqrt(abs(c)), np.corrcoef(o0, o1)[0, 1], np.sqrt(max(np.cov(o0, o1)[0, 1], 0)), np.mean((a0 + a1) / 2)]

		s0 = stats(np.arange(N))
		bs = np.array([stats(rng.integers(0, N, N)) for _ in range(NB)])
		r3pa = float((n[(0, True)] + n[(1, True)]).sum() / (n.sum(axis=1)).sum() * 600)
		out[era] = {"hitters": N, "median_r3_PA_per_hitter": float((n[(0, True)] + n[(1, True)]).median()),
			"mean_diff_K_r3_minus_other_vs_league": [round(s0[4], 4)] + pct(bs[:, 4]),
			"odd_even_r_of_difference": [round(s0[0], 3)] + pct(bs[:, 0]),
			"true_sd_of_difference (sqrt cov odd,even)": [round(s0[1], 4)] + pct(bs[:, 1]),
			"control: odd_even_r overall K rate": [round(s0[2], 3)] + pct(bs[:, 2]),
			"control: true_sd overall K rate": [round(s0[3], 4)] + pct(bs[:, 3]),
			"r3_lt2_PA_per_600": round(r3pa, 1)}
	return out


def partB(d):
	o = d[(d.cls == "C") & (d.roe == 0) & (d.sf == 0) & (d.fc == 0)].copy()
	o["typ"] = np.select([o.hittype == "G", o.hittype.isin(["F", "P"]), o.hittype == "L"], ["G", "F", "L"], "U")
	flat = o.groupby("season").rv.mean()
	tp = o.groupby(["season", "typ"]).rv.mean()
	o["gap"] = tp.reindex(pd.MultiIndex.from_frame(o[["season", "typ"]])).to_numpy() - o.season.map(flat).to_numpy()
	lg = (tp - flat.reindex(tp.index.get_level_values(0)).to_numpy()).unstack()
	league = {era: lg[lg.index <= 2014].mean().round(4).to_dict() if era == "fit" else lg[lg.index >= 2015].mean().round(4).to_dict() for era in ("fit", "test")}
	pa = d.groupby(["season", "batter"]).size().rename("pa")
	teams = d.groupby(["season", "batter"]).batteam.agg(["nunique", "first"])
	g = o.groupby(["season", "batter"]).gap.sum().rename("gap")
	h = o.groupby(["season", "batter", "odd"]).gap.sum().unstack().fillna(0)
	hp = d.groupby(["season", "batter", "odd"]).size().unstack().fillna(0)
	S = pd.concat([pa, g, teams], axis=1).fillna({"gap": 0})
	S = S[S.pa >= 400]
	S["g600"] = S.gap / S.pa * 600
	hh = (h / hp.reindex(h.index)).reindex(S.index)
	res = {"league_gap_runs_per_out (type minus flat)": league}
	nx = S[["g600", "nunique", "first"]].reset_index()
	nx["season"] -= 1
	yy = S.reset_index().merge(nx, on=["season", "batter"], suffixes=("", "_n"))
	for era, sel in (("fit 1998-2014", S.index.get_level_values(0) <= 2014), ("test 2015-2025", S.index.get_level_values(0) >= 2015)):
		x = S[sel]
		y = yy[(yy.season <= 2014) if era.startswith("fit") else (yy.season >= 2015)]
		mv = y[(y["nunique"] == 1) & (y["nunique_n"] == 1) & (y["first"] != y.first_n)]
		st = y[(y["nunique"] == 1) & (y["nunique_n"] == 1) & (y["first"] == y.first_n)]
		bs = []
		for _ in range(NB):
			k = rng.integers(0, len(mv), len(mv))
			bs.append(r_(mv.g600.to_numpy()[k], mv.g600_n.to_numpy()[k]))
		res[era] = {"n": int(len(x)), "sd_per600": round(float(x.g600.std()), 3), "odd_even_r": round(r_(hh.loc[x.index, 0].to_numpy(), hh.loc[x.index, 1].to_numpy()), 3),
			"movers_r": [round(r_(mv.g600.to_numpy(), mv.g600_n.to_numpy()), 3)] + pct(bs), "n_movers": int(len(mv)), "stayers_r": round(r_(st.g600.to_numpy(), st.g600_n.to_numpy()), 3)}
	return res


if __name__ == "__main__":
	d = load()
	out = {"A_K_when_it_matters": partA(d)}
	print(json.dumps(out, indent=1), flush=True)
	out["B_out_type_gap"] = partB(d)
	print(json.dumps(out["B_out_type_gap"], indent=1), flush=True)
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "a3_player.json").write_text(json.dumps(out, indent=1))
