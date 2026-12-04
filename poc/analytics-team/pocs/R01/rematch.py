"""R01 "The next-meeting retreat": one function per calculation.

The claim (re-scoped by the screen, poc/analytics-team/round2/screen/R01.md): when a batter hits a ball hard in the
air against a pitcher, the next time he faces that pitcher in the same game he sees less of the pitch group he hit,
compared with the batters around him, and the drop grows with how hard he hit it, even when the result (an out)
is held fixed.

Sibling of C04 ("running from a pitch", pocs/C04/). C04 asks whether the pitcher throws a group less over his next
15 pitches to anyone; R01 asks whether the retreat is aimed at the same batter's next plate appearance (the
"rematch"), measured against the batters just before and after the rematch.

Reused from C04 (pocs/C04/retreat.py, imported, one implementation each):
- `load_season`: one tidy per-pitch frame from Savant (2023-2025) or the 2026 Stats API extract, grouped pitch
  types only (FB, BR, OS, from the lab's pitches.GROUP), result class `cls`, launch speed/angle, margin after play.
- `usage_norm`: the expected share of each group per pitch from EARLIER DAYS ONLY: pitcher x count x batter side,
  this season plus last, fading with a 32-day half-life, shrunk to the league share (C23 rule), plus C04's league
  base-out shift. The judge season's own game is never in it.
- `spray_bin`, `OUTS`, `GROUPS`.
New here: the batter key, the plate-appearance table, the rematch and "others" arms, the group-standardised
contrasts with a game bootstrap, cell matching for the descriptive home-run read, and the raw-feed hit coordinates.

Run nothing from this file directly; dev.py and judge.py call it. One core, under 2 GB.
"""
import glob, gzip, hashlib, json, os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
C04_DIR = os.path.join(HERE, "..", "C04")
sys.path.insert(0, C04_DIR)
import retreat as C04  # noqa: E402  (reuse: loader, norm, spray bins, outs, pitch groups)

GROUPS = C04.GROUPS                      # ("FB", "BR", "OS")
OUTS = C04.OUTS                          # batted-ball outs, same codes in Savant `events` and Stats API `eventType`
SAVANT = C04.SAVANT
RAW = "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/statsapi_raw_1_{}/"


# ---- frozen constants (PREREG.md quotes these) ----
OTHERS = (-2, -1, 1, 2)                  # the batters around the rematch: this pitcher's PAs 2 before .. 2 after it
AIR_LA = (10.0, 45.0)                    # air outs for the dose test: 10 <= launch angle < 45
DOSE_EDGES = (80.0, 90.0, 100.0)         # exit-speed bins: <80, 80-90, 90-100, 100+ mph
LOUD_EV, LOUD_LA = 100.0, (15.0, 45.0)   # loud contact for the gradient's home-run and loud-out arms (inclusive)
WEAK_EV = 85.0                           # weak out (descriptive arm): exit speed below 85
B_DRAWS, SEED = 4000, 7                  # game bootstrap (4000: the 97.5th percentile's Monte Carlo SD is ~0.06 point, not ~0.23)
MARGIN_EDGES = [-2.5, -0.5, 0.5, 2.5]    # pitcher's lead at the rematch: <=-3, -2..-1, 0, 1..2, >=3


def file_sha256(path):
    """sha256 of a file (the judge checks C04's retreat.py is the one R01 was frozen against)."""
    h = hashlib.sha256()
    with open(path, "rb") as f: h.update(f.read())
    return h.hexdigest()


# ---------------------------------------------------------------- loading
def _batter_map(season, statsapi_dir=None):
    """(game_pk, at_bat) -> batter. Savant at_bat is at_bat_number; the Stats API extract's is atBatIndex,
    which is what C04.load_season keeps in each branch, so the join key matches within a source."""
    if statsapi_dir or season > 2025:
        folder = statsapi_dir or C04.STATSAPI.format(season)
        fs = sorted(glob.glob(os.path.join(folder, "*.parquet")))
        b = pd.concat([pd.read_parquet(f, columns=["game_pk", "at_bat", "batter"]) for f in fs], ignore_index=True)
    else:
        s = pd.read_parquet(os.path.join(SAVANT, f"{season}.parquet"), columns=["game_type", "game_pk", "at_bat_number", "batter"])
        b = s[s.game_type == "R"].drop(columns="game_type").rename(columns={"at_bat_number": "at_bat"})
    return b.dropna().drop_duplicates(["game_pk", "at_bat"]).astype({"batter": "int64"})


