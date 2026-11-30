"""WAR v2.1, stage 1: per-play pieces for the five corrections, summed per player-game.

Provenance. The leftover arithmetic (run_res, the double-play part `dpres`, the advancement part
`adv`, the runner weights) is copied line for line from war-v2's `s1_extras.season`
(agents/war-v2/s1_extras.py), which itself uses the prior study's tables (`poc/war/credit.py`).
war-v2's `dp_table` is imported, not copied. A check at the end asserts that the offence pieces
rebuilt here equal war-v2's `extras_bat.parquet` per player-game, so v2.1 starts from exactly
v2's offence.

New here:

  DEFENSIVE MIRROR (correction 1). On every plate-appearance play the defence is charged
  M = -(leftover), the exact negative of what v2 credits the batting team for that play, and M
  is cut into named pieces:
    battery   a PA play that also carries a steal/caught-stealing/defensive-indifference flag,
              a wild pitch or a passed ball (strikeout + wild pitch, walk + steal ...): the whole
              M goes to the battery, under the same split as the non-PA running events.
              Stored twice, once in the pitcher's view and once in the catcher's view; build
              applies the shares, so it is still booked once.
    dp        the double-play part (-dpres): half to the starter of the play (first fielder in
              Retrosheet `fseq`, else `firstf`) and half to the pivot (Retrosheet `pivot`) when
              the pivot is a different fielder; all to the starter otherwise. Starter unknown:
              the team's infield pot (positions 3-6, by balls in play on the field).
    err       the rest of M on a play with a fielding error charged: equal shares to the
              fielder(s) charged (e1..e9).
    of        the rest of M when an outfielder fielded the ball first (hits to the outfield,
              ground balls through, fly balls and the tag-ups behind them): that outfielder.
    pot       anything else (infield plays, unknown fielder): the team's fielders (3-9) by
              the existing pot logic (balls in play on the field), shared per team-season.
  A fielder at position 1 is the pitcher; his piece lands on his pitcher row (`m_own`).
  Play by play, battery + dp + err + of + pot = M exactly (asserted).

  RUNNING GAME and WILD PITCHES (corrections 4, 5). The non-PA running events, by type and
  in both the pitcher's and the catcher's view (defence value = -dre):
    nst   steal attempts and defensive indifference that are not pickoffs (prior split 50/50)
    npocs pickoff-caught-stealing plays (Retrosheet event text "POCS", flagged only as caught
          stealing; prior split 50/50). Plain pickoffs carry no steal flag and are already
          the pitcher's in the prior's code.
    nwp   wild pitches (prior: pitcher), npb passed balls (prior: catcher)
  These are exactly the pieces inside the prior's `pit_np` / `cat_np`, so changing their shares
  is a pure move between the battery.

Run from the worktree root:
  nice -n 19 python3 -I poc/value-discovery/agents/war-v21/p1_plays.py
(after p2_perplay.py if the per-play runner rule for 2024-25 is wanted; without its output the
per-play columns are left empty). Writes scratch/m_{pit,fld,team}.parquet, scratch/off_pp.parquet.
"""
from __future__ import annotations

import pathlib
import sys
import zipfile

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
WT = HERE.parents[3]
WAR = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SCR = HERE / "scratch"
sys.path.insert(0, str(WT / "poc" / "war"))
sys.path.insert(0, str(AG / "war-v2"))

import credit  # noqa: E402  (prior study, unchanged)
import s1_extras  # noqa: E402  (war-v2, unchanged; used for dp_table only)

credit.EV = WAR / "events"
YEARS = list(range(1998, 2026))
SC_YEARS = (2024, 2025)
COLS = ["season", "gid", "batteam", "pitteam", "batter", "pitcher", "pa", "bip", "gdp", "wp", "pb", "bk", "di", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "pko1", "pko2", "pko3",
	"e1", "e2", "e3", "e4", "e5", "e6", "e7", "e8", "e9", "outs_pre", "br1_pre", "br2_pre", "br3_pre", "f2", "f3", "f4", "f5", "f6", "f7", "f8", "f9", "firstf", "bbt", "ev0", "ev", "s_pre", "dre", "bat_f"]


