# (a) umpire run-environment reliability (Retrosheet 2015-2019); (b) Savant raw sv_id / umpire fields. Seeded, <2 min.
import pandas as pd,numpy as np,zipfile,glob
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/'
rows=[]
for y in range(2015,2020):
    z=zipfile.ZipFile(W+f'retrosheet/{y}plays.zip')
    d=pd.read_csv(z.open(z.namelist()[0]),usecols=['gid','umphome','pa','k','walk','gametype','runs','date'],low_memory=False)
    d=d[d.gametype=='regular'];d['y']=y;rows.append(d)
d=pd.concat(rows);d=d[d.pa==1]
g=d.groupby(['y','gid','umphome']).agg(pa=('pa','size'),k=('k','sum'),bb=('walk','sum'),r=('runs','sum')).reset_index()
g['kbb']=(g.k-g.bb)/g.pa
g['half']=g.groupby(['y','umphome']).cumcount()%2   # alternate games within ump-season
a=g.groupby(['y','umphome','half']).agg(n=('pa','size'),pa=('pa','sum'),k=('k','sum'),bb=('bb','sum'),r=('r','sum')).unstack()
a=a[(a['n']>=15).all(axis=1)]
for nm,f in [('K-BB rate',lambda s:(s['k']-s['bb'])/s['pa']),('runs/PA',lambda s:s['r']/s['pa'])]:
    x=[f(a.xs(h,axis=1,level=1).rename(columns=lambda c:c)) for h in (0,1)]
    # unstack gives columns (stat,half)
    x=[ (a[('k',h)]-a[('bb',h)])/a[('pa',h)] if nm=='K-BB rate' else a[('r',h)]/a[('pa',h)] for h in (0,1)]
    print(nm,'ump-seasons',len(a),'split-half r',round(np.corrcoef(*x)[0,1],3),'sd of ump K-BB/runs',round(x[0].std(),4))
f=sorted(glob.glob('poc/value-discovery/data/savant_pitch/raw/*.parquet'))[5]
s=pd.read_parquet(f,columns=['sv_id','umpire','fielder_2','game_pk','pitch_number','bat_speed','arm_angle'])
print(s.head(4).to_string());print(s.notna().mean().round(2).to_dict())
