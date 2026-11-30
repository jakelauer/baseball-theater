"""field-vs-pitch, question 2: how much of run prevention comes from pitchers' strikeouts / walks / homers,
from the contact pitchers allow, and from fielders turning contact into outs? Spread and repeatability,
between teams and between players.

Per plate appearance, from the defence's side (+ = runs saved), season linear weights (the prior study's lw):
  (a) tto        strikeouts, walks (incl. intentional), hit batters, home runs: -(lw - mean in-park ball value),
                 centred per plate appearance over the league (so a plate appearance that was a ball in play
                 carries minus the league's average strikeout-walk-homer value)
  (b) contact    exit velocity + launch angle expectation of each tracked ball in play (s1_statcast.py)
      direction  what the spray angle added (league-average positioning; placement and positioning mixed)
  (c) fielders   outs made against the chance of an out, park part removed (the Statcast fielder rule)
      mirror     v2.1's defensive mirror pieces: double-play starter and pivot, outfield advancement (arms),
                 errors on the leftover, the team pot (war-v21's build21 parts, Statcast configuration)
      park       park part of fielder play;  detail: which hit / which out beyond out-or-not
      untracked  balls in play with no full Statcast record (0.5%); other: interference and the like
The ball-in-play pieces add up to -(lw - mean) exactly for every tracked ball (asserted in s1).

Repeatability: odd/even games of each team-season (the team's own game order; players inherit the split)
-> full-season repeatable SD = sqrt(4 x cov(odd, even)) (the part of the spread that is not game-to-game
chance); year to year (teams; players; and players who changed teams). 95% intervals by bootstrap over
team-seasons or player-seasons, 1,000 draws, seed 20261130.

Also, 2015-2025 without 2020 (Retrosheet only): (a) against the whole ball-in-play result, teams.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/field-vs-pitch/q2_split.py
Writes results/q2_split.json, results/q2_team_table.csv, results/q2_player_table.csv.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fvp  # noqa: E402

COMP = ["tto", "contact", "direction", "fielders", "mirror", "park", "detail", "untracked", "other"]
EV_COLS = ["gid", "pitteam", "pitcher", "pa", "bip", "ev0", "dre", "k", "walk", "iw", "hbp", "hr"]


def season_pa(y: int, tracked: bool) -> pd.DataFrame:
	e = pd.read_parquet(fvp.WARDATA / "events" / f"{y}.parquet", columns=EV_COLS)
	e["row"] = np.arange(len(e))
	pa = e[e.pa == 1].copy()
	pa["lw"] = pa.ev0.map(pa.groupby("ev0").dre.mean())
	tto = ((pa.k + pa.walk + pa.iw + pa.hbp + pa.hr) > 0).to_numpy()
	bip = (pa.bip == 1).to_numpy() & ~tto
	if tracked:
		b = pd.read_parquet(fvp.SCR / f"ball_{y}.parquet", columns=["row", "contact", "direction", "fielders", "park", "detail", "total"])
		mu = float((pa.set_index("row").lw.reindex(b.row).to_numpy() + b.total.to_numpy()).mean())
		pa = pa.merge(b, on="row", how="left")
	else:
		mu = float(pa.lw[bip].mean())
	lw = pa.lw.to_numpy()
	a = np.where(tto, -(lw - mu), 0.0)
	pa["tto"] = a - a.mean()
	allbip = np.where(bip, -(lw - mu), 0.0)
	oth = np.where(~tto & ~bip, -(lw - mu), 0.0)
	pa["other"] = oth - oth.mean()
	if tracked:
		for c in ("contact", "direction", "fielders", "park", "detail", "total"):
			pa[c] = pa[c].fillna(0.0)
		u = allbip - pa.total.to_numpy()
		pa["untracked"] = u - u.mean()  # centred: the tracked balls' mean differs slightly from all balls'
		chk = pa[["tto", "contact", "direction", "fielders", "park", "detail", "untracked", "other"]].sum(axis=1) + lw - lw.mean()
		assert abs(chk).max() < 1e-9, float(abs(chk).max())
	else:
		pa["bip_all"] = allbip
	pa["season"] = y
	return pa


def parity(gid_team: pd.DataFrame) -> pd.Series:
	"""Odd/even by the team's own game order (gid sorts by date then game number)."""
	g = gid_team.drop_duplicates().sort_values(["team", "gid"])
	g["odd"] = g.groupby(["season", "team"]).cumcount() % 2
	return g.set_index(["season", "team", "gid"]).odd


