"""C15 blind rebuild: the bat speed tape, built from PREREG.md prose only.

Never reads the builder's code, DEV-RESULT.md or frozen.json; the adjustment fit is redone from
the prose (2023 Jul-Sep + 2024 competitive swings). Development seasons only: 2025/2026 are never
opened. Run from the worktree root:

    python3 poc/analytics-team/verify/C15/rebuild/rebuild.py --season 2024
    python3 poc/analytics-team/verify/C15/rebuild/rebuild.py --season 2023   # Aug-Sep replication

Sensitivity switches (2023 only): BT_REB_END=20231001 also takes the 1 Oct 2023 season finale;
BT_REB_2023=raw uses raw wOBA minus the league mean as the 2023 residual. Seeded (bootstrap seed 15).
"""
import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import argparse, json, sys, time
import numpy as np, pandas as pd
from scipy.stats import norm as N

LIB = "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/lib"
LAB = "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/"
sys.path.insert(0, LIB)
from harness import prior_cum, ols, bh  # noqa: E402
from pa_baseline import pa_with_baseline  # noqa: E402

COLS = ["season", "date", "game_pk", "at_bat", "pitch_n", "batter", "pitcher", "stand", "p_throws", "bat_home", "balls",
        "strikes", "grp", "cls", "speed", "px", "pz", "sz_top", "sz_bot", "is_pa", "woba", "bat_speed"]
LEAGUE_FLOOR = 62.1
BALL_R = 1.45 / 12  # baseball radius, ft
HALF_PLATE = 17 / 24  # ft


def load(seasons):
    assert all(s in (2023, 2024) for s in seasons), "development seasons only"
    P = pd.concat([pd.read_parquet(f"{LAB}unified_{s}.parquet", columns=COLS) for s in seasons], ignore_index=True)
    for c in ("stand", "p_throws", "grp", "cls"): P[c] = P[c].astype(object)
    P = P.sort_values(["date", "game_pk", "at_bat", "pitch_n"]).reset_index(drop=True)
    # Trip = his n-th plate appearance (distinct at_bat) in this game.
    P["trip"] = P.groupby(["game_pk", "batter"]).at_bat.rank(method="dense").astype(int)
    return P


# ---------- residuals ----------
def residuals(P, season):
    """PA frame with residual r (wOBA units). 2024: the shared baseline as is. 2023: the 2024-fitted
    weights applied to 2023 skill-to-date (no 2022 in the pitch data), since the shared function zeros 2023."""
    pa, meta = pa_with_baseline(P, fit_season=2024)
    if season == 2023:
        q = P[P.is_pa & (P.season == 2023)].copy()
        lg = q.woba.mean()  # constant: cancels in the teammate-relative outcome and the standardized controls
        def sk(key, K):
            s, n = prior_cum(q, [key, "season"], "woba")
            return (s + K * lg) / (n + K)
        cell = ((q.stand == "L") * 2 + (q.p_throws == "L")).to_numpy()
        X = np.column_stack([np.ones(len(q)), sk("batter", meta["bK"]) - lg, sk("pitcher", meta["pK"]) - lg,
                             cell == 1, cell == 2, cell == 3, q.bat_home.to_numpy()]).astype(float)
        q["r"] = q.woba.to_numpy() - X @ np.array(meta["beta"])
        if os.environ.get("BT_REB_2023") == "raw": q["r"] = q.woba - lg  # sensitivity: no skill baseline
        pa = pd.concat([pa[pa.season != 2023], q])
    return pa, meta


# ---------- swings, floor, adjustment, norm ----------
def swing_rows(P):
    s = P[P.cls.isin(["whiff", "foul", "inplay"]) & P.bat_speed.notna() & P.speed.notna() & P.px.notna() & P.pz.notna()
          & P.sz_top.notna() & P.sz_bot.notna()].copy()
    return s.sort_values(["batter", "date", "game_pk", "at_bat", "pitch_n"]).reset_index(drop=True)


def per_batter_day(S, fn):
    """Calls fn(values_before_day_array) for each (batter, date); returns a Series aligned to S rows."""
    out = np.full(len(S), np.nan)
    b = S.batter.to_numpy(); d = S.date.to_numpy()
    starts = np.flatnonzero(np.r_[True, (b[1:] != b[:-1]) | (d[1:] != d[:-1])])
    ends = np.r_[starts[1:], len(S)]
    bstart = np.flatnonzero(np.r_[True, b[1:] != b[:-1]])
    bidx = np.searchsorted(bstart, starts, side="right") - 1
    for st, en, bi in zip(starts, ends, bidx):
        out[st:en] = fn(bstart[bi], st)
    return out


