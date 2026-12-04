"""R01 frozen judge: the next-meeting retreat, on one season. Prints PASS or FAIL with the numbers.

  python3 poc/analytics-team/pocs/R01/judge.py 2026              # tests 1 and 2, placebos, paired; the home-run
                                                                 # read too if the raw 2026 feed has its DONE file
  python3 poc/analytics-team/pocs/R01/judge.py 2025 --hr-only    # the descriptive home-run read on the 2025 fallback
  dry-run options: --statsapi-dir <folder> (read <season> through the 2026 Stats API branch),
                   --raw-dir <folder> (raw live feeds <game_pk>.json.gz with a DONE file, for hit coordinates)

Everything below is frozen in PREREG.md. Reads the season, last season's Savant pitch types (for the usage norm,
from 2023 on) and, for the home-run read on 2026, the raw feeds' hit coordinates. One core, under 1.5 GB, a few
minutes (4,000 bootstrap draws).
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import rematch as R

C04_SHA256 = "f93dbf85e394d6ee0055dbf9dfaa05ec083065d452c2564018ff969d0afedaac"   # pocs/C04/retreat.py at R01's freeze

ap = argparse.ArgumentParser()
ap.add_argument("season", type=int)
ap.add_argument("--statsapi-dir", default=None)
ap.add_argument("--raw-dir", default=None)
ap.add_argument("--hr-only", action="store_true")
a = ap.parse_args()

sha = R.file_sha256(os.path.join(R.C04_DIR, "retreat.py"))
if sha != C04_SHA256:
    sys.exit(f"VOID: pocs/C04/retreat.py changed since R01 was frozen ({sha[:12]} != {C04_SHA256[:12]}). "
             "R01 reuses its loader and norm; the lead must re-run R01's development before judging.")
LAB_SHA256 = {"poc/analytics/lib/pitches.py": "acfaccb84ead2aa352eed1ebff56adc4893fbfb394782ed84b46c77663eabd0c",
              "poc/analytics/lib/harness.py": "3ad620c4eae2c8b91b04e28dde825edeba08a3251488bba9b8731a9d9a8d1a6a"}
root = os.path.abspath(os.path.join(R.C04_DIR, "..", "..", "..", ".."))
for p, h in LAB_SHA256.items():
    if R.file_sha256(os.path.join(root, p)) != h:
        sys.exit(f"VOID: {p} changed since R01 was frozen; C04 (and so R01) reads pitch groups / earlier-day sums from it")
api = bool(a.statsapi_dir) or a.season > 2025
print(f"R01 judge, season {a.season}, source {'Stats API' if api else 'Savant'}, C04 retreat.py {sha[:12]} and lab pitches.py/harness.py match the freeze")
print(f"frozen: dose bins {R.DOSE_EDGES} mph, air {R.AIR_LA} deg, others {R.OTHERS}, loud >= {R.LOUD_EV} mph at {R.LOUD_LA} deg, "
      f"bootstrap {R.B_DRAWS} draws seed {R.SEED}")

T, pa, post, pre = R.season(a.season, a.statsapi_dir)
M = R.arm_masks(T)
ev = pd.Series(T.event)
inplay = ev.isin(R.OUTS | {"single", "double", "triple", "home_run"}).to_numpy()
chk = {"PA-ending pitches with a batter": len(T), "games": T.game_pk.nunique(),
       "launch speed filled on in-play PA endings": float(np.isfinite(T.ls.to_numpy()[inplay]).mean()),
       "launch angle filled on in-play PA endings": float(np.isfinite(T.la.to_numpy()[inplay]).mean()),
       "result class filled on strikeouts": float(pd.notna(T.cls[ev == "strikeout"]).mean()),
       "rematch found (all triggers)": float(len(post) / max(len(T), 1)),
       "first pitch of rematch is grouped": float(np.isfinite(post.him1).mean())}
for lab in ("air out <80", "air out 100+", "home run (loud)", "loud out", "single", "walk"):
    chk[f"rematches, {lab}"] = int(post.tid.isin(T.tid[M[lab]]).sum())
for k, v in chk.items(): print(f"  check: {k}: {v:.3f}" if isinstance(v, float) else f"  check: {k}: {v:,}")


def hr_read(T):
    """The descriptive home-run read (no pass mark)."""
    print("\nDescriptive read (no pass mark; about 35% power on one season, so a null is not evidence against R01)")
    r = R.frozen_tests(T, post, pre, verbose=True, parts=("hr",))
    print(f"  spray known on home-run rematches: {r['hr_spray_known']:.3f}")
    if r["hr_spray_known"] < 0.9: print("  NOTE: spray known on under 90% of home runs; read with caution")
    h = r["H home run minus loud out, fine cells, whole"]
    print(f"DESCRIBE home run minus loud out (fine cells, whole rematch): {h['est']:+.2f} [{h['lo']:+.2f}, {h['hi']:+.2f}]")


if a.hr_only:
    if api: sys.exit("VOID: --hr-only reads Savant hit coordinates (the 2025 fallback); use the raw-feed path for 2026")
    hr_read(T)
    sys.exit(0)

if min(chk["rematches, air out <80"], chk["rematches, air out 100+"]) < R.MIN_DOSE_N:
    sys.exit(f"VOID: fewer than {R.MIN_DOSE_N} rematches in a dose arm")

print()
r = R.frozen_tests(T, post, pre, verbose=True, parts=("dose", "gradient", "placebo", "paired", "newpitcher"), pa=pa)

raw = a.raw_dir or (R.RAW.format(a.season) if api else None)
if not api:
    hr_read(T)
elif raw and os.path.exists(os.path.join(raw, "DONE")):
    need = T.game_pk[M["home run (loud)"] | M["loud out"]].unique()
    xy = R.raw_hit_coords(raw, need)
    print(f"\n  raw feed: {len(xy):,} plays with hit coordinates from {xy.game_pk.nunique():,} of {len(need):,} games")
    T = T.drop(columns=["hc_x", "hc_y"]).merge(xy, on=["game_pk", "at_bat"], how="left")
    T["sbin"] = R.C04.spray_bin(T.hc_x.to_numpy(float), T.hc_y.to_numpy(float), T.stand.to_numpy())
    hr_read(T)
else:
    print(f"\nDescriptive home-run read deferred: no DONE file in {raw}. Run the pre-registered fallback:\n"
          f"  python3 poc/analytics-team/pocs/R01/judge.py 2025 --hr-only")

t1a, t1b = r[R.T1A], r[R.T1B]
print(f"\nRESULT TEST 1 (primary) {'PASS' if r['verdict_test1'] else 'FAIL'}: whole-rematch gap {t1a['est']:+.2f} "
      f"[{t1a['lo']:+.2f}, {t1a['hi']:+.2f}] (needs <= {R.DOSE_MARK:+.1f} and upper < 0); first-pitch gap {t1b['est']:+.2f} "
      f"[{t1b['lo']:+.2f}, {t1b['hi']:+.2f}] (needs upper < 0)")
print(f"RESULT TEST 2 {'PASS' if r['verdict_test2'] else 'FAIL'}: " + "; ".join(
    f"{arm} minus walk {r[f'T2 {arm} minus walk']['est']:+.2f} [{r[f'T2 {arm} minus walk']['lo']:+.2f}, {r[f'T2 {arm} minus walk']['hi']:+.2f}] (needs <= {mk:+.1f})"
    for arm, mk in R.GRAD_MARKS.items()))
print(f"PLACEBOS {'clean' if r['verdict_placebo'] and r['verdict_hbp'] else 'NOT CLEAN (read the result as possibly confounded)'}: "
      f"previous-PA contrasts {'not below zero' if r['verdict_placebo'] else 'BELOW ZERO'}; paired hit-by-pitch minus walk "
      f"{'covers zero' if r['verdict_hbp'] else 'EXCLUDES ZERO'}")
