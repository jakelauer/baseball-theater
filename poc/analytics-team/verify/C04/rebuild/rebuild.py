"""Blind rebuild of C04 (the retreat) from PREREG.md prose only.

Runs on Statcast 2023 and 2024 (development seasons). Never opens 2025/2026,
never reads the builder's code or frozen files. Cells are rebuilt from the prose
rule (pooled 2023-2024 home-run rate strictly between 2% and 98%).

Usage (from worktree root):
    python3 poc/analytics-team/verify/C04/rebuild/rebuild.py [--boot 1000]
"""
import argparse
import sys

import numpy as np
import pandas as pd

PITCH = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
GROUPS = {
    **{t: 0 for t in ("FF", "SI", "FC", "FA")},
    **{t: 1 for t in ("SL", "ST", "SV", "CU", "KC", "CS")},
    **{t: 2 for t in ("CH", "FS", "FO", "SC", "KN", "EP")},
}
OUT_EVENTS = {"field_out", "sac_fly", "double_play", "sac_fly_double_play", "triple_play", "force_out", "grounded_into_double_play"}
COLS = ["game_pk", "game_date", "pitcher", "at_bat_number", "pitch_number", "pitch_type", "balls", "strikes", "stand",
        "outs_when_up", "on_1b", "on_2b", "on_3b", "events", "launch_speed", "launch_angle", "hc_x", "hc_y",
        "home_team", "inning_topbot", "post_bat_score", "post_fld_score"]
HALF = 32.0
K_OWN = 50.0
K_SHIFT = 200.0
WIN = 15


def load(year):
    d = pd.read_parquet(PITCH + f"{year}.parquet", columns=COLS)
    d["grp"] = d["pitch_type"].map(GROUPS).fillna(-1).astype(np.int8)
    d["game_date"] = pd.to_datetime(d["game_date"])
    for c in ("balls", "strikes", "outs_when_up", "at_bat_number", "pitch_number"):
        d[c] = d[c].astype(np.int16)
    d["pitcher"] = d["pitcher"].astype(np.int32)
    d["game_pk"] = d["game_pk"].astype(np.int32)
    d = d.sort_values(["game_pk", "at_bat_number", "pitch_number"], kind="mergesort").reset_index(drop=True)
    # bases and outs at the START of the PA: take the PA's first pitch
    bases = (d["on_1b"].notna().astype(np.int8) + 2 * d["on_2b"].notna().astype(np.int8) + 4 * d["on_3b"].notna().astype(np.int8))
    d["bases"] = bases.groupby([d["game_pk"], d["at_bat_number"]]).transform("first").astype(np.int8)
    d["side"] = (d["stand"] == "L").astype(np.int8)
    d["season"] = np.int16(year)
    return d.drop(columns=["on_1b", "on_2b", "on_3b", "stand"])


def add_time(cur, prev):
    """Day index: this season's first day = 0; last season's final day = -1."""
    first = cur["game_date"].min()
    cur["t"] = (cur["game_date"] - first).dt.days.astype(np.int32)
    if prev is not None:
        last = prev["game_date"].max()
        prev["t"] = ((prev["game_date"] - last).dt.days - 1).astype(np.int32)


def excl_cum(daily, keys, vals):
    """Cumulative sum over earlier days within keys, excluding the current day row."""
    cs = daily.groupby(keys, sort=False)[vals].cumsum()
    return cs - daily[vals]


