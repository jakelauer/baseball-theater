"""R02 attack A1 (dev seasons only): does the judge path derive the sit correctly from extract-format columns?
1. Independent sit: order each game's half innings by first at_bat; the sit for a pitcher-inning is the half that comes
   immediately before his half in game order (no inning arithmetic). Compare with r02's sit_half/lookup_sit.
2. Independent count: thrown pitches per half straight from raw Savant (release_speed notna), not via the emulation.
3. No-pitch plate appearances: Savant has no row for them (automatic IBB, pickoff ending an inning before a pitch); the
   Stats API extract carries a pitch_n=0 row. Count at_bat_number gaps per game.
4. Join cardinality: pitcher-innings unique on KEY; F rows == fastball thrown rows.
Run from the worktree root: python3 poc/analytics-team/verify/R02/attack/a1_sit_checks.py 2024"""
import sys, os
sys.path.insert(0, "poc/analytics-team/pocs/R02")
import numpy as np, pandas as pd
import r02 as R

yr = int(sys.argv[1]); assert yr in (2023, 2024)
SAV = "/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/"
d, _ = R.speed_quality(R.load_extract(R.extract_dir(yr)))
S = R.build(d)
P, t, ap = S["pin"], S["t"], S["all_pin"]

# 1. independent sit by game order
h = d.groupby(["game_pk", "inning", "top"]).at_bat.min().rename("ab0").reset_index().sort_values(["game_pk", "ab0"])
h["order"] = h.groupby("game_pk").cumcount()
cnt = t.groupby(["game_pk", "inning", "top"]).size().rename("n").reset_index()
h = h.merge(cnt, on=["game_pk", "inning", "top"], how="left")
h["prev_n"] = h.groupby("game_pk").n.shift(1)
h["prev_top"] = h.groupby("game_pk").top.shift(1)
q = P.merge(h[["game_pk", "inning", "top", "prev_n", "prev_top"]], on=["game_pk", "inning", "top"], how="left")
print(yr, "pitcher-innings", len(q), "| independent sit == r02 sit:", int((q.prev_n == q.sit).sum()),
      "| mismatch:", int(((q.prev_n != q.sit) & q.sit.notna()).sum()), "| previous half same side (should be 0):", int((q.prev_top == q.top).sum()))
# halves alternate?
alt = (h.groupby("game_pk").top.diff().abs() != 1) & h.groupby("game_pk").cumcount().gt(0)
print("  halves not alternating top/bottom in game order:", int(alt.sum()))

# 2. independent count from raw Savant
s = pd.read_parquet(f"{SAV}{yr}.parquet", columns=["game_type", "game_pk", "inning", "inning_topbot", "release_speed", "at_bat_number", "pitch_number", "description"])
s = s[s.game_type == "R"]
s["top"] = (s.inning_topbot == "Top").astype("int8")
raw = s[s.release_speed.notna()].groupby(["game_pk", "inning", "top"]).size().rename("raw").reset_index()
c = R.half_sits(t).merge(raw, on=["game_pk", "inning", "top"], how="left")
print("  halves", len(c), "| r02 sit == raw Savant tracked pitches:", int((c.sit == c.raw).sum()))
print("  untracked pitch rows by description (these are not counted):")
print("   ", s[s.release_speed.isna()].description.value_counts().head(6).to_dict())

# 3. at_bat_number gaps (PAs with no pitch row in Savant)
s = s.sort_values(["game_pk", "at_bat_number"])
ab = s.drop_duplicates(["game_pk", "at_bat_number"])
gap = ab.groupby("game_pk").at_bat_number.diff().fillna(1) - 1
mx = ab.groupby("game_pk").at_bat_number.agg(["min", "max", "count"])
print("  at_bat_number gaps (missing PAs, e.g. automatic IBB):", int(gap.sum()), "| games whose numbering starts above 1:", int((mx["min"] > 1).sum()))
# 4. cardinality
print("  all_pin unique on KEY:", not ap.duplicated(R.KEY).any(), "| pin unique:", not P.duplicated(R.KEY).any(),
      "| F rows", len(S["F"]), "== fastball thrown rows", int(t.pitch_type.isin(R.FB).sum()))
# how often does the PA that opens his half have a pitch_n=0 row? (only in 2026; emulation lacks them) -> see a2
# pitcher in two halves of same inning? (KEY includes top)
print("  pitcher appearing in both halves of an inning:", int(ap.groupby(["game_pk", "pitcher", "inning"]).top.nunique().gt(1).sum()))
