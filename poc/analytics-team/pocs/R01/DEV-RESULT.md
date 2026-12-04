# R01 development result: the next-meeting retreat

Development seasons: Statcast 2023 and 2024 regular seasons. No 2025 or 2026 value was opened. Frozen contract: `PREREG.md`.

All intervals are 95%, from a game bootstrap with 4,000 draws, seed 7. This was raised from 300 after verification; see "Verification" below.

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
- **Who the retreat belongs to.** When the batter next faces a *different* pitcher, about 2 of those 7 dose points still show, so the dose is mostly the same pitcher's (or battery's) reaction. But about 60% of the home-run drop also shows with a new pitcher. **The home-run arm mostly follows the batter.** The whole staff shows a man who just homered less of that pitch.
- **What it is.** It is a league habit, not a trait of particular pitchers: a pitcher's two random halves don't agree. It describes what pitchers do. It does not forecast runs.
- **Weak spot.** The cleanest version is the rematch's first pitch alone, which the batter can't influence. There the dose is about 4.8 points, with intervals below zero in both seasons, but noisy. A one-season judge passes about 76% of the time even if the effect is exactly as large as in development.

## How R01 differs from C04

C04 (`pocs/C04/`, "running from a pitch") and R01 share the trigger idea, the pitch groups, the loader, the earlier-days norm and the spray bins. R01 imports C04's `retreat.py`, and the judge checks its hash and the two lab files it reads.

