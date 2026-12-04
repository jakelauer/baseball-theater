# R03 pre-registration: the loud foul

Candidate R03, from `round2/habits.md` H3 and `round2/wildcard.md` idea 2, built to the binding changes in `round2/screen/R03.md` ("If built"). It belongs to the C04 family (`pocs/C04`, `pocs/R01`): "running from a pitch", here inside one plate appearance. It shares C04's pitch classes and C04's earlier-days usage norm, imported rather than copied.

Development used Statcast 2023 and 2024 only. No 2025 value and no 2026 file was opened. For 2025, only the parquet schema (column names) was read.

## Claim

With two strikes, after a foul hit 95 mph or harder, the battery throws the same pitch class on the very next pitch less often than after a foul hit 75 mph or softer, with the count, the batter and the pitch's history held fixed.

## Metric

- **Unit.** A pitch whose Savant `description` is exactly `foul` (not `foul_tip`, not `foul_bunt`), thrown with two strikes, whose pitch type has a class, and whose next pitch in the same plate appearance also has a class. The count after a two-strike foul is unchanged.
- **Pitch classes.** The lab's `GROUP` in `poc/analytics/lib/pitches.py`, shared with C04 and R01:
  - fastball: FF, SI, FC, FA;
  - breaking: SL, ST, SV, CU, KC, CS;
  - off-speed: CH, FS, FO, SC, KN, EP.

  This is the screen's list plus FA, KN and EP. Dropping those three moves the primary by 0.10 and 0.02 points in development.
- **Arms** (`r03.arm`). Loud is exit speed (`launch_speed`) 95 mph or more. Soft is 75 or less. Medium is in between. "No exit speed" means the value is missing.
- **Outcome** (`rep`). The next pitch is the same class as the fouled pitch: 1 or 0. Reported in points (×100).
- **Usage norm** (`r03.attach_norm`, which calls `C04.retreat.usage_norm`). This is the pitcher's expected share of each class at this count and batter side, from earlier days only:
  - it uses this season plus the one before, fading with a 32-day half-life;
  - it is shrunk to the league share for that count and side;
  - it adds the league's base-out shift;
  - its league parts come from `poc/analytics/lib/harness.py:prior_cum`;
  - same-day pitches never count.

  This is the NOTES default own-norm rule. For 2025, it reads 2024 and earlier days of 2025.
