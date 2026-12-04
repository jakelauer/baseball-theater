"""R05: a look at a pitch type that the hitter swung at lowers his later whiff rate on that type more than a look he took.

Shared module. One function per calculation; develop.py and judge.py both call these, so the judge runs exactly the
code development ran. Run nothing here directly.

Reuse (lab one-implementation rule), all from C06 (poc/analytics-team/pocs/C06/c06.py), imported, not copied:
- c06.load / load_season: the unified pitch table ($LAB/unified_<season>.parquet), target season plus the one before.
- c06.add_type ("fine", 7 types), c06.add_keys (pitcher-game, plate appearance, trip, pitch count, count, side).
- c06.exposure: the look (dose) definition, pitches of this type this pitcher threw this hitter in EARLIER plate
  appearances tonight. R05's swung / taken split is `weighted_exposure`, the same sums with a 0/1 weight per look;
  with weight 1 it equals c06.exposure exactly (test_r05.py).
- c06.neighbour_dose: the previous-hitter placebo. `neighbour_split` is the same lookup with weights (equal at weight 1).
- c06.tonight_controls: p_wsf, the pitcher's whiff per swing on this type tonight from donor swings (NOTES adaptivity).
- c06.in_box / set_box: the fixed box (|x| < 0.83 ft, 1.6 < z < 3.4 ft) and the distance from its middle.
- c06.use_raw_plate: for 2026, plate location rebuilt at the front of the plate (the 2023-25 Savant plane).
- c06.fe_fit: within-cell least squares with the game-cluster bootstrap (harness.cluster_boot).

What R05 does NOT reuse: C06's `cls` outcome. C06 (via pitches.SAV_CLS / API_CLS) counts foul tips and missed bunts as
whiffs. The R05 screen (required change 7) freezes: swinging strike and swinging strike (blocked) are whiffs; foul tip,
foul, foul bunt, bunt foul tip, missed bunt and in play are swings that are not whiffs. So R05 rebuilds swing / whiff
from Savant `description` (2023-2025) or the Stats API `desc`, then `call` (2026), with the frozen maps below.
"""
import os, sys, glob

os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "C06"))       # appended: R05 has its own judge.py
import c06  # noqa: E402

VARIANT = "fine"
PITCH = os.environ.get("PITCH", "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/")

# ------------------------------------------------------------------------------------ frozen action map
# act: "whiff" (swing and miss), "swing" (any other swing), "take", or NaN (no batter decision / unknown).
SAV_ACT = {"swinging_strike": "whiff", "swinging_strike_blocked": "whiff",
           "foul": "swing", "foul_tip": "swing", "foul_bunt": "swing", "bunt_foul_tip": "swing", "missed_bunt": "swing",
           "hit_into_play": "swing", "foul_pitchout": "swing", "swinging_pitchout": "swing",
           "ball": "take", "blocked_ball": "take", "called_strike": "take", "pitchout": "take", "hit_by_pitch": "take",
           "intent_ball": "take"}            # automatic_ball / automatic_strike (clock violations): no decision -> NaN
API_DESC_ACT = {"swinging strike": "whiff", "swinging strike (blocked)": "whiff",
                "foul": "swing", "foul tip": "swing", "foul bunt": "swing", "bunt foul tip": "swing", "missed bunt": "swing",
                "foul pitchout": "swing", "swinging pitchout": "swing",
                "in play, out(s)": "swing", "in play, no out": "swing", "in play, run(s)": "swing",
                "ball": "take", "ball in dirt": "take", "called strike": "take", "hit by pitch": "take", "pitchout": "take",
                "intent ball": "take"}
API_CALL_ACT = {"S": "whiff", "W": "whiff",
                "F": "swing", "T": "swing", "L": "swing", "M": "swing", "O": "swing", "R": "swing", "Q": "swing",
                "X": "swing", "D": "swing", "E": "swing",
                "B": "take", "*B": "take", "C": "take", "H": "take", "P": "take", "I": "take"}   # V, A (automatic): NaN


def act_from_savant(description):
    """Frozen R05 action from Savant `description` (2023-2025)."""
    return pd.Series(description, dtype=object).map(SAV_ACT).to_numpy(dtype=object)


