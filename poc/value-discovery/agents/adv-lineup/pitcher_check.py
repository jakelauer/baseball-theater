"""Adversarial check of lineup-card's "a starter's own ball-in-play residual does not carry (slope 0.06)".

Run from the worktree root:  python3 poc/value-discovery/agents/adv-lineup/pitcher_check.py

Independent code. Question: is the 0.06 what a pure stability (repeatability) story predicts, i.e. is the
result fully explained by the component being noisy, rather than evidence about who owns it?
1. Split-half (odd/even md5 fold) reliability of a starter's ball-in-play residual relative to his team's
   rate, per ball in play, and of his non-BIP (K/BB/HR + type) value; the implied Bayes ballast.
2. My own referee: team-game ball-in-play residual (all pitchers) on the starter's out-of-fold residual rate
   x league-mean BF per start, within team-season-fold-home cells; slope by ballast, test 2015-2025.
3. Predicted slope from reliability alone, next to the observed slopes.
Writes results/pitcher_check.json.
"""
from __future__ import annotations

import hashlib
import json
import pathlib

import numpy as np
import pandas as pd

W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RES = pathlib.Path(__file__).resolve().parent / "results"
NF = 5


def fold(g):
	u = pd.Series(g.unique())
	return g.map(dict(zip(u, [int(hashlib.md5(x.encode()).hexdigest(), 16) % NF for x in u]))).to_numpy()


def demean(v, cell):
	_, inv = np.unique(cell, return_inverse=True)
	return v - (np.bincount(inv, weights=v) / np.bincount(inv))[inv]


