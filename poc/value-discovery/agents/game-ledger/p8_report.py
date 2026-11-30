"""Rates as a manager trait (opportunity-normalised), P8 held-out pitcher tests, P8 mover test. Writes out/rates_reliability.csv, out/p8_*.csv."""
import numpy as np
import pandas as pd
from common import *
rng = np.random.default_rng(11)
TEST = [y for y in range(2015, 2026) if y != 2020]
TRAIN = list(range(1999, 2015))


def boot_corr(a, b, n=500):
    m = np.isfinite(a) & np.isfinite(b)
    a, b = a[m], b[m]
    if len(a) < 20:
        return np.nan, np.nan, np.nan, len(a)
    r = np.corrcoef(a, b)[0, 1]
    bs = [np.corrcoef(a[i], b[i])[0, 1] for i in (rng.integers(0, len(a), len(a)) for _ in range(n))]
    return r, np.percentile(bs, 2.5), np.percentile(bs, 97.5), len(a)


# ---------- (a) rates per opportunity
O = pd.read_parquet(SCR / "team_opp.parquet")
S = pd.read_parquet(SCR / "start_tto.parquet")
S["late"] = np.where(S.t >= 3, S.n, 0)
lv = S.groupby(["season", "pitteam", "odd_p"]).agg(starter_pa=("n", "sum"), late_pa=("late", "sum")).reset_index().rename(columns={"pitteam": "team", "odd_p": "odd"})
O = O.merge(lv, on=["season", "team", "odd"], how="left")
specs = {"bunt_rate": ("bunts", "bunt_chance", 60), "steal_rate": ("steal_att", "steal_chance", 200), "ibb_rate": ("ibb", "ibb_chance", 80), "leave_in_rate": ("late_pa", "starter_pa", 800)}
rows = []
for nm, (num, den, minden) in specs.items():
    for label, yrs in (("train 1999-2014", TRAIN), ("test 2015-2025 ex 2020", TEST)):
        h = O[O.season.isin(yrs)]
        w = h.pivot_table(index=["season", "team"], columns="odd", values=[num, den], aggfunc="sum")
        rate0, rate1 = w[(num, 0)] / w[(den, 0)], w[(num, 1)] / w[(den, 1)]
        ok = (w[(den, 0)] >= minden) & (w[(den, 1)] >= minden)
        r, lo, hi, n = boot_corr(rate0[ok].to_numpy(), rate1[ok].to_numpy())
        full = (w[(num, 0)] + w[(num, 1)]) / (w[(den, 0)] + w[(den, 1)])
        f = full.rename("rate").reset_index()
        nx = f.copy()
        nx["season"] -= 1
        mm = f.merge(nx, on=["season", "team"], suffixes=("", "_n"))
        r2, lo2, hi2, n2 = boot_corr(mm.rate.to_numpy(), mm.rate_n.to_numpy())
        rows.append({"rate": nm, "period": label, "league_rate": float(w[num].sum().sum() / w[den].sum().sum()), "sd_team_season": float(full.std()), "split_half_r": r, "lo": lo, "hi": hi, "n": n, "spearman_brown": 2 * r / (1 + r), "yty_r": r2, "yty_lo": lo2, "yty_hi": hi2, "n_pairs": n2})
RR = pd.DataFrame(rows).round(4)
RR.to_csv(OUT / "rates_reliability.csv", index=False)
print(RR.to_string())

# ---------- (b) P8: pitcher early-rate vs late-rate, held out odd -> even games
P = S.groupby(["pitcher", "season", "odd_p", "t"]).agg(n=("n", "sum"), adj=("adj", "sum")).reset_index()
P["early"] = P.t < 3


def feats(yrs):
    p = P[P.season.isin(yrs)]
    e = p[p.early].groupby(["pitcher", "season", "odd_p"]).agg(en=("n", "sum"), ea=("adj", "sum"))
    l = p[~p.early].groupby(["pitcher", "season", "odd_p"]).agg(ln=("n", "sum"), la=("adj", "sum"))
    x = e.join(l, how="outer").fillna(0)
    x["an"], x["aa"] = x.en + x.ln, x.ea + x.la
    o = x.xs(1, level="odd_p").add_suffix("_o")
    ev = x.xs(0, level="odd_p").add_suffix("_e")
    return o.join(ev, how="inner").reset_index()


def prep(yrs, min_early=100, min_late=25):
    f = feats(yrs)
    f = f[(f.en_o >= min_early) & (f.ln_e >= min_late) & (f.ln_o >= min_late)]
    f["y"] = f.la_e / f.ln_e
    f["x_early"] = f.ea_o / f.en_o
    f["x_all"] = f.aa_o / f.an_o
    f["x_late"] = f.la_o / f.ln_o
    return f


