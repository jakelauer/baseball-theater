"""R05 frozen judge. Runs the pre-registered test on one season and prints PASS or FAIL with the numbers.

  python3 poc/analytics-team/pocs/R05/judge.py 2026        # the judge (lead only, after PREREG.md is committed)
  python3 poc/analytics-team/pocs/R05/judge.py 2025        # dry run on a development season

Order of work (frozen):
  1. swing / whiff for every pitch from the frozen action map (r05.attach_act: Savant `description` through 2025;
     Stats API `desc` then `call` for 2026), before any outcome is computed;
  2. data gates (exit 2, INVALID, no verdict);
  3. location gates on the coordinates actually used (raw-feed rebuild at the front of the plate when
     $LAB/statsapi_raw_1_<season>/DONE exists, else the extract's px / pz). If they fail, every model drops the
     current-pitch location controls and the middle-of-box read is INVALID; the verdict still stands;
  4. r05.analyze and r05.verdict.
Exit code: 0 PASS, 1 FAIL, 2 INVALID. Frozen: variant "fine", cells c06.CELL, 1,000 game-bootstrap reps, seed 6.
Nothing here may change after PREREG.md is committed.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import r05, c06

B, SEED = 1000, 6
BOX_SHARE_DEV, BOX_SHARE_TOL = 0.466, 0.05      # 2025 Savant share of located pitches inside the fixed box (C06)


def integrity(d):
    """Frozen data gates. Returns (data_ok, loc_ok)."""
    n = len(d); typed = d.ti >= 0
    act_na = float(pd.isna(d.act[typed]).mean())
    both = d.act.notna() & d.act_call.notna()
    disagree = float((d.act[both] != d.act_call[both]).mean()) if both.any() else 0.0
    sw = d[d.swing]; wr = float(sw.whiff.mean()) if len(sw) else np.nan
    u = r05.dose_units(r05.base_units(d))
    loc = d[["px", "pz"]].dropna(); share = float(c06.in_box(loc.px, loc.pz).mean()) if len(loc) else np.nan
    print(f"actions: " + ", ".join(f"{k} {v}" for k, v in pd.Series(d.act).fillna("none").value_counts().items())
          + f"; typed pitches with no action {act_na:.4f}; desc vs call disagree {disagree:.4f} of {int(both.sum())} (Stats API seasons only)")
    print(f"data: {n} pitches, typed {float(typed.mean()):.3f}, league whiff/swing {wr:.3f}; units (swings, dose >= 1) {len(u)}")
    print(f"location: {d.attrs.get('loc_src')}; located {len(loc) / max(n, 1):.3f}; share in fixed box {share:.3f}")
    data = {"rows >= 300000": n >= 300000, "typed share >= 0.95": float(typed.mean()) >= 0.95,
            "typed pitches with no action <= 0.02": act_na <= 0.02, "desc vs call disagreement <= 0.01": disagree <= 0.01,
            "league whiff/swing in [0.15, 0.35]": 0.15 <= wr <= 0.35, "primary units >= 20000": len(u) >= 20000}
    locg = {"located share >= 0.95": len(loc) / max(n, 1) >= 0.95,
            f"share in fixed box within {BOX_SHARE_DEV} +- {BOX_SHARE_TOL}": abs(share - BOX_SHARE_DEV) <= BOX_SHARE_TOL}
    for k, v in {**data, **locg}.items(): print(f"  gate {k}: {'ok' if v else 'FAILED'}")
    return all(data.values()), all(locg.values())


def report(R, V, loc_ok=True):
    """Print every frozen read. Values in whiff points (swings and misses per 100 swings)."""
    p = R["primary"]
    print(f"\nPRIMARY  share of earlier type-looks swung at (all swung minus all taken, same exact dose): {r05.fmt(p, 'shr')}"
          f"   (pass: <= -1.50, interval below 0)")
    print(f"  dose dummies vs 1 look: " + ", ".join(f"{k} {p[k][0] * 100:+.2f}" for k in r05.DOSE_D)
          + f"; units {R['n_dose1']:,}; dropped constant columns: {p['_dropped'] or 'none'}")
    s = R["secondary"]
    print(f"S1 log half-gap (swung minus taken slope / 2, per log unit): {r05.fmt(s, 'l_dif')}   (secondary pass: <= -0.70, interval below 0; must be negative for the primary to pass)")
    rt = r05.ratio(R)
    print(f"S3 per-log-unit slopes: swung {rt['b_sw'] * 100:+.2f}, taken {rt['b_tk'] * 100:+.2f}; ratio {rt['ratio']:.2f} "
          f"(bootstrap 2.5/50/97.5: {rt['q'][0]:.2f} / {rt['q'][1]:.2f} / {rt['q'][2]:.2f}; draws with taken slope >= 0: {rt['tk_nonneg']:.3f})")
    m = R["mid"]
    print(f"S2 middle-of-box robustness (earlier looks with |x| < 0.55, 1.9 < z < 3.1 only): {r05.fmt(m, 'shr')}"
          + ("" if loc_ok else "   INVALID (location gates failed)"))
    print("PLACEBOS (gating)")
    a = p["o_dif"]; print(f"  (a) other-type swung-minus-taken half-gap, in the primary model: {r05.fmt(p, 'o_dif')}   (fails only if interval below 0)")
    f = R["future"]
    print(f"  (b) future diet, trip-2 units: later-PA half-gap {r05.fmt(f, 'f_dif')}; past half-gap in that model {f['l_dif'][0] * 100:+.2f}"
          f"   (fails only if interval below 0; a positive value is reported, not failed)")
    nb = R["neighbour"]
    own = nb["l_dif"][0]; opp = np.sign(nb["nb_dif"][0]) != np.sign(own)
    print(f"  (c) neighbour (previous hitter) half-gap: {r05.fmt(nb, 'nb_dif')}; own half-gap in that model {own * 100:+.2f}"
          f"   (fails only if same sign and >= half the own size){'; opposite sign, unexplained' if opp else ''}")
    print(f"      screen's literal band, interval within +-1.00 (reported, not gating): {'inside' if V['nb_band_literal'] else 'outside'}")
    c = R["cats"]
    print("DESCRIPTIVE")
    print(f"  four categories, shares of earlier looks vs taken outside the box: swung-in {r05.fmt(c, 's_swin')}")
    print(f"    swung-out {c['s_swout'][0] * 100:+.2f} [{c['s_swout'][1] * 100:+.2f}, {c['s_swout'][2] * 100:+.2f}], "
          f"taken-in {c['s_tkin'][0] * 100:+.2f} [{c['s_tkin'][1] * 100:+.2f}, {c['s_tkin'][2] * 100:+.2f}]; "
          f"look mix " + ", ".join(f"{k} {v:.3f}" for k, v in R["cat_share"].items()))
    print(f"  no batter controls: {r05.fmt(R['nobat'], 'shr')}")
    print("GATES: " + "; ".join(f"{k} {'ok' if v else 'FAILED'}" for k, v in V["gates"].items()))
    print("SECONDARY: " + ("PASS" if V["secondary_pass"] else "FAIL") + " (" + "; ".join(f"{k} {'ok' if v else 'no'}" for k, v in V["secondary_gates"].items()) + ")")


def main(season):
    t0 = time.time()
    d = r05.build(season, raw_plate=True)
    data_ok, loc_ok = integrity(d)
    if not data_ok:
        print(f"R05 {season}: INVALID (data gate failed; no verdict)"); return 2
    if not loc_ok: print("location gates failed: models run without the current-pitch location controls (pre-registered fallback)")
    R = r05.analyze(d, loc=loc_ok, B=B, seed=SEED)
    # Build adversary fix (verify/R05): a NaN in the primary or placebo bounds is INVALID, never FAIL or PASS.
    bounds = [x for k in ("shr", "o_dif") for x in R["primary"][k]] + list(R["future"]["f_dif"]) + list(R["neighbour"]["nb_dif"])
    if not np.all(np.isfinite(bounds)):
        print(f"R05 {season}: INVALID (non-finite estimate or interval; no verdict)"); return 2
    V = r05.verdict(R)
    report(R, V, loc_ok)
    p = R["primary"]["shr"]
    print(f"\nR05 {season}: {'PASS' if V['pass'] else 'FAIL'}  primary {p[0] * 100:+.2f} [{p[1] * 100:+.2f}, {p[2] * 100:+.2f}] "
          f"whiff pts, eff n {R['primary']['_eff']:,}  ({time.time() - t0:.0f}s)")
    return 0 if V["pass"] else 1


if __name__ == "__main__":
    # Build adversary fix (verify/R05): any crash exits 2 (error, no verdict), so a traceback is never read as FAIL (1).
    yr = int(sys.argv[1])
    try:
        sys.exit(main(yr))
    except SystemExit:
        raise
    except Exception:
        import traceback
        traceback.print_exc()
        print(f"R05 {yr}: INVALID (crash; no verdict)")
        sys.exit(2)
