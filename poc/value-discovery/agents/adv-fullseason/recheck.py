"""Adversarial re-check, stage 2: the headline numbers of agents/full-season and agents/target-principles,
recomputed with independently written code.

Inputs (all read-only): my own team-game table (build_games.py), the prior study's player_season.parquet
(our WAR per stint) and team_targets.parquet (only for a cross-check), Baseball-Reference's published
per-stint files and the second-hand JEFFBAGWELL file. From agents/full-season/scratch/team.parquet I take
ONLY the columns I cannot rebuild without the prior study's adjustment machinery: the park and schedule run
terms and the schedule-adjusted sums of our WAR (war_seq_sa, war_ctx_sa); I check its park-only sums
against my own sums first. Everything else (BaseRuns, BaseRuns+, targets, team mapping, per-stint sums,
replacement constants, errors, bootstraps, split-half shares) is my code.

Writes only aggregate metrics to results/recheck.json. No per-player or per-team published WAR value is
written. Seed 7. Run from the worktree root:
  python3 -I poc/value-discovery/agents/adv-fullseason/recheck.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
FS = HERE.parent / "full-season" / "scratch" / "team.parquet"
RNG = np.random.default_rng(7)
NB = 2000
REP = 162 * (0.5 - 1000 / 4860)  # .294 replacement team, both sites' published scale: 47.67 wins per 162
BR2RETRO = {"CHC": "CHN", "CHW": "CHA", "KCR": "KCA", "LAD": "LAN", "NYM": "NYN", "NYY": "NYA", "SDP": "SDN", "SFG": "SFN", "STL": "SLN",
	"TBD": "TBA", "TBR": "TBA", "WSN": "WAS", "FLA": "FLO", "LAA": "ANA"}
OUT: dict = {}


def pyth(rs, ra, g):
	x = ((rs + ra) / g) ** 0.287
	return 162 * rs ** x / (rs ** x + ra ** x)


def rmse(x) -> float:
	return float(np.sqrt(np.mean(np.square(np.asarray(x, dtype=float)))))


def bsr(c: pd.DataFrame, m, p: str = ""):
	"""Basic BaseRuns (Smyth): A = H + BB - HR, B = m(1.4TB - .6H - 3HR + .1BB), C = AB - H, D = HR."""
	h, tb, hr, bb, ab = (c[p + k] for k in ("h", "tb", "hr", "bb", "ab"))
	a, b = h + bb - hr, m * (1.4 * tb - 0.6 * h - 3 * hr + 0.1 * bb)
	return a * b / (b + ab - h) + hr


def bsr_plus(c: pd.DataFrame, m, p: str = ""):
	"""BaseRuns+ exactly as target-principles states it in RESULT.md (re-typed from the text, not the code)."""
	h, tb, hr, bb, ab, roe, sb, cs, gdp, wpx = (c[p + k] for k in ("h", "tb", "hr", "bb", "ab", "roe", "sb", "cs", "gdp", "wpx"))
	a = h + bb + roe - hr - cs - gdp
	b = m * (1.4 * tb - 0.6 * h - 3 * hr + 0.1 * (bb + roe) + 0.9 * (sb + wpx - cs - gdp))
	return a * b / (b + ab - h - roe + cs + gdp) + hr


def multiplier(ts: pd.DataFrame, f) -> dict:
	"""Per season, the B multiplier that makes league (BaseRuns) = league runs (secant search)."""
	out = {}
	for y, d in ts.groupby("season"):
		lo, hi = 0.3, 3.0
		for _ in range(60):
			mid = (lo + hi) / 2
			lo, hi = (mid, hi) if f(d, mid).sum() < d.rs.sum() else (lo, mid)
		out[y] = (lo + hi) / 2
	return out


def boot(e: dict, base: str, m) -> dict:
	"""Paired bootstrap over team-seasons: RMSE(system) - RMSE(base)."""
	n = int(m.sum())
	idx = RNG.integers(0, n, (NB, n))
	b = e[base][m]
	res = {}
	for k, v in e.items():
		if k == base:
			continue
		a = v[m]
		d = np.sqrt((a[idx] ** 2).mean(1)) - np.sqrt((b[idx] ** 2).mean(1))
		res[k] = [round(rmse(a) - rmse(b), 2), round(float(np.percentile(d, 2.5)), 2), round(float(np.percentile(d, 97.5)), 2)]
	return res


def team_table() -> pd.DataFrame:
	tg = pd.read_parquet(HERE / "scratch" / "team_game.parquet")
	cnt = ["pa", "ab", "h", "tb", "hr", "bb", "roe", "sb", "cs", "gdp", "wpx", "outs"]
	ts = tg.groupby(["season", "team"])[cnt + ["a_" + c for c in cnt] + ["runs", "a_runs", "win"]].sum().rename(columns={"runs": "rs", "a_runs": "ra", "win": "w"})
	ts["g"] = tg.groupby(["season", "team"]).size()
	ts = ts.reset_index()
	mb, mp = multiplier(ts, bsr), multiplier(ts, bsr_plus)
	ts["B_rs"], ts["B_ra"] = bsr(ts, ts.season.map(mb)), bsr(ts, ts.season.map(mb), "a_")
	ts["X_rs"], ts["X_ra"] = bsr_plus(ts, ts.season.map(mp)), bsr_plus(ts, ts.season.map(mp), "a_")
	tt = pd.read_parquet(WAR / "team_targets.parquet")
	j = ts.merge(tt[["season", "team", "bsr_rs", "bsr_ra"]], on=["season", "team"])
	OUT["check: my basic BaseRuns vs the prior study's bsr_rs (rms runs, corr)"] = [round(rmse(j.B_rs - j.bsr_rs), 2), round(float(np.corrcoef(j.B_rs, j.bsr_rs)[0, 1]), 5)]
	OUT["check: BaseRuns runs error vs real (rms runs scored/allowed): basic, plus"] = [round(rmse(ts.B_rs - ts.rs), 1), round(rmse(ts.B_ra - ts.ra), 1), round(rmse(ts.X_rs - ts.rs), 1), round(rmse(ts.X_ra - ts.ra), 1)]
	return ts, tg, mb, mp


def systems(ts: pd.DataFrame) -> pd.DataFrame:
	key = ["season", "team"]
	ps = pd.read_parquet(WAR / "player_season.parquet", columns=key + ["player", "war_seq", "war_ctx", "br_raa"])
	OUT["check: player_season rows unique per (season, team, player), i.e. one row per stint"] = bool(not ps.duplicated(key + ["player"]).any())
	mine = ps.groupby(key)[["war_seq", "war_ctx", "br_raa"]].sum()
	fs = pd.read_parquet(FS, columns=key + ["war_seq_ns", "war_ctx_ns", "war_seq_sa", "war_ctx_sa", "park_b", "park_p", "sched_b", "sched_p"]).set_index(key)
	OUT["check: my per-stint sum of war_seq / war_ctx vs full-season's park-only sums (max abs wins)"] = [float((mine.war_seq - fs.war_seq_ns).abs().max()), float((mine.war_ctx - fs.war_ctx_ns).abs().max())]
	# Baseball-Reference, my own read and team mapping, per stint rows summed to team
	rd = lambda f, c: pd.read_csv(WAR / "bbref" / f, na_values="NULL", encoding="latin-1", low_memory=False, usecols=c)
	bc = ["year_ID", "team_ID", "lg_ID", "stint_ID", "player_ID", "PA", "WAR", "WAA", "WAR_rep", "runs_replacement", "pitcher", "runs_field", "runs_infield", "runs_outfield", "runs_catcher", "runs_good_plays",
		"runs_defense", "runs_above_avg", "runs_bat", "runs_br", "runs_dp", "runs_position", "runs_position_p"]
	pc = ["year_ID", "team_ID", "lg_ID", "WAR", "WAA", "WAA_adj", "WAR_rep", "IPouts", "xRA_def_pitcher"]
	bat, pit = rd("war_daily_bat.txt", bc), rd("war_daily_pitch.txt", pc)
	bat, pit = bat[bat.year_ID.between(1998, 2025)].copy(), pit[pit.year_ID.between(1998, 2025)].copy()
	for d in (bat, pit):
		d["season"], d["team"] = d.year_ID, d.team_ID.map(BR2RETRO).fillna(d.team_ID)
	OUT["check: B-R bat rows outside AL/NL 1998-2025"] = int((~bat.lg_ID.isin(["AL", "NL"])).sum())
	bat["fsum"] = bat[["runs_field", "runs_infield", "runs_outfield", "runs_catcher", "runs_good_plays"]].fillna(0).sum(axis=1)
	bat["rest"] = bat.runs_above_avg - bat[["runs_bat", "runs_br", "runs_dp", "runs_position", "runs_position_p"]].fillna(0).sum(axis=1)
	OUT["check: B-R runs_defense vs sum of the five fielding columns, vs RAA minus non-fielding parts (rms runs per player row)"] = [round(rmse((bat.runs_defense.fillna(0) - bat.fsum)), 3), round(rmse(bat.runs_defense.fillna(0) - bat.rest), 3)]
	bat["np_pa"] = np.where(bat.pitcher == "N", bat.PA, 0)
	bat["np_rep"] = np.where(bat.pitcher == "N", bat.WAR_rep, 0)
	rb = bat.groupby(key).agg(br_bwar=("WAR", "sum"), br_bwaa=("WAA", "sum"), br_brep=("WAR_rep", "sum"), br_def=("runs_defense", "sum"), np_pa=("np_pa", "sum"), np_rep=("np_rep", "sum"), lg=("lg_ID", "first"))
	rp = pit.groupby(key).agg(br_pwar=("WAR", "sum"), br_prep=("WAR_rep", "sum"), br_padj=("WAA_adj", "sum"), ipouts=("IPouts", "sum"), xdef=("xRA_def_pitcher", "sum"))
	# second-hand FanGraphs (through 2023): pitching direct; position players = 2 x two-site average - today's B-R (the prior analyst's reconstruction)
	jb = pd.read_csv(WAR / "jeffbagwell" / "jeffbagwell_war_historical_2023.csv", encoding="latin-1", low_memory=False, usecols=["year_ID", "team_ID", "sched", "bwar162", "fg_pwar162"])
	jb = jb[jb.year_ID >= 1998]
	jb["season"], jb["team"] = jb.year_ID, jb.team_ID.map(BR2RETRO).fillna(jb.team_ID)
	jb["avg"], jb["fp"] = jb.bwar162.fillna(0) * jb.sched / 162, jb.fg_pwar162.fillna(0) * jb.sched / 162
	fj = jb.groupby(key)[["avg", "fp"]].sum()
	t = ts.set_index(key).join(mine).join(fs).join(rb).join(rp).join(fj)
	OUT["check: team-seasons; B-R matched; FanGraphs matched 1998-2023"] = [len(t), int(t.br_bwar.notna().sum()), int(t.avg[t.index.get_level_values(0) <= 2023].notna().sum())]
	# site games: B-R counts tiebreaker games; detect them from its own pitcher outs vs Retrosheet outs fielded
	extra = ((t.ipouts - t.a_outs) / 27).round()
	OUT["check: team-seasons where B-R pitcher outs imply one extra game (tiebreakers)"] = int((extra >= 1).sum())
	t["g_site"] = t.g + extra.clip(lower=0)
	t["P_ours_seq_sa"] = REP + t.war_seq_sa * 162 / t.g
	t["P_ours_seq_ns"] = REP + t.war_seq * 162 / t.g
	t["P_ours_re24_sa"] = REP + t.war_ctx_sa * 162 / t.g
	t["P_br"] = REP + (t.br_bwar + t.br_pwar) * 162 / t.g_site
	t["P_fg"] = REP + (2 * t.avg - t.br_bwar + t.fp) * 162 / t.g_site
	t["P_fg_avg"] = REP + (t.avg + t.fp) * 162 / t.g_site
	t.loc[t.index.get_level_values(0) > 2023, ["P_fg", "P_fg_avg"]] = np.nan
	return t.reset_index(), bat, pit


def targets(t: pd.DataFrame, tg: pd.DataFrame, mp: dict) -> pd.DataFrame:
	t["real"] = 162 * t.w / t.g
	t["T_pyth"] = pyth(t.rs, t.ra, t.g)
	t["T_bsr"] = pyth(t.B_rs, t.B_ra, t.g)
	t["T_neutral"] = pyth(t.B_rs - t.park_b + t.sched_b, t.B_ra - t.park_p - t.sched_p, t.g)  # full-season's terms, my BaseRuns
	t["T_neutral_x"] = pyth(t.X_rs - t.park_b + t.sched_b, t.X_ra - t.park_p - t.sched_p, t.g)  # BaseRuns+ (N2x-like) with the same terms
	t["T_neutral_pyth"] = pyth(t.rs - t.park_b + t.sched_b, t.ra - t.park_p - t.sched_p, t.g)  # N0-like
	# my own, independent park and schedule: 1-year park factor regressed halfway; opponents' BaseRuns quality excluding games vs the team
	home = tg[tg.gid.str[:3] == tg.team]
	hr_ = home.groupby(["season", "team"]).agg(hruns=("runs", "sum"), harun=("a_runs", "sum"), hg=("gid", "size"))
	road = tg[tg.gid.str[:3] != tg.team].groupby(["season", "team"]).agg(rruns=("runs", "sum"), rarun=("a_runs", "sum"), rg=("gid", "size"))
	pf = ((hr_.hruns + hr_.harun) / hr_.hg) / ((road.rruns + road.rarun) / road.rg)
	pf = 1 + 0.5 * (pf - 1)
	t["pf_mine"] = t.set_index(["season", "team"]).index.map(pf)
	eff = (1 + t.pf_mine) / 2  # half the games at home, road parks average out
	opp = tg.groupby(["season", "team", "opp"])[["runs", "a_runs"]].sum().join(tg.groupby(["season", "team", "opp"]).size().rename("n"))
	tot = tg.groupby(["season", "team"])[["runs", "a_runs"]].sum().join(tg.groupby(["season", "team"]).size().rename("n"))
	o = opp.reset_index()
	# opponent's totals minus its games vs this team (what the opponent scored there is what this team allowed)
	rest = tot.reindex(pd.MultiIndex.from_frame(o[["season", "opp"]])).to_numpy() - opp[["a_runs", "runs", "n"]].to_numpy()
	o["o_rs"], o["o_ra"] = rest[:, 0] / rest[:, 2], rest[:, 1] / rest[:, 2]
	lgpg = tg.groupby("season").runs.mean()
	o["w_rs"], o["w_ra"] = o.o_rs * o.n, o.o_ra * o.n
	s = o.groupby(["season", "team"])[["w_rs", "w_ra", "n"]].sum()
	s["oq_def"] = s.w_ra / s.n / s.index.get_level_values(0).map(lgpg)  # opponents' runs allowed vs league: <1 = tough pitching
	s["oq_off"] = s.w_rs / s.n / s.index.get_level_values(0).map(lgpg)
	t = t.join(s[["oq_def", "oq_off"]], on=["season", "team"])
	t["T_neutral_mine"] = pyth(t.B_rs / eff / t.oq_def, t.B_ra / eff / t.oq_off, t.g)
	return t


def score(t: pd.DataFrame) -> None:
	test = ((t.season >= 2015) & (t.season != 2020)).to_numpy()
	test23 = test & (t.season <= 2023).to_numpy()
	fit = (t.season <= 2014).to_numpy()
	sysm = {"ours seq-neutral park+sched": "P_ours_seq_sa", "ours seq-neutral park only": "P_ours_seq_ns", "ours RE24": "P_ours_re24_sa", "B-R published": "P_br",
		"FanGraphs second-hand": "P_fg", "FanGraphs no reconstruction": "P_fg_avg"}
	tg = {"neutral (full-season terms)": "T_neutral", "raw BaseRuns": "T_bsr", "PythagenPat real runs": "T_pyth", "neutral BaseRuns+ (N2x-like)": "T_neutral_x",
		"neutral Pyth on real runs (N0-like)": "T_neutral_pyth", "neutral, MY park+schedule": "T_neutral_mine", "real wins": "real"}
	res = {}
	for tl, tc in tg.items():
		e = {k: (t[c] - t[tc]).to_numpy() for k, c in sysm.items()}
		res[tl] = {"rmse test 2015-25 no 2020 (300)": {k: round(rmse(v[test]), 2) for k, v in e.items() if not k.startswith("FanGraphs")},
			"rmse test 2015-23 (240)": {k: round(rmse(v[test23]), 2) for k, v in e.items()},
			"rmse fit 1998-2014 (510)": {k: round(rmse(v[fit]), 2) for k, v in e.items()},
			"paired diff vs ours, 300": boot({k: v for k, v in e.items() if not k.startswith("FanGraphs")}, "ours seq-neutral park+sched", test),
			"paired diff vs ours, 240": boot({k: v for k, v in e.items() if k.startswith(("FanGraphs", "ours seq-neutral park+sched"))}, "ours seq-neutral park+sched", test23)}
		# one fitted line per system on 1998-2014, scored on test
		cal = {}
		for k, c in sysm.items():
			b1, b0 = np.polyfit(t[c].to_numpy()[fit], t[tc].to_numpy()[fit], 1)
			m = test23 if k.startswith("FanGraphs") else test
			cal[k] = round(rmse((b0 + b1 * t[c] - t[tc]).to_numpy()[m]), 2)
		res[tl]["rmse fitted line, test"] = cal
	# calibration against pooled real wins
	sl = {}
	for k, c in sysm.items():
		m = test23 if k.startswith("FanGraphs") else test
		p, y = t[c].to_numpy()[m], t.real.to_numpy()[m]
		idx = RNG.integers(0, len(p), (NB, len(p)))
		bs = [np.polyfit(p[i], y[i], 1)[0] for i in idx]
		sl[k] = [round(float(np.polyfit(p, y, 1)[0]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
	for k in ("T_neutral", "T_pyth"):
		p, y = t[k].to_numpy()[test], t.real.to_numpy()[test]
		sl["TARGET " + k] = [round(float(np.polyfit(p, y, 1)[0]), 3), round(rmse(p - y), 2)]
	res["slope real wins on predicted, test (with 95% CI)"] = sl
	# mean error (scale) per system
	res["mean (system - real wins), test"] = {k: round(float((t[c] - t.real).to_numpy()[test23 if k.startswith("FanGraphs") else test].mean()), 2) for k, c in sysm.items()}
	# own-scale variant: replacement constant set per season so the system's predicted wins sum to real wins
	own = {}
	for k, c in sysm.items():
		adj = t[c] - (t[c] * t.g / 162 - t.w).groupby(t.season).transform("sum") / t.groupby("season").g.transform("sum") * 162
		m = test23 if k.startswith("FanGraphs") else test
		own[k] = {"vs neutral": round(rmse((adj - t.T_neutral).to_numpy()[m]), 2), "vs real": round(rmse((adj - t.real).to_numpy()[m]), 2)}
	res["each system's own realised scale (season constant so predicted wins total real wins)"] = own
	OUT["scores"] = res
	# share of the neutral-target lead that is our baserunning credit (BaseRuns+ includes steals but not extra bases taken)
	m = test
	OUT["corr across team-seasons, test: our team baserunning credit vs (real runs - BaseRuns) and vs (real runs - BaseRuns+)"] = [
		round(float(np.corrcoef(t.br_raa[m], (t.rs - t.B_rs)[m])[0, 1]), 3), round(float(np.corrcoef(t.br_raa[m], (t.rs - t.X_rs)[m])[0, 1]), 3)]
	b = np.polyfit(t.br_raa[m], (t.rs - t.X_rs)[m], 1)[0]
	OUT["slope of (real runs - BaseRuns+) on our team baserunning credit, test (runs per run)"] = round(float(b), 3)
	OUT["sd of our team baserunning credit, runs"] = round(float(t.br_raa[m].std()), 1)


def br_checks(t: pd.DataFrame, bat: pd.DataFrame, pit: pd.DataFrame) -> None:
	al = t.lg == "AL"
	t["rep_beyond_flat"] = (t.br_brep + t.br_prep) * 162 / t.g_site - 162 * (1000 / 4860)
	by = t.groupby(["season", "lg"]).rep_beyond_flat.mean().unstack()
	OUT["B-R team replacement wins beyond a flat share, league-season means (AL, NL) by era"] = {lab: [round(float(by.AL[s].mean()), 2), round(float(by.NL[s].mean()), 2)]
		for lab, s in (("1998-2012", by.index <= 2012), ("2013-2019", (by.index >= 2013) & (by.index <= 2019)), ("2021-2025", by.index >= 2021))}
	# where does it come from: replacement wins per non-pitcher PA, and per pitcher out, by league
	def rate(lo, hi):
		m = (t.season >= lo) & (t.season <= hi)
		d = t[m].groupby("lg")[["np_rep", "np_pa", "br_prep", "ipouts", "br_brep"]].sum()
		return {"position-player replacement wins per 600 PA": (d.np_rep / d.np_pa * 600).round(3).to_dict(), "pitcher replacement wins per 600 outs": (d.br_prep / d.ipouts * 600).round(3).to_dict(),
			"non-pitcher PA per team-season": (d.np_pa / t[m].groupby("lg").size()).round(0).to_dict()}
	OUT["B-R replacement rates by league"] = {"1998-2012": rate(1998, 2012), "2021-2025": rate(2021, 2025)}
	m = (t.season <= 2012)
	e = (t.P_br - t.real)
	OUT["B-R, 1998-2012: AL minus NL mean of (predicted - real wins); real AL minus NL win mean"] = [round(float(e[m & al].mean() - e[m & ~al].mean()), 2), round(float(t.real[m & al].mean() - t.real[m & ~al].mean()), 2)]
	e2 = t.P_ours_seq_sa - t.real
	OUT["ours, 1998-2012: AL minus NL mean of (predicted - real wins)"] = round(float(e2[m & al].mean() - e2[m & ~al].mean()), 2)
	# leaks: fielding inside B-R WAR vs defence removed from its pitchers
	lk = t.br_def - t.xdef
	OUT["B-R leak (runs_defense - xRA_def_pitcher), runs per team-season [mean, sd]"] = {lab: [round(float(lk[s].mean()), 1), round(float(lk[s].std()), 1)]
		for lab, s in (("1998-2012", t.season <= 2012), ("2013-2025 no 2020", (t.season >= 2013) & (t.season != 2020)), ("all no 2020", t.season != 2020))}
	OUT["B-R leak, league-season totals 2013+ (mean runs, sd of team share)"] = round(float(lk[(t.season >= 2013) & (t.season != 2020)].groupby(t.season).sum().mean()), 0)


def split_half(tg: pd.DataFrame, mb: dict, mp: dict) -> None:
	"""Split-half (odd/even game) signal share of three ladder layers, Spearman-Brown, demeaned within season."""
	tg = tg[tg.season != 2020].sort_values(["season", "team", "date", "gid"]).copy()
	tg["half"] = tg.groupby(["season", "team"]).cumcount() % 2
	cnt = ["ab", "h", "tb", "hr", "bb", "roe", "sb", "cs", "gdp", "wpx"]
	h = tg.groupby(["season", "team", "half"])[cnt + ["a_" + c for c in cnt] + ["runs", "a_runs", "win"]].sum()
	h["g"] = tg.groupby(["season", "team", "half"]).size()
	h = h.reset_index()
	h["rs"], h["ra"] = h.runs, h.a_runs
	mbv, mpv = h.season.map(mb), h.season.map(mp)
	B_rs, B_ra, X_rs, X_ra = bsr(h, mbv), bsr(h, mbv, "a_"), bsr_plus(h, mpv), bsr_plus(h, mpv, "a_")
	P0 = pyth(h.rs, h.ra, h.g)
	h["L1"] = 162 * h.win / h.g - P0
	h["L2o"] = P0 - pyth(X_rs, h.ra, h.g)
	h["L3o"] = pyth(X_rs, X_ra, h.g) - pyth(B_rs, X_ra, h.g)
	out = {}
	for lay in ("L1", "L2o", "L3o"):
		w = h.pivot_table(index=["season", "team"], columns="half", values=lay)
		w = w - w.groupby(level=0).transform("mean")
		for lab, s in (("train 1998-2014", w.index.get_level_values(0) <= 2014), ("test 2015-2025", w.index.get_level_values(0) >= 2015)):
			a, b = w[0].to_numpy()[s], w[1].to_numpy()[s]
			r = np.corrcoef(a, b)[0, 1]
			idx = RNG.integers(0, len(a), (1000, len(a)))
			rb = np.array([np.corrcoef(a[i], b[i])[0, 1] for i in idx])
			sb = lambda x: 2 * x / (1 + x)
			out[f"{lay} {lab}"] = [round(float(sb(r)), 2), round(float(np.percentile(sb(rb), 2.5)), 2), round(float(np.percentile(sb(rb), 97.5)), 2), int(s.sum())]
	OUT["split-half signal share (Spearman-Brown), [share, lo, hi, n]"] = out


def main() -> None:
	ts, tg, mb, mp = team_table()
	t, bat, pit = systems(ts)
	t = targets(t, tg, mp)
	score(t)
	br_checks(t, bat, pit)
	split_half(tg, mb, mp)
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "recheck.json").write_text(json.dumps(OUT, indent="\t") + "\n")
	print(json.dumps(OUT, indent=1))


if __name__ == "__main__":
	main()
