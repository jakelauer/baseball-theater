"""C15, the bat speed tape: every calculation, one function each.

Question: does a hitter's bat speed in his first two trips tonight, against his own norm and against his
teammates the same night, add to his results so far in predicting his later trips tonight?

Reuse (from poc/analytics/lib): `pa_baseline.pa_with_baseline` (the shared plate-appearance baseline and
residual), `harness.ols`, `harness.bh` (Benjamini-Hochberg). `trailing_before_day` follows the same
positional cumsum idea as `harness.window_before_day`, but allows a partial window with a minimum count
(the screen's "last 300, at least 100"), which the shared one cannot.

Everything here is outcome-free until `outcome_rows`; the adjustment coefficients and league constants are
read from `frozen.json` (written once by fit_frozen.py from development swings) and never refitted.
"""
import json, os, sys

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[_v] = "1"
import numpy as np
import pandas as pd
from scipy.stats import norm as _norm

HERE = os.path.dirname(os.path.abspath(__file__))
LABLIB = "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics/lib"
LAB = "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data"
sys.path.insert(0, LABLIB)
from harness import ols, bh  # noqa: E402
from pa_baseline import pa_with_baseline  # noqa: E402

FROZEN = os.path.join(HERE, "frozen.json")
JUDGE_SEASON = 2025
DEV_SEASONS = (2023, 2024)
SWING = ("whiff", "foul", "inplay")
PITCH_COLS = ["season", "date", "game_pk", "at_bat", "pitch_n", "batter", "pitcher", "stand", "p_throws", "bat_home",
              "balls", "strikes", "grp", "cls", "speed", "px", "pz", "sz_top", "sz_bot", "is_pa", "woba", "bat_speed"]
# Frozen design constants (the screen's binding spec).
THR_WINDOW, THR_MIN, THR_Q = 300, 150, 0.10      # competitive floor: 10th pct of his previous 300 swings, >=150, else league
NORM_WINDOW, NORM_MIN = 300, 100                 # norm: last 300 competitive swings before today, >=100
MIN_MATES = 4                                    # teammates with a reading, for the teammate-relative reading
DEC_HALF_LIFE, DEC_PRIOR = 30, 200               # side arm norm: half-life 30 batter-days, shrunk with 200 pitches of league
ZONE_HALF_W, BALL_R = 0.83, 0.121                # plate half-width plus ball radius (ft); front-of-plate Savant coordinates
PASS_PTS_PER_SD = 3.0
MIN_FILL = 0.80                                  # bat_speed must be filled on >=80% of the season's swings, else no verdict
BH_Q = 0.05
N_BOOT = 2000
SEED = 15


def guard_season(season, allow_judge=False):
    """Refuse to read the judge season unless the caller is the frozen judge run (BT_C15_JUDGE=1)."""
    if season >= JUDGE_SEASON and not (allow_judge and os.environ.get("BT_C15_JUDGE") == "1"):
        raise SystemExit(f"season {season} is the locked judge season: run judge.py with BT_C15_JUDGE=1 only at judging")
    if season > JUDGE_SEASON:
        raise SystemExit("2026 has no bat tracking (NOTES.md); this test cannot run on it")


def load_pitches(seasons, allow_judge=False, pa_only=False):
    """Unified pitch rows for `seasons`, only the columns C15 needs, floats as float32 (memory cap).
    `pa_only` reads just the plate-appearance-ending rows (for the baseline's discarded first season)."""
    for s in seasons: guard_season(s, allow_judge)
    flt = [("is_pa", "==", True)] if pa_only else None
    P = pd.concat([pd.read_parquet(f"{LAB}/unified_{s}.parquet", columns=PITCH_COLS, filters=flt) for s in seasons], ignore_index=True)
    for c in ("speed", "px", "pz", "sz_top", "sz_bot", "bat_speed"): P[c] = P[c].astype("float32")
    for c in ("stand", "p_throws", "grp", "cls"): P[c] = P[c].astype("category")
    P["day"] = pd.to_datetime(P.date.astype(str)).map(pd.Timestamp.toordinal).astype(np.int32)
    return P