| | C04 | R01 |
|---|---|---|
| Who | Anyone: the pitcher's next 15 pitches | The same batter's next meeting with this pitcher |
| When | Immediately after the trigger | A median of 30 pitches (9 of his plate appearances) later; 10th percentile 24. Under 0.1% of rematches start within 15 pitches, so the windows barely overlap |
| Comparison | Home run minus an equally loud, reweighted out | "Him minus others" (batters around the rematch, same pitcher, same stretch), then arm against arm |
| Trigger contrast | Home run against loud out (the loud out is C04's zero) | Exit-speed dose among outs; result arms against a walk |
| Development headline | -4.6 points (home run minus loud out) | Dose gap -7.4 (whole rematch), -4.8 (first pitch); home run minus walk -11.7 |

**What R01 adds to C04:**

- **The loud out carries a retreat of its own,** aimed at the batter who hit it, at his next meeting: about -7.7 points against a walk. It barely carries to a new pitcher (-1.1 / -1.4). C04's design, with the loud out as its zero, can't see it.
- **A home run adds only a little on top of a loud out,** in the same cells and to the same field: -5.95 / -3.62 points, too noisy to separate in one season. What a home run adds is largely staff-wide.
- **So the two fit together.** C04 finds the pitcher-wide, immediate, home-run-specific shift. R01 finds a later, batter-targeted shift that follows contact quality more than the result.

## Sample

| | 2023 | 2024 |
|---|---|---|
| Games | 2,430 | 2,429 |
| PA-ending pitches (Savant) | 183,700 | 182,106 |
| Share of triggers with a rematch | 36.8% | 36.8% |
| Air outs (10–45 deg) with a rematch: under 80 / 80–90 / 90–100 / 100+ mph | 1,613 / 2,540 / 4,329 / 1,738 | 1,628 / 2,597 / 4,416 / 1,748 |
| Rematches: single / loud out / home run (loud) / walk / hit by pitch | 9,525 / 1,596 / 1,849 / 5,249 / 660 | 9,452 / 1,620 / 1,736 / 4,946 / 681 |

**Notes on the sample:**

- The C04 Stats API emulation of 2024 has 182,210 PA endings: 104 unfinished plate appearances (for example, inning-ending caught stealings) are marked as endings there. No arm uses them.
- There is no train/test split inside development. Each season is reported on its own as a replication.
- The norm uses earlier days only. For 2023, no 2022 data exists, so early-2023 norms lean on the league share. 2024 also uses 2023.
- Runtime: about 75 seconds per season at 4,000 draws; peak memory 0.74 GB (2023) and 1.04 GB (2024); one core.

## Table 1. The dose: air outs only, "him minus others" in the rematch (points)

| Exit speed | 2023 whole rematch | 2023 first pitch | 2024 whole rematch | 2024 first pitch |
|---|---|---|---|---|
| Under 80 mph | +1.18 [-0.32, +2.70] | -1.10 [-3.61, +1.44] | +0.25 [-1.31, +1.85] | -1.53 [-4.21, +1.05] |
| 80–90 | +0.57 [-0.68, +1.77] | -1.62 [-3.75, +0.48] | +0.02 [-1.18, +1.15] | +0.11 [-2.00, +2.14] |
| 90–100 | -2.14 [-3.07, -1.17] | -2.89 [-4.42, -1.24] | -2.34 [-3.26, -1.42] | -4.07 [-5.61, -2.51] |
| 100+ | -6.86 [-8.37, -5.40] | -7.03 [-9.44, -4.60] | -6.68 [-8.00, -5.29] | -5.49 [-7.86, -2.94] |

The whole-rematch column falls in step in both seasons. The first-pitch column falls less smoothly.

The adversary's checks: at a fixed launch angle (10–20, 20–30, 30–45 degrees) the gap is still -6.2 to -8.5. So it is exit speed, not "liners against pop-ups" (verify/R01/ATTACK.md section 1).

## Table 2. Test 1, the gap (100+ minus under 80), and its variants (points)

| Version | 2023 | 2024 |
|---|---|---|
| **T1a whole rematch, group-standardised (frozen)** | **-8.00 [-10.03, -5.81]** | **-6.75 [-8.88, -4.63]** |
| **T1b first pitch, group-standardised (frozen)** | **-5.77 [-9.23, -2.25]** | **-3.91 [-7.45, -0.22]** |
| Unstandardised (the probe's form), whole / first | -8.04 / -5.93 | -6.93 / -3.96 |
| Norm without C04's base-out shift, whole / first | -8.00 / -5.57 | -6.76 / -3.89 |
| "Others" = only the two adjacent batters, whole / first | -7.68 / -5.29 | -6.42 / -3.45 |
| Fastball triggers only, whole / first | -7.94 / -5.33 | -5.94 / -3.70 |
| Breaking triggers only, whole / first | -6.73 / -3.18 | -8.08 / -1.94 |
| Off-speed triggers only, whole / first | -10.98 / -13.67 | -8.68 / -8.25 |
| Next PA against a **new** pitcher (reported, not gating), whole / first | -1.86 / -2.78 | -2.21 / -1.80 |
| Frozen rule verdict | PASS | PASS |

The per-group and variant rows came from the 300-draw runs. Their point estimates don't depend on the number of draws.

## Table 3. Test 2, the gradient: arm minus walk, whole rematch (points)

| Arm (pass mark) | 2023 | 2024 | Fastball (2023 / 2024) | Breaking | Off-speed | New pitcher (2023 / 2024) |
|---|---|---|---|---|---|---|
| Single (≤ -4) | -5.74 [-6.81, -4.70] | -5.34 [-6.39, -4.32] | -7.11 / -5.81 | -2.53 / -3.38 | -5.65 / -6.69 | -1.39 / -1.45 |
| Loud out (≤ -5) | -8.12 [-9.88, -6.33] | -7.35 [-9.04, -5.71] | -9.28 / -8.42 | -4.59 / -4.51 | -9.11 / -6.55 | -1.10 / -1.36 |
| Home run, loud (≤ -8) | -12.22 [-13.75, -10.70] | -11.15 [-12.71, -9.56] | -11.60 / -10.70 | -11.93 / -10.26 | -16.48 / -15.88 | -7.42 / -6.17 |
| Swinging strikeout (descriptive) | +1.65 | +1.94 | -1.42 / -1.60 | +3.79 / +5.61 | +3.37 / +1.75 | |
| Called strikeout (descriptive) | -0.37 | -0.26 | -2.68 / -1.77 | +5.21 / +3.42 | +2.43 / +0.83 | |
| Weak out under 85 mph (descriptive) | +1.37 | +1.78 | -1.33 / -0.83 | +4.64 / +5.61 | +3.09 / +2.58 | |

**Reading the table:**

- Every contact arm is negative in every group in both seasons. Test 2 passes in both.
- It also passes against other zeros: no zero at all, a called strikeout, a swinging strikeout, a weak out. It fails only against a hit by pitch, which is a reaction event itself (ATTACK.md section 3).
- The home-run arm is largely staff-wide (last column).
- "Go back to what struck him out" holds only for breaking and off-speed pitches. On fastballs, a strikeout or weak out sits slightly *below* the walk.

## Table 4. Placebos and negative controls (points)

| Check | 2023 | 2024 | Expected |
|---|---|---|---|
| N1 previous PA: single minus walk | +0.77 [-0.26, +1.87] | -0.06 [-1.05, +0.98] | Not below 0 |
| N1 previous PA: loud out minus walk | -0.68 [-2.27, +0.92] | +1.01 [-0.54, +2.55] | Not below 0 |
| N1 previous PA: home run minus walk | +1.37 [-0.17, +2.92] | +1.26 [-0.34, +2.86] | Not below 0 |
| N1 previous PA: dose gap 100+ minus under 80 | -0.70 [-2.67, +1.30] | +0.77 [-1.23, +2.78] | Not below 0 |
| N2p hit by pitch minus walk, paired | +0.34 [-5.54, +6.05] | +0.12 [-5.76, +6.16] | Covers 0 (cannot fail in practice) |
| N2 hit by pitch minus walk, unpaired | -3.23 [-5.75, -0.59] | -2.54 [-4.92, -0.10] | Reported only |
| N3 walk alone | +1.54 [+0.69, +2.37] | +1.14 [+0.32, +1.95] | Above 0 |

**What the placebos say:**

- **"Placebos clean" rests on N1.** N1 would catch a scouting shift of 1.4–2.9 points; none shows. N2p's smallest reliably caught shift is about 8 points, so it can't fail in practice and is not evidence. It replaced the unpaired N2 after N2 came out negative.
- **The unpaired N2 is a real reaction.** After hitting a man, a pitcher shows him a little less of that group, as habits H2 found [read: `round2/habits.md`].
- **The walk's positive level is structural.** It sits at the same level in the PA before the trigger, so it is a fair zero.

## Table 5. Paired post minus pre (points)

These use only triggers whose batter also faced this pitcher before the trigger, about a third of them.

| Arm | 2023 | 2024 |
|---|---|---|
| Home run (loud) | -13.65 [-16.76, -10.61] n=610 | -15.16 [-18.27, -11.99] n=585 |
| Loud out | -6.77 [-10.07, -3.41] n=605 | -9.25 [-12.51, -5.89] n=571 |
| Single | -6.57 [-7.95, -5.16] n=3,289 | -6.79 [-8.18, -5.46] n=3,320 |
| Air out 100+ | -7.51 [-10.62, -4.32] n=657 | -9.54 [-12.83, -6.39] n=613 |
| Air out under 80 | -1.79 [-5.14, +1.48] n=574 | -1.56 [-4.87, +1.94] n=564 |
| Dose gap, whole | -5.26 [-9.91, -0.51] | -7.19 [-11.64, -2.58] |
| Dose gap, first pitch | -4.60 [-12.39, +3.13] | -5.04 [-12.75, +2.84] |
| Swinging strikeout | +2.00 [+0.71, +3.27] | +2.58 [+1.19, +3.95] |
| Walk | -0.68 [-2.59, +1.26] | -2.02 [-4.04, -0.03] |
| Hit by pitch | -0.60 [-6.07, +4.73] | -2.19 [-7.47, +3.27] |

## Table 6. Descriptive: home run minus loud out, matched (points)

Matched on exit speed, launch angle, spray, and the pitcher's lead at the rematch.

| Cells | 2023 whole | 2023 first pitch | 2024 whole | 2024 first pitch |
|---|---|---|---|---|
| Fine: 2 mph × 5 deg × spray × lead | -5.95 [-12.11, -0.14] (968 vs 825) | -2.78 [-12.16, +6.72] | -3.62 [-8.33, +0.99] (908 vs 817) | -6.10 [-15.60, +3.21] |
| Coarse: 3 mph × 10 deg × spray × lead | -2.42 [-6.42, +1.59] (1,537 vs 1,047) | +1.47 [-6.93, +9.47] | -4.54 [-10.32, +0.46] (1,402 vs 1,061) | -4.30 [-12.98, +3.88] |

- Fine cells keep only about half the home runs, because pulled home runs have few loud-out twins.
- The pooled estimate is about -4 points. One season has about 35% power, so this read stays descriptive.

## Balance, survivorship and reliability

- **Survivorship (managers pulling pitchers).** Pooled rematch rates look equal across dose bins: 37.5, 37.2, 37.6, 38.1% in 2023 and 37.0, 37.1, 37.0, 37.8% in 2024.
  - That hides small gaps. Within starter × times-through-the-order cells, rematch rates differ by up to 2 points between dose arms (more in thin reliever cells).
  - Under worst-case (Lee-style) trimming of the arm with extra survivors, from the tail that helps R01 most, **T1a stays at -6.65 / -4.84 and still passes.** **T1b falls to -3.75 / -0.81, so T1b is not robust to the worst case.**
  - About 94% of rematches are against starters, so the claim is in practice about starters (verify/R01/ATTACK.md section 4).
- **Who the batters are.** The 100+ hitters are better hitters and bat a little higher. Their neighbours ("others") are the same quality and handedness. Reweighting on batter quality, lineup slot, platoon, neighbours' quality or launch angle, or using batter or pitcher fixed effects, moves T1a by at most 0.8 points (ATTACK.md section 1).
- **Timing.** Pitch count at the rematch is balanced: 60.5 against 59.7 (under 80 against 100+) in 2023, 60.3 against 58.6 in 2024. So is rematch length (3.75–3.89 pitches).
- **The trigger PA inside "others".** "Others" are positions ±1 and ±2 around the rematch, with no batter excluded. The trigger PA falls inside only 177 of 67,604 times (2023) and 242 of 67,105 (2024); the median distance is 9 plate appearances.
- **The night and the clock.** "Others" are the same pitcher, night and stretch of game: the teammate-style control NOTES asks for.
- **Personal trait.** Split-half across pitchers, for 100+ air-out rematches: -0.07 (134 pitchers, 2023) and -0.09 (128, 2024). It is a league habit. No pitcher leaderboard.
- **Adaptivity** (NOTES: pitchers throw more of what got whiffs). The dose arms end in contact. The under-80 arm sits near the walk, so the gap isn't made by a "return after whiffs".

## Power and pass mark

| Test | Pass mark | Power if the truth equals development |
|---|---|---|
| Test 1 (primary) | T1a ≤ -4.0 with its upper end below 0, and T1b upper end below 0 | 0.76 (0.775 / 0.754 from the two seasons' draws) |
| Test 2 | Single ≤ -4, loud out ≤ -5, home run ≤ -8, each with its upper end below 0 | 1.00 |
| Home-run read | None (descriptive) | Its interval excludes 0 in 24–53% of seasons |

- Requiring -4 on T1b, as the screen first asked, would cut test 1's power to 0.68–0.69.
- Development passes test 1 in both seasons under the frozen rule.

## Verification and what changed

- **Blind rebuild (`verify/R01/REBUILD.md`): AGREES.** Every point estimate is within 0.2 points. It asked for three things to be stated, now in PREREG:
  - whether the trigger PA is excluded from "others";
  - the base-out shift and league cells;
  - the exact resampling call.
- **Build adversary (`verify/R01/ATTACK.md`): FIX-BEFORE-JUDGING.** Applied:
  1. **4,000 bootstrap draws instead of 300.** At 300 draws, 2024's T1b upper end was +0.07 at seed 7 (a "fail"), but 37 of 40 other seeds passed it. That earlier "2024 fails" line was a Monte Carlo artefact, not a real miss. The change is direction-neutral; at 4,000 draws the upper end is -0.22.
  2. **Hash guard** on `poc/analytics/lib/pitches.py` and `harness.py`.
  3. **Prose fixes:**
     - the 2024 verdict;
     - N2p cannot fail, so "clean" rests on N1;
     - survivorship, with the worst-case trim numbers;
     - the new-pitcher read, with the home-run arm described as mostly following the batter.
- Nothing changed in the metric, the arms, the marks or the outcome rules.

## Threats

1. **Batter shapes the length of the plate appearance.** The whole-rematch share can drop if a batter who is on time for a group ends at-bats early when he sees it. The first-pitch version rules that out, but it is the weaker and less survivorship-robust part.
2. **Scouting rather than reaction.**
   - N1 shows no avoidance in the PA before the trigger, to within about 3 points.
   - The new-pitcher read caps a batter-side part of the dose at about 2 points; that part could also be staff or catcher knowledge.
   - The pitcher learning about the batter *from* the contact (rational updating) is not a confound. It is what the claim describes, without assuming intent.
3. **Trigger-group composition.** Every contrast is within pitch group.
4. **2026 source.**
   - Pitch types, calls and launch numbers come from the Stats API.
   - The emulated Stats API dry run matched the Savant branch to within 0.01 points. Matchup crediting of pitchers changed nothing in the adversary's emulation.
   - Real 2026 labels could differ slightly [memory: same Statcast source].
5. **Shared code.** R01 depends on C04's `retreat.py` and two lab files. If any changes, the judge refuses to run.
6. **What is not claimed.**
   - Nothing about whether the retreat works for the pitcher. No outcome was tested, and no comparison with outcome forecasts was made.
   - Times-through-the-order shifts and C04's pitcher-wide retreat are netted out by the "others" arm and the windows. They were not beaten on prediction.
   - Prior art: no published study conditions the next meeting's pitch mix on how the last plate appearance against that batter ended [read, via the screen's searches: `round2/screen/R01.md`]. The nearest is a 2015 Baseball Prospectus same-day rematch study on first-pitch success [read via the screen: https://www.baseballprospectus.com/?p=28770].

## Callout (only if test 1, test 2 and the placebos all pass on 2026, and the new-pitcher dose gap stays well under T1a)

> When a hitter squares one up in the air, his pitcher shows him less of that pitch type the next time they meet, and the harder it was hit, the bigger the shift, even if it was caught.

- No intent wording and no per-pitcher claim.
- A home run's retreat is described as staff-wide ("pitchers show a man who just homered less of that pitch"), not as the reaction of the pitcher who allowed it.
- If only test 2 passes, describe the ordering by result, with no dose callout.

## Files

- `poc/analytics-team/pocs/R01/rematch.py`: the library, one function per calculation; imports C04's `retreat.py`.
- `poc/analytics-team/pocs/R01/dev.py`: development report for one season; `--variant basesout0|others1`.
- `poc/analytics-team/pocs/R01/power.py`: power from the development bootstrap draws.
- `poc/analytics-team/pocs/R01/judge.py`: the frozen judge.
- `poc/analytics-team/pocs/R01/emulate_raw_feed.py`: builds a 2024 raw-feed stand-in for the dry run.
- `poc/analytics-team/pocs/R01/PREREG.md`: the frozen contract.
- Outputs (git-ignored) in `poc/analytics-team/pocs/R01/scratch/`, all regenerated at 4,000 draws:
  - `dev_<season>[_<variant>].txt` and `.json`;
  - `power.txt`;
  - `dryrun_*.txt`;
  - `raw_emul_2024/`.
