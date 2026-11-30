"""Idea 3: events have different exchange rates (FP3), following FP3's declared protocol (one cell design).

PA rows (Retrosheet via the prior study's events, intentional walks dropped). Cells: inning (1-8, 9+) x half x
batting-team lead clipped to +-4 x 24 base-out states. Common cell weights = share of all 1998-2014 PAs.
Event classes: K, OUT (other outs incl. FC), GDP, SF, SH, BBHBP, 1B, 2B, 3B, HR, ROE. For each class and cell
the mean `dwe` (win expectancy change, batting side) and `dre` (run expectancy change); a cell with under 20
events borrows the class's mean over lead within inning-half-base-out; cells where the class never happens
drop out of that class's average (coverage reported). Each class is compared with the OUT class on the same
cells and weights: d_we, d_re. Runs per win of the event = d_re / d_we.
Premium (runs) of an event = d_we / lam - d_re, lam = frequency-weighted least-squares wins per run over
classes (the league's average exchange rate), so the premium is what the event's win value is worth beyond
its run value at the average rate; centred to zero over all PAs (zero-sum). Hitters earn the premium of their
events, pitchers the negative of what they allowed. All weights fitted on 1998-2014; applied to 2015-2025.
Interval for the HR-minus-walk gap: delete-one jackknife over 50 random groups of games (cell weights held
fixed, so too narrow by that much). Era check: the same table fitted on 1998-2005, 2006-2014, 2015-2025.
Run from the worktree root:  nice -n 19 python3 poc/value-discovery/agents/r3-test-shape/exch.py
"""
from __future__ import annotations

import json
import pathlib
import zlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
RES = HERE / "results"
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
RNG = np.random.default_rng(20261130)
CLS = ["OUT", "K", "GDP", "SF", "SH", "BBHBP", "1B", "2B", "3B", "HR", "ROE"]
NG = 50
NC = 9 * 2 * 9 * 24


def load() -> pd.DataFrame:
	cache = SCR / "pa_exch.parquet"
	if cache.exists():
		return pd.read_parquet(cache)
	out = []
	for y in range(1998, 2026):
		e = pd.read_parquet(WAR / "events" / f"{y}.parquet", columns=["season", "gid", "inning", "top_bot", "batteam", "pitteam", "batter", "pitcher", "pa", "iw", "ev0", "gdp", "s_pre", "dre", "dwe", "score_v", "score_h"])
		e = e[(e.pa == 1) & (e.iw == 0) & (e.s_pre < 24)].copy()
		ev = e.ev0.astype(str)
		c = np.select([e.gdp == 1, ev == "K", ev.isin(["BB", "HBP"]), ev == "1B", ev == "2B", ev == "3B", ev == "HR", ev == "ROE", ev == "SF", ev == "SH"],
			["GDP", "K", "BBHBP", "1B", "2B", "3B", "HR", "ROE", "SF", "SH"], "OUT")
		e["cls"] = pd.Categorical(c, categories=CLS).codes.astype("int8")
		lead = np.where(e.top_bot == 0, e.score_v - e.score_h, e.score_h - e.score_v).clip(-4, 4) + 4
		e["cell"] = ((np.minimum(e.inning, 9) - 1) * 2 + e.top_bot) * 9 * 24 + lead * 24 + e.s_pre
		e["cell0"] = ((np.minimum(e.inning, 9) - 1) * 2 + e.top_bot) * 24 + e.s_pre  # lead marginalised
		e["grp"] = np.array([zlib.crc32(g.encode()) % NG for g in e.gid], dtype="int8")
		out.append(e[["season", "gid", "batteam", "pitteam", "batter", "pitcher", "cls", "cell", "cell0", "grp", "dre", "dwe"]])
	d = pd.concat(out, ignore_index=True)
	d["cell"] = d.cell.astype("int32")
	d["cell0"] = d.cell0.astype("int16")
	d.to_parquet(cache, index=False)
	return d


def sums(d: pd.DataFrame) -> np.ndarray:
	"""[group, class, cell, (n, sum dwe, sum dre)]"""
	S = np.zeros((NG, len(CLS), NC, 3))
	idx = (d.grp.to_numpy().astype(np.int64) * len(CLS) + d.cls.to_numpy()) * NC + d.cell.to_numpy()
	for k, v in enumerate([np.ones(len(d)), d.dwe.to_numpy(), d.dre.to_numpy()]):
		S[..., k] = np.bincount(idx, v, minlength=NG * len(CLS) * NC).reshape(NG, len(CLS), NC)
	return S


