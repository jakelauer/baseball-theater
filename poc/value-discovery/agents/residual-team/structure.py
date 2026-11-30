"""residual-team step 3: size, structure and noise floor of each residual layer.

Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/residual-team/structure.py
Writes results/structure.json.

 a) each layer: mean, SD, RMS by era; odd/even reliability; year-to-year r (same franchise)
 b) noise floor: SD of each layer when a team's own games are resampled with replacement (200 draws)
 c) the exact split of R1x into curve shape, offence runs gap, defence runs gap
 d) R3: the calibration slope split exactly into each layer's slope on predicted wins
 e) variance by franchise / season / league; persistence against roster continuity
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

import lib

sys.path.insert(0, str(lib.AG / "war-v2"))
sys.path.insert(0, str(lib.AG / "target-principles"))
import ladder as tp  # noqa: E402
import v2  # noqa: E402

KEY = lib.KEY
PARTS = ["R2", "L1", "L2o", "L2d", "Lctx", "R1x", "R10", "C_shape", "G_off", "G_def", "G_other"]
NB_GAME = 200


def r_ci(x: np.ndarray, y: np.ndarray) -> list[float]:
	ok = np.isfinite(x) & np.isfinite(y)
	x, y = x[ok], y[ok]
	lo, hi = lib.boot_ci(lambda i: np.corrcoef(x[i], y[i])[0, 1], len(x), 1000)
	return [round(float(np.corrcoef(x, y)[0, 1]), 3), round(lo, 3), round(hi, 3), int(len(x))]


def add_split(d: pd.DataFrame) -> pd.DataFrame:
	"""Apply lib.load's R1x split to a table that has targets + sums (used for halves and game bootstraps)."""
	c = pd.read_parquet(lib.AG / "war-v2" / "scratch" / "season_consts.parquet").set_index("season")
	conv = d.season.map(1.0 / (c.rpw + c.r_hi * c.b_struct)).to_numpy()
	rsn, ran = d.plus_rs / d.adj_o / d.g, d.plus_ra / d.adj_d / d.g
	d["C_shape"] = d.N2x - (81 + conv * 162 * (rsn - ran))
	d["G_off"] = conv * 162 * ((rsn - d.mo) - d.off / d.g)
	d["G_def"] = conv * 162 * (-(ran - d.md) - (d.pit + d.fld) / d.g)
	d["G_other"] = d.R1x - d.C_shape - d.G_off - d.G_def
	return d


def game_boot(d: pd.DataFrame) -> dict:
	"""Noise floor: resample each team-season's games with replacement; league constants, park and
	opponent ratings stay fixed. SD of each layer across draws, pooled (root mean square over team-seasons)."""
	tg = pd.read_parquet(lib.SCR / "tg.parquet")
	tg = tg[tg.season != 2020].reset_index(drop=True)
	lg = tp.League(tg)
	grp = tg.groupby(KEY, sort=True).indices
	rng = np.random.default_rng(lib.SEED)
	sums = ["waa", "war", "off", "pit", "fld"]
	base = d.set_index(KEY)[["mo", "md"]]
	acc = {p: [] for p in PARTS}
	for b in range(NB_GAME):
		idx = np.concatenate([rng.choice(ix, len(ix)) for ix in grp.values()])
		t = tg.iloc[idx]
		T = tp.targets(t, lg, KEY)
		w = t.groupby(KEY)[sums].sum()
		o = T.join(w)
		o["pred"] = (0.5 - v2.REP_WINPCT) * 162 + o.war * 162 / o.g
		o["R1x"], o["R10"], o["R2"] = o.N2x - o.pred, o.N0 - o.pred, o.real - o.pred
		t2 = t.join(lg.opp_rating, on=["season", "team", "opp"])
		a = t2.groupby(KEY)[["pf", "o_rs", "o_ra"]].mean()
		lgpg = o.index.get_level_values("season").map(lg.lg_pg).to_numpy()
		o["adj_o"], o["adj_d"] = (a.pf * a.o_ra).to_numpy() / lgpg, (a.pf * a.o_rs).to_numpy() / lgpg
		o = o.join(base).reset_index()
		o = add_split(o)
		for p in PARTS:
			acc[p].append(o[p].to_numpy())
	out = {}
	for p in PARTS:
		m = np.vstack(acc[p])  # draws x team-seasons
		out[p] = round(float(np.sqrt(np.mean(m.var(axis=0, ddof=1)))), 3)
	return out