def pa_index(P):
    """Trip number (1, 2, 3 ...) of each at-bat within a batter's game, from at-bat order."""
    pas = P[["game_pk", "batter", "at_bat"]].drop_duplicates().sort_values(["game_pk", "batter", "at_bat"])
    pas["pa_idx"] = pas.groupby(["game_pk", "batter"]).cumcount() + 1
    return pas


# ---------------------------------------------------------------- bat speed: swings, floor, adjustment, norm
def swing_rows(P):
    """Swings with a bat-speed reading and the location inputs the adjustment needs, in time order per batter."""
    S = P[P.cls.isin(SWING) & P.bat_speed.notna() & P.speed.notna() & P.px.notna() & P.pz.notna() & P.sz_top.notna()]
    return S.sort_values(["batter", "date", "game_pk", "at_bat", "pitch_n"]).reset_index(drop=True)


def _day_starts(batter, day):
    """Per row (sorted by batter then time): first position of the batter's rows and of his rows that day."""
    pos = np.arange(len(batter))
    newb = np.r_[True, batter[1:] != batter[:-1]]
    newd = newb | np.r_[True, day[1:] != day[:-1]]
    gstart = np.maximum.accumulate(np.where(newb, pos, 0))
    dstart = np.maximum.accumulate(np.where(newd, pos, 0))
    return gstart, dstart, newd


def trailing_before_day(batter, day, v, window, min_n):
    """Mean of `v` over the batter's last `window` rows before today's first row; NaN below `min_n` rows.

    Rows must be sorted by batter then time. Same-day rows never count (doubleheaders included), and the
    window crosses season boundaries, so April norms come from last season's last swings.
    """
    gstart, dstart, _ = _day_starts(batter, day)
    cs = np.concatenate([[0.0], np.cumsum(np.asarray(v, float))])
    lo = np.maximum(dstart - window, gstart)
    n = dstart - lo
    with np.errstate(invalid="ignore", divide="ignore"):
        m = (cs[dstart] - cs[lo]) / n
    return np.where(n >= min_n, m, np.nan), n


def competitive_floor(S, league_q10):
    """Per swing: the 10th percentile of the batter's previous 300 swings (earlier days only), league value below 150.

    The floor never uses tonight's swings (screen attack 8) and has no exit-velocity clause (attack 6).
    """
    b, d, x = S.batter.to_numpy(), S.day.to_numpy(), S.bat_speed.to_numpy(float)
    gstart, dstart, newd = _day_starts(b, d)
    starts = np.flatnonzero(newd)
    thr_day = np.full(len(starts), league_q10)
    for i, p in enumerate(starts):
        lo = max(p - THR_WINDOW, gstart[p])
        if p - lo >= THR_MIN: thr_day[i] = np.quantile(x[lo:p], THR_Q)
    return thr_day[np.searchsorted(starts, np.arange(len(S)), side="right") - 1]


def adj_design(S):
    """Adjustment design: 11 count dummies (0-0 base), pitch speed and square, signed inside and square,
    height within the zone and square, and breaking / offspeed dummies (fastball base). 20 columns."""
    cnt = (S.balls.clip(0, 3) * 3 + S.strikes.clip(0, 2)).to_numpy()
    inside = np.where(S.stand.astype(str) == "R", -S.px, S.px).astype(float)   # positive = toward the batter
    zrel = ((S.pz - (S.sz_top + S.sz_bot) / 2) / (S.sz_top - S.sz_bot)).to_numpy(float)
    sp = S.speed.to_numpy(float) - 90.0
    grp = S.grp.astype(str).to_numpy()
    X = [np.ones(len(S))] + [(cnt == k).astype(float) for k in range(1, 12)]
    X += [sp, sp ** 2, inside, inside ** 2, zrel, zrel ** 2, (grp == "BR").astype(float), (grp == "OS").astype(float)]
    return np.column_stack(X)


def adjusted_speed(S, beta):
    """Bat speed minus what count, pitch speed, location and pitch group predict (frozen coefficients)."""
    return S.bat_speed.to_numpy(float) - adj_design(S) @ np.asarray(beta)


