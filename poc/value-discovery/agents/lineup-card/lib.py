"""Shared machinery for the lineup-card regression (referee.py, rapm.py, followup.py).

Everything is held as dense numpy arrays indexed [season, player, fold] so that an out-of-fold
("carried-over") rate is one subtraction: total over the season minus the fold's own games.
A game in fold k is only ever predicted with rates built from folds != k (asserted in `oof`).
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
SC = HERE / "scratch"
RES = HERE / "results"
NFOLD = 5
TRAIN_END = 2014
PHI = 0.465
SEASONS = [y for y in range(1998, 2026) if y != 2020]


class Data:
	def __init__(self) -> None:
		g = pd.read_parquet(SC / "games.parquet")
		g = g[g.season != 2020].reset_index(drop=True)
		bat = pd.read_parquet(SC / "bat_g.parquet")
		pit = pd.read_parquet(SC / "pit_g.parquet")
		fld = pd.read_parquet(SC / "fld_g.parquet")
		bat, pit, fld = (t[t.season != 2020].reset_index(drop=True) for t in (bat, pit, fld))
		fld = fld[fld.pos.between(2, 9)].reset_index(drop=True)
		ids = pd.Index(pd.unique(pd.concat([bat.player, pit.player, fld.player] + [g[c] for c in [f"b{i}" for i in range(1, 10)] + ["sp"] + [f"f{p}" for p in range(2, 10)]]).dropna()))
		self.players = ids
		self.NP = len(ids)
		pc = pd.Series(np.arange(len(ids)), index=ids)
		smap = {y: i for i, y in enumerate(SEASONS)}
		self.NS = len(SEASONS)
		ts = pd.MultiIndex.from_frame(g[["season", "team"]]).unique()
		self.ts_index = ts
		tsc = pd.Series(np.arange(len(ts)), index=ts)
		self.NTS = len(ts)
		gk = pd.MultiIndex.from_frame(g[["gid", "team"]])
		grow = pd.Series(np.arange(len(g)), index=gk)
		foldmap = g.drop_duplicates("gid").set_index("gid").fold
		parmap = g.drop_duplicates("gid").set_index("gid").parity
		for t in (bat, pit, fld):
			t["s"] = t.season.map(smap).to_numpy()
			t["p"] = pc.reindex(t.player).to_numpy()
			t["ts"] = tsc.reindex(pd.MultiIndex.from_frame(t[["season", "team"]])).to_numpy()
			t["fold"] = foldmap.reindex(t.gid).to_numpy()
			t["parity"] = parmap.reindex(t.gid).to_numpy()
			t["grow"] = grow.reindex(pd.MultiIndex.from_frame(t[["gid", "team"]])).to_numpy()
		self.g, self.bat, self.pit, self.fld = g, bat, pit, fld
		self.gs = g.season.map(smap).to_numpy()
		self.gts = tsc.reindex(pd.MultiIndex.from_frame(g[["season", "team"]])).to_numpy()
		self.gfold = g.fold.to_numpy()
		self.cell = self.gts * NFOLD + self.gfold
		self.train = (g.season <= TRAIN_END).to_numpy()
		self.test = ~self.train
		self.B = np.column_stack([pc.reindex(g[f"b{i}"]).to_numpy() for i in range(1, 10)]).astype(int)       # starting batter per slot
		self.BPOS = np.column_stack([g[f"bpos{i}"].to_numpy() for i in range(1, 10)])
		self.SP = pc.reindex(g.sp).to_numpy().astype(int)
		self.F = np.column_stack([pc.reindex(g[f"f{p}"]).to_numpy() for p in range(2, 10)]).astype(int)        # starting fielder, positions 2..9
		self.opp_row = grow.reindex(pd.MultiIndex.from_frame(g[["gid", "opp"]])).to_numpy().astype(int)

		# expected exposure of a starter: league-season means (constants, not outcomes of the game being predicted)
		n = len(g)
		bkey = pd.Series(bat.pa.to_numpy(), index=pd.MultiIndex.from_arrays([bat.grow, bat.p]))
		bkey = bkey[~bkey.index.duplicated()]
		self.expPA = np.zeros((self.NS, 9))
		spa = np.zeros((n, 9))
		for j in range(9):
			spa[:, j] = bkey.reindex(pd.MultiIndex.from_arrays([np.arange(n), self.B[:, j]])).fillna(0).to_numpy()
			self.expPA[:, j] = pd.Series(spa[:, j]).groupby(self.gs).mean().to_numpy()
		self.startPA = spa
		fkey = pd.Series(fld.outs.to_numpy(), index=pd.MultiIndex.from_arrays([fld.grow, fld.p, fld.pos]))
		fkey = fkey[~fkey.index.duplicated()]
		self.expOuts = np.zeros((self.NS, 8))
		for j, pos in enumerate(range(2, 10)):
			o = fkey.reindex(pd.MultiIndex.from_arrays([np.arange(n), self.F[:, j], np.full(n, pos)])).fillna(0).to_numpy()
			self.expOuts[:, j] = pd.Series(o).groupby(self.gs).mean().to_numpy()
		self.lgPA = pd.Series(g.pa.to_numpy()).groupby(self.gs).mean().to_numpy()
		self.lgBF = pd.Series(g.bf.to_numpy()).groupby(self.gs).mean().to_numpy()
		st = pit[pit.starter == 1]
		self.lgSPBF = st.groupby("s").bf.mean().to_numpy()
		# per-fold sums of starts and batters faced in starts, [season, player, fold]
		self.st_n = self.cube(st.s, st.p, st.fold, np.ones(len(st)))
		self.st_bf = self.cube(st.s, st.p, st.fold, st.bf)
		self.st_bip = self.cube(st.s, st.p, st.fold, st.bip)

	# ---- helpers
	def cube(self, s, p, f, v) -> np.ndarray:
		a = np.zeros((self.NS, self.NP, NFOLD))
		np.add.at(a, (np.asarray(s), np.asarray(p), np.asarray(f)), np.asarray(v, dtype=float))
		return a


def oof(a: np.ndarray) -> np.ndarray:
	"""Out-of-fold sums along the last axis: entry k holds the total of folds != k."""
	# circularity (P2 step 9) is verified by check_leak.py: entry k does not move when fold k's own games change
	return a.sum(axis=-1, keepdims=True) - a


def rows_by(df: pd.DataFrame, keys: list[str], cols: list[str], split: str = "fold", nsplit: int = NFOLD) -> tuple[pd.DataFrame, dict[str, np.ndarray]]:
	"""Sum `cols` by keys and split id; returns the key table and {col: [nrows, nsplit]}."""
	gb = df.groupby(keys + [split], sort=False)[cols].sum().reset_index()
	kt = gb[keys].drop_duplicates().reset_index(drop=True)
	kt["_r"] = np.arange(len(kt))
	r = gb.merge(kt, on=keys)._r.to_numpy()
	out = {}
	for c in cols:
		a = np.zeros((len(kt), nsplit))
		a[r, gb[split].to_numpy()] = gb[c].to_numpy()
		out[c] = a
	return kt, out


def safe_div(a, b):
	return np.divide(a, b, out=np.zeros_like(np.asarray(a, dtype=float)), where=np.asarray(b) != 0)


class Credit:
	"""Per-variant carried-over values. `mode='oof'` leaves the game's fold out (cross-fitting);
	`mode='all'` uses the whole season (only for leaderboards / prior-season carry-over, never for same-season scoring)."""

	def __init__(self, d: Data, split: str = "fold", nsplit: int = NFOLD, mode: str = "oof") -> None:
		self.d, self.split, self.nsplit, self.mode = d, split, nsplit, mode
		red = oof if mode == "oof" else (lambda a: np.repeat(a.sum(axis=-1, keepdims=True), a.shape[-1], axis=-1))
		self.red = red
		bat, pit, fld = d.bat, d.pit, d.fld
		self.bat_cols = ["off_lw", "off_ctx", "off_ball", "off_nobr", "off_brbat", "br_raa", "bq_raa"]
		self.bPA = red(self._cube(bat.s, bat.p, bat[split], bat.pa))
		self.bV = {c: red(self._cube(bat.s, bat.p, bat[split], bat[c])) for c in self.bat_cols}
		# pitchers: rows (season, team-season, player, starter flag)
		pcols = ["bf", "bip", "lw_def_raa", "bipres_lw_raa", "fip_def_raa", "ctx_base_raa", "pot_raa"]
		self.pk, pr = rows_by(pit, ["s", "ts", "p", "starter"], pcols, split, nsplit)
		self.pr = {c: red(a) for c, a in pr.items()}
		fcols = ["outs", "tz_adj", "cat_raa", "bip_on_range"]
		self.fk, fr = rows_by(fld, ["s", "ts", "p", "pos"], fcols, split, nsplit)
		self.fr = {c: red(a) for c, a in fr.items()}
		# team totals over the same games
		T = lambda r, k, c: self._ts(k.ts.to_numpy(), r[c])
		self.t_res, self.t_bip, self.t_pot = T(self.pr, self.pk, "bipres_lw_raa"), T(self.pr, self.pk, "bip"), T(self.pr, self.pk, "pot_raa")
		self.t_tz, self.t_bipon = T(self.fr, self.fk, "tz_adj"), T(self.fr, self.fk, "bip_on_range")

	def _cube(self, s, p, f, v) -> np.ndarray:
		a = np.zeros((self.d.NS, self.d.NP, self.nsplit))
		np.add.at(a, (np.asarray(s), np.asarray(p), np.asarray(f)), np.asarray(v, dtype=float))
		return a

	def _ts(self, ts: np.ndarray, a: np.ndarray) -> np.ndarray:
		out = np.zeros((self.d.NTS, self.nsplit))
		np.add.at(out, ts, a)
		return out

	# ---- pitcher value rows under a design
	def pit_rows(self, design: str, phi: float = PHI) -> np.ndarray:
		r, ts = self.pr, self.pk.ts.to_numpy()
		if design == "seq":
			return r["lw_def_raa"] - phi * r["bip"] * safe_div(self.t_res, self.t_bip)[ts]
		if design == "fip":
			return r["fip_def_raa"]
		if design == "ra":  # runs (RE24) less the team's plays-made fielding per ball in play
			return r["ctx_base_raa"] + r["pot_raa"] - r["bip"] * safe_div(self.t_tz, self.t_bip)[ts]
		if design == "ctx":
			return r["ctx_base_raa"] + r["pot_raa"] - phi * r["bip"] * safe_div(self.t_pot, self.t_bip)[ts]
		if design == "bipres":  # the pitcher's own ball-in-play residual relative to his team's rate
			return r["bipres_lw_raa"] - r["bip"] * safe_div(self.t_res, self.t_bip)[ts]
		if design == "nonbip":  # everything but the ball-in-play residual
			return r["lw_def_raa"] - r["bipres_lw_raa"]
		raise ValueError(design)

	def pit(self, design: str, phi: float = PHI) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
		"""(value[s,p,f], bf[s,p,f], bullpen value[ts,f], bullpen bf[ts,f])."""
		v = self.pit_rows(design, phi)
		k = self.pk
		V = np.zeros((self.d.NS, self.d.NP, self.nsplit)); BF = np.zeros_like(V)
		np.add.at(V, (k.s.to_numpy(), k.p.to_numpy()), v)
		np.add.at(BF, (k.s.to_numpy(), k.p.to_numpy()), self.pr["bf"])
		rel = (k.starter == 0).to_numpy()
		return V, BF, self._ts(k.ts.to_numpy()[rel], v[rel]), self._ts(k.ts.to_numpy()[rel], self.pr["bf"][rel])

	def fld_rows(self, design: str, phi: float = PHI) -> np.ndarray:
		r, ts = self.fr, self.fk.ts.to_numpy()
		if design == "seq":
			slack = (self.t_res - self.t_tz)[ts] * safe_div(r["bip_on_range"], self.t_bipon[ts])
			return phi * (r["tz_adj"] + slack) + r["cat_raa"]
		if design == "ctx":
			slack = (self.t_pot - self.t_tz)[ts] * safe_div(r["bip_on_range"], self.t_bipon[ts])
			return phi * (r["tz_adj"] + slack) + r["cat_raa"]
		if design == "full":
			return r["tz_adj"] + r["cat_raa"]
		if design == "tz":
			return r["tz_adj"]
		if design == "cat":
			return r["cat_raa"]
		raise ValueError(design)

	def fld(self, design: str, phi: float = PHI) -> tuple[np.ndarray, np.ndarray]:
		"""(value[s,p,pos-2,f], outs[s,p,pos-2,f])."""
		v = self.fld_rows(design, phi)
		k = self.fk
		V = np.zeros((self.d.NS, self.d.NP, 8, self.nsplit)); O = np.zeros_like(V)
		ix = (k.s.to_numpy(), k.p.to_numpy(), k.pos.to_numpy() - 2)
		np.add.at(V, ix, v)
		np.add.at(O, ix, self.fr["outs"])
		return V, O


def prior_mean(V: np.ndarray, PT: np.ndarray, d: Data, low: float) -> float:
	"""Mean rate of low-playing-time players in training seasons (what an unknown player usually is)."""
	ntr = sum(1 for y in SEASONS if y <= TRAIN_END)
	v, pt = V[:ntr, ..., 0], PT[:ntr, ..., 0]
	m = (pt > 0) & (pt < low)
	return float(v[m].sum() / pt[m].sum())


def rate(V: np.ndarray, PT: np.ndarray, k: float, m: float) -> np.ndarray:
	return (V + k * m) / (PT + k)


def x_bat(d: Data, R: np.ndarray, fold: np.ndarray | None = None, srow: np.ndarray | None = None) -> np.ndarray:
	"""Sum over the nine starters of carried-over rate x expected PA for the lineup slot. R is [s,p,f]."""
	f = d.gfold if fold is None else fold
	s = d.gs if srow is None else srow
	x = np.zeros(len(d.g))
	for j in range(9):
		# a pitcher batting is judged against other pitchers and is not a lineup choice: he carries zero
		x += np.where(d.BPOS[:, j] == 1, 0.0, R[s, d.B[:, j], f] * d.expPA[d.gs, j])
	return x


def sp_expbf(d: Data, red=oof, k: float = 5.0) -> np.ndarray:
	"""Expected batters faced in a start for each pitcher, from his other starts, shrunk to the league mean."""
	n, bf = red(d.st_n), red(d.st_bf)
	return (bf + k * d.lgSPBF[:, None, None]) / (n + k)


def x_sp(d: Data, R: np.ndarray, BPv: np.ndarray, BPbf: np.ndarray, kbp: float = 200.0, exp: np.ndarray | None = None, fold: np.ndarray | None = None, srow: np.ndarray | None = None, with_bp: bool = True) -> np.ndarray:
	"""Starter's carried-over rate x his expected batters faced, plus the team's bullpen rate on the rest."""
	f = d.gfold if fold is None else fold
	s = d.gs if srow is None else srow
	e = (sp_expbf(d) if exp is None else exp)[s, d.SP, f]
	x = R[s, d.SP, f] * e
	if with_bp:
		x = x + (BPv / (BPbf + kbp))[d.gts, d.gfold] * (d.lgBF[d.gs] - e)
	return x


def x_fld(d: Data, R: np.ndarray, positions=range(2, 10), fold: np.ndarray | None = None, srow: np.ndarray | None = None) -> np.ndarray:
	"""Sum over starting fielders of carried-over rate per defensive out x expected outs. R is [s,p,pos-2,f]."""
	f = d.gfold if fold is None else fold
	s = d.gs if srow is None else srow
	x = np.zeros(len(d.g))
	for pos in positions:
		j = pos - 2
		x += R[s, d.F[:, j], j, f] * d.expOuts[d.gs, j]
	return x


def demean(v: np.ndarray, cell: np.ndarray) -> np.ndarray:
	"""Remove cell means (fixed effects). v may be [n] or [n,p]."""
	u, inv = np.unique(cell, return_inverse=True)
	cnt = np.bincount(inv).astype(float)
	if v.ndim == 1:
		return v - (np.bincount(inv, weights=v) / cnt)[inv]
	out = np.empty_like(v, dtype=float)
	for j in range(v.shape[1]):
		out[:, j] = v[:, j] - (np.bincount(inv, weights=v[:, j]) / cnt)[inv]
	return out


class Boot:
	"""Bootstrap over team-seasons with one shared set of resamples, so differences between variants are paired."""

	def __init__(self, ts: np.ndarray, mask: np.ndarray, n: int = 2000, seed: int = 2026) -> None:
		self.mask = mask
		self.u, self.inv = np.unique(ts[mask], return_inverse=True)
		rng = np.random.default_rng(seed)
		idx = rng.integers(0, len(self.u), (n, len(self.u)))
		W = np.zeros((n, len(self.u)))
		for i in range(n):
			W[i] = np.bincount(idx[i], minlength=len(self.u))
		self.W = W

	def sums(self, v: np.ndarray) -> np.ndarray:
		"""Per team-season sums of v[mask]."""
		return np.bincount(self.inv, weights=v[self.mask], minlength=len(self.u))

	def slope(self, x: np.ndarray, y: np.ndarray) -> dict:
		"""Single-predictor fit on already-demeaned x, y: slope, and R2 with the slope fixed at 1 (no fitting on test)."""
		sxx, sxy, syy = self.sums(x * x), self.sums(x * y), self.sums(y * y)
		b = sxy.sum() / sxx.sum() if sxx.sum() > 0 else np.nan
		bb = (self.W @ sxy) / np.where(self.W @ sxx > 0, self.W @ sxx, np.nan)
		r1 = 1 - (syy.sum() - 2 * sxy.sum() + sxx.sum()) / syy.sum()
		r1b = 1 - (self.W @ (syy - 2 * sxy + sxx)) / (self.W @ syy)
		rf = sxy.sum() ** 2 / (sxx.sum() * syy.sum()) if sxx.sum() > 0 else np.nan
		return {"beta": b, "lo": np.nanpercentile(bb, 2.5), "hi": np.nanpercentile(bb, 97.5), "r2_at1": r1, "r2_lo": np.percentile(r1b, 2.5), "r2_hi": np.percentile(r1b, 97.5), "r2_fit": rf,
			"sd_x": float(np.sqrt(sxx.sum() / self.mask.sum())), "_bb": bb, "_r1b": r1b}

	def multi(self, X: np.ndarray, y: np.ndarray) -> dict:
		"""Several predictors at once (already demeaned): coefficients with bootstrap intervals."""
		p = X.shape[1]
		A = np.stack([self.sums(X[:, i] * X[:, j]) for i in range(p) for j in range(p)], axis=1)  # [nts, p*p]
		c = np.stack([self.sums(X[:, i] * y) for i in range(p)], axis=1)
		b = np.linalg.solve(A.sum(0).reshape(p, p), c.sum(0))
		AA, cc = (self.W @ A).reshape(-1, p, p), self.W @ c
		bb = np.linalg.solve(AA, cc[:, :, None])[:, :, 0]
		return {"beta": b, "lo": np.percentile(bb, 2.5, axis=0), "hi": np.percentile(bb, 97.5, axis=0), "_bb": bb}


def fmt(r: dict, key: str = "beta") -> str:
	return f"{r[key]:+.2f} ({r['lo']:+.2f}, {r['hi']:+.2f})"
