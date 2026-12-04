"""R02 development on 2023 and 2024 only (emulated Stats API extract; run emulate_statsapi.py first).
Run from the worktree root: python3 poc/analytics-team/pocs/R02/develop.py
Prints every read and variant tried, then the power simulation. Writes scratch/dev_results.json (git-ignored).
One core, under 1.5 GB, a few minutes.
"""
import json, os, sys
os.environ["OMP_NUM_THREADS"] = "1"
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import r02 as R

OUT = {}


def show(label, r, k=1.0, unit=" mph"):
    print("   %-58s %s" % (label, R.fmt(r, k, unit)))
    return {kk: (float(v) if np.isscalar(v) else None) for kk, v in r.items() if kk not in ("draws", "bins")} | {"se": float(np.std(r["draws"]) * k)}


for yr in (2023, 2024):
    print("=" * 40, yr)
    res = {}
    d0 = R.load_extract(R.extract_dir(yr))
    d, fill = R.speed_quality(d0)
    S = R.build(d, earlier_only_variant=True)
    P, t = S["pin"], S["t"]
    L, Sh = R.arms(P.sit.values)
    cf, cs = R.cells(P, True), R.cells(P, False)
    print(" data: games %d (dropped for speed fill < %.2f: %d), thrown pitches %d, mean sit %.1f, median fill %.4f" % (
        d.game_pk.nunique(), R.MIN_SPEED_FILL, (fill < R.MIN_SPEED_FILL).sum(), len(t), S["sits"].sit.mean(), fill.median()))
    print(" pitcher-innings after his own previous inning (started the half): %d; long %d, short %d; pitch-1 fastball with baseline: long %d, short %d"
          % (len(P), L.sum(), Sh.sum(), (L & P.mid_p1.notna()).sum(), (Sh & P.mid_p1.notna()).sum()))
    res["n"] = {"games": int(d.game_pk.nunique()), "pin": len(P), "long": int(L.sum()), "short": int(Sh.sum()),
                "p1_long": int((L & P.mid_p1.notna()).sum()), "p1_short": int((Sh & P.mid_p1.notna()).sum())}

    print(" PRE-REGISTERED READS (full matching cell)")
    res["primary"] = show("1 PRIMARY pitch 1, long - short, in-game baseline", R.matched_diff(P, "mid_p1", L, Sh, cf))
    ds = R.dose_slope(P, "mid_p1", cf)
    res["dose"] = show("2 dose slope, mph per 10 pitches of sitting (cell FE)", ds)
    print("     bin means (raw, pitch 1 vs in-game baseline):")
    print("     " + ds["bins"].round(3).T.to_string().replace("\n", "\n     "))
    res["dose_bins"] = ds["bins"]["mean"].round(3).tolist()
    l2, s2 = R.arms(P.sit_next.values)
    res["future"] = show("3 placebo: future sit (after this inning)", R.matched_diff(P, "mid_p1", l2, s2, cf))
    l3, s3 = R.arms(P.sit_past.values)
    res["past"] = show("4 placebo: past sit (before his previous inning)", R.matched_diff(P, "mid_p1", l3, s3, cf))
    res["late"] = show("5 pitches 11-20 of the inning", R.matched_diff(P, "mid_late", L, Sh, cf))

    print(" SECONDARY READS (pre-registered as secondary)")
    res["s1_f5"] = show("S1 first five pitches, in-game baseline", R.matched_diff(P, "mid_f5", L, Sh, cf))
    res["s2_prev"] = show("S2 pitch 1, H7's previous-inning baseline", R.matched_diff(P, "prv_p1", L, Sh, cf))
    z = (P.sit_runs == 0).values
    res["s3_scoreless"] = show("S3 pitch 1, scoreless sits (RBI sum 0) only", R.matched_diff(P, "mid_p1", L & z, Sh & z, cf))

    print(" SELECTION REPORT (required by the screen)")
    rr, an = R.selection_report(S["cand"])
    print("   candidates who finished their half and could come back: %d" % len(S["cand"]))
    res["sel_return"] = show("return rate, long - short (points)", rr, 100, " pts")
    res["sel_anom"] = show("previous-inning speed anomaly among returners", an)

    print(" DEVELOPMENT VARIANTS (not pre-registered)")
    v = {}
    v["p1_mid_simple"] = show("V1 pitch 1, in-game baseline, inning x pitch-count cells", R.matched_diff(P, "mid_p1", L, Sh, cs))
    v["f5_mid_simple"] = show("V2 first five, in-game baseline, simple cells", R.matched_diff(P, "mid_f5", L, Sh, cs))
    v["p1_prv_simple"] = show("V3 pitch 1, previous-inning baseline, simple cells", R.matched_diff(P, "prv_p1", L, Sh, cs))
    v["f5_prv_simple"] = show("V4 first five, previous-inning baseline, simple cells (H7's headline)", R.matched_diff(P, "prv_f5", L, Sh, cs))
    v["p1_ear"] = show("V5 pitch 1, earlier-innings-only baseline (no look-ahead)", R.matched_diff(P, "ear_p1", L, Sh, cf))
    for c, lab in (("mid_d23", "pitches 2-3"), ("mid_d45", "pitches 4-5"), ("mid_d610", "pitches 6-10")):
        v["decay_" + c] = show("V6 decay: %s" % lab, R.matched_diff(P, c, L, Sh, cf))
    for lab, m in (("starters", P.starter.values == 1), ("relievers", P.starter.values == 0)):
        v["p1_" + lab] = show("V7 pitch 1, %s only" % lab, R.matched_diff(P, "mid_p1", L & m, Sh & m, cf))
    mid = (P.sit >= 13).values & (P.sit <= 22).values
    v["past_mid"] = show("V8 past-sit placebo, current sit held at 13-22", R.matched_diff(P, "mid_p1", l3 & mid, s3 & mid, cf))
    v["dose_simple"] = show("V9 dose slope, simple-cell FE", R.dose_slope(P, "mid_p1", cs))
    # V10: the lead built from RBI misses some runs; zero out 10% of scoring PAs at random and rebuild the cells
    rng = np.random.default_rng(11)
    dd = d.copy()
    pa = dd.drop_duplicates(["game_pk", "at_bat"])
    drop = pa[(pa.rbi > 0).values & (rng.random(len(pa)) < 0.10)][["game_pk", "at_bat"]]
    dd.loc[pd.MultiIndex.from_frame(dd[["game_pk", "at_bat"]]).isin(pd.MultiIndex.from_frame(drop)), "rbi"] = 0.0
    sc2 = R.half_scores(dd)
    P2 = P.drop(columns=["lead"]).merge(sc2[["game_pk", "inning", "top", "lead_fld"]], on=["game_pk", "inning", "top"], how="left")
    P2["lead"] = P2.lead_fld.fillna(0).clip(-4, 4).astype(int)
    v["lead_noisy"] = show("V10 primary with 10% of scoring PAs' RBI zeroed", R.matched_diff(P2, "mid_p1", L, Sh, R.cells(P2, True)))
    # V11: sit counted over every pitch row (automatic balls/strikes and untracked pitches included), as the probe did
    sa = d[d.pitch_n > 0].groupby(["game_pk", "inning", "top"]).size().rename("sit").reset_index()
    sit_all = R.lookup_sit(P, sa, P.inning.values, P.top.values, "sit")
    la, sa_ = R.arms(sit_all)
    v["sit_allrows"] = show("V11 primary, sit counted over all pitch rows", R.matched_diff(P, "mid_p1", la, sa_, cf))
    print("   corr(sit, sit_past) %.3f, corr(sit, sit_next) %.3f" % (P[["sit", "sit_past"]].corr().iloc[0, 1], P[["sit", "sit_next"]].corr().iloc[0, 1]))
    # power inputs: per-arm SD of pitch 1
    a, b = P.mid_p1.values[L], P.mid_p1.values[Sh]
    a, b = a[np.isfinite(a)], b[np.isfinite(b)]
    print("   pitch-1 SD long %.2f, short %.2f mph" % (a.std(), b.std()))
    res["variants"] = v
    OUT[yr] = res
    del d0, d, S, P, t, dd