def competitive_with_norm(S, frozen):
    """Competitive swings with their adjusted value and the batter's norm (last 300 competitive, >=100) as of today."""
    S = S.assign(floor=competitive_floor(S, frozen["league_q10"]))
    C = S[S.bat_speed >= S.floor].reset_index(drop=True)
    C["adj"] = adjusted_speed(C, frozen["beta"])
    C["norm"], C["norm_n"] = trailing_before_day(C.batter.to_numpy(), C.day.to_numpy(), C.adj.to_numpy(), NORM_WINDOW, NORM_MIN)
    return C


def bat_readings(C, pas, season, classes=SWING):
    """Per batter-game in `season`: mean (adjusted - norm) over competitive swings in trips 1 and 2, swing count,
    and mean pitch speed on those swings (a development variant only). `classes` narrows the swings (whiff+foul arm)."""
    C = C[(C.season == season) & C.norm.notna() & C.cls.isin(classes)].merge(pas, on=["game_pk", "batter", "at_bat"])
    E = C[C.pa_idx <= 2].assign(dev=lambda d: d.adj - d.norm)
    g = E.groupby(["game_pk", "batter"]).agg(reading=("dev", "mean"), nsw=("dev", "size"), pspeed=("speed", "mean"),
                                             bat_home=("bat_home", "first"), date=("date", "first"), day=("day", "first"))
    return g.reset_index()


def teammate_relative(g, col, min_mates=MIN_MATES):
    """His value minus the leave-one-out mean of his teammates' values that game (same team side).

    Returns (relative value, teammates' mean) with NaN where fewer than `min_mates` teammates have a value.
    The teammates' mean is the night: park, calibration, weather, the opposing starter.
    """
    key = [g.game_pk, g.bat_home]
    s = g.groupby(key)[col].transform("sum"); n = g.groupby(key)[col].transform("count")
    mates = n - 1
    loo = (s - g[col]) / mates.where(mates > 0)
    ok = (mates >= min_mates) & g[col].notna()
    return (g[col] - loo).where(ok), loo.where(ok)


# ---------------------------------------------------------------- side arm: swing-and-take decisions
def decision_readings(P, pas, season, league_correct):
    """Side arm. Per batter-game in `season`: share of correct decisions (swing at a strike, take a ball) in trips
    1 and 2, minus his norm. Norm = the NOTES.md default for a rate: this season plus last, fading with a half-life
    of 30 batter-days, shrunk with 200 pitches at the league rate, earlier days only. Zone from front-of-plate
    px/pz against the batter's sz_top/sz_bot plus a ball radius (same source in 2023-2025, so no plane change)."""
    D = P[(P.cls != "hbp") & P.cls.notna() & P.px.notna() & P.pz.notna() & P.sz_top.notna()]
    inz = (D.px.abs() <= ZONE_HALF_W) & (D.pz >= D.sz_bot - BALL_R) & (D.pz <= D.sz_top + BALL_R)
    D = D.assign(correct=(D.cls.isin(SWING) == inz).astype(float))[["season", "game_pk", "batter", "at_bat", "date", "day",
                                                                     "bat_home", "correct"]]
    day = D.groupby(["batter", "day"]).correct.agg(["sum", "count"]).reset_index()
    b, sm, ct = day.batter.to_numpy(), day["sum"].to_numpy(float), day["count"].to_numpy(float)
    dec = 0.5 ** (1 / DEC_HALF_LIFE)
    es, en = np.zeros(len(day)), np.zeros(len(day))
    for i in range(1, len(day)):
        if b[i] == b[i - 1]:
            es[i] = dec * (es[i - 1] + sm[i - 1]); en[i] = dec * (en[i - 1] + ct[i - 1])
    day["dnorm"] = (es + DEC_PRIOR * league_correct) / (en + DEC_PRIOR)
    E = D[D.season == season].merge(pas, on=["game_pk", "batter", "at_bat"])
    E = E[E.pa_idx <= 2].merge(day[["batter", "day", "dnorm"]], on=["batter", "day"])
    g = E.groupby(["game_pk", "batter"]).agg(dshare=("correct", "mean"), npit=("correct", "size"), dnorm=("dnorm", "first"),
                                             bat_home=("bat_home", "first")).reset_index()
    g["dreading"] = g.dshare - g.dnorm
    return g


