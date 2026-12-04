"""R03 "The loud foul": after a two-strike foul hit 95 mph or harder, the battery repeats that pitch class less
on the very next pitch than after a two-strike foul hit 75 mph or softer. One function per calculation.

The spec is the screen's binding version (poc/analytics-team/round2/screen/R03.md, "If built"), built from
round2/habits.md H3 and round2/wildcard.md idea 2. It is the C04 family ("running from a pitch") inside one plate
appearance, with the count unchanged by the foul.

Reused (one implementation each, imported, never copied):
- `poc/analytics/lib/pitches.py`: GROUP, the lab's pitch classes (FB, BR, OS), shared with C04 and R01.
- `poc/analytics-team/pocs/C04/retreat.py`: `load_season` (tidy frame with PA-start outs and bases) and
  `usage_norm`, the earlier-days-only usage norm (pitcher x count x batter side, this season plus last, 32-day
  half-life, shrunk to the league; its league parts come from `poc/analytics/lib/harness.py:prior_cum`). That is the
  NOTES.md default own-norm rule, and the screen's "earlier days only, through harness.py".
- C04's `_decayed_prior` again for the short-memory speed norm in a robustness row (NOTES two-class norm rule).
New here: the within-PA sequence features, the fixed-effects regression with game-clustered errors, the arms,
the gates, the tests and the joint power simulation.

Nothing here reads a season by itself; develop.py and judge.py call it with a season. One core, under 2 GB.
"""
import os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd
import scipy.sparse as sp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "poc", "analytics", "lib"))
sys.path.insert(0, os.path.join(ROOT, "poc", "analytics-team", "pocs", "C04"))
from pitches import GROUP  # noqa: E402  (reuse: the lab's pitch classes, as in C04 and R01)
import retreat as C04  # noqa: E402  (reuse: loader for the norm frame, usage_norm, _decayed_prior)

SAVANT = C04.SAVANT
GROUPS = C04.GROUPS                    # ("FB", "BR", "OS")
GI = {g: i for i, g in enumerate(GROUPS)}

# ---- frozen constants (the contract; PREREG.md quotes these) ----
LOUD_MIN = 95.0          # loud foul: exit speed >= 95 mph
SOFT_MAX = 75.0          # soft foul: exit speed <= 75 mph (medium is strictly between)
USE_EDGES = [-np.inf, .2, .3, .4, .5, .65, np.inf]   # the wildcard's 6 usage bins, on the earlier-days norm
DOSE_EDGES = [80, 85, 90, 95, 100, 105]               # medium/loud dose bins above 75: (75,80) [80,85) ... [105,inf)
DOSE_LABELS = ["75-80", "80-85", "85-90", "90-95", "95-100", "100-105", "105+"]
PASS_MARK = -4.0         # primary: loud minus soft (points) at or below this, and 95% upper end below zero
PLACEBO_BAND = 2.0       # two-back placebo: |estimate| at or below this (points)
PLACEBO_GAP = 4.0        # primary at least this many points below the two-back placebo
FILL_MIN = 0.80          # gate 1: exit speed filled on at least 80% of unit fouls, else STOP
NOEV_BAND = 2.0          # gate 2: no-exit-speed minus soft within +-2 points
WINDOW = C04.WINDOW      # 15: pitches before the PA for the night placebo (C04's window)
WINDOW_MIN = 5           # need at least 5 such pitches tonight
SPEED_HALF_LIFE = 12.0   # days; robustness row only (NOTES: fastball speed half-life 2-3 starts)
SCREEN_CLASSES = {"FF", "SI", "FC", "SL", "ST", "CU", "KC", "SV", "CS", "CH", "FS", "FO", "SC"}  # screen's list (variant)
WHIFF = {"swinging_strike", "swinging_strike_blocked", "foul_tip", "missed_bunt"}

COLS = ["game_type", "game_date", "game_pk", "at_bat_number", "pitch_number", "pitcher", "batter", "stand", "balls",
        "strikes", "pitch_type", "description", "events", "zone", "launch_speed", "release_speed", "pfx_x", "pfx_z",
        "plate_x", "plate_z", "sz_top", "sz_bot", "bat_speed", "swing_length", "intercept_ball_minus_batter_pos_y_inches",
        "n_thruorder_pitcher", "bat_score", "fld_score", "outs_when_up", "on_1b", "on_2b", "on_3b", "inning",
        "delta_run_exp"]


