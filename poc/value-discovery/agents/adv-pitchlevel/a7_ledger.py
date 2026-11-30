import pandas as pd, numpy as np, json
D='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events'
cols=['season','gid','inning','top_bot','batteam','batter','lp','pa','iw','s_pre','dre','dwe','we_pre_bat','outs_pre','runs','re_pre','br1_pre','br2_pre','br3_pre','ev']
e=pd.read_parquet(f'{D}/2025.parquet',columns=cols)
print(e.shape, e.ev.dtype)
# 1) identity: home-perspective sum of dwe per game
e['sgn']=np.where(e.top_bot==0,-1,1)  # guess top_bot 0 = top (visitor bats); check below
print(e.top_bot.unique()[:5], e.groupby('top_bot').batteam.nunique().to_dict())
g=e.assign(h=e.dwe*e.sgn).groupby('gid').h.sum()
# game final from Retrosheet-ish: last row score fields not given; use sign of sum
res={'games':len(g),'sum_home_values_quantiles':g.describe().to_dict()}
near=((g-0.5).abs()<1e-9)|((g+0.5).abs()<1e-9)
res['games_exact_pm_half']=int(near.sum()); res['games_not']=int((~near).sum())
res['not_examples']=g[~near].round(4).head(8).to_dict()
# first-event WE
f=e.groupby('gid').first(); res['first_we_pre_bat_unique']=sorted(f.we_pre_bat.round(6).unique().tolist())[:5]
print(json.dumps(res,indent=1,default=float))
json.dump(res,open('a7_identity.json','w'),indent=1,default=float)
