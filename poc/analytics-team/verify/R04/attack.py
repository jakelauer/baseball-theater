"""R04 build adversary: is the next-trip swing drop a change in the hitter, or a level / selection / diet artefact?

  python3 poc/analytics-team/verify/R04/attack.py      (development seasons 2023 and 2024 only; one core, < 1.5 GB)

The frozen primary is rebuilt through r04.build_season unchanged; every read below adds columns to the same matched
events and goes through r04.game_bootstrap (games resampled within season, 2,000 draws, seed 404).
"""
import os, sys
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pocs", "R04"))
import numpy as np, pandas as pd
import r04 as R

EXTRA = ["p_throws", "release_speed", "outs_when_up", "on_1b", "on_2b", "on_3b", "game_date", "home_team", "bat_score",
         "fld_score", "n_thruorder_pitcher"]
OUT = {}


def load(season):
    """r04.load_savant, plus development-only columns (same filter, swing, top and sort)."""
    s = pd.read_parquet(os.path.join(R.SAVANT, f"{season}.parquet"), columns=R.SAV_COLS + EXTRA)
    s = s[s.game_type == "R"].drop(columns="game_type")
    s["swing"] = R.swing_from_description(s.description.astype(object)).astype("float32")
    s["top"] = (s.inning_topbot == "Top").to_numpy()
    s = s.drop(columns=["description", "inning_topbot"])
    s["events"] = s.events.where(s.events.notna() & (s.events != ""), None)
    s["runners"] = (s.on_1b.notna().astype("int8") + s.on_2b.notna() + s.on_3b.notna()).astype("float32")
    s["on1_only2nd_open"] = (s.on_1b.notna() & s.on_2b.isna()).astype("float32")   # steal-taking situation
    s = s.drop(columns=["on_1b", "on_2b", "on_3b"])
    s["p_throws"] = s.p_throws.astype("category"); s["home_team"] = s.home_team.astype("category")
    return R._tidy(s)


def rich_residual(d):
    """Swing minus league rate by class x count x fine location (r04.fine_location_residual's grid) x platoon x
    velocity tercile within class: a much richer 'diet' model than the frozen class x count x zone."""
    xb = np.clip((d.plate_x / 0.25).round(), -8, 8)
    zb = np.clip((((d.plate_z - d.sz_bot) / (d.sz_top - d.sz_bot)) / 0.2).round(), -5, 10)
    vb = d.groupby("grp", observed=True).release_speed.transform(lambda v: pd.qcut(v, 3, labels=False, duplicates="drop"))
    dd = pd.DataFrame({"grp": d.grp, "balls": d.balls, "strikes": d.strikes, "zone": xb * 100 + zb, "swing": d.swing,
                       "plat": (d.stand.astype(str) == d.p_throws.astype(str)).astype(float), "vb": vb})
    return R.league_swing_residual(dd, extra=("plat", "vb"))


def game_tot(d, col):
    """Per (game_pk, batter): sum and count of `col` over pitches before two strikes."""
    m = (d.strikes < 2) & d[col].notna()
    return d[m].groupby(["game_pk", "batter"])[col].agg(["sum", "size"])


