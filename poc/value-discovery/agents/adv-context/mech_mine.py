import pandas as pd, numpy as np
from scipy import stats
rng=np.random.default_rng(5)
T=pd.read_parquet("poc/value-discovery/agents/adv-context/scratch/ts.parquet")
g=pd.read_parquet("poc/value-discovery/agents/adv-context/scratch/games.parquet"); g=g[g.season!=2020]
# U-slope drift CI itself
def sl(d,c): return (d.x*(d[c]-d.G/2)).sum()/(d.x**2).sum()
pre,post=T[T.pre],T[~T.pre]
D=[sl(post.sample(len(post),replace=True,random_state=int(rng.integers(1e9))),"U")-sl(pre.sample(len(pre),replace=True,random_state=int(rng.integers(1e9))),"U") for _ in range(1000)]
print("U slope drift",sl(post,"U")-sl(pre,"U"),np.percentile(D,[2.5,97.5]).round(3))
# per-season slopes
ps=T.groupby("season").apply(lambda d: pd.Series(dict(U=sl(d,"U"),W=sl(d,"W"),W9=sl(d,"W9"))))
S=T.groupby("season").apply(lambda d: pd.Series(dict(disp=(d.vr/d.mr).mean(),cov=d["cov"].mean() if "cov" in d else np.nan)))
S["hr"]=T.groupby("season").hr.sum()/T.groupby("season").RS.sum()
ps=ps.join(S); yr=ps.index.values
print("slope U vs year r",stats.pearsonr(yr,ps.U)); print("slope W vs year",stats.linregress(yr,ps.W)[:4])
print("disp vs year",stats.linregress(yr,ps.disp)[:4])
for c in ["U"]:
    print("level r(U slope, disp)",stats.pearsonr(ps[c],ps.disp))
    r1=stats.linregress(yr,ps[c]);r2=stats.linregress(yr,ps.disp)
    ru=ps[c]-(r1.intercept+r1.slope*yr); rd=ps.disp-(r2.intercept+r2.slope*yr)
    print("detrended",stats.pearsonr(ru,rd))
    pm=ps[yr<=2014]; print("pre-only",stats.pearsonr(pm[c],pm.disp)); print("post-only",stats.pearsonr(ps[yr>2014][c],ps[yr>2014].disp))
# within-season cross-sectional: U-G/2 = x*(a_season + b*(disp_team-season mean))
T["disp"]=T.vr/T.mr; T["dd"]=T.disp-T.groupby("season").disp.transform("mean")
Y=(T.U-T.G/2).values; x=T.x.values
X=np.column_stack([ (T.season.values==s)*x for s in sorted(T.season.unique())]+[x*T.dd.values])
beta=np.linalg.lstsq(X,Y,rcond=None)[0]; b=beta[-1]
bs=[]
idx=np.arange(len(T))
for _ in range(500):
    i=rng.choice(idx,len(idx)); bs.append(np.linalg.lstsq(X[i],Y[i],rcond=None)[0][-1])
print("within-season b (U slope per unit dispersion):",b,np.percentile(bs,[2.5,97.5]).round(3))
print("implied era shift: b*d(disp)=",b*(T[~T.pre].disp.mean()-T[T.pre].disp.mean()),"vs actual U slope drift",sl(post,"U")-sl(pre,"U"))
# same for real-win slope W9
Y2=(T.W9-T.G/2).values
beta2=np.linalg.lstsq(X,Y2,rcond=None)[0];print("within-season b for W9",beta2[-1])
# detrended: also run-environment control: mean runs per game
