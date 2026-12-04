"""R01 build adversary: attacks on the frozen dose test and its controls, one development season at a time.

  python3 poc/analytics-team/verify/R01/attack.py 2023|2024

Reads the cache from build_cache.py (R01's own functions, unchanged). Every interval is R01's own game bootstrap
(rematch.contrast / rematch.cell_matched, 300 draws, seed 7) unless stated. Sections:
  A  reproduce the frozen gaps from the cache
  B  balance of the two dose arms at the rematch (batter quality, lineup slot, platoon, neighbours, TTO, starter)
  C  batter-quality / lineup / platoon reweighting of the <80 arm, and a within-batter (fixed effect) gap
  D  "others" restricted to same-side neighbours
  E  new-pitcher placebo: the batter's next PA in the game against a DIFFERENT pitcher
  F  survivorship: gap by rematch TTO, starter, trigger timing, pitcher staying after the rematch
  G  walk baseline: test 2 against other zeros
  H  placebo power (minimum detectable scouting effect for N1, N2p)
Development seasons only. One core, well under 2 GB.
"""
import os, sys
os.environ["OMP_NUM_THREADS"] = "1"; os.environ["OPENBLAS_NUM_THREADS"] = "1"
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "pocs", "R01"))
import rematch as R  # noqa: E402

season = int(sys.argv[1]); assert season in (2023, 2024)
L = lambda n: pd.read_parquet(os.path.join(HERE, "scratch", f"{season}_{n}.parquet"))
T, pa, post, pre = L("T"), L("pa"), L("post"), L("pre")
M = R.arm_masks(T)
f = lambda r: f"{r['est']:+6.2f} [{r['lo']:+6.2f}, {r['hi']:+6.2f}] n={r['na']}" + (f" vs {r['nb']}" if r['nb'] else "")
sel = lambda x, arm: x[x.tid.isin(T.tid.to_numpy()[M[arm]])]

# attach rematch-PA covariates
key = ["game_pk", "pitcher", "at_bat"]
pa = pa.drop_duplicates(key).reset_index(drop=True)  # a batter on both teams in a resumed game duplicates his slot row
cov = pa[key + ["batter", "stand", "p_throws", "hh_lgo", "bip_lgo", "slot", "tto", "starter", "inning"]]
post = post.merge(cov, on=key, how="left"); pre = pre.merge(cov, on=key, how="left")
trig = T[["tid", "at_bat", "pitcher", "game_pk"]].merge(pa[key + ["tto", "pc0", "k"]], on=key, how="left") \
    .rename(columns={"tto": "tto_t", "pc0": "pc0_t", "k": "k_t"})[["tid", "tto_t", "pc0_t", "k_t"]]
post = post.merge(trig, on="tid", how="left")
nk = pa.groupby(["game_pk", "pitcher"]).k.max().rename("kmax").reset_index()
post = post.merge(nk, on=["game_pk", "pitcher"], how="left")
post["stays2"] = (post.kmax >= post.k + 2).astype(int)
post["plat"] = (post.stand != post.p_throws).astype(int)
hi_, lo_ = sel(post, "air out 100+"), sel(post, "air out <80")

print(f"=== R01 attack, season {season} ===")
print("A. reproduce frozen gaps")
print("  T1a", f(R.contrast(hi_, lo_)), "\n  T1b", f(R.contrast(hi_, lo_, col="d1")))

print("B. balance at the rematch, 100+ vs <80 air outs (means)")
for c in ("hh_lgo", "bip_lgo", "slot", "plat", "tto", "tto_t", "starter", "pc0", "pc0_t", "stays2", "inning", "n"):
    print(f"  {c:8s} 100+ {hi_[c].mean():7.3f}   <80 {lo_[c].mean():7.3f}")
for g in range(3):
    print(f"  group {R.GROUPS[g]} share: 100+ {np.mean(hi_.g == g):.3f}  <80 {np.mean(lo_.g == g):.3f}")


def qbin(x, edges):
    return np.digitize(np.nan_to_num(x, nan=-1), edges)


