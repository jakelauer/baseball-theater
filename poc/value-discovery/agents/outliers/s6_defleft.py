"""Outliers step 6: the defensive mirror of the play leftovers.

v2 credits each batted-ball play's leftover (its run value beyond the usual value of that event in
that base-out state: double plays turned or not, extra bases taken or held, outs on the bases) to the
batting side (batter and runners; SPEC.md). The fielding side's total is events allowed at linear
weight + park + schedule + steals / wild pitches / passed balls: it gets NO mirror of those leftovers.
So a team-game's offence credit and its opponent's defence credit do not cancel, and a defence that
turns many double plays or holds runners is credited with nothing for it. The outlier study (Minnesota's
recurring negative gap E; the remainder's r 0.47 with double plays induced) pointed here.

Test (team level, full seasons, per stint): D_left = minus the opponents' leftovers in this team's
games (runs; positive = good defence), in wins at v2's rate. Add it to v2's team total, re-centred per
league-season so league totals do not change, and score against N2x, N0, N2 and actual wins on
2015-2025 (nothing fitted). Also: its own repeatability, and which leftover pieces carry it.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/outliers/s6_defleft.py
Writes results/defleft.json
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(AG / "target-principles"))
import ladder as tp  # noqa: E402

SCR, RES = HERE / "scratch", HERE / "results"
V2S = AG / "war-v2" / "scratch"
KEY = ["season", "team"]
RNG = np.random.default_rng(20261130)
S = 0.45  # v2 runner share of the advancement leftover
PIECES = {"dp": ["c_dp_bat"], "adv": ["c_adv_bat", "c_br_pa"], "alone": ["c_br_alone"], "nonpa": ["c_br_np"]}


def rmse(x):
	return float(np.sqrt(np.mean(np.square(x))))


def boot_r(a, b, nb=1000):
	ok = np.isfinite(a) & np.isfinite(b)
	a, b = a[ok], b[ok]
	bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (RNG.integers(0, len(a), len(a)) for _ in range(nb))]
	return [round(float(np.corrcoef(a, b)[0, 1]), 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def paired(ea, eb, nb=2000):
	d = rmse(ea) - rmse(eb)
	bs = [rmse(ea[i]) - rmse(eb[i]) for i in (RNG.integers(0, len(ea), len(ea)) for _ in range(nb))]
	return [round(d, 3), round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]


def main() -> None:
	cols = ["season", "gid", "team", "lg"] + sorted({c for v in PIECES.values() for c in v})
	rb = pd.read_parquet(V2S / "rows_bat.parquet", columns=cols)
	gm = pd.read_parquet(V2S / "games.parquet", columns=["gid", "hometeam", "visteam"])
	tgw = rb.groupby(["season", "gid", "team"])[[c for v in PIECES.values() for c in v]].sum().reset_index()
	tgw = tgw.merge(gm, on="gid")
	tgw["opp"] = np.where(tgw.team == tgw.hometeam, tgw.visteam, tgw.hometeam)
	# the leftover as v2 books it on the batting side (runner share S on the advancement piece's runner part)
	tgw["dp"] = tgw.c_dp_bat
	tgw["adv"] = (1 - S) * tgw.c_adv_bat + S * tgw.c_br_pa
	tgw["alone"] = tgw.c_br_alone
	tgw["nonpa"] = tgw.c_br_np
	# defence side: minus what the opponents' offences got in games against this team
	dl = tgw.groupby(["season", "opp"])[["dp", "adv", "alone", "nonpa"]].sum().mul(-1)
	dl.index.names = KEY
	ol = tgw.groupby(KEY)[["dp", "adv", "alone", "nonpa"]].sum()
	m = pd.read_parquet(SCR / "merged_nl.parquet").set_index(KEY)
	cc = pd.read_parquet(V2S / "season_consts.parquet").set_index("season")
	conv = m.index.get_level_values(0).map(1.0 / (cc.rpw + cc.r_hi * cc.b_struct)).to_numpy()
	lgmap = rb.drop_duplicates(KEY).set_index(KEY).lg
	for k in ("dp", "adv", "alone", "nonpa"):
		v = dl[k].reindex(m.index).to_numpy() * conv * 162 / m.g.to_numpy()
		m["D_" + k] = v
		m["O_" + k] = ol[k].reindex(m.index).to_numpy() * conv * 162 / m.g.to_numpy()
	m["lg"] = lgmap.reindex(m.index).to_numpy()
	# re-centre per league-season (each league's defence leftovers are not exactly zero: interleague)
	for k in ("dp", "adv"):
		m["D_" + k] = m["D_" + k] - m.groupby(["season", "lg"])["D_" + k].transform("mean")
	m["D_bip"] = m.D_dp + m.D_adv  # the batted-ball leftovers only (non-PA running is already mirrored via steals / WP)
	m = m.reset_index()
	mm = m[m.season != 2020].reset_index(drop=True)
	test = (mm.season >= 2015).to_numpy()
	tg = pd.read_parquet(AG / "target-principles" / "scratch" / "team_game.parquet")
	T = tp.targets(tg, tp.League(tg), KEY)[["N0", "N2", "N2x", "real"]].reset_index()
	mm = mm.drop(columns=[c for c in ("N0", "N2") if c in mm]).merge(T[KEY + ["N0", "N2"]], on=KEY)
	js = {"SD (wins/162, ex 2020)": {k: round(float(mm[k].std()), 3) for k in ("D_dp", "D_adv", "D_bip", "O_dp", "O_adv")},
		"corr with gapE [r, lo, hi]": {k: boot_r(mm[k].to_numpy(), mm.gapE.to_numpy()) for k in ("D_dp", "D_adv", "D_bip", "O_dp", "O_adv")},
		"corr with the step-5 remainder [r, lo, hi]": {k: boot_r(mm[k].to_numpy(), mm.resid_6.to_numpy()) for k in ("D_dp", "D_adv", "D_bip")}}
	# year-to-year repeatability of the defensive leftover (is it a team skill?)
	n = mm[KEY + ["D_dp", "D_adv", "D_bip"]].copy()
	n["season"] -= 1
	z = mm[KEY + ["D_dp", "D_adv", "D_bip"]].merge(n, on=KEY, suffixes=("", "_n"))
	z = z[z.season != 2019]
	js["year-to-year r [r, lo, hi]"] = {k: boot_r(z[k].to_numpy(), z[k + "_n"].to_numpy()) for k in ("D_dp", "D_adv", "D_bip")}
	# scoring: v2 vs v2 + defensive mirror (no fitted constant), each target, 2015-2025 and 1998-2014
	sc = {}
	for lab, msk in (("2015-2025 ex 2020", test), ("1998-2014", ~test)):
		r = {}
		for add in ("D_dp", "D_bip"):
			p2 = mm.pred.to_numpy() + mm[add].to_numpy()
			for t in ("N2x", "N0", "N2", "real"):
				y = mm[t].to_numpy()
				r[f"+{add} vs {t}: RMSE v2, RMSE new, paired diff [d, lo, hi]"] = [round(rmse((mm.pred.to_numpy() - y)[msk]), 3), round(rmse((p2 - y)[msk]), 3), paired((p2 - y)[msk], (mm.pred.to_numpy() - y)[msk])]
		sc[lab] = r
	js["team accounting with the defensive mirror added (negative diff = closer)"] = sc
	# remainder repeatability after adding the mirror
	e = mm.gapE - mm.D_bip
	z2 = mm[KEY].copy()
	z2["e"] = e
	n2 = z2.copy()
	n2["season"] -= 1
	zz = z2.merge(n2, on=KEY, suffixes=("", "_n"))
	zz = zz[zz.season != 2019]
	js["gapE after the mirror: SD, year-to-year r, franchise share"] = [round(float(e.std()), 3), boot_r(zz.e.to_numpy(), zz.e_n.to_numpy()), round(float(z2.groupby("team").e.transform("mean").var() / z2.e.var()), 3)]
	L = pd.read_csv(RES / "lists.csv")
	t2 = {}
	for lst in ("gapE_top", "gapE_bottom"):
		k = L[L.list == lst][KEY].merge(mm, on=KEY)
		t2[lst] = {"mean gapE": round(float(k.gapE.mean()), 2), "mean D_bip": round(float(k.D_bip.mean()), 2), "share explained": round(float(k.D_bip.mean() / k.gapE.mean()), 2),
			"teams [gapE, D_dp, D_adv]": {f"{int(r.season)} {r.team}": [round(r.gapE, 1), round(r.D_dp, 1), round(r.D_adv, 1)] for _, r in k.iterrows()}}
	js["gapE outliers and the mirror"] = t2
	fr = mm.groupby("team")[["gapE", "D_bip"]].mean()
	js["franchise means [gapE, D_bip]: MIN, NYA, CHN, PIT, BAL, COL"] = {t: [round(float(fr.gapE[t]), 2), round(float(fr.D_bip[t]), 2)] for t in ("MIN", "NYA", "CHN", "PIT", "BAL", "COL")}
	mm.to_parquet(SCR / "merged_dl.parquet")
	(RES / "defleft.json").write_text(json.dumps(js, indent="\t") + "\n")
	print(json.dumps(js, indent=1))


if __name__ == "__main__":
	main()
