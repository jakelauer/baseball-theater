"""P1 stage 2: score the other-half tables (run p1_build.py first).

Run from the worktree root:  python3 poc/value-discovery/agents/test-blocked/p1_score.py
Writes poc/value-discovery/agents/test-blocked/results/*.csv|json.

For each split scheme:
  * each system's projection of half B (half-A WAR rate x half-B playing time, summed by
    team STINT: a player's A rate counts for team T only if he earned it with T), with the
    ballast k chosen and one intercept + two slopes fitted on 1998-2014 only;
  * the team-only baseline T_B = a + b T_A (fitted on 1998-2014, both directions);
  * the noise floor sqrt(mean((T_A - T_B)^2)/2) from the random splits, and each scheme's
    own floor (whose excess over the random floor is talent drift);
  * headroom (base - err)/(base - floor) and misattribution sqrt(err^2 - floor^2);
  * placebos on ours (sequencing-neutral): teammate credit shuffle at q = 0.1 .. 1 (20
    seeds each), pooling a fraction f by playing time, and Gaussian noise centred within
    team; each keeps every team's half-A total;
  * the team-pooled (f = 1) version of every system, which splits "attribution" from
    "uses more of the team's information";
  * the reversal check (C17) per system.
Scored on 2015-2025 without 2020 (300 team-seasons), plus dev 2015-2019 / lockbox 2021-2025.
Intervals: 2,000 bootstrap resamples over team-seasons (seed 2026), the same resamples for
every system so differences are paired.
"""
from __future__ import annotations

import json
import zlib
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path("poc/value-discovery/agents/test-blocked")
SCR, RES = HERE / "scratch", HERE / "results"
SYSTEMS = ["fg_design", "br_design", "ours_seq", "ours_ctx", "seq_phi0", "seq_phi1"]
GRID = (25, 50, 100, 200, 400, 800)
TRAIN_END = 2014
TEST = [y for y in range(2015, 2026) if y != 2020]
DEV, LOCK = [y for y in TEST if y <= 2019], [y for y in TEST if y >= 2021]
QS = (0.1, 0.25, 0.5, 0.75, 1.0)
FS = (0.25, 0.5, 1.0)
SIGMAS = (0.5, 1.0, 2.0)  # WAR of noise per 600 PA (hitters) or 600 outs (pitchers)
SEEDS = range(1, 21)
NB = 2000
KEY = ["split", "dir", "season", "team"]


