"""R02 attack A3 (dev seasons only): does something that comes with long sits lower velocity anyway?
Each read is the primary (pitch 1, long - short, in-game baseline) under a harder control, via the frozen r02 functions.
Run from the worktree root: python3 poc/analytics-team/verify/R02/attack/a3_confounds.py 2024"""
import sys
sys.path.insert(0, "poc/analytics-team/pocs/R02")
import numpy as np, pandas as pd
import r02 as R

yr = int(sys.argv[1]); assert yr in (2023, 2024)
d, _ = R.speed_quality(R.load_extract(R.extract_dir(yr)))
S = R.build(d, earlier_only_variant=True)
P, t, ap = S["pin"].copy(), S["t"], S["all_pin"]
L, Sh = R.arms(P.sit.values)
cf = R.cells(P, True)


def show(lab, r, k=1.0, u=" mph"):
    print("  %-66s %s" % (lab, R.fmt(r, k, u)))


show("primary (frozen)", R.matched_diff(P, "mid_p1", L, Sh, cf))
# --- arm composition before matching
for c in ("starter", "top", "inning", "first", "prev_npit", "lead"):
    print("    mean %-10s long %.3f short %.3f" % (c, P[c][L].mean(), P[c][Sh].mean()))
# --- harder cells
cf_top = np.char.add(cf.astype(str), "_" + P.top.astype(str).values)
show("+ home/away (top) in the cell", R.matched_diff(P, "mid_p1", L, Sh, cf_top))
cf_st = np.char.add(cf.astype(str), "_" + P.starter.astype(str).values)
show("+ starter/reliever in the cell", R.matched_diff(P, "mid_p1", L, Sh, cf_st))
fine = (P.inning.astype(str) + "_" + (P["first"] // 5).astype(str) + "_" + (P.prev_npit // 4).astype(int).astype(str)).values
show("exact inning x 5-pitch count bins x 4-pitch prev-inning bins (no lead)", R.matched_diff(P, "mid_p1", L, Sh, fine))
lead8 = (P.inning.clip(upper=7).astype(str) + "_" + (P["first"] // 15).clip(upper=6).astype(str) + "_" +
         (P.prev_npit // 8).clip(upper=4).astype(int).astype(str) + "_" + P.lead_raw.clip(-8, 8).astype(int).astype(str)).values if "lead_raw" in P else None
small = (P.lead.abs() <= 2).values
show("only |lead| <= 2 at his first pitch", R.matched_diff(P, "mid_p1", L & small, Sh & small, cf))
# --- pitcher (season) fixed effect: subtract his leave-one-out mean pitch-1 deviation over all his innings
v = P.mid_p1
g = P.pitcher
s_, n_ = v.groupby(g).transform("sum"), v.notna().groupby(g).transform("sum")
P["p1_fe"] = np.where(n_ > 1, v - (s_ - v) / (n_ - 1), np.nan)
show("pitcher-season fixed effect (leave-one-out mean removed)", R.matched_diff(P, "p1_fe", L, Sh, cf))
# --- look-ahead baseline: does a long sit change how many later innings feed the baseline?
later = ap.groupby(["game_pk", "pitcher"]).inning.max().rename("last_inn").reset_index()
P = P.merge(later, on=["game_pk", "pitcher"], how="left")
P["n_after"] = (P.last_inn - P.inning).astype(float)
show("innings he pitches after this one (count), long - short", R.matched_diff(P, "n_after", L, Sh, cf), 1, " inn")
show("V5 earlier-innings-only baseline (no look-ahead)", R.matched_diff(P, "ear_p1", L, Sh, cf))
# --- first-pitch type: is it one fastball type?
x = t.merge(P[R.KEY + ["first"]], on=R.KEY)
f1 = x[x.pidx == x["first"]][R.KEY + ["pitch_type"]].rename(columns={"pitch_type": "pt1"})
P = P.merge(f1, on=R.KEY, how="left")
for pt in ("FF", "SI", "FC"):
    m = (P.pt1 == pt).values
    show(f"first pitch {pt} only", R.matched_diff(P, "mid_p1", L & m, Sh & m, cf))
# --- within team-game permutation of the sit (keeps the night, the park, the team's offense, the opponent)
rng = np.random.default_rng(5)
ests = []
grp = P.groupby(["game_pk", "top"]).indices
for _ in range(30):
    sp = P.sit.values.copy()
    for idx in grp.values():
        if len(idx) > 1:
            sp[idx] = sp[rng.permutation(idx)]
    l_, s_ = R.arms(sp)
    r = R.matched_diff(P, "mid_p1", l_, s_, cf, ) if False else None
    vv = P.mid_p1.values; ok = np.isfinite(vv)
    w, kt = R.cellw(cf[l_ & ok], cf[s_ & ok])
    ests.append(vv[l_ & ok][kt].mean() - np.sum(vv[s_ & ok] * w) / w.sum())
print("  sit shuffled within team-game (30 shuffles): mean %+.3f, sd %.3f, min %+.3f, max %+.3f" % (np.mean(ests), np.std(ests), np.min(ests), np.max(ests)))
# --- bootstrap that re-estimates the control weights in every draw (the frozen one keeps full-sample weights)


def boot_rew(col, long, short, cell, b=300, seed=7):
    v = P[col].values.astype(float); ok = np.isfinite(v)
    lt, st = long & ok, short & ok
    ci, cu = pd.factorize(np.r_[cell[lt], cell[st]])
    ct, cc = ci[:lt.sum()], ci[lt.sum():]
    vt, vc = v[lt], v[st]
    games, inv = np.unique(np.r_[P.game_pk.values[lt], P.game_pk.values[st]], return_inverse=True)
    it, ic = inv[:lt.sum()], inv[lt.sum():]
    K = len(cu)
    rng = np.random.default_rng(seed)

    def est(mt, mc):
        nt = np.bincount(ct, mt, K); nc = np.bincount(cc, mc, K)
        keep = (nc > 0) & (nt > 0)
        mt_t = np.bincount(ct, mt * vt, K); mc_c = np.bincount(cc, mc * vc, K)
        wt = nt[keep] / nt[keep].sum()
        return np.sum(wt * mt_t[keep] / nt[keep]) - np.sum(wt * mc_c[keep] / nc[keep])
    e0 = est(np.ones(len(vt)), np.ones(len(vc)))
    out = []
    for _ in range(b):
        m = np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games)).astype(float)
        out.append(est(m[it], m[ic]))
    lo, hi = np.percentile(out, [2.5, 97.5])
    return e0, lo, hi, np.std(out)


for lab, col, arm in (("mark 1 pitch 1", "mid_p1", R.arms(P.sit.values)), ("mark 3 future placebo", "mid_p1", R.arms(P.sit_next.values)),
                      ("mark 5 pitches 11-20", "mid_late", R.arms(P.sit.values))):
    fr = R.matched_diff(P, col, arm[0], arm[1], R.cells(P, True))
    e, lo, hi, se = boot_rew(col, arm[0], arm[1], R.cells(P, True))
    print("  %-24s frozen %+.3f [%+.3f, %+.3f] se %.3f | weights re-estimated per draw %+.3f [%+.3f, %+.3f] se %.3f" % (
        lab, fr["est"], fr["lo"], fr["hi"], np.std(fr["draws"]), e, lo, hi, se))