def act_from_api(call, desc):
    """Frozen R05 action from the Stats API pitch: the `desc` text first (exact, lower-cased, stripped; any text that
    starts with "in play" is a swing; "automatic ..." is NaN), then the `call` code, else NaN."""
    t = pd.Series(desc, dtype=object).astype(str).str.strip().str.lower()
    a = t.map(API_DESC_ACT)
    a = a.where(~(a.isna() & t.str.startswith("in play")), "swing")
    auto = t.str.startswith("automatic")
    c = pd.Series(call, dtype=object).map(API_CALL_ACT)
    a = a.where(a.notna() | auto, c)
    return a.where(~auto, np.nan).to_numpy(dtype=object)


def savant_act(season):
    """(game_pk, at_bat, pitch_n, act) for a Savant season, keys as the unified table builds them."""
    s = pd.read_parquet(os.path.join(PITCH, f"{season}.parquet"),
                        columns=["game_pk", "at_bat_number", "pitch_number", "description", "game_type"])
    s = s[s.game_type.eq("R")]
    r = pd.DataFrame({"game_pk": s.game_pk.to_numpy(), "at_bat": s.at_bat_number.to_numpy(), "pitch_n": s.pitch_number.to_numpy(),
                      "act": act_from_savant(s.description.to_numpy())})
    return r.drop_duplicates(["game_pk", "at_bat", "pitch_n"])


def statsapi_act(season):
    """(game_pk, at_bat, pitch_n, act, act_call) for a Stats API season ($LAB/statsapi_1_<season>/*.parquet, the folder
    c06.statsapi_dir names). act_call is the call-code-only map, kept for the integrity cross-check."""
    fs = sorted(glob.glob(os.path.join(c06.statsapi_dir(season), "*.parquet")))
    if not fs: raise FileNotFoundError(f"no Stats API extract for {season} at {c06.statsapi_dir(season)}")
    keys = ["game_pk", "at_bat", "pitch_n"]
    r = pd.concat([pd.read_parquet(f, columns=keys + ["call", "desc"]) for f in fs], ignore_index=True)
    r = r[r.pitch_n > 0].drop_duplicates(keys)
    r["act"] = act_from_api(r["call"].to_numpy(), r["desc"].to_numpy())
    r["act_call"] = pd.Series(r["call"].to_numpy(), dtype=object).map(API_CALL_ACT).to_numpy(dtype=object)
    return r[keys + ["act", "act_call"]]


def attach_act(d):
    """Add `act` (and for Stats API seasons `act_call`) to each pitch of d, per season: Savant through 2025, else the
    Stats API extract. Sets swing / whiff from act (overriding C06's cls-based ones)."""
    keys = ["game_pk", "at_bat", "pitch_n"]; parts = []
    for season in sorted(d.season.unique()):
        parts.append(savant_act(season) if season <= 2025 else statsapi_act(season))
    r = pd.concat(parts, ignore_index=True)
    m = d[keys].merge(r, on=keys, how="left")
    d["act"] = m.act.to_numpy(dtype=object)
    d["act_call"] = m.act_call.to_numpy(dtype=object) if "act_call" in m else np.full(len(d), np.nan, dtype=object)
    d["swing"] = pd.Series(d.act).isin(["whiff", "swing"]).to_numpy()
    d["take"] = pd.Series(d.act).eq("take").to_numpy()
    d["whiff"] = pd.Series(d.act).eq("whiff").to_numpy().astype("float32")
    return d


# ------------------------------------------------------------------------------------------ exposures
def weighted_exposure(d, T, w):
    """c06.exposure with a 0/1 weight per look: sums over EARLIER plate appearances tonight (same pitcher, same
    batter) of weight x [type]. Shape (n, T). With w = 1 it is c06.exposure's first output."""
    I = c06._onehot(d.ti.to_numpy(), T) * np.asarray(w, np.float32)[:, None]
    return c06._gcum_excl(I, d.bpg.to_numpy()) - c06._gcum_excl(I, d.pa.to_numpy())