def table(S: np.ndarray, w: np.ndarray) -> dict:
	"""Situation-averaged d_we, d_re per class against OUT, from summed cells S [class, cell, 3]."""
	n = S[..., 0]
	# borrow over lead for thin cells: marginal over the 9 lead levels within inning-half-base-out
	Sm = S.reshape(len(CLS), 18, 9, 24, 3).sum(2, keepdims=True)
	Sb = np.broadcast_to(Sm, (len(CLS), 18, 9, 24, 3)).reshape(len(CLS), NC, 3)
	use = np.where((n >= 20)[..., None], S, Sb)
	nn = use[..., 0]
	mwe = np.where(nn > 0, use[..., 1] / np.maximum(nn, 1), np.nan)
	mre = np.where(nn > 0, use[..., 2] / np.maximum(nn, 1), np.nan)
	o = CLS.index("OUT")
	res = {}
	for c, name in enumerate(CLS):
		ok = np.isfinite(mwe[c]) & np.isfinite(mwe[o]) & (w > 0)
		ww = w[ok] / w[ok].sum()
		dwe = float((ww * (mwe[c][ok] - mwe[o][ok])).sum())
		dre = float((ww * (mre[c][ok] - mre[o][ok])).sum())
		res[name] = {"d_we": dwe, "d_re": dre, "coverage": float(w[ok].sum() / w.sum()), "n": float(n[c].sum())}
	return res