# ---------------------------------------------------------------- loading
def load_pitches(season):
    """Every regular-season pitch of `season` from the Savant export, in game / PA / pitch order, with the columns
    R03 needs. Pitches with no lab class keep a NaN `cls`, so "the next pitch" is always the real next pitch."""
    s = pd.read_parquet(os.path.join(SAVANT, f"{season}.parquet"), columns=COLS)
    s = s[s.game_type == "R"].drop(columns="game_type")
    s = s.sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
    for c in ("on_1b", "on_2b", "on_3b"): s[c] = s[c].notna().astype("int8")
    for c in s.columns:
        if s[c].dtype == "float64": s[c] = s[c].astype("float32")
    s["date"] = pd.to_datetime(s.game_date).dt.strftime("%Y%m%d").astype(int); s = s.drop(columns="game_date")
    s["ptype"] = s.pitch_type.astype(object); s = s.drop(columns="pitch_type")
    s["description"] = s.description.astype(str); s["events"] = s.events.astype(object)
    s["cls"] = s.ptype.map(GROUP)
    return s


def attach_norm(s, season):
    """Earlier-days usage norm (C04.usage_norm) for every pitch of `s`, one column per class (norm_FB ...).

    The norm frame is C04's own loader (grouped pitches only), with last season's pitches when that file exists,
    so 2023 uses earlier days of 2023 only and 2024/2025 add the season before. Matched on (game, PA, pitch)."""
    cur = C04.load_season(season)
    prev = None
    if os.path.exists(os.path.join(SAVANT, f"{season - 1}.parquet")):
        keep = ["date", "pitcher", "balls", "strikes", "stand", "outs_start", "base_start"] + ["is_" + g for g in GROUPS]
        prev = C04.load_season(season - 1)[keep]
    norm = C04.usage_norm(cur, prev).astype("float32"); del prev
    key = pd.DataFrame({"game_pk": cur.game_pk.to_numpy(), "at_bat_number": cur.at_bat.to_numpy(),
                        "pitch_number": cur.pitch_n.to_numpy()})
    for j, g in enumerate(GROUPS): key["norm_" + g] = norm[:, j]
    del cur, norm
    out = s.merge(key, on=["game_pk", "at_bat_number", "pitch_number"], how="left", validate="one_to_one")
    assert len(out) == len(s)
    return out


# ---------------------------------------------------------------- within-PA and tonight features
def sequence_features(s):
    """Per pitch, from the pitches before it in the same PA (and the same pitcher's game for the 'tonight' ones):
    pv1/pv2 = class one/two pitches back; nx, nx_type, nx_desc, nx_event, nx_dre = the next pitch in this PA;
    pnum (0-based pitch number), looks (same-class pitches earlier in the PA), run (length of the same-class run
    ending here), prior_f2 (earlier two-strike fouls in the PA); and for the pitch's own class: wh_tn (whiffs on it
    earlier tonight), hh_tn (pitches of it hit 95+ earlier tonight), pre_dev / pre_n (mean usage deviation of this
    class from its norm over the pitcher's last WINDOW classed pitches before this PA tonight, and how many)."""
    k = [s.game_pk, s.at_bat_number]; g = s.groupby(k, sort=False)
    s["pv1"] = g.cls.shift(1); s["pv2"] = g.cls.shift(2); s["nx"] = g.cls.shift(-1)
    s["nx_type"] = g.ptype.shift(-1); s["nx_desc"] = g.description.shift(-1)
    s["nx_event"] = g.events.shift(-1); s["nx_dre"] = g.delta_run_exp.shift(-1)
    s["nx_exists"] = g.cumcount(ascending=False) > 0
    s["pnum"] = g.cumcount()
    s["looks"] = s.groupby(k + [s.cls], sort=False, dropna=False).cumcount().where(s.cls.notna(), 0)
    f2 = ((s.description == "foul") & (s.strikes == 2)).astype(int)
    s["prior_f2"] = f2.groupby(k, sort=False).cumsum() - f2
    brk = (s.cls != s.pv1) | s.pv1.isna() | s.cls.isna()
    s["run"] = s.groupby(brk.cumsum()).cumcount() + 1
    # tonight, same pitcher, pitches strictly before this one (rows are in game order)
    pg = [s.game_pk, s.pitcher]
    for c in GROUPS:
        isc = (s.cls == c).astype(float)
        wh = isc * s.description.isin(WHIFF)
        hh = isc * (s.launch_speed >= LOUD_MIN)
        s["_wh_" + c] = wh.groupby(pg, sort=False).cumsum() - wh
        s["_hh_" + c] = hh.groupby(pg, sort=False).cumsum() - hh
    for c in ("wh_tn", "hh_tn"):
        s[c] = 0.0
    for c in GROUPS:
        m = s.cls == c
        s.loc[m, "wh_tn"] = s.loc[m, "_wh_" + c]; s.loc[m, "hh_tn"] = s.loc[m, "_hh_" + c]
    s.drop(columns=[c for c in s.columns if c.startswith("_wh_") or c.startswith("_hh_")], inplace=True)
    s["pre_dev"], s["pre_n"] = pre_pa_usage(s)
    return s


