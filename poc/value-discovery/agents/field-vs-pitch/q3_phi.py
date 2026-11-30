"""field-vs-pitch, question 3: which pitcher/fielder split of the ball-in-play result maps to wins best?

A. Team grade at each setting (v2.2 = v2.1 + W3-full, per stint, held out 2015-2025 without 2020, three
   targets: neutral BaseRuns+ N2x, neutral PythagenPat on real runs N0, actual wins). phi in {0, .25, .465,
   .75, 1} (Retrosheet rule) and Statcast weighting w in {.5, .75, 1, 1.25, 1.5} (2023-25). Every setting
   conserves inside the team, so the team totals are identical; this is asserted and the grade printed once.

B. Follows-the-player (team change) test, Retrosheet rule, every season pair (y-1, y) without 2020.
   For each team T: dA = change in T's ball-in-play result beyond batted-ball type per ball in play
   (runs per 4,000 balls). Arrivals bring a rate carried over from their y-1 stints with OTHER teams;
   departures take away a rate earned in y with their NEW teams (both from other teams' games, never T's).
   Raw movers' sums: MF (fielders' location-free rating, tz_adj + slack, per ball on the field, times
   share of T's balls) and MP (pitchers' own result beyond type per ball, times share of T's balls).
   Credit at phi says dA = phi x MF + (1 - phi) x MP. Graded per phi: correlation, slope of dA on the
   prediction (1 = credit's size is right), RMSE; and the free regression dA = bF MF + bP MP.
   Stability bias: a carried rate regresses to the mean, so every slope is shrunk by the component's
   year-to-year reliability; dividing by it (movers only, same opportunity weights) gives the phi at which
   credit matches the change for fielders (bF / relF) and for pitchers (1 - bP / relP), stated as an
   errors-in-variables correction that assumes the non-repeating part is noise (the owner's objection).
   Fit pairs: y <= 2014; test pairs: y >= 2015 (without 2020 and 2021, whose y-1 is 2020).

C. The same with the Statcast rule, 2023->24 and 2024->25 (58 team pairs): fielders get w x measured fielder
   play (RF), the pitcher keeps his own result beyond type minus w x the RF on his balls.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/field-vs-pitch/q3_phi.py
Writes results/q3_phi.json.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fvp  # noqa: E402

sys.path.insert(0, str(fvp.AG / "target-principles"))
import grade21 as g21  # noqa: E402  (war-v21: rmse, slope0)
import ladder as tp  # noqa: E402

SCALE = 4000.0
NB = 1000


def team_grade(R) -> dict:
	tg = pd.read_parquet(fvp.AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), ["season", "team"])[["g", "real", "N0", "N2x"]]
	del tg
	d3 = fvp.w3_delta().groupby(level=["season", "team"]).sum()
	tots = {}
	for phi in fvp.PHI_GRID:
		fvp.set_phi(R, phi)
		tots[f"Retrosheet rule, phi {phi}"] = fvp.v21.build21(R, fvp.cfg(False), by=("season", "team")).set_index(["season", "team"]).war
	fvp.set_phi(R, R.phi0)
	for w in fvp.W_GRID:
		tots[f"Statcast rule 2023-25, w {w}"] = fvp.v21.build21(R, fvp.cfg(True, w), by=("season", "team")).set_index(["season", "team"]).war
	ref = tots["Retrosheet rule, phi 0.465"]
	same = max(float((v - ref).abs().max()) for v in tots.values())
	v22 = ref + d3.reindex(ref.index).fillna(0.0)
	pred = ((0.5 - fvp.v2.REP_WINPCT) * 162 + v22 * 162 / T.g.reindex(v22.index)).reindex(T.index)
	season = T.index.get_level_values("season")
	test = np.flatnonzero((season >= 2015) & (season != 2020))
	p = pred.to_numpy()[test]
	out = {"largest difference in any team total across all 10 settings (wins)": same, "v2.2 held out, every setting (300 team-seasons)": {t: round(g21.rmse(p - T[t].to_numpy()[test]), 3) for t in ("N2x", "N0", "real")}}
	out["v2.2 held out: slope of actual wins on predicted"] = round(g21.slope0(p, T.real.to_numpy()[test]), 3)
	return out


def stint_tables(R) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series]:
	pit = R.pit.groupby(["season", "team", "player"])[["bip", "bipres_lw_raa"]].sum()
	f = R.fld[R.fld.pos.between(3, 9)].copy()
	f["rf"] = f.tz_adj + f.slack
	fld = f.groupby(["season", "team", "player"])[["rf", "bip_on_range"]].sum()
	tb = pit.groupby(level=["season", "team"]).bip.sum()
	return pit, fld, tb


def movers(pit_val: pd.Series, pit_n: pd.Series, fld_val: pd.Series, fld_n: pd.Series, team_A: pd.Series, team_bip: pd.Series, years: list[int]) -> pd.DataFrame:
	"""Per team pair (y-1 -> y): dA and the movers' raw sums (runs per SCALE balls in play of T)."""
	def rates(val, n):
		s = pd.DataFrame({"v": val, "n": n}).groupby(level=["season", "player"]).sum()
		return (s.v / s.n.replace(0, np.nan)).dropna(), s.n
	pr, pn = rates(pit_val, pit_n)
	fr, fn = rates(fld_val, fld_n)
	rows = []
	stint_p = pd.DataFrame({"n": pit_n}).reset_index()
	stint_f = pd.DataFrame({"n": fld_n}).reset_index()
	for y in years:
		for tm in team_A.loc[y].index:
			if (y - 1, tm) not in team_A.index:
				continue
			out = {"season": y, "team": tm, "dA": SCALE * (team_A[(y, tm)] / team_bip[(y, tm)] - team_A[(y - 1, tm)] / team_bip[(y - 1, tm)])}
			for lab, st, rt, val in (("P", stint_p, pr, pit_val), ("F", stint_f, fr, fld_val)):
				now = st[(st.season == y) & (st.team == tm)]
				bef = st[(st.season == y - 1) & (st.team == tm)]
				arr = now[~now.player.isin(bef.player)]
				dep = bef[~bef.player.isin(now.player)]
				# arrivals: rate from y-1 earned with OTHER teams only
				prev_other = st[(st.season == y - 1) & (st.team != tm)].groupby("player")["n"].sum()
				a_ids = arr.player[arr.player.isin(prev_other.index)]
				vo = val.reset_index()
				vo = vo[(vo.season == y - 1) & (vo.team != tm)].groupby("player")[val.name].sum()
				ra = vo.reindex(a_ids) / prev_other.reindex(a_ids)
				na = arr.set_index("player").n.reindex(a_ids)
				# departures: rate from y earned with their NEW teams
				next_other = st[(st.season == y) & (st.team != tm)].groupby("player")["n"].sum()
				d_ids = dep.player[dep.player.isin(next_other.index)]
				vn = val.reset_index()
				vn = vn[(vn.season == y) & (vn.team != tm)].groupby("player")[val.name].sum()
				rd = vn.reindex(d_ids) / next_other.reindex(d_ids)
				nd = dep.set_index("player").n.reindex(d_ids)
				out["M" + lab] = SCALE * (float((ra * na).sum()) / team_bip[(y, tm)] - float((rd * nd).sum()) / team_bip[(y - 1, tm)])
				out["n_arr_" + lab] = int(len(a_ids))
				out["n_dep_" + lab] = int(len(d_ids))
			rows.append(out)
	return pd.DataFrame(rows)


