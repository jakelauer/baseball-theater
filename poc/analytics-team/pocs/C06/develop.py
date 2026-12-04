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
    ok, v = c06.verdict(R); print(f"  frozen rule on this season: {'PASS' if ok else 'FAIL'} (P1 ok: {v['p1_ok']})")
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


def power(theta, R25, sims=20000, seed=6):
    """Chance the frozen rule passes on one new season if the true effect is `theta`.

    Noise = the 2025 game-bootstrap draws (paired across the primary and P1 fits, same resamples),
    re-centred on `theta` (P1's other-type term on its 2025 value). Interval approximated as est +- 1.96 se.
    """
    rng = np.random.default_rng(seed)
    dp = R25["primary"]["_draws"][:, 0]; d1 = R25["p1"]["_draws"]
    j = rng.integers(0, len(dp), sims)
    e = theta + dp[j] - dp.mean(); se = dp.std()
    io = R25["p1"]["_names"].index("l_other")
    oe = R25["p1"]["l_other"][0] + d1[j, io] - d1[:, io].mean(); ose = d1[:, io].std()
    te = theta + d1[j, 0] - d1[:, 0].mean()
    p1 = (np.abs(oe) < 1.96 * ose) | (np.abs(oe) < 0.5 * te)
    return float(np.mean((e >= c06.PASS_MIN) & (e - 1.96 * se > 0) & p1))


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
    pw = {f"theta={th * 100:.1f}": power(th, full[2025]) for th in (pe, pe / 2, 0.04, 0.03, 0.02)}
    print("Power of the frozen rule on one season like 2025:", {k: round(v, 3) for k, v in pw.items()})
    json.dump({"choice": ch, "pooled": [pe, ps], "power": pw, "seasons": {s: summary(full[s]) for s in full},
               "not_chosen_2025": summary(Ro)}, open(os.path.join(OUT, "replicate.json"), "w"), indent=1, default=float)


if __name__ == "__main__":
    {"select": stage_select, "replicate": stage_replicate}[sys.argv[1]]()
