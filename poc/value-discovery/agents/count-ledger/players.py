"""Count ledger, step 2: player stats, reliability, carry-over and mover tests.

Run from the worktree root:  python3 poc/value-discovery/agents/count-ledger/players.py
Reads scratch/pa_<year>.parquet (build.py). Writes results/*.csv and prints a log.

All run values are from the batter's side (positive = good for the offence). A pitcher's
value is the negative. Fit era = seasons to 2014, test era = 2015-2025 without 2020.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path("poc/value-discovery/agents/count-ledger")
SCR, RES = HERE / "scratch", HERE / "results"
RNG = np.random.default_rng(20261130)
NBOOT = 400
COMP = ["total", "battle", "last", "first", "mid", "called", "swung", "two", "last2", "last01"]
COLS = ["season", "gid", "date", "batter", "pitcher", "batteam", "pitteam", "bat_f", "ok", "total", "battle", "last", "first",
		"called", "swung", "two", "np", "n2", "n2f", "n2sw", "c_last", "fp_strike", "fp_swing", "fp_end", "last_swung", "last_called", "ev0", "lw"]


def load_year(f) -> pd.DataFrame:
	d = pd.read_parquet(f, columns=COLS)
	d = d[d.ok].reset_index(drop=True)
	# pieces of the "where value is made" profile; they sum to total
	one = d.np == 1
	d["fp_val"] = np.where(one, d["last"], d["first"])  # run swing of pitch 1 whatever it was
	d["first"] = np.where(one, 0.0, d["first"])  # a one-pitch PA is all "last pitch"
	d["mid"] = d.battle - d["first"]
	two_last = (d.c_last % 3) == 2
	d["last2"] = np.where(two_last, d["last"], 0.0)  # last pitch thrown with two strikes
	d["last01"] = np.where(two_last, 0.0, d["last"])  # last pitch thrown before two strikes
	d["gkey"] = d.date.astype(np.int64) * 10 + d.gid.str[-1].astype(int)
	for c in ("fp_strike", "fp_swing", "last_swung"):
		d[c] = d[c].astype(bool)
	return d


def player_halves(d: pd.DataFrame, who: str, extra: dict | None = None) -> pd.DataFrame:
	"""Per player-season sums, with each player's own games numbered and split odd/even."""
	gno = d.groupby(["season", who]).gkey.rank(method="dense").astype(int)
	h = (gno % 2).to_numpy()
	agg = {c: (c, "sum") for c in COMP}
	agg["pa"] = ("total", "size")
	agg.update(extra or {})
	out = []
	for tag, m in (("a", h == 1), ("b", h == 0), ("", np.ones(len(d), bool))):
		g = d[m].groupby(["season", who]).agg(**agg)
		g.columns = [c + tag for c in g.columns]
		out.append(g)
	r = pd.concat(out, axis=1).fillna(0).reset_index().rename(columns={who: "player"})
	team = d.groupby(["season", who])[("batteam" if who == "batter" else "pitteam")].agg(["nunique", "first"]).reset_index()
	team.columns = ["season", "player", "nteam", "team"]
	return r.merge(team, on=["season", "player"])


def boot_r(x, y, cl):
	"""Pearson r with a player-cluster bootstrap 95% interval."""
	x, y = np.asarray(x, float), np.asarray(y, float)
	r = np.corrcoef(x, y)[0, 1]
	ids, inv = np.unique(cl, return_inverse=True)
	members = [np.flatnonzero(inv == i) for i in range(len(ids))]
	rs = []
	for _ in range(NBOOT):
		pick = RNG.integers(0, len(ids), len(ids))
		ix = np.concatenate([members[i] for i in pick])
		rs.append(np.corrcoef(x[ix], y[ix])[0, 1])
	lo, hi = np.percentile(rs, [2.5, 97.5])
	return r, lo, hi, len(x)


def era(s):
	return np.where(s <= 2014, "fit", "test")


