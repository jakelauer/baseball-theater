"""C11 development runs on Statcast 2023-2025 (never 2026). Run from the worktree root:

    taskset -c 0 python3 poc/analytics-team/pocs/C11/dev.py constants     # stage 1: the numbers PREREG freezes
    taskset -c 0 python3 poc/analytics-team/pocs/C11/dev.py tests [plane]  # stage 2: every test, placebo and variant

Writes scratch/dev_<stage>[_<plane>].json. Seeded (bootstrap seed 11 via zone.boot_games).
"""
import json
import os
import resource
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import zone  # noqa: E402

T0 = time.time()
DEV = (2023, 2024, 2025)


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def load_all(plane):
    tks, pas, vels, G = {}, {}, {}, []
    for s in DEV:
        tk, pa_, vel, diag = zone.load_savant(s, plane)
        tk = zone.league_p(tk)
        log(s, diag, "league log loss", round(float(zone.log_loss(tk.y, tk.p).mean()), 5))
        tks[s], pas[s], vels[s] = tk, pa_, vel
        G.append(zone.game_cells(tk))
    allG = zone.add_priors(pd.concat(G, ignore_index=True).sort_values(["date", "game_pk"]).reset_index(drop=True))
    return tks, pas, vels, allG


def tau_ump2(allG):
    """Method of moments, per season: info-weighted variance of umpire season surplus minus mean noise; averaged over seasons."""
    out = {}
    for s in DEV:
        u = allG[allG.season == s].assign(r=lambda d: d.thG * d.IG).groupby("ump")[["r", "IG"]].sum()
        th, I = u.r / u.IG, u.IG
        out[s] = float(np.average((th - np.average(th, weights=I)) ** 2, weights=I) - len(I) / I.sum())
    return out


def constants():
    tks, pas, vels, allG = load_all("mid")
    tu = tau_ump2(allG)
    log("tau_ump2 by season", {k: round(v, 4) for k, v in tu.items()}, "SD", {k: round(np.sqrt(v), 3) for k, v in tu.items()})
    res = {"tau_ump2": tu}
    for kind in ("th", "tl"):
        for ref in ("prior", "loo"):
            for s in DEV:
                d = zone.cov_pairs(allG[allG.season == s], kind, ref)
                res[f"cross_{kind}_{ref}_{s}"] = zone.cross_cov(d)
                res[f"same_{kind}_{ref}_{s}"] = zone.same_cov(d)
    log(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in res.items()}, indent=0))
    json.dump(res, open(f"{zone.SCRATCH}/dev_constants.json", "w"), indent=1, default=float)


def power_a(d, sd, B=500, seed=5):
    rng = np.random.default_rng(seed)
    n, ok = len(d), 0
    for _ in range(B):
        z = d.iloc[rng.integers(0, n, n)]
        c, s = zone.cross_cov(z), zone.same_cov(z)
        ok += (c - 1.96 * sd > 0) and (c >= 0.5 * s)
    return ok / B


def power_b(g, sd, B=500, seed=5, floor=zone.RATIO_FLOOR):
    rng = np.random.default_rng(seed)
    n, ok = len(g), 0
    for _ in range(B):
        z = g.iloc[rng.integers(0, n, n)]
        gain = (z.l_alt - z.l_full).sum() / z.n.sum()
        car = (z.l_lg - z.l_car).sum() / z.n.sum()
        ok += (gain - 1.96 * sd > 0) and (gain >= floor * car)
    return ok / B


def power_joint(d, g, sda, sdb, B=500, seed=5):
    """Joint PASS ((a) and (b)) on the SAME game resample: a's covariances and b's per-game losses from one draw of games."""
    rng = np.random.default_rng(seed)
    g = g.set_index("game_pk")
    ok = 0
    for _ in range(B):
        gs = rng.choice(d.game_pk.to_numpy(), len(d))
        z = d.set_index("game_pk").loc[gs].reset_index()
        zb = g.reindex(gs).dropna()
        c, s = zone.cross_cov(z), zone.same_cov(z)
        gain = (zb.l_alt - zb.l_full).sum() / zb.n.sum()
        car = (zb.l_lg - zb.l_car).sum() / zb.n.sum()
        ok += (c - 1.96 * sda > 0) and (c >= 0.5 * s) and (gain - 1.96 * sdb > 0) and (gain >= zone.RATIO_FLOOR * car)
    return ok / B


