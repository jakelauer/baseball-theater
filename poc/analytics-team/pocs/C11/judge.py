"""C11 frozen judge. Prints PASS or FAIL with the numbers. Run from the worktree root on one core:

    taskset -c 0 python3 poc/analytics-team/pocs/C11/judge.py 2026

Plate umpires and challenge overturns come from the raw 2026 feeds (statsapi_raw_1_2026/, read by zone.load_feeds); a game
whose feed is missing falls back to the extract's `ump` and the Savant challenge table.

Dry runs (development seasons only):
    taskset -c 0 python3 poc/analytics-team/pocs/C11/judge.py 2025            # Statcast reader
    taskset -c 0 python3 poc/analytics-team/pocs/C11/judge.py 2025 --mock     # 2025 rewritten into the 2026 extract format,
                                                                               # with mock challenges, through the 2026 reader

Priors (umpire, venue) use every season from 2023 up to the judged one, on earlier dates only. Every model that is fitted
(league call model, log-loss coefficients) is fitted inside the judged season, out of fold by game; the shrinkage and
umpire-spread constants are frozen in zone.FROZEN. Primary = overall variant, cross-half, original calls: PASS needs (a) and (b).
"""
import argparse
import json
import os
import resource
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import zone  # noqa: E402

T0 = time.time()


def say(*a):
    print(*a, flush=True)


def r4(x):
    return np.round(np.asarray(x, float), 5).tolist()


def gates(diag):
    """Stop BEFORE any outcome if the original-call rebuild cannot be trusted (adversary fixes 2 and 3). Applies whenever raw
    feeds were used (2026, and the mock dry run)."""
    rec = diag.get("reconcile", {})
    if not rec.get("feed_games"):
        return
    by_type = diag.get("overturned_take_reviews_by_type", {})
    say("GATES (before outcomes): overturned take reviews by type", json.dumps(by_type),
        f"| MJ present {rec['mj_present']} | absChallenges reconciliation {rec['rec_share']} over {rec['feed_games_with_abs_summary']} games "
        f"| feed call = extract call {rec['call_share']} over {rec['review_keys']} review keys")
    bad = []
    if not rec["mj_present"]:
        bad.append("no MJ review in any feed (2026 MLB may use another code for ABS challenges)")
    bad += [f"{k}: {v} overturned takes (> 20) of a non-MJ review type" for k, v in by_type.items() if k not in zone.ABS_TYPES and v > 20]
    if rec["rec_share"] is None or rec["rec_share"] < 0.99:
        bad.append(f"absChallenges reconciliation {rec['rec_share']} < 0.99")
    if rec["call_share"] is None or rec["call_share"] < 0.99:
        bad.append(f"feed call = extract call {rec['call_share']} < 0.99")
    if bad:
        raise SystemExit("STOP before outcomes: " + "; ".join(bad))
    say("GATES: all pass")


def legs(d):
    return ", ".join(f"{k} {'yes' if v else 'no'}" for k, v in d["legs"].items())


