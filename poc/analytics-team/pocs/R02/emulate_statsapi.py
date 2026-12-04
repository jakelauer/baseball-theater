"""Rebuild a DEVELOPMENT season (2023 or 2024 Savant) in the 2026 Stats API extract's format, so R02's development and
its judge run through one code path (r02.load_extract) and the judge can be dry-run without opening 2026.

Reuse: the approach and column mapping follow poc/analytics-team/pocs/C04/emulate_statsapi.py, cut down to the columns
R02 reads, and poc/analytics/lib/fetch_statsapi_season.py (the 2026 extract's writer) is the format it copies:
  - one row per pitch event, `at_bat` 0-based, `pitch_n` 1-based within the plate appearance, `top` a bool;
  - `rbi` is a plate-appearance field repeated on every pitch row. Savant has no RBI, so the stand-in is the runs the
    batting team scored during the plate appearance (real RBI misses runs on errors, wild pitches and the like; the
    development read `lead_sensitivity` in develop.py measures what that difference does);
  - `pitcher` is the plate appearance's pitcher (the extract takes matchup.pitcher once per play), so a mid-PA pitching
    change hands the whole PA to the new pitcher, as it will in 2026;
  - Savant's automatic balls and strikes stay as rows with no speed. Whether the 2026 extract carries them as pitch
    rows is unknown; R02 counts only rows with a speed, so either way gives the same counts. The tracking-outage guard
    counts untracked pitch rows. If the extract left them out, outage games would be kept. In 2024 that adds one long
    sit and leaves the primary at −0.570.
Run from the worktree root: python3 poc/analytics-team/pocs/R02/emulate_statsapi.py 2024
Writes poc/analytics-team/pocs/R02/scratch/statsapi_emul_<season>/all.parquet (git-ignored).
"""
import os, sys
import numpy as np, pandas as pd

SEASON = int(sys.argv[1])
assert SEASON in (2023, 2024), "development seasons only"
SAV = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
cols = ["game_type", "game_pk", "at_bat_number", "pitch_number", "pitcher", "pitch_type", "release_speed", "inning",
        "inning_topbot", "bat_score", "post_bat_score"]
s = pd.read_parquet(f"{SAV}{SEASON}.parquet", columns=cols)
s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
pa = ["game_pk", "at_bat_number"]
g = s.groupby(pa)
rbi = (g.post_bat_score.transform("last") - g.bat_score.transform("first")).clip(lower=0)
out = pd.DataFrame({
    "game_pk": s.game_pk.astype("int64"), "at_bat": (s.at_bat_number - 1).astype("int32"),
    "inning": s.inning.astype("int16"), "top": s.inning_topbot == "Top",
    "pitcher": g.pitcher.transform("last").astype("int64"), "pitch_n": s.pitch_number.astype("int16"),
    "pitch_type": s.pitch_type, "speed": s.release_speed.astype("float64"), "rbi": rbi.astype("float64")})
d = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scratch", f"statsapi_emul_{SEASON}")
os.makedirs(d, exist_ok=True)
out.to_parquet(os.path.join(d, "all.parquet"))
print("wrote", len(out), "pitch rows,", out.game_pk.nunique(), "games,",
      int((s.pitcher.values != out.pitcher.values).sum()), "rows re-attributed to the PA's last pitcher, to", d)
