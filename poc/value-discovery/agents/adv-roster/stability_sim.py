"""How much of roster-change R1 is explained by component repeatability alone?

Run from the worktree root:  python3 -I poc/value-discovery/agents/adv-roster/stability_sim.py [nrep]

The worry (assignment, point 1): FIP-type credit is more repeatable than ball-in-play credit, so it
should win ANY carry-over test even when the other split is the right one. We test that by building
synthetic baseball on the REAL rosters (every real season, team, player and playing time from
roster-change's ps_full.parquet, read-only), with fixed true talent and noise matched to each credit
component's real year-to-year behaviour, and with attribution correct by construction. Then we run
the same R1 statistics roster-change ran (ballast grid chosen on <=2014, level design with
playing-time controls, partial R^2, encompassing coefficient) and see what they report.

Components, all in wins, calibrated on real consecutive seasons (talent variance = covariance of
season-to-season rates; noise per unit playing time from squared differences):
  H  position players' credit under ours (war_pos_seq minus replacement), per PA
  F  pitchers' FIP-type credit (war_pit_fip minus replacement), per out
  D  what ours gives a pitcher beyond FIP-type (war_pit_seq - war_pit_fip): his ball-in-play share, per out

World A ("ours is right"): D is the pitcher's own talent + noise. The team's result is the sum of every
player's realised H + F + D plus team noise. Systems scored:
  ours   position players H, pitchers F + D               (the correct split in world A)
  fip    pitchers F only; the team's total D is spread over its position players by PA (conserving)
  smear  every player gets his team's average ours credit per playing time
World B ("D belongs to the fielders"): D has no pitcher talent; its persistent part is the team's
fielding talent (each position player has u per PA), handed to the team's pitchers by outs share. Truth
credits it to the fielders, so here `fip` (fielders get their own u, the leftover luck spread by PA) is
right and `ours` is wrong. B tells us what the misattribution signature would look like.

The real-data discriminator: in world B a pitcher's D carries over between seasons much better when he
stays with his fielders than when he moves. We measure that in the real data too.
"""
from __future__ import annotations

import json
import os
import pathlib
import sys

os.environ.setdefault("OMP_NUM_THREADS", "1")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = pathlib.Path.cwd()
RC = ROOT / "poc/value-discovery/agents/roster-change"
HERE = ROOT / "poc/value-discovery/agents/adv-roster"
FR = {"MON": "WAS", "FLO": "MIA", "OAK": "ATH"}
GRID = (25, 50, 100, 200, 400, 800, 1600)
SEED = 20261130
TALENT = os.environ.get("BT_SIM_TALENT", "eb")  # "eb": posterior draws from real careers; "iid": random talent


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
	ps = pd.read_parquet(RC / "scratch/ps_full.parquet", columns=["season", "team", "player", "pa", "outs", "war_pos_seq", "war_pit_seq", "war_pit_fip", "rep_pos", "rep_pit"])
	tg = pd.read_parquet(RC / "scratch/tg_full.parquet", columns=["season", "team", "g", "w_neutral"])
	ps["fr"], tg["fr"] = ps.team.replace(FR), tg.team.replace(FR)
	ps["H"] = ps.war_pos_seq - ps.rep_pos
	ps["F"] = ps.war_pit_fip - ps.rep_pit
	ps["D"] = ps.war_pit_seq - ps.war_pit_fip
	return ps, tg


def calibrate(ps: pd.DataFrame) -> dict:
	"""Talent variance and noise variance per unit playing time, per component, from real consecutive
	seasons (player totals over teams; 2020 left out). Also the stayer/mover split of D's carry-over."""
	x = ps[ps.season != 2020]
	a = x.groupby(["season", "player"])[["pa", "outs", "H", "F", "D"]].sum()
	team1 = x.sort_values("pa").groupby(["season", "player"]).fr.agg(lambda s: s.iloc[-1] if s.nunique() == 1 else "MULTI")
	cal, disc = {}, {}
	for c, pt, mn in (("H", "pa", 100), ("F", "outs", 60), ("D", "outs", 60)):
		r = (a[c] / a[pt]).where(a[pt] >= mn).dropna()
		r = r - r.groupby(level=0).transform("mean")
		d = pd.DataFrame({"r": r, "pt": a[pt].reindex(r.index), "fr": team1.reindex(r.index)}).reset_index()
		m = d.merge(d.assign(season=d.season - 1), on=["season", "player"], suffixes=("1", "2"))
		cov = float(np.cov(m.r1, m.r2)[0, 1])
		s2 = float(((m.r1 - m.r2) ** 2).sum() / (1 / m.pt1 + 1 / m.pt2).sum())
		cal[c] = {"var_t": max(cov, 0.0), "sigma2": s2, "yty_r": float(np.corrcoef(m.r1, m.r2)[0, 1]), "n_pairs": len(m)}
		if pt == "outs":
			ok = (m.fr1 != "MULTI") & (m.fr2 != "MULTI")
			for lab, sel in (("same team", ok & (m.fr1 == m.fr2)), ("changed team", ok & (m.fr1 != m.fr2))):
				mm = m[sel]
				rng = np.random.default_rng(SEED)
				bi = rng.integers(0, len(mm), (2000, len(mm)))
				rr = np.array([np.corrcoef(mm.r1.to_numpy()[i], mm.r2.to_numpy()[i])[0, 1] for i in bi])
				disc[f"{c} {lab}"] = {"n": int(len(mm)), "yty_r": round(float(np.corrcoef(mm.r1, mm.r2)[0, 1]), 3), "ci": list(np.percentile(rr, [2.5, 97.5]).round(3)),
					"cov_x1e6": round(float(np.cov(mm.r1, mm.r2)[0, 1]) * 1e6, 3)}
	return cal, disc


