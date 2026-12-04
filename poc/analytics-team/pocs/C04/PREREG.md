# C04 pre-registration: running from a pitch (the retreat)

Written 4 December 2026, before any judge data was opened. Developed on Statcast 2023 and 2024 only. No 2025 or 2026 file was opened by this build, and the screen's probe ran on 2023 and 2024 only. The code under `poc/analytics-team/pocs/C04/` is frozen as committed by the lead.

Freshness: fresh on 2026 and on 2025. No first-pass test judged pitch usage after an event. C05 ("the fear tax") uses the same home-run versus loud-out trigger from the hitter's side, so a pass for both is not two independent discoveries.

## Claim

After a pitch is hit for a home run, the pitcher throws that pitch group less over his next 15 pitches than after an equally hard-hit out, by at least 3 usage points.

This is a league behaviour fact, a Describe-class claim. It says nothing about any one pitcher, and nothing about whether hitters profit.

## Metric

Everything below is computed by `retreat.py`; `judge.py` calls it unchanged.

**Pitch groups** (`GROUP` from `poc/analytics/lib/pitches.py`):

- Fastball: FF, SI, FC, FA.
- Breaking: SL, ST, SV, CU, KC, CS.
- Off-speed: CH, FS, FO, SC, KN, EP.

Other pitch types are dropped from every count.

**Trigger** (`find_triggers`): the last pitch of a plate appearance (PA) that meets all of these:

- exit speed 100 mph or more;
- launch angle 15 to 45 degrees;
- 0 or 1 out at the start of the PA;
- event `home_run` (treated), or one of `field_out`, `sac_fly`, `double_play`, `sac_fly_double_play`, `triple_play`, `force_out` or `grounded_into_double_play` (the loud-out placebo arm).

Group g is the trigger pitch's group.

**Matching** (`restrict`, `cell_weights`):

- Cells are 2 mph of exit speed by 3 degrees of launch angle; the spray version adds the spray bin.
- Only the cells listed in `frozen/cells_nospray.csv` (54 cells) or `frozen/cells_spray.csv` (114 cells) are kept. In each, the pooled 2023–2024 home-run rate is strictly between 2% and 98%.
- Loud outs are reweighted to the home runs' cell mix; a cell missing either arm gets weight 0.

**Spray bin** (`spray_bin`):

- Angle = atan2(hc_x - 125.42, 198.27 - hc_y).
- Pull: below -15 degrees for a right-handed batter, above +15 for a left-handed one.
- Centre: within 15 degrees.
- Opposite field: otherwise.

**His next 15 pitches** (`window_stats`):

- The next 15 grouped pitches thrown by the same pitcher in the same game after the trigger pitch, ordered by game, PA index and pitch number.
- Fewer if he leaves; a trigger with none is dropped.
- In the 2026 extract: rows with the same `game_pk` and `pitcher`, `pitch_n` > 0, after the trigger row in (`at_bat`, `pitch_n`) order, with `pitch_type` in the groups above.

**Usage deviation of a pitch** (`usage_norm`): [pitch is in group g] minus his expected share of g. That expected share is the sum of two parts, both from earlier days only.

1. **His own share** of g in this count (balls, strikes) and batter side:
   - over earlier days of this season and all of last season;
   - fading with a 32-day half-life, with last season's final day placed one day before this season's first;
   - shrunk to the league share for that count and side with 50 pitches.
2. **The league base-out shift:** the league share of g by count, outs and bases at the start of the PA, minus its share by count. Earlier days only, shrunk to zero with 200 pitches.

**Outcome per trigger:** the mean usage deviation over the post window (`post_dev`).

**Covariates** (`design`):

- **Pre-trigger usage** (`pre_dev`): the mean usage deviation over his previous 15 grouped pitches in the game, excluding the trigger's PA. It is 0 when there are none, with an indicator for that case.
- **Score margin after the trigger play,** from the pitching side, in bins: -3 or less, -2 to -1, 0, 1 to 2, 3 or more.
- **His grouped pitch count** through the trigger, in bins: under 25, 25–49, 50–74, 75–99, 100 or more.
- **Park** fixed effects.
- **Pitch-group** fixed effects, with no intercept.

**Estimator** (`retreat_coef`):

- Weighted least squares of `post_dev` on the home-run indicator plus the covariates.
- Weight = cell weight × pitches in the post window.
- The tested number is the home-run coefficient × 100, in usage points.

## Data for the judge

### Primary judge, 2026

**Files:**

