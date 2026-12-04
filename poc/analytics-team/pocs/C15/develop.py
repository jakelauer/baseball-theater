"""C15 development run on 2024 (primary development season) and 2023 Aug-Sep (independent replication).

Prints every variant tried and writes scratch/dev_results.json. Never reads 2025 or 2026 (c15.guard_season).
Run from the worktree root:  python3 poc/analytics-team/pocs/C15/develop.py
"""
import json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import pandas as pd
import c15

OUT = os.path.join(c15.HERE, "scratch", "dev_results.json")
f = lambda d: f"{d['est']:+.2f} ({d['lo']:+.2f}, {d['hi']:+.2f}) p={d['p']:.3f}"
res = {}


def reliability(g, C, pas, season):
    """Split-half (trip 1 vs trip 2) reliability of the reading, the true game-state SD, and the shrink factor
    by swing count: var_true / (var_true + swing_noise / n)."""
    E = C[(C.season == season) & C.norm.notna()].merge(pas, on=["game_pk", "batter", "at_bat"])
    E = E[E.pa_idx <= 2].assign(dev=lambda d: d.adj - d.norm)
    p12 = E.groupby(["game_pk", "batter", "pa_idx"]).dev.mean().unstack().dropna()
    cov = float(np.cov(p12[1], p12[2])[0, 1])
    within = float(E.groupby(["game_pk", "batter"]).dev.var(ddof=1).mean())   # swing-to-swing noise inside a game
    shrink = {n: round(max(cov, 0) / (max(cov, 0) + within / n), 3) for n in (1, 2, 3, 4, 6, 8)}
    return dict(split_half_r=float(p12[1].corr(p12[2])), n=int(len(p12)), true_sd=float(np.sqrt(max(cov, 0))),
                swing_noise_sd=float(np.sqrt(within)), shrink_by_swings=shrink,
                swings_per_bg=g.nsw.describe().round(2).to_dict())


def variants(T, tag):
    """Every variant and extra check tried in development (counted in PREREG.md)."""
    V = {}
    V["v1_rel_no_controls"] = c15.fit_model(T, "rel", controls=())
    V["v2_sofar_alone"] = c15.fit_model(T[T.rel.notna()], "sofar", controls=())
    bg =T.drop_duplicates(["game_pk", "batter"])[["game_pk", "batter", "bat_home", "sofar"]].copy()
    bg["sofar_rel"], _ = c15.teammate_relative(bg, "sofar", min_mates=1)
    Tr = T.drop(columns=[c for c in ("sofar_rel",) if c in T]).merge(bg[["game_pk", "batter", "sofar_rel"]], on=["game_pk", "batter"], how="left")
    Tr["sofar_rel_z"] = c15.zs(Tr.sofar_rel)
    V["v3_sofar_rel_alone"] = c15.fit_model(Tr[Tr.rel.notna()], "sofar_rel", controls=())
    V["v4_rel_with_sofar_rel"] = c15.fit_model(Tr, "rel", controls=("sofar_rel_z", "form30_z", "night_z"))
    V["v5_v6_by_swings_see_sec2"] = 0.0
    V["v9_neg_control_pitch_speed_dropped"] = c15.fit_model(T, "rel_pspeed")
    Tp = T.assign(pspeed_z=c15.zs(T.rel_pspeed))
    V["v7_rel_plus_pitch_speed_control"] = c15.fit_model(Tp, "rel", controls=("sofar_z", "form30_z", "night_z", "pspeed_z"))
    V["corr_rel_vs_rel_pspeed"] = float(T[["rel", "rel_pspeed"]].dropna().corr().iloc[0, 1])
    # raw reading (not teammate-relative) on raw residual: the screen's original framing, for the record
    V["v8_raw_reading_raw_outcome"] = c15.fit_model(T.assign(y=T.r), "reading", controls=("sofar_z", "form30_z"))
    return V


def show(tag, R, V, rel, nego):
    print(f"\n===== {tag} =====")
    pr = R["primary"]
    print(f"rows {pr['n_pa']} PA, {pr['n_bg']} batter-games, {pr['n_days']} days; reading SD {pr['x_sd']:.2f} mph")
    print("PRIMARY rel reading:", f(pr["x"]), "| sofar", f(pr["sofar_z"]), "| form30", f(pr["form30_z"]), "| night", f(pr["night_z"]))
    print("SIDE ARM decisions:", f(R["side_arm"]["x"]), "BH:", R["bh_pass"], "PASS:", R["PASS"])
    for k in ("prev_game", "next_game", "whiff_foul_only"): print(f"  {k}: {f(R[k]['x'])}  n={R[k]['n_pa']}")
    print("  night -> raw outcome (sec 3):", f(R["sec3_night_raw_outcome"]["x"]))
    print("  survivorship no-PA3 % by fifth:", R["survivorship_no_pa3_by_fifth"], "checks:", R["checks"])
    print("  quintile gap (sec 1):", R["sec1_quintile_gap"])
    print("  negative-control outcome (prev game's relative late outcome):", f(nego["x"]), "n_bg", nego["n_pa"])
    for k, v in V.items():
        print(f"  {k}: {v if isinstance(v, float) else f(v['x']) + ' n=' + str(v['n_pa'])}")
    print("  reliability:", rel)


