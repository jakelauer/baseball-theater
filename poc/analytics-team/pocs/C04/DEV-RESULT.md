# C04 development result: running from a pitch

Built 4 December 2026 on Statcast 2023 and 2024 regular seasons only. No 2025 or 2026 data was opened. The frozen test is in `PREREG.md`.

## In plain language

When a hitter crushes a pitch for a home run, the pitcher throws less of that kind of pitch for a while. To be precise:

- "That kind" means the pitch's group: fastball, breaking ball or off-speed.
- "For a while" means his next 15 pitches.

We compare against the same pitcher after a ball hit just as hard, at the same angle, that was caught. After the home run, he throws that pitch group about four and a half points less often. That is about one pitch fewer in fifteen.

The finding holds:

- in both seasons;
- for each pitch group;
- when the comparison also matches where the ball went (pulled, centre or opposite field).

Two checks come back empty, as they should if the home run causes the shift:

- in the 15 pitches *before* the home run, the two groups of pitchers threw that group equally often;
- the other team's pitchers, who share the park, the night and the new score, show no shift.

What the retreat does *not* do is change runs. The homered pitch, when he still throws it, does no worse than after a loud out, and his next 15 pitches overall do no worse either. So this is a true description of pitcher behaviour, not a forecast.

Terms used below:

- **Usage points:** percentage points of his pitches that are in the homered group, measured against his own expected share for that count, batter side and base-out state.
- **Loud out:** a batted-ball out at 100 mph or more and a launch angle of 15 to 45 degrees.

## After verification: the primary now uses trimmed cells

The build adversary (`verify/C04/ATTACK.md`) found a weak joint in the original no-spray primary.

- Cells with a home-run rate up to 98% let a single caught ball stand in for as many as 44 home runs.
- So a handful of loud outs carried the control arm. In 2024, leaving out the 10 heaviest moves the estimate from -4.81 to -2.82.
- The fix keeps only cells whose home-run rate is between 10% and 90%. It is now the frozen 2026 primary.

The centre barely moves, and the estimate stops depending on a few rows. All numbers below are from `dev_fixes.py`, with output in `scratch/dev_fixes_out.txt`.

| No spray, usage points | 2023 | 2024 | Pooled |
|---|---|---|---|
| **Primary, 10–90% cells** | **-4.68 [-6.15, -3.10]** | **-4.70 [-6.21, -3.34]** | **-4.78 [-5.79, -3.82]** |
| Same, pitcher-cluster interval (non-gating) | [-6.24, -3.30] | [-6.11, -3.26] | [-5.72, -3.79] |
| Loud-out effective sample (Kish) | 517 of 1,741 | 715 of 1,865 | 1,269 of 3,606 |
| Leave the 10 heaviest loud outs out | -5.08 | -4.78 | -4.66 |
| Original 2–98% cells | -4.29 | -4.81 | -4.59 |
| 2–98% effective sample | 359 of 2,302 | 331 of 2,351 | 713 of 4,653 |
| 2–98%, leave the 10 heaviest out | -4.57 | **-2.82** | -3.61 |
| 10–90%, full 15-pitch window only | -5.06 | -3.81 | -4.60 |
| 10–90%, without margin / park / pitch count / pre-usage | -4.57 / -4.95 / -4.61 / -4.73 | -4.52 / -4.73 / -4.69 / -4.58 | -4.59 / -4.89 / -4.69 / -4.74 |
| 10–90%, fastball / breaking / off-speed | -5.30 / -3.96 / -8.82 | -4.76 / -5.60 / -4.04 | -4.95 / -4.53 / -5.69 |
| P1 pre-trend (pitch-weighted, no covariates) | +0.39 | +0.15 | +0.31 |
| P2 other team (pitch-weighted, no covariates) | +0.70 | +1.32 [+0.12, +2.60] | +0.94 |
| S1 run value of group-g pitches, runs/100 | -0.10 | +0.22 | +0.07 |
| S2 run value of the whole window, runs/100 | +0.25 | +0.05 | +0.12 |

The spray version keeps the 2–98% spray cells. Its effective sample is small (188 and 245), but leaving out the 10 heaviest loud outs makes it more negative (-5.62 and -5.48), and the pitcher-cluster interval is about the same width.

**Power after the fix:**

- 0.99 at -4.78, with one season's SD 0.75;
- 0.91 at -4.0;
- 0.75 at -3.5.

**The other fixes:**

- The placebo rule is now one-sided: a placebo fails only at -2.0 or below, or with its interval entirely below 0. The 2024 P2 above is clean under this rule; it would have failed the old two-sided rule.
- The judge voids a season whose thrown pitches are more than 2% outside the pitch groups. Development: 0.05%.
- PREREG now names the placebos' exact weights, the cell denominator and the bootstrap call.

