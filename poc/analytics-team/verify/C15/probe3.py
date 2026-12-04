"""C15 attack, third probes: batter-clustered bootstrap, the physical (reliability-shrunk) reading, quick-at-bat
controls, and join checks. Development seasons only.  python3 poc/analytics-team/verify/C15/probe3.py
"""
import os, sys

sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics-team/pocs/C15")
import numpy as np
import pandas as pd
import c15

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch")
CTL = ("sofar_z", "form30_z", "night_z")
f = lambda d: f"{d['est']:+5.2f} ({d['lo']:+6.2f}, {d['hi']:+6.2f}) p={d['p']:.3f}"
# the builder's own shrink factors (DEV-RESULT, 2024), interpolated linearly, flat beyond 8
SHR = {1: 0.094, 2: 0.172, 3: 0.237, 4: 0.293, 6: 0.384, 8: 0.453}
lam = lambda n: np.interp(np.clip(n, 1, 8), list(SHR), list(SHR.values()))


def fit(T, x, controls=CTL, cluster="day", nb=500, std=True):
    T = T.dropna(subset=[x, "y", *controls])
    xv = c15.zs(T[x]) if std else T[x].to_numpy(float)
    X = np.column_stack([np.ones(len(T)), xv] + [T[c].to_numpy(float) for c in controls])
    b, dr = c15.ols_day_boot(X, T.y.to_numpy(float), T[cluster].to_numpy(), n_boot=nb)
    return dict(c15.summarize(b, dr, 1), n=len(T))


for s in (2024, 2023):
    P = pd.read_parquet(f"{D}/P_{s}.parquet")
    print(f"\n==================== {s} ({len(P)} PAs) ====================")
    print("[a] cluster choice: game-day (frozen) vs batter")
    for nm, S in [("all", P), ("<=3", P[P.nsw <= 3]), (">=4", P[P.nsw >= 4])]:
        print(f"  {nm:4s} day {f(fit(S, 'rel'))} | batter {f(fit(S, 'rel', cluster='batter'))}")

    print("[b] physical model: the reading shrunk by its swing-count reliability (an estimate of true tonight-state, mph)")
    P["rel_eb"] = P.rel * lam(P.nsw)
    for nm, x in [("raw rel, per mph", "rel"), ("shrunk rel, per mph of true state", "rel_eb")]:
        r = fit(P, x, std=False); print(f"  {nm:36s} {f(r)}")
    for nm, x in [("raw rel", "rel"), ("shrunk rel", "rel_eb")]:
        T = P.dropna(subset=[x, "y"]); X = np.column_stack([np.ones(len(T)), T[x]] + [T[c] for c in CTL]); y = T.y.to_numpy()
        b = np.linalg.lstsq(X, y, rcond=None)[0]; X0 = X[:, [0, 2, 3, 4]]; b0 = np.linalg.lstsq(X0, y, rcond=None)[0]
        print(f"  {nm:12s} SSR reduction vs controls only: {((y - X0 @ b0) ** 2).sum() - ((y - X @ b) ** 2).sum():.4f}")
    # expected per-mph interaction with swing count under the physical model, given the overall per-mph slope
    main = fit(P, "rel", std=False)["est"]; beta = main / lam(P.nsw).mean()
    print(f"  overall per-mph slope {main:+.2f}; implied true-state slope {beta:+.2f} pts per mph; physical model expects the per-mph slope"
          f" at 4+ swings to be {lam(P[P.nsw >= 4].nsw).mean() / lam(P[P.nsw <= 3].nsw).mean():.2f}x that at <=3")

    print("[c] quick at-bats and approach as controls (teammate-relative pitches seen, walks, strikeouts in trips 1-2)")
    for c in ("n_pitches", "n_bb12", "n_k12", "n_inplay"):
        P[c + "_z"] = c15.zs(P[c].fillna(P[c].mean()))
    P["rel_npit_z"] = c15.zs(P.rel_n_pitches.fillna(0))
    extra = CTL + ("n_pitches_z", "n_bb12_z", "n_k12_z", "n_inplay_z", "rel_npit_z")
    for nm, S in [("all", P), ("<=3", P[P.nsw <= 3]), (">=4", P[P.nsw >= 4])]:
        print(f"  {nm:4s} {f(fit(S, 'rel', controls=extra))}")

    print("[d] join checks on the cached rows")
    print("  duplicate (game_pk, batter, at_bat) late PAs:", int(P.duplicated(["game_pk", "batter", "at_bat"]).sum()),
          "| batter-games with >1 reading row:", int(pd.read_parquet(f"{D}/g_{s}.parquet").duplicated(["game_pk", "batter"]).sum()))
    Q = pd.read_parquet(f"{c15.LAB}/unified_{s}.parquet", columns=["game_pk", "at_bat", "is_pa"], filters=[("is_pa", "==", True)])
    print("  is_pa rows per (game_pk, at_bat) > 1:", int(Q.duplicated(["game_pk", "at_bat"]).sum()), "of", len(Q))
    Z = pd.read_parquet(f"{c15.LAB}/unified_{s}.parquet", columns=["game_pk", "batter", "at_bat", "is_pa"])
    k = Z.groupby(["game_pk", "batter", "at_bat"]).is_pa.any()
    print("  at-bats with pitches but no completed PA (inflate the trip count):", int((~k).sum()), "of", len(k))
