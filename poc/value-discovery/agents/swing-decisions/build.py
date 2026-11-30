"""Per-pitch run ledger and decision/execution split for one Savant season.

Run from the worktree root:  python3 poc/value-discovery/agents/swing-decisions/build.py 2025

Writes scratch/ledger_<season>.parquet: one row per pitch with
  v_re   : RE24 ledger value (runs + V(next state) - V(this state), base-out-count states)
  v      : context-neutral linear-weight ledger value (count-only states; PA telescopes to LW(event) - V00)
  ex, dec, xs, call, bip, unm : the split of v (see RESULT.md)
  stuff  : pitcher 'stuff' slice carved out of xs (variant S)
Cross-fitting: every expectation applied to a pitch is fitted on the OTHER fold.
Fold = parity of the game date's day number (days since 1970-01-01), pre-declared.
"""
import sys
import os
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
SCR = os.path.join(HERE, "scratch")
DATA = os.path.join(HERE, "..", "..", "data", "savant_pitch")
K = 30.0  # shrinkage pseudo-count toward the parent cell (fixed a priori, not tuned)

COLS = ["game_pk", "game_date", "at_bat_number", "pitch_number", "inning", "inning_topbot", "home_team", "away_team",
	"batter", "pitcher", "fielder_2", "stand", "p_throws", "balls", "strikes", "outs_when_up", "on_1b", "on_2b", "on_3b",
	"bat_score", "post_bat_score", "description", "events", "des", "pitch_type", "plate_x", "plate_z", "sz_top", "sz_bot",
	"release_speed", "pfx_x", "pfx_z", "release_extension", "release_spin_rate", "launch_speed", "launch_angle", "hc_x", "hc_y",
	"delta_run_exp", "bat_speed", "swing_length", "estimated_woba_using_speedangle"]

SWING = {"foul", "hit_into_play", "swinging_strike", "foul_tip", "swinging_strike_blocked", "foul_bunt", "missed_bunt", "bunt_foul_tip"}
TAKE = {"ball", "called_strike", "blocked_ball", "hit_by_pitch"}
GROUP = {"FF": "hard", "SI": "hard", "FA": "hard", "FC": "cut", "SL": "brk", "ST": "brk", "CU": "brk", "KC": "brk", "SV": "brk",
	"CS": "brk", "SC": "brk", "CH": "off", "FS": "off", "FO": "off", "EP": "off", "KN": "off"}


def load(season):
	d = pd.read_parquet(os.path.join(DATA, f"{season}.parquet"), columns=COLS)
	d = d[d.game_type.eq("R")] if "game_type" in d else d
	d = d.sort_values(["game_pk", "at_bat_number", "pitch_number"], kind="stable").reset_index(drop=True)
	d["half"] = d.game_pk.astype(np.int64) * 100 + d.inning.astype(np.int64) * 2 + d.inning_topbot.eq("Bot").astype(np.int64)
	d["pa"] = d.game_pk.astype(np.int64) * 1000 + d.at_bat_number.astype(np.int64)
	day = (pd.to_datetime(d.game_date) - pd.Timestamp("1970-01-01")).dt.days
	d["fold"] = (day % 2).astype(np.int8)
	d["bases"] = d.on_1b.notna().astype(int) + 2 * d.on_2b.notna().astype(int) + 4 * d.on_3b.notna().astype(int)
	d["bo"] = d.bases * 3 + d.outs_when_up.astype(int)
	d["cnt"] = d.balls.clip(0, 3).astype(int) * 3 + d.strikes.clip(0, 2).astype(int)
	d["runs"] = (d.post_bat_score - d.bat_score).astype(float)
	d["bat_team"] = np.where(d.inning_topbot.eq("Top"), d.away_team, d.home_team)
	d["fld_team"] = np.where(d.inning_topbot.eq("Top"), d.home_team, d.away_team)
	return d


