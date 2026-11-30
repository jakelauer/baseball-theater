"""Stage 4: score the lineup-card (ridge) estimator from rapm.py.

Run from the worktree root:  python3 poc/value-discovery/agents/lineup-card/rapm_score.py

Penalty multiplier chosen on 1998-2014 out-of-fold; everything reported is 2015-2025 unless labelled.
"""
from __future__ import annotations

import glob
import json

import numpy as np
import pandas as pd

from lib import PHI, RES, SC, SEASONS, TRAIN_END, Boot, Credit, Data, demean, fmt, prior_mean, rate, sp_expbf, x_bat, x_fld, x_sp
from rapm import MULT, WAR


def corr(a, b):
	a, b = np.asarray(a, float), np.asarray(b, float)
	if len(a) < 10:
		return np.nan, np.nan, np.nan
	r = np.corrcoef(a, b)[0, 1]
	z, se = np.arctanh(r), 1 / np.sqrt(len(a) - 3)
	return r, np.tanh(z - 1.96 * se), np.tanh(z + 1.96 * se)


def cs(a, b):
	r, lo, hi = corr(a, b)
	return f"{r:+.2f} ({lo:+.2f}, {hi:+.2f}) n={len(a)}"


def main() -> None:
	d = Data()
	g = d.g
	meta = json.loads((RES / "referee_meta.json").read_text())
	tune = meta["tuning"]
	a_off, a_def = meta["schedule_coef"]["off"], meta["schedule_coef"]["def"]
	dm = lambda v: demean(np.asarray(v, dtype=float), d.cell)
	Y = {"off": dm(g.y_off.to_numpy() - a_off * d.lgPA[d.gs] * g.opp_def_rate.to_numpy()), "def": dm(g.y_def.to_numpy() - a_def * d.lgBF[d.gs] * g.opp_off_rate.to_numpy()), "bip": dm(g.y_bip.to_numpy())}
	z = np.load(SC / "rapm_oof.npz")
	xo = {"off": z["off"], "def": z["deff"], "bip": z["bip"]}
	tr, te = d.train, d.test
	bt = Boot(d.gts, te)
	r2 = lambda x, y, m: 1 - ((y[m] - x[m]) ** 2).sum() / (y[m] ** 2).sum()
	best = {}
	for k in xo:
		sc = [r2(dm(xo[k][:, i]), Y[k], tr) for i in range(len(MULT))]
		best[k] = int(np.argmax(sc))
		print(k, "train R2 by multiplier", [round(100 * v, 3) for v in sc], "->", MULT[best[k]])
	out = {"multiplier": {k: MULT[v] for k, v in best.items()}}

	# event-credit predictors, exactly as in the referee
	c = Credit(d)
	expbf = sp_expbf(d)
	mb = prior_mean(c.bV["off_lw"], c.bPA, d, 150)
	ev = {"off": dm(x_bat(d, rate(c.bV["off_lw"], c.bPA, tune["off_lw"]["k_pa"], mb)))}
	V, BF, BPv, BPbf = c.pit("seq", PHI); FV, FO = c.fld("seq", PHI)
	ev["def"] = dm(x_sp(d, rate(V, BF, tune["def_seq"]["k_bf"], prior_mean(V, BF, d, 200)), BPv, BPbf, exp=expbf)) + dm(x_fld(d, rate(FV, FO, tune["def_seq"]["k_outs"], prior_mean(FV, FO, d, 1000))))
	TV, TO = c.fld("tz", PHI)
	ev["bip"] = dm(x_fld(d, rate(TV, TO, tune["comp_fld_tz"], prior_mean(TV, TO, d, 1000)), range(3, 10)))
	CV, CO = c.fld("cat", PHI)
	ev_cat = dm(x_fld(d, rate(CV, CO, tune["comp_fld_cat"], prior_mean(CV, CO, d, 1000)), [2]))
	rows = []
	for k, lab in (("off", "offence"), ("def", "run prevention"), ("bip", "ball-in-play residual")):
		xr = dm(xo[k][:, best[k]])
		a, b = bt.slope(xr, Y[k]), bt.slope(ev[k], Y[k])
		j = bt.multi(np.column_stack([ev[k], xr]), Y[k])
		dd = a["_r1b"] - b["_r1b"]
		rows.append({"target": lab, "ridge_beta": fmt(a), "ridge_r2_at1_pct": round(100 * a["r2_at1"], 3), "event_credit_beta": fmt(b), "event_r2_at1_pct": round(100 * b["r2_at1"], 3),
			"ridge_minus_event_r2_pct": f"{100 * (a['r2_at1'] - b['r2_at1']):+.3f} ({100 * np.percentile(dd, 2.5):+.3f}, {100 * np.percentile(dd, 97.5):+.3f})",
			"joint_coef_event": f"{j['beta'][0]:+.2f} ({j['lo'][0]:+.2f}, {j['hi'][0]:+.2f})", "joint_coef_ridge": f"{j['beta'][1]:+.2f} ({j['lo'][1]:+.2f}, {j['hi'][1]:+.2f})"})
	# parts of the defence models
	dp, bp = z["defparts"][:, best["def"]], z["bipparts"][:, best["bip"]]
	xc = dm(z["cat"][:, best["def"]])
	for lab, x, y, e in (("def model: starting pitcher part", dm(dp[:, 0]), Y["def"], None), ("def model: 8 fielders part", dm(dp[:, 1]), Y["def"], None), ("def model: catcher only", xc, Y["def"], ev_cat), ("bip model: fielders part", dm(bp[:, 1]), Y["bip"], ev["bip"])):
		a = bt.slope(x, y)
		row = {"target": lab, "ridge_beta": fmt(a), "ridge_r2_at1_pct": round(100 * a["r2_at1"], 3)}
		if e is not None:
			j = bt.multi(np.column_stack([e, x]), y)
			row["joint_coef_event"] = f"{j['beta'][0]:+.2f} ({j['lo'][0]:+.2f}, {j['hi'][0]:+.2f})"; row["joint_coef_ridge"] = f"{j['beta'][1]:+.2f} ({j['lo'][1]:+.2f}, {j['hi'][1]:+.2f})"
		rows.append(row)
	t = pd.DataFrame(rows); t.to_csv(RES / "t5_ridge_vs_event.csv", index=False)
	print("\nT5 ridge estimator vs event credit, out of fold, test seasons\n", t.T.to_string())

	# ---- reliability
	eff = pd.read_parquet(SC / "rapm_effects.parquet")
	eff = eff[eff.apply(lambda r: False, axis=1)] if False else eff
	keep = np.zeros(len(eff), dtype=bool)
	for k, i in best.items():
		keep |= ((eff.kind == k) & np.isclose(eff["mult"], MULT[i])).to_numpy()
	eff = eff[keep]
	par = g.parity.to_numpy()
	# starts by (season, player, pos-code, parity): pos 0 = batter, 1 = starting pitcher, 2..9 fielders
	st = []
	for j in range(9):
		ok = d.BPOS[:, j] != 1
		st.append(pd.DataFrame({"season": g.season[ok], "p": d.B[ok, j], "pos": 0, "par": par[ok]}))
	st.append(pd.DataFrame({"season": g.season, "p": d.SP, "pos": 1, "par": par}))
	for j in range(8):
		st.append(pd.DataFrame({"season": g.season, "p": d.F[:, j], "pos": j + 2, "par": par}))
	st = pd.concat(st).groupby(["season", "p", "pos", "par"]).size().unstack(fill_value=0).rename(columns={0: "n0", 1: "n1"}).reset_index()
	st["n"] = st.n0 + st.n1
	w = eff.pivot_table(index=["season", "kind", "p", "pos"], columns="fit", values="theta").reset_index().merge(st, on=["season", "p", "pos"], how="left")

	# event-credit rates on the same halves and seasons, per game started (rate x a typical game's exposure)
	ch = Credit(d, split="parity", nsplit=2, mode="oof")   # slot 0 holds the parity-1 half, slot 1 the parity-0 half
	ca = Credit(d, mode="all")
	smap = {y: i for i, y in enumerate(SEASONS)}
	si, pi = w.season.map(smap).to_numpy(), w.p.to_numpy()
	isb, isf, isc, issp = (w.pos == 0).to_numpy(), (w.pos >= 3).to_numpy(), (w.pos == 2).to_numpy(), (w.pos == 1).to_numpy()
	pj = np.clip(w.pos.to_numpy() - 2, 0, 7)

	def ev_rate(cr, which, sl):
		if which == "bat":
			return np.divide(cr.bV["off_lw"][si, pi, sl], cr.bPA[si, pi, sl], out=np.full(len(w), np.nan), where=cr.bPA[si, pi, sl] > 0) * 4.2
		if which == "pit":
			Vp, BFp, _, _ = cr.pit("seq", PHI)
			return np.divide(Vp[si, pi, sl], BFp[si, pi, sl], out=np.full(len(w), np.nan), where=BFp[si, pi, sl] > 0) * 25
		Vf, Of = cr.fld(which, PHI)
		return np.divide(Vf[si, pi, pj, sl], Of[si, pi, pj, sl], out=np.full(len(w), np.nan), where=Of[si, pi, pj, sl] > 0) * 25

	for nm, cr, sl in (("e1", ch, 0), ("e0", ch, 1), ("efull", ca, 0)):
		w["bat_" + nm] = ev_rate(cr, "bat", sl); w["tz_" + nm] = ev_rate(cr, "tz", sl); w["cat_" + nm] = ev_rate(cr, "cat", sl); w["pit_" + nm] = ev_rate(cr, "pit", sl); w["fseq_" + nm] = ev_rate(cr, "full", sl)
	w["test"] = w.season > TRAIN_END
	rel = []
	groups = [("batting effect (off model)", "off", isb, "bat", 40, 80), ("starting pitcher (def model)", "def", issp, "pit", 10, 20), ("catcher, all run prevention (def model)", "def", isc, "fseq", 30, 60), ("catcher (bip model)", "bip", isc, "tz", 30, 60),
		("fielders 3-9 (bip model)", "bip", isf, "tz", 40, 80), ("fielders 3-9 (def model)", "def", isf, "tz", 40, 80)]
	nxt = {y: SEASONS[i + 1] for i, y in enumerate(SEASONS[:-1]) if SEASONS[i + 1] == y + 1}
	for lab, kind, msk, evn, mh, mf in groups:
		x = w[(w.kind == kind) & msk]
		for per, sub in (("2015-2025", x[x.test]), ("1998-2014", x[~x.test])):
			h = sub[(sub.n0 >= mh) & (sub.n1 >= mh)]
			h2 = h.dropna(subset=[evn + "_e0", evn + "_e1"])
			f = sub[sub.n >= mf].copy()
			f["season2"] = f.season.map(nxt)
			yy = f.merge(f[["season", "p", "pos", "full0", evn + "_efull"]].rename(columns={"season": "season2", "full0": "full_next", evn + "_efull": "ev_next"}), on=["season2", "p", "pos"])
			rel.append({"stat": lab, "seasons": per, "min starts per half / season": f"{mh} / {mf}",
				"ridge odd-even r": cs(h.par0, h.par1), "event-credit odd-even r (same players)": cs(h2[evn + "_e0"], h2[evn + "_e1"]),
				"ridge one half vs event-credit other half": cs(np.r_[h2.par0, h2.par1], np.r_[h2[evn + "_e1"], h2[evn + "_e0"]]),
				"ridge year-to-year r": cs(yy.full0, yy.full_next), "event-credit year-to-year r": cs(yy[evn + "_efull"], yy.ev_next),
				"same-season r, ridge vs event credit": cs(f.dropna(subset=[evn + "_efull"]).full0, f.dropna(subset=[evn + "_efull"])[evn + "_efull"]),
				"SD ridge / SD event (runs per game started)": f"{f.full0.std():.3f} / {f[evn + '_efull'].std():.3f}"})
	rt = pd.DataFrame(rel); rt.to_csv(RES / "t6_ridge_reliability.csv", index=False)
	print("\nT6 reliability\n", rt.T.to_string())

	# ---- names and crosswalk
	reg = pd.concat([pd.read_csv(f, usecols=["key_retro", "key_mlbam", "name_first", "name_last"], low_memory=False) for f in glob.glob(WAR + "/register/people-*.csv")]).dropna(subset=["key_retro"])
	reg["name"] = reg.name_first.fillna("") + " " + reg.name_last.fillna("")
	names = reg.drop_duplicates("key_retro").set_index("key_retro")
	w["retro"] = d.players[w.p.to_numpy()]
	w["name"] = names.name.reindex(w.retro).to_numpy()
	w["mlbam"] = names.key_mlbam.reindex(w.retro).to_numpy()
	teams = pd.concat([pd.DataFrame({"season": g.season, "p": d.B[:, j], "team": g.team}) for j in range(9)] + [pd.DataFrame({"season": g.season, "p": d.F[:, 0], "team": g.team})]).groupby(["season", "p"]).team.agg(lambda s: "/".join(sorted(set(s))))
	w["team"] = teams.reindex(pd.MultiIndex.from_frame(w[["season", "p"]])).to_numpy()
	lb = []
	L = w[w.season == 2025]
	for lab, kind, msk, evn, mn, per in (("batting: runs per 150 starts vs the teammates who filled in", "off", L.pos == 0, "bat", 100, 150), ("fielding 3-9 (bip model): runs per 150 starts", "bip", L.pos >= 3, "tz", 100, 150), ("catcher run prevention (def model): runs per 120 starts", "def", L.pos == 2, "fseq", 70, 120)):
		x = L[(L.kind == kind) & msk & (L.n >= mn)].copy()
		x["ridge"] = (x.full0 * per).round(1); x["event_credit"] = (x[evn + "_efull"] * per).round(1)
		x = x.sort_values("ridge", ascending=False)
		nshow = 10 if kind != "def" else 5
		for side, y in (("top", x.head(nshow)), ("bottom", x.tail(nshow))):
			for _, r in y.iterrows():
				lb.append({"board": lab, "side": side, "player": r["name"], "team": r.team, "pos": int(r.pos), "starts": int(r.n), "lineup_card_runs": r.ridge, "event_credit_runs_same_scale": r.event_credit})
	lt = pd.DataFrame(lb); lt.to_csv(RES / "t7_leaderboards_2025.csv", index=False)
	print("\nT7 leaderboards 2025\n", lt.to_string())

	# ---- meaning check against Statcast outs above average (our own stats correlated with a public leaderboard; no values written)
	oa = []
	for f in glob.glob(WAR + "/savant/oaa_*.csv"):
		o = pd.read_csv(f); o["season"] = int(f[-8:-4]); oa.append(o[["player_id", "season", "fielding_runs_prevented"]])
	oa = pd.concat(oa).rename(columns={"player_id": "mlbam", "fielding_runs_prevented": "oaa_runs"})
	x = w[(w.kind == "bip") & (w.pos >= 3)].copy()
	x["ridge_runs"] = x.full0 * x.n; x["tz_runs"] = x.tz_efull * x.n
	ps = x.groupby(["season", "mlbam"])[["ridge_runs", "tz_runs", "n"]].sum(min_count=1).reset_index().merge(oa, on=["season", "mlbam"])
	ps = ps[(ps.n >= 80) & ps.tz_runs.notna()]
	out["oaa_check"] = {"player_seasons": int(len(ps)), "ridge_fielding_vs_OAA_runs": cs(ps.ridge_runs, ps.oaa_runs), "plays_made_vs_OAA_runs": cs(ps.tz_runs, ps.oaa_runs), "ridge_vs_plays_made": cs(ps.ridge_runs, ps.tz_runs)}
	res = ps.oaa_runs - np.polyval(np.polyfit(ps.tz_runs, ps.oaa_runs, 1), ps.tz_runs)
	out["oaa_check"]["ridge_vs_OAA_after_removing_plays_made"] = cs(ps.ridge_runs, res)
	print(json.dumps(out, indent=1))
	(RES / "ridge_meta.json").write_text(json.dumps(out, indent="\t") + "\n")


if __name__ == "__main__":
	main()