def norm(cur, prev):
    """Return (n,3) expected share of each group for grouped pitches of cur (NaN where undefined)."""
    add_time(cur, prev)
    hist = pd.concat([prev, cur], ignore_index=True) if prev is not None else cur
    g = hist[hist["grp"] >= 0][["pitcher", "balls", "strikes", "side", "outs_when_up", "bases", "t", "grp"]].copy()
    oh = ["g0", "g1", "g2"]
    for k in range(3):
        g[oh[k]] = (g["grp"] == k).astype(np.float64)
    g["n"] = 1.0
    w = np.exp2(g["t"].to_numpy() / HALF)

    # 1. own decayed share by count and side
    gw = g[["pitcher", "balls", "strikes", "side", "t"]].copy()
    for c in oh + ["n"]:
        gw[c] = g[c].to_numpy() * w
    kown = ["pitcher", "balls", "strikes", "side"]
    dly = gw.groupby(kown + ["t"], sort=True)[oh + ["n"]].sum().reset_index()
    ex = excl_cum(dly, kown, oh + ["n"])
    dec = np.exp2(-dly["t"].to_numpy() / HALF)
    own = dly[kown + ["t"]].copy()
    for c in oh + ["n"]:
        own["o_" + c] = ex[c].to_numpy() * dec

    # league share by count and side (earlier days, this season + last, undecayed)
    kl = ["balls", "strikes", "side"]
    ld = g.groupby(kl + ["t"], sort=True)[oh + ["n"]].sum().reset_index()
    lx = excl_cum(ld, kl, oh + ["n"])
    lg = ld[kl + ["t"]].copy()
    for c in oh:
        lg["L_" + c] = lx[c].to_numpy() / lx["n"].to_numpy()

    # 2. league base-out shift: share by count/outs/bases minus share by count, shrunk to 0 with 200
    kb = ["balls", "strikes", "outs_when_up", "bases"]
    bd = g.groupby(kb + ["t"], sort=True)[oh + ["n"]].sum().reset_index()
    bx = excl_cum(bd, kb, oh + ["n"])
    bo = bd[kb + ["t"]].copy()
    bo["nb"] = bx["n"].to_numpy()
    for c in oh:
        bo["B_" + c] = bx[c].to_numpy() / bx["n"].to_numpy()
    kc = ["balls", "strikes"]
    cd = g.groupby(kc + ["t"], sort=True)[oh + ["n"]].sum().reset_index()
    cx = excl_cum(cd, kc, oh + ["n"])
    co = cd[kc + ["t"]].copy()
    for c in oh:
        co["C_" + c] = cx[c].to_numpy() / cx["n"].to_numpy()

    q = cur[["pitcher", "balls", "strikes", "side", "outs_when_up", "bases", "t"]]
    q = q.merge(own, on=kown + ["t"], how="left").merge(lg, on=kl + ["t"], how="left")
    q = q.merge(bo, on=kb + ["t"], how="left").merge(co, on=kc + ["t"], how="left")
    assert len(q) == len(cur)
    exp = np.empty((len(cur), 3))
    shr = q["nb"].to_numpy() / (q["nb"].to_numpy() + K_SHIFT)
    for k, c in enumerate(oh):
        L = q["L_" + c].to_numpy()
        S = np.nan_to_num(q["o_" + c].to_numpy())
        N = np.nan_to_num(q["o_n"].to_numpy())
        ownsh = (S + K_OWN * L) / (N + K_OWN)
        shift = np.nan_to_num(shr * (q["B_" + c].to_numpy() - q["C_" + c].to_numpy()))
        exp[:, k] = ownsh + shift
    return exp


def season_frame(year, prev_year):
    cur = load(year)
    prev = load(prev_year) if prev_year else None
    exp = norm(cur, prev)
    del prev
    cur["e0"], cur["e1"], cur["e2"] = exp[:, 0], exp[:, 1], exp[:, 2]
    return cur


