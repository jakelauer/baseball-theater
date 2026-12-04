# R02 blind rebuild (verify section A)

Read only COMMON.md, screen/NOTES.md and pocs/R02/PREREG.md. Did not open `pocs/R02/*.py` or `DEV-RESULT.md`. No 2025 or 2026 data opened. Code: `verify/R02/rebuild/rebuild.py` (`python3 rebuild.py 2023|2024`), 1 core, peak 0.56 GB, well under a minute each.

## Result (my rebuild vs the builder's numbers given by the lead)

| Read | 2023 mine | 2023 builder | 2024 mine | 2024 builder |
|---|---|---|---|---|
| Mark 1 size, mph | -0.67 [-0.78, -0.56] | -0.67 [-0.79, -0.57] | -0.57 [-0.66, -0.47] | -0.57 [-0.65, -0.48] |
| Mark 2 dose, per 10 pitches | -0.26 [-0.29, -0.24] | -0.26 | -0.25 [-0.28, -0.22] | -0.25 |
| Mark 3 future-sit placebo | -0.02 [-0.10, +0.06] | -0.02 | -0.00 [-0.08, +0.08] | -0.00 |
| Mark 4 past-sit placebo | +0.15 [+0.05, +0.26] | +0.15 | +0.13 [+0.01, +0.25] | +0.13 |
| Mark 5 pitches 11-20 | -0.10 [-0.18, -0.03] | -0.10 | -0.14 [-0.20, -0.07] | -0.14 |
| S1 first five pitches | -0.47 | -0.47 | -0.46 | -0.46 |
| Matched long pitch-1 fastballs | 993 | 993 | 971 | 971 |

Every point estimate matches to two decimals; matched long counts match exactly; intervals agree to about 0.01 (my bootstrap draws differ in stream). My estimates sit inside the builder's intervals.

## Ambiguities in the prose, and the reading I chose

1. **Data source for the dev rebuild.** PREREG says the judge reads Stats API columns (`at_bat`, `rbi`, `speed`), but dev is Savant. I used Savant `at_bat_number`, `pitch_number`, `release_speed`, regular season only (`game_type == R`; PREREG never says to drop spring or postseason on dev).
2. **Score / lead.** PREREG builds runs from summed `rbi`; Savant has no `rbi`. I took the lead from `fld_score - bat_score` at his first pitch of the inning (true score), capped at +/-4. Matched counts are identical to the builder's, so the RBI proxy and true score give the same cells in practice. Not used: runs in the sit half, the scoreless S3 read (not needed for marks).
3. **"Top/bottom" wording.** "Bottom of the previous inning if he pitches a top half" is readable, but I implemented it as "the half immediately before his own half in game order" (his team's last turn). Same thing; a plainer sentence would remove doubt.
4. **"Previous inning" for a pitcher-inning.** I read it as his own previous half (inning minus 1, same side), requiring he threw in it. A pitcher who skipped an inning is excluded. "Kept when he also pitched the previous inning" supports this, but the sentence does not say that a gap inning is dropped rather than looking further back.
5. **"Faced the first batter of this half."** Read as: his pitches include the half's first plate appearance (first `at_bat_number`). Mid-plate-appearance pitching changes: Savant attributes per pitch, the Stats API hands the whole plate appearance to one pitcher (PREREG says so for the judge). I did not emulate that; effect on results nil at 3 decimals of the counts.
6. **Baseline "other innings".** I used all of his other halves of the game, with at least 5 same-type pitches at k>=5 in total across them (not 5 per inning). The prose says "at least 5 such pitches", which fits, but "per inning" is conceivable.
7. **Pitch-1 / baseline type.** "If it is a fastball" and the baseline is for that pitch's own type; I compute per pitch type (FF, SI, FC separately), not pooled fastballs.
8. **mid_late.** "Mean of the same deviation over his fastballs with k 10-19": per pitch-inning mean, each deviation against its own type baseline; innings with none are missing. Weighting of innings (equal per inning) is not stated for the contrast. I weighted each pitcher-inning equally.
9. **Pitch count before the inning** counted thrown (speed-bearing) pitches, consistent with "every count below is over thrown pitches".
10. **Contrast direction of reweighting.** Mean over long innings in matched cells (cells with both arms) minus short arm mean reweighted to long cell counts. Clear. Intervals: percentile bootstrap over games, 300 draws, seed 7, resampling whole games with the full pipeline's contrast recomputed (the baseline is within game so it need not be rebuilt).
11. **Dose slope sample.** "Over all sit lengths" with pitch-1 non-missing and in a cell; I did not restrict to cells containing both arms. Result still matches, so either reading fits.
12. **Placebo matching cell.** The cell is the same full cell as in the primary; only the arm classification changes. PREREG implies this ("the same contrast"). Innings lacking a future sit (last inning) or a past sit (early) drop out.

## Verdict: AGREES

Gap to the builder's numbers: 0.00 mph on every point estimate at two decimals; matched long counts identical. No sentence needs fixing for the primary result; optional clarifications are items 3, 4 and 6 above.
