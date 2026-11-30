"""Stage 7: WAR v2.2 on a feed-built season = v2.1 (Statcast fielder configuration) + W3-full.

v2.2 is v2.1 with leverage-weight's W3-full opponent-quality adjustment (agents/leverage-weight/,
RESULT.md "W3-full"), applied unchanged:
  * per plate appearance, the batter gets -(expected value with this pitcher and these hands - expected
    against an average pitcher) and the pitcher +(expected with this batter - expected against his
    group's average batter): log5 over six event classes at the season's class linear weights, rates
    from each player's OTHER games that season, shrunk with 200 PA (leverage-weight's ledger.py
    `season_ledger`, imported and run on this season's plays);
  * each side is centred per season and scaled by the coefficients fitted on 1998-2014 (batters 0.806,
    pitchers 0.962; leverage-weight results/variants.json, frozen: nothing is refitted on 2026);
  * the schedule term is replaced by its refitted remainder: batters keep 0.296 of it, pitchers 0.024.
v2.2 row value = v2.1 row runs + W3 part - (1 - remainder) x schedule term; WAR = runs x wins per run
+ replacement, exactly as leverage-weight's variants.py prices "W3full".

Conservation asserted: v2.1's own asserts run in p3_grade.py (war-v2.1's conserve21, unchanged);
here the grouped rows must reproduce build21, the W3 parts must sum to zero over the season for each
role, and the change in the league total must equal the schedule term removed (reported in runs).

Writes scratch/run_<label>/v22_players.parquet (per player-season: v2.1, v2.2 and components, our
own numbers only) and results/v22_<label>.json. Run from the worktree root after p1-p3:
  nice -n 19 python3 -I poc/value-discovery/agents/season-2026/p7_v22.py 2026
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
AG = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(AG / "leverage-weight"))
import p3_grade as G  # noqa: E402  (points war-v2.1's library at this run)
import common as C  # noqa: E402  (leverage-weight, unchanged)
import ledger as L  # noqa: E402
import parts  # noqa: E402
from p3_grade import v2, v21  # noqa: E402

KB = ["season", "gid", "team", "player"]


def main() -> None:
	label = sys.argv[1]
	run, season = G.point(label)
	C.EV = run / "events"
	vj = json.loads((AG / "leverage-weight" / "results" / "variants.json").read_text())
	c3b, c3p = vj["W3 coefficients"]["batters"], vj["W3 coefficients"]["pitchers"]
	rsb, rsp = vj["schedule remainder coefficients after W3-full"]["batters"], vj["schedule remainder coefficients after W3-full"]["pitchers"]
	cfg = v21.v21cfg(**v21.SC)
	R = v21.Rows21()
	chk = parts.check(R, cfg)
	assert chk < 1e-9, chk
	t21 = v21.build21(R, cfg, parts=True)
	B, P, F = parts.rows21(R, cfg)
	lb, lp, _ = L.season_ledger(season)
	n0 = len(B)
	B = B.merge(lb[KB + ["pa", "S_one", "A_one", "A2_one"]], on=KB, how="left", suffixes=("", "_led"))
	assert len(B) == n0 and B.S_one.notna().all() and float((B.pa - B.pa_led).abs().max()) == 0.0
	n0 = len(P)
	P = P.merge(lp[KB + ["bf", "S_one", "A_one", "A2_one"]], on=KB, how="left", suffixes=("", "_led"))
	assert len(P) == n0 and P.S_one.notna().all() and float((P.bf - P.bf_led).abs().max()) == 0.0
	for t, c3, rs in ((B, c3b, rsb), (P, c3p, rsp)):
		t[["S_one", "A_one", "A2_one"]] = t[["S_one", "A_one", "A2_one"]].astype(np.float64)
		mu = t.A_one.sum() / t.S_one.sum()
		t["oq"] = t.A_one - mu * t.S_one  # opponent quality, centred, before the coefficient (runs)
		t["w3"] = c3 * t.oq
		t["sched_out"] = -(1 - rs) * t.sched
		mu2 = t.A2_one.sum() / t.S_one.sum()
		t["w3_noplat"] = c3 * (t.A2_one - mu2 * t.S_one)
		t["raa22"] = t.raa + t.w3 + t.sched_out
	out = {"season": season, "coefficients (frozen, leverage-weight 1998-2014 fit)": {"c3b": c3b, "c3p": c3p, "rsb": rsb, "rsp": rsp},
		"max |rows21 grouped - build21| (wins)": chk}
	w3sum = [float(B.w3.sum()), float(P.w3.sum())]
	assert max(abs(x) for x in w3sum) < 1e-3, w3sum  # float32 ledger sums
	out["W3 part, season total (runs): batters, pitchers"] = [round(x, 9) for x in w3sum]
	s_out = float(B.sched_out.sum() + P.sched_out.sum())
	d_tot = float(B.raa22.sum() + P.raa22.sum() - B.raa.sum() - P.raa.sum())
	assert abs(d_tot - s_out) < 1e-3
	out["league RAA change v2.2 - v2.1 = schedule term removed (runs)"] = round(d_tot, 4)
	out["league RAA total (runs): v2.1, v2.2"] = [round(float(B.raa.sum() + P.raa.sum() + F.raa.sum()), 3), round(float(B.raa22.sum() + P.raa22.sum() + F.raa.sum()), 3)]
	# park runs per row (the prior study's arithmetic: pa x league runs per PA x (pf - 1); taken off batters, added to pitchers)
	tg = pd.read_parquet(run / "team_game.parquet", columns=["gid", "pf"]).drop_duplicates("gid").set_index("gid").pf
	rpa = float(R.c.lg_rpa.loc[season])
	B["park"] = -B.pa * rpa * (B.gid.map(tg).fillna(1.0) - 1)
	P["park"] = P.bf * rpa * (P.gid.map(tg).fillna(1.0) - 1)
	# per player-season table
	K = ["season", "player"]
	war = lambda t, c: (t.conv * t[c] + t.rep)  # noqa: E731
	b = B.assign(w21=war(B, "raa"), w22=war(B, "raa22")).groupby(K).agg(pa=("pa", "sum"), w21_b=("w21", "sum"), w22_b=("w22", "sum"), w3_b=("w3", "sum"), oq_b=("oq", "sum"),
		S_b=("S_one", "sum"), w3np_b=("w3_noplat", "sum"), sched_out_b=("sched_out", "sum"), sched_b=("sched", "sum"), park_b=("park", "sum"))
	p = P.assign(w21=war(P, "raa"), w22=war(P, "raa22")).groupby(K).agg(bf=("bf", "sum"), w21_p=("w21", "sum"), w22_p=("w22", "sum"), w3_p=("w3", "sum"), oq_p=("oq", "sum"),
		S_p=("S_one", "sum"), w3np_p=("w3_noplat", "sum"), sched_out_p=("sched_out", "sum"), sched_p=("sched", "sum"), park_p=("park", "sum"))
	f = F.assign(w=war(F, "raa")).groupby(K).w.sum().rename("w_f")
	comp = t21.groupby(K)[["war", "off", "fld", "posadj", "pit", "outs", "o_bat", "o_dp", "o_advb", "o_run", "f_range", "f_cat", "p_give", "p_own", "p_fr", "rep", "waa"]].sum()
	x = comp.join(b, how="outer").join(p, how="outer").join(f, how="outer").fillna(0.0)
	x["v21"] = x.w21_b + x.w21_p + x.w_f
	x["v22"] = x.w22_b + x.w22_p + x.w_f
	assert float((x.v21 - x.war).abs().max()) < 1e-9
	tm = t21.groupby(K).team.agg(lambda s: "/".join(sorted(set(s))))
	x = x.join(tm)
	nm = pd.read_parquet(run / f"names_{season}.parquet").drop_duplicates("player").set_index("player").name
	x = x.reset_index()
	x["name"] = x.player.map(nm)
	x["conv"] = float(v2.conv(R, cfg, pd.Series([season]))[0])
	x.to_parquet(run / "v22_players.parquet", index=False)
	# team totals equal the player sums (stint rows) for both versions
	tw = pd.concat([(t.conv * t[c] + t.rep).groupby(t.team).sum().rename(v) for t, c, v in ((B, "raa", "b21"), (B, "raa22", "b22"), (P, "raa", "p21"), (P, "raa22", "p22"))], axis=1)
	tw = tw.join((F.conv * F.raa).groupby(F.team).sum().rename("f"))
	tw["v21"], tw["v22"] = tw.b21 + tw.p21 + tw.f, tw.b22 + tw.p22 + tw.f
	assert abs(float(tw.v21.sum() - x.v21.sum())) < 1e-6 and abs(float(tw.v22.sum() - x.v22.sum())) < 1e-6
	out["league WAR: v2.1, v2.2"] = [round(float(x.v21.sum()), 3), round(float(x.v22.sum()), 3)]
	out["team WAR change v2.2 - v2.1 (wins): SD, largest +, largest -"] = [round(float((tw.v22 - tw.v21).std()), 3), round(float((tw.v22 - tw.v21).max()), 3), round(float((tw.v22 - tw.v21).min()), 3)]
	reg_b = x[x.pa >= 502]
	reg_p = x[x.outs >= 450]
	out["player change v2.2 - v2.1 SD (wins): hitters 502+ PA, pitchers 150+ IP"] = [round(float((reg_b.v22 - reg_b.v21).std()), 3), round(float((reg_p.v22 - reg_p.v21).std()), 3)]
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / f"v22_{label}.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