def competitive_floor(S):
    v = S.bat_speed.to_numpy()
    def f(b0, st):
        h = v[max(b0, st - 300):st]
        return np.percentile(h, 10) if st - b0 >= 150 else LEAGUE_FLOOR
    return per_batter_day(S, f)


def adj_design(S):
    cnt = (S.balls.clip(0, 3) * 3 + S.strikes.clip(0, 2)).to_numpy().astype(int)  # 12 cells
    cd = np.stack([cnt == k for k in range(1, 12)], 1)
    sp = S.speed.to_numpy()
    h = np.where(S.stand == "L", 1.0, -1.0) * S.px.to_numpy()  # catcher's view: RHB stands at -x
    z = ((S.pz - S.sz_bot) / (S.sz_top - S.sz_bot)).to_numpy()
    g = S.grp.to_numpy()
    return np.column_stack([np.ones(len(S)), cd, sp, sp ** 2, h, h ** 2, z, z ** 2, g == "BR", g == "OS"]).astype(float)


def fit_adjustment(S):
    m = S.comp & (((S.season == 2023) & (S.date >= 20230701) & (S.date <= 20230930)) | (S.season == 2024))
    X = adj_design(S[m]); y = S.bat_speed[m].to_numpy()
    mu = X[:, 1:].mean(0); sd = X[:, 1:].std(0); sd[sd == 0] = 1
    Xs = np.column_stack([X[:, 0], (X[:, 1:] - mu) / sd])  # scale for conditioning only
    b = ols(Xs, y); e = y - Xs @ b
    return dict(b=b, mu=mu, sd=sd, r2=float(1 - e.var() / y.var()), n=int(m.sum()))


def adjusted_speed(S, fit):
    X = adj_design(S)
    Xs = np.column_stack([X[:, 0], (X[:, 1:] - fit["mu"]) / fit["sd"]])
    return S.bat_speed.to_numpy() - Xs @ fit["b"]


def norm_before_day(C):
    """Mean adj of last <=300 competitive swings before today, needs >=100 (crosses seasons)."""
    v = C.adj.to_numpy(); cs = np.r_[0.0, np.cumsum(v)]
    def f(b0, st):
        lo = max(b0, st - 300); n = st - lo
        return (cs[st] - cs[lo]) / n if n >= 100 else np.nan
    return per_batter_day(C, f)


# ---------- readings & teammate-relative ----------
def teammate_relative(R, col, out):
    """R: one row per (game_pk, bat_home, batter) with reading `col`. Leave-one-out teammate mean, >=4 teammates."""
    g = R.groupby(["game_pk", "bat_home"])[col]
    s = g.transform("sum"); n = g.transform("count")
    R[f"night_{out}"] = (s - R[col]) / (n - 1)
    ok = (n - 1) >= 4
    R.loc[~ok, f"night_{out}"] = np.nan
    R[f"rel_{out}"] = R[col] - R[f"night_{out}"]
    return R


def decision_readings(P):
    D = P[P.cls.isin(["ball", "called", "whiff", "foul", "inplay"]) & P.px.notna() & P.pz.notna() & P.sz_top.notna()
          & P.sz_bot.notna()].copy()
    swing = D.cls.isin(["whiff", "foul", "inplay"]).to_numpy()
    inz = ((D.px.abs() <= HALF_PLATE + BALL_R) & (D.pz >= D.sz_bot - BALL_R) & (D.pz <= D.sz_top + BALL_R)).to_numpy()
    D["ok"] = (swing & inz) | (~swing & ~inz)
    # Norm: batter-day EW (half-life 30 batter-days), this season plus last, shrunk 200 pitches @ 0.694.
    bd = D.groupby(["batter", "date"]).agg(c=("ok", "sum"), n=("ok", "size"), season=("season", "first")).reset_index()
    bd = bd.sort_values(["batter", "date"])
    a = 0.5 ** (1 / 30)
    Sc = np.zeros(len(bd)); Sn = np.zeros(len(bd))
    b = bd.batter.to_numpy(); c = bd.c.to_numpy(float); n = bd.n.to_numpy(float)
    for i in range(1, len(bd)):
        if b[i] == b[i - 1]:
            Sc[i] = a * (Sc[i - 1] + c[i - 1]); Sn[i] = a * (Sn[i - 1] + n[i - 1])
    bd["dnorm"] = (Sc + 200 * 0.694) / (Sn + 200)
    E = D[D.trip <= 2].groupby(["game_pk", "bat_home", "batter", "date"]).ok.mean().rename("dshare").reset_index()
    E = E.merge(bd[["batter", "date", "dnorm"]], on=["batter", "date"], how="left")
    E["dec"] = E.dshare - E.dnorm
    return teammate_relative(E, "dec", "dec")


