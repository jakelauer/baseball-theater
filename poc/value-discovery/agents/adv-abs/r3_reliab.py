"""Adversarial rebuild (3): reliability of challenge willingness, accuracy and value, with my own opportunity definition
and split (odd/even CALENDAR day, not alternate game days), plus a beta-binomial power analysis of accuracy.
Opportunity (mine): a called pitch whose ORIGINAL call went against the player's side while his side held >= 1 challenge.
  batter  = the batter on original strikes;  catcher = fielder_2 on original balls (pitcher-initiated challenges are
  removed from the catcher's count but the pitch stays his opportunity).
Run: nice -n 19 python3 poc/value-discovery/agents/adv-abs/r3_reliab.py"""
import pathlib, numpy as np, pandas as pd
from scipy.special import betaln
from scipy.optimize import minimize_scalar
ME = pathlib.Path("poc/value-discovery/agents/adv-abs"); rng = np.random.default_rng(13)
P = pd.read_parquet(ME / "scratch/pitch26.parquet")
P["doy"] = pd.to_datetime(P.game_date).dt.dayofyear; P["h"] = P.doy % 2
O = P[P.left > 0].copy()
O["who"] = np.where(O.orig == 1, O.batter, O.fielder_2); O["side"] = np.where(O.orig == 1, "batter", "catcher")
O["mine"] = ((O.chal == 1) & (O.role == O.side)).astype(int)            # this player's own challenge
O["mfix"] = O.mine * O.ot
def r_boot(a, b, B=2000):
    a = np.asarray(a, float); b = np.asarray(b, float); r = np.corrcoef(a, b)[0, 1]; n = len(a); bs = []
    for _ in range(B):
        i = rng.integers(0, n, n); bs.append(np.corrcoef(a[i], b[i])[0, 1])
    return r, np.nanpercentile(bs, 2.5), np.nanpercentile(bs, 97.5), n
f = lambda t: f"{t[0]:.2f} [{t[1]:.2f}, {t[2]:.2f}] n={t[3]}"