def pre_pa_usage(s):
    """Night placebo input: for each pitch, over the same pitcher's last WINDOW classed pitches tonight that came
    BEFORE this pitch's plate appearance, the mean of [class == this pitch's class] minus that pitch's own norm for
    this class. Returns (mean deviation, count); NaN mean when the count is 0."""
    pos = s.groupby([s.game_pk, s.pitcher], sort=False).cumcount().to_numpy()
    ok = s.cls.notna().to_numpy() & np.isfinite(s["norm_FB"].to_numpy())
    pa_first = s.groupby([s.game_pk, s.at_bat_number], sort=False).cumcount().to_numpy() == 0
    out_m = np.full(len(s), np.nan); out_n = np.zeros(len(s))
    pg_id = s.groupby([s.game_pk, s.pitcher], sort=False).ngroup().to_numpy()
    for c in GROUPS:
        dev = np.where(ok, (s.cls == c).to_numpy(float) - s["norm_" + c].to_numpy(float), 0.0)
        cnt = ok.astype(float)
        # cumulative sums over classed pitches within pitcher-game; window = last WINDOW classed pitches before PA
        cdev = pd.Series(dev).groupby(pg_id).cumsum().to_numpy() - dev
        ccnt = pd.Series(cnt).groupby(pg_id).cumsum().to_numpy() - cnt
        # value at the PA's first pitch, carried to every pitch of the PA
        at_start_dev = pd.Series(np.where(pa_first, cdev, np.nan)).ffill().to_numpy()
        at_start_cnt = pd.Series(np.where(pa_first, ccnt, np.nan)).ffill().to_numpy()
        # the window sum = cum at start minus cum WINDOW classed pitches earlier: walk back via a per-group index
        idx_by_cnt = _window_start_sum(pg_id, ccnt, cdev, at_start_cnt)
        win_sum = at_start_dev - idx_by_cnt
        win_n = np.minimum(at_start_cnt, WINDOW)
        m = (s.cls == c).to_numpy()
        out_m[m] = np.where(win_n[m] > 0, win_sum[m] / np.maximum(win_n[m], 1), np.nan)
        out_n[m] = win_n[m]
    _ = pos
    return out_m, out_n


def _window_start_sum(pg_id, ccnt, cdev, at_start_cnt):
    """Cumulative deviation of the pitcher-game at the point where it had (PA-start count - WINDOW) classed pitches;
    0 when the game had fewer than WINDOW classed pitches before the PA."""
    target = at_start_cnt - WINDOW
    df = pd.DataFrame({"g": pg_id, "c": ccnt, "d": cdev})
    # first row in the group reaching each cumulative count (counts are non-decreasing within the group)
    first = df.drop_duplicates(["g", "c"])
    lut = pd.Series(first.d.to_numpy(), index=pd.MultiIndex.from_arrays([first.g.to_numpy(), first.c.to_numpy()]))
    q = pd.MultiIndex.from_arrays([pg_id, np.maximum(target, 0)])
    val = lut.reindex(q).to_numpy()
    return np.where(target > 0, np.nan_to_num(val), 0.0)


