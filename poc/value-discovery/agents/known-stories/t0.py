import time; t=time.time()
from lib import *
b = Baselines(); print("baselines", time.time()-t, flush=True)
yrs = list(range(2015, 2026))
df, f = per_game(b, yrs); print("pergame", time.time()-t, len(df))
print("check max/mean abs diff", check(df, f, yrs))
df = df.merge(b.g[["gid","date","number"]], on="gid", how="left")
df.to_parquet(SCR/"pergame_2015_2025.parquet")
f.to_parquet(SCR/"build_full.parquet")
