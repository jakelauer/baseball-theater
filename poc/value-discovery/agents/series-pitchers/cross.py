"""series-pitchers part 3 (headline): does draining the opponent's bullpen earlier in a series
help in game k, and does the NEXT opponent of a drained bullpen win more?

Run from the worktree root (after build.py):
    nice -n 19 python3 poc/value-discovery/agents/series-pitchers/cross.py > poc/value-discovery/agents/series-pitchers/results/cross.log

Unit: one row per team per game (focal team T batting against opponent O). Regressors describe O's
bullpen history (what T, or O's previous opponent, made it throw) and, symmetrically, T's own.
"in" = thrown in earlier games of THIS series (so caused by T's hitters); "out" = thrown against
another club before the series (not caused by T: the placebo-like contrast, and the next-opponent test).
"""
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("poc/value-discovery/agents/series-pitchers")
RNG = np.random.default_rng(20261130)
ERAS = {"all (no 2020)": lambda s: s != 2020, "fit 1998-2014": lambda s: s <= 2014, "test 2015-2025 (no 2020)": lambda s: (s >= 2015) & (s != 2020),
        "2023-2025": lambda s: s >= 2023}
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
ROWS = []


def history(tg, pg):
    """Per (gid, pitching team X): X's bullpen history before this game."""
    # X's pitching line in each game sits on X's own row as own_*
    P = tg[["gid", "team", "season", "day", "gnum", "sid", "own_pen_np", "own_n_rel", "margin", "inn", "opp_inn", "k", "rs_f", "ra_f"]].copy()
    P["tot"] = P.rs_f + P.ra_f
    P["ext"] = ((P.inn > 9) | (P.opp_inn > 9)).astype(float)
    P["one"] = 1.0
    base = P[["gid", "team", "season", "day", "gnum", "sid", "k"]].copy()
    h = base[["gid", "team"]].copy()
    agg_cols = ["own_pen_np", "own_n_rel", "margin", "ext", "one", "tot"]
    for L in [0, 1, 2, 3]:
        prev = P[["team", "season", "day", "gnum", "sid"] + agg_cols].rename(columns={"day": "pday", "gnum": "pgnum", "sid": "psid"})
        prev["day"] = prev.pday + L
        m = base.merge(prev, on=["team", "season", "day"], how="inner")
        if L == 0:
            m = m[m.pgnum < m.gnum]  # the earlier game of a doubleheader
        m["ins"] = (m.psid == m.sid)
        for nm, flag in [("in", m.ins), ("out", ~m.ins)]:
            sub = m[flag].groupby(["gid", "team"])[agg_cols].sum().rename(columns={"own_pen_np": f"{nm}{L}_np", "own_n_rel": f"{nm}{L}_rel", "margin": f"{nm}{L}_mar",
                                                                                   "ext": f"{nm}{L}_ext", "one": f"{nm}{L}_g", "tot": f"{nm}{L}_tot"}).reset_index()
            h = h.merge(sub, on=["gid", "team"], how="left")
    h = h.fillna(0.0)
    # fold a doubleheader's first game into "yesterday"
    for nm in ["in", "out"]:
        for v in ["np", "rel", "mar", "ext", "g", "tot"]:
            h[f"{nm}1_{v}"] += h[f"{nm}0_{v}"]
            h = h.drop(columns=f"{nm}0_{v}")
    # cumulative over ALL earlier games of the series, whatever the day gap
    Ps = P.sort_values(["sid", "day", "gnum"])
    gs = Ps.groupby("sid")
    cum = Ps[["gid", "team"]].copy()
    cum["cum_np"] = gs.own_pen_np.cumsum() - Ps.own_pen_np
    cum["cum_rel"] = gs.own_n_rel.cumsum() - Ps.own_n_rel
    cum["cum_mar"] = gs.margin.cumsum() - Ps.margin
    cum["cum_ext"] = gs.ext.cumsum() - Ps.ext
    cum["cum_tot"] = gs.tot.cumsum() - Ps.tot
    cum["cum_w"] = (Ps.margin > 0).groupby(Ps.sid).cumsum() - (Ps.margin > 0)
    h = h.merge(cum, on=["gid", "team"])
    # distinct relievers used in the earlier games of the series; relievers used yesterday; used on both of the last two days
    r = pg[~pg.is_st].merge(tg[["gid", "team", "opp", "day", "gnum", "opp_sid", "season"]], on=["gid", "team"])
    r = r.rename(columns={"opp": "pteam", "opp_sid": "psid"})[["gid", "pteam", "pitcher", "day", "gnum", "psid", "season"]]
    r = r.sort_values(["psid", "day", "gnum"])
    r["first"] = ~r.duplicated(["psid", "pitcher"])
    per = r.groupby(["psid", "gid"], sort=False)["first"].sum().reset_index().rename(columns={"psid": "sid"})
    # every game of the pitching team gets a row (0 new relievers after a complete game), THEN the running count is taken.
    # (A first version took the running count over reliever rows only, so a complete game in game k understated the count:
    # a measurement error tied to the outcome. Fixed here.)
    allg = tg[["gid", "team", "sid", "day", "gnum", "season"]].merge(per, on=["gid", "sid"], how="left").sort_values(["sid", "day", "gnum"])
    allg["first"] = allg["first"].fillna(0).astype(float)
    allg["cum_dist"] = allg.groupby("sid")["first"].cumsum() - allg["first"]
    h = h.merge(allg[["gid", "team", "cum_dist", "sid", "day", "gnum", "season"]], on=["gid", "team"]).sort_values(["sid", "day", "gnum"])
    pd_ = r.drop_duplicates(["pteam", "season", "pitcher", "day"])[["pteam", "season", "pitcher", "day"]]
    u = pd_.groupby(["pteam", "season", "day"]).size().rename("u").reset_index()
    nxt = pd_.assign(day=pd_.day + 1).merge(pd_, on=["pteam", "season", "pitcher", "day"])  # pitched on day and on day-1
    b = nxt.groupby(["pteam", "season", "day"]).size().rename("b2b").reset_index()
    for t_, col in [(u, "u"), (b, "b2b")]:
        t2 = t_.rename(columns={"pteam": "team"}).copy()
        t2["day"] = t2.day + 1
        h = h.merge(t2, on=["team", "season", "day"], how="left")
    h[["u", "b2b"]] = h[["u", "b2b"]].fillna(0.0)
    ins1 = h.in1_g > 0
    h["u_in"], h["u_out"] = h.u * ins1, h.u * ~ins1
    h["b2b_in"], h["b2b_out"] = h.b2b * ins1, h.b2b * ~ins1
    h["out3sum"] = h.out1_np + h.out2_np + h.out3_np
    h["in3sum"] = h.in1_np + h.in2_np + h.in3_np
    return h.drop(columns=["sid", "day", "gnum", "season"])