# quality quintiles from the pooled two arms
both = pd.concat([hi_, lo_]); qe = np.nanquantile(both.hh_lgo, [.2, .4, .6, .8])
for x in (hi_, lo_):
    x["q"] = qbin(x.hh_lgo.to_numpy(), qe); x["sl"] = x.slot.fillna(0).clip(0, 9).astype(int).map(
        lambda s: 0 if s == 0 else (1 if s <= 2 else (2 if s <= 5 else 3)))
print("C. reweight the <80 arm to the 100+ arm's mix (cells include the trigger group), whole | first pitch")
for lab, cols in (("group", ["g"]), ("group x batter quality quintile", ["g", "q"]),
                  ("group x quality x platoon", ["g", "q", "plat"]), ("group x lineup slot band", ["g", "sl"]),
                  ("group x quality x slot band x platoon", ["g", "q", "sl", "plat"]),
                  ("group x rematch TTO x starter", ["g", "tto", "starter"])):
    ca = hi_[cols].astype(str).agg("_".join, axis=1).to_numpy(); cb = lo_[cols].astype(str).agg("_".join, axis=1).to_numpy()
    print(f"  {lab:40s} {f(R.cell_matched(hi_, lo_, ca, cb))} | {f(R.cell_matched(hi_, lo_, ca, cb, col='d1'))}")


def fe_gap(a, b, col, by, B=R.B_DRAWS, seed=R.SEED):
    """Within-cell (e.g. batter x group) gap: weighted FE regression of col on [arm a], game bootstrap."""
    x = pd.concat([a.assign(_x=1.0), b.assign(_x=0.0)]); x = x[np.isfinite(x[col])]
    cell = pd.factorize(x[by].astype(str).agg("_".join, axis=1))[0]
    gi, games = pd.factorize(x.game_pk)
    y, xx = x[col].to_numpy(float), x._x.to_numpy()
    rng = np.random.default_rng(seed); out = []
    for bdraw in range(B + 1):
        w = np.ones(len(games)) if bdraw == 0 else np.bincount(rng.integers(0, len(games), len(games)), minlength=len(games)).astype(float)
        w = w[gi]; sw = np.bincount(cell, w)
        with np.errstate(invalid="ignore", divide="ignore"):
            ym = np.bincount(cell, w * y) / sw; xm = np.bincount(cell, w * xx) / sw
        yt, xt = y - ym[cell], xx - xm[cell]
        den = np.nansum(w * xt * xt)
        out.append(100 * np.nansum(w * xt * yt) / den if den > 0 else np.nan)
    dr = np.array(out[1:]); lo, hi = np.nanpercentile(dr, [2.5, 97.5])
    inf = pd.Series(xx).groupby(cell).transform("std").fillna(0).to_numpy() > 0
    return {"est": out[0], "lo": lo, "hi": hi, "se": np.nanstd(dr), "na": int(inf.sum()), "nb": 0}


print("  within batter x group (fixed effects; n = rows in cells with both arms)")
print(f"    whole {f(fe_gap(hi_, lo_, 'd', ['batter', 'g']))} | first {f(fe_gap(hi_, lo_, 'd1', ['batter', 'g']))}")
print("  within pitcher x group (fixed effects)")
print(f"    whole {f(fe_gap(hi_, lo_, 'd', ['pitcher', 'g']))} | first {f(fe_gap(hi_, lo_, 'd1', ['pitcher', 'g']))}")


