"""Context-neutral WAR and a context-neutral team target, built with the same machinery.

The owner's requirement: WAR must be directly comparable between any two players, so it
must take out the park and the schedule; and the team target must then be the record the
team would have had in a neutral park against a neutral schedule, using the SAME factors.

Park (already in the build): each game has a run park factor (three-season, regressed);
every batter is debited and every pitcher credited `PA x league runs per PA x (factor - 1)`
for the games he actually played in, so a real home/road split is used, not half and half.

Schedule (added here): each team-season has an offence rate (runs above average per PA)
and a run-prevention rate (per batter faced), both measured only in its games against
OTHER opponents than the one being adjusted. A batter gets `c_b x PA x (opponent's
run-prevention rate)` added; a pitcher gets `c_p x BF x (opponent's offence rate)` added.
The coefficients are not assumed to be 1: they are fitted on training seasons as the
slope of what players actually did on the opponent's rate (a noisy rate deserves less
than full weight). The adjustment is booked once, on the batter and on the pitcher,
never again on runners or fielders, and it sums to zero over the league.

Neutral team target: the team's BaseRuns runs scored and allowed in a set of games, with
exactly the same park and schedule terms taken out, then PythagenPat.

Tests: (1) comparability with no WAR as yardstick -- after adjustment a player's value
should not depend on the park or the opponent; (2) the other-half attribution test of
attribution.py, with and without the schedule adjustment, against the raw and the
neutral target.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

from assemble import DATA, RES, TRAIN_END, Baselines, build, team_table
from attribution import GRID, TEST, half_targets, project
from targets import components

RNG = np.random.default_rng(83)
BAT_COLS = ["bat_ctx_raa", "bat_lw_raa"]
PIT_COLS = ["ctx_base_raa", "lw_def_raa", "fip_def_raa", "re_def_raa"]
VERSIONS = {
	"fWAR design": ("war_pos_lw", "war_pit_fip"), "rWAR design": ("war_pos_lw", "war_pit_ra"),
	"ours: sequencing-neutral": ("war_pos_seq", "war_pit_seq"), "ours: context (RE24)": ("war_pos_ctx", "war_pit_ctx"),
}


def schedule_terms(b: Baselines) -> dict:
	"""Per game-row schedule adjustment (runs), and the fitted coefficients."""
	g = b.g.set_index("gid")
	out = {}
	for t in (b.bat, b.pit):
		home, vis = t.gid.map(g.hometeam), t.gid.map(g.visteam)
		t["opp"] = np.where(t.team == home, vis, home)
	bat, pit = b.bat, b.pit
	bat["off_val"] = bat.bat_ctx_raa + bat.br_raa
	pit["def_val"] = pit.ctx_base_raa + pit.pot_raa
	rates = {}
	for name, t, val, n in (("off", bat, "off_val", "pa"), ("def", pit, "def_val", "bf")):
		tot = t.groupby(["season", "team"])[[val, n]].sum()
		pair = t.groupby(["season", "team", "opp"])[[val, n]].sum()
		rates[name] = (tot, pair)

	def opp_rate(t: pd.DataFrame, kind: str, val: str, n: str) -> np.ndarray:
		"""The opponent's rate in its games against everyone except this team."""
		tot, pair = rates[kind]
		k_opp = pd.MultiIndex.from_arrays([t.season, t.opp])
		k_pair = pd.MultiIndex.from_arrays([t.season, t.opp, t.team])
		num = k_opp.map(tot[val]).to_numpy() - k_pair.map(pair[val]).fillna(0).to_numpy()
		den = k_opp.map(tot[n]).to_numpy() - k_pair.map(pair[n]).fillna(0).to_numpy()
		return num / den

	bat["x_sched"] = bat.pa * opp_rate(bat, "def", "def_val", "bf")
	pit["x_sched"] = pit.bf * opp_rate(pit, "off", "off_val", "pa")
	tr_b, tr_p = bat.season <= TRAIN_END, pit.season <= TRAIN_END
	slope = lambda x, y: float((x * y).sum() / (x * x).sum())
	out["slope of batters' value on the opponent's run-prevention rate, training (a perfect measure would give -1)"] = round(slope(bat.x_sched[tr_b], bat.off_val[tr_b]), 3)
	out["slope of pitchers' value on the opponent's offence rate, training"] = round(slope(pit.x_sched[tr_p], pit.def_val[tr_p]), 3)
	c_b = -slope(bat.x_sched[tr_b], bat.off_val[tr_b])
	c_p = -slope(pit.x_sched[tr_p], pit.def_val[tr_p])
	bat["sched"] = c_b * bat.x_sched
	pit["sched"] = c_p * pit.x_sched
	out["coefficients used"] = {"batters": round(c_b, 3), "pitchers": round(c_p, 3)}
	te_b, te_p = bat.season > TRAIN_END, pit.season > TRAIN_END
	out["held-out seasons: slope before adjustment"] = {"batters": round(slope(bat.x_sched[te_b], bat.off_val[te_b]), 3), "pitchers": round(slope(pit.x_sched[te_p], pit.def_val[te_p]), 3)}
	out["held-out seasons: slope after adjustment (0 = value no longer depends on the opponent)"] = {"batters": round(slope(bat.x_sched[te_b], (bat.off_val + bat.sched)[te_b]), 3), "pitchers": round(slope(pit.x_sched[te_p], (pit.def_val + pit.sched)[te_p]), 3)}
	out["size: sd of a player's season schedule adjustment, runs"] = {"hitters 400+ PA": round(float(bat.groupby(["season", "player"]).agg(s=("sched", "sum"), pa=("pa", "sum")).query("pa >= 400").s.std()), 2),
		"pitchers 400+ batters faced": round(float(pit.groupby(["season", "player"]).agg(s=("sched", "sum"), bf=("bf", "sum")).query("bf >= 400").s.std()), 2),
		"team-season total": round(float((bat.groupby(["season", "team"]).sched.sum() + pit.groupby(["season", "team"]).sched.sum()).std()), 2)}
	out["conservation: league-season sum of all schedule adjustments, largest absolute, runs"] = round(float((bat.groupby("season").sched.sum() + pit.groupby("season").sched.sum()).abs().max()), 2)
	return out


