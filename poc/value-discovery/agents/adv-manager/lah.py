import pandas as pd, numpy as np
S="/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/manager/scratch/"
L=pd.read_csv(S+"Managers.csv"); print(L.columns.tolist()); L=L[(L.yearID>=1998)&(L.yearID<=2016)]
T=pd.read_parquet(S+"stints.parquet"); T=T[T.season<=2016]
print(len(L),len(T))
mp={"ANA":"LAA","CHA":"CHW","CHN":"CHC","KCA":"KCR","LAN":"LAD","NYA":"NYY","NYN":"NYM","SDN":"SDP","SFN":"SFG","SLN":"STL","TBA":"TBR","WAS":"WSN","MON":"MON","FLO":"FLA","ATL":"ATL","TEX":"TEX"}
print(sorted(L.teamID.unique()))
print(sorted(T.team.unique()))
L["team"]=L.teamID.replace({"LAA":"ANA"})
# Retrosheet uses ANA through 2004? check mapping by (year,team) sets
a=set(zip(L.yearID,L.teamID)); b=set(zip(T.season,T.team)); print("only lahman",sorted(a-b)[:10],"only stints",sorted(b-a)[:10])
m=L.merge(T,left_on=["yearID","teamID","inseason"],right_on=["season","team","inseason"],how="inner")
print("matched",len(m),"of",len(L)); print("G diff!=0:",(m.G!=m.g).sum(), "max",(m.G-m.g).abs().max())
# real wins check W
print("W diff",(m.W-m.real).abs().describe())
print(m[(m.G!=m.g)|((m.W-m.real).abs()>0)][["yearID","teamID","inseason","G","g","W","real","mgr"]].head(20))
