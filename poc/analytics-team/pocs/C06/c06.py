"""C06: a pitch type a hitter has not seen in his earlier plate appearances tonight -> more whiffs per swing.

Shared module. One function per calculation; develop.py and judge.py both call these, so the judge
runs exactly the code that development ran. Run nothing here directly.

Reuse (lab one-implementation rule):
- pitches.load (via its cached output in $LAB): the unified pitch table (same columns for Savant 2023-25 and the 2026
  Stats API extract; `cls` comes from Savant `description` via SAV_CLS, or the API `call` via API_CLS).
- pitches.GROUP: the 3-group map (FB / BR / OS) for variant "grp".
- harness.cluster_boot: the game-cluster bootstrap.
- harness.prior_cum is NOT used for norms: the C23 norm rule needs a 30-game half-life fade, which it
  lacks. ew_prior below is the faded, earlier-days-only version (same-day rows never count).

Unit of analysis ("the primary sample"):
  a swing, in the batter's 2nd or 3rd plate appearance against this pitcher tonight, that is the
  first pitch of its type inside the current plate appearance, of a type the pitcher threw at least
  15% of the time to this batter's side on EARLIER days (faded, this season plus last).
  Treated: the batter saw 0 pitches of that type in his earlier plate appearances tonight.
  Control: he saw 3 or more. Doses 1-2 are left out of the primary test.
"""
import os, sys

os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "poc", "analytics", "lib"))
import harness, pitches  # noqa: E402

COLS = ["season", "date", "game_pk", "at_bat", "pitch_n", "batter", "pitcher", "stand", "balls", "strikes",
        "ptype", "grp", "cls", "speed", "px", "pz", "sz_top", "sz_bot", "dre"]
# Variant (b): finer types. Sliders/sweepers/slurves merge, curves/knuckle-curves/slow curves merge.
FINE = {"FF": "FF", "SI": "SI", "FC": "FC", "SL": "SL", "ST": "SL", "SV": "SL", "CU": "CU", "KC": "CU", "CS": "CU",
        "CH": "CH", "FS": "FS"}
TYPES = {"grp": ["BR", "FB", "OS"], "fine": ["CH", "CU", "FC", "FF", "FS", "SI", "SL"]}
# Frozen league constants (pooled Statcast 2023-2025 swings; shrinkage targets only).
LEAGUE_WHIFF = {"grp": {"BR": 0.3271, "FB": 0.1997, "OS": 0.3162},
                "fine": {"CH": 0.3096, "CU": 0.3171, "FC": 0.2334, "FF": 0.2192, "FS": 0.3447, "SI": 0.1399, "SL": 0.3304}}
LEAGUE_ALL, LEAGUE_PPA = 0.2546, 3.895
HL_GAMES = 30.0          # C23 norm rule: rates fade with a ~30-game half-life, this season plus last
USE_MIN, USE_MIN_N = 0.15, 100.0   # earlier-days usage >= 15%, on >= 100 faded earlier pitches to that side
K_BWHIFF, K_PPA, K_PWSF, K_BWSF, K_CNT = 200.0, 50.0, 10.0, 5.0, 30.0   # shrinkage prior sizes
SWING = ("whiff", "foul", "inplay")


# ----------------------------------------------------------------------------------------------- data
LAB = os.environ.get("LAB", "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/")


def load_season(season):
    """One season of the unified pitch table (built by pitches.load), only the columns C06 needs.

    Reads $LAB/unified_<season>.parquet in place, read-only. No rebuild fallback: a missing file is an
    error, so the judge never silently rebuilds its data.
    """
    f = os.path.join(LAB, f"unified_{season}.parquet")
    if not os.path.exists(f): raise FileNotFoundError(f)
    d = pd.read_parquet(f, columns=COLS)
    for c in ("speed", "px", "pz", "sz_top", "sz_bot", "dre"): d[c] = d[c].astype("float32")
    return d


def cls_from_desc(desc):
    """Swing class from a Stats API pitch description string (fallback when `call` is unmapped)."""
    t = str(desc).strip().lower()
    if not t or t == "nan" or t == "none": return np.nan
    if t.startswith("in play"): return "inplay"
    if "bunt foul tip" in t: return "foul"
    if "swinging" in t or "foul tip" in t or "missed bunt" in t: return "whiff"
    if "foul" in t: return "foul"
    if "hit by pitch" in t: return "hbp"
    if "called strike" in t or "automatic strike" in t: return "called"
    if "ball" in t or "pitchout" in t: return "ball"
    return np.nan


def cls_from_call_desc(call, desc):
    """Stats API swing class: `call` through pitches.API_CLS, else the description string."""
    c = pd.Series(call, dtype=object).map(pitches.API_CLS)
    miss = c.isna().to_numpy()
    if miss.any(): c[miss] = [cls_from_desc(x) for x in np.asarray(desc, dtype=object)[miss]]
    return c.to_numpy(dtype=object)


def statsapi_dir(season):
    return os.environ.get("C06_STATSAPI_DIR", os.path.join(LAB, f"statsapi_1_{season}"))