def raw_cols(year: int) -> pd.DataFrame:
	"""Retrosheet's fielding sequence and pivot, row-aligned with the prior's events (same filter)."""
	with zipfile.ZipFile(WAR / "retrosheet" / f"{year}plays.zip") as z:
		r = pd.read_csv(z.open(z.namelist()[0]), usecols=["gid", "batter", "gametype", "fseq", "pivot", "event"], low_memory=False, encoding="latin-1")
	return r[r.gametype == "regular"].reset_index(drop=True)


def plays(year: int, t: dict, dpt: pd.Series) -> pd.DataFrame:
	"""One season's plays with the leftover pieces (war-v2 s1 arithmetic) and the defensive split."""
	d = pd.read_parquet(credit.EV / f"{year}.parquet", columns=COLS)
	d = d.join(t["e_ev"], on=["ev", "s_pre"]).join(t["off_ev"], on=["season", "ev"])
	r = raw_cols(year)
	assert len(r) == len(d) and (r.gid.to_numpy() == d.gid.to_numpy()).all() and (r.batter.to_numpy() == d.batter.to_numpy()).all()
	# ---- copied from war-v2 s1_extras.season
	is_pa = (d.pa == 1).to_numpy()
	bat_exp = (d.e_ev + d.off_ev).where(is_pa, 0.0).fillna(0.0)
	run_res = (d.dre - bat_exp).to_numpy()
	has_gdp_cell = pd.MultiIndex.from_arrays([d.ev, d.s_pre, np.ones(len(d), dtype=d.gdp.dtype)]).isin(dpt.index)
	dpres = pd.MultiIndex.from_arrays([d.ev, d.s_pre, d.gdp]).map(dpt).to_numpy(dtype=float)
	dpres = np.where(is_pa & has_gdp_cell & np.isfinite(dpres), dpres, 0.0)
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
	# ---- end of copy
	d["run_res"], d["dpres"], d["adv"], d["tot"] = run_res, dpres, adv, tot
	for b in range(3):
		d[f"w{b + 1}"] = wts[:, b]
	d["with_on"] = is_pa & (tot > 0)

	# ---- defensive mirror
	M = np.where(is_pa, -run_res, 0.0)
	steal_f = ((d.sb2 + d.sb3 + d.sbh + d.cs2 + d.cs3 + d.csh + d.di) > 0).to_numpy()
	pko_f = ((d.pko1 + d.pko2 + d.pko3) > 0).to_numpy()
	# Retrosheet codes a pickoff-caught-stealing (event "POCS...") with the caught-stealing flag only,
	# never a pickoff flag, so it is read from the event text
	pocs_f = pko_f | r.event.astype(str).str.contains("POCS", regex=False).to_numpy()
	pb_f, wp_f = (d.pb > 0).to_numpy(), (d.wp > 0).to_numpy()
	bat_st = is_pa & steal_f & ~pocs_f
	bat_pocs = is_pa & steal_f & pocs_f
	bat_pb = is_pa & ~steal_f & pb_f
	bat_wp = is_pa & ~steal_f & ~pb_f & wp_f
	bat_pko = is_pa & ~steal_f & ~pb_f & ~wp_f & pko_f
	battery = bat_st | bat_pocs | bat_pb | bat_wp | bat_pko
	fl = is_pa & ~battery
	m_dp = np.where(fl, -dpres, 0.0)
	m_rest = np.where(fl, M - m_dp, 0.0)
	fseq = pd.to_numeric(r.fseq, errors="coerce").fillna(0).astype(np.int64).astype(str).to_numpy()
	starter = np.array([int(s[0]) for s in fseq])
	starter = np.where(starter > 0, starter, d.firstf.fillna(0).astype(int).to_numpy())
	pivot = pd.to_numeric(r["pivot"], errors="coerce").fillna(0).astype(int).to_numpy()
	pivot = np.where((pivot >= 1) & (pivot <= 9) & (pivot != starter), pivot, 0)
	dp_on = m_dp != 0
	err = np.column_stack([d[f"e{i}"].to_numpy() for i in range(1, 10)]) > 0
	nerr = err.sum(axis=1)
	ff = d.firstf.fillna(0).astype(int).to_numpy()
	has_err = fl & (nerr > 0)
	of = fl & ~has_err & np.isin(ff, [7, 8, 9])
	pot = fl & ~has_err & ~of
	ipot = dp_on & ~((starter >= 1) & (starter <= 9))
	# play-level check: every play's M is handed out once
	got = np.where(battery, M, 0.0) + np.where(dp_on & ~ipot, m_dp, 0.0) + np.where(ipot, m_dp, 0.0) + np.where(has_err | of | pot, m_rest, 0.0)
	assert np.abs(got - M).max() < 1e-12, "mirror not fully handed out"

	# people on the field for each position (pos 1 = pitcher)
	who = np.column_stack([d.pitcher.to_numpy()] + [d[f"f{p}"].to_numpy() for p in range(2, 10)])
	gid, team = d.gid.to_numpy(), d.pitteam.to_numpy()
	long = []

	def add(mask: np.ndarray, pos: np.ndarray | int, val: np.ndarray, comp: str) -> None:
		m = mask & (val != 0) if comp not in ("nst", "npocs", "nwp", "npb") else mask
		if not m.any():
			return
		p = np.broadcast_to(pos, len(d))[m] if not np.isscalar(pos) else np.full(int(m.sum()), pos)
		long.append(pd.DataFrame({"gid": gid[m], "team": team[m], "player": who[np.flatnonzero(m), p - 1], "pos": p, "comp": comp, "val": val[m]}))

	has_piv = dp_on & ~ipot & (pivot > 0)
	add(dp_on & ~ipot & ~has_piv, starter, m_dp, "dp")
	add(has_piv, starter, 0.5 * m_dp, "dp")
	add(has_piv, pivot, 0.5 * m_dp, "dp")
	for i in range(9):
		add(has_err & err[:, i], i + 1, m_rest / np.maximum(nerr, 1), "err")
	add(of, ff, m_rest, "of")
	for comp, mask in (("bst", bat_st), ("bpocs", bat_pocs), ("bwp", bat_wp), ("bpb", bat_pb), ("bpko", bat_pko)):
		add(mask, 1, M, comp)
		add(mask, 2, M, comp)
	# the pitcher's view of the named non-battery rest (for the variant that mirrors the batter's share onto him)
	add(has_err | of, 1, m_rest, "rnamed")
	add(pot, 1, m_rest, "rpot")
	# non-PA running events by type (defence value -dre); same classes as poc/war/credit.py
	steal = steal_f & ~is_pa
	pb = pb_f & ~is_pa & ~steal
	wp = wp_f & ~is_pa & ~steal & ~pb
	dv = -d.dre.to_numpy()
	for comp, mask in (("nst", steal & ~pocs_f), ("npocs", steal & pocs_f), ("nwp", wp), ("npb", pb)):
		for p in (1, 2):
			add(mask, p, np.where(mask, dv, 0.0), comp)
	lg = pd.concat(long, ignore_index=True)
	lg = lg[lg.player.notna()]
	w = lg.groupby(["gid", "team", "player", "pos", "comp"], sort=False).val.sum().unstack("comp", fill_value=0.0).reset_index()
	w.columns.name = None
	tm = pd.DataFrame({"gid": gid, "team": team, "m_pot": np.where(pot, m_rest, 0.0), "m_ipot": np.where(ipot, m_dp, 0.0), "M": M,
		"n_dp_named": (dp_on & ~ipot).astype(int), "n_dp_ipot": ipot.astype(int), "n_battery": battery.astype(int), "n_err": has_err.astype(int), "n_of": of.astype(int), "n_pot": pot.astype(int),
		"v_battery": np.where(battery, M, 0.0), "v_dp": np.where(dp_on, m_dp, 0.0), "v_err": np.where(has_err, m_rest, 0.0), "v_of": np.where(of, m_rest, 0.0), "v_pot": np.where(pot, m_rest, 0.0)})
	tm = tm.groupby(["gid", "team"], sort=False).sum().reset_index()
	d.attrs["mirror_long"] = w
	d.attrs["mirror_team"] = tm
	return d


