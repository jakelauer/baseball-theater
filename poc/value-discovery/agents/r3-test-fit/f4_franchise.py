"""Idea 4: the franchise residual (R1-R3, R5). Split the franchise-persistent part of the Gap E remainder into
park, home-field fingerprint, weather and organisation (coaches), each with intervals, and say what is left.

Inputs (read only):
  agents/outliers/scratch/merged_est.parquet  per team-season: final_resid (= U, Gap E after outliers' bookkeeping
                                               model: pricing, quality, sequencing, schedule shrink, park, D_dp, O_adv),
                                               gapE (N2x - credited), gapE_N0 (N0 - credited), gapA (actual - credited)
  agents/residual-team/scratch/tg.parquet      per team-game: rs, ra, win, home, pf, v2 credited war (per stint)
  $WARDATA/retrosheet/gameinfo.zip              site, temp, wind, sky
  $WARDATA/retrosheet/biodata.zip coaches0.csv  coach id, year, team, role, first/last game
  agents/war-v2/scratch/season_consts.parquet   runs per win by season

Game-level real-runs residual (linear, park-scaled): G_g = 0.5 + (rs - ra)/pf/rpw - (0.2942 + war_g). Its season
sum is a linearised N0 - credited; split into home games (H) and road games (R), each per 81 games.

Writes results/f4.json, scratch/f4_team.parquet
"""
from __future__ import annotations

import json
import zipfile

import numpy as np
import pandas as pd

from lib import AG, FIT, RES, SCR, SEED, WARDATA, ci, franchise, franchise_share, ols

KEY = ["season", "team"]
rng = np.random.default_rng(SEED)


def yoy(df, col):
	n = df[KEY + [col]].copy()
	n["season"] -= 1
	z = df[KEY + [col]].merge(n, on=KEY, suffixes=("", "_n"))
	z = z[(z.season != 2019) & (z.season != 2020)]
	a, b = z[col].to_numpy(), z[col + "_n"].to_numpy()
	bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (rng.integers(0, len(a), len(a)) for _ in range(500))]
	return [round(float(np.corrcoef(a, b)[0, 1]), 3)] + ci(bs)


def excess_boot(df, col, nb=200):
	"""franchise excess share with a bootstrap over franchises (resample whole franchises)."""
	frs = df.fr.unique()
	out = []
	for _ in range(nb):
		pick = rng.choice(frs, len(frs))
		parts = []
		for j, f in enumerate(pick):
			p = df[df.fr == f].copy()
			p["fr"] = f"{f}_{j}"
			parts.append(p)
		d = pd.concat(parts)
		m = d.groupby("fr")[col].transform("mean")
		# chance expectation for group means of n_f draws: var share ~ (k-1)/(N-1) for iid; use that closed form
		k, N = d.fr.nunique(), len(d)
		out.append(float(np.var(m) / np.var(d[col])) - (k - 1) / (N - 1))
	return ci(out)