def triggers_and_windows(d):
    """Build per-trigger rows with post/pre windows and the other-team window."""
    d = d.copy()
    d["last"] = d["events"].notna()
    G = d[d["grp"] >= 0].copy()
    G = G.sort_values(["game_pk", "pitcher", "at_bat_number", "pitch_number"], kind="mergesort").reset_index(drop=True)
    E = G[["e0", "e1", "e2"]].to_numpy()
    grp = G["grp"].to_numpy()
    dev = -E.copy()
    dev[np.arange(len(G)), grp] += 1.0        # dev[i,k] = 1[grp==k] - expected share k
    valid = np.isfinite(dev).all(axis=1)
    key = G["game_pk"].to_numpy().astype(np.int64) * 10_000_000 + G["pitcher"].to_numpy()
    start = np.r_[0, np.flatnonzero(key[1:] != key[:-1]) + 1]
    gid = np.repeat(np.arange(len(start)), np.diff(np.r_[start, len(G)]))
    gstart = start[gid]
    gend = np.r_[start[1:], len(G)][gid]
    pos = np.arange(len(G))
    devz = np.where(valid[:, None], dev, 0.0)
    cs = np.vstack([np.zeros((1, 3)), np.cumsum(devz, axis=0)])
    cv = np.r_[0, np.cumsum(valid.astype(np.int64))]
    # first grouped pitch of this pitcher in this PA
    pakey = key * 1000 + G["at_bat_number"].to_numpy()
    pa_first = pd.Series(pos).groupby(pakey).transform("min").to_numpy()

    trig = (G["last"].to_numpy() & G["outs_when_up"].isin([0, 1]).to_numpy()
            & (G["launch_speed"].to_numpy() >= 100) & (G["launch_angle"].to_numpy() >= 15) & (G["launch_angle"].to_numpy() <= 45))
    ev = G["events"].to_numpy()
    hr = ev == "home_run"
    lo = np.isin(ev, list(OUT_EVENTS))
    ti = np.flatnonzero(trig & (hr | lo))
    g_t = grp[ti]
    a0, a1 = ti + 1, np.minimum(ti + 1 + WIN, gend[ti])
    npost = cv[a1] - cv[a0]
    post = (cs[a1, g_t] - cs[a0, g_t]) / np.maximum(npost, 1)
    p1 = pa_first[ti]
    p0 = np.maximum(gstart[ti], p1 - WIN)
    npre = cv[p1] - cv[p0]
    pre = (cs[p1, g_t] - cs[p0, g_t]) / np.maximum(npre, 1)
    T = G.iloc[ti][["game_pk", "season", "pitcher", "at_bat_number", "launch_speed", "launch_angle", "hc_x", "hc_y",
                    "home_team", "inning_topbot", "post_bat_score", "post_fld_score", "side"]].reset_index(drop=True)
    T["grp"] = g_t
    T["hr"] = hr[ti].astype(np.int8)
    T["npost"], T["post_dev"] = npost, post
    T["npre"], T["pre_dev"] = npre, np.where(npre > 0, pre, 0.0)
    T["pcount"] = ti - gstart[ti] + 1      # grouped pitches through the trigger (inclusive)

    # other team's pitchers: next 15 grouped pitches the other team throws after the trigger
    G["fteam"] = (G["inning_topbot"] == "Bot").astype(np.int64)   # 1 = away team pitching
    O = G[["game_pk", "fteam", "at_bat_number", "pitch_number"]].copy()
    O["i"] = pos
    O = O.sort_values(["game_pk", "fteam", "at_bat_number", "pitch_number"], kind="mergesort")
    oi = O["i"].to_numpy()
    okey = O["game_pk"].to_numpy() * 2 + O["fteam"].to_numpy()
    ocomp = okey * 1000 + O["at_bat_number"].to_numpy()
    ocs = np.vstack([np.zeros((1, 3)), np.cumsum(devz[oi], axis=0)])
    ocv = np.r_[0, np.cumsum(valid[oi].astype(np.int64))]
    tkey = G["game_pk"].to_numpy()[ti].astype(np.int64) * 2 + (1 - G["fteam"].to_numpy()[ti])
    s = np.searchsorted(ocomp, tkey * 1000 + G["at_bat_number"].to_numpy()[ti], side="right")
    oend = np.searchsorted(okey, tkey, side="right")
    e = np.minimum(s + WIN, oend)
    e = np.maximum(e, s)
    nother = ocv[e] - ocv[s]
    T["nother"] = nother
    T["other_dev"] = (ocs[e, g_t] - ocs[s, g_t]) / np.maximum(nother, 1)
    # if the norm was undefined (2023 opening day) on the trigger day, drop
    T["ok"] = valid[ti]
    return T


def spray_bin(T):
    a = np.degrees(np.arctan2(T["hc_x"] - 125.42, 198.27 - T["hc_y"]))
    left = T["side"] == 1
    pull = np.where(left, a > 15, a < -15)
    centre = np.abs(a) <= 15
    b = np.where(pull, 0, np.where(centre, 1, 2)).astype(float)
    b[T["hc_x"].isna() | T["hc_y"].isna()] = np.nan
    return b


def add_cells(T):
    T["ev_bin"] = np.floor(T["launch_speed"] / 2).astype(int)
    T["la_bin"] = np.floor(T["launch_angle"] / 3).astype(int)
    T["cell"] = T["ev_bin"] * 100 + T["la_bin"]
    sb = spray_bin(T)
    T["cell_sp"] = np.where(np.isnan(sb), -1, T["cell"] * 10 + np.nan_to_num(sb)).astype(int)
    return T


def kept_cells(T, col):
    r = T[T[col] >= 0].groupby(col)["hr"].agg(["mean", "size"])
    return set(r.index[(r["mean"] > 0.02) & (r["mean"] < 0.98)])


def design(T, parks):
    m = T["post_fld_score"] - T["post_bat_score"]
    mb = np.select([m <= -3, m <= -1, m == 0, m <= 2], [0, 1, 2, 3], 4)
    pc = T["pcount"].to_numpy()
    pb = np.select([pc < 25, pc < 50, pc < 75, pc < 100], [0, 1, 2, 3], 4)
    cols = [T["hr"].to_numpy().astype(float), T["pre_dev"].to_numpy(), (T["npre"] == 0).to_numpy().astype(float)]
    cols += [(mb == k).astype(float) for k in (0, 1, 3, 4)]
    cols += [(pb == k).astype(float) for k in (1, 2, 3, 4)]
    pk = T["home_team"].to_numpy()
    cols += [(pk == p).astype(float) for p in parks[1:]]
    cols += [(T["grp"].to_numpy() == k).astype(float) for k in range(3)]
    return np.column_stack(cols)


def cell_w(T, cellcol, mult):
    cell = T[cellcol].to_numpy()
    hr = T["hr"].to_numpy() == 1
    u, inv = np.unique(cell, return_inverse=True)
    nh = np.bincount(inv, weights=mult * hr, minlength=len(u))
    nl = np.bincount(inv, weights=mult * ~hr, minlength=len(u))
    both = (nh > 0) & (nl > 0)
    wl = np.where(both, nh / np.where(nl > 0, nl, 1), 0.0)
    return np.where(hr, both[inv].astype(float), wl[inv])