def reliability(val: pd.Series, n: pd.Series, years: list[int], min_n: float) -> dict:
	"""Year-to-year regression slope of a player's rate (y on y-1) for players who CHANGED teams, weighted by opportunities."""
	s = pd.DataFrame({"v": val, "n": n}).reset_index()
	main = s.sort_values("n").groupby(["season", "player"]).team.last()
	agg = s.groupby(["season", "player"])[["v", "n"]].sum()
	agg["r"] = agg.v / agg.n
	agg["team"] = main
	a = agg.reset_index()
	b = a.copy()
	b["season"] += 1
	m = a.merge(b, on=["player", "season"], suffixes=("", "_prev"))
	m = m[m.season.isin(years) & (m.team != m.team_prev) & (m.n >= min_n) & (m.n_prev >= min_n)]
	w = np.minimum(m.n, m.n_prev).to_numpy()
	x, yv = m.r_prev.to_numpy(), m.r.to_numpy()

	def slope(i):
		ww = w[i]
		xm, ym = np.average(x[i], weights=ww), np.average(yv[i], weights=ww)
		return float(np.sum(ww * (x[i] - xm) * (yv[i] - ym)) / np.sum(ww * (x[i] - xm) ** 2))
	ci = fvp.boot_ci(slope, len(x))
	return {"n movers": int(len(m)), "slope (reliability)": round(slope(np.arange(len(x))), 3), "95%": [round(ci[0], 3), round(ci[1], 3)], "_slope": slope, "_x": x}


