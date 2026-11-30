"""Stage 2: the lineup-card regression as a REFEREE for WAR variants (protocol P2, use (a)).

Run from the worktree root:  python3 poc/value-discovery/agents/lineup-card/referee.py

For every team-game, x = the sum over that day's STARTERS of (rate carried over from the other four
folds of the season) x (a fixed expected exposure for the lineup slot / start / position). y = the team's
sequencing-neutral, park- and schedule-adjusted run production (or prevention) in that game. Both are
demeaned within team-season-fold, so only day-to-day changes in who started can earn a slope.
Choices (ballast, schedule coefficient) are fitted on 1998-2014; scores are on 2015-2025 (2020 dropped).
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from lib import PHI, RES, Boot, Credit, Data, demean, fmt, prior_mean, rate, sp_expbf, x_bat, x_fld, x_sp

KB = (50, 100, 200, 400, 800, 1600)
KP = (50, 100, 200, 400, 800, 1600, 3200, 6400)
KF = (500, 1000, 2000, 4000, 8000, 16000, 32000)
OUT: dict = {}


def r2_at1(x, y, m):
	return 1 - ((y[m] - x[m]) ** 2).sum() / (y[m] ** 2).sum()


def main() -> None:
	RES.mkdir(exist_ok=True)
	d = Data()
	c = Credit(d)
	g = d.g
	tr, te = d.train, d.test
	bt, btr = Boot(d.gts, te), Boot(d.gts, tr, n=500)
	dm = lambda v: demean(np.asarray(v, dtype=float), d.cell)
	print("team-games", len(g), "train", tr.sum(), "test", te.sum(), "team-seasons test", len(bt.u), flush=True)

	# ---- targets: schedule coefficient fitted on training seasons, within cell
	so = d.lgPA[d.gs] * g.opp_def_rate.to_numpy()
	sd = d.lgBF[d.gs] * g.opp_off_rate.to_numpy()
	a_off = (dm(so)[tr] * dm(g.y_off)[tr]).sum() / (dm(so)[tr] ** 2).sum()
	a_def = (dm(sd)[tr] * dm(g.y_def)[tr]).sum() / (dm(sd)[tr] ** 2).sum()
	print("schedule coefficients (train): off %.3f def %.3f" % (a_off, a_def))
	OUT["schedule_coef"] = {"off": a_off, "def": a_def}
	raw_off, raw_def = dm(g.y_off), dm(g.y_def)
	Y_off, Y_def = dm(g.y_off.to_numpy() - a_off * so), dm(g.y_def.to_numpy() - a_def * sd)
	Y = Y_off + Y_def
	a2o = (dm(so)[tr] * dm(g.y_off_re)[tr]).sum() / (dm(so)[tr] ** 2).sum()
	a2d = (dm(sd)[tr] * dm(g.y_def_re)[tr]).sum() / (dm(sd)[tr] ** 2).sum()
	Yre_off, Yre_def = dm(g.y_off_re.to_numpy() - a2o * so), dm(g.y_def_re.to_numpy() - a2d * sd)
	rmean = pd.Series((g.rs.to_numpy()).astype(float)).groupby(d.gs).transform("mean").to_numpy()
	Yrs, Yra = dm(g.rs.to_numpy() - rmean - a2o * so), dm(-(g.ra.to_numpy() - rmean) - a2d * sd)
	OUT["sd_within"] = {"y_off": float(Y_off[te].std()), "y_def": float(Y_def[te].std()), "y": float(Y[te].std())}
	print("within-cell SD of targets (test):", OUT["sd_within"])

	expbf = sp_expbf(d)

	# ---- offence variants
	off = {}
	tune = {}
	for col in c.bat_cols:
		m = prior_mean(c.bV[col], c.bPA, d, 150)
		tgt = Y_off if col not in ("br_raa", "bq_raa") else dm(g.y_br)
		best = max(KB, key=lambda k: r2_at1(dm(x_bat(d, rate(c.bV[col], c.bPA, k, m))), tgt, tr))
		off[col] = dm(x_bat(d, rate(c.bV[col], c.bPA, best, m)))
		tune[col] = {"k_pa": best, "prior_mean_per_600pa": 600 * m}
	# ---- defence variants
	DEF = {"seq": ("seq", "seq", PHI), "phi0": ("seq", "seq", 0.0), "phi1": ("seq", "seq", 1.0), "fg": ("fip", "full", PHI), "br": ("ra", "full", PHI), "ctx": ("ctx", "ctx", PHI), "type": ("nonbip", "full", PHI)}
	dfn, parts = {}, {}
	for name, (pd_, fd_, phi) in DEF.items():
		V, BF, BPv, BPbf = c.pit(pd_, phi)
		m = prior_mean(V, BF, d, 200)
		kp = max(KP, key=lambda k: r2_at1(dm(x_sp(d, rate(V, BF, k, m), BPv, BPbf, exp=expbf)), Y_def, tr))
		xs = dm(x_sp(d, rate(V, BF, kp, m), BPv, BPbf, exp=expbf))
		FV, FO = c.fld(fd_, phi)
		mf = prior_mean(FV, FO, d, 1000)
		kf = max(KF, key=lambda k: r2_at1(xs + dm(x_fld(d, rate(FV, FO, k, mf))), Y_def, tr))
		xf = dm(x_fld(d, rate(FV, FO, kf, mf)))
		dfn[name], parts[name] = xs + xf, (xs, xf)
		tune["def_" + name] = {"k_bf": kp, "k_outs": kf, "prior_pit_per_800bf": 800 * m, "prior_fld_per_4000outs": 4000 * mf}
	OUT["tuning"] = tune
	print(json.dumps(tune, indent=1, default=float))

	# ---- (1) referee table
	SYS = {
		"ours: sequencing-neutral (phi 0.465)": ("off_lw", "seq"),
		"ours: RE24 context": ("off_ctx", "ctx"),
		"FanGraphs-design replica": ("off_lw", "fg"),
		"Baseball-Reference-design replica": ("off_lw", "br"),
		"ours, phi = 0 (pitcher keeps the pot)": ("off_lw", "phi0"),
		"ours, phi = 1 (fielders get the pot)": ("off_lw", "phi1"),
		"pitcher K/BB/HR + batted-ball type, fielders full plays-made (drops the unexplained pot)": ("off_lw", "type"),
		"ours, baserunning to nobody": ("off_nobr", "seq"),
		"ours, baserunning residual to the batter": ("off_brbat", "seq"),
	}
	rows = []
	ref = None
	for name, (o, f) in SYS.items():
		x = off[o] + dfn[f]
		r, rtr = bt.slope(x, Y), btr.slope(x, Y)
		ro, rd = bt.slope(off[o], Y_off), bt.slope(dfn[f], Y_def)
		rre = bt.slope(x, Yre_off + Yre_def)
		rrun = bt.slope(x, Yrs + Yra)
		if ref is None:
			ref = (r, ro, rd)
		dr2 = r["_r1b"] - ref[0]["_r1b"]
		db = r["_bb"] - ref[0]["_bb"]
		rows.append({"system": name, "beta_test": fmt(r), "beta_train": round(rtr["beta"], 2), "r2_at1_test_pct": round(100 * r["r2_at1"], 2), "r2_ci": f"({100 * r['r2_lo']:.2f}, {100 * r['r2_hi']:.2f})",
			"d_r2_vs_ours_pct": f"{100 * (r['r2_at1'] - ref[0]['r2_at1']):+.3f} ({100 * np.percentile(dr2, 2.5):+.3f}, {100 * np.percentile(dr2, 97.5):+.3f})",
			"d_beta_vs_ours": f"{r['beta'] - ref[0]['beta']:+.3f} ({np.percentile(db, 2.5):+.3f}, {np.percentile(db, 97.5):+.3f})",
			"beta_off": fmt(ro), "r2_off_pct": round(100 * ro["r2_at1"], 2), "beta_def": fmt(rd), "r2_def_pct": round(100 * rd["r2_at1"], 2),
			"d_r2_def_vs_ours_pct": f"{100 * (rd['r2_at1'] - ref[2]['r2_at1']):+.3f} ({100 * np.percentile(rd['_r1b'] - ref[2]['_r1b'], 2.5):+.3f}, {100 * np.percentile(rd['_r1b'] - ref[2]['_r1b'], 97.5):+.3f})",
			"d_r2_off_vs_ours_pct": f"{100 * (ro['r2_at1'] - ref[1]['r2_at1']):+.3f} ({100 * np.percentile(ro['_r1b'] - ref[1]['_r1b'], 2.5):+.3f}, {100 * np.percentile(ro['_r1b'] - ref[1]['_r1b'], 97.5):+.3f})",
			"beta_vs_RE24_target": fmt(rre), "beta_vs_real_runs": fmt(rrun), "sd_x": round(r["sd_x"], 3)})
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / "t1_referee.csv", index=False)
	print("\nT1 referee (test 2015-2025)\n", tab.T.to_string())

	# ---- (2) controls: negative control and placebo
	ctl = []
	x0 = off["off_lw"] + dfn["seq"]
	# (a) team-average smear: every starter carries his team's out-of-fold average rate. Within a team-season-fold
	#     cell this is a constant, so it has no variance to earn a slope with (reported as such), and with
	#     team-season-only fixed effects it shows the leave-fold-out artefact that the fold effect removes.
	bat = d.bat
	tsV = np.zeros((d.NTS, 5)); tsPA = np.zeros((d.NTS, 5))
	np.add.at(tsV, (bat.ts.to_numpy(), bat.fold.to_numpy()), bat.off_lw.to_numpy()); np.add.at(tsPA, (bat.ts.to_numpy(), bat.fold.to_numpy()), bat.pa.to_numpy())
	sm = ((tsV.sum(1, keepdims=True) - tsV) / (tsPA.sum(1, keepdims=True) - tsPA))[d.gts, d.gfold] * d.expPA[d.gs].sum(1)
	ctl.append({"control": "team-average smear, offence, team-season-fold effects", "beta": "undefined", "note": f"within-cell SD of x = {dm(sm)[te].std():.6f} (zero by construction: nothing varies with who started)"})
	sm2, y2 = demean(sm, d.gts), demean(g.y_off.to_numpy() - a_off * so, d.gts)
	r = bt.slope(sm2, y2)
	ctl.append({"control": "team-average smear, offence, team-season effects only (shows the artefact)", "beta": fmt(r), "note": f"SD of x {r['sd_x']:.3f}; negative because a fold's own games are left out of its rate"})
	xr = x_bat(d, rate(c.bV["off_lw"], c.bPA, tune["off_lw"]["k_pa"], prior_mean(c.bV["off_lw"], c.bPA, d, 150)))
	r = bt.slope(demean(xr, d.gts), y2)
	ctl.append({"control": "ours offence, team-season effects only (for comparison with the fold-effect version)", "beta": fmt(r), "note": f"with fold effects: {fmt(bt.slope(off['off_lw'], Y_off))}"})
	# (b) shuffled teammates: starters keep their playing pattern but carry a random teammate's rate
	m_b = prior_mean(c.bV["off_lw"], c.bPA, d, 150)
	Rb = rate(c.bV["off_lw"], c.bPA, tune["off_lw"]["k_pa"], m_b)
	V, BF, BPv, BPbf = c.pit("seq", PHI); Rp = rate(V, BF, tune["def_seq"]["k_bf"], prior_mean(V, BF, d, 200))
	FV, FO = c.fld("seq", PHI); Rf = rate(FV, FO, tune["def_seq"]["k_outs"], prior_mean(FV, FO, d, 1000))
	pl = {"all": [], "off": [], "def": []}
	plr2 = []
	B0, SP0, F0 = d.B.copy(), d.SP.copy(), d.F.copy()

	def shuffle(col: np.ndarray, rng) -> np.ndarray:
		df = pd.DataFrame({"ts": d.gts, "p": col})
		u = df.drop_duplicates().copy()
		u["p2"] = u.groupby("ts").p.transform(lambda s: rng.permutation(s.to_numpy()))
		return df.merge(u, on=["ts", "p"], how="left").p2.to_numpy()

	for seed in range(1, 21):
		rng = np.random.default_rng(seed)
		# batters: one permutation of the team's starting batters, applied to every slot
		df = pd.DataFrame({"ts": np.repeat(d.gts, 9), "p": B0.ravel()})
		u = df.drop_duplicates().copy()
		u["p2"] = u.groupby("ts").p.transform(lambda s: rng.permutation(s.to_numpy()))
		d.B = df.merge(u, on=["ts", "p"], how="left").p2.to_numpy().reshape(-1, 9)
		d.SP = shuffle(SP0, rng)
		d.F = np.column_stack([shuffle(F0[:, j], rng) for j in range(8)])
		xo = dm(x_bat(d, Rb)); xd = dm(x_sp(d, Rp, BPv, BPbf, exp=expbf)) + dm(x_fld(d, Rf))
		pl["off"].append(bt.slope(xo, Y_off)["beta"]); pl["def"].append(bt.slope(xd, Y_def)["beta"])
		rr = bt.slope(xo + xd, Y); pl["all"].append(rr["beta"]); plr2.append(rr["r2_at1"])
	d.B, d.SP, d.F = B0, SP0, F0
	for k in ("all", "off", "def"):
		v = np.array(pl[k])
		ctl.append({"control": f"shuffled teammates placebo ({k}), 20 seeds", "beta": f"mean {v.mean():+.3f}, range {v.min():+.3f} to {v.max():+.3f}", "note": (f"R2 at slope 1: mean {100 * np.mean(plr2):+.2f}% vs real {100 * bt.slope(x0, Y)['r2_at1']:+.2f}%" if k == "all" else "")})
	# (c) protocol-literal exposure: actual PA in the game instead of fixed slot exposure (endogenous)
	xl = np.zeros(len(g)); np.add.at(xl, bat.grow.to_numpy(), Rb[bat.s.to_numpy(), bat.p.to_numpy(), bat.fold.to_numpy()] * bat.pa.to_numpy())
	ctl.append({"control": "ours offence with the game's ACTUAL PA as exposure (protocol-literal)", "beta": fmt(bt.slope(dm(xl), Y_off)), "note": "exposure is an outcome of the game; kept only for comparison"})
	ct = pd.DataFrame(ctl); ct.to_csv(RES / "t2_controls.csv", index=False)
	print("\nT2 controls\n", ct.to_string())

	# ---- (3) confounder sensitivity for the main system
	home, dan = dm(g.home), dm(g.dan)
	lefty = dm((g.opp_sp_hand == "L").astype(float))
	sens = []
	for lab, x, y, ox in (("offence", off["off_lw"], Y_off, dfn["seq"][d.opp_row]), ("defence", dfn["seq"], Y_def, off["off_lw"][d.opp_row])):
		b0 = bt.slope(x, y)
		X = np.column_stack([x, dm(ox), home, dan, lefty])
		b1 = bt.multi(X, y)
		sens.append({"side": lab, "beta_plain": fmt(b0), "beta_with_controls": f"{b1['beta'][0]:+.2f} ({b1['lo'][0]:+.2f}, {b1['hi'][0]:+.2f})",
			"coef_opp_starters_rate": f"{b1['beta'][1]:+.2f} ({b1['lo'][1]:+.2f}, {b1['hi'][1]:+.2f})", "coef_home": round(b1["beta"][2], 3), "coef_day_after_night": round(b1["beta"][3], 3), "coef_opp_lefty": round(b1["beta"][4], 3)})
	st = pd.DataFrame(sens); st.to_csv(RES / "t3_sensitivity.csv", index=False)
	print("\nT3 sensitivity\n", st.T.to_string())

	# ---- (4) decompositions: which component's credit is right
	dec = []

	def add(label, names, X, y, boot=bt):
		r = boot.multi(np.column_stack(X), y)
		for i, n in enumerate(names):
			dec.append({"regression": label, "predictor": n, "coef": f"{r['beta'][i]:+.2f} ({r['lo'][i]:+.2f}, {r['hi'][i]:+.2f})", "sd_x": round(float(np.column_stack(X)[te, i].std()), 3)})

	# defence components, each with its own ballast tuned on train against the full defence target
	def pit_x(design, target):
		V, BF, BPv, BPbf = c.pit(design, PHI); m = prior_mean(V, BF, d, 200)
		k = max(KP, key=lambda k: r2_at1(dm(x_sp(d, rate(V, BF, k, m), BPv, BPbf, exp=expbf)), target, tr))
		tune["comp_pit_" + design] = k
		return dm(x_sp(d, rate(V, BF, k, m), BPv, BPbf, exp=expbf))

	def fld_x(design, target, positions=range(2, 10), base=0.0):
		FV, FO = c.fld(design, PHI); m = prior_mean(FV, FO, d, 1000)
		k = max(KF, key=lambda k: r2_at1(base + dm(x_fld(d, rate(FV, FO, k, m), positions)), target, tr))
		tune["comp_fld_" + design] = k
		return dm(x_fld(d, rate(FV, FO, k, m), positions))

	Ybip, Ycat = dm(g.y_bip), dm(g.y_cat)
	Ynon = dm(g.y_pit.to_numpy() - g.y_bip.to_numpy() - a_def * sd)
	xp0 = pit_x("seq", Y_def) if False else parts["phi0"][0]
	x_non, x_bipres = pit_x("nonbip", Ynon), pit_x("bipres", Ybip)
	x_tz, x_cat = fld_x("tz", Ybip, range(3, 10)), fld_x("cat", Ycat, [2])
	x_tzc = fld_x("tz", Ybip, [2])
	add("defence target ~ pitcher (all balls in play kept) + fielders' full plays-made rating + catcher running game", ["starter+bullpen, phi=0 value", "fielders 3-9 plays-made (full)", "catcher steals/passed balls"], [xp0, x_tz, x_cat], Y_def)
	add("ball-in-play residual target ~ starter's own BIP residual + fielders' plays-made", ["starter BIP residual vs his team", "fielders 3-9 plays-made (full)"], [x_bipres, x_tz], Ybip)
	add("non-BIP + type target ~ starter's K/BB/HR/type value", ["starter non-residual value"], [x_non], Ynon)
	add("catcher running-game target ~ catcher's steals/passed-ball value", ["catcher steals/passed balls"], [x_cat], Ycat)
	for pos in range(3, 10):
		xx = dm(x_fld(d, rate(*c.fld("tz", PHI), tune["comp_fld_tz"], prior_mean(*c.fld("tz", PHI), d, 1000)), [pos]))
		add(f"ball-in-play residual target ~ position {pos} starter's plays-made (alone)", [f"pos {pos}"], [xx], Ybip)
	# offence components
	Ybr = dm(g.y_br)
	add("offence target ~ batting (no baserunning) + runner-credited baserunning", ["batting events", "baserunning (runner credit)"], [off["off_nobr"], off["br_raa"]], Y_off)
	add("baserunning target ~ runner-credited rate", ["baserunning to the runner"], [off["br_raa"]], Ybr)
	add("baserunning target ~ batter-credited rate", ["baserunning residual to the batter"], [off["bq_raa"]], Ybr)
	add("baserunning target ~ both", ["to the runner", "to the batter"], [off["br_raa"], off["bq_raa"]], Ybr)
	# regulars absent: games where a regular (started > 60% of the team's games) did not start
	ng = pd.Series(np.ones(len(g))).groupby(d.gts).transform("sum").to_numpy()
	stc = pd.DataFrame({"ts": np.repeat(d.gts, 9), "p": d.B.ravel()}).value_counts().rename("n").reset_index()
	stc["share"] = stc.n / pd.Series(ng).groupby(d.gts).first().reindex(stc.ts).to_numpy()
	regs = stc[stc.share > 0.6]
	nreg = regs.groupby("ts").size().reindex(np.arange(d.NTS)).fillna(0).to_numpy()[d.gts]
	key = set(zip(regs.ts, regs.p))
	present = np.array([[(t, p) in key for p in row] for t, row in zip(d.gts, d.B)]).sum(1)
	absent = present < nreg
	OUT["regular_absent_share_of_games"] = float(absent[te].mean())
	OUT["regulars_per_team"] = float(nreg[te].mean())
	OUT["mean_absent_regulars_per_game"] = float((nreg - present)[te].mean())
	for lab, msk in (("a regular absent", absent), ("all regulars present", ~absent)):
		bb = Boot(d.gts, te & msk)
		xs_, ys_ = demean(x_bat(d, Rb)[msk], d.cell[msk]), demean((g.y_off.to_numpy() - a_off * so)[msk], d.cell[msk])
		xfull, yfull = np.zeros(len(g)), np.zeros(len(g)); xfull[msk], yfull[msk] = xs_, ys_
		r = bb.slope(xfull, yfull)
		dec.append({"regression": f"offence, games with {lab} ({(te & msk).sum()} team-games)", "predictor": "ours offence", "coef": fmt(r), "sd_x": round(r["sd_x"], 3)})
	# why is the offence slope above 1? split the lineup into regulars and everyone else, and vary the ballast
	xr_, xn_ = np.zeros(len(g)), np.zeros(len(g))
	isreg = np.array([[(t, p) in key for p in row] for t, row in zip(d.gts, d.B)])
	for j in range(9):
		v = np.where(d.BPOS[:, j] == 1, 0.0, Rb[d.gs, d.B[:, j], d.gfold] * d.expPA[d.gs, j])
		xr_ += np.where(isreg[:, j], v, 0.0); xn_ += np.where(isreg[:, j], 0.0, v)
	add("offence target ~ regulars' carried-over rates + non-regular starters' rates", ["regulars (started >60% of team games)", "other starters"], [dm(xr_), dm(xn_)], Y_off)
	for k in KB:
		for lab, mm in (("low-playing-time prior", m_b), ("prior = league average", 0.0)):
			r = bt.slope(dm(x_bat(d, rate(c.bV["off_lw"], c.bPA, k, mm))), Y_off)
			dec.append({"regression": f"offence slope by ballast: k = {k} PA, {lab}", "predictor": "ours offence", "coef": fmt(r) + f"; R2 at slope 1 = {100 * r['r2_at1']:.3f}%", "sd_x": round(r["sd_x"], 3)})
	for k in KP:
		for des in ("nonbip", "bipres"):
			V_, BF_, BPv_, BPbf_ = c.pit(des, PHI)
			r = bt.slope(dm(x_sp(d, rate(V_, BF_, k, prior_mean(V_, BF_, d, 200)), BPv_, BPbf_, exp=expbf)), Ynon if des == "nonbip" else Ybip)
			dec.append({"regression": f"starter component slope by ballast: k = {k} BF", "predictor": des, "coef": fmt(r) + f"; R2 at slope 1 = {100 * r['r2_at1']:.3f}%", "sd_x": round(r["sd_x"], 3)})
	for k in KF:
		FV_, FO_ = c.fld("tz", PHI)
		r = bt.slope(dm(x_fld(d, rate(FV_, FO_, k, prior_mean(FV_, FO_, d, 1000)), range(3, 10))), Ybip)
		dec.append({"regression": f"fielders 3-9 plays-made slope by ballast: k = {k} outs", "predictor": "tz", "coef": fmt(r) + f"; R2 at slope 1 = {100 * r['r2_at1']:.3f}%", "sd_x": round(r["sd_x"], 3)})
	dt = pd.DataFrame(dec); dt.to_csv(RES / "t4_decomposition.csv", index=False)
	print("\nT4 decompositions\n", dt.to_string())
	OUT["tuning"] = tune
	(RES / "referee_meta.json").write_text(json.dumps(OUT, indent="\t", default=float) + "\n")


if __name__ == "__main__":
	main()