`retreat.py` is unchanged and byte-identical to its frozen version, because R01's judge checks it. The fixes are in `judge_fixes.py` and `judge.py`.

The sections below are the original development record, on the 2–98% cells.

## Sample

| | 2023 | 2024 |
|---|---|---|
| Grouped pitches | 717,626 | 709,171 |
| Triggers in the frozen no-spray cells with at least one later pitch (home run / loud out) | 2,814 / 2,302 | 2,574 / 2,351 |
| Same, spray-matched cells | 2,180 / 1,855 | 1,961 / 1,923 |

Triggers have 0 or 1 out at the start of the plate appearance. Intervals are 95% game-bootstrap percentiles (1,000 draws, seed 4; 300 for balance rows). There was no train/test split inside development. The cells and the run-value table were frozen from 2023 and 2024 pooled; the judge seasons are 2026 (primary) and 2025 (second).

## Table 1. Test A, the retreat (home run minus loud out, usage points)

| Version | 2023 | 2024 | Pooled |
|---|---|---|---|
| **Primary, no spray (the 2026 version)** | -4.29 [-5.96, -2.95] | -4.81 [-6.78, -2.92] | **-4.59 [-5.84, -3.54]** |
| **Spray-matched (the 2025 version)** | -5.34 [-6.97, -3.70] | -4.93 [-6.62, -3.19] | **-5.20 [-6.33, -3.87]** |
| No spray, unadjusted weighted difference | -4.15 | -4.39 | -4.26 |
| No spray, full 15-pitch window only | -4.51 | -4.88 | -4.64 |
| Spray, full 15-pitch window only | -5.29 | -3.33 | -4.48 |
| No spray, without the score margin | -4.30 | -4.42 | -4.42 |
| No spray, without park | -4.40 | -4.90 | -4.67 |
| No spray, without pitch count | -4.18 | -4.75 | -4.48 |
| No spray, without pre-trigger usage | -4.60 | -4.89 | -4.76 |
| No spray, fastball triggers | -4.39 | -5.09 | -4.61 |
| No spray, breaking-ball triggers | -3.87 | -5.94 | -4.38 |
| No spray, off-speed triggers | -7.33 | -3.69 | -5.15 |
| Norm without last season (2024 only) | n/a | -4.74 | n/a |

Every row's interval lies below zero, except the spray-matched breaking and off-speed splits in 2023 and the spray-matched off-speed split in 2024 (the smallest cells; upper ends +0.20, +0.86 and +1.04).

The screen's probe, which used a simpler norm and no regression, found -3.7 to -5.6 on the same seasons. This build agrees.

## Table 2. Placebos (expected near zero)

| Placebo | 2023 | 2024 | Pooled |
|---|---|---|---|
| P1: usage of group g in his 15 pitches *before* the trigger, no spray | -0.28 [-2.07, +1.40] | -0.06 [-1.69, +1.73] | -0.12 [-1.34, +1.02] |
| P1, spray-matched | -1.41 [-3.45, +1.08] | -0.53 [-2.38, +1.40] | -0.64 [-2.05, +0.89] |
| P2: the other team's next 15 pitches, group g, no spray | +1.08 [-0.33, +2.45] | +0.81 [-1.11, +2.75] | +0.97 [-0.06, +2.00] |
| P2, spray-matched | +0.09 [-1.76, +2.01] | +0.56 [-1.38, +2.66] | -0.16 [-1.61, +1.23] |

A third negative control was tried and failed by construction: a loud sac fly against another loud out with a runner on third. With a runner on third and fewer than two outs, almost every loud fly out *is* a sac fly, so only 1 to 4 control rows were left. It is reported as uninformative and not frozen.

## Table 3. Run value in the window (runs per 100 pitches, batting side; positive = hitters did better after the home run)

| Read | 2023 | 2024 | Pooled |
|---|---|---|---|
| S1 (test B): group-g pitches he still threw, no spray | -0.11 [-1.19, +0.83] | +0.16 [-0.79, +1.12] | -0.04 [-0.72, +0.70] |
| S1, spray-matched | +0.04 [-1.06, +1.03] | +0.43 [-0.80, +1.57] | +0.43 [-0.45, +1.08] |
| S2: all 15 pitches, no spray | +0.06 [-0.72, +0.76] | +0.15 [-0.45, +0.76] | +0.08 [-0.44, +0.61] |
| S2, spray-matched | +0.43 [-0.32, +1.09] | +0.05 [-0.56, +0.90] | +0.36 [-0.18, +0.82] |

