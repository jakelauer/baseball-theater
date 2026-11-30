# Adversarial check of win-curve and known-stories

## Summary (max 250 words; the lead reads this first)

I re-ran the key numbers with my own code (same data, no use of their scripts, except one input noted below). Most numbers reproduce. Several readings do not hold up.

**win-curve**
- The fixed numbers reproduce: real wins on PythagenPat is 1.002 before 2015 and 0.928 after; as-built held-out slope 0.883; no-scale 0.824; top-bin gap +3.66; the innings term (4.4-4.9%) and replacement term (3.1-3.7%).
- The post-2015 drop is real and is not the 2020 runner or 2020. It is already there in 2015-2019 (0.936) and 2015-2018 (0.906). The post-minus-pre difference is -0.075 (-0.123, -0.025).
- It is a drift, not a step. Slopes fall steadily over 27 seasons (-0.005 a year, p 0.002), and 2005-2014 is already about 0.97.
- The "lumpier scoring" mechanism is **weakened**. The cross-season correlation with run dispersion (-0.39) falls to -0.23 (p 0.25) after detrending, and is +0.04 inside 1998-2014. It is two trends moving together.
- K9 (0.99 held out) is **post hoc and target-dependent**. Fit the same level on PythagenPat and the held-out slope is 0.92; on BaseRuns or third-order, 0.98. It works because the target's compression happens to equal the drift.
- K3 is a fitted 4.5% scale in structural clothing. It leaves held-out calibration unchanged (0.893 vs 0.883).
- The other-half checks used to rank conversions are now inadmissible under the owner's ruling.

**known-stories**: Arrieta's numbers and the 89% / 26% arithmetic **confirmed**. The 26% label "real change" is **weakened**.

## Verdict table

| Claim (target agent) | Grade | Evidence (mine vs theirs) |
| --- | --- | --- |
| WC: real wins on PythagenPat, 1.00 before 2015, 0.93 after | confirmed (as a drift, not a step) | 1.002 (0.971, 1.032) / 0.928 (0.891, 0.967). Theirs 1.001 / 0.928 |
| WC: the drop is not the 2020 runner, 2020, or seven-inning games | confirmed | 2015-2019 0.936 (0.879, 0.996); 2015-2018 0.906; 2021-2025 0.920. 2020 excluded in all |
| WC: "1.00 before 2015" | weakened | 1998-2005 1.024; 2006-2014 0.976; 2010-2014 0.969. Per-season trend -0.0047 a year (p 0.002) |
| WC: drift matches lumpier scoring | weakened | levels r -0.39 (p 0.04); first differences -0.28 (p 0.16); detrended -0.23 (p 0.25); pre-2015 only +0.04 |
| WC: as-built held-out slope 0.883; no scale 0.823; top gap +3.65 | confirmed | 0.883 (0.841, 0.921); 0.824; +3.66. 1998-2014: 0.971 and 0.906 |
| WC: innings term -4.2/-4.5%, replacement term +3.1/+3.5% | confirmed | innings 4.9% / 4.4%; replacement 3.7% / 3.1%; run-diff slope 0.937 / 0.934 (identical) |
| WC: the two structural fixes give 0.987 in 1998-2014 with no fitted scale | confirmed, overstated | mine 0.991 (b 0.964 vs their 0.895). But b is a fitted constant, and K3 is in effect a ~4.5% scale |
| WC: structural fixes were derived without peeking at 2015-2025 | weakened | The fitted parts (b, levels) use <=2014 only. But the authors say the drift was seen first and every design was informed by it |
| WC: structural fixes help held out | refuted (their own number) | K3 0.893 (mine) / 0.890 vs as-built 0.883. Nothing gained held out |
| WC: K9 gives held-out 0.99 | weakened (post hoc, target-dependent) | Fit on w_bsr: 0.982 (0.939, 1.024); w_third 0.984; **w_pyth 0.920 (0.880, 0.960)**; real wins (K7) 0.901. In 1998-2014 K9-like gives 1.09 |
| WC: wasted runs are not a team trait | confirmed (weaker than stated) | My odd/even r of excess 0.076 (0.010, 0.145) vs theirs 0.015 (-0.06, 0.09). Both small. Mine includes a possible misfit of the quality curve |
| WC: noise cannot explain the over-spread | confirmed (logic) | Team totals are arithmetic on own plays. I did not re-simulate |
| WC: other-half checks rank conversions (K6, K8 "cost 0.16-0.25 wins") | could not check, and inadmissible | The owner removed half-season tests from the evidence. These rows should be dropped |
| KS: Arrieta 2015 first/second half | confirmed | Pitching-only WAA 1.70 / 3.60 (theirs 1.80 / 3.50, which includes batting and fielding). Miss +2.1 / +2.4 (theirs 2.3 / 2.5) |
| KS: 2 of 40 random draws as large | confirmed | 6.8% (any split), 3.6% (18/15 split sizes); their 5% |
| KS: per-180-IP column and the 3.2-win swing | confirmed, mislabelled | The column is pitching-only WAA per 180 IP (2.7 / 5.9). The "WAA" column beside it is all-in (1.72 / 3.78). Mine 2.5 / 6.0, swing 3.5 |
| KS: 162-game team scale (4.3 wins) | confirmed | 2.28 x (162 / 74 games) x 0.862 = 4.3 |
| KS: hitter swing sd 2.73, corr 0.33; pitcher 2.60, 0.28 | confirmed | 2.73, 0.331; 2.60, 0.277; random-split sd 2.63. Input is their per-game table, so this checks the statistics, not the credit |
| KS: 89% of squared error beyond same-half accounting | confirmed (arithmetic), weakened (reading) | 1 - 3.03² / 9.14² = 0.890. "Player rates not carrying over" also holds the ballast, the regression map and the target's own noise |
| KS: 26% of the chronological error is real change | weakened | (10.62² - 9.14²) / 10.62² = 26.0%, but it also holds map miscalibration (fitted on random splits), unequal halves and a second-to-first-half bias of -3.3 wins. The authors' own estimate of real hitter change is 6.6% of variance |

