# Build and pre-register assignment (one surviving candidate per builder)

Read, in order:

1. `poc/analytics-team/COMMON.md`
2. `poc/analytics-team/screen/NOTES.md`, every line. Each one is a trap that killed a candidate.
3. Your candidate's section in `poc/analytics-team/SHORTLIST.md`.
4. Its screen, `poc/analytics-team/screen/<ID>.md`, especially "If built: required changes to the spec". Those changes are binding.

The adversary's probe script in `screen/scratch/<ID>/` is a starting point you may read and reuse.

## Your job

Build the candidate properly on **development seasons only**, then **freeze it** for the judge. You never open the judge season. The judge season is set per candidate in your prompt.

1. **Code.** Put it in `poc/analytics-team/pocs/<ID>/`. Use plain scripts, seeded, and run them from the worktree root. Reuse `poc/analytics/lib/` (harness, baseline, pitches) wherever it fits. Write one function per calculation, and note each reuse.
2. **Develop.** Run on the development seasons. Report the result honestly, with intervals, sample sizes and every variant tried.
   - Add the controls and placebos the screen requires.
   - Add the NOTES.md traps that apply to you: night or teammate controls, adaptivity controls, pull selection, mid-plate height for called pitches, and the two-class norm rule.
3. **Freeze.** Write `poc/analytics-team/pocs/<ID>/PREREG.md`. Its content is the contract:
   - **Claim:** one sentence.
   - **Metric:** the exact definition, with the script and function that compute it. The judge runs this code unchanged.
   - **Data for the judge:** files, columns and season. State how each needed column exists in the judge data, and what happens if it doesn't. Read the 2026 limits in NOTES.md: no spray, xwOBA, dre or bat tracking; pitch events only; mid-plate locations; zone changes.
   - **Primary test:** the outcome, the estimator, how intervals are built, and the pass mark. Give the pass mark as a number with direction, plus "interval excludes zero".
   - **Power:** the chance of passing if the true effect equals your development estimate, from simulation or analysis.
   - **Secondary reads**, labelled as such. At most 3.
   - **Placebos and negative controls**, with the result each must show.
   - **Variants tried in development**, with the count.
   - **What each outcome would mean**, including the honest "Describe" outcome: true, but not a forecast.
   - **Judge command:** the exact shell command that runs the frozen test on the judge season and prints PASS or FAIL with the numbers.
4. **Dry-run the judge command** on a development season, with the season as an argument, to prove it runs end to end. Never on the judge season.
5. **Result.** Write `poc/analytics-team/pocs/<ID>/DEV-RESULT.md`. Include the development findings in plain language, tables, threats, and the callout sentence, if any.

## Limits

- 1 core, at most 2 GB of memory, no single run over 15 minutes.
- Don't open the judge season, and don't run git commands that change state.
- The lead commits PREREG.md before anyone judges.

Final reply (under 200 words):

- the paths;
- the development headline numbers;
- the pass mark and power;
- anything the lead must decide.