def quality_features(s):
    """Robustness-row covariates for the fouled pitch: speed against his earlier-days norm for that pitch type
    (12-day half-life, NOTES two-class rule), movement distance from his earlier-days norm (32-day half-life), and
    distance from the heart of the zone in zone half-widths (1 = edge). NaN when no earlier days exist."""
    t = C04.season_day(s.date)
    out = {}
    for col, hl in (("release_speed", SPEED_HALF_LIFE), ("pfx_x", C04.HALF_LIFE_DAYS), ("pfx_z", C04.HALF_LIFE_DAYS)):
        v = s[col].to_numpy(float); ok = np.isfinite(v)
        tmp = pd.DataFrame({"pitcher": s.pitcher.to_numpy(), "ptype": s.ptype.fillna("NA").to_numpy(),
                            "_v": np.where(ok, v, 0.0), "_ok": ok.astype(float)})
        p = C04._decayed_prior(tmp, ["pitcher", "ptype"], ["_v", "_ok"], t, hl)
        out[col] = np.where(p["_ok"] > 0.5, p["_v"] / np.maximum(p["_ok"], 1e-9), np.nan)
    s["dv"] = s.release_speed - out["release_speed"]
    s["dmov"] = np.hypot(s.pfx_x - out["pfx_x"], s.pfx_z - out["pfx_z"]) * 12
    zm = (s.sz_top + s.sz_bot) / 2; zh = (s.sz_top - s.sz_bot) / 2
    s["heart"] = np.hypot(s.plate_x / 0.83, (s.plate_z - zm) / zh)
    return s


# ---------------------------------------------------------------- the unit table
def unit_table(s):
    """One row per unit: a two-strike `foul` (not a foul tip, not a bunt) on a classed pitch, with a next pitch in
    the same PA. Adds rep (next pitch same class), rep_t (same exact type), pre1/pre2 (one/two back same class; NaN
    when there is no such pitch), use (earlier-days norm of the fouled class at this count and side), ubin, the
    strata st / st_nopre, the arm (loud / med / soft / noev) and the dose bin."""
    f = s[(s.description == "foul") & (s.strikes == 2) & s.cls.notna() & s.nx_exists].copy()
    f["has_next_class"] = f.nx.notna()
    f = f[f.has_next_class].reset_index(drop=True)
    f["rep"] = (f.nx == f.cls).astype(float)
    f["rep_t"] = (f.nx_type == f.ptype).astype(float)
    f["pre1"] = (f.pv1 == f.cls).astype(float).where(f.pv1.notna())
    f["pre2"] = (f.pv2 == f.cls).astype(float).where(f.pv2.notna())
    f["use"] = np.choose(f.cls.map(GI).to_numpy(), [f["norm_" + g].to_numpy() for g in GROUPS])
    f["ubin"] = pd.cut(f.use, USE_EDGES, labels=False)
    zone = f.zone.fillna(0).astype(int).astype(str); balls = f.balls.astype(int).astype(str)
    f["st"] = f.cls + "|" + balls + "|" + zone + "|" + f.pre1.fillna(2).astype(int).astype(str) + "|" + f.ubin.astype(str)
    f["st_nopre"] = f.cls + "|" + balls + "|" + zone + "|" + f.ubin.astype(str)
    f["arm"] = arm(f.launch_speed.to_numpy(float))
    f["dose"] = dose_bin(f.launch_speed.to_numpy(float))
    return f


def arm(ev):
    """Exit-speed arm of a foul: loud (>= 95), soft (<= 75), med (between), noev (missing)."""
    return np.select([~np.isfinite(ev), ev >= LOUD_MIN, ev <= SOFT_MAX], ["noev", "loud", "soft"], "med")


def dose_bin(ev):
    """Seven-bin dose label above 75 mph ('soft' at or below 75, 'noev' if missing)."""
    b = np.digitize(np.nan_to_num(ev, nan=-1.0), DOSE_EDGES)   # 0 for <80, ..., 6 for >=105
    lab = np.array(DOSE_LABELS, dtype=object)[b]
    return np.where(~np.isfinite(ev), "noev", np.where(ev <= SOFT_MAX, "soft", lab))


