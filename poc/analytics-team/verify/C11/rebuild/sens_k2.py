import sys, numpy as np, rebuild as R
yr=int(sys.argv[1])
d0,g,_=R.load(yr)
for eb in (1.,3.,8.):
    R.EB=eb; d=R.league(d0.copy()); c,gm=R.cells(d); w=R.cov_tables(c,gm,0.5); cr,sa=R.cov_stats(w)
    print('EB',eb,'n',len(w),'cross %.4f same %.4f ratio %.2f info_L %.2f'%(cr.mean(),sa.mean(),cr.mean()/sa.mean(),c[c.per=='L'].I.mean()),flush=True)
