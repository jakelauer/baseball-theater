# R05 development result: any swing at a pitch type teaches more than a take

## In plain words

- **The pattern.** Later tonight, a hitter misses a pitch type less often if he swung at it in earlier plate appearances than if he only watched it go by. This holds at the same number of looks.
- **The size.** Going from "watched every earlier look" to "swung at every earlier look" is worth about 2 to 2.5 fewer whiffs per 100 swings on that type.
- **Consistency.** The direction held in 2023, 2024 and 2025 and in every variant tried. The log version (S1) is the steadiest number here: −1.45, −1.40 and −1.43 in the three seasons.
- **Weakness 1: power.** The primary estimate's interval excludes zero in only one season of three (2023).
- **Weakness 2: the 2025 neighbour placebo.** The previous hitter's swing/take mix pointed the same way as the hitter's own, at about half the size. That fails the frozen neighbour gate.
- **Verdict.** The frozen rule says PASS on 2023 and on pooled 2023–24, and FAIL on 2024 and on 2025. Both failures are on the primary's interval, which touches zero; 2025 also fails the neighbour gate.
- **The judge.** 2026 alone, with about 35–40% power. The honest expectation is a "Describe" result: true in 2023–25, not a confirmed forecast.

**Callout sentence, held until the judge:** "He has swung at the slider twice tonight. Hitters who have already swung at a pitch type tend to miss it less than hitters who only watched it."

## Setup

- **Data:**
  - Statcast 2023 and 2024 for fitting; 2025 for replication only, run once through the frozen judge.
  - Regular season.
  - `$LAB/unified_<season>.parquet` for the pitches, plus the Savant `description` from `$PITCH`, merged on game, at-bat and pitch number.
  - No 2026 file was opened.
- **Units:**
  - swings in the hitter's 2nd or 3rd plate appearance against this pitcher;
  - the first pitch of its type in the plate appearance;
  - at least one earlier look at the type.
  - About 46,000 a season.
- **Effective n:** about 11,000 a season, the swings in cells where the share swung still varies.
- **Model:** a linear probability model inside pitcher-game × type × side × count cells. Game-cluster bootstrap, 1,000 replicates, seed 6. The full specification is in `PREREG.md`.
- **Whiff definition:** whiffs are swinging strikes only. Foul tips and missed bunts are swings, not whiffs (screen change 7). The league whiff per swing is 0.236, 0.231 and 0.230.
- **Reuse from C06:** the exposure, the keys, the adaptivity control, the box, the raw-plate rebuild and the estimator. `test_r05.py` proves the weighted exposure and neighbour equal C06's at weight 1.

## Results

Values are whiff points (misses per 100 swings) with 95% intervals; "eff n" is the effective n.

