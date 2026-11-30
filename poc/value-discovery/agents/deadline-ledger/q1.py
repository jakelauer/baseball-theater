"""Q1 (idea C10): does a player's stint-1 rate (old team) predict his stint-2 outcomes, measured
without any WAR? And the reliability of every rate used. Called by analyze.py (`q1`), or
run directly from the worktree root:  python3 -I poc/value-discovery/agents/deadline-ledger/q1.py

Movers: exactly two contiguous team stints in a season, two different teams. Stayers: one
team all season, split at that season's median move date (the same split prep.py built).
Outcomes (stint 2 / after the split), none of which is a WAR:
  hitters   batting + baserunning runs above average per PA (park- and schedule-adjusted
            linear weights; the batting part of every system's WAR, but not the WAR itself)
  pitchers  FIP-type runs saved per batter faced (strikeouts, walks, HBP, homers only), and
            runs-allowed-type: (league runs per out x outs - runs scored while he pitched) / BF
  fielders  his new team's ball-in-play results with him on the field vs off: mean over
            balls in play of (run-expectancy change minus that season's mean for the batted-
            ball type), off minus on, so positive = fewer runs with him out there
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
HERE = ROOT / "poc" / "value-discovery" / "agents" / "deadline-ledger"
sys.path.insert(0, str(HERE))
from analyze import K, COLS, FLD, RES, SCR, TEST, WARDATA, NBOOT, bbref_stints, ci  # noqa: E402

MIN_PA, MIN_BF, MIN_FO = 150, 150, 300
FPOS = ["f3", "f4", "f5", "f6", "f7", "f8", "f9"]


def two_stint_movers(pg: pd.DataFrame) -> pd.DataFrame:
	d = pg.groupby(["season", "player", "team"]).date.agg(["min", "max"]).reset_index().sort_values(["season", "player", "min"])
	n = d.groupby(["season", "player"]).team.transform("size")
	d = d[n == 2]
	first = d.groupby(["season", "player"]).head(1).rename(columns={"team": "t1", "min": "s1", "max": "e1"})
	second = d.groupby(["season", "player"]).tail(1).rename(columns={"team": "t2", "min": "s2", "max": "e2"})
	m = first.merge(second, on=["season", "player"])
	return m[m.e1 < m.s2]


def bip_onoff(seasons: list[int], since: dict | None = None) -> pd.DataFrame:
	"""Per (season, team, player): BIP count and summed residual with him on the field, and
	the team totals, for balls in play (optionally only from date `since[season]` on)."""
	out = []
	for s in seasons:
		e = pd.read_parquet(WARDATA / "events" / f"{s}.parquet", columns=["gid", "pitteam", "bip", "bbt", "dre"] + FPOS)
		e = e[e.bip == 1].copy()
		e["res"] = e.dre - e.groupby("bbt").dre.transform("mean")
		if since is not None:
			e = e[pd.to_datetime(e.gid.str[3:11], format="%Y%m%d") >= since[s]]
		tot = e.groupby("pitteam").res.agg(["size", "sum"]).rename(columns={"size": "n_tot", "sum": "s_tot"})
		long = e.melt(id_vars=["pitteam", "res"], value_vars=FPOS, value_name="player").dropna(subset=["player"])
		on = long.groupby(["pitteam", "player"]).res.agg(["size", "sum"]).rename(columns={"size": "n_on", "sum": "s_on"}).reset_index()
		on = on.join(tot, on="pitteam")
		on["season"] = s
		out.append(on.rename(columns={"pitteam": "team"}))
	d = pd.concat(out, ignore_index=True)
	d["onoff"] = (d.s_tot - d.s_on) / (d.n_tot - d.n_on).clip(1) - d.s_on / d.n_on.clip(1)
	return d


def rate_table(f: pd.DataFrame) -> pd.DataFrame:
	"""Rates and outcomes from a build table (one row per player in the unit given)."""
	r = pd.DataFrame(index=f.index)
	for n, (cp, cq) in COLS.items():
		kp, kq = K[n]
		r[f"pos_{n}"] = f[cp] / (f.pa + kp)
		r[f"pit_{n}"] = f[cq] / (f.outs + kq)
		r[f"fld_{n}"] = f[FLD[n]] / f.fld_outs.clip(1)
	r["y_bat"] = (f.bat_lw_raa + f.br_raa) / f.pa.clip(1)
	r["y_fip"] = f.fip_def_raa / f.bf.clip(1)
	r["y_ra"] = (f.lg_rpo * f.outs - f.runs) / f.bf.clip(1)
	for c in ("pa", "outs", "bf", "fld_outs"):
		r[c] = f[c]
	return r


def boot_corr(x: np.ndarray, y: np.ndarray, idx: np.ndarray) -> np.ndarray:
	xs, ys = x[idx], y[idx]
	xm, ym = xs - xs.mean(1, keepdims=True), ys - ys.mean(1, keepdims=True)
	return (xm * ym).sum(1) / np.sqrt((xm ** 2).sum(1) * (ym ** 2).sum(1))


def main() -> None:
	pg = pd.read_parquet(SCR / "pg.parquet")
	full = pd.read_parquet(SCR / "full.parquet")
	stay = pd.read_parquet(SCR / "stay.parquet")
	oe = pd.read_parquet(SCR / "oddeven.parquet")
	lg_rpo = (full.groupby("season").runs.sum() / full.groupby("season").outs.sum())
	for t in (full, stay, oe):
		t["lg_rpo"] = t.season.map(lg_rpo)
	bbr = bbref_stints()
	seasons = sorted(full.season.unique())

	mv = two_stint_movers(pg)
	fi = full.set_index(["season", "team", "player"])
	a = rate_table(fi.reindex(pd.MultiIndex.from_frame(mv[["season", "t1", "player"]])).reset_index(drop=True))
	b = rate_table(fi.reindex(pd.MultiIndex.from_frame(mv[["season", "t2", "player"]])).reset_index(drop=True))
	# rWAR stint-1 rows: player's row for team t1 with the lowest stint id
	bb1 = bbr.sort_values("stint_ID").drop_duplicates(["season", "player", "team"]).set_index(["season", "player", "team"])
	key = pd.MultiIndex.from_arrays([mv.season, mv.player, mv.t1])
	rr = bb1.reindex(key).reset_index(drop=True)
	kp, kq = K["rwar"]
	a["pos_rwar"] = rr.war_pos / (rr.pa + kp)
	a["pit_rwar"] = rr.war_pit / (rr.outs + kq)
	a["fld_rwar"] = rr.rfield / (rr.inn * 3).clip(1)
	a["rwar_ok"] = rr.war_pos.notna()

	# fielding on/off at the new team (movers, whole season) and after the split (stayers)
	oo = bip_onoff(seasons).set_index(["season", "team", "player"])
	mo = oo.reindex(pd.MultiIndex.from_frame(mv[["season", "t2", "player"]])).reset_index(drop=True)
	b["y_fld"], b["n_on"] = mo.onoff, mo.n_on

	# stayers
	pre, post = stay[stay.side == "pre"], stay[stay.side == "post"]
	nteam = pg.groupby(["season", "player"]).team.nunique()
	single = nteam[nteam == 1].index
	pre = pre.set_index(["season", "player"]); post = post.set_index(["season", "player"])
	# a few ids appear on two teams through fielding-only rows: keep players with one row each side
	pre, post = pre[~pre.index.duplicated(keep=False)], post[~post.index.duplicated(keep=False)]
	idx = pre.index.intersection(post.index).intersection(single)
	sa, sb = rate_table(pre.loc[idx].reset_index()), rate_table(post.loc[idx].reset_index())
	Dm = stay.groupby("season").Dm.first()
	oo2 = bip_onoff(seasons, since=Dm.to_dict()).set_index(["season", "team", "player"])
	tm = post.loc[idx].team.to_numpy()
	so = oo2.reindex(pd.MultiIndex.from_arrays([idx.get_level_values(0), tm, idx.get_level_values(1)])).reset_index(drop=True)
	sb["y_fld"], sb["n_on"] = so.onoff.to_numpy(), so.n_on.to_numpy()
	ms, ss = mv.season.to_numpy(), idx.get_level_values(0).to_numpy()

	rows = []
	rng = np.random.default_rng(2026)
	specs = [("hitters", "pos", "y_bat", lambda r1, r2: (r1.pa >= MIN_PA) & (r2.pa >= MIN_PA) & (r1.outs < 30) & (r2.outs < 30)),
		("pitchers, FIP-type outcome", "pit", "y_fip", lambda r1, r2: (r1.bf >= MIN_BF) & (r2.bf >= MIN_BF)),
		("pitchers, runs-allowed-type outcome", "pit", "y_ra", lambda r1, r2: (r1.bf >= MIN_BF) & (r2.bf >= MIN_BF)),
		("fielders, team BIP on/off", "fld", "y_fld", lambda r1, r2: (r1.fld_outs >= MIN_FO) & (r2.fld_outs >= MIN_FO) & (r2.n_on >= 300))]
	for era, em_m, em_s in (("all seasons", np.ones(len(mv), bool), np.ones(len(ss), bool)), ("test 2015-2025", np.isin(ms, TEST), np.isin(ss, TEST))):
		for lab, kind, y, sel in specs:
			mm = (sel(a, b) & a.rwar_ok & em_m).to_numpy().copy()
			sm = (sel(sa, sb) & em_s).to_numpy().copy()
			if kind == "fld":
				mm &= b.y_fld.notna().to_numpy()
				sm &= sb.y_fld.notna().to_numpy()
			sysn = ["ours", "fgd", "brd", "rwar"] if kind != "pos" else ["ours", "fgd", "rwar"]
			ym, ys = b[y].to_numpy()[mm], sb[y].to_numpy()[sm]
			im = rng.integers(0, mm.sum(), (NBOOT, mm.sum()))
			is_ = rng.integers(0, sm.sum(), (NBOOT, sm.sum()))
			bm = {}
			for n in sysn:
				xm = a[f"{kind}_{n}"].to_numpy()[mm]
				bm[n] = boot_corr(xm, ym, im)
				row = {"era": era, "group": lab, "system": n if not (kind == "pos" and n == "fgd") else "fgd=brd (designs share batting)", "n_movers": int(mm.sum()),
					"rho_move": round(float(np.corrcoef(xm, ym)[0, 1]), 3), "rho_move_ci": ci(bm[n]),
					"slope_move": round(float(np.polyfit(xm, ym, 1)[0]), 3)}
				if n != "rwar":
					xs = sa[f"{kind}_{n}"].to_numpy()[sm]
					bs = boot_corr(xs, ys, is_)
					row.update({"n_stayers": int(sm.sum()), "rho_stay": round(float(np.corrcoef(xs, ys)[0, 1]), 3), "rho_stay_ci": ci(bs),
						"contamination_stay_minus_move": round(row["rho_move"] * -1 + float(np.corrcoef(xs, ys)[0, 1]), 3), "contamination_ci": ci(bs - bm[n])})
				row["minus_ours_rho_move"] = round(row["rho_move"] - float(np.corrcoef(a["%s_ours" % kind].to_numpy()[mm], ym)[0, 1]), 3)
				row["minus_ours_ci"] = ci(bm[n] - bm["ours"])
				rows.append(row)
	tab = pd.DataFrame(rows)
	tab.to_csv(RES / "q1_carryover.csv", index=False)
	pd.set_option("display.width", 250); pd.set_option("display.max_columns", 30)
	print(tab.to_string())

	# ---------------- reliability of each rate and outcome
	rel = []
	o0, o1 = (rate_table(oe[oe.par == p].drop(columns="lg_rpo").groupby(["season", "player"]).sum(numeric_only=True).assign(lg_rpo=lambda z: z.index.get_level_values(0).map(lg_rpo))) for p in (0, 1))
	ix = o0.index.intersection(o1.index)
	o0, o1 = o0.loc[ix], o1.loc[ix]
	fy = rate_table(full.groupby(["season", "player"]).sum(numeric_only=True).assign(lg_rpo=lambda z: z.index.get_level_values(0).map(lg_rpo)))
	nxt = fy.copy(); nxt.index = pd.MultiIndex.from_arrays([fy.index.get_level_values(0) - 1, fy.index.get_level_values(1)])
	jy = fy.index.intersection(nxt.index)
	for lab, col, gate, gy in [("hitters", c, lambda r: (r.pa >= 150) & (r.outs < 30), lambda r: (r.pa >= 300) & (r.outs < 30)) for c in ("pos_ours", "pos_fgd", "y_bat")] + \
			[("pitchers", c, lambda r: r.bf >= 150, lambda r: r.bf >= 300) for c in ("pit_ours", "pit_fgd", "pit_brd", "y_fip", "y_ra")] + \
			[("fielders", c, lambda r: r.fld_outs >= 600, lambda r: r.fld_outs >= 1200) for c in ("fld_ours", "fld_fgd")]:
		m = (gate(o0) & gate(o1)).to_numpy()
		r = corr(o0[col].to_numpy()[m], o1[col].to_numpy()[m])
		m2 = (gy(fy.loc[jy]) & gy(nxt.loc[jy])).to_numpy()
		r2 = corr(fy.loc[jy, col].to_numpy()[m2], nxt.loc[jy, col].to_numpy()[m2])
		rel.append({"group": lab, "rate": col, "odd_even_r": round(r, 3), "spearman_brown": round(2 * r / (1 + r), 3), "n_odd_even": int(m.sum()), "year_to_year_r": round(r2, 3), "n_y2y": int(m2.sum())})
	# rWAR year to year (season sums of its stints)
	bs = bbr.dropna(subset=["player"]).groupby(["season", "player"])[["pa", "war_pos", "outs", "war_pit"]].sum()
	bn = bs.copy(); bn.index = pd.MultiIndex.from_arrays([bs.index.get_level_values(0) - 1, bs.index.get_level_values(1)])
	j = bs.index.intersection(bn.index)
	for lab, num, den, mn in (("hitters", "war_pos", "pa", 300), ("pitchers", "war_pit", "outs", 200)):
		x, z = bs.loc[j], bn.loc[j]
		m = ((x[den] >= mn) & (z[den] >= mn)).to_numpy()
		rel.append({"group": lab, "rate": f"rwar ({num}/{den})", "odd_even_r": None, "spearman_brown": None, "n_odd_even": 0,
			"year_to_year_r": round(corr((x[num] / x[den]).to_numpy()[m], (z[num] / z[den]).to_numpy()[m]), 3), "n_y2y": int(m.sum())})
	rel = pd.DataFrame(rel)
	rel.to_csv(RES / "q1_reliability.csv", index=False)
	print(rel.to_string())
	# fielding on/off reliability: odd vs even seasons is not available per game; report the
	# share of variance of on/off explained by sampling (rough): sd of on/off among stayers
	# with >=1000 BIP on, vs binomial-like noise from the per-BIP residual sd
	(RES / "q1_meta.json").write_text(json.dumps({"two_stint_movers_total": int(len(mv)), "min_pa": MIN_PA, "min_bf": MIN_BF, "min_fielding_outs": MIN_FO,
		"rwar_stint1_matched_share": round(float(a.rwar_ok.mean()), 3)}, indent="\t") + "\n")


def corr(x, y):
	return float(np.corrcoef(x, y)[0, 1])


if __name__ == "__main__":
	main()
