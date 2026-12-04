"""C04 "Running from a pitch": the retreat after a home run, one function per calculation.

The claim (re-scoped by the screen, poc/analytics-team/screen/C04.md): after a pitch is hit for a home run,
the pitcher throws that pitch group less over his next 15 pitches than after an equally hard-hit out.

Every season goes through the same functions. The only source branch is `load_season`, which turns either
Baseball Savant's pitch export (2023-2025) or the 2026 Stats API extract (lib/fetch_statsapi_season.py) into
one tidy per-pitch frame with the same columns, so the judge runs exactly the code development ran.

Reused from the lab (one implementation each):
- `poc/analytics/lib/pitches.py`: GROUP (pitch groups), SAV_CLS and API_CLS (pitch result classes).
- `poc/analytics/lib/harness.py`: `prior_cum` (earlier-days-only league shares).
New here, because nothing in the lab does it: the decayed pitcher norm, the PA-start base-out state rebuilt
from the Stats API's post-play runners, the window sums, and the cell-reweighted regression.

Run nothing from this file directly; `dev.py`, `freeze.py` and `judge.py` call it. One core, under 2 GB.
"""
import glob, os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "poc", "analytics", "lib"))
from pitches import GROUP, SAV_CLS, API_CLS  # noqa: E402  (reuse: the lab's pitch groups and result classes)
from harness import prior_cum  # noqa: E402  (reuse: earlier-days-only sums)

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = os.path.join(HERE, "frozen")
SAVANT = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
STATSAPI = "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/statsapi_1_{}/"

# ---- frozen constants (the contract; PREREG.md quotes these) ----
WINDOW = 15            # pitches after the trigger (and before it, for the pre-trigger covariate)
EV_MIN = 100.0         # trigger exit speed, mph
LA_LO, LA_HI = 15, 45  # trigger launch angle, degrees, inclusive
OUTS = {"field_out", "sac_fly", "double_play", "sac_fly_double_play", "triple_play", "force_out",
        "grounded_into_double_play"}  # the loud-out placebo arm (same codes in Savant `events` and Stats API `eventType`)
HALF_LIFE_DAYS = 32.0  # pitcher norm fades with a half-life of about 30 team games (NOTES.md default own-norm rule)
K_PITCHER = 50.0       # pitcher norm shrunk to the league share for that count and side with 50 pitches
K_BASEOUT = 200.0      # league base-out shift shrunk to zero with 200 pitches per count x outs x base cell
HR_RATE_TRIM = (0.10, 0.90)  # no-spray primary keeps only cells with pooled 2023-2024 HR rate strictly inside (build adversary fix 1)
TYPE_VOID = 0.02       # judge is VOID if more than 2% of non-automatic pitches have a type outside GROUP
TYPE_CHECK = {}        # filled by load_season: the pitch-type coverage of the last season loaded
GROUPS = ("FB", "BR", "OS")
GI = {g: i for i, g in enumerate(GROUPS)}
EVC = {"single", "double", "triple", "home_run", "walk", "intent_walk", "hit_by_pitch", "strikeout",
       "field_out", "force_out", "grounded_into_double_play", "double_play", "sac_fly", "sac_bunt", "field_error",
       "fielders_choice", "fielders_choice_out"}  # result classes the frozen pitch run-value table keeps apart


