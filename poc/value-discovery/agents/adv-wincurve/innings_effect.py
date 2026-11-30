import pandas as pd, numpy as np, json
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
kap=0.9299; REP=1000/4860
t=pd.read_parquet('poc/value-discovery/agents/adv-wincurve/scratch/innings.parquet')
p=pd.read_parquet(W+'/player_season.parquet',columns=['season','team','war_seq','rep_pos','rep_pit'])
s=p.groupby(['season','team'])[['war_seq','rep_pos','rep_pit']].sum().reset_index()
tt=pd.read_parquet(W+'/team_targets.parquet')
d=tt.merge(s,on=['season','team']).merge(t[['season','team','diff_hi','r_hi','rs','ra']],on=['season','team'],suffixes=('','_e'))
d['g']=d.w+d.l
lg=d.groupby('season').agg(R=('rs','sum'),G=('g','sum'))
d=d.join(lg.assign(rpg=lg.R/lg.G*1.0),on='season') if False else d
rpg=(d.groupby('season').rs.sum()/d.groupby('season').g.sum()*2)  # runs per team-game... careful
# league runs per team-game = sum(rs)/sum(g)  ; RPG for pythag = both teams
lgR=d.groupby('season').rs.sum()/d.groupby('season').g.sum()
RPG=2*lgR; rpw=2*RPG/RPG**0.287
d['rpw']=d.season.map(rpw)
d['waa_real']=(d.war_seq-d.rep_pos-d.rep_pit)/kap       # C/rpw per kappa-free
d['c_wins']=d.waa_real
d['adj']=d.r_hi*d.diff_hi/d.rpw
d['repx']=d.rep_pos+d.rep_pit-REP*d.g
for lab,(a,b) in {'98-14':(1998,2014),'15-25':(2015,2025)}.items():
    x=d[(d.season>=a)&(d.season<=b)&(d.season!=2020)]
    sl=lambda y:(x.c_wins*y).sum()/(x.c_wins**2).sum()
    print(lab,len(x),'innings term share of credited spread',round(sl(x.adj),4),' replacement-excess share',round(sl(x.repx),4),' C-adj slope on C', round(sl(x.c_wins-x.adj),4))
    # sanity: real run diff / rpw slope
    rd=(x.rs-x.ra)/x.rpw; print('   run diff/rpw on C',round(sl(rd),3),' C-adj vs rd', round(((x.c_wins-x.adj)*rd).sum()/((x.c_wins-x.adj)**2).sum(),3))