def apply_statsapi_cls(d, season):
    """For a season fetched from the Stats API (2026), rebuild `cls` from the raw `call` and `desc`
    columns and merge it on (game_pk, at_bat, pitch_n). No-op when no raw extract exists (2023-2025:
    `cls` already comes from Savant `description` via pitches.SAV_CLS). Prints how many rows changed."""
    import glob
    fs = sorted(glob.glob(os.path.join(statsapi_dir(season), "*.parquet")))
    if not fs: return d
    keys = ["game_pk", "at_bat", "pitch_n"]
    r = pd.concat([pd.read_parquet(f, columns=keys + ["call", "desc"]) for f in fs], ignore_index=True)
    r = r[r.pitch_n > 0].drop_duplicates(keys)
    r["cls_api"] = cls_from_call_desc(r["call"].to_numpy(), r["desc"].to_numpy())
    m = d[keys].merge(r[keys + ["cls_api"]], on=keys, how="left")["cls_api"].to_numpy()
    new = np.where(pd.notna(m), m, d.cls.to_numpy(dtype=object))
    changed = int((pd.Series(new).fillna("-").to_numpy() != d.cls.fillna("-").to_numpy()).sum())
    print(f"[cls] {season}: rebuilt from Stats API call/desc for {int(pd.notna(m).sum())} of {len(d)} rows; {changed} differ from the cache")
    d["cls"] = new
    return d


def load(season):
    """Target season plus the season before (for faded earlier-days norms), if that file exists.

    2023 has no Statcast 2022 here, so 2023 norms start cold (pitchers need 100 earlier pitches first).
    """
    parts = []
    prev = os.path.join(LAB, f"unified_{season - 1}.parquet")
    if season - 1 >= 2023 and os.path.exists(prev): parts.append(load_season(season - 1))
    parts.append(apply_statsapi_cls(load_season(season), season))
    d = pd.concat(parts, ignore_index=True)
    d = d.sort_values(["date", "game_pk", "at_bat", "pitch_n"], kind="stable").reset_index(drop=True)
    d["target"] = d.season.eq(season)
    return d


def add_type(d, variant):
    """Pitch type for the variant ('grp': 3 groups, 'fine': 7 types); `ti` is its index, -1 if untyped."""
    typ = d.grp if variant == "grp" else d.ptype.map(FINE)
    types = TYPES[variant]
    d["ti"] = pd.Categorical(typ, categories=types).codes.astype(np.int8)
    return types


def add_keys(d):
    """Game keys: pitcher's pitch count before this pitch, trip (PA number vs this pitcher), swing, whiff, count."""
    d["bpg"] = d.groupby(["game_pk", "pitcher", "batter"], sort=False).ngroup().to_numpy()
    d["pa"] = d.groupby(["game_pk", "pitcher", "batter", "at_bat"], sort=False).ngroup().to_numpy()
    d["pg"] = d.groupby(["game_pk", "pitcher"], sort=False).ngroup().to_numpy()
    d["pc"] = d.groupby("pg", sort=False).cumcount().astype("float32")
    d["trip"] = d.groupby("bpg", sort=False).at_bat.rank(method="dense").astype(np.int16)
    d["swing"] = d.cls.isin(SWING)
    d["whiff"] = d.cls.eq("whiff").astype("float32")
    d["cnt"] = (d.balls.clip(0, 3) * 3 + d.strikes.clip(0, 2)).astype(np.int8)
    d["side"] = d.stand.eq("L").astype(np.int8)


def _onehot(ti, T):
    m = np.zeros((len(ti), T), np.float32); ok = ti >= 0; m[np.nonzero(ok)[0], ti[ok]] = 1.0
    return m


def _gcum_excl(X, gid):
    """Exclusive running sum of rows of X within groups `gid` (rows already in time order)."""
    return pd.DataFrame(X).groupby(gid, sort=False).cumsum().to_numpy(np.float32) - X


def _pick(M, ti):
    out = np.full(len(ti), np.nan, np.float32); ok = ti >= 0
    out[ok] = M[np.nonzero(ok)[0], ti[ok]]
    return out


# ------------------------------------------------------------------------------------------- exposure
def exposure(d, T):
    """Per pitch and per type: pitches of that type this pitcher threw this batter tonight, split into
    earlier plate appearances (P) and earlier in the current plate appearance (A). Shape (n, T).

    This is the screen's dose definition (C06 required change 2); C07 should import it unchanged.
    """
    I = _onehot(d.ti.to_numpy(), T)
    in_pa = _gcum_excl(I, d.pa.to_numpy())
    all_ = _gcum_excl(I, d.bpg.to_numpy())
    return all_ - in_pa, in_pa


# ------------------------------------------------------------------------------- earlier-days norms
def ew_prior(day_player, X, hl=HL_GAMES):
    """Faded sums over a player's EARLIER game-days. Rows are player-days sorted by (player, date).

    The most recent earlier day has weight 1, the one before 0.5**(1/hl), and so on (half-life `hl`
    of the player's own game-days). Today's row never counts itself.
    """
    lam = 0.5 ** (1.0 / hl)
    k = pd.Series(day_player).groupby(day_player, sort=False).cumcount().to_numpy(float)
    C = X * (lam ** (-k))[:, None]
    excl = pd.DataFrame(C).groupby(day_player, sort=False).cumsum().to_numpy() - C
    return excl * (lam ** (k - 1))[:, None]


