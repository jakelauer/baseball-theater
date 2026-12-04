"""C06 blind rebuild: the first look at a pitch type tonight (verify/C06, VERIFY.md section A).

Written from the prose of pocs/C06/PREREG.md alone (plus COMMON.md, screen/NOTES.md and the shared
poc/analytics/lib/harness.py). The builder's code and DEV-RESULT.md were not read.

Runs on a development season only: 2024 (history 2023) or 2025 (history 2024). Refuses anything else,
so no 2026 file can be opened from here.

    python3 poc/analytics-team/verify/C06/rebuild/rebuild.py 2024 [--variant NAME]

Variants (sensitivity to the ambiguous readings, see REBUILD.md):
    main          the readings chosen as primary
    donor_units   donor swings = every swing that is not an actual unit (dose 1-2 base pitches become donors)
    nofade_ppa    hitter pitches-per-PA norm not faded (plain earlier-days sum, shrunk with 50 PAs)
    usage_typed   pitcher usage share over typed pitches only (untyped pitches leave the denominator)
"""
import json, os, resource, sys, time
import numpy as np, pandas as pd

sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/lib")
import harness  # noqa: E402

LAB = "/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
COLS = ["season", "date", "game_pk", "at_bat", "pitch_n", "batter", "pitcher", "stand", "balls", "strikes",
        "ptype", "cls", "px", "pz"]
# Variant "fine" (PREREG Metric): seven types; ST/SV fold into SL, KC/CS into CU; everything else untyped.
FINE = {"FF": "FF", "SI": "SI", "FC": "FC", "SL": "SL", "ST": "SL", "SV": "SL", "CU": "CU", "KC": "CU", "CS": "CU",
        "CH": "CH", "FS": "FS"}
SWING = {"whiff", "foul", "inplay"}
HALF = 30.0


def load(season):
    """Load one development season's pitch table (only the columns used). 2026 is refused by construction."""
    if season not in (2023, 2024, 2025):
        raise SystemExit("rebuild runs on development seasons 2023-2025 only")
    d = pd.read_parquet(f"{LAB}unified_{season}.parquet", columns=COLS)
    d["ft"] = d.ptype.map(FINE).fillna("UN")
    d["swing"] = d.cls.isin(SWING)
    d["whiff"] = d.cls.eq("whiff")
    return d


def game_index(d, who):
    """Each row's game number in `who`'s own sequence of games (date, then game_pk), over the frame."""
    g = d[[who, "date", "game_pk"]].drop_duplicates().sort_values([who, "date", "game_pk"])
    g["gi"] = g.groupby(who).cumcount()
    return d[[who, "date", "game_pk"]].merge(g, how="left", on=[who, "date", "game_pk"])["gi"].to_numpy(float)


def faded(d, keys, num, den, gi):
    """Earlier-days sums of num and den, each earlier game weighted 0.5 ** ((this game - that game) / 30).

    The weight factorises (2^(j/30) at the source, 2^(-n/30) at the receiver), so harness.prior_cum's
    earlier-days-only cumulative sum does the work; same-day games (doubleheaders) never count.
    """
    up = np.exp2(gi / HALF)
    t = d[keys + ["date"]].copy()
    t["vn"] = num * up
    t["vd"] = den * up
    sn, _ = harness.prior_cum(t, keys, "vn")
    sd, _ = harness.prior_cum(t, keys, "vd")
    down = np.exp2(-gi / HALF)
    return np.nan_to_num(sn) * down, np.nan_to_num(sd) * down


def excl_cumsum(s, keys, v):
    """Running sum of v within keys, before this row (rows already in game order)."""
    return s.assign(_v=v).groupby(keys, sort=False)["_v"].cumsum().to_numpy() - v


