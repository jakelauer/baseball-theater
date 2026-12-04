import sys, numpy as np, pandas as pd, rebuild as R
yr=int(sys.argv[1])
d,g,_=R.load(yr); d=R.league(d); c,gm=R.cells(d)
print(c.groupby('per').I.describe())
for mi in (0.0,0.5,1.0,2.0):
    w=R.cov_tables(c,gm,min_info=mi); cr,sa=R.cov_stats(w); print('min_info',mi,'n',len(w),'cross %.4f same %.4f ratio %.2f'%(cr.mean(),sa.mean(),cr.mean()/sa.mean()))
# alt: reference excludes only game itself, all other games (no parity split)
gm2=gm.sort_values(['date','game_pk']).copy()
tot=gm2.groupby('ump')[['r','I']].transform('sum')
ref=(tot.r-gm2.r)/(tot.I-gm2.I); gm2['ref']=ref.values
cc=c.merge(gm2[['game_pk','ref']],on='game_pk'); cc['dev']=cc.r/cc.I-cc.ref; cc=cc[cc.I>=0.5]
w=cc.pivot_table(index='game_pk',columns=['per','top'],values='dev').dropna(); w.columns=[p+('T' if t else 'B') for p,t in w.columns]
cr,sa=R.cov_stats(w); print('LOO-all-games ref: n',len(w),'cross %.4f same %.4f'%(cr.mean(),sa.mean()))
# alt: no league-model deviation: weight by info product