- `statsapi_1_2026/*.parquet`, read by `retreat._statsapi`.
- Last season's usage norm reads the 2025 Savant export: `pitch_type`, count, side, outs and bases only, no outcome. The lead should know that the 2026 run opens 2025 pitch types. Leaving out last season moved the 2024 development estimate by only 0.07 points (-4.81 to -4.74).

How each needed column exists in the 2026 extract:

| Need | 2026 column | How |
|---|---|---|
| Pitch group | `pitch_type` (Stats API type code, same codes as Savant) | Mapped by `GROUP`; untyped pitches dropped |
| Trigger contact | `ls`, `la` (hitData on the in-play pitch) | As is |
| Home run or out | `event` (eventType, same snake_case codes as Savant `events`) | Read on the row with `last` true |
| His next 15 pitches | `game_pk`, `pitcher`, `at_bat`, `pitch_n` | As described under Metric |
| Count, side | `balls`, `strikes`, `stand` | As is |
| Outs and bases at PA start | `outs_end`, `on1`–`on3` (post-play) | The previous play's values in the same half-inning (including `pitch_n` 0 plays); 0 outs and empty bases at a half's start, a runner on second at the start of an extra half-inning |
| Score margin | `rbi`, `top` | Cumulative RBI by team (see the note below) |
| Park | `venue` | As is |
| Result class (secondaries) | `call` | Mapped by `API_CLS` |
| Spray | none (`hc_x` and `hc_y` are 0% filled) | So 2026 is judged on the **no-spray version** |
| Run value (secondaries) | none (`dre` is 0% filled) | Every season uses the frozen context-neutral table `frozen/rv_table.csv` (see below) |

**Score-margin note:** cumulative RBI misses runs that score without an RBI (errors, wild pitches, double plays). It feeds only a covariate. In development, dropping the margin entirely moved the estimate by 0.0 to 0.4 points.

**Dry-run proof** that this branch works: `emulate_statsapi.py` rebuilt 2024 in the extract's exact layout.

- `_statsapi` reproduced outs and bases at PA start for 99.999% of pitches; the 9 misses were all in extra innings.
- The judge gave -4.81 [-6.78, -2.94] through the Stats API branch, against -4.81 [-6.78, -2.92] through the Savant branch.

**What makes a run VOID** (the judge prints the checks first):

- fewer than 1,000 home-run triggers in the frozen cells;
- an extract missing a file;
- or launch speed filled on under about 90% of in-play last pitches (development: 99.7%).

A VOID run is neither a pass nor a fail; the lead decides whether to re-fetch.

### Second judge, 2025

- **Data:** the full Savant export, judged on the **spray version** (frozen spray cells).
- **Last season:** 2024 Savant.
- `judge.py` refuses to run (VOID) if spray is filled on under 90% of triggers.

## Primary test

**Test A on 2026 (no spray).** Pass when the home-run coefficient is **at most -3.0 usage points**, and its 95% game-bootstrap interval **excludes zero** (upper end below 0).

The interval comes from 1,000 draws of games with replacement, seed 4. Cell weights are recomputed in each draw, and the interval is the 2.5th to 97.5th percentile.

**Second judge, 2025 (spray version):** the same pass mark and interval rule.

## Power

The development estimate (pooled 2023–2024, no spray) is -4.59; one season's bootstrap SD is 0.865 points.

- If the truth equals -4.59, one season passes with probability 0.97 (normal approximation). The "point at or below -3" condition binds; the interval condition is never the limit.
- Sensitivity:
  - truth -4.0: 0.88;
  - truth -3.5: 0.72;
  - truth -3.0: 0.50.
- Spray version on 2025: development -5.20, SD 0.862, power 0.995.

If 2026 has about 10% fewer triggers (lower launch-speed fill), the SD rises by about 5%, and power at -4.59 stays about 0.96.

## Secondary reads (not judged)

1. **S1, test B: is the retreat justified?** The run value of the group-g pitches he still throws in the window, home run minus loud out.
   - Runs per 100 pitches, batting side, from the frozen context-neutral table: the mean Savant `delta_run_exp` per (balls, strikes, result class, PA event) over 2023–2024.
   - Pitch-weighted: weight = cell weight × group-g pitches in the window.
   - Readings:
     - Positive, interval above 0: the home run carried information, the hitters do better on that pitch afterwards, and the retreat is at least partly rational.
     - Interval covering 0: no evidence the homered pitch got worse, so the retreat looks like an over-reaction that costs about nothing. It could also hide information too small for one season (one-season SD about 0.5 runs per 100).
     - Negative, interval below 0: the pitch was, if anything, better afterwards, so running from it was a mistake.

     The callout may only say "even when it was only bad luck" after a reading of "covering 0" or "negative".
