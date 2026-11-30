"""Count ledger, step 4: the catcher's share of the count (M3).

Run from the worktree root:  python3 poc/value-discovery/agents/count-ledger/catcher.py
Reads scratch/pa_<year>.parquet. Prints a log; writes results/catcher_*.csv.

Per season, one row per plate appearance, three outcomes from the defence's side (runs
saved, positive = good for the pitching team):
  called : run swings of the pitches the batter took (ball / called strike), i.e. the
           pitches the umpire judged; includes ball four and called strike three
  battle : run swings of every pitch before the last one
  total  : the whole PA
Model: outcome = pitcher + batter + catcher + plate umpire + home/away + noise, all
effects fitted together by ridge regression (each effect shrunk toward zero; the penalty
is in "PAs of prior": pitcher 150, batter 150, umpire 600, catcher 600, fixed before
looking at any result; catcher 150 and 2400 are run as a sensitivity check on the fit era).
The catcher's credit is his effect x the PAs he caught; each pitcher he caught is debited
the same amount PA by PA, so the battery total does not change.
"""
from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
from pathlib import Path

import numpy as np
import pandas as pd
import scipy.sparse as sp

HERE = Path("poc/value-discovery/agents/count-ledger")
SCR, RES = HERE / "scratch", HERE / "results"
RNG = np.random.default_rng(20261130)
NBOOT = 400
LAM = {"pitcher": 150.0, "batter": 150.0, "ump": 600.0, "f2": 600.0}
import sys

# variant "within": pitcher effects almost unshrunk (penalty 1 PA), so a catcher is judged only by how the
# same pitcher did with him versus with his team's other catchers that season
WITHIN = len(sys.argv) > 1 and sys.argv[1] == "within"
if WITHIN:
	LAM["pitcher"] = 1.0
TAG = "w_" if WITHIN else ""
OUT = ["calledc", "called", "battle", "total"]
COLS = ["season", "gid", "date", "pitteam", "batter", "pitcher", "f2", "ump", "top_bot", "ok", "calledc", "called", "battle", "total"]


def fit(d: pd.DataFrame, lam_c: float):
	"""Ridge fit; returns dict group -> DataFrame(index id, columns OUT) of effects."""
	n = len(d)
	blocks, names, pen = [], [], []
	for g in ("pitcher", "batter", "ump", "f2"):
		code, ids = pd.factorize(d[g])
		blocks.append(sp.csr_matrix((np.ones(n), (np.arange(n), code)), shape=(n, len(ids))))
		names.append((g, ids))
		pen.append(np.full(len(ids), lam_c if g == "f2" else LAM[g]))
	fixed = np.column_stack([np.ones(n), (d.top_bot == 0).to_numpy(float)])
	X = sp.hstack(blocks + [sp.csr_matrix(fixed)]).tocsr()
	A = (X.T @ X).toarray()
	A[np.diag_indices_from(A)] += np.concatenate(pen + [np.full(2, 1e-6)])
	Y = d[OUT].to_numpy(float)
	B = np.linalg.solve(A, X.T @ Y)
	res, at = {}, 0
	for g, ids in names:
		res[g] = pd.DataFrame(B[at:at + len(ids)], index=ids, columns=OUT)
		at += len(ids)
	return res


def boot_r(x, y, cl):
	x, y = np.asarray(x, float), np.asarray(y, float)
	if len(x) < 8:
		return np.nan, np.nan, np.nan, len(x)
	r = np.corrcoef(x, y)[0, 1]
	ids, inv = np.unique(cl, return_inverse=True)
	mem = [np.flatnonzero(inv == i) for i in range(len(ids))]
	rs = []
	for _ in range(NBOOT):
		ix = np.concatenate([mem[i] for i in RNG.integers(0, len(ids), len(ids))])
		rs.append(np.corrcoef(x[ix], y[ix])[0, 1])
	lo, hi = np.nanpercentile(rs, [2.5, 97.5])
	return r, lo, hi, len(x)