def load(season, statsapi_dir=None):
    """C04's tidy per-pitch frame plus the batter id."""
    d = C04.load_season(season, statsapi_dir)
    d = d.merge(_batter_map(season, statsapi_dir), on=["game_pk", "at_bat"], how="left")
    return d


NORM_COLS = ["date", "pitcher", "balls", "strikes", "stand", "outs_start", "base_start"] + ["is_" + g for g in GROUPS]


def residuals(d, prev):
    """Per pitch and group: [pitch is in group g] minus C04's earlier-days norm. (n, 3) array, GROUPS order."""
    norm = C04.usage_norm(d, prev)
    isg = np.stack([d["is_" + g].to_numpy() for g in GROUPS], axis=1)
    return (isg - norm).astype("float32")


# ---------------------------------------------------------------- plate appearances
def start_margin(d):
    """Per (game_pk, at_bat): the pitching side's lead when the PA starts (the previous play's lead after it,
    sign-flipped when the previous play was in the other half-inning; 0 for the game's first PA)."""
    p = (pd.DataFrame({"game_pk": d.game_pk.to_numpy(), "at_bat": d.at_bat.to_numpy(), "top": d.top.to_numpy(),
                       "m": d.margin_after.to_numpy(float)})
         .drop_duplicates(["game_pk", "at_bat"], keep="last").sort_values(["game_pk", "at_bat"]))
    pm = p.groupby("game_pk").m.shift(1); pt = p.groupby("game_pk").top.shift(1)
    p["margin0"] = np.where(pm.isna(), 0.0, np.where(pt == p.top, pm, -pm))
    return p[["game_pk", "at_bat", "margin0"]]


def pa_table(d, r):
    """One row per (game_pk, pitcher, at_bat): batter, pitches n, summed residuals per group s0..s2, first-pitch
    residuals f0..f2 (NaN unless pitch 1 of the PA is a grouped pitch by this pitcher), the PA's index k in the
    pitcher's game, his pitch count before it (pc0), and the margin at its start."""
    x = pd.DataFrame({"game_pk": d.game_pk.to_numpy(), "pitcher": d.pitcher.to_numpy(), "at_bat": d.at_bat.to_numpy(),
                      "pitch_n": d.pitch_n.to_numpy(), "batter": d.batter.to_numpy()})
    for j in range(3):
        x[f"s{j}"] = r[:, j]
        x[f"f{j}"] = np.where(x.pitch_n.to_numpy() == 1, r[:, j], np.nan)
    x["n"] = 1
    pa = (x.groupby(["game_pk", "pitcher", "at_bat"], sort=True)
          .agg(batter=("batter", "first"), n=("n", "sum"), s0=("s0", "sum"), s1=("s1", "sum"), s2=("s2", "sum"),
               f0=("f0", "max"), f1=("f1", "max"), f2=("f2", "max")).reset_index())
    pa["k"] = pa.groupby(["game_pk", "pitcher"]).cumcount()
    pa["pc0"] = pa.groupby(["game_pk", "pitcher"]).n.cumsum() - pa.n
    pa = pa.merge(start_margin(d), on=["game_pk", "at_bat"], how="left")
    return pa


# ---------------------------------------------------------------- triggers and arms
def triggers(d):
    """Every PA-ending pitch: who, which group it was (g = 0/1/2), result, contact and spray."""
    L = d[d["last"].to_numpy() & pd.notna(d.batter).to_numpy()]
    T = pd.DataFrame({"game_pk": L.game_pk.to_numpy(), "pitcher": L.pitcher.to_numpy(), "batter": L.batter.to_numpy(),
                      "at_bat": L.at_bat.to_numpy(), "g": L.grp.map(C04.GI).to_numpy(int), "event": L.event.to_numpy(),
                      "cls": L.cls.to_numpy(), "ls": L.ls.to_numpy(float), "la": L.la.to_numpy(float),
                      "stand": L.stand.to_numpy(), "hc_x": L.hc_x.to_numpy(float), "hc_y": L.hc_y.to_numpy(float)})
    T["sbin"] = C04.spray_bin(T.hc_x.to_numpy(), T.hc_y.to_numpy(), T.stand.to_numpy())
    T["tid"] = np.arange(len(T))
    return T