| Read | 2023 | 2024 | Pooled 2023–24 | 2025 (replication) |
|---|---|---|---|---|
| **Primary: share swung, all minus none, same dose** | **−2.75 [−5.14, −0.40]**, eff n 11,179 | **−2.05 [−4.83, +0.43]**, eff n 10,980 | **−2.37 [−4.02, −0.69]**, eff n 22,159 | **−1.93 [−4.23, +0.38]**, eff n 10,522 |
| S1 log half-gap | −1.45 [−2.54, −0.32], eff n 16,701 | −1.40 [−2.58, −0.25], eff n 16,676 | −1.42 [−2.21, −0.60], eff n 33,377 | −1.43 [−2.55, −0.40], eff n 16,268 |
| S2 middle of the box only | −2.56 [−6.57, +1.55], eff n 2,109 | −1.40 [−5.13, +2.61], eff n 1,987 | −1.83 [−4.73, +1.11], eff n 4,096 | +1.12 [−2.59, +5.04], eff n 2,073 |
| S3 swung / taken slope ratio | 6.1 (22% of draws undefined) | 3.0 (1.2 to 34) | 3.9 (1.6 to 33) | undefined (taken slope +0.43) |
| (a) other-type half-gap | +0.05 [−1.30, +1.36] | +0.13 [−1.10, +1.39] | +0.08 [−0.87, +1.08] | +0.24 [−1.13, +1.59] |
| (b) future-diet half-gap, trip 2 | +1.49 [−0.98, +3.86], eff n 4,378 | +2.22 [−0.50, +4.89], eff n 4,408 | **+1.82 [+0.11, +3.46]**, eff n 8,786 | −0.61 [−3.11, +2.02], eff n 4,065 |
| (c) neighbour half-gap (own half-gap) | +1.38 [+0.10, +2.73] (own −1.36) | −0.04 [−1.43, +1.32] (own −1.62) | +0.69 [−0.32, +1.65] (own −1.49) | −0.81 [−2.10, +0.57] (own −1.58) |
| No batter controls (description) | −2.75 (none available) | −1.87 [−4.61, +0.55] | −2.29 [−4.01, −0.56] | −1.59 [−3.95, +0.75] |
| Frozen rule | **PASS** (neighbour opposite sign) | **FAIL** (interval) | **PASS** (neighbour opposite sign) | **FAIL** (interval; neighbour gate) |

**Notes on the table**

- **2023 has no prior-season controls**, because there is no 2022 Statcast here. Its batter controls drop out, so its numbers are the no-control version.
- **Gates in development.** The 2023, 2024 and pooled logs (`scratch/dev_2023.log`, `dev_2024.log`, `dev_pooled.log`) were printed before the neighbour rule was frozen, under the screen's literal ±1.0 band, which every season fails. The "Frozen rule" row recomputes their verdicts from the saved fits under the frozen rule. The 2025 and dry-run logs use the frozen rule.
- **Weighted across 2023–25** (inverse variance):
  - primary −2.25, se 0.72;
  - S1 −1.43, se 0.33;
  - neighbour +0.16, se 0.39. The three seasons disagree with each other more than chance would usually allow (p ≈ 0.07).
  - future diet +0.99, se 0.76;
  - middle of the box −0.91, se 1.15.

### Variants, pooled 2023–24 (primary coefficient)

| Variant | Estimate | Eff n |
|---|---|---|
| Frozen model | −2.37 [−4.02, −0.69] | 22,159 |
| v1: the screen's exact controls (no `p_wsf`) | −2.37 [−4.03, −0.67] | 22,159 |
| v2: + his whiff per swing against this pitcher earlier tonight | −2.39 [−4.07, −0.68] | 22,159 |
| v3: no current-pitch location | −2.11 [−3.94, −0.24] | 22,159 |
| v4: trip 2 only / trip 3 only | −1.94 [−4.55, +0.94] / −1.99 [−6.50, +2.27] | 8,323 / 4,660 |
| v5: current swing in the box / out of it | −1.12 [−3.22, +1.16] / −5.25 [−11.34, +0.74] | 12,304 / 2,573 |
| v6: exactly one earlier look, swung vs took | −4.07 [−7.87, −0.07] | 1,784 |

All 9 specifications are negative.

### Where the earlier look was (description, pooled 2023–24)

The four kinds of earlier look are shares of all looks. The reference is a look taken outside the box (a ball). Same dose cells and controls as the primary.

| Earlier look | Share of looks | Whiff points vs a taken ball |
|---|---|---|
| Swung, in the box | 31.8% | −0.97 [−3.00, +1.14] |
| Swung, out of the box (a chase) | 17.3% | −2.69 [−5.31, −0.28] |
| Taken, in the box (a strike watched) | 15.2% | +2.32 [−0.24, +4.80] |
| Taken, out of the box | 35.8% | reference |

- This repeats the screen's finding. Any swing counts, chases included.
- A strike watched is followed by *more* later whiffs than a ball watched.
- So "watching barely teaches" is not what the data say. Watching a strike may even mislead.
- This is why the claim is worded swung against taken.

