# R01 blind rebuild (VERIFY.md section A)

Read only COMMON.md, screen/NOTES.md, pocs/R01/PREREG.md (plus the shared lab `GROUP` map in `poc/analytics/lib/pitches.py`). Code: `rebuild/rebuild.py <season>` (1 core, Savant 2023/2024 only; 2025 and 2026 never opened). Run: `python3 poc/analytics-team/verify/R01/rebuild/rebuild.py 2023` (or 2024).

## Results (2023 / 2024; builder in brackets)

| Quantity | Rebuild | Builder |
|---|---|---|
| T1a whole, 100+ minus <80 | -8.00 [-9.74, -5.99] / -6.70 [-8.59, -4.29] | -8.00 [-10.00, -5.92] / -6.75 [-8.98, -4.72] |
| T1b first pitch | -5.61 [-9.03, -1.67] / -3.96 [-7.37, -0.67] | -5.77 [-9.23, -2.11] / -3.91 [-7.39, +0.07] |
| Single minus walk | -5.76 / -5.31 | -5.7 / -5.3 |
| Loud out minus walk | -8.11 / -7.28 | -8.1 / -7.4 |
| Home run minus walk | -12.31 / -11.10 | -12.2 / -11.2 |

Also: raw bin means (whole) 2023 +1.23, +0.57, -2.19, -6.81 (expected shape +0.2..+1.2 to -6.8); rematch dose arms 1,613 / 1,738 (2023), 1,627 / 1,745 (2024), above the 1,000 floor; walk alone +1.54 / +1.14 (builder +1.54 / +1.14); hit by pitch minus walk, unpaired whole -3.26 / -2.56 (builder -3.23 / -2.54).
Every point estimate is within 0.15 points of the builder's (T1b 2023 0.16).

## Ambiguities in the prose and the reading chosen

1. **Regular season only.** Not stated; I used `game_type == R`. Sample sizes match, so this agrees.
2. **Shrinkage "to the league share with 50 pitches".** League of what? I used the league share in the same count x batter-side cell, from all strictly earlier days (this and last season, equally weighted). The 50 pitches are in decayed-weight units. Unstated; matters little given the match.
3. **Base-out shift.** The prose says "C04's small league shift by outs and bases" without defining it. I used (league group share in the outs x bases state) minus (league share overall), from earlier days, added to the norm and clipped to [0,1]. C04's real shift may differ.
4. **"This season plus last" in 2023.** No 2022 data exist, so the norm starts cold in 2023; the prose does not say what the builder did.
5. **"Two before to two after the rematch".** I read it as the pitcher's own PA sequence in that game (positions -2..+2, not game at-bat numbers), and I excluded every PA by the same batter (the trigger PA and the rematch itself). The prose says "batters around it" but never says whether the trigger PA is excluded. Likely a real fork.
6. **Pitch-weighted "others".** For T1a the others are pooled over pitches (as written); for T1b each PA contributes one first pitch.
7. **Arms are not exclusive.** Loud out is a subset of air 100+ in the air-out arm; I let arms overlap, as the table implies.
8. **Group-standardised contrast.** Rebuilt as A's mean minus sum over groups of A's trigger-group share times B's per-group mean. The prose is clear enough; a rematch counts only if it has at least one pitch of a known group.
9. **Pitches with no group (pitchouts, unknown) ** are dropped from residual means but still count as the PA-ending pitch for the PA structure. Unstated.
10. **Bootstrap.** "Games resampled jointly for both arms, 300 draws, seed 7" does not say how the random draw is made (game indices with replacement via `integers` vs `choice`, over which game set). So a seed-7 interval cannot be reproduced exactly from the prose.

## Does the estimate land inside the builder's interval?

Yes for all ten headline estimates (both parts, both seasons, and the three gradients). The interval widths agree too (T1a +-2 points, T1b +-3.7).

One real difference: T1b 2024 upper end. Mine is -0.67 at 300 draws (seed 7) and -0.40 / -0.34 at 2,000 draws (seeds 1, 2); the builder's is +0.07. The point estimate agrees (-3.96 against -3.91), so the gap is in the bootstrap tails: 0.4 to 0.7 points. That decides whether T1b 2024 passes the interval-only mark (mine passes, builder's fails). It cannot be settled from the prose; it is within what a different resampling scheme or a slightly different "others" window could do. For the judge this means a 2026 T1b that is near the mark is not decided by the metric but by the bootstrap details, so the judge's interval should be taken as written in code.

## Verdict: AGREES

Point estimates agree within 0.2 points everywhere; no gap in size or sign. Minor note, not a disagreement: PREREG should state (a) whether the trigger PA is excluded from "others" (ambiguity 5), (b) the exact base-out shift and league-share cell (2, 3), and (c) the bootstrap resampling call (10). If the lead wants the T1b 2024 miss (+0.07) to be reproducible by an independent builder, sentence "Games are resampled jointly for both arms, 300 draws, seed 7" needs the sampling call and the order of arms.
