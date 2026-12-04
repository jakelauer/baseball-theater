"""C15 frozen judge: runs the pre-registered primary test, side arm and checks on one season; prints PASS or FAIL.

Judge (once, after PREREG.md is committed):
  BT_C15_JUDGE=1 python3 poc/analytics-team/pocs/C15/judge.py --season 2025
Dry run on a development season (no flag needed):
  python3 poc/analytics-team/pocs/C15/judge.py --season 2024
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import c15

ap = argparse.ArgumentParser()
ap.add_argument("--season", type=int, required=True)
ap.add_argument("--out", default=None, help="optional JSON path for the full result (put it under scratch/)")
a = ap.parse_args()
if a.season == 2023: raise SystemExit("2023 has bat tracking only from July and no prior season for the baseline; use 2024 or 2025")

R, T, g, meta = c15.run_season(a.season, allow_judge=True)
print(f"bat_speed filled on {R['bat_speed_fill']:.1%} of {a.season} swings (needs >= {c15.MIN_FILL:.0%})")
if R["NO_JUDGE"]: raise SystemExit(f"VERDICT {a.season}: NO-JUDGE (bat tracking missing; nothing was tested)")
pr, sa = R["primary"], R["side_arm"]
f = lambda d: f"{d['est']:+.2f} pts/SD (95% {d['lo']:+.2f}, {d['hi']:+.2f}; p={d['p']:.4f})"
print(f"C15 bat speed tape, season {a.season}")
print(f"  rows: {pr['n_pa']} trip-3+ PAs, {pr['n_bg']} batter-games, {pr['n_days']} game days; reading SD {pr['x_sd']:.2f} mph")
print(f"  PRIMARY  teammate-relative bat-speed reading: {f(pr['x'])}")
print(f"           controls: results so far {f(pr['sofar_z'])}; 30-day form {f(pr['form30_z'])}; night {f(pr['night_z'])}")
print(f"  SIDE ARM teammate-relative decision reading: {f(sa['x'])}  (n={sa['n_pa']})")
print(f"  Benjamini-Hochberg q={c15.BH_Q} over 2 variants: primary {R['bh_pass'][0]}, side arm {R['bh_pass'][1]}")
print(f"  placebos: prev game {f(R['prev_game']['x'])}; next game {f(R['next_game']['x'])}")
print(f"            whiff+foul only {f(R['whiff_foul_only']['x'])}; neg-control outcome (prev game late) {f(R['neg_outcome_prev_game']['x'])}")
print(f"            no-trip-3 share by fifth (%): {R['survivorship_no_pa3_by_fifth']}")
for k, v in R["checks"].items(): print(f"            {k}: {'ok' if v else 'FAILED'}")
q = R["sec1_quintile_gap"]
print(f"  secondary 1 (descriptive) top-minus-bottom fifth: {q['est']:+.1f} pts ({q['lo']:+.1f}, {q['hi']:+.1f})")
print(f"  secondary 2 by swings: <=3 {f(R['sec2_by_swings']['nsw_le3']['x'])}; >=4 {f(R['sec2_by_swings']['nsw_ge4']['x'])}")
print(f"  secondary 3 night -> raw outcome: {f(R['sec3_night_raw_outcome']['x'])}")
print(f"  pass mark: primary >= +{c15.PASS_PTS_PER_SD} pts/SD, 95% interval above zero, BH pass")
verdict = "PASS" if R["PASS"] else "FAIL"
if R["PASS"] and not all(R["checks"].values()): verdict = "PASS-WITH-FAILED-CHECK (Describe, not forecast; see PREREG)"
print(f"VERDICT {a.season}: {verdict}   side arm: {'PASS' if R['side_arm_pass'] else 'FAIL'}")
if a.out:
    with open(a.out, "w") as fh: json.dump(R, fh, indent=1)
