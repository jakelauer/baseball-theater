"""C04 development numbers after the verification fixes (2023 and 2024 Statcast only; never reads 2025 or 2026).

The no-spray primary now keeps only cells with 10% < HR rate < 90% (judge_fixes.load_cells). This reruns the
primary, its robustness rows, weight diagnostics (Kish effective sample, leave-10-heaviest-out, the 2-98% cells),
a pitcher-cluster bootstrap, the placebos and secondaries under the trimmed cells, and the power.
Uses the trigger tables cached by dev.py (scratch/trig_<season>.parquet; rebuilt here if missing).
Run: python3 poc/analytics-team/pocs/C04/dev_fixes.py   (about 3 minutes, one core)
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
from scipy.stats import norm as N
import retreat as R
import judge_fixes as F

SCR = os.path.join(R.HERE, "scratch"); os.makedirs(SCR, exist_ok=True)
rv_table = pd.read_csv(os.path.join(R.FROZEN, "rv_table.csv"))
PASS_MARK = -3.0
out = {}


def trig(season):
    f = os.path.join(SCR, f"trig_{season}.parquet")
    if os.path.exists(f): return pd.read_parquet(f)
    T, _, _ = R.season_triggers(season, rv_table); T.to_parquet(f); return T


def reg(S, terms, label, cluster="game_pk"):
    X = R.design(S, terms)
    e, lo, hi, dr = F.cluster_boot(S, lambda m: R.retreat_coef(S, X, m), cluster=cluster)
    print(f"  {label:56s} {e:+6.2f} [{lo:+6.2f}, {hi:+6.2f}] sd {np.nanstd(dr):.2f}  HR {int(S.hr.sum())} out {int((1 - S.hr).sum())}")
    return dict(label=label, est=e, lo=lo, hi=hi, sd=float(np.nanstd(dr)))


def diff(S, col, size, label):
    e, lo, hi, dr = F.cluster_boot(S, lambda m: R.wdiff(S, col, size, m))
    print(f"  {label:56s} {e:+6.2f} [{lo:+6.2f}, {hi:+6.2f}] sd {np.nanstd(dr):.2f}  HR {int(S.hr.sum())} out {int((1 - S.hr).sum())}")
    return dict(label=label, est=e, lo=lo, hi=hi, sd=float(np.nanstd(dr)))


def block(name, T, pooled):
    terms = ("pre", "margin", "pc", "park") + (("season",) if pooled else ())
    c10 = F.load_cells(False, True); c98 = F.load_cells(False, False); csp = F.load_cells(True, False)
    rows = []
    print(f"\n=== {name} ===")
    S = R.restrict(T, False, c10)
    rows.append(reg(S, terms, "A primary, no spray, 10-90% cells"))
    rows.append(reg(S, terms, "  same, pitcher-cluster bootstrap", cluster="pitcher"))
    print(f"  {'  loud-out effective sample (Kish)':56s} {F.kish_ess(S):.0f} of {int((1 - S.hr).sum())}")
    rows.append(reg(F.drop_heaviest_outs(S, 10), terms, "  leave the 10 heaviest loud outs out"))
    S98 = R.restrict(T, False, c98)
    rows.append(reg(S98, terms, "robustness: frozen 2-98% cells"))
    print(f"  {'  2-98% loud-out effective sample (Kish)':56s} {F.kish_ess(S98):.0f} of {int((1 - S98.hr).sum())}")
    rows.append(reg(F.drop_heaviest_outs(S98, 10), terms, "  2-98%, leave the 10 heaviest loud outs out"))
    Sf = S[S.n_full == 1].reset_index(drop=True); Sf["_cell"] = pd.factorize(Sf._cell)[0]
    rows.append(reg(Sf, terms, "10-90%, full 15-pitch window only"))
    for drop in ("margin", "park", "pc", "pre"):
        rows.append(reg(S, tuple(t for t in terms if t != drop), f"10-90%, without {drop}"))
    for g in R.GROUPS:
        rows.append(reg(R.restrict(T[T.grp == g], False, c10), terms, f"10-90%, group {g} only"))
    print(" placebos and secondaries under 10-90% cells (cell-weighted differences, pitch-weighted, no covariates)")
    rows.append(diff(R.restrict(T, False, c10, need="n_pre"), "pre_dev", "n_pre", "P1 pre-trigger usage"))
    rows.append(diff(R.restrict(T, False, c10, need="n_opp"), "opp_dev", "n_opp", "P2 other team's next 15, group g"))
    rows.append(diff(R.restrict(T, False, c10, need="n_gpost"), "rv_g", "n_gpost", "S1 test B, group-g pitches, runs/100"))
    rows.append(diff(S, "rv_all", "n_post", "S2 all window pitches, runs/100"))
    print(" spray version (2025 judge, frozen 2-98% cells)")
    Ssp = R.restrict(T, True, csp)
    rows.append(reg(Ssp, terms, "A spray"))
    rows.append(reg(Ssp, terms, "  spray, pitcher-cluster bootstrap", cluster="pitcher"))
    print(f"  {'  spray loud-out effective sample (Kish)':56s} {F.kish_ess(Ssp):.0f} of {int((1 - Ssp.hr).sum())}")
    rows.append(reg(F.drop_heaviest_outs(Ssp, 10), terms, "  spray, leave the 10 heaviest loud outs out"))
    out[name] = rows


def power(est, sd):
    return float(N.cdf(min((PASS_MARK - est) / sd, (-1.96 * sd - est) / sd)))


if __name__ == "__main__":
    Ts = {y: trig(y) for y in (2023, 2024)}
    for y in Ts: block(str(y), Ts[y], False)
    block("pooled", pd.concat(Ts.values(), ignore_index=True), True)
    pe = out["pooled"][0]["est"]
    sd_g = float(np.mean([out[y][0]["sd"] for y in ("2023", "2024")]))
    sd_p = float(np.mean([out[y][1]["sd"] for y in ("2023", "2024")]))
    sp = next(r for r in out["pooled"] if r["label"] == "A spray")["est"]
    sd_s = float(np.mean([next(r for r in out[y] if r["label"] == "A spray")["sd"] for y in ("2023", "2024")]))
    out["power"] = dict(pooled_est=pe, sd_game=sd_g, power_game=power(pe, sd_g), sd_pitcher=sd_p,
                        power_pitcher_sd=power(pe, sd_p), at_minus4=power(-4.0, sd_g), at_minus35=power(-3.5, sd_g),
                        spray_est=sp, spray_sd=sd_s, spray_power=power(sp, sd_s))
    print("\npower:", json.dumps(out["power"], indent=1))
    json.dump(out, open(os.path.join(SCR, "dev_fixes_out.json"), "w"), indent=1, default=float)