def future_exposure(d, T, w):
    """Weighted looks of each type in LATER plate appearances against this pitcher tonight (the future diet)."""
    I = c06._onehot(d.ti.to_numpy(), T) * np.asarray(w, np.float32)[:, None]
    tot = pd.DataFrame(I).groupby(d.bpg.to_numpy(), sort=False).transform("sum").to_numpy(np.float32)
    pa_tot = pd.DataFrame(I).groupby(d.pa.to_numpy(), sort=False).transform("sum").to_numpy(np.float32)
    return tot - pa_tot - weighted_exposure(d, T, w)


def neighbour_split(d, T, w):
    """c06.neighbour_dose with weights: weighted looks at this type that the hitter faced just before this one saw in
    HIS trips before the current trip number. NaN for the first hitter faced. Equal to c06.neighbour_dose at w = 1."""
    bpg, trip, ti = d.bpg.to_numpy(), d.trip.to_numpy(int), d.ti.to_numpy(int)
    nb, K = bpg.max() + 1, trip.max() + 1
    ok = ti >= 0; wv = np.asarray(w, float)
    C = np.bincount((bpg[ok] * K + trip[ok]) * T + ti[ok], weights=wv[ok], minlength=nb * K * T).reshape(nb, K, T).cumsum(1)
    f = pd.DataFrame({"bpg": bpg, "pg": d.pg.to_numpy(), "ab": d.at_bat.to_numpy()}).groupby("bpg").agg(pg=("pg", "first"), ab=("ab", "min"))
    f = f.sort_values(["pg", "ab"])
    prev = pd.Series(f.index.to_numpy()).groupby(f.pg.to_numpy()).shift(1)
    nbmap = np.full(nb, -1); nbmap[f.index.to_numpy()] = prev.fillna(-1).astype(int).to_numpy()
    nbb = nbmap[bpg]; out = np.full(len(d), np.nan, np.float32); v = (nbb >= 0) & ok
    out[v] = C[nbb[v], trip[v] - 1, ti[v]]
    return out


def in_mid(px, pz):
    """Middle of the fixed box (screen change 7): |x| < 0.55 ft and 1.9 < z < 3.1 ft."""
    return (np.abs(px) < 0.55) & (pz > 1.9) & (pz < 3.1)


# --------------------------------------------------------------------------------- prior-season controls
K_BWHIFF_PRIOR, K_BSWING_PRIOR = 100.0, 200.0     # shrinkage: 100 swings (screen change 3), 200 pitches (screen probe r05b)


def prior_season_controls(prev, cur):
    """The batter's PRIOR-SEASON whiff per swing against this type (shrunk to that season's league rate for the type
    with 100 swings) and his prior-season swing rate (shrunk with 200 decisions). Returns two arrays aligned with
    `cur`, or None when `prev` is empty (2023: no 2022 Statcast here). Nothing from the current season is used."""
    if prev is None or len(prev) == 0: return None
    pv = prev[(prev.ti >= 0) & prev.act.notna()]
    sw = pv[pv.swing]
    lg_t = sw.groupby("ti").whiff.mean()
    g = sw.groupby(["batter", "ti"]).whiff.agg(["sum", "count"]).reset_index()
    g["bw"] = (g["sum"] + K_BWHIFF_PRIOR * g.ti.map(lg_t)) / (g["count"] + K_BWHIFF_PRIOR)
    lg_s = float(pv.swing.mean())
    h = pv.groupby("batter").swing.agg(["sum", "count"])
    bs = (h["sum"] + K_BSWING_PRIOR * lg_s) / (h["count"] + K_BSWING_PRIOR)
    m = cur[["batter", "ti"]].merge(g[["batter", "ti", "bw"]], on=["batter", "ti"], how="left")
    bw = m.bw.fillna(cur.ti.map(lg_t).reset_index(drop=True)).to_numpy(np.float32)
    return bw, cur.batter.map(bs).fillna(lg_s).to_numpy(np.float32)