- **Strata** (`st`, the wildcard's): fouled class × balls × Savant `zone` cell × "the pitch before the foul was the same class" (yes, no or none) × usage bin. The usage bin is the norm for the fouled class, cut at 0.2, 0.3, 0.4, 0.5 and 0.65.
- **Model** (`r03.m_primary`, estimator `r03.fe_ols`):
  - a linear probability model of `rep` on a loud dummy plus the within-PA history dummies (`r03.history`);
  - the history dummies are same-class looks so far (0, 1, 2, 3+), the length of the same-class run ending at the foul (1, 2, 3+), the pitch number in the PA (0-based, capped at 9), and earlier two-strike fouls in the PA (0 to 3+);
  - fixed effects for the strata, the pitcher and the batter are absorbed by alternating projections;
  - rows alone in any fixed-effect level are dropped, repeatedly, until none remain.
- **Errors.** Clustered by game, CR1: G/(G−1) × (N−1)/(N−K), where K counts the absorbed levels. This is conservative.

## Data for the judge

- **Files.** `$PITCH/2025.parquet` is the judged season. `$PITCH/2024.parquet` is read for the usage norm only. `$PITCH` is `/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/`. Rows are regular season only (`game_type == "R"`).
- **Columns** (`r03.COLS`, plus `r03.C04_COLS` that C04's loader also reads). All 41 exist by name in the 2025 schema (schema read only).
  - Needed for the verdict: `game_type`, `game_date`, `game_pk`, `at_bat_number`, `pitch_number`, `pitcher`, `batter`, `stand`, `balls`, `strikes`, `pitch_type`, `description`, `zone`, `launch_speed`, `outs_when_up`, and `on_1b`, `on_2b`, `on_3b` (for the norm's base-out part).
  - The rest feed describe-only reads or nothing judged.
- **If a column is missing,** `judge.py` prints VOID and stops before reading any value.
- **If exit speed is thin on fouls** (gate 1 below), the judge prints STOP and gives no verdict.
- **Missing `zone`** becomes cell 0, as in development.
- **Describe-only bat-speed and contact-depth reads** are printed only when those columns are filled on more than 20% of units.
- **Why not 2026.** The 2026 extract has launch speed only on balls in play (NOTES), so fouls have none. `judge.py` prints VOID for any season from 2026 on. The other 2026 limits in NOTES (no spray, xwOBA, dre or bat tracking; pitch events only; mid-plate locations; the zone change) don't touch a 2025 Savant judge.
- **Locations.** `plate_x` and `plate_z` enter only a development robustness row, not the verdict.
- **`sz_top` drift** changes the mix of zone cells across seasons. Both arms share it within a season.

## Primary test

`r03.frozen_tests` runs the steps below in this order. The verdict is **PASS** only if gates 1 and 2 hold and conditions A, B and C all hold.

| Step | Statistic | Registered result |
|---|---|---|
| Gate 1 (`fill_rate`) | Share of unit fouls with an exit speed | At least 0.80 (development 0.886 and 0.885). If below, **STOP**: no verdict, no re-thresholding |
| Gate 2 (`m_noev`) | No exit speed minus soft, primary specification | Point estimate within ±2.0 points |
| A. Primary (`m_primary`) | Loud minus soft | **At or below −4.0 points, and the 95% interval wholly below zero** |
| B. Placebo (`m_placebo2`) | Loud minus soft on "the pitch two before the foul was the same class", same strata and fixed effects. Pitch-number and prior-foul dummies are kept; looks and run length are left out because they encode this outcome | Point estimate within ±2.0 points, **and** the primary at least 4.0 points more negative than it |
| C. Monotone dose (`m_dose3`) | One model with soft, medium and loud fouls (soft is the reference) | Loud minus medium has its 95% interval wholly below zero, **and** medium minus soft is at or below 0 by point estimate |

The estimator for every step is `r03.fe_ols`, with 95% intervals of ±1.96 game-clustered standard errors. Nothing is fitted on development data and carried over: all constants are at the top of `r03.py`.

## Power

The model is a joint normal of the five judged statistics. Its covariance comes from their per-game influence functions in one development season (`r03.joint_power`, printed by `develop.py`). One-season standard errors are about 0.95 points for the primary, 1.0 for the placebo, 0.95 for loud minus medium, 0.5 for medium minus soft and 0.75 for gate 2. The primary and loud minus medium correlate at +0.82.

| True values | Chance of PASS (all conditions) | Primary condition alone |
|---|---|---|
| Pooled development estimates (primary −6.1, placebo +1.2, loud−medium −4.1, medium−soft −1.8) | **0.75 to 0.76** | 0.99 |
| Each season's own estimates | 0.79 (2023), 0.71 (2024) | 0.99, 0.97 |
| As pooled, but a true placebo of 0 | 0.89 to 0.90 | 0.99 |
| Primary −5.0 (loud−medium moved with it) | 0.62 | 0.85 |
| Primary −4.0 | 0.31 | 0.49 |

The binding drag is the placebo's ±2 band on a point estimate with a standard error of about 1.0, while development puts it near +1.2. That alone fails about 23% of the time. The band is the screen's binding rule and is kept as written.

## Secondary reads (not judged, at most 3)

- **S1.** Primary specification with the outcome "the same exact pitch type". Development: −7.13 and −7.31.
- **S2.** Pitch-class splits: the primary within fastball, breaking and off-speed fouls. Development: fastball −7.3 and −3.5; breaking −5.1 and −7.8; off-speed −6.0 and −3.8. These are the only splits the site may show.
- **S3.** H3's pre-foul placebo, labelled "selection on the previous pitch, absorbed by the stratum". It looks at the pitch *one* before the foul, with the previous-pitch stratum removed. Development: −2.28 and −3.30. A nonzero value here is expected and is not a failure.

## Placebos and negative controls

- **B (binding).** The two-back placebo, above. It must show a point estimate within ±2 and the gap of at least 4 points.
- **Gate 2 (binding).** No exit speed must behave like soft (±2).
- **N1 (reported, not in the verdict).** The night and adaptivity control from NOTES (`r03.n1_night`).
  - The outcome is the fouled class's usage against its earlier-days norm over the pitcher's last 15 pitches tonight *before* this plate appearance. It needs at least 5 such pitches. It is estimated with the primary specification.
  - It shares the night's confounding and is fixed before the foul. It must show |estimate| ≤ 2.0.
  - Development: +1.05 and +0.75. The sign runs against the claimed effect being an artifact of avoidance earlier tonight.
  - If it fails, the judge prints "NOT CLEAN: read as confounded", like C04's placebos.

## Describe-only (registered as such; never a pass or fail)

- **The seven-bin dose table**, each bin minus soft: 75–80, 80–85, 85–90, 90–95, 95–100, 100–105, 105+.
- **Repeat against switch after loud fouls, and after soft fouls.** The next pitch's strikeout rate, whiff rate and Savant run value. Not causal: whether repeating is right or wrong is not claimed.
- **Bat speed.** Loud minus soft holding bat-speed quintile; and the top 40% of bat speed minus the rest, within loud and within soft fouls.
- **Contact depth**, the direct check of Niesen's "adds almost nothing". The deepest-contact fifth minus the rest, holding exit-speed bin; and loud minus the rest, holding contact-depth quintile.

## Variants tried in development

- **About 21 before this build:** 3 wildcard designs, 6 H3 cuts and 12 screen cuts. All are on dev data and listed in their files.
- **In this build:** 34 estimated contrasts per development season (`develop.py`), plus the seven-bin table and two diagnostics (balance and pitcher split-half).
  - 5 are the frozen tests.
  - 12 are robustness or sensitivity rows: the screen's ladder A–G, adaptivity H, game fixed effects I, pitcher-game fixed effects J, the screen's class list, and N1 with game fixed effects.
  - 17 are the secondary, negative-control and describe-only reads.
- **Total:** about 55 contrasts, with **one primary**. The primary's specification was fixed by the screen before this build ran anything.
- Each specification here was run once per season, as written. None was changed after its result was seen.

## What each outcome would mean

- **PASS.** On 2025, a season none of this touched, the battery runs from a pitch that was just hit hard foul, inside one at-bat, with the count unchanged. It is a forecastable league habit that holds through the pitcher, the batter and the at-bat so far. It directly contradicts the public null (Niesen, November 2026) on a season his sample includes.
- **FAIL, primary interval below zero but the estimate between −4 and 0.** **Describe:** the habit is real but smaller than development said. Publish it as a described fact with the 2025 number, not as a confirmed forecast.
- **FAIL on the placebo only** (primary passes, but the two-back placebo is outside ±2 or the gap is under 4). **Describe:** the switch is there, but selection on the plate appearance's history can't be ruled out at the registered precision.
- **FAIL on the dose only.** The loud foul isn't special against medium ones. The fact becomes "harder fouls, slightly fewer repeats", which is weaker and not registered.
- **FAIL on gate 2.** Fouls without an exit speed are not like soft ones, so the arms are selected. No claim.
- **FAIL, primary interval touching zero or above.** The habit did not replicate. Report the null beside Niesen's.
- **STOP.** 2025 doesn't record exit speed on enough fouls. Not judged, and not re-thresholded.

**What it never means.** It never says the switch is right or wrong; the describe-only next-pitch results show no edge either way. It is never a pitcher trait: the per-pitcher split-half is uninformative, Niesen reports year-to-year correlations of 0.01 to 0.17, and no per-pitcher flinch number is shown.

## Framing for the site (binding from the screen)

- A league habit of the battery, part of the C04 family: "running from a pitch, inside one at-bat".
- Say "the battery" or "the pitch call", not "the pitcher's nerves". Since PitchCom, the catcher or the dugout often calls the pitch [memory].
- Cite Eric Niesen, "The Anatomy of a Foul Ball" (The Mad Science of Pitching, 25 November 2026), as the public null this contradicts [read: https://ericniesen.substack.com/p/the-anatomy-of-a-foul-ball, via the screen's fetch summary].
- Cite Nate Rowan, "The Whiff Effect" (UCSAS 2020 poster), as the mirror effect: more repeats after a whiff [read: https://statds.org/events/ucsas2020/posters/ucsas-14-uconn_poster_presentation_final.pdf, via the screen].

## Judge command

Run from the worktree root (`/home/user/baseball-theater/.claude/worktrees/poc-analytics-team`), only after this file is committed:

```bash
taskset -c 0 python3 poc/analytics-team/pocs/R03/judge.py 2025
```

It prints the gates, the three conditions, the secondary and describe-only reads, and a final line beginning `RESULT PASS`, `RESULT FAIL` or `RESULT STOP` with the numbers. It takes one core, under 1.5 GB, and about 2 to 4 minutes.

The dry runs used development seasons only, never 2025, and ran end to end:

- `judge.py 2024`: `RESULT PASS`, primary −5.86 [−7.73, −3.98];
- `judge.py 2023`, which also exercises the path with no previous-season file for the norm: `RESULT PASS`, primary −6.37 [−8.21, −4.52].

Both are identical to `develop.py`. The outputs are in `scratch/judge_dryrun_<season>.out` (git-ignored). `judge.py 2026` prints VOID before reading any data.