def main() -> None:
	lib.RES.mkdir(exist_ok=True)
	d = lib.load()
	rsn, ran = d.plus_rs / d.adj_o / d.g, d.plus_ra / d.adj_d / d.g
	d["mo"] = (rsn * d.g).groupby(d.season).transform("sum") / d.g.groupby(d.season).transform("sum")
	d["md"] = (ran * d.g).groupby(d.season).transform("sum") / d.g.groupby(d.season).transform("sum")
	assert float((d.R2 - (d.L1 + d.L2o + d.L2d + d.Lctx + d.R1x)).abs().max()) < 1e-9
	out: dict = {}
	fit, conf = lib.fit_mask(d), lib.confirm_mask(d)
	# a) size
	size = {}
	for p in PARTS:
		size[p] = {era: {"mean": round(float(d.loc[m, p].mean()), 3), "sd": round(float(d.loc[m, p].std()), 3), "rms": round(float(np.sqrt((d.loc[m, p] ** 2).mean())), 3)} for era, m in (("1998-2014", fit), ("2015-2025", conf))}
	out["a_size_wins_per_162"] = size
	# reliability: odd vs even games
	h = pd.read_parquet(lib.SCR / "half.parquet")
	h = h.merge(d[KEY + ["mo", "md"]], on=KEY)
	h = add_split(h)
	h = h[h.season != 2020]
	piv = h.pivot_table(index=KEY, columns="odd", values=PARTS)
	rel = {}
	for p in PARTS:
		for era, lo_, hi_ in (("1998-2014", 1998, 2014), ("2015-2025", 2015, 2025)):
			s = piv.index.get_level_values("season")
			m = (s >= lo_) & (s <= hi_)
			rel.setdefault(p, {})[era] = r_ci(piv[(p, 0)].to_numpy()[m], piv[(p, 1)].to_numpy()[m])
	out["a_odd_even_r [r, lo, hi, n]"] = rel
	# year to year, same franchise
	nxt = d[["season", "fr"] + PARTS + ["continuity"]].copy()
	nxt["season"] -= 1
	yy = d[d.ok].merge(nxt[nxt.season != 2019], on=["season", "fr"], suffixes=("", "_n"))
	yy = yy[(yy.season != 2019) & (yy.season != 2020)]
	out["a_year_to_year_r [r, lo, hi, n]"] = {p: {era: r_ci(yy.loc[m, p].to_numpy(), yy.loc[m, p + "_n"].to_numpy()) for era, m in (("1998-2014", yy.season <= 2013), ("2015-2025", yy.season >= 2015), ("all", yy.season > 0))} for p in PARTS}
	# persistence against roster continuity (continuity_n = share of next season's playing time by returning players)
	pers = {}
	for p in ("R2", "L1", "L2o", "L2d", "R1x", "R10", "G_off", "G_def"):
		x, y, c = yy[p].to_numpy(), yy[p + "_n"].to_numpy(), yy.continuity_n.to_numpy()
		hi_c = c >= np.nanmedian(c)
		pers[p] = {"high continuity": r_ci(x[hi_c], y[hi_c]), "low continuity": r_ci(x[~hi_c], y[~hi_c])}
	out["e_year_to_year_r_by_roster_continuity (median split %.2f)" % float(np.nanmedian(yy.continuity_n))] = pers
	# b) noise floor
	floor = game_boot(d)
	out["b_noise_floor_sd (games resampled, wins per 162)"] = floor
	sd_all = {p: round(float(d.loc[d.ok, p].std()), 3) for p in PARTS}
	out["b_sd_all_seasons"] = sd_all
	out["b_noise_share_of_variance"] = {p: round(min(1.0, floor[p] ** 2 / sd_all[p] ** 2), 3) for p in PARTS}
	out["b_binomial_floor_real_wins_162"] = round(float(np.sqrt(162 * 0.25)), 2)
	# c) R1x split: variance accounting (covariance shares sum to 1)
	cs = {}
	for era, m in (("1998-2014", fit), ("2015-2025", conf)):
		y = d.loc[m, "R1x"].to_numpy()
		cs[era] = {p: {"rms": round(float(np.sqrt((d.loc[m, p] ** 2).mean())), 3), "mean": round(float(d.loc[m, p].mean()), 3), "share_of_R1x_variance (cov/var)": round(float(np.cov(d.loc[m, p], y)[0, 1] / y.var(ddof=1)), 3)} for p in ("C_shape", "G_off", "G_def", "G_other")}
	out["c_R1x_exact_split"] = cs
	# d) calibration slope split: slope(real on pred) - 1 = sum over layers of slope(layer on pred)
	cal = {}
	for era, m in (("1998-2014", fit), ("2015-2025", conf), ("2015-2019", ((d.season >= 2015) & (d.season <= 2019)).to_numpy()), ("2021-2025", (d.season >= 2021).to_numpy())):
		q = d.loc[m, "q"].to_numpy()
		row = {}
		for p in ("R2", "L1", "L2o", "L2d", "Lctx", "R1x", "C_shape", "G_off", "G_def", "G_other"):
			y = d.loc[m, p].to_numpy()
			f = lambda i: float((q[i] * y[i]).sum() / (q[i] ** 2).sum())
			lo, hi = lib.boot_ci(f, len(q), 1000)
			row[p] = [round(f(np.arange(len(q))), 4), round(lo, 4), round(hi, 4)]
		# top / bottom tenth over-credit (pred - real) and its layers
		o = np.argsort(q)
		k = len(q) // 10
		row["top_tenth_mean (layer, wins)"] = {p: round(float(d.loc[m, p].to_numpy()[o[-k:]].mean()), 2) for p in ("R2", "L1", "L2o", "L2d", "Lctx", "R1x", "C_shape", "G_off", "G_def")}
		row["bottom_tenth_mean (layer, wins)"] = {p: round(float(d.loc[m, p].to_numpy()[o[:k]].mean()), 2) for p in ("R2", "L1", "L2o", "L2d", "Lctx", "R1x", "C_shape", "G_off", "G_def")}
		cal[era] = row
	out["d_calibration: slope of each layer on (pred-81); R2 row = slope(real on pred) - 1 [slope, lo, hi]"] = cal
	# e) variance by franchise, season, league (share of variance between groups, with a permutation null)
	rng = np.random.default_rng(lib.SEED)
	dv = d[d.ok]
	var = {}
	for p in ("R2", "L1", "L2o", "L2d", "Lctx", "R1x", "R10", "G_off", "G_def", "C_shape"):
		y = dv[p].to_numpy()
		row = {}
		for gname in ("fr", "season", "al"):
			gk = dv[gname].to_numpy()
			eta = lambda yy_: float(pd.Series(yy_).groupby(gk).transform("mean").var() / yy_.var())
			obs = eta(y)
			null = np.array([eta(rng.permutation(y)) for _ in range(300)])
			row[gname] = {"between_share": round(obs, 3), "null_mean": round(float(null.mean()), 3), "null_p95": round(float(np.percentile(null, 95)), 3)}
		var[p] = row
	out["e_variance_between_groups"] = var
	fr_mean = dv.groupby("fr")[["R1x", "R10", "R2", "G_off", "G_def", "L2d", "Lctx"]].mean().round(2)
	out["e_franchise_means_R1x_top5_bottom5"] = {"top": fr_mean.sort_values("R1x").tail(5).to_dict("index"), "bottom": fr_mean.sort_values("R1x").head(5).to_dict("index")}
	dv2 = dv.assign(align=np.where(dv.season <= 2014, "pre-shift 1998-2014", np.where(dv.season <= 2022, "shift 2015-2022", "ban 2023-2025")))
	out["e_alignment_era_rms_and_mean"] = {k: {p: [round(float(np.sqrt((g[p] ** 2).mean())), 2), round(float(g[p].mean()), 2)] for p in ("R2", "L1", "L2o", "L2d", "R1x", "G_def", "G_off")} for k, g in dv2.groupby("align")}
	(lib.RES / "structure.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
