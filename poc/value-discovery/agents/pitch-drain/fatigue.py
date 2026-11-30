"""Pitch drain, steps 1-2: bullpen fatigue state and its effect on the next game.

Run from the worktree root:  python3 poc/value-discovery/agents/pitch-drain/fatigue.py
Reads scratch/all.parquet.  Writes scratch/pg.parquet (pitcher-games), scratch/tg.parquet
(team-games with fatigue state), results/fatigue_*.csv and prints a log.

All specifications here were written down before looking at the test era (2015-2025
without 2020); both eras are printed side by side, nothing is tuned on the test era.
"runs above average" for a pitcher = sum over his batters of the season-average run
value of each PA result (linear weights), centred on the season; positive = bad for him.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from common import RES, SCR, day_ord, era_of, fe_fit, load

pd.set_option("display.width", 220)


def build_tables():
	d = load(["season", "g", "date", "gnum", "home", "site", "inning", "bt", "pt", "batter", "pitcher", "pa", "runs", "outs",
			  "np", "lwc", "dre", "li", "is_st", "gs"])
	d["npc"] = np.where(d.pa == 1, d.np - d[d.pa == 1].groupby("season").np.transform("mean").reindex(d.index).fillna(0), 0.0)
	# --- batter traits from his other games that season (leave this game out), shrunk toward zero
	p = d[d.pa == 1]
	g1 = p.groupby(["season", "batter"])
	g2 = p.groupby(["season", "batter", "g"])
	n_all, n_g = g1.lwc.transform("size"), g2.lwc.transform("size")
	bq = (g1.lwc.transform("sum") - g2.lwc.transform("sum")) / (n_all - n_g + 50)
	bp = (g1.npc.transform("sum") - g2.npc.transform("sum")) / (n_all - n_g + 20)
	lineup = pd.DataFrame({"g": p.g, "team": p.bt, "bq": bq, "bp": bp}).groupby(["g", "team"]).mean()
	lineup.columns = ["off_q", "off_z"]  # opponent's hitting quality and pitch-seeing, both out of sample
	del p, g1, g2, bq, bp

	# --- pitcher-games
	d["lisum"] = d.li * d.pa
	d["ord"] = np.arange(len(d))
	pg = d.groupby(["g", "pt", "pitcher"], sort=False).agg(
		season=("season", "first"), date=("date", "first"), gnum=("gnum", "first"), home=("home", "first"), site=("site", "first"),
		opp=("bt", "first"), bf=("pa", "sum"), np=("np", "sum"), outs=("outs", "sum"), lwc=("lwc", "sum"), re=("dre", "sum"),
		runs=("runs", "sum"), li0=("li", "first"), lisum=("lisum", "sum"), is_st=("is_st", "first"), ord=("ord", "first"),
		inn_in=("inning", "first")).reset_index()
	pg["day"] = day_ord(pg.date)
	# game-level facts
	gm = d.groupby("g").agg(inn=("inning", "max"), lwc_abs=("lwc", "sum"), pa=("pa", "sum"), site=("site", "first"), season=("season", "first"))
	rs = d.groupby(["g", "bt"]).runs.sum().rename("rs").reset_index().rename(columns={"bt": "team"})
	del d
	# park index: mean runs per game at the site-season, leaving the game out, over the league mean
	gruns = rs.groupby("g").rs.sum()
	gm["gr"] = gruns
	ss = gm.groupby(["season", "site"]).gr.agg(["sum", "size"])
	gm = gm.join(ss, on=["season", "site"])
	lg = gm.groupby("season").gr.transform("mean")
	gm["pf"] = ((gm["sum"] - gm.gr + 20 * lg) / (gm["size"] - 1 + 20)) / lg

	# --- reliever rest state: his pitches on each of the previous three days (any team)
	daily = pg.groupby(["pitcher", "day"]).np.sum()
	for k in (1, 2, 3):
		key = pd.MultiIndex.from_arrays([pg.pitcher, pg.day - k])
		pg[f"p{k}"] = daily.reindex(key).fillna(0).to_numpy()
	# earlier game of a doubleheader the same day
	g1np = pg[pg.gnum == 1].groupby(["pitcher", "day"]).np.sum()
	pg["p0"] = np.where(pg.gnum == 2, g1np.reindex(pd.MultiIndex.from_arrays([pg.pitcher, pg.day])).fillna(0).to_numpy(), 0.0)
	pg["consec"] = np.where(pg.p1 > 0, np.where(pg.p2 > 0, np.where(pg.p3 > 0, 3, 2), 1), 0)
	# leave-this-game-out quality by role, shrunk
	for role, kq in ((True, 200), (False, 150)):
		m = pg.is_st == role
		g = pg[m].groupby(["season", "pitcher"])
		pg.loc[m, "q"] = (g.lwc.transform("sum") - pg.lwc[m]) / (g.bf.transform("sum") - pg.bf[m] + kq)
	return pg, gm, rs, lineup


def top_relievers(pg: pd.DataFrame, k: int = 3) -> pd.DataFrame:
	"""For every team-game: the team's k most trusted relievers among those active within
	12 days either side (trust = average leverage when brought in, other games of that
	team-season, shrunk), and how many of them pitched yesterday / the two days before."""
	rel = pg[~pg.is_st]
	out = []
	for (season, team), r in rel.groupby(["season", "pt"]):
		pit, day, npv, li0, gnum, gid = (r[c].to_numpy() for c in ("pitcher", "day", "np", "li0", "gnum", "g"))
		upit, pidx = np.unique(pit, return_inverse=True)
		s_li, n_li = np.bincount(pidx, li0), np.bincount(pidx)
		games = pg[(pg.season == season) & (pg.pt == team) & pg.is_st][["g", "day", "gnum"]].to_numpy()
		for g, dy, gn in games:
			win = (np.abs(day - dy) <= 12) & (gid != g)
			if not win.any():
				out.append((g, team, 0, 0, 0, 0.0, 0, 0))
				continue
			today = gid == g
			s, n = s_li.copy(), n_li.copy()
			np.subtract.at(s, pidx[today], li0[today])
			np.subtract.at(n, pidx[today], 1)
			trust = (s + 10.0) / (n + 10.0)
			cand = np.unique(pidx[win])
			top = cand[np.argsort(-trust[cand])[:k]]
			y1 = ((day == dy - 1) | ((day == dy) & (gnum < gn) & (gn == 2)))
			y2 = day == dy - 2
			in1 = np.isin(top, pidx[y1])
			in2 = np.isin(top, pidx[y2])
			last3 = (day >= dy - 3) & (day < dy)
			t3 = npv[last3 & np.isin(pidx, top)].sum()
			used = np.isin(top, pidx[today]).sum()
			# first stage for the physical record: of the top relievers, how many who pitched yesterday pitched today
			out.append((g, team, in1.sum(), (in1 & in2).sum(), used, t3, (np.isin(top, pidx[today]) & in1).sum(), (np.isin(top, pidx[today]) & in1 & in2).sum()))
	return pd.DataFrame(out, columns=["g", "pt", "U1", "U2", "top_used", "T3", "used_y1", "used_y12"])


def team_games(pg, gm, rs, lineup) -> pd.DataFrame:
	st = pg[pg.is_st].set_index(["g", "pt"])
	rel = pg[~pg.is_st].copy()
	rel["qli"] = rel.q * rel.lisum
	rel["fat_bf"] = rel.bf * (rel.p1 > 0)
	pen = rel.groupby(["g", "pt"]).agg(pen_bf=("bf", "sum"), pen_np=("np", "sum"), pen_lwc=("lwc", "sum"), pen_re=("re", "sum"),
									   pen_outs=("outs", "sum"), pen_n=("bf", "size"), qli=("qli", "sum"), lis=("lisum", "sum"),
									   pen_runs=("runs", "sum"), fat_bf=("fat_bf", "sum"))
	allp = pg.groupby(["g", "pt"]).agg(ra=("runs", "sum"), lwc_all=("lwc", "sum"), re_all=("re", "sum"), bf_all=("bf", "sum"), np_all=("np", "sum"))
	tg = st[["season", "date", "day", "gnum", "home", "site", "opp", "pitcher", "bf", "np", "outs", "q"]].rename(
		columns={"pitcher": "st", "bf": "st_bf", "np": "st_np", "outs": "st_outs", "q": "st_q"}).join(allp).join(pen)
	for c in pen.columns:
		tg[c] = tg[c].fillna(0)
	tg["pen_qused"] = tg.qli / tg.lis.where(tg.lis > 0)
	tg = tg.reset_index()
	tg["is_home"] = (tg.home == tg.pt).astype(float)
	tg = tg.join(gm[["inn", "pf"]], on="g")
	tg = tg.merge(rs.rename(columns={"team": "pt", "rs": "rs"}), on=["g", "pt"], how="left")
	tg["win"] = (tg.rs > tg.ra).astype(float)
	tg["margin"] = tg.rs - tg.ra
	tg["extras"] = (tg.inn > 9).astype(float)
	tg = tg.join(lineup.rename_axis(["g", "opp"]), on=["g", "opp"])
	# --- previous days (team level)
	dsum = tg.groupby(["pt", "day"]).agg(pen_np=("pen_np", "sum"), ng=("g", "size"), extras=("extras", "max"), margin=("margin", "sum"),
										 st_outs=("st_outs", "mean"), off_z=("off_z", "mean"), off_q=("off_q", "mean"), opp=("opp", "first"),
										 np_all=("np_all", "sum"), bf_all=("bf_all", "sum"), st_bf=("st_bf", "mean"), inn=("inn", "sum"))

	def lag(col, k):
		return dsum[col].reindex(pd.MultiIndex.from_arrays([tg.pt, tg.day - k])).to_numpy()
	tg["had_y"] = ~np.isnan(lag("ng", 1))
	tg["prev1"] = np.nan_to_num(lag("pen_np", 1))
	tg["prev2"] = np.nan_to_num(lag("pen_np", 2))
	tg["prev3"] = np.nan_to_num(lag("pen_np", 3))
	tg["prev47"] = sum(np.nan_to_num(lag("pen_np", k)) for k in (4, 5, 6, 7))
	tg["lead1"] = lag("pen_np", -1)
	# earlier game the same day counts with "yesterday" for game 2 of a doubleheader
	g1 = tg[tg.gnum == 1].set_index(["pt", "day"]).pen_np
	same = np.where(tg.gnum == 2, np.nan_to_num(g1.reindex(pd.MultiIndex.from_arrays([tg.pt, tg.day])).to_numpy()), 0.0)
	tg["prev0"] = same
	tg["y_extras"] = np.nan_to_num(lag("extras", 1))
	tg["y_dh"] = (np.nan_to_num(lag("ng", 1)) > 1).astype(float)
	tg["y_margin"] = np.nan_to_num(lag("margin", 1))
	tg["y_blow"] = (np.abs(tg.y_margin) >= 6).astype(float)
	tg["y_st_outs"] = lag("st_outs", 1)
	tg["y_st_bf"] = lag("st_bf", 1)
	tg["y_off_z"] = lag("off_z", 1)
	tg["y_off_q"] = lag("off_q", 1)
	tg["y_opp"] = lag("opp", 1)
	tg["y_np_all"] = lag("np_all", 1)
	tg["y_bf_all"] = lag("bf_all", 1)
	tg["y_inn"] = lag("inn", 1)
	# starter's previous outing length (his last start, any gap)
	s = tg.sort_values(["season", "st", "day", "gnum"])
	tg["st_prev_np"] = s.groupby(["season", "st"]).st_np.shift(1).reindex(tg.index)
	tg["era"] = era_of(tg.season)
	tg["cl"] = tg.season.astype(np.int64) * 100 + tg.pt
	return tg


def show(tag, b, lo, hi, names, scale=None):
	scale = scale or {}
	parts = []
	for n, bb, l, h in zip(names, b, lo, hi):
		s = scale.get(n, 1.0)
		parts.append(f"{n} {bb * s:+.4f} ({l * s:+.4f},{h * s:+.4f})")
	print(f"  {tag}: " + "; ".join(parts))


def main():
	pg, gm, rs, lineup = build_tables()
	tg = team_games(pg, gm, rs, lineup)
	top = top_relievers(pg)
	tg = tg.merge(top, on=["g", "pt"], how="left")
	pg.to_parquet(SCR / "pg.parquet", index=False)
	tg.to_parquet(SCR / "tg.parquet", index=False)
	print("pitcher-games", len(pg), " team-games", len(tg))

	rows = []
	# ---------- step 1: describe the state
	print("\n== Step 1. The fatigue state (team-games with a game the day before)")
	t = tg[tg.had_y & (tg.era != "2020")]
	print(t.groupby("era")[["prev1", "prev2", "prev3", "U1", "U2", "T3", "pen_np", "pen_bf", "pen_n", "st_outs", "st_np"]].mean().round(2).to_string())
	print("SD of bullpen pitches yesterday:", t.groupby("era").prev1.std().round(1).to_dict())
	print("share of team-games by number of top-3 relievers who pitched yesterday:")
	print(t.groupby("era").U1.value_counts(normalize=True).unstack().round(3).to_string())
	print("... who pitched both of the last two days:")
	print(t.groupby("era").U2.value_counts(normalize=True).unstack().round(3).to_string())
	# physical record: is a top reliever less likely to pitch today if he pitched yesterday / two days running?
	rel = pg[~pg.is_st]
	print("\nreliever appearances by days pitched in a row before this one (share of appearances, pitches thrown, batters faced):")
	rr = rel[rel.season != 2020].assign(era=era_of(rel.season[rel.season != 2020]))
	print(rr.groupby(["era", "consec"]).agg(n=("bf", "size"), np=("np", "mean"), bf=("bf", "mean"), li0=("li0", "mean")).round(2).to_string())
	for era, q in t.groupby("era"):
		pu = q.top_used.sum() / (3 * len(q))
		p1 = q.used_y1.sum() / max(q.U1.sum(), 1)
		p12 = q.used_y12.sum() / max(q.U2.sum(), 1)
		p0 = (q.top_used.sum() - q.used_y1.sum()) / (3 * len(q) - q.U1.sum())
		print(f"{era}: a top-3 reliever pitches today in {pu:.3f} of games; {p0:.3f} if he did not pitch yesterday, {p1:.3f} if he did, {p12:.3f} if he pitched both of the last two days")
		rows.append(dict(era=era, model="availability", term="P(top reliever pitches | rested / pitched yesterday / two days running)", coef=p0, lo=p1, hi=p12, n=len(q)))

	# ---------- step 2: effect on today's run prevention
	print("\n== Step 2. Yesterday's bullpen load -> today's run prevention.  Fixed effect: team-season.  Intervals: bootstrap over team-seasons.")
	t = tg[tg.had_y & (tg.era != "2020") & tg.st_q.notna() & tg.off_q.notna()].copy()
	t["x1"] = t.prev1 / 10
	t["x0"] = t.prev0 / 10
	t["x23"] = (t.prev2 + t.prev3) / 10
	t["x47"] = t.prev47 / 10
	t["pen_rate"] = t.pen_lwc / t.pen_bf.where(t.pen_bf > 0)
	t["pen_rate_re"] = t.pen_re / t.pen_bf.where(t.pen_bf > 0)
	t["second"] = (t.gnum == 2).astype(float)
	ctl = ["is_home", "off_q", "off_z", "pf", "st_q", "y_extras", "y_dh", "y_margin", "y_blow", "second"]
	sc = {"x1": 1, "x23": 1, "x47": 1, "x0": 1}
	for era in ("fit", "test"):
		q = t[t.era == era]
		qp = q[q.pen_bf > 0]
		print(f"\n-- {era} era: {len(q)} team-games, {q.cl.nunique()} team-seasons; mean runs allowed {q.ra.mean():.2f}")
		specs = [
			("A1 game runs allowed ~ pen pitches yesterday (per 10)", q, "ra", ["x1"], None),
			("A2 game runs allowed ~ yesterday, days 2-3, days 4-7 (per 10 each)", q, "ra", ["x1", "x23", "x47"], None),
			("A3 game linear-weight runs allowed ~ same", q, "lwc_all", ["x1", "x23", "x47"], None),
			("A4 game RE24 runs allowed ~ same", q, "re_all", ["x1", "x23", "x47"], None),
			("A5 win ~ same", q, "win", ["x1", "x23", "x47"], None),
			("B1 bullpen lin-wt runs per batter ~ same (+starter outs today)", qp, "pen_rate", ["x1", "x23", "x47", "st_outs"], "pen_bf"),
			("B2 bullpen RE24 runs per batter ~ same (+starter outs today)", qp, "pen_rate_re", ["x1", "x23", "x47", "st_outs"], "pen_bf"),
			("B3 leverage-weighted quality of relievers used (runs/batter, their other games) ~ same", qp[qp.pen_qused.notna()], "pen_qused", ["x1", "x23", "x47", "st_outs"], "lis"),
			("C1 starter outs today ~ same", q, "st_outs", ["x1", "x23", "x47"], None),
			("C2 starter pitches today ~ same", q, "st_np", ["x1", "x23", "x47"], None),
			("C3 bullpen pitches today ~ same", q, "pen_np", ["x1", "x23", "x47"], None),
			("D1 game runs allowed ~ top-3 relievers who pitched yesterday (U1), two days running (U2), pen pitches yesterday", q, "ra", ["U1", "U2", "x1", "x23"], None),
			("D2 win ~ U1, U2, pen pitches", q, "win", ["U1", "U2", "x1", "x23"], None),
			("D3 bullpen lin-wt runs per batter ~ U1, U2, pen pitches", qp, "pen_rate", ["U1", "U2", "x1", "x23", "st_outs"], "pen_bf"),
			("D4 quality of relievers used ~ U1, U2, pen pitches", qp[qp.pen_qused.notna()], "pen_qused", ["U1", "U2", "x1", "x23", "st_outs"], "lis"),
			("D5 game runs allowed ~ pitches by top-3 in last 3 days (per 10)", q.assign(T3=q.T3 / 10), "ra", ["T3", "x1", "x23"], None),
		]
		for name, dfm, y, xs, w in specs:
			b, lo, hi = fe_fit(dfm, y, xs + ctl, "cl", w=w)
			show(name, b[:len(xs)], lo[:len(xs)], hi[:len(xs)], xs)
			for n_, bb, l, h in zip(xs, b, lo, hi):
				rows.append(dict(era=era, model=name, term=n_, coef=bb, lo=l, hi=h, n=len(dfm)))
		# dose-response in bins of yesterday's pen pitches (base 40-59)
		bins = [0, 20, 40, 60, 80, 100, 1000]
		lab = ["b0_19", "b20_39", "b40_59", "b60_79", "b80_99", "b100p"]
		cut = pd.cut(q.prev1, bins, right=False, labels=lab)
		dm = pd.get_dummies(cut).astype(float)
		qq = pd.concat([q, dm], axis=1)
		xs = [l for l in lab if l != "b40_59"]
		print("   share of games per bin:", dm.mean().round(3).to_dict())
		for y, dfm, w, extra in (("ra", qq, None, []), ("pen_rate", qq[qq.pen_bf > 0], "pen_bf", ["st_outs"]), ("win", qq, None, [])):
			b, lo, hi = fe_fit(dfm, y, xs + ctl + extra, "cl", w=w)
			show(f"dose {y} vs 40-59 pitches", b[:5], lo[:5], hi[:5], xs)
			for n_, bb, l, h in zip(xs, b, lo, hi):
				rows.append(dict(era=era, model=f"dose {y}", term=n_, coef=bb, lo=l, hi=h, n=len(dfm)))

		# ---- instrument-like chain: yesterday's opponent's patience (their batters' pitch-seeing in OTHER games)
		c = q[q.y_off_z.notna() & q.y_st_bf.notna()].copy()
		c["y_ppa"] = c.y_np_all / c.y_bf_all
		c["diff_opp"] = (c.y_opp != c.opp).astype(float)
		print(f"   chain sample {len(c)}; SD of yesterday's opposing lineup patience (pitches/PA above average, out of sample): {c.y_off_z.std():.3f}; games after a change of opponent: {int(c.diff_opp.sum())}")
		zc = ["y_off_q", "is_home", "off_q", "off_z", "pf", "st_q", "second"]
		for name, y in (("L1 yesterday's pitches per batter", "y_ppa"), ("L2 yesterday's total pitches thrown", "y_np_all"), ("L3 yesterday's starter batters faced", "y_st_bf"),
						("L4 yesterday's bullpen pitches", "prev1"), ("L5 today's runs allowed (reduced form)", "ra"), ("L6 today's win (reduced form)", "win")):
			b, lo, hi = fe_fit(c, y, ["y_off_z"] + zc, "cl")
			show(name + " per +1 pitch/PA of lineup patience", b[:1], lo[:1], hi[:1], ["z"])
			rows.append(dict(era=era, model="chain " + name, term="y_off_z", coef=b[0], lo=lo[0], hi=hi[0], n=len(c)))
		cd = c[c.diff_opp == 1]
		for name, y in (("L5d today's runs allowed, new opponent today only", "ra"),):
			b, lo, hi = fe_fit(cd, y, ["y_off_z"] + zc, "cl")
			show(name, b[:1], lo[:1], hi[:1], ["z"])
			rows.append(dict(era=era, model="chain " + name, term="y_off_z", coef=b[0], lo=lo[0], hi=hi[0], n=len(cd)))
		b, lo, hi = fe_fit(c, "ra", ["x1"] + zc, "cl", zcols=["y_off_z"] + zc)
		show("IV: today's runs allowed per 10 pen pitches yesterday, instrumented by yesterday's opponent patience", b[:1], lo[:1], hi[:1], ["x1"])
		rows.append(dict(era=era, model="IV ra", term="x1", coef=b[0], lo=lo[0], hi=hi[0], n=len(c)))

		# ---- reliever level: the same man, rested versus not (fixed effect: pitcher-season)
		r = pg[(~pg.is_st) & (era_of(pg.season) == era) & (pg.bf > 0)].copy()
		r = r.merge(tg[["g", "pt", "off_q", "off_z", "pf", "is_home"]], on=["g", "pt"], how="left").dropna(subset=["off_q"])
		r["rate"] = r.lwc / r.bf
		r["rate_re"] = r.re / r.bf
		r["x1"] = (r.p1 + r.p0) / 10
		r["x23"] = (r.p2 + r.p3) / 10
		r["b2b"] = (r.consec >= 1).astype(float)
		r["b3"] = (r.consec >= 2).astype(float)
		r["cl"] = r.season.astype(np.int64) * 100000 + r.pitcher
		rc = ["off_q", "off_z", "pf", "is_home"]
		for name, y, xs in (("R1 reliever lin-wt runs per batter ~ own pitches yesterday, days 2-3 (per 10)", "rate", ["x1", "x23"]),
							("R2 reliever RE24 runs per batter ~ same", "rate_re", ["x1", "x23"]),
							("R3 reliever lin-wt runs per batter ~ pitched yesterday, pitched 2 days running", "rate", ["b2b", "b3"]),
							("R4 batters faced ~ pitched yesterday, 2 days running", "bf", ["b2b", "b3"]),
							("R5 leverage when brought in ~ pitched yesterday, 2 days running", "li0", ["b2b", "b3"])):
			w = "bf" if y.startswith("rate") else None
			b, lo, hi = fe_fit(r, y, xs + rc, "cl", w=w, nboot=300)
			show(name, b[:len(xs)], lo[:len(xs)], hi[:len(xs)], xs)
			for n_, bb, l, h in zip(xs, b, lo, hi):
				rows.append(dict(era=era, model=name, term=n_, coef=bb, lo=l, hi=h, n=len(r)))
	pd.DataFrame(rows).round(6).to_csv(RES / "fatigue_regressions.csv", index=False)


if __name__ == "__main__":
	main()
