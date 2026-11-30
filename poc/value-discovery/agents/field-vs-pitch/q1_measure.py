"""field-vs-pitch, question 1: is our fielding spread too narrow, and does the Statcast fielder rule widen it?

For 2023-2025 it builds v2.1 twice: the Retrosheet rule (what the 2025 demo used: fielders get phi = 0.465
of the ball-in-play result beyond type, by a location-free rating) and the Statcast rule (fielders get the
measured fielder play in full, park part removed; framing on in 2024-25). Then:

  1. Spread of fielding runs among regulars, both rules (runs a season; our own numbers).
  2. Against Savant's fielding runs prevented (OAA in runs; a tracking measure with fielder start
     positions, independent of our ball-alone model): correlation, slope of ours on Savant's, SD ratio.
     Also 2016-2022 under the Retrosheet rule, and the phi that would give slope 1 there.
  3. Chat-only: the 2025 FanGraphs top-22 hitters' Def lined up with ours (fielding + positional, both
     rules), written to the scratchpad, never to git. Only aggregates (r, SD, mean gap) reach results/.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/field-vs-pitch/q1_measure.py
Writes results/q1_measure.json and scratch/players_sc.parquet (player-season components, both rules, 2015-2025).
"""
from __future__ import annotations

import json
import pathlib
import sys
import unicodedata

import numpy as np
import pandas as pd

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fvp  # noqa: E402

PAD = pathlib.Path("/tmp/claude-0/-home-user/c9f7cab8-aa85-5e71-88d9-4c73b573c418/scratchpad/v22demo")


def savant_frp(years: range) -> pd.DataFrame:
	reg = fvp.register()
	back = pd.Series(reg.index, index=reg.key_mlbam.astype(int).to_numpy())
	out = []
	for y in years:
		f = fvp.WARDATA / "savant" / f"oaa_{y}.csv"
		x = pd.read_csv(f, encoding="utf-8-sig")
		x = x.groupby("player_id")[["fielding_runs_prevented", "outs_above_average"]].sum().reset_index()
		x["season"] = y
		x["player"] = x.player_id.map(back)
		out.append(x.dropna(subset=["player"]))
	return pd.concat(out, ignore_index=True)


def norm(s: str) -> str:
	s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().replace(" jr.", "").replace(".", "")
	return " ".join(s.split())