# ---------------------------------------------------------------- loading
def _savant(season):
    """Savant export -> tidy per-pitch frame. PA-start outs and bases come from the PA's first pitch row."""
    cols = ["game_type", "game_date", "game_pk", "at_bat_number", "pitch_number", "pitcher", "stand", "balls", "strikes",
            "pitch_type", "description", "events", "launch_speed", "launch_angle", "outs_when_up", "on_1b", "on_2b",
            "on_3b", "inning", "inning_topbot", "home_team", "post_bat_score", "post_fld_score", "hc_x", "hc_y",
            "delta_run_exp"]
    s = pd.read_parquet(os.path.join(SAVANT, f"{season}.parquet"), columns=cols)
    s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
    ev = s.events.where(s.events.notna() & (s.events != ""), None)
    d = pd.DataFrame({
        "season": season, "date": pd.to_datetime(s.game_date).dt.strftime("%Y%m%d").astype(int).to_numpy(),
        "game_pk": s.game_pk.to_numpy(), "at_bat": s.at_bat_number.to_numpy(), "pitch_n": s.pitch_number.to_numpy(),
        "pitcher": s.pitcher.to_numpy(), "stand": s.stand.to_numpy(), "balls": s.balls.to_numpy(),
        "strikes": s.strikes.to_numpy(), "ptype": s.pitch_type.to_numpy(), "cls": s.description.map(SAV_CLS).to_numpy(),
        "ls": s.launch_speed.to_numpy(float), "la": s.launch_angle.to_numpy(float), "event": ev.to_numpy(),
        "last": ev.notna().to_numpy(), "venue": s.home_team.astype(str).to_numpy(), "inning": s.inning.to_numpy(),
        "top": (s.inning_topbot == "Top").to_numpy(), "hc_x": s.hc_x.to_numpy(float), "hc_y": s.hc_y.to_numpy(float),
        "dre": s.delta_run_exp.to_numpy(float),
        "auto": s.description.astype(str).str.startswith("automatic").to_numpy()})
    base = (s.on_1b.notna() * 1 + s.on_2b.notna() * 2 + s.on_3b.notna() * 4).to_numpy()
    pa = s.groupby(["game_pk", "at_bat_number"], sort=False)
    d["outs_start"] = pa.outs_when_up.transform("first").to_numpy()
    d["base_start"] = pd.Series(base).groupby([s.game_pk, s.at_bat_number], sort=False).transform("first").to_numpy()
    # the pitching side's lead after the play ends (play-level, from Savant's post-play score)
    d["margin_after"] = (pa.post_fld_score.transform("last") - pa.post_bat_score.transform("last")).to_numpy()
    return d


def _statsapi(season, folder=None):
    """2026 Stats API extract -> the same tidy frame.

    The extract stores, per play, the eventType (`event`, repeated on every pitch row), the post-play runners
    (`on1`..`on3`), outs after the play (`outs_end`) and RBI. So:
    - outs and bases at the start of a plate appearance = the previous play's `outs_end` and post-play runners in
      the same half-inning (0 and empty at its start; a runner on second at the start of an extra half-inning);
    - the score margin after a play = cumulative RBI by team (unearned and non-RBI runs are missed; see PREREG).
    Rows with pitch_n 0 (plays without pitches) are used for the state chain, then dropped.
    """
    cols = ["game_pk", "game_date", "venue", "at_bat", "inning", "top", "pitcher", "stand", "event", "rbi", "on1", "on2",
            "on3", "outs_end", "pitch_n", "last", "balls", "strikes", "pitch_type", "call", "ls", "la"]
    fs = sorted(glob.glob(os.path.join(folder or STATSAPI.format(season), "*.parquet")))
    if not fs: raise FileNotFoundError(f"no Stats API extract for {season}")
    s = pd.concat([pd.read_parquet(f).reindex(columns=cols) for f in fs], ignore_index=True)
    s = s.sort_values(["game_pk", "at_bat", "pitch_n"]).reset_index(drop=True)
    s["last"] = s["last"].astype(bool)
    pl = s[s["last"]].drop_duplicates(["game_pk", "at_bat"], keep="last").copy()
    pl["top"] = pl.top.astype(bool)
    half = [pl.game_pk, pl.inning, pl.top]
    pl["base_post"] = pl.on1.notna() * 1 + pl.on2.notna() * 2 + pl.on3.notna() * 4
    pl["outs_start"] = pl.groupby(half).outs_end.shift(1).fillna(0).astype(int)
    first_base = np.where(pl.inning >= 10, 2, 0)
    pl["base_start"] = pl.groupby(half).base_post.shift(1).fillna(pd.Series(first_base, index=pl.index)).astype(int)
    r = pl.rbi.fillna(0).astype(float)
    away = (r * pl.top).groupby(pl.game_pk).cumsum(); home = (r * ~pl.top).groupby(pl.game_pk).cumsum()
    pl["margin_after"] = np.where(pl.top, home - away, away - home)
    s = s.merge(pl[["game_pk", "at_bat", "outs_start", "base_start", "margin_after"]], on=["game_pk", "at_bat"], how="left")
    s = s[s.pitch_n > 0].reset_index(drop=True)
    ev = s.event.where(s["last"], None)
    return pd.DataFrame({
        "season": season, "date": s.game_date.str.replace("-", "").astype(int).to_numpy(), "game_pk": s.game_pk.to_numpy(),
        "at_bat": s.at_bat.to_numpy(), "pitch_n": s.pitch_n.to_numpy(), "pitcher": s.pitcher.to_numpy(),
        "stand": s.stand.to_numpy(), "balls": s.balls.to_numpy(), "strikes": s.strikes.to_numpy(),
        "ptype": s.pitch_type.to_numpy(), "cls": s.call.map(API_CLS).to_numpy(), "ls": s.ls.to_numpy(float),
        "la": s.la.to_numpy(float), "event": ev.to_numpy(), "last": s["last"].to_numpy(),
        "venue": s.venue.astype(str).to_numpy(), "inning": s.inning.to_numpy(), "top": s.top.astype(bool).to_numpy(),
        "hc_x": np.nan, "hc_y": np.nan, "dre": np.nan, "outs_start": s.outs_start.to_numpy(),
        "base_start": s.base_start.to_numpy(), "margin_after": s.margin_after.to_numpy(float),
        "auto": s.call.isin(["V", "A"]).to_numpy()})