# ---------------------------------------------------------------- outcomes
def baseline_residuals(P, season):
    """Plate-appearance rows of `season` with the shared baseline residual `r` (pa_with_baseline, fitted on 2024).

    For 2024 and later the shared baseline is used unchanged, with 2023 as its discarded first season. 2023 itself
    has no prior season in the pitch data, so (development replication only) it gets the same frozen 2024
    coefficients applied to in-season-only skills; that variant is never used by the judge.
    """
    PA = P[P.is_pa][["season", "date", "day", "game_pk", "at_bat", "batter", "pitcher", "stand", "p_throws", "bat_home", "is_pa", "woba"]]
    PA = PA.assign(stand=PA.stand.astype(str), p_throws=PA.p_throws.astype(str))
    if season >= 2024:
        if PA.season.min() != 2023: raise ValueError("pass 2023 plate appearances so 2023 is the discarded first season")
        pa, meta = pa_with_baseline(PA, fit_season=2024)
        return pa, meta
    raise ValueError("use baseline_2023_insample for the 2023 replication")


def baseline_2023_insample(P23, meta):
    """Development replication only: 2023 residuals with in-season skills and the 2024-fitted baseline coefficients
    (`meta` from pa_with_baseline). Mirrors pa_with_baseline's skill shrinkage (no previous season exists in the
    pitch data); the league level is 2023's own mean, which cancels in every teammate-relative quantity.
    """
    from harness import prior_cum
    pa = P23[P23.is_pa].copy(); pa["stand"] = pa.stand.astype(str); pa["p_throws"] = pa.p_throws.astype(str)
    lg = pa.woba.mean()
    def sk(key, K):
        s, n = prior_cum(pa, [key], "woba"); return (s + K * lg) / (n + K)
    cell = ((pa.stand == "L") * 2 + (pa.p_throws == "L")).to_numpy()
    X = np.column_stack([np.ones(len(pa)), sk("batter", meta["bK"]) - lg, sk("pitcher", meta["pK"]) - lg, cell == 1, cell == 2,
                         cell == 3, pa.bat_home.to_numpy()]).astype(float)
    pa["base"] = X @ np.asarray(meta["beta"]); pa["base"] += lg - pa.base.mean()
    pa["r"] = pa.woba - pa.base
    return pa, meta


def form30(pa_all):
    """Per (batter, date): his mean baseline residual over the previous 30 calendar days (earlier days only); 0 if none."""
    D = pa_all.groupby(["batter", "day"]).r.agg(["sum", "count"]).reset_index().sort_values(["batter", "day"])
    k = D.batter.to_numpy(np.int64) * 10_000_000 + D.day.to_numpy(np.int64)
    c1 = np.concatenate([[0], D["sum"].cumsum().to_numpy()]); c2 = np.concatenate([[0], D["count"].cumsum().to_numpy()])
    lo = np.searchsorted(k, k - 30); hi = np.searchsorted(k, k)
    n = c2[hi] - c2[lo]
    D["form30"] = np.where(n > 0, (c1[hi] - c1[lo]) / np.maximum(n, 1), 0.0)
    return D[["batter", "day", "form30"]]


def outcome_rows(pa, pas, season):
    """Trip-3-and-later plate appearances of `season` with y = his residual minus the leave-one-out mean residual
    of his teammates' trip-3+ plate appearances that game, plus his results so far (mean residual, trips 1-2)."""
    A = pa[pa.season == season].merge(pas, on=["game_pk", "batter", "at_bat"])
    sofar = A[A.pa_idx <= 2].groupby(["game_pk", "batter"]).r.mean().rename("sofar")
    L = A[A.pa_idx >= 3][["game_pk", "batter", "bat_home", "date", "day", "r"]].copy()
    key = [L.game_pk, L.bat_home]
    ts, tn = L.groupby(key).r.transform("sum"), L.groupby(key).r.transform("count")
    hs, hn = L.groupby(["game_pk", "batter"]).r.transform("sum"), L.groupby(["game_pk", "batter"]).r.transform("count")
    L["mates_r"] = (ts - hs) / (tn - hn).where(tn - hn > 0)
    L["y"] = L.r - L.mates_r
    L = L.merge(sofar.reset_index(), on=["game_pk", "batter"], how="left")
    L["sofar"] = L.sofar.fillna(0.0)   # no completed PA in trips 1-2 (rare): expected, i.e. zero residual
    return L[L.y.notna()]