def demean2(M, a, b, iters=25):
    """Sweep out two sets of fixed effects by alternating projections."""
    M = M.copy()
    na, nb = a.max() + 1, b.max() + 1
    ca, cb = np.bincount(a, minlength=na)[:, None], np.bincount(b, minlength=nb)[:, None]
    for _ in range(iters):
        sa = np.zeros((na, M.shape[1]))
        np.add.at(sa, a, M)
        M -= (sa / np.maximum(ca, 1))[a]
        sb = np.zeros((nb, M.shape[1]))
        np.add.at(sb, b, M)
        M -= (sb / np.maximum(cb, 1))[b]
    return M


def fit(df, ys, xs, controls, fe=True, B=400, lincom=None):
    """OLS of each y on xs + controls, with team-season and opponent-season fixed effects (fe=True).
    Intervals: percentile bootstrap over home-team-seasons (both rows of a game stay together);
    fixed effects are swept out once, not inside each draw. Returns {y: {x: (est, lo, hi, se)}}."""
    cols = xs + controls
    M = df[ys + cols].to_numpy(float)
    if fe:
        a = pd.factorize(df.ts)[0]
        b = pd.factorize(df.os)[0]
        M = demean2(M, a, b)
    else:
        M = np.column_stack([M, np.ones(len(M))])
    Y, X = M[:, :len(ys)], M[:, len(ys):]
    cl = pd.factorize(df.hts)[0]
    nc = cl.max() + 1
    p = X.shape[1]
    XX = np.zeros((nc, p, p))
    XY = np.zeros((nc, p, len(ys)))
    order = np.argsort(cl, kind="stable")
    bounds = np.searchsorted(cl[order], np.arange(nc + 1))
    for c in range(nc):
        ix = order[bounds[c]:bounds[c + 1]]
        XX[c] = X[ix].T @ X[ix]
        XY[c] = X[ix].T @ Y[ix]
    beta = np.linalg.lstsq(XX.sum(0), XY.sum(0), rcond=None)[0]
    draws = np.empty((B, p, len(ys)))
    for i in range(B):
        w = np.bincount(RNG.integers(0, nc, nc), minlength=nc).astype(float)
        draws[i] = np.linalg.lstsq(np.tensordot(w, XX, 1), np.tensordot(w, XY, 1), rcond=None)[0]
    out = {}
    for j, y in enumerate(ys):
        out[y] = {}
        for i, x in enumerate(xs):
            lo, hi = np.percentile(draws[:, i, j], [2.5, 97.5])
            out[y][x] = (beta[i, j], lo, hi, draws[:, i, j].std())
        for nm, wts in (lincom or {}).items():
            idx = [xs.index(k_) for k_ in wts]
            wv = np.array(list(wts.values()))
            d = draws[:, idx, j] @ wv
            lo, hi = np.percentile(d, [2.5, 97.5])
            out[y][nm] = (beta[idx, j] @ wv, lo, hi, d.std())
    return out