def re_tables(d):
	"""Run expectancy by base-out state and by base-out-count state, from this season's complete half-innings.

	A half-inning is 'complete' unless it is the game's last half-inning and in the 9th or later (walk-offs/rain stop
	it short of three outs); such halves are left out of the fit, as is standard."""
	g = d.groupby("half")
	end_score = g.post_bat_score.transform("last")
	d["to_end"] = end_score - d.bat_score
	last_half = d.groupby("game_pk").half.transform("max")
	ok = ~((d.half == last_half) & (d.inning >= 9))
	first = d.pa.ne(d.pa.shift())
	re_bo = d[ok & first].groupby("bo").to_end.mean()
	re_boc = d[ok].groupby(["bo", "cnt"]).to_end.mean()
	return re_bo, re_boc


def ledgers(d):
	re_bo, re_boc = re_tables(d)
	n = len(d)
	nxt_same_half = d.half.shift(-1).eq(d.half).to_numpy()
	nxt_same_pa = d.pa.shift(-1).eq(d.pa).to_numpy()
	V = re_boc.reindex(pd.MultiIndex.from_arrays([d.bo, d.cnt])).to_numpy()
	Vn = np.where(nxt_same_half, np.roll(V, -1), 0.0)
	d["v_re"] = d.runs.to_numpy() + Vn - V  # exact telescoping over the half-inning
	# RE24 of each PA (runs in PA + RE(next PA start) - RE(this PA start)); used only to price events.
	first = d.pa.ne(d.pa.shift())
	pa = d.groupby("pa", sort=False).agg(half=("half", "first"), bo=("bo", "first"), runs=("runs", "sum"), ev=("events", "last"))
	pa["re0"] = re_bo.reindex(pa.bo).to_numpy()
	pa["re1"] = np.where(pa.half.shift(-1).eq(pa.half), pa.re0.shift(-1), 0.0)
	pa["re24"] = pa.runs + pa.re1 - pa.re0
	lw = pa[pa.ev.notna() & pa.ev.ne("truncated_pa")].groupby("ev").re24.mean()
	pa["lw"] = pa.ev.map(lw)
	d["lw_pa"] = d.pa.map(pa.lw)
	d["ev_pa"] = d.pa.map(pa.ev)
	keep = d.ev_pa.notna() & d.ev_pa.ne("truncated_pa")
	# count value V(b,s): mean LW of every PA that reached that count (count-only, context-neutral)
	reach = d[keep].drop_duplicates(["pa", "cnt"])
	vc = reach.groupby("cnt").lw_pa.mean()
	Vc = d.cnt.map(vc).to_numpy()
	Vc_next = np.where(nxt_same_pa, np.roll(Vc, -1), np.nan)
	term = ~nxt_same_pa
	v = np.where(term, d.lw_pa.to_numpy() - Vc, Vc_next - Vc)
	d["v"] = np.where(keep, v, np.nan)
	d["term"] = term
	return d, re_bo, re_boc, lw, vc


def features(d):
	away = pd.Series(np.where(d.stand.eq("L"), -d.plate_x, d.plate_x), index=d.index)
	h = (d.sz_top - d.sz_bot).where(lambda s: s > 0.5)
	zn = (d.plate_z - d.sz_bot) / h
	d["xb"] = np.clip(np.floor((away + 1.8) / 0.2), -1, 18).astype("Int64")
	d["zb"] = np.clip(np.floor((zn + 0.7) / 0.1), -1, 24).astype("Int64")
	d["xb2"] = d.xb // 2
	d["zb2"] = d.zb // 2
	d["grp"] = d.pitch_type.map(GROUP)
	d["plat"] = (d.stand == d.p_throws).astype(int)
	# batter hand x pitcher hand (4 combos): mirroring x by batter hand assumes the called zone is symmetric for
	# lefties and righties; it is not, so the hand itself must be a key (found when batter call credit tracked hand)
	d["hands"] = d.stand.eq("L").astype(int) * 2 + d.p_throws.eq("L").astype(int)
	d["cnt_l"] = d.cnt * 2 + d.stand.eq("L").astype(int)
	d["sk"] = d.strikes.clip(0, 2).astype(int)
	d["is_swing"] = d.description.isin(SWING)
	d["is_take"] = d.description.isin(TAKE)
	d["model_ok"] = d.v.notna() & (d.is_swing | d.is_take) & d.xb.notna() & d.zb.notna() & d.grp.notna()
	# contact features
	sa = np.degrees(np.arctan2(d.hc_x - 125.42, 198.27 - d.hc_y))
	sa = np.where(d.stand.eq("L"), -sa, sa)  # positive = opposite field for both hands
	d["spr"] = pd.cut(sa, [-90, -15, 15, 90], labels=False)
	d["evb"] = np.clip(np.floor((d.launch_speed - 40) / 3), -1, 28)
	d["lab"] = np.clip(np.floor((d.launch_angle + 60) / 5), -1, 27)
	return d