# ---------------------------------------------------------------- estimation
def zs(x):
    x = np.asarray(x, float); return (x - np.nanmean(x)) / np.nanstd(x)


def ols_day_boot(X, y, days, n_boot=N_BOOT, seed=SEED):
    """OLS coefficients with a bootstrap over game days (whole days resampled with replacement).

    Per-day X'X and X'y are summed once, so each resample is a weighted sum and a k-by-k solve.
    Returns (coef, boot draws). Two-sided p from the bootstrap SE under normality.
    """
    _, inv = np.unique(days, return_inverse=True); D = inv.max() + 1; k = X.shape[1]
    XtX = np.zeros((D, k, k)); Xty = np.zeros((D, k))
    for j in range(k):
        Xty[:, j] = np.bincount(inv, X[:, j] * y, D)
        for l in range(j, k):
            XtX[:, j, l] = XtX[:, l, j] = np.bincount(inv, X[:, j] * X[:, l], D)
    b = np.linalg.solve(XtX.sum(0), Xty.sum(0))
    rng = np.random.default_rng(seed)
    draws = np.empty((n_boot, k))
    for i in range(n_boot):
        w = np.bincount(rng.integers(0, D, D), minlength=D).astype(float)
        draws[i] = np.linalg.solve(np.tensordot(w, XtX, 1), w @ Xty)
    return b, draws


def summarize(b, draws, j):
    """Coefficient j in wOBA points per SD, 95% percentile interval, bootstrap SE and two-sided p."""
    est = b[j] * 1000; bs = draws[:, j] * 1000; se = bs.std()
    return dict(est=float(est), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)), se=float(se),
                p=float(2 * _norm.sf(abs(est) / se)))


def fit_model(T, xcol, controls=("sofar_z", "form30_z", "night_z"), seed=SEED):
    """y ~ 1 + z(xcol) + controls, bootstrap over game days. Returns the summary of z(xcol) and of each control."""
    T = T.dropna(subset=[xcol, "y", *controls])
    X = np.column_stack([np.ones(len(T)), zs(T[xcol])] + [T[c].to_numpy(float) for c in controls])
    b, draws = ols_day_boot(X, T.y.to_numpy(float), T.day.to_numpy(), seed=seed)
    out = dict(n_pa=int(len(T)), n_bg=int(T.groupby(["game_pk", "batter"]).ngroups), n_days=int(T.day.nunique()),
               x_sd=float(T[xcol].std()), **{"x": summarize(b, draws, 1)})
    for i, c in enumerate(controls): out[c] = summarize(b, draws, 2 + i)
    return out


def quintile_gap(T, xcol, ycol="y", n_boot=400, seed=SEED):
    """Descriptive only: top-fifth minus bottom-fifth mean of y by xcol (wOBA points), game-day bootstrap."""
    T = T.dropna(subset=[xcol, ycol]); x = T[xcol].to_numpy(float); y = T[ycol].to_numpy(float)
    lo_c, hi_c = np.quantile(x, [0.2, 0.8]); top, bot = x >= hi_c, x <= lo_c
    _, inv = np.unique(T.day.to_numpy(), return_inverse=True); D = inv.max() + 1
    a = np.column_stack([np.bincount(inv, y * top, D), np.bincount(inv, top, D), np.bincount(inv, y * bot, D), np.bincount(inv, bot, D)])
    gap = lambda w: (w @ a[:, 0]) / (w @ a[:, 1]) - (w @ a[:, 2]) / (w @ a[:, 3])
    rng = np.random.default_rng(seed)
    bs = [gap(np.bincount(rng.integers(0, D, D), minlength=D).astype(float)) * 1000 for _ in range(n_boot)]
    return dict(est=float(gap(np.ones(D)) * 1000), lo=float(np.percentile(bs, 2.5)), hi=float(np.percentile(bs, 97.5)), n_pa=int(len(T)))


