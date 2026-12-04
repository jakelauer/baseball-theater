import sys, numpy as np, rebuild as R
yr=int(sys.argv[1])
d0,g,_=R.load(yr)
for name,k in [('binom5',np.array([1,4,6,4,1.])/16),('121',np.array([1,2,1.])/4),('1-6-1',np.array([1,6,1.])/8),('none',np.array([1.]))]:
    R.KERNEL=k; d=R.league(d0.copy()); c,gm=R.cells(d); w=R.cov_tables(c,gm,0.5); cr,sa=R.cov_stats(w)
    print(name,'n',len(w),'cross %.4f same %.4f ratio %.2f info_L %.2f'%(cr.mean(),sa.mean(),cr.mean()/sa.mean(),c[c.per=='L'].I.mean()),flush=True)
