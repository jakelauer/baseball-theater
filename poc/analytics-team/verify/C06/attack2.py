"""C06 adversary, part 2: neighbour-placebo mechanism and co-primary B's other-type (P1-style) check.
Development seasons only.   python3 poc/analytics-team/verify/C06/attack2.py 2025 [B]
"""
import os, sys, time
os.environ.setdefault("OMP_NUM_THREADS", "1"); os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
sys.path.insert(0, "/home/user/baseball-theater/.claude/worktrees/poc-analytics-team/poc/analytics-team/pocs/C06")
import numpy as np, pandas as pd
import c06

SEASON = int(sys.argv[1]); BR = int(sys.argv[2]) if len(sys.argv) > 2 else 200
assert 2023 <= SEASON <= 2025
t0 = time.time(); X = c06.PRIMARY_X
d = c06.build(SEASON, "fine")
T = 7
# neighbour identity (same rule as c06.neighbour_dose): bpg of the hitter faced just before, his side, and his
# per-type dose before this trip; plus side-specific share of this type tonight (c06.share_today pools both sides)
bpg = d.bpg.to_numpy(); f = pd.DataFrame({"bpg": bpg, "pg": d.pg.to_numpy(), "ab": d.at_bat.to_numpy(), "side": d.side.to_numpy()}) \
    .groupby("bpg").agg(pg=("pg", "first"), ab=("ab", "min"), side=("side", "first")).sort_values(["pg", "ab"])
prev = pd.Series(f.index.to_numpy()).groupby(f.pg.to_numpy()).shift(1)
nbmap = np.full(bpg.max() + 1, -1); nbmap[f.index.to_numpy()] = prev.fillna(-1).astype(int).to_numpy()
side_of = np.full(bpg.max() + 1, -1); side_of[f.index.to_numpy()] = f.side.to_numpy()
nbb = nbmap[bpg]
d["nb_same_side"] = np.where(nbb >= 0, (side_of[np.maximum(nbb, 0)] == d.side.to_numpy()).astype(np.float32), np.nan)
I = np.zeros((len(d), T), np.float32); ok = d.ti.to_numpy() >= 0; I[np.nonzero(ok)[0], d.ti.to_numpy()[ok]] = 1
key = d.pg.to_numpy() * 2 + d.side.to_numpy()
cum = pd.DataFrame(I).groupby(key, sort=False).cumsum().to_numpy() - I
n_side = pd.Series(np.ones(len(d))).groupby(key, sort=False).cumsum().to_numpy() - 1
d["share_side"] = np.where(ok, cum[np.arange(len(d)), np.clip(d.ti.to_numpy(), 0, T - 1)] / np.maximum(n_side, 1), np.nan).astype(np.float32)
d["unused_side"] = d.share_side.eq(0).astype(np.float32)          # type not yet thrown to this side tonight
print(f"built {SEASON} {time.time() - t0:.0f}s")

s = c06.primary_units(d); t = c06.primary_units(d, swings=False); bx = t[t.box.eq(1)]
F = lambda df, y, xs, **k: c06.fe_fit(df, y, xs, B=BR, seed=6, **k)
def show(label, r, name="treat", scale=100.0):
    print(f"  {label:64s} {c06.fmt(r, name, scale)}  n={r['_n']}")

print(f"\n=== {SEASON}")
print(f"neighbour same side: share {s.nb_same_side.mean():.3f}; nb_first=1 rate if same side {s.loc[s.nb_same_side == 1, 'nb_first'].mean():.3f}, opposite {s.loc[s.nb_same_side == 0, 'nb_first'].mean():.3f}")
print("-- A neighbour term by neighbour's batting side")
for lab, m in (("same side", s.nb_same_side.eq(1)), ("opposite side", s.nb_same_side.eq(0))):
    r = F(s[m], "whiff", ["treat", "nb_first"] + X); show(f"A nb_first, neighbour {lab}", r, "nb_first"); show("   own", r)
