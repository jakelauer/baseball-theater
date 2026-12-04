"""R04 "The wall lottery": after a home run, the hitter swings less in his next trip than after an equally struck fly out.

Design source: Yashiki (2025, Tohoku University discussion paper TUPD-2025-002) uses home runs against equally hit fly
outs as a natural experiment for managers' decisions [read: https://www2.econ.tohoku.ac.jp/~PDesign/dp/TUPD-2025-002.pdf,
via the R04 screen]. R04 borrows the design; its outcome (the same hitter's swing decisions later that game) is new.

The frozen claim (screen R04, required changes 1-8): after a home run, a hitter swings less often in his next plate
appearance tonight than after a fly out struck as hard, as high, as far and in the same direction.

One function per calculation. Every season goes through the same functions; the only source branch is `load_season`
(Savant export for 2023-2025, raw Stats API live feeds for 2026, parsed by raw_feed.py into the same columns).

Reused, one implementation each:
- poc/analytics/lib/pitches.py: GROUP (pitch class FB/BR/OS), SAV_CLS and API_CLS (pitch result classes -> swing).
- poc/analytics-team/pocs/C04/retreat.py: spray_bin (pull / centre / opposite field, +-15 degrees from
  atan2(hc_x - 125.42, 198.27 - hc_y)), guarded by its SHA-256 at R04's freeze.
- round2/screen/scratch/R04/attack*.py: the event filter, cells, overlap weights, trip attachment and the development
  controls (fine location, batter/pitcher tendency, expectedness, game-state regression) are rewritten here from the
  screen's probe so the numbers can be traced to it.
One core, under 1.5 GB per season.
"""
import hashlib, os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "poc", "analytics", "lib"))
from pitches import GROUP, SAV_CLS, API_CLS  # noqa: E402  (reuse: pitch classes and result classes)
C04_DIR = os.path.join(HERE, "..", "C04")
sys.path.insert(0, C04_DIR)
import retreat as C04  # noqa: E402  (reuse: spray_bin only)
sys.path.insert(0, HERE)
import raw_feed as RF  # noqa: E402

SAVANT = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
RAW = "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/statsapi_raw_1_{}/"
C04_SHA256 = "f93dbf85e394d6ee0055dbf9dfaa05ec083065d452c2564018ff969d0afedaac"   # pocs/C04/retreat.py at R04's freeze

# ---- frozen constants (PREREG.md quotes these) ----
EV_MIN = 95.0                         # event exit speed, mph
LA_LO, LA_HI = 20.0, 40.0             # event launch angle, degrees, inclusive
D_LO, D_HI = 350.0, 425.0             # event distance, feet, inclusive
EVENTS = ("home_run", "field_out", "sac_fly")   # balls off the wall that fell for hits are excluded by this list
D_STEP, LA_STEP = 8.0, 7.0            # cell steps: distance 8 ft, angle 7 degrees
SHARE_LO, SHARE_HI, MIN_CELL = 0.15, 0.85, 20   # keep cells with 15-85% home runs and at least 20 balls
SWING_CLS = ("whiff", "foul", "inplay")         # pitch result classes that are swings (bunt attempts included)
B_DRAWS, SEED = 2000, 404
PASS_EST = -2.0                       # pooled estimate must be at or below -2.0 points (swing rate x 100)


def c04_sha():
    with open(os.path.join(C04_DIR, "retreat.py"), "rb") as f: return hashlib.sha256(f.read()).hexdigest()


# ---------------------------------------------------------------- loading
SAV_COLS = ["game_type", "game_pk", "at_bat_number", "pitch_number", "inning", "inning_topbot", "batter", "pitcher",
            "stand", "pitch_type", "description", "events", "balls", "strikes", "zone", "plate_x", "plate_z", "sz_top",
            "sz_bot", "launch_speed", "launch_angle", "hit_distance_sc", "hc_x", "hc_y", "game_date"]
DEV_COLS = ["bat_score", "fld_score", "n_thruorder_pitcher", "home_team"]   # development-only game-state controls


def swing_from_description(desc):
    """Savant `description` -> 1.0 swing / 0.0 take (NaN for unknown descriptions)."""
    c = pd.Series(np.asarray(desc, dtype=object)).map(SAV_CLS)
    return np.where(c.isna(), np.nan, c.isin(SWING_CLS)).astype(float)


