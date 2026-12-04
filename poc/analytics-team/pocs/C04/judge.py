"""C04 frozen judge: the retreat after a home run, on one season. Prints PASS or FAIL with the numbers.

  python3 poc/analytics-team/pocs/C04/judge.py <season> --version nospray   # primary judge (2026)
  python3 poc/analytics-team/pocs/C04/judge.py <season> --version spray     # second judge (2025)
  optional: --statsapi-dir <folder>   read <season> through the 2026 Stats API branch (dry runs only)

Everything below is frozen in PREREG.md. Reads the season, last season's Savant pitch types (for the usage
norm), and the frozen tables in frozen/. One core, under 2 GB, about a minute.
"""
import argparse, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import retreat as R

ap = argparse.ArgumentParser()
ap.add_argument("season", type=int)
ap.add_argument("--version", choices=["nospray", "spray"], required=True)
ap.add_argument("--statsapi-dir", default=None)
a = ap.parse_args()
SPRAY = a.version == "spray"
TERMS = ("pre", "margin", "pc", "park")
PASS_MARK = -3.0        # usage points; the home-run coefficient must be at or below this
PLACEBO_MAX = 2.0       # usage points; each placebo's |estimate| must stay at or below this, interval covering 0
MIN_HR = 1000           # fewer home-run triggers than this: the run is void, not a pass or a fail
B, SEED = 1000, 4

rv_table = pd.read_csv(os.path.join(R.FROZEN, "rv_table.csv"))
cells = pd.read_csv(os.path.join(R.FROZEN, "cells_spray.csv" if SPRAY else "cells_nospray.csv")).cell.astype(str)

T, d, _ = R.season_triggers(a.season, rv_table, statsapi_dir=a.statsapi_dir)

# ---- data checks (columns exist and look like the development data; no outcome is read here)
print(f"C04 judge, season {a.season}, version {a.version}, source {'Stats API' if (a.statsapi_dir or a.season > 2025) else 'Savant'}")
inplay = d["last"].to_numpy() & (pd.Series(d.cls).to_numpy() == "inplay")
chk = {"grouped pitches": len(d), "games": d.game_pk.nunique(),
       "launch speed filled on in-play last pitches": float(np.isfinite(d.ls.to_numpy()[inplay]).mean()),
       "pitch result class filled": float(pd.notna(d.cls).mean()),
       "outs at PA start in {0,1,2}": float(np.isin(d.outs_start, [0, 1, 2]).mean()),
       "home_run events": int((pd.Series(d.event) == "home_run").sum()),
       "loud-out events": int(pd.Series(d.event).isin(R.OUTS).sum()),
       "spray filled on triggers": float((T.sbin >= 0).mean()) if len(T) else 0.0,
       "frozen run value found for pitches": float(np.isfinite(R.pitch_rv(d, rv_table)).mean())}
for k, v in chk.items(): print(f"  check: {k}: {v:.3f}" if isinstance(v, float) else f"  check: {k}: {v:,}")
if SPRAY and chk["spray filled on triggers"] < 0.9: sys.exit("VOID: spray version needs hc_x/hc_y on triggers")
if chk["launch speed filled on in-play last pitches"] < 0.9: sys.exit("VOID: launch speed filled on under 90% of in-play pitches")
del d


def reg(S, terms, label, size="n_post", y="post_dev"):
    X = R.design(S, terms)
    e, lo, hi, _ = R.game_boot(S, lambda m: R.retreat_coef(S, X, m, size=size, y=y), B=B, seed=SEED)
    print(f"  {label:50s} {e:+6.2f} [{lo:+6.2f}, {hi:+6.2f}]  HR {int(S.hr.sum()):5d}  out {int((1 - S.hr).sum()):5d}")
    return e, lo, hi


def diff(S, col, size, label, k=100.0):
    e, lo, hi, _ = R.game_boot(S, lambda m: R.wdiff(S, col, size, m, k), B=B, seed=SEED)
    print(f"  {label:50s} {e:+6.2f} [{lo:+6.2f}, {hi:+6.2f}]  HR {int(S.hr.sum()):5d}  out {int((1 - S.hr).sum()):5d}")
    return e, lo, hi


S = R.restrict(T, SPRAY, cells, need="n_post")
if S.hr.sum() < MIN_HR: sys.exit(f"VOID: only {int(S.hr.sum())} home-run triggers (need {MIN_HR})")
print("\nPrimary test A: retreat, usage points (home run minus loud out), 95% game-bootstrap interval")
e, lo, hi = reg(S, TERMS, "A: home-run coefficient")
passed = (e <= PASS_MARK) and (hi < 0)

print("\nRobustness (reported, not judged)")
reg(S[S.n_full == 1].reset_index(drop=True).assign(_cell=lambda x: pd.factorize(x._cell)[0]), TERMS, "full 15-pitch window only")
print("\nSecondary reads (not judged)")
diff(R.restrict(T, SPRAY, cells, need="n_gpost"), "rv_g", "n_gpost", "S1 (test B): run value of group-g pitches, runs/100")
diff(S, "rv_all", "n_post", "S2: run value of all window pitches, runs/100")
for g in R.GROUPS:
    Sg = R.restrict(T[T.grp == g], SPRAY, cells, need="n_post")
    reg(Sg, TERMS, f"S3: retreat, group {g} only")

print("\nPlacebos (each must show |estimate| <= 2.0 and an interval covering 0)")
p1 = diff(R.restrict(T, SPRAY, cells, need="n_pre"), "pre_dev", "n_pre", "P1: usage in the 15 pitches before")
p2 = diff(R.restrict(T, SPRAY, cells, need="n_opp"), "opp_dev", "n_opp", "P2: other team's next 15 pitches, group g")
pl_ok = all(abs(p[0]) <= PLACEBO_MAX and p[1] <= 0 <= p[2] for p in (p1, p2))

print(f"\nRESULT {'PASS' if passed else 'FAIL'}: retreat {e:+.2f} usage points [{lo:+.2f}, {hi:+.2f}]; "
      f"pass needs <= {PASS_MARK:+.1f} and upper < 0. Placebos {'clean' if pl_ok else 'NOT CLEAN (read the result as confounded)'}.")
