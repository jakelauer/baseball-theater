"""R03 development run on Statcast 2023 and 2024 only (never 2025 values, never 2026).

  taskset -c 0 python3 poc/analytics-team/pocs/R03/develop.py [2023 2024] [--rebuild]

Prints, per season: the frozen tests (exactly what judge.py runs), the model ladder from the screen, the NOTES.md
trap rows (night, adaptivity), the secondary reads, the describe-only extras, and the joint power of the frozen
pass rule. Unit tables are cached in scratch/units_<season>.parquet. One core, under 2 GB, a few minutes a season.
"""
import os, sys, time, resource
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import r03 as R

SCR = os.path.join(R.HERE, "scratch"); os.makedirs(SCR, exist_ok=True)
args = [a for a in sys.argv[1:] if not a.startswith("--")]
SEASONS = [int(a) for a in args] or [2023, 2024]
assert all(y in (2023, 2024) for y in SEASONS), "development seasons are 2023 and 2024 only"
REBUILD = "--rebuild" in sys.argv
VARIANTS = []   # every estimate printed here is a variant; counted at the end
FROZEN = {}     # season -> frozen_tests output, for the pooled power section


def units(y):
    p = os.path.join(SCR, f"units_{y}.parquet")
    if os.path.exists(p) and not REBUILD: return pd.read_parquet(p)
    f = R.season_units(y)
    keep = [c for c in f.columns if not c.startswith("norm_") or c in ("norm_FB", "norm_BR", "norm_OS")]
    f[keep].to_parquet(p); return f


def row(label, t, n=None):
    VARIANTS.append(label)
    print(f"  {label:66s} {R.fmt(t)}" + (f"  n={n:,}" if n is not None else ""))


def qual(L):
    return R.dummies(pd.qcut(L.dv, 5, labels=False, duplicates="drop").fillna(-1),
                     pd.qcut(L.dmov, 5, labels=False, duplicates="drop").fillna(-1),
                     pd.cut(L.heart, [0, .5, .8, 1.0, 1.2, 1.5, 99], labels=False).fillna(-1))


def gstate(L):
    return R.dummies(L.inning.clip(upper=10), L.n_thruorder_pitcher.clip(upper=4), L.outs_when_up, L.on_1b, L.on_2b,
                     L.on_3b, (L.bat_score - L.fld_score).clip(-4, 4), L.stand)


def tonight(L):
    return R.dummies(L.wh_tn.clip(upper=3), L.hh_tn.clip(upper=2),
                     pd.qcut(L.pre_dev, 5, labels=False, duplicates="drop").fillna(-1))


def loud(L): return (L.arm == "loud").to_numpy(float)[:, None]


