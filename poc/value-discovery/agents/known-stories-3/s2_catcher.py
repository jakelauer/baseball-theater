"""Cal Raleigh as catcher, 2025 Savant pitch days available in the lab file (Mar 18 .. last raw day). fielder_2 == his MLBAM id.
(1) running game from runner-state changes between consecutive pitches of one plate appearance (Savant has no SB/CS/WP/PB labels mid-PA),
(2) dirt balls and what happens after them, (3) framing proxy: called-strike rate above a league location table (leave Raleigh out).
Run from the worktree root."""
import pandas as pd, numpy as np, glob, json
ME = 663728; rng = np.random.default_rng(11)
COLS = ["game_date", "game_pk", "at_bat_number", "pitch_number", "fielder_2", "pitcher", "description", "on_1b", "on_2b", "on_3b", "outs_when_up",
        "bat_score", "plate_x", "plate_z", "sz_top", "sz_bot", "stand", "balls", "strikes", "delta_run_exp"]
files = sorted(glob.glob("poc/value-discovery/data/savant_pitch/raw/2025-*.parquet"))
trans, taken = [], []
npitch_me = 0; days = 0
for f in files:
    d = pd.read_parquet(f, columns=COLS)
    if not len(d): continue
    days += 1
    d = d.sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
    for c in ["on_1b", "on_2b", "on_3b"]: d[c] = d[c].fillna(0).astype("int64")
    nxt = d.shift(-1)
    same = (nxt.game_pk == d.game_pk) & (nxt.at_bat_number == d.at_bat_number)
    r1, r2, r3 = d.on_1b, d.on_2b, d.on_3b
    n1, n2, n3 = nxt.on_1b.fillna(0), nxt.on_2b.fillna(0), nxt.on_3b.fillna(0)
    opp = ((r1 > 0) & (r2 == 0)) | ((r2 > 0) & (r3 == 0))
    on = (r1 > 0) | (r2 > 0) | (r3 > 0)
    adv1 = (r1 > 0) & ((n2 == r1) | (n3 == r1)); adv2 = (r2 > 0) & (n3 == r2)
    gone = ((r1 > 0) & ~((n1 == r1) | (n2 == r1) | (n3 == r1))) | ((r2 > 0) & ~((n2 == r2) | (n3 == r2))) | ((r3 > 0) & (n3 != r3))
    scored = (nxt.bat_score > d.bat_score)
    out = gone & (nxt.outs_when_up > d.outs_when_up)
    advance = (adv1 | adv2 | (gone & scored)) & ~out
    t = pd.DataFrame({"game_pk": d.game_pk, "game_date": d.game_date, "me": d.fielder_2 == ME, "pitcher": d.pitcher, "on": on, "opp": opp,
                      "adv": advance & same, "out": out & same, "dirt": d.description.isin(["blocked_ball", "swinging_strike_blocked"]),
                      "blocked": d.description == "blocked_ball"})
    trans.append(t[t.on])
    k = d[d.description.isin(["called_strike", "ball", "blocked_ball"])].copy()
    h = (k.sz_top - k.sz_bot)
    k["zn"] = (k.plate_z - k.sz_bot) / h
    k["cs"] = (k.description == "called_strike").astype("int8")
    k["me"] = k.fielder_2 == ME
    taken.append(k[["pitcher", "game_pk", "game_date", "me", "plate_x", "zn", "stand", "balls", "strikes", "cs", "delta_run_exp"]].dropna(subset=["plate_x", "zn"]))
    npitch_me += int((d.fielder_2 == ME).sum())
T = pd.concat(trans, ignore_index=True); K = pd.concat(taken, ignore_index=True)
last = K.game_date.max(); print("days", days, "through", last, "his pitches caught", npitch_me, "games", T[T.me].game_pk.nunique(), "league games", T.game_pk.nunique())

# ---- running game
V_SB, V_CS = 0.18, -0.43   # avg of battery-running's run values by outs (SB .264/.175/.102; CS -.621/-.432/-.233) [read: agents/battery-running/out/steal.txt]
def block(m):
    o = T[T.opp]; me = o[o.me]; lg = o[~o.me]
    return dict(opp_pitches=len(me), adv=int(me.adv.sum()), out=int(me.out.sum()), lg_adv_rate=lg.adv.mean(), lg_out_rate=lg.out.mean(),
                dirt_on=int(T[(T.on) & T.me].blocked.sum()), dirt_on_lg=T[(T.on) & ~T.me].blocked.mean())
