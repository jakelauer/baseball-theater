import os
for v in ("OMP_NUM_THREADS","OPENBLAS_NUM_THREADS","MKL_NUM_THREADS"): os.environ[v]="1"
import glob,numpy as np,pandas as pd
R="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/register/"
SV="/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
PG="/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/breakouts/scratch/pg.parquet"
reg=pd.concat([pd.read_csv(f,usecols=["key_retro","key_mlbam"],dtype=str) for f in glob.glob(R+"people-*.csv")]).dropna().drop_duplicates()
xw=reg.drop_duplicates("key_retro").set_index("key_retro").key_mlbam.astype(float).astype(int)
v=[]
for y in (2023,2024,2025):
    d=pd.read_parquet(SV+f"{y}.parquet",columns=["pitcher","game_type","game_date","pitch_type","release_speed"]); d=d[(d.game_type=="R")&d.pitch_type.isin(["FF","SI"])&d.release_speed.notna()]
    d["per"]=np.where(pd.to_datetime(d.game_date).dt.strftime("%m%d")<"0601","early","late"); d["season"]=y
    v.append(d.groupby(["pitcher","season","per"]).release_speed.agg(["mean","size"]).reset_index())
V=pd.concat(v)
pg=pd.read_parquet(PG,columns=["season","player","date","outs","pit"]); pg=pg[(pg.season>=2023)&(pg.outs>0)]; pg["mlbam"]=pg.player.map(xw)
pg["per"]=np.where(pg.date%10000<601,"early","late")
C=pg.groupby(["mlbam","season","per"]).agg(o=("outs","sum"),p=("pit","sum")).reset_index(); F=pg.groupby(["mlbam","season"]).agg(o=("outs","sum"),p=("pit","sum")).reset_index()
rows=[]
for y0,y1 in ((2023,2024),(2024,2025)):
    f0=F[F.season==y0].set_index("mlbam"); f1=F[F.season==y1].set_index("mlbam")
    e=C[(C.season==y1)&(C.per=="early")].set_index("mlbam"); l=C[(C.season==y1)&(C.per=="late")].set_index("mlbam")
    v0=V[(V.season==y0)].groupby("pitcher").apply(lambda g: np.average(g["mean"],weights=g["size"]),include_groups=False)
    ve=V[(V.season==y1)&(V.per=="early")].set_index("pitcher")
    idx=f0.index.intersection(e.index).intersection(l.index).intersection(v0.index).intersection(ve.index)
    for m in idx:
        if f0.o[m]>=180 and e.o[m]>=60 and l.o[m]>=120 and ve["size"][m]>=150:
            rows.append(dict(y=y1,m=m,dv=ve["mean"][m]-v0[m],de=540*e.p[m]/e.o[m]-540*f0.p[m]/f0.o[m],dl=540*l.p[m]/l.o[m]-540*f0.p[m]/f0.o[m]))
R_=pd.DataFrame(rows); print(len(R_),R_.groupby("y").size().to_dict())
sd=R_.dv.std(); print("sd dv",sd)
def fit(q,y):
    A=np.c_[np.ones(len(q)),q["dv"],q["de"]]; return np.linalg.lstsq(A,q[y],rcond=None)[0]
b=fit(R_,"dl"); rng=np.random.default_rng(3)
bs=np.array([fit(R_.iloc[rng.integers(0,len(R_),len(R_))],"dl") for _ in range(2000)])
print("late credit chg ~ dv_early + de: dv coef per mph",b[1].round(2),"per SD",(b[1]*sd).round(2),(np.percentile(bs[:,1],[2.5,97.5])*sd).round(2),"de coef",b[2].round(2))
# per-year
for y in (2024,2025):
    q=R_[R_.y==y]; b=fit(q,"dl"); print(y,len(q),(b[1]*q.dv.std()).round(2))
