"""R03 frozen judge: the loud two-strike foul, on one Statcast season. Prints PASS, FAIL or STOP with the numbers.

  taskset -c 0 python3 poc/analytics-team/pocs/R03/judge.py 2025      # the judge (run only after PREREG.md is committed)
  taskset -c 0 python3 poc/analytics-team/pocs/R03/judge.py 2024      # dry run on a development season

Everything is frozen in PREREG.md and r03.py (constants at the top, `frozen_tests`, `judge_conditions`). Nothing is
fitted on development data and carried over: every estimate is made inside the judged season, and the usage norm
uses earlier days only (that season plus the one before). Reads the season's Savant pitch file and the previous
season's file (norm only). One core, under 1.5 GB, about 4 minutes.
"""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pyarrow.parquet as pq
import r03 as R

ap = argparse.ArgumentParser()
ap.add_argument("season", type=int)
a = ap.parse_args()
t0 = time.time()
if a.season >= 2026:
    sys.exit("VOID: 2026 has exit speed only on balls in play (NOTES.md), so fouls have none. R03 is judged on 2025.")
path = os.path.join(R.SAVANT, f"{a.season}.parquet")
if not os.path.exists(path): sys.exit(f"VOID: no Statcast pitch file for {a.season}")
missing = [c for c in R.COLS + R.C04_COLS if c not in pq.read_schema(path).names]
if missing: sys.exit(f"VOID: columns missing from {a.season}: {missing}")

f = R.season_units(a.season)
print(f"R03 judge, season {a.season}, Savant pitch export; norm from earlier days of {a.season}"
      + (f" and {a.season - 1}" if os.path.exists(os.path.join(R.SAVANT, f"{a.season - 1}.parquet")) else ""))
print(f"  unit: two-strike 'foul' on a classed pitch with a classed next pitch in the same PA: {len(f):,} "
      f"in {f.game_pk.nunique():,} games; arms {f.arm.value_counts().to_dict()}")

o = R.frozen_tests(f)
print("\nGATE 1: exit speed filled on unit fouls (must be >= 0.80; development 0.886 and 0.885)")
print(f"  filled {o['fill']:.3f}")
if o["verdict"] == "STOP":
    print(f"\nRESULT STOP: exit speed filled on {o['fill']:.3f} of two-strike fouls, under {R.FILL_MIN:.2f}. "
          "Not judged. Do not re-threshold.")
    sys.exit(0)


def row(label, t, n=None):
    print(f"  {label:74s} {R.fmt(t)}" + (f"  n={n:,}" if n is not None else ""))


print("\nPoints of 'next pitch is the same class', 95% interval, standard errors clustered by game (CR1)")
row("GATE 2: no-exit-speed fouls minus soft (|estimate| <= 2.0)", o["noev"])
row("PRIMARY: loud (>= 95) minus soft (<= 75) (<= -4.0, upper end < 0)", o["primary"], o["n_primary"][2])
print(f"    loud {o['n_primary'][0]:,}  soft {o['n_primary'][1]:,}  games {o['n_primary'][3]:,}")
row("PLACEBO B: two pitches before the foul same class (|estimate| <= 2.0)", o["placebo2"], o["n_placebo2"])
print(f"    primary minus placebo {o['primary'][0] - o['placebo2'][0]:+.2f} (must be <= -{R.PLACEBO_GAP:.1f})")
row("PLACEBO B2: two back same class as one back, same rows (|estimate| <= 2.0)", o["trans"], o["n_trans"])
print(f"    primary minus placebo B2 {o['primary'][0] - o['trans'][0]:+.2f} (must be <= -{R.PLACEBO_GAP:.1f})")
row("DOSE: loud minus medium (upper end < 0)", o["loud_med"])
row("DOSE: medium minus soft (estimate <= 0)", o["med_soft"])

(n1, n1_n) = R.n1_night(f)
R.print_reads(f, row)
n1_ok = abs(n1[0]) <= 2.0

print("\nCONDITIONS")
for k, lab in (("c_gate_noev", "gate 2, missing exit speed behaves like soft"), ("c_primary", "primary"),
               ("c_placebo", "placebos B and B2 (band and gap, each)"), ("c_dose", "monotone dose")):
    print(f"  {lab:48s} {'met' if o[k] else 'NOT MET'}")
print(f"  {'negative control N1 (reported, not in the verdict)':48s} {'clean' if n1_ok else 'NOT CLEAN'}")
p = o["primary"]
print(f"\nRESULT {o['verdict']}: loud minus soft {p[0]:+.2f} points [{p[2]:+.2f}, {p[3]:+.2f}]; pass needs <= "
      f"{R.PASS_MARK:+.1f} with upper end < 0, placebos B {o['placebo2'][0]:+.2f} and B2 "
      f"{o['trans'][0]:+.2f} each within +-{R.PLACEBO_BAND:.0f} and at least {R.PLACEBO_GAP:.0f} above the primary, loud minus medium upper end {o['loud_med'][3]:+.2f} < 0, medium "
      f"minus soft {o['med_soft'][0]:+.2f} <= 0, fill {o['fill']:.3f} >= {R.FILL_MIN:.2f}, no-exit-speed minus soft "
      f"{o['noev'][0]:+.2f} within +-{R.NOEV_BAND:.0f}." + ("" if n1_ok else " Night control NOT CLEAN: read as confounded.")
      + f"  [{time.time() - t0:.0f}s]")
