"""R02, the long sit: one function per calculation. Everything reads the 2026 Stats API extract's format
(poc/analytics/lib/fetch_statsapi_season.py), so development (on emulate_statsapi.py's rebuild of 2023/2024 Savant)
and the judge (on statsapi_1_2026) run the same code.

The fact being measured: after his own team bats for a long time, a pitcher's first fastball back is slower than his
own mid-inning fastballs of the same type in the same game, by more than after a short sit.

Reuse, noted per the build rules:
  - boot_diff and cellw are copied from poc/analytics-team/round2/scratch/habits/lib.py (`boot`, `cellw`; git-ignored
    scratch, so a frozen judge must not import it). One change: cellw is computed on rows that have a value, so a
    missing value no longer distorts the control weights (the probe computed weights before dropping missing rows).
  - The leave-one-inning-out baseline, the sit/past/future-sit lookups and the selection candidates follow the
    adversary's probe, poc/analytics-team/round2/screen/scratch/R02/probe.py.
  - poc/analytics/lib/harness.py's cluster_boot is the same game bootstrap in a slower, unweighted form; the
    weighted version here is needed for the matched controls.
"""
import glob, os
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
LAB = "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/"
COLS = ["game_pk", "at_bat", "pitch_n", "inning", "top", "pitcher", "pitch_type", "speed", "rbi"]
FB = ("FF", "SI", "FC")          # four-seam, sinker, cutter (MLBAM codes, the same in Savant and the Stats API)
LONG, SHORT = 28, 12             # long sit: >= 28 pitches seen by his team in between; short: <= 12
K_BASE = 5                       # baseline pitches: in-inning index k >= 5, i.e. his 6th pitch of an inning or later
MIN_BASE = 5                     # at least 5 baseline pitches of that type in his other innings of the game
MIN_SPEED_FILL = 0.90            # games where fewer pitch rows than this carry a speed are dropped (tracking outage)
DOSE_EDGES = np.array([9, 12, 17, 22, 27, 34])          # bins <=9, 10-12, 13-17, 18-22, 23-27, 28-34, 35+
DOSE_LABELS = ["<=9", "10-12", "13-17", "18-22", "23-27", "28-34", "35+"]
DOSE_X = np.array([7.0, 11.0, 15.0, 20.0, 25.0, 31.0, 40.0])  # frozen representative sit (pitches) for each bin
B, SEED = 300, 7
KEY = ["game_pk", "pitcher", "inning", "top"]


# ---------------------------------------------------------------- loading and data quality
def extract_dir(season, override=None):
    """Folder of extract parquet files: the real Stats API extract for 2026+, the emulated rebuild for dev seasons."""
    if override:
        return override
    if season >= 2026:
        return os.path.join(LAB, f"statsapi_1_{season}")
    return os.path.join(HERE, "scratch", f"statsapi_emul_{season}")


def load_extract(folder):
    """Concatenate every *.parquet in folder, keeping COLS (a missing column becomes NaN and is caught by the checks)."""
    fs = sorted(glob.glob(os.path.join(folder, "*.parquet")))
    if not fs:
        raise SystemExit(f"no parquet files in {folder}")
    parts = [pd.read_parquet(f).reindex(columns=COLS) for f in fs]
    d = pd.concat(parts, ignore_index=True)
    d = d[d.game_pk.notna() & d.at_bat.notna() & d.inning.notna() & d.top.notna()].copy()
    d["game_pk"] = d.game_pk.astype("int64")
    d["at_bat"] = d.at_bat.astype("int32")
    d["inning"] = d.inning.astype("int16")
    tops = {True: 1, False: 0, "True": 1, "False": 0, "true": 1, "false": 0, 1: 1, 0: 0}
    d["top"] = d.top.map(tops)
    d = d[d.top.notna()].copy()
    d["top"] = d.top.astype("int8")
    d["pitch_n"] = pd.to_numeric(d.pitch_n, errors="coerce").fillna(0).astype("int16")
    d["speed"] = pd.to_numeric(d.speed, errors="coerce").astype("float64")
    d["rbi"] = pd.to_numeric(d.rbi, errors="coerce").fillna(0.0)
    return d.reset_index(drop=True)