def main():
	gi = pd.read_csv(W / "retrosheet" / "gameinfo.zip", usecols=["gid", "gametype", "season", "hometeam"], low_memory=False, encoding="latin-1")
	gi = gi[(gi.gametype == "regular") & gi.season.between(1998, 2025) & (gi.season != 2020)].drop_duplicates("gid")
	p = pd.read_parquet(W / "credit" / "pit.parquet", columns=["gid", "team", "player", "season", "bf", "bip", "starter", "bipres_lw", "lw_def"])
	p = p[p.gid.isin(set(gi.gid))].reset_index(drop=True)
	# league baselines per season: residual per BIP, other value per BF
	lg_res = p.season.map(p.groupby("season").bipres_lw.sum() / p.groupby("season").bip.sum())
	p["res"] = p.bipres_lw - p.bip * lg_res
	nb = p.lw_def - p.bipres_lw
	p["non"] = nb - p.bf * p.season.map(nb.groupby(p.season).sum() / p.bf.groupby(p.season).sum())
	p["fold"] = fold(p.gid)
	p["home"] = (p.gid.str[:3] == p.team).astype(int)
	out = {}
	# ---- 1. reliability of a starter's residual RELATIVE TO HIS TEAM (team = all pitchers of that team-season, same half)
	p["half"] = p.fold % 2
	t = p.groupby(["season", "team", "half"])[["res", "bip"]].sum().rename(columns={"res": "t_res", "bip": "t_bip"})
	s = p[p.starter == 1].groupby(["season", "team", "player", "half"])[["res", "non", "bip", "bf"]].sum().reset_index()
	s = s.merge(t.reset_index(), on=["season", "team", "half"])
	s["rel"] = s.res - s.bip * s.t_res / s.t_bip
	w = s.pivot_table(index=["season", "team", "player"], columns="half", values=["rel", "non", "bip", "bf"])
	m = (w[("bip", 0)] >= 150) & (w[("bip", 1)] >= 150)
	ww = w[m]
	rel = {}
	for col, den in (("rel", "bip"), ("non", "bf")):
		a, b = ww[(col, 0)] / ww[(den, 0)], ww[(col, 1)] / ww[(den, 1)]
		r = float(np.corrcoef(a, b)[0, 1])
		rng = np.random.default_rng(11)
		bs = [np.corrcoef(a.to_numpy()[i], b.to_numpy()[i])[0, 1] for i in (rng.integers(0, len(a), len(a)) for _ in range(1000))]
		nh = float(ww[(den, 0)].mean())
		rel[col] = {"split_half_r": round(r, 3), "ci": [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)], "mean_half_n": round(nh, 1), "unit": den,
			"implied_ballast": round(nh * (1 - r) / r, 0) if r > 0 else "infinite"}
	rel["n_starter_team_seasons"] = int(m.sum())
	out["reliability"] = rel
	# ---- 2. own referee for the BIP residual
	tg = p.groupby(["gid", "team", "season", "fold", "home"], as_index=False)[["res", "non", "bf"]].sum()
	sp = p[p.starter == 1][["gid", "team", "player"]].drop_duplicates(["gid", "team"])
	tg = tg.merge(sp, on=["gid", "team"])
	tg["ts"] = pd.factorize(tg.season.astype(str) + tg.team)[0]
	cell = (tg.ts * NF + tg.fold) * 2 + tg.home
	st = p[p.starter == 1]
	agg = st.groupby(["season", "team", "player", "fold"])[["res", "non", "bip", "bf"]].sum()
	tot = agg.groupby(level=[0, 1, 2]).sum()
	# team residual per BIP in the same out-of-fold games (so the starter is judged against his own team's other games)
	tf = p.groupby(["season", "team", "fold"])[["res", "bip"]].sum()
	ttot = tf.groupby(level=[0, 1]).sum()
	key = pd.MultiIndex.from_frame(tg[["season", "team", "player"]])
	oo = tot.reindex(key).to_numpy() - agg.reindex(pd.MultiIndex.from_frame(tg[["season", "team", "player", "fold"]])).fillna(0).to_numpy()
	o_res, o_non, o_bip, o_bf = oo[:, 0], oo[:, 1], oo[:, 2], oo[:, 3]
	tk = pd.MultiIndex.from_frame(tg[["season", "team"]])
	tt_ = ttot.reindex(tk).to_numpy() - tf.reindex(pd.MultiIndex.from_frame(tg[["season", "team", "fold"]])).fillna(0).to_numpy()
	o_rel = o_res - o_bip * tt_[:, 0] / tt_[:, 1]
	expbf = tg.season.map(st.groupby("season").bf.mean()).to_numpy()
	bipshare = tg.season.map(st.groupby("season").bip.sum() / st.groupby("season").bf.sum()).to_numpy()
	tr, te = (tg.season <= 2014).to_numpy(), (tg.season > 2014).to_numpy()
	yb = demean(tg.res.to_numpy(), cell)  # team-game BIP residual (all of the team's pitchers), relative to league
	yn = demean(tg.non.to_numpy(), cell)
	rng = np.random.default_rng(5)
	u, inv = np.unique(tg.ts[te], return_inverse=True)
	Wb = np.stack([np.bincount(rng.integers(0, len(u), len(u)), minlength=len(u)) for _ in range(1000)]).astype(float)

	def slope(x, y):
		sxx, sxy = np.bincount(inv, weights=(x * x)[te]), np.bincount(inv, weights=(x * y)[te])
		bb = (Wb @ sxy) / (Wb @ sxx)
		return round(float(sxy.sum() / sxx.sum()), 3), [round(float(np.percentile(bb, 2.5)), 3), round(float(np.percentile(bb, 97.5)), 3)]
	sl = {}
	nbip_oof = float(np.median(o_bip[te & (o_bip > 0)]))
	nbf_oof = float(np.median(o_bf[te & (o_bf > 0)]))
	for k in (100, 400, 800, 1600, 3200, 6400, 12800):
		kbip = k * 0.68  # ballast quoted in BF (as lineup-card does); about 68% of BF are balls in play
		xr = demean(o_rel / (o_bip + kbip) * expbf * bipshare, cell)
		xn = demean(o_non / (o_bf + k) * expbf, cell)
		sl[k] = {"bip_residual": slope(xr, yb), "non_bip": slope(xn, yn)}
	out["referee_slopes_by_ballast_BF"] = sl
	out["median_oof_bip_of_starter"] = nbip_oof
	out["median_oof_bf_of_starter"] = nbf_oof
	# ---- 3. what pure noise (stability) predicts: with true ballast K, a rate shrunk with ballast k earns slope ~ (n+k)/(n+K)
	pred = {}
	for col, n_ in (("rel", nbip_oof), ("non", nbf_oof)):
		r = rel[col]["split_half_r"]
		K = rel[col]["mean_half_n"] * (1 - r) / r if r > 0 else np.inf
		kk = {k: round(float((n_ + (k * 0.68 if col == "rel" else k)) / (n_ + K)), 3) for k in (400, 800, 6400)}
		pred[col] = {"true_ballast_K": round(float(K), 0), "predicted_slope_at_k": kk}
	out["stability_prediction"] = pred
	(RES / "pitcher_check.json").write_text(json.dumps(out, indent="\t", default=float) + "\n")
	print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
	main()
