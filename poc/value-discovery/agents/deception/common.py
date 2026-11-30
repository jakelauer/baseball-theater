"""Shared loading, split rule, stuff/location control model. Run scripts from the worktree root:
   python3 poc/value-discovery/agents/deception/sN_*.py
Pre-declared holdout (only one complete season at start): cross-fit on game-date parity.
fold 0 = game dates with even day-of-year, fold 1 = odd. A model fit on one fold is only ever applied to the other.
"""
import os
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
import numpy as np, pandas as pd
ROOT = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery"
WARDATA = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
OUT = f"{ROOT}/agents/deception"
rng_seed = 20251
COLS = ["game_date","pitch_type","release_speed","release_pos_x","release_pos_z","release_pos_y","batter","pitcher","events","description",
        "stand","p_throws","balls","strikes","pfx_x","pfx_z","plate_x","plate_z","on_1b","on_2b","on_3b","outs_when_up","vx0","vy0","vz0","ax","ay","az",
        "sz_top","sz_bot","fielder_2","release_spin_rate","release_extension","woba_value","woba_denom","launch_speed","launch_angle",
        "estimated_woba_using_speedangle","at_bat_number","pitch_number","delta_run_exp","delta_pitcher_run_exp","game_pk","inning_topbot","type","bat_score","fld_score"]
TYPES = ["FF","SI","FC","SL","ST","CH","FS","CU"]   # KC, SV, CS -> CU; rest -> OT
def load(year=2025):
    d = pd.read_parquet(f"{ROOT}/data/savant_pitch/{year}.parquet", columns=COLS)
    d = d[d.pitch_type.notna() & d.plate_x.notna() & d.release_speed.notna() & d.vx0.notna()].copy()
    d = d[~d.pitch_type.isin(["PO","UN","SC"])].copy()
    d["pt"] = d.pitch_type.replace({"KC":"CU","SV":"CU","CS":"CU"}); d.loc[~d.pt.isin(TYPES), "pt"] = "OT"
    d = d[d.delta_pitcher_run_exp.notna()].copy()
    d["rv"] = d.delta_pitcher_run_exp            # run value for the PITCHER's side, per pitch (positive = good for pitcher)
    d = d.sort_values(["game_pk","at_bat_number","pitch_number"]).reset_index(drop=True)
    doy = pd.to_datetime(d.game_date).dt.dayofyear
    d["fold"] = (doy % 2).astype(np.int8)
    d["swing"] = d.description.isin(["swinging_strike","swinging_strike_blocked","foul","foul_tip","hit_into_play","foul_bunt","missed_bunt","bunt_foul_tip"])
    d["whiff"] = d.description.isin(["swinging_strike","swinging_strike_blocked","foul_tip","missed_bunt"])
    d["hand_same"] = (d.stand == d.p_throws)
    d["px"] = np.where(d.stand == "R", d.plate_x, -d.plate_x)      # + = away from the batter... mirrored so batter side is constant
    d["pfxm"] = np.where(d.p_throws == "R", d.pfx_x, -d.pfx_x)    # + = arm-side run, mirrored for pitcher hand
    return d
def design(d):
    """Stuff + location + count features. NO outcome information. Returns float32 matrix."""
    cols = {}
    for t in TYPES + ["OT"]: cols["t_"+t] = (d.pt == t).values
    for b in range(4):
        for s in range(3): cols[f"c{b}{s}"] = ((d.balls == b) & (d.strikes == s)).values
    cols["same"] = d.hand_same.values
    sp = d.release_speed.values - 90
    px, pz = d.px.values, d.plate_z.values - 2.5
    base = {"sp": sp, "pfx": d.pfxm.values, "pfz": d.pfx_z.values, "px": px, "pz": pz, "px2": px**2, "pz2": pz**2, "pxz": px*pz,
            "spin": (d.release_spin_rate.fillna(2200).values-2200)/500, "ext": d.release_extension.fillna(6.3).values-6.3,
            "szr": ((d.plate_z - d.sz_bot)/(d.sz_top - d.sz_bot)).fillna(0.5).values}
    cols.update(base)
    for t in TYPES:
        m = (d.pt == t).values
        for k in ["sp","pfx","pfz","px","pz","px2","pz2","pxz"]: cols[f"{t}_{k}"] = m * base[k]
    for k in ["px","pz","px2","pz2","pxz"]:
        for c in ["c02","c32"]: cols[f"{c}_{k}"] = cols[c] * base[k]
    for k in ["px","pz","px2","pz2","pxz"]:
        cols[f"hs_{k}"] = cols["same"] * base[k]
    return pd.DataFrame(cols).fillna(0).astype(np.float32)
