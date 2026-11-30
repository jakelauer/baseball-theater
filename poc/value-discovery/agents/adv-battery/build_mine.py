"""Independent rebuild (adv-battery). Reads Retrosheet directly; does not use battery-running's tables or code.
Per season writes scratch/mine_<y>.parquet : regular-season rows (file order) with the columns I need,
plus pa_id (PA start = first row after a pa==1 row or a new half-inning)."""
import sys, zipfile, numpy as np, pandas as pd
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/retrosheet"
COLS = ["gid","inning","top_bot","batteam","pitteam","batter","pitcher","lp","bathand","pithand","nump","pa","k","walk","hbp","iw",
        "single","double","triple","hr","wp","pb","sb2","cs2","pko1","outs_pre","br1_pre","br2_pre","br3_pre","f2","date","gametype",
        "bip","sh","bunt","score_v","score_h","ground"]
for y in [int(a) for a in sys.argv[1:]]:
    with zipfile.ZipFile(f"{W}/{y}plays.zip") as z:
        d = pd.read_csv(z.open(z.namelist()[0]), usecols=COLS, low_memory=False, encoding="latin-1")
    d = d[d.gametype == "regular"].drop(columns="gametype").reset_index(drop=True)
    hi = (d.gid + d.inning.astype(str) + d.top_bot.astype(str)).values
    pa = d.pa.fillna(0).astype(int).values
    start = np.r_[True, hi[1:] != hi[:-1]] | np.r_[True, pa[:-1] == 1]
    d["pa_id"] = np.cumsum(start); d["pa_start"] = start
    d["season"] = y
    for c in ["nump","pa","k","walk","hbp","iw","single","double","triple","hr","wp","pb","sb2","cs2","pko1","outs_pre","bip","sh","bunt","ground","lp"]:
        d[c] = d[c].fillna(0).astype(np.int16)
    d["r1"] = d.br1_pre.notna(); d["r2"] = d.br2_pre.notna(); d["r3"] = d.br3_pre.notna()
    d["odd"] = (d.date.astype(np.int64) % 2).astype(np.int8)
    d.drop(columns=["br2_pre","br3_pre"]).to_parquet(f"poc/value-discovery/agents/adv-battery/scratch/mine_{y}.parquet", index=False)
    print(y, len(d), flush=True)
