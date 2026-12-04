"""C04 build adversary checks on development Savant seasons (2023, 2024 only; never 2025/2026). One core.
Run: python3 poc/analytics-team/verify/C04/attack.py <season>   (about a minute, ~1.3 GB)
Prints: weight concentration; trimmed cells; leave-heaviest-out; reliever/inning truncation; window position
profile; P1 weighting; pitcher-cluster vs game bootstrap; placebo noise false-flag rate."""
import os, sys
os.environ["OMP_NUM_THREADS"] = "1"; os.environ["OPENBLAS_NUM_THREADS"] = "1"
sys.path.insert(0, "poc/analytics-team/pocs/C04")
import numpy as np, pandas as pd
from scipy.stats import norm as N
import retreat as R
Y = int(sys.argv[1]); assert Y in (2023, 2024)
TERMS = ("pre", "margin", "pc", "park")
cellsdf = pd.read_csv(os.path.join(R.FROZEN, "cells_nospray.csv")); cells = cellsdf.cell.astype(str)
T, d, norm = R.season_triggers(Y, None)
S = R.restrict(T, False, cells)
X = R.design(S, TERMS)
base = R.retreat_coef(S, X)
print(f"season {Y}: primary {base:+.2f}  HR {int(S.hr.sum())} out {int((1 - S.hr).sum())}")

def boot(S, fn, B=300, by="game_pk"):
    S = S.assign(game_pk=S[by]) if by != "game_pk" else S
    e, lo, hi, dr = R.game_boot(S, fn, B=B, seed=4)
    return e, lo, hi, float(np.nanstd(dr))

def reg(S, label, size="n_post", B=300, terms=TERMS, by="game_pk"):
    S = S.reset_index(drop=True); S["_cell"] = R.cell_ids(S, False); Xs = R.design(S, terms)
    e, lo, hi, sd = boot(S, lambda m: R.retreat_coef(S, Xs, m, size=size), B, by)
    print(f"  {label:55s} {e:+6.2f} [{lo:+6.2f}, {hi:+6.2f}] sd {sd:.2f}  HR {int(S.hr.sum())} out {int((1 - S.hr).sum())}")
    return e

# 1. weight concentration
w = R.cell_weights(S._cell.to_numpy(), S.hr.to_numpy(), np.ones(len(S))) * S.n_post.to_numpy()
for arm in (1, 0):
    ww = w[S.hr.to_numpy() == arm]; ess = ww.sum() ** 2 / (ww ** 2).sum()
    top = np.sort(ww)[::-1]
    print(f"  arm {'HR ' if arm else 'out'}: n {ww.size}, Kish ESS {ess:.0f}, top-10 rows share {top[:10].sum() / ww.sum():.3f}, "
          f"top-50 share {top[:50].sum() / ww.sum():.3f}, max cell weight {(ww / S.n_post.to_numpy()[S.hr.to_numpy() == arm]).max():.1f}")
# 2. trimmed cells by pooled HR rate
rate = dict(zip(cellsdf.cell.astype(str), cellsdf.hr_rate))
key = S.lsb.astype(str) + "_" + S.lab.astype(str); r_ = key.map(rate)
for lo_, hi_ in ((0.05, 0.95), (0.10, 0.90), (0.20, 0.80)):
    reg(S[(r_ > lo_) & (r_ < hi_)], f"cells with pooled HR rate in ({lo_:.2f}, {hi_:.2f})")
# 3. leave the heaviest loud outs out
order = np.argsort(-np.where(S.hr == 0, w, 0))
tr = []
for k in range(0, 41):
    keep = np.ones(len(S), bool); keep[order[:k]] = False
    Sk = S[keep].reset_index(drop=True); Sk["_cell"] = R.cell_ids(Sk, False)
    tr.append(R.retreat_coef(Sk, R.design(Sk, TERMS)))
print("  drop the k heaviest loud outs, k = 0..40:"); print("  " + " ".join(f"{v:+.1f}" for v in tr))
# the same trace with cells trimmed to pooled HR rate 10-90%
St = S[(r_ > 0.10) & (r_ < 0.90)].reset_index(drop=True); St["_cell"] = R.cell_ids(St, False)
wt = R.cell_weights(St._cell.to_numpy(), St.hr.to_numpy(), np.ones(len(St))) * St.n_post.to_numpy()
ordt = np.argsort(-np.where(St.hr == 0, wt, 0)); tr = []
wo = wt[St.hr.to_numpy() == 0]
print(f"  trimmed 10-90%: out-arm Kish ESS {wo.sum() ** 2 / (wo ** 2).sum():.0f} of {wo.size}")
for k in range(0, 41):
    keep = np.ones(len(St), bool); keep[ordt[:k]] = False
    Sk = St[keep].reset_index(drop=True); Sk["_cell"] = R.cell_ids(Sk, False)
    tr.append(R.retreat_coef(Sk, R.design(Sk, TERMS)))
