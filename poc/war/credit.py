"""Stage 2: split every play's value among the people involved, summed per player-game.

Each play's run value (`dre`, RE24) is fully handed out, so a team's credits add up to its
real run-expectancy total. The split is the proposal under test (REPORT.md section 3):

Offence
  * the batter gets the *expected* value of his event in that base-out state
    (`bat_exp`); `bat_lw` is the classic context-neutral linear weight, kept for the
    neutral variants;
  * the runners get what the play was worth beyond that expectation (taking the extra
    base, being thrown out) plus all of steals, pickoffs, wild pitches and balks.

Defence
  * strikeouts, walks, hit batters, home runs: all the pitcher's;
  * a ball in play: the pitcher gets the expected value of the batted-ball *type* he
    allowed in that state (`pit_bipexp`); the rest, what the defence did with it
    (`pot`), is the shared pot that stage 3 divides between pitcher and fielders;
  * steals and caught stealing: half pitcher, half catcher; passed balls: catcher.

Fielders are rated with a plays-made model that needs no hit locations (the Total Zone
idea): each ball in play that became an out is a play made by the first fielder to
handle it, each one that fell is a missed chance for the fielder(s) responsible for that
part of the field; a fielder's plays above the league rate for his position, batter side
and batted-ball type are turned into runs.

Whole-play WPA and RE24 are also kept per batter and pitcher, for the timing ("clutch")
term and the context ladder in the evaluation.

Output: data/credit/{bat,pit,fld}.parquet (one row per player-game) and def_means.parquet
(league totals of each defensive piece against pitchers batting and against everyone else).
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

DATA = pathlib.Path(__file__).resolve().parent / "data"
EV = DATA / "events"
OUT = DATA / "credit"

# Who is responsible for a ground ball that got through to an outfielder.
GROUND_THROUGH = {7: ((5, 0.4), (6, 0.6)), 8: ((6, 0.5), (4, 0.5)), 9: ((4, 0.6), (3, 0.4))}
FIP_EVENTS = ("K", "BB", "IBB", "HBP", "HR")


def pooled_tables(years: list[int]) -> dict[str, pd.DataFrame | pd.Series]:
	"""Expected run value tables that pool all seasons for the state detail and add a
	per-season offset, so a rare cell (triple, bases loaded, nobody out) is not one season's noise."""
	cols = ["season", "pa", "bip", "ev", "ev0", "bbt", "s_pre", "dre"]
	d = pd.concat([pd.read_parquet(EV / f"{y}.parquet", columns=cols) for y in years], ignore_index=True)
	pa = d[d.pa == 1]
	e_ev = pa.groupby(["ev", "s_pre"]).dre.mean().rename("e_ev")
	tmp = pa.join(e_ev, on=["ev", "s_pre"])
	off_ev = (tmp.dre - tmp.e_ev).groupby([tmp.season, tmp.ev]).mean().rename("off_ev")
	lw = pa.groupby(["season", "ev0"]).dre.mean().rename("lw")
	bip = pa[pa.bip == 1].join(lw, on=["season", "ev0"])
	e_bip = bip.groupby(["bbt", "s_pre"]).dre.mean().rename("e_bip")
	tmp = bip.join(e_bip, on=["bbt", "s_pre"])
	off_bip = (tmp.dre - tmp.e_bip).groupby([tmp.season, tmp.bbt]).mean().rename("off_bip")
	lw_bbt = bip.groupby(["season", "bbt"]).lw.mean().rename("lw_bbt")
	lw_bip = bip.groupby("season").lw.mean().rename("lw_bip")
	return {"e_ev": e_ev, "off_ev": off_ev, "lw": lw, "e_bip": e_bip, "off_bip": off_bip, "lw_bbt": lw_bbt, "lw_bip": lw_bip}


