"""Independent re-derivation of 'runner as magnet' and its lineup-order confound checks.
Setup: PAs that START with a runner on 1st, 2nd open (keyed on the START state, not the end state). Outcome = batter's
context-free value (fixed linear weights, runs above an out; [memory] wOBA-style weights), and K.
Threat of the runner = his attempt rate (attempts per opportunity) estimated from the OTHER parity of days (odd/even) and
across the same era block, shrunk. Slope of batter outcome on threat, with batter fixed effects (within-batter), pitcher FE, context.
Variants: (a) as theirs; (b) batter-season FE; (c) + batter lineup slot, runner-to-batter slot gap, inning;
(d) placebo: same threat on PAs with runner on 1st AND 2nd occupied (steal of 2nd impossible); (e) placebo: runner on 2nd only."""
import sys, numpy as np, pandas as pd
sys.path.insert(0, "poc/value-discovery/agents/adv-battery")
from mylib import *
W_ = dict(walk=.33, hbp=.36, single=.47, double=.77, triple=1.06, hr=1.40)
def pas(years):
    d = rows(years, ["gid","pa_id","pa_start","pa","batter","pitcher","lp","batteam","br1_pre","r1","r2","r3","outs_pre","sb2","cs2","k","walk","hbp","iw","single","double","triple","hr","odd","season","inning","bathand","pithand","bip","sh","bunt"])
    EV = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events"
    ev = pd.concat([pd.read_parquet(f"{EV}/{y}.parquet", columns=["gid", "batter", "ev0", "dre"]) for y in years], ignore_index=True)
    assert len(ev) == len(d) and (ev.gid.values == d.gid.values).all() and (ev.batter.values == d.batter.values).all()
    d["ev0"] = ev.ev0.fillna("NA").values; d["dre"] = ev.dre.values   # event class from the prior study's table (alignment asserted row by row); class VALUES below are mine
    # opportunity (start state) per PA
    st = d[d.pa_start][["pa_id","r1","r2","r3","outs_pre","br1_pre"]].rename(columns=dict(r1="s1", r2="s2", r3="s3", outs_pre="so", br1_pre="srun"))
    end = d[d.pa == 1].drop(columns=["r1","r2","r3","outs_pre","br1_pre"]).merge(st, on="pa_id")
    att = d[(d.sb2 + d.cs2) > 0].groupby("pa_id").size().rename("att")
    end = end.join(att, on="pa_id"); end["att"] = end.att.notna().astype(float)
    end["val2"] = end.groupby(["season", "ev0"]).dre.transform("mean")   # context-free class value (league-season mean dre of the class)
    end["val"] = sum(end[k] * v for k, v in W_.items()); end.loc[end.iw > 0, "val"] = np.nan   # drop intentional walks
    end["val"] = end.val.fillna(0).where(end.iw == 0)
    end = end[(end.sh == 0) & (end.bunt == 0) & (end.iw == 0)]
    return end
def threat(df, runners_mask, ycol="att", pri=60):
    """runner's attempt rate on other parity days (shrunk to the mean with `pri` opportunities)"""
    o = df[runners_mask & (df.s1) & ~df.s2]
    g = o.groupby(["srun", "odd"]).agg(n=(ycol, "size"), a=(ycol, "sum")).reset_index()
    m = o[ycol].mean()
    g["rate"] = (g.a + pri * m) / (g.n + pri)
    p = g.pivot(index="srun", columns="odd", values="rate")
    return p   # column h = rate estimated on parity h days
def demean(x, g):
    return x - pd.Series(x).groupby(g).transform("mean").to_numpy()
def slope(df, yc, thr, ctxcols, extra=None, keys=("batter", "pitcher")):
    """Frisch-Waugh: alternately demean y, threat (and extras) on batter FE, pitcher FE and context codes; OLS slope on the
    threat with a cluster-robust (by runner) SE."""
    X = [np.asarray(thr, float)] + ([np.asarray(v, float) for v in extra] if extra else [])
    gs = [pd.factorize(df[k])[0] for k in list(keys) + list(ctxcols)]
    def resid(v):
        v = np.asarray(v, float).copy()
        for _ in range(10):
            for g in gs:
                v -= (np.bincount(g, v) / np.bincount(g))[g]
        return v
    y = resid(df[yc].to_numpy()); xs = np.column_stack([resid(v) for v in X])
    beta = np.linalg.lstsq(xs, y, rcond=None)[0]; e = y - xs @ beta
    cl = pd.factorize(df.srun)[0]; k = xs.shape[1]
    S = np.zeros((cl.max() + 1, k)); np.add.at(S, cl, xs * e[:, None])
    bread = np.linalg.inv(xs.T @ xs); V = bread @ (S.T @ S) @ bread * (cl.max() + 1) / cl.max()
    return beta[0], np.sqrt(V[0, 0]), len(df)