def build(season, variant):
    hist = load(season - 1)
    cur = load(season)
    d = pd.concat([hist, cur], ignore_index=True).sort_values(["date", "game_pk", "at_bat", "pitch_n"], kind="stable")
    d = d.reset_index(drop=True)
    is_cur = (d.season == season).to_numpy()

    # League shrink targets come from last season only (no same-season peeking).
    hs = hist[hist.swing]
    m_type = hs.groupby("ft").whiff.mean().to_dict()
    m_all = float(hs.whiff.mean())
    m_ppa = len(hist) / hist[["game_pk", "at_bat"]].drop_duplicates().shape[0]

    gb = game_index(d, "batter")
    gp = game_index(d, "pitcher")
    one = np.ones(len(d))

    # Pitcher usage of this type to this side, earlier days, faded 30 games, this season plus last.
    num_u, den_u = faded(d, ["pitcher", "stand", "ft"], one, one, gp)
    if variant == "usage_typed":
        typed = (d.ft != "UN").to_numpy(float)
        _, den_u = faded(d, ["pitcher", "stand"], typed, typed, gp)
    else:
        _, den_u = faded(d, ["pitcher", "stand"], one, one, gp)
    d["usage"] = np.where(den_u > 0, num_u / np.where(den_u > 0, den_u, 1), 0.0)
    d["usage_n"] = den_u

    # Hitter's whiff per swing against this type, earlier days, faded, shrunk with 200 swings.
    wn, sn = faded(d, ["batter", "ft"], (d.whiff & d.swing).to_numpy(float), d.swing.to_numpy(float), gb)
    d["b_whiff"] = (wn + 200 * d.ft.map(m_type).fillna(m_all).to_numpy()) / (sn + 200)
    # Hitter's pitches per PA, earlier days, shrunk with 50 PAs (faded unless variant nofade_ppa).
    first_pitch = (~d.duplicated(["game_pk", "at_bat"])).to_numpy(float)
    if variant == "nofade_ppa":
        pn, _ = harness.prior_cum(d.assign(_o=one), ["batter"], "_o")
        pa, _ = harness.prior_cum(d.assign(_o=first_pitch), ["batter"], "_o")
        pn, pa = np.nan_to_num(pn), np.nan_to_num(pa)
    else:
        pn, pa = faded(d, ["batter"], one, first_pitch, gb)
    d["b_ppa"] = (pn + 50 * m_ppa) / (pa + 50)

    s = d[is_cur].sort_values(["game_pk", "at_bat", "pitch_n"], kind="stable").reset_index(drop=True)
    gpk, gpb = ["game_pk", "pitcher"], ["game_pk", "pitcher", "batter"]

    s["pc_before"] = s.groupby(gpk).cumcount()
    s["pa_ord"] = s.groupby(gpb)["at_bat"].rank(method="dense").astype(int)
    s["first_of_type"] = s.groupby(["game_pk", "at_bat", "pitcher", "ft"]).cumcount().eq(0)
    # Same-type dose: earlier pitches of this type, this pitcher to this hitter. On a first-of-type pitch
    # none of them are in the current PA, so this is exactly "earlier plate appearances tonight".
    s["dose"] = s.groupby(gpb + ["ft"]).cumcount()
    before_pa = s.groupby(gpb).cumcount() - s.groupby(["game_pk", "at_bat", "pitcher"]).cumcount()
    s["dose_other"] = before_pa - s["dose"]
    s["share_tonight"] = s.groupby(gpk + ["ft"]).cumcount() / s["pc_before"].where(s.pc_before > 0)
    s["trip3"] = s.pa_ord.eq(3).astype(float)

    base = (s.pa_ord.isin([2, 3]) & s.first_of_type & s.ft.ne("UN") & (s.usage >= 0.15) & (s.usage_n >= 100))
    s["base"] = base
    s["treated"] = s.dose.eq(0)
    s["control"] = s.dose.ge(3)
    unit_any = base & (s.treated | s.control)

    # Whiff-so-far controls, built from donor swings only (swings that can never be units).
    donor = s.swing & ~(unit_any if variant == "donor_units" else base)
    dw = (donor & s.whiff).to_numpy(float)
    ds = donor.to_numpy(float)
    pw, ps = excl_cumsum(s, gpk + ["ft"], dw), excl_cumsum(s, gpk + ["ft"], ds)
    s["p_whiff_tonight"] = (pw + 10 * s.ft.map(m_type).fillna(m_all).to_numpy()) / (ps + 10)
    hw = excl_cumsum(s, gpb, dw) - excl_cumsum(s, ["game_pk", "at_bat", "pitcher"], dw)
    hsw = excl_cumsum(s, gpb, ds) - excl_cumsum(s, ["game_pk", "at_bat", "pitcher"], ds)
    s["h_whiff_vs_p"] = (hw + 5 * m_all) / (hsw + 5)

    # B's box (front-of-plate Savant coordinates in development).
    s["in_box"] = (s.px.abs() < 0.83) & (s.pz > 1.6) & (s.pz < 3.4)
    s["edge"] = np.hypot(s.px, s.pz - 2.5)

    # Neighbour: the hitter this pitcher faced in the PA just before this one.
    pa = s.drop_duplicates(gpk + ["at_bat"])[gpk + ["at_bat", "batter"]].copy()
    pa["nb_batter"] = pa.groupby(gpk)["batter"].shift()
    pa["nb_ab"] = pa.groupby(gpk)["at_bat"].shift()
    s = s.merge(pa[gpk + ["at_bat", "nb_batter", "nb_ab"]], on=gpk + ["at_bat"], how="left")
    u = s[unit_any].copy()
    right = s[gpb + ["ft", "at_bat", "pitch_n"]].sort_values(gpb + ["ft", "at_bat", "pitch_n"]).copy()
    right["nb_cnt"] = right.groupby(gpb + ["ft"]).cumcount() + 1
    right = right.rename(columns={"batter": "nb_batter", "at_bat": "nb_ab"}).sort_values("nb_ab")
    right["nb_ab"] = right.nb_ab.astype(float)
    left = u[gpk + ["nb_batter", "ft", "nb_ab"]].reset_index().dropna(subset=["nb_ab"])
    left["nb_batter"] = left.nb_batter.astype(np.int64)
    left = left.sort_values("nb_ab")
    for tag, exact in (("nb_seen0", False), ("nb_seen0_incl", True)):
        m = pd.merge_asof(left, right[gpk + ["nb_batter", "ft", "nb_ab", "nb_cnt"]], on="nb_ab",
                          by=gpk + ["nb_batter", "ft"], allow_exact_matches=exact, direction="backward")
        u[tag] = pd.Series(m.nb_cnt.fillna(0).eq(0).to_numpy(float), index=m["index"].to_numpy())
    u["nb_seen0"] = u.nb_seen0.fillna(0.0)
    u["nb_seen0_incl"] = u.nb_seen0_incl.fillna(0.0)
    u["log_other"] = np.log1p(u.dose_other)
    u["treat"] = u.treated.astype(float)
    return s, u, {"m_all": m_all, "m_ppa": m_ppa, "m_type": m_type}


