"""Shared tools for the follow-value tests (no I/O beyond scratch/ and results/).

Three instruments, used by every split script:

  mover_stayer   T1. Year-to-year persistence of a per-opportunity rate, for players who stayed
                 on the same team versus players who changed teams. The covariance of this
                 season's rate with next season's is an unbiased estimate of the part of the
                 rate that lasts (noise is independent across seasons), so it needs no
                 playing-time matching; correlations are reported too, with the mean playing
                 time of each group. mover cov / stayer cov = the fraction of the lasting part
                 that travels with the player rather than staying with his team.
  fit_additive   T2 identification. Each play's value = sum of one effect per named player
                 (e.g. pitcher + catcher), fitted by least squares on one half of the games
                 (odd or even game ids). Effects are career-in-period, so a pitcher's and his
                 catchers' parts are told apart by the players who changed partners. The
                 covariance of a player's estimate in one half with the other half is the
                 variance of true effects (estimation noise is independent between halves).
                 The share of a split that the data assign to side X is V_X / (V_X + V_Y).
  boot_*         Bootstrap over players or team-seasons, seeded.
"""
from __future__ import annotations

import json
import pathlib

import numpy as np
import pandas as pd
import scipy.sparse as sp
from scipy.sparse.linalg import cg, spsolve

HERE = pathlib.Path(__file__).resolve().parent
SCR = HERE / "scratch"
RES = HERE / "results"
TRAIN = (1998, 2014)
TEST = (2015, 2025)
SEED = 20261130


def rng(k: int = 0) -> np.random.Generator:
	return np.random.default_rng(SEED + k)


def main_team(df: pd.DataFrame, player: str, weight: str) -> pd.Series:
	"""The team a player spent most of a season with, by `weight`."""
	g = df.groupby(["season", player, "team"])[weight].sum().reset_index()
	g = g.sort_values(weight).groupby(["season", player]).tail(1)
	return g.set_index(["season", player]).team


def wcov(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> float:
	mx, my = np.average(x, weights=w), np.average(y, weights=w)
	return float(np.average((x - mx) * (y - my), weights=w))


def wcorr(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> float:
	return wcov(x, y, w) / np.sqrt(wcov(x, x, w) * wcov(y, y, w))


def year_pairs(rates: pd.DataFrame, nmin: float, skip2020: bool = True) -> pd.DataFrame:
	"""rates: season, player, team (main team), n, x. Returns consecutive-season pairs."""
	r = rates[rates.n >= nmin]
	if skip2020:
		r = r[r.season != 2020]
	nxt = r.assign(season=r.season - 1)
	p = r.merge(nxt, on=["season", "player"], suffixes=("", "_1"))
	# a pair across the 2020 gap (2019->2021) is not formed; consecutive seasons only
	p["mover"] = p.team != p.team_1
	p["w"] = np.sqrt(p.n * p.n_1)
	return p


def mover_stayer(rates: pd.DataFrame, nmin: float, nboot: int = 500, seed: int = 1, cols: tuple[str, str] = ("x", "x_1")) -> dict:
	"""T1 for one rate. Rate `x` should be centred on the league-season mean already."""
	p = year_pairs(rates, nmin)
	out = {}
	for name, g in (("stayers", p[~p.mover]), ("movers", p[p.mover])):
		x, y, w = g[cols[0]].to_numpy(), g[cols[1]].to_numpy(), g.w.to_numpy()
		out[name] = {"pairs": int(len(g)), "mean_n": float(g.w.mean()), "cov": wcov(x, y, w), "corr": wcorr(x, y, w),
			"slope": wcov(x, y, w) / wcov(x, x, w)}
	# bootstrap over players (all of a player's pairs move together)
	r = rng(seed)
	pid, players = pd.factorize(p.player.astype(str))
	ratios, mcorr, scorr = [], [], []
	for _ in range(nboot):
		take = np.bincount(r.integers(0, len(players), len(players)), minlength=len(players))[pid].astype(float)
		res = {}
		for name, m in (("s", ~p.mover.to_numpy()), ("m", p.mover.to_numpy())):
			w = p.w.to_numpy()[m] * take[m]
			if w.sum() == 0:
				res[name] = (np.nan, np.nan)
				continue
			x, y = p[cols[0]].to_numpy()[m], p[cols[1]].to_numpy()[m]
			res[name] = (wcov(x, y, w), wcorr(x, y, w))
		ratios.append(res["m"][0] / res["s"][0])
		mcorr.append(res["m"][1])
		scorr.append(res["s"][1])
	out["mover_over_stayer_cov"] = out["movers"]["cov"] / out["stayers"]["cov"]
	out["ratio_ci90"] = [float(np.nanpercentile(ratios, 5)), float(np.nanpercentile(ratios, 95))]
	out["mover_corr_ci90"] = [float(np.nanpercentile(mcorr, 5)), float(np.nanpercentile(mcorr, 95))]
	out["stayer_corr_ci90"] = [float(np.nanpercentile(scorr, 5)), float(np.nanpercentile(scorr, 95))]
	return out


def fit_additive(df: pd.DataFrame, blocks: list[list[str]], y: str, w: str, damp: float = 1.0) -> list[pd.Series]:
	"""Least squares: y (a rate per opportunity, centred) = sum over blocks of an effect.

	`blocks` is a list of column groups; every column in a group indexes the same effect table
	(e.g. one block for the pitcher, one for 'fielder at position'). Rows are weighted by w.
	A ridge of one opportunity per effect only fixes the constant that a team's pitchers and
	catchers could trade (it is not a prior: it is far below any rated player's opportunities)."""
	n = len(df)
	sw = np.sqrt(df[w].to_numpy(dtype=float))
	rows, colsidx, vals = [], [], []
	labels = []
	off = 0
	for cols in blocks:
		allv = pd.unique(np.concatenate([df[c].to_numpy() for c in cols]))
		allv = allv[pd.notna(allv)]
		code = {v: i for i, v in enumerate(allv)}
		for c in cols:
			k = df[c].map(code)
			ok = k.notna().to_numpy()
			rows.append(np.flatnonzero(ok))
			colsidx.append(k.to_numpy()[ok].astype(np.int64) + off)
			vals.append(sw[ok])
		labels.append(allv)
		off += len(allv)
	A = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(colsidx))), shape=(n, off))
	b = df[y].to_numpy(dtype=float) * sw
	# normal equations with a ridge of `damp` opportunities per effect (A is weighted by sqrt(n))
	AtA = (A.T @ A).tocsc() + damp * sp.identity(off, format="csc")
	if off <= 8000:
		sol = spsolve(AtA, A.T @ b)
	else:  # large play-level fits (balls in play): Jacobi-preconditioned conjugate gradient
		dinv = 1.0 / AtA.diagonal()
		M = sp.diags(dinv)
		sol, info = cg(AtA, A.T @ b, M=M, rtol=1e-9, maxiter=5000)
		assert info == 0, f"cg did not converge ({info})"
	out, off = [], 0
	for lab in labels:
		out.append(pd.Series(sol[off:off + len(lab)], index=lab))
		off += len(lab)
	return out