res = {}
o = T[T.opp]; me = o[o.me]; lg = o[~o.me]
res["opportunity pitches (runner on 1st w/ 2nd open or on 2nd w/ 3rd open)"] = len(me)
res["advances (steal-like) after pitch"] = int(me.adv.sum()); res["runners out after pitch (CS / pickoff-ish)"] = int(me.out.sum())
res["his adv per 1000 opp pitches"] = 1000 * me.adv.mean(); res["league adv per 1000"] = 1000 * lg.adv.mean()
res["his out per 1000"] = 1000 * me.out.mean(); res["league out per 1000"] = 1000 * lg.out.mean()
def dr(sub, lgr_adv, lgr_out):  # defensive runs = minus offence's SB/CS gain over league rate
    return -((sub.adv.sum() - lgr_adv * len(sub)) * V_SB + (sub.out.sum() - lgr_out * len(sub)) * V_CS)
res["running-game runs vs league (+ = good for battery, pitcher+catcher together)"] = dr(me, lg.adv.mean(), lg.out.mean())
g = me.groupby("game_pk")
bs = []
gp = list(g.groups)
tot = g.agg(n=("adv", "size"), a=("adv", "sum"), o=("out", "sum"))
for _ in range(3000):
    s = tot.sample(len(tot), replace=True, random_state=int(rng.integers(1e9)))
    bs.append(-((s.a.sum() - lg.adv.mean() * s.n.sum()) * V_SB + (s.o.sum() - lg.out.mean() * s.n.sum()) * V_CS))
res["  90% interval (bootstrap over games)"] = list(np.percentile(bs, [5, 95]).round(2))
# dirt balls with runner on: advance rate after them
w = T[T.on & T.dirt]; wm = w[w.me]; wl = w[~w.me]
res["pitches in the dirt (blocked ball / blocked swinging) w/ runner on: his"] = len(wm)
res["  runner moved up/ scored right after: his count"] = int(wm.adv.sum()); res["  his rate"] = wm.adv.mean(); res["  league rate"] = wl.adv.mean()
res["  runs vs league"] = -((wm.adv.sum() - wl.adv.mean() * len(wm)) * V_SB)
res["dirt-ball share of pitches w/ runner on: his"] = T[T.on & T.me].dirt.mean(); res["  league"] = T[T.on & ~T.me].dirt.mean()
res["dirt-ball share  (his pitchers' dirt balls: not his skill alone)"] = ""
# ---- framing
K["xb"] = np.floor(K.plate_x / 0.1).astype(int); K["zb"] = np.floor(K.zn / 0.1).astype(int)
K["ct"] = np.where(K.strikes == 2, 2, np.where(K.balls == 3, 1, 0))
key = ["stand", "ct", "xb", "zb"]
grp = K.groupby(key).agg(n=("cs", "size"), s=("cs", "sum"), nme=("me", "sum"))
grp["n_lg"] = grp.n - grp.nme
sme = K[K.me].groupby(key).cs.sum(); grp["s_me"] = sme.reindex(grp.index).fillna(0)
grp["p_lg"] = (grp.s - grp.s_me) / grp.n_lg
K = K.join(grp[["n_lg", "p_lg"]], on=key)
K = K[K.n_lg >= 30]
edge = K[(K.p_lg > 0.05) & (K.p_lg < 0.95)]
mm = edge[edge.me]
print("taken pitches total", len(K), "his", int(K.me.sum()), "edge pitches his", len(mm), "league", len(edge) - len(mm))
rv = edge[edge.description_ball] if False else None
ball = edge[(edge.cs == 0)].delta_run_exp.mean(); cs = edge[(edge.cs == 1)].delta_run_exp.mean(); RV = abs(ball - cs)
res["framing: called-strike run value on edge pitches (ball vs strike, from delta_run_exp)"] = RV
res["framing: edge pitches taken (his)"] = len(mm)
res["  called strikes (his)"] = int(mm.cs.sum()); res["  expected from league table (leave-him-out)"] = mm.p_lg.sum()
res["  strikes above expected"] = mm.cs.sum() - mm.p_lg.sum()
res["  runs"] = (mm.cs.sum() - mm.p_lg.sum()) * RV
sg = mm.groupby("game_pk").agg(n=("cs", "size"), a=("cs", "sum"), e=("p_lg", "sum"))
bsf = []
for _ in range(3000):
    s = sg.sample(len(sg), replace=True, random_state=int(rng.integers(1e9))); bsf.append((s.a.sum() - s.e.sum()) * RV)
