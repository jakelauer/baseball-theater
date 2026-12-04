# C11 development result: tonight's zone by the third inning

**Headline:**

- Tonight's zone is real, and most of it is not the battery.
- Tonight's zone moves more from night to night than umpires differ from each other. Development data cannot separate the umpire's night from what the day shares at that park (doubleheader placebo 0.12 [0.00, 0.25] against 0.11 within the same games).
- What the other team's pitchers got called early adds a small but real amount to a forecast of later calls: 20–38% of what the umpire's career adds.
  - It passes the amended pre-registered test (interval above zero and at least 0.15 of the career gain) in all three development seasons.
  - It never reaches the screen's original "half the career" mark.
- It does not move strikeouts or walks once the battery is taken out.

Expected verdict on 2026: PASS is somewhat more likely than not, but far from certain. Power is about 0.55–0.75, central about 0.57, because 2026's fixed per-batter zone removes part of the signal (Fix 5, see Power).

**Amendment (lead, 2026-12-04, before 2026 was opened):** test (b)'s ratio leg went from 0.50 to a materiality floor of 0.15. That floor was set **after** development showed 0.20, 0.24 and 0.38, so read a 2026 PASS with that in mind. The 0.50 rule is still reported as a description line. Plate umpires and overturns now come from the raw 2026 feeds, with no new download.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## What was built

- **Data:** Statcast 2023, 2024 and 2025, regular season. Each season has about 370,000 takes over about 2,430 games, and about 26 early takes per half.
- **Umpires:** joined from Retrosheet `umphome` on date, home team and **home starting pitcher**, which tells doubleheader games apart. Retrosheet ids are mapped to MLBAM through the Chadwick register.
- **The Oakland fix:** Statcast calls Oakland `ATH` in all three years, but Retrosheet calls it `OAK` in 2023–24. With that fixed, the match is **100%** in all three seasons, up from the screen's 96.6%, and no doubleheader is dropped.
- **Location at mid-plate:** rebuilt from the 9-parameter path. A four-seamer sits 0.7 in lower there than at the front of the plate, a curveball 1.5 in lower. This cut the league model's log loss on all takes by about 37e-4 per take (0.16496 to 0.16127 in 2023), confirming C26.
- **One model per season:** the league call model is fitted inside each season, out of fold by game, with week × height-band offsets. A league-wide change between seasons, including the 2026 shorter top, becomes part of the baseline, not a game effect.
- **Cross-half design:** early calls for one team's battery are compared with late calls for the other team's battery. They share only the umpire, the night, the venue and the series.
- **Code:** `zone.py` (one function per calculation), `dev.py`, `dev_extra.py`, `judge.py`, `dryrun_adapter.py` and `test_feed_info.py` (`fetch_plate_umps.py` was deleted: umpires now come from the raw feeds). Reused: `poc/analytics/lib/harness.py` `cluster_boot`, the screen probe's league model, C26's plane geometry and the ABS study's challenge join.

## Results, by development season (mid-plate, original calls)

### (a) Persistence across batteries

The covariance (logit²) of early and late deviations from the umpire's own season level.

| | 2023 | 2024 | 2025 |
|---|---|---|---|
| Cross-half (other battery) | 0.068 [0.047, 0.089] | 0.060 [0.037, 0.081] | 0.066 [0.044, 0.091] |
| Same-half (same battery) | 0.106 | 0.086 | 0.086 |
| Cross ÷ same (pass ≥ 0.50) | 0.64 | 0.70 | 0.77 |
| (a) | pass | pass | pass |
| Games | 2,418 | 2,420 | 2,395 |

- Measured against the live prior instead of the season level, the cross-half figures are 0.082, 0.076 and 0.077. The extra 0.01 is the umpire's own level leaking in, which is why the primary removes it.
- At the front plane the cross-half figures are 0.065, 0.049 and 0.062: the same conclusion.

### (b) Forecast of late edge calls beyond the alternative

The alternative is the umpire prior (faded career), his last 3 games, the venue's previous 3 games, the earlier games of this series and the score margin. Edge calls are innings 4–9 with league p between 0.1 and 0.9, about 52,000 per season. Gains are log loss per call, ×10⁻⁴.

| | 2023 | 2024 | 2025 |
|---|---|---|---|
| Gain from the cross-half early read | 4.3 [1.1, 7.5] | 3.9 [1.0, 6.9] | 5.0 [1.8, 8.3] |
| Career gain over the league model | 22.1 | 16.4 | 13.1 |
| Gain ÷ career (amended pass ≥ 0.15) | 0.20 | 0.24 | 0.38 |
| (b), amended rule | pass | pass | pass |
| Original rule (≥ 0.50, now description) | no | no | no |

Context from `dev_extra.py` (description, not tests):

