# R01 development result: the next-meeting retreat

Development seasons: Statcast 2023 and 2024 regular seasons. No 2025 or 2026 value was opened. Frozen contract: `PREREG.md`.

## In plain language

- **The finding.** A batter hits a ball hard in the air off a pitcher. The next time he comes up against that pitcher, he sees less of the pitch type he hit. The batters around him see nearly their usual mix.
- **The dose.** The harder he hit it, the bigger the drop, even when the ball was caught:
  - air outs under 80 mph: about zero;
  - air outs over 100 mph: about 6.8 points less of that pitch group.
- **Terms.**
  - "Points" means percentage points of pitch share, measured against what this pitcher normally throws in that count to that side.
  - "Him minus others" means the batter's own drop minus the drop for the two batters before and the two after him.
- **Ordered by result**, measured against a walk (a plate appearance that ends on a pitch group with no contact):
  - a single: about 5.5 points less;
  - a loud out: about 7.7 less;
  - a loud home run: about 11.7 less.
- **What it is.** It is a league habit, not a trait of particular pitchers: a pitcher's two random halves don't agree. It describes what pitchers do. It does not forecast runs.
- **Weak spot.** The cleanest version is the rematch's first pitch alone, which the batter can't influence. There the dose is about 4.8 points. That is real in both seasons, but it is noisy enough that in 2024 the interval only just touches zero. A one-season judge passes about 73% of the time even if the effect is exactly as large as in development.

## How R01 differs from C04

C04 (`pocs/C04/`, "running from a pitch") and R01 share the trigger idea, the pitch groups, the loader, the earlier-days norm and the spray bins. R01 imports C04's `retreat.py`, and the judge checks its hash.