def _day_index(d, who):
    """Row -> player-day index (player-days sorted by player then date) and the player of each day."""
    key = d[[who, "date"]].drop_duplicates().sort_values([who, "date"]).reset_index(drop=True)
    idx = pd.MultiIndex.from_frame(key).get_indexer(pd.MultiIndex.from_frame(d[[who, "date"]]))
    return idx, key[who].to_numpy()


def pitcher_usage(d, T):
    """Earlier-days faded usage of each type by this pitcher against this batter's side.

    Returns U (n, T) share by side, N (n,) faded earlier pitches to that side, and Ucnt (n, T) the
    share in this pitch's count (shrunk to U with K_CNT pitches). Ucnt is the pitcher's pre-game
    plan: it is fixed before tonight's first pitch.
    """
    idx, who = _day_index(d, "pitcher"); nd = len(who)
    side, cnt, ti = d.side.to_numpy(int), d.cnt.to_numpy(int), d.ti.to_numpy(int)
    ok = ti >= 0
    # side x type counts and side x count x type counts per pitcher-day
    a = np.bincount(idx[ok] * (2 * T) + side[ok] * T + ti[ok], minlength=nd * 2 * T).reshape(nd, 2 * T)
    b = np.bincount(idx[ok] * (24 * T) + (side[ok] * 12 + cnt[ok]) * T + ti[ok], minlength=nd * 24 * T).reshape(nd, 24 * T)
    A = ew_prior(who, a.astype(float)).reshape(nd, 2, T)
    B = ew_prior(who, b.astype(float)).reshape(nd, 2, 12, T)
    As, Bs = A[idx, side], B[idx, side, cnt]                    # (n, T)
    N = As.sum(1); Nc = Bs.sum(1)
    U = np.where(N[:, None] > 0, As / np.maximum(N, 1e-9)[:, None], 0.0)
    Ucnt = (Bs + K_CNT * U) / (Nc + K_CNT)[:, None]
    return U.astype(np.float32), N.astype(np.float32), Ucnt.astype(np.float32)


def batter_norms(d, T, variant):
    """Batter's earlier-days faded whiff per swing against each type (shrunk to league with K_BWHIFF
    swings) and pitches per plate appearance (shrunk with K_PPA PAs). Screen required change 5."""
    idx, who = _day_index(d, "batter"); nd = len(who)
    ti, sw, wh = d.ti.to_numpy(int), d.swing.to_numpy(), d.whiff.to_numpy() > 0
    ok = (ti >= 0) & sw
    S = np.bincount(idx[ok] * T + ti[ok], minlength=nd * T).reshape(nd, T)
    W = np.bincount(idx[ok & wh] * T + ti[ok & wh], minlength=nd * T).reshape(nd, T)
    first = ~d.duplicated(["game_pk", "at_bat"]).to_numpy()
    PP = np.column_stack([np.bincount(idx, minlength=nd), np.bincount(idx[first], minlength=nd)]).astype(float)
    E = ew_prior(who, np.hstack([S, W, PP]).astype(float))
    lg = np.array([LEAGUE_WHIFF[variant][t] for t in TYPES[variant]])
    rate = (E[:, T:2 * T] + K_BWHIFF * lg) / (E[:, :T] + K_BWHIFF)
    ppa = (E[:, 2 * T] + K_PPA * LEAGUE_PPA) / (E[:, 2 * T + 1] + K_PPA)
    return _pick(rate[idx].astype(np.float32), d.ti.to_numpy()), ppa[idx].astype(np.float32)


