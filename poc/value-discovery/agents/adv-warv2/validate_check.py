"""adv-warv2: are war-v2's play-level validations independent of the rules they validate?

1. Starters vs Statcast contact (xwOBA). Pitching credit under the per-play split with the fielders'
   share phi swept from 0 to 1 (my own arithmetic on war-v2's rows). If the correlation with contact
   rises all the way to phi = 1, the check rewards removing ball-in-play outcomes from the pitcher,
   whatever the right share is, and cannot validate 0.465.
2. Fielders vs OAA (2024-25): v1's rating at its 0.465 scale AND unscaled (phi = 1), and the Statcast rule.
   Shows how much of the slope change 0.28 -> 0.73 is the scale.
3. Catchers vs Savant blocking: the wild-pitch piece and the counts inside Savant's
   'blocks above expected' (= expected - actual WP+PB); regressions on own blocking and on
   pitch difficulty for several fixed rules (war-v2's validate.py has this section; its numbers were
   not in its results).

Run from the worktree root: nice -n 19 python3 -I poc/value-discovery/agents/adv-warv2/validate_check.py
"""
from __future__ import annotations

import glob
import json
import pathlib

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
W = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SCR2 = AG / "war-v2" / "scratch"
YEARS = [y for y in range(2016, 2026) if y != 2020]
PK = ["season", "player"]
RNG = np.random.default_rng(11)


def reg() -> pd.Series:
	r = pd.concat([pd.read_csv(f, usecols=["key_mlbam", "key_retro"], dtype={"key_retro": "string"}) for f in sorted(glob.glob(str(W / "register" / "people-*.csv")))])
	r = r.dropna()
	return r.drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro


