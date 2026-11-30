"""Conservation: every run of team value goes to exactly one player, once.

The owner's rule (2026-11-30): no double dipping. A team of great fielders cannot have
its pitchers credited through runs allowed for the same saved runs.

This script is the check. It FAILS (assert) if any of these identities drifts beyond
1e-6 runs for any team-season:

  I1  batter credit + runner credit            = the team's offensive RE24, play by play
  I2  pitcher credit + catcher credit + pot    = the team's defensive RE24
  I3  fielders' share + pitchers' share of pot = the team's pot (PHI splits it, never copies it)
  I4  the same for the sequencing-neutral version's ball-in-play residual
  I5  league-wide, offence gained = defence lost (errors, steals, wild pitches included);
      tolerance 5 runs per league-season of about 22,000, for a few malformed source rows

and if the full ledger (I6: credited runs above average vs the team's real run
differential) leaves a residual whose spread exceeds a stated tolerance.

It then prints the ledger: how far each version's credited team total sits from the
team's real run differential, and which step the residual comes from. It also audits the
two published designs for the same thing.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

import sources
from assemble import RES, Baselines, build, load_phi, team_table

TOL = 1e-6
LEDGER_SD_TOLERANCE = 12.0  # runs per team-season; the context version's residual against real run differential


def main() -> None:
	b = Baselines()
	phi = load_phi()
	key = ["season", "team"]
	bat = b.bat.groupby(key)[["bat_exp", "br", "re_bat", "re_run", "bat_ctx_raa", "br_raa"]].sum()
	pit = b.pit.groupby(key)[["pit_nonbip", "pit_bipexp", "pit_np", "pot", "re_def", "ctx_base_raa", "pot_raa", "bipres_lw_raa", "lw_def_raa", "fip_def_raa"]].sum()
	cat = b.fld.groupby(key)[["cat_np", "cat_raa", "tz_adj", "pos_adj"]].sum()
	ps = build(b)
	t = ps.groupby(key)[["off_ctx", "fld_ctx", "pit_ctx", "posadj", "off_lw", "fld_seq", "pit_seq", "fld_full", "pit_ra", "pit_fip", "cat_raa"]].sum()

	i1 = (bat.bat_exp + bat.br) - (bat.re_bat + bat.re_run)
	i2 = (pit.pit_nonbip + pit.pit_bipexp + pit.pit_np + pit.pot + cat.cat_np) - pit.re_def
	i3 = (t.fld_ctx - t.cat_raa) + t.pit_ctx - (pit.ctx_base_raa + pit.pot_raa)
	i4 = (t.fld_seq - t.cat_raa) + t.pit_seq - pit.lw_def_raa
	lg = (bat.re_bat + bat.re_run).groupby("season").sum() + pit.re_def.groupby("season").sum()
	checks = {"I1 batter + runners = offensive RE24": i1, "I2 pitcher + catcher + pot = defensive RE24": i2, "I3 fielders + pitchers = pot (context version)": i3, "I4 fielders + pitchers = ball-in-play residual (sequencing-neutral)": i4, "I5 league offence + defence = 0": lg}
	out = {"identities: largest absolute drift, runs": {}}
	for name, v in checks.items():
		worst = float(v.abs().max())
		out["identities: largest absolute drift, runs"][name] = worst
		# I5 is allowed a few runs per league-season: Retrosheet has a handful of rows per year
		# recorded with three outs already made (2019 has three), which carry a run-expectancy
		# change but no batter or runner to give it to. Everything else must be exact.
		assert worst < (5.0 if name.startswith("I5") else TOL), f"conservation broken: {name}: {worst}"
	share = ((t.fld_ctx - t.cat_raa) / pit.pot_raa.replace(0, np.nan)).dropna()
	out["fielders' share of each team's pot (should equal PHI everywhere)"] = {"phi": phi, "min": round(float(share.min()), 6), "max": round(float(share.max()), 6)}
	assert abs(share.min() - phi) < 1e-4 and abs(share.max() - phi) < 1e-4

	# ---- the ledger against real run differential
	tt = team_table(b).set_index(key)
	rd = (tt.rs - tt.ra).reindex(t.index)
	re24 = (bat.re_bat + bat.re_run + pit.re_def)
	credited = {
		"context (RE24)": t.off_ctx + t.fld_ctx + t.pit_ctx + t.posadj,
		"sequencing-neutral": t.off_lw + t.fld_seq + t.pit_seq + t.posadj,
		"rWAR design replica": t.off_lw + t.fld_full + t.pit_ra + t.posadj,
		"fWAR design replica": t.off_lw + t.fld_full + t.pit_fip + t.posadj,
	}
	sd = lambda s: round(float(s.std()), 1)
	out["ledger: credited runs above average minus real run differential, per team-season"] = {k: {"mean": round(float((v - rd).mean()), 2), "sd": sd(v - rd), "max_abs": round(float((v - rd).abs().max()), 1)} for k, v in credited.items()}
	ctx = credited["context (RE24)"]
	out["where the context version's residual comes from (sd of each step, runs)"] = {
		"real runs -> RE24 (half innings a team did not need to bat, walk-offs)": sd(re24 - rd),
		"RE24 -> above-average baselines and park (per plate appearance, by batter type)": sd((ctx - t.posadj) - re24),
		"positional and league adjustment (sums to zero per league, not per team)": sd(t.posadj),
		"total": sd(ctx - rd),
	}
	assert (ctx - rd).std() < LEDGER_SD_TOLERANCE, "ledger residual of the context version exceeds tolerance"
	out["what each other version leaves out or adds, relative to the context version (sd, runs per team-season)"] = {
		"sequencing-neutral: leaves out the order events came in (deliberately)": sd(credited["sequencing-neutral"] - ctx),
		"fWAR design: leaves out sequencing AND drops the gap between ball-in-play results and the fielding rating": sd(credited["fWAR design replica"] - ctx),
		"fWAR design: the dropped ball-in-play gap alone (team pot residual minus team fielding rating)": sd(pit.bipres_lw_raa - cat.tz_adj),
		"rWAR design: runs for pitchers, linear weights for batters (offensive sequencing dropped, defensive kept)": sd(credited["rWAR design replica"] - ctx),
	}
	# Double dipping inside the rWAR design replica: fielders get T, pitchers get runs - T, same T: none.
	dd = (t.fld_full - t.cat_raa) + t.pit_ra - (pit.ctx_base_raa + pit.pot_raa)
	out["rWAR design replica: fielding credited to fielders minus fielding removed from pitchers, max abs (runs)"] = float(dd.abs().max())

	# ---- the real rWAR: does the team defence removed from pitchers equal what its fielders were given?
	r = sources.rwar()
	fld_given = r.groupby(key).runs_field.sum()
	removed = r.groupby(key).def_runs.sum()
	both = pd.DataFrame({"given": fld_given, "removed": removed}).dropna()
	both = both[both.index.get_level_values("season").isin(range(2003, 2026)) & (both.index.get_level_values("season") != 2020)]
	gap = both.given - both.removed
	out["published rWAR, 2003-2025: fielding runs given to a team's fielders minus defence runs removed from its pitchers"] = {
		"team_seasons": int(len(both)), "mean": round(float(gap.mean()), 2), "sd": sd(gap), "mean_abs": round(float(gap.abs().mean()), 1), "share over 10 runs": round(float((gap.abs() > 10).mean()), 3),
		"corr given vs removed": round(float(np.corrcoef(both.given, both.removed)[0, 1]), 3), "sd given": sd(both.given), "sd removed": sd(both.removed)}
	(RES / "k1_conservation.json").write_text(json.dumps(out, indent="\t") + "\n")
	print(json.dumps(out, indent=1))


if __name__ == "__main__":
	main()
