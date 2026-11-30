"""series-pitchers parts 1 and 2: the raw correlation and the reverse-causation ladder.

Run from the worktree root (after build.py):
    nice -n 19 python3 poc/value-discovery/agents/series-pitchers/raw.py > poc/value-discovery/agents/series-pitchers/results/raw.log
"""
from pathlib import Path

import numpy as np
import pandas as pd

D = Path("poc/value-discovery/agents/series-pitchers")
RNG = np.random.default_rng(20261130)
ERAS = {"all 1998-2025 (no 2020)": lambda s: s != 2020, "fit 1998-2014": lambda s: s <= 2014,
        "test 2015-2025 (no 2020)": lambda s: (s >= 2015) & (s != 2020), "2023-2025": lambda s: s >= 2023, "2020 (flag)": lambda s: s == 2020}
pd.set_option("display.width", 250)
pd.set_option("display.max_columns", 40)
pd.set_option("display.float_format", lambda v: f"{v:.4f}")


def ols(y, X):
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    return b


def boot_stat(df, fn, cluster, B=300):
    """Percentile bootstrap over clusters. fn(df) -> 1-D array of statistics."""
    codes, _ = pd.factorize(df[cluster].to_numpy())
    order = np.argsort(codes, kind="stable")
    bounds = np.searchsorted(codes[order], np.arange(codes.max() + 2))
    est = np.asarray(fn(df), dtype=float)
    n = codes.max() + 1
    out = []
    for _ in range(B):
        pick = RNG.integers(0, n, n)
        idx = np.concatenate([order[bounds[c]:bounds[c + 1]] for c in pick])
        out.append(fn(df.iloc[idx]))
    lo, hi = np.percentile(np.array(out, dtype=float), [2.5, 97.5], axis=0)
    return est, lo, hi


def fmt(e, lo, hi, d=4):
    return f"{e:+.{d}f} ({lo:+.{d}f}, {hi:+.{d}f})"


def corr_slope(x, y):
    x = np.asarray(x, float)
    y = np.asarray(y, float)
    r = np.corrcoef(x, y)[0, 1]
    return r, r * y.std() / x.std()


