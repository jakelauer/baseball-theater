# R02 pre-registration: the long sit

Frozen on 2026-12-04, before anyone opens 2026 data. Judge season: **2026** (Stats API extract). Development used Statcast 2023 and 2024 only; no 2025 or 2026 file was opened. The lead commits this file with `r02.py` and `judge.py` before judging.

File fingerprints (first 16 hex characters of sha256): `r02.py` a672d72877795a32, `judge.py` 32eb1390097c9aa9. The judge does not use `emulate_statsapi.py` (102482b39e29de2a; changed from 1c144ae65b116270 by the F4 docstring note only, no code change) or `develop.py` (ce1b855469baaaf6); they are listed so the development record can be checked.

Spec: `round2/habits.md`, H7, with the binding changes in `round2/screen/R02.md`.

## Claim

When a pitcher's own team bats through a long half inning (28 or more pitches), his first fastball back is slower, measured against his own fastballs of the same type later in his other innings that game, than after a short half inning (12 or fewer pitches). The drop grows with the length of the sit (a negative dose slope; the bin means are printed, not judged).

This is a **descriptive fact**, like C04. It makes no claim that it explains or forecasts outcomes. The callout it supports, if the judge passes: "Your team's long rally costs your pitcher about half a mile per hour on his first fastball back, most of it gone within ten pitches."

### What it overturns, and what is not new

