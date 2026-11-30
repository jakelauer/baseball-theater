"""Pitch drain, step 3: trace pitches back to hitters and size the value.

Run from the worktree root, three stages (kept apart to stay under the memory budget):
    python3 poc/value-discovery/agents/pitch-drain/hitters.py prep
    python3 poc/value-discovery/agents/pitch-drain/hitters.py reg
    python3 poc/value-discovery/agents/pitch-drain/hitters.py hit
Reads scratch/all.parquet and results/fatigue_regressions.csv.
Writes scratch/pa_drain.parquet (per-PA drain pieces for credit.py), scratch/hitter_stint.parquet,
results/hitters_regressions.csv, results/exit_hazard.csv, results/leaders_*.csv; prints a log.

Definitions (per plate appearance, PA):
  direct pitches   = pitches seen - league-season mean pitches per PA   (intentional walks: 0)
  within-outcome   = pitches seen - league-season mean for that PA result (walk, strikeout, single...)
  on-base pitches  = (league outs per PA - outs made in this PA) x league pitches per out
                     (a hitter who does not make an out makes the defence throw to one more batter)
Out-of-sample hitter traits (leave the game out, shrunk): bq = run value per PA, bp = direct pitches per PA.
"batter-adjusted" result of a PA = its linear-weight run value minus the batter's bq.
"""
from __future__ import annotations

import gc
import sys
import zipfile

import numpy as np
import pandas as pd

from common import RES, SCR, SEED, WARDATA, era_of, fe_fit, ids, load

pd.set_option("display.width", 220)
ROWS = []


def rec(era, model, names, b, lo, hi, n, k=None):
	k = k or len(names)
	print(f"  {model}: " + "; ".join(f"{nm} {bb:+.5f} ({l:+.5f},{h:+.5f})" for nm, bb, l, h in zip(names[:k], b, lo, hi)))
	for nm, bb, l, h in zip(names[:k], b, lo, hi):
		ROWS.append(dict(era=era, model=model, term=nm, coef=bb, lo=l, hi=h, n=n))


