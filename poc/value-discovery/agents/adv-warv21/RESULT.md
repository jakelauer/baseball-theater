# Adversarial check of war-v21 (WAR v2.1)

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

The bookkeeping and the team grade survive. The *interpretation* of the team grade does not fully survive.

- **Mirror identity: confirmed.** Offence leftover credited + defence mirror charged = 0 in all 132,972 game-sides (28 seasons), largest gap 9e-16 runs. Re-derived per play for 2015 and 2023 with my own allocation code: every piece total and every outfielder and error player-game matches (gap ≤ 3e-14). I found no defender charged twice for one value. Steps 2-5 move no team total (2.8e-14).
- **Team grade: reproduced to the digit.** N0 −0.131 (−0.245, −0.021), actual wins −0.081 (−0.191, +0.038), tie with Baseball-Reference on actual wins −0.035 (−0.398, +0.347), N2x +0.184 (+0.068, +0.302). My own v2.1 team totals, built from raw per-game leftovers, match the lab's to 3e-14.
- **But the N0 gain is arithmetic, not evidence for the mirror.** N0 contains the leftover (slope of N0−v2 on the mirror 0.84; 1.0 expected). Adding any such term would gain about −0.20; the mirror gained −0.13. Worse, **after removing park, the defence-side mirror is not repeatable across odd/even games in 2015-25 (r −0.01)**.
- **"N2x cannot see advancement": largely true.** Add extra-bases-taken counts to N2x (weights learned on 1998-2014 only) and the sign flips: v2.1 − v2 = −0.065 (−0.179, +0.052).
- **Wild pitches 0.85 / 0.15: a real regression** for the catcher (share minimising error to his own blocking: 0.55, interval 0.49-0.61).
- Outfield arm check: confirmed (r 0.34).

## Verdict table

| claim (war-v21) | grade | evidence |
| --- | --- | --- |
| C1 mirror conserves play by play, defence charge = −offence leftover | **confirmed** | game level, all seasons: 8.9e-16; per play 2015 and 2023: ≤3e-14 |
| Only step 1 moves team totals | **confirmed** | steps 2-5: ≤2.8e-14 wins/162; step 1 up to 3.84 |
| No double charge between mirror and ball-in-play pot / Statcast rule | **confirmed (by construction and by pieces)** | pieces are disjoint classes; values are different quantities (leftover vs line-weight / out-chance). Could not test the Statcast seasons per play |
| Team grade numbers (N0, N2x, actual, tie with B-R) | **confirmed** | my targets equal theirs to 0; my intervals within ±0.02 of theirs |
| G1 "v2.1 closer than v2 on real runs" | **weakened** | true number, but expected by arithmetic (slope 0.84); mirror's team part not repeatable beyond park (2015-25) |
| "v2.1 worse on N2x because it cannot see advancement" | **confirmed, weakly** | with advancement counts added: +0.184 → −0.065 (−0.179, +0.052). Sign flips; not significant either way |
| G2 tie with B-R on actual wins | **confirmed** | −0.035 (−0.398, +0.347) |
| G3 not calibrated (slope 0.907) | **confirmed** | 0.907 mine; 0.98 for B-R |
| C1b outfield piece vs arm strength r 0.34 | **confirmed** | 0.341 (0.259, 0.416); within position 0.335; within team-season 0.340; LF 0.40, CF 0.30, RF 0.31 |
| C5 wild pitch 0.85 "supported for contamination" | **weakened** | contamination falls, but catcher own-blocking credit 0.17 and error to own blocking worsens 1.40 → 1.76 runs |

## Details

All code in this folder, run from the worktree root (`a1_identity.py` … `a8_arm.py`). Seeds fixed; one core; under 2 GB. Their per-player WAR builder (`build21`) is reused as a data source for team WAR totals; everything else below is my own code.

### 1. The defensive mirror, play by play (worry 1)