- **Early read from the same half** (the same battery): gain 12.3, 9.3 and 8.9, about 0.56–0.68 of career.
- **Both halves together,** which is what a live callout would use: 14.6, 11.9 and 12.2, about 0.66–0.93 of career. That passes the ratio, but it carries the battery.
- **Plain all-earlier-dates career** instead of the faded prior: ratio 0.20, 0.27 and 0.43. Still a fail.
- **Without the series term** (the earlier run): 4.6, 4.0 and 5.1. The series term takes only about 0.2 off.

### Secondary reads

| | 2023 | 2024 | 2025 |
|---|---|---|---|
| S1 low tilt (a): cross-half, ratio | 0.047 [−0.04, 0.10], 0.29 fail | 0.057 [0.02, 0.09], 0.37 fail | 0.125 [0.08, 0.18], 0.66 pass |
| S1 low tilt (b): gain ×10⁻⁴ | 3.2 [−0.4, 6.6] fail | 3.2 [−1.9, 8.2] fail | 0.1 [−5.8, 5.6] fail |
| S2 K−BB, pts per SD of the cross-half read | +0.20 [−0.29, 0.61] | +0.06 [−0.30, 0.60] | −0.06 [−0.58, 0.31] |
| K−BB with a same-half read (the screen's form) | +0.34 [−0.02, 0.83] | +0.56 [0.13, 1.08] | +0.59 [−0.22, 0.70] |

The screen's "0.38 points per SD" strikeout-and-walk effect is the battery. A pitcher who gets the edges early keeps getting them because of his command and his catcher, not the umpire's night. Measured across batteries, it is zero.

### Placebos and negative controls (cross-half form)

| | 2023 | 2024 | 2025 | Expected |
|---|---|---|---|---|
| P1a same series, next game, other plate umpire | 0.028 [0.004, 0.053] | 0.001 [−0.03, 0.03] | 0.005 [−0.02, 0.03] | < primary |
| P1b same venue within 4 days, other series and umpire | 0.018 [−0.01, 0.05] | 0.003 [−0.03, 0.03] | −0.014 [−0.05, 0.02] | < 0.5 × primary |
| P2 same umpire, his next game | −0.004 [−0.03, 0.02] | −0.004 [−0.03, 0.02] | 0.008 [−0.02, 0.03] | < primary |
| N1 late pitch speed against own norm (correlation) | −0.013 | 0.000 | −0.007 | interval includes 0 |

- All pass.
- **The series, not the park:** the round-2 umpires lens credits the shared part to the series, and our numbers agree. When something carries to the next day, it carries within the series (2023: 0.028). A different series at the same venue carries almost nothing.
- **Wording:** credit "tonight's environment" or "this series' environment", never "the park". The alternative in (b) now includes the earlier games of the series (lead's note, 2026-12-04).
- **The umpire's form** beyond his season level is zero (P2). The persistent part is specific to the night, but not necessarily to the umpire.
- **Same night, other venues** (P3, from the adversary): −0.003, 0.000 and −0.001, all intervals including 0. Nothing league-wide on a date fakes it.
- **Doubleheader partner, other plate umpire** (P4, from the adversary; pooled over 90 doubleheaders): 0.122 [0.001, 0.255], against 0.112 within those same games. This judge's own construction gives 0.061 [−0.008, 0.127] against 0.050, and it prints FLAG on the 2025 dry run. It is underpowered (SE about 0.065), but it is the only placebo that shares the day and the venue, and its point estimate is as large as the effect. Development data cannot separate the umpire's night from what the day shares at that park (doubleheader placebo 0.12 [0.00, 0.25] against 0.11 within the same games). So this result is credited to **tonight's zone**, never to "the umpire's zone tonight".
- **Venue tracking** (adversary, `attack3.py`): a horizontal shift of tonight's zone is mostly the venue. 75% of it reappears days later under other umpires and another series, so a fixed catcher-view offset is tracking calibration. The vertical shift carries partly into the next game of the series (0.036, about 22% of within-game). The overall size statistic used here does not carry across days, because the calibration offsets roughly cancel in it.

### Description

| | 2023 | 2024 | 2025 |
|---|---|---|---|
| Cross-half covariance, innings 4–6 | 0.062 | 0.063 | 0.074 |
| Cross-half covariance, innings 7–9 | 0.070 | 0.060 | 0.047 |
| Game-night spread beyond the umpire's level (SD, logit) | 0.26 | 0.24 | 0.26 |
| Umpire spread (SD, logit) | 0.22 | 0.20 | 0.18 |
| Reliability: one half's 3 innings, both halves | 0.09, 0.17 | 0.09, 0.17 | 0.09, 0.16 |

- **Same half:** the same-half figure decays from innings 4–6 to 7–9 (2023: 0.143 to 0.070). Relievers and new hitters arrive.
- **Cross half:** decays much less. That fits a night effect plus a fading battery effect.
- **Umpire spread is shrinking.** It narrows every year, which looks like umpires converging, perhaps as the challenge system approached. This is why the (b) ratio rose from 0.20 to 0.38.

## Power for 2026

500 game-resamples of each season, with the pass rule applied to each:

| Part | 2024 | 2025 |
|---|---|---|
| (a) | 0.93 | 0.99 |
| (b), floor 0.15 | 0.70 | 0.83 |
| **PASS** ((a) and (b) on the same resample) | **0.63** | **0.87** |
| (b) under the original 0.50 rule | 0.03 | 0.21 |

**Restated after verification (Fix 5).**

- 2026 has a fixed ABS zone per batter. On a 2026-like fixed per-batter zone (the adversary's `attack.py abs`, using this build's power functions), power is 0.66 (2024) and 0.49 (2025).
- On that zone, 2025's (b) gain drops to 2.5 [−0.02, 5.1] ×10⁻⁴, ratio 0.19, and fails its interval leg.
- **Power is about 0.55–0.75, central about 0.57, not 0.75.** A 2026 FAIL on (b) would not be surprising.
- The description line will most likely say it is not half as useful as the umpire's career.

## Threats

1. **The pass mark was moved after development.** (b)'s ratio floor of 0.15 was chosen after development showed 0.20 to 0.38. It is honest as a materiality floor, but it is post-hoc. The original 0.50 rule fails in every development season.
2. **Umpires and overturns come from the raw 2026 feeds** (`statsapi_raw_1_2026/`, being fetched).
   - The parser was tested only on three 2024 sample feeds. It found the plate umpire in all three, matched Savant's pitch keys exactly, and read two real Triple-A ABS overturns.
   - A game without a feed falls back to the extract's `ump` (probably empty, so the game is dropped and counted) and to the ABS study's challenge table (`abs-challenge/scratch/challenges2026.parquet`) for overturns.
   - The judge warns if the fetch's DONE file is missing.
3. **Fixed after verification.** The build adversary found three defects in the 2026 path:
   - The parser missed ABS challenges stored on the **play**: strike-three and ball-four challenges, where the extract's `review` flag is False.
   - The flip rule flipped any overturned review, not only ABS ones.
   - The ratio legs passed automatically when the career gain or the same-half covariance was ≤ 0.

   All are fixed (PREREG fixes 1–4).
   - Gates now stop the judge before any outcome if `MJ` is absent, if another review type overturns more than 20 takes, or if under 99% of games reconcile with `absChallenges` or of review keys match the extract's call.
   - The mock dry run now includes play-level overturns and non-ABS overturns, so its checks can fail.
   - The margin rebuild runs before the pitch filter.
4. **Tonight's zone, not the umpire's.** The doubleheader placebo (above) means the shared part cannot be attributed to the umpire. The tests stay valid, but the wording has changed.
5. **The 2026 plane** is assumed to be mid-plate (Savant changelog). The judge checks this against the ABS drawer before any outcome; the test is valid on either plane because the league model is refit inside 2026.
6. **Challenge-era umpires may call differently:** more conservative edges, and learning within a game after an overturn. That could shrink tonight's zone. It is a real finding if it happens, not a flaw.
7. **The series environment in 2023** (P1a 0.028) is real but small. It is now in the alternative.
8. **Variants:** 12 configurations were tried on development data (see PREREG). The (a) reference, season leave-out, was picked after stage 1, but both references pass in every season.

## Callout

Only with the shrunk forecast, never raw counts:

> "Tonight's zone has given the visiting pitchers the low strike early. Tonight's zone tends to carry over a little to the other side too, so the home pitchers may steal a borderline call or two over the next few innings." (Size: one SD of the shrunk one-half read is about 0.08 logit, roughly 0.2 extra called strikes per half over innings 4–9; quote the shrunk value, never raw counts.)

Do not mention strikeouts unless S2 passes on 2026.

Fan fact, held in all three seasons:

> "Night to night, tonight's zone moves more than umpires differ from one another."

Development data cannot separate the umpire's night from what the day shares at that park (doubleheader placebo 0.12 [0.00, 0.25] against 0.11 within the same games). So never say "this umpire's zone tonight".

## Verification (2026-12-04, before 2026 was opened)

- **Blind rebuild** (`verify/C11/REBUILD.md`): AGREES.
  - (a) 0.060 / 0.059 against our 0.060 / 0.066.
  - (b) gain 5.2 / 4.5 ×10⁻⁴; ratio 0.31 / 0.36.
  - Its one ambiguity was the league-grid smoothing: a blurred grid gives about 0.6 times the covariance but the same pass/fail. It is now written into PREREG: a pseudo-count of 10 calls toward a 2 × 2 coarse cell, no kernel, and no cell-information minimum.
- **Build adversary** (`verify/C11/ATTACK.md`): FIX-BEFORE-JUDGING. All seven fixes are applied (see PREREG).
  - It also confirmed that the result is not the battery, the count model (a richer model passes every part), catcher framing, a league-wide date shock, the venue across days, the bootstrap unit, or noise: 0 of 20 permutations passed (b)'s interval.
  - Intervals hold under umpire clustering.
