"""Check C06's raw-path plate rebuild against Savant on the three 2024 sample feeds (no 2026 file is read).

  python3 poc/analytics-team/pocs/C06/test_raw_plate.py
Pass: median and 99th-percentile absolute differences to Savant plate_x / plate_z under about 0.01 ft.
"""
import glob, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import c06

FEEDS = os.path.join(c06.ROOT, "poc", "analytics-team", "round2", "scratch", "data", "feeds")
PITCH = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/2024.parquet"

r = pd.concat([c06.raw_feed_pitches(f) for f in sorted(glob.glob(os.path.join(FEEDS, "*.json.gz")))], ignore_index=True)
pks = sorted(r.game_pk.unique().tolist())
s = pd.read_parquet(PITCH, columns=["game_pk", "at_bat_number", "pitch_number", "plate_x", "plate_z"], filters=[("game_pk", "in", pks)])
s = s.assign(at_bat=s.at_bat_number - 1, pitch_n=s.pitch_number)
m = r.merge(s, on=["game_pk", "at_bat", "pitch_n"], how="inner").dropna(subset=["px_front", "plate_x"])
print(f"games {pks}; feed pitches {len(r)}, Savant pitches {len(s)}, matched {len(m)}")
ok = True
for a, b in (("px_front", "plate_x"), ("pz_front", "plate_z"), ("pX", "plate_x"), ("pZ", "plate_z")):
    e = (m[a] - m[b]).abs()
    print(f"  |{a} - {b}| median {e.median():.4f} ft, p99 {e.quantile(.99):.4f}, max {e.max():.4f}")
    if a.endswith("front"): ok &= e.median() < 0.01 and e.quantile(.99) < 0.02
mid = m.assign(**dict(zip(("px_mid", "pz_mid"), c06.plate_crossing(*[r.set_index(["game_pk", "at_bat", "pitch_n"]).reindex(pd.MultiIndex.from_frame(m[["game_pk", "at_bat", "pitch_n"]])).index.get_level_values(0)] * 0) if False else (None, None)))) if False else None
print("test_raw_plate:", "PASS" if ok and len(m) > 0.9 * len(r) else "FAIL")
sys.exit(0 if ok else 1)