def half_cov(e0: pd.Series, e1: pd.Series, n0: pd.Series, n1: pd.Series, nmin: float, nboot: int = 1000, seed: int = 2) -> dict:
	"""Variance of true effects from two independent halves, opportunity-weighted."""
	d = pd.DataFrame({"e0": e0, "e1": e1, "n0": n0, "n1": n1}).dropna()
	d = d[(d.n0 >= nmin) & (d.n1 >= nmin)]
	w = np.sqrt(d.n0 * d.n1).to_numpy()
	prod = (d.e0 * d.e1).to_numpy()  # effects are centred near 0 by construction
	v = float(np.average(prod, weights=w))
	r = rng(seed)
	bs = np.array([np.average(prod[i], weights=w[i]) for i in (r.integers(0, len(d), len(d)) for _ in range(nboot))])
	return {"var": v, "sd": float(np.sqrt(max(v, 0))), "boot": bs, "players": int(len(d)), "split_half_corr": wcorr(d.e0.to_numpy(), d.e1.to_numpy(), w)}


def share(va: dict, vb: dict) -> dict:
	"""Share of a split the data give to side a: V_a / (V_a + V_b), with bootstrap interval."""
	s = va["var"] / (va["var"] + vb["var"])
	a, b = np.clip(va["boot"], 0, None), np.clip(vb["boot"], 0, None)
	bs = a / np.where(a + b > 0, a + b, np.nan)
	return {"share": float(s), "ci90": [float(np.nanpercentile(bs, 5)), float(np.nanpercentile(bs, 95))]}


def add_prev(team: pd.DataFrame) -> pd.DataFrame:
	"""Attach the team's own actual rate of the season before (`prev`); rows without one dropped."""
	prev = team[["season", "team", "actual"]].assign(season=lambda d: d.season + 1).rename(columns={"actual": "prev"})
	return team.merge(prev, on=["season", "team"], how="inner")


def _partial(a: np.ndarray, p: np.ndarray, z: np.ndarray, w: np.ndarray) -> tuple[float, float]:
	"""Weighted partial correlation of a and p given z, and the coefficient on p in a ~ p + z."""
	def res(v):
		b = wcov(z, v, w) / wcov(z, z, w)
		return v - b * z
	ra, rp = res(a), res(p)
	return wcorr(ra, rp, w), wcov(rp, ra, w) / wcov(rp, rp, w)