def speed_quality(d):
    """Per game, the share of pitch rows (pitch_n > 0) with a speed. Games under MIN_SPEED_FILL are dropped, because
    a tracking outage would make every half inning look short. Automatic balls/strikes have no speed in Savant, so a
    normal game sits near 0.996. Returns (kept rows, per-game fill)."""
    p = d[d.pitch_n > 0]
    fill = p.speed.notna().groupby(p.game_pk).mean()
    return d[d.game_pk.isin(fill.index[fill >= MIN_SPEED_FILL])].reset_index(drop=True), fill


def thrown_pitches(d):
    """Pitches actually thrown and tracked (a speed is recorded), in game order, with the pitcher's running index
    `pidx` within the game. Every count in R02 (sit length, pitch count, in-inning index) is over these rows."""
    t = d[(d.pitch_n > 0) & d.speed.notna()].sort_values(["game_pk", "at_bat", "pitch_n"], kind="mergesort")
    t = t.reset_index(drop=True)
    t["pidx"] = t.groupby(["game_pk", "pitcher"]).cumcount().astype("int32")
    return t


# ---------------------------------------------------------------- half innings: sit length, runs, score
def half_sits(t):
    """Sit length: thrown pitches in each half inning (the pitches the batting team saw). Columns game_pk, inning, top, sit."""
    return t.groupby(["game_pk", "inning", "top"]).size().rename("sit").reset_index()


def half_scores(d):
    """Runs in each half from the plate-appearance `rbi` field (one row per PA), and each side's runs before the half.
    RBI misses some runs (errors, wild pitches); it is used only for the lead (a matching cell, capped at +-4) and the
    scoreless-sit secondary read. Columns game_pk, inning, top, runs, lead_fld (fielding side's lead at the start)."""
    pa = d.drop_duplicates(["game_pk", "at_bat"])
    h = pa.groupby(["game_pk", "inning", "top"]).rbi.sum().rename("runs").reset_index()
    h = h.sort_values(["game_pk", "inning", "top"], ascending=[True, True, False]).reset_index(drop=True)
    away = h.runs.where(h.top == 1, 0.0)
    home = h.runs.where(h.top == 0, 0.0)
    a0 = away.groupby(h.game_pk).cumsum() - away
    h0 = home.groupby(h.game_pk).cumsum() - home
    h["lead_fld"] = np.where(h.top == 1, h0 - a0, a0 - h0)
    return h


def sit_half(inning, top):
    """The half inning in which the pitcher's own team bats right before he pitches (inning, top): the bottom of the
    previous inning if he pitches a top half, the top of the same inning if he pitches a bottom half."""
    inning, top = np.asarray(inning), np.asarray(top)
    return np.where(top == 1, inning - 1, inning), (1 - top).astype("int8")


def lookup_sit(df, sits, inning, top, name):
    """Attach the sit length of the half in which his team batted before he pitches (inning, top) as column `name`."""
    si, st = sit_half(inning, top)
    q = pd.DataFrame({"game_pk": df.game_pk.values, "inning": si, "top": st})
    return q.merge(sits, on=["game_pk", "inning", "top"], how="left").sit.values


