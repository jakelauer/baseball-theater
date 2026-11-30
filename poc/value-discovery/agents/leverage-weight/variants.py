"""leverage-weight, stage 3: build every variant from v2.1's rows and the play ledger, per row, and write
per-stint, per-team-game and per-parity (odd/even team game) WAR tables for grading and player checks.

Variants (each a step on top of v2.1, Retrosheet rule, war-v21's v21cfg()):
  W1 <shape><tau>  blowout taper (ledger.py): step or linear fade past pre-play leading-side WE tau
  W2 k             weight 1 + k (LI - 1), LI rescaled to mean 1 per league-season
  W6 team          LI / team-season mean LI (offence rows by the batting team, defence rows by the fielding team)
  W6 player        LI / the player-season's own mean LI in that role
  W5 tau k5        filter and rescale: credit per opportunity on representative plays only (pre-play
                   leading WE <= tau, pitcher not a position player), shrunk toward the player's overall
                   rate with k5 opportunities, credited at his full playing time; per stint and role
                   (batting and running per PA / per batter-or-runner play, pitching per batter faced /
                   per play pitched, fielding per play on the field); each role's league-season total is
                   then reset to v2.1's (the conservation cost is reported)
  W3pp             position players pitching as a context, zero-sum inside the play (schedule kept)
  W3full           per-PA opponent quality both ways (ledger.py), REPLACING the schedule term;
                   coefficients fitted on 1998-2014 like the schedule term's
  combos           chosen W1/W2 + W3full, chosen W5 + W3full, W6 team + W3full
Selection of tau, shape, k, k5 is on 1998-2014 actual wins only (the target the idea is meant to
serve); nothing is tuned on 2015-2025.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/leverage-weight/variants.py
Writes scratch/stint.parquet, scratch/team_game.parquet, scratch/parity.parquet, results/variants.json.
"""
from __future__ import annotations

import json
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent))
import common as C  # noqa: E402
import parts  # noqa: E402
from parts import v2, v21  # noqa: E402

sys.path.insert(0, str(C.AG / "target-principles"))
import ladder as tp  # noqa: E402

KB = ["season", "gid", "team", "player"]
TAUS = (90, 95, 98)


REF: dict = {}


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
	R = v21.Rows21()
	B, P, F = parts.rows21(R, v21.v21cfg())
	REF["war"] = v21.build21(R, v21.v21cfg()).set_index(["season", "team", "player"]).war
	del R
	lb = pd.read_parquet(C.SCR / "led_bat.parquet")
	n0 = len(B)
	B = B.merge(lb, on=KB, how="left", suffixes=("", "_led"))
	assert len(B) == n0 and B.nrole.notna().all(), "every batter row needs a ledger row"
	assert float((B.pa - B.pa_led).abs().max()) == 0.0
	lp = pd.read_parquet(C.SCR / "led_pit.parquet")
	n0 = len(P)
	P = P.merge(lp, on=KB, how="left", suffixes=("", "_led"))
	assert len(P) == n0 and P.nall.notna().all()
	assert float((P.bf - P.bf_led).abs().max()) == 0.0
	lf = pd.read_parquet(C.SCR / "led_fld.parquet")
	n0 = len(F)
	F = F.merge(lf, on=KB + ["pos"], how="left")
	assert len(F) == n0
	miss = F.nall.isna()
	if miss.any():  # fielder rows with no on-field plays at that position (pos 1 = the pitcher's own fielding): use his pitcher row's plays
		rw = [c for c in lp.columns if c.startswith("Rw_")] + ["nall"]
		fill = F.loc[miss, KB].merge(lp[KB + rw], on=KB, how="left")
		F.loc[miss, rw] = fill[rw].to_numpy()
		F[rw] = F[rw].fillna(0.0)
		print("fielder rows filled from the pitcher row:", int(miss.sum()), "positions", F.loc[miss, "pos"].value_counts().to_dict())
	# centring constants, exactly the prior study's: batters by (season, pitcher batting), pitchers by (season, faced a pitcher)
	B["isp"] = B.pa_p > B.pa / 2
	m = B.groupby(["season", "isp"]).X_one.sum() / B.groupby(["season", "isp"]).pa.sum()
	B["m"] = pd.MultiIndex.from_arrays([B.season, B.isp]).map(m).to_numpy()
	dm = pd.read_parquet(C.WARDATA / "credit" / "def_means.parquet")
	rate = (dm.lw_def / dm.bf).groupby([dm.season, dm.vp]).first()
	P["r1"] = pd.MultiIndex.from_arrays([P.season, np.ones(len(P), dtype=int)]).map(rate).to_numpy()
	P["r0"] = pd.MultiIndex.from_arrays([P.season, np.zeros(len(P), dtype=int)]).map(rate).to_numpy()
	P["r1"] = P.r1.fillna(0.0)
	B["Eb"] = B.X_one - B.m * B.S_one
	P["Ep"] = -P.X_one - P.r1 * P.V_one - P.r0 * (P.S_one - P.V_one)
	B["Rb"] = B.raa - B.Eb
	P["Rp"] = P.raa - P.Ep
	return B, P, F


