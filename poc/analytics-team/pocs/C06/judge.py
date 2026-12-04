"""C06 frozen judge. Runs the pre-registered test on one season and prints each co-primary's PASS or FAIL.

  python3 poc/analytics-team/pocs/C06/judge.py 2026        # the judge (lead only, after PREREG.md is committed)
  python3 poc/analytics-team/pocs/C06/judge.py 2025        # dry run on a development season

Two co-primaries, Holm at familywise alpha 0.05 (c06.verdict):
  A  whiff per SWING, first look minus 3+ looks: >= +2.0 points, Holm interval above zero, P1 ok, neighbour ok.
  B  swing rate inside the fixed box, first look minus 3+ looks: <= -4.0 points, Holm interval below zero, neighbour ok.
Exit code: 0 both pass, 3 exactly one passes, 1 neither, 2 INVALID or error (a shared data gate failed, or
the script raised: no verdict). Never read a crash as a FAIL: every exception exits 2.
Co-primary B alone is INVALID (no verdict for B) if its location gates fail; A is then tested alone at 97.5%,
and no location fit is run.
B's location: when $LAB/statsapi_raw_1_<season>/ holds a DONE file, each pitch's plate location is rebuilt at the
front of the plate (Savant's plane) from its 9-number path (c06.use_raw_plate); otherwise the extract's px / pz.
The box-share gate is kept as a sanity check on whichever coordinates are used (it catches gross failures only:
a mid-plate plane moves the 2025 share just from 0.466 to 0.450).
Frozen: variant "fine", model c06.PRIMARY_X, cells c06.CELL, 1,000 game-bootstrap reps, seed 6.
Nothing here may change after PREREG.md is committed.
"""
import os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import c06