def run(season, mock=False, n_boot=1000):
    history = [s for s in (2023, 2024, 2025) if s < season]
    hist = [zone.game_cells(zone.league_p(zone.load_savant(s, "mid")[0])) for s in history]
    if mock:
        import dryrun_adapter
        raw, chal, feeds, truth = dryrun_adapter.savant_as_statsapi(season)
        tk, pas, vel, diag = zone.load_statsapi(season, raw=raw, chal=chal, feeds=feeds)
        diag.update(dryrun_adapter.check(tk, truth))
        if not diag["mock_checks_pass"]:
            say("DATA", json.dumps(diag))
            raise SystemExit("MOCK CHECK FAILED: the 2026 reader did not rebuild the known original calls")
    elif season <= 2025:
        tk, pas, vel, diag = zone.load_savant(season, "mid")
    else:
        tk, pas, vel, diag = zone.load_statsapi(season)
        if not diag.get("feeds_complete"):
            say("WARNING: the raw-feed fetch has no DONE marker yet; feedless games use the fallback sources")
    say("DATA", json.dumps(diag))
    if season >= 2026:
        pc = diag.get("plane_check_median_abs_dz_ft")
        say("PLANE CHECK: median |px-plate_X|+|pz-plate_Z| on challenged pitches =", pc,
            "ft -> same plane as the ABS (mid-plate) drawer" if pc is not None and pc < 0.02 else
            "ft -> NOT the ABS plane; the test still holds (league model is refit inside the season), but report it")
    gates(diag)

    def frame(y_col):
        t = tk[tk.known] if y_col == "y" else tk
        t = zone.league_p(t.assign(y=t[y_col]))
        G = zone.game_cells(t)
        allG = zone.add_priors(pd.concat(hist + [G], ignore_index=True).sort_values(["date", "game_pk"]).reset_index(drop=True))
        return t, allG[allG.season == season].reset_index(drop=True)

    t, G = frame("y")
    say(f"takes {len(t)}  games {len(G)}  league log loss {float(zone.log_loss(t.y, t.p).mean()):.5f}")
    out = {"season": season, "mock": mock, "data": diag}

    a = zone.test_a(G, "th", n_boot)
    b = zone.test_b(t, G, "th", n_boot)
    out["primary_a"], out["primary_b"] = a, b
    say(f"(a) cross-half cov {a['cross']:.4f} 95% CI {r4(a['cross_ci'])}; same-half {a['same']:.4f}; ratio {a['ratio']:.2f} "
        f"legs: {legs(a)} -> {'pass' if a['pass'] else 'fail'}  [games {a['games']}]")
    say(f"(b) late edge calls {b['calls']}: log loss league {b['ll_league']:.5f}, career {b['ll_career']:.5f}, alternative {b['ll_alt']:.5f}, "
        f"+cross-half early read {b['ll_full']:.5f}; gain {b['gain'] * 1e4:.2f}e-4 CI {r4(np.asarray(b['gain_ci']) * 1e4)}e-4; "
        f"career gain {b['career_gain'] * 1e4:.2f}e-4 CI {r4(np.asarray(b['career_ci']) * 1e4)}e-4; gain/career {b['ratio']:.2f} (floor {zone.RATIO_FLOOR}); "
        f"legs: {legs(b)} -> {'pass' if b['pass'] else 'fail'}")
    say(f"    description (the screen's original rule): would it be half as useful as the umpire's career? "
        f"gain/career {b['ratio']:.2f} >= 0.50 -> {'yes' if b['half_rule'] else 'no'}")
    if not b["ratio_informative"]:
        say("    NOTE: the career gain's interval includes zero, so the ratio leg is uninformative this season")
    verdict = "PASS" if (a["pass"] and b["pass"]) else "FAIL"

    say("--- secondary reads (labelled; do not change the verdict)")
    s1a, s1b = zone.test_a(G, "tl", n_boot), zone.test_b(t, G, "tl", n_boot)
    out["S1_tilt_a"], out["S1_tilt_b"] = s1a, s1b
    say(f"S1 low tilt: (a) cross {s1a['cross']:.4f} CI {r4(s1a['cross_ci'])} ratio {s1a['ratio']:.2f} -> {'pass' if s1a['pass'] else 'fail'}; "
        f"(b) gain {s1b['gain'] * 1e4:.2f}e-4 CI {r4(np.asarray(s1b['gain_ci']) * 1e4)}e-4 vs tilt-prior gain {s1b['career_gain'] * 1e4:.2f}e-4 "
        f"(ratio {s1b['ratio']:.2f}) -> {'pass' if s1b['pass'] else 'fail'}")
    c = zone.test_c(pas, G, n_boot)
    out["S2_kbb"] = c
    say(f"S2 K-BB innings 4-9: {c['pts_per_sd']:.2f} points per SD of the early read, CI {r4(c['pts_ci'])} (pass: CI > 0) -> "
        f"{'pass' if c['pass'] else 'fail'}  [half-games {c['rows']}, PA {c['PA']}]")
    if (tk.y != tk.y_final).any() or (~tk.known).any():
        tf, Gf = frame("y_final")
        fa, fb = zone.test_a(Gf, "th", n_boot), zone.test_b(tf, Gf, "th", n_boot)
        out["S3_final_a"], out["S3_final_b"] = fa, fb
        say(f"S3 final calls: (a) cross {fa['cross']:.4f} CI {r4(fa['cross_ci'])} ratio {fa['ratio']:.2f} -> {'pass' if fa['pass'] else 'fail'}; "
            f"(b) gain {fb['gain'] * 1e4:.2f}e-4 CI {r4(np.asarray(fb['gain_ci']) * 1e4)}e-4 -> {'pass' if fb['pass'] else 'fail'}")
    else:
        say("S3 final calls: identical to original calls in this season (no challenges)")

    say("--- placebos and negative controls")
    p1a = zone.placebo_neighbor(G, "series", n_boot)
    p1b = zone.placebo_neighbor(G, "park_other", n_boot)
    p2 = zone.placebo_neighbor(G, "ump", n_boot)
    n1 = zone.negative_velocity(vel, G, n_boot)
    p3 = zone.placebo_same_night(G, n_boot)
    p4 = zone.placebo_doubleheader([G], n_boot)
    p4p = zone.placebo_doubleheader(hist + [G], n_boot)
    out["P1a_series"], out["P1b_park_other_series"], out["P2_ump"], out["N1_velocity"] = p1a, p1b, p2, n1
    out["P3_same_night"], out["P4_doubleheader"], out["P4_doubleheader_pooled"] = p3, p4, p4p
    say(f"P1a same series, next game, other plate umpire (series environment): cross {p1a['cross']:.4f} CI {r4(p1a['ci'])} "
        f"[pairs {p1a['pairs']}] (expect < primary {a['cross']:.4f}) -> {'ok' if p1a['cross'] < a['cross'] else 'FLAG'}")
    say(f"P1b same venue within 4 days, other series and umpire (venue, tracking): cross {p1b['cross']:.4f} CI {r4(p1b['ci'])} "
        f"[pairs {p1b['pairs']}] (expect < 0.5 x primary = {0.5 * a['cross']:.4f}) -> {'ok' if p1b['cross'] < 0.5 * a['cross'] else 'FLAG'}")
    say(f"P2 same umpire, his next game: cross {p2['cross']:.4f} CI {r4(p2['ci'])} [pairs {p2['pairs']}] "
        f"(expect < primary {a['cross']:.4f}) -> {'ok' if p2['cross'] < a['cross'] else 'FLAG'}")
    say(f"N1 late pitch speed vs own norm: cov {n1['cov']:.5f} CI {r4(n1['ci'])}, corr {n1['corr']:.3f} [games {n1['games']}] "
        f"(expect CI to include 0) -> {'ok' if n1['ci'][0] <= 0 <= n1['ci'][1] else 'FLAG'}")
    say(f"P3 same night, other venues and umpires: cross {p3['cross']:.4f} CI {r4(p3['ci'])} [games {p3['games']}] "
        f"(expect CI to include 0) -> {'ok' if p3['ci'][0] <= 0 <= p3['ci'][1] else 'FLAG'}")
    for lab, q in ((f"{season}", p4), (f"pooled {min([season] + history)}-{season}", p4p)):
        say(f"P4 doubleheader partner, other plate umpire ({lab}; description, underpowered): cross {q['cross']:.4f} CI {r4(q['ci'])} "
            f"[pairs {q['pairs']}] vs primary on the same games {q['primary_same_games']:.4f} "
            f"(expect below it) -> {'ok' if q['cross'] < q['primary_same_games'] else 'FLAG'}")

    say("--- description")
    for lo, hi in ((4, 6), (7, 9)):
        Gw = zone.game_cells(t, (lo, hi)).merge(G[["game_pk"]], on="game_pk")
        dw = zone.cov_pairs(Gw, "th", "loo")
        out[f"window_{lo}_{hi}"] = {"cross": zone.cross_cov(dw), "same": zone.same_cov(dw)}
        say(f"innings {lo}-{hi}: cross {out[f'window_{lo}_{hi}']['cross']:.4f}, same {out[f'window_{lo}_{hi}']['same']:.4f}")
    tau = zone.FROZEN["tau_game2_cross"]
    rel = float(pd.concat([tau / (tau + 1 / G[f"I_{h}E"]) for h in "TB"]).mean())
    say(f"reliability of one half's three-inning read {rel:.3f}; of both halves {float((tau / (tau + 1 / (G.I_TE + G.I_BE))).mean()):.3f}")
    say(f"umpire spread this season (SD, logit): {np.sqrt(max(zone_tau(G), 0)):.3f}; tonight's-zone spread beyond the umpire's season level (SD): "
        f"{np.sqrt(max(a['cross'], 0)):.3f}")
    out["verdict"] = verdict
    out["peak_mb"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss // 1024
    os.makedirs(zone.SCRATCH, exist_ok=True)
    json.dump(out, open(f"{zone.SCRATCH}/judge_{season}{'_mock' if mock else ''}.json", "w"), indent=1, default=lambda o: r4(o))
    say(f"{verdict}: C11 tonight's zone, season {season}{' (MOCK dry run)' if mock else ''}: (a) {'pass' if a['pass'] else 'fail'}, "
        f"(b) {'pass' if b['pass'] else 'fail'}{'' if b['ratio_informative'] else ' (ratio leg uninformative)'}. [{time.time() - T0:.0f} s, peak {out['peak_mb']} MB]")
    return out


def zone_tau(G):
    """Method-of-moments umpire spread in the judged season (description only)."""
    u = G.assign(r=G.thG * G.IG).groupby("ump")[["r", "IG"]].sum()
    th, I = u.r / u.IG, u.IG
    return float(np.average((th - np.average(th, weights=I)) ** 2, weights=I) - len(I) / I.sum())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("season", type=int)
    ap.add_argument("--mock", action="store_true", help="dry run: a development season through the 2026 reader")
    ap.add_argument("--boot", type=int, default=1000)
    a = ap.parse_args()
    if a.season >= 2026 and a.mock:
        raise SystemExit("--mock is for development seasons only")
    run(a.season, a.mock, a.boot)
