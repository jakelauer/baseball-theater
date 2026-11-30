"""Stage 1 of the lineup-card regression: team-game targets, starters, and slim player-game credit tables.

Run from the worktree root:  python3 poc/value-discovery/agents/lineup-card/build_games.py

Reads the prior study's per player-game credit tables (read-only) through its own `assemble.Baselines`
(so park terms and league baselines are exactly the ones its WAR uses), and the processed events for
who STARTED each game. Writes only to this agent's scratch/ folder.

Outputs (scratch/):
  bat_g.parquet   one row per batter-game: PA and each offensive credit variant, runs above average
  pit_g.parquet   one row per pitcher-game
  fld_g.parquet   one row per fielder-game-position
  games.parquet   one row per team-game: targets, opponent, fold, parity, starters (ids) and covariates
"""
from __future__ import annotations

import gc
import pathlib
import sys
import zlib

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[4]
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path(__file__).resolve().parent / "scratch"
sys.path.insert(0, str(ROOT / "poc" / "war"))
import assemble  # noqa: E402

assemble.DATA = WARDATA  # the data lives in the prior study's worktree; code is identical here
NFOLD = 5


def fold_of(gid: pd.Series) -> np.ndarray:
	"""Deterministic fold id from the game id (P2 step 2)."""
	u = gid.unique()
	m = {g: zlib.crc32(g.encode()) % NFOLD for g in u}
	return gid.map(m).to_numpy()