# ---------------------------------------------------------------- the estimator
def dummies(*cols):
    """Treatment dummies (first level dropped) for each column, stacked. Levels are sorted as strings."""
    out = []
    for c in cols:
        x = pd.Series(np.asarray(c)).astype(str)
        out.append(pd.get_dummies(x, drop_first=True).to_numpy(float))
    return np.column_stack(out) if out else np.zeros((0, 0))


def history(F):
    """The screen's within-PA history dummies: same-class looks (0,1,2,3+), run length (1,2,3+), pitch number
    (0-based, capped at 9), prior two-strike fouls (0..3+)."""
    return dummies(F.looks.clip(upper=3), F.run.clip(upper=3), F.pnum.clip(upper=9), F.prior_f2.clip(upper=3))


def drop_singletons(fes):
    """Mask of rows to keep after iteratively dropping rows that are alone in any fixed-effect level (they are fit
    perfectly, carry no information, and would inflate the degrees of freedom)."""
    keep = np.ones(len(fes[0]), bool)
    while True:
        bad = np.zeros_like(keep)
        for f in fes:
            codes = pd.factorize(np.asarray(f)[keep])[0]
            cnt = np.bincount(codes)
            b = np.zeros_like(keep); b[np.where(keep)[0]] = cnt[codes] == 1; bad |= b
        if not bad.any(): return keep
        keep &= ~bad


def absorb(M, fes, tol=1e-9, maxit=2000):
    """Residualise every column of M on several categorical fixed effects (alternating projections, sparse).
    Returns (residualised M, absorbed degrees of freedom ~ sum of levels minus (number of FEs - 1))."""
    M = np.array(M, float, copy=True); n = len(M); mats = []; levels = 0
    for f in fes:
        codes, uniq = pd.factorize(np.asarray(f)); levels += len(uniq)
        D = sp.csr_matrix((np.ones(n), (np.arange(n), codes)), shape=(n, len(uniq)))
        mats.append((D, D.T.tocsr(), np.bincount(codes).astype(float)))
    for _ in range(maxit):
        ch = 0.0
        for D, DT, cnt in mats:
            mu = (DT @ M) / cnt[:, None]; M -= D @ mu; ch = max(ch, float(np.abs(mu).max()))
        if ch < tol: break
    return M, levels - (len(fes) - 1)


def fe_ols(y, X, fes, cluster, names=None):
    """OLS of y on X with absorbed fixed effects (singletons dropped), CR1 standard errors clustered by `cluster`
    (G/(G-1) x (N-1)/(N-K), K counting absorbed levels). Returns a dict: b, se, V, names, n, G, and `psi`, the
    per-cluster influence of each coefficient (G x p, already scaled so psi.T @ psi = V), with the cluster ids."""
    y = np.asarray(y, float); X = np.asarray(X, float); cluster = np.asarray(cluster)
    keep = drop_singletons(fes)
    y, X, cluster = y[keep], X[keep], cluster[keep]; fes = [np.asarray(f)[keep] for f in fes]
    R, adf = absorb(np.column_stack([y, X]), fes)
    yr, Xr = R[:, 0], R[:, 1:]
    p0 = X.shape[1]; live = Xr.std(0) > 1e-9; live[0] = True
    Xr = Xr[:, live]; nm = (names or [f"x{j}" for j in range(p0)]); nm = [n for n, l in zip(nm, live) if l] if len(nm) == p0 else nm
    XtX_inv = np.linalg.pinv(Xr.T @ Xr); b = XtX_inv @ (Xr.T @ yr); u = yr - Xr @ b
    ci, cid = pd.factorize(cluster); G = len(cid); N = len(yr); K = Xr.shape[1] + adf
    sc = np.zeros((G, Xr.shape[1])); np.add.at(sc, ci, Xr * u[:, None])
    fac = G / (G - 1) * (N - 1) / max(N - K, 1)
    psi = (sc @ XtX_inv) * np.sqrt(fac)
    V = psi.T @ psi
    return {"b": b, "se": np.sqrt(np.diag(V)), "V": V, "names": nm, "n": N, "G": G, "psi": psi, "cid": cid,
            "dropped": int((~keep).sum()), "K": K}


