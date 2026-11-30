# Known stories, part 2: Manny Ramirez 2008, CC Sabathia 2008, Pete Crow-Armstrong 2026

## Summary

Three real cases, all with credit that follows what each player actually did on each play, per team stint.

- **Manny Ramirez (BOS to LAN, 2008).** Our credit: 1.93 wins in 425 PA at Boston (2.7 per 600 PA), 4.04 wins in 229 PA at Los Angeles (10.6 per 600 PA). A rate carried over from Boston would have said +1.04 wins for Los Angeles. He actually earned +4.04, a miss of +3.0 wins.
- **CC Sabathia (CLE to MIL, 2008).** 2.98 wins in 367 outs at Cleveland (4.9 per 200 IP), 4.72 wins in 392 outs at Milwaukee (7.2 per 200 IP). Carried over: 3.18. Miss: +1.5 wins.
- **Pete Crow-Armstrong (2026).** The Savant export worked (one request, 162 games, 726 PA). Approximate batting runs above average: +17.9 in the first half, +29.2 in the second. The first-half rate carried forward misses by +10 runs (about 1 win), but the 95% interval (-17 to +35 runs) is too wide to call it.

Team side. In every case the new team's credited value per game rose by about as much as its neutral expected win rate (LAN +.119 vs +.127; MIL +.056 vs +.054). The old teams (BOS, CLE) also rose, because the rest of their rosters improved by far more than the departure cost. So the old-team change says little about the player. Per-stint, actually-earned credit explains the new team's change better than a carried-over rate: Manny's actual stint is about 63% of Los Angeles's credited gain, his carried rate only 16%. For Sabathia: 115% versus 77%. Intervals on the team changes are wide; only CLE's excludes zero. This is a few dozen games per case.

## Verdict table

| idea id | status | one-line evidence |
|---|---|---|
| KS2-1 Manny: per-stint credit differs sharply from carried-over rate | supported | 2.7 vs 10.6 wins per 600 PA; miss +3.0 wins over 229 PA |
| KS2-2 Sabathia: same | supported (smaller) | 4.9 vs 7.2 per 200 IP; miss +1.5 wins over 392 outs |
| KS2-3 Actually-earned stint credit accounts for the new team's change better than a carried rate | supported, weakly | LAN: 63% vs 16% of credited gain; MIL: 115% vs 77%; one case each, intervals on team change include 0 for both |
| KS2-4 Old team's change reflects the departed player | refuted / inconclusive | BOS and CLE rest-of-roster credit rose +.069 and +.161 wins per game, dwarfing the loss (-.018, -.034) |
| KS2-5 PCA 2026 can be built from Savant export | supported (approximate) | 726 PA, all 162 games; batting only, no fielding or running |
| KS2-6 PCA first-half rate carried to second half would have missed | inconclusive | miss +10.0 runs, 95% interval -16.6 to +35.1 |
| KS2-7 Credited roster value per game tracks neutral expected win rate across a move | supported (partly by construction) | all four team-periods within 0.03 of each other; see Threats |

## Details

### Data and definitions