class R1:
	"""The R1 level-design machinery, written to the roster-change RESULT.md description."""

	def __init__(self, ps: pd.DataFrame, tg: pd.DataFrame):
		self.rows = ps[["season", "team", "fr", "player", "pa", "outs"]].reset_index(drop=True)
		self.real = ps[["season", "pa", "outs", "H", "F", "D"]].reset_index(drop=True)
		x = self.real[self.real.season != 2020].groupby("season").sum()
		self.lgrate = {"H": x.H / x.pa, "F": x.F / x.outs, "D": x.D / x.outs}
		r = self.rows
		self.g = tg.set_index(["season", "fr"]).g
		self.idx = self.g[self.g.index.get_level_values(0) >= 1999].index
		src_pl = r.groupby(["season", "player"]).size().index
		dst = r.groupby(["season", "fr", "player"], as_index=False)[["pa", "outs"]].sum()
		dst = dst[dst.season >= 1999].reset_index(drop=True)
		prev = pd.MultiIndex.from_arrays([dst.season - 1, dst.player])
		st = set(zip(r.season, r.fr, r.player))
		stay = np.array([(s - 1, f, p) in st for s, f, p in zip(dst.season, dst.fr, dst.player)])
		self.cat = np.where(stay, "stay", np.where(prev.isin(src_pl), "arr", "nop"))
		self.dst, self.prev = dst, prev
		self.sc = (162 / self.g.reindex(pd.MultiIndex.from_frame(dst[["season", "fr"]]))).to_numpy()
		self.gkey = [dst.season.to_numpy(), dst.fr.to_numpy()]
		ctrl = {}
		for c in ("arr", "nop"):
			m = self.cat == c
			for col in ("pa", "outs"):
				ctrl[f"{c}_{col}"] = self._agg(dst[col].to_numpy() * self.sc, m)
		self.C = self.dm(pd.DataFrame(ctrl)).to_numpy()
		yrs = self.idx.get_level_values(0).to_numpy()
		self.train = yrs <= 2014
		self.test = (yrs >= 2015) & ~np.isin(yrs, (2020, 2021))
		self.allr = ~np.isin(yrs, (2020, 2021))
		# source playing time per (season, player)
		self.src_pt = r.groupby(["season", "player"])[["pa", "outs"]].sum()
		self.src_key = pd.MultiIndex.from_frame(r[["season", "player"]])

	def _agg(self, v: np.ndarray, m: np.ndarray) -> pd.Series:
		return pd.Series(v[m]).groupby([k[m] for k in self.gkey]).sum().reindex(self.idx).fillna(0.0)

	def dm(self, s):
		return s - s.groupby(level=0).transform("mean")

	def pieces(self, pos: np.ndarray, pit: np.ndarray, k: tuple[int, int]) -> dict[str, np.ndarray]:
		"""Credit per source row (wins) -> demeaned stayers' and arrivals' pieces at ballast k."""
		cr = pd.DataFrame({"pos": pos, "pit": pit}).groupby([self.rows.season, self.rows.player]).sum()
		rp = (cr.pos / (self.src_pt.pa + k[0])).reindex(self.prev).fillna(0).to_numpy()
		rq = (cr.pit / (self.src_pt.outs + k[1])).reindex(self.prev).fillna(0).to_numpy()
		v = (rp * self.dst.pa.to_numpy() + rq * self.dst.outs.to_numpy()) * self.sc
		return {c: self.dm(self._agg(v, self.cat == c)).to_numpy() for c in ("stay", "arr")}

	def choose_k(self, pos, pit, Y) -> tuple[int, int]:
		"""Each ballast picked separately (other at 200 / 100), best training correlation of stay+arr with Y."""
		best = []
		for which in (0, 1):
			bk, br = None, -9
			for k in GRID:
				kk = (k, 100) if which == 0 else (200, k)
				p = self.pieces(pos, pit, kk)
				x = (p["stay"] + p["arr"])[self.train]
				rr = np.corrcoef(x, Y[self.train])[0, 1]
				if rr > br:
					bk, br = k, rr
			best.append(bk)
		return tuple(best)