def coef(r, j=0, k=100.0):
    """(estimate, se, lo, hi) of coefficient j in points."""
    b, s = r["b"][j] * k, r["se"][j] * k
    return b, s, b - 1.96 * s, b + 1.96 * s


def contrast(r, w, k=100.0):
    """(estimate, se, lo, hi) of a linear combination w @ b in points, and its per-cluster influence."""
    w = np.asarray(w, float); b = float(w @ r["b"]) * k; s = float(np.sqrt(w @ r["V"] @ w)) * k
    return (b, s, b - 1.96 * s, b + 1.96 * s), r["psi"] @ w * k


def fmt(t):
    """'+x.xx [lo, hi]' from (estimate, se, lo, hi)."""
    return f"{t[0]:+6.2f} [{t[2]:+6.2f}, {t[3]:+6.2f}]"


# ---------------------------------------------------------------- the frozen tests
def m_primary(f):
    """PRIMARY: loud minus soft, outcome rep, strata + pitcher FE + batter FE + PA-history dummies, by game."""
    L = f[f.arm.isin(["loud", "soft"])]
    X = np.column_stack([(L.arm == "loud").to_numpy(float), history(L)])
    return fe_ols(L.rep, X, [L.st, L.pitcher, L.batter], L.game_pk), L


def m_placebo2(f):
    """REGISTERED PLACEBO: same strata and FEs, outcome = the pitch TWO before the foul was the same class.
    Looks and run length are left out because they encode that outcome; pitch number and prior fouls stay."""
    L = f[f.arm.isin(["loud", "soft"]) & f.pre2.notna()]
    X = np.column_stack([(L.arm == "loud").to_numpy(float), dummies(L.pnum.clip(upper=9), L.prior_f2.clip(upper=3))])
    return fe_ols(L.pre2, X, [L.st, L.pitcher, L.batter], L.game_pk), L


def m_placebo1_h3(f):
    """REPORTED, labelled 'selection on the previous pitch, absorbed by the stratum': H3's pre-foul placebo, the
    pitch ONE before the foul same class, with the previous-pitch stratum removed."""
    L = f[f.arm.isin(["loud", "soft"]) & f.pre1.notna()]
    X = np.column_stack([(L.arm == "loud").to_numpy(float), dummies(L.pnum.clip(upper=9), L.prior_f2.clip(upper=3))])
    return fe_ols(L.pre1, X, [L.st_nopre, L.pitcher, L.batter], L.game_pk), L


def m_dose3(f):
    """REGISTERED DOSE: one model on loud, medium and soft fouls (soft the reference), primary specification.
    Coefficients 0 = medium minus soft, 1 = loud minus soft; loud minus medium is the contrast [-1, 1]."""
    L = f[f.arm.isin(["loud", "med", "soft"])]
    X = np.column_stack([(L.arm == "med").to_numpy(float), (L.arm == "loud").to_numpy(float), history(L)])
    return fe_ols(L.rep, X, [L.st, L.pitcher, L.batter], L.game_pk), L


def m_noev(f):
    """GATE 2: fouls with no exit speed minus soft fouls, primary specification."""
    L = f[f.arm.isin(["noev", "soft"])]
    X = np.column_stack([(L.arm == "noev").to_numpy(float), history(L)])
    return fe_ols(L.rep, X, [L.st, L.pitcher, L.batter], L.game_pk), L


def m_dose7(f):
    """DESCRIBE-ONLY: the seven exit-speed bins above 75 mph, each minus soft, primary specification."""
    L = f[f.arm != "noev"]
    D = np.column_stack([(L.dose == lab).to_numpy(float) for lab in DOSE_LABELS])
    return fe_ols(L.rep, np.column_stack([D, history(L)]), [L.st, L.pitcher, L.batter], L.game_pk), L


def fill_rate(f):
    """GATE 1: share of unit fouls with an exit speed."""
    return float(np.isfinite(f.launch_speed.to_numpy(float)).mean())