def grid_smooth(fit, app, y, by="cnt"):
	"""Kernel (3x3 box, i.e. +-0.2 ft across, +-10% of zone height up/down) smoothed mean of y on the location grid
	within each value of `by`. Used as the base prior: plain shrinkage toward a coarse parent is biased here, because
	sparse cells sit far from the zone where the parent's rate does not apply (found and fixed, see RESULT.md)."""
	nx, nz = 20, 26
	nb = int(max(fit[by].max(), app[by].max())) + 1
	S = np.zeros((nb, nx, nz))
	N = np.zeros((nb, nx, nz))
	bi = fit[by].to_numpy(int)
	xi = fit.xb.to_numpy(int) + 1
	zi = fit.zb.to_numpy(int) + 1
	np.add.at(S, (bi, xi, zi), fit[y].to_numpy(float))
	np.add.at(N, (bi, xi, zi), 1.0)
	def blur(A):
		P = np.pad(A, ((0, 0), (1, 1), (1, 1)))
		return sum(P[:, 1 + dx:1 + dx + nx, 1 + dz:1 + dz + nz] for dx in (-1, 0, 1) for dz in (-1, 0, 1))
	Sb, Nb = blur(S), blur(N)
	M = np.where(Nb > 0, Sb / np.maximum(Nb, 1e-9), np.nan)
	def look(df):
		return M[df[by].to_numpy(int), df.xb.to_numpy(int) + 1, df.zb.to_numpy(int) + 1]
	return look(fit), look(app)


def hier_mean(fit, app, y, levels, k=K, base=None):
	"""Empirical-Bayes cell mean: each level's cell mean shrunk toward the coarser level's, k pseudo-counts.

	fit/app are DataFrames (fit rows train, app rows receive); levels = list of key lists, coarse to fine.
	base = optional (prior_on_fit_rows, prior_on_app_rows) arrays to start from instead of the grand mean."""
	est = np.full(len(app), fit[y].mean())
	prior_fit = np.full(len(fit), fit[y].mean())
	if base is not None:
		prior_fit = np.where(np.isnan(base[0]), prior_fit, base[0])
		est = np.where(np.isnan(base[1]), est, base[1])
	for keys in levels:
		g = fit.assign(_p=prior_fit).groupby(keys, observed=True).agg(s=(y, "sum"), n=(y, "size"), p=("_p", "mean"))
		g["m"] = (g.s + k * g.p) / (g.n + k)
		idx_fit = pd.MultiIndex.from_frame(fit[keys]) if len(keys) > 1 else pd.Index(fit[keys[0]])
		idx_app = pd.MultiIndex.from_frame(app[keys]) if len(keys) > 1 else pd.Index(app[keys[0]])
		mf = g.m.reindex(idx_fit).to_numpy()
		ma = g.m.reindex(idx_app).to_numpy()
		prior_fit = np.where(np.isnan(mf), prior_fit, mf)
		est = np.where(np.isnan(ma), est, ma)
	return est


def region(df):
	"""Coarse zone region from the bin centres: 0 heart, 1 edge, 2 chase, 3 waste (calibration groups only)."""
	a = (df.xb.to_numpy(float) + 0.5) * 0.2 - 1.8
	z = (df.zb.to_numpy(float) + 0.5) * 0.1 - 0.7
	r = np.full(len(df), 3)
	r = np.where((np.abs(a) < 1.4) & (z > -0.4) & (z < 1.4), 2, r)
	r = np.where((np.abs(a) < 0.95) & (z > -0.05) & (z < 1.05), 1, r)
	r = np.where((np.abs(a) < 0.6) & (z > 0.15) & (z < 0.85), 0, r)
	return r