def ols(X, y, lam=1e-3):
    Xm = np.asarray(X, dtype=np.float64); A = Xm.T @ Xm; A[np.diag_indices_from(A)] += lam
    return np.linalg.solve(A, Xm.T @ y)
def control_rv(d, X=None, target="rv"):
    """Cross-fitted expected value of `target` given stuff/location/count (fit on the other fold)."""
    if X is None: X = design(d)
    exp = np.zeros(len(d))
    for f in (0, 1):
        tr = (d.fold != f).values; te = ~tr
        b = ols(X.values[tr], d[target].values[tr].astype(float))
        exp[te] = X.values[te].astype(np.float64) @ b
    return exp
def cluster_boot(groups_idx, stat_fn, B=500, seed=1):
    """groups_idx: array of group labels per row index handled inside stat_fn(sample_of_group_ids). Returns (est, lo, hi)."""
    rng = np.random.default_rng(seed); ug = np.unique(groups_idx)
    est = stat_fn(ug); bs = []
    for _ in range(B): bs.append(stat_fn(rng.choice(ug, len(ug), replace=True)))
    bs = np.array(bs); return est, np.nanpercentile(bs, 2.5), np.nanpercentile(bs, 97.5)

def control_target(d, X, mask, target):
    """Cross-fitted (by fold) expected `target` from stuff/location/count, fit only on rows where mask is True; NaN elsewhere."""
    out = np.full(len(d), np.nan); mask = np.asarray(mask)
    for f in (0, 1):
        tr = mask & (d.fold != f).values; te = mask & (d.fold == f).values
        b = ols(X.values[tr], d[target].values[tr].astype(float)); out[te] = X.values[te].astype(np.float64) @ b
    return out
def within_ols(df, ycol, xcols, B=400, seed=3, min_n=300, group="pitcher", demean=True):
    """Fixed-effects (within-`group`) OLS with a cluster bootstrap over `group`. Returns est, lo, hi, n_rows, n_groups."""
    cnt = df.groupby(group).size(); df = df[df[group].isin(cnt[cnt >= min_n].index)]
    Z = df[xcols + [ycol]].astype(float)
    if demean: Z = Z - Z.groupby(df[group].values).transform("mean")
    Zv = Z.values; k = len(xcols); g = df[group].values
    ug, inv = np.unique(g, return_inverse=True); S = np.zeros((len(ug), k + 1, k + 1))
    order = np.argsort(inv, kind="stable"); bounds = np.searchsorted(inv[order], np.arange(len(ug) + 1)); Zo = Zv[order]
    for i in range(len(ug)): z = Zo[bounds[i]:bounds[i + 1]]; S[i] = z.T @ z
    def beta(ix):
        s = S[ix].sum(0); return np.linalg.solve(s[:k, :k] + 1e-9 * np.eye(k), s[:k, k])
    rng = np.random.default_rng(seed); est = beta(np.arange(len(ug))); bs = np.array([beta(rng.integers(0, len(ug), len(ug))) for _ in range(B)])
    return est, np.percentile(bs, 2.5, axis=0), np.percentile(bs, 97.5, axis=0), len(df), len(ug)