# ---------------------------------------------------------------- power: chance every pass mark holds if 2026 looks like development
print("=" * 40, "power (10,000 simulated judge seasons, each read ~ Normal(dev mean of 2023/2024, dev bootstrap SE))")
rng = np.random.default_rng(7)
N = 10000


def draw(key):
    mu = np.mean([OUT[y][key]["est"] for y in OUT])
    se = np.mean([OUT[y][key]["se"] for y in OUT])
    return mu, se, rng.normal(mu, se, N)


def passes(shrink=1.0):
    mu, se, e = draw("primary")
    e = (e - mu) + mu * shrink
    ok_p = (e >= -0.80) & (e <= -0.30) & (e + 1.96 * se < -0.15)
    mud, sed, ed = draw("dose")
    ed = (ed - mud) + mud * shrink
    ok_d = ed + 1.96 * sed < 0
    muf, sef, ef = draw("future")
    ok_f = (np.abs(ef) <= 0.10) & (np.abs(ef) < 1.96 * sef)
    _, _, ep = draw("past")
    ok_pa = ep >= -0.10
    _, _, el = draw("late")
    ok_l = np.abs(el) <= 0.10
    parts = {"primary": ok_p.mean(), "dose": ok_d.mean(), "future": ok_f.mean(), "past": ok_pa.mean(), "late": ok_l.mean()}
    return parts, (ok_p & ok_d & ok_f & ok_pa & ok_l).mean(), (ok_p & ok_d & ok_f & ok_pa).mean()


pw = {}
for sh in (1.0, 0.8, 0.6):
    parts, allp, core = passes(sh)
    pw[str(sh)] = {"parts": parts, "all": allp, "core4": core}
    print("   effect x%.1f: all five %.3f; marks 1-4 %.3f; " % (sh, allp, core) + ", ".join("%s %.3f" % kv for kv in parts.items()))
OUT["power"] = pw
os.makedirs(os.path.join(R.HERE, "scratch"), exist_ok=True)
with open(os.path.join(R.HERE, "scratch", "dev_results.json"), "w") as f:
    json.dump(OUT, f, indent=1, default=float)
