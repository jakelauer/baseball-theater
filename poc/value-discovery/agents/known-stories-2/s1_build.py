"""Build per-game war_seq credit for 2008 (and 2025) using the known-stories lib; save to scratch."""
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "known-stories"))
from lib import *
import pandas as _pd
_orig = _pd.read_parquet
def _rp(path, *a, **k):
    if "credit" in str(path) and "def_means" not in str(path):
        k["filters"] = [("season", "in", [2008, 2025])]
    return _orig(path, *a, **k)
assemble.pd.read_parquet = _rp
b = Baselines()
for yrs in ([2008], [2025]):
    df, f = per_game(b, yrs)
    print(yrs, "check max/mean abs diff", check(df, f, yrs), len(df), flush=True)
    df = df.merge(b.g[["gid", "date", "number"]], on="gid", how="left")
    df.to_parquet(pathlib.Path(__file__).parent / "scratch" / f"pergame_{yrs[0]}.parquet")
    f.to_parquet(pathlib.Path(__file__).parent / "scratch" / f"build_{yrs[0]}.parquet")