R24, T24, g24, meta = c15.run_season(2024)
# reliability needs the competitive swings again (run_season frees them): rebuild once for 2024
P, pa, _ = c15.season_inputs(2024)
C = c15.competitive_with_norm(c15.swing_rows(P), c15.load_frozen()); pas = c15.pa_index(P); del P, pa
rel24 = reliability(g24, C, pas, 2024); del C
V24 = variants(T24, "2024"); N24 = R24['neg_outcome_prev_game']
show("2024 (primary development season; the screen also probed it)", R24, V24, rel24, N24)
res["2024"] = dict(R=R24, variants=V24, reliability=rel24, neg_outcome=N24)
del T24, g24

R23, T23, g23, _ = c15.run_season(2023, meta_2024=meta)
P, pa, _ = c15.season_inputs(2023, meta_2024=meta)
C = c15.competitive_with_norm(c15.swing_rows(P), c15.load_frozen()); pas = c15.pa_index(P); del P, pa
rel23 = reliability(g23, C, pas, 2023); del C
V23 = variants(T23, "2023"); N23 = R23['neg_outcome_prev_game']
print("2023 outcome months:", T23[T23.rel.notna()].date.floordiv(100).mod(100).value_counts().sort_index().to_dict())
show("2023 Aug-Sep (fresh replication; in-season baseline)", R23, V23, rel23, N23)
res["2023"] = dict(R=R23, variants=V23, reliability=rel23, neg_outcome=N23)

# pooled development estimate (inverse-variance) for power
e = np.array([R24["primary"]["x"]["est"], R23["primary"]["x"]["est"]]); s = np.array([R24["primary"]["x"]["se"], R23["primary"]["x"]["se"]])
w = 1 / s ** 2; pooled = float((w * e).sum() / w.sum()); pooled_se = float(np.sqrt(1 / w.sum()))
res["pooled_primary"] = dict(est=pooled, se=pooled_se)
print(f"\npooled primary (2024 + 2023 Aug-Sep): {pooled:+.2f} +/- {1.96 * pooled_se:.2f} pts/SD")

# power: chance the frozen rule passes on one judge season if the true primary effect is mu, with the side arm's
# true effect at zero (its development estimates were -0.8 and +0.9). SE = the 2024 bootstrap SE (2025 has bat
# tracking all season, so its sample is at least as large). Rule: est >= 3.0, est - 1.96 SE > 0, BH at q=0.05.
rng = np.random.default_rng(c15.SEED)
se_p, se_s = R24["primary"]["x"]["se"], R24["side_arm"]["x"]["se"]
from scipy.stats import norm as _n
def power(mu, sims=200_000):
    ep = rng.normal(mu, se_p, sims); es = rng.normal(0.0, se_s, sims)
    pp, ps = 2 * _n.sf(np.abs(ep) / se_p), 2 * _n.sf(np.abs(es) / se_s)
    lo_, hi_ = np.minimum(pp, ps), np.maximum(pp, ps)
    bh_p = np.where(pp <= ps, lo_ <= c15.BH_Q / 2, hi_ <= c15.BH_Q) | (hi_ <= c15.BH_Q)
    one = (ep >= c15.PASS_PTS_PER_SD) & (ep - 1.96 * se_p > 0)
    return float(np.mean(one & bh_p)), float(np.mean(one & (pp <= 0.05)))
res["power"] = {}
for lab, mu in [("2024 estimate", R24["primary"]["x"]["est"]), ("pooled dev", pooled), ("2023 replication", R23["primary"]["x"]["est"]),
                ("half pooled", pooled / 2), ("zero (false pass rate)", 0.0)]:
    pw, pw1 = power(mu); res["power"][lab] = dict(mu=float(mu), power_with_side_arm=pw, power_without_side_arm=pw1)
    print(f"power if true = {mu:+.2f} ({lab}): {pw:.2f} with the side arm under BH; {pw1:.2f} if the side arm were dropped")
print(f"(SE primary {se_p:.2f}, side arm {se_s:.2f} pts/SD)")
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w") as fh: json.dump(res, fh, indent=1, default=float)