## Details

**Files.** All mine, run from the worktree root: `slope.py`, `calib_check.py`, `innings_check.py`, `innings_effect.py`, `k9_check.py`, `drift_mech.py`, `wasted_check.py`, `arrieta_check.py`, `swing_check.py`. Data is read-only from `$WARDATA`.

**1. Drift by sub-period** (`slope.py`). I computed PythagenPat per team (`x = RPG^0.287`), and regressed real wins above .500 on Pythagorean wins above .500 through the origin. Intervals are bootstrapped over team-seasons. Each is 2020 excluded.

| Period | n | Slope (95% CI) |
| --- | --- | --- |
| 1998-2014 | 510 | 1.002 (0.971, 1.032) |
| 1998-2005 | 240 | 1.024 (0.981, 1.065) |
| 2006-2014 | 270 | 0.976 (0.932, 1.020) |
| 2010-2014 | 150 | 0.969 (0.919, 1.023) |
| 2015-2025 | 300 | 0.928 (0.891, 0.967) |
| 2015-2018 | 120 | 0.906 (0.835, 0.988) |
| 2015-2019 | 150 | 0.936 (0.879, 0.996) |
| 2021-2025 | 150 | 0.920 (0.872, 0.966) |
| 2021-2023 | 90 | 0.921 (0.870, 0.973) |
| 2024-2025 | 60 | 0.918 (0.813, 0.997) |

- Difference post minus pre: -0.075 (-0.123, -0.025).
- Best exponent multiplier on PythagenPat: 1.00 for 1998-2014, 0.925 for 2015-2025, 0.935 for 2015-2019.
- The 2015-2019 seasons have no extra-inning runner, no 2020 shortening and no seven-inning games. So those cannot be the cause.
- Team quality also spread out (SD of Pythagorean wins above .500: 10.9 before, 13.2 after). A fixed exponent that is slightly too steep shows more when the spread widens. I could not separate "lumpier scoring" from "wider spread with a misfit curve". The authors' own table shows the recent residual is negative for top teams (-0.47 wins) and positive for the middle (+0.43), which is a curve-shape pattern.

**2. Dispersion mechanism** (`drift_mech.py`). Runs per team-game, variance over mean, by season. Their "matches lumpier scoring" is a correlation across 27 seasons between two series that both trend. Levels -0.39 (p 0.04); first differences -0.28 (p 0.16); after removing a linear trend -0.23 (p 0.25). Within 1998-2014 alone it is +0.04. I count this as unproven, not refuted.

**3. Calibration table, re-derived** (`calib_check.py`, `k9_check.py`). Predicted wins = .500 plus per-stint team sum of `war_seq` minus `REP*G`, from `player_season.parquet` (810 team-seasons all matched). Slope of real wins on predicted, through the origin.

| | 1998-2014 | 2015-2025 | Theirs (held out) |
| --- | --- | --- | --- |
| As built (K0) | 0.971 | 0.883 (0.841, 0.921) | 0.883 |
| No scale (K1) | 0.906 | 0.824 | 0.823 |
| K3 (innings-aware, per-game replacement; replacement set to exactly `REP*G`) | 0.991 | 0.893 | 0.890 |
| K9-like, level fitted <=2014 on BaseRuns | 1.089 | 0.982 (0.939, 1.024) | 0.990 on neutral target |
| level fitted on third-order | 1.092 | 0.984 | not run by them |
| level fitted on PythagenPat | 1.021 | **0.920** (0.880, 0.960) | not run by them |
| level fitted on real wins (K7) | 0.991 level | 0.901 | 0.901 |

