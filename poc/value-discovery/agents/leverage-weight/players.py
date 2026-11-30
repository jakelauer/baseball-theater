"""leverage-weight, stage 5: player-level checks of every variant (our own numbers only).

For each variant, a player's "difference" is the variant's WAR minus v2.1's, per stint (team's games only).
  1. Who moves: player-type groups (mop-up hitters, high-leverage relievers, starters and hitters on the best
     and worst teams, platoon hitters, ...), mean and SD of the difference, 2015-2025 ex 2020; named examples.
  2. Repeatability: odd/even team-game reliability of the difference (regulars) and year-to-year r.
  3. Team-quality bias (the owner's test): the difference per 600 PA or batters faced against the team's
     quality WITHOUT the player (team v2.1 wins per 162 minus his own stint WAR), raw and with his own v2.1
     rate held fixed; and among players who change teams (next season, or traded within a season), the change
     in his difference against the change in team quality. A variant passes if neither depends on team quality.
Bootstrap intervals over players, 1,000 draws, seed 20261130. All seasons except 2020 for 2-3 (no tuning).

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/leverage-weight/players.py
Writes results/players.json, results/who_moves.csv, results/named_2025.csv.
"""
from __future__ import annotations

import json
import sys
import zipfile

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402

sys.path.insert(0, str(C.AG / "war-v21"))
from v21 import v2  # noqa: E402

RNG = np.random.default_rng(20261130)
SK = ["season", "team", "player"]


def names() -> pd.Series:
	with zipfile.ZipFile(C.WARDATA / "retrosheet" / "biodata.zip") as z:
		b = pd.read_csv(z.open("biofile0.csv"), usecols=["id", "usename", "lastname"], dtype=str)
	return (b.usename.fillna("") + " " + b.lastname.fillna("")).set_axis(b.id)