# ---------------------------------------------------------------------------- tonight (adaptivity)
def tonight_controls(d, T, variant):
    """In-game controls, all from pitches BEFORE this one tonight.

    share_today: his share of this type to all batters so far (his mix today, screen change 5).
    p_wsf: his whiff per swing on this type so far tonight, all batters, shrunk to league with K_PWSF
           swings. The NOTES adaptivity trap: pitchers lean on what has been getting whiffs.
    b_wsf: this batter's whiff per swing against this pitcher in earlier PAs, any type, shrunk with
           K_BWSF swings: a hitter who looks lost tonight may be the one shown a new pitch.
    n_prior, s2_prior, b3_prior: pitches he saw in earlier PAs, and the share at 2 strikes / 3 balls
           (count-path controls for the plan instrument).

    p_wsf and b_wsf count only DONOR swings: swings that can never be analysis units (not the first of
    their type inside a PA in trips 2-3). Built from the units' own outcomes, a whiff-so-far control is
    mechanically anti-correlated with the outcome once cell means are removed (Nickell bias: the first
    development run gave a coefficient near -4.5, which is impossible as a real effect).
    """
    ti = d.ti.to_numpy(); pg, bpg, pa = d.pg.to_numpy(), d.bpg.to_numpy(), d.pa.to_numpy()
    I = _onehot(ti, T)
    donor = ~(d.trip.isin([2, 3]) & d.dose_inpa.eq(0)).to_numpy()
    sw = (d.swing.to_numpy() & donor).astype(np.float32)[:, None]; wh = d.whiff.to_numpy(np.float32)[:, None] * sw
    seen_g = _pick(_gcum_excl(I, pg), ti)
    out = pd.DataFrame(index=d.index)
    out["share_today"] = np.where(d.pc > 0, seen_g / np.maximum(d.pc.to_numpy(), 1), 0.0).astype(np.float32)
    cs = _gcum_excl(np.hstack([I * sw, I * wh]), pg)
    lg = np.array([LEAGUE_WHIFF[variant][t] for t in TYPES[variant]], np.float32)
    lgi = np.where(ti >= 0, lg[np.clip(ti, 0, T - 1)], np.nan)
    out["p_wsf"] = (_pick(cs[:, T:], ti) + K_PWSF * lgi) / (_pick(cs[:, :T], ti) + K_PWSF)
    one = np.ones((len(d), 1), np.float32)
    s2 = (d.strikes.to_numpy() >= 2).astype(np.float32)[:, None]; b3 = (d.balls.to_numpy() >= 3).astype(np.float32)[:, None]
    Z = np.hstack([sw, wh, one, s2, b3])
    pr = _gcum_excl(Z, bpg) - _gcum_excl(Z, pa)                # earlier plate appearances only
    out["b_wsf"] = (pr[:, 1] + K_BWSF * LEAGUE_ALL) / (pr[:, 0] + K_BWSF)
    out["n_prior"] = pr[:, 2]
    out["s2_prior"] = pr[:, 3] / np.maximum(pr[:, 2], 1); out["b3_prior"] = pr[:, 4] / np.maximum(pr[:, 2], 1)
    return out


def plan_instrument(d, Ucnt):
    """Plan probability that he saw NO pitch of this type in his earlier PAs tonight.

    Product over his earlier-PA pitches of (1 - pre-game usage of the type in that pitch's count).
    It uses only the pitcher's pre-game tendencies and the counts the earlier PAs passed through, never
    what tonight's pitcher actually chose, so it is set before the pitch in question is chosen.
    """
    L = np.log1p(-np.clip(Ucnt, 0, 0.97))
    Lp = _gcum_excl(L, d.bpg.to_numpy()) - _gcum_excl(L, d.pa.to_numpy())
    return np.exp(_pick(Lp, d.ti.to_numpy()))


def neighbour_dose(d, T):
    """Neighbour placebo exposure: pitches of this type that the hitter this pitcher faced just before
    this one (order of first appearance tonight, i.e. one lineup spot earlier) saw in HIS trips before
    the current trip. It shares the pitcher's choices and the night, not this hitter's eyes
    (NOTES: negative controls must share the confounding). NaN for the first hitter faced.
    Same idea as round2/learning p6_final.py, rebuilt so a neighbour who saw the type only in an
    earlier trip is not counted as zero.
    """
    bpg, trip, ti = d.bpg.to_numpy(), d.trip.to_numpy(int), d.ti.to_numpy(int)
    nb, K = bpg.max() + 1, trip.max() + 1
    ok = ti >= 0
    C = np.bincount((bpg[ok] * K + trip[ok]) * T + ti[ok], minlength=nb * K * T).reshape(nb, K, T).cumsum(1)
    f = pd.DataFrame({"bpg": bpg, "pg": d.pg.to_numpy(), "ab": d.at_bat.to_numpy()}).groupby("bpg").agg(pg=("pg", "first"), ab=("ab", "min"))
    f = f.sort_values(["pg", "ab"])
    prev = pd.Series(f.index.to_numpy()).groupby(f.pg.to_numpy()).shift(1)
    nbmap = np.full(nb, -1); nbmap[f.index.to_numpy()] = prev.fillna(-1).astype(int).to_numpy()
    nbb = nbmap[bpg]; out = np.full(len(d), np.nan, np.float32); v = (nbb >= 0) & ok
    out[v] = C[nbb[v], trip[v] - 1, ti[v]]
    return out


def in_box(px, pz):
    """Fixed box, no listed zone and no umpire: |x| < 0.83 ft and 1.6 < height < 3.4 ft (round2 learning lens)."""
    return (np.abs(px) < 0.83) & (pz > 1.6) & (pz < 3.4)


PLATE_FRONT_Y = 17.0 / 12.0     # Savant plate_x / plate_z plane: the front of home plate, 17 inches from the tip