def toggle(b: Baselines, sign: int) -> None:
	for c in BAT_COLS:
		b.bat[c] += sign * b.bat.sched
	for c in PIT_COLS:
		b.pit[c] += sign * b.pit.sched


def park_check(b: Baselines) -> dict:
	"""Home against road, same player and season, held-out seasons: does the gap follow the park?"""
	bat = b.bat[(b.bat.season > TRAIN_END) & ~b.bat.isp].copy()
	rpa = bat.season.map(b.lg_rpa)
	bat["park"] = bat.pa * rpa * (bat.pf - 1)
	bat["raw"] = bat.bat_ctx_raa + bat.park
	bat["home"] = bat.team == bat.gid.str[:3]
	g = bat.groupby(["season", "team", "player", "home"])[["raw", "bat_ctx_raa", "park", "pa"]].sum().unstack("home").dropna()
	g = g[(g[("pa", True)] >= 150) & (g[("pa", False)] >= 150)]
	rate = lambda c: g[(c, True)] / g[("pa", True)] - g[(c, False)] / g[("pa", False)]
	x = rate("park")
	w = 1 / (1 / g[("pa", True)] + 1 / g[("pa", False)])
	sl = lambda y: float((w * (x - np.average(x, weights=w)) * (y - np.average(y, weights=w))).sum() / (w * (x - np.average(x, weights=w)) ** 2).sum())
	idx = [RNG.integers(0, len(g), len(g)) for _ in range(500)]
	ci = lambda y: [round(float(np.percentile([float((w.to_numpy()[i] * (x.to_numpy()[i] - np.average(x.to_numpy()[i], weights=w.to_numpy()[i])) * (y.to_numpy()[i] - np.average(y.to_numpy()[i], weights=w.to_numpy()[i]))).sum() / (w.to_numpy()[i] * (x.to_numpy()[i] - np.average(x.to_numpy()[i], weights=w.to_numpy()[i])) ** 2).sum()) for i in idx], q)), 2) for q in (2.5, 97.5)]
	raw, adj = rate("raw"), rate("bat_ctx_raa")
	return {"hitter-seasons (150+ PA home and road, 2015-2025)": int(len(g)),
		"slope of the home-minus-road gap in batting value on the park term, before park adjustment (1 = the park fully explains it)": [round(sl(raw), 2)] + ci(raw),
		"same slope after park adjustment (0 = no park left)": [round(sl(adj), 2)] + ci(adj),
		"mean home-minus-road gap, runs per 600 PA, before / after (home advantage itself is not removed)": [round(float(np.average(raw, weights=w) * 600), 2), round(float(np.average(adj, weights=w) * 600), 2)]}