def frozen_tests(f):
    """Run the gates and the registered tests in order. Returns a dict of results (points) and the verdict.
    Order: gate 1 (fill; on failure STOP, verdict 'STOP'), gate 2, primary, two-back placebo, monotone dose."""
    out = {"n_unit": len(f), "fill": fill_rate(f), "arms": f.arm.value_counts().to_dict()}
    if out["fill"] < FILL_MIN:
        out["verdict"] = "STOP"; return out
    r, _ = m_noev(f); out["noev"] = coef(r); out["psi_noev"] = (r["psi"][:, 0] * 100, r["cid"])
    r, L = m_primary(f); out["primary"] = coef(r); out["psi_primary"] = (r["psi"][:, 0] * 100, r["cid"])
    out["n_primary"] = (int((L.arm == "loud").sum()), int((L.arm == "soft").sum()), r["n"], r["G"])
    r, L = m_placebo2(f); out["placebo2"] = coef(r); out["psi_placebo2"] = (r["psi"][:, 0] * 100, r["cid"])
    out["n_placebo2"] = r["n"]
    r, L = m_dose3(f); out["med_soft"] = coef(r, 0); out["psi_med_soft"] = (r["psi"][:, 0] * 100, r["cid"])
    t, ps = contrast(r, np.r_[-1.0, 1.0, np.zeros(len(r["b"]) - 2)]); out["loud_med"] = t; out["psi_loud_med"] = (ps, r["cid"])
    out.update(judge_conditions(out))
    return out


def judge_conditions(o):
    """Each registered condition as a boolean, and the verdict."""
    p, pl, lm, ms, ne = o["primary"], o["placebo2"], o["loud_med"], o["med_soft"], o["noev"]
    c = {"c_gate_noev": abs(ne[0]) <= NOEV_BAND,
         "c_primary": (p[0] <= PASS_MARK) and (p[3] < 0),
         "c_placebo": (abs(pl[0]) <= PLACEBO_BAND) and (p[0] <= pl[0] - PLACEBO_GAP),
         "c_dose": (lm[3] < 0) and (ms[0] <= 0)}
    c["verdict"] = "PASS" if all(c.values()) else "FAIL"
    return c


def joint_power(o, shift=None, n_sim=20000, seed=11):
    """Chance that a season like this one passes every condition if the true values equal this season's
    estimates (or `shift`: {name: true value} overrides). Uses the joint normal of the five statistics, whose
    covariance comes from their per-game influences (one season's sampling error, game-clustered)."""
    keys = ["primary", "placebo2", "loud_med", "med_soft", "noev"]
    games = pd.Index(np.unique(np.concatenate([o["psi_" + k][1] for k in keys])))
    P = np.zeros((len(games), len(keys)))
    for j, k in enumerate(keys):
        v, cid = o["psi_" + k]; P[games.get_indexer(cid), j] = v
    C = P.T @ P; mu = np.array([o[k][0] for k in keys], float)
    for k, v in (shift or {}).items(): mu[keys.index(k)] = v
    se = np.sqrt(np.diag(C))
    rng = np.random.default_rng(seed); Z = rng.multivariate_normal(mu, C, size=n_sim)
    p, pl, lm, ms, ne = Z.T
    ok = ((p <= PASS_MARK) & (p + 1.96 * se[0] < 0) & (np.abs(pl) <= PLACEBO_BAND) & (p <= pl - PLACEBO_GAP)
          & (lm + 1.96 * se[2] < 0) & (ms <= 0) & (np.abs(ne) <= NOEV_BAND))
    parts = {"primary": float(((p <= PASS_MARK) & (p + 1.96 * se[0] < 0)).mean()),
             "placebo": float(((np.abs(pl) <= PLACEBO_BAND) & (p <= pl - PLACEBO_GAP)).mean()),
             "dose": float(((lm + 1.96 * se[2] < 0) & (ms <= 0)).mean()),
             "gate_noev": float((np.abs(ne) <= NOEV_BAND).mean())}
    corr = C / np.outer(se, se)
    return float(ok.mean()), parts, dict(zip(keys, se)), corr


# ---------------------------------------------------------------- one call per season
def season_units(season):
    """Load a season, attach the earlier-days norm and the sequence features, and return the unit table."""
    s = load_pitches(season)
    s = attach_norm(s, season)
    s = sequence_features(s)
    s = quality_features(s)
    return unit_table(s)