def dose_bin(ls):
    """0: <80, 1: 80-90, 2: 90-100, 3: 100+ mph (NaN speed -> -1)."""
    b = np.digitize(ls, DOSE_EDGES)
    return np.where(np.isnan(ls), -1, b)


def arm_masks(T):
    """The frozen arms. Dose arms are air outs (10 <= angle < 45) by exit-speed bin."""
    ev = pd.Series(T.event); out = ev.isin(OUTS).to_numpy(); ls, la = T.ls.to_numpy(), T.la.to_numpy()
    air = out & (la >= AIR_LA[0]) & (la < AIR_LA[1]) & np.isfinite(ls)
    loud = (ls >= LOUD_EV) & (la >= LOUD_LA[0]) & (la <= LOUD_LA[1])
    db = dose_bin(ls)
    m = {f"air out {lab}": air & (db == i) for i, lab in enumerate(("<80", "80-90", "90-100", "100+"))}
    m.update({
        "home run (loud)": loud & (ev == "home_run").to_numpy(),
        "loud out": loud & out,
        "single": (ev == "single").to_numpy(),
        "weak out": out & (ls < WEAK_EV),
        "K swinging": (ev == "strikeout").to_numpy() & (T.cls.to_numpy() == "whiff"),
        "K called": (ev == "strikeout").to_numpy() & (T.cls.to_numpy() == "called"),
        "walk": (ev == "walk").to_numpy(),
        "hit by pitch": (ev == "hit_by_pitch").to_numpy(),
    })
    return m


# ---------------------------------------------------------------- rematch and the batters around it
def _pick(a, cols, g):
    """Row-wise column cols[g] from frame a."""
    return np.take_along_axis(a[cols].to_numpy(float), g[:, None], axis=1)[:, 0]


def rematch(T, pa, later=True):
    """For each trigger, the same batter's next (later=True) or previous (later=False) PA against the same pitcher
    in the same game, and the batters around that PA. Columns:
      him  = mean residual of the trigger group over the rematch PA's pitches (pitch-weighted, whole PA);
      him1 = residual of the trigger group on the rematch's first pitch;
      oth  = pitch-weighted mean residual of the trigger group over the PAs at offsets OTHERS from the rematch;
      oth1 = mean first-pitch residual of the trigger group over those PAs;
      d = him - oth ("him minus others", whole rematch), d1 = him1 - oth1 (first pitch).
    Plus the rematch PA's k, pc0, margin0 and pitches n (for balance checks and matching)."""
    t = T[["tid", "game_pk", "pitcher", "batter", "at_bat", "g"]].rename(columns={"at_bat": "ab0"})
    m = t.merge(pa[["game_pk", "pitcher", "batter", "at_bat", "k", "n", "s0", "s1", "s2", "f0", "f1", "f2", "pc0", "margin0"]],
                on=["game_pk", "pitcher", "batter"])
    m = m[m.at_bat > m.ab0] if later else m[m.at_bat < m.ab0]
    m = m.sort_values(["tid", "at_bat"], ascending=[True, later]).drop_duplicates("tid", keep="first").reset_index(drop=True)
    return _around(m, pa)


def _around(m, pa):
    """Score the PA in each row of m (tid, game_pk, pitcher, g, k, n, s0..s2, f0..f2): him, him1, and the batters
    around it in that pitcher's game (positions OTHERS from its k; no batter is excluded by rule), oth, oth1, d, d1."""
    g = m.g.to_numpy(int)
    m["him"] = _pick(m, ["s0", "s1", "s2"], g) / m.n.to_numpy(float)
    m["him1"] = _pick(m, ["f0", "f1", "f2"], g)
    pk = pa[["game_pk", "pitcher", "k", "n", "s0", "s1", "s2", "f0", "f1", "f2"]]
    parts = []
    for off in OTHERS:
        o = m[["tid", "game_pk", "pitcher", "k", "g"]].copy(); o["k"] = o.k + off
        parts.append(o.merge(pk, on=["game_pk", "pitcher", "k"]))
    o = pd.concat(parts, ignore_index=True); og = o.g.to_numpy(int)
    o["v"] = _pick(o, ["s0", "s1", "s2"], og); o["v1"] = _pick(o, ["f0", "f1", "f2"], og)
    o["c1"] = np.isfinite(o.v1).astype(float); o["v1"] = o.v1.fillna(0.0)
    s = o.groupby("tid")[["v", "n", "v1", "c1"]].sum()
    m = m.join(s, on="tid", rsuffix="_o")
    m["oth"] = m.v / m.n_o
    m["oth1"] = np.where(m.c1 > 0, m.v1 / m.c1.where(m.c1 > 0, 1), np.nan)
    m["d"] = m.him - m.oth; m["d1"] = m.him1 - m.oth1
    return m[["tid", "game_pk", "pitcher", "g", "at_bat", "k", "n", "pc0", "margin0", "him", "him1", "oth", "oth1", "d", "d1"]]