def show(title, era, n, res, scale=None, keep=None):
    scale = scale or {}
    for y, d in res.items():
        for x, (e, lo, hi, se) in d.items():
            if keep and x not in keep:
                continue
            s = scale.get(x, 1.0)
            ROWS.append(dict(model=title, era=era, n=n, outcome=y, term=x, unit=s, est=e * s, lo=lo * s, hi=hi * s, se=se * s, mde80=2.8 * se * s))
            print(f"  [{era}] {y:>10s} ~ {x:<22s} x{s:<4g} {e * s:+.5f} ({lo * s:+.5f}, {hi * s:+.5f})  se {se * s:.5f}  detectable@80% {2.8 * se * s:.5f}")


def main():
    tg = pd.read_parquet(D / "scratch/tg.parquet")
    pg = pd.read_parquet(D / "scratch/pg.parquet")
    h = history(tg, pg)
    hv = [c for c in h.columns if c not in ("gid", "team")]
    t = tg.merge(h.rename(columns={c: "own_h_" + c for c in hv}), on=["gid", "team"])
    t = t.merge(h.rename(columns={"team": "opp", **{c: "opp_h_" + c for c in hv}}), on=["gid", "opp"])
    t["hts"] = t.hometeam + t.season.astype(str)
    t = t[t.win.notna()].copy()
    # season quality with this series left out (used only in the no-fixed-effects spec)
    for side, key, sid in [("t", "ts", "sid"), ("o", "os", "opp_sid")]:
        rs = "rs_f" if side == "t" else "ra_f"
        ra = "ra_f" if side == "t" else "rs_f"
        tot = t.groupby(key)[[rs, ra]].transform("sum")
        n = t.groupby(key)[rs].transform("size")
        ser = t.groupby([key, sid])[[rs, ra]].transform("sum")
        ns = t.groupby([key, sid])[rs].transform("size")
        t[f"{side}_rs_x"] = (tot[rs] - ser[rs]) / (n - ns)
        t[f"{side}_ra_x"] = (tot[ra] - ser[ra]) / (n - ns)
    # park run index: runs per game (both clubs) at this site this season, this series left out
    t["tot_runs"] = t.rs_f + t.ra_f
    ps = t.site + t.season.astype(str)
    pt, pn = t.groupby(ps).tot_runs.transform("sum"), t.groupby(ps).tot_runs.transform("size")
    st_, sn = t.groupby([ps, "sid"]).tot_runs.transform("sum"), t.groupby([ps, "sid"]).tot_runs.transform("size")
    t["park_x"] = ((pt - st_) / (pn - sn).clip(lower=1)).where(pn - sn >= 20, t.tot_runs.mean())
    t["r_pen"] = t.rs_f - t.r_st
    t["k2"], t["k3"], t["k4"] = (t.k == 2) * 1.0, (t.k == 3) * 1.0, (t.k >= 4) * 1.0
    for c in ["lu_q", "lu_pat", "opp_lu_q", "opp_lu_pat", "lu_bb", "lu_so"]:
        t[c] = t[c].fillna(0.0)
    print("rows", len(t), " share with an earlier game in the series yesterday:", round((t.opp_h_in1_g > 0).mean(), 3), " two days ago:", round((t.opp_h_in2_g > 0).mean(), 3),
          " three:", round((t.opp_h_in3_g > 0).mean(), 3))
    print("opp bullpen pitches yesterday, in-series games: mean", round(t.loc[t.opp_h_in1_g > 0, "opp_h_in1_np"].mean(), 1), "sd", round(t.loc[t.opp_h_in1_g > 0, "opp_h_in1_np"].std(), 1),
          "; relief appearances mean", round(t.loc[t.opp_h_in1_g > 0, "opp_h_in1_rel"].mean(), 2), "sd", round(t.loc[t.opp_h_in1_g > 0, "opp_h_in1_rel"].std(), 2))
    print("pitches per relief appearance:", round(t.own_pen_np.sum() / t.own_n_rel.sum(), 2))
    t.to_parquet(D / "scratch/model.parquet", index=False)

    # controls shared by every model: home, game number, how the earlier games went (margins, extra innings, games played) for both
    # "in" and "out" games at each lag, both starters' out-of-game quality, both lineups' out-of-game quality and patience.
    # Margins are from T's view. T's in-series margins are minus O's; T's out-of-series margins are its own.
    V = ("mar", "ext", "g", "tot")  # margin, extra innings, a game was played, total runs (the run environment of the earlier games)
    hist_c = [f"opp_h_in{L}_{v}" for L in (1, 2, 3) for v in V] + [f"opp_h_out{L}_{v}" for L in (1, 2, 3) for v in V] + \
             [f"own_h_out{L}_{v}" for L in (1, 2, 3) for v in V]
    base_c = ["home", "k2", "k3", "k4", "st_q", "own_st_q", "lu_q", "lu_pat", "opp_lu_q", "opp_lu_pat", "park_x"]
    C = base_c + hist_c + ["opp_h_cum_w"]
    qual = ["t_rs_x", "t_ra_x", "o_rs_x", "o_ra_x"]
    Y = ["win", "rs_f", "r_late", "r_79", "r_pen", "r_st"]
    np_terms = [f"{s}_h_{io}{L}_np" for s in ("opp", "own") for io in ("in", "out") for L in (1, 2, 3)]
    sc10 = {x: 10.0 for x in np_terms}

    for era, f in ERAS.items():
        d = t[f(t.season)]
        print(f"\n################ {era}: n = {len(d)} team-games ################")
        # M1: bullpen pitches by day lag, in-series and out-of-series, opponent's pen and own pen
        lc = {"IN sum lags1-3 (opp pen)": {f"opp_h_in{L}_np": 1.0 for L in (1, 2, 3)}, "OUT sum lags1-3 (opp pen)": {f"opp_h_out{L}_np": 1.0 for L in (1, 2, 3)},
              "IN sum, symmetric (opp-own)/2": {**{f"opp_h_in{L}_np": 0.5 for L in (1, 2, 3)}, **{f"own_h_in{L}_np": -0.5 for L in (1, 2, 3)}},
              "OUT sum, symmetric (opp-own)/2": {**{f"opp_h_out{L}_np": 0.5 for L in (1, 2, 3)}, **{f"own_h_out{L}_np": -0.5 for L in (1, 2, 3)}},
              "IN lag1 symmetric": {"opp_h_in1_np": 0.5, "own_h_in1_np": -0.5}, "OUT lag1 symmetric": {"opp_h_out1_np": 0.5, "own_h_out1_np": -0.5},
              "ALL lag1 (in+out avg, opp pen)": {"opp_h_in1_np": 0.5, "opp_h_out1_np": 0.5},
              # per-game effect of 10 more opposing bullpen pitches in EVERY game, on the team's later games in the same series:
              # each lag weighted by the share of games that have an in-series game at that lag
              "IN exposure-weighted (opp pen)": {f"opp_h_in{L}_np": float((d[f"opp_h_in{L}_g"] > 0).mean()) for L in (1, 2, 3)},
              "OUT exposure-weighted (opp pen)": {f"opp_h_out{L}_np": float((d[f"opp_h_out{L}_g"] > 0).mean()) for L in (1, 2, 3)}}
        print("   exposure weights (share of games with an in-series game at lag 1/2/3):", [round(float((d[f"opp_h_in{L}_g"] > 0).mean()), 3) for L in (1, 2, 3)],
              " out-of-series:", [round(float((d[f"opp_h_out{L}_g"] > 0).mean()), 3) for L in (1, 2, 3)])
        sc = {**sc10, **{k_: 10.0 for k_ in lc}}
        print("M1 two-way fixed effects: per 10 bullpen pitches, by day lag")
        res = fit(d, Y, np_terms, C, fe=True, lincom=lc)
        show("M1 pitches by lag, FE", era, len(d), res, sc)
        print("M1b same, no fixed effects, season quality with this series left out")
        res = fit(d, ["win", "rs_f", "r_late"], np_terms, C + qual, fe=False, lincom=lc)
        show("M1b pitches by lag, quality controls", era, len(d), res, sc, keep=list(lc))
        print("M1c FE, WITHOUT the earlier-games margin controls (shows the trap in the cross-game form)")
        Cn = [c for c in C if not c.endswith("_mar") and not c.endswith("_tot") and c != "opp_h_cum_w"]
        res = fit(d, ["win", "rs_f"], np_terms, Cn, fe=True, lincom=lc)
        show("M1c pitches by lag, FE, no margin controls", era, len(d), res, sc, keep=list(lc))

        # M2: relief appearances by lag
        rel_terms = [x.replace("_np", "_rel") for x in np_terms]
        lcr = {k_: {a.replace("_np", "_rel"): b for a, b in v.items()} for k_, v in lc.items()}
        print("M2 FE: per extra relief appearance, by day lag (pitches not held fixed)")
        res = fit(d, ["win", "rs_f", "r_late"], rel_terms, C, fe=True, lincom=lcr)
        show("M2 relief appearances by lag, FE", era, len(d), res, keep=["opp_h_in1_rel", "opp_h_in2_rel", "opp_h_in3_rel", "opp_h_out1_rel"] + list(lcr))

        # M3: series-cumulative versions (games 2+ only), with the pre-series three-day load as the contrast
        d2 = d[d.k >= 2]
        for nm, term, s in [("bullpen pitches in earlier games of the series (per 10)", "cum_np", 10.0), ("relief appearances in earlier games", "cum_rel", 1.0),
                            ("distinct relievers used in earlier games", "cum_dist", 1.0)]:
            xs = [f"opp_h_{term}", f"own_h_{term}"]
            res = fit(d2, Y, xs, base_c + ["opp_h_cum_mar", "opp_h_cum_ext", "opp_h_cum_w", "opp_h_cum_tot"], fe=True, lincom={"symmetric (opp-own)/2": {xs[0]: 0.5, xs[1]: -0.5}})
            print(f"M3 FE, games 2+ (n={len(d2)}): {nm}")
            show(f"M3 cumulative: {nm}", era, len(d2), res, {xs[0]: s, xs[1]: s, "symmetric (opp-own)/2": s})
        # M3g: does it concentrate in game 3+ ?
        d3 = d[d.k >= 3]
        xs = ["opp_h_cum_np", "own_h_cum_np"]
        res = fit(d3, ["win", "rs_f", "r_late"], xs, base_c + ["opp_h_cum_mar", "opp_h_cum_ext", "opp_h_cum_w", "opp_h_cum_tot"], fe=True, lincom={"symmetric (opp-own)/2": {xs[0]: 0.5, xs[1]: -0.5}})
        print(f"M3g FE, games 3+ only (n={len(d3)}): cumulative bullpen pitches per 10")
        show("M3g cumulative pitches, games 3+", era, len(d3), res, {xs[0]: 10.0, xs[1]: 10.0, "symmetric (opp-own)/2": 10.0})

        # M4: arms unavailable: relievers who pitched yesterday / on both of the last two days
        xs = [f"{s}_h_{v}" for s in ("opp", "own") for v in ("u_in", "u_out", "b2b_in", "b2b_out")]
        lcu = {"b2b symmetric, in": {"opp_h_b2b_in": 0.5, "own_h_b2b_in": -0.5}, "b2b symmetric, out": {"opp_h_b2b_out": 0.5, "own_h_b2b_out": -0.5},
               "used-yesterday symmetric, in": {"opp_h_u_in": 0.5, "own_h_u_in": -0.5}, "used-yesterday symmetric, out": {"opp_h_u_out": 0.5, "own_h_u_out": -0.5}}
        res = fit(d, ["win", "rs_f", "r_late"], xs, C, fe=True, lincom=lcu)
        print("M4 FE: per reliever who pitched yesterday (u) and per reliever who pitched on both of the last two days (b2b)")
        show("M4 relievers used yesterday / back-to-back", era, len(d), res, keep=xs[:4] + list(lcu))

        # M5: next opponent. First game of a series; the opponent's bullpen load in the previous three days was thrown against someone else.
        d1 = d[(d.k == 1)].copy()
        Cb = base_c[:1] + base_c[4:] + [f"{s}_h_out{L}_{v}" for s in ("opp", "own") for L in (1, 2, 3) for v in V]
        xs = ["opp_h_out3sum", "own_h_out3sum"]
        res = fit(d1, Y, xs, Cb, fe=True, lincom={"symmetric (opp-own)/2": {xs[0]: 0.5, xs[1]: -0.5}})
        print(f"M5 next opponent, game 1 of a series (n={len(d1)}): opponent's bullpen pitches in the previous 3 days, per 10")
        show("M5 next opponent, game 1, continuous", era, len(d1), res, {xs[0]: 10.0, xs[1]: 10.0, "symmetric (opp-own)/2": 10.0})
        d12 = d[(d.k <= 2)].copy()
        # quintiles of load within season, among game-1 rows where the opponent played on each of the last 3 days
        dq = d1[(d1.opp_h_out1_g > 0) & (d1.opp_h_out2_g > 0) & (d1.opp_h_out3_g > 0)].copy()
        dq["q"] = dq.groupby("season").opp_h_out3sum.transform(lambda v: pd.qcut(v.rank(method="first"), 5, labels=False))
        dq["top"], dq["bot"] = (dq.q == 4) * 1.0, (dq.q == 0) * 1.0
        dq["q1"], dq["q2"], dq["q3"] = (dq.q == 1) * 1.0, (dq.q == 2) * 1.0, (dq.q == 3) * 1.0
        res = fit(dq, Y, ["top", "q1", "q2", "q3"], [c for c in Cb if not c.startswith("opp_h_out") or not c.endswith("_g")] + ["own_h_out3sum"], fe=True)
        print(f"M5q top quintile of the opponent's 3-day bullpen load against the bottom quintile (n={len(dq)}; load top {dq.loc[dq.q == 4, 'opp_h_out3sum'].mean():.0f} vs bottom"
              f" {dq.loc[dq.q == 0, 'opp_h_out3sum'].mean():.0f} pitches); raw win% top {dq.loc[dq.q == 4, 'win'].mean():.4f} bottom {dq.loc[dq.q == 0, 'win'].mean():.4f};"
              f" raw runs top {dq.loc[dq.q == 4, 'rs_f'].mean():.3f} bottom {dq.loc[dq.q == 0, 'rs_f'].mean():.3f}")
        show("M5q next opponent, top vs bottom quintile", era, len(dq), res, keep=["top"])
        del d12

        # M6: the starter side. Does O's manager ride the game-k starter after a drained pen, and where do T's runs come from?
        res = fit(d, ["pa_st", "np_st", "pen_np", "n_rel", "r_st", "r_pen"], np_terms, C, fe=True,
                  lincom={"lag1 all (in+out avg)": {"opp_h_in1_np": 0.5, "opp_h_out1_np": 0.5}})
        print("M6 FE: the opposing starter's batters faced / pitches, the opposing bullpen's pitches and arms today, and T's runs off each, per 10 opp bullpen pitches")
        show("M6 starter side", era, len(d), res, {**sc10, "lag1 all (in+out avg)": 10.0}, keep=["opp_h_in1_np", "opp_h_out1_np", "lag1 all (in+out avg)"])

        # M8: leverage arms. Yesterday's in-series bullpen pitches split by whether yesterday's game was close (decided by <= 2 runs or
        # extra innings: the trusted relievers pitched) or not (mop-up arms pitched).
        d = d.copy()
        for s_ in ("opp", "own"):
            close = (d[f"{s_}_h_in1_mar"].abs() <= 2) & (d[f"{s_}_h_in1_g"] == 1)
            d[f"{s_}_in1_close"] = d[f"{s_}_h_in1_np"] * close
            d[f"{s_}_in1_blow"] = d[f"{s_}_h_in1_np"] * ((d[f"{s_}_h_in1_g"] >= 1) & ~close)
            d[f"{s_}_closeflag"] = close * 1.0
        xs = ["opp_in1_close", "opp_in1_blow", "own_in1_close", "own_in1_blow"]
        rest = [x for x in np_terms if "in1" not in x]
        res = fit(d, ["win", "rs_f", "r_late"], xs + rest, C + ["opp_closeflag"], fe=True,
                  lincom={"close, symmetric": {"opp_in1_close": 0.5, "own_in1_close": -0.5}, "not close, symmetric": {"opp_in1_blow": 0.5, "own_in1_blow": -0.5}})
        print("M8 FE: yesterday's in-series bullpen pitches after a close game (leverage arms) vs after a game decided by 3+ (mop-up arms), per 10")
        show("M8 close vs blowout drain", era, len(d), res, {**{x: 10.0 for x in xs}, "close, symmetric": 10.0, "not close, symmetric": 10.0},
             keep=xs[:2] + ["close, symmetric", "not close, symmetric"])

        # M9: the lineup's patience measured in other games (per 0.1 pitches per PA), within team-season and opponent-season
        d["lu_pat01"] = d.lu_pat * 10.0
        res = fit(d, ["win", "rs_f", "pen_np", "np_seen", "n_pit"], ["lu_pat01"], ["home", "st_q", "own_st_q", "lu_q", "opp_lu_q", "opp_lu_pat", "park_x"], fe=True)
        print("M9 FE: out-of-sample lineup patience, +0.1 pitches per PA, within team-season (game-to-game changes in who is in the lineup)")
        show("M9 lineup patience within team-season", era, len(d), res)
        res = fit(d, ["win", "rs_f", "pen_np", "np_seen", "n_pit"], ["lu_pat01"], ["home", "st_q", "own_st_q", "lu_q", "opp_lu_q", "opp_lu_pat", "park_x", "lu_bb", "lu_so"], fe=True)
        print("M9b same, also holding the lineup's out-of-sample walk rate and strikeout rate (patience that is not walks or strikeouts)")
        show("M9b lineup patience, walk and strikeout rates held", era, len(d), res)

        # M7: extra innings yesterday (same series) as a shock to BOTH bullpens: total runs today. Sample: yesterday's game was tied or decided by 1 run.
        dx = d[(d.opp_h_in1_g == 1) & (d.opp_h_in1_mar.abs() <= 1) & (d.home == 1)].copy()
        dx["both_pen"] = dx.opp_h_in1_np + dx.own_h_in1_np
        res = fit(dx, ["both_pen", "tot_runs", "r_late"], ["opp_h_in1_ext"], ["st_q", "own_st_q", "lu_q", "opp_lu_q", "k3", "k4", "park_x", "opp_h_in1_tot"], fe=True)
        e_fs = res["both_pen"]["opp_h_in1_ext"][0]
        print(f"M7 extra innings yesterday vs a one-run nine-inning game yesterday (home rows, n={len(dx)}, {int(dx.opp_h_in1_ext.sum())} after extras)")
        show("M7 extra innings shock", era, len(dx), res)
        rf = res["tot_runs"]["opp_h_in1_ext"]
        print(f"     implied runs per bullpen pitch (both pens): {rf[0] / e_fs:+.5f} ({rf[1] / e_fs:+.5f}, {rf[2] / e_fs:+.5f})")

    pd.DataFrame(ROWS).to_csv(D / "results/cross.csv", index=False)


if __name__ == "__main__":
    main()