def form30(pa):
    """Mean residual over the previous 30 calendar days (earlier days only), 0 if none; per (batter, date)."""
    bd = pa.groupby(["batter", "date"]).r.agg(["sum", "count"]).reset_index().sort_values(["batter", "date"]).reset_index(drop=True)
    bd["t"] = pd.to_datetime(bd.date.astype(str)).values.astype("datetime64[D]").astype(np.int64)
    res = np.zeros(len(bd))
    for _, g in bd.groupby("batter", sort=False):
        t = g.t.to_numpy(); cs = np.r_[0, np.cumsum(g["sum"].to_numpy())]; cn = np.r_[0, np.cumsum(g["count"].to_numpy())]
        lo = np.searchsorted(t, t - 30, "left"); hi = np.searchsorted(t, t, "left")
        s = cs[hi] - cs[lo]; k = cn[hi] - cn[lo]
        res[g.index.to_numpy()] = np.where(k > 0, s / np.maximum(k, 1), 0.0)
    bd["form30"] = res
    return bd[["batter", "date", "form30"]]


# ---------- model ----------
def zs(x): return (x - x.mean()) / x.std()


def fit_boot(T, xcols, days, nb=2000, seed=15):
    X = np.column_stack([np.ones(len(T))] + [zs(T[c].to_numpy(float)) for c in xcols]); y = T.y.to_numpy(float)
    b = ols(X, y)
    ud, inv = np.unique(days, return_inverse=True)
    k = X.shape[1]
    XX = np.zeros((len(ud), k, k)); Xy = np.zeros((len(ud), k))
    np.add.at(XX, inv, X[:, :, None] * X[:, None, :]); np.add.at(Xy, inv, X * y[:, None])
    rng = np.random.default_rng(seed); bs = np.empty((nb, k))
    for i in range(nb):
        w = np.bincount(rng.integers(0, len(ud), len(ud)), minlength=len(ud)).astype(float)
        bs[i] = np.linalg.solve(np.tensordot(w, XX, 1), w @ Xy)
    se = bs.std(0); lo, hi = np.quantile(bs, [.025, .975], 0)
    names = ["const"] + xcols
    return {nm: dict(b=float(b[j]), lo=float(lo[j]), hi=float(hi[j]), se=float(se[j]), p=float(2 * N.sf(abs(b[j]) / se[j])))
            for j, nm in enumerate(names)} | {"n": int(len(T)), "days": int(len(ud))}


