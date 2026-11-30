"""Third tiny probe (fit seasons 2010-2014): do the two shape ideas show up at team level?
Team HR-share of event run value vs (actual wins - Pythagorean wins); team starters' game-shape vs the same gap."""
import numpy as np, pandas as pd
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data"
tt = pd.read_parquet(f"{W}/team_targets.parquet"); print(tt.columns.tolist()[:30])
cols = ["season","gid","top_bot","batteam","pitteam","pitcher","pa","runs","dre","dwe","outs_pre","outs_post","score_v","score_h","hr","walk","hbp","iw"]
df = pd.concat([pd.read_parquet(f"{W}/events/{y}.parquet", columns=cols) for y in range(2010, 2015)], ignore_index=True)
p = df[df.pa==1]
# win-weight premium: (HR*1.589)*(1/9.986-1/10.3) + (BB*0.5275)*(1/10.5385-1/10.3), bat side minus pitch side
def prem(g): return g.hr.sum()*1.589*(1/9.986-1/10.3) + (g.walk.sum()+g.hbp.sum()-g.iw.sum())*0.5275*(1/10.5385-1/10.3)
b = p.groupby(["season","batteam"])[["hr","walk","hbp","iw"]].sum().pipe(lambda g: g.hr*1.589*(1/9.986-1/10.3)+(g.walk+g.hbp-g.iw)*0.5275*(1/10.5385-1/10.3))
a = p.groupby(["season","pitteam"])[["hr","walk","hbp","iw"]].sum().pipe(lambda g: g.hr*1.589*(1/9.986-1/10.3)+(g.walk+g.hbp-g.iw)*0.5275*(1/10.5385-1/10.3))
t = pd.DataFrame({"prem": b.values - a.reindex(b.index.set_names(["season","pitteam"])).values}, index=b.index).reset_index().rename(columns={"batteam":"team"})
print("team-season win-weight premium (bat minus pitch), wins: SD %.3f, range %.2f..%.2f" % (t.prem.std(), t.prem.min(), t.prem.max()))
# starters' shape at team level
last = df.groupby("gid").tail(1)
res = pd.DataFrame({"gid": last.gid.values, "fv": (last.score_v + np.where(last.top_bot==0, last.runs, 0)).values, "fh": (last.score_h + np.where(last.top_bot==1, last.runs, 0)).values})
first = df.groupby(["gid","pitteam"]).head(1)[["gid","pitteam","pitcher","top_bot","season"]].rename(columns={"pitcher":"sp"})
d = df.merge(first[["gid","pitteam","sp"]], on=["gid","pitteam"]); d = d[d.pitcher==d.sp]
s = d.assign(do=d.outs_post-d.outs_pre).groupby(["gid","pitteam"]).agg(r=("runs","sum"), o=("do","sum")).reset_index().merge(res, on="gid").merge(first, on=["gid","pitteam"])
s["win"] = np.where(s.top_bot==0, s.fh>s.fv, s.fv>s.fh).astype(float)
s["ipb"] = np.clip(s.o//3,0,9); s["rb"] = np.clip(s.r,0,8)
T = s.groupby(["ipb","rb"]).win.agg(["mean","size"]); s = s.join(T[T["size"]>=30]["mean"].rename("gw"), on=["ipb","rb"]); s["gw"] = s.gw.fillna(s.win.mean())
ts = s.groupby(["season","pitteam"]).agg(g=("win","size"), r=("r","sum"), o=("o","sum"), gw=("gw","sum"), w=("win","sum")).reset_index()
ts["ra9"] = ts.r/ts.o*27; ts["ipg"] = ts.o/3/ts.g
X = np.column_stack([np.ones(len(ts)), ts.ra9, ts.ipg, ts.ra9**2, ts.ipg**2, ts.ra9*ts.ipg]); bb,*_ = np.linalg.lstsq(X, ts.gw/ts.g, rcond=None)
ts["shape"] = ts.gw - (X@bb)*ts.g
print("team-season sum of starters' shape wins: SD %.2f" % ts["shape"].std())
key = [c for c in tt.columns if c in ("team","season")]
m = tt.merge(ts.rename(columns={"pitteam":"team"}), on=["season","team"]).merge(t, on=["season","team"])
for tgt in ["w_pyth","w_bsr"]:
    gap = m.w_x - m[tgt] if "w_x" in m else m.w - m[tgt]
    for v in ["shape","prem"]:
        r = np.corrcoef(gap, m[v])[0,1]; sl = np.polyfit(m[v], gap, 1)[0]
        print("  actual wins - %s  vs  %s: r %.3f, slope %.2f (n=%d; r SE ~%.2f)" % (tgt, v, r, sl, len(m), 1/np.sqrt(len(m))))
