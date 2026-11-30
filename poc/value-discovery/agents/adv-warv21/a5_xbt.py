"""Adversary check 5 (worry 3): add advancement to the target.
Counts, per team-game, extra bases taken on hits (1st->3rd/home on a single, 2nd->home on a single, 1st->home on a double)
and runners thrown out on the bases on hits.  Run weights are learned from 1998-2014 team-seasons only
(real runs minus BaseRuns+ runs, regressed on the counts, both sides pooled), then applied to 2015-25 as an extra term in the
BaseRuns+ runs of N2x.  Counts, not realised run values, so no sequencing luck enters."""
import sys, zipfile, pathlib, numpy as np, pandas as pd
WT=pathlib.Path(".").resolve(); AG=WT/"poc/value-discovery/agents"; SC=AG/"adv-warv21/scratch"
WAR=pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
rows=[]
for y in range(1998,2026):
    with zipfile.ZipFile(WAR/"retrosheet"/f"{y}plays.zip") as z:
        r=pd.read_csv(z.open(z.namelist()[0]),usecols=["gid","gametype","batteam","pitteam","single","double","br1_pre","br2_pre","br3_pre","br3_post","run1","run2","brout1","brout2","brout3"],low_memory=False,encoding="latin-1")
    r=r[r.gametype=="regular"]
    s=r.single==1; d=r.double==1
    xbt=(s&r.br1_pre.notna()&(r.br3_post.eq(r.br1_pre)|r.run1.notna())) | (s&r.br2_pre.notna()&r.run2.notna()) | (d&r.br1_pre.notna()&r.run1.notna())
    # count runners, not plays: single with R1 and R2 both extra counts twice
    n=((s&r.br1_pre.notna()&(r.br3_post.eq(r.br1_pre)|r.run1.notna())).astype(int)+(s&r.br2_pre.notna()&r.run2.notna()).astype(int)+(d&r.br1_pre.notna()&r.run1.notna()).astype(int))
    oob=((s|d)&((r.brout1.fillna(0)>0)|(r.brout2.fillna(0)>0)|(r.brout3.fillna(0)>0))).astype(int)
    opp=((s&r.br1_pre.notna()).astype(int)+(s&r.br2_pre.notna()).astype(int)+(d&r.br1_pre.notna()).astype(int))
    t=pd.DataFrame({"gid":r.gid,"team":r.batteam,"opp":r.pitteam,"xbt":n,"oob":oob,"opp_n":opp})
    rows.append(t.groupby(["gid","team","opp"],sort=False).sum().reset_index())
x=pd.concat(rows); x.to_parquet(SC/"xbt_game.parquet")
print("league XBT per team-game %.3f, OOB %.3f, XBT rate per opportunity %.3f"%(x.xbt.mean(),x.oob.mean(),x.xbt.sum()/x.opp_n.sum()))