def neutral_targets(b: Baselines, comp: pd.DataFrame, gids: set[str]) -> pd.DataFrame:
	"""Raw and neutral BaseRuns expected wins per 162 for a set of games. The neutral one removes
	the same park and schedule terms the players' WAR removes."""
	t = half_targets(b, comp, gids)
	g = b.g[b.g.gid.isin(gids)]
	c = comp[comp.gid.isin(gids)]
	from targets import baseruns
	cols = ["ab", "h", "tb", "hr", "walk", "hbp"]
	off, dfn = c.groupby(["season", "batteam"])[cols].sum(), c.groupby(["season", "pitteam"])[cols].sum()
	h = pd.DataFrame({"season": g.season, "team": g.hometeam, "g": 1, "rs": g.hruns, "ra": g.vruns})
	v = pd.DataFrame({"season": g.season, "team": g.visteam, "g": 1, "rs": g.vruns, "ra": g.hruns})
	tt = pd.concat([h, v]).groupby(["season", "team"]).sum()
	rs, ra = baseruns(off).reindex(tt.index), baseruns(dfn).reindex(tt.index)
	scale = tt.rs.groupby("season").transform("sum") / rs.groupby("season").transform("sum")
	rs, ra = rs * scale, ra * scale
	bb, pp = b.bat[b.bat.gid.isin(gids)], b.pit[b.pit.gid.isin(gids)]
	park_b = (bb.pa * bb.season.map(b.lg_rpa) * (bb.pf - 1)).groupby([bb.season, bb.team]).sum().reindex(tt.index)
	park_p = (pp.bf * pp.season.map(b.lg_rpa) * (pp.pf - 1)).groupby([pp.season, pp.team]).sum().reindex(tt.index)
	sb = bb.groupby(["season", "team"]).sched.sum().reindex(tt.index)
	sp = pp.groupby(["season", "team"]).sched.sum().reindex(tt.index)
	n_rs, n_ra = rs - park_b + sb, ra - park_p - sp
	x = ((n_rs + n_ra) / tt.g) ** 0.287
	t["bsr_neutral"] = 162 * n_rs ** x / (n_rs ** x + n_ra ** x)
	p_rs, p_ra = rs - park_b, ra - park_p
	x = ((p_rs + p_ra) / tt.g) ** 0.287
	t["bsr_park_only"] = 162 * p_rs ** x / (p_rs ** x + p_ra ** x)
	return t


def split_test(b: Baselines, n_splits: int) -> None:
	comp = components(range(1998, 2026))
	games = b.g[["season", "gid"]]
	rows = []
	for r in range(n_splits):
		pick = games.groupby("season").gid.transform(lambda s: RNG.permutation(len(s)) % 2).to_numpy()
		halves = [set(games.gid[pick == 0]), set(games.gid[pick == 1])]
		plain = [build(b, h) for h in halves]
		toggle(b, +1)
		adj = [build(b, h) for h in halves]
		toggle(b, -1)
		tg = [neutral_targets(b, comp, h) for h in halves]
		for d in (0, 1):
			t = tg[1 - d]
			pt_b = plain[1 - d][["season", "team", "player", "pa", "outs"]]
			frame = t[["bsr", "bsr_neutral", "bsr_park_only", "real"]].copy()
			sc = 162 / t.g
			for tag, src in (("no schedule adjustment", plain[d]), ("schedule-adjusted", adj[d])):
				for name, (wp, wq) in VERSIONS.items():
					for k in GRID:
						frame[f"{name}, {tag}|pos|{k}"] = project(src, pt_b, wp, "pa", k).reindex(t.index) * sc
						frame[f"{name}, {tag}|pit|{k}"] = project(src, pt_b, wq, "outs", k).reindex(t.index) * sc
			frame["split"], frame["dir"] = r, d
			rows.append(frame.reset_index())
		print("split", r, flush=True)
	pd.concat(rows, ignore_index=True).to_parquet(DATA / "adjust_splits.parquet", index=False)


