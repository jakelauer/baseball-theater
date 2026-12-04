# C04 pre-registration: running from a pitch (the retreat)

Written 4 December 2026, before any judge data was opened. Developed on Statcast 2023 and 2024 only. No 2025 or 2026 file was opened by this build, its verification or the screen's probe.

Revised the same day after the build verification: the blind rebuild agreed (`verify/C04/REBUILD.md`), and the build adversary returned FIX-BEFORE-JUDGING (`verify/C04/ATTACK.md`). Its four fixes, the rebuild's wording fixes, and a non-gating pitcher-cluster read are applied below. Each is marked "(verification fix)".

The code under `poc/analytics-team/pocs/C04/` is frozen as committed by the lead. `retreat.py` is byte-identical to its first frozen version (sha256 `f93dbf85…`, which R01's judge checks). Every fix lives in `judge_fixes.py` and `judge.py`.

Freshness: fresh on 2026 and on 2025. No first-pass test judged pitch usage after an event. C05 ("the fear tax") uses the same home-run versus loud-out trigger from the hitter's side, so a pass for both is not two independent discoveries.

## Claim

After a pitch is hit for a home run, the pitcher throws that pitch group less over his next 15 pitches than after an equally hard-hit out, by at least 3 usage points.

This is a league behaviour fact, a Describe-class claim. It says nothing about any one pitcher, and nothing about whether hitters profit.

## Metric

Calculations live in `retreat.py`, frozen and unchanged, and in `judge_fixes.py`. `judge.py` runs them.

**Pitch groups** (`GROUP` from `poc/analytics/lib/pitches.py`):

- Fastball: FF, SI, FC, FA.
- Breaking: SL, ST, SV, CU, KC, CS.
- Off-speed: CH, FS, FO, SC, KN, EP.

Other pitch types are dropped from every count.

**Trigger** (`retreat.find_triggers`): the last pitch of a plate appearance (PA) that meets all of these:

- exit speed 100 mph or more;
- launch angle 15 to 45 degrees;
- 0 or 1 out at the start of the PA;
- event `home_run` (treated), or one of `field_out`, `sac_fly`, `double_play`, `sac_fly_double_play`, `triple_play`, `force_out` or `grounded_into_double_play` (the loud-out placebo arm).

Group g is the trigger pitch's group.

**Matching cells** (verification fix; `judge_fixes.load_cells`, `retreat.restrict`, `retreat.cell_weights`):

- **Bins:** a cell is floor(exit speed / 2) × floor(launch angle / 3). The spray version adds the spray bin.
- **Denominator:** a cell's home-run rate is home runs divided by all triggers in that cell: home runs plus loud outs, 0 or 1 out, 100 mph or more, 15 to 45 degrees, and for the spray file only triggers with a spray bin. It is pooled over 2023–2024 and counted *before* dropping triggers with an empty window. The rates are stored in `frozen/cells_nospray.csv` and `frozen/cells_spray.csv` (column `hr_rate`).
- **The no-spray primary (2026)** keeps only cells whose pooled 2023–2024 home-run rate is strictly between 10% and 90%. That is at most 9 units of loud-out weight per home run. The 2–98% set, the original freeze, is reported as robustness.
- **The spray version (2025)** keeps the frozen 2–98% spray cells. The adversary found its leave-heaviest-out trace stable and trimming no help there.
- **Reweighting:** loud outs are reweighted to the home runs' cell mix. A home run weighs 1. A loud out weighs (home runs in its cell) / (loud outs in its cell), counted on the analysis sample and recomputed in every bootstrap draw. A cell missing either arm weighs 0.

**Spray bin** (`retreat.spray_bin`):

- Angle = atan2(hc_x - 125.42, 198.27 - hc_y).
- Pull: below -15 degrees for a right-handed batter, above +15 for a left-handed one.
- Centre: within 15 degrees.
- Opposite field: otherwise.

**His next 15 pitches** (`retreat.window_stats`):

- The next 15 grouped pitches thrown by the same pitcher in the same game after the trigger pitch, ordered by game, PA index and pitch number.
- Fewer if he leaves; a trigger with none is dropped.
- In the 2026 extract: rows with the same `game_pk` and `pitcher`, `pitch_n` > 0, after the trigger row in (`at_bat`, `pitch_n`) order, with `pitch_type` in the groups above.

**Usage deviation of a pitch** (`retreat.usage_norm`): [pitch is in group g] minus his expected share of g. That expected share is the sum of two parts, both from earlier days only.

1. **His own share** of g in this count and batter side:
   - over earlier days of this season and all of last season;
   - fading with a 32-day half-life;
   - shrunk to the league share for that count and side with 50 pitches. That league target is undecayed: earlier days of this season plus all of last season.
2. **The league base-out shift:** the league share of g by count, outs and bases at the start of the PA, minus its share by count (balls and strikes, no batter side). It uses the same undecayed window and is shrunk to zero as n / (n + 200).

**Outcome per trigger:** the mean usage deviation over the post window (`post_dev`).

**Covariates** (`retreat.design`):

- **Pre-trigger usage:** the mean usage deviation over his previous 15 grouped pitches before the trigger PA's first pitch. It is 0 when there are none, with an indicator for that case.
- **Score margin after the trigger play,** from the pitching side, in bins: -3 or less, -2 to -1, 0, 1 to 2, 3 or more.
- **His grouped pitch count** through the trigger, including the trigger pitch, in bins: under 25, 25–49, 50–74, 75–99, 100 or more.
- **Park** fixed effects.
- **Pitch-group** fixed effects, with no intercept.

**Estimator** (`retreat.retreat_coef`):

- Weighted least squares on the home-run indicator plus the covariates.
- Weight = cell weight × pitches in the post window.
- The tested number is the home-run coefficient × 100, in usage points.

## Data for the judge

### Primary judge, 2026

**Files:**

- `statsapi_1_2026/*.parquet`, read by `retreat._statsapi`.
- Last season's usage norm reads the 2025 Savant export: pitch type, count, side, outs and bases only, no outcome. The lead should know that the 2026 run opens 2025 pitch types. Leaving out last season moved the 2024 development estimate by only 0.07 points.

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
| Spray | none | So 2026 is judged on the **no-spray version** |
| Run value (secondaries) | none | Every season uses the frozen table `frozen/rv_table.csv` |

**Score-margin note:** cumulative RBI misses runs without an RBI. It feeds only a covariate; dropping the margin entirely moved the development estimate by 0.1 to 0.2 points.

**Dry-run evidence for the Stats API branch** (verification fix):

- `emulate_statsapi.py` rebuilt 2024 in the extract's layout. On it, `_statsapi` reproduced outs and bases at PA start for 99.999% of pitches. That agreement is **true by construction**: the emulator writes each play's post-play state as the next PA's starting state, so it proves the code is consistent, not that the real fields agree.
- The real `outs_end` and `postOn*` fields differ from the development definition only when a runner is put out or moves before the first pitch of a PA. That happens in at most 0.33% of PAs (2024's share of PAs whose outs change within the PA), which is negligible for a 0-or-1-out filter.
- The adversary's closer emulation passed under every perturbation it tried: end-of-PA pitcher, stale counts after automatic calls, unrounded angles, and label noise. Test A ranged from -4.04 to -4.99 on the 2–98% cells and moved less on the trimmed ones.

**What makes a run VOID** (the judge prints the checks first):

- fewer than 1,000 home-run triggers in the cells;
- a missing extract;
- launch speed filled on under 90% of in-play last pitches (development: 99.7%);
- **more than 2% of thrown pitches with a pitch type outside `GROUP`** (verification fix; `judge_fixes.type_check`). "Thrown" excludes automatic calls (Stats API `call` V or A; Savant descriptions starting "automatic"). The judge prints the share and the five commonest codes. Development: 0.05% (2024) and 0.04% (2023), mostly untyped and `PO`.

A VOID run is neither a pass nor a fail; the lead decides whether to re-fetch.

### Second judge, 2025

- **Data:** the full Savant export, judged on the **spray version** (frozen 2–98% spray cells).
- **Last season:** 2024 Savant.
- **VOID rules:** the same, plus spray filled on under 90% of triggers.

## Primary test

**Test A on 2026 (no spray, 10–90% cells).** Pass when the home-run coefficient is **at most -3.0 usage points**, and its 95% game-bootstrap interval **excludes zero** (upper end below 0).

**The bootstrap** (verification fix: named): `judge_fixes.cluster_boot(..., cluster="game_pk")`, which is the same procedure as `retreat.game_boot`.

- Generator `numpy.random.default_rng(4)`; 1,000 draws.
- Each draw takes `rng.integers(0, n_games, n_games)` games with replacement and turns them into row multiplicities with `np.bincount`.
- The estimator recomputes the cell weights under those multiplicities.
- The interval runs from the 2.5th to the 97.5th percentile.

**A pitcher-cluster interval** (verification fix) is printed beside the game-bootstrap one, from the same call with `cluster="pitcher"`. It is a **non-gating read**.

**Second judge, 2025 (spray version):** the same pass mark and interval rule.

## Power

The development estimate (pooled 2023–2024, no spray, 10–90% cells) is **-4.78** [-5.79, -3.82]: 2023 -4.68, 2024 -4.70. One season's game-bootstrap SD averages 0.75.

- If the truth equals -4.78, one season passes with probability **0.99** (normal approximation).
- Sensitivity:
  - truth -4.0: 0.91;
  - truth -3.5: 0.75;
  - truth -3.0: 0.50.
- The pitcher-cluster SD (0.74) gives the same power.
- Spray version on 2025: development -5.20, SD 0.86, power 0.995.

## Robustness rows (reported, not judged)

On the judge season, `judge.py` prints:

- the pitcher-cluster interval;
- the loud-out arm's Kish effective sample, (Σw)² / Σw², with w = cell weight × window pitches;
- test A after leaving out the 10 loud outs with the largest weight (cell weight × window pitches), with cell weights recomputed;
- test A on the frozen 2–98% cells, and that set's effective sample (no-spray judge only);
- test A on triggers with a full 15-pitch window.

A PASS that the leave-10-heaviest-out row does not repeat (that row above -3.0) is reported as fragile.

## Secondary reads (not judged)

1. **S1, test B: is the retreat justified?** The run value of the group-g pitches he still throws in the window, home run minus loud out.
   - Runs per 100 pitches, batting side, from the frozen context-neutral table: the mean Savant `delta_run_exp` per (balls, strikes, result class, PA event) over 2023–2024.
   - A cell-weighted difference of means, weight = cell weight × group-g pitches in the window, with no covariates.
   - Readings:
     - Positive, interval above 0: the home run carried information, and the retreat is at least partly rational.
     - Interval covering 0: no evidence the homered pitch got worse, so the retreat looks like an over-reaction that costs about nothing. It could also hide a loss too small for one season (one-season SD about 0.4 runs per 100).
     - Negative, interval below 0: running from the pitch was a mistake.

     The callout may only say "even when it was only bad luck" after a reading of "covering 0" or "negative".
2. **S2, pitcher state after a home run** (Carleton 2014's question): the run value of all pitches in the window, the same kind of difference, weight = cell weight × window pitches. It is not the cost of the retreat.
3. **S3, group split:** test A within fastball, breaking and off-speed triggers.

## Placebos and negative controls

Both are **cell-weighted differences of means** (`retreat.wdiff`), home run minus loud out, with **no covariates at all**: no regression, no group effects. The rebuild found this unstated (verification fix).

- **Pitch-weighted:** weight = cell weight × the pitches in that placebo's own window.
- **Sample:** triggers in the judge's primary cells (10–90% for no-spray, 2–98% spray) with at least one pitch in that window.
- **Cell weights** are recomputed on that sample.
- **Interval:** the same game bootstrap.

| Placebo | Outcome | Weight |
|---|---|---|
| P1, pre-trend | Usage deviation of group g in his 15 grouped pitches before the trigger PA's first pitch, same game | Cell weight × pitches in that pre-window |
| P2, the other team's pitchers | Their usage deviation of group g, each pitch against its own pitcher's norm, over the other team's next 15 grouped pitches with a later PA index. They share the park, the night and the score change, but no home run was hit off them. | Cell weight × pitches in that window |

**Rule** (verification fix: one-sided, toward the direction that could fake a retreat): **a placebo is not clean if its estimate is -2.0 or lower, or its interval lies entirely below 0.** If either placebo is not clean, the primary is read as confounded whatever its number. A positive placebo (throwing *more* of g) cannot explain a negative retreat, so it does not fail the rule.

The limit of 2.0 was set after seeing the original development placebos, and the one-sided form was adopted on the adversary's report.

Disclosure: under the trimmed cells, 2024 P2 is +1.32 [+0.12, +2.60], entirely above zero. It is clean under this rule, but it would have failed the original two-sided rule.

Development values under the judge's cells:

| | 2023 | 2024 | Pooled |
|---|---|---|---|
| P1, no spray 10–90% | +0.39 [-1.27, +1.96] | +0.15 [-1.24, +1.69] | +0.31 [-0.68, +1.44] |
| P2, no spray 10–90% | +0.70 [-0.58, +2.14] | +1.32 [+0.12, +2.60] | +0.94 [+0.05, +1.81] |
| P1, spray | -1.41 [-3.45, +1.08] | -0.53 [-2.38, +1.40] | -0.64 [-2.05, +0.89] |
| P2, spray | +0.09 [-1.76, +2.01] | +0.56 [-1.38, +2.66] | -0.16 [-1.61, +1.23] |

## Variants tried in development

The original freeze was written before any development result, except the placebo limit. **19 versions of test A**, each on 2023, 2024 and pooled:

- the no-spray 2–98% and spray main versions;
- unadjusted weighted differences (2);
- full-window subsets (2);
- dropping each of four covariate blocks (4);
- the group split (6);
- the norm without last season (1);
- **the 10–90% trimmed primary, added after verification (1);**
- **leaving out the 10 heaviest loud outs (1).**

The trimmed primary's own robustness rows (full window, four covariate drops, the group split) repeat those versions on the new cells.

Tried by the adversary, not by this build: 5–95% and 20–80% trims (-4.5 to -5.3), and window, starter/reliever and outs splits (-2.95 to -6.28).

Alongside them:

- **Placebos:** 4 runs, plus one negative control that failed by construction (loud sac fly against other loud out with a runner on third; only 1 to 4 control rows), not frozen.
- **Secondaries:** 4 runs, plus 8 checks of test B's metric and weighting.
- **Pitcher-cluster reads:** 1.

The screen's probe ran 5 cuts by 2 seasons before this build.

On the 10–90% cells, every development row's interval is below zero, between -3.81 and -8.82 (the off-speed group is smallest and noisiest). On the 2–98% cells, the one fragile row is 2024 leave-10-heaviest-out: -2.82 [-5.79, -1.66]. That fragility is the reason for the trim.

## What each outcome would mean

- **PASS, placebos clean:** confirmed on an unseen season. Pitchers throw a homered pitch group about 3 to 5 points less over the next 15 pitches than after an equally loud out. It is a behaviour fact ("pitchers usually run from the pitch that got hit"), not a forecast of runs. If the leave-10-heaviest-out row is above -3.0, the PASS is reported as fragile.
- **PASS, a placebo not clean:** the shift is real but not shown to be about the home run. Report it as "Describe, possibly confounded", with no callout.
- **FAIL, estimate between -3 and 0 with the interval below 0:** a retreat exists but is smaller than claimed. Keep it as Describe, without the "at least 3 points" claim.
- **FAIL, interval touching zero:** not confirmed. Report the null plainly.
- **Describe (any result):** none of this predicts runs. Development S1 and S2 are both about zero. "True, but not a forecast."
- **Never** a per-pitcher retreat number. There are about 20 triggers per pitcher-season, and no split-half reliability is expected.

## Judge commands

Run from the worktree root (`/home/user/baseball-theater/.claude/worktrees/poc-analytics-team`), on one core:

```bash
# primary, 2026 (Stats API extract; no spray; 10-90% cells)
python3 poc/analytics-team/pocs/C04/judge.py 2026 --version nospray
# second judge, 2025 (full Statcast; spray; frozen 2-98% spray cells)
python3 poc/analytics-team/pocs/C04/judge.py 2025 --version spray
```

Each prints the data checks (pitch-type coverage included), test A, the robustness and weight rows, S1 to S3, P1 and P2, and a final line: `RESULT PASS` or `RESULT FAIL` with the estimate, interval and placebo status (or `VOID` with the reason). About 1.5 minutes each, under 1.3 GB.

The dry runs after the fixes, on development seasons, all ending `RESULT PASS` (saved in `scratch/dryrun.txt`):

| Command | Test A |
|---|---|
| `judge.py 2024 --version nospray` | -4.70 [-6.21, -3.34] |
| `emulate_statsapi.py 2024`, then `judge.py 2024 --version nospray --statsapi-dir poc/analytics-team/pocs/C04/scratch/statsapi_emul_2024` | -4.70 [-6.21, -3.35] |
| `judge.py 2023 --version spray` | -5.34 [-6.97, -3.70] |