# ---------------------------------------------------------------- one season, end to end
def neighbour_reading(g, col, direction):
    """His `col` from his previous (direction=-1) or next (+1) game on a different date (placebos)."""
    h = g[["batter", "day", "game_pk", col]].dropna().sort_values(["batter", "day", "game_pk"])
    h = h.drop_duplicates(["batter", "day"], keep="last" if direction < 0 else "first")
    other = h.rename(columns={"day": "oday", col: "val"})[["batter", "oday", "val"]]
    base = g[["batter", "day", "game_pk"]].sort_values("day")
    m = pd.merge_asof(base, other.sort_values("oday"), left_on="day", right_on="oday", by="batter",
                      allow_exact_matches=False, direction="backward" if direction < 0 else "forward")
    return g[["game_pk", "batter"]].merge(m[["game_pk", "batter", "val"]], on=["game_pk", "batter"], how="left").val.to_numpy()


def build_season(season, frozen, P, pa, extras=True):
    """All per-PA rows for `season`: outcome y, primary reading and controls, plus placebo and side-arm readings.

    P holds pitches of season-1 and season (season-1 feeds the floor and norm); pa holds the season's plate
    appearances with `r`, and earlier seasons' for the 30-day form.
    """
    pas = pa_index(P)
    S = swing_rows(P)
    C = competitive_with_norm(S, frozen); del S
    g = bat_readings(C, pas, season)
    g["rel"], g["night"] = teammate_relative(g, "reading")
    g["rel_pspeed"], _ = teammate_relative(g, "pspeed")
    nc = bat_readings(C, pas, season, classes=("whiff", "foul"))
    nc["rel_nc"], _ = teammate_relative(nc, "reading")
    g = g.merge(nc[["game_pk", "batter", "rel_nc"]], on=["game_pk", "batter"], how="left")
    g["rel_prev"] = neighbour_reading(g, "rel", -1)
    g["rel_next"] = neighbour_reading(g, "rel", +1)
    dg = decision_readings(P, pas, season, frozen["league_correct"])
    dg["rel_dec"], dg["night_dec"] = teammate_relative(dg, "dreading")
    g = g.merge(dg[["game_pk", "batter", "rel_dec", "night_dec", "npit"]], on=["game_pk", "batter"], how="outer")
    L = outcome_rows(pa, pas, season)
    T = L.merge(g.drop(columns=["bat_home", "date", "day"]), on=["game_pk", "batter"], how="inner")
    T = T.merge(form30(pa), on=["batter", "day"], how="left")
    T["form30"] = T.form30.fillna(0.0)
    prim = T.rel.notna()
    for c in ("sofar", "form30", "night"):
        T[c + "_z"] = np.nan; T.loc[prim, c + "_z"] = zs(T.loc[prim, c])
    T["night_dec_z"] = zs(T.night_dec)
    # survivorship: batter-games with a primary reading and no trip-3+ plate appearance, by fifth of the reading
    bg = g[g.rel.notna()][["game_pk", "batter", "rel"]]
    has3 = pd.MultiIndex.from_frame(bg[["game_pk", "batter"]]).isin(pd.MultiIndex.from_frame(L[["game_pk", "batter"]].drop_duplicates()))
    surv = pd.Series(~has3).groupby(pd.qcut(bg.rel.to_numpy(), 5, labels=False)).mean()
    return T, g, C, pas, surv


def neg_control_outcome(T):
    """Negative-control outcome: tonight's teammate-relative reading against his PREVIOUS game's (earlier date)
    mean relative trip-3+ outcome. It shares his multi-day trend and lineup role, and tonight cannot cause it."""
    bgy = T.groupby(["game_pk", "batter"]).agg(ybar=("y", "mean"), day=("day", "first")).reset_index()
    h = bgy.sort_values(["batter", "day", "game_pk"]).drop_duplicates(["batter", "day"], keep="last")
    prev = pd.merge_asof(T[["game_pk", "batter", "day"]].drop_duplicates().sort_values("day"),
                         h.rename(columns={"day": "oday"})[["batter", "oday", "ybar"]].sort_values("oday"),
                         left_on="day", right_on="oday", by="batter", allow_exact_matches=False)
    Tn = T.drop(columns=["y"]).merge(prev[["game_pk", "batter", "ybar"]].rename(columns={"ybar": "y"}), on=["game_pk", "batter"])
    return fit_model(Tn.drop_duplicates(["game_pk", "batter"]), "rel")