def wls_coef(X, y, w):
    sw = np.sqrt(w)
    keep = w > 0
    Xs, ys = X[keep] * sw[keep, None], y[keep] * sw[keep]
    b, *_ = np.linalg.lstsq(Xs, ys, rcond=None)
    return b[0]


def estimate(T, cellcol, ycol, ncol, X=None, boot=1000, seed=4, drop_pre=False):
    T = T.reset_index(drop=True)
    parks = sorted(T["home_team"].unique())
    if X is None:
        X = design(T, parks)
    if drop_pre:
        X = np.delete(X, [1, 2], axis=1)
    y = T[ycol].to_numpy()
    n = T[ncol].to_numpy().astype(float)
    one = np.ones(len(T))
    est = wls_coef(X, y, cell_w(T, cellcol, one) * n) * 100
    games, ginv = np.unique(T["game_pk"].to_numpy(), return_inverse=True)
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(boot):
        m = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games))[ginv].astype(float)
        bs.append(wls_coef(X, y, cell_w(T, cellcol, m) * n * m) * 100)
    bs = np.array(bs)
    return est, np.percentile(bs, 2.5), np.percentile(bs, 97.5), bs.std(), len(T), int(T["hr"].sum())


def fmt(name, r):
    return f"{name:44s} {r[0]:+6.2f} [{r[1]:+6.2f}, {r[2]:+6.2f}]  sd {r[3]:.3f}  n={r[4]} hr={r[5]}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args()
    Ts = []
    for y, p in ((2023, None), (2024, 2023)):
        d = season_frame(y, p)
        T = triggers_and_windows(d)
        del d
        print(f"{y}: raw triggers {len(T)} (hr {T.hr.sum()}), norm undefined {int((~T.ok).sum())}, "
              f"empty post {int((T.npost == 0).sum())}", flush=True)
        Ts.append(T)
    A = add_cells(pd.concat(Ts, ignore_index=True))
    A = A[A["ok"]].copy()
    ns, sp = kept_cells(A, "cell"), kept_cells(A, "cell_sp")
    print(f"cells kept: nospray {len(ns)}, spray {len(sp)} (prereg: 54, 114)")
    A2 = A[A["npost"] > 0]
    print(f"cells kept after dropping empty windows: nospray {len(kept_cells(A2, 'cell'))}, spray {len(kept_cells(A2, 'cell_sp'))}")
    spray_fill = A["cell_sp"].ge(0).mean()
    print(f"spray filled on {spray_fill:.4f} of triggers")
    P = A[A["npost"] > 0]
    out = []
    for lab, sub in (("2023", P[P.season == 2023]), ("2024", P[P.season == 2024]), ("pooled", P)):
        ssub = sub[sub["cell"].isin(ns)]
        out.append(fmt(f"A nospray {lab}", estimate(ssub, "cell", "post_dev", "npost", boot=a.boot)))
        print(out[-1], flush=True)
    for lab, sub in (("2023", P[P.season == 2023]), ("2024", P[P.season == 2024]), ("pooled", P)):
        ssub = sub[sub["cell_sp"].isin(sp)]
        out.append(fmt(f"A spray {lab}", estimate(ssub, "cell_sp", "post_dev", "npost", boot=a.boot)))
        print(out[-1], flush=True)
    ssub = P[P["cell"].isin(ns) & (P["npost"] == WIN)]
    print(fmt("robust: full 15-pitch window, pooled nospray", estimate(ssub, "cell", "post_dev", "npost", boot=a.boot)), flush=True)
    # P1 pre-trend: pre_dev on HR, without the pre covariates, triggers with a pre window
    for lab, sub in (("2023", A[A.season == 2023]), ("2024", A[A.season == 2024]), ("pooled", A)):
        ssub = sub[sub["cell"].isin(ns) & (sub["npre"] > 0)]
        print(fmt(f"P1 pre-trend {lab}", estimate(ssub, "cell", "pre_dev", "npre", boot=a.boot, drop_pre=True)), flush=True)
    # P2 other team's pitchers
    for lab, sub in (("2023", A[A.season == 2023]), ("2024", A[A.season == 2024]), ("pooled", A)):
        ssub = sub[sub["cell"].isin(ns) & (sub["nother"] > 0)]
        print(fmt(f"P2 other team {lab}", estimate(ssub, "cell", "other_dev", "nother", boot=a.boot)), flush=True)
    A.drop(columns=["inning_topbot"]).to_parquet(sys.argv[0].replace("rebuild.py", "../scratch/triggers.parquet"))


if __name__ == "__main__":
    main()