def next_new_pitcher(T, pa):
    """Reported read, not gating (from the build adversary, verify/R01/ATTACK.md section 2): the batter's very next PA
    in the same game, kept only when it is against a DIFFERENT pitcher, scored like the rematch (him minus that
    pitcher's batters around it). Shows how much of the retreat follows the batter rather than the pitcher."""
    t = T[["tid", "game_pk", "pitcher", "batter", "at_bat", "g"]].rename(columns={"at_bat": "ab0", "pitcher": "p0"})
    m = t.merge(pa[["game_pk", "pitcher", "batter", "at_bat", "k", "n", "s0", "s1", "s2", "f0", "f1", "f2", "pc0", "margin0"]],
                on=["game_pk", "batter"])
    m = m[m.at_bat > m.ab0].sort_values(["tid", "at_bat"]).drop_duplicates("tid", keep="first")
    m = m[m.pitcher != m.p0].drop(columns="p0").reset_index(drop=True)
    return _around(m, pa)


# ---------------------------------------------------------------- estimation
def _game_group_sums(x, games, col):
    """Per game (rows, in `games` order) and group: sum of col and count of finite values. Returns (S, N), (G, 3)."""
    v = x[col].to_numpy(float); ok = np.isfinite(v)
    gi = pd.Index(games).get_indexer(x.game_pk.to_numpy()[ok]); gr = x.g.to_numpy(int)[ok]
    G = len(games)
    S = np.bincount(gi * 3 + gr, v[ok], G * 3).reshape(G, 3); N = np.bincount(gi * 3 + gr, None, G * 3).reshape(G, 3)
    return S, N


def contrast(a, b=None, col="d", std=True, B=B_DRAWS, seed=SEED, k=100.0):
    """Mean of `col` in arm a, minus (if b is given) the mean in arm b, in points (x k).
    std=True standardises b to a's trigger-group mix: a's mean minus sum_g share_a(g) * mean_b(g), so the contrast
    is made within pitch group (the screen's attack 1: strikeouts end on breaking balls, hits on fastballs).
    Interval: game-cluster bootstrap (games resampled jointly for both arms), B draws, percentile 95%.
    Returns dict(est, lo, hi, se, na, nb, draws)."""
    games = np.unique(np.r_[a.game_pk.to_numpy(), b.game_pk.to_numpy()] if b is not None else a.game_pk.to_numpy())
    SA, NA = _game_group_sums(a, games, col)
    rng = np.random.default_rng(seed)
    M = np.vstack([np.ones(len(games))] + [np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games))
                                            for _ in range(B)])
    sa, na = M @ SA, M @ NA
    with np.errstate(invalid="ignore", divide="ignore"):
        ma = sa.sum(1) / na.sum(1)
        if b is None: est = ma
        else:
            SB, NB = _game_group_sums(b, games, col); sb, nb = M @ SB, M @ NB
            mb = np.where(na > 0, na / na.sum(1, keepdims=True) * (sb / nb), 0.0).sum(1) if std else sb.sum(1) / nb.sum(1)
            if std:  # a group present in a but absent from b in a draw leaves that draw undefined
                mb = np.where(((na > 0) & (nb == 0)).any(1), np.nan, mb)
            est = ma - mb
    est = k * est; dr = est[1:]
    lo, hi = np.nanpercentile(dr, [2.5, 97.5])
    return {"est": float(est[0]), "lo": float(lo), "hi": float(hi), "se": float(np.nanstd(dr)),
            "na": int(NA.sum()), "nb": int(NB.sum()) if b is not None else 0, "draws": dr}