def prep():
	"""Per-PA features -> scratch/pa_feat.parquet."""
	I = ids()
	ev0 = np.array(I["ev0"])
	p = load(["season", "g", "gs", "seq", "inning", "bt", "pt", "batter", "pitcher", "starter", "is_st", "pa", "ev0", "np", "lwc", "outs", "runs"])
	p = p[p.pa == 1].drop(columns="pa").reset_index(drop=True)
	p["era"] = era_of(p.season)
	ibb = ev0[p.ev0] == "IBB"
	gs_ = p.groupby("season")
	mnp = p.np.where(~ibb).groupby(p.season).transform("mean")
	p["npc"] = np.where(ibb, 0.0, p.np - mnp).astype(np.float32)
	p["npx"] = np.where(ibb, 0.0, p.np - p.groupby(["season", "ev0"]).np.transform("mean")).astype(np.float32)
	outrate = gs_.outs.transform("mean")
	ppo = gs_.np.transform("sum") / gs_.outs.transform("sum")  # pitches per out, league-season
	p["npo"] = ((outrate - p.outs) * ppo).astype(np.float32)
	print("league pitches per PA by era:", p.groupby("era").np.mean().round(3).to_dict(), " pitches per out:", (p.groupby("era").np.sum() / p.groupby("era").outs.sum()).round(2).to_dict())
	# out-of-sample batter traits
	g1, g2 = p.groupby(["season", "batter"]), p.groupby(["season", "batter", "g"])
	n_all, n_g = g1.lwc.transform("size"), g2.lwc.transform("size")
	# shrink run value with 250 PA (it is noisy; too little shrinkage leaves "batter-adjusted" results still tilted by batter quality)
	p["bq"] = ((g1.lwc.transform("sum") - g2.lwc.transform("sum")) / (n_all - n_g + 250)).astype(np.float32)
	p["bp"] = ((g1.npc.transform("sum") - g2.npc.transform("sum")) / (n_all - n_g + 20)).astype(np.float32)
	p["adj"] = p.lwc - p.bq
	# later PAs of the same lineup in the same game: batter-adjusted runs against the starter / the bullpen
	for nm, v in (("a_st", p.adj * p.is_st), ("a_pen", p.adj * ~p.is_st), ("n_pen", (~p.is_st).astype(np.float32)), ("n_st", p.is_st.astype(np.float32)),
				  ("q", p.bq), ("z", p.bp)):
		tot = v.groupby(p.gs).transform("sum")
		cum = v.groupby(p.gs).cumsum()
		p["later_" + nm] = (tot - cum).astype(np.float32)
	p["later_adj"] = p.later_a_st + p.later_a_pen
	p["rem_bf"] = p.later_n_st  # batters the starter still faces after this one
	# what has happened before this PA in the game (for the tired-starter slope)
	for nm, v in (("cumx", p.npx), ("cumnp", p.np), ("cumlw", p.lwc), ("cumz", p.bp), ("cumq", p.bq), ("cumr", p.runs.astype(np.float32))):
		p[nm] = (v.groupby(p.gs).cumsum() - v).astype(np.float32)
	p["cl"] = p.season.astype(np.int64) * 100000 + p.starter
	p["win"] = np.minimum(p.seq // 9, 3).astype(np.int8)
	p["runs"] = p.runs.astype(np.float32)
	p.to_parquet(SCR / "pa_feat.parquet", index=False)
	print("pa_feat rows", len(p))


WN = {0: "batters 1-9", 1: "10-18", 2: "19-27", 3: "28+"}


def reg():
	num = ["npx", "lwc", "runs", "rem_bf", "later_adj", "later_a_st", "later_a_pen", "later_n_pen", "later_q", "later_z", "bp", "bq", "adj", "cumx", "cumnp", "cumlw", "cumz", "cumq", "cumr"]
	p = pd.read_parquet(SCR / "pa_feat.parquet", columns=["season", "era", "seq", "is_st", "cl", "win", "np"] + num)
	p = p[p.is_st & (p.era != "2020")].drop(columns="is_st")
	wn = WN

	# ---------- starter exit as a function of his pitch count (physical record)
	s = p
	s["last"] = s.rem_bf == 0
	s["pc"] = ((s.cumnp + s.np) // 10 * 10).clip(upper=130).astype(int)
	hz = s.groupby(["era", "pc"]).agg(n=("last", "size"), p_exit=("last", "mean")).reset_index()
	hz.round(4).to_csv(RES / "exit_hazard.csv", index=False)
	print("\n== chance this batter is the starter's last, by his pitch count after the batter")
	print(hz.pivot(index="pc", columns="era", values="p_exit").round(3).to_string())

	# de-mean by season x batter number so every comparison is at the same point in the game
	key = [s.season, s.seq.clip(upper=35)]
	for c in num:
		s[c] = s[c] - s[c].groupby(key).transform("mean")
	print("\n== Starter PAs. Fixed effect: starter-season; all variables centred on season x batter-number. Bootstrap over starter-seasons.")
	for era in ("fit", "test"):
		q = s[s.era == era]
		print(f"\n-- {era}: {len(q)} starter PAs, {q.cl.nunique()} starter-seasons")
		b, lo, hi = fe_fit(q, "rem_bf", ["npx", "lwc", "runs"], "cl", nboot=200)
		rec(era, "E1 batters the starter still faces ~ one more pitch in this PA (same result)", ["npx"], b, lo, hi, len(q), 1)
		for w in range(4):
			qq = q[q.win == w]
			b, lo, hi = fe_fit(qq, "rem_bf", ["npx", "lwc", "runs"], "cl", nboot=200)
			rec(era, f"E1 {wn[w]}", ["npx"], b, lo, hi, len(qq), 1)
		b, lo, hi = fe_fit(q, "rem_bf", ["bp", "bq"], "cl", nboot=200)
		rec(era, "E2 batters the starter still faces ~ hitter's patience trait (per pitch/PA) and quality", ["bp", "bq"], b, lo, hi, len(q))
		b, lo, hi = fe_fit(q, "later_n_pen", ["npx", "lwc", "runs"], "cl", nboot=200)
		rec(era, "E3 later lineup PAs against the bullpen ~ one more pitch", ["npx"], b, lo, hi, len(q), 1)
		for y, nm in (("later_adj", "all later teammates' batter-adjusted runs"), ("later_a_st", "...the part against the starter"), ("later_a_pen", "...the part against the bullpen")):
			b, lo, hi = fe_fit(q, y, ["npx", "lwc", "runs"], "cl", nboot=200)
			rec(era, f"S1 {nm} ~ one more pitch (same result) [OLS]", ["npx"], b, lo, hi, len(q), 1)
		for w in range(3):
			qq = q[q.win == w]
			b, lo, hi = fe_fit(qq, "later_adj", ["npx", "lwc", "runs"], "cl", nboot=200)
			rec(era, f"S1 later teammates, pitch seen at {wn[w]}", ["npx"], b, lo, hi, len(qq), 1)
		for y, nm in (("later_adj", "all later teammates' batter-adjusted runs"), ("later_a_st", "...against the starter"), ("later_a_pen", "...against the bullpen")):
			b, lo, hi = fe_fit(q, y, ["bp", "bq", "later_q", "later_z"], "cl", nboot=200)
			rec(era, f"S2 {nm} ~ hitter's patience trait (per pitch/PA), controlling his quality and later hitters' traits [trait]", ["bp", "bq"], b, lo, hi, len(q))
		# tired-starter slope: this PA's batter-adjusted result on the starter's pitches so far
		q1 = q[q.seq >= 3]
		b, lo, hi = fe_fit(q1, "adj", ["cumx", "cumlw", "cumr", "bp"], "cl", nboot=200)
		rec(era, "F1 this PA's batter-adjusted runs ~ starter's extra pitches so far (same results so far) [OLS]", ["cumx"], b, lo, hi, len(q1), 1)
		b, lo, hi = fe_fit(q1, "adj", ["cumnp", "cumq", "bp"], "cl", zcols=["cumz", "cumq", "bp"], nboot=200)
		rec(era, "F2 same ~ starter's pitches so far, instrumented by the patience of the earlier hitters [IV]", ["cumnp"], b, lo, hi, len(q1), 1)
		b, lo, hi = fe_fit(q1, "cumnp", ["cumz", "cumq", "bp"], "cl", nboot=100)
		rec(era, "F2 first stage: pitches so far per unit of earlier hitters' summed patience", ["cumz"], b, lo, hi, len(q1), 1)
		for w in (1, 2):
			qq = q1[q1.win == w]
			b, lo, hi = fe_fit(qq, "adj", ["cumnp", "cumq", "bp"], "cl", zcols=["cumz", "cumq", "bp"], nboot=200)
			rec(era, f"F2 IV, {wn[w]}", ["cumnp"], b, lo, hi, len(qq), 1)
	pd.DataFrame(ROWS).round(6).to_csv(RES / "hitters_regressions.csv", index=False)


def hit():
	I = ids()
	wn = WN
	p = pd.read_parquet(SCR / "pa_feat.parquet", columns=["season", "g", "gs", "seq", "bt", "pt", "batter", "pitcher", "is_st", "win", "np", "outs", "lwc", "npc", "npx", "npo"])
	reg = pd.read_csv(RES / "hitters_regressions.csv")
	fat = pd.read_csv(RES / "fatigue_regressions.csv")

	def coef(df, era, model_start, term, col="coef"):
		return float(df[(df.era == era) & df.model.str.startswith(model_start) & (df.term == term)][col].iloc[0])
	# runs over the next three days per bullpen pitch thrown today (team runs allowed; fit era): day+1 + day+2 + day+3
	kap = {e: (coef(fat, e, "A2", "x1") + 2 * coef(fat, e, "A2", "x23")) / 10 for e in ("fit", "test")}
	kap_hi = {e: (coef(fat, e, "A2", "x1", "hi") + 2 * coef(fat, e, "A2", "x23", "hi")) / 10 for e in ("fit", "test")}
	kap_lo = {e: (coef(fat, e, "A2", "x1", "lo") + 2 * coef(fat, e, "A2", "x23", "lo")) / 10 for e in ("fit", "test")}
	print("\nnext-days runs per bullpen pitch (sum of day+1..+3 coefficients; interval = sum of interval ends, conservative):",
		  {e: (round(kap[e], 5), round(kap_lo[e], 5), round(kap_hi[e], 5)) for e in kap})
	# batters shifted from starter to bullpen per extra pitch, by window (fit era), and the same-game value per pitch
	delta = np.array([coef(reg, "fit", f"E1 {wn[w]}", "npx") for w in range(4)])
	same = np.array([coef(reg, "fit", f"S1 later teammates, pitch seen at {wn[w]}", "npx") for w in range(3)] + [0.0])
	KAPPA = kap["fit"]
	ppa = p.groupby("season").np.transform("mean").to_numpy()
	w_ = p.win.to_numpy()
	# bullpen pitches caused by one extra pitch: against a reliever 1; against the starter, the batters he no longer faces x pitches per batter
	rho = np.where(p.is_st, np.minimum(1.0, -delta[w_] * ppa), 1.0)
	p["pen_pit"] = (p.npc * rho).astype(np.float32)           # extra opposing-bullpen pitches caused, direct channel
	p["pen_pit_ob"] = (p.npo * rho).astype(np.float32)        # same through the on-base channel
	p["v_next"] = (p.pen_pit * KAPPA).astype(np.float32)      # runs in the opponent's next three days
	p["v_same"] = np.where(p.is_st, p.npc * same[w_], 0.0).astype(np.float32)  # runs to later teammates today (OLS; upper-ish)
	print("bullpen pitches per extra pitch seen (fit era): vs starter by window", np.round(np.minimum(1, -delta * 3.8), 3), " vs reliever 1.0; overall mean", round(float(rho.mean()), 3))
	print("same-game runs to later teammates per extra pitch (fit era OLS), by window:", np.round(same, 5))
	p[["season", "g", "gs", "seq", "bt", "pt", "batter", "pitcher", "is_st", "npc", "npx", "npo", "pen_pit", "pen_pit_ob", "v_next", "v_same", "np", "outs", "lwc"]].to_parquet(SCR / "pa_drain.parquet", index=False)

	p["half"] = (p.g % 2).astype(np.int8)
	h = p.groupby(["season", "batter", "bt"]).agg(pa=("npc", "size"), pa_st=("is_st", "sum"), np=("np", "sum"), d_direct=("npc", "sum"), d_within=("npx", "sum"),
												 d_onbase=("npo", "sum"), pen_pit=("pen_pit", "sum"), pen_pit_ob=("pen_pit_ob", "sum"), v_next=("v_next", "sum"),
												 v_same=("v_same", "sum"), lwc=("lwc", "sum")).reset_index()
	h.to_parquet(SCR / "hitter_stint.parquet", index=False)
	hs = h.groupby(["season", "batter"]).sum(numeric_only=True).drop(columns="bt").reset_index()
	hs["era"] = era_of(hs.season)
	reg_ = hs[hs.pa >= 400].copy()
	for c in ("d_direct", "d_within", "d_onbase", "pen_pit", "v_next", "v_same"):
		reg_[c + "_600"] = reg_[c] / reg_.pa * 600
	reg_["tot_600"] = reg_.d_direct_600 + reg_.d_onbase_600
	print("\n== Hitters with 400+ PA in a season (direct = pitches seen above average; per 600 PA)")
	for era, q in reg_[reg_.era != "2020"].groupby("era"):
		print(f"-- {era}: n={len(q)}")
		print(q[["d_direct_600", "d_within_600", "d_onbase_600", "tot_600", "pen_pit_600", "v_next_600", "v_same_600"]].describe(percentiles=[.05, .5, .95]).loc[["mean", "std", "min", "5%", "95%", "max"]].round(3).to_string())
		print("   correlation direct vs on-base channel:", round(q.d_direct_600.corr(q.d_onbase_600), 3), " direct vs batting runs/600:", round(q.d_direct_600.corr(q.lwc / q.pa * 600), 3))
		print(f"   value range with the next-days coefficient at its interval top ({kap_hi['fit']:.4f}/pitch): max {q.pen_pit_600.max() * kap_hi['fit']:+.2f}, SD {q.pen_pit_600.std() * kap_hi['fit']:.2f} runs per 600 PA")
	# reliability: odd vs even games within the season; and year to year
	hh = p.groupby(["season", "batter", "half"]).agg(pa=("npc", "size"), d=("npc", "sum"), x=("npx", "sum"), o=("npo", "sum")).reset_index()
	a = hh[hh.half == 0].merge(hh[hh.half == 1], on=["season", "batter"], suffixes=("0", "1"))
	a = a[(a.pa0 >= 200) & (a.pa1 >= 200)]
	rel_ = {c: round(np.corrcoef(a[c + "0"] / a.pa0, a[c + "1"] / a.pa1)[0, 1], 3) for c in ("d", "x", "o")}
	print(f"\nsplit-half reliability (odd vs even games, 200+ PA each half, n={len(a)}): direct {rel_['d']}, within-outcome {rel_['x']}, on-base {rel_['o']}")
	yy = reg_[["season", "batter", "d_direct_600"]].merge(reg_.assign(season=reg_.season - 1)[["season", "batter", "d_direct_600"]], on=["season", "batter"], suffixes=("", "_next"))
	print(f"year-to-year correlation of direct pitches per 600 PA (400+ PA both years, n={len(yy)}): {yy.d_direct_600.corr(yy.d_direct_600_next):.3f}")
	# team level
	t = p.groupby(["season", "bt"]).agg(d=("npc", "sum"), o=("npo", "sum"), pen=("pen_pit", "sum"), vn=("v_next", "sum"), vs=("v_same", "sum"), pa=("npc", "size")).reset_index()
	t = t[t.season != 2020]
	print("\nteam-season totals (offence): SD of direct pitches drained", round(t.d.std(), 1), " of on-base pitches", round(t.o.std(), 1), " of extra opposing bullpen pitches", round(t.pen.std(), 1),
		  " next-days value SD (runs)", round(t.vn.std(), 3), " same-game OLS value SD (runs)", round(t.vs.std(), 3), "; max |next-days|", round(t.vn.abs().max(), 2))

	# ---------- leaders (our own stat)
	with zipfile.ZipFile(WARDATA / "retrosheet" / "allplayers.zip") as z:
		ap = pd.read_csv(z.open("allplayers.csv"), usecols=["id", "last", "first"], encoding="latin-1").drop_duplicates("id")
	nm = dict(zip(ap.id, ap["first"] + " " + ap["last"]))
	pid = np.array(I["player"])
	team = np.array(I["team"])
	l25 = hs[(hs.season == 2025) & (hs.pa >= 400)].copy()
	st = h[h.season == 2025].sort_values("pa").groupby("batter").bt.last()
	l25["name"] = [nm.get(pid[b], pid[b]) for b in l25.batter]
	l25["team"] = team[st.reindex(l25.batter).to_numpy()]
	l25["pit_per_pa"] = l25.np / l25.pa
	l25["drained"] = l25.d_direct
	l25["drained_600"] = l25.d_direct / l25.pa * 600
	l25["onbase_pitches"] = l25.d_onbase
	l25["opp_pen_pitches"] = l25.pen_pit
	l25["next_days_runs"] = l25.v_next
	l25["same_game_runs_ols"] = l25.v_same
	cols = ["name", "team", "pa", "pit_per_pa", "drained", "drained_600", "onbase_pitches", "opp_pen_pitches", "next_days_runs", "same_game_runs_ols"]
	top, bot = l25.nlargest(10, "drained")[cols], l25.nsmallest(10, "drained")[cols]
	top.round(3).to_csv(RES / "leaders_2025_top.csv", index=False)
	bot.round(3).to_csv(RES / "leaders_2025_bottom.csv", index=False)
	print("\n== 2025 leaders (400+ PA), pitches drained above average")
	print(top.round(2).to_string(index=False))
	print("== 2025 trailers")
	print(bot.round(2).to_string(index=False))
	car = hs.groupby("batter").agg(pa=("pa", "sum"), drained=("d_direct", "sum"), onbase_pitches=("d_onbase", "sum"), opp_pen_pitches=("pen_pit", "sum"),
								   next_days_runs=("v_next", "sum"), same_game_runs_ols=("v_same", "sum"), first=("season", "min"), last=("season", "max")).reset_index()
	car["name"] = [nm.get(pid[b], pid[b]) for b in car.batter]
	car["drained_600"] = car.drained / car.pa * 600
	cc = ["name", "first", "last", "pa", "drained", "drained_600", "onbase_pitches", "opp_pen_pitches", "next_days_runs", "same_game_runs_ols"]
	ctop, cbot = car.nlargest(10, "drained")[cc], car.nsmallest(10, "drained")[cc]
	ctop.round(2).to_csv(RES / "leaders_career_top.csv", index=False)
	cbot.round(2).to_csv(RES / "leaders_career_bottom.csv", index=False)
	print("\n== career 1998-2025 leaders")
	print(ctop.round(2).to_string(index=False))
	print("== career trailers")
	print(cbot.round(2).to_string(index=False))


def reg2():
	"""Checks on the trait regression S2 (appended to the regression table): the same thing comparing
	hitters within one batting team-season, and the slope of a PA's result on the batter's own bq."""
	cols = ["later_adj", "later_q", "later_z", "bp", "bq", "adj", "lwc", "npx", "runs"]
	p = pd.read_parquet(SCR / "pa_feat.parquet", columns=["season", "era", "seq", "is_st", "cl", "bt"] + cols)
	p = p[p.is_st & (p.era != "2020")].drop(columns="is_st")
	p["clt"] = p.season.astype(np.int64) * 100 + p.bt
	p["clg"] = p.cl * 100 + p.bt  # starter-season x batting team
	key = [p.season, p.seq.clip(upper=35)]
	for c in cols:
		p[c] = p[c] - p[c].groupby(key).transform("mean")
	for era in ("fit", "test"):
		q = p[p.era == era]
		b, lo, hi = fe_fit(q, "lwc", ["bq"], "cl", nboot=100)
		rec(era, "T0 this PA's run value ~ batter's own out-of-sample quality (1 = adjustment is right)", ["bq"], b, lo, hi, len(q))
		b, lo, hi = fe_fit(q, "later_adj", ["bp", "bq", "later_q", "later_z"], "clt", nboot=200)
		rec(era, "T1 later teammates ~ patience trait, fixed effect batting team-season [trait]", ["bp", "bq", "later_q", "later_z"], b, lo, hi, len(q))
		b, lo, hi = fe_fit(q, "later_adj", ["bp", "bq", "later_q", "later_z"], "clg", nboot=200)
		rec(era, "T2 later teammates ~ patience trait, fixed effect starter-season x batting team [trait]", ["bp", "bq", "later_q", "later_z"], b, lo, hi, len(q))
		b, lo, hi = fe_fit(q, "later_adj", ["npx", "lwc", "runs"], "clg", nboot=200)
		rec(era, "T3 later teammates ~ one more pitch (same result), fixed effect starter-season x batting team [OLS]", ["npx"], b, lo, hi, len(q), 1)
	old = pd.read_csv(RES / "hitters_regressions.csv")
	old = old[~old.model.str.startswith("T")]
	pd.concat([old, pd.DataFrame(ROWS)]).round(6).to_csv(RES / "hitters_regressions.csv", index=False)


if __name__ == "__main__":
	{"prep": prep, "reg": reg, "hit": hit, "reg2": reg2}[sys.argv[1]]()
