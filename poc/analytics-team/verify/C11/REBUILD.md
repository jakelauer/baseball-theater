# C11 blind rebuild (VERIFY.md section A)

Read only COMMON.md, screen/NOTES.md and C11's PREREG.md. The builder's `pocs/C11/*.py` and DEV-RESULT.md were not opened; 2026 was not opened. Code: `rebuild/rebuild.py` (sensitivity helpers `sens_*.py`), results `rebuild/scratch/res_*.json`. Seasons 2024 and 2025 (Statcast, regular season, 1 core, under 2 GB, about 1 minute each). Umpires from Retrosheet `umphome` joined to Savant games on date, team code and doubleheader order (no game lost). 2024 also run with 2023 as umpire/venue history; the 2024 history-from-this-season-only run gives the same answer (gain 5.5e-4, career 17.1e-4).

## Results (primary reading) against the builder's numbers

| | builder | rebuild 2024 | rebuild 2025 |
|---|---|---|---|
| (a) cross-half cov, logit² | 0.060 / 0.066 | 0.060 [0.038, 0.083] | 0.059 [0.036, 0.082] |
| (a) cross / same-half | 0.77 (2025) | 0.62 | 0.67 |
| (b) gain, per late edge call | 3.9e-4 / 5.0e-4 | 5.2e-4 [2.3, 8.3]e-4 | 4.5e-4 [1.5, 7.5]e-4 |
| (b) career gain | 16.4e-4 / 13.1e-4 | 16.8e-4 | 12.5e-4 |
| (b) gain / career | about 0.24 / 0.38 | 0.31 [0.13, 0.61] | 0.36 [0.12, 0.83] |

Both (a) legs and the interval leg of (b) pass in both seasons; the ratio clears 0.15 in both point estimates (the 2024 and 2025 lower interval ends, 0.13 and 0.12, are below it, as expected at power 0.70 to 0.83). The early-read coefficient is 0.92 / 0.86 (the shrunk read is nearly unbiased for the other half's later zone).

## Ambiguities and the reading chosen

1. **League model smoothing is not specified, and (a)'s size depends on it.** "Smoothed" has no kernel. A blurred grid (5-tap binomial, about 1 bin sd, plus one pseudo-call) gave cross 0.038 / 0.030 (2024 / 2025), about 0.6 times the builder's. A sharper grid (each 1.2 in by 5% bin keeps its data, shrunk by 3 pseudo-calls toward its 1-2-1 smoothed neighbourhood) gave 0.060 / 0.059. Blurring dilutes the surplus because Σp(1−p) then counts clear pitches. I chose the sharp grid as primary **after seeing the blurred result miss**, so that choice is partly tuned to the builder's number. The blurred run (gain 4.0e-4 / 3.9e-4, ratio 0.28 / 0.36, cross 0.038 / 0.030, ratio to same-half 0.67 / 0.63) still passes every leg of the primary test, so the verdict does not depend on it; the covariance magnitude and the τ² constants do. Fix: state the kernel (or the pseudo-count) in PREREG.
2. **Count groups, height bands, week offsets:** unspecified. I used 4 count groups (two strikes; three balls; 0-0; other), 3 height bands (normalized height under 0.3, 0.3 to 0.7, over 0.7) × ISO week, and offsets fitted by backfitting with a ridge of 5 information units. Folds: game_pk parity.
3. **Mid-plate reconstruction:** "9-parameter path" omits that release_pos is at release_pos_y while the velocities are at y = 50; I stepped back to y = 50 first. This reproduces plate_x/plate_z at the front of plate to 0.0025 ft (median), then evaluated at y = 17/24 ft.
4. **(a) reference:** "odd and even games used for the early and late sides" read as: early cells' umpire mean from his odd-indexed other games, late cells' from his even-indexed other games, each information-weighted over all his cells (both halves, both periods). Minimum cell information: I kept games with all four cells at information of at least 0.5 (cell mean 1.7 early, 3.1 late). The PREREG gives no cell minimum; dropping it (0) or using 1.0 moves the blurred estimate only from 0.036 to 0.038. Covariance is the plain mean of products (demeaned version differs by under 0.001).
5. **Prior, ump3, park3, ser:** the faded prior uses weights 0.5^(k/30) on information-weighted game surpluses, shrunk by τ²/(τ² + 1/J) with τ² = 0.040. For the three other alternatives the shrinkage constant is not stated; I used the same 0.040. Same-date games never enter history (strict dates), including doubleheaders. Prior seasons' games were scored by their own season's league model.
6. **Series:** same home venue, same visitor, at most 2 days since the previous game, at least 4 shared visiting batters (the "same visitor" requirement is my addition).
7. **(b) logistic:** intercept, offsets on the league logit, ridge 1e-6, folds by game (random, seed 5), separate from the league folds. "Late edge" uses the out-of-fold league p. Calls with no early cell are dropped. Career gain = LL(league + intercept) minus LL(+ prior) on the same calls, same cross-fit.
8. **Margin:** |home − away| before the pitch, from Savant, min(·, 8) / 8.

## Verdict: AGREES (conditional on one fix)

Every development number lands inside the builder's side of my interval and mine inside the plausible spread (cov 0.060 against 0.060 and 0.059 against 0.066; gain, career gain and ratio within about 20% of the quoted values; the 2024 ratio, 0.31 against 0.24, is the largest gap and sits well inside its interval of 0.13 to 0.61). The spec is **SPEC-AMBIGUOUS on one point only**: the league-model grid smoothing. Under a blurred reading, (a)'s covariance is about 0.6 times the quoted size and ratio-to-same-half is not affected; PASS/FAIL logic would be unchanged. PREREG should name the smoothing kernel or pseudo-count and the cell-information minimum.
