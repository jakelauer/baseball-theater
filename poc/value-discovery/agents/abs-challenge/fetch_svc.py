"""Fetch Savant's ABS drawer service for every team (catching-team view): each file lists every challenge
made by that team's defence, every challenge by opposing batters against it, and every wrong call left unchallenged.
Usage: python3 fetch_svc.py <year> <level mlb|aaa> <gameType regular|spring|playoff>"""
import sys, json
from fetch import get
from parse_pages import blobs
year, level, gt = sys.argv[1], sys.argv[2], sys.argv[3]
tag = f"{year}_{level}_{gt}"
for ct in ["catching-team", "batter", "catcher", "pitcher"]:
    p, s = get(f"https://baseballsavant.mlb.com/leaderboard/abs-challenges?challengeType={ct}&level={level}&gameType={gt}&year={year}", f"lb_{ct}_{tag}.html")
    print(ct, s, flush=True)
ids = [r["id"] for r in blobs(f"lb_catching-team_{tag}.html")["absData"]]
print(len(ids), ids, flush=True)
for i in ids:
    p, s = get(f"https://baseballsavant.mlb.com/leaderboard/services/abs/{i}?challengeType=catching-team&level={level}&gameType={gt}&year={year}&groupBy=", f"svc_catching-team_{tag}_{i}.json")
    print(i, s, p.stat().st_size if p else "", flush=True)
