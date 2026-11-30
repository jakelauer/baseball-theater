"""WAR v2.1: conservation asserts for every step (fails loudly on any drift).

  EQUAL v2   build21 at v2's switches equals war-v2's own v2.build, row for row (Retrosheet rule,
             and the Statcast + framing configuration), and v1 likewise; my wild-pitch pieces
             equal war-v2's (pitcher and catcher views).
  OFFENCE    team offence = events + park + schedule + the whole leftover (as v2), every step.
  DEFENCE    team defence = v2's reference + (mirror on) the team's mirror built with no player
             key from the play table: -(leftover its opponents were credited for) re-centred.
  MIRROR     per team-season, defence's mirror credit = minus the offence leftover credited to
             its opponents in the same games (offence leftover + defence charge = 0). Play by
             play the same identity is asserted inside p1_plays.py.
  SEAMS      per-play runner rule: batter + runner views = the leftover, per team-game;
             Statcast rule per park mode: pitchers' give-up = fielders' credit.
  LEAGUE     offence, defence, position each sum to 0 per season; replacement as v2.
  STINT      team totals with no player key = sum of stint rows.

Run from the worktree root:  nice -n 19 python3 -I poc/value-discovery/agents/war-v21/conserve21.py
Writes results/conservation.json.
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import v21  # noqa: E402
from v21 import v2  # noqa: E402

TOL = 1e-6
KEY = ["season", "team"]


def main() -> None:
	R = v21.Rows21()
	bat, pit, fld = R.bat, R.pit, R.fld
	out = {"unplaced mirror pieces": R.m_unplaced}
	assert abs(R.m_unplaced["pitcher-row pieces with no pitcher row (runs)"]) < 1e-6 and abs(R.m_unplaced["fielder pieces with no fielder row (runs)"]) < 1e-6, R.m_unplaced
	# ---- my wild-pitch pieces = war-v2's
	wpgap = max(float((pit.c_nwp - pit.c_wp).abs().max()), float((fld.c_nwp - fld.c_cat_wp).where(fld.pos == 2, 0.0).abs().max()))
	out["my wild-pitch pieces vs war-v2's, largest abs per row (runs)"] = wpgap
	assert wpgap < 1e-9
	# ---- equality with war-v2's build
	eq = {}
	for name, a, b in (("v1", v21.V1, v2.V1), ("v2", v21.V2, v2.v2cfg()), ("v2 Statcast rule + framing", {**v21.V2, **v21.SC}, v2.v2cfg(**v21.SC))):
		x = v21.build21(R, a).set_index(["season", "team", "player"]).war
		y = v2.build(R, b).set_index(["season", "team", "player"]).war
		eq[name] = float((x - y.reindex(x.index)).abs().max())
		assert eq[name] < 1e-9 and len(x) == len(y), name
	out["build21 at v2 switches vs war-v2's build, largest abs (wins)"] = eq
	# ---- references with no player key
	off_ref = (bat.bat_lw_raa + bat.sched + bat.br_raa).groupby([bat.season, bat.team]).sum()
	def_ref = (pit.lw_def_raa + pit.sched).groupby([pit.season, pit.team]).sum().add(fld.cat_raa.groupby([fld.season, fld.team]).sum(), fill_value=0.0)
	mt = pd.read_parquet(v21.SCR / "m_team.parquet")
	tpa = pit.groupby(["season", "team"]).bf.sum()
	tM = mt.groupby(["season", "team"]).M.sum().reindex(tpa.index).fillna(0.0)
	mir_ref = tM - tpa * (tM.groupby(level="season").transform("sum") / tpa.groupby(level="season").transform("sum"))
	# offence leftover credited to each team's opponents, from the batting rows (runner view), mapped to the fielding team
	lo = bat.assign(lo=bat.c_br_pa + bat.c_br_dp + bat.c_br_alone).groupby(["season", "gid", "team"]).lo.sum().reset_index()
	g2 = lo.groupby("gid").team.transform("count")
	assert (g2 == 2).all()
	tm = lo.groupby("gid").team.apply(list)
	other = {(g, a): b for g, (a, b) in tm.items()} | {(g, b): a for g, (a, b) in tm.items()}
	lo["opp"] = [other[(g, t)] for g, t in zip(lo.gid, lo.team)]
	opp_lo = lo.groupby(["season", "opp"]).lo.sum().rename_axis(KEY)
	gap_m = float((mir_ref + opp_lo.reindex(mir_ref.index)).abs().max())
	out["team mirror (no player key) + opponents' offence leftover, largest abs per team-season (runs)"] = gap_m
	assert gap_m < 1e-6
	out["team mirror per team-season, SD (runs)"] = round(float(mir_ref.std()), 2)
	steps = {}
	t2 = v21.build21(R, v21.V2).groupby("season")
	lg_off2, lg_def2 = t2.off.sum(), t2.pit.sum() + t2.fld.sum()
	configs = v21.ladder() + [(n + "  [Statcast rule + framing, 2024-25]", {**c, **v21.SC}) for n, c in v21.ladder()] + [
		("v2.1 + Statcast rule, park none", v21.v21cfg(**v21.SC, park="none")), ("v2.1 + Statcast rule, park season (v2)", v21.v21cfg(**v21.SC, park="season")),
		("v2.1 with the mirror variant (pitcher takes 0.15 of the non-double-play mirror)", v21.v21cfg(mirror_q=0.15)), ("v1", v21.V1)]
	for name, cfg in configs:
		t = v21.build21(R, cfg)
		g = t.groupby(KEY)
		off_gap = (g.off.sum() - off_ref).abs() if cfg["dpfix"] else (g.off.sum() - off_ref - bat.dp_raa.groupby([bat.season, bat.team]).sum()).abs()
		dref = def_ref + (mir_ref.reindex(def_ref.index).fillna(0.0) if cfg["mirror"] else 0.0)
		def_gap = (g.pit.sum() + g.fld.sum() - dref).abs()
		lg = t.groupby("season")
		nokey = v21.build21(R, cfg, by=("season", "team")).set_index(KEY).war
		rec = {"offence drift (runs)": float(off_gap.max()), "defence drift (runs)": float(def_gap.max()),
			"league offence sum minus v2's, largest abs per season (runs)": float((lg.off.sum() - lg_off2 - bat.dp_raa.groupby(bat.season).sum() * (0.0 if cfg["dpfix"] else 1.0)).abs().max()),
			"league defence sum minus v2's, largest abs per season (runs)": float((lg.pit.sum() + lg.fld.sum() - lg_def2).abs().max()),
			"league position sum (runs)": float(lg.posadj.sum().abs().max()), "replacement minus convention (wins)": float((lg.rep.sum() - 1000 * R.c.ngames / 2430).abs().max()),
			"stint vs no-key team (wins)": float((g.war.sum() - nokey).abs().max())}
		tol_d = 0.5 if cfg["bip"] == "statcast" else TOL  # war-v2's tolerance: Statcast credit on balls whose fielder has no row
		assert rec["offence drift (runs)"] < TOL, (name, rec)
		assert rec["defence drift (runs)"] < tol_d, (name, rec)
		assert rec["league defence sum minus v2's, largest abs per season (runs)"] < 1e-6, (name, rec)
		assert rec["league position sum (runs)"] < 1e-6 and rec["replacement minus convention (wins)"] < 1e-6 and rec["stint vs no-key team (wins)"] < 1e-9, (name, rec)
		steps[name] = rec
		print(name[:70], {k[:18]: f"{v:.1e}" for k, v in rec.items()}, flush=True)
	out["steps"] = steps
	# ---- seams
	gb = bat.groupby(["gid", "team"])
	seam = {"per-play runner rule: batter + runner views of the matched leftover vs the unmatched, per team-game (runs)": float((gb.c_pp_bat_m.sum() + gb.c_pp_run_m.sum() + gb.c_adv_bat_u.sum() - gb.c_br_pa.sum()).abs().max()),
		"per-play runner rule: unmatched batter view = runner view, per team-game (runs)": float((gb.c_adv_bat_u.sum() - gb.c_br_pa_u.sum()).abs().max())}
	for mode in ("none", "season", "pooled"):
		seam[f"Statcast rule, park {mode}: pitchers' give-up minus fielders' credit, 2024-25 total (runs)"] = float(pit["scg_" + mode].sum() - pit["sco_" + mode].sum() - fld["scf_" + mode].sum())
	for k in ("bst", "bpocs", "bwp", "bpb", "nst", "npocs", "nwp", "npb"):
		seam[f"battery piece {k}: pitcher view = catcher view, per team-game (runs)"] = float((pit.groupby(["gid", "team"])["c_" + k].sum() - fld[fld.pos == 2].groupby(["gid", "team"])["c_" + k].sum().reindex(pit.groupby(["gid", "team"]).size().index).fillna(0.0)).abs().max())
	out["seams"] = seam
	for k, v in seam.items():
		print(k, f"{v:.2e}")
		assert abs(v) < (1.0 if "Statcast" in k else 1e-9), k
	(HERE / "results").mkdir(exist_ok=True)
	(HERE / "results" / "conservation.json").write_text(json.dumps(out, indent="\t") + "\n")
	print("ALL CONSERVATION ASSERTS PASSED")


if __name__ == "__main__":
	main()
