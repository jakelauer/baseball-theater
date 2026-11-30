"""P1 stage 3: compact markdown tables from results/ (run p1_score.py first).

Run from the worktree root:  python3 poc/value-discovery/agents/test-blocked/p1_report.py
Writes poc/value-discovery/agents/test-blocked/results/p1_summary.md.
"""
from __future__ import annotations

import ast
import json
import pathlib

import pandas as pd

HERE = pathlib.Path("poc/value-discovery/agents/test-blocked")
RES, SCR = HERE / "results", HERE / "scratch"
SCHEMES = ["random", "chrono", "block7", "block14", "block28"]
SYS = ["fg_design", "br_design", "ours_seq", "ours_ctx", "seq_phi0", "seq_phi1"]


def c(v) -> str:
	v = ast.literal_eval(v) if isinstance(v, str) else v
	return f"({v[0]:+.2f}, {v[1]:+.2f})"


def main() -> None:
	out = []
	have = [s for s in SCHEMES if (RES / f"p1_table_{s}.csv").exists()]
	settings = json.loads((RES / "p1_settings.json").read_text())
	# 1. floors, drift, churn, baseline
	out.append("## Floors, baseline, churn (2015-2025 ex 2020, 300 team-seasons)\n")
	out.append("| scheme | replicates | churn PA | churn outs | noise floor (random) | own floor | drift | team-only baseline | slope b |")
	out.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
	for s in have:
		t = pd.read_csv(RES / f"p1_table_{s}.csv")
		b = t[(t.seasons == "all") & (t.system == "team-only baseline")].iloc[0]
		fl = t[(t.seasons == "all") & (t.system == "ours_seq")].iloc[0].floor_random
		st = settings[s]
		out.append(f"| {s} | {st['team_season_rows_test'] // 300 // 2} | {st['churn_pa_mean_test']:.3f} | {st['churn_outs_mean_test']:.3f} | {fl:.2f} | {b.own_floor:.2f} | {b.drift:.2f} | {b.rmse:.2f} | {st['baseline_slope_b']:.3f} |")
	# 2. systems per scheme
	for s in have:
		t = pd.read_csv(RES / f"p1_table_{s}.csv")
		a = t[t.seasons == "all"]
		out.append(f"\n## {s}: errors, wins per 162 (all test seasons)\n")
		out.append("| system | RMSE | vs FG design | vs BR design | vs team-only | headroom | misattribution |")
		out.append("| --- | --- | --- | --- | --- | --- | --- |")
		for _, r in a.iterrows():
			if r.system == "team-only baseline":
				out.append(f"| team-only baseline | {r.rmse:.2f} | | | | 0 | |")
				continue
			fg = "" if pd.isna(r.get("minus_fg_design")) else f"{r.minus_fg_design:+.2f} {c(r.minus_fg_design_ci)}"
			br = "" if pd.isna(r.get("minus_br_design")) else f"{r.minus_br_design:+.2f} {c(r.minus_br_design_ci)}"
			tb = f"{r['minus_team-only baseline']:+.2f} {c(r['minus_team-only baseline_ci'])}"
			hr = ast.literal_eval(r.headroom_ci)
			out.append(f"| {r.system} | {r.rmse:.2f} | {fg} | {br} | {tb} | {r.headroom:.2f} ({hr[0]:.2f}, {hr[1]:.2f}) | {r.misattribution:.2f} |")
	# 3. dev vs lockbox for the headline pairs
	out.append("\n## Dev (2015-19) vs lockbox (2021-25): ours_seq minus each design, and attribution part\n")
	out.append("| scheme | seasons | ours - FG | ours - BR | ours - its team-pooled | FG - its team-pooled | BR - its team-pooled |")
	out.append("| --- | --- | --- | --- | --- | --- | --- |")
	for s in have:
		t = pd.read_csv(RES / f"p1_table_{s}.csv")
		for per in ("all", "dev", "lockbox"):
			a = t[t.seasons == per].set_index("system")
			o = a.loc["ours_seq"]
			pooled = lambda n: a.loc[n].rmse - a.loc[f"{n} | team-pooled (f=1)"].rmse
			out.append(f"| {s} | {per} | {o.minus_fg_design:+.2f} {c(o.minus_fg_design_ci)} | {o.minus_br_design:+.2f} {c(o.minus_br_design_ci)} | {pooled('ours_seq'):+.2f} | {pooled('fg_design'):+.2f} | {pooled('br_design'):+.2f} |")
	# 4. placebo ladder
	out.append("\n## Placebo ladder on ours_seq (paired change in RMSE vs clean; detected = 95% CI above 0)\n")
	out.append("| scheme | placebo | level | mean change | share of seeds detected | size hitters (WAR/600 PA) | size pitchers (WAR/600 outs) |")
	out.append("| --- | --- | --- | --- | --- | --- | --- |")
	for s in have:
		p = pd.read_csv(RES / f"p1_placebos_{s}.csv")
		g = p.groupby(["placebo", "level"]).agg(d=("delta_rmse", "mean"), det=("detected", "mean"), a=("size_pos_war_per600", "mean"), b=("size_pit_war_per600", "mean"), n=("seed", "size")).reset_index()
		for _, r in g.iterrows():
			out.append(f"| {s} | {r.placebo} | {r.level:g} | {r.d:+.3f} | {r.det:.2f} (n={r.n}) | {r.a:.2f} | {r.b:.2f} |")
	out.append("\n## Within-team size of real differences between systems (same units, from the chrono tables)\n")
	for k, v in settings.get("chrono", settings[have[0]])["system_difference_sizes"].items():
		out.append(f"- {k}: within-team {v['within_team']:.2f}, total {v['total']:.2f}")
	# 5. reversal
	out.append("\n## Reversal (C17): dir 0 minus dir 1 RMSE, interaction with ours_seq\n")
	out.append("| scheme | system | dir0 | dir1 | asym | interaction vs ours_seq |")
	out.append("| --- | --- | --- | --- | --- | --- |")
	for s in have:
		r = pd.read_csv(RES / f"p1_reversal_{s}.csv")
		for _, x in r.iterrows():
			it = "" if pd.isna(x.get("interaction_vs_ours_seq")) else f"{x.interaction_vs_ours_seq:+.2f} {c(x.interaction_vs_ours_seq_ci)}"
			out.append(f"| {s} | {x.system} | {x.rmse_dir0:.2f} | {x.rmse_dir1:.2f} | {x.asym_dir0_minus_dir1:+.2f} {c(x.asym_ci)} | {it} |")
	# 6. movers
	if (RES / "p1_movers_chrono.csv").exists():
		m = pd.read_csv(RES / "p1_movers_chrono.csv")
		out.append("\n## Movers vs stayers (chrono halves; rate per 600 PA / outs above average)\n")
		out.append("| part | seasons | system | n movers | n stayers | rho stayers (reweighted) | rho movers | gap | gap minus ours_seq |")
		out.append("| --- | --- | --- | --- | --- | --- | --- | --- | --- |")
		for _, x in m.iterrows():
			g2 = "" if pd.isna(x.get("gap_minus_ours_seq_ci")) else c(x.gap_minus_ours_seq_ci)
			out.append(f"| {x.part} | {x.seasons} | {x.system} | {x.n_movers} | {x.n_stayers} | {x.rho_stayers_reweighted:.3f} | {x.rho_movers:.3f} | {x.gap_stay_minus_move:+.3f} {c(x.gap_ci)} | {g2} |")
	# 7. churn leaderboard 2025, block14 replicate 0 (sanity check)
	if (SCR / "teams_block14.parquet").exists():
		t = pd.read_parquet(SCR / "teams_block14.parquet")
		t = t[(t.season == 2025) & (t.split == 0) & (t.dir == 0)].sort_values("churn_pa", ascending=False)
		out.append("\n## Churn leaderboard, 2025, 14-day blocks (replicate 0): share of PA that moved between sides\n")
		out.append("Top 10: " + ", ".join(f"{r.team} {r.churn_pa:.3f}" for r in t.head(10).itertuples()))
		out.append("\nBottom 10: " + ", ".join(f"{r.team} {r.churn_pa:.3f}" for r in t.tail(10).itertuples()))
	(RES / "p1_summary.md").write_text("\n".join(out) + "\n")
	print("\n".join(out))


if __name__ == "__main__":
	main()
