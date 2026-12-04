"""R01 build adversary: make C04's emulated 2024 Stats API extract behave like the real fetcher on one point it
does not copy. lib/fetch_statsapi_season.py takes pitcher, batter and batSide from each play's `matchup`, so every
pitch of a plate appearance carries the PA's final pitcher and batter; Savant (and C04's emulator) credit each
pitch to the pitcher who threw it. This rewrites those three columns per (game_pk, at_bat) from its last row.

  python3 poc/analytics-team/verify/R01/emulate_matchup.py
Reads  pocs/C04/scratch/statsapi_emul_2024/all.parquet (development season 2024 only)
Writes verify/R01/scratch/statsapi_matchup_2024/all.parquet (git-ignored scratch)
"""
import os
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
src = os.path.join(HERE, "..", "..", "pocs", "C04", "scratch", "statsapi_emul_2024", "all.parquet")
s = pd.read_parquet(src)
last = s.sort_values(["game_pk", "at_bat", "pitch_n"]).drop_duplicates(["game_pk", "at_bat"], keep="last")
s = s.drop(columns=["pitcher", "batter", "stand"]).merge(last[["game_pk", "at_bat", "pitcher", "batter", "stand"]],
                                                          on=["game_pk", "at_bat"], how="left")
out = os.path.join(HERE, "scratch", "statsapi_matchup_2024"); os.makedirs(out, exist_ok=True)
s.to_parquet(os.path.join(out, "all.parquet"))
print("wrote", len(s), "rows to", out)
