"""Idea 1: game-shape wins (FP1 starters, FP2 hitters, bullpens; K4, R3A-12).

A player's v2 credit in one game, c (runs above average, sequencing-neutral inside the game), is turned
into wins with average teammates: V(c) = E[W(r + c)] - E[W(r)], where r is "the rest of the game", the
game margin minus the player's own credit, drawn from all games of his channel (support-neutral and
opponent-neutral: average support, average opponent), and W(m) = clip((m + 1)/2, 0, 1) prices a final
margin with a tie worth half a win (extra innings). The rest distribution is taken ONLY from 1998-2014,
pooled, and scaled to each season's run level by sqrt(rpg / rpg_ref), so 2015-2025 never fits it.
Option --smooth S adds Normal(0, S) noise to r (robustness: real margins are integers, which puts kinks
into V for small c).

For each player-stint and channel (starter pitching, relief pitching, batting, fielding):
  G   game wins             sum over games of V(c_g)
  Q   rate wins             sum of V(rate x units_g)          (his stint rate per out or per PA, his own innings)
  E   typical-spread wins   sum of mean over e of V(rate x units_g + e), e drawn from the league's residuals
                            (c - rate x units) in the same season and the same innings / PA bin, demeaned in the bin
  QC  quality curvature  = E - Q   (what an ordinary spread costs at HIS rate: concave for good players)
  ID  idiosyncratic shape = G - E  (how his actual spread differed from an ordinary one: the FP1 question)
  shape = QC + ID = G - Q;  level = Q - V'(0) x sum c  (bend at his own rate, FP4-like)
All terms are centred to zero per league-season per unit (zero-sum: never added on top of the league).
Variant "starter_seq": c = the starter's RE24 runs saved (minus the sum of `dre` on his plays), which keeps
sequencing inside the game, as the FP1 probe did.

Team ceiling: the same machinery on the team's whole game credit (sum of every player's c in the game):
how much of actual-minus-N0 any shape built from v2 credit could reach.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-shape/shape.py [--smooth 0.5]
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
RES = HERE / "results"
RES.mkdir(exist_ok=True)
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
V2SCR = HERE.parent / "war-v2" / "scratch"
RNG = np.random.default_rng(20261130)
NB = 2000
GRID = np.arange(-25.0, 25.0001, 0.02)
SMOOTH = float(sys.argv[sys.argv.index("--smooth") + 1]) if "--smooth" in sys.argv else 0.0
TAG = "" if SMOOTH == 0 else f"_smooth{SMOOTH}"
KEYS = ["season", "team", "player"]


def W(m: np.ndarray) -> np.ndarray:
	return np.clip((m + 1.0) / 2.0, 0.0, 1.0)


def curve(r: np.ndarray) -> tuple[np.ndarray, float]:
	"""V on GRID for rest-of-game sample r, and its slope at 0 (wins per run at a tie)."""
	base = W(r).mean()
	v = np.array([W(r + x).mean() for x in GRID]) - base
	i0 = np.searchsorted(GRID, 0.0)
	return v, float((v[i0 + 25] - v[i0 - 25]) / (GRID[i0 + 25] - GRID[i0 - 25]))


def rmse(x: np.ndarray) -> float:
	return float(np.sqrt(np.mean(x ** 2)))


def slope0(p: np.ndarray, y: np.ndarray) -> float:
	x, y = p - 81.0, y - 81.0
	return float((x * y).sum() / (x * x).sum())


def boot(f, n: int, nb: int = NB) -> list[float]:
	v = [f(RNG.integers(0, n, n)) for _ in range(nb)]
	return [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]


def r_corr(a: pd.Series, b: pd.Series) -> float:
	return round(float(np.corrcoef(a, b)[0, 1]), 3)


def curves(c: np.ndarray, margin: np.ndarray, season: np.ndarray, f: pd.Series) -> tuple[dict, dict]:
	"""Per-season V curves from the 1998-2014 rest-of-game sample, scaled to each season's run level."""
	fit = season <= 2014
	r_ref = (margin[fit] - c[fit]) / f.reindex(season[fit]).to_numpy()
	r_ref = RNG.choice(r_ref, size=min(len(r_ref), 40000), replace=False)
	if SMOOTH:
		r_ref = r_ref + RNG.normal(0, SMOOTH, len(r_ref))
	Vs, sl = {}, {}
	for s in np.unique(season):
		Vs[s], sl[s] = curve(r_ref * f.loc[s])
	return Vs, sl