def main():
    tg = pd.read_parquet(D / "scratch/tg.parquet")
    s = pd.read_parquet(D / "scratch/series.parquet")
    s = s[s.gd > 0].copy()
    s["wpct"] = s.w / s.gd
    s["pit_pg"] = s.apps / s.g                 # opposing pitcher appearances per game
    s["dist_pg"] = s.distinct_pit / s.g        # distinct opposing pitchers per game of the series
    s["np_pg"] = s.np_seen / s.g
    s["ppa"] = s.np_seen / s.pa
    s["ts"] = s.team + s.season.astype(str)

    print("=== PART 1. Raw answer: per team per series ===")
    print("series rows:", len(s), " mean distinct pitchers faced:", round(s.distinct_pit.mean(), 2), " appearances:", round(s.apps.mean(), 2),
          " per game:", round(s.pit_pg.mean(), 3), " pitches per game:", round(s.np_pg.mean(), 1))
    print(s.groupby(pd.cut(s.season, [1997, 2004, 2014, 2019, 2022, 2025]), observed=True)[["distinct_pit", "apps", "pit_pg", "np_pg", "ppa"]].mean())
    rows = []
    for era, f in ERAS.items():
        d = s[f(s.season)]
        for x, unit, lab in [("distinct_pit", 1, "distinct opposing pitchers in the series (total)"), ("apps", 1, "opposing pitcher appearances (total)"),
                             ("np_seen", 10, "pitches seen (total), per 10"), ("dist_pg", 1, "distinct opposing pitchers per game"),
                             ("pit_pg", 1, "opposing pitcher appearances per game"), ("np_pg", 10, "pitches seen per game, per 10"),
                             ("ppa", 0.1, "pitches seen per PA, per 0.1")]:
            def f2(z, x=x, unit=unit):
                r, b = corr_slope(z[x], z.wpct)
                return [r, b * unit]
            e, lo, hi = boot_stat(d, f2, "sid", B=300)
            rows.append(dict(era=era, x=lab, n=len(d), r=fmt(e[0], lo[0], hi[0], 3), slope_winpct=fmt(e[1], lo[1], hi[1])))
    r1 = pd.DataFrame(rows)
    print(r1.to_string(index=False))
    r1.to_csv(D / "results/raw_series_corr.csv", index=False)

    print("\n--- 3-game series only (length held fixed), all seasons no 2020 ---")
    d = s[(s.g == 3) & (s.season != 2020)]
    print(d.groupby("w").agg(n=("sid", "size"), distinct=("distinct_pit", "mean"), apps=("apps", "mean"), pitches=("np_seen", "mean"), ppa=("ppa", "mean")))

    print("\n--- season level: team-season mean pitchers faced per game vs season win% ---")
    t = tg[tg.win.notna()]
    se = t.groupby(["team", "season"]).agg(pit=("n_pit", "mean"), np_g=("np_seen", "mean"), ppa_n=("np_seen", "sum"), pa=("pa", "sum"), w=("win", "mean"), g=("win", "size"),
                                         own_pit=("own_n_pit", "mean")).reset_index()
    se["ppa"] = se.ppa_n / se.pa
    se["id"] = np.arange(len(se))
    # remove the league-season level (pitchers per game rose a lot over 28 years)
    for c in ["pit", "np_g", "ppa", "own_pit"]:
        se[c + "_c"] = se[c] - se.groupby("season")[c].transform("mean")
    rows = []
    for era, f in ERAS.items():
        d = se[f(se.season)]
        for x, unit, lab in [("pit_c", 1, "opposing pitchers faced per game (season-centred)"), ("np_g_c", 10, "pitches seen per game per 10 (centred)"),
                             ("ppa_c", 0.1, "pitches per PA per 0.1 (centred)"), ("own_pit_c", 1, "OWN pitchers used per game (centred)"),
                             ("pit", 1, "opposing pitchers faced per game (not centred)")]:
            def f2(z, x=x, unit=unit):
                r, b = corr_slope(z[x], z.w)
                return [r, b * unit]
            e, lo, hi = boot_stat(d, f2, "id", B=500)
            rows.append(dict(era=era, x=lab, n=len(d), r=fmt(e[0], lo[0], hi[0], 3), slope_winpct=fmt(e[1], lo[1], hi[1])))
    r2 = pd.DataFrame(rows)
    print(r2.to_string(index=False))
    r2.to_csv(D / "results/raw_season_corr.csv", index=False)

    print("\n=== PART 2. The trap ===")
    t = tg[tg.win.notna() & (tg.season != 2020)].copy()
    t["mbin"] = pd.cut(t.margin, [-99, -8, -5, -3, -2, -1, 0, 1, 2, 4, 7, 99])
    print("pitchers faced by the game's own final margin (batting team's view)")
    print(t.groupby("mbin", observed=True).agg(n=("gid", "size"), pitchers=("n_pit", "mean"), pos_players=("n_pos", "mean"), pitches=("np_seen", "mean"),
                                                 ppa=("ppa", "mean"), opp_st_bf=("pa_st", "mean"), runs=("rs_f", "mean")))
    t["rbin"] = pd.cut(t.rs_f, [-1, 0, 1, 2, 3, 4, 5, 6, 8, 10, 99])
    print("\npitchers faced by own runs scored")
    print(t.groupby("rbin", observed=True).agg(n=("gid", "size"), pitchers=("n_pit", "mean"), pitches=("np_seen", "mean"), win=("win", "mean"), pos=("n_pos", "mean")))
    t["r13b"] = pd.cut(t.r_13, [-1, 0, 1, 2, 3, 5, 99])
    print("\npitchers faced, opposing starter's batters faced and win, by runs scored in innings 1-3")
    print(t.groupby("r13b", observed=True).agg(n=("gid", "size"), pitchers=("n_pit", "mean"), st_bf=("pa_st", "mean"), pen_pitches=("pen_np", "mean"), win=("win", "mean")))
    print("\nposition players pitching, by era: share of team-games facing one; mean final margin for the team facing one")
    for era, f in ERAS.items():
        d = tg[f(tg.season)]
        print(f"  {era}: {100 * (d.n_pos > 0).mean():.2f}% of team-games; margin when faced {d.loc[d.n_pos > 0, 'margin'].mean():+.1f}; win% {d.loc[d.n_pos > 0, 'win'].mean():.3f}")
    print("extra innings: share of team-games", round((t.inn > 9).mean(), 4), " pitchers faced 9-inn", round(t.loc[t.inn <= 9, "n_pit"].mean(), 2), " extras",
          round(t.loc[t.inn > 9, "n_pit"].mean(), 2))

    # the ladder, at team-game level: win on (centred) regressor, linear probability, bootstrap over team-seasons
    print("\n--- the ladder (team-game level; slope = change in win probability per unit) ---")
    lad = []
    for era, f in ERAS.items():
        if era.startswith("2020"):
            continue
        d = t[f(t.season)].copy()
        d["one"] = 1.0
        # season-centre everything so the secular rise in pitchers per game is not in the slope
        cen = ["n_pit", "np_seen", "ppa", "lu_pat", "lu_q", "st_q", "own_st_q", "opp_lu_pat", "opp_lu_q"]
        d[cen] = d[cen] - d.groupby("season")[cen].transform("mean")
        d["n_pit_np"] = d.n_pit - d.n_pos
        d["n_pit_np"] -= d.groupby("season").n_pit_np.transform("mean")
        d9 = d[(d.inn <= 9) & (d.opp_inn <= 9)]

        def spec(name, df, x, controls, unit=1.0, y="win"):
            def fn(z):
                X = np.column_stack([z[x].to_numpy(float)] + [z[c].to_numpy(float) for c in controls] + [np.ones(len(z))])
                return [ols(z[y].to_numpy(float), X)[0] * unit]
            e, lo, hi = boot_stat(df, fn, "ts", B=200)
            lad.append(dict(era=era, step=name, n=len(df), slope=fmt(e[0], lo[0], hi[0])))

        def dummies(df, col, vals):
            names = []
            for v in vals:
                nm = f"_{col}_{v}"
                df[nm] = (df[col].clip(upper=vals[-1]) == v).astype(float)
                names.append(nm)
            return names

        spec("0 raw: win on pitchers faced", d, "n_pit", [])
        spec("1 position players removed from the count", d, "n_pit_np", [])
        spec("2 + nine-inning games only", d9, "n_pit_np", [])
        dd = d9.copy()
        rs_d = dummies(dd, "rs_f", list(range(1, 13)))
        spec("3 + same-game runs scored held fixed (dummies)", dd, "n_pit_np", rs_d)
        ra_d = dummies(dd, "ra_f", list(range(1, 13)))
        spec("3b + runs scored AND runs allowed held fixed (pure mechanics check)", dd, "n_pit_np", rs_d + ra_d)
        dd["st_bf_c"] = dd.pa_st
        dd["r_st_c"] = dd.r_st
        r_st_d = dummies(dd, "r_st", list(range(1, 9)))
        spec("4a runs scored through the starter's exit + when he left (batters faced)", dd, "n_pit_np", r_st_d + ["st_bf_c", "home"])
        spec("4b pitches per PA instead of pitchers faced (per 0.1)", d, "ppa", [], 0.1)
        spec("4b' pitches per PA, 9 inn, runs through starter exit held", dd, "ppa", r_st_d + ["st_bf_c", "home"], 0.1)
        dl = d[d.lu_pat.notna()]
        spec("4c out-of-sample lineup patience (per 0.1 P/PA), no controls", dl, "lu_pat", [], 0.1)
        spec("4c' + lineup quality (out of sample), both starters' quality, opposing lineup, home", dl, "lu_pat",
             ["lu_q", "st_q", "own_st_q", "opp_lu_pat", "opp_lu_q", "home"], 0.1)
        for yy, lab in [("n_pit", "pitchers faced"), ("pen_np", "opposing bullpen pitches"), ("np_seen", "pitches seen"), ("pa_st", "opposing starter batters faced"),
                        ("rs_f", "runs scored")]:
            spec(f"4c'' same controls, outcome = {lab}", dl, "lu_pat", ["lu_q", "st_q", "own_st_q", "opp_lu_pat", "opp_lu_q", "home"], 0.1, y=yy)
    lad = pd.DataFrame(lad)
    print(lad.to_string(index=False))
    lad.to_csv(D / "results/ladder.csv", index=False)

    # share of the raw correlation that is same-game scoring
    print("\n--- share of the raw game-level correlation explained by the game's own runs ---")
    for era, f in ERAS.items():
        d = t[f(t.season)]
        if len(d) == 0:
            continue
        r_raw = np.corrcoef(d.n_pit, d.win)[0, 1]
        X = np.column_stack([d.rs_f, d.rs_f ** 2, np.ones(len(d))]).astype(float)
        ex = d.n_pit - X @ ols(d.n_pit.to_numpy(float), X)
        ew = d.win - X @ ols(d.win.to_numpy(float), X)
        r_part = np.corrcoef(ex, ew)[0, 1]
        print(f"  {era}: raw r(pitchers faced, win) {r_raw:+.3f}; partial r holding own runs {r_part:+.3f}; r(pitchers faced, runs) {np.corrcoef(d.n_pit, d.rs_f)[0, 1]:+.3f}"
              f"; r(pitchers faced, margin) {np.corrcoef(d.n_pit, d.margin)[0, 1]:+.3f}")


if __name__ == "__main__":
    main()