def grade_phi(D: pd.DataFrame, grid: np.ndarray, label: str, MFcol: str = "MF", MPcol: str = "MP", MPgive: str | None = None) -> dict:
	dA = D.dA.to_numpy()
	MF, MP = D[MFcol].to_numpy(), D[MPcol].to_numpy()
	G = D[MPgive].to_numpy() if MPgive else None
	res = {}
	for phi in grid:
		pr = phi * MF + ((1 - phi) * MP if G is None else MP - phi * G)
		sl = float((pr * dA).sum() / (pr * pr).sum()) if (pr * pr).sum() > 0 else float("nan")
		res[f"{phi:g}"] = {"corr": round(fvp.corr(pr, dA), 3) if pr.std() > 0 else None, "slope of change on credit (1 = right size)": round(sl, 3), "RMSE (runs per 4,000 balls)": round(float(np.sqrt(np.mean((dA - pr) ** 2))), 2)}
	# free regression with bootstrap
	X = np.column_stack([MF, MP] if G is None else [MF, MP, G])

	def coef(i):
		return np.linalg.lstsq(np.column_stack([np.ones(len(i)), X[i]]), dA[i], rcond=None)[0][1:]
	b = coef(np.arange(len(dA)))
	rng = np.random.default_rng(fvp.SEED)
	bs = np.array([coef(rng.integers(0, len(dA), len(dA))) for _ in range(NB)])
	names = ["fielders' movers sum (raw)", "pitchers' movers sum (raw)"] + ([] if G is None else ["fielder play on the pitchers' balls (raw)"])
	res["free regression of the change on the raw movers' sums"] = {n: [round(float(b[k]), 3), round(float(np.percentile(bs[:, k], 2.5)), 3), round(float(np.percentile(bs[:, k], 97.5)), 3)] for k, n in enumerate(names)}
	res["n team pairs"] = int(len(dA))
	res["_b"], res["_bs"] = b, bs
	return res


