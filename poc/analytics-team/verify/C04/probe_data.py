"""C04 attack, step 1: facts about 2024 Savant that the Stats API emulation assumes away. Development season only."""
import os, sys
os.environ["OMP_NUM_THREADS"] = "1"
import numpy as np, pandas as pd
SAV = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
y = int(sys.argv[1]); assert y in (2023, 2024)
s = pd.read_parquet(f"{SAV}{y}.parquet", columns=["game_type", "game_pk", "at_bat_number", "pitch_number", "pitcher", "pitch_type",
                    "description", "events", "launch_speed", "launch_angle", "outs_when_up", "inning", "inning_topbot", "balls", "strikes"])
s = s[s.game_type == "R"].sort_values(["game_pk", "at_bat_number", "pitch_number"]).reset_index(drop=True)
print("rows", len(s), "dup (game,ab,pitch)", int(s.duplicated(["game_pk", "at_bat_number", "pitch_number"]).sum()))
npit = s.groupby(["game_pk", "at_bat_number"]).pitcher.nunique()
print("PAs", len(npit), "PAs with >1 pitcher (mid-PA change):", int((npit > 1).sum()), f"{(npit > 1).mean():.4%}")
print("pitch_type value counts (incl. null):"); print(s.pitch_type.value_counts(dropna=False).to_string())
print("descriptions:", sorted(s.description.dropna().unique()))
ip = s.description == "hit_into_play"
la = s.launch_angle[ip].dropna(); ls = s.launch_speed[ip].dropna()
print("in-play", int(ip.sum()), "ls fill", round(ls.size / ip.sum(), 4), "la integer share", round(float((la == la.round()).mean()), 4),
      "ls 1-decimal share", round(float((ls * 10 == (ls * 10).round()).mean()), 4))
pairs = s[ip].groupby(["launch_speed", "launch_angle"]).size().sort_values(ascending=False)
print("most repeated (ls, la) pairs among in-play (imputation signature):"); print(pairs.head(8).to_string())
print("max ls among the 8 most repeated pairs:", pairs.head(8).index.get_level_values(0).max())
outs_chg = s.groupby(["game_pk", "at_bat_number"]).outs_when_up.nunique()
print("PAs where outs change mid-PA:", f"{(outs_chg > 1).mean():.4%}")
