"""C06 development runs, in two stages so 2025 stays untouched until the variant is frozen.

  python3 poc/analytics-team/pocs/C06/develop.py select      # 2023 + 2024, both variants -> scratch/choice.json
  python3 poc/analytics-team/pocs/C06/develop.py replicate   # 2025 (chosen variant frozen first), full reads, power

Selection rule (written before any run): for each variant, pool the PRIMARY treated-minus-control
estimate over 2023 and 2024 by inverse variance; the larger pooled z (estimate / se) wins. If the two
z values are within 0.25 of each other, "grp" wins (simpler, more pitches per cell).
Development seasons only (2023-2025); it never loads anything later.

Disclosure: the select stage ran twice. Run 1 (scratch/select_v0.log) built the whiff-so-far controls
from the units' own outcomes, which is mechanically biased under cell fixed effects (coefficient near
-4.5). Run 2 (scratch/select.log) builds them from donor swings only. Both runs chose "fine". 2025 was
opened only after run 2's choice was written.
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import c06

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "scratch"); os.makedirs(OUT, exist_ok=True)


def ivw(pairs):
    """Inverse-variance pooled (estimate, se) from [(est, se), ...]."""
    w = np.array([1 / s ** 2 for _, s in pairs]); e = np.array([e for e, _ in pairs])
    return float((w * e).sum() / w.sum()), float(np.sqrt(1 / w.sum()))


def summary(R):
    """JSON-able summary of an analyze() result (drops the bootstrap draws)."""
    out = {}
    for k, v in R.items():
        if isinstance(v, dict) and "_names" in v:
            out[k] = {n: [float(x) for x in v[n]] for n in v["_names"]}; out[k]["_n"] = v["_n"]; out[k]["_games"] = v["_games"]
        else: out[k] = v
    return out


def show(season, variant, R):
    print(f"\n== {season} {variant}: treated {R['n_treated']} control {R['n_control']} swings; raw whiff "
          f"{R['raw'][0]:.3f} vs {R['raw'][1]:.3f}; games {R['primary']['_games']}")
    print("  PRIMARY  ", c06.fmt(R["primary"], "treat"))
    for n in ("p_wsf", "b_wsf", "share_today", "trip3"): print("           ", c06.fmt(R["primary"], n))
    print("  P1 model ", c06.fmt(R["p1"], "treat"), "|", c06.fmt(R["p1"], "l_other"))
    if "s3_box_swing" in R:
        V = c06.verdict(R)
        print("  frozen Holm rule on this season: " + "; ".join(f"{k} {'PASS' if v['pass'] else 'FAIL'} [{v['lo'] * 100:+.2f}, {v['hi'] * 100:+.2f}] "
              f"at {v['level'] * 100:.1f}% (neighbour {v['nb'] * 100:+.2f} vs own {v['nb_own'] * 100:+.2f}, ok {v['nb_ok']})" for k, v in V.items()))
    if "screen" not in R: return
    print("  screen-exact covariates ", c06.fmt(R["screen"], "treat"))
    print("  P3 neighbour placebo ", c06.fmt(R["p3_nb"], "nb_first"), "| own", c06.fmt(R["p3_nb"], "treat"))
    print(f"  S3 box swing (n {R['box_n'][0]} vs {R['box_n'][1]})", c06.fmt(R["s3_box_swing"], "treat"))
    print("  P3b box neighbour ", c06.fmt(R["p3b_box_nb"], "nb_first"), "| own", c06.fmt(R["p3b_box_nb"], "treat"))
    f = R["iv_first"]["z_plan"]; print(f"  IV first stage: z_plan {f[0]:+.3f} [{f[1]:+.3f},{f[2]:+.3f}] t={f[0] / f[3]:.1f}  n={R['iv']['_n']}")
    print("  IV 2SLS  ", c06.fmt(R["iv"], "first"), "| same-sample OLS", c06.fmt(R["iv_ols"], "first"))
    print("  IV reduced form", c06.fmt(R["iv_reduced"], "z_plan"))
    print("  continuous", c06.fmt(R["cont"], "l_dose"), "|", c06.fmt(R["cont"], "l_other"))
    print(f"  P2 other-type binary (n {R['p2_n'][0]} vs {R['p2_n'][1]})", c06.fmt(R["p2"], "oth_treat"))
    print("  NC speed  ", c06.fmt(R["nc_speed"], "treat", 1.0, "mph"))
    print("  NC in-box share", c06.fmt(R["nc_box"], "treat"))
    if "dre" in R: print("  run value ", c06.fmt(R["dre"], "treat", 1000.0, "milliruns/pitch"))


def stage_select():
    res, z = {}, {}
    for variant in ("grp", "fine"):
        pairs = []
        for season in (2023, 2024):
            t = time.time(); d = c06.build(season, variant); R = c06.analyze(d, full=False); del d
            show(season, variant, R); print(f"  ({time.time() - t:.0f}s)")
            res[f"{season}_{variant}"] = summary(R); e = R["primary"]["treat"]; pairs.append((e[0], e[3]))
        pe, ps = ivw(pairs); z[variant] = pe / ps
        print(f"-- {variant}: pooled 2023-24 {pe * 100:+.2f} pts (se {ps * 100:.2f}), z {z[variant]:.2f}")
    choice = "fine" if z["fine"] > z["grp"] + 0.25 else "grp"
    print(f"\nCHOSEN VARIANT (rule: larger pooled z, grp if within 0.25): {choice}  z={z}")
    json.dump({"choice": choice, "z": z, "results": res}, open(os.path.join(OUT, "choice.json"), "w"), indent=1)


def _recentred(fit, name, centre, j):
    """Bootstrap draws of one coefficient, shifted so their mean is `centre`, resampled at rows j."""
    dr = fit["_draws"][:, fit["_names"].index(name)]
    return centre + dr[j] - dr.mean(), dr.std()


def power(thA, thB, R25, nbA, nbB, sims=20000, seed=6):
    """Chance each co-primary passes the frozen Holm rule on one new season like 2025.

    Noise = 2025 game-bootstrap draws re-centred on the assumed truths (thA whiff, thB box swing;
    neighbour terms nbA, nbB; P1's other-type term on its 2025 value). Draws are paired within a fit
    (primary with P1, which share resamples; each neighbour model with its own effect) and treated as
    independent across fits. Intervals by normal approximation: Holm critical values 2.241 (97.5%)
    for the co-primary with the larger |z|, then 1.960 (95%) for the other if the first is rejected.
    """
    rng = np.random.default_rng(seed); n = len(R25["primary"]["_draws"])
    jA, jB, j3, j3b = (rng.integers(0, n, sims) for _ in range(4))
    eA, seA = _recentred(R25["primary"], "treat", thA, jA)
    oe, ose = _recentred(R25["p1"], "l_other", R25["p1"]["l_other"][0], jA)
    te, _ = _recentred(R25["p1"], "treat", thA, jA)
    eB, seB = _recentred(R25["s3_box_swing"], "treat", thB, jB)
    ownA, _ = _recentred(R25["p3_nb"], "treat", thA, j3); nA, _ = _recentred(R25["p3_nb"], "nb_first", nbA, j3)
    ownB, _ = _recentred(R25["p3b_box_nb"], "treat", thB, j3b); nB, _ = _recentred(R25["p3b_box_nb"], "nb_first", nbB, j3b)
    zA, zB = np.abs(eA / seA), np.abs(eB / seB)
    Afirst = zA >= zB
    c1, c2 = 2.2414, 1.9600
    rejA_first = zA > c1; rejB_first = zB > c1
    rejA = np.where(Afirst, rejA_first, rejB_first & (zA > c2))
    rejB = np.where(Afirst, rejA_first & (zB > c2), rejB_first)
    p1 = (np.abs(oe) < 1.96 * ose) | (np.abs(oe) < 0.5 * te)
    nbokA = ~((np.sign(nA) == np.sign(ownA)) & (np.abs(nA) >= 0.5 * np.abs(ownA)))
    nbokB = ~((np.sign(nB) == np.sign(ownB)) & (np.abs(nB) >= 0.5 * np.abs(ownB)))
    pA = rejA & (eA >= c06.PASS_MIN) & (eA > 0) & p1 & nbokA
    pB = rejB & (eB <= c06.S3_MARK) & (eB < 0) & nbokB
    return {"A": float(pA.mean()), "B": float(pB.mean()), "both": float((pA & pB).mean()), "either": float((pA | pB).mean())}


def stage_replicate():
    ch = json.load(open(os.path.join(OUT, "choice.json")))["choice"]
    print(f"Frozen variant from the select stage: {ch}")
    full = {}
    for season in (2023, 2024, 2025):
        d = c06.build(season, ch); R = c06.analyze(d, full=True); del d
        show(season, ch, R); full[season] = R
    other = "fine" if ch == "grp" else "grp"
    d = c06.build(2025, other); Ro = c06.analyze(d, full=False); del d
    show(2025, other + " (NOT chosen; shown for disclosure only)", Ro)
    pairs = [(full[s]["primary"]["treat"][0], full[s]["primary"]["treat"][3]) for s in full]
    pe, ps = ivw(pairs)
    signs = [np.sign(p[0]) for p in pairs]
    print(f"\nPooled 2023-25 ({ch}): {pe * 100:+.2f} pts (se {ps * 100:.2f}); same sign each season: {len(set(signs)) == 1}")
    pool = lambda fit, name: ivw([(full[s][fit][name][0], full[s][fit][name][3]) for s in full])
    bB, nbA, nbB = pool("s3_box_swing", "treat")[0], pool("p3_nb", "nb_first")[0], pool("p3b_box_nb", "nb_first")[0]
    print(f"Pooled 2023-25: box swing {bB * 100:+.2f}, neighbour on whiff {nbA * 100:+.2f}, neighbour on box swing {nbB * 100:+.2f}")
    pw = {}
    # Two neighbour assumptions (build adversary F3): truly 0 (the headline), and the pooled development values.
    for label, na, nbv in (("nb=0", 0.0, 0.0), ("nb=dev", nbA, nbB)):
        for thA, thB in ((pe, bB), (pe / 2, bB / 2), (0.04, bB), (0.03, bB), (0.02, bB), (pe, -0.06), (pe, -0.05)):
            k = f"{label},A={thA * 100:.1f},B={thB * 100:.1f}"; pw[k] = power(thA, thB, full[2025], na, nbv)
            print(f"Power, frozen Holm rule, one season like 2025, {k}: " + ", ".join(f"{a} {b:.3f}" for a, b in pw[k].items()))
    json.dump({"choice": ch, "pooled": [pe, ps], "power": pw, "seasons": {s: summary(full[s]) for s in full},
               "not_chosen_2025": summary(Ro)}, open(os.path.join(OUT, "replicate.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    {"select": stage_select, "replicate": stage_replicate}[sys.argv[1]]()