def main() -> None:
	info = {}
	R = fvp.rows(None, wgrid=fvp.W_GRID)
	info["A. team grade"] = team_grade(R)
	print(json.dumps(info, indent=1))
	# ---- B. Retrosheet rule
	pit, fld, tb = stint_tables(R)
	teamA = pit.bipres_lw_raa.groupby(level=["season", "team"]).sum()
	allyears = [y for y in range(1999, 2026) if y not in (2020, 2021)]
	D = movers(pit.bipres_lw_raa.rename("v"), pit.bip, fld.rf.rename("v"), fld.bip_on_range, teamA, tb, allyears)
	D.to_parquet(fvp.SCR / "q3_movers_retro.parquet")
	grid = np.round(np.arange(0, 1.0001, 0.05), 3)
	rel = {}
	for lab, val, n, mn in (("fielders", fld.rf, fld.bip_on_range, 1500), ("pitchers", pit.bipres_lw_raa, pit.bip, 300)):
		for per, ys in (("fit", [y for y in allyears if y <= 2014]), ("test", [y for y in allyears if y >= 2015])):
			rel[(lab, per)] = reliability(val, n, ys, mn)
	B = {}
	for per, m in (("fit pairs 1999-2014", D.season <= 2014), ("held-out pairs 2015-2025 (without 2020 and 2021)", D.season >= 2015)):
		g = grade_phi(D[m], grid, per)
		pk = "fit" if per.startswith("fit") else "test"
		rF, rP = rel[("fielders", pk)], rel[("pitchers", pk)]
		b, bs = g.pop("_b"), g.pop("_bs")
		# disattenuated: phi at which fielders' credit matches the change (bF / relF); pitchers (1 - bP / relP)
		rng = np.random.default_rng(fvp.SEED + 1)
		xF, xP = rF.pop("_x"), rP.pop("_x")
		sF, sP = rF.pop("_slope"), rP.pop("_slope")
		relF_bs = np.array([sF(rng.integers(0, len(xF), len(xF))) for _ in range(NB)])
		relP_bs = np.array([sP(rng.integers(0, len(xP), len(xP))) for _ in range(NB)])
		phiF = bs[:, 0] / relF_bs
		phiP = 1 - bs[:, 1] / relP_bs
		g["reliability of carried rates (movers, slope of this year's rate on last year's)"] = {"fielders": rF, "pitchers": rP}
		g["phi at which fielders' credit matches the team change (bF / relF)"] = [round(float(b[0] / rF["slope (reliability)"]), 2), round(float(np.percentile(phiF, 2.5)), 2), round(float(np.percentile(phiF, 97.5)), 2)]
		g["phi at which pitchers' credit matches the team change (1 - bP / relP)"] = [round(float(1 - b[1] / rP["slope (reliability)"]), 2), round(float(np.percentile(phiP, 2.5)), 2), round(float(np.percentile(phiP, 97.5)), 2)]
		best = max((k for k in g if k[0].isdigit()), key=lambda k: g[k]["corr"] or -9)
		Dm = D[m]
		da, mf, mpp = Dm.dA.to_numpy(), Dm.MF.to_numpy(), Dm.MP.to_numpy()
		cdiff = lambda i, a1, a0: fvp.corr(a1 * mf[i] + (1 - a1) * mpp[i], da[i]) - fvp.corr(a0 * mf[i] + (1 - a0) * mpp[i], da[i])
		for a1 in (0.9, 1.0):
			ci = fvp.boot_ci(lambda i: cdiff(i, a1, R.phi0), len(da))
			g[f"corr at phi {a1} minus at 0.465 [diff, 95%]"] = [round(cdiff(np.arange(len(da)), a1, R.phi0), 3), round(ci[0], 3), round(ci[1], 3)]
		g["phi with the highest correlation"] = best
		B[per] = g
	info["B. follows-the-player team change, Retrosheet rule"] = B
	print(json.dumps(B, indent=1, default=str)[:4000])
	# ---- C. Statcast rule, 2023-2025
	fs = []
	for y in fvp.SC3:
		x = pd.read_parquet(fvp.SCR / f"sc_fld_pooled3_{y}.parquet")
		x["season"] = y
		fs.append(x)
	x = pd.concat(fs, ignore_index=True)
	rf = x[x.pos > 1].groupby(["season", "team", "player"]).sc_fld.sum()
	gp = R.pit[R.pit.season.isin(fvp.SC3)].groupby(["season", "team", "player"])[["scg_pooled3", "bip", "bipres_lw_raa"]].sum()
	fo = R.fld[R.fld.season.isin(fvp.SC3) & R.fld.pos.between(3, 9)].groupby(["season", "team", "player"]).bip_on_range.sum()
	rf = rf.reindex(fo.index).fillna(0.0)
	teamA3 = gp.bipres_lw_raa.groupby(level=["season", "team"]).sum()
	tb3 = gp.bip.groupby(level=["season", "team"]).sum()
	Dc = movers(gp.bipres_lw_raa.rename("v"), gp.bip, rf.rename("v"), fo, teamA3, tb3, [2024, 2025])
	Dg = movers(gp.scg_pooled3.rename("v"), gp.bip, rf.rename("v"), fo, teamA3, tb3, [2024, 2025])
	Dc["G"] = Dg.MP
	Dc.to_parquet(fvp.SCR / "q3_movers_sc.parquet")
	gc = grade_phi(Dc, np.array(fvp.W_GRID + (0.0, 2.0)), "Statcast", MPgive="G")
	gc.pop("_b"), gc.pop("_bs")
	info["C. follows-the-player team change, Statcast rule 2023->24, 2024->25 (w = fielder weight)"] = gc
	(fvp.RES / "q3_phi.json").write_text(json.dumps(info, indent="\t", default=str) + "\n")
	print(json.dumps(gc, indent=1, default=str))


if __name__ == "__main__":
	main()
