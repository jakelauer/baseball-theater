"""R03 attack a5: history off-by-one checks, and the joint power of the frozen rule with and without a transition
placebo (pitch two back same class as pitch one back), on development seasons only.

  taskset -c 0 python3 poc/analytics-team/verify/R03/attack/a5_marks.py
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pocs", "R03"))
import numpy as np, pandas as pd
import r03 as R

O = {}
for y in (2023, 2024):
    f = pd.read_parquet(os.path.join(R.HERE, "scratch", f"units_{y}.parquet"))
    # ---- off-by-one: the history features must agree with each other and with pv1/pv2
    bad = {"pre1=1 but run<2": int(((f.pre1 == 1) & (f.run < 2)).sum()), "pre1=0 but run!=1": int(((f.pre1 == 0) & (f.run != 1)).sum()),
           "pre1&pre2 but run<3": int(((f.pre1 == 1) & (f.pre2 == 1) & (f.run < 3)).sum()),
           "pre1=1,pre2=0 but run!=2": int(((f.pre1 == 1) & (f.pre2 == 0) & (f.run != 2)).sum()),
           "looks < run-1": int((f.looks < f.run - 1).sum()), "looks > pnum": int((f.looks > f.pnum).sum()),
           "prior_f2 > pnum": int((f.prior_f2 > f.pnum).sum()), "pnum0 with pv1": int(((f.pnum == 0) & f.pv1.notna()).sum()),
           "pnum+1 != pitch_number": int((f.pnum + 1 != f.pitch_number).sum()), "strikes!=2": int((f.strikes != 2).sum())}
    print(y, "history consistency violations:", bad)
    o = R.frozen_tests(f); o["primary_check"] = o["primary"][0]
    L = f[f.arm.isin(["loud", "soft"]) & f.pre2.notna()].reset_index(drop=True)
    X = np.column_stack([(L.arm == "loud").to_numpy(float), R.dummies(L.pnum.clip(upper=9), L.prior_f2.clip(upper=3))])
    r = R.fe_ols((L.pv1 == L.pv2).astype(float), X, [L.st, L.pitcher, L.batter], L.game_pk)
    o["trans"] = R.coef(r); o["psi_trans"] = (r["psi"][:, 0] * 100, r["cid"])
    print(y, f"verdict {o['verdict']}; primary {R.fmt(o['primary'])}; registered placebo {R.fmt(o['placebo2'])}; transition placebo {R.fmt(o['trans'])}")
    O[y] = o

keys = ["primary", "placebo2", "loud_med", "med_soft", "noev", "trans"]
pooled = {}
for k in keys:
    w = np.array([1 / O[y][k][1] ** 2 for y in O]); e = np.array([O[y][k][0] for y in O]); pooled[k] = float((w * e).sum() / w.sum())
print("pooled:", {k: round(v, 2) for k, v in pooled.items()})


def power(o, mu, rule, n_sim=40000, seed=11):
    games = pd.Index(np.unique(np.concatenate([o["psi_" + k][1] for k in keys])))
    P = np.zeros((len(games), len(keys)))
    for j, k in enumerate(keys):
        v, cid = o["psi_" + k]; P[games.get_indexer(cid), j] = v
    C = P.T @ P; se = np.sqrt(np.diag(C)); m = np.array([mu[k] for k in keys])
    Z = np.random.default_rng(seed).multivariate_normal(m, C, size=n_sim); p, pl, lm, ms, ne, tr = Z.T
    base = (p <= -4) & (p + 1.96 * se[0] < 0) & (lm + 1.96 * se[2] < 0) & (ms <= 0) & (np.abs(ne) <= 2)
    B = (np.abs(pl) <= 2) & (p <= pl - 4); T = (np.abs(tr) <= 2) & (p <= tr - 4)
    return float((base & {"registered": B, "add transition": B & T, "replace with transition": T}[rule]).mean()), C[0, 5] / se[0] / se[5]


for y in O:
    for rule in ("registered", "add transition", "replace with transition"):
        pw, c = power(O[y], pooled, rule)
        print(f"{y} covariance, true = pooled dev: {rule:26s} power {pw:.3f}   corr(primary, transition) {c:+.2f}")
    # a confound-only world: primary -6 made entirely by plate-appearance mixing; a3 says transition ~ primary, registered ~ primary/5
    conf = {**pooled, "primary": -6.0, "loud_med": pooled["loud_med"], "placebo2": -1.2, "trans": -6.0}
    for rule in ("registered", "add transition"):
        print(f"{y} covariance, confound-only world (primary -6, registered -1.2, transition -6): {rule:16s} pass {power(O[y], conf, rule)[0]:.3f}")
