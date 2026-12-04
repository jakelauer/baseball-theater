"""C11 build adversary, part 2 (development seasons 2023-2025 only). Run from the worktree root on one core:

    taskset -c 0 python3 poc/analytics-team/verify/C11/attack2.py

1. Vertical and horizontal SHIFT of tonight's zone (top-edge minus bottom-edge surplus; right minus left in catcher-view x):
   cross-half covariance within the game, and the same statistic for neighbour games that share the venue (tracking calibration)
   but not the umpire: next game of the series, same venue within 4 days in another series, doubleheader partner; and the
   umpire's next game (shares the umpire, not the venue).
2. The primary (a) on side-edge takes only (0.25 < zn < 0.75, where a vertical shift cannot act) and on top/bottom takes only.
3. The (b) career gain if priors came from the judged season only.
4. Doubleheader placebo for the primary (pooled).
Writes scratch/attack2.json.
"""
import json
import resource
import sys
import time

sys.path.insert(0, "poc/analytics-team/pocs/C11")
sys.path.insert(0, "poc/analytics-team/verify/C11")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import zone  # noqa: E402
from attack import edge_cells, season_frames  # noqa: E402

T0 = time.time()
OUT = "poc/analytics-team/verify/C11/scratch/attack2.json"
DEV = (2023, 2024, 2025)


def log(*a):
    print(f"[{time.time() - T0:6.0f}s {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB]", *a, flush=True)


def shift_frame(P, G, kind):
    a, b = ("top", "bot") if kind == "V" else ("right", "left")
    d = pd.DataFrame({"game_pk": P.index})
    for h in "TB":
        for p, nm in (("E", "e"), ("L", "l")):
            d[f"{nm}{h}"] = (P[(h, p, a)] - P[(h, p, b)]).to_numpy()
    return d.merge(G[["game_pk", "date", "park", "ump", "series"]], on="game_pk")


def neighbour(d, mode):
    """Index of the neighbour game for each game (-1 if none), as zone.placebo_neighbor pairs them, plus doubleheaders."""
    key = {"series": "series", "park_other": "park", "ump": "ump", "dh": "park"}[mode]
    d = d.sort_values([key, "date", "game_pk"]).reset_index(drop=True)
    nxt = np.full(len(d), -1)
    for _, idx in d.groupby(key).groups.items():
        idx = np.asarray(idx)
        for a, i in enumerate(idx):
            for j in idx[a + 1:]:
                gap = (d.date[j] - d.date[i]).days
                if mode == "dh":
                    if gap == 0 and d.ump[j] != d.ump[i]:
                        nxt[i] = j
                    break
                if mode == "park_other" and gap > 4:
                    break
                if gap < 1 or d.ump[j] == d.ump[i] and mode != "ump":
                    continue
                if mode == "park_other" and d.series[j] == d.series[i]:
                    continue
                nxt[i] = j
                break
    return d, nxt


def pair_cov(d, nxt):
    ok = nxt >= 0
    n = nxt[ok]
    pp = pd.DataFrame({"game_pk": d.game_pk[ok].to_numpy(), "eT": d.eT[ok].to_numpy(), "lB": d.lB.to_numpy()[n],
                       "eB": d.eB[ok].to_numpy(), "lT": d.lT.to_numpy()[n]}).dropna()
    return pp


def cov_ci(pp, nb=1000):
    c = zone.cross_cov(pp)
    ci, _ = zone.boot_games(pp, zone.cross_cov, nb)
    return {"cross": c, "ci": list(ci), "n": len(pp)}


if __name__ == "__main__":
    tks, allG = season_frames("base")
    R = {}
    pooled = {k: [] for k in ("V_within", "V_series", "V_park_other", "V_dh", "V_ump", "H_within", "H_series", "H_park_other", "H_dh", "H_ump", "dh_primary")}
    for s in DEV:
        G = allG[allG.season == s].reset_index(drop=True)
        tk = tks[s][0]
        P = edge_cells(tk)
        Rs = {}
        for kind in ("V", "H"):
            d = shift_frame(P, G, kind)
            w = d.dropna(subset=["eT", "eB", "lT", "lB"])
            Rs[f"{kind}_within"] = cov_ci(w[["game_pk", "eT", "eB", "lT", "lB"]])
            Rs[f"{kind}_within_same"] = zone.same_cov(w)
            pooled[f"{kind}_within"].append(w[["game_pk", "eT", "eB", "lT", "lB"]])
            for mode in ("series", "park_other", "dh", "ump"):
                dd, nxt = neighbour(d, mode)
                pp = pair_cov(dd, nxt)
                Rs[f"{kind}_{mode}"] = cov_ci(pp)
                pooled[f"{kind}_{mode}"].append(pp)
        # primary on side-edge takes only / top-bottom takes only (league p from the full model)
        for nm, m in (("side_only", (tk.zn > 0.25) & (tk.zn < 0.75)), ("topbot_only", (tk.x.abs() < 0.5))):
            Gm = zone.game_cells(tk[m])
            Gm = Gm.merge(G[["game_pk"]], on="game_pk")
            dm = zone.cov_pairs(Gm, "th", "loo")
            ci, _ = zone.boot_games(dm, zone.cross_cov, 1000)
            Rs[f"a_{nm}"] = {"cross": zone.cross_cov(dm), "ci": list(ci), "same": zone.same_cov(dm), "games": len(dm)}
        # primary doubleheader placebo
        d0 = zone.cov_pairs(G, "th", "loo").merge(G[["game_pk", "date", "park", "ump", "series"]], on="game_pk")
        dd, nxt = neighbour(d0, "dh")
        pp = pair_cov(dd, nxt)
        Rs["dh_primary"] = cov_ci(pp)
        pooled["dh_primary"].append(pp)
        if s == 2025:
            keep = [c for c in G.columns if c not in ("prior", "prior_I", "prior_l", "ump3", "park3", "ump3_l", "park3_l", "ser", "ser_l")]
            Gs = zone.add_priors(G[keep])
            b = zone.test_b(tk, Gs, "th", 300)
            Rs["b_in_season_priors_only"] = {"gain_e4": b["gain"] * 1e4, "car_e4": b["career_gain"] * 1e4, "ratio": b["ratio"], "pass": b["pass"]}
        R[s] = Rs
        log(s, json.dumps(Rs, default=float))
    R["pooled"] = {}
    for k, v in pooled.items():
        pp = pd.concat(v, ignore_index=True)
        R["pooled"][k] = cov_ci(pp)
    log("pooled", json.dumps(R["pooled"], default=float))
    R["peak_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    json.dump(R, open(OUT, "w"), indent=1, default=float)
    log("done")