show("A nb_first + nb_same_side + interaction", F(s.assign(nbx=s.nb_first * (1 - s.nb_same_side)), "whiff", ["treat", "nb_first", "nb_same_side", "nbx"] + X), "nb_first")
show("A nb_first with side-specific share_side + unused_side", F(s, "whiff", ["treat", "nb_first", "share_side", "unused_side"] + X), "nb_first")
r = F(s, "whiff", ["treat", "share_side", "unused_side"] + X); show("A own effect with side-specific usage controls", r)
show("   unused_side (type not yet thrown to this side tonight)", r, "unused_side")
print("-- controls only (3+ looks): where the neighbour term lives")
c = s[s.treat.eq(0)].copy()
print(f"   controls: mean dose if nb_first=1 {c.loc[c.nb_first == 1, 'dose_prior'].mean():.2f}, if 0 {c.loc[c.nb_first == 0, 'dose_prior'].mean():.2f}; "
      f"trip3 share {c.loc[c.nb_first == 1, 'trip3'].mean():.2f} vs {c.loc[c.nb_first == 0, 'trip3'].mean():.2f}; b_wsf {c.loc[c.nb_first == 1, 'b_wsf'].mean():.3f} vs {c.loc[c.nb_first == 0, 'b_wsf'].mean():.3f}")
show("controls: nb_first", F(c, "whiff", ["nb_first"] + X), "nb_first")
show("controls: nb_first + l_dose", F(c, "whiff", ["nb_first", "l_dose"] + X), "nb_first")
show("controls: nb_first, trip 2 only", F(c[c.trip.eq(2)], "whiff", ["nb_first"] + [x for x in X if x != "trip3"]), "nb_first")
show("controls: nb_first, trip 3 only", F(c[c.trip.eq(3)], "whiff", ["nb_first"] + [x for x in X if x != "trip3"]), "nb_first")
show("controls: nb_first + share_side + unused_side", F(c, "whiff", ["nb_first", "share_side", "unused_side"] + X), "nb_first")
print("-- B: other-type exposure (the P1 check A has and B lacks)")
XB = ["treat", "edge"] + X
r = F(bx, "swing_f", XB + ["l_other"]); show("B + l_other: treat", r); show("B + l_other: l_other (per log unit)", r, "l_other")
r = F(bx, "swing_f", ["l_dose", "l_other", "edge"] + X); show("B continuous: l_dose", r, "l_dose"); show("B continuous: l_other", r, "l_other")
ba = c06.all_dose_swings(d)  # not used for B; B continuous on all doses below
tb = d[c06.base_mask(d) & d.box.eq(1).to_numpy()]
r = F(tb, "swing_f", ["l_dose", "l_other", "edge"] + X); show("B all doses continuous: l_dose", r, "l_dose"); show("B all doses continuous: l_other", r, "l_other")
r = F(bx, "swing_f", XB + ["l_nprior"]); show("B + l_nprior: treat", r); show("B + l_nprior: l_nprior", r, "l_nprior")
r = F(bx, "swing_f", XB + ["pitch_n"]); show("B + pitch number in PA: treat", r); show("B + pitch number in PA: pitch_n", r, "pitch_n")
r = F(s, "whiff", ["treat", "l_nprior"] + X); show("A + l_nprior: treat", r); show("A + l_nprior: l_nprior", r, "l_nprior")
print("-- B on other-type: P2-style binary among controls (some OTHER qualifying type never shown)")
cb = t[t.box.eq(1) & t.treat.eq(0) & t.oth_any & (t.oth_unseen | t.oth_all3)].copy(); cb["oth_treat"] = cb.oth_unseen.astype(np.float32)
show(f"B P2: oth_treat (n {int(cb.oth_treat.sum())}/{int((1 - cb.oth_treat).sum())})", F(cb, "swing_f", ["oth_treat", "edge"] + X), "oth_treat")
print(f"done {time.time() - t0:.0f}s")
