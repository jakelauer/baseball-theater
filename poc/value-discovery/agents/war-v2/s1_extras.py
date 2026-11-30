"""WAR v2, stage 1: the extra per-play pieces v2 needs, summed per player-game.

Starts from the prior study's processed plays ($WARDATA/events/<year>.parquet, read-only) and
re-derives, with the prior study's own tables (`poc/war/credit.pooled_tables`), each play's
"leftover" (`run_res` = the play's run value minus the usual value of that event in that
base-out state). The prior study gave the whole leftover to the runners on base. v2 needs it
cut into pieces so each can go to the player the lab's evidence names:

  dp     the double-play part of the leftover (a grounder that became a double play, or did
         not, against the usual for that event and state). Prior: runners (and then charged
         again to the batter through `dp_raa`, a double count). v2: the batter, once.
  adv    the rest of the leftover on a batted-ball play with runners on. Prior: runners.
         v2: runner share S of it to the runners, the rest to the batter.
  np     plays between plate appearances (steals, pickoffs, wild pitches ...): runners, as before.
  alone  leftover with nobody on base: the batter's, as before.

Defence:
  wp     the value of wild pitches (prior: all pitcher). v2 moves a share to the catcher.
  res_*  the ball-in-play result beyond batted-ball type, by type (G/F/L/other), for the
         per-play pitcher/fielder split and the by-type variant.

Also writes each team-game's outs batted and outs fielded (for the half-inning baseline).

Run from the worktree root:  python3 -I poc/value-discovery/agents/war-v2/s1_extras.py
Writes scratch/extras_{bat,pit,cat}.parquet, scratch/team_game_outs.parquet (about 3 minutes).
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
WT = HERE.parents[3]
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SCR = HERE / "scratch"
sys.path.insert(0, str(WT / "poc" / "war"))

import credit  # noqa: E402  (prior study, unchanged)

credit.EV = WAR / "events"
YEARS = list(range(1998, 2026))
TYPES = {"G": "G", "F": "F", "L": "L"}  # everything else (bunts, unknown) is "O"


def dp_table() -> pd.Series:
	"""Pooled over all seasons: mean run value of a plate appearance by (event, state, GDP or not)
	minus the mean by (event, state). Zero wherever no double play is possible."""
	d = pd.concat([pd.read_parquet(credit.EV / f"{y}.parquet", columns=["pa", "ev", "s_pre", "gdp", "dre"]) for y in YEARS], ignore_index=True)
	d = d[d.pa == 1]
	cell = d.groupby(["ev", "s_pre"]).dre.transform("mean")
	return (d.dre - cell).groupby([d.ev, d.s_pre, d.gdp]).mean().rename("dpres")


def season(year: int, t: dict, dpt: pd.Series) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
	d = pd.read_parquet(credit.EV / f"{year}.parquet")
	d = d.join(t["e_ev"], on=["ev", "s_pre"]).join(t["off_ev"], on=["season", "ev"]).join(t["lw"], on=["season", "ev0"]).join(t["lw_bbt"], on=["season", "bbt"])
	is_pa = (d.pa == 1).to_numpy()
	is_bip = is_pa & (d.bip == 1).to_numpy()
	bat_exp = (d.e_ev + d.off_ev).where(is_pa, 0.0).fillna(0.0)
	run_res = (d.dre - bat_exp).to_numpy()
	has_gdp_cell = pd.MultiIndex.from_arrays([d.ev, d.s_pre, np.ones(len(d), dtype=d.gdp.dtype)]).isin(dpt.index)
	dpres = pd.MultiIndex.from_arrays([d.ev, d.s_pre, d.gdp]).map(dpt).to_numpy(dtype=float)
	dpres = np.where(is_pa & has_gdp_cell & np.isfinite(dpres), dpres, 0.0)

	# same runner weights as poc/war/credit.py
	w1 = (d.sb2 + d.cs2 + d.pko1).to_numpy() > 0
	w2 = (d.sb3 + d.cs3 + d.pko2).to_numpy() > 0
	w3 = (d.sbh + d.csh + d.pko3).to_numpy() > 0
	on = np.column_stack([d.br1_pre.notna(), d.br2_pre.notna(), d.br3_pre.notna()])
	named = np.column_stack([w1, w2, w3]) & on
	use_named = named.any(axis=1) & ~is_pa
	wts = np.where(use_named[:, None], named, on).astype(float)
	tot = wts.sum(axis=1)
	dpres = np.where(tot > 0, dpres, 0.0)
	adv = np.where(is_pa, run_res - dpres, 0.0)
	parts = []
	for b in range(3):
		m = wts[:, b] > 0
		sh = wts[m, b] / tot[m]
		parts.append(pd.DataFrame({
			"gid": d.gid[m], "team": d.batteam[m], "player": d[f"br{b + 1}_pre"][m],
			"br_pa": adv[m] * sh, "br_dp": dpres[m] * sh, "br_np": np.where(is_pa[m], 0.0, run_res[m] * sh),
		}))
	run = pd.concat(parts).groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	with_on = is_pa & (tot > 0)
	alone = is_pa & (tot == 0)
	bt = pd.DataFrame({"gid": d.gid, "team": d.batteam, "player": d.batter,
		"adv_bat": np.where(with_on, adv, 0.0), "dp_bat": np.where(with_on, dpres, 0.0), "br_alone": np.where(alone, run_res, 0.0)})[is_pa]
	bt = bt.groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	bat = bt.merge(run, on=["gid", "team", "player"], how="outer").fillna(0.0)
	bat["season"] = year

	# defence
	steal = (((d.sb2 + d.sb3 + d.sbh + d.cs2 + d.cs3 + d.csh + d.di) > 0).to_numpy()) & ~is_pa
	pb = (d.pb > 0).to_numpy() & ~is_pa & ~steal
	wp = (d.wp > 0).to_numpy() & ~is_pa & ~steal & ~pb
	d["wp_def"] = np.where(wp, -d.dre, 0.0)
	d["n_wp"] = wp.astype(int)
	d["bf"] = is_pa.astype(int)
	res = np.where(is_bip, -(d.lw - d.lw_bbt), 0.0)
	res = np.where(np.isfinite(res), res, 0.0)
	typ = d.bbt.map(TYPES).fillna("O").to_numpy()
	vp = (d.bat_f == 1).to_numpy()
	# centre within (batted-ball type, pitcher batting or not), as the prior centres within pitcher-batting class
	cellkey = [typ[is_bip], vp[is_bip]]
	mean = pd.Series(res[is_bip]).groupby(cellkey).transform("mean").to_numpy()
	resc = np.zeros(len(d))
	resc[is_bip] = res[is_bip] - mean
	for k in ("G", "F", "L", "O"):
		d["res_" + k] = np.where(is_bip & (typ == k), resc, 0.0)
		d["bip_" + k] = (is_bip & (typ == k)).astype(int)
	d["outs_made"] = d.outs_post - d.outs_pre
	pit = d.groupby(["gid", "pitteam", "pitcher"], sort=False)[["wp_def", "n_wp", "res_G", "res_F", "res_L", "res_O", "bip_G", "bip_F", "bip_L", "bip_O"]].sum().reset_index().rename(columns={"pitteam": "team", "pitcher": "player"})
	pit["season"] = year
	cat = d.groupby(["gid", "pitteam", "f2"], sort=False)[["wp_def", "n_wp"]].sum().reset_index().rename(columns={"pitteam": "team", "f2": "player", "wp_def": "cat_wp", "n_wp": "cat_nwp"})
	cat["season"] = year
	ob = d.groupby(["gid", "batteam"]).outs_made.sum().rename("outs_bat").rename_axis(["gid", "team"])
	op = d.groupby(["gid", "pitteam"]).outs_made.sum().rename("outs_pit").rename_axis(["gid", "team"])
	tg = pd.concat([ob, op], axis=1).fillna(0).reset_index()
	tg["season"] = year
	tg["home"] = tg.team == tg.gid.str[:3]
	return bat, pit, cat, tg


def main() -> None:
	SCR.mkdir(exist_ok=True)
	t = credit.pooled_tables(YEARS)
	dpt = dp_table()
	print("double-play cells:", int((dpt.index.get_level_values(2) == 1).sum()), "mean leftover on a GDP %.3f runs" % dpt[dpt.index.get_level_values(2) == 1].mean())
	out = [[], [], [], []]
	for y in YEARS:
		r = season(y, t, dpt)
		for o, x in zip(out, r):
			o.append(x)
		b = r[0]
		print(y, "runner adv %.1f  dp %.1f  np %.1f  alone %.1f | as batter adv %.1f dp %.1f | wp value %.1f (%d)" % (b.br_pa.sum(), b.br_dp.sum(), b.br_np.sum(), b.br_alone.sum(), b.adv_bat.sum(), b.dp_bat.sum(), r[1].wp_def.sum(), r[1].n_wp.sum()), flush=True)
	for name, o in zip(("extras_bat", "extras_pit", "extras_cat", "team_game_outs"), out):
		pd.concat(o, ignore_index=True).to_parquet(SCR / f"{name}.parquet", index=False)


if __name__ == "__main__":
	main()
