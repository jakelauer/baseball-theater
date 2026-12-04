"""C11 build adversary: development seasons 2023-2025 only (never 2026). Run from the worktree root on one core:

    taskset -c 0 python3 poc/analytics-team/verify/C11/attack.py

Stages (all on the frozen zone.py functions unless stated):
  base      reproduce (a) and (b) per season
  abs       2026-like zone: fixed per-batter zone from the batter's season median bottom, ABS proportions (top = bot * 0.535/0.27)
  rich      league model with 12 counts x pitcher hand x pitch class offsets instead of 4 count groups
  night     same-night-other-venues placebo (date-common shocks) and date-demeaned primary
  dh        doubleheader placebo: same day, same venue, same teams, other plate umpire (pooled 2023-25)
  edges     region decomposition: top/bottom and left/right edge surplus, cross-half covariances (calibration shift vs zone size)
  noise     (b) with the early read permuted across games (false-pass rate of the interval leg)
  adapt     does the late take mix of the other half respond to the early read? (pitcher/batter adaptivity)
  ratio     the ratio leg when the career gain is <= 0
Writes scratch/attack.json.
"""
import json
import os
import resource
import sys
import time

sys.path.insert(0, "poc/analytics-team/pocs/C11")
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pyarrow.parquet as pq  # noqa: E402

import zone  # noqa: E402

T0 = time.time()
OUT = "poc/analytics-team/verify/C11/scratch/attack.json"
DEV = (2023, 2024, 2025)
NB = 1000


def log(*a):
    print(f"[{time.time() - T0:6.0f}s {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024} MB]", *a, flush=True)


def extra_cols(season, tk):
    """Pitcher hand and pitch class for each take (joined on game and pid)."""
    e = pq.read_table(f"{zone.PITCH}/{season}.parquet", columns=["game_pk", "at_bat_number", "pitch_number", "p_throws", "pitch_type", "batter"]).to_pandas()
    e["pid"] = (e.at_bat_number - 1) * 100 + e.pitch_number
    fb = {"FF", "SI", "FC", "FT"}
    bb = {"SL", "CU", "KC", "SV", "ST", "CS", "SC"}
    e["pc"] = np.where(e.pitch_type.isin(fb), "F", np.where(e.pitch_type.isin(bb), "B", "O"))
    e = e.drop_duplicates(["game_pk", "pid"])
    m = tk[["game_pk", "pid"]].merge(e[["game_pk", "pid", "p_throws", "pc", "batter"]], on=["game_pk", "pid"], how="left")
    return m.p_throws.fillna("R").to_numpy(), m.pc.fillna("O").to_numpy(), m.batter.to_numpy()


def league_p_rich(tk):
    """zone.league_p with the count-group offset replaced by 12 counts x pitcher hand x pitch class (copied logic otherwise)."""
    orig = np.select
    tk = tk.copy()
    key = tk.balls.astype(int).astype(str) + tk.strikes.astype(int).astype(str) + tk.p_throws + tk.pc
    codes = pd.factorize(key)[0]

    def patched(condlist, choicelist, default=0):
        if len(condlist) == 3 and choicelist == [1, 2, 3]:
            return codes
        return orig(condlist, choicelist, default)
    np.select = patched
    try:
        return zone.league_p(tk)
    finally:
        np.select = orig


def season_frames(variant):
    """(tk with p, G) per development season, priors over 2023-25 for this variant."""
    tks, Gs = {}, []
    for s in DEV:
        tk, pas, vel, diag = zone.load_savant(s, "mid")
        if variant in ("abs", "rich"):
            ph, pc, bat = extra_cols(s, tk)
            tk["p_throws"], tk["pc"], tk["batter"] = ph, pc, bat
        if variant == "abs":
            med = tk.groupby("batter").bot.transform("median")
            tk["bot"] = med
            tk["top"] = med * 0.535 / 0.27
        tk = league_p_rich(tk) if variant == "rich" else zone.league_p(tk)
        tks[s] = (tk, pas, vel)
        Gs.append(zone.game_cells(tk))
        log(variant, s, "takes", len(tk), "league ll", round(float(zone.log_loss(tk.y, tk.p).mean()), 5))
    allG = zone.add_priors(pd.concat(Gs, ignore_index=True).sort_values(["date", "game_pk"]).reset_index(drop=True))
    return tks, allG


def ab_tests(tks, allG, nb=NB):
    res = {}
    for s in DEV:
        G = allG[allG.season == s].reset_index(drop=True)
        a = zone.test_a(G, "th", nb)
        b = zone.test_b(tks[s][0], G, "th", nb)
        res[s] = {"a_cross": a["cross"], "a_ci": list(a["cross_ci"]), "a_same": a["same"], "a_ratio": a["ratio"], "a_pass": a["pass"],
                  "b_gain_e4": b["gain"] * 1e4, "b_ci_e4": list(np.asarray(b["gain_ci"]) * 1e4), "b_car_e4": b["career_gain"] * 1e4,
                  "b_ratio": b["ratio"], "b_pass": b["pass"], "calls": b["calls"]}
        log(s, json.dumps(res[s], default=float))
    return res


