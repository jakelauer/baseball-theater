# C15 blind rebuild: the bat speed tape

**Verdict: AGREES.** The rebuild, written from the prose of `pocs/C15/PREREG.md` alone, lands on the builder's development numbers. On 2024 it matches to the decimal, with the same sample size. On 2023 it lands inside the builder's interval, and matches exactly once the season's last day (1 October) is counted as part of "August to September".

## What I read, and what I did not

- Read: `COMMON.md`, `screen/NOTES.md`, `pocs/C15/PREREG.md`, and the shared library `poc/analytics/lib/` (`pa_baseline.py`, `harness.py`, `pitches.py`) that the prereg and COMMON.md name.
- Not read: the builder's `pocs/C15/*.py`, `DEV-RESULT.md`, and `frozen.json`. I refitted the 20-term bat-speed adjustment from the prose instead of loading the frozen coefficients.
- No 2025 or 2026 file was opened. The script refuses any season other than 2023 or 2024.
- Code: `verify/C15/rebuild/rebuild.py`. Outputs: `verify/C15/rebuild/out/` (`rebuild_2024.json`, `rebuild_2023.json`, two 2023 sensitivity files, run logs). Each run took under 30 seconds on 1 core, at a peak of 1.6 GB.

## Result against the builder

All numbers are wOBA points per standard deviation (SD) of the teammate-relative reading. One wOBA point is 0.001 wOBA. Intervals are 95%, from 2,000 bootstrap resamples of game days, seed 15.

| Season | Builder | Rebuild | Inside the builder's interval? |
|---|---|---|---|
| 2024 | +5.4 (+1.5 to +9.2), n = 79,629 PAs | **+5.44 (+1.48 to +9.24)**, n = 79,629 PAs, 177 game days, p = 0.007 | Yes. Gap 0.04 |
| 2023, 1 Aug to 30 Sep | +1.8 (−5.5 to +9.2) | +1.27 (−6.64 to +8.85), n = 23,053 PAs, 61 days | Yes. Gap 0.5 |
| 2023, 1 Aug to 1 Oct (season end) | same | **+1.85 (−5.50 to +9.23)**, n = 23,510 PAs, 62 days | Yes. Exact |

Other quantities the prereg quotes, all reproduced:

- Adjustment fit R² 0.1106 on 411,751 competitive swings (prereg: 0.111).
- 1 SD of the reading: 2.51 mph in 2024 (prereg: 2.5 mph).
- Bat-speed fill among 2024 swings: 93%. It is 0% in March 2024, so those days drop out.

The pass rule, applied to 2024 as a dry run: the estimate is above +3.0, the lower bound is above 0, and the primary passes Benjamini-Hochberg (BH) at q = 0.05 (p 0.007 against a threshold of 0.025). On 2023 it fails (p 0.75), as the builder reported.

## The side arm (no builder number to compare)

The prereg quotes no development number for the decision side arm, so this is a record only. On 2024 it gives −0.78 (−4.57 to +2.90), p 0.68, n = 88,102 PAs. On 2023 (to 30 September) it gives −0.09 (−9.66 to +8.35). This fits the prereg's power simulation, which assumed the side arm's true effect is zero.

## Descriptive checks on 2024 (the prereg's own reads, as rebuilt)

| Check | Rebuild 2024 | Required | Status |
|---|---|---|---|
| Previous game's reading in place of tonight's | −0.70 (−4.70 to +3.14) | Below half the primary (2.72) | ok |
| Next game's reading (future placebo) | −0.01 (−4.64 to +3.99) | Below half the primary | ok |
| The night inside the primary model | +0.27 (−0.73 to +1.25) | Interval covers zero | ok |
| Top fifth minus bottom fifth (secondary read 1) | +14.3 points | descriptive | — |
| Readings with 3 or fewer swings (secondary read 2) | +7.54 (+3.08 to +12.55) | descriptive | — |
| Readings with 4 or more swings | +0.63 (−7.17 to +8.54) | descriptive | — |

On 2023 (to 30 September), the 3-or-fewer slice is +3.2 and the 4-or-more slice is −2.9. In both seasons the effect lives in the short readings. The prereg already says that this blocks the screen's callout rule ("top fifth, 4 or more swings"). I did not rebuild three checks: the whiff-and-foul-only reading, the negative-control outcome, and survivorship.

## Where the prose was ambiguous, and what I chose

None of these readings changes the 2024 result: the rebuild matches the builder's sample size exactly, so the choices almost certainly coincide. The two places that move a number are items 1 and 2, and both concern the 2023 development quote only, not the 2025 judge.

1. **"2023 August to September."** Read literally (1 August to 30 September), it gives +1.27. Only 1 August to 1 October, the last day of the 2023 regular season, reproduces the builder's +1.8 (−5.5 to +9.2). Suggested fix: "2023 from 1 August to the end of the regular season (1 October)".
2. **How a 2023 residual is formed.** The shared baseline sets every 2023 residual to zero, and the prereg describes the residual only for the judge ("fitted on 2024, with 2023 as its discarded first season"). I applied the 2024-fitted weights to 2023 skill-to-date, with no prior-season term (there is no 2022 pitch data). Raw wOBA instead gives +1.50, so the choice moves the estimate by 0.2 points. Suggested fix: one sentence saying how the 2023 replication's residual was built.
3. **"Trip."** I read it as his nth plate appearance in the game (the nth distinct `at_bat` he appears in), not the pitcher's time through the order. A plate appearance that ends without an `is_pa` event (for example, an inning-ending caught stealing) still counts as a trip.
4. **The floor's "previous 300 swings."** All his earlier swings that carry a bat-speed reading, competitive or not, across the season boundary, from earlier days only. The 10th percentile uses linear interpolation. With fewer than 150 earlier swings, the floor is 62.1 mph.
5. **Adjustment terms.** "Horizontal location signed toward the batter": `px` for a left-handed batter and `−px` for a right-handed batter (Savant `plate_x` is from the catcher's view). "Height within the zone": `(pz − sz_bot) / (sz_top − sz_bot)`. The count is one-hot, with 11 dummies plus an intercept. The pitch group uses fastball as the base and dummies for breaking and offspeed; a pitch with no group falls into the base. That makes the 20 coefficients the prereg counts.
6. **Norm.** I read "the last 300 competitive swings, with at least 100" as the mean of up to 300 swings, available once he has 100.
7. **"At least 4 teammates."** Four or more teammates other than him, each with a reading in the same game.
8. **The teammates' late-trip mean in the outcome.** Weighted by plate appearance, over all his teammates' trip-3-and-later PAs, whether or not those teammates have a reading, and leaving him out.
9. **Standardizing.** Each regressor is standardized over the analysis rows, which are plate appearances, so batter-games with more late trips weigh more.
10. **30-day form.** Calendar days from 30 days before up to the day before; 0 when he has no plate appearance in that window.
11. **The side arm.** The zone is 17 inches wide plus a ball radius of 1.45 inches on every side. Decision pitches are balls, called strikes and swings that have a location, including swings with no bat-speed reading. The norm's weights are 0.5^(k/30) for the batter-day k days back. The minimum is 1 pitch in trips 1 and 2. The side arm uses its own analysis rows, which are not limited to batter-games that also have a bat-speed reading.
12. **Bootstrap.** Whole game days are resampled. The interval is percentile-based, and p comes from a normal approximation using the bootstrap SE.

## Bottom line

The metric and the primary test are specified tightly enough that an independent build reproduces the 2024 result exactly. The only sentence worth fixing is the 2023 date range (item 1), with an optional note on the 2023 residual (item 2). Neither affects the 2025 judge.
