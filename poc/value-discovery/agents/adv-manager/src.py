import re,time,html,urllib.request,urllib.robotparser,urllib.parse,json,numpy as np,pandas as pd
s=pd.read_csv("../breakouts/results/sources.csv")
s=s[s.quote.notna()&(s.quote.str.len()>20)&(s.solidity!="weak-snippet")]
rng=np.random.default_rng(11); u=s.drop_duplicates("url"); pick=u.iloc[rng.permutation(len(u))[:14]]
UA="BaseballTheater (+https://baseball.theater/about)"; last={}; rp={}
def norm(t): 
    t=html.unescape(re.sub(r"<[^>]+>"," ",t)); t=t.replace("’","'").replace("‘","'").replace("“",'"').replace("”",'"').replace("—","-").replace("–","-")
    return re.sub(r"\s+"," ",t).lower()
out=[]
for _,r in pick.iterrows():
    h=urllib.parse.urlparse(r.url); host=h.netloc
    if "fangraphs" in host: continue
    try:
        if host not in rp:
            p=urllib.robotparser.RobotFileParser(); p.set_url(f"{h.scheme}://{host}/robots.txt")
            time.sleep(3.6)
            try: p.read()
            except Exception: pass
            rp[host]=p
        ok=rp[host].can_fetch(UA,r.url)
    except Exception: ok=True
    if not ok: out.append(dict(url=r.url,res="robots-disallowed")); continue
    w=3.6-(time.time()-last.get(host,0)); 
    if w>0: time.sleep(w)
    last[host]=time.time()
    try:
        raw=urllib.request.urlopen(urllib.request.Request(r.url,headers={"User-Agent":UA}),timeout=30).read().decode("utf8","ignore"); st=200
    except Exception as e: out.append(dict(url=r.url,res="fetch-fail:"+str(e)[:60],player=r.player)); continue
    t=norm(raw); q=norm(r.quote)
    d=r.article_date; dy=str(d)[:4] if isinstance(d,str) else ""
    out.append(dict(url=r.url,player=r.player,solidity=r.solidity,quote_found=q in t, quote_frag=q[:40] in t,date_in_page=(dy in raw), claim=r.claim[:90],quote=r.quote[:90],art_date=d))
    print(out[-1],flush=True)
pd.DataFrame(out).to_csv("scratch/src_check.csv",index=False)