def parts(d: pd.DataFrame, key: list[str], Vs: dict, sl: dict, ubins: np.ndarray, M: int) -> pd.DataFrame:
	"""Per-game G, Q, E, L for rates taken over `key`."""
	g = d.groupby(key)
	rate = (g.c.transform("sum") / g.u.transform("sum").replace(0, np.nan)).fillna(0.0)
	c_rate = (rate * d.u).to_numpy()
	c = d.c.to_numpy()
	e = c - c_rate
	ub = np.digitize(d.u.to_numpy(), ubins)
	G, Q, E, L = (np.empty(len(d)) for _ in range(4))
	for (s, b), idx in d.assign(_ub=ub).groupby(["season", "_ub"]).indices.items():
		v = Vs[s]
		G[idx] = np.interp(c[idx], GRID, v)
		Q[idx] = np.interp(c_rate[idx], GRID, v)
		L[idx] = sl[s] * c[idx]
		pool = e[idx] - e[idx].mean()  # the spread only: the bin's mean residual is innings-quality, not spread
		acc = np.zeros(len(idx))
		for j in range(0, M, 25):
			dr = RNG.choice(pool, size=(len(idx), min(25, M - j)))
			acc += np.interp(c_rate[idx][:, None] + dr, GRID, v).sum(axis=1)
		E[idx] = acc / M
	return pd.DataFrame({"G": G, "Q": Q, "E": E, "L": L}, index=d.index)


def centre(d: pd.DataFrame, cols: list[str]) -> None:
	for k in cols:
		d[k] = d[k] - d.u * d.groupby("season")[k].transform("sum") / d.groupby("season").u.transform("sum")