def main() -> None:
	seasons = list(range(2015, 2026))
	R = fvp.rows(seasons)
	by = ("season", "team", "player")
	tr = fvp.v21.build21(R, fvp.cfg(False), by=by, parts=True)
	ts = fvp.v21.build21(R, fvp.cfg(True), by=by, parts=True)
	info = {}
	a = tr.groupby(["season", "team"]).war.sum()
	b = ts.groupby(["season", "team"]).war.sum()
	info["team totals: Statcast rule minus Retrosheet rule, largest abs (wins)"] = float((a - b).abs().max())
	cols = ["war", "off", "fld", "posadj", "pit", "pa", "bf", "fld_outs", "f_range", "f_cat", "f_mdp", "f_mof", "f_merr", "f_mpot", "p_give", "p_own"]
	P = tr.groupby(["season", "player"])[cols].sum().join(ts.groupby(["season", "player"])[cols].sum(), rsuffix="_sc")
	# main position by fielding outs
	mp = fvp.v2.main_pos(R)
	P = P.join(mp.idxmax(axis=1).rename("pos"), how="left")
	P.to_parquet(fvp.SCR / "players_sc.parquet")
	# ---- 1. spread among regulars, 2023-25
	sp = {}
	for lab, m in (("non-catchers, 2,500+ fielding outs", (P.pos.between(3, 9)) & (P.fld_outs >= 2500)), ("catchers, 2,000+ fielding outs", (P.pos == 2) & (P.fld_outs >= 2000)),
		("shortstops and centre fielders, 2,500+", P.pos.isin([6, 8]) & (P.fld_outs >= 2500))):
		x = P[m & (P.index.get_level_values("season") >= 2023)]
		sp[lab] = {"n": int(len(x)),
			"Retrosheet rule: SD fielding (runs)": round(float(x.fld.std()), 2), "Statcast rule: SD fielding (runs)": round(float(x.fld_sc.std()), 2),
			"Retrosheet rule: SD ball-in-play piece": round(float(x.f_range.std()), 2), "Statcast rule: SD ball-in-play piece": round(float(x.f_range_sc.std()), 2),
			"SD of the mirror pieces (same under both rules)": round(float((x.f_mdp + x.f_mof + x.f_merr + x.f_mpot).std()), 2),
			"Retrosheet rule: SD fielding + positional": round(float((x.fld + x.posadj).std()), 2), "Statcast rule: SD fielding + positional": round(float((x.fld_sc + x.posadj_sc).std()), 2),
			"corr of fielding between the rules": round(fvp.corr(x.fld.to_numpy(), x.fld_sc.to_numpy()), 3)}
	info["1. spread among regulars, 2023-2025 player-seasons"] = sp
	# ---- 2. against Savant fielding runs prevented
	frp = savant_frp(range(2016, 2026)).set_index(["season", "player"])
	J = P.join(frp, how="inner")
	J = J[J.pos.between(3, 9) & (J.fld_outs >= 1500)]
	sv = {}
	for lab, lo, hi in (("2023-2025", 2023, 2025), ("2016-2022 (Retrosheet rule only)", 2016, 2022)):
		x = J[(J.index.get_level_values("season") >= lo) & (J.index.get_level_values("season") <= hi) & (J.index.get_level_values("season") != 2020)]
		f = x.fielding_runs_prevented.to_numpy()
		d = {"n": int(len(x)), "SD Savant runs prevented": round(float(f.std()), 2)}
		for rule, col in (("Retrosheet rule", "f_range"), ("Statcast rule", "f_range_sc"), ("Retrosheet rule, all fielding", "fld"), ("Statcast rule, all fielding", "fld_sc")):
			if lo < 2023 and "Statcast" in rule:
				continue
			o = x[col].to_numpy()
			sl = float(np.cov(o, f)[0, 1] / f.var(ddof=1))
			ci = fvp.boot_ci(lambda i: float(np.cov(o[i], f[i])[0, 1] / f[i].var(ddof=1)), len(o))
			d[rule] = {"SD ours": round(float(o.std()), 2), "corr": round(fvp.corr(o, f), 3), "slope of ours on Savant's (runs per run)": [round(sl, 3), round(ci[0], 3), round(ci[1], 3)]}
			if col == "f_range":
				d[rule]["phi that would give slope 1 (phi 0.465 / slope; a scale, not attribution)"] = round(R.phi0 / sl, 2)
		sv[lab] = d
	info["2. ball-in-play fielding vs Savant fielding runs prevented (non-catchers, 1,500+ outs)"] = sv
	# ---- 3. FanGraphs 2025 top-22 hitters (chat-only per-player table)
	f = PAD / "fg_2025_hitters_top22.csv"
	if f.exists():
		fg = pd.read_csv(f)
		reg = fvp.register()
		x = P.loc[2025].copy()
		x["nk"] = (reg.name_first + " " + reg.name_last).reindex(x.index).map(norm)
		fg["nk"] = fg.name.map(norm)
		m = fg.merge(x.reset_index(), on="nk", how="left")
		m = m.dropna(subset=["player"])
		m["our_def_ret"] = m.fld + m.posadj
		m["our_def_sc"] = m.fld_sc + m.posadj_sc
		m["fg_fld_minus_our_pos"] = m.Def - m.posadj
		out = m[["name", "pos", "fld", "fld_sc", "posadj", "our_def_ret", "our_def_sc", "Def", "fg_fld_minus_our_pos"]].round(1)
		out.to_csv(PAD / "fvp_def_vs_fg_2025.csv", index=False)
		ag = {"n matched": int(len(m))}
		for c in ("our_def_ret", "our_def_sc"):
			ag[c] = {"corr with FG Def": round(fvp.corr(m[c].to_numpy(), m.Def.to_numpy()), 3), "SD ours": round(float(m[c].std()), 2), "SD FG Def": round(float(m.Def.std()), 2), "mean ours minus FG": round(float((m[c] - m.Def).mean()), 2)}
		for c in ("fld", "fld_sc"):
			ag[c + " vs (FG Def minus our positional)"] = {"corr": round(fvp.corr(m[c].to_numpy(), m.fg_fld_minus_our_pos.to_numpy()), 3), "SD ours": round(float(m[c].std()), 2), "SD FG side": round(float(m.fg_fld_minus_our_pos.std()), 2)}
		info["3. FanGraphs 2025 top-22 hitters, aggregates only (per-player table in the scratchpad)"] = ag
	fvp.RES.mkdir(exist_ok=True)
	(fvp.RES / "q1_measure.json").write_text(json.dumps(info, indent="\t") + "\n")
	print(json.dumps(info, indent=1))


if __name__ == "__main__":
	main()
