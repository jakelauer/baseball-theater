# R03 blind rebuild (VERIFY.md section A)

Read only COMMON.md, screen/NOTES.md, pocs/R03/PREREG.md (plus the shared lab `GROUP` map and `prior_cum` in `poc/analytics/lib/`). Builder's code and DEV-RESULT.md never opened. Code: `rebuild/rebuild.py <season>` (1 core, Savant 2023/2024 only; 2025 and 2026 never opened). Run: `taskset -c 0 python3 poc/analytics-team/verify/R03/rebuild/rebuild.py 2023` (or 2024). About 1 minute each.

## Results (2023 / 2024; builder in brackets)

| Quantity | Rebuild | Builder |
|---|---|---|
| Unit count / fill rate | 49,097 / 0.886; 49,594 / 0.885 | fill 0.886 / 0.885 |
| A. Primary, loud minus soft | -6.43 [-8.28, -4.59] / -5.83 [-7.72, -3.93] | -6.37 [-8.21, -4.52] / -5.86 [-7.73, -3.98] |
| B. Placebo (two back) | +1.06 / +1.34 | +1.08 / +1.35 |
| C. Loud minus medium | -4.16 / -4.10 | -3.95 / -4.24 |
| C. Medium minus soft | -2.00 / -1.50 | -2.09 / -1.45 |
| Gate 2, no exit speed minus soft | -0.03 / +0.30 | -0.11 / +0.14 |

Largest gap 0.21 points (loud minus medium 2023, gate 2 2024 0.16). Every verdict condition (gates, A, B, C) comes out the same way in both seasons: PASS.

## Ambiguities in the prose and the reading chosen

1. **Usage norm: shrinkage strength.** "Shrunk to the league share" gives no prior weight. I used 50 decayed pitches (the R01 convention). "32-day half-life" weights are per day, applied to pitches (not starts).
2. **Norm: cell and window.** Pitcher's own share is in the same count and batter-side cell. "This season plus the one before" read as all earlier days from the prior season onward, decayed. League share in the cell uses all earlier days, undecayed, from the same two seasons. Not stated.
3. **Base-out shift.** "The league's base-out shift" is not defined. I used (league class share in the outs x bases state) minus (league share overall), earlier days only, added to the norm and clipped to [0,1].
4. **2023 norm** starts cold (no 2022); the prose says only that no previous-season file is read.
5. **"Same-class looks so far."** Earlier pitches in the PA of the fouled pitch's class, excluding the foul (so 0 to 3+). Whether the foul counts is unstated. "Run length ending at the foul" includes the foul (1, 2, 3+).
6. **"Earlier two-strike fouls in the PA".** Read as description exactly `foul` with 2 strikes, excluding the current one; foul_bunt and foul_tip not counted. Unstated.
7. **Pitch number dummy** "0-based, capped at 9": pitch_number - 1, then capped at 9.
8. **Next pitch must have a class** and be the next row in the same game and at-bat, by `pitch_number`. Unstated how gaps are handled (none used).
9. **Placebo sample.** Not said whether it keeps only units whose two-back pitch exists (I required a classed pitch two back; pitch-before-foul stratum is retained as written).
10. **Contrast samples.** I read "loud minus soft" as fitting only loud and soft rows; gate 2 as only no-exit-speed and soft rows; the dose model as the three-arm rows. A model fitted on all arms with arm dummies would differ slightly; the prose does not say.
11. **Singleton dropping** across three FE sets (stratum, pitcher, batter) is described as "rows alone in any level are dropped repeatedly"; I did that, with levels counted within the estimation sample.
12. **CR1 K.** "K counts the absorbed levels": I used the sum of levels of the three FE sets minus 2 for the shared constant, plus the regressors. Effect on SE is negligible at N of about 23,000.
13. **Zone cell.** Savant `zone` NaN becomes 0; zone not binned further.
14. **Strata usage bin** uses the norm for the fouled class, cut with right-open `digitize` at the five edges (a norm exactly on an edge is a measure-zero event).

## Does the estimate land inside the builder's interval?

Yes. Every point estimate for the five judged statistics is inside the builder's interval, and within 0.21 points of the builder's point estimate. My intervals are within about 0.1 of the builder's width.

## Verdict: AGREES

Gap at most 0.21 points, no sign differences. Suggested clarifications for PREREG (none changes a verdict): (a) the shrinkage prior weight and the base-out shift formula (1, 3); (b) whether the fouled pitch counts in "looks so far" (5); (c) which rows each contrast is fitted on (10); (d) which fouls count in "earlier two-strike fouls" (6).