def swing_from_call(call):
    """Stats API `details.call.code` -> 1.0 swing / 0.0 take (NaN for unknown codes)."""
    c = pd.Series(np.asarray(call, dtype=object)).map(API_CLS)
    return np.where(c.isna(), np.nan, c.isin(SWING_CLS)).astype(float)


def load_savant(season, dev_cols=False):
    """Savant pitch export, regular season, sorted, with `swing` and `top` (batting side is the away team)."""
    s = pd.read_parquet(os.path.join(SAVANT, f"{season}.parquet"), columns=SAV_COLS + (DEV_COLS if dev_cols else []))
    s = s[s.game_type == "R"].drop(columns="game_type")
    s["swing"] = swing_from_description(s.description.astype(object)).astype("float32")
    s["top"] = (s.inning_topbot == "Top").to_numpy()
    s = s.drop(columns=["description", "inning_topbot"])
    s["events"] = s.events.where(s.events.notna() & (s.events != ""), None)
    return _tidy(s)


def load_raw(folder, require_done=True):
    """Raw live feeds -> the same frame (raw_feed.py does the parsing; checked against Savant in test_raw_feed.py)."""
    s = RF.load_raw_folder(folder, require_done=require_done)
    s["swing"] = swing_from_call(s.call).astype("float32")
    return _tidy(s.drop(columns=["call", "venue", "p_throws"]).rename(columns={"date": "game_date"}))


def _tidy(s):
    # game_date (YYYY-MM-DD) orders a batter's games for the describe-only previous-game read; nothing else uses it
    s["game_date"] = pd.to_datetime(s.game_date).dt.strftime("%Y-%m-%d")
    for c in s.columns:
        if s[c].dtype == "float64": s[c] = s[c].astype("float32")
    for c in ("stand", "pitch_type"): s[c] = s[c].astype("category")
    s["grp"] = pd.Series(s.pitch_type.astype(object)).map(GROUP).astype("category").to_numpy()
    return s.sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)


def load_season(season, raw_dir=None, dev_cols=False):
    """One season. 2023-2025 read Savant; 2026 (or any season given `raw_dir`) reads raw live feeds."""
    if raw_dir or season > 2025: return load_raw(raw_dir or RAW.format(season))
    return load_savant(season, dev_cols)


# ---------------------------------------------------------------- the outcome
def league_swing_residual(d, extra=()):
    """Swing minus the league swing rate for that pitch class, balls, strikes and Statcast zone, this season only.
    NaN where class or zone is unknown. `extra` adds keys (development controls only)."""
    keys = ["grp", "balls", "strikes", "zone"] + list(extra)
    ok = d.grp.notna() & d.zone.notna() & d.swing.notna()
    for k in extra: ok &= d[k].notna()
    m = d[ok].groupby(keys, observed=True).swing.transform("mean")
    r = pd.Series(np.nan, index=d.index, dtype="float32"); r[ok] = (d.swing[ok] - m).astype("float32")
    return r


# ---------------------------------------------------------------- the lottery
def spray(e):
    """0 pull, 1 centre, 2 opposite field, -1 unknown (reuse: C04.spray_bin)."""
    return C04.spray_bin(e.hc_x.to_numpy(float), e.hc_y.to_numpy(float), e.stand.astype(str).to_numpy())


def candidate_events(d):
    """PA-ending fly balls in the lottery window: exit speed >= 95, angle 20-40, distance 350-425, ending in a home
    run, a fly out or a sacrifice fly. Returns the event rows with `hr` (1 home run, 0 out) and `spray`."""
    last = d.events.notna()
    e = d[last & d.events.isin(EVENTS) & (d.launch_speed >= EV_MIN) & d.launch_angle.between(LA_LO, LA_HI)
          & d.hit_distance_sc.between(D_LO, D_HI)].copy()
    e["hr"] = (e.events == "home_run").astype(int)
    e["spray"] = spray(e)
    return e