def repeat(df: pd.DataFrame, unit: list[str], cols: list[str], groups: np.ndarray | None = None) -> dict:
	"""df has unit columns, 'odd' and cols; returns per col: SD of full totals, odd/even r, repeatable SD with CI."""
	full = df.groupby(unit)[cols].sum()
	h = df.groupby(unit + ["odd"])[cols].sum().unstack("odd", fill_value=0.0)
	out = {}
	for c in cols:
		o, e = h[(c, 1)].to_numpy(), h[(c, 0)].to_numpy()
		f = full[c].reindex(h.index).to_numpy()

		def tsd(i):
			cv = np.cov(o[i], e[i])[0, 1]
			return float(np.sqrt(max(4 * cv, 0.0)))
		ci = fvp.boot_ci(tsd, len(o), groups=None if groups is None else groups)
		out[c] = {"SD (runs)": round(float(f.std()), 2), "odd/even r": round(fvp.corr(o, e), 3), "repeatable SD (runs)": round(tsd(np.arange(len(o))), 2), "95%": [round(ci[0], 2), round(ci[1], 2)]}
	return out


def yty(full: pd.DataFrame, key: str, cols: list[str], moved: pd.Series | None = None) -> dict:
	"""Correlation of a unit's season total with the next season's (same unit). moved: True where the unit's team changed."""
	x = full.reset_index()
	n = x.copy()
	n["season"] -= 1
	m = x.merge(n, on=["season", key], suffixes=("", "_next"))
	if moved is not None:
		mv = moved.reindex(pd.MultiIndex.from_frame(m[["season", key]])).fillna(False).to_numpy()
	out = {}
	for c in cols:
		a, b = m[c].to_numpy(), m[c + "_next"].to_numpy()
		d = {"n": int(len(m)), "r": round(fvp.corr(a, b), 3), "95%": [round(v, 3) for v in fvp.boot_ci(lambda i: fvp.corr(a[i], b[i]), len(a))]}
		if moved is not None and mv.sum() > 20:
			am, bm = a[mv], b[mv]
			d["changed teams: n"] = int(mv.sum())
			d["changed teams: r"] = round(fvp.corr(am, bm), 3)
			d["changed teams: 95%"] = [round(v, 3) for v in fvp.boot_ci(lambda i: fvp.corr(am[i], bm[i]), len(am))]
		out[c] = d
	return out