def season(season):
    d = load(season)
    d, e, pa = R.build_season(d, season, with_spray=True)
    d["exp_c"] = d.swing - d.r                       # the frozen baseline's expected swing (diet, coarse)
    d["r_rich"] = rich_residual(d); d["exp_rich"] = d.swing - d.r_rich
    d["inz"] = (d.zone <= 9).astype("float32").where(d.zone.notna())
    d["fb"] = (d.grp == "FB").astype("float32").where(d.grp.notna())
    d["same_hand"] = (d.stand.astype(str) == d.p_throws.astype(str)).astype("float32")
    d["edge"] = np.hypot(d.plate_x, d.plate_z - (d.sz_top + d.sz_bot) / 2).astype("float32")
    for col in ("swing", "exp_c", "r_rich", "exp_rich", "inz", "fb", "same_hand", "edge", "release_speed", "runners",
                "on1_only2nd_open", "outs_when_up"):
        e = R.attach_trip(e, pa, R.trip_means(d, col), "nx_" + col)
    e = R.attach_trip(e, pa, R.trip_means(d, "r_rich"), "pv_r_rich", "pv_ab")
    # the event PA itself, pitches before the event pitch and before two strikes (a same-PA placebo)
    last = d.events.notna()
    tm_ev = R.trip_means(d, "r", mask=~last)
    k = pd.MultiIndex.from_arrays([e.game_pk.to_numpy(), e.at_bat_number.to_numpy()])
    e["ev_pre"] = tm_ev["mean"].reindex(k).to_numpy(float)
    e["ev_balls"] = e.balls.astype(float); e["ev_strikes"] = e.strikes.astype(float)
    # all earlier trips tonight (pooled pitches) and all later trips tonight
    tm = R.trip_means(d, "r"); tm = tm.assign(sum=tm["mean"] * tm["size"])
    p2 = pa.merge(tm[["sum", "size"]].reset_index(), on=["game_pk", "at_bat_number"], how="left").fillna({"sum": 0, "size": 0})
    p2 = p2.sort_values(["game_pk", "at_bat_number"])
    g = p2.groupby(["game_pk", "batter"])
    p2["cs"] = g["sum"].cumsum() - p2["sum"]; p2["cn"] = g["size"].cumsum() - p2["size"]
    p2["ts"] = g["sum"].transform("sum"); p2["tn"] = g["size"].transform("sum")
    x = e[["game_pk", "at_bat_number"]].merge(p2[["game_pk", "at_bat_number", "cs", "cn", "ts", "tn", "sum", "size", "pv_ab", "pitcher"]],
                                              how="left", on=["game_pk", "at_bat_number"])
    e["earlier"] = np.where(x.cn > 0, x.cs / x.cn.where(x.cn > 0), np.nan)
    ln = x.tn - x.cn - x["size"]
    e["later_all"] = np.where(ln > 0, (x.ts - x.cs - x["sum"]) / ln.where(ln > 0), np.nan)
    e["first_pa"] = x.pv_ab.isna().to_numpy()
    # next-trip pitcher: same as the event pitcher or new
    nxp = e[["game_pk", "at_bat_number"]].merge(pa[["game_pk", "at_bat_number", "nx_ab"]], how="left")
    nxp = nxp.merge(pa[["game_pk", "at_bat_number", "pitcher"]].rename(columns={"at_bat_number": "nx_ab", "pitcher": "nxp"}),
                    on=["game_pk", "nx_ab"], how="left")
    e["nx_newp"] = np.where(nxp.nxp.notna(), (nxp.nxp.to_numpy() != e.pitcher.to_numpy()), np.nan)
    e["has_next"] = nxp.nx_ab.notna().to_numpy().astype(float)
    # the hitter's previous and next game this season (whole game, pitches before two strikes)
    gt = game_tot(d, "r").reset_index()
    gd = d.drop_duplicates("game_pk")[["game_pk", "game_date"]]
    gt = gt.merge(gd, on="game_pk").sort_values(["batter", "game_date", "game_pk"])
    gb = gt.groupby("batter")
    gt["prev_g"] = (gb["sum"].shift(1) / gb["size"].shift(1)); gt["next_g"] = (gb["sum"].shift(-1) / gb["size"].shift(-1))
    gt["prev_n"] = gb["size"].shift(1); gt["next_n"] = gb["size"].shift(-1)
    y = e[["game_pk", "batter"]].merge(gt[["game_pk", "batter", "prev_g", "next_g"]], how="left", on=["game_pk", "batter"])
    e["prev_game"] = y.prev_g.to_numpy(float); e["next_game"] = y.next_g.to_numpy(float)
    e["park"] = e.home_team.astype(str); e["bat_home"] = (~e.top.astype(bool)).astype(float)
    e["inning"] = e.inning.astype(float)
    e["season"] = season
    keep = [c for c in e.columns if c not in ("pitch_type", "stand", "p_throws", "home_team", "grp", "events")]
    print(f"{season}: matched {len(e)}, with next {int(e.nx.notna().sum())}", flush=True)
    return e[keep].copy()


