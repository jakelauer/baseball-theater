import pandas as pd, numpy as np, json
from a4_catcher import prep, fit, shares, corr_boot
res={}
T={}
for s in (2024,2025):
    d=prep(s); G,eff=fit(d); sh,p0,p1=shares(d,G,eff); pr=d.price.values
    t=pd.DataFrame({'c':d.fielder_2.values,'j':sh['c']*pr,'raw':(d.y.values-p0)*pr,'team':d.fld.values}).groupby('c').agg(n=('j','size'),j=('j','sum'),raw=('raw','sum'),team=('team',lambda x:x.value_counts().index[0]))
    T[s]=t
m=T[2024].join(T[2025],lsuffix='0',rsuffix='1',how='inner')
for mn in (1500,3000):
    x=m[(m.n0>=mn)&(m.n1>=mn)]
    res[f'min{mn}']={'n':len(x),'joint':corr_boot((x.j0/x.n0).values,(x.j1/x.n1).values),'raw':corr_boot((x.raw0/x.n0).values,(x.raw1/x.n1).values)}
    mv=(x.team0!=x.team1).values
    res[f'min{mn}']['movers_n']=int(mv.sum()); res[f'min{mn}']['stayers_n']=int((~mv).sum())
    for lab,mk in (('movers',mv),('stayers',~mv)):
        if mk.sum()>=5: res[f'min{mn}'][lab]=corr_boot((x.j0/x.n0).values[mk],(x.j1/x.n1).values[mk])
print(json.dumps(res,indent=1,default=float)); json.dump(res,open('a5_yoy.json','w'),indent=1,default=float)