def main() -> None:
	d = load()
	out = {}
	fit = d.season <= 2014
	w = np.bincount(d.cell[fit], minlength=NC).astype(float)
	S_fit = sums(d[fit])
	tab = table(S_fit.sum(0), w)
	freq = np.array([tab[c]["n"] for c in CLS])
	dwe = np.array([tab[c]["d_we"] for c in CLS])
	dre = np.array([tab[c]["d_re"] for c in CLS])
	lam = float((freq * dwe * dre).sum() / (freq * dre * dre).sum())
	prem = dwe / lam - dre  # runs, vs OUT
	out["average exchange rate (runs per win, least squares over events), 1998-2014"] = round(1 / lam, 3)
	out["1998-2014 table: runs per win of each event vs an out, premium (runs per event at the average rate), coverage of states"] = {
		c: [round(tab[c]["d_re"] / tab[c]["d_we"], 2) if abs(tab[c]["d_we"]) > 1e-6 else None, round(float(prem[i]), 4), round(tab[c]["coverage"], 3)] for i, c in enumerate(CLS)}
	# jackknife over game groups for the HR - walk gap in runs per win
	hr, bb = CLS.index("HR"), CLS.index("BBHBP")
	def gap(t):
		return t["HR"]["d_re"] / t["HR"]["d_we"] - t["BBHBP"]["d_re"] / t["BBHBP"]["d_we"]
	g0 = gap(tab)
	tot = S_fit.sum(0)
	jk = np.array([gap(table(tot - S_fit[k], w)) for k in range(NG)])
	se = float(np.sqrt((NG - 1) / NG * ((jk - jk.mean()) ** 2).sum()))
	out["HR minus walk, runs per win, 1998-2014 [est, 95% jackknife]"] = [round(g0, 3), round(g0 - 1.96 * se, 3), round(g0 + 1.96 * se, 3)]
	era = {}
	for lab, m in (("1998-2005", d.season <= 2005), ("2006-2014", (d.season >= 2006) & (d.season <= 2014)), ("2015-2025", d.season >= 2015)):
		S = sums(d[m])
		t = table(S.sum(0), w)
		tt = S.sum(0)
		jk = np.array([gap(table(tt - S[k], w)) for k in range(NG)])
		se = float(np.sqrt((NG - 1) / NG * ((jk - jk.mean()) ** 2).sum()))
		era[lab] = {"runs per win by event": {c: round(t[c]["d_re"] / t[c]["d_we"], 2) for c in CLS if abs(t[c]["d_we"]) > 1e-6}, "HR - walk [est, 95%]": [round(gap(t), 3), round(gap(t) - 1.96 * se, 3), round(gap(t) + 1.96 * se, 3)],
			"order of runs per win (low to high)": sorted([c for c in ["1B", "2B", "3B", "HR", "BBHBP"]], key=lambda c: t[c]["d_re"] / t[c]["d_we"])}
	out["era check (same cell weights)"] = era
	del S_fit
	# ---------- player and team premium with the 1998-2014 premiums
	pr = prem[d.cls.to_numpy()]
	pr = pr - pd.Series(pr).groupby(d.season.to_numpy()).transform("mean").to_numpy()  # zero-sum per season
	d["prem"] = pr
	T = pd.read_parquet(SCR / "team.parquet").set_index(["season", "team"])
	o = d.groupby(["season", "batteam"]).prem.sum()
	p = d.groupby(["season", "pitteam"]).prem.sum()
	o.index.names = p.index.names = ["season", "team"]
	T["prem_runs"] = o.reindex(T.index).fillna(0) - p.reindex(T.index).fillna(0)
	T["prem_w"] = T.prem_runs * T.wpr * 162 / T.g
	season = T.index.get_level_values("season")
	test = np.flatnonzero((season >= 2015) & (season != 2020))
	train = np.flatnonzero(season <= 2014)
	rm = lambda x: float(np.sqrt(np.mean(x ** 2)))
	def boot(f, n):
		v = [f(RNG.integers(0, n, n)) for _ in range(2000)]
		return [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
	ta = {"SD per team-season, wins per 162": round(float(T.prem_w.std()), 3)}
	for lab, idx in (("1998-2014", train), ("2015-2025 ex 2020", test)):
		x = T.prem_w.to_numpy()[idx]
		gg = (T.real - T.N0).to_numpy()[idx]
		ta[lab + ": corr with (actual - N0) / (actual - N2x)"] = [round(float(np.corrcoef(x, gg)[0, 1]), 3), round(float(np.corrcoef(x, (T.real - T.N2x).to_numpy()[idx])[0, 1]), 3)]
		ta[lab + ": slope of (actual - N0) on it [est, 95%]"] = [round(float((x * gg).sum() / (x * x).sum()), 3)] + boot(lambda i: (x[i] * gg[i]).sum() / (x[i] * x[i]).sum(), len(x))
		for t in ("real", "N0", "N2x"):
			a = (T.v2 + T.prem_w - T[t]).to_numpy()[idx]
			b0 = (T.v2 - T[t]).to_numpy()[idx]
			ta[f"{lab}: RMSE change vs {t} (v2 {rm(b0):.3f}) [est, 95%]"] = [round(rm(a) - rm(b0), 3)] + boot(lambda i: rm(a[i]) - rm(b0[i]), len(a))
		pp, yy = (T.v2 + T.prem_w).to_numpy()[idx] - 81, T.real.to_numpy()[idx] - 81
		ta[lab + ": calibration slope v2+premium (v2)"] = [round(float((pp * yy).sum() / (pp * pp).sum()), 3), round(float(((T.v2.to_numpy()[idx] - 81) * yy).sum() / ((T.v2.to_numpy()[idx] - 81) ** 2).sum()), 3)]
	out["team accounting (premium added to v2, per stint)"] = ta
	# hitters
	h = d.groupby(["season", "batter"]).agg(pa=("prem", "size"), prem=("prem", "sum"), hr=("cls", lambda s: (s == hr).mean()), bb=("cls", lambda s: (s == bb).mean())).reset_index()
	h = h[h.pa >= 400]
	hy = h.merge(h.assign(season=h.season - 1), on=["season", "batter"], suffixes=("", "_n"))
	pz = d.groupby(["season", "pitcher"]).agg(bf=("prem", "size"), prem=("prem", "sum")).reset_index()
	pz = pz[pz.bf >= 400]
	pz["prem"] = -pz.prem
	out["hitters 400+ PA: SD premium runs per season / year-to-year r / corr with HR rate / corr with walk rate"] = [round(float(h.prem.std()), 2), round(float(np.corrcoef(hy.prem, hy.prem_n)[0, 1]), 3), round(float(np.corrcoef(h.prem, h.hr)[0, 1]), 3), round(float(np.corrcoef(h.prem, h.bb)[0, 1]), 3)]
	out["pitchers 400+ BF: SD premium runs per season"] = round(float(pz.prem.std()), 2)
	ppl = pd.read_csv(WAR / "retrosheet" / "allplayers.zip", usecols=["id", "last", "first"], dtype=str).drop_duplicates("id").set_index("id")
	nm = lambda i: f"{ppl.loc[i, 'first']} {ppl.loc[i, 'last']}" if i in ppl.index else i
	h25 = h[h.season == 2025].sort_values("prem")
	out["2025 hitters, premium runs (our stat): top 5 / bottom 5"] = [[nm(r.batter), round(r.prem, 2)] for r in pd.concat([h25.tail(5)[::-1], h25.head(5)]).itertuples()]
	p25 = pz[pz.season == 2025].sort_values("prem")
	out["2025 pitchers, premium runs: top 3 / bottom 3"] = [[nm(r.pitcher), round(r.prem, 2)] for r in pd.concat([p25.tail(3)[::-1], p25.head(3)]).itertuples()]
	(RES / "exch.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
