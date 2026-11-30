import pandas as pd, numpy as np, json
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
phi=json.load(open('poc/war/results/phi.json')); phi=phi.get('phi',list(phi.values())[0]); kap=0.9299
pl='arrij001'
ps=pd.read_parquet(W+'/player_season.parquet'); a=ps[(ps.player==pl)&(ps.season==2015)].iloc[0]
print('season rows',len(ps[(ps.player==pl)&(ps.season==2015)]),'pit_seq',a.pit_seq,'lw_def_raa',a.lw_def_raa,'bip',a.bip,'outs',a.outs,'sp_outs',a.sp_outs,'war_pit_seq',a.war_pit_seq,'rep_pit',a.rep_pit,'war_seq',a.war_seq)
pit=pd.read_parquet(W+'/credit/pit.parquet'); pit=pit[(pit.season==2015)&(pit.player==pl)].copy()
print(len(pit),pit[['lw_def','bip','outs','starter']].sum().to_dict())
pit['date']=pit.gid.str[3:11]; pit=pit.sort_values('date')
res_rate=a.t_res/a.t_bip
# league rpw 2015
t=pd.read_parquet(W+'/team_targets.parquet'); t=t[t.season==2015]
lgR=t.rs.sum()/t.g.sum(); RPG=2*lgR; rpw=2*RPG/RPG**.287
print('rpw',rpw,'res_rate',res_rate)
c=(pit.lw_def.sum()-a.lw_def_raa)/pit.bf.sum(); print('baseline per BF',c)
pit['pit_seq']=pit.lw_def-c*pit.bf-phi*pit.bip*res_rate
print('season check: sum per-game pit_seq',pit.pit_seq.sum(),'vs player_season',a.pit_seq)
pit['waa']=kap*pit.pit_seq/rpw
pit['sp_outs']=np.where(pit.starter==1,pit.outs,0)
h1=pit[pit.date<='20150712']; h2=pit[pit.date>'20150712']
for lab,h in (('H1',h1),('H2',h2)):
    print(lab,'games',len(h),'outs',h.outs.sum(),'pitch WAA',round(h.waa.sum(),3),'per180IP',round(h.waa.sum()/h.outs.sum()*540,2))
print('swing per 180 IP',round(h2.waa.sum()/h2.outs.sum()*540-h1.waa.sum()/h1.outs.sum()*540,2))
# runs allowed per 9 (uncredited box) check
print('runs/9 H1',round(h1.runs.sum()/h1.outs.sum()*27,2),'H2',round(h2.runs.sum()/h2.outs.sum()*27,2))
# Chronological projection: H1 rate x H2 outs
proj=h1.waa.sum()/h1.outs.sum()*h2.outs.sum(); print('projected H2 pitching WAA',round(proj,2),'actual',round(h2.waa.sum(),2),'miss',round(h2.waa.sum()-proj,2))
proj2=h2.waa.sum()/h2.outs.sum()*h1.outs.sum(); print('projected H1',round(proj2,2),'actual',round(h1.waa.sum(),2),'miss',round(proj2-h1.waa.sum(),2))
# random split distribution
rng=np.random.default_rng(11); m=[]
n=len(pit)
for _ in range(2000):
    msk=rng.random(n)<0.5
    A=pit[msk]; B=pit[~msk]
    if A.outs.sum()==0 or B.outs.sum()==0: continue
    m.append(B.waa.sum()-A.waa.sum()/A.outs.sum()*B.outs.sum())
m=np.array(m); obs=h2.waa.sum()-proj
print('random-split miss sd',m.std().round(2),'share |miss|>=obs',(np.abs(m)>=abs(obs)).mean().round(3))
# uneven start counts: random splits by start (games), equal-sized 
idx=np.arange(n); m2=[]
for _ in range(2000):
    p=rng.permutation(n); A=pit.iloc[p[:18]]; B=pit.iloc[p[18:]]
    m2.append(B.waa.sum()-A.waa.sum()/A.outs.sum()*B.outs.sum())
m2=np.array(m2); print('18/15 random split miss sd',m2.std().round(2),'share>=obs',(np.abs(m2)>=abs(obs)).mean().round(3))