def show(tag, e, col):
    r = R.game_bootstrap(e, col)
    OUT[tag] = r
    seas = "  ".join(f"{k}: {r[k]['est']:+.2f}" for k in r if isinstance(k, int))
    print(f"{tag:62s} n={r['n']:5d}  pooled {R.fmt(r)}  | {seas}", flush=True)
    return r


def wls(e, y, cat_fe, covs=()):
    """Weighted LS of y on hr with fixed effects for each column in cat_fe (cell always) and numeric covs; hr coef x100."""
    s = e[e[y].notna()].copy()
    X = [pd.get_dummies(s.cell, drop_first=False).astype(float)]
    for c in cat_fe: X.append(pd.get_dummies(s[c].astype(str), drop_first=True, prefix=c).astype(float))
    X = pd.concat(X, axis=1); X["hr"] = s.hr.astype(float)
    for c in covs: X[c] = s[c].astype(float).fillna(s[c].astype(float).mean())
    w = np.sqrt(s.w.to_numpy())
    b = np.linalg.lstsq(X.to_numpy() * w[:, None], s[y].to_numpy(float) * w, rcond=None)[0]
    return 100 * b[list(X.columns).index("hr")]


def wls_boot(e, y, cat_fe, covs=(), B=200):
    rng = np.random.default_rng(R.SEED); vals = []
    parts = [(g.reset_index(drop=True)) for _, g in e.groupby("season")]
    idx = [p.groupby("game_pk").indices for p in parts]
    for _ in range(B):
        ss = []
        for p, ix in zip(parts, idx):
            keys = np.array(list(ix)); pick = rng.choice(keys, len(keys))
            ss.append(p.iloc[np.concatenate([ix[k] for k in pick])])
        vals.append(wls(pd.concat(ss, ignore_index=True), y, cat_fe, covs))
    return np.percentile(vals, [2.5, 97.5])


def permutation_null(e, col, P=400, seed=7):
    """Shuffle hr within season x cell (weights recomputed from the unchanged cell share) and re-estimate."""
    rng = np.random.default_rng(seed)
    s = e[["cell", "hr", "w", col]].copy().reset_index(drop=True)
    p = s.groupby("cell").hr.transform("mean").to_numpy()   # p over all matched events in the cell (as overlap_weights)
    grp = s.groupby("cell").indices
    y = s[col].to_numpy(float); ok = ~np.isnan(y); out = []
    for _ in range(P):
        hr = s.hr.to_numpy().copy()
        for ix in grp.values(): hr[ix] = rng.permutation(hr[ix])
        w = np.where(hr == 1, 1 - p, p)
        t = ok & (hr == 1); c = ok & (hr == 0)
        out.append(100 * (np.average(y[t], weights=w[t]) - np.average(y[c], weights=w[c])))
    return np.array(out)


