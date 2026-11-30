"""leverage-weight, adversary: an independent re-derivation of the W1 / W2 team grade from the raw plays.

Freshly written; it shares no code with ledger.py / parts.py / variants.py and does not read v2.1's rows.
It builds every team-season's offence-minus-defence run credit play by play:
  offence credit of a play = season linear weight of its event - league mean per PA
                             + (run-expectancy change - mean change for that event in that base-out state)
                             (non-plate-appearance plays: their whole run-expectancy change)
  the fielding team is charged exactly the negative, so every play nets to zero across the two teams
  a park term per plate appearance (home/road run ratio, this season, regressed halfway) is removed
(no schedule term). Weighted versions multiply both sides of each play by the same pre-play weight, so
per-play conservation is exact by construction. Wins = runs / PythagenPat runs per win, 81 + wins x 162/g.
It then grades its own unweighted, W1 (linear fade past .90, the main analysis' selection) and W2 (k=0.75,
also k=1) versions on the held-out seasons against the same three targets, with the same top/bottom tenth
tilt, and compares the CHANGES (variant minus unweighted) with the main pipeline's.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/leverage-weight/adversary.py
Writes results/adversary.json.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
EVD = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events")
sys.path.insert(0, str(HERE.parent / "target-principles"))
import ladder as tp  # noqa: E402  (the shared yardstick only)

ALT = {"ANA", "BAL", "BOS", "CHA", "CLE", "DET", "KCA", "MIN", "NYA", "OAK", "SEA", "TBA", "TEX", "TOR", "ATH"}
rng = np.random.default_rng(7)


def team_credit(y: int) -> pd.DataFrame:
	cols = ["gid", "batteam", "pitteam", "pa", "ev0", "s_pre", "dre", "we_pre_bat", "li", "runs"]
	d = pd.read_parquet(EVD / f"{y}.parquet", columns=cols)
	pa = d.pa.to_numpy() == 1
	lwt = d[pa].groupby("ev0").dre.mean()
	exp_state = d[pa].groupby(["ev0", "s_pre"]).dre.mean()
	lw = np.where(pa, d.ev0.map(lwt).to_numpy(), 0.0)
	es = np.where(pa, pd.MultiIndex.from_arrays([d.ev0, d.s_pre]).map(exp_state).to_numpy(), 0.0)
	credit = np.where(pa, lw + (d.dre.to_numpy() - es), d.dre.to_numpy())
	credit = credit - pa * (credit.sum() / pa.sum())  # centred per plate appearance
	# park: home/road runs per PA ratio for this season, regressed halfway, applied per PA in the park
	home = d.gid.str[:3].to_numpy()
	runs_pa = pd.DataFrame({"h": home, "home_side": d.batteam.to_numpy() == home, "r": d.runs.to_numpy(), "pa": pa.astype(float)})
	hr = runs_pa.groupby("h")[["r", "pa"]].sum()
	team_road = pd.concat([pd.DataFrame({"t": d.batteam, "r": d.runs, "pa": pa.astype(float), "inpark": d.batteam.to_numpy() == home}), pd.DataFrame({"t": d.pitteam, "r": d.runs, "pa": pa.astype(float), "inpark": d.pitteam.to_numpy() == home})])
	road = team_road[~team_road.inpark].groupby("t")[["r", "pa"]].sum()
	pfac = ((hr.r / hr.pa) / (road.r / road.pa).reindex(hr.index)).fillna(1.0)
	pfac = 1 + 0.5 * (pfac - 1)
	lg_rpa = d.runs.sum() / pa.sum()
	park = pa * lg_rpa * (pd.Series(home).map(pfac).fillna(1.0).to_numpy() - 1)
	off = credit - park
	dd = np.maximum(d.we_pre_bat.to_numpy(), 1 - d.we_pre_bat.to_numpy())
	lg = np.where(pd.Series(home).isin(ALT) | ((pd.Series(home) == "HOU") & (y >= 2013)), "AL", "NL")
	w = {"unweighted": np.ones(len(d)), "W1 linear 90": np.clip(1 - (dd - 0.9) / 0.1, 0, 1), "W2 k=1": d.li.to_numpy().astype(float)}
	for k, v in list(w.items()):
		m = pd.Series(v[pa]).groupby(lg[pa]).mean()
		w[k] = v / pd.Series(lg).map(m).to_numpy()
	w["W2 k=0.75"] = 0.25 + 0.75 * w["W2 k=1"]
	out = {}
	for k, v in w.items():
		o = pd.Series(v * off).groupby(d.batteam.to_numpy()).sum()
		df = pd.Series(v * off).groupby(d.pitteam.to_numpy()).sum()
		out[k] = o.sub(df, fill_value=0.0)
	t = pd.DataFrame(out)
	t["season"] = y
	gi = d.drop_duplicates("gid")
	games = pd.concat([gi.batteam, gi.pitteam]).value_counts()
	t["g"] = t.index.map(games)
	rpg = d.runs.sum() / d.gid.nunique()  # both teams, per game
	t["rpw"] = 2 * rpg / rpg ** 0.287
	return t.rename_axis("team").reset_index()


def tenth(p: np.ndarray, r: np.ndarray) -> tuple[float, float]:
	o = np.argsort(p)
	b = np.array_split(o, 10)
	return float(p[b[-1]].mean() - r[b[-1]].mean()), float(p[b[0]].mean() - r[b[0]].mean())


def main() -> None:
	tt = pd.concat([team_credit(y) for y in range(1998, 2026)], ignore_index=True).set_index(["season", "team"])
	tg = pd.read_parquet(HERE.parent / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), ["season", "team"])[["g", "real", "N0", "N2x"]]
	tt = tt.reindex(T.index)
	s = T.index.get_level_values("season")
	test = np.flatnonzero((s >= 2015) & (s != 2020))
	sysn = ["unweighted", "W1 linear 90", "W2 k=0.75", "W2 k=1"]
	pred = {n: (81 + tt[n] / tt.rpw * 162 / tt.g).to_numpy() for n in sysn}
	res = {"team-seasons held out": int(len(test)), "conservation: largest |league-season sum of team credit| (runs)": round(float(tt.groupby(level=0)[sysn].sum().abs().max().max()), 6)}
	for n in sysn:
		p = pred[n][test]
		r = {t: round(float(np.sqrt(np.mean((p - T[t].to_numpy()[test]) ** 2))), 3) for t in ("N2x", "N0", "real")}
		x, yv = p - 81, T.real.to_numpy()[test] - 81
		r["slope"] = round(float((x * yv).sum() / (x * x).sum()), 3)
		r["top tenth over"], r["bottom tenth over"] = (round(v, 2) for v in tenth(p, T.real.to_numpy()[test]))
		res[n] = r
	# changes vs unweighted, with paired bootstrap
	ch = {}
	for n in sysn[1:]:
		a, b = pred[n][test], pred["unweighted"][test]
		row = {}
		for t in ("N2x", "N0", "real"):
			tv = T[t].to_numpy()[test]
			f = lambda i: np.sqrt(np.mean((a[i] - tv[i]) ** 2)) - np.sqrt(np.mean((b[i] - tv[i]) ** 2))
			bs = [f(rng.integers(0, len(a), len(a))) for _ in range(1000)]
			row[t] = [round(float(f(np.arange(len(a)))), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]
		rr = T.real.to_numpy()[test]
		dt = np.subtract(tenth(a, rr), tenth(b, rr))
		row["top tenth change"], row["bottom tenth change"] = round(float(dt[0]), 2), round(float(dt[1]), 2)
		ch[n] = row
	res["change vs own unweighted version [diff, 2.5%, 97.5%]"] = ch
	# the main pipeline's numbers for the same changes, for comparison
	gt = pd.read_csv(HERE / "results" / "grade_table.csv")
	gt = gt[gt.seasons == "2015-2025 ex 2020"].set_index("system")
	main_ch = {}
	for n in ("W1 linear 90", "W2 k=0.75", "W2 k=1.0"):
		if n in gt.index:
			main_ch[n] = {t: round(float(gt.loc[n, f"rmse_{t}"] - gt.loc["v2.1", f"rmse_{t}"]), 3) for t in ("N2x", "N0", "real")}
			main_ch[n]["top tenth change"] = round(float(gt.loc[n, "top_tenth_over"] - gt.loc["v2.1", "top_tenth_over"]), 2)
			main_ch[n]["bottom tenth change"] = round(float(gt.loc[n, "bottom_tenth_over"] - gt.loc["v2.1", "bottom_tenth_over"]), 2)
	res["main pipeline: change vs v2.1"] = main_ch
	(HERE / "results" / "adversary.json").write_text(json.dumps(res, indent="\t") + "\n")
	print(json.dumps(res, indent=1))


if __name__ == "__main__":
	main()