COST = {"0.030 (target)": 0.030, "0.044 (adv value fn)": 0.044}
# league expected challenge rate WITHOUT hindsight: by side x count x inning group x left (does not know if the call was wrong)
O["ig"] = pd.cut(O.inning, [0, 3, 6, 8, 99], labels=False)
r_ = 1.45 / 12; hx = 8.5 / 12
dx = np.abs(O.plate_x) - hx; dz = np.maximum(O.plate_z - O.sz_top, O.sz_bot - O.plate_z)
outd = np.hypot(np.maximum(dx, 0), np.maximum(dz, 0)); ind = np.minimum(np.maximum(dx, dz), 0)
O["edge_in"] = np.where(outd > 0, outd, ind) * 12 - 1.45          # inches from ball edge to zone edge; <= 0 touches
O["miss"] = np.where(O.wrong == 1, 1, -1) * O.edge_in.abs()         # + = call was wrong by that much
O["dbin"] = pd.cut(O.miss.clip(-8, 8), [-9, -4, -3, -2, -1.5, -1, -.6, -.3, 0, .3, .6, 1, 1.5, 2, 3, 4, 9], labels=False)
O["pb"] = pd.cut(O.price, [0, 0.1, 0.2, 0.3, 1], labels=False)
for side, minop in (("batter", 250), ("catcher", 2000)):
    s = O[O.side == side].copy()
    # hindsight-free value: chal x value minus the league mean of chal x value in the same (count, inning group, left) cell, by half (cross-fit)
    print(f"\n===== {side}s, opportunities {len(s)}, own challenges {s.mine.sum()}, overturned {s.mfix.sum()}")
    for cname, cost in COST.items():
        s["val"] = np.where(s.wrong == 1, s.price, -cost); s["cv"] = s.mine * s.val
        s["e_nh"] = np.nan
        for h in (0, 1):
            tr = s[s.h != h].groupby(["balls", "strikes", "ig", "left"]).cv.mean()
            te = s.h == h; s.loc[te, "e_nh"] = tr.reindex(pd.MultiIndex.from_arrays([s.balls[te], s.strikes[te], s.ig[te], s.left[te]])).values
        # hindsight version (like the target's): league challenge rate in the same cell AND the same signed miss-distance bin
        s["eh"] = np.nan
        for h in (0, 1):
            tr = s[s.h != h]; te = s.h == h
            ph = tr.groupby(["side", "dbin", "ig", "left", "pb"]).mine.mean()
            s.loc[te, "eh"] = ph.reindex(pd.MultiIndex.from_arrays([s.side[te], s.dbin[te], s.ig[te], s.left[te], s.pb[te]])).values
        s["eh"] = s.eh.fillna(s.groupby("dbin").mine.transform("mean"))
        s["craa_nh"] = s.cv - s.e_nh; s["craa_h"] = (s.mine - s.eh) * s.val
        g = s.groupby(["who", "h"]).agg(op=("mine", "size"), c=("mine", "sum"), k=("mfix", "sum"), v=("craa_nh", "sum"), vh=("craa_h", "sum")).unstack("h")
        tot = s.groupby("who").agg(op=("mine", "size"), c=("mine", "sum"), k=("mfix", "sum"), v=("craa_nh", "sum"), vh=("craa_h", "sum"))
        ok = tot.index[(tot.op >= minop)]; g = g.loc[ok].dropna()
        print(f"  cost {cname}: {len(g)} {side}s with {minop}+ opportunities")
        print(f"     hindsight-FREE challenge runs above average per opp: odd/even r = {f(r_boot(g[('v',0)]/g[('op',0)], g[('v',1)]/g[('op',1)]))}; season SD {tot.loc[ok].v.std():.2f} runs")
        print(f"     WITH hindsight (expected knows miss distance):      odd/even r = {f(r_boot(g[('vh',0)]/g[('op',0)], g[('vh',1)]/g[('op',1)]))}; season SD {tot.loc[ok].vh.std():.2f} runs;"
              f" corr(free, hindsight) season {np.corrcoef(tot.loc[ok].v, tot.loc[ok].vh)[0,1]:.2f}")
        if side == "batter" and cname.startswith("0.044"):
            print("     (target's batter CRAA leaders used 0.029; correlation of season CRAA at cost 0.030 vs 0.044 reported below)")
        tot[["op", "c", "k", "vh"]].loc[ok].to_parquet(ME / f"scratch/craa_{side}_{cost:.3f}.parquet")
        if cname.startswith("0.030"):
            print(f"  willingness (challenges / opp) odd/even r = {f(r_boot(g[('c',0)]/g[('op',0)], g[('c',1)]/g[('op',1)]))}")
            for wname, ww in (("on wrong calls", 1), ("on correct calls", 0)):
                q = s[s.wrong == ww].groupby(["who", "h"]).agg(op=("mine", "size"), c=("mine", "sum")).unstack("h").reindex(ok).dropna()
                print(f"     willingness {wname}: r = {f(r_boot(q[('c',0)]/q[('op',0)], q[('c',1)]/q[('op',1)]))}")
            wr = s.groupby(["who", "h"]).agg(op=("wrong", "size"), w=("wrong", "sum")).unstack("h").reindex(ok).dropna()
            print(f"  share of his opportunities that are wrong calls (umpire luck / his zone): r = {f(r_boot(wr[('w',0)]/wr[('op',0)], wr[('w',1)]/wr[('op',1)]))}")
            a = g[(g[("c", 0)] >= 5) & (g[("c", 1)] >= 5)]
            print(f"  accuracy (overturned / challenged), 5+ challenges each half: r = {f(r_boot(a[('k',0)]/a[('c',0)], a[('k',1)]/a[('c',1)]))}; median challenges per half {a[[('c',0),('c',1)]].median().mean():.0f}")
            # beta-binomial on the full season: true SD of accuracy among players with 10+ challenges
            t = tot[tot.c >= 10]; k = t.k.values; n = t.c.values
            mu = k.sum() / n.sum()
            def nll(tau):
                v = tau ** 2; phi = mu * (1 - mu) / v - 1            # a + b
                if phi <= 0: return 1e12
                a_, b_ = mu * phi, (1 - mu) * phi
                return -(betaln(k + a_, n - k + b_) - betaln(a_, b_)).sum()
            grid = np.linspace(0.001, 0.2, 400); L = np.array([nll(x) for x in grid]); best = grid[L.argmin()]
            ci = grid[L <= L.min() + 1.92]
            noise = np.mean(mu * (1 - mu) / n)
            mm = np.var(k / n, ddof=1) - noise
            print(f"  beta-binomial, {len(t)} {side}s with 10+ challenges (median {np.median(n):.0f}): mean accuracy {mu:.3f}; true SD MLE {best:.3f}, 95% profile CI [{ci.min():.3f}, {ci.max():.3f}];"
                  f" method of moments {np.sqrt(max(mm,0)):.3f}; binomial noise SD per player {np.sqrt(noise):.3f}")
            # what split-half r would a given true SD produce at these sample sizes?
            half_noise = np.mean(mu * (1 - mu) / (a[[("c", 0), ("c", 1)]].values.mean(axis=1)))
            for tau in (0.03, 0.05, 0.08, 0.10):
                print(f"     if true SD were {tau:.2f}: expected odd/even r = {tau**2/(tau**2+half_noise):.2f}")