# ---------------------------------------------------------------- night: date-common shocks
def night_placebo(G, nb=NB):
    d = zone.cov_pairs(G, "th", "loo").merge(G[["game_pk", "date"]], on="game_pk")
    out = {}
    # P3: this game's early deviation against the mean late deviation of OTHER games that date (other venues, other umpires)
    for c in ("eT", "eB", "lT", "lB"):
        s = d.groupby("date")[c].transform("sum")
        n = d.groupby("date")[c].transform("count")
        d[c + "_oth"] = (s - d[c]) / (n - 1)
    dd = d[d.groupby("date").game_pk.transform("count") >= 3].copy()
    pp = pd.DataFrame({"game_pk": dd.game_pk, "eT": dd.eT, "lB": dd.lB_oth, "eB": dd.eB, "lT": dd.lT_oth})
    c = zone.cross_cov(pp)
    ci, _ = zone.boot_games(pp, zone.cross_cov, nb)
    out["P3_same_night_other_venues"] = {"cross": c, "ci": list(ci), "games": len(pp)}
    # primary with each deviation minus the leave-game-out mean of that date's other games
    q = pd.DataFrame({"game_pk": dd.game_pk, **{k: dd[k] - dd[k + "_oth"] for k in ("eT", "eB", "lT", "lB")}})
    c2 = zone.cross_cov(q)
    ci2, _ = zone.boot_games(q, zone.cross_cov, nb)
    out["primary_date_demeaned"] = {"cross": c2, "ci": list(ci2), "same": zone.same_cov(q), "games": len(q)}
    out["primary_same_games"] = {"cross": zone.cross_cov(dd), "same": zone.same_cov(dd)}
    return out


# ---------------------------------------------------------------- doubleheaders
def dh_pairs(allG):
    rows = []
    for s in DEV:
        G = allG[allG.season == s].reset_index(drop=True)
        d = zone.cov_pairs(G, "th", "loo").merge(G[["game_pk", "date", "park", "ump", "series"]], on="game_pk")
        for (pk, dt), g in d.groupby(["park", "date"]):
            if len(g) == 2 and g.ump.nunique() == 2:
                a, b = g.iloc[0], g.iloc[1]
                for x, y in ((a, b), (b, a)):
                    rows.append({"game_pk": int(x.game_pk), "eT": x.eT, "lB": y.lB, "eB": x.eB, "lT": y.lT, "season": s})
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- edge regions
def edge_cells(tk):
    """Per game x half x period surplus in four edge regions (absolute catcher-view x, so a tracking offset has a fixed sign)."""
    t = tk[(tk.inning <= 9)].copy()
    t["per"] = np.where(t.inning <= 3, "E", "L")
    zn = t.zn
    t["reg"] = np.select([(zn > 0.75) & (t.x.abs() < 0.83), (zn < 0.25) & (t.x.abs() < 0.83),
                          (t.x < -0.5) & (zn > 0.2) & (zn < 0.8), (t.x > 0.5) & (zn > 0.2) & (zn < 0.8)], ["top", "bot", "left", "right"], "mid")
    t = t[t.reg != "mid"]
    a = t.groupby(["game_pk", "ump", "season", "half", "per", "reg"])[["r", "w"]].sum().reset_index()
    tot = a.groupby(["ump", "season", "reg"])[["r", "w"]].transform("sum")
    gtot = a.groupby(["game_pk", "reg"])[["r", "w"]].transform("sum")
    # deviation from the umpire's season level in that region, leaving this game out
    a["dev"] = a.r / a.w - (tot.r - gtot.r) / (tot.w - gtot.w)
    a["dev"] = a.dev.where(a.w > 0.5)
    return a.pivot_table(index="game_pk", columns=["half", "per", "reg"], values="dev")


def edge_covs(P):
    out = {}
    for r1 in ("top", "bot", "left", "right"):
        for r2 in ("top", "bot", "left", "right"):
            vals = []
            for h, o in (("T", "B"), ("B", "T")):
                try:
                    x, y = P[(h, "E", r1)], P[(o, "L", r2)]
                except KeyError:
                    continue
                ok = x.notna() & y.notna()
                vals.append(float(np.cov(x[ok], y[ok])[0, 1]))
            out[f"cross_E{r1}_L{r2}"] = float(np.mean(vals))
    return out


