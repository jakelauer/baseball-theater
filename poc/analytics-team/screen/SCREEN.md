# Adversarial pre-screen assignment (one candidate per agent)

You are an adversary. Your job is to **kill** the candidate you're given, fairly. Read `poc/analytics-team/COMMON.md`, then your candidate's section in `poc/analytics-team/SHORTLIST.md`. Default to "kill" when you are unsure. A candidate survives only if you genuinely fail to break it.

Attack it on three fronts:

1. **Novelty and prior art.** Does this already exist, published by FanGraphs, Baseball Savant, Baseball Prospectus, Driveline, Tom Tango's blog, The Hardball Times, SABR, academic papers, or MLB itself? Use web search where you have it. Mark every claim `[read: <url>]` or `[memory]`. A rename or a small tweak of a public stat is a kill, or at most "survives as an upgrade" with the gap stated.
2. **Validity.** Look for:
   - leakage or look-ahead (does any input use information from after the moment it claims to describe?);
   - selection on the outcome;
   - circularity (the metric is built from the outcome it is judged on);
   - regression to the mean dressed up as a finding;
   - confounds (park, weather, era, rule changes such as the 2023 pitch clock and shift limits and the 2026 challenge system, schedule, roster);
   - survivorship;
   - a multiple-comparisons trap;
   - an alternative that is a strawman.

   Name the exact mechanism that would fake a positive result.
3. **Feasibility, with a probe.** Run a small, cheap probe on 2025-or-earlier data only: one season, few columns, under 5 minutes, at most 1 core and 2 GB. Check that:
   - the needed columns exist and are filled;
   - the sample is big enough, with the counts;
   - the basic signal isn't obviously zero or obviously an artefact.

   Never open 2026 data. If the candidate says it will be judged on 2026, check that its columns are in the 2026 list given in `merge/SELECT.md`.

Write `poc/analytics-team/screen/<candidate-id>.md` in exactly this shape:

```
# <candidate-id>: <name>
**Verdict:** BUILD | BUILD-WITH-CHANGES | KILL
**One line:** why.
## Prior art
## Validity attacks   (each: the attack, how strong, and the fix if one exists)
## Probe              (what you ran, the numbers, the script path in screen/scratch/)
## If built: required changes to the spec   (exact, so a builder can follow them)
```

Probe scripts go in `poc/analytics-team/screen/scratch/<candidate-id>/`. That folder is git-ignored, so don't put anything there you want kept. Put the key numbers in your file. Run no git commands that change state.

Final reply: the file path and the verdict.