def ci_r(x, y, n=1000):
	bs = [np.corrcoef(x[i], y[i])[0, 1] for i in (RNG.integers(0, len(x), len(x)) for _ in range(n))]
	return [round(float(np.corrcoef(x, y)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	rg = reg()
	out = {}
	# ---- 1
	pit = pd.read_parquet(SCR2 / "rows_pit.parquet", columns=["season", "player", "sp_outs", "lw_def_raa", "sched", "bipres_lw_raa", "c_wp", "bip", "team"])
	pit = pit[pit.season.isin(YEARS)]
	ps = pit.groupby(PK)[["sp_outs", "lw_def_raa", "sched", "bipres_lw_raa", "c_wp"]].sum()
	xs = []
	for y in YEARS:
		s = pd.read_csv(W / "savant" / f"xstats_pitcher_{y}.csv", encoding="utf-8-sig")
		xs.append(pd.DataFrame({"season": y, "player": s.player_id.astype(int).map(rg), "pa": s.pa, "woba": s.woba, "xwoba": s.est_woba}))
	x = pd.concat(xs)
	nx = len(x)
	x = x.dropna().drop_duplicates(PK).set_index(PK)
	lg = (x.xwoba * x.pa).groupby("season").sum() / x.pa.groupby("season").sum()
	x["contact"] = -(x.xwoba - x.index.get_level_values("season").map(lg).to_numpy()) * x.pa
	x["beyond"] = -(x.woba - x.xwoba) * x.pa
	m = ps.join(x, how="inner")
	m = m[m.sp_outs >= 300]
	sweep = {}
	for phi in (0.0, 0.25, 0.465, 0.6, 0.75, 1.0):
		c = (m.lw_def_raa + m.sched - phi * m.bipres_lw_raa - 0.5 * m.c_wp).to_numpy()
		sweep[str(phi)] = {"r with contact": round(float(np.corrcoef(c, m.contact)[0, 1]), 4), "slope on beyond-contact (runs/run, wOBA scale 1.2)": round(float(np.polyfit(m.beyond / 1.2, c, 1)[0]), 3)}
	out["1 starters vs xwOBA contact, per-play phi sweep"] = {"xstats rows / with retro id": [nx, int(len(x))], "starter-seasons": int(len(m)), "sweep": sweep}
	# ---- 2
	fld = pd.read_parquet(SCR2 / "rows_fld.parquet", columns=["season", "gid", "team", "player", "pos", "outs", "tz_adj", "bip_on_range"])
	fld = fld[fld.season.isin([2024, 2025])]
	pt = pit[pit.season.isin([2024, 2025])].groupby(["season", "team"]).bipres_lw_raa.sum()
	ft = fld.groupby(["season", "team"])[["tz_adj", "bip_on_range"]].sum()
	kf = pd.MultiIndex.from_arrays([fld.season, fld.team])
	fld["slack"] = kf.map(pt - ft.tz_adj).to_numpy() * fld.bip_on_range / kf.map(ft.bip_on_range).to_numpy()
	sc = pd.concat([pd.read_parquet(SCR2 / f"sc_fld_{y}.parquet").assign(season=y) for y in (2024, 2025)])
	sc = sc[sc.pos > 1].groupby(PK).sc_fld.sum()
	f = fld[fld.pos >= 3].groupby(PK).agg(full=("tz_adj", "sum"), slack=("slack", "sum"), outs=("outs", "sum"))
	f["v1"] = 0.465 * (f.full + f.slack.fillna(0))
	f["v1_unscaled"] = f.full + f.slack.fillna(0)
	f = f.join(sc)
	o = pd.concat([pd.read_csv(W / "savant" / f"oaa_{y}.csv", encoding="utf-8-sig").assign(season=y) for y in (2024, 2025)])
	o["player"] = o.player_id.map(rg)
	oaa = o.dropna(subset=["player"]).groupby(PK).fielding_runs_prevented.sum()
	g = f.join(oaa, how="inner")
	g = g[g.outs >= 2000]
	z = g.fielding_runs_prevented.to_numpy()
	out["2 fielders vs OAA runs, 2024-25, 2000+ outs at 3-9"] = {"n": int(len(g)), **{k: {"r": ci_r(g[k].to_numpy(), z), "slope": round(float(np.polyfit(z, g[k].to_numpy(), 1)[0]), 3)} for k in ("v1", "v1_unscaled", "sc_fld")}}
	# ---- 3
	files = sorted(glob.glob(str(AG / "play-validate-run" / "scratch" / "savant" / "blocking_*.csv")))
	bl = []
	for fpath in files:
		y = int(pathlib.Path(fpath).stem.split("_")[1])
		if y in YEARS:
			s = pd.read_csv(fpath, encoding="utf-8-sig")
			bl.append(pd.DataFrame({"season": y, "player": s.player_id.map(rg), "pitches": pd.to_numeric(s.pitches, errors="coerce"), "x": pd.to_numeric(s.x_pbwp, errors="coerce"), "n": pd.to_numeric(s.n_pbwp, errors="coerce")}))
	bl = pd.concat(bl).dropna().drop_duplicates(PK).set_index(PK)
	bl = bl[bl.pitches >= 1500]
	ev = []
	for y in sorted(set(bl.index.get_level_values("season"))):
		d = pd.read_parquet(W / "events" / f"{y}.parquet", columns=["pa", "wp", "pb", "sb2", "sb3", "sbh", "cs2", "cs3", "csh", "di", "dre", "f2"])
		ispa = (d.pa == 1).to_numpy()
		steal = ((d[["sb2", "sb3", "sbh", "cs2", "cs3", "csh", "di"]].sum(axis=1)) > 0).to_numpy() & ~ispa
		pb = (d.pb > 0).to_numpy() & ~ispa & ~steal
		wp = (d.wp > 0).to_numpy() & ~ispa & ~steal & ~pb
		e = pd.DataFrame({"season": y, "player": d.f2, "pbv": np.where(pb, -d.dre, 0.0), "wpv": np.where(wp, -d.dre, 0.0), "npb": pb.astype(int), "nwp": wp.astype(int), "pa": ispa.astype(int)}).groupby(PK).sum()
		for col in ("pbv", "wpv"):
			e[col] -= e.pa * e[col].sum() / e.pa.sum()
		ev.append(e)
	e = pd.concat(ev).join(bl, how="inner")
	rate = e.x.groupby("season").transform("sum") / e.pitches.groupby("season").transform("sum")
	own = 0.26 * (e.x - e.n)  # Savant blocks above expected, in runs (0.26 runs per event, war-v2's constant)
	dif = -0.26 * (e.x - rate * e.pitches)
	rules = {"PB only (v1)": e.pbv, "PB + 0.5 WP (v2)": e.pbv + 0.5 * e.wpv, "0.15 x (PB+WP) (battery-running per-pitch share)": 0.15 * (e.pbv + e.wpv), "PB+WP all": e.pbv + e.wpv}
	tab = {"catcher-seasons": int(len(e)), "events counted by Retrosheet vs Savant n_pbwp: corr, ratio": [round(float(np.corrcoef(e.npb + e.nwp, e.n)[0, 1]), 3), round(float((e.npb + e.nwp).sum() / e.n.sum()), 3)]}
	for k, v in rules.items():
		v = v.to_numpy()
		co = np.linalg.lstsq(np.column_stack([own, dif, np.ones(len(v))]), v, rcond=None)[0]
		tab[k] = {"r with own blocking": round(float(np.corrcoef(v, own)[0, 1]), 3), "coef on own blocking": round(float(co[0]), 3), "coef on pitch difficulty (ideal 0)": round(float(co[1]), 3),
			"RMS gap to own blocking runs": round(float(np.sqrt(np.mean((v - own) ** 2))), 2)}
	# the mechanical part: Savant 'above expected' contains the actual count; correlate the WP piece with -actual alone
	tab["WP piece vs minus the actual WP+PB count alone (no Savant model)"] = round(float(np.corrcoef(e.wpv, -e.n)[0, 1]), 3)
	tab["WP piece vs own blocking"] = round(float(np.corrcoef(e.wpv, own)[0, 1]), 3)
	out["3 catchers vs Savant blocking"] = tab
	(HERE / "results" / "validate_check.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
