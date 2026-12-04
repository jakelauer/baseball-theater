# R03 pre-registration: the loud foul

Candidate R03, from `round2/habits.md` H3 and `round2/wildcard.md` idea 2, built to the binding changes in `round2/screen/R03.md` ("If built"). It belongs to the C04 family (`pocs/C04`, `pocs/R01`): "running from a pitch", here inside one plate appearance. It shares C04's pitch classes and C04's earlier-days usage norm, imported rather than copied.

Development used Statcast 2023 and 2024 only. No 2025 value and no 2026 file was opened. For 2025, only the parquet schema (column names) was read.

**Amended before judging** after the build checks: the blind rebuild agreed (`verify/R03/REBUILD.md`), and the adversary returned FIX-BEFORE-JUDGING (`verify/R03/ATTACK.md`). See "Amendment" at the end. Placebo B is unchanged. A second binding placebo, B2, is added, and four definitions the rebuild found unstated are now spelled out.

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

  **Exact formula** (clarified for the rebuild). For class g at this pitch's balls, strikes and batter side (`stand`):

  - **Pitcher part.** It is (w_g + 50 × L_g) / (w + 50), where:
    - w_g and w are his decayed count of class-g pitches and of all classed pitches in this cell, over earlier days;
    - each pitch is weighted 2^(−days ago / 32), by day, not by start;
    - last season's final day is placed one day before this season's first;
    - L_g is the league's class-g share in the cell (balls, strikes, side), over all earlier days of both seasons, not decayed;
    - the prior weight is K = 50 decayed pitches (`C04.K_PITCHER`).
  - **Base-out shift.** It is (s_g + 200 × C_g) / (n + 200) − C_g, where:
    - s_g and n are the league's class-g pitches and all classed pitches at this balls × strikes × outs at the PA's start × bases at the PA's start, over earlier days, not decayed;
    - C_g is the league's class-g share at this balls × strikes over earlier days.
  - **Norm.** It is the pitcher part plus the shift, **not clipped**.
  - **Early days.** Where no earlier day exists (the first day of the data), the league shares fall back to that day's own mean.

  This is the NOTES default own-norm rule. For 2025, it reads 2024 and earlier days of 2025.
