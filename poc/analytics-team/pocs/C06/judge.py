"""C06 frozen judge. Runs the pre-registered test on one season and prints each co-primary's PASS or FAIL.

  python3 poc/analytics-team/pocs/C06/judge.py 2026        # the judge (lead only, after PREREG.md is committed)
  python3 poc/analytics-team/pocs/C06/judge.py 2025        # dry run on a development season

Two co-primaries, Holm at familywise alpha 0.05 (c06.verdict):
  A  whiff per swing, first look minus 3+ looks: >= +2.0 points, Holm interval above zero, P1 ok, neighbour ok.
  B  swing rate inside the fixed box, first look minus 3+ looks: <= -4.0 points, Holm interval below zero, neighbour ok.
Exit code: 0 both pass, 3 exactly one passes, 1 neither, 2 INVALID (a shared data gate failed; no verdict).
Co-primary B alone is INVALID (no verdict for B; A is still judged, with Holm as frozen) if its location gates fail.
B's location: when $LAB/statsapi_raw_1_<season>/ holds a DONE file, each pitch's plate location is rebuilt at the
front of the plate (Savant's plane) from its 9-number path (c06.use_raw_plate); otherwise the extract's px / pz.
The box-share gate is kept as a sanity check on whichever coordinates are used.
Frozen: variant "fine", model c06.PRIMARY_X, cells c06.CELL, 1,000 game-bootstrap reps, seed 6.
Nothing here may change after PREREG.md is committed.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import c06

VARIANT, B, SEED = "fine", 1000, 6
BOX_SHARE_DEV, BOX_SHARE_TOL = 0.466, 0.05     # 2025 Savant share of located pitches inside the fixed box


def integrity(d):
    """Frozen data gates, checked before any treated-vs-control number. Returns (shared_ok, box_ok)."""
    n = len(d); typed = float((d.ti >= 0).mean()); cls_na = float(d.cls.isna().mean())
    sw = d[d.swing]; wr = float(sw.whiff.mean()) if len(sw) else np.nan
    s = c06.primary_units(d); nt, nc = int(s.treat.sum()), int((1 - s.treat).sum())
    t = c06.primary_units(d, swings=False); bx = t[t.box.eq(1)]; bt, bc = int(bx.treat.sum()), int((1 - bx.treat).sum())
    loc = d[["px", "pz"]].dropna(); share = float(c06.in_box(loc.px, loc.pz).mean()) if len(loc) else np.nan
    shared = {"rows >= 300000": n >= 300000, "typed share >= 0.95": typed >= 0.95, "cls missing <= 0.02": cls_na <= 0.02,
              "league whiff/swing in [0.15, 0.35]": 0.15 <= wr <= 0.35, "A: treated swings >= 3000": nt >= 3000, "A: control swings >= 3000": nc >= 3000}
    box = {"B: located share >= 0.95": len(loc) / max(n, 1) >= 0.95,
           f"B: share in fixed box within {BOX_SHARE_DEV} +- {BOX_SHARE_TOL}": abs(share - BOX_SHARE_DEV) <= BOX_SHARE_TOL,
           "B: treated box pitches >= 3000": bt >= 3000, "B: control box pitches >= 3000": bc >= 3000}
    print(f"data: {n} pitches, typed {typed:.3f}, cls missing {cls_na:.4f}, league whiff/swing {wr:.3f}; A units {nt} vs {nc}; B units {bt} vs {bc}")
    print(f"location: px q05/q50/q95 {np.round(loc.px.quantile([.05, .5, .95]).to_numpy(), 2)}, "
          f"pz {np.round(loc.pz.quantile([.05, .5, .95]).to_numpy(), 2)}, share in fixed box {share:.3f}")
    for k, v in {**shared, **box}.items(): print(f"  gate {k}: {'ok' if v else 'FAILED'}")
    return all(shared.values()), all(box.values())


def main(season):
    t0 = time.time()
    d = c06.build(season, VARIANT)
    d, loc_src = c06.use_raw_plate(d, season)     # B's location at the development plane when raw feeds are complete
    print(f"co-primary B location source: {loc_src}")
    shared_ok, box_ok = integrity(d)
    if not shared_ok:
        print(f"C06 {season}: INVALID (shared data gate failed; no verdict)"); return 2
    R = c06.analyze(d, B=B, seed=SEED, full=True)
    V = c06.verdict(R); a, b = V["A_whiff"], V["B_box"]
    if not box_ok: b["pass"] = None
    flag = lambda bad: "FLAG" if bad else "ok"
    pct = lambda x: f"{x * 100:+.2f}"
    print("\nHolm order: " + ", ".join(f"{k} (tested {v['order']}, {v['level'] * 100:.1f}% interval)" for k, v in sorted(V.items(), key=lambda kv: kv[1]["order"])))
    print(f"CO-PRIMARY A  whiff per swing, never shown this type in earlier PAs tonight minus shown 3+ times: {pct(a['est'])} pts "
          f"[{pct(a['lo'])}, {pct(a['hi'])}] ({a['level'] * 100:.1f}%)  (pass: >= +2.00, interval above 0, P1 ok, neighbour ok)")
    print(f"  raw rates: first look {R['raw'][0]:.3f}, 3+ looks {R['raw'][1]:.3f}; swings {R['n_treated']} vs {R['n_control']}; games {R['primary']['_games']}")
    print(f"  P1 other-type dose: {pct(a['p1_other'])} [{pct(a['p1_lo'])}, {pct(a['p1_hi'])}] per log unit; same-type in that model {pct(a['p1_treat'])} -> {'ok' if a['p1_ok'] else 'FAILED'}")
    print(f"  neighbour: {pct(a['nb'])} vs own {pct(a['nb_own'])} -> {'ok' if a['nb_ok'] else 'FAILED'} "
          f"(fails only if same sign and >= half the size){'; opposite sign, unexplained' if np.sign(a['nb']) != np.sign(a['nb_own']) else ''}")
    print(f"CO-PRIMARY B  swing rate inside the fixed box, first look minus 3+ looks (n {R['box_n'][0]} vs {R['box_n'][1]}): {pct(b['est'])} pts "
          f"[{pct(b['lo'])}, {pct(b['hi'])}] ({b['level'] * 100:.1f}%)  (pass: <= -4.00, interval below 0, neighbour ok)")
    print(f"  neighbour: {pct(b['nb'])} vs own {pct(b['nb_own'])} -> {'ok' if b['nb_ok'] else 'FAILED'}"
          f"{'; opposite sign, unexplained' if np.sign(b['nb']) != np.sign(b['nb_own']) else ''}")
    p2 = R["p2"]["oth_treat"]; spd = R["nc_speed"]["treat"]; nbx = R["nc_box"]["treat"]
    print("REPORTED CHECKS (not gating)")
    print(f"  P2 other-type binary placebo (expect interval to include 0): {c06.fmt(R['p2'], 'oth_treat')} -> {flag(not p2[1] <= 0 <= p2[2])}")
    print(f"  NC speed vs his own tonight (expect |diff| < 0.1 mph): {c06.fmt(R['nc_speed'], 'treat', 1.0, 'mph')} -> {flag(abs(spd[0]) >= 0.1)}")
    print(f"  NC share in fixed box (expect interval to include 0): {c06.fmt(R['nc_box'], 'treat')} -> {flag(not nbx[1] <= 0 <= nbx[2])}")
    print("SECONDARY (not gating)")
    f = R["iv_first"]["z_plan"]
    print(f"  S1 plan-instrument 2SLS: {c06.fmt(R['iv'], 'first')}  (first stage t {f[0] / f[3]:.1f}; same-sample OLS {c06.fmt(R['iv_ols'], 'first')})")
    print(f"  S2 continuous: {c06.fmt(R['cont'], 'l_dose')} per log unit of earlier dose (expect < 0); other-type {c06.fmt(R['cont'], 'l_other')}")
    print(f"  descriptive: screen's exact covariates {c06.fmt(R['screen'], 'treat')}")
    if "dre" in R: print(f"  descriptive: run value {c06.fmt(R['dre'], 'treat', 1000.0, 'milliruns/pitch')}")
    else: print("  descriptive: run value n/a (no dre in this season)")
    word = lambda p: "INVALID" if p is None else ("PASS" if p else "FAIL")
    print(f"\nC06 {season}: A whiff {word(a['pass'])} ({pct(a['est'])} [{pct(a['lo'])}, {pct(a['hi'])}]); "
          f"B box swing {word(b['pass'])} ({pct(b['est'])} [{pct(b['lo'])}, {pct(b['hi'])}])  ({time.time() - t0:.0f}s)")
    n_pass = int(bool(a["pass"])) + int(bool(b["pass"]))
    return {2: 0, 1: 3, 0: 1}[n_pass]


if __name__ == "__main__":
    sys.exit(main(int(sys.argv[1])))