def load_season(season, statsapi_dir=None):
    """One tidy per-pitch frame for a regular season, grouped pitch types only (FB, BR, OS; pitchouts etc. dropped).

    2023-2025 read the Savant export; 2026 reads the Stats API extract. Same columns either way; `hc_x`, `hc_y`
    and `dre` are NaN for 2026 (not in the extract). `statsapi_dir` forces the Stats API branch on a folder in
    the extract's format (the dry run uses a development season rebuilt in that format by emulate_statsapi.py)."""
    d = _statsapi(season, statsapi_dir) if (statsapi_dir or season > 2025) else _savant(season)
    d["grp"] = pd.Series(d.ptype).map(GROUP).to_numpy()
    thrown = ~d["auto"].to_numpy()
    outside = thrown & pd.isna(d.grp).to_numpy()
    codes = pd.Series(d.ptype.to_numpy()[outside]).fillna("(none)").astype(str).value_counts().head(5)
    TYPE_CHECK.clear(); TYPE_CHECK.update(share=float(outside.sum() / max(thrown.sum(), 1)), top=codes.to_dict())
    d = d[pd.notna(d.grp) & pd.notna(d.balls) & pd.notna(d.strikes)].reset_index(drop=True)
    d["balls"] = d.balls.astype(int); d["strikes"] = d.strikes.astype(int)
    for g in GROUPS: d["is_" + g] = (d.grp == g).astype(float)
    return d


def season_day(dates):
    """Days since the first date in `dates` (YYYYMMDD ints)."""
    dt = pd.to_datetime(pd.Series(dates).astype(str), format="%Y%m%d")
    return (dt - dt.min()).dt.days.to_numpy()


# ---------------------------------------------------------------- the usage norm (earlier days only)
def _decayed_prior(df, keys, vals, t, half_life):
    """For each row: sum of each `vals` column, and the row count, over rows of the same `keys` group on EARLIER
    days, each day weighted 2^(-(t_now - t_then)/half_life). Same-day rows never count."""
    g = df[keys].copy(); g["_t"] = t; g["_n"] = 1.0
    for v in vals: g[v] = df[v].to_numpy(float)
    day = g.groupby(keys + ["_t"], sort=True, observed=True)[vals + ["_n"]].sum().reset_index()
    up = np.exp2(day._t.to_numpy(float) / half_life); down = np.exp2(-day._t.to_numpy(float) / half_life)
    out = day[keys + ["_t"]].copy()
    for v in vals + ["_n"]:
        x = day[v].to_numpy() * up
        cs = pd.Series(x).groupby([day[k] for k in keys], sort=False, observed=True).cumsum().to_numpy()
        out[v] = (cs - x) * down
    m = g[keys + ["_t"]].merge(out, on=keys + ["_t"], how="left")
    return {v: m[v].to_numpy() for v in vals + ["_n"]}


