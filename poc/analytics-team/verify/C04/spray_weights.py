"""C04 attack: weight concentration and trimming for the spray version (the 2025 second judge), on the builder's
cached development trigger tables (2023, 2024)."""
import os, sys
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, "poc/analytics-team/pocs/C04")
import numpy as np, pandas as pd
import retreat as R
TERMS = ("pre", "margin", "pc", "park")
cs = pd.read_csv(os.path.join(R.FROZEN, "cells_spray.csv")); cs["cell"] = cs.cell.astype(str)
for y in (2023, 2024):
    T = pd.read_parquet(f"poc/analytics-team/pocs/C04/scratch/trig_{y}.parquet")
    for lab, cells in (("frozen 2-98%", cs.cell), ("trimmed 10-90%", cs[(cs.hr_rate > .1) & (cs.hr_rate < .9)].cell)):
        S = R.restrict(T, True, cells); X = R.design(S, TERMS)
        w = R.cell_weights(S._cell.to_numpy(), S.hr.to_numpy(), np.ones(len(S))) * S.n_post.to_numpy()
        wo = w[S.hr.to_numpy() == 0]
        e, lo, hi, dr = R.game_boot(S, lambda m: R.retreat_coef(S, X, m), B=300, seed=4)
        order = np.argsort(-np.where(S.hr == 0, w, 0)); tr = []
        for k in range(0, 31):
            keep = np.ones(len(S), bool); keep[order[:k]] = False
            Sk = S[keep].reset_index(drop=True); Sk["_cell"] = R.cell_ids(Sk, True); tr.append(R.retreat_coef(Sk, R.design(Sk, TERMS)))
        print(f"{y} spray {lab}: {e:+.2f} [{lo:+.2f}, {hi:+.2f}] sd {np.nanstd(dr):.2f}; out ESS {wo.sum()**2/(wo**2).sum():.0f} of {wo.size}; "
              f"leave-k-heaviest-out range k<=30: {min(tr):+.2f} to {max(tr):+.2f}", flush=True)