## Threats and how they were handled

1. **Functional form.** The primary uses exact-dose cells and a share, not logs (screen change 3). The log version agrees in sign and is steadier.
2. **Current-pitch location.**
   - The box flag and edge distance are controlled.
   - Dropping them moves the pooled estimate from −2.37 to −2.11.
   - The effect is larger on swings outside the box (−5.25) than inside (−1.12). Both are imprecise.
3. **The earlier look's location.** The four-category table shows the swung/taken gap is not a strike/ball artefact. S2 (middle of the box only) is the challenge-system robustness check. It has about 2,000 effective swings a season and is noise: same sign in 2023 and 2024, opposite in 2025.
4. **Recognition state (the future-diet placebo).**
   - On 2023–24 the later swing/take mix predicts whiffs with the *opposite* sign (+1.82, interval excludes zero). This replicates the screen.
   - In 2025 it was −0.61, with an interval that includes zero.
   - A shared "he is reading the pitch tonight" state would make it negative and significant. That has not happened in any season.
   - NOTES asks for a null future placebo; this one is not null on 2023–24. The lead must accept an opposite sign as clearing the trap.
5. **Pitcher and night (the neighbour placebo).**
   - The three seasons disagree: +1.38, −0.04, −0.81.
   - 2025's −0.81 is the same sign as the own effect at about half the size. The frozen gate fails it.
   - The pooled 2023–25 average is +0.16, so there is no consistent shared confound. But the 2025 result is a fair warning.
   - The screen's literal gate (interval within ±1.0) cannot pass on one season at any truth: one season's interval is about ±1.33 wide. The frozen gate is the lead's C06 rule instead. **The lead must confirm.**
6. **Batter skill leakage.**
   - Controls come from the previous season only.
   - Without them, 2024 moves from −2.05 to −1.87 and 2025 from −1.93 to −1.59. Prior-season skill explains a little, in the expected direction.
7. **Adaptivity (NOTES).** The pitcher's whiff per swing on this type tonight is controlled. It changes nothing (v1).
8. **Winner's curse.** This idea was the learning lens's #2 pick of 8. The 2025 replication (−1.93) is below the 2023–24 value (−2.37), as expected. Plan on about −2.
9. **Power.** One judge season gives 0.35–0.39 power at −2.25 to −2.37, and 0.07 at −1.0. This is the main weakness, and the screen said so.
10. **Dose dummies wobble.** In 2025 the exact-dose dummies at a fixed share were near zero or positive (2 looks: +1.55). On 2023–24 they were −1.7 to −3.9. So the dose effect at a fixed share is unstable from season to season. The share effect, the claim here, is steadier.

## Files

- `r05.py`: the module (action map, weighted exposures, controls, models, verdict).
- `judge.py`: the frozen judge.
- `develop.py`: the season, pooled and power stages.
- `test_r05.py`: the tests (pass).
- `scratch/`: logs (`dev_2023.log`, `dev_2024.log`, `dev_pooled.log`, `dryrun_2025.log`, `dryrun_2024.log`, `power.log`) and JSON summaries.

## For the lead

1. **Neighbour gate.** Confirm the C06 neighbour rule instead of the screen's literal ±1.0 band, which has 0% power on one season.
2. **Future-diet placebo.** Accept that an opposite-signed future placebo clears the trap (screen attack 4). Development shows +1.82 on 2023–24 and −0.61 on 2025.
3. **Slot.** The screen said that, if only 2026 is available, R05 should be a pre-registered secondary inside C06's judge rather than a slot of its own. This build follows the assignment and gives it its own 2026 judge, with power about 0.35–0.4 stated. Decide which.
4. **2025 replication.** 2025 already fails the frozen rule, narrowly, on both the interval and the neighbour gate. A 2026 PASS would be the first clean out-of-sample pass, not a repeat.
