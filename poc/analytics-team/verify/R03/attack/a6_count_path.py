"""R03 attack a6: how the plate appearance reached two strikes, and what earlier pitches of the fouled class did.

  taskset -c 0 python3 poc/analytics-team/verify/R03/attack/a6_count_path.py

Rowan's whiff effect and NOTES' adaptivity say a whiff on a class makes the battery repeat it; a hitter who just
whiffed on a class is also less likely to foul it hard. The primary's history dummies count looks, not results, so
this is not held. Adds, per unit: earlier whiffs / called strikes / balls / fouls on the fouled class in this PA
(0, 1, 2+ each), the previous pitch's result, and the pitch that made strike two (its result and whether it was the
fouled class). Development seasons only.
"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "pocs", "R03"))
import numpy as np, pandas as pd
import r03 as R

KEY = ["game_pk", "at_bat_number", "pitch_number"]
RES = {"swinging_strike": "wh", "swinging_strike_blocked": "wh", "foul_tip": "wh", "missed_bunt": "wh", "called_strike": "cs",
       "ball": "b", "blocked_ball": "b", "pitchout": "b", "foul": "f", "foul_bunt": "f", "foul_pitchout": "f"}
for y in (2023, 2024):
    s = pd.read_parquet(os.path.join(R.SAVANT, f"{y}.parquet"), columns=["game_type"] + KEY + ["pitch_type", "description", "strikes"])
    s = s[s.game_type == "R"].sort_values(KEY).reset_index(drop=True)
    s["cls"] = s.pitch_type.astype(object).map(R.GROUP); s["res"] = s.description.astype(str).map(RES).fillna("o")
    pa = [s.game_pk, s.at_bat_number]; g = s.groupby(pa, sort=False)
    s["prev_res"] = g.res.shift(1).fillna("none")
    # earlier results on this pitch's class in this PA
    for r_ in ("wh", "cs", "b", "f"):
        for c in R.GROUPS:
            x = ((s.cls == c) & (s.res == r_)).astype(int); s[f"_{r_}{c}"] = x.groupby(pa, sort=False).cumsum() - x
        s["e_" + r_] = 0
        for c in R.GROUPS:
            m = s.cls == c; s.loc[m, "e_" + r_] = s.loc[m, f"_{r_}{c}"]
    s.drop(columns=[c for c in s.columns if c.startswith("_")], inplace=True)
    # the pitch that made strike two: the last pitch in the PA thrown at one strike that became a strike
    one = (s.strikes == 1) & s.res.isin(["wh", "cs", "f"])
    s["_k2res"] = np.where(one, s.res, None); s["_k2cls"] = np.where(one, s.cls, None)
    s["k2res"] = s.groupby(pa, sort=False)["_k2res"].ffill(); s["k2cls"] = s.groupby(pa, sort=False)["_k2cls"].ffill()
    s["k2same"] = (s.k2cls == s.cls).astype(int)
    f = pd.read_parquet(os.path.join(R.HERE, "scratch", f"units_{y}.parquet"))
    f = f.merge(s[KEY + ["prev_res", "e_wh", "e_cs", "e_b", "e_f", "k2res", "k2same"]], on=KEY, how="left", validate="one_to_one")
    del s
    L = f[f.arm.isin(["loud", "soft"])].reset_index(drop=True); loud = (L.arm == "loud").to_numpy(float)[:, None]
    fe = [L.st, L.pitcher, L.batter]; X = np.hstack([loud, R.history(L)])
    print(f"\n===== {y}")
    bal = L.groupby("arm")[["e_wh", "e_cs", "e_b", "e_f"]].mean().round(3)
    print("raw means by arm (earlier results on the fouled class in this PA):"); print(bal.to_string())
    print("strike-two result share by arm:", L.groupby("arm").k2res.value_counts(normalize=True).round(3).to_dict())
    r = R.fe_ols(L.rep, X, fe, L.game_pk); print(f"  primary                                                         {R.fmt(R.coef(r))}")
    P = R.dummies(L.e_wh.clip(upper=2), L.e_cs.clip(upper=2), L.e_b.clip(upper=2), L.e_f.clip(upper=2))
    r = R.fe_ols(L.rep, np.hstack([X, P]), fe, L.game_pk); print(f"  + earlier whiffs/called/balls/fouls on this class in the PA    {R.fmt(R.coef(r))}")
    Q = R.dummies(L.prev_res, L.k2res.fillna("na"), L.k2same)
    r = R.fe_ols(L.rep, np.hstack([X, P, Q]), fe, L.game_pk); print(f"  + previous pitch's result, strike-two result and class         {R.fmt(R.coef(r))}")
    path = L.k2res.fillna("na") + L.k2same.astype(str) + "|" + L.e_wh.clip(upper=1).astype(str) + L.prev_res
    r = R.fe_ols(L.rep, np.hstack([X, P]), fe + [L.st + "|" + path], L.game_pk); print(f"  path x stratum FE                                               {R.fmt(R.coef(r))}  n={r['n']:,}")
