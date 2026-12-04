"""Checks for R03's estimator and helpers on synthetic data (no season is read).

  python3 poc/analytics-team/pocs/R03/test_r03.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import r03 as R


def test_fe_ols_matches_dummy_ols():
    rng = np.random.default_rng(0); n = 3000
    a, b, g = rng.integers(0, 40, n), rng.integers(0, 25, n), rng.integers(0, 300, n)
    x = rng.normal(size=n) + 0.3 * (a % 3); z = rng.integers(0, 3, n)
    y = 0.7 * x + 0.2 * (z == 1) + rng.normal(size=(40,))[a] + rng.normal(size=(25,))[b] + rng.normal(size=n)
    X = np.column_stack([x, R.dummies(z)])
    r = R.fe_ols(y, X, [a, b], g)
    keep = R.drop_singletons([a, b])
    D = np.column_stack([np.ones(keep.sum()), X[keep], R.dummies(a[keep]), R.dummies(b[keep])])
    beta = np.linalg.lstsq(D, y[keep], rcond=None)[0]
    assert abs(r["b"][0] - beta[1]) < 1e-6, (r["b"][0], beta[1])
    assert abs(r["b"][1] - beta[2]) < 1e-6
    # clustered SE vs brute force sandwich with the same CR1 factor
    u = y[keep] - D @ beta; Dinv = np.linalg.pinv(D.T @ D)
    gi = pd.factorize(g[keep])[0]; sc = np.zeros((gi.max() + 1, D.shape[1])); np.add.at(sc, gi, D * u[:, None])
    G, N = gi.max() + 1, keep.sum(); K = np.linalg.matrix_rank(D)
    V = Dinv @ (sc.T @ sc) @ Dinv * G / (G - 1) * (N - 1) / (N - K)
    assert abs(r["se"][0] - np.sqrt(V[1, 1])) / np.sqrt(V[1, 1]) < 0.02, (r["se"][0], np.sqrt(V[1, 1]))


def test_singletons_dropped():
    a = np.array([0, 0, 1, 2, 2, 3]); b = np.array([0, 1, 1, 2, 2, 2])
    k = R.drop_singletons([a, b])
    assert k.tolist() == [False, False, False, True, True, False], k


def test_arms_and_dose():
    ev = np.array([np.nan, 60, 75, 75.1, 80, 94.9, 95, 104.9, 105, 120])
    assert R.arm(ev).tolist() == ["noev", "soft", "soft", "med", "med", "med", "loud", "loud", "loud", "loud"]
    assert R.dose_bin(ev).tolist() == ["noev", "soft", "soft", "75-80", "80-85", "90-95", "95-100", "100-105", "105+", "105+"]


def test_pre_pa_usage_window():
    # one pitcher-game: PA1 has 20 pitches, all FB with norm 0.5 -> dev +0.5 for FB; PA2's FB pitch sees the last 15
    n1 = 20
    s = pd.DataFrame({"game_pk": 1, "pitcher": 9, "at_bat_number": [1] * n1 + [2, 2],
                      "cls": ["FB"] * n1 + ["BR", "FB"], "norm_FB": 0.5, "norm_BR": 0.3, "norm_OS": 0.2})
    m, n = R.pre_pa_usage(s)
    assert n[-1] == 15 and abs(m[-1] - 0.5) < 1e-9, (m[-1], n[-1])
    assert n[-2] == 15 and abs(m[-2] - (-0.3)) < 1e-9, (m[-2], n[-2])   # BR: 0 - 0.3 over 15 pitches
    assert n[0] == 0 and np.isnan(m[0])
    # a mixed history: first 10 BR then 10 FB; window of 15 = last 5 BR + 10 FB -> FB share 10/15
    s2 = s.copy(); s2.loc[:9, "cls"] = "BR"
    m2, n2 = R.pre_pa_usage(s2)
    assert abs(m2[-1] - (10 / 15 - 0.5)) < 1e-9, m2[-1]


if __name__ == "__main__":
    for k, v in list(globals().items()):
        if k.startswith("test_"): v(); print("ok", k)