def reliability(ps: pd.DataFrame, role: str, minhalf: int, minyr: int, stats: dict) -> list[dict]:
	"""stats: name -> (numerator column, denominator column)."""
	rows = []
	ps = ps[ps.season != 2020]
	nxt = ps.copy()
	nxt["season"] -= 1
	pair = ps.merge(nxt, on=["season", "player"], suffixes=("", "_n"))
	pair = pair[(pair.season != 2019)]  # 2019 -> 2020 pair does not exist; 2019 -> 2021 is not adjacent
	pair["mover"] = (pair.nteam == 1) & (pair.nteam_n == 1) & (pair.team != pair.team_n)
	pair["stayer"] = (pair.nteam == 1) & (pair.nteam_n == 1) & (pair.team == pair.team_n)
	for name, (num, den) in stats.items():
		for e in ("fit", "test"):
			h = ps[(era(ps.season) == e) & (ps[den + "a"] >= minhalf) & (ps[den + "b"] >= minhalf)]
			r, lo, hi, n = boot_r(h[num + "a"] / h[den + "a"], h[num + "b"] / h[den + "b"], h.player)
			rows.append(dict(role=role, stat=name, era=e, kind="split-half", r=r, lo=lo, hi=hi, n=n))
			p = pair[(era(pair.season + 1) == e) & (pair[den] >= minyr) & (pair[den + "_n"] >= minyr)]
			for kind, q in (("year-to-year", p), ("y2y movers", p[p.mover]), ("y2y stayers", p[p.stayer])):
				r, lo, hi, n = boot_r(q[num] / q[den], q[num + "_n"] / q[den + "_n"], q.player)
				rows.append(dict(role=role, stat=name, era=e, kind=kind, r=r, lo=lo, hi=hi, n=n))
	return rows


def carry(ps: pd.DataFrame, role: str, minyr: int) -> list[dict]:
	"""Does splitting the PA value help predict next year's whole value per PA?
	Models fitted by least squares on pairs ending <= 2014, scored on pairs starting >= 2015."""
	ps = ps[ps.season != 2020]
	nxt = ps.copy()
	nxt["season"] -= 1
	p = ps.merge(nxt, on=["season", "player"], suffixes=("", "_n"))
	p = p[(p.pa >= minyr) & (p.pa_n >= minyr) & (p.season != 2019)].reset_index(drop=True)
	for c in COMP:
		p["r_" + c] = p[c] / p.pa
	y = (p.total_n / p.pa_n).to_numpy()
	fit = (p.season + 1 <= 2014).to_numpy()
	test = (p.season >= 2015).to_numpy()
	mover = ((p.nteam == 1) & (p.nteam_n == 1) & (p.team != p.team_n)).to_numpy()
	models = {"whole": ["r_total"], "battle+last": ["r_battle", "r_last"], "called+swung": ["r_called", "r_swung"],
			  "first+mid+last": ["r_first", "r_mid", "r_last"]}
	pred, coefs = {}, {}
	for m, cols in models.items():
		X = np.column_stack([np.ones(len(p))] + [p[c].to_numpy() for c in cols])
		b = np.linalg.lstsq(X[fit], y[fit], rcond=None)[0]
		pred[m] = X @ b
		coefs[m] = b
	rows = []
	ids, inv = np.unique(p.player[test], return_inverse=True)
	for grp, mask in (("all", test), ("movers", test & mover)):
		ids, inv = np.unique(p.player[mask].to_numpy(), return_inverse=True)
		members = [np.flatnonzero(inv == i) for i in range(len(ids))]
		yy = y[mask]
		base = np.sqrt(np.mean((yy - pred["whole"][mask]) ** 2))
		for m in models:
			e = pred[m][mask]
			rmse = np.sqrt(np.mean((yy - e) ** 2))
			diffs = []
			for _ in range(NBOOT):
				ix = np.concatenate([members[i] for i in RNG.integers(0, len(ids), len(ids))])
				diffs.append(np.sqrt(np.mean((yy[ix] - e[ix]) ** 2)) - np.sqrt(np.mean((yy[ix] - pred["whole"][mask][ix]) ** 2)))
			lo, hi = np.percentile(diffs, [2.5, 97.5])
			rows.append(dict(role=role, group=grp, model=m, n=int(mask.sum()), rmse_per600=rmse * 600, r=np.corrcoef(yy, e)[0, 1],
							 d_rmse_per600=(rmse - base) * 600, lo=lo * 600, hi=hi * 600,
							 coefs=" ".join(f"{v:.3f}" for v in coefs[m][1:])))
	return rows


