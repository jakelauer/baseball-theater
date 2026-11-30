"""Adversarial re-derivation of record-ladder's three-step ladder, written independently (no code reused).

Run from the worktree root:  python3 poc/value-discovery/agents/adv-lineup/ladder_check.py

1. Builds team-game batting lines for and against straight from the prior study's event files
   (not from record-ladder's team_game.parquet), plus the events basic BaseRuns ignores:
   SB, CS, pickoffs, GDP, reached on error, WP/PB/balk.
2. Recomputes the ladder (actual -> PythagenPat -> BaseRuns offence -> BaseRuns both -> neutral),
   the step SDs, odd/even and year-to-year reliabilities with team-season bootstrap intervals.
3. Tests the worry that "defence-side luck repeats" is skill mislabelled as luck: rebuilds BaseRuns
   with the ignored events and checks how much of L2d's repeatability survives; regresses L2d on
   team fielding-error, double-play and running-game rates and on bullpen quality.
Writes results/ladder_check.json. Seeded.
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = pathlib.Path(__file__).resolve().parent
RES = HERE / "results"
RES.mkdir(exist_ok=True)
RNG = np.random.default_rng(424242)
COLS = ["gid", "date", "batteam", "pitteam", "pitcher", "ev0", "pa", "runs", "gdp", "wp", "pb", "bk", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3", "top_bot"]


def regular_gids() -> set:
	gi = pd.read_csv(W / "retrosheet" / "gameinfo.zip", usecols=["gid", "gametype"], low_memory=False, encoding="latin-1")
	return set(gi.gid[gi.gametype == "regular"])


def team_games() -> pd.DataFrame:
	out = []
	reg = regular_gids()
	for y in range(1998, 2026):
		e = pd.read_parquet(W / "events" / f"{y}.parquet", columns=COLS)
		e = e[e.gid.isin(reg)]  # the event files also hold postseason and exhibition games
		ev = e.ev0
		# a suspended game resumed on a later day keeps one gid: date it by its first day
		f = pd.DataFrame({"gid": e.gid, "date": e.groupby("gid").date.transform("min"), "bat": e.batteam, "pit": e.pitteam})
		f["h1"] = (ev == "1B").astype(int); f["h2"] = (ev == "2B").astype(int); f["h3"] = (ev == "3B").astype(int); f["hr"] = (ev == "HR").astype(int)
		f["bb"] = ev.isin(["BB", "IBB", "HBP"]).astype(int)
		nonab = ev.isin(["BB", "IBB", "HBP", "SF", "SH", "XI"])
		f["ab"] = ((e.pa == 1) & ~nonab).astype(int)
		f["roe"] = (ev == "ROE").astype(int)
		f["sb"] = e.sb2 + e.sb3 + e.sbh
		f["cs"] = e.cs2 + e.cs3 + e.csh + e.pko1 + e.pko2 + e.pko3  # caught stealing or picked off: an out on the bases
		f["gdp"] = e.gdp
		f["adv"] = e.wp + e.pb + e.bk
		f["runs"] = e.runs
		# bullpen: the first pitcher a team uses in a game is the starter; everyone after is a reliever
		sp = e.drop_duplicates(["gid", "pitteam"]).set_index(["gid", "pitteam"]).pitcher
		f["rel"] = (e.pitcher.to_numpy() != sp.reindex(pd.MultiIndex.from_arrays([e.gid, e.pitteam])).to_numpy()).astype(int)
		f["season"] = y
		k = ["h1", "h2", "h3", "hr", "bb", "ab", "roe", "sb", "cs", "gdp", "adv", "runs"]
		for c in k:
			f["r_" + c] = f[c] * f.rel
		agg = f.groupby(["season", "gid", "date", "bat", "pit"], as_index=False)[k + ["r_" + c for c in k]].sum()
		out.append(agg)
		print(y, end=" ", flush=True)
	print()
	o = pd.concat(out, ignore_index=True)
	a = o.rename(columns={"bat": "team", "pit": "opp"})
	b = o.rename(columns={"pit": "team", "bat": "opp"})
	stat = ["h1", "h2", "h3", "hr", "bb", "ab", "roe", "sb", "cs", "gdp", "adv", "runs"]
	b = b.rename(columns={c: "a_" + c for c in stat} | {"r_" + c: "ra_" + c for c in stat})
	t = a[["season", "gid", "date", "team", "opp"] + stat].merge(b[["gid", "team"] + ["a_" + c for c in stat] + ["ra_" + c for c in stat]], on=["gid", "team"])
	t["win"] = (t.runs > t.a_runs).astype(float) + 0.5 * (t.runs == t.a_runs)  # a rare tie (called game) counts half
	t = t.sort_values(["season", "team", "date", "gid"]).reset_index(drop=True)
	t["gnum"] = t.groupby(["season", "team"]).cumcount() + 1
	t["odd"] = t.gnum % 2
	return t


def bsr(h1, h2, h3, hr, bb, ab, m, roe=0, sb=0, cs=0, gdp=0, adv=0, full=False):
	h = h1 + h2 + h3 + hr
	tb = h1 + 2 * h2 + 3 * h3 + 4 * hr
	if not full:
		A = h + bb - hr
		B = m * (1.4 * tb - 0.6 * h - 3 * hr + 0.1 * bb)
		C = ab - h
	else:  # reached-on-error counts as a single for reaching; base-running events advance runners; outs on the bases end chances
		A = h + bb - hr + roe - cs - gdp
		B = m * (1.4 * (tb + roe) - 0.6 * (h + roe) - 3 * hr + 0.1 * bb + 0.9 * (sb + adv - cs - gdp))
		C = ab - h - roe + cs + gdp
	return A * B / (B + C) + hr


def pyth(rs, ra, g):
	x = ((rs + ra) / g) ** 0.287
	return g * rs ** x / (rs ** x + ra ** x)


def ladder(t: pd.DataFrame, ctx: pd.DataFrame, full=False) -> pd.DataFrame:
	k = ["season", "team"]
	s = t.groupby(k).sum(numeric_only=True)
	s["g"] = t.groupby(k).size()
	off = lambda p, m: bsr(s[p + "h1"], s[p + "h2"], s[p + "h3"], s[p + "hr"], s[p + "bb"], s[p + "ab"], m, s[p + "roe"], s[p + "sb"], s[p + "cs"], s[p + "gdp"], s[p + "adv"], full)
	# one multiplier per season (bisection) so league BaseRuns = league runs over these games
	mm = pd.Series(1.0, index=s.index)
	for y in s.index.get_level_values(0).unique():
		sel = s.index.get_level_values(0) == y
		lo, hi = 0.3, 3.0
		for _ in range(60):
			mid = (lo + hi) / 2
			v = off("", mid)[sel].sum()
			lo, hi = (mid, hi) if v < s.runs[sel].sum() else (lo, mid)
		mm[sel] = (lo + hi) / 2
	s["bsr_rs"], s["bsr_ra"] = off("", mm), off("a_", mm)
	c = ctx.reindex(s.index)
	s["P0"] = s.win
	s["P1"] = pyth(s.runs, s.a_runs, s.g)
	s["P2o"] = pyth(s.bsr_rs, s.a_runs, s.g)
	s["P2"] = pyth(s.bsr_rs, s.bsr_ra, s.g)
	s["N"] = pyth(s.bsr_rs * c.c_rs, s.bsr_ra * c.c_ra, s.g)
	s["L1"], s["L2o"], s["L2d"], s["L3"] = s.P0 - s.P1, s.P1 - s.P2o, s.P2o - s.P2, s.P2 - s.N
	s["L2"] = s.L2o + s.L2d
	s["gap"] = s.P0 - s.N
	return s


def r_ci(a, b, n=2000):
	a, b = np.asarray(a, float), np.asarray(b, float)
	ok = np.isfinite(a) & np.isfinite(b); a, b = a[ok], b[ok]
	r = np.corrcoef(a, b)[0, 1]
	bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (RNG.integers(0, len(a), len(a)) for _ in range(n))]
	return [round(float(r), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3), int(len(a))]


def yoy(s: pd.DataFrame, col: str):
	x = (s[col] * 162 / s.g).rename("a")
	n = x.rename("b").copy(); n.index = pd.MultiIndex.from_arrays([n.index.get_level_values(0) - 1, n.index.get_level_values(1)])
	j = pd.concat([x, n], axis=1, join="inner").reset_index()
	j = j[~j.season.isin([2019, 2020])]  # drops 2019->2020 and 2020->2021
	return r_ci(j.a, j.b)


def main() -> None:
	t = team_games()
	print("team-games", len(t), "seasons", t.season.nunique())
	tt = pd.read_parquet(W / "team_targets.parquet").set_index(["season", "team"])
	ctx = pd.DataFrame({"c_rs": tt.third_rs / tt.bsr_rs, "c_ra": tt.third_ra / tt.bsr_ra})
	out: dict = {}
	s = ladder(t, ctx)
	out["identity_max_abs_err"] = float((s.L1 + s.L2 + s.L3 - s.gap).abs().max())
	out["identity_note"] = "telescoping sum: holds for any four numbers, so it is not evidence about the ladder"
	cmp = s.join(tt[["w_pyth", "w_bsr", "w_third", "w"]])
	out["vs_prior_study_max_abs_wins"] = {"actual": float((cmp.P0 - cmp.w).abs().max()), "pyth": float((cmp.P1 - cmp.w_pyth).abs().max()), "bsr": float((cmp.P2 - cmp.w_bsr).abs().max()), "neutral": float((cmp.N - cmp.w_third).abs().max())}
	x = s[s.index.get_level_values(0) != 2020]
	out["n_team_seasons_ex2020"] = int(len(x))
	out["sd_per162"] = {c: round(float((x[c] * 162 / x.g).std()), 2) for c in ["L1", "L2o", "L2d", "L2", "L3", "gap"]}
	# reliability
	so, se = ladder(t[t.odd == 1], ctx), ladder(t[t.odd == 0], ctx)
	keep = so.index.get_level_values(0) != 2020
	out["odd_even_r"] = {c: r_ci((so[c] / so.g)[keep], (se[c] / se.g).reindex(so.index)[keep]) for c in ["L1", "L2o", "L2d", "L2", "L3"]}
	out["yoy_r"] = {c: yoy(s, c) for c in ["L1", "L2o", "L2d", "L2", "L3", "gap"]}
	# 2020 sanity: how did record-ladder handle it? (we exclude it; we report its n)
	out["n_2020_team_seasons"] = int((s.index.get_level_values(0) == 2020).sum())

	# ---- is defence-side 'luck' skill? (a) full BaseRuns with the ignored events
	sf = ladder(t, ctx, full=True)
	sfo, sfe = ladder(t[t.odd == 1], ctx, full=True), ladder(t[t.odd == 0], ctx, full=True)
	kf = sfo.index.get_level_values(0) != 2020
	out["full_bsr"] = {"sd_per162": {c: round(float((sf[c] * 162 / sf.g)[sf.index.get_level_values(0) != 2020].std()), 2) for c in ["L2o", "L2d", "L2"]},
		"odd_even_r": {c: r_ci((sfo[c] / sfo.g)[kf], (sfe[c] / sfe.g).reindex(sfo.index)[kf]) for c in ["L2o", "L2d", "L2"]},
		"yoy_r": {c: yoy(sf, c) for c in ["L2o", "L2d", "L2"]}}
	# (b) L2d (basic) on team rates of the ignored defensive events and on bullpen quality, same season and next season
	pa_a = s.a_ab + s.a_bb
	rates = pd.DataFrame({"roe_rate": s.a_roe / pa_a, "gdp_rate": s.a_gdp / pa_a, "sb_net": (s.a_sb - 2 * s.a_cs) / pa_a, "adv_rate": s.a_adv / pa_a}, index=s.index)
	# bullpen quality: relievers' basic BaseRuns per PA allowed, relative to the season mean (higher = worse)
	rb = bsr(s.ra_h1, s.ra_h2, s.ra_h3, s.ra_hr, s.ra_bb, s.ra_ab, 1.0) / (s.ra_ab + s.ra_bb)
	rates["bullpen_bsr_pa"] = rb - rb.groupby(level=0).transform("mean")
	rates["bullpen_share"] = (s.ra_ab + s.ra_bb) / pa_a
	# relievers' runs allowed minus their own BaseRuns (relievers' share of the sequencing gap)
	rates["bullpen_seq"] = (s.ra_runs - bsr(s.ra_h1, s.ra_h2, s.ra_h3, s.ra_hr, s.ra_bb, s.ra_ab, 1.0)) / s.g
	rates = rates - rates.groupby(level=0).transform("mean")
	y = (s.L2d * 162 / s.g)
	m = s.index.get_level_values(0) != 2020
	X = np.column_stack([np.ones(m.sum())] + [rates[c][m].to_numpy() for c in ["roe_rate", "gdp_rate", "sb_net", "adv_rate"]])
	beta, *_ = np.linalg.lstsq(X, y[m].to_numpy(), rcond=None)
	fit = X @ beta
	r2 = 1 - ((y[m] - fit) ** 2).sum() / ((y[m] - y[m].mean()) ** 2).sum()
	out["L2d_on_ignored_events_same_season"] = {"r2": round(float(r2), 3), "coef": dict(zip(["const", "roe_rate", "gdp_rate", "sb_net", "adv_rate"], [round(float(b), 1) for b in beta])),
		"single_r": {c: r_ci(rates[c][m], y[m])[:3] for c in rates.columns}}
	# do the ignored-event rates themselves repeat (if so they are a repeatable part sitting inside 'luck')
	out["ignored_event_rates_yoy"] = {c: yoy(pd.DataFrame({c: rates[c] * s.g / 162, "g": s.g}), c)[:3] for c in rates.columns}
	# what's left of L2d's year-to-year r after removing the same-season part explained by those rates
	resid = pd.Series(np.nan, index=s.index); resid[m] = y[m].to_numpy() - fit + beta[0]
	out["L2d_resid_after_ignored_events_yoy"] = yoy(pd.DataFrame({"r": resid * s.g / 162, "g": s.g}), "r")
	# same with L2o on the offence side
	pa_o = s.ab + s.bb
	ro = pd.DataFrame({"roe_rate": s.roe / pa_o, "gdp_rate": s.gdp / pa_o, "sb_net": (s.sb - 2 * s.cs) / pa_o, "adv_rate": s.adv / pa_o}, index=s.index)
	ro = ro - ro.groupby(level=0).transform("mean")
	yo = s.L2o * 162 / s.g
	Xo = np.column_stack([np.ones(m.sum())] + [ro[c][m].to_numpy() for c in ro.columns])
	bo, *_ = np.linalg.lstsq(Xo, yo[m].to_numpy(), rcond=None)
	fo = Xo @ bo
	out["L2o_on_ignored_events_same_season"] = {"r2": round(float(1 - ((yo[m] - fo) ** 2).sum() / ((yo[m] - yo[m].mean()) ** 2).sum()), 3)}
	res_o = pd.Series(np.nan, index=s.index); res_o[m] = yo[m].to_numpy() - fo + bo[0]
	out["L2o_resid_after_ignored_events_yoy"] = yoy(pd.DataFrame({"r": res_o * s.g / 162, "g": s.g}), "r")
	# bullpen: does relievers' own sequencing gap carry the repeatable part of L2d?
	out["bullpen_seq_vs_L2d_same_season_r"] = r_ci(rates.bullpen_seq[m], y[m])[:3]
	out["bullpen_seq_yoy"] = yoy(pd.DataFrame({"b": rates.bullpen_seq * s.g, "g": s.g}), "b")[:3]
	# the starters' part: runs they allowed minus their own BaseRuns, per game (season-centred)
	st = {c: s["a_" + c] - s["ra_" + c] for c in ["h1", "h2", "h3", "hr", "bb", "ab", "runs"]}
	sp_seq = (st["runs"] - bsr(st["h1"], st["h2"], st["h3"], st["hr"], st["bb"], st["ab"], 1.0)) / s.g
	sp_seq = sp_seq - sp_seq.groupby(level=0).transform("mean")
	out["starter_seq_yoy"] = yoy(pd.DataFrame({"b": sp_seq * s.g, "g": s.g}), "b")[:3]
	out["starter_seq_vs_L2d_same_season_r"] = r_ci(sp_seq[m], y[m])[:3]
	# per-PA versions (the bullpen's share of batters changes by team, which could make a per-game number repeat)
	bp_pa = (s.ra_runs - bsr(s.ra_h1, s.ra_h2, s.ra_h3, s.ra_hr, s.ra_bb, s.ra_ab, 1.0)) / (s.ra_ab + s.ra_bb)
	sp_pa = (st["runs"] - bsr(st["h1"], st["h2"], st["h3"], st["hr"], st["bb"], st["ab"], 1.0)) / (st["ab"] + st["bb"])
	for lab, v in (("bullpen_seq_per_pa_yoy", bp_pa), ("starter_seq_per_pa_yoy", sp_pa)):
		v = v - v.groupby(level=0).transform("mean")
		out[lab] = yoy(pd.DataFrame({"b": v * s.g, "g": s.g}), "b")[:3]
	# train/test discipline is not needed here (descriptive), but report whether results hold in both eras
	for lab, sel in (("1998_2014", lambda i: i <= 2014), ("2015_2025", lambda i: (i >= 2015) & (i != 2020))):
		mm = sel(so.index.get_level_values(0))
		out.setdefault("odd_even_by_era", {})[lab] = {c: r_ci((so[c] / so.g)[mm], (se[c] / se.g).reindex(so.index)[mm])[:3] for c in ["L1", "L2o", "L2d"]}
		mm2 = sel(sfo.index.get_level_values(0))
		out.setdefault("odd_even_by_era_fullbsr", {})[lab] = {c: r_ci((sfo[c] / sfo.g)[mm2], (sfe[c] / sfe.g).reindex(sfo.index)[mm2])[:3] for c in ["L2o", "L2d"]}
	(RES / "ladder_check.json").write_text(json.dumps(out, indent="\t", default=float) + "\n")
	print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
	main()