def usage_norm(cur, prev=None):
    """Expected share of each pitch group for every pitch of `cur`, from earlier days only.

    pitcher part: his share of g in this count (balls, strikes) and batter side, over earlier days of this season
    and last season (`prev`), fading with a 32-day half-life (last season's final day sits one day before this
    season's first), shrunk to the league share for that count and side with K_PITCHER pitches;
    base-out part: the league share of g by count, outs and bases at the start of the PA, minus its share by count
    (earlier days, shrunk to zero with K_BASEOUT). Returns an (n, 3) array in GROUPS order."""
    t_cur = season_day(cur.date)
    frames, ts = [cur], [t_cur]
    if prev is not None and len(prev):
        t_prev = season_day(prev.date); frames.insert(0, prev); ts.insert(0, t_prev - t_prev.max() - 1)
    keep = ["date", "pitcher", "balls", "strikes", "stand", "outs_start", "base_start"] + ["is_" + g for g in GROUPS]
    c = pd.concat([f[keep] for f in frames], ignore_index=True); t = np.concatenate(ts)
    n_cur = len(cur); sl = slice(len(c) - n_cur, len(c))
    isv = ["is_" + g for g in GROUPS]
    pit = _decayed_prior(c, ["pitcher", "balls", "strikes", "stand"], isv, t, HALF_LIFE_DAYS)
    out = np.zeros((n_cur, 3))
    for j, g in enumerate(GROUPS):
        v = "is_" + g
        ls_, ln = prior_cum(c, ["balls", "strikes", "stand"], v)
        lg_side = np.where(ln > 0, ls_ / np.maximum(ln, 1), np.nan)
        fill = c.groupby(["balls", "strikes", "stand"])[v].transform("mean").to_numpy()  # first day of the data only
        lg_side = np.where(np.isnan(lg_side), fill, lg_side)
        bs, bn = prior_cum(c, ["balls", "strikes"], v)
        lg_cnt = np.where(bn > 0, bs / np.maximum(bn, 1), np.nan)
        lg_cnt = np.where(np.isnan(lg_cnt), c.groupby(["balls", "strikes"])[v].transform("mean").to_numpy(), lg_cnt)
        os_, on = prior_cum(c, ["balls", "strikes", "outs_start", "base_start"], v)
        shift = (os_ + K_BASEOUT * lg_cnt) / (on + K_BASEOUT) - lg_cnt
        norm = (pit[v] + K_PITCHER * lg_side) / (pit["_n"] + K_PITCHER)
        out[:, j] = (norm + shift)[sl]
    return out


# ---------------------------------------------------------------- triggers and windows
def spray_bin(hc_x, hc_y, stand):
    """0 pull, 1 centre, 2 opposite field, from Savant hit coordinates (NaN coordinates -> -1).
    Spray angle = atan2(hc_x - 125.42, 198.27 - hc_y); pull is below -15 degrees for a right-handed batter,
    above +15 for a left-handed one; centre is within 15 degrees."""
    ang = np.degrees(np.arctan2(hc_x - 125.42, 198.27 - hc_y))
    pull = np.where(stand == "R", ang < -15, ang > 15)
    b = np.where(pull, 0, np.where(np.abs(ang) <= 15, 1, 2))
    return np.where(np.isnan(ang), -1, b)