def wmean(num: pd.Series, den: pd.Series) -> np.ndarray:
	return np.where(den > 0, num / den.where(den > 0, 1.0), 1.0)


class Build:
	def __init__(self) -> None:
		self.B, self.P, self.F = load()
		B, P = self.B, self.P
		# W3-full coefficients, fitted on 1998-2014 rows like the prior's schedule coefficients
		for t in (B, P):
			mu = t.groupby("season").A_one.transform("sum") / t.groupby("season").S_one.transform("sum")
			t["mu"] = mu.to_numpy()
		fb, fp = B.season <= C.FIT_END, P.season <= C.FIT_END
		xb = (B.A_one - B.mu * B.S_one)[fb]
		xp = (P.A_one - P.mu * P.S_one)[fp]
		self.c3p = float(-(P.Ep[fp] * xp).sum() / (xp * xp).sum())
		self.c3b = float((B.Eb[fb] * -xb).sum() / (xb * xb).sum())
		print("W3 coefficients (fit 1998-2014; 1 = the model's expectation is the right size): batters %.3f pitchers %.3f" % (self.c3b, self.c3p))
		# what is left of the schedule term once W3-full is in: refit its coefficient on 1998-2014 rows
		# (value after W3-full regressed on the booked schedule term; 1 would mean all of it is still needed)
		yb = (B.Eb + self.c3b * (B.A_one - B.mu * B.S_one))[fb]
		yp = (P.Ep + self.c3p * (P.A_one - P.mu * P.S_one))[fp]
		self.rsb = float(-(B.sched[fb] * yb).sum() / (B.sched[fb] ** 2).sum())
		self.rsp = float(-(P.sched[fp] * yp).sum() / (P.sched[fp] ** 2).sum())
		print("schedule remainder coefficients after W3-full (fit): batters %.3f pitchers %.3f" % (self.rsb, self.rsp))
		# per player-season mean leverage by role (W6 player)
		# (shrunk toward 1 with 50 plays, so a player with a handful of plays is not divided by a tiny mean)
		for t, n in ((B, "nrole"), (P, "nall"), (self.F, "nall")):
			g = t.groupby(["season", "player"])
			t["Lps"] = ((g["Rw_li"].transform("sum") + 50.0) / (g[n].transform("sum") + 50.0)).to_numpy()

	# ---- per-row RAA for a play weight (linear in the weight)
	def weighted(self, w: str, w3: bool = False, w3pp: bool = False, rem: bool = True) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
		"""rem: with W3-full, keep the refitted remainder of the schedule term (False: drop the schedule term)."""
		B, P, F = self.B, self.P, self.F
		rb = B.Rb - ((1 - (self.rsb if rem else 0.0)) * B.sched if w3 else 0.0)
		rp = P.Rp - ((1 - (self.rsp if rem else 0.0)) * P.sched if w3 else 0.0)
		eb = B[f"X_{w}"] - B.m * B[f"S_{w}"]
		ep = -P[f"X_{w}"] - P.r1 * P[f"V_{w}"] - P.r0 * (P[f"S_{w}"] - P[f"V_{w}"])
		if w3:
			eb = eb + self.c3b * (B[f"A_{w}"] - B.mu * B[f"S_{w}"])
			ep = ep + self.c3p * (P[f"A_{w}"] - P.mu * P[f"S_{w}"])
		if w3pp:
			eb = eb - B[f"Q_{w}"]
			ep = ep + P[f"Q_{w}"]
		bb = eb + wmean(B[f"Rw_{w}"], B.nrole) * rb
		pp = ep + wmean(P[f"Rw_{w}"], P.nall) * rp
		ff = wmean(F[f"Rw_{w}"], F.nall) * F.raa
		return bb.to_numpy(), pp.to_numpy(), ff.to_numpy()

	def w6player(self, w3: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
		b, p, f = self.weighted("li", w3)
		return b / self.B.Lps.to_numpy(), p / self.P.Lps.to_numpy(), f / self.F.Lps.to_numpy()

	def filtered(self, tau: int, k5: float, w3: bool = False) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict]:
		"""W5: per stint and role, credit per opportunity on representative plays, shrunk toward the overall rate."""
		B, P, F = self.B, self.P, self.F
		r = f"r{tau}"
		out, cost = [], {}
		for name, t, ev in (("bat", B, True), ("pit", P, True), ("fld", F, False)):
			x = pd.DataFrame({"season": t.season, "team": t.team, "player": t.player})
			if name == "fld":
				x["pos"] = t.pos
			key = list(x.columns)
			opp = t.nrole if name == "bat" else t.nall
			rest = t.Rb if name == "bat" else (t.Rp if name == "pit" else t.raa)
			if w3 and name != "fld":
				rest = rest - (1 - (self.rsb if name == "bat" else self.rsp)) * t.sched
			x["o_all"], x["o_rep"] = opp, t[f"Rw_{r}"]
			x["r_all"], x["r_rep"] = rest, wmean(t[f"Rw_{r}"], opp) * rest
			if ev:
				n = t.pa if name == "bat" else t.bf
				e_all = t.Eb if name == "bat" else t.Ep
				if name == "bat":
					e_rep = t[f"X_{r}"] - t.m * t[f"S_{r}"]
				else:
					e_rep = -t[f"X_{r}"] - t.r1 * t[f"V_{r}"] - t.r0 * (t[f"S_{r}"] - t[f"V_{r}"])
				if w3:
					c = self.c3b if name == "bat" else self.c3p
					e_all = e_all + c * (t.A_one - t.mu * t.S_one)
					e_rep = e_rep + c * (t[f"A_{r}"] - t.mu * t[f"S_{r}"])
				x["n_all"], x["n_rep"], x["e_all"], x["e_rep"] = n, t[f"S_{r}"], e_all, e_rep
			g = x.groupby(key)
			cols = [c for c in x.columns if c not in key]
			s = g[cols].transform("sum")
			rate_r = (s.r_rep + k5 * s.r_all / s.o_all.where(s.o_all > 0, 1.0)) / (s.o_rep + k5).where((s.o_rep + k5) > 0, 1.0)
			rate_r = np.where(s.o_all > 0, rate_r, 0.0)
			v = rate_r * opp.to_numpy()
			if ev:
				rate_e = (s.e_rep + k5 * s.e_all / s.n_all.where(s.n_all > 0, 1.0)) / (s.n_rep + k5).where((s.n_rep + k5) > 0, 1.0)
				rate_e = np.where(s.n_all > 0, rate_e, 0.0)
				v = v + rate_e * x.n_all.to_numpy()
				ref = x.e_all + x.r_all
			else:
				ref = x.r_all
			# reset the role's league-season total to the unweighted (v2.1 or v2.1+W3) total, per opportunity
			o_reset = (x.n_all if ev else x.o_all).to_numpy()
			gap = pd.Series(v - ref.to_numpy()).groupby(t.season.to_numpy()).sum()
			per = gap / pd.Series(o_reset).groupby(t.season.to_numpy()).sum()
			v = v - o_reset * t.season.map(per).to_numpy()
			cost[name] = round(float(gap.abs().mean()), 1)
			out.append(np.asarray(v))
		return out[0], out[1], out[2], {"mean |league-season reset| runs, by role": cost}