tr, te = prep(TRAIN), prep(TEST)
res = []
base_pred = tr.y.mean()
mse = lambda y, p, w: float(np.sum(w * (y - p) ** 2) / np.sum(w))
w_te = te.ln_e.to_numpy().astype(float)
m0 = mse(te.y.to_numpy(), base_pred, w_te)
names = {"A league late mean": None, "B own early rate (tto1-2, odd games)": "x_early", "C own whole-start rate (odd games)": "x_all", "D own late rate (tto3+, odd games)": "x_late"}
for nm, col in names.items():
    if col is None:
        pred = np.full(len(te), base_pred)
        coef = (np.nan, np.nan)
    else:
        W = tr.ln_e.to_numpy().astype(float)
        X = np.column_stack([np.ones(len(tr)), tr[col]])
        beta = np.linalg.lstsq(X * np.sqrt(W)[:, None], tr.y.to_numpy() * np.sqrt(W), rcond=None)[0]
        pred = beta[0] + beta[1] * te[col].to_numpy()
        coef = (beta[0], beta[1])
    m = mse(te.y.to_numpy(), pred, w_te)
    bs = []
    yv, pv = te.y.to_numpy(), pred
    for _ in range(500):
        i = rng.integers(0, len(te), len(te))
        bs.append(1 - mse(yv[i], pv[i], w_te[i]) / mse(yv[i], base_pred, w_te[i]))
    res.append({"predictor": nm, "slope_fit_on_train": coef[1], "weighted_mse": m, "skill_vs_A": 1 - m / m0, "skill_lo": np.percentile(bs, 2.5), "skill_hi": np.percentile(bs, 97.5), "n_pitcher_seasons_test": len(te), "n_train": len(tr)})
R8 = pd.DataFrame(res).round(5)
R8.to_csv(OUT / "p8_pitcher_holdout.csv", index=False)
print(R8.to_string())
# league tto gap on adjusted lw (runs per PA): late minus early
g = S.groupby("t").apply(lambda x: x.adj.sum() / x.n.sum(), include_groups=False)
print("adjusted lw per PA by tto (starters):", g.round(4).to_dict())

# ---------- (c) P8 mover test on the leave-in rate (share of a starter's PAs that are 3rd+ time through)
A = S.groupby(["pitcher", "season", "pitteam"]).agg(starts=("starts", "sum"), pa=("n", "sum"), late=("late", "sum")).reset_index()
# starts double counted across odd/even rows -> fine for a share; keep pa-based weights
A["rate"] = A.late / A.pa
team_tot = A.groupby(["season", "pitteam"]).agg(T_pa=("pa", "sum"), T_late=("late", "sum")).reset_index()
A = A.merge(team_tot, on=["season", "pitteam"])
A["others_rate"] = (A.T_late - A.late) / (A.T_pa - A.pa)
A = A[A.pa >= 150]
nxt = A.copy()
nxt["season"] -= 1
M = A.merge(nxt, on=["pitcher", "season"], suffixes=("", "_n"))
M = M[M.season.isin(TEST) | M.season.isin(TRAIN)]
M["moved"] = M.pitteam != M.pitteam_n
rows = []
for lab, h in (("movers (new team)", M[M.moved]), ("stayers (same team)", M[~M.moved])):
    for per, yrs in (("all 1999-2024 (ex pairs touching 2020)", None),):
        h = h[(h.season != 2020) & (h.season + 1 != 2020)]
        r_own, lo, hi, n = boot_corr(h.rate.to_numpy(), h.rate_n.to_numpy())
        r_team, lo2, hi2, _ = boot_corr(h.others_rate_n.to_numpy(), h.rate_n.to_numpy())
        # regression of new-rate on own old rate and new team's others' rate
        X = np.column_stack([np.ones(len(h)), h.rate, h.others_rate_n])
        W = np.sqrt(h.pa_n.to_numpy())
        beta = np.linalg.lstsq(X * W[:, None], h.rate_n.to_numpy() * W, rcond=None)[0]
        bsb = []
        for _ in range(300):
            i = rng.integers(0, len(h), len(h))
            bb = np.linalg.lstsq(X[i] * W[i][:, None], h.rate_n.to_numpy()[i] * W[i], rcond=None)[0]
            bsb.append(bb[1:])
        bsb = np.array(bsb)
        rows.append({"group": lab, "n_pitcher_pairs": n, "r_own_old_vs_new": r_own, "lo": lo, "hi": hi, "r_new_team_others_vs_new": r_team, "lo2": lo2, "hi2": hi2,
                     "beta_own_old": beta[1], "beta_own_ci": f"{np.percentile(bsb[:, 0], 2.5):.2f}..{np.percentile(bsb[:, 0], 97.5):.2f}", "beta_team": beta[2], "beta_team_ci": f"{np.percentile(bsb[:, 1], 2.5):.2f}..{np.percentile(bsb[:, 1], 97.5):.2f}"})
RM = pd.DataFrame(rows).round(3)
RM.to_csv(OUT / "p8_mover_leave_in.csv", index=False)
print(RM.to_string())
