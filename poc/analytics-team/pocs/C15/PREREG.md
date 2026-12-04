# C15 pre-registration: the bat speed tape

Frozen on 2026-12-04, before anyone opens 2025 data. The lead commits this file, `c15.py`, `judge.py` and `frozen.json` before judging. Judge season: **2025** (full Statcast). 2026 cannot judge this, because it has no bat tracking.

File fingerprints (first 16 hex characters of sha256): `c15.py` 0e0ff91c4fc96d97, `judge.py` 9a42db3b7d37b5a3, `frozen.json` 567c64b036f47e6a. Never re-run `fit_frozen.py` before judging, because that would refit `frozen.json`.

## Claim

A hitter's bat speed in his first two trips tonight, measured against his own norm and against his teammates the same night, adds to his results so far in predicting how his later trips go tonight.

## Metric

Each step is one function in `poc/analytics-team/pocs/C15/c15.py`. The judge runs it unchanged.

1. **Swings** (`swing_rows`). A swing is a whiff, a foul or a ball in play, with a bat-speed reading, pitch speed and location.
2. **Competitive floor** (`competitive_floor`). A swing counts if its bat speed is at or above the 10th percentile of the batter's previous 300 swings, taken from earlier days only. A batter with fewer than 150 earlier swings uses the league floor, 62.1 mph (frozen). There is no exit-velocity clause, and the floor drops bunts.
3. **Adjustment** (`adj_design`, `adjusted_speed`). The swing's bat speed minus what a frozen linear fit predicts from:
   - the 12 count cells;
   - pitch speed and its square;
   - horizontal location, signed toward the batter, and its square;
   - height within the zone and its square;
   - pitch group.

   It was fitted on competitive development swings (2023 July to September, plus 2024; R² 0.111). The 20 coefficients are in `frozen.json`.
4. **Norm** (`competitive_with_norm`, `trailing_before_day`). The mean adjusted value of his last 300 competitive swings before today, with at least 100. The window crosses the season boundary.
5. **Reading** (`bat_readings`). The mean of (adjusted value minus norm) over his competitive swings in trips 1 and 2. At least 1 swing.
6. **Teammate-relative reading** (`teammate_relative`). His reading minus the leave-one-out mean reading of his teammates in the same game. At least 4 teammates must have readings. That teammates' mean is "the night".
7. **Outcome** (`outcome_rows`). For each of his plate appearances in trip 3 or later: his shared-baseline residual minus the mean residual of his teammates' trip-3-and-later plate appearances that game. The residual comes from `pa_baseline.pa_with_baseline`, fitted on 2024, with 2023 as its discarded first season. Units are wOBA points: 1 point = 0.001 wOBA.
8. **Controls**:
   - results so far: his mean residual in trips 1 and 2, or 0 if he had none;
   - 30-day form: his mean residual over the previous 30 calendar days (`form30`), or 0 if none;
   - the night.

   Each control is standardized on the season's analysis rows.

## Data for the judge

- **`$LAB/unified_2025.parquet`, the judge season.** Built by `poc/analytics/lib/pitches.py` from the Savant 2025 export, the same builder and source as 2023 and 2024. Columns: `season, date, game_pk, at_bat, pitch_n, batter, pitcher, stand, p_throws, bat_home, balls, strikes, grp, cls, speed, px, pz, sz_top, sz_bot, is_pa, woba, bat_speed`. Every column comes from the same Savant field as in development.
- **`$LAB/unified_2024.parquet`.** Feeds the floor and the norm, which reach back into 2024 in April.
- **`$LAB/unified_2023.parquet`.** Plate-appearance rows only, as the baseline's discarded first season.
- **`frozen.json`.**
- **If bat speed is missing.** The judge prints the bat-speed fill rate among 2025 swings. Below 80% it prints `NO-JUDGE` and tests nothing.
- **No 2026 column is used.** The 2026 limits in NOTES.md do not apply: no spray, xwOBA, dre or zone calls are needed, and the side arm's zone uses front-of-plate Savant `px/pz`, the same plane as in development.
- **Calibration shifts.** A level shift in Savant's bat tracking between 2024 and 2025, or between parks, cancels within the team and night. A shift between seasons also moves every hitter's April norm by the same amount. [memory: Savant has published bat tracking for every 2024 and 2025 game.]

## Primary test

- **Estimator.** OLS of the outcome on the standardized teammate-relative reading, plus results so far, 30-day form and the night (`fit_model(T, "rel")`). The unit is the plate appearance.
- **Intervals.** 2,000 bootstrap resamples of whole game days, seed 15. The 95% interval is percentile-based, and p is two-sided from the bootstrap SE.
- **Multiple comparisons.** Benjamini-Hochberg at q = 0.05 across 2 variants: the primary and the swing-and-take side arm.
- **Pass mark (all three needed):**
  - the coefficient is **at least +3.0 wOBA points per SD** of the reading (1 SD was 2.5 mph in development);
  - the 95% game-day interval excludes zero (lower bound above 0);
  - the primary passes BH.

## Power

The rule was simulated with the side arm's true effect at zero and the 2024 bootstrap SE of 2.0 points per SD. The 2025 sample should be at least as large as 2024's, because 2025 has bat tracking all season.

| True effect, points per SD | Chance of PASS |
|---|---|
| +5.4 (2024 estimate, picked by the screen) | 0.68 |
| +4.6 (2024 and 2023 August to September pooled) | **0.53** |
| +1.8 (2023 replication alone) | 0.09 |
| 0 (false pass rate) | 0.01 |

