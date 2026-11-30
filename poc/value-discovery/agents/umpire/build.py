"""Step 1: build per-PA table (regular season) with umpire, pitch-string-derived taken-pitch counts, and RE-based run value.
Run from worktree root: python3 poc/value-discovery/agents/umpire/build.py
Taken pitches = balls B and called strikes C only (pitchouts P, intentional I, automatic V excluded)."""
import pandas as pd, numpy as np, zipfile, io, re
W='/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data'
OUT='poc/value-discovery/agents/umpire/scratch'
cols=['gid','date','site','batteam','pitteam','top_bot','batter','pitcher','pitches','pa','k','walk','iw','hbp','runs','umphome','gametype','event']
CLEAN=re.compile(r'[^BCSFXKLMOQRTYHIPV]')   # drop markers (*,>,+,.), digits, N, U
def pitchfeat(s):
    """walk the sequence tracking count; return list of (balls,strikes,is_C) for taken pitches B/C, and count of taken."""
    b=st=0; rows=[]; mask=1   # mask bit (b*3+st) = count visited (before a pitch); bit 0 = 0-0
    for ch in s:
        if b>3 or st>2: break
        mask|=1<<(b*3+st)
        if ch=='B': rows.append((b,st,0)); b+=1
        elif ch=='C': rows.append((b,st,1)); st+=1
        elif ch in 'SKMQ': st+=1
        elif ch in 'FLORT':
            if st<2: st+=1
        elif ch in 'IPV': b+=1
        # X,Y,H end PA
    return rows,mask
allpa=[];allpitch=[]
for yr in range(1998,2026):
    d=pd.read_csv(f'{W}/retrosheet/{yr}plays.zip',usecols=cols,dtype={'pitches':str})
    d=d[d.gametype=='regular'].reset_index(drop=True)
    e=pd.read_parquet(f'{W}/events/{yr}.parquet',columns=['gid','pa','dre','re_pre'])
    assert len(e)==len(d) and (e.gid.values==d.gid.values).all() and (e.pa.values==d.pa.values).all(), yr
    d['dre']=e.dre.values
    d=d[d.pa==1].reset_index(drop=True)
    d['season']=yr
    d['pitches']=d.pitches.fillna('').map(lambda s: CLEAN.sub('',s))
    d['hasseq']=d.pitches.str.len()>0
    pi=[]; masks=np.zeros(len(d),dtype=np.int32)
    for i,s in enumerate(d.pitches.values):
        rws,masks[i]=pitchfeat(s)
        for (b,st,c) in rws: pi.append((i,b,st,c))
    d['cmask']=masks
    pi=np.array(pi,dtype=np.int32).reshape(-1,4)
    pp=pd.DataFrame(pi,columns=['pa_idx','b','s','c']);    pp['pa_global']=(pp.pa_idx+sum(len(x) for x in allpa)).astype('int32')
    for c in ['b','s','c']: pp[c]=pp[c].astype('int8')
    allpitch.append(pp.drop(columns=['pa_idx']))
    d['ntaken']=np.bincount(pp.pa_idx,minlength=len(d)); d['ncalled']=np.bincount(pp.pa_idx,weights=pp.c,minlength=len(d))
    allpa.append(d.drop(columns=['gametype','pa','event','pitches']))
    print(yr,len(d),len(pp),flush=True)
pa=pd.concat(allpa,ignore_index=True); pit=pd.concat(allpitch,ignore_index=True)
pa.to_parquet(f'{OUT}/pa.parquet'); pit.to_parquet(f'{OUT}/pitch.parquet')
print(pa.shape,pit.shape)