def cell_matched(a, b, cell_a, cell_b, col="d", B=B_DRAWS, seed=SEED, k=100.0):
    """Arm a mean minus arm b mean with b reweighted to a's cell mix (cells absent from b drop those a rows).
    Weights are fixed; games resampled jointly. Adapted from the habits probe's boot/cellw (round2 scratch)."""
    ft = pd.Series(cell_a).value_counts(normalize=True); fc = pd.Series(cell_b).value_counts(normalize=True)
    wb = pd.Series(cell_b).map(ft / fc).fillna(0.0).to_numpy()
    keep = pd.Series(cell_a).isin(fc.index).to_numpy()
    a = a[keep]; va, vb = a[col].to_numpy(float), b[col].to_numpy(float)
    oka, okb = np.isfinite(va), np.isfinite(vb) & (wb > 0)
    games = np.unique(np.r_[a.game_pk.to_numpy(), b.game_pk.to_numpy()]); G = len(games)
    ia = pd.Index(games).get_indexer(a.game_pk.to_numpy()[oka]); ib = pd.Index(games).get_indexer(b.game_pk.to_numpy()[okb])
    st, nt = np.bincount(ia, va[oka], G), np.bincount(ia, None, G)
    sc, nc = np.bincount(ib, vb[okb] * wb[okb], G), np.bincount(ib, wb[okb], G)
    rng = np.random.default_rng(seed)
    M = np.vstack([np.ones(G)] + [np.bincount(rng.integers(0, G, G), minlength=G) for _ in range(B)])
    est = k * ((M @ st) / (M @ nt) - (M @ sc) / (M @ nc)); dr = est[1:]
    lo, hi = np.nanpercentile(dr, [2.5, 97.5])
    return {"est": float(est[0]), "lo": float(lo), "hi": float(hi), "se": float(np.nanstd(dr)),
            "na": int(oka.sum()), "nb": int(okb.sum()), "draws": dr}