- `a1_identity.py`. Offence leftover credited per game is read from **war-v2's** stored offence rows (runner view of the leftover, once), not from v21's. Defence charge per game is the sum of v21's mirror pieces (battery from the pitcher view only, double play, error and outfield from pitcher and fielder rows, team pots). Over 132,972 game-sides: pieces handed out minus M ≤ 8.9e-16; charge plus the opponent's credited leftover ≤ 8.9e-16. League sum of both: 0.000.
- `a2_perplay.py`. For 2015 and 2023 I recomputed the leftover per plate appearance with the prior study's tables, rebuilt the double-play part, and allocated it with my own code from the written rules. Totals by piece (battery, double play, error, outfielder, pot) agree to 3e-14; outfielder and error pieces agree per player-game (2.2e-16 over about 15,500 rows). 2015: 61,813 outfield-first plays, 118,855 pot plays, 2,446 error plays; the pot holds 31% of the absolute mirror in both years.
- **Independence limit:** I read `p1_plays.py`, so this checks the code, not the rule choices (starter/pivot half-and-half, outfielder-first, pot).
- **Double counting.** The mirror's value is "play value minus the average value of that event in that state"; the ball-in-play pot and the Statcast fielder rule use line weights and out chances. These are different quantities. The only recipient overlap is a named fielder who also gets a ball-in-play share (an error fielder; an outfielder). That is two different values, not one value twice. Not tested: per play in 2024-25 (I did not rebuild the Statcast rule).
- **Team totals.** `a3_grade.py` re-ran every step: change in any team total at steps 2a-5 is ≤ 2.8e-14 wins per 162; step 1 moves up to 3.84. I also rebuilt the step 1 team effect from raw per-game leftovers (opponents' leftover, centred by plate appearances faced, times the lab's runs-to-wins) and added it to v2: gap to the lab's v2.1 team totals 2.8e-14 max.

### 2. Team grade re-derived (worry 2)