# ---------------------------------------------------------------- generic "him minus others" at any PA
def around(m, pa, others=R.OTHERS, same_side=False, window=None):
    """m: rows with tid, game_pk, pitcher, g, k (the PA to score) + n, s0..2, f0..2 of that PA, stand.
    Returns m with him, him1, oth, oth1, d, d1 computed as rematch.rematch does. same_side: others are the
    nearest PAs (within +-window) whose batter stands on the same side as the scored PA's batter."""
    m = m.copy(); g = m.g.to_numpy(int)
    m["him"] = R._pick(m, ["s0", "s1", "s2"], g) / m.n.to_numpy(float); m["him1"] = R._pick(m, ["f0", "f1", "f2"], g)
    pk = pa[["game_pk", "pitcher", "k", "n", "s0", "s1", "s2", "f0", "f1", "f2", "stand"]]
    offs = others if not same_side else [o for o in range(-window, window + 1) if o != 0]
    parts = []
    for off in offs:
        o = m[["tid", "game_pk", "pitcher", "k", "g", "stand"]].copy(); o["k"] = o.k + off; o["off"] = abs(off)
        parts.append(o.merge(pk, on=["game_pk", "pitcher", "k"], suffixes=("", "_o")))
    o = pd.concat(parts, ignore_index=True)
    if same_side:
        o = o[o.stand == o.stand_o].sort_values(["tid", "off"])
        o = o.groupby("tid").head(4)
    og = o.g.to_numpy(int)
    o["v"] = R._pick(o, ["s0", "s1", "s2"], og); o["v1"] = R._pick(o, ["f0", "f1", "f2"], og)
    o["c1"] = np.isfinite(o.v1).astype(float); o["v1"] = o.v1.fillna(0.0)
    s = o.groupby("tid")[["v", "n", "v1", "c1"]].sum()
    m = m.join(s, on="tid", rsuffix="_o")
    m["oth"] = m.v / m.n_o; m["oth1"] = np.where(m.c1 > 0, m.v1 / m.c1.where(m.c1 > 0, 1), np.nan)
    m["d"] = m.him - m.oth; m["d1"] = m.him1 - m.oth1
    return m


# check the generic function reproduces the frozen rematch
pcols = ["game_pk", "pitcher", "at_bat", "k", "n", "s0", "s1", "s2", "f0", "f1", "f2", "stand"]
chk = around(post[["tid", "game_pk", "pitcher", "at_bat", "g"]].merge(pa[pcols], on=["game_pk", "pitcher", "at_bat"]), pa)
chk = chk.set_index("tid").loc[post.tid]
print("  [check] generic around() equals frozen rematch d:", np.allclose(chk.d.to_numpy(), post.d.to_numpy(), equal_nan=True))

print("D. 'others' = the four nearest same-side batters within +-6 PAs of the rematch")
ss = around(post[["tid", "game_pk", "pitcher", "at_bat", "g"]].merge(pa[pcols], on=["game_pk", "pitcher", "at_bat"]), pa,
            same_side=True, window=6)
h2, l2 = sel(ss, "air out 100+"), sel(ss, "air out <80")
print(f"  T1a {f(R.contrast(h2, l2))}\n  T1b {f(R.contrast(h2, l2, col='d1'))}")
print(f"  share of frozen 'others' PAs on the batter's side: 100+ / <80 computed below")
for lab, x in (("100+", hi_), ("<80", lo_)):
    o = []
    for off in R.OTHERS:
        y = x[["tid", "game_pk", "pitcher", "k", "stand"]].assign(k=x.k + off).merge(pa[["game_pk", "pitcher", "k", "stand"]],
                                                                                  on=["game_pk", "pitcher", "k"], suffixes=("", "_o"))
        o.append((y.stand == y.stand_o).to_numpy())
    print(f"    {lab}: {np.concatenate(o).mean():.3f}")

print("E. new-pitcher placebo: the batter's next PA in the game when it is against a DIFFERENT pitcher")
t = T[["tid", "game_pk", "pitcher", "batter", "at_bat", "g"]].rename(columns={"at_bat": "ab0", "pitcher": "p0"})
nx = t.merge(pa[["game_pk", "batter", "pitcher", "top"] + [c for c in pcols if c not in ("game_pk", "pitcher")]],
             on=["game_pk", "batter"])
nx = nx[nx.at_bat > nx.ab0].sort_values(["tid", "at_bat"]).drop_duplicates("tid")
newp = nx[nx.pitcher != nx.p0]
np_ = around(newp, pa)
h3, l3 = sel(np_, "air out 100+"), sel(np_, "air out <80")
print(f"  next PA vs a new pitcher: share of all triggers {len(newp) / len(T):.3f}")
print(f"  dose gap, whole {f(R.contrast(h3, l3))}\n  dose gap, first {f(R.contrast(h3, l3, col='d1'))}")
for arm in ("home run (loud)", "loud out", "single"):
    print(f"  {arm} minus walk (new pitcher), whole {f(R.contrast(sel(np_, arm), sel(np_, 'walk')))}")