# ---------------------------------------------------------------- pitcher innings
def pitcher_innings(t, d, sits, scores):
    """One row per pitcher per inning he pitched, with: first (his pitch count before the inning), npit, starts_half
    (he faced the half's first batter), starter (he pitched in inning 1), prev_inning / prev_npit (his previous inning
    in this game), sit (the half his team batted right before), sit_next (the sit after this inning, future placebo),
    sit_past (the sit before inning-1, past placebo), sit_runs and lead (his side's lead at his first pitch)."""
    pin = t.groupby(KEY).agg(first=("pidx", "min"), npit=("pidx", "size")).reset_index()
    ab0 = d.groupby(KEY).at_bat.min().rename("ab0").reset_index()
    hab0 = d.groupby(["game_pk", "inning", "top"]).at_bat.min().rename("hab0").reset_index()
    pin = pin.merge(ab0, on=KEY, how="left").merge(hab0, on=["game_pk", "inning", "top"], how="left")
    pin["starts_half"] = (pin.ab0 == pin.hab0).astype("int8")
    pin = pin.sort_values(["game_pk", "pitcher", "inning"]).reset_index(drop=True)
    gp = pin.groupby(["game_pk", "pitcher"])
    pin["prev_inning"] = gp.inning.shift(1)
    pin["prev_npit"] = gp.npit.shift(1)
    pin["starter"] = (gp.inning.transform("min") == 1).astype("int8")
    pin["sit"] = lookup_sit(pin, sits, pin.inning.values, pin.top.values, "sit")
    pin["sit_next"] = lookup_sit(pin, sits, pin.inning.values + 1, pin.top.values, "sit_next")
    pin["sit_past"] = lookup_sit(pin, sits, pin.inning.values - 1, pin.top.values, "sit_past")
    si, st = sit_half(pin.inning.values, pin.top.values)
    q = pd.DataFrame({"game_pk": pin.game_pk.values, "inning": si, "top": st})
    pin["sit_runs"] = q.merge(scores[["game_pk", "inning", "top", "runs"]], on=["game_pk", "inning", "top"], how="left").runs.values
    pin = pin.merge(scores[["game_pk", "inning", "top", "lead_fld"]], on=["game_pk", "inning", "top"], how="left")
    pin["lead"] = pin.lead_fld.fillna(0).clip(-4, 4).astype(int)
    return pin.drop(columns=["lead_fld"])


# ---------------------------------------------------------------- fastball speed against his own baselines
def fastballs(t, pin):
    """His four-seam, sinker and cutter pitches with k, the index within his inning (k=0 is his first pitch of it)."""
    x = t.merge(pin[KEY + ["first"]], on=KEY)
    x["k"] = (x.pidx - x["first"]).astype("int32")
    return x[x.pitch_type.isin(FB)][KEY + ["pitch_type", "k", "speed"]].reset_index(drop=True)


def baseline_mid(F, earlier_only=False):
    """PRIMARY baseline: his mean speed for this pitch type on pitches with k >= K_BASE in his OTHER innings of the same
    game, needing at least MIN_BASE such pitches (else NaN). earlier_only=True (development variant only) uses his
    earlier innings only, so the baseline never looks ahead in the game."""
    gk = ["game_pk", "pitcher", "pitch_type"]
    M = F[F.k >= K_BASE]
    ins = M.groupby(gk + ["inning"]).speed.agg(["sum", "count"]).reset_index()
    if earlier_only:
        # cumulative totals through inning i, keyed to i+1, then the latest key at or before each inning (merge_asof)
        allinn = F[gk + ["inning"]].drop_duplicates().sort_values("inning")
        cum = ins.sort_values(gk + ["inning"])[gk + ["inning", "sum", "count"]].copy()
        cum["cs"] = cum.groupby(gk)["sum"].cumsum()
        cum["cn"] = cum.groupby(gk)["count"].cumsum()
        cum = cum.sort_values("inning")
        cum["inning"] = cum.inning + 1      # totals through inning i are "earlier" for inning i+1 and beyond
        m = pd.merge_asof(allinn, cum[gk + ["inning", "cs", "cn"]], on="inning", by=gk, direction="backward")
        x = F.merge(m, on=gk + ["inning"], how="left")
        n = x.cn.fillna(0)
        return np.where(n >= MIN_BASE, x.cs / n.where(n > 0), np.nan)
    tot = M.groupby(gk).speed.agg(["sum", "count"]).rename(columns={"sum": "ts", "count": "tn"}).reset_index()
    x = F.merge(tot, on=gk, how="left").merge(ins, on=gk + ["inning"], how="left")
    s = x.ts.fillna(0) - x["sum"].fillna(0)
    n = x.tn.fillna(0) - x["count"].fillna(0)
    return np.where(n >= MIN_BASE, s / n.where(n > 0), np.nan)