res["  runs, 90% interval (bootstrap over games)"] = list(np.percentile(bsf, [5, 95]).round(2))
res["  all taken pitches in table: above expected, runs"] = (K[K.me].cs.sum() - K[K.me].p_lg.sum()) * RV
# first vs second part of the days he caught (consistency only, not a reliability claim)
gs = sorted(mm.game_pk.unique(), key=lambda p: mm[mm.game_pk == p].game_date.iloc[0]); half = set(gs[:len(gs)//2])
a = mm[mm.game_pk.isin(half)]; b = mm[~mm.game_pk.isin(half)]
res["  first half of his games: strikes above expected per 100 edge pitches"] = 100 * (a.cs.sum() - a.p_lg.sum()) / len(a)
res["  second half"] = 100 * (b.cs.sum() - b.p_lg.sum()) / len(b)
# ---- pitcher-mix adjustment: how much of the above is his pitchers? Pitcher rates from pitches caught by OTHER catchers, shrunk toward league (k = 500 pitches).
SH = 500
for nm, df, col, lgmean in [("adv", o, "adv", lg.adv.mean())]:
    pr = df[~df.me].groupby("pitcher")[col].agg(["sum", "size"]); pr["rate"] = (pr["sum"] + SH * lgmean) / (pr["size"] + SH)
    exp_p = me.pitcher.map(pr.rate).fillna(lgmean)
    res["running: his advances / expected from his pitchers' own rates with other catchers"] = f"{int(me.adv.sum())} / {exp_p.sum():.1f}  (league-average expectation {lgmean*len(me):.1f})"
    res["  runs split: pitchers' part vs league (advances only, + good)"] = -((exp_p.sum() - lgmean * len(me)) * V_SB)
    res["  runs split: catcher's remainder (advances only)"] = -((me.adv.sum() - exp_p.sum()) * V_SB)
pr = o[~o.me].groupby("pitcher")["out"].agg(["sum", "size"]); lo = o[~o.me].out.mean(); pr["rate"] = (pr["sum"] + SH * lo) / (pr["size"] + SH)
exp_o = me.pitcher.map(pr.rate).fillna(lo)
res["  outs: his / expected from his pitchers"] = f"{int(me.out.sum())} / {exp_o.sum():.1f}"
res["  runs split for outs: pitchers' part"] = -((exp_o.sum() - lo * len(me)) * V_CS); res["  runs split for outs: catcher remainder"] = -((me.out.sum() - exp_o.sum()) * V_CS)
# framing by pitcher: residual (cs - p_lg) per pitcher with other catchers, shrunk with k = 150 edge pitches
e2 = edge.copy(); e2["res"] = e2.cs - e2.p_lg
pf = e2[~e2.me].groupby("pitcher").res.agg(["sum", "size"]); pf["adj"] = pf["sum"] / (pf["size"] + 150)
mm = e2[e2.me]; pexp = mm.pitcher.map(pf.adj).fillna(0.0).sum()
res["framing: pitchers' own residual expectation on his edge pitches (strikes)"] = pexp
res["  catcher remainder, runs (strikes above expected minus pitchers' part)"] = (mm.cs.sum() - mm.p_lg.sum() - pexp) * RV
# poisson tail for the dirt-ball advances
from scipy.stats import poisson
res["dirt ball advances: P(X>=his | league rate)"] = poisson.sf(int(wm.adv.sum()) - 1, wl.adv.mean() * len(wm))
# his 2025 batting by month from the same Savant days (same mapping as s1)
json.dump({k: (float(v) if isinstance(v, (np.floating, float)) else v) if not isinstance(v, (np.integer,)) else int(v) for k, v in res.items()},
          open("poc/value-discovery/agents/known-stories-3/out_2025_catcher.json", "w"), indent=1, default=str)
for k, v in res.items(): print(k, "->", round(v, 4) if isinstance(v, float) else v)