def season_credit(year: int, t: dict) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
	d = pd.read_parquet(EV / f"{year}.parquet")
	d = d.join(t["e_ev"], on=["ev", "s_pre"]).join(t["off_ev"], on=["season", "ev"]).join(t["lw"], on=["season", "ev0"])
	d = d.join(t["e_bip"], on=["bbt", "s_pre"]).join(t["off_bip"], on=["season", "bbt"]).join(t["lw_bbt"], on=["season", "bbt"])
	d["lw_bip"] = t["lw_bip"].loc[year]
	is_pa = d.pa == 1
	is_bip = is_pa & (d.bip == 1)
	d["lw"] = d.lw.where(is_pa, 0.0).fillna(0.0)
	d["bat_exp"] = (d.e_ev + d.off_ev).where(is_pa, 0.0).fillna(0.0)
	d["run_res"] = d.dre - d.bat_exp

	# ---- offence: batter rows
	d["pa_p"] = (is_pa & (d.bat_f == 1)).astype(int)
	d["pa_dh"] = (is_pa & (d.bat_f == 10)).astype(int)
	d["dpopp"] = (is_pa & (d.br1_pre.notna()) & (d.outs_pre < 2)).astype(int)
	d["re_bat"] = d.dre.where(is_pa, 0.0)
	d["wpa_bat"] = d.dwe.where(is_pa, 0.0)
	d["li_pa"] = d.li.where(is_pa, 0.0)
	# Split the neutral batting value by kind of event, so stage 4 can ask how much of each
	# kind carries over to next season. `lw_roe` (reaching on an error) and the grounder
	# counts feed the "does the batter force errors" test.
	d["lw_k"] = d.lw.where(d.ev0 == "K", 0.0)
	d["lw_bb"] = d.lw.where(d.ev0.isin(["BB", "IBB", "HBP"]), 0.0)
	d["lw_hr"] = d.lw.where(d.ev0 == "HR", 0.0)
	d["lw_roe"] = d.lw.where(d.ev0 == "ROE", 0.0)
	d["lw_bipx"] = d.lw - d.lw_k - d.lw_bb - d.lw_hr - d.lw_roe
	d["n_roe"] = (is_pa & (d.ev0 == "ROE")).astype(int)
	d["n_gb"] = (is_pa & (d.bip == 1) & (d.bbt == "G")).astype(int)
	d["n_gb_nohit"] = (is_pa & (d.bip == 1) & (d.bbt == "G") & ((d.single + d.double + d.triple) == 0)).astype(int)
	any_err = d[[f"e{i}" for i in range(1, 10)]].sum(axis=1) > 0
	d["run_res_err"] = d.run_res.where(any_err, 0.0)
	bat = d[is_pa].groupby(["gid", "batteam", "batter"], sort=False).agg(
		lw_k=("lw_k", "sum"), lw_bb=("lw_bb", "sum"), lw_hr=("lw_hr", "sum"), lw_roe=("lw_roe", "sum"), lw_bipx=("lw_bipx", "sum"),
		n_roe=("n_roe", "sum"), n_gb=("n_gb", "sum"), n_gb_nohit=("n_gb_nohit", "sum"),
		pa=("pa", "sum"), pa_p=("pa_p", "sum"), pa_dh=("pa_dh", "sum"), bat_lw=("lw", "sum"), bat_exp=("bat_exp", "sum"),
		re_bat=("re_bat", "sum"), wpa_bat=("wpa_bat", "sum"), li_bat=("li_pa", "sum"), gdp=("gdp", "sum"), dpopp=("dpopp", "sum"),
	).reset_index().rename(columns={"batteam": "team", "batter": "player"})

	# ---- offence: runner rows. Named steal/pickoff events go to that runner; otherwise the
	# residual is shared equally by the runners on base, or is the batter's own if nobody was on.
	w1 = (d.sb2 + d.cs2 + d.pko1).to_numpy() > 0
	w2 = (d.sb3 + d.cs3 + d.pko2).to_numpy() > 0
	w3 = (d.sbh + d.csh + d.pko3).to_numpy() > 0
	on = np.column_stack([d.br1_pre.notna(), d.br2_pre.notna(), d.br3_pre.notna()])
	named = np.column_stack([w1, w2, w3]) & on
	use_named = named.any(axis=1) & ~is_pa.to_numpy()
	wts = np.where(use_named[:, None], named, on).astype(float)
	tot = wts.sum(axis=1)
	parts = []
	for b in range(3):
		m = wts[:, b] > 0
		parts.append(pd.DataFrame({
			"gid": d.gid[m], "team": d.batteam[m], "player": d[f"br{b + 1}_pre"][m],
			"br": d.run_res[m] * wts[m, b] / tot[m],
			"br_err": d.run_res_err[m] * wts[m, b] / tot[m],  # the part earned on plays where a fielder was charged an error
			"re_run": np.where(is_pa[m], 0.0, d.dre[m] * wts[m, b] / tot[m]),
			"wpa_run": np.where(is_pa[m], 0.0, d.dwe[m] * wts[m, b] / tot[m]),
		}))
	alone = (tot == 0) & is_pa.to_numpy()
	parts.append(pd.DataFrame({"gid": d.gid[alone], "team": d.batteam[alone], "player": d.batter[alone], "br": d.run_res[alone], "br_err": d.run_res_err[alone], "re_run": 0.0, "wpa_run": 0.0}))
	run = pd.concat(parts).groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	bat = bat.merge(run, on=["gid", "team", "player"], how="outer").fillna(0.0)
	bat["season"] = year

	# ---- defence: pitcher rows
	steal = ((d.sb2 + d.sb3 + d.sbh + d.cs2 + d.cs3 + d.csh + d.di) > 0) & ~is_pa
	pb = (d.pb > 0) & ~is_pa & ~steal
	d["bip_exp"] = (d.e_bip + d.off_bip).where(is_bip, 0.0).fillna(0.0)
	d["pit_bipexp"] = -d.bip_exp
	d["pot"] = (-(d.dre - d.bip_exp)).where(is_bip, 0.0)
	d["pit_nonbip"] = (-d.dre).where(is_pa & ~is_bip, 0.0)
	d["pit_np"] = np.where(~is_pa, np.where(steal, -0.5 * d.dre, np.where(pb, 0.0, -d.dre)), 0.0)
	d["cat_np"] = np.where(~is_pa, np.where(steal, -0.5 * d.dre, np.where(pb, -d.dre, 0.0)), 0.0)
	fip_ev = d.ev0.isin(FIP_EVENTS)
	d["fip_def"] = -np.where(is_bip, d.lw_bip, np.where(is_pa, d.lw, 0.0))
	d["pk_def"], d["pbb_def"], d["phr_def"] = -d.lw_k, -d.lw_bb, -d.lw_hr
	d["type_def"] = (-(d.lw_bbt - d.lw_bip)).where(is_bip, 0.0).fillna(0.0)
	d["bipres_lw"] = (-(d.lw - d.lw_bbt)).where(is_bip, 0.0).fillna(0.0)
	d["lw_def"] = -d.lw
	d["re_def"] = -d.dre
	d["wpa_def"] = -d.dwe
	d["outs_made"] = d.outs_post - d.outs_pre
	d["bf"] = is_pa.astype(int)
	d["bipn"] = is_bip.astype(int)
	# Facing a pitcher at the plate is a different job from facing a hitter. Count those PAs so
	# stage 3 can compare each pitcher with the league against the batters he actually faced.
	vp = is_pa & (d.bat_f == 1)
	d["bf_vp"] = vp.astype(int)
	d["bip_vp"] = (is_bip & vp).astype(int)
	d["ctx_pa"] = d.pit_nonbip + d.pit_bipexp
	d["re_def_pa"] = d.re_def.where(is_pa, 0.0)
	means = d[is_pa].groupby(vp[is_pa].rename("vp").astype(int))[["bf", "bipn", "ctx_pa", "pot", "fip_def", "type_def", "re_def_pa", "lw_def", "bipres_lw", "pk_def", "pbb_def", "phr_def"]].sum().reset_index()
	means["season"] = year
	means["re_def_np"] = float(d.re_def[~is_pa].sum())
	means["pit_np"] = float(d.pit_np.sum())
	d["fipn"] = (is_pa & fip_ev).astype(int)
	first_pitcher = d.groupby(["gid", "pitteam"], sort=False).pitcher.transform("first")
	d["starter"] = (d.pitcher == first_pitcher).astype(int)
	pit = d.groupby(["gid", "pitteam", "pitcher"], sort=False).agg(
		bf=("bf", "sum"), bf_vp=("bf_vp", "sum"), bip_vp=("bip_vp", "sum"), outs=("outs_made", "sum"), starter=("starter", "max"), bip=("bipn", "sum"), pit_nonbip=("pit_nonbip", "sum"),
		pit_bipexp=("pit_bipexp", "sum"), pot=("pot", "sum"), pit_np=("pit_np", "sum"), fip_def=("fip_def", "sum"), pk_def=("pk_def", "sum"), pbb_def=("pbb_def", "sum"), phr_def=("phr_def", "sum"), type_def=("type_def", "sum"),
		bipres_lw=("bipres_lw", "sum"), lw_def=("lw_def", "sum"), re_def=("re_def", "sum"), wpa_def=("wpa_def", "sum"), li_entry=("li", "first"),
		li_sum=("li_pa", "sum"), runs=("runs", "sum"),
	).reset_index().rename(columns={"pitteam": "team", "pitcher": "player"})
	pit["season"] = year

	# ---- fielders: time on the field at each position, catcher credit, plays made
	fld_parts = []
	for pos in range(2, 10):
		g = d.groupby(["gid", "pitteam", f"f{pos}"], sort=False).agg(outs=("outs_made", "sum"), pa_on=("bf", "sum"), bip_on=("bipn", "sum"), cat_np=("cat_np", "sum")).reset_index()
		g.columns = ["gid", "team", "player", "outs", "pa_on", "bip_on", "cat_np"]
		if pos != 2:
			g["cat_np"] = 0.0
		g["pos"] = pos
		fld_parts.append(g)
	fld = pd.concat(fld_parts, ignore_index=True)

	# Balls put in play by pitchers are left out of the fielder ratings (they are easier outs
	# and only some teams' fielders see them); they still count in the pot.
	b = d[is_bip & d.bbt.isin(["G", "F", "L", "B"]) & (d.bat_f != 1)].copy()
	made = ((b.single + b.double + b.triple + b.roe) == 0).to_numpy()
	firstf = b.firstf.fillna(0).astype(int).to_numpy()
	err = np.column_stack([b[f"e{i}"].to_numpy() for i in range(1, 10)])
	one_err = (err.sum(axis=1) == 1) & (b.roe.to_numpy() == 1)
	err_pos = err.argmax(axis=1) + 1
	ground = b.bbt.isin(["G", "B"]).to_numpy()
	pos_a = np.where(one_err, err_pos, firstf)
	w_a = np.ones(len(b))
	pos_b = np.zeros(len(b), dtype=int)
	w_b = np.zeros(len(b))
	for of, ((p1, x1), (p2, x2)) in GROUND_THROUGH.items():
		m = ~made & ~one_err & ground & (firstf == of)
		pos_a[m], w_a[m], pos_b[m], w_b[m] = p1, x1, p2, x2
	long = pd.concat([
		pd.DataFrame({"i": np.arange(len(b)), "pos": pos_a, "w": w_a, "made": made.astype(float)}),
		pd.DataFrame({"i": np.arange(len(b)), "pos": pos_b, "w": w_b, "made": 0.0})[w_b > 0],
	])
	long = long[long.pos > 0]
	for c in ("gid", "pitteam", "pitcher", "bbt", "bathand", "pot"):
		long[c] = b[c].to_numpy()[long.i.to_numpy()]
	# run value of turning a miss into an out, by batted-ball type (from the pot itself)
	v = (b.pot[made].groupby(b.bbt[made]).mean() - b.pot[~made].groupby(b.bbt[~made]).mean()).rename("v")
	rate = (long.made * long.w).groupby([long.pos, long.bbt, long.bathand]).sum() / long.w.groupby([long.pos, long.bbt, long.bathand]).sum()
	long = long.join(rate.rename("rate"), on=["pos", "bbt", "bathand"]).join(v, on="bbt")
	long["tz"] = long.v * (long.made * long.w - long.rate * long.w)
	fcols = np.column_stack([b.pitcher.to_numpy()] + [b[f"f{p}"].to_numpy() for p in range(2, 10)])
	long["player"] = fcols[long.i.to_numpy(), long.pos.to_numpy() - 1]
	tz = long.groupby(["gid", "pitteam", "player", "pos"], sort=False).agg(tz=("tz", "sum"), chances=("w", "sum")).reset_index().rename(columns={"pitteam": "team"})
	fld = fld.merge(tz, on=["gid", "team", "player", "pos"], how="outer").fillna(0.0)
	fld["season"] = year
	return bat, pit, fld, means