class Scheme:
	"""Arrays for one split scheme, aligned so team sums are np.bincount calls."""

	def __init__(self, name: str) -> None:
		self.name = name
		P = pd.read_parquet(SCR / f"players_{name}.parquet")
		T = pd.read_parquet(SCR / f"teams_{name}.parquet")
		T = T[T.season != 2020].reset_index(drop=True)
		P = P[P.season != 2020]
		self.T = T
		tid = pd.Series(np.arange(len(T)), index=pd.MultiIndex.from_frame(T[KEY]))
		self.parts = {}
		for part in ("pos", "pit"):
			p = P[P.part == part].reset_index(drop=True)
			p["tid"] = tid.reindex(pd.MultiIndex.from_frame(p[KEY])).to_numpy()
			p = p[p.tid.notna()].reset_index(drop=True)
			p["tid"] = p.tid.astype(int)
			self.parts[part] = p
		self.y = T.T_B.to_numpy()
		self.scale = 162.0 / T.g_B.to_numpy()
		self.train = (T.season <= TRAIN_END).to_numpy()
		self.test = T.season.isin(TEST).to_numpy()
		ts = T[self.test].groupby(["season", "team"]).ngroup()
		self.ts_id = np.full(len(T), -1)
		self.ts_id[self.test] = ts.to_numpy()
		self.ts_keys = T[self.test].drop_duplicates(["season", "team"]).sort_values(["season", "team"])[["season", "team"]].reset_index(drop=True)

	def project(self, part: str, war: np.ndarray, k: float, carry: bool = False) -> np.ndarray:
		p = self.parts[part]
		pa, pb = p.pt_A.to_numpy(np.float64), p.pt_B.to_numpy(np.float64)
		rate = war / (pa + k)
		if carry:
			# a rate carried over: a player with no half-A time on this team uses his half-A
			# rate from his other team(s) that season (labelled as such, never team credit)
			keys = [p.split, p.dir, p.season, p.player]
			sw = pd.Series(war).groupby(keys).transform("sum").to_numpy()
			spt = p.pt_A.groupby(keys).transform("sum").to_numpy()
			rate = np.where(pa > 0, rate, sw / (spt + k))
		return np.bincount(p.tid.to_numpy(), weights=pb * rate, minlength=len(self.T)) * self.scale

	def errors(self, pos: np.ndarray, pit: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
		"""Fit y = a + b pos + c pit on training rows; squared error per row and the betas."""
		X = np.column_stack([np.ones(len(self.y)), pos, pit])
		beta, *_ = np.linalg.lstsq(X[self.train], self.y[self.train], rcond=None)
		return (X @ beta - self.y) ** 2, beta

	def per_ts(self, sq: np.ndarray, mask: np.ndarray | None = None) -> np.ndarray:
		"""Mean squared error per test team-season (over splits and directions)."""
		m = self.test if mask is None else (self.test & mask)
		s = np.bincount(self.ts_id[m], weights=sq[m], minlength=len(self.ts_keys))
		n = np.bincount(self.ts_id[m], minlength=len(self.ts_keys))
		return s / np.maximum(n, 1)


def choose_k(s: Scheme, part: str, war: np.ndarray, carry: bool = False) -> int:
	best = max((np.corrcoef(s.project(part, war, k, carry)[s.train], s.y[s.train])[0, 1], k) for k in GRID)
	return best[1]


def within_team(p: pd.DataFrame, x: np.ndarray, mask: np.ndarray) -> np.ndarray:
	"""x with its team-group total spread back by half-A playing time (team total -> 0)."""
	tid = p.tid.to_numpy()
	pt = np.where(mask, p.pt_A.to_numpy(np.float64), 0.0)
	tot = np.bincount(tid, weights=np.where(mask, x, 0.0))
	ptt = np.bincount(tid, weights=pt)
	return np.where(mask, x - pt * (tot / np.maximum(ptt, 1e-9))[tid], 0.0)


def shuffle_within(tid: np.ndarray, x: np.ndarray, mask: np.ndarray, rng: np.random.Generator) -> np.ndarray:
	"""Permute x among rows of the same team group (rows outside mask keep their value)."""
	idx = np.flatnonzero(mask)
	g = tid[idx]
	a = idx[np.lexsort((np.arange(len(idx)), g))]
	b = idx[np.lexsort((rng.random(len(idx)), g))]
	out = x.copy()
	out[a] = x[b]
	return out


def misattr_size(p: pd.DataFrame, delta: np.ndarray, min_pt: float = 50.0) -> float:
	"""Playing-time-weighted RMS of a credit change per 600 PA (or 600 outs), among players
	with at least `min_pt` in half A: sqrt(sum(delta^2 / pt) / sum(pt)) x 600."""
	pt = p.pt_A.to_numpy(np.float64)
	m = pt >= min_pt
	return float(600 * np.sqrt((delta[m] ** 2 / pt[m]).sum() / pt[m].sum()))


def boot_idx(n: int) -> np.ndarray:
	return np.random.default_rng(2026).integers(0, n, (NB, n))


def ci(v: np.ndarray) -> list[float]:
	return [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]


def score_scheme(s: Scheme, floor_ts: np.ndarray | None) -> dict:
	out: dict = {"scheme": s.name, "team_season_rows_test": int(s.test.sum()), "team_seasons_test": len(s.ts_keys)}
	idx = boot_idx(len(s.ts_keys))
	season = s.ts_keys.season.to_numpy()
	masks = {"all": np.ones(len(season), bool), "dev": np.isin(season, DEV), "lockbox": np.isin(season, LOCK)}
	ts_err: dict[str, np.ndarray] = {}
	# --- team-only baseline and this scheme's own floor
	T = s.T
	Xb = np.column_stack([np.ones(len(T)), T.T_A])
	bb, *_ = np.linalg.lstsq(Xb[s.train], s.y[s.train], rcond=None)
	ts_err["team-only baseline"] = s.per_ts((Xb @ bb - s.y) ** 2)
	out["baseline_slope_b"] = round(float(bb[1]), 3)
	own_floor = s.per_ts(((T.T_A - T.T_B) ** 2 / 2).to_numpy())
	out["churn_pa_mean_test"] = round(float(T.churn_pa[s.test].mean()), 3)
	out["churn_outs_mean_test"] = round(float(T.churn_outs[s.test].mean()), 3)
	# --- systems
	ks, betas, cleanwar = {}, {}, {}
	for sysn in SYSTEMS:
		proj, kk = {}, {}
		for part in ("pos", "pit"):
			w = s.parts[part][sysn].to_numpy(np.float64)
			kk[part] = choose_k(s, part, w)
			proj[part] = s.project(part, w, kk[part])
		sq, beta = s.errors(proj["pos"], proj["pit"])
		ts_err[sysn] = s.per_ts(sq)
		ks[sysn], betas[sysn] = kk, [round(float(v), 3) for v in beta]
		# team-pooled version (f = 1): same system, credit spread over the team by playing time
		pr = {}
		for part in ("pos", "pit"):
			p = s.parts[part]
			w = p[sysn].to_numpy(np.float64)
			rep = p.rep_A.to_numpy(np.float64)
			m = p.pt_A.to_numpy() > 0
			waa = w - rep
			pooled = waa - within_team(p, waa, m)
			pr[part] = s.project(part, pooled + rep, kk[part])
		ts_err[f"{sysn} | team-pooled (f=1)"] = s.per_ts(s.errors(pr["pos"], pr["pit"])[0])
		# rates carried over for arrivals (secondary; labelled)
		pc = {part: s.project(part, s.parts[part][sysn].to_numpy(np.float64), kk[part], carry=True) for part in ("pos", "pit")}
		ts_err[f"{sysn} | arrivals use a rate carried over"] = s.per_ts(s.errors(pc["pos"], pc["pit"])[0])
	out["ballast"], out["betas_const_pos_pit"] = ks, betas
	# --- summary table for systems and baselines
	names = list(ts_err)
	E = np.column_stack([ts_err[n] for n in names])
	rows = []
	for mname, mk in masks.items():
		Em = E[mk]
		ib = boot_idx(int(mk.sum()))
		bs = np.sqrt(Em[ib].mean(axis=1))  # NB x systems
		pt = np.sqrt(Em.mean(axis=0))
		fl = None
		if floor_ts is not None:
			F = floor_ts[mk]
			fl_pt, fl_bs = np.sqrt(F.mean()), np.sqrt(F[ib].mean(axis=1))
			fl = (fl_pt, fl_bs)
		own_pt, own_bs = np.sqrt(own_floor[mk].mean()), np.sqrt(own_floor[mk][ib].mean(axis=1))
		j_base = names.index("team-only baseline")
		for j, n in enumerate(names):
			r = {"scheme": s.name, "seasons": mname, "system": n, "rmse": round(float(pt[j]), 3), "ci": ci(bs[:, j])}
			for ref in ("fg_design", "br_design", "ours_seq", "team-only baseline"):
				jr = names.index(ref)
				if jr != j:
					r[f"minus_{ref}"] = round(float(pt[j] - pt[jr]), 3)
					r[f"minus_{ref}_ci"] = ci(bs[:, j] - bs[:, jr])
			if fl is not None and n != "team-only baseline":
				r["floor_random"] = round(float(fl[0]), 3)
				hr = (pt[j_base] - pt[j]) / (pt[j_base] - fl[0])
				hb = (bs[:, j_base] - bs[:, j]) / (bs[:, j_base] - fl[1])
				r["headroom"], r["headroom_ci"] = round(float(hr), 3), ci(hb)
				mis = np.sqrt(np.maximum(pt[j] ** 2 - fl[0] ** 2, 0))
				mis_b = np.sqrt(np.maximum(bs[:, j] ** 2 - fl[1] ** 2, 0))
				mb = np.sqrt(np.maximum(pt[j_base] ** 2 - fl[0] ** 2, 0))
				r["misattribution"], r["misattribution_ci"] = round(float(mis), 3), ci(mis_b)
				r["misattribution_share_of_baseline_removed"] = round(float(1 - mis / mb), 3)
			if n == "team-only baseline":
				r["own_floor"], r["own_floor_ci"] = round(float(own_pt), 3), ci(own_bs)
				if fl is not None:
					r["drift"] = round(float(np.sqrt(max(own_pt ** 2 - fl[0] ** 2, 0))), 3)
			rows.append(r)
	out["table"] = rows
	# --- placebo ladder on ours_seq (k fixed at the clean system's, slopes refitted)
	base_err = ts_err["ours_seq"]
	clean = {part: s.parts[part]["ours_seq"].to_numpy(np.float64) for part in ("pos", "pit")}
	plc = []

	def run_placebo(label: str, level: float, seed: int, make) -> None:
		pr, size = {}, {}
		for part in ("pos", "pit"):
			p = s.parts[part]
			rep = p.rep_A.to_numpy(np.float64)
			m = p.pt_A.to_numpy() > 0
			waa = clean[part] - rep
			rng = np.random.default_rng(seed * 1000 + zlib.crc32(f"{label}|{level}|{part}".encode()) % 997)
			new = make(p, waa, m, rng)
			size[part] = misattr_size(p, new - waa)
			pr[part] = s.project(part, new + rep, ks["ours_seq"][part])
		e = s.per_ts(s.errors(pr["pos"], pr["pit"])[0])
		d_pt = np.sqrt(e.mean()) - np.sqrt(base_err.mean())
		d_bs = np.sqrt(e[idx].mean(axis=1)) - np.sqrt(base_err[idx].mean(axis=1))
		lo, hi = ci(d_bs)
		plc.append({"scheme": s.name, "placebo": label, "level": level, "seed": seed, "delta_rmse": round(float(d_pt), 4), "lo": lo, "hi": hi,
			"detected": bool(lo > 0), "size_pos_war_per600": round(size["pos"], 3), "size_pit_war_per600": round(size["pit"], 3)})

	for q in QS:
		for sd in SEEDS:
			run_placebo("L1 teammate shuffle", q, sd, lambda p, w, m, rng, q=q: (1 - q) * w + q * shuffle_within(p.tid.to_numpy(), w, m, rng))
	for f in FS:
		run_placebo("L3 pool by playing time", f, 0, lambda p, w, m, rng, f=f: w - f * within_team(p, w, m))
	for sg in SIGMAS:
		for sd in SEEDS:
			def noise(p, w, m, rng, sg=sg):
				pt = p.pt_A.to_numpy(np.float64)
				e = rng.normal(0, 1, len(w)) * sg / np.sqrt(600) * np.sqrt(pt)
				return w + within_team(p, np.where(m, e, 0.0), m)
			run_placebo("L4 noise centred in team", sg, sd, noise)
	out["placebos"] = plc
	# --- within-team size of the real differences between systems (same units as placebos)
	sizes = {}
	for a, b2 in (("ours_seq", "fg_design"), ("ours_seq", "br_design"), ("ours_seq", "ours_ctx"), ("fg_design", "br_design"), ("ours_seq", "seq_phi0"), ("ours_seq", "seq_phi1")):
		for part in ("pos", "pit"):
			p = s.parts[part]
			m = p.pt_A.to_numpy() > 0
			d = p[a].to_numpy(np.float64) - p[b2].to_numpy(np.float64)
			sizes[f"{a} vs {b2} | {part}"] = {"within_team": round(misattr_size(p, within_team(p, d, m)), 3), "total": round(misattr_size(p, d), 3)}
	out["system_difference_sizes"] = sizes
	out["_ts_err"] = ts_err
	return out


def reversal(s: Scheme) -> list[dict]:
	"""err(dir 0) - err(dir 1) per system, and its difference from ours_seq's and the baseline's."""
	idx = boot_idx(len(s.ts_keys))
	T = s.T
	d0 = (T.dir == 0).to_numpy()
	res = {}
	Xb = np.column_stack([np.ones(len(T)), T.T_A])
	bb, *_ = np.linalg.lstsq(Xb[s.train], s.y[s.train], rcond=None)
	sqs = {"team-only baseline": (Xb @ bb - s.y) ** 2}
	for sysn in SYSTEMS:
		pr = {}
		for part in ("pos", "pit"):
			w = s.parts[part][sysn].to_numpy(np.float64)
			pr[part] = s.project(part, w, choose_k(s, part, w))
		sqs[sysn] = s.errors(pr["pos"], pr["pit"])[0]
	for n, sq in sqs.items():
		a, b2 = s.per_ts(sq, d0), s.per_ts(sq, ~d0)
		res[n] = (np.sqrt(a.mean()) - np.sqrt(b2.mean()), np.sqrt(a[idx].mean(axis=1)) - np.sqrt(b2[idx].mean(axis=1)), np.sqrt(a.mean()), np.sqrt(b2.mean()))
	rows = []
	for n, (pt, bs, e0, e1) in res.items():
		r = {"scheme": s.name, "system": n, "rmse_dir0": round(float(e0), 3), "rmse_dir1": round(float(e1), 3), "asym_dir0_minus_dir1": round(float(pt), 3), "asym_ci": ci(bs)}
		for ref in ("ours_seq", "team-only baseline"):
			if ref != n:
				r[f"interaction_vs_{ref}"] = round(float(pt - res[ref][0]), 3)
				r[f"interaction_vs_{ref}_ci"] = ci(bs - res[ref][1])
		rows.append(r)
	return rows


def movers(name: str = "chrono") -> list[dict]:
	"""Player-level portability (Owner correction): does a player's first-half rate carry to the
	second half as well when he changed team as when he stayed? First-half rates are built
	from first-half games with his main first-half team; second-half rates from second-half
	games with his main second-half team (for a mover, a rate carried over, never credit to
	the new team). Stayers are reweighted to the movers' playing-time mix (tercile bins of
	first- x second-half playing time). A system that credits a player for his teammates or
	his team's context shows a larger stayer-minus-mover gap."""
	P = pd.read_parquet(SCR / f"players_{name}.parquet")
	P = P[(P.season != 2020) & (P.split == 0)]
	rows = []
	rng = np.random.default_rng(2026)
	for part in ("pos", "pit"):
		main = lambda d: d[(d.part == part) & (d.pt_A >= 150)].sort_values("pt_A").groupby(["season", "player"]).tail(1)
		j = main(P[P.dir == 0]).merge(main(P[P.dir == 1]), on=["season", "player"], suffixes=("_a", "_b"))
		j["mover"] = j.team_a != j.team_b
		for per in ("1998-2025", "2015-2025"):
			jj = j if per == "1998-2025" else j[j.season.isin(TEST)]
			mv, st = jj[jj.mover].reset_index(drop=True), jj[~jj.mover].reset_index(drop=True)
			qa, qb = np.quantile(mv.pt_A_a, [1 / 3, 2 / 3]), np.quantile(mv.pt_A_b, [1 / 3, 2 / 3])
			bin_ = lambda d: np.digitize(d.pt_A_a, qa) * 3 + np.digitize(d.pt_A_b, qb)
			bm, bst = bin_(mv), bin_(st)
			w_st = (np.bincount(bm, minlength=9) / len(mv) / np.maximum(np.bincount(bst, minlength=9) / len(st), 1e-9))[bst]
			im = rng.integers(0, len(mv), (1000, len(mv)))
			ist = rng.integers(0, len(st), (1000, len(st)))

			def rho(x, y, w):
				mx, my = (w * x).sum(-1, keepdims=True) / w.sum(-1, keepdims=True), (w * y).sum(-1, keepdims=True) / w.sum(-1, keepdims=True)
				return (w * (x - mx) * (y - my)).sum(-1) / np.sqrt((w * (x - mx) ** 2).sum(-1) * (w * (y - my) ** 2).sum(-1))

			gaps = {}
			for sysn in SYSTEMS:
				ra = lambda d, h: ((d[f"{sysn}_{h}"] - d[f"rep_A_{h}"]) / d[f"pt_A_{h}"] * 600).to_numpy(np.float64)
				xm, ym, xs, ys = ra(mv, "a"), ra(mv, "b"), ra(st, "a"), ra(st, "b")
				r_m, r_s = rho(xm, ym, np.ones(len(xm))), rho(xs, ys, w_st)
				b_m, b_s = rho(xm[im], ym[im], np.ones(im.shape)), rho(xs[ist], ys[ist], w_st[ist])
				gaps[sysn] = b_s - b_m
				rows.append({"part": part, "seasons": per, "system": sysn, "n_movers": int(len(mv)), "n_stayers": int(len(st)),
					"rho_stayers_reweighted": round(float(r_s), 3), "rho_movers": round(float(r_m), 3), "rho_movers_ci": ci(b_m),
					"gap_stay_minus_move": round(float(r_s - r_m), 3), "gap_ci": ci(b_s - b_m)})
			for r in rows[-len(SYSTEMS):]:
				if r["system"] != "ours_seq":
					r["gap_minus_ours_seq_ci"] = ci(gaps[r["system"]] - gaps["ours_seq"])
	return rows


if __name__ == "__main__":
	RES.mkdir(exist_ok=True)
	import sys
	schemes = sys.argv[1:] or ["random", "chrono", "block14", "block7", "block28"]
	rnd = Scheme("random")
	floor_ts = rnd.per_ts(((rnd.T.T_A - rnd.T.T_B) ** 2 / 2).to_numpy())
	summary = {}
	for sc in schemes:
		s = rnd if sc == "random" else Scheme(sc)
		assert sc == "random" or s.ts_keys.equals(rnd.ts_keys), "team-season sets differ between schemes"
		o = score_scheme(s, floor_ts)
		o.pop("_ts_err")
		pd.DataFrame(o.pop("table")).to_csv(RES / f"p1_table_{sc}.csv", index=False)
		pd.DataFrame(o.pop("placebos")).to_csv(RES / f"p1_placebos_{sc}.csv", index=False)
		pd.DataFrame(reversal(s)).to_csv(RES / f"p1_reversal_{sc}.csv", index=False)
		summary[sc] = o
		print(sc, "scored", flush=True)
	if "chrono" in schemes:
		pd.DataFrame(movers()).to_csv(RES / "p1_movers_chrono.csv", index=False)
	(RES / "p1_settings.json").write_text(json.dumps(summary, indent="\t") + "\n")