# ------------------------------------------------------------------------------------------------ build
def build(season, raw_plate=False):
    """Every per-pitch feature R05 uses, for the target season's rows. History (the season before) is used only for
    the prior-season batter controls. `raw_plate`: replace px / pz with c06.use_raw_plate (judge, 2026)."""
    d = c06.load(season)
    attach_act(d)
    T = len(c06.add_type(d, VARIANT))
    prev = d[~d.target]
    d = d[d.target].reset_index(drop=True)
    pc_ = prior_season_controls(prev, d); del prev
    # No prior season (2023): a constant, which r05.fit drops (equivalent to no batter controls for that season).
    d["bw_prior"], d["bs_prior"] = (pc_ if pc_ is not None else (np.zeros(len(d), np.float32),) * 2)
    loc_src = "development px/pz (Savant, front of plate)"
    if raw_plate: d, loc_src = c06.use_raw_plate(d, season)
    c06.set_box(d)
    d.attrs["loc_src"] = loc_src
    c06.add_keys(d)                              # also sets swing / whiff from C06's cls: reset from act just below
    d["swing"] = pd.Series(d.act).isin(["whiff", "swing"]).to_numpy()
    d["whiff"] = pd.Series(d.act).eq("whiff").to_numpy().astype("float32")
    take = pd.Series(d.act).eq("take").to_numpy()
    sw = d.swing.to_numpy(); bx = d.box.fillna(0).to_numpy() > 0
    mid = in_mid(d.px.to_numpy(float), d.pz.to_numpy(float))        # NaN location -> False
    P, A = c06.exposure(d, T)
    ti = d.ti.to_numpy()
    pick = lambda M: c06._pick(M, ti)
    d["dose"] = pick(P); d["dose_inpa"] = pick(A)
    Psw = weighted_exposure(d, T, sw); Ptk = weighted_exposure(d, T, take)
    d["d_sw"], d["d_tk"] = pick(Psw), pick(Ptk)
    d["o_sw"] = Psw.sum(1) - np.nan_to_num(d.d_sw.to_numpy()); d["o_tk"] = Ptk.sum(1) - np.nan_to_num(d.d_tk.to_numpy())
    d["d_swin"] = pick(weighted_exposure(d, T, sw & bx)); d["d_tkin"] = pick(weighted_exposure(d, T, take & bx))
    d["m_sw"] = pick(weighted_exposure(d, T, sw & mid)); d["m_tk"] = pick(weighted_exposure(d, T, take & mid))
    d["f_sw"] = pick(future_exposure(d, T, sw)); d["f_tk"] = pick(future_exposure(d, T, take))
    d["nb_sw"] = neighbour_split(d, T, sw); d["nb_tk"] = neighbour_split(d, T, take)
    del P, A, Psw, Ptk
    tc = c06.tonight_controls(d, T, VARIANT)
    d["p_wsf"] = tc["p_wsf"].to_numpy(np.float32); d["b_wsf"] = tc["b_wsf"].to_numpy(np.float32); del tc
    return d


# ---------------------------------------------------------------------------------------------- units
def base_units(d):
    """Swings, 2nd or 3rd plate appearance against this pitcher, typed, the first pitch of its type in this PA."""
    m = (d.trip.isin([2, 3]) & (d.ti >= 0) & d.dose_inpa.eq(0) & d.swing).to_numpy()
    s = d[m].copy()
    s["trip3"] = s.trip.eq(3).astype(np.float32)
    s["cbox"] = s.box.astype(np.float32)
    lg = lambda c: np.log1p(s[c].astype(float))
    s["l_dif"] = lg("d_sw") - lg("d_tk"); s["l_sum"] = lg("d_sw") + lg("d_tk")
    s["o_dif"] = lg("o_sw") - lg("o_tk"); s["o_sum"] = lg("o_sw") + lg("o_tk")
    s["f_dif"] = lg("f_sw") - lg("f_tk"); s["f_sum"] = lg("f_sw") + lg("f_tk")
    s["nb_dif"] = lg("nb_sw") - lg("nb_tk"); s["nb_sum"] = lg("nb_sw") + lg("nb_tk")
    return s


def dose_units(s, dose="dose", sw="d_sw"):
    """Units with at least one earlier look: `shr` = share of earlier type-looks swung at (0..1), dose dummies
    k2, k3, k4, k5 (5+; reference dose 1)."""
    u = s[s[dose].ge(1)].copy()
    u["shr"] = (u[sw] / u[dose]).astype(np.float32)
    for j in (2, 3, 4): u[f"k{j}"] = u[dose].eq(j).astype(np.float32)
    u["k5"] = u[dose].ge(5).astype(np.float32)
    return u