def main() -> None:
	years = list(range(int(sys.argv[1]) if len(sys.argv) > 1 else 1998, (int(sys.argv[2]) if len(sys.argv) > 2 else 2025) + 1))
	OUT.mkdir(parents=True, exist_ok=True)
	t = pooled_tables(years)
	t["lw"].unstack().round(4).to_csv(pathlib.Path(__file__).resolve().parent / "results" / "linear_weights_by_season.csv")
	bats, pits, flds, mns = [], [], [], []
	for y in years:
		bat, pit, fld, means = season_credit(y, t)
		bats.append(bat), pits.append(pit), flds.append(fld), mns.append(means)
		print(y, "bat %.0f run %.0f | pit %.0f pot %.0f cat %.0f | tz %.1f" % (bat.bat_exp.sum(), bat.br.sum(), (pit.pit_nonbip + pit.pit_bipexp + pit.pit_np).sum(), pit.pot.sum(), fld.cat_np.sum(), fld.tz.sum()), flush=True)
	pd.concat(bats, ignore_index=True).to_parquet(OUT / "bat.parquet", index=False)
	pd.concat(pits, ignore_index=True).to_parquet(OUT / "pit.parquet", index=False)
	pd.concat(flds, ignore_index=True).to_parquet(OUT / "fld.parquet", index=False)
	pd.concat(mns, ignore_index=True).to_parquet(OUT / "def_means.parquet", index=False)


if __name__ == "__main__":
	main()