def find_triggers(d):
    """Row indices of trigger pitches in `d`: the last pitch of a PA, exit speed >= 100, launch angle 15-45,
    a home run (hr=1) or a batted-ball out (hr=0), with 0 or 1 out at the start of the PA."""
    ev = pd.Series(d.event)
    m = (d["last"].to_numpy() & (d.ls.to_numpy() >= EV_MIN) & (d.la.to_numpy() >= LA_LO) & (d.la.to_numpy() <= LA_HI)
         & ev.isin(OUTS | {"home_run"}).to_numpy() & (d.outs_start.to_numpy() <= 1))
    idx = np.flatnonzero(m)
    t = pd.DataFrame({"i": idx, "hr": (ev.to_numpy()[idx] == "home_run").astype(int)})
    t["lsb"] = (d.ls.to_numpy()[idx] // 2).astype(int); t["lab"] = (d.la.to_numpy()[idx] // 3).astype(int)
    t["sbin"] = spray_bin(d.hc_x.to_numpy()[idx], d.hc_y.to_numpy()[idx], d.stand.to_numpy()[idx])
    for c in ("season", "game_pk", "pitcher", "venue", "grp", "margin_after", "at_bat", "top", "base_start"):
        t[c] = d[c].to_numpy()[idx]
    t["g"] = t.grp.map(GI).astype(int)
    return t


def _cs(x):
    return np.concatenate([[0.0], np.cumsum(x)])


def window_stats(d, norm, trig, rv=None):
    """For each trigger: the pitcher's next WINDOW grouped pitches in the same game, and the WINDOW before the
    trigger's plate appearance (same pitcher, same game), plus the other team's next WINDOW pitches.

    Adds: n_post, post_dev (mean of [pitch is group g] minus its norm, over the post window), n_pre, pre_dev,
    n_gpost and rv_g (mean frozen run value of the group-g pitches in the post window), rv_all, pc (his pitch count
    through the trigger), wh_g (group g swings and whiffs before the trigger PA), n_opp and opp_dev (the opposing
    team's next WINDOW pitches, their usage of group g against their own norm), n_full (post window reached 15)."""
    o = np.lexsort((d.pitch_n.to_numpy(), d.at_bat.to_numpy(), d.pitcher.to_numpy(), d.game_pk.to_numpy()))
    rank = np.empty(len(d), int); rank[o] = np.arange(len(d))
    gp = d.game_pk.to_numpy()[o]; pit = d.pitcher.to_numpy()[o]; ab = d.at_bat.to_numpy()[o]
    newg = np.r_[True, (gp[1:] != gp[:-1]) | (pit[1:] != pit[:-1])]
    gid = np.cumsum(newg) - 1
    gstart = np.flatnonzero(newg); gend = np.r_[gstart[1:], len(d)]
    newpa = np.r_[True, (gid[1:] != gid[:-1]) | (ab[1:] != ab[:-1])]
    pa_first = np.maximum.accumulate(np.where(newpa, np.arange(len(d)), 0))
    isg = np.stack([d["is_" + g].to_numpy()[o] for g in GROUPS])
    dev = isg - norm[o].T
    cls = pd.Series(d.cls.to_numpy()[o])
    swing = cls.isin(["whiff", "foul", "inplay"]).to_numpy(float); whiff = (cls == "whiff").to_numpy(float)
    C_dev = np.stack([_cs(x) for x in dev]); C_isg = np.stack([_cs(x) for x in isg])
    C_sw = np.stack([_cs(x * swing) for x in isg]); C_wh = np.stack([_cs(x * whiff) for x in isg])
    rvo = np.nan_to_num(rv[o]) if rv is not None else np.zeros(len(d))
    C_rvg = np.stack([_cs(x * rvo) for x in isg]); C_rv = _cs(rvo)
    k = rank[trig.i.to_numpy()]; g = trig.g.to_numpy(); gi = gid[k]
    a = k + 1; b = np.minimum(k + 1 + WINDOW, gend[gi])
    out = trig.copy()
    out["n_post"] = b - a
    out["post_dev"] = (C_dev[g, b] - C_dev[g, a]) / np.maximum(b - a, 1)
    out["n_full"] = (b - a == WINDOW).astype(int)
    out["n_gpost"] = C_isg[g, b] - C_isg[g, a]
    out["rv_g"] = (C_rvg[g, b] - C_rvg[g, a]) / np.maximum(out.n_gpost.to_numpy(), 1)
    out["rv_all"] = (C_rv[b] - C_rv[a]) / np.maximum(b - a, 1)
    kp = pa_first[k]; pa_ = np.maximum(gstart[gi], kp - WINDOW)
    out["n_pre"] = kp - pa_
    out["pre_dev"] = np.where(kp > pa_, (C_dev[g, kp] - C_dev[g, pa_]) / np.maximum(kp - pa_, 1), 0.0)
    out["pc"] = k - gstart[gi] + 1
    out["sw_g"] = C_sw[g, kp] - C_sw[g, gstart[gi]]; out["wh_g"] = C_wh[g, kp] - C_wh[g, gstart[gi]]
    # the other team's pitchers after the trigger (night, park and score shared; no home run against them)
    o2 = np.lexsort((d.pitch_n.to_numpy(), d.at_bat.to_numpy(), d.top.to_numpy(), d.game_pk.to_numpy()))
    rank2 = np.empty(len(d), int); rank2[o2] = np.arange(len(d))
    gcode = pd.factorize(d.game_pk.to_numpy(), sort=True)[0].astype(np.int64)
    key = ((gcode * 2 + d.top.to_numpy().astype(np.int64)) * 1_000_000 + d.at_bat.to_numpy().astype(np.int64) * 100
           + d.pitch_n.to_numpy().astype(np.int64))[o2]
    dev2 = isg[:, rank[o2]] - norm[o2].T  # usage deviation in the o2 order
    C_dev2 = np.stack([_cs(x) for x in dev2])
    ti = trig.i.to_numpy(); oppk = gcode[ti] * 2 + (1 - d.top.to_numpy()[ti].astype(np.int64))
    a2 = np.searchsorted(key, oppk * 1_000_000 + d.at_bat.to_numpy()[ti].astype(np.int64) * 100 + 99, side="right")
    e2 = np.searchsorted(key, (oppk + 1) * 1_000_000, side="left")
    b2 = np.minimum(a2 + WINDOW, e2)
    out["n_opp"] = np.maximum(b2 - a2, 0)
    out["opp_dev"] = np.where(b2 > a2, (C_dev2[g, np.maximum(b2, a2)] - C_dev2[g, a2]) / np.maximum(b2 - a2, 1), np.nan)
    return out


# ---------------------------------------------------------------- frozen run value per pitch
def rv_key(d):
    """The key of the frozen pitch run-value table: count, result class, and the PA's event on its last pitch."""
    ev = pd.Series(d.event).where(d["last"].to_numpy(), "none")
    ev = ev.where(ev.isin(EVC | {"none"}), "other").fillna("other")
    return pd.DataFrame({"balls": d.balls.to_numpy(), "strikes": d.strikes.to_numpy(),
                         "cls": pd.Series(d.cls.to_numpy()).fillna("na").to_numpy(), "evc": ev.to_numpy()})


def build_rv_table(frames):
    """Mean Savant delta_run_exp (batting side) per rv_key cell over development seasons: a context-neutral
    run value per pitch that 2026 can reproduce from count, call and eventType alone (2026 has no run value)."""
    rows = []
    for d in frames:
        k = rv_key(d); k["dre"] = d.dre.to_numpy(); rows.append(k[np.isfinite(k.dre)])
    k = pd.concat(rows, ignore_index=True)
    return k.groupby(["balls", "strikes", "cls", "evc"], observed=True).dre.agg(["mean", "size"]).reset_index()


def pitch_rv(d, table):
    """Frozen context-neutral run value (runs, batting side) for every pitch of `d`; NaN for unseen cells."""
    k = rv_key(d).merge(table[["balls", "strikes", "cls", "evc", "mean"]], on=["balls", "strikes", "cls", "evc"],
                        how="left")
    return k["mean"].to_numpy(float)


# ---------------------------------------------------------------- estimation
MARGIN_EDGES = [-2.5, -0.5, 0.5, 2.5]   # bins: <=-3, -2..-1, 0, 1..2, >=3 (pitching side's lead after the play)
PC_EDGES = [25, 50, 75, 100]            # his pitch count through the trigger: <25, 25-49, 50-74, 75-99, 100+


def _dummies(x, drop_first=True):
    codes, uniq = pd.factorize(pd.Series(x).astype(str), sort=True)
    M = np.zeros((len(x), len(uniq)))
    M[np.arange(len(x)), codes] = 1.0
    return M[:, 1:] if drop_first else M


def design(T, terms):
    """Design matrix for the retreat regression. Column 0 is the home-run indicator (the tested coefficient).
    terms: subset of {'pre', 'margin', 'pc', 'park', 'season'}; group fixed effects are always in (no intercept)."""
    X = [T.hr.to_numpy(float)[:, None], _dummies(T.g, drop_first=False)]
    if "pre" in terms: X += [T.pre_dev.to_numpy()[:, None], (T.n_pre.to_numpy() == 0).astype(float)[:, None]]
    if "margin" in terms: X.append(_dummies(np.digitize(T.margin_after.to_numpy(), MARGIN_EDGES)))
    if "pc" in terms: X.append(_dummies(np.digitize(T.pc.to_numpy(), PC_EDGES)))
    if "park" in terms: X.append(_dummies(T.season.astype(str) + "_" + T.venue.astype(str)))
    if "season" in terms and T.season.nunique() > 1: X.append(_dummies(T.season))
    return np.hstack(X)


def cell_ids(T, spray):
    """Matching cell of each trigger: 2 mph of exit speed x 3 degrees of launch angle (x spray bin if `spray`)."""
    k = T.lsb.astype(str) + "_" + T.lab.astype(str) + (("_" + T.sbin.astype(str)) if spray else "")
    return pd.factorize(k)[0]


def cell_weights(cell, hr, m):
    """Reweight loud outs to the home runs' cell mix, given row multiplicities m (1 = the real sample).
    HR rows weigh m; out rows weigh m * HR count / out count in their cell; cells missing an arm weigh 0."""
    nc = cell.max() + 1
    h = np.bincount(cell, m * hr, nc); o = np.bincount(cell, m * (1 - hr), nc)
    ok = (h > 0) & (o > 0)
    r = np.where(ok, h / np.where(o > 0, o, 1), 0.0)
    return np.where(hr == 1, m * ok[cell], m * r[cell])


def wls_coef0(X, y, w):
    """Coefficient 0 of weighted least squares (no library)."""
    keep = w > 0
    Xk, wk = X[keep], w[keep]
    XtW = Xk.T * wk  # normal equations: p x p, fast inside the bootstrap; lstsq tolerates an empty dummy column
    return np.linalg.lstsq(XtW @ Xk, XtW @ y[keep], rcond=None)[0][0]


def retreat_coef(T, X, m=None, size="n_post", y="post_dev"):
    """The tested estimate: the home-run coefficient (usage points, x100) of the weighted regression of the
    post-trigger usage deviation on X; weight = cell weight x pitches in the window (`size`)."""
    m = np.ones(len(T)) if m is None else m
    w = cell_weights(T._cell.to_numpy(), T.hr.to_numpy(), m) * T[size].to_numpy()
    return 100 * wls_coef0(X, T[y].to_numpy(), w)


def wdiff(T, col, size, m=None, k=100.0):
    """Weighted mean of `col`, home runs minus loud outs, loud outs reweighted to the HR cell mix, rows weighted
    by `size` (pitches behind each row's mean). Scaled by k."""
    m = np.ones(len(T)) if m is None else m
    w = cell_weights(T._cell.to_numpy(), T.hr.to_numpy(), m) * (T[size].to_numpy() if size else 1.0)
    x = T[col].to_numpy(float); hr = T.hr.to_numpy()
    ok = np.isfinite(x) & (w > 0)
    a = ok & (hr == 1); b = ok & (hr == 0)
    return k * (np.average(x[a], weights=w[a]) - np.average(x[b], weights=w[b]))


def game_boot(T, fn, B=1000, seed=4, cluster="game_pk"):
    """Cluster bootstrap (games by default; `cluster="pitcher"` for the non-gating pitcher read).
    Generator numpy.random.default_rng(seed); each draw takes rng.integers(0, n_clusters, n_clusters) clusters
    with replacement, turns them into row multiplicities with np.bincount, and calls fn(multiplicities), which
    recomputes the cell weights. Returns (estimate, 2.5th, 97.5th percentile, draws)."""
    rng = np.random.default_rng(seed)
    gcode, games = pd.factorize(T[cluster])
    est = fn(np.ones(len(T)))
    draws = np.empty(B)
    for b in range(B):
        cnt = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games)).astype(float)
        try: draws[b] = fn(cnt[gcode])
        except (ZeroDivisionError, np.linalg.LinAlgError): draws[b] = np.nan
    lo, hi = np.nanpercentile(draws, [2.5, 97.5])
    return est, lo, hi, draws


