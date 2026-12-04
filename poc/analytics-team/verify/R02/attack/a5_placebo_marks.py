"""R02 attack A5 (dev seasons only): are the placebos mechanically tilted by the frozen baseline, and can marks pass on noise?
- A long sit before inning j slows inning j's pitches 6-20 (the decay residue); those pitches feed the in-game baseline of
  every OTHER inning, so a long past or future sit lowers inning i's baseline and pushes inning i's deviation UP.
  Re-read the placebos and the primary with a baseline that skips the adjacent innings (i-1, i+1) too.
- Mark 5 and mark 4 under the development truth: chance of passing with correlated reads (joint game bootstrap).
Run from the worktree root: python3 poc/analytics-team/verify/R02/attack/a5_placebo_marks.py 2024"""
import sys
sys.path.insert(0, "poc/analytics-team/pocs/R02")
import numpy as np, pandas as pd
import r02 as R

yr = int(sys.argv[1]); assert yr in (2023, 2024)
d, _ = R.speed_quality(R.load_extract(R.extract_dir(yr)))
S = R.build(d)
P, F = S["pin"].copy(), S["F"]
cf = R.cells(P, True)

# baseline from his other innings excluding i-1, i, i+1 (k >= 5, same type, >= 5 pitches)
gk = ["game_pk", "pitcher", "pitch_type"]
M = F[F.k >= R.K_BASE]
ins = M.groupby(gk + ["inning"]).speed.agg(["sum", "count"]).reset_index()
tot = M.groupby(gk).speed.agg(["sum", "count"]).rename(columns={"sum": "ts", "count": "tn"}).reset_index()
x = F.merge(tot, on=gk, how="left")
s_, n_ = x.ts.fillna(0).values.copy(), x.tn.fillna(0).values.copy()
for off in (-1, 0, 1):
    q = ins.copy(); q["inning"] = q.inning - off   # inning j's totals keyed to i = j - off
    y = F[gk + ["inning"]].merge(q, on=gk + ["inning"], how="left")
    s_ -= y["sum"].fillna(0).values; n_ -= y["count"].fillna(0).values
bna = np.where(n_ >= R.MIN_BASE, s_ / np.where(n_ > 0, n_, 1), np.nan)
v = R.inning_values(F, F.speed.values - bna, "nadj_")
P = P.merge(v[R.KEY + ["nadj_p1", "nadj_late"]], on=R.KEY, how="left")


def show(lab, r):
    print("  %-58s %s" % (lab, R.fmt(r, 1, " mph")))


for lab, sit in (("primary (sit)", P.sit), ("future placebo (sit_next)", P.sit_next), ("past placebo (sit_past)", P.sit_past)):
    l, s = R.arms(sit.values)
    show(lab + ", frozen baseline", R.matched_diff(P, "mid_p1", l, s, cf))
    show(lab + ", baseline skips adjacent innings", R.matched_diff(P, "nadj_p1", l, s, cf))
l, s = R.arms(P.sit.values)
show("mark 5 pitches 11-20, baseline skips adjacent innings", R.matched_diff(P, "nadj_late", l, s, cf))
# effect of a long sit on the NEXT inning's pitches 6+ (what feeds neighbours' baselines): his k>=5 deviation in inning j,
# classed by the sit before j
show("pitches 6-10 of the inning (k 5-9), long - short", R.matched_diff(P, "mid_d610", l, s, cf))

# joint bootstrap of marks 1, 3, 4, 5 (same draws: seed 7 bootstrap uses the same game resample only if the game sets
# match, so re-draw jointly here)
games = np.unique(P.game_pk.values); G = len(games)
gi = np.searchsorted(games, P.game_pk.values)
rng = np.random.default_rng(7)
specs = [("m1", "mid_p1", R.arms(P.sit.values)), ("m3", "mid_p1", R.arms(P.sit_next.values)),
         ("m4", "mid_p1", R.arms(P.sit_past.values)), ("m5", "mid_late", R.arms(P.sit.values))]
pre = {}
for k, col, (lo_, sh_) in specs:
    vv = P[col].values.astype(float); ok = np.isfinite(vv)
    lt, st = lo_ & ok, sh_ & ok
    w, kt = R.cellw(cf[lt], cf[st])
    pre[k] = (vv[lt][kt], gi[lt][kt], vv[st], gi[st], w)
out = {k: [] for k in pre}
for _ in range(400):
    m = np.bincount(rng.integers(0, G, G), minlength=G).astype(float)
    for k, (vt, it, vc, ic, w) in pre.items():
        mt, mc = m[it], m[ic] * w
        out[k].append(np.sum(vt * mt) / mt.sum() - np.sum(vc * mc) / mc.sum())
o = pd.DataFrame(out)
print("  joint bootstrap correlations of the reads:\n   " + o.corr().round(2).to_string().replace("\n", "\n   "))
print("  sd: " + ", ".join("%s %.3f" % (k, o[k].std()) for k in o))
# chance mark 5 passes if the truth is the dev residue (mean of 2023/2024 = -0.118), and if truth is -0.15
for tr in (-0.118, -0.15, -0.20):
    e = o.m5 - o.m5.mean() + tr
    print("  P(mark 5 passes | true pitches 11-20 = %+.3f) = %.2f" % (tr, (e.abs() <= 0.10).mean()))
# what confound size in the claim's direction would mark 4 catch? it passes when est >= -0.10; selection adds ~+0.14
for c in (0.0, -0.10, -0.20, -0.25, -0.30):
    e = o.m4 + c
    print("  P(mark 4 passes | a confound of %+.2f added to the dev past placebo) = %.2f" % (c, (e >= -0.10).mean()))