# ---------------------------------------------------------------- (b) with a permuted early read
def noise_b(tk, G, n_perm=20, nb=300, seed=99):
    rng = np.random.default_rng(seed)
    t0 = zone.late_calls(tk, G, "th")
    alt = zone.ALT["th"]
    l_alt = zone.crossfit_ll(t0, alt)
    ex = t0.groupby(["game_pk", "half"]).early.first()
    res = []
    for i in range(n_perm):
        perm = pd.Series(rng.permutation(ex.to_numpy()), index=ex.index)
        t = t0.copy()
        t["early"] = perm.reindex(pd.MultiIndex.from_arrays([t.game_pk, t.half])).to_numpy()
        t["l_alt"], t["l_full"] = l_alt, zone.crossfit_ll(t, alt + ["early"])
        g = t.groupby("game_pk")[["l_alt", "l_full"]].sum().reset_index()
        g["n"] = t.groupby("game_pk").size().to_numpy()
        gain = float((g.l_alt - g.l_full).sum() / g.n.sum())
        ci, _ = zone.boot_games(g, lambda z: float((z.l_alt - z.l_full).sum() / z.n.sum()), nb, seed=i)
        res.append({"gain_e4": gain * 1e4, "lo_e4": ci[0] * 1e4, "hi_e4": ci[1] * 1e4})
    return {"perms": res, "false_pass_share": float(np.mean([r["lo_e4"] > 0 for r in res])), "mean_gain_e4": float(np.mean([r["gain_e4"] for r in res]))}


# ---------------------------------------------------------------- adaptivity
def adapt(tk, G):
    Gi = G.set_index("game_pk")
    tau = zone.FROZEN["tau_game2_cross"]
    late = tk[(tk.inning >= 4) & (tk.inning <= 9)]
    m = late.assign(edge=(late.p > 0.1) & (late.p < 0.9)).groupby(["game_pk", "half"]).agg(edge=("edge", "mean"), mp=("p", "mean"), n=("p", "size")).reset_index()
    rows = []
    for h, o in (("T", "B"), ("B", "T")):
        e = ((Gi[f"th_{o}E"] - Gi.prior) * tau / (tau + 1 / Gi[f"I_{o}E"]))
        rows.append(pd.DataFrame({"game_pk": Gi.index, "half": h, "early": e.to_numpy()}))
    m = m.merge(pd.concat(rows), on=["game_pk", "half"]).dropna()
    return {"corr_early_vs_late_edge_share": float(np.corrcoef(m.early, m.edge)[0, 1]),
            "corr_early_vs_late_mean_p": float(np.corrcoef(m.early, m.mp)[0, 1]),
            "corr_early_vs_late_takes": float(np.corrcoef(m.early, m.n)[0, 1]), "rows": len(m)}


if __name__ == "__main__":
    stages = sys.argv[1:] or ["base", "abs", "rich"]
    R = json.load(open(OUT)) if os.path.exists(OUT) else {}
    if "base" in stages:
        tks, allG = season_frames("base")
        R["base"] = ab_tests(tks, allG)
        for s in DEV:
            G = allG[allG.season == s].reset_index(drop=True)
            tk = tks[s][0]
            R.setdefault("night", {})[str(s)] = night_placebo(G)
            log("night", s, json.dumps(R["night"][str(s)], default=float))
            R.setdefault("edges", {})[str(s)] = edge_covs(edge_cells(tk))
            log("edges", s, json.dumps(R["edges"][str(s)], default=float))
            R.setdefault("adapt", {})[str(s)] = adapt(tk, G)
            log("adapt", s, json.dumps(R["adapt"][str(s)], default=float))
            if s == 2025:
                R["noise_2025"] = noise_b(tk, G)
                log("noise", json.dumps({k: v for k, v in R["noise_2025"].items() if k != "perms"}))
                # ratio leg with a non-positive career gain: the frozen pass expression
                gain, car, ci0 = 2e-4, -1e-4, 0.5e-4
                R["ratio_leg_when_career_le_0"] = {"pass_expression": bool(ci0 > 0 and gain >= zone.RATIO_FLOOR * car),
                                                   "ratio_printed": (gain / car if car > 0 else float("nan"))}
                # priors from this season only (what the career gain becomes if history does not carry into the judged season)
                Gs = zone.add_priors(G.drop(columns=[c for c in G.columns if c.startswith(("prior", "ump3", "park3", "ser"))]))
                b = zone.test_b(tk, Gs, "th", 300)
                R["b_2025_in_season_priors_only"] = {"gain_e4": b["gain"] * 1e4, "car_e4": b["career_gain"] * 1e4, "ratio": b["ratio"], "pass": b["pass"]}
                log("in-season priors", R["b_2025_in_season_priors_only"])
        dh = dh_pairs(allG)
        c = zone.cross_cov(dh)
        ci, _ = zone.boot_games(dh, zone.cross_cov, NB)
        R["dh"] = {"pairs": len(dh), "cross": c, "ci": list(ci)}
        log("dh", R["dh"])
        del tks
        json.dump(R, open(OUT, "w"), indent=1, default=float)
    for v in ("abs", "rich"):
        if v in stages:
            tks, allG = season_frames(v)
            R[v] = ab_tests(tks, allG)
            del tks
            json.dump(R, open(OUT, "w"), indent=1, default=float)
    R["peak_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    json.dump(R, open(OUT, "w"), indent=1, default=float)
    log("done")
