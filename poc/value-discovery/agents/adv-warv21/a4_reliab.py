"""Adversary check 4 (worry 3): is the team-level mirror/leftover real and repeatable, or noise?
Descriptive reliability only (odd/even game split of a descriptive stat; never used as evidence
that credit is attributed correctly).  Plus: slope of target gap on the mirror, by target (shared-arithmetic test)."""
import sys, pathlib, numpy as np, pandas as pd
WT=pathlib.Path(".").resolve(); AG=WT/"poc/value-discovery/agents"; SC=AG/"adv-warv21/scratch"
xb=pd.read_parquet(AG/"war-v2/scratch/extras_bat.parquet"); gm=pd.read_parquet(AG/"war-v2/scratch/games.parquet").set_index("gid")
tg=pd.read_parquet(AG/"target-principles/scratch/team_game.parquet",columns=["gid","team","opp","season","odd","pa","a_pa","home"])
lo=(xb.br_pa+xb.br_dp+xb.br_alone).groupby([xb.gid,xb.team]).sum().rename("lo").reset_index()
g=tg.merge(lo,on=["gid","team"],how="left").fillna({"lo":0.0})
# defence charge in the same game = -(opponent's leftover)
o=g[["gid","team","lo"]].rename(columns={"team":"opp","lo":"opp_lo"})
g=g.merge(o,on=["gid","opp"],how="left")
g["site"]=g.gid.str[:3]
# park-season level: remove half of the mean total leftover per game at the site-season from each side
tot=g.groupby("gid").lo.sum().rename("tot"); g=g.join(tot,on="gid")
pk=g.groupby(["season","site"]).tot.mean().rename("pk"); g=g.join(pk,on=["season","site"])
g["lo_p"]=g.lo-g.pk/2; g["dl_p"]=-(g.opp_lo-g.pk/2)
def rel(col,sub):
    d=sub.groupby(["season","team","odd"])[col].mean().unstack()
    # remove season mean
    d=d-d.groupby(level=0).transform("mean")
    r=np.corrcoef(d[0],d[1])[0,1]; return r,2*r/(1+r),len(d)
print("per-game SD: own leftover %.3f runs, charged %.3f"%(g.lo.std(),g.opp_lo.std()))
for lab,m in (("2015-25 ex2020",(g.season>=2015)&(g.season!=2020)),("1998-2014",g.season<=2014)):
    s=g[m]
    for col in ("lo","lo_p","opp_lo","dl_p"):
        r,sb,n=rel(col,s); print(lab,col,"odd/even r %.3f  Spearman-Brown %.3f  n team-seasons %d"%(r,sb,n))
    # same for net (own leftover + charge) after park
    s=s.assign(net=s.lo_p+s.dl_p); r,sb,n=rel("net",s); print(lab,"net (own credit - leftover allowed), park-removed: r %.3f SB %.3f"%(r,sb))
    # signal SD of team-season net per 162 games, in runs
    ts=s.groupby(["season","team"]).net.sum(); ts=ts/ s.groupby(["season","team"]).size()*162
    ts=ts-ts.groupby(level=0).transform("mean"); print("   SD of team-season net per 162 (runs): %.1f ; reliable share %.2f"%(ts.std(), sb))
# slope of target gap on mirror, from my a3 outputs
P=pd.read_parquet(SC/"preds.parquet"); T=pd.read_parquet(SC/"my_targets.parquet")
mir=(P["v2.1"]-P["v2"])
season=P.index.get_level_values(0).to_numpy()
rng=np.random.default_rng(5)
for lab,m in (("2015-25",(season>=2015)&(season!=2020)),("1998-2014",season<=2014)):
    for t in ("N0","N2x","real"):
        y=(T[t]-P["v2"]).to_numpy()[m]; x=mir.to_numpy()[m]; x=x-x.mean(); y=y-y.mean()
        b=(x*y).sum()/(x*x).sum()
        bs=[ (x[i]*y[i]).sum()/(x[i]*x[i]).sum() for i in (rng.integers(0,len(x),len(x)) for _ in range(2000))]
        print(lab,"slope of (target - v2) on the mirror, target",t,": %.2f (%.2f, %.2f);  mirror SD %.2f wins"%(b,np.percentile(bs,2.5),np.percentile(bs,97.5),x.std()))