def score() -> None:
	f = pd.read_parquet(DATA / "adjust_splits.parquet")
	names = sorted({c.split("|")[0] for c in f.columns if "|" in c})
	train, test = (f.season <= TRAIN_END).to_numpy(), f.season.isin(TEST).to_numpy()
	rows = []
	for target, label in (("bsr", "raw BaseRuns expected wins, other half"), ("bsr_park_only", "park-neutral only"), ("bsr_neutral", "NEUTRAL (park and schedule removed), other half")):
		y = f[target].to_numpy()
		e = {}
		for n in names:
			best = [max((np.corrcoef(f[f"{n}|{part}|{k}"][train], y[train])[0, 1], k) for k in GRID)[1] for part in ("pos", "pit")]
			X = np.column_stack([np.ones(len(f)), f[f"{n}|pos|{best[0]}"], f[f"{n}|pit|{best[1]}"]])
			beta, *_ = np.linalg.lstsq(X[train], y[train], rcond=None)
			e[n] = (X @ beta - y) ** 2
		e = pd.DataFrame(e)[test].assign(season=f.season[test].to_numpy(), team=f.team[test].to_numpy()).groupby(["season", "team"]).mean()
		arr = e.to_numpy()
		idx = RNG.integers(0, len(arr), (2000, len(arr)))
		bs = pd.DataFrame(np.sqrt(arr[idx].mean(axis=1)), columns=e.columns)
		pt = np.sqrt(e.mean())
		for n in names:
			base, tag = n.rsplit(", ", 1)
			row = {"target": label, "version": base, "schedule": tag, "rmse": round(float(pt[n]), 2)}
			if tag == "schedule-adjusted":
				other = f"{base}, no schedule adjustment"
				dd = bs[n] - bs[other]
				row["adjusted_minus_unadjusted"] = f"{pt[n] - pt[other]:+.2f} ({np.percentile(dd, 2.5):+.2f}, {np.percentile(dd, 97.5):+.2f})"
			for ref in ("fWAR design", "rWAR design"):
				o = f"{ref}, {tag}"
				dd = bs[n] - bs[o]
				row[f"vs_{ref.split()[0]}_design_same_adjustment"] = f"{pt[n] - pt[o]:+.2f} ({np.percentile(dd, 2.5):+.2f}, {np.percentile(dd, 97.5):+.2f})"
			rows.append(row)
	tab = pd.DataFrame(rows)
	tab["team_seasons"] = len(arr)
	tab.to_csv(RES / "n2_neutral_split_test.csv", index=False)
	pd.set_option("display.width", 250)
	print(tab.to_string())


def aggregate(b: Baselines) -> dict:
	"""How much do the adjustments move the pooled real-wins calibration (full seasons)?"""
	teams = team_table(b).set_index(["season", "team"])
	y = teams.w * 162 / teams.g
	res = {}
	for tag in ("no schedule adjustment", "schedule-adjusted"):
		if tag == "schedule-adjusted":
			toggle(b, +1)
		ps = build(b)
		if tag == "schedule-adjusted":
			toggle(b, -1)
		p = (((0.5 - 1000 / 4860) * teams.g + ps.groupby(["season", "team"]).war_seq.sum().reindex(teams.index)) * 162 / teams.g)
		m = teams.index.get_level_values("season").isin([s for s in TEST if s <= 2023])
		res[tag] = {"slope of real wins on predicted, 2015-2023": round(float(np.polyfit(p[m], y[m], 1)[0]), 3), "sd of predicted": round(float(p[m].std()), 2)}
	return res


if __name__ == "__main__":
	base = Baselines()
	out = {"schedule": schedule_terms(base)}
	what = sys.argv[1] if len(sys.argv) > 1 else "all"
	if what in ("all", "checks"):
		out["park"] = park_check(base)
		out["aggregate real wins, ours sequencing-neutral"] = aggregate(base)
		(RES / "n1_neutral_adjustments.json").write_text(json.dumps(out, indent="\t") + "\n")
		print(json.dumps(out, indent=1))
	if what in ("all", "split"):
		split_test(base, int(sys.argv[2]) if len(sys.argv) > 2 else 4)
	if what in ("all", "split", "score"):
		score()