# ------------------------------------------------------------------------------------------- the model
CELL = c06.CELL                                   # pitcher-game x type x batter side x count
DOSE_D = ["k2", "k3", "k4", "k5"]
LOC = ["cbox", "edge"]                            # the current pitch's location (screen change 3)
BAT = ["bw_prior", "bs_prior"]                    # prior-season batter controls (screen change 3)
OTHER = ["o_dif", "o_sum"]                        # other-type swung / taken logs, re-parameterised: o_dif = placebo (a)
BASE = OTHER + ["trip3", "pc", "p_wsf"]           # + trip, pull-selection pitch count, NOTES adaptivity control


def primary_x(loc=True):
    return ["shr"] + DOSE_D + BASE + (LOC if loc else []) + BAT


def log_x(loc=True):
    return ["l_dif", "l_sum"] + BASE + (LOC if loc else []) + BAT


def fit(s, y, xs, key, cell=CELL, B=1000, seed=6):
    """c06.fe_fit plus R05's effective n: the swings in cells where the regressor of interest `key` still varies
    (non-zero after within-cell demeaning). Columns that are constant over the sample (e.g. prior-season controls on
    2023, which has no 2022 data) are dropped and named in "_dropped"."""
    cols = list(dict.fromkeys([y] + xs))
    t = s.dropna(subset=cols)
    drop = [c for c in xs if c != key and float(np.nanstd(t[c].to_numpy(float))) == 0.0]
    xs = [c for c in xs if c not in drop]
    r = c06.fe_fit(t, y, xs, cell=cell, B=B, seed=seed)
    c = t.groupby(cell, sort=False, observed=True).ngroup().to_numpy()
    x = t[key].to_numpy(float); xd = x - pd.Series(x).groupby(c).transform("mean").to_numpy()
    r["_eff"] = int((np.abs(xd) > 1e-9).sum()); r["_dropped"] = drop
    return r


def fmt(r, name, scale=100.0):
    e, lo, hi, se = r[name]
    return f"{e * scale:+.2f} [{lo * scale:+.2f}, {hi * scale:+.2f}] (se {se * scale:.2f}; eff n {r['_eff']:,} of {r['_n']:,}; games {r['_games']:,})"


# -------------------------------------------------------------------------------------- the frozen reads
PASS_PRIMARY = -0.015      # share coefficient (all swung minus all taken, same dose) at most -1.5 whiff points
PASS_SECONDARY = -0.007    # log half-gap at most -0.7 whiff points per log unit
NB_BAND = 0.010            # the screen's literal neighbour band (change 5c): interval within +-1.0. Reported, NOT gating:
                           # one season's neighbour se is about 0.7 points, so the interval is about +-1.37 wide and the
                           # band fails with probability near 1 even when the true neighbour term is zero (DEV-RESULT).
                           # Gating rule instead: c06.neighbour_ok, the lead's C06 rule (4 Dec 2026), on the half-gap scale.