Without the side arm, the chance at +4.6 would be 0.64. The screen made the side arm binding.

## Side arm (variant 2, under the same BH)

- **Reading** (`decision_readings`). His share of correct decisions in trips 1 and 2 (a swing at a pitch in the zone, a take outside it), minus his norm, made teammate-relative.
- **Zone.** Front-of-plate `px/pz` against his `sz_top/sz_bot`, plus a ball radius.
- **Norm.** This season plus last, fading with a half-life of 30 batter-days, shrunk with 200 pitches at the league rate of 0.694 (the NOTES.md default for a rate).
- **Model.** The same as the primary, with the side arm's own night term (`night_dec_z`).
- **Pass mark.** The same as the primary.

## Secondary reads (descriptive, not part of the verdict)

1. Top-fifth minus bottom-fifth gap of the outcome by teammate-relative reading, in wOBA points.
2. The primary model on readings with 3 or fewer swings, and on readings with 4 or more.
3. The night against the raw (not teammate-relative) outcome, to show the size of the night confound.

## Placebos and negative controls (each must show the stated result)

| Check | Required result |
|---|---|
| Previous game's teammate-relative reading (earlier date) in place of tonight's | Coefficient below half the primary |
| Next game's reading (future placebo) in place of tonight's | Coefficient below half the primary |
| Reading from whiff and foul swings only | Same sign as the primary |
| Negative-control outcome: tonight's reading against his previous game's relative late-trip outcome | 95% interval covers zero |
| The night's coefficient inside the primary model | 95% interval covers zero |
| Survivorship: share of batter-games with a reading but no trip 3, by fifth of the reading | No fifth more than 4 points off the mean |

## Variants tried in development

- **Frozen versions: 2.** The primary and the side arm. The screen fixed the primary's design before this build, and it was not changed after any result here.
- **Extra models run on 2024 and on 2023 August to September: 9.**
  1. No controls.
  2. Results so far alone.
  3. Teammate-relative results so far alone.
  4. Teammate-relative results so far as the control.
  5. Readings with 3 or fewer swings.
  6. Readings with 4 or more swings.
  7. Pitch speed on his swings as an extra control.
  8. The raw reading against the raw outcome.
  9. Pitch speed on his swings as a negative control.
- **Check rules revised after seeing development results: 3.**
  - Pitch speed was dropped as the negative control. It predicted +4.3 per SD on 2024, so it is approach, not a null. It is uncorrelated with the reading (r = 0.02), and the primary is unchanged with it controlled. It was replaced by the negative-control outcome.
  - The night check went from "below 1 point" to "interval covers zero".
  - "Below half the primary" is read with its sign, as the screen wrote it.
- **The adversary's screen probe ran about 9 cuts on 2024.**
- **Total cuts on development data: about 23.** 2024 is used up as evidence. Only 2025 counts.

## What each outcome would mean

- **PASS, all six checks hold: a small forecast for the whole population.** Early bat speed relative to his teammates adds a few wOBA points to his later trips, beyond his results so far. Even then, one hitter's reading is mostly noise: a typical 3-swing reading is about 24% signal. Any callout must shrink it and stay vague: "his later at-bats tend to run a little better than his line so far suggests".
- **PASS, with a check failed: Describe, not a forecast.** The association is real on new data, but it may be his multi-day form, the night, or who reaches a third trip rather than tonight's swing. Report it as a pattern and give no per-hitter callout.
- **FAIL, with a positive estimate whose interval covers zero: not confirmed.** The 2024 result was likely flattered by selection, as the 2023 replication (+1.8) suggests. Make no claim.
- **FAIL, with a negative estimate: refuted.**
- **NO-JUDGE: bat tracking is missing from the judge file.** Nothing was tested, and 2025 stays unspent.

Whatever the verdict, secondary read 2 decides the callout. This rule replaces the earlier wording. It was made exact on the build adversary's advice (verify/C15/ATTACK.md) before 2025 was opened, and it changes no code:

- **When a callout may speak.** The per-hitter callout speaks only if both hold:
  - the verdict is PASS with all six checks;
  - secondary read 2's coefficient for readings with 4 or more swings is at least +3.0 wOBA points per SD, with its 95% game-day interval above zero.

  Otherwise there is no per-hitter callout, whatever the coefficient for readings with 3 or fewer swings.
- **The physical-shape gap (descriptive only, not part of the verdict).** Report D = slope(4 or more) − 1.73 × slope(3 or fewer), computed from the judge output:
  - each slope per mph is `est / x_sd`, and its SE is `se / x_sd`;
  - treat the two groups as independent;
  - a D below −1.96 SE means the 2025 pattern contradicts a physical bat-speed signal.
- **Not independent support.** The "whiff and foul swings only, same sign" placebo shares about half its swings with the primary.

## Judge command

From the worktree root `/home/user/baseball-theater/.claude/worktrees/poc-analytics-team`:

```bash
BT_C15_JUDGE=1 python3 poc/analytics-team/pocs/C15/judge.py --season 2025 --out poc/analytics-team/pocs/C15/scratch/judge_2025.json
```

It prints the coverage, every number above, each check as ok or FAILED, and a last line `VERDICT 2025: PASS | FAIL | PASS-WITH-FAILED-CHECK | NO-JUDGE`. The dry run on 2024 (`python3 poc/analytics-team/pocs/C15/judge.py --season 2024`) ran end to end in 13 seconds at about 0.8 GB and printed `VERDICT 2024: PASS`. Without `BT_C15_JUDGE=1`, the script refuses to read 2025.
