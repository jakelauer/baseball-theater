# Ideation assignment (one lens per agent)

Read `poc/analytics-team/COMMON.md` first. Then read, and only skim where noted:
- `poc/analytics/SUMMARY.md` (whole)
- `poc/analytics/proposals/README.md` (whole)
- `poc/analytics/LEDGER.md` (skim: the ideas already logged)
- `/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/IDEAS.md` (skim: what that study tried)

You may read the data files' schemas and a few sample rows from 2025 or earlier, to make sure each idea can be computed. Read pyarrow schemas, or `pd.read_parquet(columns=..., filters=...)` on a small slice. Don't open 2026. Don't run heavy jobs.

## Your job

Think from your LENS (given in your prompt) as hard and as strangely as you can. Produce **at least 20 distinct, testable ideas** for new ways to calculate, combine or analyse baseball data. Each idea should reveal something about players (or pitchers, catchers, fielders, runners, umpires or managers) that existing public numbers don't. Aim for range:

- at least 5 ideas that would make a sabermetrician say "huh, nobody does that";
- at least 3 ideas that could become a live, in-game callout a fan would enjoy, and true;
- at least 2 ideas that are meta: ways for the machine to keep inventing measures every season.

Bad ideas are fine as long as they're testable and new. Don't self-censor for feasibility in the first draft. Then mark feasibility honestly.

## Output

Write `poc/analytics-team/ideation/<lens-slug>.md`. One `##` section per idea, in exactly this shape:

```
## <LENS-CODE>-<nn>: <short name>
- **Idea:** one or two plain sentences.
- **Why it might be true:** the mechanism.
- **Compute:** exact recipe from named files and columns (e.g. $PITCH release_pos_x, release_pos_z by pitcher and inning).
- **Beats what:** the strongest existing public measure for the same job, named.
- **Test:** what outcome it should explain or predict, on what split (develop on 2025 and earlier; 2026 is the judge), and the pass mark.
- **Kill if:** what result would prove it wrong.
- **Novelty (1–5):** and why; say if something similar exists [read:]/[memory].
- **Feasibility (1–5):** with this data on this machine.
- **Callout?:** yes/no, and an example sentence a fan would hear if yes.
```

End with `## My top 5`: the five you would build first, and one sentence each on why.

Your final chat reply: the file path and the number of ideas, nothing else.