| | C04 | R01 |
|---|---|---|
| Who | Anyone: the pitcher's next 15 pitches | The same batter's next meeting with this pitcher |
| When | Immediately after the trigger | A median of 30 pitches later (10th percentile 24). Under 0.1% of rematches start within 15 pitches, so the two windows barely overlap |
| Comparison | Home run minus an equally loud, reweighted out | "Him minus others" (batters around the rematch, same pitcher, same stretch of game), then arm against arm |
| Trigger contrast | Home run against loud out (the loud out is C04's zero) | Exit-speed dose among outs; result arms against a walk |
| Development headline | -4.6 points (home run minus loud out) | Dose gap -7.4 (whole rematch), -4.8 (first pitch); home run minus walk -11.7 |

**What R01 adds to C04:**

- **The loud out, C04's zero, carries a retreat of its own.** It is aimed at the batter who hit it, at his next meeting: about -7 points against a walk. C04's design can't see that.
- **A home run adds only a little on top of a loud out,** in the same cells and to the same field: -5.95 / -3.62 points. That is too noisy to separate in one season.
- **So the two studies fit together.** C04 finds the pitcher-wide, immediate, home-run-specific shift. R01 finds a later, batter-targeted shift that follows contact quality more than the result.

## Sample

| | 2023 | 2024 |
|---|---|---|
| Games | 2,430 | 2,429 |
| PA-ending pitches | 183,700 | 182,210 |
| Share of triggers with a rematch | 36.8% | 36.9% |
| Air outs (10–45 deg) with a rematch: under 80 / 80–90 / 90–100 / 100+ mph | 1,613 / 2,540 / 4,329 / 1,738 | 1,628 / 2,597 / 4,416 / 1,748 |
| Rematches: single / loud out / home run (loud) / walk / hit by pitch | 9,525 / 1,596 / 1,849 / 5,249 / 660 | 9,452 / 1,620 / 1,736 / 4,946 / 681 |

**Method notes:**

- Intervals are 95%, from a game bootstrap (300 draws, seed 7). There is no train/test split inside development; each season is reported on its own as a replication.
- The norm uses earlier days only. For 2023, no 2022 data exists, so early-2023 norms lean on the league share. 2024 also uses 2023.
- Runtime: about 15 seconds per season, peak memory 0.74 GB (2023) and 1.04 GB (2024), one core.

## Table 1. The dose: air outs only, "him minus others" in the rematch (points)

| Exit speed | 2023 whole rematch | 2023 first pitch | 2024 whole rematch | 2024 first pitch |
|---|---|---|---|---|
| Under 80 mph | +1.18 [-0.24, +2.64] | -1.10 [-3.56, +1.52] | +0.25 [-1.21, +1.84] | -1.53 [-4.12, +0.81] |
| 80–90 | +0.57 [-0.68, +1.64] | -1.62 [-3.66, +0.57] | +0.02 [-1.17, +1.07] | +0.11 [-2.07, +2.16] |
| 90–100 | -2.14 [-2.99, -1.15] | -2.89 [-4.29, -1.38] | -2.34 [-3.22, -1.41] | -4.07 [-5.67, -2.44] |
| 100+ | -6.86 [-8.45, -5.23] | -7.03 [-9.37, -4.65] | -6.68 [-7.99, -5.49] | -5.49 [-7.93, -3.19] |

The whole-rematch column falls in step in both seasons. The first-pitch column falls too, but less smoothly.

## Table 2. Test 1, the gap (100+ minus under 80), and its variants (points)

| Version | 2023 | 2024 |
|---|---|---|
| **T1a whole rematch, group-standardised (frozen)** | **-8.00 [-10.00, -5.92]** | **-6.75 [-8.98, -4.72]** |
| **T1b first pitch, group-standardised (frozen)** | **-5.77 [-9.23, -2.11]** | **-3.91 [-7.39, +0.07]** |
| Unstandardised (the probe's form), whole / first | -8.04 / -5.93 | -6.93 / -3.96 |
| Norm without C04's base-out shift, whole / first | -8.00 / -5.57 | -6.76 / -3.89 |
| "Others" = only the two adjacent batters, whole / first | -7.68 / -5.29 | -6.42 / -3.45 |
| Fastball triggers only, whole / first | -7.94 / -5.33 | -5.94 / -3.70 |
| Breaking triggers only, whole / first | -6.73 / -3.18 | -8.08 / -1.94 |
| Off-speed triggers only, whole / first | -10.98 / -13.67 | -8.68 / -8.25 |
| Frozen rule verdict | PASS | FAIL (T1b upper end +0.07) |

## Table 3. Test 2, the gradient: arm minus walk, whole rematch (points)

| Arm (pass mark) | 2023 | 2024 | Fastball (2023 / 2024) | Breaking | Off-speed |
|---|---|---|---|---|---|
| Single (≤ -4) | -5.74 [-6.70, -4.79] | -5.34 [-6.27, -4.26] | -7.11 / -5.81 | -2.53 / -3.38 | -5.65 / -6.69 |
| Loud out (≤ -5) | -8.12 [-9.96, -6.41] | -7.35 [-9.05, -5.72] | -9.28 / -8.42 | -4.59 / -4.51 | -9.11 / -6.55 |
| Home run, loud (≤ -8) | -12.22 [-13.68, -10.84] | -11.15 [-12.71, -9.63] | -11.60 / -10.70 | -11.93 / -10.26 | -16.48 / -15.88 |
| Swinging strikeout (descriptive) | +1.65 [+0.45, +2.75] | +1.94 [+0.82, +3.04] | -1.42 / -1.60 | +3.79 / +5.61 | +3.37 / +1.75 |
| Called strikeout (descriptive) | -0.37 [-1.72, +0.87] | -0.26 [-1.70, +0.94] | -2.68 / -1.77 | +5.21 / +3.42 | +2.43 / +0.83 |
| Weak out under 85 mph (descriptive) | +1.37 [+0.43, +2.54] | +1.78 [+0.91, +2.83] | -1.33 / -0.83 | +4.64 / +5.61 | +3.09 / +2.58 |

**Reading the table:**

- Every contact arm is negative in every group in both seasons. Test 2 passes in both.
- The "go back to what struck him out" pattern is real only for breaking and off-speed pitches. On fastballs, a strikeout or a weak out sits slightly *below* the walk. So it is not a general fact, as the screen warned.

## Table 4. Placebos and negative controls (points)

| Check | 2023 | 2024 | Expected |
|---|---|---|---|
| N1 previous PA: single minus walk | +0.77 [-0.28, +1.94] | -0.06 [-1.02, +0.96] | Not below 0 |
| N1 previous PA: loud out minus walk | -0.68 [-2.09, +0.80] | +1.01 [-0.59, +2.54] | Not below 0 |
| N1 previous PA: home run minus walk | +1.37 [-0.33, +2.96] | +1.26 [-0.43, +2.75] | Not below 0 |
| N1 previous PA: dose gap 100+ minus under 80 | -0.70 [-2.64, +1.25] | +0.77 [-1.11, +2.96] | Not below 0 |
| N2p hit by pitch minus walk, paired | +0.34 [-5.79, +5.64] | +0.12 [-5.76, +6.22] | Covers 0 |
| N2 hit by pitch minus walk, unpaired | -3.23 [-5.96, -0.66] | -2.54 [-5.02, -0.30] | Reported only |
| N3 walk alone | +1.54 [+0.69, +2.37] | +1.14 [+0.33, +1.97] | Above 0: this is why arms are judged against the walk |

**What the placebos say:**

- **No scouting signal.** The batters who later hit the ball hard were not already being avoided before they hit it.
- **Hit by pitch is not a clean control unpaired.** After hitting a man, a pitcher shows him a little less of that group. Habits H2 found the same thing [read: `round2/habits.md`]. Paired against his own earlier plate appearance it matches the walk, so the paired form is the judged control.

## Table 5. Paired post minus pre (points)

These use only triggers whose batter also faced this pitcher before the trigger, about a third of them.

| Arm | 2023 | 2024 |
|---|---|---|
| Home run (loud) | -13.65 [-16.60, -10.29] n=610 | -15.16 [-18.28, -11.99] n=585 |
| Loud out | -6.77 [-10.22, -3.40] n=605 | -9.25 [-12.99, -5.34] n=571 |
| Single | -6.57 [-7.90, -5.12] n=3,289 | -6.79 [-8.17, -5.57] n=3,320 |
| Air out 100+ | -7.51 [-10.55, -4.58] n=657 | -9.54 [-12.69, -6.25] n=613 |
| Air out under 80 | -1.79 [-5.04, +1.48] n=574 | -1.56 [-5.03, +1.80] n=564 |
| Dose gap, whole / first pitch | -5.26 [-9.80, -0.41] / -4.60 [-12.26, +3.44] | -7.19 [-11.85, -2.17] / -5.04 [-12.96, +3.71] |
| Swinging strikeout | +2.00 [+0.82, +3.27] | +2.58 [+1.12, +3.92] |
| Walk | -0.68 [-2.46, +1.08] | -2.02 [-3.93, +0.14] |
| Hit by pitch | -0.60 [-5.29, +4.94] | -2.19 [-7.88, +2.59] |

## Table 6. Descriptive: home run minus loud out, matched (points)

Matched on exit speed, launch angle, spray, and the pitcher's lead at the rematch.

| Cells | 2023 whole | 2023 first pitch | 2024 whole | 2024 first pitch |
|---|---|---|---|---|
| Fine: 2 mph × 5 deg × spray × lead | -5.95 [-11.91, -0.74] (968 vs 825) | -2.78 [-12.26, +7.56] | -3.62 [-8.08, +0.19] (908 vs 817) | -6.10 [-15.41, +3.47] |
| Coarse: 3 mph × 10 deg × spray × lead | -2.42 [-6.32, +1.95] (1,537 vs 1,047) | +1.47 [-7.98, +9.43] | -4.54 [-9.94, +0.64] (1,402 vs 1,061) | -4.30 [-12.10, +4.36] |

- Fine cells keep only about half the home runs. Pulled home runs have few loud-out twins.
- The pooled estimate is about -4 points. One season has about 35% power, so this read stays descriptive, as the screen required.

## Balance and reliability

- **Managers pulling pitchers.** The rematch rate is the same across the dose bins (37.5, 37.2, 37.6, 38.1% in 2023; 37.0, 37.1, 37.0, 37.8% in 2024) and across result arms (36–38%; walks 34%, hit by pitch 31–34%). No survivorship gap.
- **Timing.** The pitcher's pitch count at the rematch is the same across bins (60.5 against 59.7 for under 80 against 100+ in 2023; 60.3 against 58.6 in 2024). So is the length of the rematch (3.75–3.89 pitches).
- **The night and the clock.** The "others" arm is the same pitcher, the same night, and the same stretch of the game. That is the teammate-style control NOTES asks for.
- **Personal trait.** Split-half across pitchers, for 100+ air-out rematches: -0.07 (134 pitchers with 6+ cases, 2023) and -0.09 (128, 2024). It is a league habit. No pitcher leaderboard should be made from it.
- **Adaptivity** (NOTES: pitchers throw more of whatever got whiffs). The dose arms all end in contact, and pitcher-wide adaptation is shared by the "others" arm. The strikeout arms are descriptive only.

## Power and pass mark

| Test | Pass mark | Power if the truth equals development |
|---|---|---|
| Test 1 (primary) | T1a ≤ -4.0 with its upper end below 0, and T1b upper end below 0 | 0.73 (0.76 / 0.71 from the two seasons' draws) |
| Test 2 | Single ≤ -4, loud out ≤ -5, home run ≤ -8, each with its upper end below 0 | 1.00 |
| Home-run read | None (descriptive) | Its interval excludes 0 in 24–56% of seasons |

The screen's -4 for T1b would cut test 1's power to 0.64–0.67. Development 2024 fails test 1 under either rule.

## Threats

1. **Batter shapes the length of the plate appearance.** The whole-rematch share can drop if a batter who is on time for a group ends at-bats early when he sees it. The first-pitch version rules that out, but it is the weaker part.
2. **Scouting rather than reaction.** If pitchers simply avoid good hitters' favourite pitch, the previous plate appearance would show it. It doesn't (Table 4).
   - A residual risk: the pitcher learns about the batter *from* the contact (rational updating). That is not a confound. It is what the claim describes, without assuming intent.
3. **Trigger-group composition.** Every contrast is made within pitch group, so the strikeout-versus-hit mix difference can't fake the gradient.
4. **2026 source.**
   - Pitch types, calls and launch numbers come from the Stats API, not Savant. The emulated Stats API dry run matched the Savant branch to within 0.01 points.
   - Real 2026 pitch-type labels could differ slightly from Savant's [memory: same Statcast source].
5. **Shared code.** R01 depends on C04's `retreat.py`. If C04 changes it, the judge refuses to run (hash check).
6. **What is not claimed.**
   - Nothing about whether the retreat works for the pitcher. No outcome was tested, and no comparison with outcome forecasts was made.
   - The best alternative for describing pitch mix (times-through-the-order shifts and C04's pitcher-wide retreat) is netted out by the "others" arm and the windows. It was not beaten on prediction.
   - Prior art: no published study conditions the next meeting's pitch mix on how the last plate appearance against that batter ended [read, via the screen's searches: `round2/screen/R01.md`]. The nearest is a 2015 Baseball Prospectus same-day rematch study on first-pitch success [read via the screen: https://www.baseballprospectus.com/?p=28770].

## Callout (only if test 1, test 2 and the placebos all pass on 2026)

> When a hitter squares one up in the air, his pitcher shows him less of that pitch type the next time they meet, and the harder it was hit, the bigger the shift, even if it was caught.

There is no intent wording and no per-pitcher claim. If only test 2 passes, describe the ordering by result, with no dose callout.

## Files

- `poc/analytics-team/pocs/R01/rematch.py`: the library, one function per calculation; imports C04's `retreat.py`.
- `poc/analytics-team/pocs/R01/dev.py`: development report for one season; `--variant basesout0|others1`.
- `poc/analytics-team/pocs/R01/power.py`: power from the development bootstrap draws.
- `poc/analytics-team/pocs/R01/judge.py`: the frozen judge.
- `poc/analytics-team/pocs/R01/emulate_raw_feed.py`: builds a 2024 raw-feed stand-in for the dry run.
- `poc/analytics-team/pocs/R01/PREREG.md`: the frozen contract.
- Outputs (git-ignored) in `poc/analytics-team/pocs/R01/scratch/`:
  - `dev_<season>[_<variant>].txt` and `.json`;
  - `power.txt`;
  - `dryrun_*.txt`;
  - `raw_emul_2024/` (9.6 MB).
