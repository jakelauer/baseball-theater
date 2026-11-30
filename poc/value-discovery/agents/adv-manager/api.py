import json,time,urllib.request,pandas as pd
H={"User-Agent":"BaseballTheater (+https://baseball.theater/about)"}
def get(u):
    time.sleep(3.6); return json.load(urllib.request.urlopen(urllib.request.Request(u,headers=H),timeout=30))
rows=[]
for y in [2017,2018,2019,2021,2022,2023,2024,2025]:
    teams=get(f"https://statsapi.mlb.com/api/v1/teams?season={y}&sportId=1")["teams"]
    for t in teams:
        try: d=get(f"https://statsapi.mlb.com/api/v1/teams/{t['id']}/coaches?season={y}")
        except Exception as e: rows.append(dict(season=y,abbr=t["abbreviation"],err=str(e))); continue
        for p in d["roster"]:
            if p["jobId"]=="MNGR": rows.append(dict(season=y,abbr=t["abbreviation"],name=p["person"]["fullName"]))
    pd.DataFrame(rows).to_csv("scratch/api_mgr.csv",index=False)