def season(year: int):
	d = pd.read_parquet(SCR / f"pa_{year}.parquet", columns=COLS)
	d = d[d.ok & d.f2.notna()].copy()
	d["ump"] = d.ump.fillna("unknown")
	for c in OUT:
		d[c] = -(d[c] - d[c].mean())  # defence's side, league-centred
	gkey = d.date.astype(np.int64) * 10 + d.gid.str[-1].astype(int)
	d["h"] = gkey.groupby(d.pitteam).rank(method="dense").astype(int) % 2
	cat, pit = [], []
	for tag, m, lams in (("full", np.ones(len(d), bool), (600.0, 150.0, 2400.0)), ("a", (d.h == 1).to_numpy(), (600.0,)), ("b", (d.h == 0).to_numpy(), (600.0,))):
		x = d[m]
		for lam_c in lams:
			r = fit(x, lam_c)
			suffix = tag if lam_c == 600.0 else f"{tag}_lam{int(lam_c)}"
			c = r["f2"].add_prefix("eff_").add_suffix("_" + suffix)
			if lam_c == 600.0:
				c[f"n_{tag}"] = x.groupby("f2").size()
				c = c.join(x.groupby("f2")[OUT].mean().add_prefix("raw_").add_suffix("_" + tag))
				p = r["pitcher"].add_prefix("eff_").add_suffix("_" + tag)
				p[f"n_{tag}"] = x.groupby("pitcher").size()
				p = p.join(x.groupby("pitcher")[OUT].mean().add_prefix("raw_").add_suffix("_" + tag))
				if tag == "full":
					# the mean catcher effect each pitcher threw to (what the split takes from / gives to him)
					for o in OUT:
						p[f"catcher_help_{o}"] = x.f2.map(r["f2"][o]).groupby(x.pitcher).mean()
				pit.append(p)
			cat.append(c)
	cat = pd.concat(cat, axis=1)
	pit = pd.concat(pit, axis=1)
	# staff quality seen without the catcher: each of his pitchers' raw rate with OTHER catchers that season
	pc = d.groupby(["pitcher", "f2"])[OUT].agg(["sum", "size"])
	for c in OUT:
		tot = d.groupby("pitcher")[c].agg(["sum", "size"])
		s = pc[c].join(tot, on="pitcher", rsuffix="_p")
		s["other_n"] = s.size_p - s["size"]
		s["other_rate"] = np.where(s.other_n > 0, (s.sum_p - s["sum"]) / s.other_n.clip(lower=1), np.nan)
		w = s["size"] * (s.other_n >= 30)
		cat[f"staff_other_{c}"] = (s.other_rate.fillna(0) * w).groupby(level="f2").sum() / w.groupby(level="f2").sum()
	cteam = d.groupby("f2").pitteam.agg(["nunique", "first"])
	cat["nteam"], cat["team"] = cteam["nunique"], cteam["first"]
	pteam = d.groupby("pitcher").pitteam.agg(["nunique", "first"])
	pit["nteam"], pit["team"] = pteam["nunique"], pteam["first"]
	cat["season"] = pit["season"] = year
	return cat.reset_index(names="player"), pit.reset_index(names="player")


def pairs(t: pd.DataFrame) -> pd.DataFrame:
	t = t[t.season != 2020]
	n = t.copy()
	n["season"] -= 1
	p = t.merge(n, on=["season", "player"], suffixes=("", "_n"))
	p = p[p.season != 2019].copy()
	p["mover"] = (p.nteam == 1) & (p.nteam_n == 1) & (p.team != p.team_n)
	p["stayer"] = (p.nteam == 1) & (p.nteam_n == 1) & (p.team == p.team_n)
	return p


