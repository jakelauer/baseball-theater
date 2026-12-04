# Merge and shortlist assignment (the lead's synthesis)

Read `poc/analytics-team/COMMON.md`, `poc/analytics/SUMMARY.md` and the four card decks `poc/analytics-team/merge/cards-{a,b,c,d}.md`. Together they hold one row per idea for all 393 ideas from 14 lenses. Open a source idea file (`poc/analytics-team/ideation/<lens>.md`) only for the specific ideas you are considering for the shortlist. They are too large to read whole.

## Write two files

### 1. `poc/analytics-team/IDEAS.md`: the whole idea space, clustered

- Group the 393 ideas into about 20–35 **themes**. A theme cuts across lenses: for example, "in-game state change detection" may hold ideas from signals, body, physics and narrative.
- For each theme:
  - a 2–3 sentence description;
  - the member IDs, with the best-scoring member first;
  - near-duplicates merged under one line;
  - what the first pass or the value-discovery study already showed about it.
- A section **Meta: the discovery machine** collects the ideas about how the system keeps inventing.
- A section **Parked** lists ideas set aside for data we don't have, or as untestable, with the reason.
- Every one of the 393 IDs appears exactly once, in a theme or in Parked. Check this with a script, and say in the file that you did.

### 2. `poc/analytics-team/SHORTLIST.md`: 24 candidates for adversarial screening

Pick 24. Optimise for the owner's goal: genuinely new measures that explain real outcomes better than any alternative, and that serve both the evergreen machine and fans in the moment.

- **Spread:**
  - at least 10 themes represented;
  - at least 4 ideas that can become in-game callouts;
  - at least 3 "huh, nobody does that" ideas;
  - at least 2 from the weird lens;
  - at least 2 meta ideas that are themselves runnable measures or generators.
- **Merging:** where several cards are near-duplicates, merge them into one candidate and keep the sharpest version.
- **Judging constraint:** 2026 is the locked judge, but the 2026 data only has these columns:
  - per pitch, from `statsapi_1_2026`: game_pk, game_date, venue, at_bat, inning, top, batter, pitcher, stand, p_throws, event, rbi, on1, on2, on3, outs_end, ump, pitch_n, last, balls, strikes, pitch_type, call, desc, in_play, speed, px, pz, sz_top, sz_bot, ivb, hb, spin, ext, zone, ls, la, dist, traj, review;
  - `unified_2026` adds xwoba, bat_speed, swing_len, hc_x, hc_y, dre, woba and the age columns.

  So for each candidate, say whether it can be judged on 2026 with those columns. If it can't (it needs release point, acceleration terms or other Statcast-only columns), give its fallback judge: develop on 2023 and 2024 Statcast and judge on 2025, pre-registered. For Retrosheet-only ideas, develop on 1998–2019 and judge on 2021–2025, or 2026 where its columns exist.
- **Freshness:** exclude, or clearly mark, anything that is a near-copy of a hypothesis the first pass already judged on 2026 (T9, T10, T12 and the others listed in SUMMARY.md and LEDGER.md).

For each candidate, write:

```
## C<nn>: <name>   (from: <IDs merged>)
- **Claim:** the one sentence that would be true if this works.
- **Metric:** exact definition, files and columns.
- **Best alternative to beat:** named, with how we'd compute it.
- **Primary test:** outcome, split, pass mark, and how many variants are allowed.
- **Judge:** 2026, or the fallback, and why.
- **Callout:** example sentence, or "not a callout".
- **Risks the adversary should hit hardest:** 2–4 bullets.
```

End `SHORTLIST.md` with **Why these 24** (a short paragraph) and **Strong ideas left out and why** (5–10 lines).

Final reply: both paths, the theme count, and the 24 candidate names, one line each.