2. **S2, pitcher state after a home run** (Carleton 2014's question): the run value of all pitches in the window, same weights. It is not the cost of the retreat, which can be worth at most about 0.15 runs per 100 pitches.
3. **S3, group split:** test A within fastball, breaking and off-speed triggers.

Also reported as a robustness row: test A on triggers with a full 15-pitch window.

## Placebos and negative controls

Each must show **|estimate| ≤ 2.0 usage points with an interval covering 0**. If either fails, the primary is read as confounded whatever its number.

- **P1, pre-trend:** usage deviation of group g in his 15 pitches before the trigger's PA, home run minus loud out.
  - Development: -0.06 (2024), -0.28 (2023), -0.12 pooled.
- **P2, the other team's pitchers:** their usage of group g, against their own norms, over the next 15 pitches the other team throws after the trigger. They share the park, the night and the score change, but no home run was hit off them.
  - Development: +0.81 (2024), +1.08 (2023), +0.97 pooled [-0.06, +2.00].

The 2.0 limit was set after seeing these development values; it is disclosed here as such.

## Variants tried in development

The frozen specification was written before any development result, except for the placebo limit above. In total there were **17 versions of test A**, each on 2023, 2024 and pooled:

- the no-spray and spray main versions;
- unadjusted weighted differences (2);
- full-window subsets (2);
- dropping each of four covariate blocks (4);
- the group split (6);
- the norm without last season (1, on 2024).

Alongside them:

- **Placebos:** 4 runs, plus one negative control that failed by construction. "Loud sac fly against other loud out with a runner on third" had only 1 to 4 control rows, because nearly every loud fly with a runner on third is a sac fly; it is not frozen.
- **Secondaries:** 4 runs, plus 8 checks of test B's metric and weighting (Statcast's base-out-adjusted run value against the frozen table, pitch-weighted against per-trigger).

The screen's probe ran 5 cuts by 2 seasons before this build. Every test A version on every development season had an interval below zero, between -3.27 and -7.33 points (the smallest groups are the noisiest).

## What each outcome would mean

- **PASS, placebos clean:** confirmed on an unseen season. Pitchers throw a homered pitch group about 3 to 5 points less over the next 15 pitches than after an equally loud out. It is a behaviour fact ("pitchers usually run from the pitch that got hit"), not a forecast of runs. With S1, it supports the matching callout wording above.
- **PASS, a placebo not clean:** the shift is real but not shown to be about the home run. Report it as "Describe, possibly confounded", with no callout.
- **FAIL, estimate between -3 and 0 with the interval below 0:** a retreat exists but is smaller than claimed. Report the number and keep it as Describe, without the "at least 3 points" claim.
- **FAIL, interval touching zero:** not confirmed. Report the null plainly; development may have been a two-season accident, or 2026 behaviour changed.
- **Describe (any result):** none of this predicts runs. Development S1 and S2 are both about zero. The honest product line is "true, but not a forecast": a fact a broadcast can state, never a number that predicts the rest of the game.
- **Never** a per-pitcher retreat number. There are about 20 triggers per pitcher-season, and no split-half reliability is expected (the screen's rule 7).

## Judge commands

Run from the worktree root (`/home/user/baseball-theater/.claude/worktrees/poc-analytics-team`), on one core:

```bash
# primary, 2026 (Stats API extract; no spray)
python3 poc/analytics-team/pocs/C04/judge.py 2026 --version nospray
# second judge, 2025 (full Statcast; spray)
python3 poc/analytics-team/pocs/C04/judge.py 2025 --version spray
```

Each prints the data checks, test A, the robustness row, S1 to S3, P1 and P2, and a final line: `RESULT PASS` or `RESULT FAIL` with the estimate, interval and placebo status (or `VOID` with the reason). About a minute each, under 1.2 GB.

The dry runs on development seasons, all ending `RESULT PASS` (saved in `scratch/dryrun.txt`):

```bash
python3 poc/analytics-team/pocs/C04/judge.py 2024 --version nospray
python3 poc/analytics-team/pocs/C04/emulate_statsapi.py 2024
python3 poc/analytics-team/pocs/C04/judge.py 2024 --version nospray --statsapi-dir poc/analytics-team/pocs/C04/scratch/statsapi_emul_2024
python3 poc/analytics-team/pocs/C04/judge.py 2023 --version spray
```
