# C04 blind rebuild (verify section A)

Rebuilt from `COMMON.md`, `screen/NOTES.md` and `pocs/C04/PREREG.md` only. I did not open the builder's code (`pocs/C04/*.py`), `frozen/`, `scratch/` or `DEV-RESULT.md`. I opened no 2025 or 2026 file. Data: Statcast `$PITCH/2023.parquet` and `2024.parquet` (regular season, 720,684 and 711,899 pitches). Runs used one core and stayed under 2 GB.

Code: `verify/C04/rebuild/rebuild.py` (primary, spray version, robustness row, P1, P2), `sensitivity.py` and `probe_p1_spray.py` (alternative readings). Outputs: `verify/C04/scratch/rebuild_1000.txt`, `sensitivity_200.txt`, `probe_p1_spray.txt`.

## Verdict

**AGREES** on the primary test, with two placebo sentences to tighten (listed below).

- Test A, no spray, pooled 2023–2024: **−4.62 [−5.91, −3.39]** against the builder's −4.59 [−5.84, −3.54]. The gap is 0.03 points, well inside the builder's interval.
- By season: 2023 **−4.29** (builder −4.29); 2024 **−4.82** (builder −4.81).
- Spray version, pooled: **−5.30 [−6.44, −3.90]** against −5.20 [−6.33, −3.87]. The gap is 0.10 points, inside the interval.
- Bootstrap SD for one season is 0.78 (2023) and 0.96 (2024); PREREG's power section uses 0.865. That is consistent.
- Both placebos are clean under every reading I tried: point estimate within ±2.0 and interval covering 0.

## Numbers (1,000 game draws, `numpy.random.default_rng(4)`)

| Row | Rebuild | Builder |
|---|---|---|
| A no spray 2023 | −4.29 [−6.04, −2.92] | −4.29 |
| A no spray 2024 | −4.82 [−6.69, −3.00] | −4.81 |
| A no spray pooled | −4.62 [−5.91, −3.39] | −4.59 [−5.84, −3.54] |
| A spray 2023 | −5.32 [−7.02, −3.73] | – |
| A spray 2024 | −4.94 [−6.77, −3.00] | – |
| A spray pooled | −5.30 [−6.44, −3.90] | −5.20 [−6.33, −3.87] |
| Robustness: full 15-pitch window, pooled | −4.72 [−6.12, −3.50] | – |
| P1 pre-trend 2023 / 2024 / pooled | −0.62 / +0.75 / −0.02 [−1.16, +1.18] | −0.28 / −0.06 / −0.12 |
| P2 other team 2023 / 2024 / pooled | +0.48 / +0.35 / +0.43 [−0.68, +1.59] | +1.08 / +0.81 / +0.97 [−0.06, +2.00] |

Sample: 9,994 triggers in the pooled no-spray analysis (5,364 home runs), 7,846 in the spray version (4,122 home runs).

Cells rebuilt from the prose rule: **54 no-spray cells (matches PREREG), 113 spray cells (PREREG says 114).**

## Where the prose was ambiguous, and what I chose

1. **The cell lists are frozen files I may not read.** I rebuilt them from the rule. The HR rate is taken over all triggers (home runs plus loud outs, 0–1 outs, 100+ mph, 15–45 degrees) pooled over 2023–2024, before dropping triggers with an empty window. Bins are floor(exit speed / 2) by floor(launch angle / 3). This gives 54 no-spray cells. Computed after dropping empty-window triggers it would give 53, so "before" looks right.
   - Spray: 113 cells, not 114, under both boundary readings (pull at ≤ −15 or < −15). Adding back the 34 opening-day triggers didn't change it. The nearest miss is a cell at 1.99% (3 of 151). The one-cell gap is unexplained. It moves the spray estimate by at most about 0.1.
   - *Fix:* say "home-run rate among all triggers in the cell, before the empty-window drop", and give the bin formula (floor of exit speed / 2, floor of angle / 3).
2. **Park.** Savant has no venue column, so I used `home_team`. Neutral-site games (Seoul, London, Mexico City) are filed under the home team's park.
3. **2023 has no "last season"** in Statcast (2022 is not in `$PITCH`). So the 2023 norm uses earlier 2023 days only. On 2023's opening day there are no earlier days and the norm is undefined: I dropped those 34 triggers. PREREG doesn't say how the builder handled either point.
4. **League shrinkage target** (the league share by count and side). The prose says "earlier days only" but not whether it decays. I used every earlier day of this season plus all of last season, with no decay.
5. **League base-out shift.** I used the same window with no decay. "By count" means balls and strikes without batter side. Shrinkage is n/(n+200), where n is the earlier-day pitches in that count-outs-bases cell.
6. **Bases at the start of the PA.** Savant's runner columns change mid-PA after steals, so I took them from the PA's first pitch. `outs_when_up` is already the start-of-PA value.
7. **Score margin after the trigger play** = `post_fld_score − post_bat_score` on the trigger row.
8. **"Grouped pitch count through the trigger"** includes the trigger pitch.
9. **Pre-trigger window** = his last 15 grouped pitches before his first grouped pitch of the trigger PA.
10. **Cell weights.** Home runs get weight 1. A loud out gets (HR in cell) / (loud outs in cell), computed on the analysis sample (non-empty window) and recomputed per draw with game multiplicities. A cell missing an arm gets 0. Dummy references: margin 0, pitch count under 25, first park alphabetically. Group fixed effects, no intercept.
11. **Pooled** = one regression over both seasons: shared park effects, pooled cell weights, no season effect, games resampled across both seasons.
12. **P1 covariates.** The prose says only "home run minus loud out". I used the primary design minus the two pre-trigger terms, weight = cell weight × pre-window pitches, triggers with at least one pre-window pitch. The alternatives run from −0.40 to −0.02 pooled, all clean. None reproduces −0.28 / −0.06 / −0.12 exactly; the nearest (home run plus group effects only) gives −0.47 / −0.13 / −0.22.
13. **P2 covariates and window.** The prose doesn't say which covariates P2 uses. I used the full primary design, which gives +0.43 pooled. The window is the other team's next 15 grouped pitches with a later `at_bat_number`, each pitch against its own pitcher's norm.
   - **With the home-run term and group effects only, P2 gives +0.96 [−0.02, +2.24] pooled, +1.13 (2023), +0.76 (2024). That reproduces the builder's +0.97 / +1.08 / +0.81.** So the builder's P2 is almost certainly unadjusted.
   - This matters because the adjusted reading halves P2. The unadjusted one sits at about half the 2.0 limit, and its upper end is near or just above 2. Either way it is clean on development.
   - *Fix:* PREREG should say, under "Placebos and negative controls", which covariates each placebo uses. For example: "P2 is a cell-weighted difference with pitch-group fixed effects only, weight = cell weight × other-team pitches in the window."
14. **Bootstrap generator.** The prose says "seed 4" but not which generator. I used `numpy.random.default_rng(4)`, so intervals differ from the builder's in the first or second decimal.

## Reading of the result

The primary metric and test can be rebuilt from the prose alone. My rebuild lands within 0.03 points pooled and within 0.01 per season. The spray version lands within 0.10 points despite the one-cell difference. The only real gap between prose and build is the placebo covariate sets (items 12–13). Fix those sentences in PREREG before judging so a reader can reproduce P2. They don't change the primary test or its pass mark.