def roster_projection_score(team: pd.DataFrame, cols: list[str], nboot: int = 1000, seed: int = 3, ref: str | None = None) -> dict:
	"""T3. team: one row per team-season with `actual` (rate), `prev` (the team's own actual rate
	the season before) and one projected rate per allocation (cols): what this season's
	players, at this season's playing time, were credited per opportunity last season.

	Two scores. `corr`: correlation of actual with projected. It also rewards an allocation
	that hands credit to players who see every team play (a catcher, an everyday player),
	because their rate is simply last year's team rate, and teams persist. So the primary score
	is `partial`: the correlation of actual with projected after removing the team's own
	last-season rate, i.e. what the roster changes add beyond "the team stays the same". Under
	it, credit only scores if it moved with the players who moved. Paired bootstrap over
	team-seasons against `ref`."""
	out = {}
	w = team.n.to_numpy(dtype=float)
	a = team.actual.to_numpy()
	z = team.prev.to_numpy()
	r = rng(seed)
	idx = [r.integers(0, len(team), len(team)) for _ in range(nboot)]
	refb = None
	if ref is not None:
		pr = team[ref].to_numpy()
		refb = np.array([[wcorr(a[i], pr[i], w[i]), _partial(a[i], pr[i], z[i], w[i])[0]] for i in idx])
	for c in cols:
		p = team[c].to_numpy()
		cb = np.array([[wcorr(a[i], p[i], w[i]), _partial(a[i], p[i], z[i], w[i])[0]] for i in idx])
		pc, pb = _partial(a, p, z, w)
		res = {"corr": wcorr(a, p, w), "corr_ci90": [float(np.percentile(cb[:, 0], 5)), float(np.percentile(cb[:, 0], 95))],
			"partial": pc, "partial_ci90": [float(np.percentile(cb[:, 1], 5)), float(np.percentile(cb[:, 1], 95))], "partial_coef": pb,
			"slope": wcov(p, a, w) / wcov(p, p, w), "team_seasons": int(len(team))}
		if refb is not None:
			dlt = cb - refb
			res["partial_minus_ref"] = float(pc - _partial(a, team[ref].to_numpy(), z, w)[0])
			res["partial_diff_ci90"] = [float(np.percentile(dlt[:, 1], 5)), float(np.percentile(dlt[:, 1], 95))]
			res["corr_minus_ref"] = float(res["corr"] - wcorr(a, team[ref].to_numpy(), w))
			res["corr_diff_ci90"] = [float(np.percentile(dlt[:, 0], 5)), float(np.percentile(dlt[:, 0], 95))]
		out[c] = res
	return out


def clean(o):
	"""JSON-safe, rounded copy (drops bootstrap arrays)."""
	if isinstance(o, dict):
		return {str(k): clean(v) for k, v in o.items() if k != "boot"}
	if isinstance(o, (list, tuple)):
		return [clean(v) for v in o]
	if isinstance(o, (np.floating, float)):
		return None if not np.isfinite(o) else float(f"{float(o):.5g}")
	if isinstance(o, (np.integer,)):
		return int(o)
	if isinstance(o, np.bool_):
		return bool(o)
	return o


def save(name: str, obj: dict) -> None:
	RES.mkdir(exist_ok=True)
	(RES / f"{name}.json").write_text(json.dumps(clean(obj), indent="\t") + "\n")


def sprint_speed() -> pd.Series:
	"""Statcast sprint speed (ft/s above that season's mean), indexed (season, retro id), 2016-2025.
	[read: $WARDATA/savant/sprint_<year>.csv; id crosswalk $WARDATA/register (Chadwick)]"""
	war = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
	reg = pd.concat([pd.read_csv(f, usecols=["key_retro", "key_mlbam"], low_memory=False) for f in sorted((war / "register").glob("people-*.csv"))])
	reg = reg.dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
	parts = []
	for f in sorted((war / "savant").glob("sprint_*.csv")):
		x = pd.read_csv(f, encoding="utf-8-sig")[["player_id", "sprint_speed"]]
		x["season"] = int(f.stem.split("_")[1])
		parts.append(x)
	s = pd.concat(parts)
	s["player"] = s.player_id.map(reg)
	s["speed"] = pd.to_numeric(s.sprint_speed, errors="coerce")
	s = s.dropna(subset=["player", "speed"]).drop_duplicates(["season", "player"])
	s["speed"] -= s.groupby("season").speed.transform("mean")
	return s.set_index(["season", "player"]).speed
