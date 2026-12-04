# R04 development result: the wall lottery (the satisfied hitter)

**Development data.** Statcast 2023 and 2024, regular season. No 2025 value and no 2026 file was opened. The judge will be 2025 and 2026 pooled (see PREREG.md).

**Intervals.** All are 95% bootstraps over games, resampled within season, with 2,000 draws. Numbers are swing-rate points, home run minus out: −4.0 means 4 fewer swings per 100 pitches.

**Scripts.** All are in `poc/analytics-team/pocs/R04/`:

- `develop.py` holds everything below;
- `power.py` does the power simulation;
- `test_raw_feed.py` checks the 2026 parser;
- `judge.py` is the judge.

Every one ran on one core, at about 0.6 GB, in under 2.5 minutes.

## In plain language

Take two fly balls hit just as hard, just as high, just as far and in the same direction. One clears the fence and one is caught. The hitter did the same thing both times, and the park, the wind and the fence decided the result.

In his next trip to the plate that night, the hitter who got the home run swings at about 4 fewer pitches in every 100 before two strikes. The hitter who was caught does not. The usual swing rate for that kind of pitch, count and zone is subtracted first.

In the trip *before* the fly ball, the two groups swing alike. So the drop comes after the result, and it does not come from who the hitters are.

The design comes from Yashiki (2025), who used the same home-run-or-caught lottery to show that managers reward luck. R04 turns it on the hitter himself.

## Callout sentence (if the judge passes)

"After a home run, hitters swing at about 4 fewer pitches in every 100 early in the count in their next trip than after a fly ball hit just as well that was caught. The result changed them, not the swing."

## Main table

**Primary.** Spray-matched cells; the next trip; all pitches before two strikes.

| Read | 2023 | 2024 | Pooled |
|---|---|---|---|
| Next trip (primary) | −3.86 (−6.83, −0.86) | −4.17 (−6.76, −1.37) | **−4.02 (−6.04, −2.06)**, SE 1.02 |
| Previous trip (placebo) | −0.36 (−3.27, +2.54) | −0.30 (−3.33, +2.59) | −0.34 (−2.45, +1.69) |

- **Events matched:** 2,816 (2023) and 3,114 (2024), from about 9,000 window fly balls a season.
- **Events with a next trip:** 4,508 pooled, of which 2,248 were home runs.
- **The frozen pass rule on the pooled development seasons:** PASS on every part.

**Balance after matching** (home run minus out):

| Measure | 2023 | 2024 |
|---|---|---|
| Exit speed | +1.15 mph | +1.22 mph |
| Distance | +0.68 ft | +0.41 ft |
| Angle | −0.18 degrees | −0.05 degrees |
| Pull share | 0.0 points | 0.0 points |

In the author's cells, without spray, the pull share differed by +62.9 and +65.0 points.

## Every variant tried (describe only; none changed the frozen test)

| # | Read | Pooled | 2023 | 2024 |
|---|---|---|---|---|
| V1 | Author's cells, no spray: next | −3.47 (−4.80, −2.08) | −3.95 | −2.95 |
| V1 | Author's cells, no spray: previous | +0.27 (−1.02, +1.60) | +1.90 (+0.01, +3.74) | −1.45 |
| V2 | Events with both trips: next | −3.15 (−5.47, −0.71) | −3.51 | −2.79 |
| V2 | Events with both trips: previous | −1.29 (−3.69, +1.16) | −1.71 | −0.88 |
| V2 | Next minus previous, same event | −1.85 (−5.20, +1.45) | −1.81 | −1.91 |
| V3 | Same class as the homered or caught pitch | −4.92 (−8.31, −1.40) | −6.84 | −3.10 |
| V3 | Other classes | −3.40 (−6.71, −0.06) | −3.14 | −3.69 |
| V3 | Same minus other | −1.52 (−6.57, +3.61) | −3.70 | +0.59 |
| V4 | Fine-location residual (0.25 ft by a fifth of the zone) | −3.93 (−5.87, −2.05) | −4.07 | −3.79 |
| V5 | Minus batter and pitcher tendency (leave this game out): next | −3.70 (−5.66, −1.76) | −3.93 | −3.47 |
| V5 | Same: previous | −0.32 (−2.31, +1.70) | −0.83 | +0.17 |
| V6 | Expectedness-decile residual (the pitcher's usual share of that class) | −4.25 (−6.24, −2.19) | −4.23 | −4.27 |
| V7 | In-zone pitches only | −4.24 (−6.83, −1.65) | −3.42 | −5.03 |
| V7 | Out-of-zone pitches only | −3.03 (−5.74, −0.39) | −2.16 | −3.86 |
| V8 | Night placebo: teammates, whole game | +0.29 (−0.01, +0.60) | +0.25 | +0.33 |
| V8 | Teammates between the event and the next trip | +0.79 (+0.16, +1.41) | +0.80 | +0.78 |
| V8 | Next trip minus those teammates | −4.81 (−7.03, −2.74) | −4.68 | −4.93 |
| V9 | Outs' distance +1.5 ft (the raw feed's scale): next | −4.13 (−6.16, −2.09) | −4.41 | −3.85 |
| V9 | Same: previous | −0.28 (−2.35, +1.63) | −0.62 | +0.07 |
| V10 | Has a next trip (points) | +3.91 (+1.47, +6.35) | +3.85 | +3.96 |
| V10 | Pitches before two strikes in the next trip | +0.06 (−0.02, +0.13) | −0.03 | +0.14 |
| V11 | Next trip: new pitcher (share) | +0.04 (+0.01, +0.08) | | |
| V11 | Next trip: score margin (runs) | +1.32 (+1.15, +1.51) | | |
| V11 | Next trip: inning | −0.24 (−0.37, −0.12) | | |
| V11 | Next trip: times through the order | −0.08 (−0.13, −0.03) | | |
| V12 | Within-cell regression, cell effects only | −3.82 | | |
| V12 | Plus score, inning, times through and new pitcher | −4.03 (−5.88, −2.33), 200 draws | | |