def loc_mean(fit, app, y, k=10.0):
	"""Location model used for P(swing), E[v | swing], E[v | take]: kernel-smoothed (count x batter hand) location surface, then
	the raw cell, then pitch group, then batter hand x pitcher hand, each shrunk toward the one before (k=10). Shrinkage
	toward a smoothed surface still leaves a small rim bias, so a final calibration makes the fit-fold residual zero
	within each count x batter hand x zone-region group (12 x 2 x 4); the same offsets are applied to the other fold."""
	bf, ba = grid_smooth(fit, app, y, by="cnt_l")
	ef = hier_mean(fit, fit, y, LOC_LEVELS, k=k, base=(bf, bf))
	ea = hier_mean(fit, app, y, LOC_LEVELS, k=k, base=(bf, ba))
	key_f = fit.cnt_l.to_numpy(int) * 4 + region(fit)
	key_a = app.cnt_l.to_numpy(int) * 4 + region(app)
	off = pd.Series(fit[y].to_numpy(float) - ef).groupby(key_f).mean()
	return ea + off.reindex(key_a).fillna(0.0).to_numpy()


LOC_LEVELS = [["cnt_l", "xb", "zb"], ["cnt_l", "xb", "zb", "grp"], ["cnt_l", "xb", "zb", "grp", "hands"]]
BIP_LEVELS = [["lab"], ["evb", "lab"], ["evb", "lab", "spr"]]


def stuff_fit(fit, app):
	"""Variant S: linear 'stuff' adjustment to the swing outcome, fitted per pitch group by least squares on the
	swing-execution residual (v - Es) with velocity, movement (mirrored to arm side), extension, spin."""
	out = np.zeros(len(app))
	def X(df):
		arm = np.where(df.p_throws.eq("L"), -df.pfx_x, df.pfx_x)
		cols = [df.release_speed, arm, df.pfx_z, df.release_extension, df.release_spin_rate / 1000.0]
		Z = np.column_stack([c.to_numpy(dtype=float) if hasattr(c, "to_numpy") else c for c in cols])
		return Z
	for gname in ["hard", "cut", "brk", "off"]:
		f = fit[(fit.grp == gname)]
		Zf = X(f)
		okf = np.isfinite(Zf).all(1)
		mu = Zf[okf].mean(0)
		sd = Zf[okf].std(0)
		Zs = (Zf[okf] - mu) / sd
		A = np.column_stack([np.ones(okf.sum()), Zs, Zs ** 2])
		coef, *_ = np.linalg.lstsq(A, (f.v - f.es).to_numpy()[okf], rcond=None)
		centre = (A @ coef).mean()  # league-average stuff within the group = 0 on the fit sample
		m = (app.grp == gname).to_numpy()
		Za = (X(app[m]) - mu) / sd
		Aa = np.column_stack([np.ones(len(Za)), Za, Za ** 2])
		pred = Aa @ coef
		pred = np.where(np.isfinite(pred), pred - centre, 0.0)
		out[m] = pred
	return out