def main() -> None:
	m = pd.read_parquet(AG / "outliers/scratch/merged_est.parquet")
	m = m[m.season != 2020].copy()
	m["fr"] = franchise(m.team)
	m["U"] = m.final_resid
	T = m[KEY + ["fr", "U", "gapE", "gapE_N0", "gapA", "E_off_rest", "E_def_rest", "pf", "W_park"]].copy()

	# ---------- game level residual, home and road ----------
	tg = pd.read_parquet(AG / "residual-team/scratch/tg.parquet", columns=["gid", "team", "season", "home", "rs", "ra", "win", "pf", "war", "opp"])
	tg = tg[tg.season != 2020]
	sc = pd.read_parquet(AG / "war-v2/scratch/season_consts.parquet")[["season", "rpw"]]
	tg = tg.merge(sc, on="season")
	tg["G"] = 0.5 + (tg.rs - tg.ra) / tg.pf / tg.rpw - (0.2942 + tg.war)
	tg["A"] = tg.win - (0.2942 + tg.war)
	hr = tg.groupby(KEY + ["home"]).agg(G=("G", "mean"), A=("A", "mean"), n=("G", "size")).reset_index()
	H = hr[hr.home == 1].set_index(KEY)
	R = hr[hr.home == 0].set_index(KEY)
	T = T.set_index(KEY)
	T["H"] = H.G * 81
	T["R"] = R.G * 81
	T["HA"] = H.A * 81
	T["RA"] = R.A * 81
	T["HF"] = T.H - T.R
	T = T.reset_index()

	# ---------- park: modal home site per team-season ----------
	with zipfile.ZipFile(WARDATA / "retrosheet/gameinfo.zip") as z:
		gi = pd.read_csv(z.open("gameinfo.csv"), usecols=["gid", "site", "hometeam", "season", "temp", "winddir", "windspeed", "sky", "gametype", "daynight"], low_memory=False)
	gi = gi[(gi.season >= 1998) & (gi.gametype == "regular")]
	site = gi.groupby(["season", "hometeam"]).site.agg(lambda s: s.value_counts().index[0]).rename("site").reset_index().rename(columns={"hometeam": "team"})
	T = T.merge(site, on=KEY, how="left")
	T["fp"] = T.fr + ":" + T.site

	out = {"n team-seasons": len(T), "SD": {c: round(float(T[c].std()), 3) for c in ("U", "gapE", "gapE_N0", "gapA", "H", "R", "HF")}}
	out["corr check: H+R (linear real-runs residual) vs gapE_N0"] = round(float(np.corrcoef(T.H + T.R, T.gapE_N0)[0, 1]), 3)
	out["franchise share (within-season label shuffle)"] = {c: franchise_share(T, c) for c in ("U", "gapE", "gapE_N0", "gapA", "H", "R", "HF")}
	out["franchise excess share, bootstrap over franchises (closed-form chance)"] = {c: excess_boot(T, c) for c in ("U", "H", "R")}
	out["year-to-year r"] = {c: yoy(T, c) for c in ("U", "H", "R", "HF")}
	out["corr of U with home part H, road part R, fingerprint HF"] = {c: round(float(np.corrcoef(T.U, T[c])[0, 1]), 3) for c in ("H", "R", "HF")}
	# franchise means: home vs road part
	fm = T.groupby("fr")[["U", "H", "R"]].mean()
	out["franchise-mean corr: U vs H, U vs R"] = [round(float(fm.U.corr(fm.H)), 3), round(float(fm.U.corr(fm.R)), 3)]
	frb = []
	frs = fm.index.to_numpy()
	for _ in range(1000):
		i = rng.choice(frs, len(frs))
		f = fm.loc[i]
		frb.append([f.U.corr(f.H), f.U.corr(f.R)])
	frb = np.array(frb)
	out["franchise-mean corr intervals (bootstrap franchises)"] = {"U~H": ci(frb[:, 0]), "U~R": ci(frb[:, 1])}

	# ---------- park moves: same franchise, same park vs different park pairs, matched lag ----------
	Z = T[["fr", "site", "season", "U"]].copy()
	Z["u"] = (Z.U - Z.U.mean()) / Z.U.std()
	pairs = Z.merge(Z, on="fr", suffixes=("1", "2"))
	pairs = pairs[pairs.season2 > pairs.season1]
	pairs["lag"] = pairs.season2 - pairs.season1
	pairs["same"] = pairs.site1 == pairs.site2
	moved = Z.groupby("fr").site.nunique()
	moved_fr = moved[moved > 1].index
	P = pairs[pairs.fr.isin(moved_fr) & (pairs.lag <= 12)]

	def lag_matched(P):
		g = P.groupby(["lag", "same"]).apply(lambda d: pd.Series({"r": np.mean(d.u1 * d.u2), "n": len(d)}), include_groups=False).unstack("same")
		g = g.dropna()
		w = np.minimum(g[("n", True)], g[("n", False)])
		return float(np.sum(w * g[("r", True)]) / w.sum()), float(np.sum(w * g[("r", False)]) / w.sum()), int(w.sum())

	same_r, diff_r, npairs = lag_matched(P)
	bs = []
	for _ in range(300):
		pick = rng.choice(moved_fr, len(moved_fr))
		PP = pd.concat([P[P.fr == f] for f in pick])
		try:
			a, b, _ = lag_matched(PP)
			bs.append([a, b, a - b])
		except Exception:
			pass
	bs = np.array(bs)
	out["park moves: lag-matched mean product of standardised U (moved franchises)"] = {"franchises": list(map(str, moved_fr)), "same park": round(same_r, 3), "different park": round(diff_r, 3),
		"difference": round(same_r - diff_r, 3), "diff ci": ci(bs[:, 2]), "same ci": ci(bs[:, 0]), "different ci": ci(bs[:, 1]), "weighting pairs": npairs}
	# variance split: franchise x park cells vs franchise, method of moments (ANOVA, unequal n)
	def tau2(df, grp, col="U"):
		g = df.groupby(grp)[col]
		n = g.size()
		mean = g.mean()
		within = (g.var(ddof=1) * (n - 1)).sum() / (n - 1).sum()
		k, N = len(n), n.sum()
		n0 = (N - (n ** 2).sum() / N) / (k - 1)
		msb = (n * (mean - df[col].mean()) ** 2).sum() / (k - 1)
		return float(max((msb - within) / n0, 0)), float(within)

	t_fr, w_fr = tau2(T, "fr")
	t_fp, w_fp = tau2(T, "fp")
	t_site, _ = tau2(T, "site")
	out["variance components of U (method of moments, wins^2)"] = {"total var": round(float(T.U.var()), 3), "tau2 franchise": round(t_fr, 3), "tau2 franchise x park": round(t_fp, 3), "tau2 park (site)": round(t_site, 3),
		"reading": "tau2(franchise x park) - tau2(franchise) is the variance a park change adds within a franchise"}
	bs = []
	for _ in range(300):
		pick = rng.choice(T.fr.unique(), T.fr.nunique())
		parts = []
		for j, f in enumerate(pick):
			p = T[T.fr == f].copy()
			p["fr"] = f"{f}_{j}"
			p["fp"] = p.fr + ":" + p.site
			parts.append(p)
		d = pd.concat(parts)
		bs.append([tau2(d, "fr")[0], tau2(d, "fp")[0]])
	bs = np.array(bs)
	out["variance components of U (method of moments, wins^2)"]["ci franchise"] = ci(bs[:, 0])
	out["variance components of U (method of moments, wins^2)"]["ci franchise x park"] = ci(bs[:, 1])
	out["variance components of U (method of moments, wins^2)"]["ci park share of franchise-park"] = ci(1 - bs[:, 0] / np.maximum(bs[:, 1], 1e-9))

	# ---------- visiting teams at the park: credit leak per game (both teams' credited wins vs 1 win per game) ----------
	gg = tg.groupby("gid").agg(war=("war", "sum"), G=("G", "sum"), season=("season", "first")).reset_index()
	gg = gg.merge(gi[["gid", "site"]], on="gid")
	gg["leak"] = gg.war - gg.groupby("season").war.transform("mean")
	vis = tg[tg.home == 0].merge(gi[["gid", "site"]], on="gid")
	ps = vis.groupby(["season", "site"]).agg(visG=("G", "mean"), nvis=("G", "size")).reset_index()
	lk = gg.groupby(["season", "site"]).leak.mean().reset_index()
	ps = ps.merge(lk, on=["season", "site"])
	home_ps = T[KEY + ["site", "U", "H", "fr"]].merge(ps, on=["season", "site"])
	home_ps["visG81"] = home_ps.visG * 81
	home_ps["leak81"] = home_ps.leak * 81
	out["visitors at the park"] = {
		"corr(home team's H, visitors' residual in that park)": round(float(home_ps.H.corr(home_ps.visG81)), 3),
		"corr(home team's U, visitors' residual in that park)": round(float(home_ps.U.corr(home_ps.visG81)), 3),
		"SD per park-season of both-teams credit leak (wins per 81 games)": round(float(home_ps.leak81.std()), 3),
		"corr(home U, park leak)": round(float(home_ps.U.corr(home_ps.leak81)), 3),
		"park share of visitors' residual": franchise_share(home_ps.assign(fr=home_ps.site), "visG81"),
		"reading": "if the franchise residual were a park bookkeeping error it would show for the visitors in that park too; a home-team trait shows as the mirror (negative)"}

	# ---------- weather as a moving park ----------
	w = gi.copy()
	w["temp"] = pd.to_numeric(w.temp, errors="coerce")
	w["ws"] = pd.to_numeric(w.windspeed, errors="coerce")
	w = w[(w.sky != "dome") & w.temp.between(30, 110) & w.ws.between(0, 50)]
	w["wout"] = np.where(w.winddir.isin(["tocf", "tolf", "torf"]), w.ws, 0.0)
	w["win_"] = np.where(w.winddir.isin(["fromcf", "fromlf", "fromrf"]), w.ws, 0.0)
	w["night"] = (w.daynight == "night").astype(float)
	gr = tg[tg.home == 1][["gid", "season", "team", "rs", "ra"]].merge(w[["gid", "site", "temp", "wout", "win_", "night"]], on="gid")
	gr["tot"] = gr.rs + gr.ra
	gr["ps"] = gr.site + gr.season.astype(str)
	feats = ["temp", "wout", "win_", "night"]
	dm = gr.groupby("ps")[feats + ["tot"]].transform("mean")
	Xd = (gr[feats] - dm[feats]).to_numpy(float)
	yd = (gr.tot - dm.tot).to_numpy(float)
	fitm = (gr.season <= FIT[1]).to_numpy()
	bw = ols(Xd[fitm], yd[fitm])
	tm = ~fitm
	r2_test = 1 - np.var(yd[tm] - Xd[tm] @ bw) / np.var(yd[tm])
	gr["wx"] = Xd @ bw  # weather runs per game relative to that park-season's average weather
	out["weather model (within park-season, fit 1998-2014)"] = {"coef runs/game": dict(zip(feats, [round(float(v), 4) for v in bw])), "held-out R2 of within-park-season total runs": round(float(r2_test), 4), "games": int(len(gr))}
	# team-season exposure: home games' weather relative to park-season mean is zero by construction; road games are not
	allg = tg[["gid", "season", "team", "home"]].merge(gr[["gid", "wx"]], on="gid", how="left").fillna({"wx": 0.0})
	ex = allg.groupby(KEY).wx.sum().rename("wx_team").reset_index()
	T = T.merge(ex, on=KEY, how="left")
	# absolute weather (park climate) is in the park factor; give it too for scale
	gr["wabs"] = gr[feats].to_numpy(float) @ bw
	gr["wabs"] -= gr.groupby("season").wabs.transform("mean")
	ab = tg[["gid", "season", "team"]].merge(gr[["gid", "wabs"]], on="gid", how="left").fillna({"wabs": 0.0}).groupby(KEY).wabs.sum().rename("wabs_team").reset_index()
	T = T.merge(ab, on=KEY, how="left")
	out["weather exposure per team-season (total runs in its games, both sides)"] = {"SD relative to park-season": round(float(T.wx_team.std()), 2), "SD absolute (park climate incl.)": round(float(T.wabs_team.std()), 2),
		"corr with U": [round(float(T.U.corr(T.wx_team)), 3), round(float(T.U.corr(T.wabs_team)), 3)],
		"corr with gapE_N0": [round(float(T.gapE_N0.corr(T.wx_team)), 3), round(float(T.gapE_N0.corr(T.wabs_team)), 3)]}

	# ---------- organisation: coaches ----------
	with zipfile.ZipFile(WARDATA / "retrosheet/biodata.zip") as z:
		co = pd.read_csv(z.open("coaches0.csv"))
	co = co[(co.year >= 1998) & co.role.isin(["Pitching", "Hitting", "3B", "Bench"])].copy()
	co["days"] = (pd.to_datetime(co.last_g.astype(str), errors="coerce") - pd.to_datetime(co.first_g.astype(str), errors="coerce")).dt.days
	co = co.sort_values("days", ascending=False).drop_duplicates(["year", "team", "role"])
	co = co.rename(columns={"year": "season"})
	org = {}
	for role, ycol in (("Pitching", "E_def_rest"), ("Pitching", "U"), ("Hitting", "E_off_rest"), ("Hitting", "U"), ("Bench", "U"), ("3B", "U")):
		c = co[co.role == role][KEY + ["id"]]
		d = T.merge(c, on=KEY, how="inner")
		# coach's mean outcome at OTHER franchises (follows-the-coach); franchise LOO mean as the control
		def build(d):
			cm = d.groupby(["id", "fr"])[ycol].agg(["sum", "count"]).reset_index()
			tot = cm.groupby("id")[["sum", "count"]].sum()
			cm = cm.join(tot, on="id", rsuffix="_all")
			cm["other"] = (cm.sum_all - cm["sum"]) / (cm.count_all - cm["count"]).replace(0, np.nan)
			cm["n_other"] = cm.count_all - cm["count"]
			x = d.merge(cm[["id", "fr", "other", "n_other"]], on=["id", "fr"])
			fsum = x.groupby("fr")[ycol].transform("sum")
			fn = x.groupby("fr")[ycol].transform("count")
			x["fr_loo"] = (fsum - x[ycol]) / (fn - 1)
			return x[x.n_other >= 2]
		x = build(d)
		X = np.column_stack([np.ones(len(x)), x.other, x.fr_loo])
		b = ols(X, x[ycol].to_numpy(float))
		bs = []
		for _ in range(500):
			i = rng.integers(0, len(x), len(x))
			bs.append(ols(X[i], x[ycol].to_numpy(float)[i])[1])
		# placebo: shuffle coach ids among team-seasons within season, rebuild
		pl = []
		for _ in range(200):
			dd = d.copy()
			dd["id"] = dd.groupby("season").id.transform(lambda s: s.sample(frac=1, random_state=int(rng.integers(1e9))).to_numpy())
			xx = build(dd)
			if len(xx) > 30:
				XX = np.column_stack([np.ones(len(xx)), xx.other, xx.fr_loo])
				pl.append(ols(XX, xx[ycol].to_numpy(float))[1])
		org[f"{role} coach -> {ycol}"] = {"n team-seasons with coach seen at >=2 other-franchise seasons": int(len(x)), "coef on coach's mean elsewhere": round(float(b[1]), 3), "ci": ci(bs),
			"placebo 95% band": ci(pl), "coef on franchise LOO mean": round(float(b[2]), 3)}
		# persistence break: yoy r of U for same coach vs changed coach
	pc = co[co.role == "Pitching"][KEY + ["id"]].rename(columns={"id": "pc"})
	hc = co[co.role == "Hitting"][KEY + ["id"]].rename(columns={"id": "hc"})
	Y = T.merge(pc, on=KEY, how="left").merge(hc, on=KEY, how="left")
	n = Y[KEY + ["U", "pc", "hc"]].copy()
	n["season"] -= 1
	z = Y[KEY + ["U", "pc", "hc"]].merge(n, on=KEY, suffixes=("", "_n"))
	z = z[(z.season != 2019)]
	for c in ("pc", "hc"):
		same = z[c] == z[c + "_n"]
		r1 = z[same]
		r0 = z[~same & z[c].notna() & z[c + "_n"].notna()]
		bsd = []
		for _ in range(500):
			a = r1.sample(len(r1), replace=True, random_state=int(rng.integers(1e9)))
			bb = r0.sample(len(r0), replace=True, random_state=int(rng.integers(1e9)))
			bsd.append(np.corrcoef(a.U, a.U_n)[0, 1] - np.corrcoef(bb.U, bb.U_n)[0, 1])
		org[f"yoy r of U, same vs changed {c}"] = {"same": round(float(np.corrcoef(r1.U, r1.U_n)[0, 1]), 3), "n same": int(len(r1)), "changed": round(float(np.corrcoef(r0.U, r0.U_n)[0, 1]), 3), "n changed": int(len(r0)), "diff ci": ci(bsd)}
	out["organisation (coaches)"] = org
	out["general managers / managers"] = "no team-linked manager or GM table on disk (managers0 and the register carry tenure only); event study = would need"

	# ---------- shares of the franchise residual ----------
	T["U_minus_home"] = T.U - (T.H - T.H.groupby(T.season).transform("mean")) * 0  # placeholder
	shares = {}
	base = franchise_share(T, "U")
	for name, cols in (("home fingerprint HF", ["HF"]), ("home part H", ["H"]), ("weather", ["wx_team", "wabs_team"]), ("park factor used + W_park", ["pf", "W_park"])):
		fitm = T.season <= FIT[1]
		X = np.column_stack([np.ones(len(T))] + [T[c].fillna(0).to_numpy(float) for c in cols])
		b = ols(X[fitm.to_numpy()], T.U.to_numpy(float)[fitm.to_numpy()])
		T["tmp"] = T.U - X @ b + b[0]
		s = franchise_share(T, "tmp", nshuf=200)
		e = T.U - X @ b
		tst = ~fitm
		r2 = 1 - np.var(e[tst]) / np.var(T.U[tst])
		shares[name] = {"franchise excess share before": base["excess"], "after": s["excess"], "held-out R2 on U": round(float(r2), 4), "coef": [round(float(v), 3) for v in b[1:]]}
	out["share of the franchise residual removed by each candidate"] = shares
	T.drop(columns=["tmp", "U_minus_home"]).to_parquet(SCR / "f4_team.parquet")
	(RES / "f4.json").write_text(json.dumps(out, indent=1, default=str))
	print(json.dumps(out, indent=1, default=str))


if __name__ == "__main__":
	main()
