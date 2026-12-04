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
    o = R.frozen_tests(f)
    print("\nFROZEN TESTS (points of next-pitch same-class rate; 95% CI, game-clustered CR1)")
    row("gate 2: no exit speed minus soft (|est| <= 2)", o["noev"])
    row("PRIMARY: loud minus soft (<= -4, upper < 0)", o["primary"], o["n_primary"][2])
    print(f"      loud {o['n_primary'][0]:,}  soft {o['n_primary'][1]:,}  games {o['n_primary'][3]:,}")
    row("placebo: two pitches before the foul same class (|est| <= 2)", o["placebo2"], o["n_placebo2"])
    row("dose: loud minus medium (upper < 0)", o["loud_med"])
    row("dose: medium minus soft (est <= 0)", o["med_soft"])
    print(f"  conditions: gate_noev {o['c_gate_noev']}  primary {o['c_primary']}  placebo {o['c_placebo']} "
          f"(gap {o['primary'][0] - o['placebo2'][0]:+.2f})  dose {o['c_dose']}  -> {o['verdict']}")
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
    r = R.fe_ols(L.rep_t, np.hstack([loud(L), h]), fe3, L.game_pk); row("S1 outcome = exact pitch type (secondary)", R.coef(r))
    m = L.ptype.isin(R.SCREEN_CLASSES) & L.nx_type.isin(R.SCREEN_CLASSES)
    Lm = L[m]; r = R.fe_ols(Lm.rep, np.hstack([loud(Lm), R.history(Lm)]), [Lm.st, Lm.pitcher, Lm.batter], Lm.game_pk)
    row("D with the screen's class list (FA/KN/EP dropped)", R.coef(r), r["n"])
    for c in R.GROUPS:
        Lc = L[L.cls == c]; r = R.fe_ols(Lc.rep, np.hstack([loud(Lc), R.history(Lc)]), [Lc.st, Lc.pitcher, Lc.batter], Lc.game_pk)
        row(f"S2 class split: {c} (secondary)", R.coef(r), r["n"])

    print("\nPLACEBOS AND NEGATIVE CONTROLS")
    r, _ = R.m_placebo1_h3(f); row("S3 H3 pre-foul placebo, no prev stratum (selection, absorbed)", R.coef(r), r["n"])
    Ln = L[L.pre_n >= R.WINDOW_MIN]
    r = R.fe_ols(Ln.pre_dev, np.hstack([loud(Ln), R.history(Ln)]), [Ln.st, Ln.pitcher, Ln.batter], Ln.game_pk)
    row("N1 night: fouled class use vs norm, last 15 pitches before PA", R.coef(r), r["n"])
    r = R.fe_ols(Ln.pre_dev, np.hstack([loud(Ln), R.history(Ln)]), [Ln.st, Ln.pitcher, Ln.batter, Ln.game_pk], Ln.game_pk)
    row("N1 with game FE", R.coef(r), r["n"])
    # balance within strata (cell-weighted loud minus soft)
    print("  balance, loud minus soft within strata (cell-weighted):")
    bev = f.groupby("batter").launch_speed.mean()   # batter's mean foul EV this season (describe only)
    L["bev"] = L.batter.map(bev)
    for c in ["looks", "run", "pnum", "prior_f2", "use", "dv", "dmov", "heart", "wh_tn", "hh_tn", "pre_dev", "bat_speed", "bev"]:
        x = L[L[c].notna()]; t = x.groupby(["st", "arm"])[c].agg(["mean", "size"]).unstack().dropna()
        if t.empty: continue
        n1, n0 = t[("size", "loud")], t[("size", "soft")]; w = n1 * n0 / (n1 + n0)
        print(f"     {c:10s} {((t[('mean', 'loud')] - t[('mean', 'soft')]) * w).sum() / w.sum():+.3f}  (soft mean {x[x.arm == 'soft'][c].mean():.3f})")

    # ---------------- describe-only
    print("\nDESCRIBE-ONLY")
    r, Ld = R.m_dose7(f)
    print("  seven-bin dose (each minus soft <= 75), primary spec: " +
          "  ".join(f"{lab}: {100 * r['b'][j]:+.1f}+-{196 * r['se'][j]:.1f}" for j, lab in enumerate(R.DOSE_LABELS)))
    print("  bin sizes: " + "  ".join(f"{lab}: {(Ld.dose == lab).sum():,}" for lab in R.DOSE_LABELS))
    for arm_ in ("loud", "soft"):
        A = f[f.arm == arm_].reset_index(drop=True)
        A["k_next"] = A.nx_event.isin(["strikeout", "strikeout_double_play"]).astype(float)
        A["wh_next"] = A.nx_desc.isin(R.WHIFF).astype(float)
        for yv, lab in (("k_next", "strikeout on next pitch"), ("wh_next", "whiff on next pitch"), ("nx_dre", "next pitch run value (bat side)")):
            B = A[A[yv].notna()]
            r = R.fe_ols(B[yv], np.column_stack([B.rep.to_numpy(float), R.history(B)]), [B.st, B.pitcher], B.game_pk)
            row(f"after {arm_}: repeat minus switch, {lab}", R.coef(r), r["n"])
    S = L[L.bat_speed.notna()].reset_index(drop=True)
    if len(S) > 3000:
        X = np.hstack([loud(S), R.dummies(pd.qcut(S.bat_speed, 5, labels=False)), R.history(S)])
        r = R.fe_ols(S.rep, X, [S.st, S.pitcher, S.batter], S.game_pk); row("loud minus soft holding bat-speed quintile", R.coef(r), r["n"])
        S["fast"] = (S.bat_speed >= S.bat_speed.quantile(.6)).astype(float)
        for arm_ in ("loud", "soft"):
            T = S[S.arm == arm_]
            r = R.fe_ols(T.rep, np.column_stack([T.fast, R.history(T)]), [T.st, T.pitcher], T.game_pk)
            row(f"top-40% bat speed minus rest, within {arm_} fouls", R.coef(r), r["n"])
    C = f[f.intercept_ball_minus_batter_pos_y_inches.notna() & f.arm.isin(["loud", "med", "soft"])].reset_index(drop=True)
    if len(C) > 5000:
        C["dq"] = pd.qcut(C.intercept_ball_minus_batter_pos_y_inches, 5, labels=False)
        evd = R.dummies(pd.cut(C.launch_speed, [0, 75, 85, 95, 200], labels=False))
        X = np.column_stack([(C.dq == 0).to_numpy(float), evd, R.history(C)])
        r = R.fe_ols(C.rep, X, [C.st, C.pitcher, C.batter], C.game_pk); row("deepest-contact fifth minus rest, holding EV bin", R.coef(r), r["n"])
        X = np.column_stack([(C.launch_speed >= R.LOUD_MIN).to_numpy(float), R.dummies(C.dq), R.history(C)])
        r = R.fe_ols(C.rep, X, [C.st, C.pitcher, C.batter], C.game_pk); row("loud minus rest, holding contact-depth quintile", R.coef(r), r["n"])
    # split-half across pitchers (is there a personal trait? framing only)
    rng = np.random.default_rng(3); Lh = L.copy(); Lh["h"] = rng.integers(0, 2, len(Lh))
    Lh["res"] = Lh.rep - Lh.groupby("st").rep.transform("mean")
    t = Lh.groupby(["pitcher", "h", "arm"]).res.agg(["mean", "size"]).unstack(["h", "arm"])
    sz = t["size"].fillna(0); ok = (sz >= 8).all(axis=1)
    a = (t["mean"][(0, "loud")] - t["mean"][(0, "soft")])[ok]; b = (t["mean"][(1, "loud")] - t["mean"][(1, "soft")])[ok]
    print(f"  pitcher split-half r of the loud-soft gap: {np.corrcoef(a, b)[0, 1]:+.3f} (pitchers {int(ok.sum())})")
    print(f"  [{y} done in {time.time() - t0:.0f}s, peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB]")

print(f"\nvariants printed by this script (per season): {len(VARIANTS) // max(len(SEASONS), 1)}")
