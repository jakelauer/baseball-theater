"""Stint audit, part 1: is every team total in poc/war built from the games a player played
for that team?

Run from the worktree root:  python3 -I poc/value-discovery/agents/stint-audit/stint_checks.py

Reads the prior study's code (imported, not edited) and its read-only data. Writes only
aggregate numbers to results/stint_checks.json in this folder (no per-player or per-team
rWAR/fWAR values).

Checks
  C1  Our per-game credit tables: every row's team is one of the two teams in that game;
      how many player-games list a player for two teams in one game.
  C2  Our player_season table: one row per (season, team, player) stint; how many
      multi-team player-seasons and how much WAR they hold.
  C3  Independent recomputation: build() with by=[season, team] (no player key at all, so
      every number comes straight from per-game credit restricted to that team's games)
      against the sum over players of the stint rows, for every WAR column the tests use.
  C4  Counterfactual size: if season totals had been booked to one team (most-PA/outs team,
      or the last team), how far would team totals move? (Shows what the rule protects.)
  C5  Published rWAR (bbref daily files): per-stint rows; team codes that fail to map to a
      Retrosheet team for that season (WAR silently dropped from team sums).
  C6  Second-hand fWAR (JEFFBAGWELL): has stints? sched scaling per stint; stints whose
      rWAR partner is missing (fWAR position value then falls back to the two-site average).
"""
from __future__ import annotations

import json
import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[4]
WAR = ROOT / "poc" / "war"
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
OUT = pathlib.Path(__file__).resolve().parent / "results"
sys.path.insert(0, str(WAR))

import assemble  # noqa: E402
import sources  # noqa: E402

assemble.DATA = WARDATA
sources.DATA = WARDATA

COLS = ["war_seq", "war_pos_seq", "war_pit_seq", "war_ctx", "war_fip", "war_ra", "war_lev", "war_t50", "war_t100", "war_pos_lw", "war_pit_fip", "war_pit_ra",
	"war_pos_ctx", "war_pit_ctx", "rep_pos", "rep_pit", "posadj", "off_lw", "fld_seq", "pit_seq", "pa", "outs"]


