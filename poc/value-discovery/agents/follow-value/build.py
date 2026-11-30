"""Stage 1 of the follow-value tests: per-play pieces of every credit split, aggregated.

Reads the prior study's processed plays ($WARDATA/events/<year>.parquet, read-only) and
writes compact tables to scratch/ (git-ignored):

  A_pairs.parquet   batter x runner cells on plate appearances with runners on and no error:
                    the "advancement residual" y = play value - usual value of that event in
                    that base-out state (what runners and defence did beyond the event).
  B_player.parquet  forced-error value per player: reached-on-error gain over a clean out,
                    and the residual of plays where a fielder was charged an error.
  C_bip.parquet     one row per ball in play (not by pitchers batting): pitcher, fielders,
                    batted-ball type, pot (value beyond the type's usual, defence's view).
  DE_battery.parquet pitcher x catcher cells: steal / caught-stealing / pickoff value, wild
                    pitch and passed ball value, strikeout+walk value, with opportunities.
  P_player.parquet  playing time and main team per player-season (for mover/stayer splits).

"half" is game parity within the season (odd/even game id order), for split-half tests.
Value tables (usual value of an event in a state) pool all seasons as in poc/war/credit.py
[read: poc/war/credit.py pooled_tables]; that is a fixed expectation table, not a tuned split.
Run from the worktree root: python3 -I poc/value-discovery/agents/follow-value/build.py
"""
from __future__ import annotations

import pathlib

import numpy as np
import pandas as pd

WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
HERE = pathlib.Path(__file__).resolve().parent
OUT = HERE / "scratch"
YEARS = list(range(1998, 2026))
COLS = [
	"season", "gid", "batteam", "pitteam", "batter", "pitcher", "bat_f", "pa", "bip", "ev", "ev0", "bbt", "s_pre", "dre",
	"br1_pre", "br2_pre", "br3_pre", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3", "wp", "pb", "bk", "di",
	"e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9", "roe", "iw", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9",
]
# Slot weights for the owner's "base ahead open" idea, estimated by the prior study on 1998-2014
# [read: poc/war/results/r1_presence_slot_weights.json]
SLOT_W = {"1o": 1.059, "1x": 1.111, "2o": 0.958, "2x": 1.012, "3": 0.841}


def pooled_tables() -> dict:
	"""Usual value of each event class by base-out state (pooled) plus a season offset; the same
	construction as poc/war/credit.py so this study's residuals equal the prior study's."""
	cols = ["season", "pa", "bip", "ev", "ev0", "bbt", "s_pre", "dre"]
	d = pd.concat([pd.read_parquet(WAR / "events" / f"{y}.parquet", columns=cols) for y in YEARS], ignore_index=True)
	pa = d[d.pa == 1]
	e_ev = pa.groupby(["ev", "s_pre"]).dre.mean().rename("e_ev")
	tmp = pa.join(e_ev, on=["ev", "s_pre"])
	off_ev = (tmp.dre - tmp.e_ev).groupby([tmp.season, tmp.ev]).mean().rename("off_ev")
	lw = pa.groupby(["season", "ev0"]).dre.mean().rename("lw")
	bip = pa[pa.bip == 1]
	e_bip = bip.groupby(["bbt", "s_pre"]).dre.mean().rename("e_bip")
	tmp = bip.join(e_bip, on=["bbt", "s_pre"])
	off_bip = (tmp.dre - tmp.e_bip).groupby([tmp.season, tmp.bbt]).mean().rename("off_bip")
	return {"e_ev": e_ev, "off_ev": off_ev, "lw": lw, "e_bip": e_bip, "off_bip": off_bip}


