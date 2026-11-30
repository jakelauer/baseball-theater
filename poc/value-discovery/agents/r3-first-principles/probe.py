"""Tiny exploratory probes for r3-first-principles (fit seasons 2010-2014 only).
Run from worktree root: nice -n 19 python3 poc/value-discovery/agents/r3-first-principles/probe.py
Read-only on $WARDATA. No randomness."""
import numpy as np, pandas as pd
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
cols = ["season","gid","inning","top_bot","batteam","pitteam","batter","pitcher","bathand","pithand","pa",
        "outs_pre","outs_post","runs","re_pre","dre","dwe","score_v","score_h","single","double","triple",
        "hr","k","walk","iw","hbp","roe","gdp","bip","s_pre"]
df = pd.concat([pd.read_parquet(f"{W}/events/{y}.parquet", columns=cols) for y in range(2010, 2015)], ignore_index=True)
df["row"] = np.arange(len(df))
print("rows", len(df))

# ---------- A. win value vs run value by event type (F2) ----------
p = df[df.pa == 1].copy()
def typ(r):
    return None
ev = np.select([p.hr==1, p.triple==1, p.double==1, p.single==1, (p.walk==1)&(p.iw==0), p.iw==1, p.hbp==1, p.k==1, p.gdp==1, p.roe==1],
               ["HR","3B","2B","1B","BB","IBB","HBP","K","GDP","ROE"], default="other out/FC")
p["ev"] = ev
g = p.groupby("ev").agg(n=("dre","size"), dre=("dre","mean"), dwe=("dwe","mean"))
out_re = p.loc[p.ev=="other out/FC","dre"].mean(); out_we = p.loc[p.ev=="other out/FC","dwe"].mean()
g["runs_per_win_implied"] = g.dre / g.dwe
# relative to a generic out, the usual linear-weights convention
g["dre_vs_out"] = g.dre - out_re; g["dwe_vs_out"] = g.dwe - out_we
g["rpw_vs_out"] = g.dre_vs_out / g.dwe_vs_out
print("\nA. event win value vs run value (state-frequency average, all PA 2010-14)")
print(g.round(4).to_string())
# overall slope
print("pooled runs per win (sum|dre|/sum|dwe| style: regression dwe on dre):", round(1/np.polyfit(p.dre, p.dwe, 1)[0], 2))

# ---------- game results ----------
last = df.groupby("gid").tail(1)
fin_v = last.score_v + np.where(last.top_bot==0, last.runs, 0); fin_h = last.score_h + np.where(last.top_bot==1, last.runs, 0)
res = pd.DataFrame({"gid": last.gid.values, "fv": fin_v.values, "fh": fin_h.values})
# check top_bot coding: 0 = top (visitor bats)?
print("\ntop_bot check: mean inning-1 first row top_bot", df.groupby("gid").head(1).top_bot.mean())