VARIANT, B, SEED = "fine", 1000, 6
BOX_SHARE_DEV, BOX_SHARE_TOL = 0.466, 0.05     # 2025 Savant share of located pitches inside the fixed box
NB_NOTE = "within the spread of lineup-offset placebos (-7 to +7 points in development)"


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
           f"B: share in fixed box within {BOX_SHARE_DEV} +- {BOX_SHARE_TOL}": bool(abs(share - BOX_SHARE_DEV) <= BOX_SHARE_TOL),
           "B: treated box pitches >= 3000": bt >= 3000, "B: control box pitches >= 3000": bc >= 3000}
    print(f"data: {n} pitches, typed {typed:.3f}, cls missing {cls_na:.4f}, league whiff/swing {wr:.3f}; A units {nt} vs {nc}; B units {bt} vs {bc}")
    if len(loc):
        print(f"location: px q05/q50/q95 {np.round(loc.px.quantile([.05, .5, .95]).to_numpy(), 2)}, "
              f"pz {np.round(loc.pz.quantile([.05, .5, .95]).to_numpy(), 2)}, share in fixed box {share:.3f}")
    else: print("location: no located pitches")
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
    R = c06.analyze(d, B=B, seed=SEED, full=True, box_valid=box_ok)
    V = c06.verdict(R, box_valid=box_ok); a, b = V["A_whiff"], V["B_box"]
    flag = lambda bad: "FLAG" if bad else "ok"
    pct = lambda x: f"{x * 100:+.2f}"
    side = lambda nb, own: f"; opposite sign, {NB_NOTE}" if np.sign(nb) != np.sign(own) else f"; same sign, {NB_NOTE}"
    if box_ok:
        print("\nHolm order: " + ", ".join(f"{k} (tested {v['order']}, {v['level'] * 100:.1f}% interval)" for k, v in sorted(V.items(), key=lambda kv: kv[1]["order"])))
    else:
        print("\nHolm: B INVALID (location gates failed), so A is tested alone at 97.5%; no location fit was run")
    print(f"CO-PRIMARY A  whiff per SWING, never shown this type in earlier PAs tonight minus shown 3+ times: {pct(a['est'])} pts "
          f"[{pct(a['lo'])}, {pct(a['hi'])}] ({a['level'] * 100:.1f}%)  (pass: >= +2.00, interval above 0, P1 ok, neighbour ok)")
    print(f"  raw rates per swing: first look {R['raw'][0]:.3f}, 3+ looks {R['raw'][1]:.3f}; swings {R['n_treated']} vs {R['n_control']}; games {R['primary']['_games']}")
    print(f"  P1 other-type dose: {pct(a['p1_other'])} [{pct(a['p1_lo'])}, {pct(a['p1_hi'])}] per log unit; same-type in that model {pct(a['p1_treat'])} -> {'ok' if a['p1_ok'] else 'FAILED'}")
    print(f"  neighbour: {pct(a['nb'])} vs own {pct(a['nb_own'])} -> {'ok' if a['nb_ok'] else 'FAILED'} "
          f"(fails only if same sign and >= half the size){side(a['nb'], a['nb_own'])}")
    print("  A per PITCH (descriptive, not gating; development: whiff per pitch flat, swings and contact down):")
    print(f"    whiff per pitch   {c06.fmt(R['per_pitch_whiff'], 'treat')}")
    print(f"    contact per pitch {c06.fmt(R['per_pitch_contact'], 'treat')}")
    print(f"    swing per pitch   {c06.fmt(R['per_pitch_swing'], 'treat')}")
    if box_ok:
        print(f"    whiff per swing, swings inside the fixed box (in-zone proxy) {c06.fmt(R['inbox_whiff_per_swing'], 'treat')}")
        print(f"CO-PRIMARY B  swing rate inside the fixed box, first look minus 3+ looks (n {R['box_n'][0]} vs {R['box_n'][1]}): {pct(b['est'])} pts "
              f"[{pct(b['lo'])}, {pct(b['hi'])}] ({b['level'] * 100:.1f}%)  (pass: <= -4.00, interval below 0, neighbour ok)")
        print(f"  neighbour: {pct(b['nb'])} vs own {pct(b['nb_own'])} -> {'ok' if b['nb_ok'] else 'FAILED'}{side(b['nb'], b['nb_own'])}")
        print(f"  B other-type dose (not gating; development +3.2 to +4.5 per log unit, so B is mostly, not purely, type-specific): "
              f"{c06.fmt(R['b_other'], 'l_other')} | own {c06.fmt(R['b_other'], 'treat')}")
    else:
        print("CO-PRIMARY B  INVALID: location gates failed; no verdict")
    p2 = R["p2"]["oth_treat"]; spd = R["nc_speed"]["treat"]
    print("REPORTED CHECKS (not gating)")
    print(f"  P2 other-type binary placebo (uninformative: about +-13 points wide, it could not have failed): {c06.fmt(R['p2'], 'oth_treat')}")
    print(f"  NC speed vs his own tonight (expect |diff| < 0.1 mph): {c06.fmt(R['nc_speed'], 'treat', 1.0, 'mph')} -> {flag(abs(spd[0]) >= 0.1)}")
    if box_ok:
        nbx = R["nc_box"]["treat"]
        print(f"  NC share in fixed box (expect interval to include 0): {c06.fmt(R['nc_box'], 'treat')} -> {flag(not nbx[1] <= 0 <= nbx[2])}")
    print("SECONDARY (not gating)")
    f = R["iv_first"]["z_plan"]
    print(f"  S1 plan-instrument 2SLS: {c06.fmt(R['iv'], 'first')}  (first stage t {f[0] / f[3]:.1f}; same-sample OLS {c06.fmt(R['iv_ols'], 'first')})")
    print(f"  S2 continuous: {c06.fmt(R['cont'], 'l_dose')} per log unit of earlier dose (expect < 0); other-type {c06.fmt(R['cont'], 'l_other')}")
    print(f"  descriptive: screen's exact covariates {c06.fmt(R['screen'], 'treat')}")
    if "dre" in R: print(f"  descriptive: run value {c06.fmt(R['dre'], 'treat', 1000.0, 'milliruns/pitch')}")
    else: print("  descriptive: run value n/a (no dre in this season)")
    word = lambda p: "INVALID" if p is None else ("PASS" if p else "FAIL")
    b_txt = f"({pct(b['est'])} [{pct(b['lo'])}, {pct(b['hi'])}])" if box_ok else "(location gates failed)"
    print(f"\nC06 {season}: A whiff per swing {word(a['pass'])} ({pct(a['est'])} [{pct(a['lo'])}, {pct(a['hi'])}]); "
          f"B box swing {word(b['pass'])} {b_txt}  ({time.time() - t0:.0f}s)")
    n_pass = int(bool(a["pass"])) + int(bool(b["pass"]))
    return {2: 0, 1: 3, 0: 1}[n_pass]


if __name__ == "__main__":
    try:
        code = main(int(sys.argv[1]))
    except Exception as e:          # a crash is never a verdict
        print(f"C06: INVALID (error, no verdict: {e!r})"); code = 2
    sys.exit(code)