def main() -> None:
	OUT.mkdir(exist_ok=True)
	b = assemble.Baselines()
	g = b.g[["gid", "season", "date", "number", "visteam", "hometeam", "vruns", "hruns"]].copy()
	g["order"] = g.groupby("season").cumcount()
	gi = pd.read_csv(WARDATA / "retrosheet" / "gameinfo.zip", usecols=["gid", "daynight"], low_memory=False, encoding="latin-1").drop_duplicates("gid")
	g = g.merge(gi, on="gid", how="left")
	reg = set(g.gid)

	# ---- batter-games
	bat = b.bat[b.bat.gid.isin(reg)].copy()
	bq = bat.re_bat - bat.bat_exp + bat.re_run  # the baserunning residual booked to the BATTER of the play (non-PA events stay with the runner)
	m = bq.groupby(bat.season).sum() / bat.groupby("season").pa.sum()
	bat["bq_raa"] = bq - bat.pa * bat.season.map(m)
	bat["off_lw"] = bat.bat_lw_raa + bat.dp_raa + bat.br_raa          # ours, sequencing-neutral (also both sites' designs)
	bat["off_ctx"] = bat.bat_ctx_raa + bat.br_raa                      # RE24 context, runner keeps the residual
	bat["off_ball"] = bat.re_bat_raa + bat.re_run_raa                  # RE24, batter gets the whole play
	bat["off_nobr"] = bat.bat_lw_raa + bat.dp_raa                      # nobody credited for baserunning
	bat["off_brbat"] = bat.bat_lw_raa + bat.dp_raa + bat.bq_raa        # sequencing-neutral, baserunning residual to the batter
	bat_g = bat[["season", "gid", "team", "player", "pa", "off_lw", "off_ctx", "off_ball", "off_nobr", "off_brbat", "br_raa", "bq_raa"]]
	bat_g.to_parquet(OUT / "bat_g.parquet", index=False)

	pit = b.pit[b.pit.gid.isin(reg)].copy()
	pit_g = pit[["season", "gid", "team", "player", "bf", "bip", "outs", "starter", "lw_def_raa", "bipres_lw_raa", "fip_def_raa", "ctx_base_raa", "pot_raa", "re_def_raa", "runs"]]
	pit_g.to_parquet(OUT / "pit_g.parquet", index=False)

	fld = b.fld[b.fld.gid.isin(reg)].copy()
	fld_g = fld[["season", "gid", "team", "player", "pos", "outs", "bip_on", "chances", "tz_adj", "cat_raa", "bip_on_range"]]
	fld_g.to_parquet(OUT / "fld_g.parquet", index=False)
	bat_g, pit_g, fld_g = bat_g.copy(), pit_g.copy(), fld_g.copy()
	del b, bat, pit, fld
	gc.collect()

	# ---- team-game targets
	tb = bat_g.groupby(["gid", "team"])[["pa", "off_lw", "off_ball", "br_raa", "off_nobr"]].sum().rename(columns={"off_lw": "y_off", "off_ball": "y_off_re", "br_raa": "y_br", "off_nobr": "y_off_nobr"})
	tp = pit_g.groupby(["gid", "team"])[["bf", "bip", "lw_def_raa", "bipres_lw_raa", "fip_def_raa", "re_def_raa"]].sum().rename(columns={"lw_def_raa": "y_pit", "bipres_lw_raa": "y_bip", "fip_def_raa": "y_fip", "re_def_raa": "y_def_re"})
	tc = fld_g.groupby(["gid", "team"]).cat_raa.sum().rename("y_cat")
	t = tb.join(tp, how="inner").join(tc).reset_index()
	t["y_def"] = t.y_pit + t.y_cat  # sequencing-neutral team run prevention, runs saved above average, park-adjusted
	t = t.merge(g, on="gid")
	t["home"] = (t.team == t.hometeam).astype(int)
	t["opp"] = np.where(t.home == 1, t.visteam, t.hometeam)
	t["rs"] = np.where(t.home == 1, t.hruns, t.vruns)
	t["ra"] = np.where(t.home == 1, t.vruns, t.hruns)
	t["fold"] = fold_of(t.gid)
	t["parity"] = t.order % 2

	# opponent quality from the opponent's games against OTHER teams (never this pairing)
	k = ["season", "team"]
	tot = t.groupby(k)[["pa", "bf", "y_off", "y_def"]].sum()
	pair = t.groupby(["season", "team", "opp"])[["pa", "bf", "y_off", "y_def"]].sum()
	# for row (team T, opp O): O's totals minus O's totals against T
	o_tot = tot.reindex(pd.MultiIndex.from_arrays([t.season, t.opp])).to_numpy()
	o_pair = pair.reindex(pd.MultiIndex.from_arrays([t.season, t.opp, t.team])).to_numpy()
	rest = o_tot - o_pair
	t["opp_def_rate"] = rest[:, 3] / rest[:, 1]  # opponent's runs saved per batter faced
	t["opp_off_rate"] = rest[:, 2] / rest[:, 0]  # opponent's offence per PA
	t["sched_off"] = t.pa * t.opp_def_rate
	t["sched_def"] = t.bf * t.opp_off_rate

	# day game after a night game (rest-day confounder)
	t = t.sort_values(["season", "team", "date", "number"]).reset_index(drop=True)
	prev_dn = t.groupby(["season", "team"]).daynight.shift(1)
	prev_date = t.groupby(["season", "team"]).date.shift(1)
	t["dan"] = ((t.daynight == "day") & (prev_dn == "night") & (t.date - prev_date == 1)).astype(int)

	# ---- starters from the events
	rows_b, rows_f = [], []
	cols = ["gid", "batteam", "pitteam", "batter", "pitcher", "lp", "bat_f", "pa", "pithand"] + [f"f{p}" for p in range(2, 10)]
	for y in range(1998, 2026):
		e = pd.read_parquet(WARDATA / "events" / f"{y}.parquet", columns=cols)
		e = e[e.gid.isin(reg)]
		pa = e[(e.pa == 1) & e.lp.between(1, 9)]
		first = pa.drop_duplicates(["gid", "batteam", "lp"])[["gid", "batteam", "lp", "batter", "bat_f"]]
		rows_b.append(first)
		f0 = e.drop_duplicates(["gid", "pitteam"])[["gid", "pitteam", "pitcher", "pithand"] + [f"f{p}" for p in range(2, 10)]]
		rows_f.append(f0)
		print(y, len(first), len(f0), flush=True)
	sb = pd.concat(rows_b, ignore_index=True)
	wide_b = sb.pivot(index=["gid", "batteam"], columns="lp", values="batter")
	wide_b.columns = [f"b{int(c)}" for c in wide_b.columns]
	wide_p = sb.pivot(index=["gid", "batteam"], columns="lp", values="bat_f")
	wide_p.columns = [f"bpos{int(c)}" for c in wide_p.columns]
	wb = wide_b.join(wide_p).reset_index().rename(columns={"batteam": "team"})
	sf = pd.concat(rows_f, ignore_index=True).rename(columns={"pitteam": "team", "pitcher": "sp", "pithand": "sp_hand"})
	t = t.merge(wb, on=["gid", "team"], how="left").merge(sf, on=["gid", "team"], how="left")
	# opposing starter (id and hand), for the confounder controls
	osp = sf[["gid", "team", "sp", "sp_hand"]].rename(columns={"team": "opp", "sp": "opp_sp", "sp_hand": "opp_sp_hand"})
	t = t.merge(osp, on=["gid", "opp"], how="left")
	t.to_parquet(OUT / "games.parquet", index=False)
	print(t.shape, t[["y_off", "y_def", "y_off_re", "y_def_re", "y_bip", "y_br", "sched_off", "sched_def"]].describe().round(3).to_string())
	print("missing starters:", t[[f"b{i}" for i in range(1, 10)] + ["sp", "f2", "f6"]].isna().sum().to_dict())
	print("corr y_off vs rs:", np.corrcoef(t.y_off, t.rs)[0, 1], " y_def vs -ra:", np.corrcoef(t.y_def, -t.ra)[0, 1])


if __name__ == "__main__":
	main()