PRIMARY_X = ["pc_before", "b_whiff", "b_ppa", "share_tonight", "p_whiff_tonight", "h_whiff_vs_p", "trip3"]
CELL = ["game_pk", "pitcher", "ft", "stand", "balls", "strikes"]


def fe_fit(u, y, xcols, n_boot=1000, seed=6):
    """Within-cell demeaning, then least squares; game-cluster bootstrap with harness.cluster_boot.

    Cells nest inside games, so a game drawn twice keeps the same demeaned rows: the bootstrap sums
    per-game X'X and X'y with the draw counts instead of refitting row by row.
    """
    cell = u.groupby(CELL, sort=False).ngroup().to_numpy()
    M = u[xcols].to_numpy(float)
    Y = u[y].to_numpy(float)
    keep = np.isfinite(M).all(1) & np.isfinite(Y)
    M, Y, cell, games = M[keep], Y[keep], cell[keep], u.game_pk.to_numpy()[keep]
    cm = pd.DataFrame(np.column_stack([M, Y])).groupby(cell).transform("mean").to_numpy()
    Z = np.column_stack([M, Y]) - cm
    X, yy = Z[:, :-1], Z[:, -1]
    est = harness.ols(X, yy)
    gcode, ug = pd.factorize(games)
    k = X.shape[1]
    outer = (X[:, :, None] * X[:, None, :]).reshape(len(X), -1)
    G = pd.DataFrame(outer).groupby(gcode).sum().to_numpy().reshape(-1, k, k)
    H = pd.DataFrame(X * yy[:, None]).groupby(gcode).sum().to_numpy()

    def stat(idx):
        c = np.bincount(idx, minlength=len(ug)).astype(float)
        return np.linalg.solve(np.tensordot(c, G, 1), c @ H)

    bs = harness.cluster_boot(np.arange(len(ug)), stat, n=n_boot, seed=seed)
    return {"est": est, "boot": bs, "n": int(keep.sum()), "games": int(len(ug)), "cells_used": int(len(np.unique(cell)))}


def summ(fit, j):
    """Coefficient j: estimate, bootstrap se, 95% and 97.5% percentile intervals (all in points per 100)."""
    b = fit["boot"][:, j]
    return {"est": 100 * fit["est"][j], "se": 100 * b.std(), "ci95": list(100 * np.quantile(b, [.025, .975])),
            "ci975": list(100 * np.quantile(b, [.0125, .9875]))}