How this compares with the screen: its probe found the homered pitch did worse after a home run, +2.1 runs per 100 pitches in 2024. That number depends on weighting, not on which run value is used. Weighted per *trigger*, giving a pitcher who threw one more slider as much weight as one who threw eight, the gap is:

- +0.7 to +1.6 runs per 100 pitches;
- the same with Statcast's base-out-adjusted run value or with the frozen context-neutral table;
- with intervals touching or crossing zero.

Weighted per *pitch*, which is the per-pitch question, it is about zero. So the frozen read is per pitch, and the "is the retreat justified?" question is honestly open: no evidence the pitch got worse, but no power to rule out a small real loss.

## Table 4. Balance between the arms (home run minus reweighted loud out)

| Quantity | No spray, pooled | Spray, pooled |
|---|---|---|
| Pulled share (points) | +50.2 [+47.8, +52.5] | +0.0 (matched) |
| Score margin after the play (runs, pitching side) | -1.36 | -1.46 |
| Pitch count at trigger | -2.6 | -2.2 |
| Pre-trigger usage of g (points) | -1.32 [-2.53, -0.08] | -0.91 [-2.22, +0.69] |
| Group-g whiff per swing tonight before (points) | -0.3 | -0.2 |
| Runners on at PA start (points) | +0.1 | -0.3 |
| Full 15-pitch window (points) | +2.5 | +4.5 |

- The score gap is mechanical: a home run scores. It is a covariate, and dropping it moves the estimate by 0.0 to 0.4 points.
- Adaptivity (pitchers lean on what earns whiffs) shows no imbalance: group g's whiff rate earlier tonight is the same in both arms.
- Without spray, home runs are pulled 50 points more often. Matching on spray makes the retreat slightly *larger*, so the 2026 version, which cannot match spray, is the conservative one.

## Power and pass mark (original 2–98% cells; see the top section for the trimmed primary: 0.99)

- **Pass mark:** a home-run coefficient of -3.0 usage points or lower, with the interval below zero.
- **One season's SD:** 0.865 points.
- **Power:** 0.97 at the pooled development estimate (-4.59). Sensitivity:
  - truth -4.0: 0.88;
  - truth -3.5: 0.72.
- **2025 spray version:** 0.995.

## Threats

1. **Missing spray in 2026.** Home runs are pulled far more often than loud outs, so a home run means the hitter was on time. The no-spray version mixes that information with luck. In development the no-spray retreat is the *smaller* one, but 2026's spray mix is unseen.
2. **2026 margin from RBI.** Runs without an RBI are missing. It feeds only a covariate, and its whole effect is at most 0.4 points.
3. **2026 launch-speed gaps.** The Stats API has no imputed exit speeds, and Savant fills some. If home runs and outs go untracked at different rates, the arms shift. The judge prints the fill rate and goes VOID under 90%.
4. **The 2026 norm reads 2025 pitch types.** No outcome is read. Leaving out last season changes the estimate by 0.07 points.
5. **Pull selection.** Managers pull pitchers after home runs. The full-window rows (-4.5 to -4.9 pooled) and the pitch-count covariate say this does not drive the result.
6. **It is a league fact only.** There are about 20 triggers per pitcher-season. No per-pitcher number is offered or licensed.
7. **Not independent of C05,** which uses the same trigger from the hitter's side.
8. **Forking paths are small.** All 17 test A versions on both seasons sit between -3.3 and -7.3, and the frozen primary was chosen before results. Only the placebo limit (2.0 points) was set after seeing the development placebos.

## Callout (if the 2026 judge passes)

> "That homer came off his slider. Pitchers usually throw less of a pitch for a while after it gets hit out, about one fewer in every fifteen, even compared with a ball hit just as hard that was caught."

Add "even when it was only bad luck" only if S1 on the judge season comes back covering zero or negative. Never say "he usually".

## Files

All paths are under `poc/analytics-team/pocs/C04/`:

- **`retreat.py`:** every calculation. It reuses `GROUP`, `SAV_CLS` and `API_CLS` from `poc/analytics/lib/pitches.py`, and `prior_cum` from `poc/analytics/lib/harness.py`.
- **`freeze.py`:** writes `frozen/cells_nospray.csv`, `frozen/cells_spray.csv` and `frozen/rv_table.csv`. These are our own derived league tables, small.
- **`dev.py`:** every development table above, printed to `scratch/dev_out.txt`.
- **`judge.py`:** the frozen test.
- **`judge_fixes.py`:** the verification fixes: trimmed cells, weight diagnostics, the pitch-type check and the cluster bootstrap. `retreat.py` stays unchanged.
- **`dev_fixes.py`:** the post-fix development table above.
- **`emulate_statsapi.py`:** rebuilds a development season in the 2026 extract's format, for the dry run.
