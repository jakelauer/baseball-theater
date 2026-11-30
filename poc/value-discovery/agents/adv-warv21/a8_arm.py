"""Adversary check 8: re-derive the outfield-mirror vs arm-strength correlation (r 0.34) with own code and add controls:
(a) position (LF/CF/RF) within-position,  (b) team-season (home park + defence-wide effects) removed,
(c) is the piece reliable (odd/even) and (d) does 'arm' also correlate with the piece ex-outs (hold) vs the whole piece."""
import glob, pathlib, numpy as np, pandas as pd
WT=pathlib.Path(".").resolve(); AG=WT/"poc/value-discovery/agents"
WAR=pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
reg=pd.concat([pd.read_csv(f,usecols=["key_mlbam","key_retro"],dtype={"key_retro":"string"}) for f in sorted(glob.glob(str(WAR/"register/people-*.csv")))]).dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
mf=pd.read_parquet(AG/"war-v21/scratch/m_fld.parquet",columns=["season","gid","team","player","pos","of"]); mf=mf[mf.pos.between(7,9)]
rf=pd.read_parquet(AG/"war-v2/scratch/rows_fld.parquet",columns=["season","gid","team","player","pos","outs","pa_on"]); rf=rf[rf.pos.between(7,9)]
d=rf.merge(mf,on=["season","gid","team","player","pos"],how="left").fillna({"of":0.0})
# centre by position-season (the lab centres 'of' on league per PA on the field by position)
d["c"]=d.of-d.pa_on*(d.groupby(["season","pos"]).of.transform("sum")/d.groupby(["season","pos"]).pa_on.transform("sum"))
d["odd"]=d.gid.str[-1].astype(int)%2  # game-number parity within day (0,1,2 -> parity)
a=d.groupby(["season","player","team"]).agg(c=("c","sum"),pa=("pa_on","sum"),outs=("outs","sum"),pos=("pos",lambda s:s.mode().iat[0])).reset_index()
# stints -> player-season
b=d.groupby(["season","player"]).agg(c=("c","sum"),pa=("pa_on","sum"),outs=("outs","sum"),pos=("pos",lambda s:s.mode().iat[0]),team=("team",lambda s:s.mode().iat[0])).reset_index()
arm=[]
for y in range(2016,2026):
    if y==2020: continue
    s=pd.read_csv(AG/f"play-validate-run/scratch/savant/arm_{y}.csv",encoding="utf-8-sig"); s["season"]=y
    s["player"]=pd.to_numeric(s.player_id,errors="coerce").map(reg); arm.append(s[["season","player","arm_of","total_throws_of"]])
arm=pd.concat(arm).dropna(subset=["player","arm_of"]).drop_duplicates(["season","player"])
g=b.merge(arm,on=["season","player"]); g=g[g.outs>=1500].copy(); g["rate"]=(g.c/g.pa*1000).astype(float); g["arm_of"]=pd.to_numeric(g.arm_of,errors="coerce").astype(float); g=g.dropna(subset=["rate","arm_of"])
print("outfielder-seasons:",len(g))
rng=np.random.default_rng(9)
def ci(x,y):
    bs=[np.corrcoef(x[i],y[i])[0,1] for i in (rng.integers(0,len(x),len(x)) for _ in range(1000))]
    return "%.3f (%.3f, %.3f)"%(np.corrcoef(x,y)[0,1],*np.percentile(bs,[2.5,97.5]))
print("(0) raw r, rate vs arm:", ci(g.rate.to_numpy(),g.arm_of.to_numpy()))
g["arm_w"]=g.arm_of-g.groupby(["season","pos"]).arm_of.transform("mean"); g["rate_w"]=g.rate-g.groupby(["season","pos"]).rate.transform("mean")
print("(a) within season-position:", ci(g.rate_w.to_numpy(),g.arm_w.to_numpy()))
print("    mean arm by position:",g.groupby("pos").arm_of.mean().round(1).to_dict(), " mean rate by pos:",g.groupby("pos").rate.mean().round(2).to_dict())
for k in ("rate","arm_of"): g[k+"_t"]=g[k]-g.groupby(["season","team"])[k].transform("mean")
n=g.groupby(["season","team"]).size(); m=g.join(n.rename("n"),on=["season","team"]).n>1
print("(b) within team-season (removes park & defence-wide):", ci(g.rate_t[m].to_numpy(),g.arm_of_t[m].to_numpy()), "n=%d"%m.sum())
# by position
for p,nm in ((7,"LF"),(8,"CF"),(9,"RF")):
    s=g[g.pos==p]; print("   ",nm,len(s),ci(s.rate.to_numpy(),s.arm_of.to_numpy()))
e1=g.set_index(["season","player"]).rate.unstack(0); a1=g.set_index(["season","player"]).arm_of.unstack(0)
def yy(t):
    xs=[];ys=[]
    t.columns=[int(c) for c in t.columns]
    for y in range(2016,2025):
        if y in t.columns and y+1 in t.columns:
            u=t[[y,y+1]].dropna(); xs+=list(u[y]); ys+=list(u[y+1])
    return len(xs),np.corrcoef(xs,ys)[0,1]
print("year-to-year r (same outfielder, consecutive seasons): piece rate n=%d r=%.3f ; arm n=%d r=%.3f"%(*yy(e1),*yy(a1)))