def main():
    season = int(sys.argv[1])
    variant = sys.argv[sys.argv.index("--variant") + 1] if "--variant" in sys.argv else "main"
    if season not in (2024, 2025):
        raise SystemExit("C06 rebuild: 2024 or 2025 only")
    t0 = time.time()
    s, u, tg = build(season, variant)
    res = {"season": season, "variant": variant, "targets": tg}

    # Shared data gates (on the season's pitch table).
    sw = s[s.swing]
    A = u[u.swing]
    res["gates"] = {"pitches": int(len(s)), "typed_share": float(s.ft.ne("UN").mean()),
                    "cls_missing": float(s.cls.isna().mean()), "league_whiff_per_swing": float(sw.whiff.mean()),
                    "A_treated_swings": int(A.treated.sum()), "A_control_swings": int(A.control.sum())}
    located = s.px.notna() & s.pz.notna()
    B = u[u.in_box & u.cls.notna()].copy()
    B["y_swing"] = B.swing.astype(float)
    res["B_gates"] = {"located": float(located.mean()), "box_share": float(s.in_box[located].mean()),
                      "B_treated": int(B.treated.sum()), "B_control": int(B.control.sum())}
    A = A.copy()
    A["y_whiff"] = A.whiff.astype(float)
    res["raw"] = {"A_whiff_treated": float(A[A.treated].whiff.mean()), "A_whiff_control": float(A[A.control].whiff.mean()),
                  "B_swing_treated": float(B[B.treated].y_swing.mean()), "B_swing_control": float(B[B.control].y_swing.mean())}

    xa = ["treat"] + PRIMARY_X
    xb = ["treat"] + PRIMARY_X + ["edge"]
    fits = {"A": fe_fit(A, "y_whiff", xa), "B": fe_fit(B, "y_swing", xb),
            "A_P1": fe_fit(A, "y_whiff", xa + ["log_other"]),
            "A_nb": fe_fit(A, "y_whiff", xa + ["nb_seen0"]), "B_nb": fe_fit(B, "y_swing", xb + ["nb_seen0"]),
            "A_nb_incl": fe_fit(A, "y_whiff", xa + ["nb_seen0_incl"]), "B_nb_incl": fe_fit(B, "y_swing", xb + ["nb_seen0_incl"])}
    out = {}
    for name, f in fits.items():
        out[name] = {"treat": summ(f, 0), "n": f["n"], "games": f["games"], "cells": f["cells_used"]}
        if name != "A" and name != "B":
            out[name]["term"] = summ(f, len(f["est"]) - 1)
    res["fits"] = out

    # Primary test: Holm (larger |z| first at 97.5%, then the other at 95%), P1 and neighbour gates.
    a, b = out["A"]["treat"], out["B"]["treat"]
    za, zb = abs(a["est"] / a["se"]), abs(b["est"] / b["se"])
    order = ["A", "B"] if za >= zb else ["B", "A"]
    ex = {"A": lambda ci: ci[0] > 0, "B": lambda ci: ci[1] < 0}
    first = order[0]
    rej = {first: ex[first](out[first]["treat"]["ci975"])}
    rej[order[1]] = rej[first] and ex[order[1]](out[order[1]]["treat"]["ci95"])
    p1 = out["A_P1"]["term"]
    p1_ok = (p1["ci95"][0] <= 0 <= p1["ci95"][1]) or abs(p1["est"]) < 0.5 * abs(out["A_P1"]["treat"]["est"])

    def nb_ok(key):
        t, own = out[key]["term"]["est"], out[key]["treat"]["est"]
        return not (np.sign(t) == np.sign(own) and abs(t) >= 0.5 * abs(own))

    res["verdict"] = {"holm_order": order, "z": {"A": za, "B": zb}, "rejected": rej, "P1_ok": bool(p1_ok),
                      "nb_ok_A": bool(nb_ok("A_nb")), "nb_ok_B": bool(nb_ok("B_nb")),
                      "A_pass": bool(a["est"] >= 2.0 and rej["A"] and p1_ok and nb_ok("A_nb")),
                      "B_pass": bool(b["est"] <= -4.0 and rej["B"] and nb_ok("B_nb"))}
    res["seconds"] = round(time.time() - t0, 1)
    res["peak_rss_gb"] = round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 2**20, 2)
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, f"rebuild_{season}_{variant}.json"), "w") as fh:
        json.dump(res, fh, indent=1, default=float)
    print(json.dumps({k: res[k] for k in ("gates", "B_gates", "raw", "verdict", "seconds", "peak_rss_gb")}, indent=1, default=float))
    for name, o in out.items():
        line = f"{name:10s} n={o['n']:6d} treat {o['treat']['est']:+6.2f} se {o['treat']['se']:4.2f} 95% [{o['treat']['ci95'][0]:+6.2f}, {o['treat']['ci95'][1]:+6.2f}] 97.5% [{o['treat']['ci975'][0]:+6.2f}, {o['treat']['ci975'][1]:+6.2f}]"
        if "term" in o:
            line += f" | term {o['term']['est']:+6.2f} [{o['term']['ci95'][0]:+6.2f}, {o['term']['ci95'][1]:+6.2f}]"
        print(line)


if __name__ == "__main__":
    main()