def plate_crossing(x0, y0, z0, vx0, vy0, vz0, ax, ay, az, y=PLATE_FRONT_Y):
    """Where the 9-number constant-acceleration pitch path crosses the plane y (feet): (x, z).

    Solves y0 + vy0 t + ay t^2 / 2 = y for the first crossing (vy0 < 0, the ball travels toward y = 0),
    then evaluates x(t) and z(t). Used to put 2026 locations back on the development plane.
    """
    x0, y0, z0, vx0, vy0, vz0, ax, ay, az = (np.asarray(v, float) for v in (x0, y0, z0, vx0, vy0, vz0, ax, ay, az))
    disc = vy0 ** 2 - 2.0 * ay * (y0 - y)
    t = (-vy0 - np.sqrt(np.where(disc >= 0, disc, np.nan))) / ay
    return x0 + vx0 * t + 0.5 * ax * t * t, z0 + vz0 * t + 0.5 * az * t * t


def raw_feed_pitches(path):
    """Pitch rows from one raw Stats API game feed (.json.gz): keys as the 2026 extract builds them
    (game_pk, at_bat = atBatIndex, pitch_n = position among pitch events), the path rebuilt at the
    front of the plate (px_front, pz_front), and the feed's own pX / pZ for comparison."""
    import gzip, json
    with (gzip.open(path, "rt") if str(path).endswith(".gz") else open(path)) as fh: g = json.load(fh)
    pk = g.get("gamePk"); rows = []
    for play in g.get("liveData", {}).get("plays", {}).get("allPlays", []):
        ab = play.get("atBatIndex", play.get("about", {}).get("atBatIndex"))
        for i, e in enumerate([e for e in play.get("playEvents", []) if e.get("isPitch")]):
            c = e.get("pitchData", {}).get("coordinates", {})
            rows.append((pk, ab, i + 1, *(c.get(k, np.nan) for k in ("x0", "y0", "z0", "vX0", "vY0", "vZ0", "aX", "aY", "aZ", "pX", "pZ"))))
    r = pd.DataFrame(rows, columns=["game_pk", "at_bat", "pitch_n", "x0", "y0", "z0", "vx0", "vy0", "vz0", "ax", "ay", "az", "pX", "pZ"])
    r = r.apply(pd.to_numeric, errors="coerce")
    r["px_front"], r["pz_front"] = plate_crossing(*(r[k] for k in ("x0", "y0", "z0", "vx0", "vy0", "vz0", "ax", "ay", "az")))
    return r[["game_pk", "at_bat", "pitch_n", "px_front", "pz_front", "pX", "pZ"]]


def raw_dir(season):
    return os.environ.get("C06_RAW_DIR", os.path.join(LAB, f"statsapi_raw_1_{season}"))


def set_box(d):
    """Fixed-box indicator and distance from the box middle, from d.px / d.pz."""
    has_loc = d.px.notna() & d.pz.notna()
    d["box"] = pd.Series(in_box(d.px, d.pz), index=d.index).astype("float32").where(has_loc)
    d["edge"] = np.maximum(d.px.abs() / 0.83, (d.pz - 2.5).abs() / 0.9).astype("float32")
    return d


def use_raw_plate(d, season):
    """Co-primary B's location source. If the raw feed folder for `season` is complete (a DONE file),
    replace px / pz with each pitch's path rebuilt at the front of the plate (the 2023-25 Savant
    plane) and recompute the box. Otherwise keep the extract's px / pz. Returns (d, source label)."""
    import glob
    folder = raw_dir(season)
    if not os.path.exists(os.path.join(folder, "DONE")):
        return d, f"extract px/pz (no complete raw folder at {folder})"
    fs = sorted(glob.glob(os.path.join(folder, "*.json.gz")))
    r = pd.concat([raw_feed_pitches(f) for f in fs], ignore_index=True).drop_duplicates(["game_pk", "at_bat", "pitch_n"])
    keys = ["game_pk", "at_bat", "pitch_n"]
    m = d[keys].merge(r[keys + ["px_front", "pz_front"]], on=keys, how="left")
    d["px"], d["pz"] = m.px_front.to_numpy(np.float32), m.pz_front.to_numpy(np.float32)
    set_box(d)
    return d, f"rebuilt at the front of the plate from raw paths ({len(fs)} feeds; {int(m.px_front.notna().sum())} of {len(d)} pitches matched)"


