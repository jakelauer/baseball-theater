"""leverage-weight, stage 4: full-season, per-stint team grade of every variant (grade21's harness).

Predicted wins per 162 = a .2942 team + the WAR earned in that team's games (stint rows). Targets from
target-principles: N2x (neutral BaseRuns+), N0 (neutral PythagenPat on real runs), actual wins. Typical miss
(RMSE), slope of actual on predicted (95% bootstrap), slope by era, the top and bottom tenth of each
system's own prediction (mean predicted minus actual, 95% bootstrap), paired RMSE differences against v2.1
(2,000 draws), and the game-margin split of the residual (by-quality's T1): wins by 5+ and losses by 5+.
Held out: 2015-2025 without 2020 (300 team-seasons). Fit: 1998-2014 (510).

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/leverage-weight/grade.py
Writes results/grade_table.csv, results/grade.json, results/margin_split.csv.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402

sys.path.insert(0, str(C.AG / "war-v21"))
sys.path.insert(0, str(C.AG / "target-principles"))
import grade21 as g21  # noqa: E402  (rmse, slope0, paired: imported unchanged)
import ladder as tp  # noqa: E402
from v21 import v2  # noqa: E402

RNG = np.random.default_rng(20261130)
TARGETS = ["N2x", "N0", "real"]


def tenth_gaps(p: np.ndarray, r: np.ndarray) -> tuple[float, float]:
	o = np.argsort(p)
	b = np.array_split(o, 10)
	return float(p[b[-1]].mean() - r[b[-1]].mean()), float(p[b[0]].mean() - r[b[0]].mean())


def score(p: np.ndarray, T: pd.DataFrame, idx: np.ndarray) -> dict:
	p = p[idx]
	out = {"n": int(len(p))}
	for t in TARGETS:
		out["rmse_" + t] = g21.rmse(p - T[t].to_numpy()[idx])
	real = T.real.to_numpy()[idx]
	out["slope"] = g21.slope0(p, real)
	draws = [RNG.integers(0, len(p), len(p)) for _ in range(1000)]
	bs = np.array([g21.slope0(p[i], real[i]) for i in draws])
	out["slope_lo"], out["slope_hi"] = float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))
	top, bot = tenth_gaps(p, real)
	tb = np.array([tenth_gaps(p[i], real[i]) for i in draws])
	out["top_tenth_over"], out["top_lo"], out["top_hi"] = top, float(np.percentile(tb[:, 0], 2.5)), float(np.percentile(tb[:, 0], 97.5))
	out["bottom_tenth_over"], out["bot_lo"], out["bot_hi"] = bot, float(np.percentile(tb[:, 1], 2.5)), float(np.percentile(tb[:, 1], 97.5))
	out["sd_pred"] = float(p.std())
	return out


def main() -> None:
	tg = pd.read_parquet(C.AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), ["season", "team"])[["g", "real", "N0", "N2x", "N2"]]
	del tg
	st = pd.read_parquet(C.SCR / "stint.parquet")
	names = [c for c in st.columns if c not in ("season", "team", "player")]
	tw = st.groupby(["season", "team"])[names].sum()
	preds = {n: ((0.5 - v2.REP_WINPCT) * 162 + tw[n] * 162 / T.g.reindex(tw.index)).reindex(T.index) for n in names}
	season = T.index.get_level_values("season")
	test = np.flatnonzero((season >= 2015) & (season != 2020))
	fit = np.flatnonzero(season <= C.FIT_END)
	rows = []
	for n in names:
		for lab, idx in (("2015-2025 ex 2020", test), ("1998-2014", fit)):
			rows.append({"system": n, "seasons": lab, **score(preds[n].to_numpy(), T, idx)})
	tab = pd.DataFrame(rows)
	C.RES.mkdir(exist_ok=True)
	tab.round(4).to_csv(C.RES / "grade_table.csv", index=False)
	pd.set_option("display.width", 250)
	print(tab[["system", "seasons", "rmse_N2x", "rmse_N0", "rmse_real", "slope", "top_tenth_over", "bottom_tenth_over", "sd_pred"]].round(3).to_string(index=False))
	js = {"paired RMSE difference vs v2.1 [diff, 2.5%, 97.5%] (negative = variant closer)": {}}
	pdd = js["paired RMSE difference vs v2.1 [diff, 2.5%, 97.5%] (negative = variant closer)"]
	for n in names[1:]:
		for lab, idx in (("2015-2025 ex 2020", test), ("1998-2014", fit)):
			for t in TARGETS:
				pdd[f"{n} | {lab} | {t}"] = g21.paired(preds[n], preds["v2.1"], T, idx, t)
	# paired top/bottom-tenth change vs v2.1, held out (tenths of each system's own prediction)
	tilt = {}
	real = T.real.to_numpy()
	for n in names[1:]:
		a, b = preds[n].to_numpy()[test], preds["v2.1"].to_numpy()[test]
		r = real[test]
		d = np.array([np.subtract(tenth_gaps(a[i], r[i]), tenth_gaps(b[i], r[i])) for i in (RNG.integers(0, len(a), len(a)) for _ in range(1000))])
		dd = np.subtract(tenth_gaps(a, r), tenth_gaps(b, r))
		tilt[n] = {"top tenth over-credit change": [round(float(dd[0]), 2), round(float(np.percentile(d[:, 0], 2.5)), 2), round(float(np.percentile(d[:, 0], 97.5)), 2)],
			"bottom tenth over-credit change": [round(float(dd[1]), 2), round(float(np.percentile(d[:, 1], 2.5)), 2), round(float(np.percentile(d[:, 1], 97.5)), 2)]}
	js["held-out tenth tilt change vs v2.1 [diff, 2.5%, 97.5%] (pred - actual; toward 0 is better)"] = tilt
	per = {}
	for lab, m in (("1998-2005", season <= 2005), ("2006-2014", (season >= 2006) & (season <= 2014)), ("2015-2019", (season >= 2015) & (season <= 2019)), ("2021-2025", season >= 2021)):
		i = np.flatnonzero(m)
		per[lab] = {n: round(g21.slope0(preds[n].to_numpy()[i], real[i]), 3) for n in names}
	js["slope of actual wins on predicted, by era"] = per
	js["team-season SD of predicted wins relative to v2.1, held out"] = {n: round(float(preds[n].to_numpy()[test].std() / preds["v2.1"].to_numpy()[test].std()), 3) for n in names}

	# ---- game-margin split (by-quality T1): residual per team-season by final margin, top / middle / bottom tenth
	gw = pd.read_parquet(C.SCR / "team_game.parquet")
	r2 = pd.read_parquet(C.AG / "r2-drift" / "scratch" / "team_game.parquet", columns=["gid", "team", "rs", "ra", "win"])
	gw = gw.merge(r2, on=["gid", "team"], how="left")
	assert gw.win.notna().all()
	gw = gw[(gw.season != 2020)]
	gw["era"] = np.where(gw.season <= 2014, "1998-2014", "2015-2025")
	gw["margin"] = gw.rs - gw.ra
	gw["bucket"] = np.where(gw.margin >= 5, "won by 5+", np.where(gw.margin > 0, "won by 1-4", np.where(gw.margin > -5, "lost by 1-4", "lost by 5+")))
	ms = []
	for n in names:
		P = pd.DataFrame({"pred": preds[n]})
		P["era"] = np.where(season <= 2014, "1998-2014", np.where(season == 2020, "2020", "2015-2025"))
		P["dec"] = P.groupby("era").pred.transform(lambda z: np.minimum((10 * (z.rank(method="first") - 1) / len(z)).astype(int), 9))
		P["grp"] = np.where(P.dec == 9, "top tenth", np.where(P.dec == 0, "bottom tenth", "middle"))
		x = gw[["season", "team", "era", "bucket", "win", n]].merge(P[["grp"]].reset_index(), on=["season", "team"])
		x["res"] = x.win - ((0.5 - v2.REP_WINPCT) + x[n])
		nt = x.groupby(["era", "grp"]).apply(lambda d: d[["season", "team"]].drop_duplicates().shape[0], include_groups=False)
		s = x.groupby(["era", "grp", "bucket"]).res.sum() / x.groupby(["era", "grp", "bucket"]).res.sum().index.droplevel(2).map(nt).to_numpy()
		ms.append(s.rename(n))
	ms = pd.concat(ms, axis=1)
	ms.round(3).to_csv(C.RES / "margin_split.csv")
	js["margin split: actual minus credited wins per team-season (by-quality T1)"] = {f"{a} | {b} | {c}": {n: round(float(ms.loc[(a, b, c), n]), 2) for n in names[:1] + [m for m in names if m.startswith(("W1 step 95", "W2 k=1.0", "W5 95 k=100", "W6 team", "W3full"))]} for (a, b, c) in ms.index if c in ("won by 5+", "lost by 5+")}
	(C.RES / "grade.json").write_text(json.dumps(js, indent="\t") + "\n")
	print(json.dumps({k: v for k, v in js.items() if not k.startswith("paired")}, indent=1)[:6000])


if __name__ == "__main__":
	main()
