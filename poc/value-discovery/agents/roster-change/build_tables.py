"""Stage 1 of the roster-change tests: small tables for the analysis scripts.

Run from the worktree root:  python3 poc/value-discovery/agents/roster-change/build_tables.py

Reuses the prior study's code (poc/war/assemble.py, adjust.py, targets.py) unchanged, pointed
at the read-only data folder, with the park AND schedule adjustments switched on. For three
sets of games (full seasons; each season's games up to the trade deadline, "pre"; the games
after it, "post") it writes to scratch/:

  ps_<set>.parquet   one row per (season, team, player): playing time, every credit component
                     in runs above average, and the prior study's WAR variants in wins
  tg_<set>.parquet   one row per (season, team): games, neutral / raw BaseRuns runs scored and
                     allowed, neutral real runs, and expected wins per 162 from each

Replacement-level credit in the window builds is recomputed from the full-season rate per PA /
per out, because the prior build() assumed every season is cut in the same proportion.
"""
from __future__ import annotations

import pathlib
import sys

import numpy as np
import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[4]
HERE = pathlib.Path(__file__).resolve().parent
WARDATA = pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
SCRATCH = HERE / "scratch"
sys.path.insert(0, str(ROOT / "poc" / "war"))

import assemble  # noqa: E402

assemble.DATA = WARDATA
import targets  # noqa: E402

targets.DATA = WARDATA
import sources  # noqa: E402

sources.DATA = WARDATA
import attribution  # noqa: E402
import adjust  # noqa: E402

for m in (attribution, adjust):
	m.DATA = WARDATA

# Non-waiver trade deadline day (MMDD) by season; default July 31. [memory]
DEADLINE = {2016: 801, 2022: 802, 2023: 801}


def team_targets(b: assemble.Baselines, comp: pd.DataFrame, gids: set[str] | None) -> pd.DataFrame:
	"""Team results in a set of games. Same park and schedule terms as the players' credit (adjust.neutral_targets),
	but keeping runs scored and allowed separately so offence and defence can be tested apart."""
	g = b.g if gids is None else b.g[b.g.gid.isin(gids)]
	c = comp if gids is None else comp[comp.gid.isin(gids)]
	bb = b.bat if gids is None else b.bat[b.bat.gid.isin(gids)]
	pp = b.pit if gids is None else b.pit[b.pit.gid.isin(gids)]
	cols = ["ab", "h", "tb", "hr", "walk", "hbp"]
	off, dfn = c.groupby(["season", "batteam"])[cols].sum(), c.groupby(["season", "pitteam"])[cols].sum()
	h = pd.DataFrame({"season": g.season, "team": g.hometeam, "g": 1, "w": (g.hruns > g.vruns).astype(int), "rs": g.hruns, "ra": g.vruns})
	v = pd.DataFrame({"season": g.season, "team": g.visteam, "g": 1, "w": (g.vruns > g.hruns).astype(int), "rs": g.vruns, "ra": g.hruns})
	t = pd.concat([h, v]).groupby(["season", "team"]).sum()
	rs, ra = targets.baseruns(off).reindex(t.index), targets.baseruns(dfn).reindex(t.index)
	scale = t.rs.groupby("season").transform("sum") / rs.groupby("season").transform("sum")
	t["bsr_rs"], t["bsr_ra"] = rs * scale, ra * scale
	park_b = (bb.pa * bb.season.map(b.lg_rpa) * (bb.pf - 1)).groupby([bb.season, bb.team]).sum().reindex(t.index)
	park_p = (pp.bf * pp.season.map(b.lg_rpa) * (pp.pf - 1)).groupby([pp.season, pp.team]).sum().reindex(t.index)
	sb = bb.groupby(["season", "team"]).sched.sum().reindex(t.index)
	sp = pp.groupby(["season", "team"]).sched.sum().reindex(t.index)
	t["n_rs"], t["n_ra"] = t.bsr_rs - park_b + sb, t.bsr_ra - park_p - sp  # neutral BaseRuns
	t["nreal_rs"], t["nreal_ra"] = t.rs - park_b + sb, t.ra - park_p - sp  # neutral real runs (keeps sequencing; sees baserunning)

	def pat(x: pd.Series, y: pd.Series) -> pd.Series:
		e = ((x + y) / t.g) ** 0.287
		return 162 * x ** e / (x ** e + y ** e)

	t["w_neutral"] = pat(t.n_rs, t.n_ra)
	t["w_raw"] = pat(t.bsr_rs, t.bsr_ra)
	t["w_nreal"] = pat(t.nreal_rs, t.nreal_ra)
	t["w_actual"] = 162 * t.w / t.g
	return t.reset_index()