print(f"  walk alone (new pitcher) {f(R.contrast(sel(np_, 'walk')))}")

print("F. survivorship and timing: the dose gap (whole | first) within strata of the rematch")
for lab, m_h, m_l in (
        ("rematch TTO = 2", hi_.tto == 2, lo_.tto == 2), ("rematch TTO >= 3", hi_.tto >= 3, lo_.tto >= 3),
        ("starter", hi_.starter == 1, lo_.starter == 1), ("not starter", hi_.starter == 0, lo_.starter == 0),
        ("pitcher faces 2+ more after rematch", hi_.stays2 == 1, lo_.stays2 == 1),
        ("pitcher leaves within 2 PAs", hi_.stays2 == 0, lo_.stays2 == 0),
        ("trigger pitch count < 40", hi_.pc0_t < 40, lo_.pc0_t < 40), ("trigger pitch count >= 40", hi_.pc0_t >= 40, lo_.pc0_t >= 40),
        ("batter quality top 2 quintiles", hi_.q >= 3, lo_.q >= 3), ("batter quality bottom 3", hi_.q < 3, lo_.q < 3)):
    a, b = hi_[m_h.to_numpy()], lo_[m_l.to_numpy()]
    print(f"  {lab:38s} {f(R.contrast(a, b))} | {f(R.contrast(a, b, col='d1'))}")
# rematch probability by arm and starter/trigger TTO
Tm = T[["tid", "game_pk", "pitcher", "at_bat"]].merge(pa[key + ["starter", "tto"]], on=key, how="left")
Tm["has"] = Tm.tid.isin(post.tid).astype(int)
for arm in ("air out <80", "air out 100+", "walk", "single", "home run (loud)"):
    x = Tm[M[arm]]
    print(f"  rematch rate {arm:16s} starter {x[x.starter == 1].has.mean():.3f} (n {int((x.starter == 1).sum())})  "
          f"reliever {x[x.starter == 0].has.mean():.3f}  trigger TTO1 {x[x.tto == 1].has.mean():.3f}  TTO2 {x[x.tto == 2].has.mean():.3f}")

print("G. walk baseline: test 2 arms against other zeros (whole rematch, group-standardised)")
zeros = {"walk (frozen)": sel(post, "walk"), "called K": sel(post, "K called"), "swinging K": sel(post, "K swinging"),
         "weak out": sel(post, "weak out"), "hit by pitch": sel(post, "hit by pitch")}
allt = post.copy(); zeros["all PA endings"] = allt
for arm, mk in R.GRAD_MARKS.items():
    x = sel(post, arm)
    print(f"  {arm} (mark {mk:+.0f}): raw {f(R.contrast(x))}")
    for z, zz in zeros.items():
        r = R.contrast(x, zz); print(f"     minus {z:16s} {f(r)}  {'pass' if (r['est'] <= mk and r['hi'] < 0) else 'FAIL'}")
w = sel(post, "walk"); wpre = sel(pre, "walk")
print(f"  walk raw, rematch {f(R.contrast(w))}; previous PA {f(R.contrast(wpre))}")
for zlab in ("K called", "K swinging", "weak out"):
    print(f"  {zlab} raw previous PA {f(R.contrast(sel(pre, zlab)))}")

print("H. placebo power: smallest static scouting shift each placebo detects 80% of the time (2.8 x SE)")
res = R.frozen_tests(T, post, pre, parts=("placebo",))
for k_, v in res.items():
    if isinstance(v, dict): print(f"  {k_:56s} est {v['est']:+6.2f} SE {v['se']:.2f}  MDE {2.8 * v['se']:.2f}")
import resource; print(f"peak memory {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6:.2f} GB")
