"""C11 development extras (descriptions, not tests), Statcast 2023-2025 only. Run from the worktree root:

    taskset -c 0 python3 poc/analytics-team/pocs/C11/dev_extra.py

1. K-BB with the SAME-half early read (the screen's form) next to the cross-half form: is the screen's 0.38 the battery?
2. Log-loss gain of the early read built from the same half, and from both halves (what a live callout would use).
3. The primary (b) with a plain all-earlier-dates career in place of the faded prior.
4. Umpire spread against game-night spread (the fan fact).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import zone  # noqa: E402
from dev import load_all, tau_ump2  # noqa: E402


def early_read(G, h, src, tau=zone.FROZEN["tau_game2_cross"]):
    """Shrunk early read for late calls in half h: from the other half ('cross'), the same half ('same') or both ('both')."""
    o = {"T": "B", "B": "T"}[h]
    halves = {"cross": [o], "same": [h], "both": ["T", "B"]}[src]
    r = sum(G[f"r_{x}E"].fillna(0) for x in halves)
    w = sum(G[f"w_{x}E"].fillna(0) for x in halves)
    th = r / w
    return ((th - G.prior) * tau / (tau + 1 / w)).fillna(0.0).to_numpy()


def gain(tk, G, src, prior_col="prior"):
    t = tk[(tk.inning >= 4) & (tk.inning <= 9) & (tk.p > zone.EDGE[0]) & (tk.p < zone.EDGE[1])][["game_pk", "half", "y", "p", "margin"]]
    ex = pd.concat([pd.DataFrame({"game_pk": G.game_pk, "half": h, "early": early_read(G, h, src)}) for h in "TB"])
    t = t.merge(ex, on=["game_pk", "half"]).merge(G[["game_pk", prior_col, "ump3", "park3"]].rename(columns={prior_col: "prior"}), on="game_pk")
    t["mg"] = np.minimum(t.margin, 8) / 8
    t["lo"] = np.log(t.p / (1 - t.p))
    alt = ["prior", "ump3", "park3", "mg"]
    l_lg, l_car = zone.crossfit_ll(t, []), zone.crossfit_ll(t, ["prior"])
    l_alt, l_full = zone.crossfit_ll(t, alt), zone.crossfit_ll(t, alt + ["early"])
    return {"gain_e4": 1e4 * float((l_alt - l_full).mean()), "career_gain_e4": 1e4 * float((l_lg - l_car).mean()),
            "ratio": float((l_alt - l_full).mean() / (l_lg - l_car).mean())}


def kbb_same(pas, G):
    a = zone.kbb_rows(pas, G)
    Gi = G.set_index("game_pk")
    tau = zone.FROZEN["tau_game2_cross"]
    same = {h: ((Gi[f"th_{h}E"] - Gi.prior) * tau / (tau + 1 / Gi[f"I_{h}E"])).fillna(0.0) for h in "TB"}
    a["early"] = [same[h].get(g, 0.0) for g, h in zip(a.game_pk, a.half)]
    b = zone.kbb_coef(a)
    ci, _ = zone.boot_games(a, zone.kbb_coef, 500)
    sd = a.early.std()
    return {"pts_per_sd": 100 * b * sd, "pts_ci": (100 * ci * sd).round(3).tolist()}


def plain_career(allG):
    """All earlier dates, no fading, shrunk with the frozen umpire spread (the screen's career)."""
    out = np.zeros(len(allG))
    tau = zone.FROZEN["tau_ump2"]
    for _, idx in allG.groupby("ump").groups.items():
        idx = np.asarray(sorted(idx, key=lambda i: (allG.at[i, "date"], allG.at[i, "game_pk"])))
        d = allG.loc[idx, "date"].to_numpy()
        r = (allG.loc[idx, "thG"] * allG.loc[idx, "IG"]).fillna(0).to_numpy()
        w = allG.loc[idx, "IG"].fillna(0).to_numpy()
        for j in range(len(idx)):
            prev = d < d[j]
            if prev.any():
                I = w[prev].sum()
                out[idx[j]] = r[prev].sum() / I * tau / (tau + 1 / I)
    return out


if __name__ == "__main__":
    tks, pas, vels, allG = load_all("mid")
    allG["career_plain"] = plain_career(allG.reset_index(drop=True))
    res = {"tau_ump2_by_season": tau_ump2(allG)}
    for s in (2023, 2024, 2025):
        G = allG[allG.season == s].reset_index(drop=True)
        R = {"kbb_same_half": kbb_same(pas[s], G)}
        for src in ("cross", "same", "both"):
            R[f"b_gain_{src}"] = gain(tks[s], G, src)
        R["b_gain_cross_plain_career"] = gain(tks[s], G, "cross", "career_plain")
        d = zone.cov_pairs(G, "th", "loo")
        R["game_night_sd"] = float(np.sqrt(zone.cross_cov(d)))
        R["umpire_sd"] = float(np.sqrt(res["tau_ump2_by_season"][s]))
        res[s] = R
        print(s, json.dumps(R, default=float), flush=True)
    json.dump(res, open(f"{zone.SCRATCH}/dev_extra.json", "w"), indent=1, default=float)
