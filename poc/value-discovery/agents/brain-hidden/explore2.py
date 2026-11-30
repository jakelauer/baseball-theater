"""Second probe: plate-umpire zone reliability and runner-on-first DP breaking.
Run from worktree root: python3 -I poc/value-discovery/agents/brain-hidden/explore2.py
Retrosheet 2016-2019, odd/even split by seeded hash of gid. No fitting.
"""
import zipfile, zlib
import numpy as np, pandas as pd
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/retrosheet"
COLS = ["gid", "batter", "pa", "k", "walk", "iw", "ground", "bip", "gdp", "outs_pre", "br1_pre", "br2_pre", "event", "umphome", "gametype", "pitches"]
def load(y):
    with zipfile.ZipFile(f"{W}/{y}plays.zip") as z, z.open(f"{y}plays.csv") as f:
        d = pd.read_csv(f, usecols=COLS, dtype=str, low_memory=False)
    d = d[d.gametype == "regular"].copy()
    for c in ["pa", "k", "walk", "iw", "ground", "bip", "gdp", "outs_pre"]:
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0)
    return d
d = pd.concat([load(y) for y in (2016, 2017, 2018, 2019)], ignore_index=True)
d["h"] = d.gid.map(lambda s: zlib.crc32(s.encode()) & 1)
def splitr(df, key, num, den, mind):
    a = df.groupby([key, "h"])[[num, den]].sum().unstack("h").fillna(0)
    a = a[(a[(den, 0)] >= mind) & (a[(den, 1)] >= mind)]
    return len(a), np.corrcoef(a[(num, 0)] / a[(den, 0)], a[(num, 1)] / a[(den, 1)])[0, 1]
pa = d[d.pa == 1].copy(); pa["one"] = 1
pa["ubb"] = pa.walk - pa.iw
pa["called"] = pa.pitches.fillna("").str.count("C")
print("[U] plate umpire, split-half r (>=1500 PA each half):")
for c in ["k", "ubb", "called"]:
    print("   ", c, "n=%d r=%.2f" % splitr(pa, "umphome", c, "one", 1500))
# runner on first, 2nd open, <2 out, ground ball: DP rate by runner on first
g = pa[(pa.ground == 1) & (pa.bip == 1) & pa.br1_pre.notna() & pa.br2_pre.isna() & (pa.outs_pre < 2)].copy()
g["dp"] = g.event.fillna("").str.contains("DP").astype(int)
print("[D] GB w/ runner on 1st, 2nd open, <2 out: DP rate %.3f n=%d" % (g.dp.mean(), len(g)))
print("    by runner (>=20 each half): n=%d r=%.2f" % splitr(g, "br1_pre", "dp", "one", 20))
print("    by batter (>=20 each half): n=%d r=%.2f" % splitr(g, "batter", "dp", "one", 20))
