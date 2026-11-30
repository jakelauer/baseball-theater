"""residual-team step 4: screen every candidate against every residual layer.

Run from the agent folder or the worktree root:  nice -n 19 python3 poc/value-discovery/agents/residual-team/screen.py
Writes results/screen.csv (all pairs) and results/screen_survivors.csv.

Partial correlation of layer with candidate, controlling season x league means and team quality
(predicted wins - 81). Fit era 1998-2014 (510 team-seasons), confirm 2015-2025 without 2020 (300).
A pair "survives" only if |r| in the fit era clears a Bonferroni bar for the whole screen
AND the confirm era has the same sign with p < 0.05 (two-sided). Counts are printed.
"Arithmetic" candidates are built from the same wins/runs the layer is (one-run record, blowouts,
dispersion, home/road gap, HR-with-men-on): they describe the layer, they do not explain it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

import lib

LAY = ["R2", "L1", "L2o", "L2d", "Lctx", "R1x", "R10", "G_off", "G_def", "C_shape"]
ARITH = {"one_run_excess", "xinn_excess", "blowout_excess", "one_run_share", "blowout_share", "rs_disp", "ra_disp", "rs_ra_corr", "home_road_gap", "hr_on_share", "hr_on_share_pit",
	"k_risp_minus", "k_risp_minus_pit", "d_hi_pg", "hr_run_share", "hr_run_share_pit"}
SKIP = {"season", "team"}


def main() -> None:
	d = lib.load()
	d = d[d.ok].reset_index(drop=True)
	feat = [c for c in pd.read_parquet(lib.SCR / "feat.parquet").columns if c not in SKIP] + ["pen_saved", "pen_k", "adj_o", "adj_d", "env", "o_obp", "o_slg", "d_obp", "d_slg", "o_babip", "d_babip", "risp_share"]
	grp = d.season.astype(str) + "_" + d.al.astype(int).astype(str)
	dm = lambda col: (d[col] - d[col].groupby(grp).transform("mean")).to_numpy(dtype=float)
	q = dm("q")
	fit, conf = lib.fit_mask(d), lib.confirm_mask(d)
	rows = []
	for f in feat:
		x = dm(f)
		for layer in LAY:
			y = dm(layer)
			r = {}
			for era, m in (("fit", fit), ("confirm", conf)):
				ok = m & np.isfinite(x) & np.isfinite(y)
				r[era] = lib.pcorr(y[ok], x[ok], q[ok][:, None])
				r["n_" + era] = int(ok.sum())
			rows.append({"layer": layer, "candidate": f, "arithmetic": f in ARITH, "r_fit": r["fit"], "n_fit": r["n_fit"], "r_confirm": r["confirm"], "n_confirm": r["n_confirm"]})
	t = pd.DataFrame(rows)
	ntest = len(t)
	pv = lambda r, n: 2 * stats.t.sf(np.abs(r) * np.sqrt((n - 3) / (1 - r ** 2)), n - 3)
	t["p_fit"] = pv(t.r_fit, t.n_fit)
	t["p_confirm"] = pv(t.r_confirm, t.n_confirm)
	t["survives"] = (t.p_fit < 0.05 / ntest) & (t.p_confirm < 0.05) & (np.sign(t.r_fit) == np.sign(t.r_confirm))
	lib.RES.mkdir(exist_ok=True)
	t.round(4).to_csv(lib.RES / "screen.csv", index=False)
	s = t[t.survives].sort_values(["layer", "arithmetic", "p_fit"])
	s.round(4).to_csv(lib.RES / "screen_survivors.csv", index=False)
	print(f"{len(feat)} candidates x {len(LAY)} layers = {ntest} pairs; fit-era bar p < {0.05 / ntest:.1e}; passed fit {int((t.p_fit < 0.05 / ntest).sum())}; survived confirm {len(s)}")
	print("expected by chance in confirm among fit-passers at p<.05 same sign: %.1f" % (0.025 * (t.p_fit < 0.05 / ntest).sum()))
	print(s[["layer", "candidate", "arithmetic", "r_fit", "r_confirm"]].round(3).to_string(index=False))
	# the named candidates the assignment lists that did NOT survive, strongest fit-era |r| per layer for the record
	print("\nnamed nulls (fit, confirm):")
	for layer in ("R2", "L1", "R1x"):
		for f in ("pen_align_wins", "pen_saved", "war_hhi", "n_players", "bench_pa_share", "platoon_share", "ph_share", "top2_obp_gap", "lineup_conc", "miles_pg", "tzshift_pg", "offday_share", "dh_share", "day_share", "temp_home", "roof", "altitude", "interleague_share", "b2b_share", "top5_start_share", "sp_outs_pg", "rp_share", "gb_pit", "sb_att", "continuity"):
			r = t[(t.layer == layer) & (t.candidate == f)].iloc[0]
			print(f"  {layer:4s} {f:20s} {r.r_fit:+.3f} {r.r_confirm:+.3f}{'  *' if r.survives else ''}")


if __name__ == "__main__":
	main()
