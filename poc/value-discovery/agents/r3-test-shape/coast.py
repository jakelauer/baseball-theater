"""Idea 2: coasting and decided games (FP5; by-quality C3).

Per plate appearance (Retrosheet, 1998-2025, intentional walks dropped) the run value is the league-season
linear weight of its event (mean `dre` of its event class: sequencing-neutral, like v2's batting credit).
"Decided" = the batting team's win expectancy before the PA is >= .97 or <= .03 (`we_pre_bat`, the prior
study's table, which uses the score, inning, outs and bases, never the final result).

Part A, size: share of PAs, and of credited runs, earned in decided states; per team-season net decided runs.
Part B, behaviour: run value per PA = mean + batter-season + pitcher-season + platoon + home + g x (batter x
  pitcher) + lead-bin x inning-group, fitted by alternating ridge least squares (numpy), separately on
  1998-2014 and on 2015-2025 (2020 kept, flagged). Bins: batting-team lead <=-6, -5..-3, -2..-1, 0, 1..2,
  3..5, >=6 by innings 1-3, 4-6, 7+. Sample variants: all PAs; batters who started the game only; PAs against
  position players pitching removed. Intervals: 400 bootstrap draws over games of the bin residuals with the
  player effects held fixed (too narrow by the player-effect noise; stated).
Part C, treatments scored on per-stint team totals (v2), constants fitted on 1998-2014 only:
  C1 decided-game baseline (context, like a park): each PA's credit is measured against the 1998-2014 bin mean,
     hitters and pitchers mirror; zero-sum over the league by construction.
  C2 decided plays carry no wins: net decided-state runs are removed from each team and the runs-to-wins price
     is refitted on 1998-2014 real wins (one constant), with the same refit applied to plain v2 as the control.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-shape/coast.py
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
RES = HERE / "results"
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RNG = np.random.default_rng(20261130)
LEAD_EDGES = [-5.5, -2.5, -0.5, 0.5, 2.5, 5.5]
LEAD_LAB = ["<=-6", "-5..-3", "-2..-1", "0", "1..2", "3..5", ">=6"]
INN_LAB = ["1-3", "4-6", "7+"]
COLS = ["season", "gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "lp", "bathand", "pithand", "pa", "ev0", "gdp", "dre", "we_pre_bat", "score_v", "score_h", "iw"]


def load() -> pd.DataFrame:
	cache = SCR / "pa.parquet"
	if cache.exists():
		return pd.read_parquet(cache)
	ppl = pd.read_csv(WAR / "retrosheet" / "allplayers.zip", usecols=["id", "g", "g_p", "season"])
	ppl = ppl.groupby(["season", "id"])[["g", "g_p"]].sum().reset_index()
	posp = set(zip(ppl.season[(ppl.g_p <= 0.2 * ppl.g) & (ppl.g - ppl.g_p >= 20)], ppl.id[(ppl.g_p <= 0.2 * ppl.g) & (ppl.g - ppl.g_p >= 20)]))
	out = []
	for y in range(1998, 2026):
		e = pd.read_parquet(WAR / "events" / f"{y}.parquet", columns=COLS)
		e["order"] = np.arange(len(e))
		first = e[e.pa == 1].groupby(["gid", "batteam", "lp"]).batter.transform("first")
		e = e[(e.pa == 1) & (e.iw == 0)].copy()
		e["starter_bat"] = (e.batter == first.reindex(e.index)).astype("int8")
		cls = e.ev0.astype(str) + np.where(e.gdp == 1, "_dp", "")
		e["lw"] = e.groupby(cls).dre.transform("mean")
		e["lw"] -= e.lw.mean()
		e["lead"] = np.where(e.top_bot == 0, e.score_v - e.score_h, e.score_h - e.score_v)
		e["home"] = (e.top_bot == 1).astype("int8")
		e["plat"] = (e.bathand.astype(str).str[0] != e.pithand.astype(str).str[0]).astype("int8")
		e["pos_pitch"] = [(y, p) in posp for p in e.pitcher]
		out.append(e[["season", "gid", "inning", "batteam", "pitteam", "batter", "pitcher", "starter_bat", "lw", "lead", "home", "plat", "pos_pitch", "we_pre_bat"]])
	d = pd.concat(out, ignore_index=True)
	d["lbin"] = np.digitize(d.lead, LEAD_EDGES).astype("int8")
	d["ibin"] = np.digitize(d.inning, [3.5, 6.5]).astype("int8")
	d["cell"] = (d.lbin * 3 + d.ibin).astype("int8")
	d["dec"] = np.where(d.we_pre_bat >= 0.97, 1, np.where(d.we_pre_bat <= 0.03, -1, 0)).astype("int8")
	d.to_parquet(cache, index=False)
	return d


def fit(d: pd.DataFrame, lam: float = 150.0, iters: int = 12, inter: bool = True) -> dict:
	"""Alternating ridge least squares; returns cell effects (21), the fitted residual and parts."""
	y = d.lw.to_numpy()
	bi = pd.factorize(d.season.astype(str) + d.batter)[0]
	pi = pd.factorize(d.season.astype(str) + d.pitcher)[0]
	ci = d.cell.to_numpy()
	X = np.column_stack([d.plat.to_numpy(), d.home.to_numpy()]).astype(float)
	b, p, cell, beta, g = np.zeros(bi.max() + 1), np.zeros(pi.max() + 1), np.zeros(21), np.zeros(2), 0.0
	nb, npp = np.bincount(bi), np.bincount(pi)
	mu = y.mean()
	for _ in range(iters):
		r = y - mu - p[pi] - cell[ci] - X @ beta
		bp = p[pi]
		# batter: minimise (r - b(1 + g p))^2 + lam b^2
		w = 1 + g * bp
		b = np.bincount(bi, r * w) / (np.bincount(bi, w * w) + lam)
		r = y - mu - b[bi] - cell[ci] - X @ beta
		w = 1 + g * b[bi]
		p = np.bincount(pi, r * w) / (np.bincount(pi, w * w) + lam)
		inter_t = b[bi] * p[pi]
		r = y - mu - b[bi] - p[pi] - X @ beta - (g * inter_t if inter else 0.0)
		cell = np.bincount(ci, r, minlength=21) / np.maximum(np.bincount(ci, minlength=21), 1)
		r = y - mu - b[bi] - p[pi] - cell[ci] - (g * inter_t if inter else 0.0)
		beta = np.linalg.lstsq(X - X.mean(0), r - r.mean(), rcond=None)[0]
		if inter:
			r = y - mu - b[bi] - p[pi] - cell[ci] - X @ beta
			g = float((r * inter_t).sum() / (inter_t * inter_t).sum())
		mu = float((y - b[bi] - p[pi] - cell[ci] - X @ beta - (g * inter_t if inter else 0.0)).mean())
	# centre cells to a PA-weighted zero so they are a pure context (zero-sum)
	n = np.bincount(ci, minlength=21)
	cbar = (cell * n).sum() / n.sum()
	cell = cell - cbar
	res = y - (mu + cbar) - b[bi] - p[pi] - X @ beta - g * b[bi] * p[pi]  # residual WITHOUT the cell term
	return {"cell": cell, "n": n, "res": res, "g": g, "beta": beta, "sd_b": float(b[nb >= 300].std()), "sd_p": float(p[npp >= 300].std())}


def cell_table(d: pd.DataFrame, f: dict, nb: int = 400) -> dict:
	"""Cell means of the residual with a bootstrap over games (player effects held fixed)."""
	gi = pd.factorize(d.gid)[0]
	ci = d.cell.to_numpy()
	G = gi.max() + 1
	S = np.zeros((G, 21))
	N = np.zeros((G, 21))
	np.add.at(S, (gi, ci), f["res"])
	np.add.at(N, (gi, ci), 1)
	est = S.sum(0) / np.maximum(N.sum(0), 1)
	bs = []
	for _ in range(nb):
		k = RNG.integers(0, G, G)
		bs.append(S[k].sum(0) / np.maximum(N[k].sum(0), 1))
	bs = np.array(bs)
	cent = (est * N.sum(0)).sum() / N.sum()
	out = {}
	for c in range(21):
		lab = f"lead {LEAD_LAB[c // 3]}, inn {INN_LAB[c % 3]}"
		out[lab] = [round(float(est[c] - cent), 4), round(float(np.percentile(bs[:, c], 2.5) - cent), 4), round(float(np.percentile(bs[:, c], 97.5) - cent), 4), int(N[:, c].sum())]
	return out


def dec_table(d: pd.DataFrame, res: np.ndarray) -> dict:
	gi = pd.factorize(d.gid)[0]
	out = {}
	for k, lab in ((1, "decided, batting team ahead (WE >= .97)"), (-1, "decided, batting team behind (WE <= .03)"), (0, "not decided")):
		m = d.dec.to_numpy() == k
		gs = np.bincount(gi[m], res[m], minlength=gi.max() + 1)
		gn = np.bincount(gi[m], minlength=gi.max() + 1)
		bs = []
		for _ in range(400):
			kk = RNG.integers(0, len(gs), len(gs))
			bs.append(gs[kk].sum() / max(gn[kk].sum(), 1))
		out[lab] = [round(float(gs.sum() / gn.sum()), 4), round(float(np.percentile(bs, 2.5)), 4), round(float(np.percentile(bs, 97.5)), 4), int(gn.sum())]
	return out


def rmse(x: np.ndarray) -> float:
	return float(np.sqrt(np.mean(x ** 2)))


def slope0(p: np.ndarray, y: np.ndarray) -> float:
	x, y = p - 81.0, y - 81.0
	return float((x * y).sum() / (x * x).sum())


def boot(f, n: int, nb: int = 2000) -> list[float]:
	v = [f(RNG.integers(0, n, n)) for _ in range(nb)]
	return [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]


def main() -> None:
	d = load()
	out = {}
	# ---------- A: size
	A = {}
	for lab, m in (("1998-2014", d.season <= 2014), ("2015-2025", d.season >= 2015)):
		x = d[m]
		A[lab] = {"share of PAs decided (ahead / behind)": [round(float((x.dec == 1).mean()), 4), round(float((x.dec == -1).mean()), 4)],
			"share of absolute credited batting runs earned in decided PAs": round(float(x.lw.abs()[x.dec != 0].sum() / x.lw.abs().sum()), 4),
			"PAs against position players pitching": int(x.pos_pitch.sum()), "mean run value per PA against them": round(float(x.lw[x.pos_pitch].mean()), 3)}
	out["A size"] = A
	# team-season net runs in decided states (offence minus defence), runs and wins per 162
	T = pd.read_parquet(SCR / "team.parquet").set_index(["season", "team"])
	off = d[d.dec != 0].groupby(["season", "batteam"]).lw.sum()
	dfn = d[d.dec != 0].groupby(["season", "pitteam"]).lw.sum()
	off.index.names = dfn.index.names = ["season", "team"]
	T["dec_net_runs"] = (off.reindex(T.index).fillna(0) - dfn.reindex(T.index).fillna(0))
	T["dec_net_w162"] = T.dec_net_runs * T.wpr * 162 / T.g
	season = T.index.get_level_values("season")
	test = np.flatnonzero((season >= 2015) & (season != 2020))
	train = np.flatnonzero(season <= 2014)
	A["team net decided-state runs: SD runs per team-season / corr with v2 wins"] = [round(float(T.dec_net_runs.std()), 2), round(float(np.corrcoef(T.dec_net_runs, T.v2)[0, 1]), 3)]
	# ---------- B: behaviour
	B = {}
	cells_fit = None
	for lab, m in (("1998-2014", d.season <= 2014), ("2015-2025", d.season >= 2015)):
		for var, mm in (("all PAs", m), ("batters who started the game", m & (d.starter_bat == 1)), ("position players pitching removed", m & ~d.pos_pitch),
				("started + no position-player pitching", m & (d.starter_bat == 1) & ~d.pos_pitch)):
			x = d[mm].reset_index(drop=True)
			f = fit(x)
			if lab == "1998-2014" and var == "all PAs":
				cells_fit = f["cell"].copy()
			ct = cell_table(x, f)
			B[f"{lab}, {var}"] = {"interaction g (per unit of batter x pitcher effect)": round(f["g"], 3), "SD batter / pitcher effect (300+ PA)": [round(f["sd_b"], 4), round(f["sd_p"], 4)],
				"cells [effect runs/PA, 2.5%, 97.5%, PAs]": {k: v for k, v in ct.items() if ("inn 7+" in k) or k.startswith("lead >=6") or k.startswith("lead <=-6")},
				"by decided state [runs/PA vs all-PA mean, 2.5%, 97.5%, PAs]": dec_table(x, f["res"])}
			if var == "all PAs":
				f0 = fit(x, inter=False)
				B[f"{lab}, {var}"]["lead >=6, inn 7+ WITHOUT the interaction term"] = round(float(f0["cell"][6 * 3 + 2]), 4)
			print(lab, var, B[f"{lab}, {var}"]["cells [effect runs/PA, 2.5%, 97.5%, PAs]"].get("lead >=6, inn 7+"), flush=True)
			del x, f
	out["B behaviour"] = B
	# ---------- C: treatments on team totals
	C = {}
	beta = cells_fit[d.cell.to_numpy()]  # fit-era bin effects applied everywhere
	# C1: hitters' credit = lw - beta (a team batting in coasting cells gets beta back); pitchers mirror
	o1 = pd.Series(-beta).groupby([d.season, d.batteam]).sum()
	p1 = pd.Series(beta).groupby([d.season, d.pitteam]).sum()
	o1.index.names = p1.index.names = ["season", "team"]
	T["C1_runs"] = o1.reindex(T.index).fillna(0) + p1.reindex(T.index).fillna(0)
	T["C1"] = T.C1_runs * T.wpr * 162 / T.g
	# C2: net decided runs removed; price refitted on 1998-2014 real wins; control = plain v2 refitted the same way
	def refit(pred: pd.Series) -> float:
		x, y = pred.to_numpy()[train] - 81, T.real.to_numpy()[train] - 81
		return float((x * y).sum() / (x * x).sum())
	k0 = refit(T.v2)
	base = T.v2 - T.dec_net_w162
	k2 = refit(base)
	preds = {"v2": T.v2, "v2, price refitted 1998-2014 (control)": 81 + k0 * (T.v2 - 81), "C1 decided-game baseline (context, zero-sum)": T.v2 + T.C1,
		"C2 decided plays carry no wins, price refitted 1998-2014": 81 + k2 * (base - 81)}
	C["refitted price: control / C2"] = [round(k0, 3), round(k2, 3)]
	C["C1 change: SD wins per team-season, corr with v2 wins"] = [round(float(T.C1.std()), 3), round(float(np.corrcoef(T.C1, T.v2)[0, 1]), 3)]
	for name, p in preds.items():
		row = {}
		for lab, idx in (("1998-2014", train), ("2015-2025 ex 2020", test)):
			pp = p.to_numpy()[idx]
			o = np.argsort(pp)
			top = o[-len(o) // 10:]
			row[lab] = {f"RMSE vs {t}": round(rmse(pp - T[t].to_numpy()[idx]), 3) for t in ("real", "N0", "N2x")}
			row[lab]["calibration slope (real on pred) [est, 95%]"] = [round(slope0(pp, T.real.to_numpy()[idx]), 3)] + boot(lambda i: slope0(pp[i], T.real.to_numpy()[idx][i]), len(pp))
			row[lab]["top tenth: actual - predicted"] = round(float((T.real.to_numpy()[idx][top] - pp[top]).mean()), 2)
			if name != "v2":
				for t in ("real", "N0", "N2x"):
					a, b0 = pp - T[t].to_numpy()[idx], T.v2.to_numpy()[idx] - T[t].to_numpy()[idx]
					row[lab][f"RMSE change vs v2, target {t} [est, 95%]"] = [round(rmse(a) - rmse(b0), 3)] + boot(lambda i: rmse(a[i]) - rmse(b0[i]), len(a))
		C[name] = row
	out["C treatments"] = C
	# ---------- players: who would lose most under C2 (2025, our own credit, runs)
	ppl = pd.read_csv(WAR / "retrosheet" / "allplayers.zip", usecols=["id", "last", "first"], dtype=str).drop_duplicates("id").set_index("id")
	nm = lambda i: f"{ppl.loc[i, 'first']} {ppl.loc[i, 'last']}" if i in ppl.index else i
	x = d[(d.season == 2025)]
	h = x.groupby("batter").agg(pa=("lw", "size"), dec_runs=("lw", lambda s: s[x.loc[s.index, "dec"] != 0].sum()), dec_pa=("dec", lambda s: (s != 0).sum()))
	h = h[h.pa >= 400].sort_values("dec_runs")
	out["2025 hitters (400+ PA): batting runs above average earned in decided states, most / least [name, runs, decided PAs]"] = [[nm(i), round(r.dec_runs, 1), int(r.dec_pa)] for i, r in pd.concat([h.tail(5)[::-1], h.head(5)]).iterrows()]
	out["SD across 400+ PA hitters of decided-state runs, 2015-2025"] = round(float(d[(d.season >= 2015) & (d.dec != 0)].groupby(["season", "batter"]).lw.sum().reindex(d[d.season >= 2015].groupby(["season", "batter"]).size().pipe(lambda s: s[s >= 400]).index).fillna(0).std()), 2)
	(RES / "coast.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps({k: out[k] for k in ("A size", "C treatments")}, indent=1)[:5000])


if __name__ == "__main__":
	main()