def main():
	years = sorted(int(f.stem[3:]) for f in SCR.glob("pa_*.parquet"))
	cats, pits = [], []
	for y in years:
		if pd.read_parquet(SCR / f"pa_{y}.parquet", columns=["ok"]).ok.sum() == 0:
			continue
		fc, fp = SCR / f"cat_{TAG}{y}.parquet", SCR / f"pit_{TAG}{y}.parquet"
		if fc.exists() and fp.exists():  # per-season cache so an interrupted run resumes
			c, p = pd.read_parquet(fc), pd.read_parquet(fp)
		else:
			c, p = season(y)
			c.to_parquet(fc, index=False)
			p.to_parquet(fp, index=False)
		cats.append(c)
		pits.append(p)
		print(y, "catchers", len(c), "pitchers", len(p), flush=True)
	cat, pit = pd.concat(cats, ignore_index=True), pd.concat(pits, ignore_index=True)
	cat["era"] = np.where(cat.season <= 2014, "fit", "test")
	rows = []
	cp = pairs(cat)
	cp["era"] = np.where(cp.season + 1 <= 2014, "fit", "test")
	for o in OUT:
		for era in ("fit", "test"):
			h = cat[(cat.era == era) & (cat.season != 2020) & (cat.n_a >= 1500) & (cat.n_b >= 1500)]
			for kind in ("eff", "raw"):
				r, lo, hi, n = boot_r(h[f"{kind}_{o}_a"], h[f"{kind}_{o}_b"], h.player)
				rows.append(dict(outcome=o, era=era, test="split-half", value=kind, r=r, lo=lo, hi=hi, n=n))
			q = cp[(cp.era == era) & (cp.n_full >= 2500) & (cp.n_full_n >= 2500)]
			for grp, qq in (("year-to-year all", q), ("year-to-year movers", q[q.mover]), ("year-to-year stayers", q[q.stayer])):
				for kind in ("eff", "raw"):
					r, lo, hi, n = boot_r(qq[f"{kind}_{o}_full"], qq[f"{kind}_{o}_full_n"], qq.player)
					rows.append(dict(outcome=o, era=era, test=grp, value=kind, r=r, lo=lo, hi=hi, n=n))
			# teammate invariance: does the catcher's number just mirror how his pitchers do without him?
			f = cat[(cat.era == era) & (cat.season != 2020) & (cat.n_full >= 2500)]
			f = f[f[f"staff_other_{o}"].notna()]
			for kind in ("eff", "raw"):
				r, lo, hi, n = boot_r(f[f"{kind}_{o}_full"], f[f"staff_other_{o}"], f.player)
				rows.append(dict(outcome=o, era=era, test="corr with staff's results without him", value=kind, r=r, lo=lo, hi=hi, n=n))
	# sensitivity to the catcher penalty, fit era only, year-to-year on 'called'
	for lam in (150, 2400):
		q = cp[(cp.era == "fit") & (cp.n_full >= 2500) & (cp.n_full_n >= 2500)]
		r, lo, hi, n = boot_r(q[f"eff_battle_full_lam{lam}"], q[f"eff_battle_full_lam{lam}_n"], q.player)
		rows.append(dict(outcome="battle", era="fit", test=f"year-to-year all, catcher penalty {lam}", value="eff", r=r, lo=lo, hi=hi, n=n))
	res = pd.DataFrame(rows).round(3)
	res.to_csv(RES / f"catcher_{TAG}tests.csv", index=False)
	pd.set_option("display.width", 250, "display.max_rows", 500)
	print(res.to_string())

	# size of the effect in runs
	for era in ("fit", "test"):
		f = cat[(cat.era == era) & (cat.season != 2020) & (cat.n_full >= 2500)]
		for o in OUT:
			runs = f[f"eff_{o}_full"] * f.n_full
			print(f"{era} {o}: regular catchers n={len(f)}; shrunk catcher runs per season sd {runs.std():.1f}, p5 {runs.quantile(.05):+.1f}, p95 {runs.quantile(.95):+.1f}; per 4500 PA sd {4500 * f[f'eff_{o}_full'].std():.1f}")
	print("sd of shrunk 'called' catcher effect x4500 by season:")
	f = cat[cat.n_full >= 2500]
	print((f.groupby("season").eff_called_full.std() * 4500).round(1).to_dict())

	# pitcher side: does taking the catcher out make a pitcher's count value more portable?
	for o in OUT:
		pit[f"adj_{o}"] = pit[f"raw_{o}_full"] - pit[f"catcher_help_{o}"]
	pp = pairs(pit)
	pp["era"] = np.where(pp.season + 1 <= 2014, "fit", "test")
	prow = []
	for o in ("calledc", "battle"):
		for era in ("fit", "test"):
			q = pp[(pp.era == era) & (pp.n_full >= 300) & (pp.n_full_n >= 300)]
			for grp, qq in (("movers", q[q.mover]), ("stayers", q[q.stayer])):
				for a, b, lab in ((f"raw_{o}_full", f"raw_{o}_full_n", "raw -> next raw"), (f"adj_{o}", f"raw_{o}_full_n", "catcher-removed -> next raw"),
								  (f"adj_{o}", f"adj_{o}_n", "catcher-removed -> next catcher-removed")):
					r, lo, hi, n = boot_r(qq[a], qq[b], qq.player)
					prow.append(dict(outcome=o, era=era, group=grp, pair=lab, r=r, lo=lo, hi=hi, n=n))
			# paired bootstrap of the difference for movers
			qq = q[q.mover]
			ids, inv = np.unique(qq.player.to_numpy(), return_inverse=True)
			mem = [np.flatnonzero(inv == i) for i in range(len(ids))]
			x1, x2, yy = qq[f"raw_{o}_full"].to_numpy(), qq[f"adj_{o}"].to_numpy(), qq[f"raw_{o}_full_n"].to_numpy()
			y2 = qq[f"adj_{o}_n"].to_numpy()
			ds = []
			for _ in range(NBOOT):
				ix = np.concatenate([mem[i] for i in RNG.integers(0, len(ids), len(ids))])
				ds.append(np.corrcoef(x2[ix], y2[ix])[0, 1] - np.corrcoef(x1[ix], yy[ix])[0, 1])
			print(f"pitcher movers {o} {era}: r(catcher-removed, next catcher-removed) - r(raw, next raw) = {np.corrcoef(x2, y2)[0, 1] - np.corrcoef(x1, yy)[0, 1]:+.3f} ({np.percentile(ds, 2.5):+.3f}, {np.percentile(ds, 97.5):+.3f}) n={len(qq)}")
	prow = pd.DataFrame(prow).round(3)
	prow.to_csv(RES / f"catcher_{TAG}pitcher_portability.csv", index=False)
	print(prow.to_string())
	big = pit[pit.n_full >= 300]
	print("catcher help per pitcher-season (>=300 BF), runs per 700 BF, mean abs / p95 abs:", {o: (round(700 * big[f"catcher_help_{o}"].abs().mean(), 2), round(700 * big[f"catcher_help_{o}"].abs().quantile(.95), 2)) for o in OUT})

	# leaderboard 2025, our stat
	f = cat[(cat.season == 2025) & (cat.n_full >= 1500)].copy()
	f["strike_call_runs"] = f.eff_calledc_full * f.n_full
	f["called_runs"] = f.eff_called_full * f.n_full
	f["battle_runs"] = f.eff_battle_full * f.n_full
	b = pd.concat([f.nlargest(10, "battle_runs"), f.nsmallest(10, "battle_runs").iloc[::-1]])[["player", "team", "n_full", "strike_call_runs", "called_runs", "battle_runs"]].round(1)
	b.to_csv(RES / f"leaders_2025_catcher_{TAG}battle.csv", index=False)
	print(b.to_string(index=False))


if __name__ == "__main__":
	main()
