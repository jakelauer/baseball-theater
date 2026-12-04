"""C06 frozen judge. Runs the pre-registered test on one season and prints PASS or FAIL with the numbers.

  python3 poc/analytics-team/pocs/C06/judge.py 2026        # the judge (lead only, after PREREG.md is committed)
  python3 poc/analytics-team/pocs/C06/judge.py 2025        # dry run on a development season

Exit code: 0 PASS, 1 FAIL, 2 INVALID (a data-integrity gate failed; no verdict, the lead decides).
Frozen: variant "fine", model c06.PRIMARY_X, cells c06.CELL, 1,000 game-bootstrap reps, seed 6, pass rule
c06.verdict. Nothing here may change after PREREG.md is committed.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import c06

VARIANT, B, SEED = "fine", 1000, 6
S3_MARK = -0.040     # secondary S3: in-box swing rate, first look minus 3+ looks, at most -4.0 points, interval below zero


def integrity(d, R=None):
    """Frozen data gates. Checked before any treated-vs-control number is computed."""
    n = len(d); typed = float((d.ti >= 0).mean()); cls_na = float(d.cls.isna().mean())
    sw = d[d.swing]; wr = float(sw.whiff.mean()) if len(sw) else np.nan
    s = c06.primary_units(d); nt, nc = int(s.treat.sum()), int((1 - s.treat).sum())
    gates = {"rows >= 300000": n >= 300000, "typed share >= 0.95": typed >= 0.95, "cls missing <= 0.02": cls_na <= 0.02,
             "league whiff/swing in [0.15, 0.35]": 0.15 <= wr <= 0.35, "treated swings >= 3000": nt >= 3000, "control swings >= 3000": nc >= 3000}
    print(f"data: {n} pitches, typed {typed:.3f}, cls missing {cls_na:.4f}, league whiff/swing {wr:.3f}, treated {nt}, control {nc}")
    loc = d[["px", "pz"]].dropna()
    print(f"location scale (information only): px q05/q50/q95 {np.round(loc.px.quantile([.05, .5, .95]).to_numpy(), 2)}, "
          f"pz {np.round(loc.pz.quantile([.05, .5, .95]).to_numpy(), 2)}, share in fixed box {float(c06.in_box(loc.px, loc.pz).mean()):.3f} "
          f"(2025 Savant: 0.466; a gap over 0.05 means S3 needs the lead's scrutiny)")
    for k, v in gates.items(): print(f"  gate {k}: {'ok' if v else 'FAILED'}")
    return all(gates.values())


def main(season):
    t0 = time.time()
    d = c06.build(season, VARIANT)
    if not integrity(d):
        print(f"C06 {season}: INVALID (data gate failed; no verdict)"); return 2
    R = c06.analyze(d, B=B, seed=SEED, full=True)
    ok, v = c06.verdict(R)
    print(f"\nPRIMARY  whiff per swing, never shown this type in earlier PAs tonight minus shown 3+ times: "
          f"{v['est'] * 100:+.2f} pts [{v['lo'] * 100:+.2f}, {v['hi'] * 100:+.2f}]  (pass: >= +2.00 and lower bound > 0)")
    print(f"  raw rates: first look {R['raw'][0]:.3f}, 3+ looks {R['raw'][1]:.3f}; swings {R['n_treated']} vs {R['n_control']}; games {R['primary']['_games']}")
    print(f"P1 (gating) other-type dose: {v['p1_other'] * 100:+.2f} [{v['p1_lo'] * 100:+.2f}, {v['p1_hi'] * 100:+.2f}] per log unit; "
          f"same-type in that model {v['p1_treat'] * 100:+.2f} -> {'ok' if v['p1_ok'] else 'FAILED'}")
    nb = R["p3_nb"]["nb_first"]
    print(f"P3 neighbour placebo (fails only if > 0 with lower bound > 0): {c06.fmt(R['p3_nb'], 'nb_first')} -> {'FLAG' if nb[1] > 0 else 'ok'}")
    flag = lambda bad: "FLAG" if bad else "ok"
    p2 = R["p2"]["oth_treat"]; spd = R["nc_speed"]["treat"]; nbx = R["nc_box"]["treat"]; p3b = R["p3b_box_nb"]["nb_first"]
    print(f"P2 other-type binary placebo (expect interval to include 0): {c06.fmt(R['p2'], 'oth_treat')} -> {flag(not p2[1] <= 0 <= p2[2])}")
    print(f"NC speed vs his own tonight (expect |diff| < 0.1 mph): {c06.fmt(R['nc_speed'], 'treat', 1.0, 'mph')} -> {flag(abs(spd[0]) >= 0.1)}")
    print(f"NC share in fixed box (expect interval to include 0): {c06.fmt(R['nc_box'], 'treat')} -> {flag(not nbx[1] <= 0 <= nbx[2])}")
    print(f"P3b neighbour placebo on S3 (fails only if < 0 with upper bound < 0): {c06.fmt(R['p3b_box_nb'], 'nb_first')} -> {flag(p3b[2] < 0)}")
    print("SECONDARY (not gating)")
    f = R["iv_first"]["z_plan"]
    print(f"  S1 plan-instrument 2SLS: {c06.fmt(R['iv'], 'first')}  (first stage t {f[0] / f[3]:.1f}; same-sample OLS {c06.fmt(R['iv_ols'], 'first')})")
    print(f"  S2 continuous: {c06.fmt(R['cont'], 'l_dose')} per log unit of earlier dose (expect < 0)")
    s3 = R["s3_box_swing"]["treat"]; s3ok = s3[0] <= S3_MARK and s3[2] < 0
    print(f"  S3 fixed-box swing rate, first look minus 3+ looks (n {R['box_n'][0]} vs {R['box_n'][1]}): {c06.fmt(R['s3_box_swing'], 'treat')} "
          f"-> {'meets' if s3ok else 'misses'} its mark (<= -4.00, upper bound < 0)")
    print(f"  descriptive: screen's exact covariates {c06.fmt(R['screen'], 'treat')}")
    if "dre" in R: print(f"  descriptive: run value {c06.fmt(R['dre'], 'treat', 1000.0, 'milliruns/pitch')}")
    else: print("  descriptive: run value n/a (no dre in this season)")
    print(f"\nC06 {season}: {'PASS' if ok else 'FAIL'}  est {v['est'] * 100:+.2f} pts [{v['lo'] * 100:+.2f}, {v['hi'] * 100:+.2f}], "
          f"P1 {'ok' if v['p1_ok'] else 'failed'}  ({time.time() - t0:.0f}s)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1])))