# ------------------------------------------------------------------------------------------- build
def build(season, variant):
    """Every per-pitch feature C06 uses, for the target season's rows (with last season as history)."""
    d = load(season)
    types = add_type(d, variant); T = len(types)
    add_keys(d)
    P, A = exposure(d, T)
    ti = d.ti.to_numpy()
    d["dose_prior"] = _pick(P, ti); d["dose_inpa"] = _pick(A, ti)
    d["other_prior"] = P.sum(1) - np.nan_to_num(d.dose_prior.to_numpy())
    U, N, Ucnt = pitcher_usage(d, T)
    d["use"] = _pick(U, ti); d["use_n"] = N
    qual = (U >= USE_MIN) & (N[:, None] >= USE_MIN_N)
    # other-type placebo (binary): some OTHER qualifying type never shown vs all other qualifying types shown 3+
    oth = qual.copy(); oth[np.nonzero(ti >= 0)[0], ti[ti >= 0]] = False
    d["oth_unseen"] = (oth & (P == 0)).any(1)
    d["oth_any"] = oth.any(1)
    d["oth_all3"] = ~(oth & (P < 3)).any(1)
    d["b_whiff"], d["b_ppa"] = batter_norms(d, T, variant)
    tc = tonight_controls(d, T, variant)
    for c in tc: d[c] = tc[c].to_numpy(np.float32)
    d["z_plan"] = plan_instrument(d, Ucnt)
    d["nb_dose"] = neighbour_dose(d, T)
    del P, A, U, Ucnt, tc
    # speed relative to this pitcher's mean for this exact pitch type tonight (negative-control outcome)
    d["speed_rel"] = d.speed - d.groupby(["pg", "ptype"], sort=False).speed.transform("mean")
    set_box(d)
    d["swing_f"] = d.swing.astype("float32")
    d["contact_f"] = d.cls.isin(["foul", "inplay"]).astype("float32")
    d = d[d.target].reset_index(drop=True)
    d["trip3"] = d.trip.eq(3).astype(np.float32)
    d["l_dose"] = np.log1p(d.dose_prior).astype(np.float32); d["l_other"] = np.log1p(d.other_prior).astype(np.float32)
    d["l_nprior"] = np.log1p(d.n_prior).astype(np.float32)
    d["nb_first"] = d.nb_dose.eq(0).astype(np.float32).where(d.nb_dose.notna())
    return d


def base_mask(d):
    """Trips 2-3, typed, earlier-days usage >= 15% (on >= 100 faded pitches), first of its type in this PA."""
    return (d.trip.isin([2, 3]) & (d.ti >= 0) & (d.use >= USE_MIN) & (d.use_n >= USE_MIN_N)
            & d.dose_inpa.eq(0) & d.cls.notna()).to_numpy()


def primary_units(d, swings=True):
    """Primary sample with `treat` = never shown this type in earlier PAs (1) vs shown 3+ times (0)."""
    m = base_mask(d) & (d.dose_prior.eq(0) | d.dose_prior.ge(3)).to_numpy()
    if swings: m &= d.swing.to_numpy()
    s = d[m].copy(); s["treat"] = s.dose_prior.eq(0).astype(np.float32)
    return s


# Frozen model (decided before any 2023-2025 run of this module). Cell = pitcher-game x type x side x count.
CELL = ["pg", "ti", "side", "cnt"]
SCREEN_X = ["pc", "b_whiff", "b_ppa", "share_today"]                 # the screen's covariates, exactly
PRIMARY_X = SCREEN_X + ["p_wsf", "b_wsf", "trip3"]                   # + adaptivity controls + trip


# --------------------------------------------------------------------------------------- estimator
def fe_fit(s, y, exog, cell=CELL, endog=None, instr=None, B=1000, seed=6):
    """Linear model with fixed effects for `cell`, game-cluster bootstrap (harness.cluster_boot).

    OLS when `endog` is None: regressors are `exog`. Otherwise 2SLS: `endog` instrumented by `instr`,
    `exog` included in both stages. Cells sit inside one game, so resampling whole games keeps every
    cell intact and the once-demeaned per-game sums give the exact bootstrap fit.
    Returns {name: (est, lo, hi, se)}, plus "_n", "_games", "_draws" (B x k) and "_names".
    """
    xs = ([endog] if endog else []) + list(exog)
    ws = ([instr] if endog else []) + list(exog)
    cols = list(dict.fromkeys([y] + xs + ws))
    s = s.dropna(subset=cols)
    c = s.groupby(cell, sort=False, observed=True).ngroup().to_numpy()
    V = s[cols].to_numpy(float)
    V = V - pd.DataFrame(V).groupby(c).transform("mean").to_numpy()
    pos = {k: i for i, k in enumerate(cols)}
    Y = V[:, pos[y]]; X = V[:, [pos[k] for k in xs]]; W = V[:, [pos[k] for k in ws]]
    k = X.shape[1]
    g = pd.factorize(s.game_pk.to_numpy())[0]; ng = g.max() + 1
    WX = np.einsum("ni,nj->nij", W, X).reshape(len(s), k * k)
    G = np.zeros((ng, k * k + k))
    np.add.at(G, g, np.hstack([WX, W * Y[:, None]]))

    def est(rows):
        S = G[rows].sum(0); M = S[:k * k].reshape(k, k)
        return np.linalg.lstsq(M, S[k * k:], rcond=None)[0]
    b = est(np.arange(ng))
    draws = harness.cluster_boot(np.arange(ng), est, n=B, seed=seed)
    lo, hi = np.percentile(draws, [2.5, 97.5], axis=0); se = draws.std(0)
    out = {name: (b[i], lo[i], hi[i], se[i]) for i, name in enumerate(xs)}
    out.update({"_n": len(s), "_games": int(ng), "_draws": draws, "_names": xs})
    return out


def fmt(r, name, scale=100.0, unit="pts"):
    e, lo, hi, se = r[name]
    return f"{name}: {e * scale:+.2f} {unit} [{lo * scale:+.2f}, {hi * scale:+.2f}] (se {se * scale:.2f})"


