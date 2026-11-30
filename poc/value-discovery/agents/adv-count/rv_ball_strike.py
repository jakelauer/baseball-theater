import sys; sys.path.insert(0,'poc/value-discovery/agents/adv-count')
from ledger_check import *
T=pd.read_parquet('poc/value-discovery/agents/adv-count/scratch/taken.parquet')
for y in (2015,2025):
    p=build(y); acc={}
    for s,l in zip(p.pitches.values,p.lw.values):
        for bk in pa_path(s):
            a=acc.setdefault(bk,[0.,0]); a[0]+=l; a[1]+=1
    V={k:a[0]/a[1] for k,a in acc.items()}
    t=T[T.y==y].groupby(['b','k']).n.sum()
    wl=p[p.cls==5].lw.mean(); kl=p[p.cls==7].lw.mean(); num=0;den=0
    for (b,k),n in t.items():
        if b>3 or k>2: continue
        ball= wl if b==3 else V[(b+1,k)]; st= kl if k==2 else V[(b,k+1)]
        num+=n*(ball-st); den+=n
    print(y,'avg value of ball instead of strike (counts where neither ends PA) =',round(num/den,4),'taken/PA',round(t.sum()/len(p),3),'PAs',len(p))
