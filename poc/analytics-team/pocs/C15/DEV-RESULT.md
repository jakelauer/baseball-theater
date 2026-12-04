# C15 development result: the bat speed tape

## In plain words

We asked whether a hitter's swing speed in his first two trips tonight says something about his later trips tonight. Two things are taken out first:

- **his own normal swing speed**, from his last 300 competitive swings;
- **his teammates' swing speed the same night**, which carries the park, the weather, the tracking calibration and the opposing starter.

On 2024, the season the screen had already probed, the answer is yes, and it is small. One standard deviation of the reading is 2.5 mph faster than his teammates, against his own norm. Such a hitter's later trips run about 5 wOBA points better than his teammates' later trips. Results so far add nothing in this design.

On the fresh part of 2023 (August and September) the same test gives about 2 points, with an interval that covers zero. So the honest development estimate is about +4.6 points per SD, give or take 3.5. The frozen test on 2025 has roughly a coin-flip chance of passing if that estimate is the truth.

One warning sign stands out. The effect sits in hitters with only 1 to 3 competitive swings in their first two trips, not in those with 4 or more. A physical "live bat tonight" signal should grow with more swings, not shrink.

Data: Baseball Savant pitch-level Statcast, 2023 (bat tracking from July) and 2024. No 2025 or 2026 data was opened.

## Setup

- **Frozen constants.** These come from development swings (`fit_frozen.py` writes `frozen.json`):
  - league floor 62.1 mph;
  - adjustment R² 0.111;
  - a 0-2 count costs 1.9 mph and a 3-0 count adds 2.7 mph, both against 0-0;
  - pitch-speed slope −0.02 mph per mph.
- **Competitive swings.** 129,796 in 2023 and 283,721 in 2024.
- **Outcomes.** 2024 uses the shared baseline (`pa_with_baseline`, fitted on 2024). 2023 has no previous season in the pitch data, so for development only it uses in-season skills with the same coefficients (`baseline_2023_insample`). The judge never uses that variant.
- **Intervals.** 2,000 bootstrap resamples of game days. "Points per SD" means wOBA points (0.001) per standard deviation of the predictor.

## Main table (frozen model; controls: results so far, 30-day form, the night)

| | 2024 | 2023 Aug–Sep |
|---|---|---|
| Plate appearances (trip 3+) / batter-games / days | 79,629 / 37,971 / 177 | 23,510 / 10,819 / 62 |
| **Teammate-relative reading (primary)** | **+5.4 (+1.5, +9.2), p = 0.007** | **+1.8 (−5.5, +9.2), p = 0.63** |
| Results so far (control) | −0.0 (−3.9, +3.8) | −6.1 (−13.2, +1.1) |
| 30-day form (control) | +3.1 (−0.6, +7.0) | −1.7 (−8.2, +4.5) |
| The night (control) | +0.3 (−0.7, +1.3) | +1.6 (−1.4, +4.7) |
| Side arm: swing-and-take decisions | −0.8 (−4.6, +2.9) | +0.9 (−4.0, +5.3) |
| Frozen rule verdict | PASS (side arm FAIL) | FAIL |

Pooled across both, by inverse variance, the primary is +4.6 ± 3.5 points per SD.

## Placebos and negative controls

| Check (required result) | 2024 | 2023 Aug–Sep |
|---|---|---|
| Previous game's reading (below half the primary) | −0.2 (−4.4, +3.9) ok | −3.1 (−10.6, +4.6) ok |
| Next game's reading (below half the primary) | −0.1 (−4.0, +3.8) ok | +0.3 (−7.5, +8.3) ok |
| Whiff and foul swings only (same sign) | +6.6 (+1.8, +11.4) ok | +1.6 (−7.4, +11.0) ok |
| Negative-control outcome: previous game's late trips (interval covers zero) | −1.0 (−5.1, +3.1) ok | +2.1 (−6.3, +10.6) ok |
| The night inside the primary (interval covers zero) | ok | ok |
| No-trip-3 share by fifth of the reading, % (each within 4 of the mean) | 12.5, 10.4, 10.3, 11.2, 13.3 ok | 11.8, 9.1, 8.6, 9.0, 11.2 ok |

The checks say three things:

- **It is tonight, not his form.** The previous and next games' readings carry nothing.
- **It is not contact quality.** Whiffs and fouls alone give the same sign.
- **It is not the night.** The night predicts the raw outcome (+3.7 on 2024, secondary read 3) but not the teammate-relative one.

## Secondary reads

