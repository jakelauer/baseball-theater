import numpy as np, pandas as pd
S="/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/manager/scratch/"
W="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/"
T=pd.read_parquet(S+"stints.parquet")
print("A=real-cred max err",(T.A-(T.real-T.cred)).abs().max())
# E definition: N0 - cred? ; L1 = real-P2x? L2=P2x-N2x?
for nm,e in [("A-(L1+L2+Lctx+E)",T.A-(T.L1+T.L2+T.Lctx+T.E)),("E-(N0-cred)",T.E-(T.N0-T.cred)),("L1-(real-P0)",T.L1-(T.real-T.P0)),("L1-(real-P2x)",T.L1-(T.real-T.P2x))]:
    print(nm,"max abs",round(e.abs().max(),4),"mean",round(e.mean(),4))
tt=pd.read_parquet(W+"team_targets.parquet"); print(tt.columns.tolist()[:20])
F=T[(T.inseason==1)&(T.g>=161)].copy(); F["fr"]=F.team
m=F.merge(tt,on=["season","team"])
print(len(F),len(m))
for a,b in [("real","w"),("P0","w_pyth"),("N0","w_bsr"),("P2x","w_pyth"),("N2x","w_bsr")]:
    d=m[a]-m[b]; print(a,b,"mean",round(d.mean(),3),"sd",round(d.std(),3),"maxabs",round(d.abs().max(),2))
print(T.groupby("src").size()); print((T.g<100).sum(),"stints <100g of",len(T),"; games in <100 stints",T[T.g<100].g.sum())
H=T[T.g<100]; print(H.groupby("inseason").size().head(), H.g.describe())
# share of team-seasons whose manager stints sum to full season
tot=T[T.season!=2020].groupby(["season","team"]).g.sum(); print(tot.describe())
