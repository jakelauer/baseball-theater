"""R03 attack a2b: are the smaller estimates under tighter fixed effects caused by the fixed effect, or by the smaller
sample it leaves? For each tight specification, the primary is re-run on exactly the rows that specification keeps
(after its singleton dropping), and both seasons are pooled by inverse variance.

  taskset -c 0 python3 poc/analytics-team/verify/R03/attack/a2b_same_sample.py
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pocs", "R03"))
import numpy as np, pandas as pd
import r03 as R

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch")
KEY = ["game_pk", "at_bat_number", "pitch_number"]
res = {}
for y in (2023, 2024):
    f = pd.read_parquet(os.path.join(R.HERE, "scratch", f"units_{y}.parquet"))
    f = f.merge(pd.read_parquet(os.path.join(OUT, f"extra_{y}.parquet")), on=KEY, how="left", validate="one_to_one")
    L = f[f.arm.isin(["loud", "soft"])].reset_index(drop=True); s_ = lambda v: v.astype(str)
    zm = (L.sz_top + L.sz_bot) / 2; zh = (L.sz_top - L.sz_bot) / 2
    gx = np.floor(L.plate_x / 0.25).clip(-8, 8).fillna(99).astype(int).astype(str)
    gz = np.floor((L.plate_z - zm) / zh / 0.2).clip(-10, 10).fillna(99).astype(int).astype(str)
    fine = L.cls + "|" + s_(L.balls) + "|" + gx + "|" + gz + "|" + L.pre1.fillna(2).astype(int).astype(str) + "|" + s_(L.ubin)
    sat = L.st + "|" + s_(L.looks.clip(upper=3)) + s_(L.run.clip(upper=3)) + s_(L.pnum.clip(upper=9)) + s_(L.prior_f2.clip(upper=3))
    base = [L.st, L.pitcher, L.batter]
    specs = {"plate-appearance FE": base + [s_(L.game_pk) + "_" + s_(L.at_bat_number)],
             "batter x game FE": base + [s_(L.batter) + "_" + s_(L.game_pk)],
             "pitcher x batter FE": base + [s_(L.pitcher) + "_" + s_(L.batter)],
             "location grid stratum": [fine, L.pitcher, L.batter],
             "history x stratum FE": [sat, L.pitcher, L.batter]}
    for lab, fe in specs.items():
        keep = R.drop_singletons(fe); K = L[keep].reset_index(drop=True)
        Xk = np.column_stack([(K.arm == "loud").to_numpy(float), R.history(K)])
        if lab == "history x stratum FE":
            rt = R.fe_ols(K.rep, Xk[:, :1], [sat[keep].to_numpy(), K.pitcher, K.batter], K.game_pk)
        else:
            rt = R.fe_ols(K.rep, Xk, [np.asarray(v)[keep] for v in fe], K.game_pk)
        rp = R.fe_ols(K.rep, Xk, [K.st, K.pitcher, K.batter], K.game_pk)
        res.setdefault(lab, []).append((R.coef(rt), R.coef(rp), rt["n"], rp["n"]))
        print(f"{y} {lab:24s} tight {R.fmt(R.coef(rt))} n={rt['n']:,} | primary on the same rows {R.fmt(R.coef(rp))} n={rp['n']:,}")


def pool(ts):
    w = np.array([1 / t[1] ** 2 for t in ts]); e = np.array([t[0] for t in ts]); m = (w * e).sum() / w.sum(); s = np.sqrt(1 / w.sum())
    return f"{m:+6.2f} [{m - 1.96 * s:+6.2f}, {m + 1.96 * s:+6.2f}]"


print("\npooled 2023-24 (inverse variance): tight spec | primary on the same rows")
for lab, v in res.items():
    print(f"  {lab:24s} {pool([a[0] for a in v])} | {pool([a[1] for a in v])}")