| | 2024 | 2023 Aug–Sep |
|---|---|---|
| Top-fifth minus bottom-fifth gap, wOBA points | +14.1 (+2.3, +26.0) | +1.1 (−21.9, +22.4) |
| Readings with 3 or fewer swings | +7.5 (+2.7, +12.4), n = 49,099 | +3.9 (−5.5, +13.3), n = 14,499 |
| Readings with 4 or more swings | +0.6 (−6.9, +8.4), n = 30,530 | −2.8 (−13.4, +7.3), n = 9,011 |
| The night against the raw outcome | +3.7 (+0.3, +7.4) | +2.7 (−4.1, +9.7) |

## Other variants tried (all reported)

| Variant | 2024 | 2023 Aug–Sep |
|---|---|---|
| Primary with no controls | +5.4 (+1.5, +9.3) | +1.1 (−6.1, +8.5) |
| Results so far alone, teammate-relative outcome | +0.2 (−3.6, +4.1) | −6.0 (−13.1, +1.2) |
| Teammate-relative results so far alone | +0.2 (−3.9, +4.3) | −6.6 (−14.0, +1.0) |
| Primary with teammate-relative results so far as the control | +5.4 (+1.5, +9.2) | +1.9 (−5.5, +9.3) |
| Primary plus pitch speed on his early swings as a control | +5.4 (+1.4, +9.2) | +1.8 (−5.7, +9.2) |
| Pitch speed on his early swings (was the negative control, dropped) | +4.3 (+0.7, +8.0) | +2.8 (−6.2, +11.6) |
| Raw reading against raw outcome (the shortlist's original framing) | +5.8 (+2.5, +9.3) | +2.0 (−4.9, +8.8) |

Pitch speed on his early swings was meant to be a null. On 2024 it predicted the outcome, which makes it a poor negative control. It is probably approach (swinging at fastballs, not chasing spin). It is uncorrelated with the reading (r = 0.02 and 0.03), and controlling for it leaves the primary unchanged. It was replaced by the negative-control outcome before freezing (see PREREG.md). It may be an idea worth its own test.

## How noisy one reading is

The split-half correlation between trip 1 and trip 2 is 0.127 on 2024 and 0.121 on 2023:

- true tonight-state SD 1.09 mph;
- swing-to-swing noise SD 3.37 mph;
- median 3 competitive swings per batter-game (mean 3.2).

| Competitive swings | 1 | 2 | 3 | 4 | 6 | 8 |
|---|---|---|---|---|---|---|
| Share of a reading that is signal (shrink factor), 2024 | 0.09 | 0.17 | 0.24 | 0.29 | 0.38 | 0.45 |

A "+2 mph tonight" reading on 3 swings means about +0.5 mph of real change.

## Threats

1. **Selection on 2024.** The screen picked this design after probing 2024 (about 9 cuts), and this build fitted 11 more models of the reading there (the 2 frozen versions and 9 variants), besides the placebos. The fresh 2023 August–September replication is a third the size and gives +1.8. The truth may be nearer 2 than 5. At +1.8 the judge passes 9% of the time.
2. **The swing-count pattern points the wrong way.** On both seasons the effect lives in readings with 3 or fewer swings. Possible reasons:
   - an early-count intent or aggression signal, not physical sharpness;
   - something about quick at-bats.

   Neither is tested. If 2025 repeats it, the screen's callout rule (top fifth, 4 or more swings) is empty.
3. **Results so far is the wrong yardstick for "better than the alternative".** Within the team and night, results so far carry nothing on 2024 (+0.2), and are negative on 2023. So "adds to his results so far" is true but easy. The stronger alternative, 30-day form, is in the model as a control. The earlier rolling-xwOBA and exit-velocity test (T14) failed, so it was not re-run.
4. **Survivorship** is U-shaped but within the 4-point mark on both seasons.
5. **The 2023 baseline differs** from the judge's (in-season skills only). Teammate-relative outcomes cancel most of the difference, but not all.
6. **2025 calibration.** A league-wide or per-park bat-tracking change cancels within the night. A change that hits some hitter types and not others would not cancel.

## Callout

None now. The judge has not run.

If 2025 passes with all checks, and secondary read 2 shows the effect in readings with 4 or more swings, this is the most that could be said: "His swing has been quicker than his teammates' tonight; hitters like that tend to do a little better later in the game than their line so far suggests." Never quote the raw mph and never a points figure for one hitter.

If the effect again sits only in short readings, say nothing per hitter.

## Files

- `c15.py`: every calculation.
- `fit_frozen.py`: writes `frozen.json`.
- `develop.py`: this page's numbers, written to `scratch/dev_results.json` and `scratch/develop.out`.
- `judge.py`: the frozen test.

Run times: development 33 s at 1.1 GB peak; the judge dry run 13 s at 0.8 GB, single thread.