def fmt(r):
    return {k: (np.round(v, 6).tolist() if isinstance(v, (np.ndarray, float)) else v) for k, v in r.items() if not k.startswith("_")}


def tests(plane):
    tks, pas, vels, allG = load_all(plane)
    out = {"plane": plane, "frozen": zone.FROZEN}
    for s in DEV:
        G = allG[allG.season == s].reset_index(drop=True)
        tk = tks[s]
        R = {}
        R["a_overall"] = zone.test_a(G, "th")
        R["a_tilt"] = zone.test_a(G, "tl")
        d_prior = zone.cov_pairs(G, "th", "prior")
        R["a_overall_prior_ref"] = {"cross": zone.cross_cov(d_prior), "same": zone.same_cov(d_prior)}
        R["b_overall"] = zone.test_b(tk, G, "th")
        R["b_tilt"] = zone.test_b(tk, G, "tl")
        R["c_kbb"] = zone.test_c(pas[s], G)
        R["placebo_series_next_game"] = zone.placebo_neighbor(G, "series")
        R["placebo_park_other_series"] = zone.placebo_neighbor(G, "park_other")
        R["placebo_ump_next_game"] = zone.placebo_neighbor(G, "ump")
        R["neg_velocity"] = zone.negative_velocity(vels[s], G)
        # description: decay through the game (cross-half, loo reference)
        for lo, hi in ((4, 6), (7, 9)):
            Gw = zone.game_cells(tk, (lo, hi))
            Gw = Gw.merge(G[["game_pk"]], on="game_pk")
            dw = zone.cov_pairs(Gw, "th", "loo")
            R[f"window_{lo}_{hi}"] = {"cross": zone.cross_cov(dw), "same": zone.same_cov(dw), "games": len(dw)}
        # reliability of the shrunk cross-half early read (one half's innings 1-3)
        tau = zone.FROZEN["tau_game2_cross"]
        rel = pd.concat([tau / (tau + 1 / G[f"I_{h}E"]) for h in "TB"]).mean()
        rel_g = (tau / (tau + 1 / (G.I_TE + G.I_BE))).mean()
        R["reliability_one_half"] = float(rel)
        R["reliability_both_halves"] = float(rel_g)
        R["early_takes_per_half"] = float(tk[tk.inning <= 3].groupby(["game_pk", "half"]).size().mean())
        # power at the development estimate (bootstrap replicates of this season, the pass rule applied to each)
        if s >= 2024:
            da = zone.cov_pairs(G, "th")
            R["power_a"] = power_a(da, R["a_overall"]["boot_sd"])
            t = zone.late_calls(tk, G, "th")
            alt = zone.ALT["th"]
            for c, cols in (("l_lg", []), ("l_car", ["prior"]), ("l_alt", alt), ("l_full", alt + ["early"])):
                t[c] = zone.crossfit_ll(t, cols)
            g = t.groupby("game_pk")[["l_lg", "l_car", "l_alt", "l_full"]].sum()
            g["n"] = t.groupby("game_pk").size()
            R["power_b"] = power_b(g.reset_index(), R["b_overall"]["boot_sd"])
            R["power_b_half_rule"] = power_b(g.reset_index(), R["b_overall"]["boot_sd"], floor=zone.RATIO_HALF)
            R["power_pass_joint"] = power_joint(da, g.reset_index(), R["a_overall"]["boot_sd"], R["b_overall"]["boot_sd"])
            a = zone.kbb_rows(pas[s], G)
            sd_c = (R["c_kbb"]["coef_ci"][1] - R["c_kbb"]["coef_ci"][0]) / 3.92
            from scipy.stats import norm
            R["power_c_analytic"] = float(norm.sf(1.96 - R["c_kbb"]["coef"] / sd_c))
        out[s] = {k: fmt(v) if isinstance(v, dict) else v for k, v in R.items()}
        log(s, json.dumps(out[s], indent=0, default=float))
    out["peak_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    json.dump(out, open(f"{zone.SCRATCH}/dev_tests_{plane}.json", "w"), indent=1, default=float)
    log("peak MB", out["peak_mb"])


if __name__ == "__main__":
    os.makedirs(zone.SCRATCH, exist_ok=True)
    if sys.argv[1] == "constants":
        constants()
    else:
        tests(sys.argv[2] if len(sys.argv) > 2 else "mid")