# ---------- B. starter game shape (F1) ----------
first = df.groupby(["gid","pitteam"]).head(1)[["gid","pitteam","pitcher","top_bot","season"]].rename(columns={"pitcher":"sp"})
d = df.merge(first[["gid","pitteam","sp"]], on=["gid","pitteam"])
s = d[d.pitcher == d.sp].groupby(["gid","pitteam","sp","season"]).agg(r=("runs","sum"), outs=("outs_post", lambda x: 0), n=("pa","sum")).reset_index()
o = d[d.pitcher == d.sp].assign(do=lambda x: x.outs_post - x.outs_pre).groupby(["gid","pitteam"]).do.sum().rename("o").reset_index()
s = s.drop(columns="outs").merge(o, on=["gid","pitteam"]).merge(res, on="gid").merge(first[["gid","pitteam","top_bot"]], on=["gid","pitteam"])
# pitteam in top half = home team
s["win"] = np.where(s.top_bot==0, s.fh > s.fv, s.fv > s.fh).astype(float)
s["ipb"] = np.clip(s.o // 3, 0, 9); s["rb"] = np.clip(s.r, 0, 8)
T = s.groupby(["ipb","rb"]).win.agg(["mean","size"])
T = T[T["size"] >= 30]["mean"].rename("gw")
s = s.join(T, on=["ipb","rb"])
s["gw"] = s.gw.fillna(s.win.mean())
ss = s.groupby(["sp","season"]).agg(gs=("win","size"), r=("r","sum"), o=("o","sum"), gw=("gw","sum"), sd_r=("r","std")).reset_index()
ss = ss[ss.gs >= 20].copy()
ss["ra9"] = ss.r / ss.o * 27; ss["ip_gs"] = ss.o / 3 / ss.gs; ss["gw_rate"] = ss.gw / ss.gs
X = np.column_stack([np.ones(len(ss)), ss.ra9, ss.ip_gs, ss.ra9**2, ss.ip_gs**2, ss.ra9*ss.ip_gs])
b, *_ = np.linalg.lstsq(X, ss.gw_rate, rcond=None)
ss["shape"] = (ss.gw_rate - X @ b) * ss.gs
print("\nB. starter-seasons with >=20 GS:", len(ss), " SD of support-neutral game wins per season:", round(ss.gw.std(),2))
print("   SD of 'shape' wins (game wins not explained by season RA9, IP/GS, squares):", round(ss["shape"].std(),3),
      " 5/95 pct:", ss["shape"].quantile([.05,.95]).round(2).tolist())
print("   corr(shape, within-season SD of runs per start):", round(np.corrcoef(ss["shape"], ss.sd_r)[0,1],3))
ss = ss.sort_values(["sp","season"]); ss["nxt"] = ss.groupby("sp")["shape"].shift(-1); ss["nseason"] = ss.groupby("sp").season.shift(-1)
c = ss[(ss.nseason == ss.season+1)]
print("   year-to-year r of shape wins (n=%d): %.3f" % (len(c), np.corrcoef(c["shape"], c.nxt)[0,1]))
ss["sdn"] = ss.groupby("sp").sd_r.shift(-1); c = ss[(ss.nseason == ss.season+1)]
print("   year-to-year r of SD of runs per start: %.3f ; partial out ra9 next step for a real test" % np.corrcoef(c.sd_r, c.sdn)[0,1])
# convexity of the win curve in runs allowed, 6-inning starts
print("   win rate by runs allowed, starts of exactly 6.x innings:", T.loc[6].round(3).tolist())

# hitters: per-game run contribution variance
hb = p.groupby(["batter","season","gid"]).dre.sum().reset_index()
hs = hb.groupby(["batter","season"]).dre.agg(["size","mean","var"]).reset_index()
hs = hs[hs["size"] >= 120]
print("\n   hitters >=120 G: mean per-game var of dre %.3f, SD across hitters of that var %.3f (n=%d)" % (hs["var"].mean(), hs["var"].std(), len(hs)))

# ---------- C. score-state effort (F3) ----------
p["lead"] = np.where(p.top_bot==0, p.score_v - p.score_h, p.score_h - p.score_v)  # batting team's lead
p["bm"] = p.groupby(["batter","season"]).dre.transform("mean"); p["pm"] = p.groupby(["pitcher","season"]).dre.transform("mean")
gm = p.dre.mean(); p["resid"] = p.dre - p.bm - p.pm + gm
p["lb"] = pd.cut(p.lead, [-99,-6,-3,-1,0,2,5,99], labels=["<=-6","-5..-3","-2..-1","0","1..2","3..5",">=6"])
cc = p.groupby("lb", observed=True).agg(n=("dre","size"), dre=("dre","mean"), resid=("resid","mean"), se=("resid", lambda x: x.std()/np.sqrt(len(x))),
                         bb=("walk","mean"), k=("k","mean"), hr=("hr","mean"))
print("\nC. batting team's lead before the PA: run value per PA, raw and after removing batter-season and pitcher-season means")
print(cc.round(4).to_string())
late = p[p.inning >= 7].groupby("lb", observed=True).agg(n=("dre","size"), resid=("resid","mean"), se=("resid", lambda x: x.std()/np.sqrt(len(x))))
print("   innings 7+ only:"); print(late.round(4).to_string())

# ---------- D. dirty handoff (F5) ----------
d = d.sort_values("row")
d["hi"] = d.gid + "_" + d.inning.astype(str) + "_" + d.top_bot.astype(str)
d["first_in_half"] = d.groupby("hi").cumcount() == 0
d["prevp"] = d.groupby(["gid","pitteam"]).pitcher.shift(1)
ent = d[(d.pitcher != d.prevp) & d.prevp.notna()].copy()   # reliever's first row
ent["mid"] = ~ent.first_in_half
ent = ent[["gid","pitteam","pitcher","mid","row","hi","s_pre","season"]].rename(columns={"row":"erow","hi":"ehi","s_pre":"es"})
rr = d[d.pa==1].merge(ent, on=["gid","pitteam","pitcher","season"])
rr = rr[rr.row >= rr.erow]
rr["k_in_app"] = rr.groupby(["gid","pitteam","pitcher"]).cumcount()
f1 = rr[rr.k_in_app == 0].copy()
f1["pm"] = f1.groupby(["pitcher","season"]).dre.transform("mean")
print("\nD. reliever's first batter: n clean-inning entries %d, mid-inning %d" % ((~f1.mid).sum(), f1.mid.sum()))
for lab, sub in [("first batter", rr[rr.k_in_app==0]), ("first 3 batters", rr[rr.k_in_app<3])]:
    a = sub.groupby(["pitcher","season","mid"]).dre.agg(["mean","size"]).unstack("mid")
    a = a.dropna(); a = a[(a[("size",True)]>=10)&(a[("size",False)]>=10)]
    diff = a[("mean",True)] - a[("mean",False)]; w = 1/(1/a[("size",True)] + 1/a[("size",False)])
    m = np.average(diff, weights=w); se = np.sqrt(np.average((diff-m)**2, weights=w)/len(diff))
    print("   %s: within reliever-season, dre/PA mid-inning minus clean = %+.4f (se %.4f), n pitcher-seasons %d" % (lab, m, se, len(diff)))
# mid-inning with bases empty vs runners on (s_pre coding unknown; use re_pre as proxy)
sub = rr[rr.k_in_app==0].copy(); sub["on"] = sub.re_pre > 0.6
print("   first batter mean dre: clean %.4f | mid, low RE (<=0.6) %.4f | mid, high RE %.4f" % (sub[~sub.mid].dre.mean(), sub[sub.mid & ~sub.on].dre.mean(), sub[sub.mid & sub.on].dre.mean()))
print("   mid-inning share of reliever entries: %.3f ; per team-season mid entries: %.0f" % (f1.mid.mean(), f1.mid.sum()/150))

# ---------- E. starter's handedness shadow (N-new) ----------
sph = d[d.pitcher==d.sp].groupby(["gid","pitteam"]).pithand.first().rename("sph").reset_index()
rl = d[(d.pitcher!=d.sp)&(d.pa==1)].merge(sph, on=["gid","pitteam"])
rl = rl[rl.pithand.isin(["L","R"]) & rl.bathand.isin(["L","R"]) & rl.sph.isin(["L","R"])]
rl["same"] = (rl.pithand == rl.bathand)
e = rl.groupby(["pithand","sph"]).agg(n=("same","size"), same_share=("same","mean"), dre=("dre","mean"))
print("\nE. relievers' share of same-handed batters faced, by reliever hand x that day's starter hand")
print(e.round(4).to_string())
print("   platoon gap for relievers (dre/PA opposite minus same):", round(rl[~rl.same].dre.mean() - rl[rl.same].dre.mean(), 4))
print("   reliever PA per start following a starter:", round(len(rl)/len(sph),1))

# ---------- F. the price of a run depends on the game (F4) ----------
spr = d[(d.pitcher==d.sp)&(d.pa==1)].groupby(["sp","season"]).dre.agg(["mean","size"]).rename(columns={"mean":"sprate","size":"spn"}).reset_index()
lg = (res.fv.sum()+res.fh.sum())/(2*len(res))
hp = d[(d.pitcher==d.sp)&(d.pa==1)].merge(spr, on=["sp","season"])
hp["sprate_s"] = hp.sprate * hp.spn/(hp.spn+300)   # shrink
hp["env"] = 2*lg + hp.sprate_s*38      # both teams' runs per game if this starter's rate held all game (38 PA)
rpw = lambda e: 2*e/ (e**0.287) / 2 * 1.0   # PythagenPat-style: RPW ~ RPG^(1-0.287) * const
k = 10.0/ (2*lg)**(1-0.287)
hp["rpw"] = k*hp.env**(1-0.287)
hp["wadj"] = hp.dre/hp.rpw - hp.dre/10.0
hh = hp.groupby(["batter","season"]).agg(n=("dre","size"), adj=("wadj","sum"), runs=("dre","sum")).reset_index()
hh = hh[hh.n>=300]
print("\nF. hitters >=300 PA vs starters: SD across hitters of (wins with game-specific run price - wins at flat 10 runs/win): %.3f wins; 5/95 pct %s; n=%d"
      % (hh.adj.std(), hh.adj.quantile([.05,.95]).round(3).tolist(), len(hh)))
print("   runs per win spread across games (5/50/95 pct):", hp.drop_duplicates(["gid","pitteam"]).rpw.quantile([.05,.5,.95]).round(2).tolist())
print("   corr(adj, runs):", round(np.corrcoef(hh.adj, hh.runs)[0,1],3))