def split(d):
	"""Cross-fitted decomposition v = ex + dec + xs + call + bip (+ unm for unmodelled pitches)."""
	for c in ["ps", "es", "et", "vq", "stuff"]:
		d[c] = np.nan
	for f in (0, 1):
		fit = d[d.model_ok & (d.fold != f)]
		app_m = d.model_ok & (d.fold == f)
		app = d[app_m]
		d.loc[app_m, "ps"] = loc_mean(fit.assign(sw=fit.is_swing.astype(float)), app, "sw")
		d.loc[app_m, "es"] = loc_mean(fit[fit.is_swing], app, "v")
		d.loc[app_m, "et"] = loc_mean(fit[fit.is_take], app, "v")
		bipf = fit[fit.description.eq("hit_into_play") & fit.evb.notna() & fit.lab.notna()]
		bm = app_m & d.description.eq("hit_into_play") & d.evb.notna() & d.lab.notna()
		bfit = bipf.assign(spr=bipf.spr.fillna(1))
		# fit on the event's linear weight (count-free), then subtract this pitch's count value V(b,s) = LW - v:
		# a ball in play ends the PA, so its ledger value is LW(event) - V(count). Fitting v directly would let the
		# count leak between the batter's contact credit and the ball-in-play residual (found and fixed).
		pred = hier_mean(bfit, d[bm].assign(spr=d.loc[bm, "spr"].fillna(1)), "lw_pa", BIP_LEVELS)
		d.loc[bm, "vq"] = pred - (d.loc[bm, "lw_pa"] - d.loc[bm, "v"]).to_numpy()
	for f in (0, 1):
		fit = d[d.model_ok & d.is_swing & (d.fold != f)]
		app_m = d.model_ok & d.is_swing & (d.fold == f)
		d.loc[app_m, "stuff"] = stuff_fit(fit, d[app_m])
	m = d.model_ok
	sw = d.is_swing
	ex = d.ps * d.es + (1 - d.ps) * d.et
	d["ex"] = np.where(m, ex, 0.0)
	d["dec"] = np.where(m, np.where(sw, (1 - d.ps) * (d.es - d.et), -d.ps * (d.es - d.et)), 0.0)
	# swing execution, split at contact quality: batter gets up to the contact's expected value, the rest is the
	# ball-in-play residual (fielders, park-free luck, batter's foot speed on grounders)
	vq = np.where(d.vq.notna(), d.vq, d.v)
	d["xs"] = np.where(m & sw, vq - d.es, 0.0)
	d["bip"] = np.where(m & sw, d.v - vq, 0.0)
	d["call"] = np.where(m & ~sw, d.v - d.et, 0.0)
	d["stuff"] = np.where(m & sw, d.stuff.fillna(0.0), 0.0)
	d["unm"] = np.where(m, 0.0, d.v.fillna(0.0))
	return d


def main():
	season = int(sys.argv[1]) if len(sys.argv) > 1 else 2025
	os.makedirs(SCR, exist_ok=True)
	d = load(season)
	d, re_bo, re_boc, lw, vc = ledgers(d)
	d = features(d)
	d = split(d)
	# Recentre: by definition the league's decision, swing-execution and call slices average zero in every count
	# (and batter hand, fold). The cross-fitted models leave small league totals (~0.1 run per 1000 pitches); move
	# each count's league mean of those slices into ex, so the pitch total is unchanged (conservation kept).
	for c, m in [("dec", d.model_ok), ("xs", d.model_ok & d.is_swing), ("call", d.model_ok & ~d.is_swing)]:
		mean_c = d[m].groupby(["fold", "cnt_l"])[c].transform("mean")
		d.loc[m, c] = d.loc[m, c] - mean_c
		d.loc[m, "ex"] = d.loc[m, "ex"] + mean_c
	out = d[["game_pk", "game_date", "fold", "pa", "half", "at_bat_number", "pitch_number", "batter", "pitcher", "fielder_2",
		"bat_team", "fld_team", "stand", "p_throws", "balls", "strikes", "cnt", "description", "events", "ev_pa", "term",
		"pitch_type", "grp", "release_speed", "launch_speed", "launch_angle", "bat_speed", "swing_length", "plate_x", "plate_z",
		"sz_top", "sz_bot", "estimated_woba_using_speedangle", "delta_run_exp", "v_re", "v", "lw_pa", "ps", "es", "et", "vq",
		"ex", "dec", "xs", "call", "bip", "stuff", "unm", "is_swing", "model_ok"]]
	out.to_parquet(os.path.join(SCR, f"ledger_{season}.parquet"), index=False)
	pd.DataFrame({"lw": lw}).to_csv(os.path.join(SCR, f"lw_{season}.csv"))
	pd.DataFrame({"V": vc}).to_csv(os.path.join(SCR, f"count_value_{season}.csv"))
	print("rows", len(out), "with v", out.v.notna().sum(), "modelled", out.model_ok.sum())


if __name__ == "__main__":
	main()