def fit(X, y):
	A = np.column_stack([np.ones(len(y)), X])
	b = np.linalg.lstsq(A, y, rcond=None)[0]
	return b[1:], ((y - A @ b) ** 2).sum()


def pr2(X, y, j):
	b, s1 = fit(X, y)
	_, s0 = fit(np.delete(X, j, axis=1), y)
	return b, 1 - s1 / s0


def simulate(r1: R1, cal: dict, world: str, rng: np.random.Generator, eta_sd: float, choose: bool) -> dict:
	rows = r1.rows
	players = rows.player.unique()
	pid = pd.Index(players).get_indexer(rows.player)
	pa, outs = rows.pa.to_numpy(float), rows.outs.to_numpy(float)
	# fixed true talent per player, drawn from its posterior given his REAL career credit (empirical Bayes),
	# so the real sorting of good players onto good teams is kept; marginal variance stays var_t
	t = {}
	for c, ptc in (("H", "pa"), ("F", "outs"), ("D", "outs")):
		cen = r1.real[c].to_numpy() - r1.real[ptc].to_numpy() * r1.real.season.map(r1.lgrate[c]).to_numpy()
		cc = pd.Series(cen).groupby(rows.player.to_numpy()).sum().reindex(players).to_numpy()
		pt = pd.Series(r1.real[ptc].to_numpy()).groupby(rows.player.to_numpy()).sum().reindex(players).to_numpy()
		vt, s2 = cal[c]["var_t"], cal[c]["sigma2"]
		pv = 1 / (1 / vt + pt / s2)
		t[c] = pv * cc / s2 + rng.normal(0, 1, len(players)) * np.sqrt(pv) if TALENT == "eb" else rng.normal(0, np.sqrt(vt), len(players))
	noise = lambda c, pt: rng.normal(0, 1, len(pt)) * np.sqrt(cal[c]["sigma2"] * pt)
	H = pa * t["H"][pid] + noise("H", pa)
	F = outs * t["F"][pid] + noise("F", outs)
	tkey = [rows.season, rows.team]
	tsum = lambda v: pd.Series(v).groupby(tkey).transform("sum").to_numpy()
	pa_sh = pa / tsum(pa)
	out_sh = outs / np.maximum(tsum(outs), 1)
	if world == "A":
		D = outs * t["D"][pid] + noise("D", outs)
		ours = (H, F + D)
		fip = (H + pa_sh * tsum(D), F)
		true_pos, true_pit = ours
	else:
		# persistent part of D is fielders' talent; same total talent variance at team level as world A
		var_u = cal["D"]["var_t"] * np.mean(tsum(outs ** 2)) / np.mean(tsum(pa ** 2))
		u = rng.normal(0, np.sqrt(var_u), len(players))[pid]
		FT = tsum(pa * u)  # team's realised fielding production (wins)
		Dn = noise("D", outs)
		D = out_sh * FT + Dn  # what "ours" hands the pitchers
		ours = (H, F + D)
		fip = (H + pa * u + pa_sh * tsum(Dn), F)  # fielders get their own production, the leftover luck by PA
		true_pos, true_pit = fip
	sm_pos = pa * tsum(ours[0]) / tsum(pa)
	sm_pit = outs * tsum(ours[1]) / np.maximum(tsum(outs), 1)
	# team result: sum of realised true credit in destination games + team noise, wins per 162 above 81
	tot = pd.Series(true_pos + true_pit).groupby([rows.season, rows.fr]).sum().reindex(r1.idx).fillna(0.0)
	Y = r1.dm(tot * 162 / r1.g.reindex(r1.idx)).to_numpy() + rng.normal(0, eta_sd, len(r1.idx))
	systems = {"ours": ours, "fip": fip, "smear": (sm_pos, sm_pit)}
	ks = {n: (r1.choose_k(*v, Y) if choose else ((200, 100) if n != "smear" else (800, 1600))) for n, v in systems.items()}
	res = {"sd_Y": float(Y[r1.test].std())}
	X = {}
	for n, v in systems.items():
		p = r1.pieces(*v, ks[n])
		X[n] = np.column_stack([p["stay"], p["arr"], r1.C])
		for lab, sel in (("test", r1.test), ("all", r1.allr)):
			b, r2 = pr2(X[n][sel], Y[sel], 1)
			res[f"{lab}:{n}:stay"], res[f"{lab}:{n}:arr"], res[f"{lab}:{n}:pr2"] = b[0], b[1], r2
	for lab, sel in (("test", r1.test), ("all", r1.allr)):
		res[f"{lab}:smear-ours:pr2"] = res[f"{lab}:smear:pr2"] - res[f"{lab}:ours:pr2"]
		res[f"{lab}:fip-ours:pr2"] = res[f"{lab}:fip:pr2"] - res[f"{lab}:ours:pr2"]
		pf, po = r1.pieces(*fip, ks["ours"]), r1.pieces(*ours, ks["ours"])
		Z = np.column_stack([X["ours"], (pf["arr"] - po["arr"]), (pf["stay"] - po["stay"])])[sel]
		res[f"{lab}:encompass_fip"] = fit(Z, Y[sel])[0][X["ours"].shape[1]]
		# component regression (R3-style): stayers' and arrivals' pieces of H, F, D at ours' ballasts
		ph = r1.pieces(H, np.zeros_like(H), ks["ours"])
		pfp = r1.pieces(np.zeros_like(F), F, ks["ours"])
		pd_ = r1.pieces(np.zeros_like(D), D, ks["ours"])
		W = np.column_stack([ph["stay"], ph["arr"], pfp["stay"], pfp["arr"], pd_["stay"], pd_["arr"], r1.C])[sel]
		b = fit(W, Y[sel])[0]
		for i, nm in enumerate(("H_stay", "H_arr", "F_stay", "F_arr", "D_stay", "D_arr")):
			res[f"{lab}:comp:{nm}"] = b[i]
	res["k_ours"], res["k_fip"] = ks["ours"], ks["fip"]
	return res