Targets: I wrote my own opponent-adjusted, park-neutral BaseRuns+ and PythagenPat (formulas read from `target-principles/ladder.py`; BaseRuns+ coefficients are from the lab's [memory] source, not re-checked). They equal the lab's N0 and N2x with gap 0. Predicted wins per 162 = .2942 team + WAR earned in that team's games (per stint). My bootstrap: 2,000 draws over team-seasons, seed 777.

| 2015-25 ex 2020 (300) | mine | theirs |
| --- | --- | --- |
| RMSE vs N0: v2 / v2.1 / B-R | 2.848 / 2.717 / 3.394 | 2.85 / 2.72 / 3.39 |
| RMSE vs N2x: v2 / v2.1 | 2.016 / 2.199 | 2.02 / 2.20 |
| RMSE vs actual wins: v2 / v2.1 / B-R | 4.896 / 4.815 / 4.850 | 4.90 / 4.82 / 4.85 |
| v2.1 − v2, N0 | −0.131 (−0.245, −0.021) | −0.13 (−0.24, −0.02) |
| v2.1 − v2, actual | −0.081 (−0.191, +0.038) | −0.08 (−0.20, +0.03) |
| v2.1 − B-R, actual | −0.035 (−0.398, +0.347) | −0.04 (−0.41, +0.33) |
| v2.1 − B-R, N0 / N2x | −0.677 / −1.323 | −0.68 / −1.32 |
| v2.1 − v1, actual | −0.201 (−0.350, −0.051) | −0.20 (−0.36, −0.05) |
| calibration slope, v2 / v2.1 / B-R | 0.912 / 0.907 / 0.980 | 0.91 / 0.91 / 0.98 |

1998-2014 also matches (N0 −0.229, N2x +0.101, actual −0.041). B-R used per stint, aggregates only; all 840 team-seasons joined.

**Why the N0 gain is not independent evidence.** Slope of (target − v2) on the mirror (team-season, wins), 2015-25 / 1998-2014:

| target | slope | interval |
| --- | --- | --- |
| N0 | 0.84 / 0.97 | (0.55, 1.12) / (0.77, 1.17) |
| N2x | 0.14 / 0.34 | (−0.10, 0.37) / (0.19, 0.49) |
| actual wins | 0.86 / 0.63 | (0.35, 1.38) / (0.34, 0.93) |

N0 is real runs; the leftover is real runs; a slope near 1 is the accounting identity. If any term with that slope and the mirror's spread (SD 1.04 wins) were added, the N0 RMSE would fall by about 0.20; the mirror gave 0.13. So the gain says the bookkeeping is right, not that the *split* among defenders is right (owner: a team-total test cannot judge within-team credit).

**Is the team-level mirror real or luck?** `a4_reliab.py`: odd/even-game split of team-season stats (descriptive reliability only; park-season mean of both teams' leftover removed, which is crude):

| 2015-25 ex 2020 / 1998-2014 | r (Spearman-Brown) |
| --- | --- |
| runs the defence is charged (the mirror), park included | 0.17 (0.29) / 0.24 (0.39) |
| same, park removed | **−0.01 (−0.02)** / 0.09 (0.17) |
| own leftover credited to the offence, park removed | 0.09 (0.16) / 0.10 (0.17) |
| net (offence credited, minus allowed), park removed | 0.21 (0.35) / 0.32 (0.49) |

So in the test era the part that moves team totals is park plus noise at team level. In 1998-2014 there is a little signal. The outfield piece alone does carry a repeatable arm signal at player level (section 4).

### 3. Is "N2x cannot see advancement" an excuse? (worry 3)

`a5_xbt.py`, `a6_target_adv.py`. I counted, per team-game from Retrosheet, extra bases taken on hits (first to third or home on a single, second to home on a single, first to home on a double: 1.42 per team-game) and runners thrown out on the bases on hits (0.07). I learned run weights **on 1998-2014 only** by regressing real runs minus BaseRuns+ runs on the counts (both sides pooled, season-demeaned): +0.363 runs per extra base, −0.841 per runner out; the counts explain 21.5% of that gap. Applied to 2015-25 as an extra term in N2x's BaseRuns+ (counts, so no realised-run luck).

| 2015-25 | v2 RMSE | v2.1 RMSE | v2.1 − v2 |
| --- | --- | --- | --- |
| N2x | 2.016 | 2.199 | +0.184 (+0.063, +0.308) |
| N2x with advancement counts | 1.785 | 1.720 | **−0.065 (−0.179, +0.052)** |
| N0 | 2.848 | 2.717 | −0.131 |

1998-2014 (weights fitted there, so in-sample): −0.185 (−0.277, −0.093). Verdict: the blind-spot claim is **true, not an excuse**: giving the target even a crude advancement term reverses the sign, and both systems get closer to it. But the improvement for v2.1 over v2 is not significant in the clean seasons, and the counts term correlates only 0.32 with the mirror. The honest reading of section 2 and 3 together: N2x worsens because the mirror adds team-level advancement that N2x ignores *and* much of that is park and noise.

### 4. Play-level re-run: outfield arm (worry 5 support)

`a8_arm.py`. 537 outfielder-seasons (1,500+ outs), 2016-25 ex 2020. Mirror outfield piece per 1,000 plate appearances vs Savant arm strength: **r 0.341 (0.259, 0.416)** (theirs 0.34 (0.25, 0.43)). Within season and position 0.335; within team-season (removes park and defence-wide effects) 0.340; LF 0.40, CF 0.30, RF 0.31. The piece repeats year to year at only r 0.20 (n=281) while arm strength repeats at 0.83: most of the piece is noise at player-season level, and arm strength is the main thing in its repeatable part. This is the lab's best new seam and it holds. (It is still a correlation: arms also deter attempts.)

### 5. Wild pitches and passed balls at pitcher 0.85 (worry 4)

`a7_wp_share.py`. 389 catcher-seasons, 1,500+ pitches, 2018-25 ex 2020; own blocking = 0.26 × (Savant expected − actual events); difficulty = 0.26 × (expected − league rate × pitches); both from the same Savant model. Credit centred by pitches. I reproduce their v2.1 row (0.16 per run of blocking, 0.16 per run of difficulty, RMS gap 1.76, correlation 0.727).

| catcher's share c | per run of own blocking | per run of difficulty | RMS gap to own blocking (runs) |
| --- | --- | --- | --- |
| 0.15 (v2.1) | 0.16 | 0.16 | 1.76 |
| 0.25 | 0.27 | 0.27 | 1.61 |
| 0.50 (about v2) | 0.54 | 0.53 | **1.40** |
| 0.85 | 0.92 | 0.91 | 1.60 |

- The signal/contamination ratio is 1.0 at **every** share (full-share slopes 1.09 and 1.07). A fixed share cannot improve it. It only chooses how much of both lands on the catcher.
- The share minimising squared error to his own blocking is **0.55 (0.49, 0.61)**. v2.1's 0.15 is far from it: RMS gap rises 1.40 → 1.76 and the catcher gets 0.16 of his blocking skill.
- The other side of the same arithmetic: at 0.85 a pitcher's credit carries about 0.93 runs per run of his catchers' blocking skill. v2.1 cleaned the catcher by moving his skill onto pitchers, which hurts portability when a pitcher changes catchers. **The report should flag it as a regression in attribution for the catcher and a new contamination for the pitcher**, not only as a gain.
- I did not estimate the pitcher side's own variance (no pitcher-level expected data in the lab), so I cannot say the "balanced" total share; only that the catcher-side optimum is near 0.5, not 0.15. For 2016+ the better split is actual minus expected (Savant's blocks above expected) to the catcher, the rest to the pitcher.

### 6. What v2.1 can and cannot claim (worry 5)

**Can claim**
- Every run in a game is credited to exactly one player once, and the defence now carries the advancement and double-play value the offence is credited (play-level identity to 1e-12).
- Team totals match the real-run yardsticks (N0) and actual wins as well as or slightly better than v2, and match Baseball-Reference's published numbers on actual wins (a tie, interval spans zero). Against N0 and N2x it is closer than Baseball-Reference by 0.68 and 1.32 wins.
- The outfield piece tracks arm strength (r 0.34, robust to position and team).

**Cannot claim**
- That the mirror improves team accounting *for a reason beyond accounting*: its N0 gain is what adding real runs gives anyway; the team-level mirror is not repeatable beyond park in 2015-25.
- Better than v2 on N2x or the event-count targets (it is worse); better calibration (slope 0.907, B-R 0.98).
- That starter/pivot, error and pot allocations are validated. They are conventions; double-play piece reliability 0.33 and r 0.10 with outs above average.
- That 0.85 / 0.15 is a better wild-pitch split than v2's for catchers.
- Anything about trades or roster changes: no player-level movement test was run in this check.

## Threats

- **My independence is partial.** The WAR builder, the Statcast rule and the per-play runner rule are theirs; I read their allocation code before writing mine. I tested conservation, totals and the team grade, not the per-player value of every piece.
- **Target formulas** (BaseRuns+ coefficients) are the lab's; I confirmed execution, not the choice.
- **Park-removal in the reliability test is crude** (park-season mean of both teams, no team-by-park interaction). It could under- or over-state the signal; sampling error is about ±0.12 on r with 300 team-seasons.
- **Advancement counts** cover hits only (no tag-ups, errors or grounders), explain 21.5% of the real-minus-BaseRuns+ gap, and their weights come from real-run residuals that contain park and sequencing noise. The −0.065 interval spans zero.
- **Blocking check is partly mechanical:** the "own blocking" and the "difficulty" come from the same Savant model, and credit is regressed on both; the −0.21 correlation between them shows they are not independent.
- **Forking paths:** the mirror was proposed after adversaries saw the 2015-25 team grades, so the test-season gain is not an out-of-sample find. The 1998-2014 direction agrees (−0.23 on N0), which is not a held-out check of discovery either. About 60 intervals in their report are uncorrected; mine are not corrected either (about 40).
- **Not checked:** the Statcast seasons per play for double counting; the sprint-speed result (0.43 → 0.48); the pooled park rate; the per-play batter rule; the starter-vs-contact check; the steals grid; the "who moved" and stories tables.

## Next

1. A **player-level** test of the mirror, as the owner requires: the arrivals and departures of outfielders with known arm strength, what the team's allowed advancement does, using what each stretch actually produced (the stability assumption stated).
2. Replace the fixed wild-pitch share with actual minus expected for 2016+, and test both roles (pitcher and catcher) for portability when the other changes.
3. Remove park from the mirror at the play level, then redo the reliability test; the 2015-25 park-free repeatability is the number that matters for whether the mirror is a skill measure.
4. Report the N0 comparison with its by-arithmetic expected gain beside it, and call the team grade a bookkeeping check, not a validation of the split.