- **Credit** is the prior study's sequencing-neutral WAR (`war_seq`), decomposed to player-games with `agents/known-stories/lib.py`. Here it is rebuilt for 2008 and 2025 only. The per-game credits sum back to the study's own player-team-season WAR to 1e-15, so nothing is lost in the decomposition. It includes park adjustment per game. It does not include the schedule term (`war_neutral`), which is not decomposable per game.
- **Per stint** means only games with that team. Manny's last Boston game was 2008-07-30, his first Los Angeles game 2008-08-01. Sabathia's last Cleveland game was 2008-07-02, his first Milwaukee game 2008-07-08.
- **Rates.** Hitters: wins per 600 PA. Pitchers: wins per 200 IP (600 outs). A "carried-over rate" is stint-1 rate times stint-2 playing time. It is a rate carried over, never credit earned by the new team.
- **Neutral expected win rate**: BaseRuns (season constant solved so the league's BaseRuns equal its runs) fed to PythagenPat, on each team's games before and after the move date, including games the player missed. Park-adjusted by dividing the team's BaseRuns for and against by the mean park factor of those games. There is no schedule adjustment (not rebuilt per period), so call it park-neutral, schedule-raw. Raw (no park) values differ by at most .002. Interval: bootstrap over the period's games (1,000 resamples, seed 2008).
- The "rest of roster" is every other player's credit in that team's games in the period, so credit earned elsewhere never counts.

### Manny Ramirez 2008

| Stint | Games | PA | Credit (wins) | Per 600 PA | Batting runs | Fielding runs | Position adj |
|---|---|---|---|---|---|---|---|
| BOS | 100 | 425 | 1.93 | 2.7 | +15.3 | -3.9 | -5.0 |
| LAN | 53 | 229 | 4.04 | 10.6 | +35.4 | +1.9 | -2.2 |

- Carried over: 1.93/425 x 229 = 1.04 wins. Actual 4.04. Miss +3.0 wins.
- Most of the change is bat (+35.4 runs in 229 PA is 93 per 600), but his Boston number also carries -3.9 fielding runs (the prior study's range credit for left field in Fenway) and -5.0 positional adjustment. A bat-only carried rate would have been less wrong than the all-in one, and would still have missed by a lot.

| Team (period) | Real W-L | Neutral exp. win% | Runs/G for-against | Credited roster wins per G | of which Manny | rest of roster |
|---|---|---|---|---|---|---|
| BOS before (109 G) | 61-48 | .606 | 5.01 - 3.98 | .305 | .018 | .287 |
| BOS after (53 G) | 34-19 | .629 | 5.49 - 4.16 | .356 | 0 | .356 |
| BOS change | | +.023 [-.112, +.145] | | +.052 | -.018 | +.069 |
| LAN before (108 G) | 54-54 | .507 | 4.10 - 4.04 | .213 | 0 | .213 |
| LAN after (54 G) | 30-24 | .634 | 5.47 - 4.10 | .332 | .075 | .257 |
| LAN change | | +.127 [-.010, +.241] | | +.119 | +.075 | +.044 |

- **Replacement at Boston.** Jason Bay (arrived in the same deal; his Pittsburgh games are not counted for Boston): 211 PA, 0.80 wins, 2.3 per 600 PA, almost exactly Manny's Boston rate. Jed Lowrie took 216 PA at 2.3 per 600 PA, Kotsay and Ortiz also gained time. Boston's gained playing time (735 PA, spread across several players, not only Manny) was credited +1.8 wins in total.
- **Time taken at Los Angeles.** Blake DeWitt (+199 PA, 1.7 per 600 PA) and Berroa (+99) gained time; Juan Pierre (-76 PA, 1.2 per 600 PA before; 0.2 after) and Jones, Furcal and Kent also lost it. Players who lost time had been credited +2.1 wins over the PA they lost. So Manny's net addition was roughly 4.0 minus a couple of wins. I did not isolate a one-to-one displaced player; the reshuffle has several parts,.
- Reading of the new team. Los Angeles's credited value per game rose +.119, matching the +.127 rise in neutral expected win rate. Manny's actual stint was .075 of that. Their rest of roster also rose (+.044, including Ethier at 8.0 per 600 PA after the move, compared with 2.1 before). With 54 games the change interval just reaches zero.

### CC Sabathia 2008

| Stint | Games | Outs (IP) | Pitching runs | Credit incl. bat & replacement share (wins) | Per 200 IP |
|---|---|---|---|---|---|
| CLE | 18 | 367 (122.1) | +12.9 | 2.98 | 4.9 |
| MIL | 17 | 392 (130.2) | +29.2 | 4.72 | 7.2 |

Both stints include his batting (CLE 3 PA, MIL 50 PA, +0.1 and +0.2 wins). The 1.64 and 1.76 replacement-share wins inside the credit are the study's replacement level, in proportion to innings.

- Carried over: 2.98/367 x 392 = 3.18 wins. Actual 4.72. Miss +1.5 wins.

| Team (period) | Real W-L | Neutral exp. win% | Runs/G for-against | Credited roster wins per G | of which CC | rest of roster |
|---|---|---|---|---|---|---|
| CLE before (88 G) | 37-51 | .459 | 4.23 - 4.62 | .171 | .034 | .138 |
| CLE after (74 G) | 44-30 | .590 | 5.59 - 4.64 | .299 | 0 | .299 |
| CLE change | | +.131 [+.017, +.236] | | +.128 | -.034 | +.161 |
| MIL before (89 G) | 49-40 | .510 | 4.79 - 4.69 | .226 | 0 | .226 |
| MIL after (73 G) | 41-32 | .564 | 4.87 - 4.25 | .282 | .065 | .217 |
| MIL change | | +.054 [-.066, +.169] | | +.056 | +.065 | -.008 |

- **Cleveland after the trade.** Cleveland's runs against stayed flat (4.62 to 4.64) while runs for jumped 4.23 to 5.59. The loss of Sabathia is not visible in the team; the credit to the rest of the roster (+.161 per game) is the offence. Pitchers who took his innings: Sowers (+172 outs), Jackson (+164), Reyes (+103, 5.5 per 200 IP). Pitchers who lost innings (Laffey -161 outs, Byrd -137, West -88) were credited +1.3 wins over those outs.
- **Milwaukee.** Runs against fell 4.69 to 4.25 per game and the credited roster rose +.056, of which Sabathia's own actual stint was +.065. The rest of the staff, as credited, did not change (-.008 per game). The pitchers pushed down (Villanueva, McClung, Sheets, Gallardo) lost 421 outs that had been credited +0.4 wins. Net: Sabathia added about +4.3 wins relative to the innings he displaced.
- A carried-over rate would have predicted +3.2 wins for the 73 Milwaukee games; actual-earned credit says +4.7 and the team's total credited gain is 4.1 wins (.056 x 73). Neither is far; the interval on the team's change includes zero.

### Pete Crow-Armstrong 2026

Source: Baseball Savant's public statcast_search CSV, one request (`player_type=batter`, `batters_lookup[]=691718`, `hfSea=2026|`, regular season), User-Agent `BaseballTheater (+https://baseball.theater/about)`. Raw file only in `scratch/`. 2,922 pitches, 162 team games, 726 PA, dates 2026-03-26 to 2026-09-27, one batter id. All events were mapped to the prior study's 2025 event weights (`poc/war/results/linear_weights_by_season.csv`). Batting runs above average = weights summed minus 2025 league average per PA, which was built from the lead's Savant 2025 daily files (through 2025-09-17, 172,139 PA, about 96% of the season; the mean is -0.005 runs per PA, essentially zero by construction). **No 2026 run-expectancy table, no park, no baserunning, no fielding.** This is a batting-only approximation, not our full credit.

| Period | PA | AVG/OBP/SLG | HR | K | BB | Batting runs above avg | per 600 PA |
|---|---|---|---|---|---|---|---|
| March (late, 22 PA) | 22 | .263/.333/.263 | 0 | 6 | 2 | -0.9 | -23 |
| April | 106 | .237/.302/.381 | 3 | 32 | 7 | -2.0 | -11 |
| May | 122 | .233/.344/.417 | 4 | 26 | 13 | +1.7 | +9 |
| June | 124 | .381/.468/.781 | 11 | 33 | 17 | +19.8 | +96 |
| July | 110 | .278/.400/.611 | 6 | 32 | 16 | +10.1 | +55 |
| August | 134 | .280/.366/.703 | 14 | 32 | 16 | +12.9 | +58 |
| September | 108 | .266/.352/.553 | 7 | 26 | 12 | +5.5 | +30 |
| First half (G1-81) | 350 | .290/.370/.524 | 17 | 90 | 32 | +17.9 | +31 |
| Second half (G82-162) | 376 | .270/.375/.614 | 28 | 97 | 51 | +29.2 | +47 |
| Season | 726 | .280/.372/.570 | 45 | 187 | 83 | +47.1 | +39 |

- Shape: two slow months, a near-average May, then a huge June and a strong summer; the second half was better than the first, with more walks (51 vs 32) and more power.
- First-half rate carried over: 17.9/350 x 376 = +19.2 runs. Actual second half: +29.2. Miss +10.0 runs (about 1.0 win), 95% interval -16.6 to +35.1 (bootstrap of plate appearances in each half, 2,000 resamples, seed 2026). A carried rate understated him, but the data cannot say that is more than chance.
- Cross-check from full credit on his 2025 (Retrosheet; ours; batting, fielding and position all included): 157 games, 647 PA, 4.09 wins (3.8 per 600 PA). First half (his games 1-78): 3.11 wins in 327 PA. Second half: 0.98 in 320 PA. Carried first-half rate to the second half: 3.0 wins versus 0.98 actual, a miss of -2.1 wins in the other direction. So the same player gives a +1 win miss one year and a -2 win miss the next. The opposite signs are why the owner is right to distrust split tests. His 2025 months: April +1.44, May +1.10, June +0.74, July +1.41, August -0.61, September +0.32.

## Threats

- **Stability assumption.** Every "carried-over rate" comparison assumes the player performed the same in both stints. That biases toward systems whose components are stable (rewarding repeatability, which is prediction). I used it only to show how far it misses; the stint-earned credit is the headline, and it needs no such assumption.
- **Team totals conserve credit.** A team's credited wins per game equal its expected win rate minus replacement (about .28 to .30), so the agreement of the credited and expected changes in the table is partly by construction. KS2-7 is a consistency check, not evidence. Attribution is the player-versus-rest split, which is the part those columns show; I have not tested it against independent physical measurements (that is another agent's job).
- **Time shifted into the player's stretch.** The "rest of roster" and "took time / lost time" numbers are crude: 50-110 games, injuries and trades (not read from data), call-ups, and the pitcher-batting credit were not separated. The valuation of lost time uses each player's own pre-move per-unit credit, which is noisy for small samples.
- **Credit scope.** Credit is `war_seq` (park-adjusted per game, no schedule term, MLB-wide baselines). Sabathia moved from the AL to the NL; the study's baselines do not make a separate league correction for pitchers, so part of his Milwaukee gain may be the league. Park factors for 2008 are the study's three-year regressed ones.
- **Neutral win rate is not fully neutral** (no schedule) and uses 50-110 game windows; bootstrap intervals assume games are independent.
- **PCA 2026.** Approximation as stated; the league average comes from a 96% complete 2025 file; the 2025 weights are applied to 2026 (a small mismatch); no park (Wrigley). March has only 22 PA. I cannot verify 2026 against any outside source; the numbers are only the export's contents.
- **Multiple comparisons.** Three players, two halves, no tuned parameters. Fixed in advance: move date, the one carried rate per case. No variants were tried and dropped, apart from the unused "raw vs park" win-rate pair (identical to .002).
- **Coding risk.** The decomposition's exact sum-back check passes (max abs diff 1.3e-15 for 2008, 1.8e-15 for 2025). The displaced-player valuation was not independently checked.

## Next

- Run the same stint tables for a larger panel of traded players (every player with 150+ PA or 80+ IP in each stint), to turn the four-team anecdote into a test with an interval.
- Put the PCA 2026 build through the full pipeline once a 2026 run-expectancy table exists (Savant's `delta_run_exp` gives a rough one), and add Statcast-based fielding and running credit.
- Isolate the one-to-one replacement for each case from lineup and position data rather than playing-time changes.

Scripts: `s1_build.py` (per-game credit), `s2_stints.py` (Manny, Sabathia), `s3_fetch.py` (one Savant request), `s4_pca.py` (PCA). Run from the worktree root. Raw and intermediate files are in `scratch/` (git-ignored).