def baseline_prev(F):
    """H7's original baseline (secondary): his mean speed for this pitch type in his previous inning (inning - 1), any k."""
    pv = F.groupby(["game_pk", "pitcher", "inning", "pitch_type"]).speed.mean().rename("b").reset_index()
    pv["inning"] = pv.inning + 1
    return F.merge(pv, on=["game_pk", "pitcher", "inning", "pitch_type"], how="left").b.values


def inning_values(F, dv, prefix):
    """Per pitcher-inning summaries of a speed deviation dv (one value per row of F):
    p1 = his first pitch of the inning (only if it is a fastball), f5 = mean over k 0-4, late = mean over k 10-19
    (pitches 11-20), and the decay profile d1 (k 0), d23 (k 1-2), d45 (k 3-4), d610 (k 5-9)."""
    x = F[KEY + ["k"]].copy()
    x["dv"] = dv
    x = x[np.isfinite(x.dv)]
    g = lambda m: x[m].groupby(KEY).dv.mean()
    out = pd.DataFrame({prefix + "p1": g(x.k == 0), prefix + "f5": g(x.k < 5), prefix + "late": g(x.k.between(10, 19)),
                        prefix + "d23": g(x.k.between(1, 2)), prefix + "d45": g(x.k.between(3, 4)),
                        prefix + "d610": g(x.k.between(5, 9))})
    return out.reset_index()


# ---------------------------------------------------------------- assembling the analysis frame
def build(d, earlier_only_variant=False):
    """From extract rows to the analysis frame. Returns dict:
      pin  - pitcher-innings that follow his own previous inning (prev_inning == inning-1) and that he started
             (starts_half), with mid_* (primary baseline) and prv_* (H7 baseline) values, plus mde_* if requested;
      cand - the selection candidates (see selection_candidates);
      t, F - thrown pitches and fastballs (for data checks)."""
    t = thrown_pitches(d)
    sits = half_sits(t)
    scores = half_scores(d)
    pin = pitcher_innings(t, d, sits, scores)
    F = fastballs(t, pin)
    bm = baseline_mid(F)
    vals = inning_values(F, F.speed.values - bm, "mid_")
    vals = vals.merge(inning_values(F, F.speed.values - baseline_prev(F), "prv_"), on=KEY, how="outer")
    if earlier_only_variant:
        vals = vals.merge(inning_values(F, F.speed.values - baseline_mid(F, earlier_only=True), "ear_"), on=KEY, how="outer")
    cand = selection_candidates(t, d, pin, sits, F, bm)
    a = pin[(pin.prev_inning == pin.inning - 1) & (pin.starts_half == 1)].merge(vals, on=KEY, how="left")
    return {"pin": a.reset_index(drop=True), "cand": cand, "t": t, "F": F, "sits": sits, "all_pin": pin}