def primary_and_checks(T, surv):
    """The frozen primary test, the side arm, the BH correction, the placebos and the three secondary reads."""
    R = {}
    R["primary"] = fit_model(T, "rel")
    R["side_arm"] = fit_model(T.assign(sofar_z=zs(T.sofar), form30_z=zs(T.form30)), "rel_dec",
                              controls=("sofar_z", "form30_z", "night_dec_z"))
    p = [R["primary"]["x"]["p"], R["side_arm"]["x"]["p"]]
    R["bh_pass"] = [bool(v) for v in bh(p, q=BH_Q)]
    e = R["primary"]["x"]["est"]
    R["PASS"] = bool(e >= PASS_PTS_PER_SD and R["primary"]["x"]["lo"] > 0 and R["bh_pass"][0])
    R["side_arm_pass"] = bool(R["side_arm"]["x"]["est"] >= PASS_PTS_PER_SD and R["side_arm"]["x"]["lo"] > 0 and R["bh_pass"][1])
    # placebos and negative controls
    R["prev_game"] = fit_model(T, "rel_prev")
    R["next_game"] = fit_model(T, "rel_next")
    R["whiff_foul_only"] = fit_model(T, "rel_nc")
    R["neg_outcome_prev_game"] = neg_control_outcome(T)
    R["night_in_primary"] = R["primary"]["night_z"]
    R["survivorship_no_pa3_by_fifth"] = [round(float(v) * 100, 2) for v in surv.to_numpy()]
    s = np.array(R["survivorship_no_pa3_by_fifth"])
    covers = lambda d: bool(d["lo"] <= 0 <= d["hi"])
    R["checks"] = {
        "prev_game_under_half_primary": bool(R["prev_game"]["x"]["est"] < 0.5 * e),
        "next_game_under_half_primary": bool(R["next_game"]["x"]["est"] < 0.5 * e),
        "whiff_foul_same_sign": bool(np.sign(R["whiff_foul_only"]["x"]["est"]) == np.sign(e)),
        "neg_outcome_interval_covers_zero": covers(R["neg_outcome_prev_game"]["x"]),
        "night_in_primary_interval_covers_zero": covers(R["night_in_primary"]),
        "survivorship_within_4pts": bool(np.max(np.abs(s - s.mean())) <= 4.0),
    }
    # secondary reads (descriptive, not part of the verdict)
    R["sec1_quintile_gap"] = quintile_gap(T, "rel")
    R["sec2_by_swings"] = {"nsw_le3": fit_model(T[T.nsw <= 3], "rel"), "nsw_ge4": fit_model(T[T.nsw >= 4], "rel")}
    raw = T[T.rel.notna()].assign(y=lambda d: d.r)
    R["sec3_night_raw_outcome"] = fit_model(raw, "night", controls=("sofar_z", "form30_z"))
    return R


def season_inputs(season, allow_judge=False, meta_2024=None):
    """Pitches of season-1 and season, and plate appearances with residuals (2023 as the baseline's first season)."""
    if season == 2023:
        P = load_pitches([2023])
        pa, meta = baseline_2023_insample(P, meta_2024)
        return P, pa, meta
    P = load_pitches([season - 1, season], allow_judge)
    PA = P[P.is_pa]
    if season - 1 > 2023:
        PA = pd.concat([load_pitches(list(range(2023, season - 1)), pa_only=True), PA], ignore_index=True)
    pa, meta = baseline_residuals(PA, season)
    return P, pa, meta


def run_season(season, allow_judge=False, meta_2024=None):
    """The frozen test on one season: returns (result dict, per-PA table, per-batter-game readings, baseline meta)."""
    frozen = load_frozen()
    P, pa, meta = season_inputs(season, allow_judge, meta_2024)
    sw = P[(P.season == season) & P.cls.isin(SWING)]
    fill = float(sw.bat_speed.notna().mean()); del sw
    if fill < MIN_FILL:
        return dict(season=season, bat_speed_fill=fill, NO_JUDGE=True), None, None, meta
    T, g, C, pas, surv = build_season(season, frozen, P, pa)
    del P, C
    R = primary_and_checks(T, surv)
    R["season"] = season; R["baseline_meta"] = meta; R["bat_speed_fill"] = fill; R["NO_JUDGE"] = False
    return R, T, g, meta


def load_frozen():
    with open(FROZEN) as f: return json.load(f)
