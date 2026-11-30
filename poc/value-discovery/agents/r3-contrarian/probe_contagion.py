"""Probe: error contagion. Does a pitcher do worse on the next plate appearance after
his fielders' error put a man on, than after a clean single put a man on in the same
base-out state? Retrosheet events 2010-2019 (pre-held-out years only). Exploratory."""
import pandas as pd, numpy as np
W="/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/events"
cols=["gid","inning","top_bot","pitcher","pa","s_pre","s_post","dre","roe","single","walk","hbp"]
out=[]
for y in range(2010,2020):
    d=pd.read_parquet(f"{W}/{y}.parquet",columns=cols)
    d=d[d.pa==1].copy()
    key=d.gid.astype(str)+d.inning.astype(str)+d.top_bot.astype(str)
    prev_roe=d.roe.shift(1); prev_1b=d.single.shift(1); prev_p=d.pitcher.shift(1); prev_key=key.shift(1)
    prev_s=d.s_post.shift(1)
    m=(prev_key==key)&(prev_p==d.pitcher)
    d["grp"]=np.where(m&(prev_roe==1),"after_error",np.where(m&(prev_1b==1),"after_single",None))
    out.append(d[d.grp.notna()][["s_pre","dre","grp"]].assign(y=y))
d=pd.concat(out)
g=d.groupby(["s_pre","grp"]).dre.agg(["mean","size"]).unstack().dropna()
w=g["size"]["after_error"]
diff=((g["mean"]["after_error"]-g["mean"]["after_single"])*w).sum()/w.sum()
print(d.grp.value_counts().to_dict())
rng=np.random.default_rng(11); bs=[]
for b in range(200):
    s=d.sample(frac=1,replace=True,random_state=int(rng.integers(1e9)))
    gg=s.groupby(["s_pre","grp"]).dre.agg(["mean","size"]).unstack().dropna(); ww=gg["size"]["after_error"]
    bs.append(((gg["mean"]["after_error"]-gg["mean"]["after_single"])*ww).sum()/ww.sum())
print("next-PA run value, after error minus after single, same state: %.4f runs (95%% %.4f, %.4f)"%(diff,*np.percentile(bs,[2.5,97.5])))