def season(year: int, t: dict) -> dict[str, pd.DataFrame]:
	d = pd.read_parquet(WAR / "events" / f"{year}.parquet", columns=COLS)
	order = {g: i for i, g in enumerate(sorted(d.gid.unique()))}
	d["half"] = (d.gid.map(order) % 2).astype(np.int8)
	d = d.join(t["e_ev"], on=["ev", "s_pre"]).join(t["off_ev"], on=["season", "ev"]).join(t["lw"], on=["season", "ev0"])
	d = d.join(t["e_bip"], on=["bbt", "s_pre"]).join(t["off_bip"], on=["season", "bbt"])
	is_pa = (d.pa == 1).to_numpy()
	d["bat_exp"] = np.where(is_pa, (d.e_ev + d.off_ev).fillna(0.0), 0.0)
	d["y"] = d.dre - d.bat_exp
	err = d[[f"e{i}" for i in range(1, 10)]].sum(axis=1).to_numpy() > 0
	on = np.column_stack([d.br1_pre.notna(), d.br2_pre.notna(), d.br3_pre.notna()])
	n_on = on.sum(axis=1)
	out = {}

	# ---- A: batter x runner on PA plays with runners on, no error charged
	m = is_pa & (n_on > 0) & ~err
	parts = []
	slots = [("1o", on[:, 0] & ~on[:, 1], "br1_pre"), ("1x", on[:, 0] & on[:, 1], "br1_pre"), ("2o", on[:, 1] & ~on[:, 2], "br2_pre"),
		("2x", on[:, 1] & on[:, 2], "br2_pre"), ("3", on[:, 2], "br3_pre")]
	wsum = sum(np.where(mask, SLOT_W[s], 0.0) for s, mask, _ in slots)
	for s, mask, col in slots:
		k = m & mask
		parts.append(pd.DataFrame({
			"half": d.half[k], "team": d.batteam[k], "batter": d.batter[k], "runner": d[col][k], "single": (n_on[k] == 1),
			"open": s in ("1o", "2o", "3"),
			"y": d.y[k], "ysh": d.y[k] / n_on[k], "w": 1.0 / n_on[k], "yslot": d.y[k] * SLOT_W[s] / wsum[k],
		}))
	a = pd.concat(parts, ignore_index=True)
	a["cnt"] = 1
	a["y_single"] = np.where(a.single, a.y, 0.0)
	a["n_single"] = a.single.astype(int)
	a["y_open"] = np.where(a.open, a.ysh, 0.0)
	a["n_open"] = a.open.astype(int)
	out["A_pairs"] = a.groupby(["half", "team", "batter", "runner"], sort=False)[["ysh", "w", "yslot", "cnt", "y_single", "n_single", "y_open", "n_open"]].sum().reset_index()

	# ---- B: forced errors, offence side
	roe = is_pa & (d.roe == 1).to_numpy()
	out_key = "OUT" + d.bbt.astype(str)
	out_exp = pd.MultiIndex.from_arrays([out_key, d.s_pre]).map(t["e_ev"]).to_numpy() + pd.MultiIndex.from_arrays([d.season, out_key]).map(t["off_ev"]).to_numpy()
	fallback = d.loc[is_pa & (d.ev0 == "OUT").to_numpy(), "bat_exp"].mean()
	out_exp = np.where(np.isnan(out_exp), fallback, out_exp)
	roe_gain = np.where(roe, d.bat_exp - out_exp, 0.0)
	# error plays' residual: runners share it equally; batter's own if nobody on
	errres = np.where(err, d.y, 0.0)
	rows = [pd.DataFrame({"half": d.half[roe], "team": d.batteam[roe], "player": d.batter[roe], "roe_gain": roe_gain[roe], "n_roe": 1, "err_res": 0.0, "n_err": 0})]
	for b, col in enumerate(["br1_pre", "br2_pre", "br3_pre"]):
		k = err & on[:, b]
		rows.append(pd.DataFrame({"half": d.half[k], "team": d.batteam[k], "player": d[col][k], "roe_gain": 0.0, "n_roe": 0, "err_res": errres[k] / n_on[k], "n_err": 1}))
	k = err & (n_on == 0) & is_pa
	rows.append(pd.DataFrame({"half": d.half[k], "team": d.batteam[k], "player": d.batter[k], "roe_gain": 0.0, "n_roe": 0, "err_res": errres[k], "n_err": 1}))
	bb = pd.concat(rows, ignore_index=True)
	gb = is_pa & (d.bip == 1).to_numpy() & (d.bbt == "G").to_numpy()
	pa_rows = pd.DataFrame({"half": d.half[is_pa], "team": d.batteam[is_pa], "player": d.batter[is_pa], "pa": 1, "n_gb": gb[is_pa].astype(int),
		"on_base_opp": 0})
	ob = []
	for b, col in enumerate(["br1_pre", "br2_pre", "br3_pre"]):
		k = on[:, b] & is_pa
		ob.append(pd.DataFrame({"half": d.half[k], "team": d.batteam[k], "player": d[col][k], "pa": 0, "n_gb": 0, "on_base_opp": 1}))
	bp = pd.concat([pa_rows] + ob, ignore_index=True).groupby(["half", "team", "player"]).sum()
	out["B_player"] = bb.groupby(["half", "team", "player"]).sum().join(bp, how="outer").fillna(0.0).reset_index()

	# ---- C: balls in play (pitchers batting excluded, as in the prior fielder ratings)
	k = is_pa & (d.bip == 1).to_numpy() & d.bbt.isin(["G", "F", "L", "B"]).to_numpy() & (d.bat_f != 1).to_numpy()
	bip_exp = (d.e_bip + d.off_bip).to_numpy()
	c = d.loc[k, ["half", "gid", "pitteam", "pitcher", "bbt", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9"]].copy()
	c["pot"] = -(d.dre.to_numpy()[k] - bip_exp[k])
	c["home"] = c.gid.str[:3] == c.pitteam
	out["C_bip"] = c.drop(columns=["gid"])

	# ---- D/E: pitcher x catcher cells
	steal_f = d[["sb2", "sb3", "sbh", "cs2", "cs3", "csh"]].sum(axis=1).to_numpy() > 0
	pko_f = d[["pko1", "pko2", "pko3"]].sum(axis=1).to_numpy() > 0
	np_row = ~is_pa
	v = -d.dre.to_numpy()
	opp_st = is_pa & ((on[:, 0] & ~on[:, 1]) | (on[:, 1] & ~on[:, 2]))
	opp_on = is_pa & (n_on > 0)
	wp_f = (d.wp > 0).to_numpy() & np_row & ~steal_f
	pb_f = (d.pb > 0).to_numpy() & np_row & ~steal_f & ~wp_f
	kbb_ev = d.ev0.isin(["K", "BB", "HBP"]).to_numpy() & is_pa
	nonp = is_pa & (d.bat_f != 1).to_numpy() & (d.iw != 1).to_numpy()
	lw = d.lw.fillna(0.0).to_numpy()
	e = pd.DataFrame({
		"half": d.half, "team": d.pitteam, "pitcher": d.pitcher, "catcher": d.f2,
		"opp_st": opp_st.astype(int), "v_sbcs": np.where(np_row & steal_f, v, 0.0), "n_sbcs": (np_row & steal_f).astype(int),
		"v_pko": np.where(np_row & pko_f & ~steal_f, v, 0.0), "n_pko": (np_row & pko_f & ~steal_f).astype(int),
		"opp_on": opp_on.astype(int), "v_wp": np.where(wp_f, v, 0.0), "n_wp": wp_f.astype(int), "v_pb": np.where(pb_f, v, 0.0), "n_pb": pb_f.astype(int),
		"pa_kbb": nonp.astype(int), "v_kbb": np.where(nonp & kbb_ev, -lw, 0.0),
	})
	out["DE_battery"] = e.groupby(["half", "team", "pitcher", "catcher"], sort=False).sum().reset_index()
	for k_, df in out.items():
		df["season"] = year
	return out


def main() -> None:
	OUT.mkdir(exist_ok=True)
	t = pooled_tables()
	acc: dict[str, list] = {}
	for y in YEARS:
		res = season(y, t)
		for k, df in res.items():
			if k == "C_bip":
				df.to_parquet(OUT / f"C_bip_{y}.parquet", index=False)
			else:
				acc.setdefault(k, []).append(df)
		print(y, {k: len(v) for k, v in res.items()}, flush=True)
	for k, parts in acc.items():
		pd.concat(parts, ignore_index=True).to_parquet(OUT / f"{k}.parquet", index=False)


if __name__ == "__main__":
	main()
