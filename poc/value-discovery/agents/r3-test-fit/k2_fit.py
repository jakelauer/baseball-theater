"""K2: defence-staff fit. Is a ground-ball pitcher worth more in front of a good infield (and a fly-ball pitcher in
front of a good outfield) than the sum of the two?

Arm A (play level, Statcast 2023-2025, protocol of r3-contrarian with one change: opportunities for the OAA
rate come from Retrosheet, because the OAA leaderboard files carry no opportunity counts):
  each ground ball (bunts dropped): out (1/0) ~ offset logit(cell rate: EV x LA x spray, built on the OTHER half
  of games) + batter sprint + IF + GBp + IF x GBp
  IF  = mean of the four infielders' OAA per 100 grounders on the field, from seasons != the ball's season (2016-2025)
  GBp = pitcher's ground-ball share of balls in play, from seasons != the ball's season (Retrosheet 2016-2025)
  odd/even game_pk: fit on one, score log-likelihood on the other, swap. Poisson bootstrap by game for the
  product coefficient. Run-value version: -delta_run_exp (defence view), linear. Replication: fly balls with
  outfielders and the pitcher's fly-ball share. 4 models pre-declared (2 outcomes x 2 ball types).
Arm B (pitcher-team-season, Retrosheet 1998-2025): a pitcher's grounder out rate on a team ~ IF_-j (that team's
  grounder out rate on OTHER pitchers' grounders, same season) x GBp_j (his ground-ball share in other seasons),
  controls: his grounder out rate in other seasons. Fit 1998-2014, confirm 2015-2025. Same for air balls.
Writes results/k2.json, scratch/k2_team.parquet
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

from lib import FIT, RES, SAVANT, SCR, SEED, WARDATA, ci, loglik, ols, register

rng = np.random.default_rng(SEED)
OUTS = {"field_out", "force_out", "grounded_into_double_play", "double_play", "fielders_choice_out", "triple_play", "sac_fly", "sac_fly_double_play"}
NOTOUT = {"single", "double", "triple", "field_error"}


def logit_w(X, y, w, offset, iters=30):
	b = np.zeros(X.shape[1])
	for _ in range(iters):
		p = 1 / (1 + np.exp(-(offset + X @ b)))
		W = w * p * (1 - p)
		g = X.T @ (w * (y - p))
		H = (X * W[:, None]).T @ X + 1e-8 * np.eye(len(b))
		s = np.linalg.solve(H, g)
		b += s
		if np.max(np.abs(s)) < 1e-10:
			break
	return b


# ---------------- Retrosheet per-season tables (2016-2025 for ratings, 1998-2025 for arm B) ----------------
def retro_season(y):
	cols = ["season", "pitteam", "pitcher", "bbt", "ev0", "pa", "dre"] + (["f3", "f4", "f5", "f6", "f7", "f8", "f9"] if y >= 2016 else [])
	e = pd.read_parquet(WARDATA / f"events/{y}.parquet", columns=cols)
	e = e[(e.pa == 1) & e.bbt.isin(["G", "F", "L", "P"]) & (e.ev0 != "SH") & (e.ev0 != "HR")]
	e["out"] = (e.ev0 == "OUT").astype(float)
	return e.drop(columns=["ev0", "pa"])


def main() -> None:
	reg = register()
	r2m = dict(zip(reg.key_retro, reg.key_mlbam))
	R = {y: retro_season(y) for y in range(1998, 2026)}
	# --- fielder opportunity counts (2016-2025) and pitcher batted-ball shares ---
	opp = []
	pit = []
	for y in range(2016, 2026):
		e = R[y]
		g = e[e.bbt == "G"]
		a = e[e.bbt.isin(["F", "L"])]
		for pos in ("f3", "f4", "f5", "f6"):
			opp.append(g.groupby(pos).size().rename("n").reset_index().rename(columns={pos: "rid"}).assign(season=y, grp="IF"))
		for pos in ("f7", "f8", "f9"):
			opp.append(a.groupby(pos).size().rename("n").reset_index().rename(columns={pos: "rid"}).assign(season=y, grp="OF"))
	opp = pd.concat(opp).groupby(["rid", "season", "grp"]).n.sum().reset_index()
	opp["mlbam"] = opp.rid.map(r2m)
	for y in range(1998, 2026):
		e = R[y]
		p = e.groupby("pitcher").agg(bip=("bbt", "size"), gb=("bbt", lambda s: (s == "G").sum()), fb=("bbt", lambda s: s.isin(["F", "L"]).sum())).reset_index()
		gb = e[e.bbt == "G"].groupby("pitcher").out.agg(["sum", "count"]).rename(columns={"sum": "gout", "count": "gn"})
		ab = e[e.bbt.isin(["F", "L"])].groupby("pitcher").out.agg(["sum", "count"]).rename(columns={"sum": "aout", "count": "an"})
		p = p.join(gb, on="pitcher").join(ab, on="pitcher").fillna(0)
		p["season"] = y
		pit.append(p)
	pit = pd.concat(pit, ignore_index=True)

	def other_season(df, key, cols, season):
		"""sums of cols over seasons != season, per key."""
		tot = df.groupby(key)[cols].sum()
		own = df[df.season == season].set_index(key)[cols]
		o = tot.sub(own.reindex(tot.index).fillna(0))
		return o

	# --- OAA leaderboards ---
	oaa = []
	for y in range(2016, 2026):
		d = pd.read_csv(WARDATA / f"savant/oaa_{y}.csv", encoding="utf-8-sig")
		d = d.groupby("player_id").outs_above_average.sum().rename("oaa").reset_index()
		d["season"] = y
		oaa.append(d)
	oaa = pd.concat(oaa)
	out = {}

	# ======================= ARM A: Statcast play level =======================
	parts = []
	for y in (2023, 2024, 2025):
		f = SAVANT / f"{y}.parquet"
		cols = ["game_pk", "game_year", "type", "bb_type", "events", "des", "launch_speed", "launch_angle", "hc_x", "hc_y", "stand", "batter", "pitcher",
			"fielder_3", "fielder_4", "fielder_5", "fielder_6", "fielder_7", "fielder_8", "fielder_9", "delta_run_exp", "home_team", "away_team", "inning_topbot", "game_type"]
		t = pq.read_table(f, columns=cols, filters=[("type", "=", "X")]).to_pandas()
		t = t[(t.game_type == "R") & ~t.des.fillna("").str.contains("bunt", case=False)].drop(columns=["des"])
		t = t[t.events.isin(OUTS | NOTOUT)]
		parts.append(t)
	S = pd.concat(parts, ignore_index=True)
	S["season"] = S.game_year.astype(int)
	S["out"] = S.events.isin(OUTS).astype(float)
	S["spray"] = np.degrees(np.arctan2(S.hc_x - 125.42, 198.27 - S.hc_y))
	S = S.dropna(subset=["launch_speed", "launch_angle", "spray"])
	S["fteam"] = np.where(S.inning_topbot == "Top", S.home_team, S.away_team)
	# sprint speed (same season; batter trait measured on all his runs)
	sp = pd.concat([pd.read_csv(WARDATA / f"savant/sprint_{y}.csv", encoding="utf-8-sig")[["player_id", "sprint_speed"]].assign(season=y) for y in (2023, 2024, 2025)])
	S = S.merge(sp.rename(columns={"player_id": "batter"}), on=["batter", "season"], how="left")
	S["sprint_speed"] = S.sprint_speed.fillna(S.sprint_speed.mean())
	S["half"] = S.game_pk % 2

	res_a = {}
	for btype, grp, fcols, shcol in (("ground_ball", "IF", ["fielder_3", "fielder_4", "fielder_5", "fielder_6"], "gb"), ("fly_ball", "OF", ["fielder_7", "fielder_8", "fielder_9"], "fb")):
		B = S[S.bb_type == btype].copy()
		# fielder rating from other seasons
		og = opp[opp.grp == grp].dropna(subset=["mlbam"]).copy()
		og["mlbam"] = og.mlbam.astype("int64")
		oa = og.merge(oaa.rename(columns={"player_id": "mlbam"}), on=["mlbam", "season"], how="left").fillna({"oaa": 0.0})
		ratings = []
		for y in (2023, 2024, 2025):
			o = other_season(oa, "mlbam", ["oaa", "n"], y)
			o["rate"] = o.oaa / (o.n + 500) * 100
			ratings.append(o[["rate"]].assign(season=y).reset_index())
		ratings = pd.concat(ratings)
		rk = {(int(a), int(s)): r for a, s, r in zip(ratings.mlbam, ratings.season, ratings.rate)}
		M = np.full((len(B), len(fcols)), np.nan)
		for j, c in enumerate(fcols):
			M[:, j] = [rk.get((int(a), int(s)), np.nan) if pd.notna(a) else np.nan for a, s in zip(B[c], B.season)]
		nrated = np.isfinite(M).sum(axis=1)
		B["F"] = np.nanmean(np.where(np.isfinite(M), M, np.nan), axis=1)
		B = B[nrated >= len(fcols) - 1]
		# pitcher tendency from other seasons (Retrosheet 2016-2025)
		pp = pit[pit.season >= 2016].copy()
		pp["mlbam"] = pp.pitcher.map(r2m)
		pp = pp.dropna(subset=["mlbam"])
		pp["mlbam"] = pp.mlbam.astype("int64")
		prs = []
		for y in (2023, 2024, 2025):
			o = other_season(pp, "mlbam", [shcol, "bip"], y)
			lg = pp[shcol].sum() / pp.bip.sum()
			o["tend"] = (o[shcol] + lg * 150) / (o.bip + 150)
			o["nbip"] = o.bip
			prs.append(o[["tend", "nbip"]].assign(season=y).reset_index())
		prs = pd.concat(prs)
		B = B.merge(prs.rename(columns={"mlbam": "pitcher"}), on=["pitcher", "season"], how="left")
		B = B[B.nbip >= 50]
		B = B[B.F.notna() & B.tend.notna()].copy()
		for c in ("F", "tend", "sprint_speed"):
			B[c + "_z"] = (B[c] - B[c].mean()) / B[c].std()
		B["prod"] = B.F_z * B.tend_z
		# cells from the other half
		B["evb"] = pd.qcut(B.launch_speed, 10, labels=False, duplicates="drop")
		B["lab"] = pd.qcut(B.launch_angle, 10, labels=False, duplicates="drop")
		B["spb"] = pd.cut(B.spray, [-90, -35, -25, -15, -5, 5, 15, 25, 35, 90], labels=False)
		B["cell"] = B.evb.astype(int) * 1000 + B.lab.astype(int) * 10 + B.spb.fillna(0).astype(int)
		B["rv"] = -B.delta_run_exp.fillna(0)
		gm = B.out.mean()
		for h in (0, 1):
			o = B[B.half != h].groupby("cell").agg(m=("out", "mean"), n=("out", "size"), rvm=("rv", "mean"))
			kk = 20
			o["rate"] = (o.m * o.n + gm * kk) / (o.n + kk)
			o["rvr"] = (o.rvm * o.n + B.rv.mean() * kk) / (o.n + kk)
			idx = B.half == h
			B.loc[idx, "cellrate"] = B.loc[idx, "cell"].map(o.rate).fillna(gm).to_numpy()
			B.loc[idx, "cellrv"] = B.loc[idx, "cell"].map(o.rvr).fillna(B.rv.mean()).to_numpy()
		B["cellrate"] = B.cellrate.clip(0.005, 0.995)
		B["off"] = np.log(B.cellrate / (1 - B.cellrate))
		base_cols = ["sprint_speed_z", "F_z", "tend_z"]
		X0 = np.column_stack([np.ones(len(B))] + [B[c].to_numpy(float) for c in base_cols])
		X1 = np.column_stack([X0, B["prod"].to_numpy(float)])
		y = B.out.to_numpy(float)
		offv = B.off.to_numpy(float)
		w1 = np.ones(len(B))
		# out-of-sample log-likelihood gain of the product term
		gain = 0.0
		for h in (0, 1):
			tr = (B.half != h).to_numpy()
			te = ~tr
			b0 = logit_w(X0[tr], y[tr], w1[tr], offv[tr])
			b1 = logit_w(X1[tr], y[tr], w1[tr], offv[tr])
			gain += loglik(X1[te], y[te], b1, offv[te]) - loglik(X0[te], y[te], b0, offv[te])
		bfull = logit_w(X1, y, w1, offv)
		games = B.game_pk.to_numpy()
		ug, gi = np.unique(games, return_inverse=True)
		bs = []
		for _ in range(300):
			wg = rng.poisson(1.0, len(ug)).astype(float)
			bs.append(logit_w(X1, y, wg[gi], offv)[-1])
		# linear run-value model with the cell's run value as an offset covariate
		XL = np.column_stack([X1, B.cellrv.to_numpy(float)])
		bl = ols(XL, B.rv.to_numpy(float))
		bls = []
		for _ in range(300):
			wg = rng.poisson(1.0, len(ug)).astype(float)
			bls.append(ols(XL, B.rv.to_numpy(float), wg[gi])[4])
		# size per team-season: logit product contribution -> probability -> runs
		p = 1 / (1 + np.exp(-(offv + X1 @ bfull)))
		swing = float(B.rv[B.out == 1].mean() - B.rv[B.out == 0].mean())
		B["int_runs"] = p * (1 - p) * bfull[-1] * (B["prod"] - B["prod"].mean()) * swing
		B["int_runs_lin"] = bl[4] * (B["prod"] - B["prod"].mean())
		ts = B.groupby(["season", "fteam"]).agg(int_runs=("int_runs", "sum"), int_runs_lin=("int_runs_lin", "sum"), n=("out", "size"))
		# interval on the SD: scale by bootstrap coefficient ratio
		ratio = np.abs(np.array(bs)) / max(abs(bfull[-1]), 1e-12)
		sd = float(ts.int_runs.std())
		# per-team-season scale-up: Statcast-tracked balls are nearly all; per 162 games
		res_a[btype] = {"balls": int(len(B)), "team-seasons": int(len(ts)), "coef product (logit, per SD x SD)": round(float(bfull[-1]), 4), "ci": ci(bs),
			"main effects (sprint, F, tend)": [round(float(v), 4) for v in bfull[1:4]],
			"out-of-sample loglik gain of product (sum of two halves)": round(float(gain), 2),
			"linear run model: product coef (runs per ball)": round(float(bl[4]), 5), "ci_lin": ci(bls),
			"run swing out vs not (runs)": round(swing, 3),
			"SD across team-seasons of interaction runs (logit model)": round(sd, 3), "SD interval (coef bootstrap)": [round(sd * float(np.percentile(ratio, 2.5)), 3), round(sd * float(np.percentile(ratio, 97.5)), 3)],
			"SD across team-seasons (linear model)": round(float(ts.int_runs_lin.std()), 3),
			"max |team-season| interaction runs": round(float(ts.int_runs.abs().max()), 2),
			"mean balls per team-season": round(float(ts.n.mean()), 0)}
		# conservation: split each ball's interaction half to the pitcher, half to the fielders; team sums unchanged
		B["to_pitcher"] = B.int_runs / 2
		B["to_fielders"] = B.int_runs - B.to_pitcher
		chk = (B.groupby(["season", "fteam"])[["to_pitcher", "to_fielders"]].sum().sum(axis=1) - ts.int_runs).abs().max()
		res_a[btype]["conservation check (max |team sum change|)"] = float(chk)
		if btype == "ground_ball":
			ts.reset_index().to_parquet(SCR / "k2_statcast_team.parquet")
	out["arm A: Statcast play level 2023-2025"] = res_a

	# ======================= ARM B: Retrosheet pitcher-team-season, both eras =======================
	rows = []
	for y in range(1998, 2026):
		if y == 2020:
			continue
		e = R[y]
		for kind, mask_fn, shcol in (("ground", lambda d: d.bbt == "G", "gb"), ("air", lambda d: d.bbt.isin(["F", "L"]), "fb")):
			d = e[mask_fn(e)]
			pt = d.groupby(["pitteam", "pitcher"]).agg(o=("out", "sum"), n=("out", "size"), rv=("dre", "sum")).reset_index()
			tm = pt.groupby("pitteam")[["o", "n", "rv"]].transform("sum")
			pt["F_other"] = (tm.o - pt.o) / (tm.n - pt.n)  # team's conversion on other pitchers' balls
			lg = d.out.mean()
			pt["F_other"] -= lg
			pt["conv"] = pt.o / pt.n - lg
			pt["rvpb"] = -(pt.rv / pt.n)  # defence view runs per ball
			pt["rvpb"] -= -(d.dre.mean())
			pt["season"] = y
			pt["kind"] = kind
			rows.append(pt)
	PT = pd.concat(rows, ignore_index=True)
	# pitcher's tendency and own conversion in other seasons (all teams)
	tot = pit.groupby("pitcher")[["gb", "fb", "bip", "gout", "gn", "aout", "an"]].sum()
	PT = PT.join(tot, on="pitcher", rsuffix="_tot")
	own = pit.set_index(["pitcher", "season"])[["gb", "fb", "bip", "gout", "gn", "aout", "an"]]
	PT = PT.join(own, on=["pitcher", "season"], rsuffix="_own")
	lg_gb = pit.gb.sum() / pit.bip.sum()
	lg_fb = pit.fb.sum() / pit.bip.sum()
	PT["obip"] = PT.bip - PT.bip_own
	PT["tend"] = np.where(PT.kind == "ground", (PT.gb - PT.gb_own + lg_gb * 150) / (PT.obip + 150), (PT.fb - PT.fb_own + lg_fb * 150) / (PT.obip + 150))
	g_lg = pit.gout.sum() / pit.gn.sum()
	a_lg = pit.aout.sum() / pit.an.sum()
	PT["own_other"] = np.where(PT.kind == "ground", (PT.gout - PT.gout_own + g_lg * 100) / (PT.gn - PT.gn_own + 100) - g_lg, (PT.aout - PT.aout_own + a_lg * 100) / (PT.an - PT.an_own + 100) - a_lg)
	PT = PT[(PT.n >= 40) & (PT.obip >= 100)].copy()
	res_b = {}
	for kind in ("ground", "air"):
		D = PT[PT.kind == kind].copy()
		D["tend_c"] = D.tend - D.groupby("season").tend.transform("mean")
		sF, sT = D.F_other.std(), D.tend_c.std()
		D["Fz"] = D.F_other / sF
		D["Tz"] = D.tend_c / sT
		D["prod"] = D.Fz * D.Tz
		D["Oz"] = D.own_other / D.own_other.std()
		r = {}
		for ycol in ("conv", "rvpb"):
			for era, msk in (("fit 1998-2014", D.season <= FIT[1]), ("test 2015-2025", D.season > FIT[1])):
				d = D[msk]
				X = np.column_stack([np.ones(len(d)), d.Fz, d.Tz, d.Oz, d["prod"]])
				yv = d[ycol].to_numpy(float)
				wv = d.n.to_numpy(float)
				b = ols(X, yv, wv)
				# cluster bootstrap by team-season
				cl = (d.season.astype(str) + d.pitteam).to_numpy()
				uc, ci_ = np.unique(cl, return_inverse=True)
				bb = []
				for _ in range(500):
					wc = rng.poisson(1.0, len(uc)).astype(float)
					bb.append(ols(X, yv, wv * wc[ci_])[4])
				r[f"{ycol} {era}"] = {"pitcher-team-seasons": int(len(d)), "coef product": round(float(b[4]), 5), "ci": ci(bb), "coef F_other z": round(float(b[1]), 5), "coef tendency z": round(float(b[2]), 5)}
		# size per team-season from the fit-era conversion coefficient (runs): product x coef x balls x run swing
		d = D[D.season <= FIT[1]]
		X = np.column_stack([np.ones(len(d)), d.Fz, d.Tz, d.Oz, d["prod"]])
		b = ols(X, d.rvpb.to_numpy(float), d.n.to_numpy(float))
		D["int_runs"] = b[4] * (D["prod"] - D["prod"].mean()) * D.n
		ts = D.groupby(["season", "pitteam"]).int_runs.sum()
		r["SD across team-seasons of interaction runs (fit-era run coef, all seasons)"] = round(float(ts.std()), 3)
		res_b[kind] = r
		if kind == "ground":
			gts = ts.rename("int_g")
		else:
			ats = ts.rename("int_a")
	out["arm B: Retrosheet pitcher-team-season"] = res_b
	# team level: does the fit term explain the Gap E remainder?
	tt = pd.concat([gts, ats], axis=1).reset_index().rename(columns={"pitteam": "team"})
	f4 = pd.read_parquet(SCR / "f4_team.parquet")[["season", "team", "U", "gapE", "gapE_N0", "gapA"]]
	tt = tt.merge(f4, on=["season", "team"])
	tt["int_wins"] = (tt.int_g + tt.int_a) / 10.0
	out["team level: corr of fit wins (runs/10) with residuals"] = {c: {era: round(float(np.corrcoef(d.int_wins, d[c])[0, 1]), 3) for era, d in (("fit", tt[tt.season <= FIT[1]]), ("test", tt[tt.season > FIT[1]]))} for c in ("U", "gapE", "gapE_N0", "gapA")}
	tt.to_parquet(SCR / "k2_team.parquet")
	(RES / "k2.json").write_text(json.dumps(out, indent=1))
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