def main() -> None:
	out: dict = {}
	b = assemble.Baselines()
	g = b.g.set_index("gid")

	# ---- C1
	c1 = {}
	for name, t in (("bat", b.bat), ("pit", b.pit), ("fld", b.fld)):
		h, v = t.gid.map(g.hometeam), t.gid.map(g.visteam)
		bad = ~((t.team == h) | (t.team == v))
		two = t.groupby(["gid", "player"]).team.nunique()
		c1[name] = {"rows": int(len(t)), "rows_whose_team_is_not_in_the_game": int(bad.sum()), "player_games_with_two_teams_in_one_game": int((two > 1).sum())}
	out["C1 per-game credit rows carry the team of that game"] = c1

	# ---- C2
	ps = assemble.build(b)
	key_dup = int(ps.duplicated(["season", "team", "player"]).sum())
	nteam = ps.groupby(["season", "player"]).team.transform("nunique")
	multi = ps[nteam > 1]
	out["C2 player_season rows are stints"] = {
		"rows": int(len(ps)), "duplicate (season, team, player) keys": key_dup,
		"multi-team player-seasons": int(multi.groupby(["season", "player"]).ngroups),
		"stint rows belonging to them": int(len(multi)),
		"sum of |war_seq| in those stints, wins (1998-2025)": round(float(multi.war_seq.abs().sum()), 1),
		"team-seasons containing at least one such stint": int(multi.groupby(["season", "team"]).ngroups),
		"team-seasons total": int(ps.groupby(["season", "team"]).ngroups),
	}

	# ---- C3: team-level build, no player key
	tb = assemble.build(b, by=["season", "team"]).set_index(["season", "team"])
	sp = ps.groupby(["season", "team"])[COLS].sum()
	c3 = {}
	for c in COLS:
		d = (sp[c] - tb[c].reindex(sp.index)).abs()
		c3[c] = float(d.max())
	out["C3 largest |sum over stint rows - team-level recomputation|, per team-season (wins, or PA/outs)"] = c3
	# The only nonlinear pieces are war_lev (reliever leverage multiplier) and the per-player
	# pot slack; flag which columns are exactly additive.
	# ---- C3b: same check restricted to deadline movers' rows: recompute their per-team
	# contribution from per-game rows directly for the additive offence/pitching pieces.
	movers = multi[["season", "team", "player"]]
	bm = b.bat.merge(movers, on=["season", "team", "player"])
	pm = b.pit.merge(movers, on=["season", "team", "player"])
	pg = pd.DataFrame({"pa": bm.groupby(["season", "team", "player"]).pa.sum(), "off": (bm.bat_lw_raa + bm.dp_raa + bm.br_raa).groupby([bm.season, bm.team, bm.player]).sum()})
	pp = pd.DataFrame({"outs": pm.groupby(["season", "team", "player"]).outs.sum(), "pit": pm.groupby(["season", "team", "player"]).lw_def_raa.sum()})
	m = multi.set_index(["season", "team", "player"])
	out["C3b deadline movers: stint row vs per-game rows of that team only"] = {
		"stints checked": int(len(m)),
		"max |PA diff|": float((m.pa - pg.pa.reindex(m.index).fillna(0)).abs().max()),
		"max |outs diff|": float((m.outs - pp.outs.reindex(m.index).fillna(0)).abs().max()),
		"max |offence runs diff|": float((m.off_lw - pg.off.reindex(m.index).fillna(0)).abs().max()),
		"max |pitching lw_def_raa diff|": float((m.lw_def_raa - pp.pit.reindex(m.index).fillna(0)).abs().max()),
	}

	# ---- C4: counterfactual violation size
	ps["pt"] = ps.pa + ps.outs
	season_tot = ps.groupby(["season", "player"])[["war_seq"]].sum()
	most = ps.sort_values("pt").groupby(["season", "player"]).team.last()
	last_game = pd.concat([b.bat[["season", "player", "team", "gid"]], b.pit[["season", "player", "team", "gid"]]])
	last_game = last_game.merge(b.g[["gid", "date", "number"]], on="gid").sort_values(["date", "number", "gid"])
	last = last_game.groupby(["season", "player"]).team.last()
	c4 = {}
	tw = ps.groupby(["season", "team"]).war_seq.sum()
	for label, assign in (("season total to most-playing-time team", most), ("season total to last team", last)):
		x = season_tot.join(assign.rename("t"), how="inner").reset_index()
		alt = x.groupby(["season", "t"]).war_seq.sum()
		alt.index.names = ["season", "team"]
		diff = (alt.reindex(tw.index).fillna(0) - tw)
		rpw = pd.Series(diff.index.get_level_values("season").map(b.rpw).to_numpy(), index=diff.index)
		runs = diff * rpw / assemble.load_kappa()
		hel = diff.index.get_level_values("season").isin([y for y in range(2015, 2026) if y != 2020])
		c4[label] = {"team-seasons moved by >0.05 wins": int((diff.abs() > 0.05).sum()), "sd of team-total change, wins": round(float(diff.std()), 3),
			"sd, runs": round(float(runs.std()), 2), "max |change|, wins": round(float(diff.abs().max()), 2), "sd 2015-2025 ex 2020, wins": round(float(diff[hel].std()), 3)}
	out["C4 counterfactual: what booking whole seasons to one team would have done (ours, war_seq)"] = c4

	# ---- C5: published rWAR
	r = sources.rwar()
	retro = set(zip(b.g.season, b.g.hometeam)) | set(zip(b.g.season, b.g.visteam))
	ok = pd.Series([(s, t) in retro for s, t in zip(r.season, r.team)], index=r.index)
	bad = r[~ok]
	nst = r.groupby(["pid", "season"]).team.transform("nunique")
	rawbat = pd.read_csv(WARDATA / "bbref" / "war_daily_bat.txt", usecols=["year_ID", "team_ID", "lg_ID", "stint_ID"], na_values="NULL", encoding="latin-1", low_memory=False)
	rawbat = rawbat[rawbat.year_ID >= 1998]
	out["C5 published rWAR"] = {
		"raw team_ID values that are season aggregates (TOT/2TM/3TM)": int(rawbat.team_ID.astype(str).str.match(r"^(TOT|\dTM)$").sum()),
		"raw lg_ID values outside AL/NL, 1998+": sorted(rawbat.lg_ID.dropna().unique().tolist()),
		"stint rows (pid, season, team) 1998-2025": int(len(r)), "multi-team player-seasons": int(r[nst > 1].groupby(["pid", "season"]).ngroups),
		"rows whose mapped team is not a Retrosheet team that season": int(len(bad)),
		"unmapped codes": sorted(set(map(str, bad.team))),
		"|WAR| on unmapped rows (wins)": round(float(bad.war_pos.abs().sum() + bad.war_pit.abs().sum()), 2),
		"team-seasons with no rWAR rows at all": int(len(retro - set(zip(r.season, r.team)))),
	}

	# ---- C6: second-hand fWAR
	jb = pd.read_csv(WARDATA / "jeffbagwell" / "jeffbagwell_war_historical_2023.csv", encoding="latin-1", low_memory=False)
	jb = jb[jb.year_ID >= 1998]
	f = sources.fwar()
	okf = pd.Series([(s, t) in retro for s, t in zip(f.season, f.team)], index=f.index)
	nf = f.groupby(["pid", "season"]).team.transform("nunique")
	# sched is the team's schedule length, so x sched/162 turns a per-162 rate back into the stint's own WAR.
	# Check on pitchers: snapshot B-R pitching WAR per stint vs today's per-stint B-R pitching WAR.
	pc = f[f.matched & (f.ipouts >= 30)]
	mv = pc[nf.loc[pc.index] > 1]
	st = pc[nf.loc[pc.index] == 1]
	out["C6 second-hand fWAR (JEFFBAGWELL)"] = {
		"has stint rows (stint_ID column)": "stint_ID" in jb.columns,
		"season-aggregate rows (TOT/2TM)": int(jb.team_ID.astype(str).str.match(r"^(TOT|\dTM)$").sum()),
		"duplicate (player, season, team) rows": int(jb.duplicated(["key_bbref", "year_ID", "team_ID", "stint_ID"]).sum()),
		"sched: distinct values within a player-season with several stints (should equal the teams' schedule length, not stint games)": int(jb[jb.groupby(["key_bbref", "year_ID"]).team_ID.transform("nunique") > 1].sched.lt(150).sum()),
		"stint rows 1998-2023": int(len(f)), "multi-team player-seasons": int(f[nf > 1].groupby(["pid", "season"]).ngroups),
		"rows whose mapped team is not a Retrosheet team": int((~okf).sum()), "unmapped codes": sorted(set(map(str, f.team[~okf]))),
		"stints with no rWAR partner (fWAR position value = two-site average)": int((~f.matched).sum()),
		"|position WAR| on those stints": round(float(f.war_pos[~f.matched].abs().sum()), 2),
		"of which in multi-team player-seasons": int((~f.matched & (nf > 1)).sum()),
		"pitching stint check, snapshot vs today's B-R per stint: rms diff, traded stints": round(float(np.sqrt(((mv.r_pit - mv.br_pit_snapshot) ** 2).mean())), 3),
		"same, non-traded": round(float(np.sqrt(((st.r_pit - st.br_pit_snapshot) ** 2).mean())), 3),
		"n traded / non-traded pitching stints": [int(len(mv)), int(len(st))],
	}
	OUT.mkdir(exist_ok=True)
	(OUT / "stint_checks.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