def main() -> None:
	nrep = int(sys.argv[1]) if len(sys.argv) > 1 else 40
	ps, tg = load()
	cal, disc = calibrate(ps)
	r1 = R1(ps, tg)
	# team noise: real target minus the real team sum of ours (both per 162, season-demeaned), i.e. what
	# a conserving credit leaves unexplained in the same games (BaseRuns vs linear weights, rounding)
	tot = (ps.war_pos_seq + ps.war_pit_seq).groupby([ps.season, ps.fr]).sum().reindex(r1.idx)
	yv = tg.set_index(["season", "fr"]).w_neutral.reindex(r1.idx)
	resid = r1.dm(yv) - r1.dm(tot * 162 / r1.g.reindex(r1.idx))
	eta_sd = float(resid[r1.allr].std())
	out = {"calibration": cal, "real_D_carryover_by_team_change": disc, "eta_sd_wins": eta_sd,
		"real_sd_Y_test": float(r1.dm(yv).to_numpy()[r1.test].std()), "nrep": nrep, "talent": TALENT}
	rng = np.random.default_rng(SEED)
	for world in ("A", "B"):
		reps = [simulate(r1, cal, world, rng, eta_sd, choose=True) for i in range(nrep)]
		df = pd.DataFrame([{k: v for k, v in r.items() if not k.startswith("k_")} for r in reps])
		out[f"world_{world}"] = {c: {"mean": round(float(df[c].mean()), 3), "p2.5": round(float(df[c].quantile(0.025)), 3), "p97.5": round(float(df[c].quantile(0.975)), 3),
			"share>0": round(float((df[c] > 0).mean()), 3)} for c in df.columns}
		out[f"world_{world}"]["ballasts_chosen_first20"] = {"ours": pd.Series([str(r["k_ours"]) for r in reps[:20]]).value_counts().to_dict(),
			"fip": pd.Series([str(r["k_fip"]) for r in reps[:20]]).value_counts().to_dict()}
		print(world, "done", flush=True)
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / f"results/stability_sim_{TALENT}.json").write_text(json.dumps(out, indent="\t", default=float) + "\n")
	print(json.dumps({k: v for k, v in out.items() if not k.startswith("world")}, indent=1, default=float))
	for w in ("A", "B"):
		for k, v in out[f"world_{w}"].items():
			if "all:" in k or "test:encompass" in k or "test:smear-ours" in k or k == "sd_Y" or "test:ours" in k:
				print(w, k, v)


if __name__ == "__main__":
	main()