def analyze(d, loc=True, B=1000, seed=6):
    """Every frozen read on one season's built frame. `loc` False drops the current-pitch location controls (the
    pre-registered fallback when the location gates fail)."""
    R = {}
    s = base_units(d)
    u = dose_units(s)
    R["n_units"], R["n_dose1"] = len(s), len(u)
    R["primary"] = fit(u, "whiff", primary_x(loc), "shr", B=B, seed=seed)                # primary + placebo (a)
    R["secondary"] = fit(s, "whiff", log_x(loc), "l_dif", B=B, seed=seed)               # S1 log half-gap
    t2 = s[s.trip.eq(2)]
    R["future"] = fit(t2, "whiff", log_x(loc) + ["f_dif", "f_sum"], "f_dif", B=B, seed=seed)        # placebo (b)
    R["neighbour"] = fit(s, "whiff", log_x(loc) + ["nb_dif", "nb_sum"], "nb_dif", B=B, seed=seed)  # placebo (c)
    # S2: middle-of-box robustness. Earlier looks restricted to the middle of the box; dose dummies on that count;
    # non-middle looks at the type enter as log1p(count) so the share compares like with like.
    s["m_n"] = s.m_sw + s.m_tk; s["l_nonmid"] = np.log1p((s.dose - s.m_n).clip(lower=0)).astype(np.float32)
    um = dose_units(s, dose="m_n", sw="m_sw")
    R["mid"] = fit(um, "whiff", primary_x(loc) + ["l_nonmid"], "shr", B=B, seed=seed)
    # Descriptive: four categories of earlier looks (shares; reference taken outside the box), same dose cells.
    u["s_swin"] = u.d_swin / u.dose; u["s_swout"] = (u.d_sw - u.d_swin) / u.dose; u["s_tkin"] = u.d_tkin / u.dose
    R["cats"] = fit(u, "whiff", ["s_swin", "s_swout", "s_tkin"] + primary_x(loc)[1:], "s_swin", B=B, seed=seed)
    R["cat_share"] = {k: float(v) for k, v in zip(["swung-in", "swung-out", "taken-in", "taken-out"],
                      np.array([u.d_swin.sum(), (u.d_sw - u.d_swin).sum(), u.d_tkin.sum(), (u.d_tk - u.d_tkin).sum()]) / u.dose.sum())}
    # Descriptive robustness: no batter controls.
    R["nobat"] = fit(u, "whiff", [c for c in primary_x(loc) if c not in BAT], "shr", B=B, seed=seed)
    return R


def ratio(R):
    """S3: per-log-unit slope of swung looks over taken looks, from the secondary model (b_sw = l_sum + l_dif,
    b_tk = l_sum - l_dif). Point value, bootstrap 2.5/50/97.5 percentiles, and the share of draws with b_tk >= 0
    (where the ratio is undefined in sign)."""
    f = R["secondary"]; n = f["_names"]; D = f["_draws"]
    bs = f["l_sum"][0] + f["l_dif"][0]; bt = f["l_sum"][0] - f["l_dif"][0]
    dsw = D[:, n.index("l_sum")] + D[:, n.index("l_dif")]; dtk = D[:, n.index("l_sum")] - D[:, n.index("l_dif")]
    ok = dtk < 0; q = np.percentile(dsw[ok] / dtk[ok], [2.5, 50, 97.5]) if ok.any() else [np.nan] * 3
    return {"b_sw": bs, "b_tk": bt, "ratio": bs / bt if bt != 0 else np.nan, "q": q, "tk_nonneg": float(1 - ok.mean())}


def verdict(R):
    """The frozen pass rule.

    PASS needs all of:
      primary share coefficient <= -0.015 and its 95% bootstrap interval below zero;
      secondary log half-gap negative (same sign as the primary);
      placebo (a) other-type half-gap NOT (negative with interval below zero);
      placebo (b) future-diet half-gap NOT (negative with interval below zero); a positive one is reported, not failed;
      placebo (c) neighbour half-gap passes c06.neighbour_ok against the hitter's own half-gap in the same model: it
                  fails only if it has the SAME sign as the own half-gap and at least half its size (the lead's C06
                  rule). The screen's literal band (interval within +-1.0) is printed beside it, not gating.
    """
    p = R["primary"]["shr"]; s = R["secondary"]["l_dif"]
    a = R["primary"]["o_dif"]; b = R["future"]["f_dif"]; c = R["neighbour"]["nb_dif"]
    g = {"primary <= -1.5 pts": p[0] <= PASS_PRIMARY, "primary interval below 0": p[2] < 0,
         "secondary same sign (negative)": s[0] < 0,
         "placebo (a) other types not significantly negative": not (a[2] < 0),
         "placebo (b) future diet not significantly negative": not (b[2] < 0),
         "placebo (c) neighbour not same sign with >= half the own size": c06.neighbour_ok(R["neighbour"]["l_dif"][0], c[0])}
    sec = {"secondary <= -0.7": s[0] <= PASS_SECONDARY, "secondary interval below 0": s[2] < 0}
    band = (c[1] >= -NB_BAND) and (c[2] <= NB_BAND)
    return {"gates": g, "pass": all(g.values()), "secondary_gates": sec, "secondary_pass": all(sec.values()), "nb_band_literal": band}