def build_T(P, pa, R, relcol, nightcol, seasons_sel):
    """Outcome rows: his trip>=3 PAs, outcome teammate-relative, joined to readings and controls."""
    pa = pa.copy(); pa["r1000"] = pa.r * 1000
    late = pa[pa.trip >= 3]
    g = late.groupby(["game_pk", "bat_home"]).r1000
    s_all = g.transform("sum"); n_all = g.transform("count")
    gb = late.groupby(["game_pk", "bat_home", "batter"]).r1000
    s_me = gb.transform("sum"); n_me = gb.transform("count")
    tm = (s_all - s_me) / (n_all - n_me)
    late = late.assign(y=late.r1000 - tm, yraw=late.r1000)
    late = late[np.isfinite(late.y)]
    early = pa[pa.trip <= 2].groupby(["game_pk", "batter"]).r1000.mean().rename("so_far").reset_index()
    T = late.merge(R[["game_pk", "batter", relcol, nightcol] + [c for c in ("nsw", "read") if c in R]], on=["game_pk", "batter"])
    T = T[np.isfinite(T[relcol])]
    T = T.merge(early, on=["game_pk", "batter"], how="left"); T["so_far"] = T.so_far.fillna(0.0)
    return T[seasons_sel(T)]


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--season", type=int, required=True); ap.add_argument("--out")
    a = ap.parse_args(); t0 = time.time()
    P = load([2023, 2024])
    if a.season == 2024: sel = lambda T: (T.season == 2024).to_numpy()
    else: sel = lambda T: ((T.date >= 20230801) & (T.date <= int(os.environ.get("BT_REB_END", "20230930")))).to_numpy()
    pa, meta = residuals(P, a.season)
    # Swings -> floor -> competitive -> adjustment -> norm -> reading
    S = swing_rows(P); S["floor"] = competitive_floor(S); S["comp"] = S.bat_speed >= S.floor
    fit = fit_adjustment(S)
    C = S[S.comp].copy().reset_index(drop=True); C["adj"] = adjusted_speed(C, fit); C["norm"] = norm_before_day(C)
    C["dev"] = C.adj - C.norm
    E = C[(C.trip <= 2) & C.norm.notna()].groupby(["game_pk", "bat_home", "batter", "date"]).agg(
        read=("dev", "mean"), nsw=("dev", "size")).reset_index()
    E = teammate_relative(E, "read", "bat")
    F = form30(pa)
    T = build_T(P, pa, E, "rel_bat", "night_bat", sel).merge(F, on=["batter", "date"], how="left")
    T["form30"] = T.form30.fillna(0.0)
    out = dict(season=a.season, adj_r2=fit["r2"], adj_n=fit["n"], baseline=meta,
               swing_fill=float(P[P.cls.isin(["whiff", "foul", "inplay"]) & sel(P)].bat_speed.notna().mean()),
               comp_share=float(S.comp[sel(S)].mean()),
               rel_sd_mph=float(T.drop_duplicates(["game_pk", "batter"]).rel_bat.std()),
               rel_sd_mph_pa=float(T.rel_bat.std()))
    xc = ["rel_bat", "so_far", "form30", "night_bat"]
    out["primary"] = fit_boot(T, xc, T.date.to_numpy())
    # Side arm
    Dr = decision_readings(P)
    Td = build_T(P, pa, Dr.rename(columns={"night_dec": "night_dec_z"}), "rel_dec", "night_dec_z", sel).merge(
        F, on=["batter", "date"], how="left")
    Td["form30"] = Td.form30.fillna(0.0)
    out["side"] = fit_boot(Td, ["rel_dec", "so_far", "form30", "night_dec_z"], Td.date.to_numpy())
    pr, sd = out["primary"]["rel_bat"], out["side"]["rel_dec"]
    m = bh([pr["p"], sd["p"]], q=0.05)
    out["bh"] = dict(primary=bool(m[0]), side=bool(m[1]))
    out["pass_primary"] = bool(pr["b"] >= 3.0 and pr["lo"] > 0 and m[0])
    # Secondary reads / checks (descriptive)
    T["q5"] = pd.qcut(T.rel_bat, 5, labels=False)
    out["top_minus_bottom_fifth"] = float(T[T.q5 == 4].y.mean() - T[T.q5 == 0].y.mean())
    for nm, mk in (("le3", T.nsw <= 3), ("ge4", T.nsw >= 4)):
        out[f"primary_{nm}"] = fit_boot(T[mk].reset_index(drop=True), xc, T[mk].date.to_numpy(), nb=500)["rel_bat"]
    # Previous / next game placebo (his adjacent game with a relative reading)
    Eg = E[np.isfinite(E.rel_bat)].sort_values(["batter", "date", "game_pk"]).copy()
    Eg["prev_rel"] = Eg.groupby("batter").rel_bat.shift(1); Eg["prev_date"] = Eg.groupby("batter").date.shift(1)
    Eg["next_rel"] = Eg.groupby("batter").rel_bat.shift(-1); Eg["next_date"] = Eg.groupby("batter").date.shift(-1)
    Eg.loc[Eg.prev_date >= Eg.date, "prev_rel"] = np.nan; Eg.loc[Eg.next_date <= Eg.date, "next_rel"] = np.nan
    for nm in ("prev_rel", "next_rel"):
        Tp = T.merge(Eg[["game_pk", "batter", nm]], on=["game_pk", "batter"]); Tp = Tp[np.isfinite(Tp[nm])].reset_index(drop=True)
        out[f"placebo_{nm}"] = fit_boot(Tp, [nm, "so_far", "form30", "night_bat"], Tp.date.to_numpy(), nb=500)[nm]
    out["night_in_primary"] = out["primary"]["night_bat"]
    out["minutes"] = round((time.time() - t0) / 60, 2)
    print(json.dumps(out, indent=1, default=float))
    if a.out:
        with open(a.out, "w") as f: json.dump(out, f, indent=1, default=float)


if __name__ == "__main__":
    main()