def corr_ci(x: np.ndarray, y: np.ndarray) -> list[float]:
	r = float(np.corrcoef(x, y)[0, 1])
	bs = [np.corrcoef(x[i], y[i])[0, 1] for i in (RNG.integers(0, len(x), len(x)) for _ in range(1000))]
	return [round(r, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def ols_coef(X: np.ndarray, y: np.ndarray, j: int) -> list[float]:
	b = np.linalg.lstsq(X, y, rcond=None)[0][j]
	bs = [np.linalg.lstsq(X[i], y[i], rcond=None)[0][j] for i in (RNG.integers(0, len(y), len(y)) for _ in range(1000))]
	return [round(float(b), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4)]


def main() -> None:
	st = pd.read_parquet(C.SCR / "stint.parquet").set_index(SK)
	var = [c for c in st.columns if c != "v2.1"]
	sel = json.loads((C.RES / "variants.json").read_text())["selected"]
	key = ["W1 step 95", "W2 k=1.0"] + [sel["W1"], sel["W2"], sel["W5"]] + ["W6 team", "W6 player", "W3pp", "W3full"] + [v for v in var if v.endswith("+ W3full")]
	key = list(dict.fromkeys(key))
	fa = pd.read_parquet(C.SCR / "facts.parquet").set_index(SK)
	fa = fa.groupby(level=[0, 1, 2]).sum()
	st = st.join(fa, how="left").fillna(0.0)
	tg = pd.read_parquet(C.AG / "r2-drift" / "scratch" / "team_game.parquet", columns=["team", "season", "win"])
	games = tg.groupby(["season", "team"]).size()
	twar = st.groupby(level=[0, 1])["v2.1"].sum()
	k = pd.MultiIndex.from_arrays([st.index.get_level_values(0), st.index.get_level_values(1)])
	g = k.map(games).to_numpy().astype(float)
	st["tq"] = (0.5 - v2.REP_WINPCT) * 162 + k.map(twar).to_numpy() * 162 / g
	st["tq_ex"] = st.tq - st["v2.1"] * 162 / g
	season = st.index.get_level_values(0)
	# team tenth by v2.1 prediction within era
	tq = (0.5 - v2.REP_WINPCT) * 162 + twar * 162 / games.reindex(twar.index)
	era = np.where(tq.index.get_level_values(0) <= 2014, 0, 1)
	dec = tq.groupby(era).transform(lambda z: np.minimum((10 * (z.rank(method="first") - 1) / len(z)).astype(int), 9))
	st["tdec"] = k.map(dec).to_numpy()
	opp = st.pa + st.bf
	st["is_p"] = st.bf > st.pa
	st["li_mean"] = np.where(st.is_p, st.bf_li / st.bf.replace(0, np.nan), st.pa_li / st.pa.replace(0, np.nan))
	st["nonrep"] = np.where(st.is_p, 1 - st.bf_rep95 / st.bf.replace(0, np.nan), 1 - st.pa_rep95 / st.pa.replace(0, np.nan))
	st["starter"] = st.sp_outs > 0.8 * st.outs
	res = {}
	ho = (season >= 2015) & (season != 2020)
	ps = st[ho]

	# ---- 1. who moves (player-season groups, 2015-2025 ex 2020)
	hit = ps[(ps.pa >= 300) & ~ps.is_p]
	groups = {
		"hitters 300+ PA (all)": hit,
		"hitters: most PAs in decided games or vs position players (top tenth)": hit[hit.nonrep >= hit.nonrep.quantile(0.9)],
		"hitters on bottom-tenth teams": hit[hit.tdec == 0],
		"hitters on top-tenth teams": hit[hit.tdec == 9],
		"hitters: best tenth by v2.1 WAR per PA, on bottom-tenth teams": hit[(hit.tdec <= 1) & (hit["v2.1"] / hit.pa >= (hit["v2.1"] / hit.pa).quantile(0.8))],
		"platoon-type hitters (300-450 PA)": hit[hit.pa <= 450],
		"starters 100+ IP": ps[ps.starter & (ps.outs >= 300)],
		"starters 100+ IP on top-tenth teams": ps[ps.starter & (ps.outs >= 300) & (ps.tdec == 9)],
		"starters 100+ IP on bottom-tenth teams": ps[ps.starter & (ps.outs >= 300) & (ps.tdec == 0)],
		"relievers 40+ IP": ps[~ps.starter & (ps.outs >= 120) & ps.is_p],
		"high-leverage relievers (40+ IP, mean LI 1.5+)": ps[~ps.starter & (ps.outs >= 120) & ps.is_p & (ps.li_mean >= 1.5)],
		"low-leverage relievers (40+ IP, mean LI under 0.8)": ps[~ps.starter & (ps.outs >= 120) & ps.is_p & (ps.li_mean < 0.8)],
	}
	wm = []
	for gname, d in groups.items():
		row = {"group": gname, "n": len(d), "v2.1 mean WAR": round(float(d["v2.1"].mean()), 2)}
		for v in key:
			x = d[v] - d["v2.1"]
			row[f"{v}: mean"] = round(float(x.mean()), 2)
			row[f"{v}: SD"] = round(float(x.std()), 2)
		wm.append(row)
	wm = pd.DataFrame(wm)
	wm.to_csv(C.RES / "who_moves.csv", index=False)
	res["who moves (2015-2025 ex 2020, stints; difference = variant - v2.1 WAR)"] = wm.to_dict("records")

	# ---- named examples, 2025 (player-season, stints summed), our numbers only
	nm = names()
	p25 = st[season == 2025].groupby(level="player")[["v2.1"] + key].sum()
	ex = []
	for v in [sel["W1"] if "W1" in sel["best of W1/W2"] else sel["W2"], sel["W5"], "W6 team", "W3full"]:
		dd = (p25[v] - p25["v2.1"]).sort_values()
		for pid in list(dd.index[:5]) + list(dd.index[-5:]):
			ex.append({"variant": v, "player": nm.get(pid, pid), "v2.1": round(float(p25.loc[pid, "v2.1"]), 2), "variant WAR": round(float(p25.loc[pid, v]), 2), "change": round(float(dd[pid]), 2)})
	pd.DataFrame(ex).to_csv(C.RES / "named_2025.csv", index=False)
	res["named, 2025"] = ex

	# ---- 2. repeatability of the difference
	par = pd.read_parquet(C.SCR / "parity.parquet").set_index(SK + ["odd"])
	pp = par.groupby(level=["season", "player", "odd"]).sum()
	pt = st.groupby(level=["season", "player"])[["pa", "bf"]].sum()
	reg = pt[((pt.pa >= 400) | (pt.bf >= 400))].index
	rep = {}
	ps_all = st.groupby(level=["season", "player"])[["v2.1"] + key].sum()
	ps_all = ps_all[ps_all.index.get_level_values(0) != 2020]
	for v in ["v2.1"] + key:
		d = (pp[v] - (pp["v2.1"] if v != "v2.1" else 0.0)).unstack("odd").dropna()
		d = d[d.index.isin(reg) & (d.index.get_level_values(0) != 2020)]
		r = float(np.corrcoef(d[0], d[1])[0, 1])
		x = (ps_all[v] - (ps_all["v2.1"] if v != "v2.1" else 0.0))
		x = x[x.index.isin(reg)]
		nxt = x.copy()
		nxt.index = pd.MultiIndex.from_arrays([nxt.index.get_level_values(0) - 1, nxt.index.get_level_values(1)])
		j = pd.concat([x.rename("a"), nxt.rename("b")], axis=1).dropna()
		rep[v] = {"odd/even r": round(r, 3), "season reliability (Spearman-Brown)": round(2 * r / (1 + r), 3), "year-to-year r": round(float(np.corrcoef(j.a, j.b)[0, 1]), 3),
			"SD of the season difference (regulars)": round(float(x.std()), 3), "n": int(len(d))}
	res["repeatability of the difference (v2.1 row = the WAR itself), regulars 400+ PA or BF, 1998-2025 ex 2020"] = rep
	# relievers only (150+ batters faced, under 20% of outs as a starter), and W2 split into a role part
	# (W2 minus W6 per player: his mean leverage times his rate) and a timing part (W6 per player: when
	# inside his own games his good and bad plays fell)
	pts = st.groupby(level=["season", "player"])[["bf", "outs", "sp_outs"]].sum()
	rel = pts[(pts.bf >= 150) & (pts.sp_outs < 0.2 * pts.outs)].index
	rr = {}
	comps = {"W2 k=1.0 (all)": ("W2 k=1.0", "v2.1"), "role part (W2 k=1.0 - W6 player)": ("W2 k=1.0", "W6 player"), "timing part (W6 player - v2.1)": ("W6 player", "v2.1"),
		"W6 team": ("W6 team", "v2.1"), sel["W1"]: (sel["W1"], "v2.1"), "W3full": ("W3full", "v2.1")}
	for lab, (a_, b_) in comps.items():
		d = (pp[a_] - pp[b_]).unstack("odd").dropna()
		d = d[d.index.isin(rel) & (d.index.get_level_values(0) != 2020)]
		r = float(np.corrcoef(d[0], d[1])[0, 1])
		x = (ps_all[a_] - ps_all[b_])
		x = x[x.index.isin(rel)]
		nxt = x.copy()
		nxt.index = pd.MultiIndex.from_arrays([nxt.index.get_level_values(0) - 1, nxt.index.get_level_values(1)])
		j = pd.concat([x.rename("a"), nxt.rename("b")], axis=1).dropna()
		rr[lab] = {"odd/even r": round(r, 3), "year-to-year r": round(float(np.corrcoef(j.a, j.b)[0, 1]), 3), "SD (wins)": round(float(x.std()), 3), "n": int(len(d))}
	res["repeatability among relievers (150+ BF), with W2 split into role and timing parts"] = rr

	# ---- 3. team-quality bias
	s2 = st[(season != 2020) & (opp >= 300)].copy()
	s2["n600"] = (s2.pa + s2.bf) / 600
	own = s2["v2.1"] / s2.n600
	bias = {}
	for v in key:
		dr = ((s2[v] - s2["v2.1"]) / s2.n600).to_numpy()
		X = np.column_stack([np.ones(len(s2)), own.to_numpy(), s2.tq_ex.to_numpy()])
		pos = own.to_numpy() > 0
		bias[v] = {"corr(difference per 600, team quality without him)": corr_ci(dr, s2.tq_ex.to_numpy()),
			"slope on team quality, own v2.1 rate held fixed (wins per 600 per team win)": ols_coef(X, dr, 2),
			"corr, above-average players only": round(float(np.corrcoef(dr[pos], s2.tq_ex.to_numpy()[pos])[0, 1]), 3),
			"corr, below-average players only": round(float(np.corrcoef(dr[~pos], s2.tq_ex.to_numpy()[~pos])[0, 1]), 3)}
	res["team-quality bias, stints 300+ PA or BF, 1998-2025 ex 2020"] = bias
	# movers: same player, two different teams (consecutive seasons, or two stints in one season), each 300+ PA or BF
	a = s2.reset_index()
	big = a[(a.pa + a.bf) >= 300]
	pairs = []
	one = big.sort_values("n600", ascending=False).drop_duplicates(["season", "player"])
	nx = one.copy()
	nx["season"] = nx.season - 1
	m1 = one.merge(nx, on=["season", "player"], suffixes=("_a", "_b"))
	m1 = m1[m1.team_a != m1.team_b]
	pairs.append(m1)
	dup = big[big.duplicated(["season", "player"], keep=False)].sort_values(["season", "player"])
	if len(dup):
		f = dup.groupby(["season", "player"]).head(1)
		l2 = dup.groupby(["season", "player"]).tail(1)
		m2 = f.merge(l2, on=["season", "player"], suffixes=("_a", "_b"))
		m2 = m2[m2.team_a != m2.team_b]
		pairs.append(m2)
	M = pd.concat(pairs, ignore_index=True)
	mv = {"n moves": int(len(M))}
	for v in key:
		da = (M[f"{v}_a"] - M["v2.1_a"]) / M.n600_a
		db = (M[f"{v}_b"] - M["v2.1_b"]) / M.n600_b
		dq = (M.tq_ex_b - M.tq_ex_a).to_numpy()
		do = (M["v2.1_b"] / M.n600_b - M["v2.1_a"] / M.n600_a).to_numpy()
		y = (db - da).to_numpy()
		X = np.column_stack([np.ones(len(M)), do, dq])
		big_up = dq >= 10
		big_dn = dq <= -10
		mv[v] = {"slope of change in difference per 600 on change in team quality, own change held fixed": ols_coef(X, y, 2),
			"mean change, moved to a team 10+ wins better": round(float(y[big_up].mean()), 3), "n up": int(big_up.sum()),
			"mean change, moved to a team 10+ wins worse": round(float(y[big_dn].mean()), 3), "n down": int(big_dn.sum())}
	res["movers: does a player's difference change with his team's quality?"] = mv
	(C.RES / "players.json").write_text(json.dumps(res, indent="\t", default=str) + "\n")
	print(json.dumps({k: v for k, v in res.items() if k not in ("named, 2025",)}, indent=1, default=str)[:12000])


if __name__ == "__main__":
	main()