# ------------------------------------------------------------------------------- the frozen reads
PASS_MIN = 0.020          # treated minus control whiff per swing, at least +2.0 points (screen change 8)
IV_X = PRIMARY_X + ["l_nprior", "s2_prior", "b3_prior"]


def all_dose_swings(d):
    """Base sample, swings, every earlier dose (0, 1, 2, 3+), with `first` = never shown it tonight."""
    a = d[base_mask(d) & d.swing.to_numpy()].copy()
    a["first"] = a.dose_prior.eq(0).astype(np.float32)
    return a


def other_type_placebo_units(d):
    """Placebo P2: control units only (shown this type 3+ times). `oth_treat` = some OTHER qualifying
    type was never shown to him tonight (1) vs every other qualifying type shown 3+ times (0)."""
    m = base_mask(d) & d.swing.to_numpy() & d.dose_prior.ge(3).to_numpy() & d.oth_any.to_numpy()
    m &= (d.oth_unseen | d.oth_all3).to_numpy()
    c = d[m].copy(); c["oth_treat"] = c.oth_unseen.astype(np.float32)
    return c


def analyze(d, B=1000, seed=6, full=True, box_valid=True):
    """Every frozen read on one season's built frame. Primary + P1 always; the rest when `full`.

    Co-primaries (see verdict): A = whiff per swing ("primary"), B = fixed-box swing rate on a first
    look ("s3_box_swing"; named S3 in development). Gating placebos: P1, and the neighbour terms
    ("p3_nb" for A, "p3b_box_nb" for B). Secondary reads (not gating): S1 plan-instrument 2SLS, S2
    continuous dose slope. Reported, not gating: P2 (uninformative: about +-13 points wide), speed vs
    his own tonight, share of pitches in the box, A's per-pitch decomposition (whiff per pitch,
    contact per pitch, whiff per swing inside the box) and B's other-type term.
    Descriptive only: the screen's exact covariates, run value (when `dre` exists).
    When `box_valid` is False (B's location gates failed) no fit that needs location is run, so an
    empty or unlocated frame cannot crash the judge.
    """
    R = {}
    s = primary_units(d)
    R["n_treated"], R["n_control"] = int(s.treat.sum()), int((1 - s.treat).sum())
    R["primary"] = fe_fit(s, "whiff", ["treat"] + PRIMARY_X, B=B, seed=seed)
    R["p1"] = fe_fit(s, "whiff", ["treat"] + PRIMARY_X + ["l_other"], B=B, seed=seed)
    R["raw"] = (float(s.loc[s.treat == 1, "whiff"].mean()), float(s.loc[s.treat == 0, "whiff"].mean()))
    if not full: return R
    R["screen"] = fe_fit(s, "whiff", ["treat"] + SCREEN_X, B=B, seed=seed)
    R["p3_nb"] = fe_fit(s, "whiff", ["treat", "nb_first"] + PRIMARY_X, B=B, seed=seed)
    a = all_dose_swings(d)
    R["iv_first"] = fe_fit(a, "first", ["z_plan"] + IV_X, B=B, seed=seed)
    R["iv"] = fe_fit(a, "whiff", IV_X, endog="first", instr="z_plan", B=B, seed=seed)
    R["iv_reduced"] = fe_fit(a, "whiff", ["z_plan"] + IV_X, B=B, seed=seed)
    R["iv_ols"] = fe_fit(a, "whiff", ["first"] + IV_X, B=B, seed=seed)
    R["cont"] = fe_fit(a, "whiff", ["l_dose", "l_other"] + PRIMARY_X, B=B, seed=seed)
    c = other_type_placebo_units(d)
    R["p2"] = fe_fit(c, "whiff", ["oth_treat"] + PRIMARY_X, B=B, seed=seed)
    R["p2_n"] = (int(c.oth_treat.sum()), int((1 - c.oth_treat).sum()))
    t = primary_units(d, swings=False)
    R["nc_speed"] = fe_fit(t, "speed_rel", ["treat"] + PRIMARY_X, B=B, seed=seed)
    # A's decomposition per PITCH (descriptive, pre-registered, not gating): build adversary F2
    R["per_pitch_whiff"] = fe_fit(t, "whiff", ["treat"] + PRIMARY_X, B=B, seed=seed)
    R["per_pitch_contact"] = fe_fit(t, "contact_f", ["treat"] + PRIMARY_X, B=B, seed=seed)
    R["per_pitch_swing"] = fe_fit(t, "swing_f", ["treat"] + PRIMARY_X, B=B, seed=seed)
    if t.dre.notna().mean() > 0.5:
        R["dre"] = fe_fit(t, "dre", ["treat"] + PRIMARY_X, B=B, seed=seed)
    if not box_valid: return R
    R["nc_box"] = fe_fit(t, "box", ["treat"] + PRIMARY_X, B=B, seed=seed)
    bx = t[t.box.eq(1)]
    R["box_n"] = (int(bx.treat.sum()), int((1 - bx.treat).sum()))
    R["s3_box_swing"] = fe_fit(bx, "swing_f", ["treat", "edge"] + PRIMARY_X, B=B, seed=seed)
    R["p3b_box_nb"] = fe_fit(bx, "swing_f", ["treat", "nb_first", "edge"] + PRIMARY_X, B=B, seed=seed)
    R["b_other"] = fe_fit(bx, "swing_f", ["treat", "edge"] + PRIMARY_X + ["l_other"], B=B, seed=seed)
    R["inbox_whiff_per_swing"] = fe_fit(s[s.box.eq(1)], "whiff", ["treat"] + PRIMARY_X, B=B, seed=seed)
    return R