def main() -> None:
	SCRATCH.mkdir(exist_ok=True)
	b = assemble.Baselines()
	adjust.schedule_terms(b)
	adjust.toggle(b, +1)  # schedule-adjusted credit, as in the carried-forward version
	comp = targets.components(range(1998, 2026))
	g = b.g
	mmdd = (g.date % 10000).to_numpy()
	cut = g.season.map(DEADLINE).fillna(731).to_numpy()
	sets = {"full": None, "pre": set(g.gid[mmdd <= cut]), "post": set(g.gid[mmdd > cut])}
	kappa = assemble.load_kappa()
	full = None
	for name, gids in sets.items():
		ps = assemble.build(b, gids)
		rpw = ps.season.map(b.rpw)
		ps["rpw"] = rpw
		ps["raw_p"] = (assemble.SP_REP * ps.sp_outs + assemble.RP_REP * ps.rp_outs) / 27.0
		if name == "full":
			full = ps
			rate_pos = ps.groupby("season").rep_pos.sum() / ps.groupby("season").pa_np.sum()
			rate_pit = ps.groupby("season").rep_pit.sum() / ps.groupby("season").raw_p.sum()
		else:
			new_pos, new_pit = ps.pa_np * ps.season.map(rate_pos), ps.raw_p * ps.season.map(rate_pit)
			for c in [c for c in ps.columns if c.startswith("war_pos_")]:
				ps[c] += new_pos - ps.rep_pos
			for c in [c for c in ps.columns if c.startswith("war_pit_") and c != "war_pit_lev"]:
				ps[c] += new_pit - ps.rep_pit
			ps["rep_pos"], ps["rep_pit"] = new_pos, new_pit
		# pieces the phi variants are rebuilt from in the analysis (see assemble.build)
		ps["slack_seq"] = ((ps.t_res - ps.t_tz) * ps.bip_on_range / ps.t_bipon.replace(0, np.nan)).fillna(0.0)
		ps["ded_seq"] = ps.bip * (ps.t_res / ps.t_bip.replace(0, np.nan)).fillna(0.0)  # team ball-in-play residual prorated to its pitchers
		ps["ded_tz"] = ps.bip * (ps.t_tz / ps.t_bip.replace(0, np.nan)).fillna(0.0)
		ps["kappa"] = kappa
		ps.to_parquet(SCRATCH / f"ps_{name}.parquet", index=False)
		team_targets(b, comp, gids).to_parquet(SCRATCH / f"tg_{name}.parquet", index=False)
		print(name, len(ps), "rows; war_seq total by season (last 3):", (ps.war_pos_seq + ps.war_pit_seq).groupby(ps.season).sum().round(0).tail(3).to_dict(), flush=True)
	# sanity: the unadjusted full build must reproduce the prior study's table
	adjust.toggle(b, -1)
	chk = assemble.build(b)
	old = pd.read_parquet(WARDATA / "player_season.parquet", columns=["season", "team", "player", "war_seq"])
	m = chk[["season", "team", "player", "war_seq"]].merge(old, on=["season", "team", "player"], suffixes=("", "_old"))
	print("rows", len(chk), len(old), len(m), "max |war_seq - prior study's| =", float((m.war_seq - m.war_seq_old).abs().max()))


if __name__ == "__main__":
	main()