def cell_id(e, season, with_spray=True):
    """Cell = season x distance (8-ft steps) x angle (7-degree steps) [x spray]. The author's cells drop spray."""
    c = (str(season) + "|" + (e.hit_distance_sc // D_STEP).astype(int).astype(str) + "|"
         + (e.launch_angle // LA_STEP).astype(int).astype(str))
    return c + "|" + e.spray.astype(str) if with_spray else c


def overlap_weights(e, cell):
    """Keep cells with a home-run share of 15-85% and >= 20 balls; weight home runs by 1-p, outs by p (p = the cell's
    home-run share). Returns (kept mask, weights)."""
    g = pd.DataFrame({"c": cell.to_numpy(), "hr": e.hr.to_numpy()}).groupby("c").hr.agg(["mean", "size"])
    ok = g[(g["mean"] >= SHARE_LO) & (g["mean"] <= SHARE_HI) & (g["size"] >= MIN_CELL)]
    keep = cell.isin(ok.index).to_numpy()
    p = cell.map(ok["mean"]).to_numpy(float)
    return keep, np.where(e.hr.to_numpy() == 1, 1 - p, p)


def lottery(d, season, with_spray=True):
    """Matched lottery events of one season: candidate events with known spray (when matching on it), in kept cells,
    with `cell` and weight `w`."""
    e = candidate_events(d)
    if with_spray: e = e[e.spray >= 0].copy()
    e["cell"] = cell_id(e, season, with_spray)
    keep, w = overlap_weights(e, e.cell)
    e["w"] = w
    return e[keep].copy()


# ---------------------------------------------------------------- trips
def pa_table(d):
    """One row per plate appearance: the batter's previous and next PA (at_bat_number) in the same game."""
    pa = d.groupby(["game_pk", "at_bat_number"], sort=True).agg(batter=("batter", "first"), top=("top", "first"),
                                                                 pitcher=("pitcher", "first")).reset_index()
    g = pa.groupby(["game_pk", "batter"]).at_bat_number
    pa["nx_ab"] = g.shift(-1); pa["pv_ab"] = g.shift(1)
    return pa


def trip_means(d, col, mask=None):
    """Per PA (game_pk, at_bat_number): mean of `col` over pitches thrown before two strikes, and their count."""
    m = (d.strikes < 2) & d[col].notna()
    if mask is not None: m &= mask
    s = d[m].groupby(["game_pk", "at_bat_number"])[col].agg(["mean", "size"])
    return s


def attach_trip(e, pa, tm, name, which="nx_ab"):
    """Add e[name] = trip mean of the batter's next (or previous) PA, and e[name + '_n'] = its pitch count."""
    x = e[["game_pk", "at_bat_number"]].merge(pa[["game_pk", "at_bat_number", which]], on=["game_pk", "at_bat_number"], how="left")
    k = pd.MultiIndex.from_arrays([x.game_pk.to_numpy(), x[which].fillna(-1).astype(int).to_numpy()])
    e[name] = tm["mean"].reindex(k).to_numpy(float)
    e[name + "_n"] = tm["size"].reindex(k).fillna(0).to_numpy(float)
    return e


def build_season(d, season, with_spray=True):
    """The primary data of one season: matched events with `nx` (next-trip outcome) and `pv` (previous-trip placebo)."""
    d["r"] = league_swing_residual(d)
    e = lottery(d, season, with_spray)
    pa = pa_table(d); tm = trip_means(d, "r")
    e = attach_trip(e, pa, tm, "nx", "nx_ab"); e = attach_trip(e, pa, tm, "pv", "pv_ab")
    e["season"] = season
    return d, e, pa


# ---------------------------------------------------------------- the estimate and its interval
def estimate(e, col):
    """Weighted home-run minus out mean of `col` (events where it is known), in swing-rate points (x100)."""
    s = e[e[col].notna()]
    t, k = s[s.hr == 1], s[s.hr == 0]
    if len(t) == 0 or len(k) == 0: return np.nan
    return 100 * (np.average(t[col], weights=t.w) - np.average(k[col], weights=k.w))


def _game_sums(e, col):
    s = e[e[col].notna()]
    hr = s.hr.to_numpy() == 1; w = s.w.to_numpy(float); y = s[col].to_numpy(float)
    g = pd.DataFrame({"g": s.game_pk.to_numpy(), "a": w * y * hr, "b": w * hr, "c": w * y * ~hr, "d": w * ~hr,
                      "season": s.season.to_numpy()}).groupby(["season", "g"]).sum().reset_index()
    return g


def game_bootstrap(e, col, B=B_DRAWS, seed=SEED):
    """Bootstrap over games (resampled within each season), B draws. Returns dict with the pooled estimate, its 2.5%
    and 97.5% percentiles and SD, and the same per season, all from the same draws."""
    g = _game_sums(e, col)
    rng = np.random.default_rng(seed)
    tot = np.zeros((B, 4)); out = {}
    for season, gs in g.groupby("season"):
        A = gs[["a", "b", "c", "d"]].to_numpy()
        n = len(A)
        K = np.stack([np.bincount(rng.integers(0, n, n), minlength=n) for _ in range(B)]).astype(float)
        S = K @ A; tot += S
        bs = 100 * (S[:, 0] / S[:, 1] - S[:, 2] / S[:, 3])
        full = A.sum(0)
        out[int(season)] = dict(est=100 * (full[0] / full[1] - full[2] / full[3]), lo=float(np.nanpercentile(bs, 2.5)),
                                hi=float(np.nanpercentile(bs, 97.5)), se=float(np.nanstd(bs)))
    bs = 100 * (tot[:, 0] / tot[:, 1] - tot[:, 2] / tot[:, 3])
    full = g[["a", "b", "c", "d"]].to_numpy().sum(0)
    out["pooled"] = dict(est=100 * (full[0] / full[1] - full[2] / full[3]), lo=float(np.nanpercentile(bs, 2.5)),
                         hi=float(np.nanpercentile(bs, 97.5)), se=float(np.nanstd(bs)))
    out["n"] = int(e[col].notna().sum()); out["n_hr"] = int((e[col].notna() & (e.hr == 1)).sum())
    return out


def verdict(nx, pv):
    """The frozen pass rule. nx, pv: game_bootstrap() results for the next-trip outcome and the previous-trip placebo.
    PASS needs all of: pooled estimate <= -2.0; pooled 95% interval below zero (upper < 0); every season's estimate
    negative; pooled placebo interval covering zero."""
    seasons = [k for k in nx if isinstance(k, int)]
    parts = {"pooled <= -2.0": nx["pooled"]["est"] <= PASS_EST, "pooled interval below zero": nx["pooled"]["hi"] < 0,
             "each season negative": all(nx[s]["est"] < 0 for s in seasons),
             "placebo interval covers zero": pv["pooled"]["lo"] <= 0 <= pv["pooled"]["hi"]}
    return all(parts.values()), parts


def fmt(r, k="pooled"):
    x = r[k]
    return f"{x['est']:+.2f} [{x['lo']:+.2f}, {x['hi']:+.2f}] se {x['se']:.2f}"


# ---------------------------------------------------------------- secondary read (describe only)
def class_split(d, e, pa):
    """Next-trip residual before two strikes on the event pitch's class (same) and on the other classes (other)."""
    m = (d.strikes < 2) & d.r.notna()
    g = d[m].groupby(["game_pk", "at_bat_number", "grp"], observed=True).r.agg(["sum", "size"])
    a = d[m].groupby(["game_pk", "at_bat_number"]).r.agg(["sum", "size"])
    nx = e[["game_pk", "at_bat_number"]].merge(pa[["game_pk", "at_bat_number", "nx_ab"]], how="left").nx_ab.fillna(-1).astype(int).to_numpy()
    ks = pd.MultiIndex.from_arrays([e.game_pk.to_numpy(), nx, e.grp.astype(object).to_numpy()])
    ka = pd.MultiIndex.from_arrays([e.game_pk.to_numpy(), nx])
    S = g.reindex(ks).to_numpy(float); A = a.reindex(ka).to_numpy(float)
    S = np.nan_to_num(S); same = np.where(S[:, 1] > 0, S[:, 0] / np.maximum(S[:, 1], 1), np.nan)
    on = A[:, 1] - S[:, 1]; other = np.where(on > 0, (A[:, 0] - S[:, 0]) / np.where(on > 0, on, 1), np.nan)
    return same, other


# ---------------------------------------------------------------- describe-only baselines added after the CLEAN build review
# (verify/R04/ATTACK.md section 2 and improvement 1; same definitions as verify/R04/attack.py). Not in the pass rule.
def earlier_trips_mean(d, e, pa):
    """Per event: the hitter's swing residual over every pitch before two strikes in ALL his earlier plate appearances
    tonight, pooled by pitch (NaN for a first-trip event). A steadier same-night baseline than the single previous trip."""
    tm = trip_means(d, "r"); tm = tm.assign(sum=tm["mean"] * tm["size"])
    p2 = pa.merge(tm[["sum", "size"]].reset_index(), on=["game_pk", "at_bat_number"], how="left").fillna({"sum": 0, "size": 0})
    p2 = p2.sort_values(["game_pk", "at_bat_number"])
    g = p2.groupby(["game_pk", "batter"])
    p2["cs"] = g["sum"].cumsum() - p2["sum"]; p2["cn"] = g["size"].cumsum() - p2["size"]
    x = e[["game_pk", "at_bat_number"]].merge(p2[["game_pk", "at_bat_number", "cs", "cn"]], how="left", on=["game_pk", "at_bat_number"])
    return np.where(x.cn > 0, x.cs / x.cn.where(x.cn > 0), np.nan)


def previous_game_mean(d, e):
    """Per event: the hitter's swing residual over every pitch before two strikes in his previous game this season
    (games ordered by date, then game_pk for doubleheaders). A placebo set before tonight."""
    m = (d.strikes < 2) & d.r.notna()
    gt = d[m].groupby(["game_pk", "batter"]).r.agg(["sum", "size"]).reset_index()
    gt = gt.merge(d.drop_duplicates("game_pk")[["game_pk", "game_date"]], on="game_pk").sort_values(["batter", "game_date", "game_pk"])
    gb = gt.groupby("batter")
    gt["prev_g"] = gb["sum"].shift(1) / gb["size"].shift(1)
    y = e[["game_pk", "batter"]].merge(gt[["game_pk", "batter", "prev_g"]], how="left", on=["game_pk", "batter"])
    return y.prev_g.to_numpy(float)


# ---------------------------------------------------------------- development-only controls (not in the judge)
def fine_location_residual(d):
    """Swing minus the league rate by class, count and a location grid (0.25 ft across, a fifth of the zone height up
    and down). From screen attack.py (r_fine)."""
    xb = np.clip((d.plate_x / 0.25).round(), -8, 8)
    zb = np.clip((((d.plate_z - d.sz_bot) / (d.sz_top - d.sz_bot)) / 0.2).round(), -5, 10)
    dd = pd.DataFrame({"grp": d.grp, "balls": d.balls, "strikes": d.strikes, "zone": xb * 100 + zb, "swing": d.swing})
    return league_swing_residual(dd)


def leave_game_out_mean(d, key, col, min_n=30):
    """Mean of `col` within `key` over the other games of the season (NaN under min_n pitches). From screen attack.py."""
    g = d.groupby(key, observed=True)[col]; s = g.transform("sum"); n = g.transform("count")
    gg = d.groupby(key + ["game_pk"], observed=True)[col]; s2 = gg.transform("sum"); n2 = gg.transform("count")
    return ((s - s2) / (n - n2)).where(n - n2 >= min_n)


def tendency_adjusted_residual(d):
    """r minus the batter's and the pitcher's leave-this-game-out mean residual for that class (screen r_adj). A control,
    not a forecast, so it may use the rest of the season."""
    return (d.r - leave_game_out_mean(d, ["batter", "grp"], "r").fillna(0)
            - leave_game_out_mean(d, ["pitcher", "grp"], "r").fillna(0))


def expectedness(d, min_n=15):
    """Per pitch: this pitcher's leave-this-game-out share of this pitch's class in this count to this batter side
    (screen attack2.py). Returns (share, residual with the share's decile added to the league keys)."""
    cnt = d.balls.astype(int) * 10 + d.strikes.astype(int)
    keys = [d.pitcher, d.stand, cnt]
    n = d.grp.groupby(keys, observed=True).transform("size"); n2 = d.grp.groupby(keys + [d.game_pk], observed=True).transform("size")
    p = pd.Series(np.nan, index=d.index)
    for c in ("FB", "BR", "OS"):
        x = (d.grp == c).astype(float)
        s = x.groupby(keys, observed=True).transform("sum"); s2 = x.groupby(keys + [d.game_pk], observed=True).transform("sum")
        p = p.where(d.grp != c, ((s - s2) / (n - n2)).where(n - n2 >= min_n))
    dec = pd.qcut(p, 10, labels=False, duplicates="drop")
    dd = pd.DataFrame({"grp": d.grp, "balls": d.balls, "strikes": d.strikes, "zone": d.zone, "swing": d.swing, "dec": dec})
    return p, league_swing_residual(dd, extra=("dec",))


def teammate_trip_means(d, pa, col="r"):
    """Per event PA: the batting team's other hitters' mean `col` before two strikes (a) over the whole game (the night
    placebo) and (b) over the PAs between the event and the hitter's next PA (the same stretch of game)."""
    m = (d.strikes < 2) & d[col].notna()
    x = d[m].groupby(["game_pk", "at_bat_number"])[col].agg(["sum", "size"]).reset_index()
    x = x.merge(pa[["game_pk", "at_bat_number", "batter", "top"]], on=["game_pk", "at_bat_number"])
    team = x.groupby(["game_pk", "top"])[["sum", "size"]].sum()
    own = x.groupby(["game_pk", "top", "batter"])[["sum", "size"]].sum()
    x = x.sort_values(["game_pk", "top", "at_bat_number"]).reset_index(drop=True)
    x[["cs", "cn"]] = x.groupby(["game_pk", "top"])[["sum", "size"]].cumsum().to_numpy()
    return team, own, x


def add_teammates(e, d, pa):
    """e['tm_game'] (night placebo) and e['tm_between'] (teammates between the event and the next trip)."""
    team, own, x = teammate_trip_means(d, pa)
    k = pd.MultiIndex.from_arrays([e.game_pk, e.top, e.batter])
    kt = pd.MultiIndex.from_arrays([e.game_pk, e.top])
    T = team.reindex(kt).to_numpy(float); O = own.reindex(k).fillna(0).to_numpy(float)
    e["tm_game"] = np.where(T[:, 1] - O[:, 1] > 0, (T[:, 0] - O[:, 0]) / np.maximum(T[:, 1] - O[:, 1], 1), np.nan)
    # between: team cumulative sums at the last PA before the next trip minus at the event PA (no own PA lies between)
    nx = e.merge(pa[["game_pk", "at_bat_number", "nx_ab"]], on=["game_pk", "at_bat_number"], how="left").nx_ab.to_numpy()
    xs = x[["game_pk", "top", "at_bat_number", "cs", "cn"]].rename(columns={"at_bat_number": "ab"}).astype({"ab": float}).sort_values("ab")

    def cum_at(ab):
        q = pd.DataFrame({"game_pk": e.game_pk.to_numpy(), "top": e.top.to_numpy(), "ab": ab, "i": np.arange(len(e))}).sort_values("ab")
        mm = pd.merge_asof(q, xs, on="ab", by=["game_pk", "top"], direction="backward").sort_values("i")
        return mm.cs.fillna(0).to_numpy(float), mm.cn.fillna(0).to_numpy(float)
    cs_hi, cn_hi = cum_at(np.nan_to_num(nx, nan=-1) - 0.5)
    cs_lo, cn_lo = cum_at(e.at_bat_number.to_numpy(float) + 0.5)
    n = cn_hi - cn_lo
    e["tm_between"] = np.where(np.isfinite(nx) & (n > 0), (cs_hi - cs_lo) / np.where(n > 0, n, 1), np.nan)
    return e


def weighted_cell_regression(e, y, covs):
    """Within-cell (cell fixed effects) weighted least squares of y on hr and covariates; returns the hr coefficient
    x100. From screen attack3.py (wls_hr)."""
    s = e[e[y].notna()].copy()
    for c in covs: s[c] = s[c].astype(float).fillna(s[c].astype(float).mean())
    X = pd.get_dummies(s.cell, drop_first=False).astype(float); X["hr"] = s.hr
    for c in covs: X[c] = s[c]
    w = np.sqrt(s.w.to_numpy())
    b = np.linalg.lstsq(X.to_numpy() * w[:, None], s[y].to_numpy(float) * w, rcond=None)[0]
    return 100 * b[list(X.columns).index("hr")]