def main():
    E, D = [], []
    for s in (2023, 2024):
        E.append(season(s))
    e = pd.concat(E, ignore_index=True)
    print("\n=== 0. Frozen primary rebuilt")
    show("primary nx (frozen)", e, "nx"); show("placebo pv (frozen)", e, "pv")

    print("\n=== 1. DIET: is the drop in raw swings, or in what the hitter was thrown?")
    show("next trip RAW swing rate (no baseline)", e, "nx_swing")
    show("next trip EXPECTED swing, frozen baseline (diet)", e, "nx_exp_c")
    show("next trip EXPECTED swing, rich baseline (diet)", e, "nx_exp_rich")
    show("next trip residual, RICH baseline (loc x platoon x velo)", e, "nx_r_rich")
    show("prev trip residual, RICH baseline", e, "pv_r_rich")
    show("next trip in-zone share (x100)", e, "nx_inz"); show("next trip fastball share (x100)", e, "nx_fb")
    show("next trip same-hand share (x100)", e, "nx_same_hand")
    e["nx_edge_c"] = e.nx_edge / 100; show("next trip distance from zone centre (ft)", e, "nx_edge_c")
    e["nx_velo_c"] = e.nx_release_speed / 100; show("next trip release speed (mph)", e, "nx_velo_c")
    e["nx_run_c"] = e.nx_runners / 100; show("next trip runners on (count)", e, "nx_run_c")
    show("next trip runner on 1st, 2nd open (x100)", e, "nx_on1_only2nd_open")
    e["nx_outs_c"] = e.nx_outs_when_up / 100; show("next trip outs (count)", e, "nx_outs_c")
    print("  split by next-trip pitcher:")
    show("  next trip, SAME pitcher as the event", e[e.nx_newp == 0], "nx")
    show("  next trip, NEW pitcher", e[e.nx_newp == 1], "nx")

    print("\n=== 2. LEVEL vs CHANGE")
    show("event PA before the event pitch (same-PA placebo)", e, "ev_pre")
    e["evb"] = e.ev_balls / 100; e["evs"] = e.ev_strikes / 100
    show("event pitch balls (count)", e, "evb"); show("event pitch strikes (count)", e, "evs")
    show("next trip, events in the hitter's FIRST PA", e[e.first_pa], "nx")
    show("next trip, events in a LATER PA", e[~e.first_pa], "nx")
    show("all earlier trips tonight (pooled pitches)", e, "earlier")
    b = e[e.nx.notna() & e.earlier.notna()].copy(); b["did_all"] = b.nx - b.earlier
    show("  events with earlier+next: next", b, "nx"); show("  same: all earlier", b, "earlier")
    show("  next minus all earlier, same event", b, "did_all")
    show("all later trips tonight (incl. next)", e, "later_all")
    show("hitter's PREVIOUS game (whole game) placebo", e, "prev_game")
    show("hitter's NEXT game (whole game)", e, "next_game")
    b = e[e.nx.notna() & e.prev_game.notna()].copy(); b["did_g"] = b.nx - b.prev_game
    show("next trip minus previous game, same event", b, "did_g")

    print("\n=== 3. SELECTION into a next trip")
    for lo, hi in ((1, 4), (1, 6), (7, 20)):
        s = e[e.inning.between(lo, hi)]
        show(f"has next, event innings {lo}-{hi} (x100)", s.assign(hn=s.has_next), "hn")
        show(f"next trip, event innings {lo}-{hi}", s, "nx")
        show(f"prev trip, event innings {lo}-{hi}", s, "pv")

    print("\n=== 4. Within-cell regressions (cell FE; 200 game-bootstrap draws for the interval)")
    for tag, fe, cv in (("cell FE only", (), ()), ("+ exit speed", (), ("launch_speed",)),
                        ("+ park FE", ("park",), ()), ("+ park FE + batting home + exit speed", ("park",), ("bat_home", "launch_speed")),
                        ("+ batter FE", ("batter",), ())):
        est = wls(e, "nx", fe, cv); lohi = wls_boot(e, "nx", fe, cv) if fe != ("batter",) else (np.nan, np.nan)
        pv = wls(e, "pv", fe, cv)
        OUT[f"wls {tag}"] = (est, *lohi, pv)
        print(f"  {tag:42s} next {est:+.2f} [{lohi[0]:+.2f}, {lohi[1]:+.2f}]   previous {pv:+.2f}", flush=True)
    s = e[e.hr == 0]
    print(f"  among outs, within cell, next-trip residual per mph exit speed: "
          f"{wls(s.assign(hr=s.launch_speed - s.launch_speed.mean()), 'nx', ()):+.3f} points per mph")

    print("\n=== 5. Permutation null (hr shuffled within cell; 400 draws)")
    for col in ("nx", "pv"):
        z = permutation_null(e, col)
        print(f"  {col}: perm SD {z.std():.2f} (bootstrap SE {OUT['primary nx (frozen)' if col == 'nx' else 'placebo pv (frozen)']['pooled']['se']:.2f}); "
              f"share of perms <= -2.0: {np.mean(z <= -2):.3f}; observed rank p (one-sided) "
              f"{np.mean(z <= OUT['primary nx (frozen)' if col == 'nx' else 'placebo pv (frozen)']['pooled']['est']):.4f}", flush=True)
    import resource
    print(f"peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")
    import json
    json.dump(OUT, open(os.path.join(HERE, "scratch", "attack.json"), "w"), default=float, indent=1)


if __name__ == "__main__":
    main()