def hr_cells(x, T, coarse=False):
    """Matching cell for the descriptive home-run read: exit speed (2 mph; 3 if coarse) x launch angle (5 deg;
    10 if coarse) x spray bin (C04.spray_bin) x pitcher's lead at the rematch (MARGIN_EDGES bins)."""
    t = T.set_index("tid").loc[x.tid.to_numpy()]
    sw, aw = (3, 10) if coarse else (2, 5)
    mb = np.digitize(x.margin0.to_numpy(float), MARGIN_EDGES)
    return ((t.ls.to_numpy() // sw).astype(int).astype(str) + "_" + (t.la.to_numpy() // aw).astype(int).astype(str)
            + "_" + t.sbin.to_numpy().astype(str) + "_" + mb.astype(str))


def power(true_est, se, mark):
    """Chance that one season's estimate is at or below `mark` AND its 95% upper end is below zero, if the
    estimate is normal around `true_est` with standard error `se` (both conditions bind at max(mark, ...))."""
    from math import erf, sqrt
    cut = min(mark, -1.96 * se)
    return 0.5 * (1 + erf((cut - true_est) / (se * sqrt(2))))


# ---------------------------------------------------------------- 2026 hit coordinates from the raw feeds
def raw_hit_coords(folder, game_pks):
    """(game_pk, at_bat) -> hc_x, hc_y from raw Stats API live feeds `<game_pk>.json.gz` (the last pitch event of
    each play that carries hitData.coordinates). Stats API coordX/coordY are the numbers Savant publishes as
    hc_x/hc_y [memory], so C04.spray_bin applies unchanged. Judge use only: development never opens 2026 feeds."""
    rows = []
    for pk in sorted(set(int(x) for x in game_pks)):
        f = os.path.join(folder, f"{pk}.json.gz")
        if not os.path.exists(f): continue
        with gzip.open(f, "rt") as fh: feed = json.load(fh)
        for play in feed.get("liveData", {}).get("plays", {}).get("allPlays", []):
            ab = play.get("about", {}).get("atBatIndex"); xy = None
            for e in play.get("playEvents", []):
                c = (e.get("hitData") or {}).get("coordinates") or {}
                if c.get("coordX") is not None and c.get("coordY") is not None: xy = (c["coordX"], c["coordY"])
            if ab is not None and xy is not None: rows.append((pk, ab, float(xy[0]), float(xy[1])))
    return pd.DataFrame(rows, columns=["game_pk", "at_bat", "hc_x", "hc_y"])


# ---------------------------------------------------------------- one season end to end
def season(season_, statsapi_dir=None, with_prev=True):
    """Load the season (and last season's pitches for the norm, from 2023 on), and return (T, pa, post, pre):
    triggers, PA table, and the rematch frames after and before each trigger."""
    d = load(season_, statsapi_dir)
    prev = None
    if with_prev and season_ - 1 >= 2023 and os.path.exists(os.path.join(SAVANT, f"{season_ - 1}.parquet")):
        prev = C04.load_season(season_ - 1)[NORM_COLS]
    r = residuals(d, prev); del prev
    pa = pa_table(d, r); T = triggers(d); del d, r
    return T, pa, rematch(T, pa, True), rematch(T, pa, False)


# ---------------------------------------------------------------- the frozen tests (dev.py and judge.py call this)
DOSE_MARK = -4.0          # test 1a: whole-rematch gap (100+ minus <80) at or below this, and its upper end < 0
DOSE1_MARK = 0.0          # test 1b: first-pitch gap's upper end below this (direction only; it has ~1.7x the SE)
GRAD_MARKS = {"single": -4.0, "loud out": -5.0, "home run (loud)": -8.0}   # test 2: arm minus walk, upper < 0
PRE_FLOOR = 0.0           # placebo N1: each previous-PA contrast's upper end must be at or above this
MIN_DOSE_N = 1000         # judge: fewer rematches than this in either dose arm -> VOID
T1A, T1B = "T1a gap 100+ minus <80, whole rematch (group-std)", "T1b gap 100+ minus <80, first pitch (group-std)"


def _sel(x, T, mask):
    return x[x.tid.isin(T.tid.to_numpy()[mask])]


def frozen_tests(T, post, pre, verbose=False, parts=("dose", "gradient", "placebo", "paired", "newpitcher", "hr"), pa=None):
    """Every frozen number, in the parts asked for. Returns {name: contrast dict} plus 'verdict_*' booleans for
    the parts run. Points (x100 usage share), 95% game bootstrap with B_DRAWS draws, seed SEED."""
    M = arm_masks(T); R = {}
    P = lambda name, r: (R.__setitem__(name, r), verbose and print(
        f"  {name:56s} {r['est']:+6.2f} [{r['lo']:+6.2f}, {r['hi']:+6.2f}]  n={r['na']}" + (f" vs {r['nb']}" if r['nb'] else "")))
    hi_, lo_ = _sel(post, T, M["air out 100+"]), _sel(post, T, M["air out <80"])
    walk, walk_pre = _sel(post, T, M["walk"]), _sel(pre, T, M["walk"])
    ok = lambda r, mark: r["est"] <= mark and r["hi"] < 0
    if "dose" in parts:
        verbose and print("Test 1 (primary): exit-speed dose among air outs (10-45 deg), him minus others, points")
        for b in ("<80", "80-90", "90-100", "100+"):
            x = _sel(post, T, M["air out " + b]); P(f"bin {b}: whole rematch", contrast(x)); P(f"bin {b}: first pitch", contrast(x, col="d1"))
        P(T1A, contrast(hi_, lo_)); P(T1B, contrast(hi_, lo_, col="d1"))
        R["verdict_test1"] = ok(R[T1A], DOSE_MARK) and R[T1B]["hi"] < DOSE1_MARK
    if "gradient" in parts:
        verbose and print("Test 2: gradient, arm minus walk (walk standardised to the arm's pitch-group mix), whole rematch")
        for arm in GRAD_MARKS:
            x = _sel(post, T, M[arm]); P(f"T2 {arm} minus walk", contrast(x, walk))
            for j, g in enumerate(GROUPS):
                P(f"   {arm} minus walk, group {g}", contrast(x[x.g == j], walk[walk.g == j]))
        verbose and print("Descriptive arms minus walk (no pass mark), per group")
        for arm in ("K swinging", "K called", "weak out"):
            x = _sel(post, T, M[arm]); P(f"D {arm} minus walk", contrast(x, walk))
            for j, g in enumerate(GROUPS):
                P(f"   {arm} minus walk, group {g}", contrast(x[x.g == j], walk[walk.g == j]))
        R["verdict_test2"] = all(ok(R[f"T2 {arm} minus walk"], mk) for arm, mk in GRAD_MARKS.items())
    j = post[["tid", "game_pk", "g", "d", "d1"]].merge(pre[["tid", "d", "d1"]], on="tid", suffixes=("", "_pre"))
    j["pp"] = j.d - j.d_pre; j["pp1"] = j.d1 - j.d1_pre
    if "placebo" in parts:
        verbose and print("Placebos and negative controls")
        for arm in GRAD_MARKS:
            P(f"N1 previous PA: {arm} minus walk", contrast(_sel(pre, T, M[arm]), walk_pre))
        P("N1 previous PA: dose gap 100+ minus <80", contrast(_sel(pre, T, M["air out 100+"]), _sel(pre, T, M["air out <80"])))
        P("N2 hit by pitch minus walk (rematch, unpaired)", contrast(_sel(post, T, M["hit by pitch"]), walk))
        P("N2p hit by pitch minus walk (paired post minus pre)", contrast(_sel(j, T, M["hit by pitch"]), _sel(j, T, M["walk"]), col="pp"))
        P("N3 walk alone (rematch, raw)", contrast(walk))
        R["verdict_placebo"] = all(R[k]["hi"] >= PRE_FLOOR for k in R if k.startswith("N1"))
        R["verdict_hbp"] = R["N2p hit by pitch minus walk (paired post minus pre)"]["lo"] <= 0 <= R["N2p hit by pitch minus walk (paired post minus pre)"]["hi"]
    if "paired" in parts:
        verbose and print("Paired post minus pre (triggers with both a previous and a next PA against him)")
        for arm in list(GRAD_MARKS) + ["air out 100+", "air out <80", "K swinging", "walk", "hit by pitch"]:
            P(f"PP {arm}", contrast(_sel(j, T, M[arm]), col="pp"))
        P("PP dose gap 100+ minus <80", contrast(_sel(j, T, M["air out 100+"]), _sel(j, T, M["air out <80"]), col="pp"))
        P("PP dose gap 100+ minus <80, first pitch", contrast(_sel(j, T, M["air out 100+"]), _sel(j, T, M["air out <80"]), col="pp1"))
    if "newpitcher" in parts and pa is not None:
        verbose and print("Reported, not gating: the batter's next PA when it is against a DIFFERENT pitcher (same metric)")
        nw = next_new_pitcher(T, pa); nwalk = _sel(nw, T, M["walk"])
        R["newpitcher_share"] = float(len(nw)) / max(len(T), 1)
        P("NP dose gap 100+ minus <80, whole", contrast(_sel(nw, T, M["air out 100+"]), _sel(nw, T, M["air out <80"])))
        P("NP dose gap 100+ minus <80, first pitch", contrast(_sel(nw, T, M["air out 100+"]), _sel(nw, T, M["air out <80"]), col="d1"))
        for arm in GRAD_MARKS:
            P(f"NP {arm} minus walk", contrast(_sel(nw, T, M[arm]), nwalk))
    if "hr" in parts:
        verbose and print("Descriptive (no pass mark): home run minus loud out, matched on speed, angle, spray, margin at the rematch")
        h, o = _sel(post, T, M["home run (loud)"]), _sel(post, T, M["loud out"])
        sb = T.set_index("tid").sbin
        h, o = h[sb.loc[h.tid].to_numpy() >= 0], o[sb.loc[o.tid].to_numpy() >= 0]
        R["hr_spray_known"] = float(len(h)) / max(len(_sel(post, T, M["home run (loud)"])), 1)
        for coarse in (False, True):
            ca, cb = hr_cells(h, T, coarse), hr_cells(o, T, coarse); lab = "coarse cells" if coarse else "fine cells"
            P(f"H home run minus loud out, {lab}, whole", cell_matched(h, o, ca, cb))
            P(f"H home run minus loud out, {lab}, first pitch", cell_matched(h, o, ca, cb, col="d1"))
    return R