def offence_pp(d: pd.DataFrame, pp: pd.DataFrame | None) -> pd.DataFrame:
	"""Offence per player-game: war-v2's pieces (for the equality check) plus, in Statcast seasons,
	the per-play runner rule (batter gets `bat_pp`, the runners the rest) on matched plays and the
	same leftover on unmatched plays, kept apart so build can apply a fixed share to the latter."""
	is_pa = (d.pa == 1).to_numpy()
	adv = d.adv.to_numpy()
	with_on = d.with_on.to_numpy()
	matched = np.zeros(len(d), dtype=bool)
	bpp = np.zeros(len(d))
	if pp is not None:
		idx = pp.row.to_numpy()
		matched[idx] = True
		bpp[idx] = pp.bat_pp.to_numpy()
	matched &= with_on
	bpp = np.where(matched, bpp, 0.0)
	parts = []
	tot = d.tot.to_numpy()
	for b in range(3):
		wb = d[f"w{b + 1}"].to_numpy()
		m = wb > 0
		sh = wb[m] / tot[m]
		parts.append(pd.DataFrame({"gid": d.gid[m], "team": d.batteam[m], "player": d[f"br{b + 1}_pre"][m],
			"br_pa": adv[m] * sh, "pp_run_m": np.where(matched[m], (adv[m] - bpp[m]) * sh, 0.0), "br_pa_u": np.where(matched[m], 0.0, adv[m] * sh)}))
	run = pd.concat(parts).groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	bt = pd.DataFrame({"gid": d.gid, "team": d.batteam, "player": d.batter, "adv_bat": np.where(with_on, adv, 0.0),
		"pp_bat_m": bpp, "adv_bat_u": np.where(with_on & ~matched, adv, 0.0)})[is_pa]
	bt = bt.groupby(["gid", "team", "player"], sort=False).sum().reset_index()
	return bt.merge(run, on=["gid", "team", "player"], how="outer").fillna(0.0)