def main():
	extra = {"n2": ("n2", "sum"), "n2f": ("n2f", "sum"), "n2sw": ("n2sw", "sum"), "npit": ("np", "sum"),
			 "fps": ("fp_strike", "sum"), "fpsw": ("fp_swing", "sum"), "fpv": ("fp_val", "sum"),
			 "pa2": ("n2", lambda s: (s > 0).sum())}
	stats = {c: (c, "pa") for c in COMP}
	stats.update({"pitches per PA": ("npit", "pa"), "first-pitch strike rate": ("fps", "pa"), "first-pitch swing rate": ("fpsw", "pa"),
				  "first-pitch run value": ("fpv", "pa"), "two-strike fouls per two-strike swing": ("n2f", "n2sw"),
				  "two-strike runs per two-strike PA": ("two", "pa2")})
	parts = {"batter": [], "pitcher": []}
	facts = []
	for f in sorted(SCR.glob("pa_*.parquet")):
		d = load_year(f)
		if len(d) == 0:
			continue
		for who in parts:
			parts[who].append(player_halves(d, who, extra))
		v = d[["total", "battle", "last"]].var()
		end2 = d.last_swung & (d.c_last % 3 == 2)
		facts.append(dict(season=int(d.season.iloc[0]), n=len(d), var_total=v.total, var_battle=v.battle, var_last=v["last"],
						  sw_val=d[d.fp_swing].total.mean(), take_val=d[~d.fp_swing].total.mean(), sw_share=d.fp_swing.mean(),
						  fps_val=d[d.fp_strike].total.mean(), fpb_val=d[~d.fp_strike].total.mean(), fps_share=d.fp_strike.mean(),
						  n2f_pa=d.n2f.mean(), reach2=(d.n2 > 0).mean(), end2_val=d[end2]["last"].mean(), pit_pa=d.np.mean()))
		del d
	facts = pd.DataFrame(facts)
	facts.round(5).to_csv(RES / "league_facts.csv", index=False)
	pd.set_option("display.width", 250, "display.max_rows", 500)
	print("PAs with a usable ledger:", facts.n.sum(), "seasons", facts.season.min(), facts.season.max())
	print("share of PA-value variance: battle %.4f, last %.4f, overlap %.4f" % (
		(facts.var_battle / facts.var_total).mean(), (facts.var_last / facts.var_total).mean(), 1 - ((facts.var_battle + facts.var_last) / facts.var_total).mean()))
	print("league SD per PA: total %.3f battle %.3f last %.3f" % ((facts.var_total ** .5).mean(), (facts.var_battle ** .5).mean(), (facts.var_last ** .5).mean()))
	facts["era"] = np.where(facts.season <= 2014, "fit", "test")
	print(facts[facts.season != 2020].groupby("era")[["sw_val", "take_val", "sw_share", "fps_val", "fpb_val", "fps_share", "n2f_pa", "reach2", "end2_val", "pit_pa"]].mean().round(4).T.to_string())
	rel, car, boards = [], [], {}
	for role, (mh, my) in (("batter", (150, 300)), ("pitcher", (150, 300))):
		ps = pd.concat(parts[role], ignore_index=True)
		rel += reliability(ps, role, mh, my, stats)
		car += carry(ps, role, my)
		boards[role] = ps
	rel = pd.DataFrame(rel).round(3)
	rel.to_csv(RES / "reliability.csv", index=False)
	car = pd.DataFrame(car).round(3)
	car.to_csv(RES / "carryover.csv", index=False)
	w = rel.pivot_table(index=["role", "stat"], columns=["era", "kind"], values="r", sort=False)
	print(w.round(2).to_string())
	print(rel[rel.stat.isin(["total", "battle", "last"])].to_string())
	print(car.to_string())

	# does the foul rate buy anything? player-level relation in the test era
	for role in ("batter",):
		ps = boards[role]
		q = ps[(ps.pa >= 300) & (ps.season >= 2015) & (ps.season != 2020)]
		fr = q.n2f / q.n2sw
		print("batters test era, n=%d: r(two-strike foul rate, two-strike runs per two-strike PA)=%.3f ; with total/PA=%.3f ; with pitches/PA=%.3f" % (
			len(q), np.corrcoef(fr, q.two / q.pa2)[0, 1], np.corrcoef(fr, q.total / q.pa)[0, 1], np.corrcoef(fr, q.npit / q.pa)[0, 1]))
		q2 = ps[(ps.pa >= 300) & (ps.season >= 2015) & (ps.season != 2020)]
		print("batter pitches/PA: mean %.3f sd %.3f p95 %.3f max %.3f" % ((q2.npit / q2.pa).mean(), (q2.npit / q2.pa).std(),
			(q2.npit / q2.pa).quantile(.95), (q2.npit / q2.pa).max()))

	# leaderboards of our own stat, 2025
	for role, sign, minpa in (("batter", 1, 400), ("pitcher", -1, 400)):
		ps = boards[role]
		q = ps[(ps.season == 2025) & (ps.pa >= minpa)].copy()
		yr = ps[ps.season == 2025]
		for c in COMP:  # relative to the league-average PA that season (pieces other than total do not average zero)
			q[c] = sign * (q[c] - q.pa * yr[c].sum() / yr.pa.sum())
		q["pit_pa"] = q.npit / q.pa
		keep = ["player", "team", "pa", "total", "battle", "last", "first", "mid", "last01", "last2", "called", "swung", "pit_pa"]
		for c in ("battle", "last"):
			b = pd.concat([q.nlargest(10, c), q.nsmallest(10, c).iloc[::-1]])[keep].round(1)
			b.to_csv(RES / f"leaders_2025_{role}_{c}.csv", index=False)
			print(f"\n2025 {role}s, {c} runs (positive = good for that player), top and bottom 10")
			print(b.to_string(index=False))


if __name__ == "__main__":
	main()