def cells(pin, full=True):
    """Matching cell. full (PRIMARY): inning (capped at 7) x his pitch count before the inning (15-pitch bins, capped at
    6) x his previous-inning length (8-pitch bins, capped at 4) x the lead at his first pitch (capped at +-4).
    full=False: inning x pitch count only (the probe's and H7's matching; development variant)."""
    c = pin.inning.clip(upper=7).astype(str) + "_" + (pin["first"] // 15).clip(upper=6).astype(str)
    if full:
        c = c + "_" + (pin.prev_npit // 8).clip(upper=4).astype(int).astype(str) + "_" + pin.lead.astype(int).astype(str)
    return c.values


def arms(sit):
    """(long, short) boolean masks for a vector of sit lengths; NaN sits are in neither arm."""
    s = np.asarray(sit, float)
    return (s >= LONG), (s <= SHORT)


# ---------------------------------------------------------------- estimators
def cellw(ct, cc):
    """Weights that make the control cells match the trigger (long) cell mix. Controls in cells with no long innings
    get weight 0; long innings in cells with no controls are dropped (keep mask). Copied from habits lib.cellw."""
    ft = pd.Series(ct).value_counts(normalize=True)
    fc = pd.Series(cc).value_counts(normalize=True)
    w = pd.Series(cc).map(ft / fc).fillna(0).values
    keep_t = pd.Series(ct).isin(fc.index).values
    return w, keep_t


def boot_diff(vt, gt, vc, gc, wc=None, b=B, seed=SEED):
    """Trigger mean minus weighted control mean, with a 95% percentile interval from a bootstrap over games (b draws).
    Returns (est, lo, hi, draws). Copied from habits lib.boot, returning the draws too (for power)."""
    vt, vc = np.asarray(vt, float), np.asarray(vc, float)
    wc = np.ones(len(vc)) if wc is None else np.asarray(wc, float)
    games, inv = np.unique(np.r_[gt, gc], return_inverse=True)
    G = len(games)
    it, ic = inv[:len(vt)], inv[len(vt):]
    st, nt = np.bincount(it, vt, G), np.bincount(it, minlength=G).astype(float)
    sc, nc = np.bincount(ic, vc * wc, G), np.bincount(ic, wc, G)
    est = st.sum() / nt.sum() - sc.sum() / nc.sum()
    rng = np.random.default_rng(seed)
    out = np.empty(b)
    for i in range(b):
        m = np.bincount(rng.integers(0, G, G), minlength=G)
        out[i] = (st @ m) / (nt @ m) - (sc @ m) / (nc @ m)
    lo, hi = np.percentile(out, [2.5, 97.5])
    return est, lo, hi, out


def matched_diff(df, col, long, short, cell):
    """Long-arm mean of df[col] minus the control (short-arm) mean reweighted to the long arm's cell mix, with the game
    bootstrap. Rows with no value are dropped before weighting. Returns a dict with est, lo, hi, n_long, n_short,
    long_dropped (long innings in cells with no control) and draws."""
    v = df[col].values.astype(float)
    ok = np.isfinite(v)
    lt, st = long & ok, short & ok
    w, kt = cellw(cell[lt], cell[st])
    g = df.game_pk.values
    est, lo, hi, dr = boot_diff(v[lt][kt], g[lt][kt], v[st], g[st], w)
    return {"est": est, "lo": lo, "hi": hi, "n_long": int(kt.sum()), "n_short": int(st.sum()),
            "long_dropped": int((~kt).sum()), "draws": dr}


def dose_bin(sit):
    """Index 0-6 of the seven frozen sit bins (<=9, 10-12, 13-17, 18-22, 23-27, 28-34, 35+)."""
    return np.searchsorted(DOSE_EDGES, np.asarray(sit, float), side="left")


def dose_slope(df, col, cell, b=B, seed=SEED):
    """Dose slope, mph per 10 pitches of sitting: the within-cell least-squares slope of df[col] on the frozen
    representative sit of its bin (DOSE_X), over all sit lengths, with cell fixed effects (same matching cell as the
    primary) and a game bootstrap. Returns dict est, lo, hi, n, draws, and the raw bin means/counts."""
    v = df[col].values.astype(float)
    ok = np.isfinite(v) & np.isfinite(df.sit.values.astype(float))
    y = v[ok]
    bi = dose_bin(df.sit.values[ok])
    x = DOSE_X[bi] / 10.0
    c = pd.factorize(cell[ok])[0]
    gi = pd.factorize(df.game_pk.values[ok])[0]
    G = gi.max() + 1

    def slope(w):
        sw = np.bincount(c, w)
        with np.errstate(invalid="ignore", divide="ignore"):
            mx, my = np.bincount(c, w * x) / sw, np.bincount(c, w * y) / sw
        xd, yd = x - mx[c], y - my[c]
        return np.nansum(w * xd * yd) / np.nansum(w * xd * xd)

    est = slope(np.ones(len(y)))
    rng = np.random.default_rng(seed)
    dr = np.array([slope(np.bincount(rng.integers(0, G, G), minlength=G)[gi].astype(float)) for _ in range(b)])
    lo, hi = np.percentile(dr, [2.5, 97.5])
    means = pd.Series(y).groupby(bi).agg(["mean", "count"]).reindex(range(7))
    means.index = DOSE_LABELS
    return {"est": est, "lo": lo, "hi": hi, "n": int(len(y)), "draws": dr, "bins": means}


# ---------------------------------------------------------------- selection (who comes back after a long sit)
def selection_candidates(t, d, pin, sits, F, bm):
    """Pitchers who threw the last pitch of their half inning (inning i) when the game has his team's next fielding half
    (i+1): ret = 1 if he pitched in i+1. sit_c = the sit in between. anom = that inning's fastball speed minus his
    primary baseline (other innings' k >= 5, same type), averaged over his fastball types: the previous-inning speed
    anomaly. If managers pull fading pitchers more after long sits, returners after long sits would have fast anomalies."""
    last = t.groupby(["game_pk", "inning", "top"]).tail(1)[["game_pk", "inning", "top", "pitcher"]]
    c = pin.merge(last, on=["game_pk", "inning", "top", "pitcher"])
    halves = d[["game_pk", "inning", "top"]].drop_duplicates().assign(has=1)
    c = c.assign(nxt=c.inning + 1).merge(halves.rename(columns={"inning": "nxt"}), on=["game_pk", "nxt", "top"], how="left")
    c = c[c.has == 1].copy()
    back = pin[["game_pk", "pitcher", "inning"]].rename(columns={"inning": "nxt"}).assign(ret=1)
    c = c.merge(back, on=["game_pk", "pitcher", "nxt"], how="left")
    c["ret"] = c.ret.fillna(0).astype(float)
    c["sit_c"] = lookup_sit(c, sits, c.nxt.values, c.top.values, "sit_c")
    x = F[KEY + ["pitch_type"]].copy()
    x["dv"] = F.speed.values - bm
    a = x[np.isfinite(x.dv)].groupby(KEY + ["pitch_type"]).dv.mean().groupby(level=KEY).mean().rename("anom").reset_index()
    c = c.merge(a, on=KEY, how="left")
    c["cell"] = c.nxt.clip(upper=7).astype(str) + "_" + ((c["first"] + c.npit) // 15).clip(upper=6).astype(str)
    return c.reset_index(drop=True)


def selection_report(cand):
    """Return-rate gap (long minus short sit, points) and the previous-inning speed anomaly gap among returners (mph),
    both matched on next inning x pitch count after the inning."""
    l, s = arms(cand.sit_c.values)
    cc = cand.cell.values
    rr = matched_diff(cand, "ret", l, s, cc)
    r = cand.ret.values == 1
    an = matched_diff(cand, "anom", l & r, s & r, cc)
    return rr, an


def fmt(r, k=1.0, unit=""):
    """Format a matched_diff / dose_slope result."""
    extra = (" (n long %d, short %d, long dropped %d)" % (r["n_long"], r["n_short"], r["long_dropped"])) if "n_long" in r else (" (n %d)" % r["n"])
    return "%+.3f [%+.3f, %+.3f]%s%s" % (r["est"] * k, r["lo"] * k, r["hi"] * k, unit, extra)