- **Strata** (`st`, the wildcard's): fouled class × balls × Savant `zone` cell × "the pitch before the foul was the same class" (yes, no or none) × usage bin. The usage bin is the norm for the fouled class, cut at 0.2, 0.3, 0.4, 0.5 and 0.65.
- **Model** (`r03.m_primary`, estimator `r03.fe_ols`):
  - a linear probability model of `rep` on a loud dummy plus the within-PA history dummies (`r03.history`);
  - the history dummies are same-class looks so far (0, 1, 2, 3+), the length of the same-class run ending at the foul (1, 2, 3+), the pitch number in the PA (0-based, capped at 9), and earlier two-strike fouls in the PA (0 to 3+);
  - **looks** count earlier pitches in the PA of the fouled pitch's class, **excluding the foul itself**, so the first look at a class is 0. The **run length** includes the foul, so it is at least 1. These are clarified for the rebuild;
  - **earlier two-strike fouls** count pitches earlier in the PA whose `description` is exactly `foul` thrown with two strikes. The current foul is excluded, and `foul_tip` and `foul_bunt` don't count. This is clarified for the rebuild;
  - **the pitch number** is the 0-based row position in the PA, over every regular-season pitch row including unclassed ones. Savant has no gaps, so it equals `pitch_number − 1`;
  - fixed effects for the strata, the pitcher and the batter are absorbed by alternating projections;
  - rows alone in any fixed-effect level are dropped, repeatedly, until none remain.
- **Errors.** Clustered by game, CR1: G/(G−1) × (N−1)/(N−K), where K counts the absorbed levels. This is conservative.
- **Which rows each contrast is fitted on** (clarified for the rebuild). Each model is a separate fit on its own rows. Singletons are dropped and levels counted within those rows. No model fits every arm with arm dummies except the dose models below.

| Contrast | Rows fitted |
|---|---|
| Primary (A); S1; S2 (one class at a time) | Loud and soft fouls only |
| Gate 2 | No-exit-speed and soft fouls only |
| Dose (C) | Loud, medium and soft fouls (one model; soft is the reference) |
| Placebos B and B2 | Loud and soft fouls whose pitch two back exists |
| S3 | Loud and soft fouls whose pitch one back exists |
| N1 | Loud and soft fouls with at least 5 of the pitcher's pitches tonight before the PA |
| Seven-bin dose (describe-only) | Every foul with an exit speed |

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

`r03.frozen_tests` runs the steps below in this order. The verdict is **PASS** only if gates 1 and 2 hold and conditions A, B, B2 and C all hold.

| Step | Statistic | Registered result |
|---|---|---|
| Gate 1 (`fill_rate`) | Share of unit fouls with an exit speed | At least 0.80 (development 0.886 and 0.885). If below, **STOP**: no verdict, no re-thresholding |
| Gate 2 (`m_noev`) | No exit speed minus soft, primary specification | Point estimate within ±2.0 points |
| A. Primary (`m_primary`) | Loud minus soft | **At or below −4.0 points, and the 95% interval wholly below zero** |
| B. Placebo (`m_placebo2`) | Loud minus soft on "the pitch two before the foul was the same class", same strata and fixed effects. Pitch-number and prior-foul dummies are kept; looks and run length are left out because they encode this outcome | Point estimate within ±2.0 points, **and** the primary at least 4.0 points more negative than it |
| B2. Transition placebo (`m_placebo_trans`; added by amendment) | Identical to B (same rows, strata, fixed effects, dummies and game clusters), except the outcome is "the pitch two before the foul was the same class as the pitch one before it". It tracks an at-bat where the battery simply mixes more, which B can't see because the strata already fix the pitch one back | Point estimate within ±2.0 points, **and** the primary at least 4.0 points more negative than it. Development: −0.73 [−2.76, +1.30] and +1.61 [−0.42, +3.64]; gaps −5.63 and −7.47 |
| C. Monotone dose (`m_dose3`) | One model with soft, medium and loud fouls (soft is the reference) | Loud minus medium has its 95% interval wholly below zero, **and** medium minus soft is at or below 0 by point estimate |

The estimator for every step is `r03.fe_ols`, with 95% intervals of ±1.96 game-clustered standard errors. Nothing is fitted on development data and carried over: all constants are at the top of `r03.py`.

## Power

The model is a joint normal of the six judged statistics. Its covariance comes from their per-game influence functions in one development season (`r03.joint_power`, printed by `develop.py`).

One-season standard errors, in points:

| Statistic | SE |
|---|---|
| Primary | about 0.95 |
| Placebo B | 1.0 |
| Placebo B2 | 1.04 |
| Loud minus medium | 0.95 |
| Medium minus soft | 0.5 |
| Gate 2 | 0.75 |

The primary and loud minus medium correlate at +0.82. B2 is nearly uncorrelated with the primary and with B (|r| ≤ 0.04).

| True values | Chance of PASS (all conditions, with B2) | Without B2 (as first registered) | Primary condition alone |
|---|---|---|---|
| Pooled development estimates (primary −6.1, B +1.2, B2 +0.4, loud−medium −4.1, medium−soft −1.8) | **0.68 to 0.69** | 0.75 to 0.76 | 0.99 |
| Each season's own estimates | 0.65 (2023), 0.45 (2024) | 0.79, 0.71 | 0.99, 0.97 |
| As pooled, but a true B of 0 | 0.80 to 0.81 | 0.89 to 0.90 | 0.99 |
| Primary −5.0 (loud−medium moved with it) | 0.53 | 0.62 | 0.85 |
| Primary −4.0 | 0.26 | 0.31 | 0.50 |

At the pooled values, B alone passes about 0.77 of the time and B2 alone about 0.90. Both bands are binding, and both placebos have a standard error of about 1.0 against a ±2 band.

**Tight-cell reading** (from the adversary, `verify/R03/ATTACK.md` section 2). The tightest controls keep a third to half of the sample: at-bat, batter-game or pitcher-batter fixed effects, a finer location grid, history interacted with the strata. On the same rows, they cost 0.2 to 1.3 points. The plate-appearance fixed effect gives −4.23 [−8.84, +0.38] pooled, against −5.55 for the primary on those rows. **A truer size may be nearer −5 than −6.** At −5, the table above gives 0.53. That is a power risk, not an artefact.

## Secondary reads (not judged, at most 3)

- **S1.** Primary specification with the outcome "the same exact pitch type". Development: −7.13 and −7.31.
- **S2.** Pitch-class splits: the primary within fastball, breaking and off-speed fouls. Development: fastball −7.3 and −3.5; breaking −5.1 and −7.8; off-speed −6.0 and −3.8. These are the only splits the site may show.
- **S3.** H3's pre-foul placebo, labelled "selection on the previous pitch, absorbed by the stratum". It looks at the pitch *one* before the foul, with the previous-pitch stratum removed. Development: −2.28 and −3.30. A nonzero value here is expected and is not a failure.

## Placebos and negative controls

- **B (binding).** The two-back placebo, above. It must show a point estimate within ±2 and the gap of at least 4 points.
- **B2 (binding, added by amendment).** The transition placebo, above, with the same band and gap. It shares any at-bat-level mixing confound by construction. In the adversary's planted confound-only world, B2 tracks the primary one for one, and the frozen rule then passes 0.000 of the time (`verify/R03/ATTACK.md` section 5).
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
- **In this build:** 35 estimated contrasts per development season, B2 included (`develop.py`), plus the seven-bin table and two diagnostics (balance and pitcher split-half).
  - 6 are the frozen tests, B2 included.
  - 12 are robustness or sensitivity rows: the screen's ladder A–G, adaptivity H, game fixed effects I, pitcher-game fixed effects J, the screen's class list, and N1 with game fixed effects.
  - 17 are the secondary, negative-control and describe-only reads.
- **Total:** about 56 contrasts, with **one primary**. The build checks ran further cuts of their own (`verify/R03/`). The primary's specification was fixed by the screen before this build ran anything.
- Each specification here was run once per season, as written, and none was changed after its result was seen. The one exception is the amendment adding B2: **its development values (−0.73 and +1.61) were seen, by the adversary, before it was registered.**

## What each outcome would mean

- **PASS.** On 2025, a season none of this touched, the battery runs from a pitch that was just hit hard foul, inside one at-bat, with the count unchanged. It is a forecastable league habit that holds through the pitcher, the batter and the at-bat so far. It directly contradicts the public null (Niesen, November 2026) on a season his sample includes.
- **FAIL, primary interval below zero but the estimate between −4 and 0.** **Describe:** the habit is real but smaller than development said. Publish it as a described fact with the 2025 number, not as a confirmed forecast.
- **FAIL on a placebo only** (the primary passes, but a placebo is outside ±2 or its gap is under 4). **Describe**, with the reason depending on which one fails:
  - B fails: the switch is there, but a lean in the plate appearance's earlier history can't be ruled out at the registered precision;
  - B2 fails: the at-bat's general mixing, not a reaction to the foul, may explain the switch.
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

It prints the gates, the conditions (A, B, B2, C), the secondary and describe-only reads, and a final line beginning `RESULT PASS`, `RESULT FAIL` or `RESULT STOP` with the numbers. It takes one core, under 1.5 GB, and about 2 to 4 minutes.

The dry runs used development seasons only, never 2025, and were re-run after the amendment. Both ran end to end:

- `judge.py 2024`: `RESULT PASS`, primary −5.86 [−7.73, −3.98], B +1.35, B2 +1.61;
- `judge.py 2023`, which also exercises the path with no previous-season file for the norm: `RESULT PASS`, primary −6.37 [−8.21, −4.52], B +1.08, B2 −0.73.

Both are identical to `develop.py`. The outputs are in `scratch/judge_dryrun_<season>.out` (git-ignored). `judge.py 2026` prints VOID before reading any data.

## Amendment (before judging, 2026-12-04)

**What changed.** Placebo B2 (`r03.m_placebo_trans`) is added as a binding condition, on the adversary's exact fix (`verify/R03/ATTACK.md` section 5):

- `frozen_tests` stores it as `trans`;
- `judge_conditions` extends `c_placebo`, and B's two rules are unchanged;
- `joint_power` and `judge.py` include it.

**Why.** The strata fix whether the pitch one back was the same class, so B is structurally blind to an at-bat in which the battery simply mixes more than its norm, with loud fouls also more common there. That world needs no reaction to the foul to produce a negative primary. B2 tracks it one for one.

**What was seen first.** B2's development values were seen before it was registered: −0.73 and +1.61 (pooled +0.44). Replacing B with B2 would have raised power to about 0.88. It was **not** done, because that would swap a committed test for one whose development value looks better.

**Cost.** Power falls from 0.75–0.76 to 0.68–0.69 at the pooled development estimates.

**Also added.** The rebuild's four clarifications, none of which changes a number or a verdict:
- the norm's shrinkage weight and shift formula;
- that looks exclude the foul;
- which rows each contrast is fitted on;
- the definition of an earlier two-strike foul.

The adversary's tight-cell reading (a truer size nearer −5) is recorded under Power.
