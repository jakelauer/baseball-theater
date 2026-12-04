"""R04 development run: Statcast 2023 and 2024 only (no 2025 values, no 2026 file is opened).

  python3 poc/analytics-team/pocs/R04/develop.py            # both seasons and pooled; writes scratch/dev.json

Prints the primary test (spray-matched cells, next trip, all pitches before two strikes) and placebo per season and
pooled, then the numbered development variants V1-V12 (every one tried is listed in DEV-RESULT.md). Intervals are 95%
bootstraps over games (2,000 draws, resampled within season) unless marked. One core, about 1.2 GB peak.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np, pandas as pd
import r04 as R

OUT = {}


def show(tag, r):
    OUT[tag] = r
    seas = "  ".join(f"{k}: {R.fmt(r, k)}" for k in r if isinstance(k, int))
    print(f"{tag:58s} n={r['n']:5d} (HR {r['n_hr']:4d})  pooled {R.fmt(r)}  | {seas}", flush=True)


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


def next_state(d, e, pa):
    """Game state at the start of the next trip: score margin (batting minus fielding, clipped to +-5), inning, times
    through the order, and whether the pitcher is new."""
    f = d.drop_duplicates(["game_pk", "at_bat_number"])[["game_pk", "at_bat_number", "bat_score", "fld_score", "inning",
                                                         "n_thruorder_pitcher", "pitcher"]]
    x = e[["game_pk", "at_bat_number", "pitcher"]].merge(pa[["game_pk", "at_bat_number", "nx_ab"]], how="left")
    x = x.merge(f.rename(columns={"at_bat_number": "nx_ab", "pitcher": "nx_p"}), on=["game_pk", "nx_ab"], how="left")
    return pd.DataFrame({"nx_diff": (x.bat_score - x.fld_score).clip(-5, 5).to_numpy(float), "nx_inn": x.inning.to_numpy(float),
                         "nx_tto": x.n_thruorder_pitcher.to_numpy(float),
                         "nx_newp": np.where(x.nx_p.notna(), (x.nx_p != x.pitcher).astype(float), np.nan)}, index=e.index)


def boot_fn(e, f, B=200, seed=R.SEED):
    """Game bootstrap of an arbitrary statistic f(frame) (within season), for the regression variant."""
    rng = np.random.default_rng(seed)
    parts = [(s, g.reset_index(drop=True), g.reset_index(drop=True).groupby("game_pk").indices) for s, g in e.groupby("season")]
    r = []
    for _ in range(B):
        ii = []
        for s, g, idx in parts:
            gs = np.array(list(idx)); pick = rng.choice(gs, len(gs))
            ii.append(g.iloc[np.concatenate([idx[k] for k in pick])])
        r.append(f(pd.concat(ii, ignore_index=True)))
    return np.percentile(r, [2.5, 97.5]), float(np.std(r))


def season_frames(season):
    d = R.load_savant(season, dev_cols=True)
    d, eB, pa = R.build_season(d, season, with_spray=True)
    # V1: the author's cells (no spray)
    eA = R.lottery(d, season, with_spray=False)
    tm = R.trip_means(d, "r")
    eA = R.attach_trip(eA, pa, tm, "nx"); eA = R.attach_trip(eA, pa, tm, "pv", "pv_ab"); eA["season"] = season
    # development controls on the spray-matched events
    d["r_fine"] = R.fine_location_residual(d)
    d["r_adj"] = R.tendency_adjusted_residual(d)
    d["p_exp"], d["r_exp"] = R.expectedness(d)
    d["inz"] = (d.zone <= 9)
    for col, nm, mask in (("r_fine", "nx_fine", None), ("r_adj", "nx_adj", None), ("r_adj", "pv_adj", None),
                          ("r_exp", "nx_exp", None), ("r", "nx_inz", d.inz), ("r", "nx_outz", ~d.inz)):
        eB = R.attach_trip(eB, pa, R.trip_means(d, col, mask), nm, "pv_ab" if nm.startswith("pv") else "nx_ab")
    eB["nx_same"], eB["nx_other"] = class_split(d, eB, pa)
    eB = R.add_teammates(eB, d, pa)
    eB = pd.concat([eB, next_state(d, eB, pa)], axis=1)
    eB["has_next"] = eB.merge(pa[["game_pk", "at_bat_number", "nx_ab"]], how="left").nx_ab.notna().to_numpy().astype(float)
    # V9: the raw feed's distance scale (fly outs read about +1.1 to +1.4 ft longer than Savant; home runs exact)
    d9 = d[["game_pk", "at_bat_number", "pitch_number", "events", "launch_speed", "launch_angle", "hit_distance_sc", "hc_x",
            "hc_y", "stand"]].copy()
    d9["hit_distance_sc"] = d9.hit_distance_sc + np.where(d9.events.isin(["field_out", "sac_fly"]), 1.5, 0.0).astype("float32")
    e9 = R.lottery(d9, season, with_spray=True)
    e9 = R.attach_trip(e9, pa, tm, "nx"); e9 = R.attach_trip(e9, pa, tm, "pv", "pv_ab"); e9["season"] = season
    # distance-meaning check (screen point 10): recorded distance against the distance to the fielded/landing point
    c = R.candidate_events(d)
    c = c[c.hc_x.notna()]
    c["coord_ft"] = np.hypot(c.hc_x - 125.42, 198.27 - c.hc_y) * 2.5   # 2.5 ft per coordinate unit [memory, scale only]
    cd = c.groupby("hr").apply(lambda g: pd.Series({"n": len(g), "dist": g.hit_distance_sc.mean(), "coord_ft": g.coord_ft.mean(),
                                                   "ratio": (g.hit_distance_sc / g.coord_ft).median()}), include_groups=False)
    OUT[f"distance_check_{season}"] = cd.round(3).to_dict()
    print(f"--- {season}: candidates {len(R.candidate_events(d))}, matched (spray) {len(eB)}, matched (author) {len(eA)}; "
          f"distance vs coordinate distance by arm:\n{cd.round(3)}", flush=True)
    # cell match quality
    for nm, col in (("EV", "launch_speed"), ("distance", "hit_distance_sc"), ("angle", "launch_angle")):
        OUT[f"balance_{nm}_{season}"] = R.estimate(eB, col) / 100
    pull = eB.assign(pl=(eB.spray == 0).astype(float)); eAp = eA.assign(pl=(R.spray(eA) == 0).astype(float))
    print(f"    balance HR-out (spray cells): EV {R.estimate(eB, 'launch_speed') / 100:+.2f} mph, distance "
          f"{R.estimate(eB, 'hit_distance_sc') / 100:+.2f} ft, angle {R.estimate(eB, 'launch_angle') / 100:+.2f} deg, pull share "
          f"{R.estimate(pull, 'pl'):+.1f} pts (author cells pull share {R.estimate(eAp, 'pl'):+.1f} pts)", flush=True)
    keep = [c for c in eB.columns if c not in ("pitch_type",)]
    return eA, eB[keep], e9


def main():
    A, Bf, N9 = [], [], []
    for season in (2023, 2024):
        eA, eB, e9 = season_frames(season)
        A.append(eA); Bf.append(eB); N9.append(e9)
    eA, eB, e9 = (pd.concat(x, ignore_index=True) for x in (A, Bf, N9))
    print("\n=== PRIMARY (spray-matched cells; next trip; all pitches before two strikes; residual vs league class x count x zone)")
    nx = R.game_bootstrap(eB, "nx"); show("primary: next trip", nx)
    pv = R.game_bootstrap(eB, "pv"); show("placebo: previous trip", pv)
    ok, parts = R.verdict(nx, pv)
    print(f"  dev pass rule on pooled 2023+2024 (stand-in for 2025+2026): {'PASS' if ok else 'FAIL'} {parts}")
    OUT["dev_verdict"] = {"pass": bool(ok), **{k: bool(v) for k, v in parts.items()}}
    print("\n=== VARIANTS (describe; V-numbers match DEV-RESULT.md)")
    show("V1 author's cells (no spray): next", R.game_bootstrap(eA, "nx"))
    show("V1 author's cells (no spray): previous", R.game_bootstrap(eA, "pv"))
    both = eB[eB.nx.notna() & eB.pv.notna()].copy(); both["did"] = both.nx - both.pv
    show("V2 events with both trips: next", R.game_bootstrap(both, "nx"))
    show("V2 events with both trips: previous", R.game_bootstrap(both, "pv"))
    show("V2 next minus previous (same event)", R.game_bootstrap(both, "did"))
    sc = eB[eB.nx_same.notna() & eB.nx_other.notna()].copy(); sc["spec"] = sc.nx_same - sc.nx_other
    show("V3 same class (homered/caught pitch's class)", R.game_bootstrap(sc, "nx_same"))
    show("V3 other classes", R.game_bootstrap(sc, "nx_other"))
    show("V3 same minus other (describe only)", R.game_bootstrap(sc, "spec"))
    show("V4 fine-location residual: next", R.game_bootstrap(eB, "nx_fine"))
    show("V5 batter+pitcher tendency adjusted: next", R.game_bootstrap(eB, "nx_adj"))
    show("V5 batter+pitcher tendency adjusted: previous", R.game_bootstrap(eB, "pv_adj"))
    show("V6 expectedness-decile residual: next", R.game_bootstrap(eB, "nx_exp"))
    show("V7 in-zone pitches: next", R.game_bootstrap(eB, "nx_inz"))
    show("V7 out-of-zone pitches: next", R.game_bootstrap(eB, "nx_outz"))
    show("V8 night placebo: teammates, whole game", R.game_bootstrap(eB, "tm_game"))
    show("V8 teammates between event and next trip", R.game_bootstrap(eB, "tm_between"))
    eB["own_minus_tm"] = eB.nx - eB.tm_between
    show("V8 next trip minus teammates between", R.game_bootstrap(eB, "own_minus_tm"))
    show("V9 outs' distance +1.5 ft (raw-feed scale): next", R.game_bootstrap(e9, "nx"))
    show("V9 outs' distance +1.5 ft (raw-feed scale): previous", R.game_bootstrap(e9, "pv"))
    show("V10 selection: has a next trip (x100)", R.game_bootstrap(eB, "has_next"))
    show("V10 selection: pitches before two strikes in next trip", {**R.game_bootstrap(eB.assign(k=eB.nx_n.where(eB.has_next == 1) / 100), "k")})
    for c in ("nx_newp", "nx_diff", "nx_inn", "nx_tto"):
        show(f"V11 game state at next trip: {c} (HR-out, x100)", R.game_bootstrap(eB.assign(k=eB[c] / 100), "k"))
    covs = ["nx_diff", "nx_inn", "nx_tto", "nx_newp"]
    x0 = R.weighted_cell_regression(eB, "nx", []); x1 = R.weighted_cell_regression(eB, "nx", covs)
    (l, h), sd = boot_fn(eB, lambda s: R.weighted_cell_regression(s, "nx", covs))
    print(f"V12 within-cell regression: cell FE only {x0:+.2f}; + score, inning, times through, new pitcher {x1:+.2f} "
          f"[{l:+.2f}, {h:+.2f}] se {sd:.2f} (200 draws)")
    OUT["V12"] = {"fe_only": x0, "with_state": x1, "lo": l, "hi": h, "se": sd}
    with open(os.path.join(HERE, "scratch", "dev.json"), "w") as f: json.dump(OUT, f, indent=1, default=float)
    import resource
    print(f"peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")


if __name__ == "__main__":
    main()
