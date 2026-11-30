"""Id -> name table from the Chadwick register (read-only data); written to scratch/ (not committed)."""
import glob, pandas as pd
W = "/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/"
r = pd.concat([pd.read_csv(f, usecols=["key_retro", "name_first", "name_last"], low_memory=False) for f in glob.glob(W + "register/people-*.csv")]).dropna(subset=["key_retro"])
r.to_csv("poc/value-discovery/agents/known-stories/scratch/names.csv", index=False)