def load_cells(spray, trim):
    """Frozen matching cells. Each cell's hr_rate in frozen/ is the home-run share among ALL 0-1-out triggers
    (home runs plus loud outs, 100+ mph, 15-45 degrees, with a spray bin for the spray file) in that cell, pooled
    over 2023-2024, counted BEFORE dropping triggers with an empty window; cell = floor(exit speed / 2) x
    floor(launch angle / 3) (x spray bin). The files keep 2% < hr_rate < 98%; `trim` keeps HR_RATE_TRIM only."""
    c = pd.read_csv(os.path.join(FROZEN, "cells_spray.csv" if spray else "cells_nospray.csv"))
    if trim: c = c[(c.hr_rate > HR_RATE_TRIM[0]) & (c.hr_rate < HR_RATE_TRIM[1])]
    return c.cell.astype(str)


def kish_ess(T, size="n_post"):
    """Kish effective sample size of the loud-out arm under the real-sample weights (cell weight x size)."""
    w = cell_weights(T._cell.to_numpy(), T.hr.to_numpy(), np.ones(len(T))) * T[size].to_numpy()
    w = w[T.hr.to_numpy() == 0]
    return float(w.sum() ** 2 / (w ** 2).sum())


def drop_heaviest_outs(T, k=10, size="n_post"):
    """T without the k loud outs carrying the largest weight (cell weight x size); cell weights are recomputed
    on what remains."""
    w = cell_weights(T._cell.to_numpy(), T.hr.to_numpy(), np.ones(len(T))) * T[size].to_numpy()
    w = np.where(T.hr.to_numpy() == 0, w, -np.inf)
    drop = np.argsort(-w, kind="stable")[:k]
    S = T.drop(index=T.index[drop]).reset_index(drop=True)
    S["_cell"] = pd.factorize(S._cell)[0]
    return S