- My K3 uses my own `b` (0.964, regressing half innings pitched minus batted on real win margin, <=2014). Theirs is 0.895. They may count differently. The effect is small. It tells nothing about which `b` is right.
- Top-bin gap as built: 22.94 predicted vs 19.28 real = +3.66 (theirs +3.65).
- Real wins on BaseRuns wins: 1.049 before, 0.974 after. So BaseRuns compresses real spread by ~5% before and ~2.6% after on this measure. Theirs is "6% in both eras", measured differently.

**4. What K9 is.** It fits a level against a target that compresses team spread (BaseRuns, third-order). The held-out drift in real wins per run is also a compression of about 7%. K9's 0.99 is those two matching. Change the target to PythagenPat, which does not compress, and the same procedure gives 0.92. In 1998-2014, where the drift is absent, K9 under-spreads (1.09). The authors list this under Threats; it should be in the Summary. It is not a calibration result. Fitting on a target after seeing which target works held out is a forking path.

**5. Innings term** (`innings_check.py`, `innings_effect.py`). Half innings = outs recorded divided by 3, from event data. The team difference (pitched minus batted) has SD about 10-13 half innings and correlates 0.946 with run differential. A team with 28 more half innings pitched than batted gains 14 credited runs it never scored. The term is real and large. My share of credited spread: 4.9% (98-14), 4.4% (15-25). Theirs 4.2-4.5%.

**6. Wasted runs** (`wasted_check.py`). Signed margin definition (runs beyond a 4-run winning margin minus the same in losses). Excess = half's wasted per game minus a cubic in that half's mean margin, fit per season. Odd/even games, 810 team-seasons: r 0.076 (0.010, 0.145). Raw wasted-per-game odd/even r 0.46, which is mostly team quality. Theirs 0.015. The two agree it is small. Mine is not zero, and part of it can be the cubic not capturing the true quality curve. I did not test the next-year or prediction versions.

**7. Arrieta 2015** (`arrieta_check.py`).
- Pitching credit per game = `lw_def` minus a constant per batter faced (fitted so the season total equals `pit_seq` in `player_season`, 52.44) minus `phi x bip x res_rate`. Converted with kappa 0.9299 and league runs per win 9.198. Season total matches exactly by construction; the per-game split of the baseline is mine and approximate.
- First half (games to 12 July, 18 starts, 365 outs): 1.70 WAA. Second half (15 starts, 322 outs): 3.60. Per 180 IP: 2.5 and 6.0.
- Chronological miss: +2.11 (first half rate, second half outs), +2.39 reverse.
- 5,000 random splits (any size) give SD 1.15, and 6.8% as large; 18/15 splits give SD 1.0 and 3.6%.
- The 4.3-win team scale: the second half had 74 games. 2.28 x 162/74 x 0.862 = 4.3.
- Their table puts all-in WAA (1.72, 3.78) next to pitching-only WAA per 180 IP (2.7, 5.9). Both are right but the columns are not the same quantity.

**8. 89% / 26%.** Arithmetic confirmed from their numbers (3.03, 9.14, 3.21, 10.62). I did not rebuild the half-season team projection. The chronological row has three extra sources I cannot separate from player change: map and ballast fitted on random splits; unequal half lengths; a second-to-first-half bias of -3.3 wins. Under the owner's rulings this whole panel is a "considered and rejected" test, and its numbers should not be used as evidence.

## Threats

- **My K9 reproduction used the raw BaseRuns, third-order and PythagenPat columns**, not their neutral target (a mean of half-season neutral targets). Their 0.990 and my 0.982 are close; I did not rebuild the neutral target.
- **My `b` differs from theirs** (0.964 vs 0.895). I did not find why. Held-out results move by 0.003.
- **My Arrieta per-game baseline is a constant per batter faced**, not their park- and pitcher-specific baseline. Season total matches by construction; the half split differs by about 0.1 wins.
- **Swing statistics (item 7 of the table) use their per-game table** as input. That checks their statistics code, not their credit code.
- **The wasted-runs check uses a definition I wrote** (signed margin, cubic fit). It is not their exact definition.
- **Multiple comparisons on my side:** 11 sub-periods for the drift, 3 targets for K9. Intervals are uncorrected.
- **Dispersion correlation** uses 27 points. Low power in both directions.

## Next

1. In the final report, state K9 as a result for one target, with the PythagenPat-target number (0.92) next to it. Do not present it as a calibration.
2. Test the drift as a function of team-quality spread (matched-spread subsamples, or a fitted exponent that varies with spread) before attributing it to lumpy scoring.
3. Drop the other-half rows from win-curve and the other-half panel from known-stories, or move them to "Considered and rejected".
4. A full BaseRuns yardstick (steals, caught stealing, double plays, reached on error) and a full-season neutral target, as win-curve itself recommends. Then re-run K9's target-dependence table.
5. Pre-register 2026 as the confirmation season for any level.