print("  trimmed 10-90%, drop the k heaviest loud outs, k = 0..40:"); print("  " + " ".join(f"{v:+.1f}" for v in tr))

# 4. truncation: rebuild windows from the per-pitch deviation
o = np.lexsort((d.pitch_n.to_numpy(), d.at_bat.to_numpy(), d.pitcher.to_numpy(), d.game_pk.to_numpy()))
rank = np.empty(len(d), int); rank[o] = np.arange(len(d))
gp, pit = d.game_pk.to_numpy()[o], d.pitcher.to_numpy()[o]
inn = d.inning.to_numpy()[o]
newg = np.r_[True, (gp[1:] != gp[:-1]) | (pit[1:] != pit[:-1])]; gid = np.cumsum(newg) - 1
gend = np.r_[np.flatnonzero(newg)[1:], len(d)]
dev = np.stack([d["is_" + g].to_numpy()[o] for g in R.GROUPS]) - norm[o].T
# starter = first pitcher of his team in the game
first = d.sort_values(["game_pk", "top", "at_bat", "pitch_n"]).drop_duplicates(["game_pk", "top"])
starters = set(zip(first.game_pk, first.pitcher))
k = rank[S.i.to_numpy()]; g = S.g.to_numpy(); ge = gend[gid[k]]
J = np.arange(1, R.WINDOW + 1)
idx = k[:, None] + J[None, :]
valid = idx < ge[:, None]
idxc = np.minimum(idx, len(d) - 1)
D = dev[g[:, None], idxc]; D = np.where(valid, D, np.nan)
same_inn = valid & (inn[idxc] == inn[k][:, None])
S["starter"] = [(a, b) in starters for a, b in zip(S.game_pk, S.pitcher)]
S["outs0"] = d.outs_start.to_numpy()[S.i.to_numpy()]
S["crosses"] = (valid & ~same_inn).any(1).astype(float)
print("  arm means (HR minus reweighted out): ", end="")
for c in ("starter", "crosses", "n_full"):
    print(f"{c} {R.wdiff(S.assign(**{c: S[c].astype(float)}), c, None, k=100):+.1f} pts; ", end="")
print(f"n_post {R.wdiff(S, 'n_post', None, k=1):+.2f} pitches")
def with_window(mask, label):
    n = mask.sum(1); y = np.where(n > 0, np.nansum(np.where(mask, D, 0), 1) / np.maximum(n, 1), np.nan)
    Sx = S.assign(n_post=n, post_dev=y)
    return reg(Sx[n > 0], label)
print(" Truncation")
with_window(valid, "as frozen (next 15, any inning)")
with_window(same_inn, "same half-inning only")
with_window(valid & (J[None, :] <= 5), "first 5 pitches only")
with_window(valid & (J[None, :] <= 5) & (valid.sum(1) >= 5)[:, None], "first 5, pitcher threw at least 5 more")
reg(S.assign(n_post=1.0), "per-trigger weight (not x pitches)", size="n_post")
reg(S[S.starter], "starters only"); reg(S[~S.starter], "relievers only")
reg(S[S.outs0 == 0], "0 outs at trigger PA start"); reg(S[S.outs0 == 1], "1 out at trigger PA start")
print(" Window position profile, HR minus reweighted out, usage points (no covariates)")
prof = []
for j in range(R.WINDOW):
    Sx = S.assign(n_post=valid[:, j].astype(float), post_dev=np.nan_to_num(D[:, j]))
    prof.append(R.wdiff(Sx[valid[:, j]], "post_dev", None))
print("  " + " ".join(f"{p:+.1f}" for p in prof))
# 5. P1 weighting variants
print(" P1 (pre-trend) weighting")
for need, size, lab in (("n_pre", "n_pre", "frozen: pitch-weighted, pre window non-empty"), ("n_pre", None, "per trigger, pre window non-empty"),
                        ("n_post", None, "per trigger, zeros kept (dev.py balance row)")):
    Sp = R.restrict(T, False, cells, need=need)
    e, lo, hi, sd = boot(Sp, lambda m: R.wdiff(Sp, "pre_dev", size, m))
    print(f"  {lab:55s} {e:+6.2f} [{lo:+6.2f}, {hi:+6.2f}] sd {sd:.2f}")
# 6. pitcher-cluster bootstrap
print(" Interval clustering")
reg(S, "game bootstrap (frozen)", B=300)
reg(S, "pitcher-cluster bootstrap", B=300, by="pitcher")
# 7. placebo noise false-flag rate: if each placebo's truth equals its development pooled value
# (computed from dev_out.json in placebo_flag.py)