def main() -> None:
	SCR.mkdir(exist_ok=True)
	t = credit.pooled_tables(YEARS)
	dpt = s1_extras.dp_table()
	xb = pd.read_parquet(AG / "war-v2" / "scratch" / "extras_bat.parquet", columns=["season", "gid", "team", "player", "br_pa", "adv_bat"])
	W, TM, OFF = [], [], []
	import os
	run_years = [int(v) for v in os.environ["BT_YEARS"].split(",")] if os.environ.get("BT_YEARS") else YEARS
	for y in run_years:
		d = plays(y, t, dpt)
		w, tm = d.attrs["mirror_long"], d.attrs["mirror_team"]
		w["season"], tm["season"] = y, y
		W.append(w), TM.append(tm)
		ppf = SCR / f"pp_{y}.parquet"
		o = offence_pp(d, pd.read_parquet(ppf) if (y in SC_YEARS and ppf.exists()) else None)
		o["season"] = y
		# equality with war-v2's offence pieces
		chk = o.merge(xb[xb.season == y], on=["season", "gid", "team", "player"], how="outer", suffixes=("", "_v2")).fillna(0.0)
		gap = max((chk.br_pa - chk.br_pa_v2).abs().max(), (chk.adv_bat - chk.adv_bat_v2).abs().max())
		assert gap < 1e-9, (y, gap)
		OFF.append(o[["season", "gid", "team", "player", "pp_bat_m", "adv_bat_u", "pp_run_m", "br_pa_u"]])
		s = tm.sum(numeric_only=True)
		print(y, "mirror %.1f runs | battery %.1f dp %.1f err %.1f of %.1f pot %.1f | dp plays named %d infield pot %d | equal to war-v2 offence: %.1e" % (
			s.M, s.v_battery, s.v_dp, s.v_err, s.v_of, s.v_pot, s.n_dp_named, s.n_dp_ipot, gap), flush=True)
		del d
	if run_years != YEARS:
		print("test run only; nothing written")
		return
	w = pd.concat(W, ignore_index=True).fillna(0.0)
	w[w.pos == 1].drop(columns="pos").to_parquet(SCR / "m_pit.parquet", index=False)
	w[w.pos > 1].to_parquet(SCR / "m_fld.parquet", index=False)
	pd.concat(TM, ignore_index=True).to_parquet(SCR / "m_team.parquet", index=False)
	pd.concat(OFF, ignore_index=True).to_parquet(SCR / "off_pp.parquet", index=False)


if __name__ == "__main__":
	main()