Added after the CLEAN build review and read by the judge as S4 and S5, from the 2023 Savant plus emulated 2024 dry run (identical to the adversary's numbers): next trip minus all earlier trips tonight −3.09 (−6.19, −0.02); previous-game placebo +0.11 (−0.78, +0.98); next trip minus previous game −3.83 (−6.01, −1.51). The adversary's own reads (about 45) are in `verify/R04/ATTACK.md`.

**Count of variants.**

- **Round 2 author:** 4 designs and about 14 cuts.
- **Screen:** about 40 cuts.
- **This build:** the frozen primary, run once, plus the 27 describe reads above. Three data-path checks sit outside that count.

## What the controls say

- **The pitcher's retreat** (C04) does not fake it. The residual already adjusts for pitch class, count and zone. Two finer versions also hold:
  - a fine location grid: −3.93;
  - the pitcher's own expected mix for that count and side: −4.25.

  The screen also found the home-run arm's pitches were, if anything, *more* expected.
- **Who the hitter and pitcher are** does not fake it. Subtracting each one's usual swing tendency gives −3.70, and the placebo stays flat at −0.32.
- **The night and the team's mood** do not fake it. Teammates swing slightly *more* after a home run (+0.8 between the event and the next trip). The hitter's own drop measured against them is −4.81.
- **Game state** does not fake it. The home-run arm's next trip comes:
  - with his team 1.3 runs further ahead;
  - a quarter-inning earlier;
  - slightly earlier in the times through the order;
  - 4 points more often against a new pitcher.

  Holding all four fixed gives −4.03.
- **It is a general drop, not a chase-only drop.** Zone swings fall by 4.2 and chases by 3.0. The class-specific claim is dropped, as the screen required: the other classes fall too (−3.40), and same minus other is −1.52 with an interval that crosses zero.
- **The meaning of hit distance**, the screen's point 10, which it marked [memory]. Recorded distance is compared with the distance to the hit coordinates, the landing or fielding spot. That ratio is the same for home runs and outs: 0.991 against 0.992 in both seasons. Whatever `hit_distance_sc` measures, it measures it the same way in both arms. The coordinate scale of 2.5 ft per unit is [memory], but it cancels in this comparison.

## Threats (read these before trusting a pass)

1. **The single-trip baseline is noisy, but the arms do not differ beforehand.** On events with both a previous and a next trip, next minus previous is only −1.85 (−5.20, +1.45), because that one previous trip happened to read −1.29. The build adversary (`verify/R04/ATTACK.md`, section 2) used steadier baselines, and the judge now reports them as S4 and S5:
   - all earlier trips tonight, pooled by pitch: −0.01 (−1.90, +1.95), and next minus that, same event: −3.09 (−6.19, −0.02);
   - the hitter's previous game: +0.11 (−0.78, +0.98), and next trip minus that, same event: −3.83 (−6.01, −1.51);
   - the hitter's next game: −0.59 (−1.47, +0.38), so the drop fades by the next day.

   So the earlier "perhaps 1 point of standing difference" is not supported. One real caveat remains: the effect looks larger on events in the hitter's first trip (−6.09) than in later trips (−3.09). The gap is not significant (about 3.0 points, SE about 2.2), and the first-trip events' previous-game placebo is flat (−0.19). The adversary also found the placebo rule (interval covers zero) is a weak guard: it catches a true standing gap of −1.3 only 24% of the time. The protection against a level difference rests on these development reads.
2. **The home-run arm is still hit about 1.2 mph harder** inside the cells. The flat placebo says this did not make the arms differ beforehand. The screen's extra exit-speed bins shrank the gap to 0.4 mph and the result held.
3. **Selection into a next trip.** A home run uses no out, so the home-run arm has a next trip 3.9 points more often. The game-state regression covers the inning and score side of this.
4. **Winner's curse.** The headline cut was chosen after looking, in round 2. Expect the true size to be smaller than −4. Power is sized for −3, at 0.78.
5. **2026 is read from a different source.** Compared with Savant:
   - the feed's zone is computed differently (91% agreement);
   - fly outs read 1.1 to 1.4 ft longer (V9: no material change).

   This was checked on only two MLB games, because the third sample feed is Triple-A.
6. **Not "barely clears the wall".** The 350 to 425 ft window is a lottery among equally struck balls, not a near-the-wall test. The screen's true near-wall version had no power.
7. **Not a forecast.** This is a change in behaviour. Nothing here says the swing drop costs or earns the hitter runs.

## Prior art and the alternative

- **Design.** Yashiki (2025), TUPD-2025-002, studies managers, not the hitter's swings [read: https://www2.econ.tohoku.ac.jp/~PDesign/dp/TUPD-2025-002.pdf, via the screen].
- **Nearest public measure.** Pitcher List's "swing mirroring" looks at the *next* hitter's first-pitch swing after a teammate's result. It is a different person and has no contact match [read: https://pitcherlist.com/swing-mirroring-subconscious-cues-influence-batter-decisions/].
- **The alternative R04 is tested against:** "hitters do not change after a home run."

## For the 2026 judge

- The parser `raw_feed.py` was written and tested only on the three 2024 sample feeds. It agrees exactly with Savant on every field R04 uses except distance and zone, which are measured above.
- The judge refuses to run until `statsapi_raw_1_2026/DONE` exists. It then applies a usability gate before using 2026.
- The dry run read 2024 through an emulated raw feed and reproduced the Savant path exactly. Command and output are in PREREG.md.