def restrict(T, spray, cells, need="n_post"):
    """Keep triggers in the frozen matching cells (and with a spray bin if `spray`) whose `need` window is
    non-empty, and attach the matching-cell id `_cell`."""
    key = T.lsb.astype(str) + "_" + T.lab.astype(str) + (("_" + T.sbin.astype(str)) if spray else "")
    ok = key.isin(set(cells)) & (T[need] > 0)
    if spray: ok &= T.sbin >= 0
    T = T[ok].reset_index(drop=True)
    T["_cell"] = cell_ids(T, spray)
    return T


def season_triggers(season, rv_table=None, with_prev=True, statsapi_dir=None):
    """Everything per season that the tests need: the trigger table with all window statistics. Last season's
    pitches (Savant, 2023 onward) feed the usage norm; for 2026 that is the 2025 Savant export."""
    d = load_season(season, statsapi_dir)
    prev = None
    if with_prev and season - 1 >= 2023 and os.path.exists(os.path.join(SAVANT, f"{season - 1}.parquet")):
        prev = load_season(season - 1)[["date", "pitcher", "balls", "strikes", "stand", "outs_start", "base_start"]
                                       + ["is_" + g for g in GROUPS]]
    norm = usage_norm(d, prev)
    del prev
    rv = pitch_rv(d, rv_table) if rv_table is not None else None
    T = window_stats(d, norm, find_triggers(d), rv)
    return T, d, norm