- **The prior null this overturns:** Max Marchi, "The Stats Go Marching In: Reaching Back for a Little Extra", Baseball Prospectus, 2012-05-25. He found "no correlation between fastball speed in the first at-bat of the inning and time spent resting while the team was hitting", with no numbers, sample size or interval [read by the R02 screen: https://www.baseballprospectus.com/?p=17140]. The claim here is "overturns a published null with a measured size", not "new".
- **Also not new:** pitchers throw slowest at the start of an inning (the same Marchi piece). Every arm here starts slow; the claim is only the extra drop after a long sit.
- **Runs, not speed:** Marchi's follow-up found the first batter of an inning does slightly better after a long bench time, about +0.012 runs over 20 minutes (SE 0.006), and judged it too small to act on [read by the R02 screen: https://www.baseballprospectus.com/?p=17505].
- **A different trigger:** Eric Seidman's pieces are about a pitcher coming back after his *own* 40-pitch inning, not his team's long turn at bat [read by the R02 screen: https://www.baseballprospectus.com/?p=7702 and https://baseballprospectus.com/?p=7641]. H7 cited `?p=7702` as the null; that was wrong.
- **Our own earlier null was about runs:** the value-discovery N7/X12 test found at most about 0.02 runs for a long rally [read: /home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/agents/brain-round2/RESULT.md, via the R02 screen].

### Freshness

This is not a near-copy of the first pass's "fastball speed today against his own normal", which was judged on 2026. That measure pooled speed over a stretch of the game to read a pitcher's form. This one is a within-game timing effect, measured inside one pitcher's game against his own mid-inning pitches, set off by his teammates' turn at bat. The 2026 season is fresh for it.

## Metric

Every step is one function in `poc/analytics-team/pocs/R02/r02.py`. The judge runs it unchanged.

1. **Rows** (`load_extract`, `speed_quality`, `thrown_pitches`). Read the extract. Drop any game where fewer than 90% of pitch rows (`pitch_n > 0`) have a speed (a tracking outage would make every half look short). A **thrown pitch** is a pitch row with a speed. Every count below is over thrown pitches, in game order (`at_bat`, then `pitch_n`). Automatic balls and strikes have no speed, so they never count, whether or not the 2026 extract carries them as rows. The tracking-outage guard counts untracked pitch rows. If the extract left them out, outage games would be kept. In 2024 that adds one long sit and leaves the primary at −0.570.
2. **Sit length** (`half_sits`, `sit_half`). The number of thrown pitches in the half inning in which his own team batted just before he pitches: the bottom of the previous inning if he pitches a top half, the top of the same inning if he pitches a bottom half. **Long** is 28 or more. **Short** is 12 or fewer.
3. **Pitcher-innings** (`pitcher_innings`). One row per pitcher per inning. Kept when he also pitched the previous inning of this game and faced the first batter of this half. Each row has his pitch count before the inning, his previous inning's length in thrown pitches, the sit, the sit after this inning, the sit before his previous inning, the runs in the sit half and his side's lead at his first pitch (capped at ±4).
4. **Score and lead** (`half_scores`). The extract has no score column. Runs per half are the sum of the plate-appearance `rbi` field (one row per plate appearance). RBI misses runs that score on errors, wild pitches and the like. The lead is used only as a matching cell, capped at ±4, and for the scoreless-sit secondary read. Development check V10: zeroing 10% of scoring plate appearances moves the primary by +0.01 and −0.02 mph.
5. **Fastballs** (`fastballs`). Four-seam (FF), sinker (SI) and cutter (FC). `k` is the pitch's index within his inning; k = 0 is his first pitch of the inning.
6. **Baseline** (`baseline_mid`). For each fastball: his mean speed for that pitch type on pitches with k ≥ 5 (his 6th pitch of an inning or later) in his **other** innings of the same game. At least 5 such pitches are needed, or the value is missing.
7. **Pitch-1 value** (`inning_values`, column `mid_p1`). His first pitch of the inning, if it is a fastball, minus its baseline, in mph. **Pitches 11–20 value** (`mid_late`): the mean of the same deviation over his fastballs with k from 10 to 19.
8. **Matching cell** (`cells`, full). Inning (capped at 7) × his pitch count before the inning (15-pitch bins, capped at 6) × his previous inning's length (8-pitch bins, capped at 4) × the lead at his first pitch (capped at ±4).
9. **Contrast** (`matched_diff`, `cellw`, `boot_diff`). The long-arm mean minus the short-arm mean, with the short arm reweighted to the long arm's cell mix. Long innings in a cell with no short innings are dropped (counted and printed). 95% interval: percentile bootstrap over games, 300 draws, seed 7.
10. **Dose slope** (`dose_slope`, `dose_bin`). Over **all** sit lengths, each pitcher-inning's sit is put in one of seven bins (≤9, 10–12, 13–17, 18–22, 23–27, 28–34, 35+) and given that bin's frozen representative length (7, 11, 15, 20, 25, 31, 40 pitches). The slope is the least-squares slope of `mid_p1` on that length, within matching cells (cell fixed effects), in mph per 10 pitches of sitting. Same game bootstrap.

## Data for the judge

- **Files:** `/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/statsapi_1_2026/*.parquet`, one file per final regular-season game, written by `poc/analytics/lib/fetch_statsapi_season.py`. The full raw feeds (`statsapi_raw_1_2026/`) are not used.
- **Columns read:** `game_pk`, `at_bat`, `pitch_n`, `inning`, `top`, `pitcher`, `pitch_type`, `speed`, `rbi`. Each is written by `rows_from_feed`:
  - `at_bat` is `about.atBatIndex` (game order); `pitch_n` counts `isPitch` events within the plate appearance, with a `pitch_n = 0` row for a plate appearance with no pitches;
  - `inning` and `top` (`isTopInning`) come from the play;
  - `pitcher` is the play's `matchup.pitcher`, so a mid-plate-appearance pitching change hands the whole plate appearance to the new pitcher. The development rebuild (`emulate_statsapi.py`) copies that, about 150 rows per season;
  - `pitch_type` is the MLBAM code, the same codes as Savant;
  - `speed` is `pitchData.startSpeed`. A constant offset from Savant's `release_speed` cancels, because every value is a difference within one pitcher in one game;
  - `rbi` is `result.rbi`, repeated on every row of the plate appearance.
- **If a column is missing or broken**, the judge stops with VOID, not PASS or FAIL:
  - fewer than 15% of halves with an RBI (development: 27–28%);
  - fewer than 90% of thrown pitches with a pitch type (development: 100%);
  - the share of rows in top halves outside 0.40–0.60 (development: 0.51);
  - fewer than 600 long-sit pitch-1 fastballs after matching (development: 993 and 971).

  A missing `speed` drops every game, which also ends in VOID.
- **The 2026 limits in NOTES.md do not bite here.** R02 needs no spray, xwOBA, run value, bat tracking, location or zone. It uses pitch events only, which is what the extract has.

## Primary test and pass marks (2026; all five required for PASS)

1. **Size.** Pitch 1, long minus short (`mid_p1`, full cell): the estimate is **between −0.80 and −0.30 mph**, and the 95% interval lies **entirely below −0.15** (so it excludes zero).
2. **Dose.** The dose slope is **negative**, with its 95% interval **entirely below zero**.
3. **Future-sit placebo.** The same contrast, with innings classed by the sit **after** this inning: the interval **includes zero** and the estimate is **within ±0.10**.
4. **Past-sit placebo.** The same contrast, with innings classed by the sit **before his previous inning**: the estimate is **no lower than −0.10** (that is, not in the claim's direction).
5. **Decay.** Pitches 11–20 of the inning (`mid_late`, full cell), long minus short: the estimate is **within ±0.10**.

The judge prints PASS only when all five are met. It also prints which marks were met, and whether marks 1–4 were all met. That second line is pre-registered here as a labelled reading, not a second pass mark (see "What each outcome would mean").

**Selection report** (required by the screen; not a mark). The return-rate gap (long minus short sit, among pitchers who finished their half and whose team took the field again) and the previous-inning speed anomaly of returners, long minus short. If the anomaly gap is beyond **±0.08 mph**, the judge flags the result as possibly selection-driven.

## Power

From 10,000 simulated judge seasons, each read drawn from a normal distribution with the development mean (2023 and 2024 averaged) and the development bootstrap SE:

| True effect | All five marks | Marks 1–4 | Mark 1 | Mark 2 | Mark 3 | Mark 4 | Mark 5 |
|---|---|---|---|---|---|---|---|
| As in development | **0.31** | 0.94 | 1.00 | 1.00 | 0.95 | 1.00 | **0.33** |
| 80% of development (ABS dead time) | 0.31 | 0.94 | 1.00 | 1.00 | 0.94 | 1.00 | 0.33 |
| 60% of development | 0.28 | 0.85 | 0.91 | 1.00 | 0.94 | 1.00 | 0.33 |

**Mark 5 limits the power.** In development, pitches 11–20 read −0.10 mph [−0.18, −0.03] in 2023 and −0.14 [−0.21, −0.06] in 2024. A small part of the drop lasts past pitch 10. The dry runs agree: 2023 meets all five marks (mark 5 at −0.099), and 2024 meets marks 1–4 and misses mark 5. The mark is the screen's, and it is binding, so it stays as written. A FAIL on mark 5 alone is the most likely single outcome. The lead should read the next section before committing.

## Secondary reads (labelled; not judged)

- **S1.** The first five pitches of the inning (k 0–4), in-game baseline, full cell. Development: −0.47 and −0.46 mph.
- **S2.** Pitch 1 against H7's original baseline, his mean for that pitch type in his previous inning, full cell. Development: −0.61 and −0.58.
- **S3.** Pitch 1 in scoreless sits only (no RBI in the sit half), full cell. Development: −0.52 and −0.42, with about 110 long sits.

## Placebos and negative controls

- **Future sit** (mark 3), and the result it must show: a null within ±0.10, with its interval covering zero. It shares the game, park, weather, tracking and opponent with the trigger, so it is the "night" control (NOTES.md). Development: −0.02 [−0.09, +0.05] and −0.00 [−0.09, +0.08].
- **Past sit** (mark 4), and the result it must show: not below −0.10. It is mainly a selection read. Its development reading sits at +0.14 because of the earlier return decision. So it would catch only a confound of about −0.25 mph or more in the claim's direction. The night control is mark 3. It cannot carry the claim, because sit lengths barely correlate from one inning to the next (r = 0.01). Development: **+0.15 [+0.08, +0.25] and +0.13 [+0.02, +0.24]**. That is opposite to the claim's direction. It is most likely the earlier return decision selecting durable pitchers: managers send back fewer pitchers after a long sit.
- **Pitches 11–20** (mark 5), and the result it must show: within ±0.10. This is the decay check.
- **Selection** (report): development return-rate gap −4.9 [−6.9, −3.0] and −3.8 [−6.0, −1.7] points. The returners' previous-inning anomaly gap is −0.02 [−0.06, +0.02] and +0.02 [−0.02, +0.06] mph. Managers do pull more pitchers after long sits, but the ones they send back were not unusually fast in the previous inning. So the selection does not reach the baseline.

The NOTES.md traps, one by one:

- **The night:** mark 3, the future sit, is the night control. Mark 4, the past sit, is mainly a selection read and would catch only a confound of about −0.25 mph or more (above).
- **Teammates:** the trigger is set by teammates, not by the pitcher.
- **Pull selection:** the selection report, the in-game baseline (which never uses the previous inning alone), and matching on pitch count and previous-inning length.
- **Adaptivity:** no exposure or whiff feedback is involved.
- **Mid-plate height:** no called pitches are involved.
- **The two-class norm rule:** the screen binds this build to an in-game, same-pitch-type baseline. It is a stricter norm than a 2–3-start half-life, because it removes the day's form entirely. It uses later innings of the same game. That is acceptable for a descriptive fact, not a forecast. Development V5, an earlier-innings-only baseline, gives −0.58 and −0.58.

## Variants tried in development

- **This build:** 37 numbers per season, all reported in `DEV-RESULT.md`:
  - the 5 marks;
  - 3 secondary reads;
  - 2 selection reads;
  - V1–V11 (14 numbers);
  - 10 decay diagnostics;
  - 3 mix diagnostics.
- **Before this build:** the R02 screen tried about 25 per season. H7 tried about 30 cuts across the habits lens.
- **Choices fixed by the screen before any development**, not by results: the arms, the matching cell, the baseline, the bootstrap and the five pass marks. Nothing was tuned to pass. The full matching cell makes the reads 0.03 to 0.10 mph more negative than H7's inning × pitch-count cell. That is why mark 5 is harder here than in H7's table. It was kept because the screen binds it.

## What each outcome would mean

- **PASS (all five).** Overturns Marchi's 2012 null with a measured size, in the pitch-clock era, on a season nothing was tuned on. The callout stands as written: about half a mile per hour on the first fastball back, most of it gone within ten pitches. Mark 5 passing does not show the drop is fully gone. In development, pitches 11–20 read −0.10 and −0.14 with intervals below zero, and with that residue mark 5 still passes about one time in three.
- **FAIL on mark 5 only (marks 1–4 met). This is the likeliest outcome.** The fact holds: the drop is real, about half a mile per hour, grows with the sit, and passes its placebos. But "gone within ten pitches" is false: a residue of about 0.1 mph lasts into pitches 11–20. The honest label is **Describe**: true, but not a forecast. The callout must drop or soften the decay clause, for example "most of it gone within ten pitches". This build pre-registers that reading here, and it may not be reworded after the judge runs.
- **FAIL on mark 1 by size (estimate between −0.30 and −0.15, interval below −0.15).** The effect is smaller in 2026. That fits the ABS caveat below. Describe it with the 2026 size; do not call it the development size.
- **FAIL on mark 1 by sign, or an interval reaching −0.15. Or mark 2.** The fact did not carry to 2026. Report it as failed.
- **FAIL on mark 3 (future placebo).** Something about the game, not the sit, drives the reading. Report it as confounded.
- **FAIL on mark 4 (past placebo below −0.10).** The selection or the night now runs in the claim's direction. Report it as confounded.
- **Selection flagged (anomaly gap beyond ±0.08).** Whatever the marks say, say the result may be driven by managers' choices.
- **VOID.** A column is missing or broken (see "Data for the judge"). Neither a pass nor a fail.
- **No value claim, in any outcome.** The "speed today" correction for sits is not run. The R02 screen showed it cannot pay off: about 0.04 mph averaged over a start's first 50 pitches. Had it been run, the pre-registered expectation would have been null: a gain in forecast skill under 0.002 log loss or wOBA error, against the alternative "fastball speed today against his own normal" with no sit correction.

## 2026 caveat: ABS challenges and the clock

The pitch count of a sit stands in for minutes. Savant's `sv_id` is empty in 2023, so there is no clock time. In 2026, ABS challenges add dead time without adding pitches. Any change to the pitch-clock rules does too. So the same pitch count may mean a longer sit, and the size per pitch of sitting may shrink a little. The band in mark 1 reaches up to −0.30, and power stays at 0.94 for marks 1–4 with the effect at 80% of development. The challenge time blurs the effect. It cannot create one.

## Judge command

Run from the worktree root (`/home/user/baseball-theater/.claude/worktrees/poc-analytics-team`):

```
python3 poc/analytics-team/pocs/R02/judge.py 2026
```

It prints the data checks, the five marks, the secondary reads and the selection report. The last line is `RESULT PASS` or `RESULT FAIL` with the numbers, or the run stops with `VOID: ...`. One core, under 1.5 GB, under a minute. Dry runs on development seasons:

- `python3 poc/analytics-team/pocs/R02/emulate_statsapi.py 2024`, then `python3 poc/analytics-team/pocs/R02/judge.py 2024`;
- 2023 printed `RESULT PASS`, 5/5;
- 2024 printed `RESULT FAIL`, 4/5, missing mark 5;
- splitting 2024 into one file per game, the 2026 layout, gave identical output.
