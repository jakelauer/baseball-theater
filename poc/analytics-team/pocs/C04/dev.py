"""C04 development run on 2023 and 2024 Statcast: every variant, robustness row, placebo and balance check,
and the power of the frozen test. Never reads 2025 or 2026.
Run: python3 poc/analytics-team/pocs/C04/dev.py   (about 3 minutes, one core, ~1.2 GB)
Writes poc/analytics-team/pocs/C04/scratch/dev_out.json and prints the tables.
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from scipy.stats import norm as N
import retreat as R

SCR = os.path.join(R.HERE, "scratch"); os.makedirs(SCR, exist_ok=True)
DEV = (2023, 2024)
PRIMARY_TERMS = ("pre", "margin", "pc", "park", "season")
PASS_MARK = -3.0
rv_table = pd.read_csv(os.path.join(R.FROZEN, "rv_table.csv"))
cells = {False: pd.read_csv(os.path.join(R.FROZEN, "cells_nospray.csv")).cell.astype(str),
         True: pd.read_csv(os.path.join(R.FROZEN, "cells_spray.csv")).cell.astype(str)}
out = {}


def trig_table(season, with_prev=True):
    f = os.path.join(SCR, f"trig_{season}{'' if with_prev else '_noprev'}.parquet")
    if os.path.exists(f): return pd.read_parquet(f)
    T, d, _ = R.season_triggers(season, rv_table, with_prev=with_prev)
    T.to_parquet(f); return T


def reg_row(T, spray, terms, label, size="n_post", y="post_dev", need="n_post", B=1000):
    S = R.restrict(T, spray, cells[spray], need=need)
    X = R.design(S, terms)
    est, lo, hi, dr = R.game_boot(S, lambda m: R.retreat_coef(S, X, m, size=size, y=y), B=B)
    r = dict(label=label, est=est, lo=lo, hi=hi, sd=float(np.nanstd(dr)), n_hr=int(S.hr.sum()), n_out=int((1 - S.hr).sum()))
    print(f"  {label:58s} {est:+6.2f} [{lo:+6.2f}, {hi:+6.2f}]  HR {r['n_hr']:5d}  out {r['n_out']:5d}")
    return r


def diff_row(T, spray, col, size, label, need, k=100.0, B=1000):
    S = R.restrict(T, spray, cells[spray], need=need)
    est, lo, hi, dr = R.game_boot(S, lambda m: R.wdiff(S, col, size, m, k), B=B)
    r = dict(label=label, est=est, lo=lo, hi=hi, sd=float(np.nanstd(dr)), n_hr=int(S.hr.sum()), n_out=int((1 - S.hr).sum()))
    print(f"  {label:58s} {est:+6.2f} [{lo:+6.2f}, {hi:+6.2f}]  HR {r['n_hr']:5d}  out {r['n_out']:5d}")
    return r


def block(name, T, pooled):
    terms = PRIMARY_TERMS if pooled else tuple(t for t in PRIMARY_TERMS if t != "season")
    rows = []
    print(f"\n=== {name} ===")
    print(" Test A (retreat), usage points, home run minus loud out, 95% game-bootstrap interval")
    rows.append(reg_row(T, False, terms, "A primary: no spray (2026 version)"))
    rows.append(reg_row(T, True, terms, "A spray-matched (2025 version)"))
    print(" Robustness and variants (not judged)")
    rows.append(diff_row(T, False, "post_dev", "n_post", "no spray, unadjusted weighted difference", "n_post"))
    rows.append(diff_row(T, True, "post_dev", "n_post", "spray, unadjusted weighted difference", "n_post"))
    rows.append(reg_row(T[T.n_full == 1], False, terms, "no spray, full 15-pitch window only"))
    rows.append(reg_row(T[T.n_full == 1], True, terms, "spray, full 15-pitch window only"))
    for drop in ("margin", "park", "pc", "pre"):
        rows.append(reg_row(T, False, tuple(t for t in terms if t != drop), f"no spray, without {drop}"))
    for g in R.GROUPS:
        rows.append(reg_row(T[T.grp == g], False, terms, f"no spray, group {g} only"))
        rows.append(reg_row(T[T.grp == g], True, terms, f"spray, group {g} only"))
    print(" Placebos and negative controls (expected near zero)")
    rows.append(diff_row(T, False, "pre_dev", "n_pre", "P1 pre-trigger usage (15 before), no spray", "n_pre"))
    rows.append(diff_row(T, True, "pre_dev", "n_pre", "P1 pre-trigger usage (15 before), spray", "n_pre"))
    rows.append(diff_row(T, False, "opp_dev", "n_opp", "P2 other team's next 15 pitches, group g, no spray", "n_opp"))
    rows.append(diff_row(T, True, "opp_dev", "n_opp", "P2 other team's next 15 pitches, group g, spray", "n_opp"))
    # P3: among loud outs with a runner on third and 0-1 outs: a sac fly (a run scores, no home run) vs other outs
    L = T[(T.hr == 0) & ((T.base_start.astype(int) & 4) > 0)].copy()
    L["hr"] = (L.ev == "sac_fly").astype(int)
    rows.append(reg_row(L, False, tuple(t for t in terms if t != "park"), "P3 loud sac fly vs other loud out (runner on 3rd)"))
    print(" Secondary reads: run value, runs per 100 pitches, batting side (frozen context-neutral value)")
    rows.append(diff_row(T, False, "rv_g", "n_gpost", "B: group-g pitches in the window, no spray", "n_gpost"))
    rows.append(diff_row(T, True, "rv_g", "n_gpost", "B: group-g pitches in the window, spray", "n_gpost"))
    rows.append(diff_row(T, False, "rv_all", "n_post", "S2: all pitches in the window, no spray", "n_post"))
    rows.append(diff_row(T, True, "rv_all", "n_post", "S2: all pitches in the window, spray", "n_post"))
    print(" Balance (home run minus reweighted loud out)")
    T = T.assign(whr=np.where(T.sw_g > 0, T.wh_g / T.sw_g.clip(lower=1), np.nan), anyon=(T.base_start > 0).astype(float),
                 pullsh=(T.sbin == 0).astype(float), one=1.0)
    for spray in (False, True):
        tag = "spray" if spray else "no spray"
        for col, k, lab in (("pre_dev", 100, "pre-trigger usage dev (pts)"), ("margin_after", 1, "margin after play (runs)"),
                            ("pc", 1, "pitch count at trigger"), ("anyon", 100, "runners on at PA start (pts)"),
                            ("whr", 100, "group-g whiff/swing tonight before (pts)"), ("pullsh", 100, "pulled share (pts)"),
                            ("n_full", 100, "full 15-pitch window (pts)"), ("n_post", 1, "pitches in window")):
            rows.append(diff_row(T, spray, col, None, f"bal {tag}: {lab}", "one", k=k, B=300))
    out[name] = rows


if __name__ == "__main__":
    Ts = {}
    for y in DEV:
        Ts[y] = trig_table(y)
    # P3 needs the out type of each trigger: re-read the events (kept out of the frozen trigger code)
    for y in DEV:
        d = R.load_season(y)
        Ts[y]["ev"] = pd.Series(d.event.to_numpy()[Ts[y].i.to_numpy()]).to_numpy()
        del d
    for y in DEV: block(str(y), Ts[y], pooled=False)
    P = pd.concat([Ts[y] for y in DEV], ignore_index=True)
    block("2023+2024 pooled", P, pooled=True)
    # norm variant: 2024 without last season in the norm (screen spec says this season + last)
    print("\n=== norm variant, 2024 ===")
    T0 = trig_table(2024, with_prev=False)
    out["norm_noprev_2024"] = [reg_row(T0, False, ("pre", "margin", "pc", "park"), "A no spray, norm without 2023")]
    # power of the frozen primary (no spray, one season) at the pooled development estimate
    pooled = out["2023+2024 pooled"][0]["est"]
    sds = [out[str(y)][0]["sd"] for y in DEV]
    sd1 = float(np.mean(sds))
    pw_point = N.cdf((PASS_MARK - pooled) / sd1)
    pw_both = N.cdf(min((PASS_MARK - pooled) / sd1, (-1.96 * sd1 - pooled) / sd1))
    sp = out["2023+2024 pooled"][1]["est"]; sds2 = float(np.mean([out[str(y)][1]["sd"] for y in DEV]))
    pw_spray = N.cdf(min((PASS_MARK - sp) / sds2, (-1.96 * sds2 - sp) / sds2))
    out["power"] = dict(pooled_est=pooled, one_season_sd=sd1, power_pass=pw_both, power_point_only=pw_point,
                        spray_pooled_est=sp, spray_one_season_sd=sds2, spray_power_pass=pw_spray)
    print("\npower:", json.dumps(out["power"], indent=1))
    json.dump(out, open(os.path.join(SCR, "dev_out.json"), "w"), indent=1, default=float)
