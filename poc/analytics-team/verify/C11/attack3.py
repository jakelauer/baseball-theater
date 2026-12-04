"""C11 build adversary, part 3 (development seasons 2023-2025 only). Run from the worktree root on one core:

    taskset -c 0 python3 poc/analytics-team/verify/C11/attack3.py

Zone SHIFT versus zone SIZE, and who shares them.
  size S  = the frozen overall surplus (zone.game_cells th), per game x half x period
  shift V = one-step contrast (sum r_upper - sum r_lower) / (sum w), takes with |x| < 0.83, upper = zn > 0.5
  shift H = (sum r_right - sum r_left) / (sum w), takes with 0.2 < zn < 0.8, catcher-view x (a tracking offset has one sign)
Each is demeaned by the umpire's season level from his other games (parity split, as zone.cov_pairs 'loo').
Cross-half covariance within the game, and for neighbour games that share the venue but not the plate umpire
(next game of the series; same venue within 4 days, other series; doubleheader partner) or the umpire but not the venue
(his next game). Doubleheader intervals are clustered by doubleheader. Writes scratch/attack3.json.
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
from attack import season_frames  # noqa: E402
from attack2 import neighbour  # noqa: E402

T0 = time.time()
OUT = "poc/analytics-team/verify/C11/scratch/attack3.json"
DEV = (2023, 2024, 2025)


def log(*a):
    print(f"[{time.time() - T0:6.0f}s {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB]", *a, flush=True)


def shift_cells(tk, G):
    t = tk[tk.inning <= 9].copy()
    t["per"] = np.where(t.inning <= 3, "E", "L")
    mv = t.x.abs() < 0.83
    mh = (t.zn > 0.2) & (t.zn < 0.8)
    t["rv"] = np.where(mv, np.where(t.zn > 0.5, t.r, -t.r), 0.0)
    t["wv"] = np.where(mv, t.w, 0.0)
    t["rh"] = np.where(mh, np.where(t.x > 0, t.r, -t.r), 0.0)
    t["wh"] = np.where(mh, t.w, 0.0)
    a = t.groupby(["game_pk", "half", "per"])[["rv", "wv", "rh", "wh"]].sum().unstack(["half", "per"])
    a.columns = [f"{v}_{h}{p}" for v, h, p in a.columns]
    whole = t.groupby("game_pk")[["rv", "wv", "rh", "wh"]].sum()
    Gx = G[["game_pk", "date", "park", "ump", "series", "season"]].set_index("game_pk").join(a).join(whole)
    for k in ("v", "h"):
        for h in "TB":
            for p in "EL":
                Gx[f"{k}_{h}{p}"] = Gx[f"r{k}_{h}{p}"] / Gx[f"w{k}_{h}{p}"]
                Gx[f"I{k}_{h}{p}"] = Gx[f"w{k}_{h}{p}"]
        Gx[f"{k}G"] = Gx[f"r{k}"] / Gx[f"w{k}"]
        Gx[f"I{k}G"] = Gx[f"w{k}"]
    return Gx.reset_index().sort_values(["date", "game_pk"]).reset_index(drop=True)


def dev_frame(Gx, k):
    mA, mB = zone.loo_season_means(Gx, f"{k}G", f"I{k}G")
    d = Gx[["game_pk", "date", "park", "ump", "series"]].copy()
    for h in "TB":
        d[f"e{h}"] = Gx[f"{k}_{h}E"].to_numpy() - mA
        d[f"l{h}"] = Gx[f"{k}_{h}L"].to_numpy() - mB
    return d.replace([np.inf, -np.inf], np.nan).dropna(subset=["eT", "eB", "lT", "lB"]).reset_index(drop=True)


def pairs(d, mode):
    if mode == "within":
        return d[["game_pk", "eT", "eB", "lT", "lB"]].assign(cl=d.game_pk)
    dd, nxt = neighbour(d, mode)
    ok = nxt >= 0
    n = nxt[ok]
    pp = pd.DataFrame({"game_pk": dd.game_pk[ok].to_numpy(), "eT": dd.eT[ok].to_numpy(), "lB": dd.lB.to_numpy()[n],
                       "eB": dd.eB[ok].to_numpy(), "lT": dd.lT.to_numpy()[n],
                       "cl": np.minimum(dd.game_pk[ok].to_numpy(), dd.game_pk.to_numpy()[n])})
    return pp


def boot_cl(pp, nb=1000, seed=11):
    rng = np.random.default_rng(seed)
    cl = pp.cl.to_numpy()
    u = np.unique(cl)
    rows = {c: np.where(cl == c)[0] for c in u}
    vals = []
    for _ in range(nb):
        take = np.concatenate([rows[c] for c in rng.choice(u, len(u))])
        vals.append(zone.cross_cov(pp.iloc[take]))
    return list(np.percentile(vals, [2.5, 97.5]))


if __name__ == "__main__":
    tks, allG = season_frames("base")
    R, pool = {}, {}
    for s in DEV:
        G = allG[allG.season == s].reset_index(drop=True)
        tk = tks[s][0]
        Gx = shift_cells(tk, G)
        d = {"S": zone.cov_pairs(G, "th", "loo").merge(G[["game_pk", "date", "park", "ump", "series"]], on="game_pk"),
             "V": dev_frame(Gx, "v"), "H": dev_frame(Gx, "h")}
        Rs = {}
        for k, dk in d.items():
            Rs[f"{k}_same_within"] = zone.same_cov(dk)
            for mode in ("within", "series", "park_other", "dh", "ump"):
                pp = pairs(dk, mode)
                pool.setdefault(f"{k}_{mode}", []).append(pp)
                Rs[f"{k}_{mode}"] = {"cross": zone.cross_cov(pp), "n": len(pp)}
        # the primary's covariance on the doubleheader games themselves (within game), to compare like with like
        dhp = pairs(d["S"], "dh")
        w = d["S"][d["S"].game_pk.isin(dhp.game_pk)]
        Rs["S_within_on_dh_games"] = {"cross": zone.cross_cov(w), "n": len(w)}
        pool.setdefault("S_within_on_dh_games", []).append(w.assign(cl=w.game_pk)[["game_pk", "eT", "eB", "lT", "lB", "cl"]])
        R[s] = Rs
        log(s, json.dumps(Rs, default=float))
    R["pooled"] = {}
    for k, v in pool.items():
        pp = pd.concat(v, ignore_index=True)
        R["pooled"][k] = {"cross": zone.cross_cov(pp), "ci": boot_cl(pp, 500 if len(pp) > 1000 else 1000), "n": len(pp), "clusters": int(pp.cl.nunique())}
        log("pooled", k, R["pooled"][k])
    R["peak_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    json.dump(R, open(OUT, "w"), indent=1, default=float)
    log("done")