def main() -> None:
	years = list(fvp.SC3)
	info: dict = {}
	# ---- v2.1 mirror pieces per player-game (Statcast configuration)
	R = fvp.rows(years)
	rpw = {y: float(1.0 / fvp.v2.conv(R, fvp.cfg(True), pd.Series([y]))[0]) for y in years}
	info["runs per win used (v2.1 structural)"] = {y: round(v, 3) for y, v in rpw.items()}
	pg = fvp.v21.build21(R, fvp.cfg(True), by=("season", "team", "gid", "player"), parts=True)
	pg["mirror"] = pg.f_mdp + pg.f_mof + pg.f_merr + pg.f_mpot + pg.p_mfld
	pg["framing"] = pg.p_fr.abs() * 0 + (-pg.p_fr)  # framing the pitcher gave up (+ = his catchers took credit)
	del R
	# ---- per plate appearance pieces
	PA = pd.concat([season_pa(y, True) for y in years], ignore_index=True)
	PA["team"] = PA.pitteam
	par = parity(pd.concat([PA[["season", "team", "gid"]], pg[["season", "team", "gid"]]]))
	PA["odd"] = par.reindex(pd.MultiIndex.from_frame(PA[["season", "team", "gid"]])).to_numpy()
	pg["odd"] = par.reindex(pd.MultiIndex.from_frame(pg[["season", "team", "gid"]])).to_numpy()
	assert PA.odd.notna().all() and pg.odd.notna().all()
	# ---- teams
	tg = PA.groupby(["season", "team", "gid", "odd"])[[c for c in COMP if c != "mirror"]].sum()
	tg = tg.join(pg.groupby(["season", "team", "gid", "odd"])[["mirror"]].sum(), how="left").fillna(0.0).reset_index()
	tg["pitching_ab"] = tg.tto + tg.contact
	tg["fielding_c"] = tg.fielders + tg.mirror
	tg["bip_all"] = tg.contact + tg.direction + tg.fielders + tg.mirror + tg.park + tg.detail + tg.untracked
	tg["total"] = tg[COMP].sum(axis=1)
	cols = COMP + ["pitching_ab", "fielding_c", "bip_all", "total"]
	full = tg.groupby(["season", "team"])[cols].sum()
	tw = full.div(full.index.get_level_values("season").map(rpw).to_numpy(), axis=0)
	team = repeat(tg, ["season", "team"], cols)
	for c in cols:
		team[c]["SD (wins)"] = round(float(tw[c].std()), 2)
		team[c]["repeatable SD (wins)"] = round(team[c]["repeatable SD (runs)"] / np.mean(list(rpw.values())), 2)
	info["teams 2023-2025 (90 team-seasons): spread and repeatability"] = team
	info["teams: year to year (2023->24, 2024->25)"] = yty(full, "team", cols)
	# paired bootstrap over team-seasons: difference of repeatable SDs (runs)
	h = tg.groupby(["season", "team", "odd"])[cols].sum().unstack("odd", fill_value=0.0)

	def rsd(c, i):
		return float(np.sqrt(max(4 * np.cov(h[(c, 1)].to_numpy()[i], h[(c, 0)].to_numpy()[i])[0, 1], 0.0)))
	pdiff = {}
	for a_, b_ in (("fielding_c", "contact"), ("fielders", "contact"), ("pitching_ab", "fielding_c"), ("tto", "fielding_c")):
		ci = fvp.boot_ci(lambda i: rsd(a_, i) - rsd(b_, i), len(h))
		pdiff[f"{a_} minus {b_}"] = [round(rsd(a_, np.arange(len(h))) - rsd(b_, np.arange(len(h))), 2), round(ci[0], 2), round(ci[1], 2)]
	info["teams: paired difference of repeatable SDs (runs) [diff, 95%]"] = pdiff
	cm = full[["tto", "contact", "direction", "fielders", "mirror", "park", "detail"]].corr().round(2)
	info["teams: correlations between components (season totals)"] = cm.to_dict()
	road = tg[tg.team != tg.gid.str[:3]]
	info["teams, road games only (no home park): spread and repeatability"] = repeat(road, ["season", "team"], ["tto", "contact", "fielders", "mirror", "pitching_ab", "fielding_c", "total"])
	home = tg[tg.team == tg.gid.str[:3]]
	info["teams, home games only: spread and repeatability"] = repeat(home, ["season", "team"], ["tto", "contact", "fielders", "mirror", "pitching_ab", "fielding_c", "total"])
	# bound on the park residual: park rate from ALL defences at the park (home team included), pooled 2023-25.
	# This also removes any home team's real fielding skill at home, so it over-adjusts; the truth lies between.
	bl = pd.concat([pd.read_parquet(fvp.SCR / f"ball_{y}.parquet", columns=["season", "gid", "pitteam", "fielders", "park"]) for y in years], ignore_index=True)
	bl["raw"] = bl.fielders + bl.park
	bl["site"] = bl.gid.str[:3]
	bl["fld_allpark"] = bl.raw - bl.groupby("site").raw.transform("mean")
	bl["odd"] = par.reindex(pd.MultiIndex.from_frame(bl[["season", "pitteam", "gid"]].rename(columns={"pitteam": "team"}))).to_numpy()
	bl["team"] = bl.pitteam
	info["teams: fielder play with the park rate from all defences (over-adjusted bound)"] = repeat(bl, ["season", "team"], ["fld_allpark"])
	fa = bl.groupby(["season", "team"])[["fld_allpark"]].sum()
	info["teams: same, year to year"] = yty(fa, "team", ["fld_allpark"])
	del bl
	pd.DataFrame({c: {k: team[c][k] for k in ("SD (runs)", "SD (wins)", "odd/even r", "repeatable SD (runs)", "repeatable SD (wins)")} for c in cols}).T.to_csv(fvp.RES / "q2_team_table.csv")
	# ---- pitchers: their own plate appearances
	PA["fielders_behind"] = PA.fielders
	pcols = ["tto", "contact", "direction", "fielders_behind", "park", "detail"]
	pp = PA.groupby(["season", "pitcher", "odd"])[pcols].sum().reset_index().rename(columns={"pitcher": "player"})
	bf = PA.groupby(["season", "pitcher"]).size().rename("bf")
	pteam = PA.groupby(["season", "pitcher"]).team.agg(lambda s: s.value_counts().index[0])
	sel = bf[bf >= 400].index
	pp = pp.set_index(["season", "player"]).loc[lambda d: d.index.isin(sel)].reset_index()
	pp["pitching_ab"] = pp.tto + pp.contact
	pcols2 = pcols + ["pitching_ab"]
	info["pitchers 400+ batters faced (pitcher-seasons): spread and repeatability"] = {"n": int(pp[["season", "player"]].drop_duplicates().shape[0]), **repeat(pp, ["season", "player"], pcols2)}
	pfull = pp.groupby(["season", "player"])[pcols2].sum()
	ptm = pteam.rename_axis(["season", "player"])
	nxt = ptm.copy()
	nxt.index = pd.MultiIndex.from_arrays([nxt.index.get_level_values(0) - 1, nxt.index.get_level_values(1)])
	pmoved = (ptm != nxt.reindex(ptm.index)) & nxt.reindex(ptm.index).notna()
	info["pitchers 400+ BF: year to year (and those who changed teams)"] = yty(pfull, "player", pcols2, pmoved)
	# leakage check: a pitcher's contact against the fielder play behind him
	info["pitchers: corr(contact allowed, fielder play behind him), season totals"] = round(fvp.corr(pfull.contact.to_numpy(), pfull.fielders_behind.to_numpy()), 3)
	# ---- fielders: Statcast fielder credit per fielder (positions 2-9) + mirror pieces
	parts = []
	for y in years:
		b = pd.read_parquet(fvp.SCR / f"ball_{y}.parquet", columns=["season", "gid", "pitteam"] + [f"c{j}" for j in range(2, 10)] + [f"f{j}" for j in range(2, 10)])
		for j in range(2, 10):
			parts.append(pd.DataFrame({"season": b.season, "team": b.pitteam, "gid": b.gid, "player": b[f"f{j}"], "pos": j, "rf": b[f"c{j}"]}))
	F = pd.concat(parts, ignore_index=True)
	del parts
	F = F.groupby(["season", "team", "gid", "player"]).rf.sum().reset_index()
	fm = pg[pg.fld_outs > 0].groupby(["season", "team", "gid", "player"])[["mirror", "fld_outs"]].sum().reset_index()
	F = F.merge(fm, on=["season", "team", "gid", "player"], how="outer").fillna({"rf": 0.0, "mirror": 0.0, "fld_outs": 0.0})
	F["odd"] = par.reindex(pd.MultiIndex.from_frame(F[["season", "team", "gid"]])).to_numpy()
	F = F[F.odd.notna()]
	outs = F.groupby(["season", "player"]).fld_outs.sum()
	pit_ids = set(PA.pitcher.unique())
	fsel = outs[(outs >= 2500) & ~outs.index.get_level_values("player").isin(pit_ids)].index
	F["fielding_c"] = F.rf + F.mirror
	fcols = ["rf", "mirror", "fielding_c"]
	ff = F.groupby(["season", "player", "odd"])[fcols].sum().reset_index()
	ff = ff.set_index(["season", "player"]).loc[lambda d: d.index.isin(fsel)].reset_index()
	info["fielders 2,500+ fielding outs (player-seasons): spread and repeatability"] = {"n": int(len(fsel)), **repeat(ff, ["season", "player"], fcols)}
	ffr = F[F.team != F.gid.str[:3]].groupby(["season", "player", "odd"])[fcols].sum().reset_index()
	ffr = ffr.set_index(["season", "player"]).loc[lambda d: d.index.isin(fsel)].reset_index()
	info["fielders 2,500+ outs, road games only (half the games: double the repeatable SD to compare)"] = repeat(ffr, ["season", "player"], fcols)
	ppr = PA[PA.team != PA.gid.str[:3]].groupby(["season", "pitcher", "odd"])[pcols].sum().reset_index().rename(columns={"pitcher": "player"})
	ppr = ppr.set_index(["season", "player"]).loc[lambda d: d.index.isin(sel)].reset_index()
	info["pitchers 400+ BF, road games only (double to compare)"] = repeat(ppr, ["season", "player"], ["tto", "contact", "fielders_behind"])
	ffull = ff.groupby(["season", "player"])[fcols].sum()
	fteam = F.groupby(["season", "player"]).apply(lambda d: d.groupby("team").fld_outs.sum().idxmax(), include_groups=False)
	nx = fteam.copy()
	nx.index = pd.MultiIndex.from_arrays([nx.index.get_level_values(0) - 1, nx.index.get_level_values(1)])
	fmoved = (fteam != nx.reindex(fteam.index)) & nx.reindex(fteam.index).notna()
	info["fielders 2,500+ outs: year to year (and those who changed teams)"] = yty(ffull, "player", fcols, fmoved)
	pl = {}
	for lab, blk in (("pitchers", info["pitchers 400+ batters faced (pitcher-seasons): spread and repeatability"]), ("fielders", info["fielders 2,500+ fielding outs (player-seasons): spread and repeatability"])):
		for c, v in blk.items():
			if isinstance(v, dict):
				pl[f"{lab}: {c}"] = {k: v[k] for k in ("SD (runs)", "odd/even r", "repeatable SD (runs)")}
	pd.DataFrame(pl).T.to_csv(fvp.RES / "q2_player_table.csv")
	# ---- 2015-2025 without 2020, Retrosheet only: strikeout-walk-homer part against the whole ball-in-play result
	long = []
	for y in [y for y in range(2015, 2026) if y != 2020]:
		x = season_pa(y, False)
		x["team"] = x.pitteam
		long.append(x.groupby(["season", "team", "gid"])[["tto", "bip_all", "other"]].sum().reset_index())
	L = pd.concat(long, ignore_index=True)
	L["odd"] = L.groupby(["season", "team"]).cumcount() % 2
	info["teams 2015-2025 without 2020 (300 team-seasons): strikeouts-walks-homers vs whole ball-in-play result"] = repeat(L, ["season", "team"], ["tto", "bip_all"])
	Lf = L.groupby(["season", "team"])[["tto", "bip_all"]].sum()
	info["teams 2015-2025: year to year"] = yty(Lf, "team", ["tto", "bip_all"])
	fvp.RES.mkdir(exist_ok=True)
	(fvp.RES / "q2_split.json").write_text(json.dumps(info, indent="\t", default=float) + "\n")
	print(json.dumps(info, indent=1, default=float))


if __name__ == "__main__":
	main()
