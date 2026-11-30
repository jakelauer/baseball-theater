# IBB cost, own derivation. dre = change in run expectancy (incl. runs scored) for the batting team on the event.
import pandas as pd, numpy as np, json
D='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events'
cols=['season','gid','inning','top_bot','batteam','batter','lp','pa','iw','s_pre','dre','outs_pre','re_pre','bbt']
yrs=list(range(2015,2026)); yrs.remove(2020)
E=pd.concat([pd.read_parquet(f'{D}/{y}.parquet',columns=cols) for y in range(2014,2026)])
E=E[E.pa==1].copy(); E=E.sort_values(['season','gid']) if False else E
E['iw']=E.iw.fillna(0).astype(int)
# prior-season quality of each batter: mean dre per PA (non-IBB), shrunk 250 PA to league mean
q={}
for y in yrs+[2019]:
    p=E[(E.season==y-1)&(E.iw==0)].groupby('batter').dre.agg(['sum','size']); lm=p['sum'].sum()/p['size'].sum()
    q[y]=((p['sum']+250*lm)/(p['size']+250)-lm)   # quality relative to league mean, runs per PA
rows=[]
for y in yrs:
    s=E[E.season==y].copy(); s['q']=s.batter.map(q[y]).fillna(0.0)
    # next batter up in the same half-inning = batter in the following PA of the same game and team
    s['rowi']=np.arange(len(s)); s=s.sort_values(['gid','rowi'])
    s['nxt_q']=s.groupby('gid').q.shift(-1); s['nxt_team']=s.groupby('gid').batteam.shift(-1); s['nxt_in']=s.groupby('gid').inning.shift(-1)
    s['ond_q']=np.where((s.nxt_team==s.batteam),s.nxt_q,np.nan)
    ns=s[s.iw==0]; st_mean=ns.groupby('s_pre').dre.mean(); stq=ns.groupby('s_pre').apply(lambda x:np.polyfit(x.q,x.dre,1)[0] if len(x)>200 else np.nan)
    ib=s[s.iw==1].copy(); ib['alt']=ib.s_pre.map(st_mean)
    ib['gap_naive']=ib.dre-ib.alt      # IBB value minus average-PA value, same state (batting team's view)
    slope=1.0                          # a batter 1 run/PA better than average adds ~1 run/PA to his own PA (by construction of q)
    ib['alt_q']=ib.alt+slope*ib.q
    ib['gap_batter_adj']=ib.dre-ib.alt_q
    rows.append(ib.assign(season=y))
I=pd.concat(rows)
out={'n_ibb':len(I),'mean_gap_naive_runs':float(I.gap_naive.mean()),'mean_gap_batter_adj':float(I.gap_batter_adj.mean()),'mean_batter_q':float(I.q.mean()),
 'mean_ondeck_q':float(I.ond_q.mean()),'ondeck_missing':float(I.ond_q.isna().mean())}
# on-deck: next batter being worse than average lowers the *future* of the state after IBB. The RE table assumes an average next hitter, so
# the true value of the IBB state is RE_post + (ondeck quality) * (expected PAs of that batter) ; effect on the walking team's cost:
# cost_adj = gap_batter_adj + ond_q*P  where P = prob next batter bats in inning with this runner situation (use 0.85 as rough)
I['gap_total_adj']=I.gap_batter_adj+0.85*I.ond_q.fillna(0)
out['mean_gap_with_ondeck_adj']=float(I.gap_total_adj.mean())
# bootstrap over IBBs
rng=np.random.default_rng(1); v=I.gap_batter_adj.values; w=I.gap_total_adj.values
out['ci_batter_adj']=[float(x) for x in np.percentile([rng.choice(v,len(v)).mean() for _ in range(1000)],[2.5,97.5])]
out['ci_total_adj']=[float(x) for x in np.percentile([rng.choice(w,len(w)).mean() for _ in range(1000)],[2.5,97.5])]
# who is on deck: pitcher spot (9 hole, NL-style) vs not
I['lp_next']=(I.lp%9)+1
out['by_next_slot_gap_total']=I.groupby('lp_next').gap_total_adj.agg(['mean','size']).round(3).to_dict()
out['by_state_top5']=I.groupby('s_pre').gap_batter_adj.agg(['mean','size']).sort_values('size',ascending=False).head(6).round(3).to_dict()
print(json.dumps(out,indent=1,default=float)); json.dump(out,open('a8_ibb.json','w'),indent=1,default=float)
