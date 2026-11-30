"""Stage 3 (clean-room replication): calibrate on 1998-2014, score on 2015-2025 (2020 left out).

Run from the worktree root:  python3 poc/value-discovery/agents/replicate-core/stage3_score.py [raw|park|parkadj]

Each design is a linear combination of the pieces written by stage 2. For every design: ballasts
(PA, BF, fielding) chosen on a grid and intercept + slopes by least squares, on training seasons only.
Error = RMSE in wins per 162 against BaseRuns + PythagenPat expected wins of the other half.
Paired differences: bootstrap over the 300 held-out team-seasons (all splits of a team-season kept together).
"""
import itertools
import json
import sys
from pathlib import Path

import numpy as np

D = Path("poc/value-discovery/agents/replicate-core")
PHI = 0.465

# design -> (offence pieces, pitcher pieces, fielder pieces) as {piece: weight}
OFF = {"off": 1, "repl_b": 1}


def ours(phi, off=OFF, fld=True):
    f = {"fraw": 1, "fpotsh": phi, "frawsh": -1, "cval": 1} if fld else {"cval": 1}
    return (off, {"pfix": 1, "ppot": 1 - phi, "repl_p": 1}, f)


DESIGNS = {
    "ours": ours(PHI),
    "fg": (OFF, {"pF": 1, "repl_p": 1}, {"fraw": 1, "cval": 1}),
    "br": (OFF, {"pB": 1, "pBfld": -1, "pBcat": -1, "repl_p": 1}, {"fraw": 1, "cval": 1}),
    # one-change-at-a-time variants of ours
    "ours_no_baserunning": ours(PHI, off={"off": 1, "brun": -1, "repl_b": 1}),
    "ours_phi0": ours(0.0),
    "ours_phi1": ours(1.0),
    "ours_pitcher_keeps_all_bip": ours(0.0, fld=False),
    "ours_fielders_full_raw_rating": (OFF, {"pfix": 1, "ppot": 1 - PHI, "repl_p": 1}, {"fraw": 1, "cval": 1}),
    # diagnostic designs
    "br_re24": (OFF, {"pBre": 1, "pBfld": -1, "pBcat": -1, "repl_p": 1}, {"fraw": 1, "cval": 1}),
    "br_no_fielding_removed": (OFF, {"pB": 1, "repl_p": 1}, {"cval": 0}),
    "fg_no_fielders": (OFF, {"pF": 1, "repl_p": 1}, {"cval": 1}),
}
FAM = {"off": "b", "brun": "b", "repl_b": "b", "pfix": "p", "ppot": "p", "pF": "p", "pB": "p", "pBre": "p", "park_b": "b", "park_p": "p", "pBfld": "p", "pBcat": "p", "repl_p": "p",
       "fraw": "f", "fpotsh": "f", "frawsh": "f", "cval": "f"}


def combo(Z, spec):
    return sum(w * Z["P_" + p] for p, w in spec.items())  # (n_k, n_obs)


def ols(X, y):
    X1 = np.column_stack([np.ones(len(y))] + X)
    beta = np.linalg.lstsq(X1, y, rcond=None)[0]
    return beta


def pred(beta, X):
    return beta[0] + sum(b * x for b, x in zip(beta[1:], X))


def xs(mode, o, p, f):
    if mode == "off_def":
        return [o, p + f]
    if mode == "pos_pit":
        return [o + f, p]
    if mode == "one":
        return [o + p + f]
    return [o, p, f]


def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "raw"      # raw | park (park-neutral target, WAR unadjusted) | parkadj (both neutral)
    dst = f"results_{target}.json"
    Z = dict(np.load(D / "scratch/split_pieces.npz", allow_pickle=True))
    year, y = Z["year"], Z["y" if target == "raw" else "y_park"]
    designs = DESIGNS
    if target == "parkadj":  # debit batters and credit pitchers for the parks of their half-A games
        designs = {n: ({**so, "park_b": -1}, {**sp, "park_p": 1}, sf) for n, (so, sp, sf) in DESIGNS.items()}
    train = year <= 2014
    test = (year >= 2015) & (year != 2020)
    ts = np.array([f"{a}_{b}" for a, b in zip(year, Z["team"])])
    uts, inv = np.unique(ts[test], return_inverse=True)
    rng = np.random.default_rng(7)
    boot = rng.integers(0, len(uts), size=(4000, len(uts)))
    n_per = np.bincount(inv)
    res = {"n_obs_train": int(train.sum()), "n_obs_test": int(test.sum()), "n_test_team_seasons": int(len(uts)),
           "n_splits": int(Z["split"].max() + 1), "modes": {}}
    for mode in ["off_def", "pos_pit", "one", "three"]:
        sse, table = {}, {}
        for name, (so, sp, sf) in designs.items():
            O, P, F = combo(Z, so), combo(Z, sp), combo(Z, sf)
            best = None
            for i, j, k in itertools.product(range(O.shape[0]), range(P.shape[0]), range(F.shape[0])):
                X = xs(mode, O[i], P[j], F[k])
                beta = ols([x[train] for x in X], y[train])
                e = np.sqrt(np.mean((pred(beta, [x[train] for x in X]) - y[train]) ** 2))
                if best is None or e < best[0]:
                    best = (e, i, j, k, beta)
            e_tr, i, j, k, beta = best
            X = xs(mode, O[i], P[j], F[k])
            err = (pred(beta, [x[test] for x in X]) - y[test]) ** 2
            sse[name] = np.bincount(inv, weights=err)
            per_split = [float(np.sqrt(err[Z["split"][test] == s].mean())) for s in range(res["n_splits"])]
            table[name] = {"rmse_test": float(np.sqrt(err.mean())), "rmse_train": float(e_tr), "ballast_idx": [i, j, k],
                           "beta": [float(b) for b in beta], "rmse_test_by_split": per_split,
                           "rmse_2020": float(np.sqrt(np.mean((pred(beta, [x[year == 2020] for x in X]) - y[year == 2020]) ** 2)))}

        def brmse(name):
            return np.sqrt(sse[name][boot].sum(axis=1) / n_per[boot].sum(axis=1))
        diffs = {}
        for a, b in [("ours", "fg"), ("ours", "br"), ("fg", "br"), ("ours_no_baserunning", "ours"), ("ours_phi0", "ours"), ("ours_phi1", "ours"),
                     ("ours_pitcher_keeps_all_bip", "ours"), ("ours_fielders_full_raw_rating", "ours"), ("br_no_fielding_removed", "br"), ("br_re24", "br"), ("ours", "br_re24"), ("fg", "br_re24"),
                     ("fg_no_fielders", "fg")]:
            dd = brmse(a) - brmse(b)
            diffs[f"{a} - {b}"] = {"diff": table[a]["rmse_test"] - table[b]["rmse_test"], "lo": float(np.percentile(dd, 2.5)),
                                   "hi": float(np.percentile(dd, 97.5))}
        # naive floor: predict every team at the training mean
        table["_constant"] = {"rmse_test": float(np.sqrt(np.mean((y[test] - y[train].mean()) ** 2)))}
        res["modes"][mode] = {"designs": table, "paired": diffs}
        print("==", mode)
        for n, t in table.items():
            print(f"  {n:32s} test {t['rmse_test']:.3f}  train {t.get('rmse_train', float('nan')):.3f}  k {t.get('ballast_idx')}  beta {np.round(t.get('beta', []), 3)}")
        for n, t in diffs.items():
            print(f"  {n:50s} {t['diff']:+.3f} ({t['lo']:+.3f}, {t['hi']:+.3f})")
    (D / dst).write_text(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