def main() -> None:
	bd = Build()
	B, P, F = bd.B, bd.P, bd.F
	# group codes over the stacked rows (batter, pitcher, fielder), computed once
	keys = pd.concat([t[["season", "team", "player", "gid"]] for t in (B, P, F)], ignore_index=True)
	conv = np.concatenate([t.conv.to_numpy() for t in (B, P, F)])
	rep = np.concatenate([t.rep.to_numpy() for t in (B, P, F)])
	g = keys[["season", "team", "gid"]].drop_duplicates().copy()
	g["o"] = g.gid.str[3:]
	g = g.sort_values(["season", "team", "o"])
	g["n"] = g.groupby(["season", "team"]).cumcount()
	odd = keys.merge(g[["season", "team", "gid", "n"]], on=["season", "team", "gid"], how="left").n.to_numpy() % 2
	keys["odd"] = odd.astype(np.int8)
	codes, idx = {}, {}
	for nm, cols in (("stint", ["season", "team", "player"]), ("tgame", ["season", "team", "gid"]), ("parity", ["season", "team", "player", "odd"]), ("season", ["season"]), ("game", ["gid"])):
		c, u = pd.MultiIndex.from_frame(keys[cols]).factorize()
		codes[nm], idx[nm] = c, u.set_names(cols)
	del keys
	stint, tgame, parity = {}, {}, {}
	info = {"W3 coefficients": {"batters": round(bd.c3b, 3), "pitchers": round(bd.c3p, 3)}, "schedule remainder coefficients after W3-full": {"batters": round(bd.rsb, 3), "pitchers": round(bd.rsp, 3)}}

	opp = np.concatenate([B.pa.to_numpy(), P.bf.to_numpy(), F.nall.to_numpy()]).astype(np.float64)
	role = np.concatenate([np.zeros(len(B), dtype=np.int8), np.ones(len(P), dtype=np.int8), np.full(len(F), 2, dtype=np.int8)])
	sr = codes["season"] * 3 + role
	nsr = int(sr.max()) + 1
	base = {}

	def wopp(w: str) -> np.ndarray:
		"""Weighted opportunities per row (weight summed over the row's PAs / batters faced / plays on the field)."""
		return np.concatenate([B[f"S_{w}"].to_numpy(), P[f"S_{w}"].to_numpy(), F[f"Rw_{w}"].to_numpy()]).astype(np.float64)

	def add(name: str, b: np.ndarray, p: np.ndarray, f: np.ndarray, reset: str | None = None, wo: np.ndarray | None = None) -> None:
		"""reset: name of the unweighted base whose league-season total per role this variant is reset to
		(the units rule for weighted variants); the size of the reset is reported as the conservation cost."""
		v = np.concatenate([np.asarray(b, dtype=np.float64), np.asarray(p, dtype=np.float64), np.asarray(f, dtype=np.float64)])
		if name in ("v2.1", "W3full"):
			base[name] = np.bincount(sr, v, nsr)
		if reset is not None:
			o = opp if wo is None else wo
			gap = np.bincount(sr, v, nsr) - base[reset]
			per = gap / np.maximum(np.bincount(sr, o, nsr), 1.0)
			v = v - o * per[sr]
			info.setdefault("reset", {})[name] = {"mean league-season gap per role before re-centring, runs (bat, pit, fld)": [round(float(gap[r::3].mean()), 1) for r in range(3)],
				"mean |gap|": [round(float(np.abs(gap[r::3]).mean()), 1) for r in range(3)], "mean all-role gap": round(float((gap[0::3] + gap[1::3] + gap[2::3]).mean()), 1)}
		war = conv * v + rep
		stint[name] = np.bincount(codes["stint"], war)
		tgame[name] = np.bincount(codes["tgame"], war)
		parity[name] = np.bincount(codes["parity"], war)
		lgs = np.bincount(codes["season"], v)
		gnet = np.bincount(codes["game"], v)
		info.setdefault("conservation", {})[name] = {"largest |league-season RAA total|, runs": round(float(np.abs(lgs).max()), 2), "SD of both teams' RAA summed per game, runs": round(float(gnet.std()), 3)}
		print("built", name, flush=True)

	add("v2.1", *bd.weighted("one"))
	chk = float(np.abs(pd.Series(stint["v2.1"], index=idx["stint"]) - REF["war"].reindex(idx["stint"])).max())
	info["v2.1 rebuilt from the ledger vs build21, max |diff| wins per stint"] = float(chk)
	print("v2.1 check", chk)
	assert chk < 1e-6
	for t in TAUS:
		add(f"W1 step {t}", *bd.weighted(f"s{t}"), reset="v2.1", wo=wopp(f"s{t}"))
		add(f"W1 linear {t}", *bd.weighted(f"l{t}"), reset="v2.1", wo=wopp(f"l{t}"))
	b1, p1, f1 = bd.weighted("one")
	bl, pl, fl = bd.weighted("li")
	for k in (0.25, 0.5, 0.75, 1.0):
		add(f"W2 k={k}", (1 - k) * b1 + k * bl, (1 - k) * p1 + k * pl, (1 - k) * f1 + k * fl, reset="v2.1", wo=(1 - k) * wopp("one") + k * wopp("li"))
	add("W6 team", *bd.weighted("lit"), reset="v2.1", wo=wopp("lit"))
	add("W6 player", *bd.w6player(), reset="v2.1", wo=wopp("li") / np.concatenate([B.Lps, P.Lps, F.Lps]))
	for t in TAUS:
		for k5 in (0, 100, 400):
			b, p, f, cost = bd.filtered(t, k5)
			info.setdefault("W5 reset", {})[f"W5 {t} k={k5}"] = cost
			add(f"W5 {t} k={k5}", b, p, f)
	add("W3pp", *bd.weighted("one", w3pp=True))
	add("W3full", *bd.weighted("one", w3=True))
	add("W3full, schedule dropped", *bd.weighted("one", w3=True, rem=False))
	# W3 sizes per player-season vs the schedule term
	tb = (bd.c3b * (B.A_one - B.mu * B.S_one))
	tp_ = (bd.c3p * (P.A_one - P.mu * P.S_one))
	for t in (B, P):
		t["mu2"] = (t.groupby("season").A2_one.transform("sum") / t.groupby("season").S_one.transform("sum")).to_numpy()
	tb2 = bd.c3b * (B.A2_one - B.mu2 * B.S_one)
	tp2 = bd.c3p * (P.A2_one - P.mu2 * P.S_one)
	sz = {}
	for lab, t, term, t2, n, lim, rs in (("hitters 400+ PA", B, tb, tb2, "pa", 400, bd.rsb), ("pitchers 400+ BF", P, tp_, tp2, "bf", 400, bd.rsp)):
		g = pd.DataFrame({"season": t.season, "player": t.player, "w3": term, "w3np": t2, "sched": t.sched, "n": t[n]}).groupby(["season", "player"]).sum()
		g = g[g.n >= lim]
		sz[lab] = {"SD W3-full term (runs)": round(float(g.w3.std()), 2), "SD of its platoon-free version": round(float(g.w3np.std()), 2), "SD schedule term (runs)": round(float(g.sched.std()), 2),
			"SD W3-full + schedule remainder": round(float((g.w3 + rs * g.sched).std()), 2), "corr W3 vs schedule": round(float(np.corrcoef(g.w3, g.sched)[0, 1]), 3), "n": int(len(g))}
	info["W3-full size per player-season"] = sz
	# what is left of the schedule after W3-full: slope of value on the schedule term (held-out rows)
	ho = B.season > C.FIT_END
	slope = lambda x, y: float((x * y).sum() / (x * x).sum())
	xs = B.sched[ho]
	info["schedule left after W3-full (held-out batter rows; slope of value on the schedule term: -1 = schedule untouched, 0 = absorbed)"] = {
		"batting value without either term": round(slope(xs, B.Eb[ho]), 3), "with W3-full term": round(slope(xs, (B.Eb + tb)[ho]), 3)}
	hp = P.season > C.FIT_END
	info["same, pitchers"] = {"without either": round(slope(P.sched[hp], P.Ep[hp]), 3), "with W3-full": round(slope(P.sched[hp], (P.Ep + tp_)[hp]), 3)}
	# W3 size of team totals
	tt = pd.concat([pd.DataFrame({"s": t.season, "t": t.team, "v": v}) for t, v in ((B, tb), (P, tp_))]).groupby(["s", "t"]).v.sum()
	ts = pd.concat([pd.DataFrame({"s": t.season, "t": t.team, "v": t.sched}) for t in (B, P)]).groupby(["s", "t"]).v.sum()
	info["team-season SD (runs): W3-full term, schedule term, corr"] = [round(float(tt.std()), 2), round(float(ts.std()), 2), round(float(np.corrcoef(tt, ts.reindex(tt.index))[0, 1]), 3)]

	# ---- select on fit seasons by actual wins, then the combos
	tg = pd.read_parquet(C.AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), ["season", "team"])[["g", "real", "N0", "N2x", "N2"]]
	del tg
	season = T.index.get_level_values("season")
	fit = np.flatnonzero(season <= C.FIT_END)

	def fit_rmse(name: str) -> float:
		w = pd.Series(stint[name], index=idx["stint"]).groupby(level=[0, 1]).sum()
		pred = ((0.5 - v2.REP_WINPCT) * 162 + w * 162 / T.g.reindex(w.index)).reindex(T.index)
		return float(np.sqrt(np.mean((pred.to_numpy() - T.real.to_numpy())[fit] ** 2)))

	fits = {n: round(fit_rmse(n), 4) for n in stint}
	info["fit-season (1998-2014) actual-wins RMSE, used for selection"] = fits
	best1 = min([n for n in fits if n.startswith("W1")], key=fits.get)
	best2 = min([n for n in fits if n.startswith("W2")], key=fits.get)
	best5 = min([n for n in fits if n.startswith("W5")], key=fits.get)
	best12 = best1 if fits[best1] <= fits[best2] else best2
	info["selected"] = {"W1": best1, "W2": best2, "best of W1/W2": best12, "W5": best5}
	print("selected", info["selected"])

	def build_named(name: str, w3: bool) -> tuple:
		if name.startswith("W1"):
			sh, t = name.split()[1:3]
			return bd.weighted(("s" if sh == "step" else "l") + t, w3)
		if name.startswith("W2"):
			k = float(name.split("=")[1])
			b1, p1, f1 = bd.weighted("one", w3)
			bl, pl, fl = bd.weighted("li", w3)
			return (1 - k) * b1 + k * bl, (1 - k) * p1 + k * pl, (1 - k) * f1 + k * fl
		if name.startswith("W5"):
			t, k5 = name.split()[1], float(name.split("=")[1])
			return bd.filtered(int(t), k5, w3)[:3]
		raise ValueError(name)

	if best12.startswith("W2"):
		k12 = float(best12.split("=")[1])
		wo12 = (1 - k12) * wopp("one") + k12 * wopp("li")
	elif best12.startswith("W1"):
		sh, t12 = best12.split()[1:3]
		wo12 = wopp(("s" if sh == "step" else "l") + t12)
	else:
		wo12 = None
	add(f"{best12} + W3full", *build_named(best12, True), reset=None if best12.startswith("W5") else "W3full", wo=wo12)
	add(f"{best5} + W3full", *build_named(best5, True))
	add("W6 team + W3full", *bd.weighted("lit", True), reset="W3full", wo=wopp("lit"))
	add("W6 player + W3full", *bd.w6player(True), reset="W3full", wo=wopp("li") / np.concatenate([B.Lps, P.Lps, F.Lps]))

	pd.DataFrame(stint, index=idx["stint"]).reset_index().to_parquet(C.SCR / "stint.parquet", index=False)
	pd.DataFrame(tgame, index=idx["tgame"]).reset_index().to_parquet(C.SCR / "team_game.parquet", index=False)
	pd.DataFrame(parity, index=idx["parity"]).reset_index().to_parquet(C.SCR / "parity.parquet", index=False)
	# playing-time and role facts per stint for the player checks
	pb = B.groupby(["season", "team", "player"]).agg(pa=("pa", "sum"), pa_li=("S_li", "sum"), pa_rep95=("S_r95", "sum"), sched_b=("sched", "sum"))
	pb["w3_b"] = tb.groupby([B.season, B.team, B.player]).sum()
	pb["w3np_b"] = tb2.groupby([B.season, B.team, B.player]).sum()
	pq = P.groupby(["season", "team", "player"]).agg(bf=("bf", "sum"), bf_li=("S_li", "sum"), outs=("outs", "sum"), sp_outs=("sp_outs", "sum"), bf_rep95=("S_r95", "sum"), sched_p=("sched", "sum"))
	pq["w3_p"] = tp_.groupby([P.season, P.team, P.player]).sum()
	pq["w3np_p"] = tp2.groupby([P.season, P.team, P.player]).sum()
	pf = F.groupby(["season", "team", "player", "pos"]).outs.sum().unstack(fill_value=0.0)
	pf.columns = [f"fo{c}" for c in pf.columns]
	facts = pb.join(pq, how="outer").join(pf, how="outer").fillna(0.0)
	facts.reset_index().to_parquet(C.SCR / "facts.parquet", index=False)
	(C.RES / "variants.json").write_text(json.dumps(info, indent="\t") + "\n")
	print(json.dumps({k: v for k, v in info.items() if k != "fit-season (1998-2014) actual-wins RMSE, used for selection"}, indent=1))


if __name__ == "__main__":
	main()
