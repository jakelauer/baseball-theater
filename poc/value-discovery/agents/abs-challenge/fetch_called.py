"""Fetch 2026 regular-season CALLED pitches (ball / blocked ball / called strike) from Savant's public
pitch-level CSV export, one request per game date (dates taken from the ABS dashboard's own list).
Keeps a slim parquet per day; the raw CSV is not kept."""
import io, sys, pathlib, pandas as pd
from fetch import get, RAW
from parse_pages import blobs
KEEP = ["game_date","game_pk","at_bat_number","pitch_number","batter","pitcher","fielder_2","stand","p_throws","description","type","zone",
        "balls","strikes","outs_when_up","inning","inning_topbot","on_1b","on_2b","on_3b","plate_x","plate_z","sz_top","sz_bot",
        "home_team","away_team","bat_score","fld_score","pitch_type","release_speed","delta_run_exp","delta_home_win_exp","events","umpire"]
dates = [r["game_date"][:10] for r in blobs("sav_abs2.html")["absSummaryData"]]
out = RAW.parent / "called2026"; out.mkdir(exist_ok=True)
for d in dates:
    f = out / f"{d}.parquet"
    if f.exists(): continue
    url = ("https://baseballsavant.mlb.com/statcast_search/csv?all=true&hfPR=ball%7Cblocked%5C.%5C.ball%7Ccalled%5C.%5C.strike%7C&hfGT=R%7C&hfSea=2026%7C"
           "&player_type=pitcher&game_date_gt=" + d + "&game_date_lt=" + d + "&type=details")
    p, s = get(url, f"called_{d}.csv")
    if p is None: print("FAILED", d, s, flush=True); continue
    df = pd.read_csv(p, low_memory=False) if p.stat().st_size > 10 else pd.DataFrame(columns=KEEP)
    if len(df) >= 24990: print("WARNING truncated", d, flush=True)
    df[[c for c in KEEP if c in df.columns]].to_parquet(f, compression="zstd"); p.unlink()
    print(d, len(df), sorted(df.description.unique()) if len(df) else "", flush=True)