def main() -> None:
	pg = pd.read_parquet(SCR / "pg.parquet", columns=["season", "gid", "team", "player", "off", "fld", "pit", "pa", "bf", "outs", "starter"])
	gm = pd.read_parquet(SCR / "games.parquet")
	gm["margin"] = (gm.rs - gm.ra).astype(float)
	pg = pg.merge(gm[["gid", "team", "margin"]], on=["gid", "team"], how="left")
	consts = pd.read_parquet(V2SCR / "season_consts.parquet").set_index("season")
	f = np.sqrt(consts.rpg / float(consts.rpg.loc[1998:2014].mean()))
	seq = []
	for y in range(1998, 2026):
		e = pd.read_parquet(WAR / "events" / f"{y}.parquet", columns=["gid", "pitteam", "pitcher", "dre", "dwe"])
		s = e.groupby(["gid", "pitteam", "pitcher"]).agg(re24=("dre", "sum"), wpa=("dwe", "sum")).reset_index()
		seq.append(s.rename(columns={"pitteam": "team", "pitcher": "player"}))
	seq = pd.concat(seq, ignore_index=True)
	seq["c_seq"], seq["wpa_p"] = -seq.re24, -seq.wpa
	pg = pg.merge(seq[["gid", "team", "player", "c_seq", "wpa_p"]], on=["gid", "team", "player"], how="left")
	del seq
	chans = {"starter": (pg.starter == 1) & (pg.bf > 0), "reliever": (pg.starter == 0) & (pg.bf > 0), "batter": pg.pa > 0, "fielder": pg.fld != 0}
	col = {"starter": "pit", "reliever": "pit", "batter": "off", "fielder": "fld"}
	unit = {"starter": "outs", "reliever": "outs", "batter": "pa", "fielder": "outs"}
	ubins = {"starter": np.array([9, 15, 18, 21]), "reliever": np.array([2, 3, 4, 6]), "batter": np.array([3, 4, 5, 6]), "fielder": np.array([6, 15, 24])}
	draws = {"starter": 200, "reliever": 100, "batter": 50, "fielder": 50}
	minn = {"starter": 20, "reliever": 40, "batter": 100, "fielder": 100}
	out, ps_all, team_parts, slope_info = {}, [], {}, {}
	for ch in ["starter", "starter_seq", "reliever", "batter", "fielder"]:
		if SMOOTH and ch in ("reliever", "fielder"):
			continue
		base = "starter" if ch == "starter_seq" else ch
		m = chans[base]
		d = pg.loc[m, ["season", "gid", "team", "player", "margin", "outs", "pa", "wpa_p"]].copy()
		d["c"] = pg.loc[m, "c_seq" if ch == "starter_seq" else col[base]].fillna(0.0).to_numpy()
		d["u"] = d[unit[base]].astype(float).clip(lower=1.0 if base == "fielder" else 0.0)
		Vs, sl = curves(d.c.to_numpy(), d.margin.to_numpy(), d.season.to_numpy(), f)
		slope_info[ch] = round(float(np.mean(list(sl.values()))), 4)
		d = d.join(parts(d, KEYS, Vs, sl, ubins[base], draws[base]))
		d["QC"], d["ID"], d["shape"], d["level"] = d.E - d.Q, d.G - d.E, d.G - d.Q, d.Q - d.L
		centre(d, ["QC", "ID", "shape", "level"])
		# odd/even games inside a stint, each half judged against its OWN rate
		d["k"] = d.groupby(KEYS).cumcount() % 2
		h = parts(d, KEYS + ["k"], Vs, sl, ubins[base], max(25, draws[base] // 2))
		d["ID_h"] = h.G - h.E
		d["QC_h"] = h.E - h.Q
		centre(d, ["ID_h", "QC_h"])
		ps = d.groupby(KEYS).agg(n=("c", "size"), c=("c", "sum"), csd=("c", "std"), u=("u", "sum"), G=("G", "sum"), E=("E", "sum"), Q=("Q", "sum"), L=("L", "sum"),
			QC=("QC", "sum"), ID=("ID", "sum"), shape=("shape", "sum"), level=("level", "sum"), wpa=("wpa_p", "sum")).reset_index()
		oe = d.groupby(KEYS + ["k"])[["ID_h", "QC_h"]].sum().unstack()
		oe.columns = [f"{a}{b}" for a, b in oe.columns]
		ps = ps.merge(oe.reset_index(), on=KEYS, how="left")
		ps["chan"] = ch
		ps_all.append(ps)
		team_parts[ch] = d.groupby(["season", "team"])[["QC", "ID", "shape", "level"]].sum()
		if ch == "starter" and not SMOOTH:
			d[["season", "gid", "team", "player", "c", "u", "G", "E", "Q", "L", "ID", "QC"]].to_parquet(SCR / "starter_games.parquet", index=False)
		del d
	ps = pd.concat(ps_all, ignore_index=True)
	ps.to_parquet(SCR / f"shape_ps{TAG}.parquet", index=False)

	# ---------- size and reliability
	size = {}
	for ch in team_parts:
		base = "starter" if ch == "starter_seq" else ch
		p = ps[(ps.chan == ch) & (ps.n >= minn[base])].copy()
		ys = p.groupby(["season", "player"])[["ID", "QC", "shape"]].sum().reset_index()
		yy = ys.merge(ys.assign(season=ys.season - 1), on=["season", "player"], suffixes=("", "_n"))
		ok = p.dropna(subset=["ID_h0", "ID_h1"])
		roe = r_corr(ok.ID_h0, ok.ID_h1)
		row = {
			"stints with enough games": int(len(p)),
			"SD wins per stint: shape (QC+ID) / QC / ID": [round(float(p[k].std()), 3) for k in ("shape", "QC", "ID")],
			"ID 5th / 95th percentile, wins": [round(float(p.ID.quantile(0.05)), 3), round(float(p.ID.quantile(0.95)), 3)],
			"SD of level (bend at own rate), wins": round(float(p["level"].std()), 3),
			"corr of QC with his credit c": r_corr(p.QC, p.c),
			"corr of ID with the SD of his game credit": r_corr(p.ID, p.csd.fillna(0)),
			"ID odd/even games r (raw; Spearman-Brown full season)": [roe, round(2 * roe / (1 + roe), 3)],
			"QC odd/even r": r_corr(ok.QC_h0, ok.QC_h1),
			"year-to-year r: ID / QC / shape": [r_corr(yy.ID, yy.ID_n), r_corr(yy.QC, yy.QC_n), r_corr(yy["shape"], yy.shape_n)], "year pairs": int(len(yy)),
		}
		if base == "starter":
			# play-level check: the pitcher's own win value of plays (minus the sum of dwe) against our game wins
			row["corr of ID with (his WPA - linear wins), per stint"] = r_corr(p.ID, p.wpa - p.L)
			row["corr with his WPA: G / linear L"] = [r_corr(p.G, p.wpa), r_corr(p.L, p.wpa)]
			row["RMSE against his WPA: G / L (wins)"] = [round(rmse((p.G - p.wpa).to_numpy()), 3), round(rmse((p.L - p.wpa).to_numpy()), 3)]
		size[ch] = row
	out["size and reliability"] = size
	out["curve slope at a tie (wins per run), mean over seasons"] = slope_info

	# ---------- team ceiling: shape of the team's own game credit
	T = pd.read_parquet(SCR / "team.parquet").set_index(["season", "team"])
	tgc = pg.assign(c=pg.off + pg.fld + pg.pit).groupby(["season", "gid", "team"]).agg(c=("c", "sum"), margin=("margin", "first")).reset_index()
	Vs, sl = curves(tgc.c.to_numpy(), tgc.margin.to_numpy(), tgc.season.to_numpy(), f)
	G = np.empty(len(tgc))
	for s, idx in tgc.groupby("season").indices.items():
		G[idx] = np.interp(tgc.c.to_numpy()[idx], GRID, Vs[s])
	tgc["G"] = G
	tgc["Lv2"] = tgc.c * tgc.season.map(T.groupby(level="season").wpr.first()).to_numpy()  # v2's own flat wins per run
	tgc["tshape"] = tgc.G - tgc.Lv2
	tgc["tshape"] = tgc.tshape - tgc.groupby("season").tshape.transform("mean")  # zero-sum per season
	tt = tgc.groupby(["season", "team"])[["G", "Lv2", "tshape"]].sum().reindex(T.index)
	T["team_ceiling"] = tt.tshape * 162 / T.g
	for k, src in (("TW", tt.G), ("TL", tt.Lv2)):
		x = src * 162 / T.g
		T[k] = 81 + x - x.groupby(level="season").transform("mean")  # league-season average set to .500
	tgc["seq"] = tgc.margin - tgc.c  # what v2 credit does not see inside games: sequencing
	for ch, tp_ in team_parts.items():
		for k in ("QC", "ID", "level"):
			T[f"{k}_{ch}"] = tp_[k].reindex(T.index).fillna(0.0) * 162 / T.g
	season = T.index.get_level_values("season")
	test = np.flatnonzero((season >= 2015) & (season != 2020))
	train = np.flatnonzero(season <= 2014)
	T["gap"] = T.real - T.N0
	chs = [c for c in ("starter", "reliever", "batter", "fielder") if c in team_parts]
	variants = {
		"starters ID (pure lumpiness)": T.ID_starter, "starters QC (quality curvature)": T.QC_starter, "starters ID+QC": T.ID_starter + T.QC_starter,
		"starters ID, sequencing kept (RE24 credit)": T.ID_starter_seq, "starters ID+QC, sequencing kept": T.ID_starter_seq + T.QC_starter_seq,
		**({"relievers ID+QC": T.ID_reliever + T.QC_reliever} if "reliever" in chs else {}),
		"hitters ID": T.ID_batter, "hitters ID+QC": T.ID_batter + T.QC_batter,
		**({"fielders ID+QC": T.ID_fielder + T.QC_fielder} if "fielder" in chs else {}),
		"all ID": sum(T["ID_" + c] for c in chs), "all ID+QC": sum(T["ID_" + c] + T["QC_" + c] for c in chs),
		"all ID+QC+level": sum(T["ID_" + c] + T["QC_" + c] + T["level_" + c] for c in chs),
		"TEAM CEILING: shape of the team's whole game credit (not a player split)": T.team_ceiling,
	}
	tacc = {}
	for name, x in variants.items():
		row = {"SD per team-season, wins per 162": round(float(x.std()), 3)}
		for lab, idx in (("1998-2014", train), ("2015-2025 ex 2020", test)):
			xx, gg = x.to_numpy()[idx], T.gap.to_numpy()[idx]
			row[lab + ": slope of (actual - N0) on it [est, 95%]"] = [round(float((xx * gg).sum() / (xx * xx).sum()), 3)] + boot(lambda i: (xx[i] * gg[i]).sum() / (xx[i] * xx[i]).sum(), len(xx))
			row[lab + ": corr with (actual - N0) / (actual - N2x)"] = [r_corr(xx, gg), r_corr(xx, (T.real - T.N2x).to_numpy()[idx])]
			row[lab + ": share of var(actual - N0) removed, added at slope 1"] = round(1 - float(np.var(gg - xx) / np.var(gg)), 3)
			for t in ("real", "N0", "N2x"):
				a = (T.v2.to_numpy() + x.to_numpy() - T[t].to_numpy())[idx]
				b0 = (T.v2.to_numpy() - T[t].to_numpy())[idx]
				row[f"{lab}: RMSE change vs {t} (v2 {rmse(b0):.3f}) [est, 95%]"] = [round(rmse(a) - rmse(b0), 3)] + boot(lambda i: rmse(a[i]) - rmse(b0[i]), len(a))
			row[lab + ": calibration slope, real on v2+it (v2 alone)"] = [round(slope0(T.v2.to_numpy()[idx] + xx, T.real.to_numpy()[idx]), 3), round(slope0(T.v2.to_numpy()[idx], T.real.to_numpy()[idx]), 3)]
		tacc[name] = row
	out["team accounting (per-stint sums added to v2)"] = tacc
	out["actual - N0, SD wins per 162"] = {"1998-2014": round(float(T.gap.to_numpy()[train].std()), 3), "2015-2025 ex 2020": round(float(T.gap.to_numpy()[test].std()), 3)}
	out["corr of summed player shape (all ID+QC) with the team ceiling"] = r_corr(variants["all ID+QC"], T.team_ceiling)
	cz = {}
	for lab, idx in (("1998-2014", train), ("2015-2025 ex 2020", test)):
		cz[lab] = {"RMSE vs actual: game wins from team game credit (TW) / same credit at a flat rate (TL) / v2": [round(rmse((T[k] - T.real).to_numpy()[idx]), 3) for k in ("TW", "TL", "v2")],
			"RMSE vs N0: TW / TL / v2": [round(rmse((T[k] - T.N0).to_numpy()[idx]), 3) for k in ("TW", "TL", "v2")]}
	out["team ceiling, game-denominated team credit (rest-of-game curve from 1998-2014)"] = cz
	T.reset_index().to_parquet(SCR / f"team_shape{TAG}.parquet", index=False)

	if not SMOOTH:
		ppl = pd.read_csv(WAR / "retrosheet" / "allplayers.zip", usecols=["id", "last", "first"], dtype=str).drop_duplicates("id").set_index("id")
		nm = lambda i: f"{ppl.loc[i, 'first']} {ppl.loc[i, 'last']}" if i in ppl.index else i
		p = ps[(ps.chan == "starter") & (ps.n >= 20)]
		p25 = p[p.season == 2025]
		for k in ("ID", "QC"):
			z = p25.sort_values(k)
			out[f"2025 starters by {k} (wins; our stat): top 5 / bottom 5 [name, team, starts, {k}, v2 runs]"] = [[nm(r.player), r.team, int(r.n), round(getattr(r, k), 2), round(r.c, 1)] for r in pd.concat([z.tail(5)[::-1], z.head(5)]).itertuples()]
		b = ps[(ps.chan == "batter") & (ps.n >= 100) & (ps.season == 2025)].sort_values("ID")
		out["2025 hitters by ID (wins): top 3 / bottom 3"] = [[nm(r.player), r.team, round(r.ID, 3)] for r in pd.concat([b.tail(3)[::-1], b.head(3)]).itertuples()]
		a = p[(p.player == "arrij001") & (p.season == 2015)]
		out["Arrieta 2015 (starter channel; wins)"] = a[["n", "c", "csd", "G", "E", "Q", "L", "QC", "ID", "wpa"]].round(3).to_dict("records")
	(RES / f"shape{TAG}.json").write_text(json.dumps(out, indent="\t", default=str) + "\n")
	print(json.dumps(out, indent=1, default=str)[:3000])


if __name__ == "__main__":
	main()