def build(yrs):
    e = pas(yrs)
    p = threat(e, e.s1 == True)
    # other-parity threat: a PA on parity h uses the runner's rate computed on the other parity (1-h)
    t = e.srun.map(lambda r: np.nan)   # placeholder
    lk = p.stack().rename("thr").reset_index()
    e = e.merge(lk.assign(odd=1 - lk.odd.astype(int)).rename(columns={"srun": "srun"}), on=["srun", "odd"], how="left")
    e["thr"] = e.thr - e.thr.mean(); sd = e.thr.std(); e["thr_z"] = e.thr / sd
    e["bs"] = e.batter + e.season.astype(str); e["ctxk"] = (e.season * 100 + e.so * 10 + e.s3.astype(int)).astype(int)
    e["inn_c"] = e.inning.clip(upper=9)
    e["lp_c"] = e.lp.astype(int)
    return e, sd
def add_gap(e, years):
    """runner's lineup slot = lp of the runner in that game (when he batted); gap = (batter slot - runner slot) mod 9"""
    d = rows(years, ["gid", "batter", "lp"]); d = d[d.lp > 0].drop_duplicates(["gid", "batter"])
    sl = d.set_index(["gid", "batter"]).lp
    key = pd.MultiIndex.from_arrays([e.gid, e.srun])
    e["rslot"] = sl.reindex(key).to_numpy(); e["gap"] = ((e.lp - e.rslot) % 9)
    return e
if __name__ == "__main__":
    for name, yrs in [("train", range(1998, 2015)), ("test", [y for y in range(2015, 2026) if y != 2020])]:
        yrs = list(yrs); e, sd = build(yrs); e = add_gap(e, yrs)
        base = e[e.s1 & ~e.s2 & e.thr.notna() & e.srun.notna()].reset_index(drop=True)
        base["gap1"] = (base.gap == 1).astype(float); base["gapc"] = base.gap.fillna(-1).astype(int)
        print(name, "PAs", len(base), "threat SD (attempts/opp)", round(sd, 4), "share batting right behind runner", base.gap1.mean().round(3), flush=True)
        f = lambda b, se: f"{b:+.4f} (se {se:.4f}) = {b*2*145:+.2f} runs/season for a +2SD runner (145 PA)"
        for yc in ["val2"]:
            print(f"  (a') class-mean-dre value      {yc:5s}", f(*slope(base, yc, base.thr_z, ["ctxk"])[:2]), flush=True)
        print("  (b') + batter-SEASON FE        val2 ", f(*slope(base, "val2", base.thr_z, ["ctxk", "bs"])[:2]), flush=True)
        print("  (c') + inning, slot, gap       val2 ", f(*slope(base, "val2", base.thr_z, ["ctxk", "inn_c", "lp_c", "gapc"])[:2]), flush=True)
        for cl in ["K", "BB", "OUT", "1B", "2B", "HR", "ROE", "SF", "FC"]:
            base["c_" + cl] = (base.ev0 == cl).astype(float)
            b, se, _ = slope(base, "c_" + cl, base.thr_z, ["ctxk"]); print(f"      class {cl:4s} prob slope/SD {b:+.5f} (se {se:.5f}); mean value {base[base.ev0==cl].val2.mean():+.3f}; contribution {b*base[base.ev0==cl].val2.mean()*2*145:+.2f} runs/season for +2SD", flush=True)
        for yc in ["val", "k", "walk"]:
            print(f"  (a) batter+pitcher FE + state   {yc:5s}", f(*slope(base, yc, base.thr_z, ["ctxk"])[:2]), flush=True)
        print("  (b) + batter-SEASON FE         val  ", f(*slope(base, "val", base.thr_z, ["ctxk", "bs"])[:2]), flush=True)
        print("  (c) + inning, batter slot, gap  val  ", f(*slope(base, "val", base.thr_z, ["ctxk", "inn_c", "lp_c", "gapc"])[:2]), flush=True)
        print("      K                          k    ", f(*slope(base, "k", base.thr_z, ["ctxk", "inn_c", "lp_c", "gapc"])[:2]), flush=True)
        # only the batter directly behind the runner / not
        for lab, sub in [("gap==1 (next hitter)", base[base.gap == 1]), ("gap!=1", base[base.gap != 1])]:
            sub = sub.reset_index(drop=True)
            print(f"  (d) {lab:22s} val", f(*slope(sub, "val", sub.thr_z, ["ctxk"])[:2]), f"n={len(sub)}", flush=True)
        # placebos: same-runner threat but steal of 2nd impossible: runner on 1st AND 2nd occupied; or runner on 2nd only (third open)
        pl = e[e.s1 & e.s2 & e.thr.notna()].reset_index(drop=True)
        print("  (e') placebo val2", f(*slope(pl, "val2", pl.thr_z, ["ctxk"])[:2]), flush=True)
        print("  (e) placebo: 1st&2nd occupied   val", f(*slope(pl, "val", pl.thr_z, ["ctxk"])[:2]), f"n={len(pl)}", flush=True)