ALPHA = 0.05            # familywise, over the two co-primaries (lead decision, 4 Dec 2026)
S3_MARK = -0.040        # co-primary B: fixed-box swing rate, first look minus 3+ looks, at most -4.0 points


def _pct_interval(fit, name, level):
    """Percentile interval of one coefficient's game-bootstrap draws at `level` (e.g. 0.975)."""
    dr = fit["_draws"][:, fit["_names"].index(name)]; a = (1 - level) / 2
    return float(np.quantile(dr, a)), float(np.quantile(dr, 1 - a))


def neighbour_ok(own, nb):
    """Neighbour gate: fails only if the neighbour term has the SAME sign as the hitter's own effect
    (both from the model holding both) AND at least half its size. Opposite sign is reported, not failed."""
    return not (np.sign(nb) == np.sign(own) and abs(nb) >= 0.5 * abs(own))


def verdict(R, box_valid=True):
    """The frozen pass rule: two co-primaries under Holm at familywise ALPHA.

    A = whiff per swing (R["primary"]): estimate >= +0.020, Holm interval lower bound > 0, P1 ok, neighbour ok.
    B = fixed-box swing rate (R["s3_box_swing"]): estimate <= -0.040, Holm interval upper bound < 0, neighbour ok.
    Holm step-down: the co-primary with the larger |estimate / se| is tested on a 97.5% bootstrap
    interval; only if that interval excludes zero is the other tested on a 95% interval (else 97.5%,
    and it cannot be rejected). Each co-primary gets its own PASS or FAIL.
    If B is INVALID (box_valid=False: its location gates failed), its numbers play no part: A is tested
    alone on its 97.5% interval (the conservative level), and B's pass is None.
    """
    oe, olo, ohi, _ = R["p1"]["l_other"]; te = R["p1"]["treat"][0]
    p1_ok = (olo <= 0 <= ohi) or (abs(oe) < 0.5 * te)

    def judge_a(a, level, rejected):
        a.update(est=R["primary"]["treat"][0], p1_ok=p1_ok, p1_other=oe, p1_lo=olo, p1_hi=ohi, p1_treat=te,
                 nb=R["p3_nb"]["nb_first"][0], nb_own=R["p3_nb"]["treat"][0])
        a["nb_ok"] = neighbour_ok(a["nb_own"], a["nb"])
        a["pass"] = bool(a["est"] >= PASS_MIN and rejected and a["lo"] > 0 and p1_ok and a["nb_ok"])
        return a

    if not box_valid:          # B INVALID: A alone at 97.5%; B's fit is never read
        lo, hi = _pct_interval(R["primary"], "treat", 1 - ALPHA / 2)
        a = judge_a({"level": 1 - ALPHA / 2, "lo": lo, "hi": hi, "rejected": lo > 0 or hi < 0, "order": 1}, 1 - ALPHA / 2, lo > 0 or hi < 0)
        return {"A_whiff": a, "B_box": {"pass": None, "level": None, "order": 2, "est": np.nan, "lo": np.nan, "hi": np.nan,
                                         "rejected": False, "nb": np.nan, "nb_own": np.nan, "nb_ok": None}}
    fits = {"A_whiff": R["primary"], "B_box": R["s3_box_swing"]}
    z = {k: abs(f["treat"][0] / f["treat"][3]) for k, f in fits.items()}
    first, second = sorted(z, key=z.get, reverse=True)
    out = {}
    lo, hi = _pct_interval(fits[first], "treat", 1 - ALPHA / 2)
    rej1 = lo > 0 or hi < 0
    out[first] = {"level": 1 - ALPHA / 2, "lo": lo, "hi": hi, "rejected": rej1, "order": 1}
    lvl2 = 1 - ALPHA if rej1 else 1 - ALPHA / 2
    lo2, hi2 = _pct_interval(fits[second], "treat", lvl2)
    out[second] = {"level": lvl2, "lo": lo2, "hi": hi2, "rejected": rej1 and (lo2 > 0 or hi2 < 0), "order": 2}
    a, b = out["A_whiff"], out["B_box"]
    judge_a(a, a["level"], a["rejected"])
    b.update(est=fits["B_box"]["treat"][0], nb=R["p3b_box_nb"]["nb_first"][0], nb_own=R["p3b_box_nb"]["treat"][0])
    b["nb_ok"] = neighbour_ok(b["nb_own"], b["nb"])
    b["pass"] = bool(b["est"] <= S3_MARK and b["rejected"] and b["hi"] < 0 and b["nb_ok"])
    return out