for y in SEASONS:
    t0 = time.time(); f = units(y)
    print(f"\n==================== {y} (development) ====================")
    print(f"unit two-strike fouls with a classed next pitch: {len(f):,}; exit speed filled {R.fill_rate(f):.3f}; "
          f"arms {f.arm.value_counts().to_dict()}; games {f.game_pk.nunique():,}")
    print(f"bat speed filled {f.bat_speed.notna().mean():.3f}; contact depth filled "
          f"{f.intercept_ball_minus_batter_pos_y_inches.notna().mean():.3f}; norm filled {np.isfinite(f.use).mean():.3f}")

    # ---------------- the frozen tests (judge.py runs exactly this)
    o = R.frozen_tests(f); FROZEN[y] = o
    print("\nFROZEN TESTS (points of next-pitch same-class rate; 95% CI, game-clustered CR1)")
    row("gate 2: no exit speed minus soft (|est| <= 2)", o["noev"])
    row("PRIMARY: loud minus soft (<= -4, upper < 0)", o["primary"], o["n_primary"][2])
    print(f"      loud {o['n_primary'][0]:,}  soft {o['n_primary'][1]:,}  games {o['n_primary'][3]:,}")
    row("placebo: two pitches before the foul same class (|est| <= 2)", o["placebo2"], o["n_placebo2"])
    row("placebo B2: two back same class as one back (|est| <= 2)", o["trans"], o["n_trans"])
    row("dose: loud minus medium (upper < 0)", o["loud_med"])
    row("dose: medium minus soft (est <= 0)", o["med_soft"])
    print(f"  conditions: gate_noev {o['c_gate_noev']}  primary {o['c_primary']}  placebo {o['c_placebo']} "
          f"(gap B {o['primary'][0] - o['placebo2'][0]:+.2f}, B2 {o['primary'][0] - o['trans'][0]:+.2f})  dose {o['c_dose']}  -> {o['verdict']}")
    pw, parts, ses, corr = R.joint_power(o)
    print(f"  joint power at this season's estimates: {pw:.3f}  parts {({k: round(v, 3) for k, v in parts.items()})}")
    print(f"  one-season SEs: {({k: round(v, 2) for k, v in ses.items()})}")
    print(f"  corr(primary, loud_med) {corr[0, 2]:+.2f}  corr(primary, placebo2) {corr[0, 1]:+.2f}")
    for tv in (-6.0, -5.0, -4.5, -4.0):
        print(f"  joint power if true primary = {tv:+.1f} (loud-med shifted by the same amount): "
              f"{R.joint_power(o, {'primary': tv, 'loud_med': o['loud_med'][0] + tv - o['primary'][0]})[0]:.3f}")

    # ---------------- ladder (screen rows A-G) and NOTES trap rows
    L = f[f.arm.isin(["loud", "soft"])].reset_index(drop=True)
    print("\nLADDER: loud minus soft, next pitch repeats class")
    h = R.history(L); fe3 = [L.st, L.pitcher, L.batter]
    ladder = [("A wildcard strata only", loud(L), [L.st]),
              ("B + within-PA history", np.hstack([loud(L), h]), [L.st]),
              ("C + pitcher FE", np.hstack([loud(L), h]), [L.st, L.pitcher]),
              ("D + batter FE (= PRIMARY)", np.hstack([loud(L), h]), fe3),
              ("E + fouled pitch speed/movement vs earlier-days norm, location", np.hstack([loud(L), h, qual(L)]), fe3),
              ("F + inning, TTO, outs, bases, score, side", np.hstack([loud(L), h, qual(L), gstate(L)]), fe3),
              ("G F with pitcher x class FE", np.hstack([loud(L), h, qual(L), gstate(L)]),
               [L.st, L.pitcher.astype(str) + L.cls, L.batter]),
              ("H NOTES adaptivity: D + class whiffs/hard hits tonight, pre-PA use", np.hstack([loud(L), h, tonight(L)]), fe3),
              ("I NOTES night: D + game FE", np.hstack([loud(L), h]), fe3 + [L.game_pk]),
              ("J NOTES night: D + pitcher-game FE", np.hstack([loud(L), h]), [L.st, L.batter, L.pitcher.astype(str) + "_" + L.game_pk.astype(str)])]
    for lab, X, fe in ladder:
        r = R.fe_ols(L.rep, X, fe, L.game_pk); row(lab, R.coef(r), r["n"])
    m = L.ptype.isin(R.SCREEN_CLASSES) & L.nx_type.isin(R.SCREEN_CLASSES)
    Lm = L[m]; r = R.fe_ols(Lm.rep, np.hstack([loud(Lm), R.history(Lm)]), [Lm.st, Lm.pitcher, Lm.batter], Lm.game_pk)
    row("D with the screen's class list (FA/KN/EP dropped)", R.coef(r), r["n"])
    Ln = L[L.pre_n >= R.WINDOW_MIN]
    r = R.fe_ols(Ln.pre_dev, np.hstack([loud(Ln), R.history(Ln)]), [Ln.st, Ln.pitcher, Ln.batter, Ln.game_pk], Ln.game_pk)
    row("N1 night control with game FE (dev only)", R.coef(r), r["n"])
    # balance within strata (cell-weighted loud minus soft)
    print("  balance, loud minus soft within strata (cell-weighted):")
    bev = f.groupby("batter").launch_speed.mean()   # batter's mean foul EV this season (describe only)
    L["bev"] = L.batter.map(bev)
    for c in ["looks", "run", "pnum", "prior_f2", "use", "dv", "dmov", "heart", "wh_tn", "hh_tn", "pre_dev", "bat_speed", "bev"]:
        x = L[L[c].notna()]; t = x.groupby(["st", "arm"])[c].agg(["mean", "size"]).unstack().dropna()
        if t.empty: continue
        n1, n0 = t[("size", "loud")], t[("size", "soft")]; w = n1 * n0 / (n1 + n0)
        print(f"     {c:10s} {((t[('mean', 'loud')] - t[('mean', 'soft')]) * w).sum() / w.sum():+.3f}  (soft mean {x[x.arm == 'soft'][c].mean():.3f})")

    R.print_reads(f, row)   # S1-S3, N1 and the describe-only extras, exactly as judge.py prints them
    # split-half across pitchers (is there a personal trait? framing only)
    rng = np.random.default_rng(3); Lh = L.copy(); Lh["h"] = rng.integers(0, 2, len(Lh))
    Lh["res"] = Lh.rep - Lh.groupby("st").rep.transform("mean")
    t = Lh.groupby(["pitcher", "h", "arm"]).res.agg(["mean", "size"]).unstack(["h", "arm"])
    sz = t["size"].fillna(0); ok = (sz >= 8).all(axis=1)
    a = (t["mean"][(0, "loud")] - t["mean"][(0, "soft")])[ok]; b = (t["mean"][(1, "loud")] - t["mean"][(1, "soft")])[ok]
    print(f"  pitcher split-half r of the loud-soft gap: {np.corrcoef(a, b)[0, 1]:+.3f} (pitchers {int(ok.sum())})")
    print(f"  [{y} done in {time.time() - t0:.0f}s, peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB]")

print(f"\nvariants printed by this script (per season): {len(VARIANTS) // max(len(SEASONS), 1)}")

# ---------------- pooled development estimates and the power quoted in PREREG.md
if len(FROZEN) == 2:
    keys = ["primary", "placebo2", "loud_med", "med_soft", "noev", "trans"]
    pooled = {}
    for k in keys:
        w = np.array([1 / FROZEN[y][k][1] ** 2 for y in FROZEN]); e = np.array([FROZEN[y][k][0] for y in FROZEN])
        pooled[k] = float((w * e).sum() / w.sum()); se = float(np.sqrt(1 / w.sum()))
        print(f"pooled 2023-24 {k:9s} {pooled[k]:+6.2f} [{pooled[k] - 1.96 * se:+6.2f}, {pooled[k] + 1.96 * se:+6.2f}]")
    for y in FROZEN:
        o = FROZEN[y]
        print(f"power with {y}'s one-season covariance: at the pooled estimates {R.joint_power(o, pooled)[0]:.3f} "
              f"(parts {({k: round(v, 3) for k, v in R.joint_power(o, pooled)[1].items()})}); "
              f"same with a true placebo of 0: {R.joint_power(o, {**pooled, 'placebo2': 0.0})[0]:.3f}")
        for tv in (-5.0, -4.0):
            sh = {**pooled, "primary": tv, "loud_med": pooled["loud_med"] + tv - pooled["primary"]}
            print(f"    if the true primary were {tv:+.1f} (loud-med moved with it): {R.joint_power(o, sh)[0]:.3f}; "
                  f"primary condition alone {R.joint_power(o, sh)[1]['primary']:.3f}")
