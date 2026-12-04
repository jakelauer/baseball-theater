"""R02 frozen judge: the long sit, on one season. Prints PASS or FAIL with the numbers. Everything is frozen in PREREG.md.

  python3 poc/analytics-team/pocs/R02/judge.py 2026                     # the judge (Stats API extract, statsapi_1_2026)
  python3 poc/analytics-team/pocs/R02/judge.py 2024                     # dry run on a development season (emulated extract)
  optional: --extract-dir <folder>   read the season from another folder of extract-format parquet files

Reads only the columns in r02.COLS. One core, under 1.5 GB, under a minute.
"""
import argparse, os, sys
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import r02 as R

ap = argparse.ArgumentParser()
ap.add_argument("season", type=int)
ap.add_argument("--extract-dir", default=None)
a = ap.parse_args()

BAND = (-0.80, -0.30)    # mark 1: pitch 1, long minus short, mph, point estimate inside this band ...
P1_UPPER = -0.15         # ... and the 95% interval's upper end below this
PLACEBO_F = 0.10         # mark 3: future-sit placebo |estimate| <= this, and its interval covers 0
PLACEBO_P = -0.10        # mark 4: past-sit placebo estimate >= this (not in the claim's direction)
LATE = 0.10              # mark 5: pitches 11-20 |estimate| <= this
SEL_FLAG = 0.08          # selection report: returners' previous-inning anomaly gap beyond +-this flags the result
MIN_LONG = 600           # fewer long-sit pitch-1 fastballs than this (after matching): VOID
MIN_RBI_HALVES = 0.15    # dev 0.27-0.28 of halves carry an RBI; below this the rbi column is missing or broken: VOID
MIN_PTYPE = 0.90         # dev 1.000 of thrown pitches carry a pitch type; below this: VOID
TOP_RANGE = (0.40, 0.60) # share of rows in top halves (dev about 0.51); outside it the `top` column is broken: VOID

folder = R.extract_dir(a.season, a.extract_dir)
d0 = R.load_extract(folder)
d, fill = R.speed_quality(d0)
S = R.build(d)
P, t = S["pin"], S["t"]
L, Sh = R.arms(P.sit.values)
cf = R.cells(P, True)

# ---- data checks (no outcome is read here)
print(f"R02 judge, season {a.season}, source {folder}")
p = d0[d0.pitch_n > 0]
chk = {"games in extract": d0.game_pk.nunique(), "games kept (speed fill >= 0.90)": d.game_pk.nunique(),
       "pitch rows": len(p), "share of pitch rows with a speed": float(p.speed.notna().mean()),
       "share of thrown pitches with a pitch type": float(t.pitch_type.notna().mean()),
       "fastball (FF/SI/FC) share of thrown pitches": float(t.pitch_type.isin(R.FB).mean()),
       "mean four-seam speed (mph)": float(t.speed[t.pitch_type == "FF"].mean()),
       "mean sit (thrown pitches per half inning)": float(S["sits"].sit.mean()),
       "share of halves with an RBI": float((R.half_scores(d).runs > 0).mean()),
       "pitcher-innings after his own previous inning": len(P), "long sits": int(L.sum()), "short sits": int(Sh.sum())}
for k, v in chk.items():
    print(f"  check: {k}: {v:.3f}" if isinstance(v, float) else f"  check: {k}: {v:,}")

if chk["share of halves with an RBI"] < MIN_RBI_HALVES:
    sys.exit("VOID: the rbi column is missing or broken (needed for the lead in the matching cell)")
if chk["share of thrown pitches with a pitch type"] < MIN_PTYPE:
    sys.exit("VOID: pitch_type is missing on too many thrown pitches")
if not TOP_RANGE[0] <= float(d0.top.mean()) <= TOP_RANGE[1]:
    sys.exit("VOID: the top column is broken (share of top-half rows %.3f)" % float(d0.top.mean()))
r1 = R.matched_diff(P, "mid_p1", L, Sh, cf)
if r1["n_long"] < MIN_LONG:
    sys.exit(f"VOID: only {r1['n_long']} long-sit pitch-1 fastballs after matching (need {MIN_LONG})")


def line(label, r, k=1.0, unit=" mph"):
    print("  %-56s %s" % (label, R.fmt(r, k, unit)))


print("\nPre-registered marks (all five required for PASS); 95% game-bootstrap intervals, 300 draws, seed 7")
line("1 pitch 1, long - short (in-game baseline)", r1)
m1 = BAND[0] <= r1["est"] <= BAND[1] and r1["hi"] < P1_UPPER
ds = R.dose_slope(P, "mid_p1", cf)
line("2 dose slope, mph per 10 pitches of sitting", ds)
print("     pitch-1 means by sit bin: " + ", ".join("%s %+.2f (n %d)" % (k, r["mean"], r["count"]) for k, r in ds["bins"].iterrows()))
m2 = ds["est"] < 0 and ds["hi"] < 0
l2, s2 = R.arms(P.sit_next.values)
rf = R.matched_diff(P, "mid_p1", l2, s2, cf)
line("3 placebo: future sit", rf)
m3 = abs(rf["est"]) <= PLACEBO_F and rf["lo"] <= 0 <= rf["hi"]
l3, s3 = R.arms(P.sit_past.values)
rp = R.matched_diff(P, "mid_p1", l3, s3, cf)
line("4 placebo: past sit", rp)
m4 = rp["est"] >= PLACEBO_P
rl = R.matched_diff(P, "mid_late", L, Sh, cf)
line("5 pitches 11-20 of the inning", rl)
m5 = abs(rl["est"]) <= LATE
marks = [m1, m2, m3, m4, m5]
names = ["1 size band and interval", "2 dose slope negative", "3 future placebo null", "4 past placebo not negative", "5 gone by pitches 11-20"]
for n_, m in zip(names, marks):
    print(f"     mark {n_}: {'met' if m else 'NOT MET'}")

print("\nSecondary reads (not judged)")
line("S1 first five pitches, in-game baseline", R.matched_diff(P, "mid_f5", L, Sh, cf))
line("S2 pitch 1, H7's previous-inning baseline", R.matched_diff(P, "prv_p1", L, Sh, cf))
z = (P.sit_runs == 0).values
line("S3 pitch 1, scoreless sits (RBI sum 0)", R.matched_diff(P, "mid_p1", L & z, Sh & z, cf))

print("\nSelection report (required; not a mark)")
rr, an = R.selection_report(S["cand"])
line("return rate after the sit, long - short", rr, 100, " pts")
line("returners' previous-inning speed anomaly, long - short", an)
flag = abs(an["est"]) > SEL_FLAG
print(f"  selection flag: {'FLAGGED: the result may be selection-driven' if flag else 'clear'} (|gap| {abs(an['est']):.3f} vs {SEL_FLAG})")

ok = all(marks)
core = all(marks[:4])
print(f"\nRESULT {'PASS' if ok else 'FAIL'}: pitch 1 {r1['est']:+.2f} mph [{r1['lo']:+.2f}, {r1['hi']:+.2f}] (band {BAND[0]:+.2f} to {BAND[1]:+.2f}, upper < {P1_UPPER:+.2f}); "
      f"dose {ds['est']:+.3f}/10 pitches [{ds['lo']:+.3f}, {ds['hi']:+.3f}]; future placebo {rf['est']:+.2f}; past placebo {rp['est']:+.2f}; "
      f"pitches 11-20 {rl['est']:+.2f}. Marks met: {sum(marks)}/5. Marks 1-4 (the fact without the decay clause): {'all met' if core else 'not all met'}."
      f"{' Selection FLAGGED.' if flag else ''}")
