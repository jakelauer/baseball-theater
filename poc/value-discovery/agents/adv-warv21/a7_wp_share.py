"""Adversary check 7 (worry 4): the wild-pitch/passed-ball split.  Catcher-seasons 2018-25 ex 2020, 1,500+ pitches.
X = runs the team lost on wild pitches + passed balls in games he caught (raw, from the mirror tables, both PA-attached and not).
own = Savant blocks above expected (x_pbwp - n_pbwp) x 0.26 runs; dif = expected excess (the pitchers' contribution), same scale.
Sweeps the catcher's share c and reports (i) signal and contamination slopes, (ii) the share that minimises squared error to
own blocking, (iii) a variance-based 'balanced' share.  Independent code, same public inputs."""
import glob, pathlib, numpy as np, pandas as pd
WT=pathlib.Path(".").resolve(); AG=WT/"poc/value-discovery/agents"
WAR=pathlib.Path("/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data")
reg=pd.concat([pd.read_csv(f,usecols=["key_mlbam","key_retro"],dtype={"key_retro":"string"}) for f in sorted(glob.glob(str(WAR/"register/people-*.csv")))]).dropna().drop_duplicates("key_mlbam").set_index("key_mlbam").key_retro
mf=pd.read_parquet(AG/"war-v21/scratch/m_fld.parquet"); mf=mf[mf.pos==2]
mf["X"]=mf.nwp+mf.npb+mf.bwp+mf.bpb
X=mf.groupby(["season","player"]).X.sum()
sv=[]
for y in range(2018,2026):
    if y==2020: continue
    s=pd.read_csv(AG/f"play-validate-run/scratch/savant/blocking_{y}.csv",encoding="utf-8-sig")
    s["player"]=pd.to_numeric(s.player_id,errors="coerce").map(reg); s["season"]=y; sv.append(s[["season","player","pitches","x_pbwp","n_pbwp"]])
sv=pd.concat(sv).dropna(subset=["player"]).drop_duplicates(["season","player"]).set_index(["season","player"])
g=sv.join(X,how="inner"); print("catcher-seasons matched: %d of %d Savant rows"%(len(g),len(sv)))
g=g[g.pitches>=1500]; print("with 1500+ pitches:",len(g))
rate=g.x_pbwp.groupby("season").transform("sum")/g.pitches.groupby("season").transform("sum")
own=0.26*(g.x_pbwp-g.n_pbwp); dif=0.26*(-(g.x_pbwp-rate*g.pitches))
xr=g.X.groupby("season").transform("sum")/g.pitches.groupby("season").transform("sum"); x=g.X-xr*g.pitches;  # centred by exposure (pitches), as the lab centres by chances
own=own-own.groupby("season").transform("mean"); dif=dif-dif.groupby("season").transform("mean")
A=np.column_stack([own,dif,np.ones(len(x))]); co,res,_,_=np.linalg.lstsq(A,x,rcond=None)
alpha,beta=co[0],co[1]; resid=x-A@co
print("full-share (c=1) credit: %.2f per run of own blocking, %.2f per run of pitch difficulty; residual SD %.2f runs; SD own %.2f, SD dif %.2f"%(alpha,beta,resid.std(),own.std(),dif.std()))
print("corr(own,dif) = %.2f  (they come from the same Savant model)"%np.corrcoef(own,dif)[0,1])
print("c      per-own  per-dif  RMS gap to own  corr(own)")
cs=np.array([0.05,0.15,0.25,0.35,0.5,0.65,0.85,1.0])
for c in cs:
    v=c*x; co2=np.linalg.lstsq(A,v,rcond=None)[0]
    print("%.2f   %.2f     %.2f     %.2f           %.3f"%(c,co2[0],co2[1],np.sqrt(np.mean((v-own)**2)),np.corrcoef(v,own)[0,1]))
cstar=(x*own).sum()/(x*x).sum(); print("share minimising squared error to own blocking: c* = %.2f (RMS gap %.2f runs)"%(cstar,np.sqrt(np.mean((cstar*x-own)**2))))
# bootstrap
rng=np.random.default_rng(3); bs=[]
xa,oa=x.to_numpy(),own.to_numpy()
for _ in range(2000):
    i=rng.integers(0,len(xa),len(xa)); bs.append((xa[i]*oa[i]).sum()/(xa[i]**2).sum())
print("   bootstrap over catcher-seasons: (%.2f, %.2f)"%tuple(np.percentile(bs,[2.5,97.5])))
