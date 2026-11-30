# Beyond WAR 1: the record ladder, luck decomposition, wasted runs, an honest streak meter, and a game drama index

Ideas I1, I13, I10 (partly, see Verdict), I11 (not built), I16, I19, C15 (not built; see Next). All code is in this folder and runs from the worktree root: `ladder.py`, `build_events.py`, `wasted.py`, `streaks.py`, `streaks_league.py`, `drama.py`. Tables are in `results/`. No git commands were run.

## Summary (max 250 words)

**The ladder works as an identity and shows how much of a record is not skill.** For 810 team-seasons (1998-2025, 2020 excluded), actual wins minus neutral expected wins has an SD of 5.1 wins per 162. It splits exactly into three steps: run-distribution luck (actual minus Pythagorean, SD 4.0), sequencing luck (Pythagorean minus BaseRuns, SD 3.3) and park plus schedule (BaseRuns minus neutral, SD 1.3). Park and schedule is context, not luck, and it repeats (year-to-year r 0.54).

**The first step is luck, full stop.** Actual minus Pythagorean has odd/even r 0.02 (−0.06, 0.09) and year-to-year r 0.08 (0.01, 0.15). The one-run-game record, bullpen quality and "wasted runs" all explain it within the same season, and none predicts it in other games (r 0.02 to 0.04).

**The second step is mostly luck with a small repeatable part.** Year-to-year r is 0.19 for the BaseRuns step. Defence-side luck repeats a little (odd/even 0.20, year-to-year 0.21). Offence-side luck barely repeats in-season (0.06) and a little across years (0.19).

**Streaks:** team win/loss streaks and hitting streaks match a coin-flip null. Hitters' streaks show no repeatable excess (r −0.02).

**Drama:** a raw swing total is easy to build and repeats at team level (r 0.5). Standardising by final margin ranks blowouts with early swings first, which is wrong for a "worth a rewatch" list.

## Verdict table

| Idea | Status | One-line evidence |
| --- | --- | --- |
| I1 ladder as an exact identity (actual → Pythagorean → BaseRuns → neutral) | supported | Steps sum to actual-minus-neutral with max error 0.0 wins (810 team-seasons). Rungs agree with the prior study's to within 0.7 wins (it normalises each season to g/2; I do not). |
| I1 step 1 (run-distribution luck) has skill in it | refuted | Odd/even r 0.02 (−0.06, 0.09); year-to-year 0.08 (0.01, 0.15). Game-bootstrap SE of the step is 3.9 wins, nearly its whole SD of 4.0. |
| I1 step 2 (sequencing luck) has skill in it | inconclusive (small repeatable part) | Odd/even 0.12 (0.05, 0.19); year-to-year 0.19 (0.11, 0.26). A repeatable few percent of variance, source not found. |
| I1 offence-side vs defence-side split | supported as an exact split; weak persistence | Offence odd/even 0.06 (−0.01, 0.13), year-to-year 0.19 (0.13, 0.26). Defence odd/even 0.20 (0.13, 0.27), year-to-year 0.21 (0.14, 0.27). |
| I1 step 3 (park + schedule) is context, not luck | supported | Year-to-year r 0.54. Odd/even 0.995 is mechanical (season-level factors), not evidence. |
| I1(e) "named parts explain ≥20% of the gap out of sample" | refuted for other games | Named parts explain the same-season gap but do not predict other games (see rows below). |
| I13 wasted runs explain actual-minus-Pythagorean (same season) | supported, but arithmetic | Fit ≤2014, test 2015-2025: held-out r 0.69 (0.63, 0.75) for T=4; RMSE 4.25 → 3.07 wins/162 vs strength-only. T=2 gives r 0.81. |
| I13 wasted runs as a repeatable trait / predictor of other games | refuted | Odd-game wasted runs vs even-game gap r 0.02 (−0.05, 0.09). Same for T=2, 6 and the win-probability version (0.02-0.03). |
| I10 run-chain fragility | not built | See Next. |
| I11 comeback excess | not built | The ladder and drama work show comeback-type games (162 of 2,430 in 2025) but no excess test. |
| One-run-game record as a skill | refuted | Excess wins in one-run games: odd/even 0.11 (0.03, 0.18), year-to-year 0.04 (−0.03, 0.11). Same-season r with the gap 0.63 (largely arithmetic). |
| Bullpen quality as part of the gap | refuted as a predictor | Same-season partial r (controlling team strength) 0.12 (0.05, 0.19); this year's bullpen → next year's gap r 0.04 (−0.03, 0.11). Bullpen quality itself repeats (r 0.38). |
| I16 streak meter: team streaks beat chance | refuted | 6 streak lengths × win/loss: observed counts within noise except ≥5 wins (+2.8 SD, 3% more than chance). Number-of-runs test mean z −0.05 (SE 0.035). |
| I16 hitting streaks beat chance | refuted | Share with 20+ game streak 2.4% vs 2.8% by chance; 15+: 10.5% vs 12.7% (fewer than chance). Year-to-year r of streak excess −0.02 (−0.05, 0.01). |
| I19 drama index (margin-standardised D) is a good "worth watching" rank | refuted as the headline | D ranks lopsided games with early swings first (top 2025 game: a 15-9 game, D 5.35). Raw swings or D3 (standardised by innings only) rank extra-inning walk-offs first. |
| I19 drama as a team trait | supported as descriptive | Team mean D3 per game: odd/even r 0.53 (0.48, 0.57), year-to-year 0.52 (0.47, 0.57). It reflects how close a team's games are, not an independent quality. |

## Details

### Definitions and method

All data is Retrosheet 1998-2025 through the prior study's tables. Everything is reflective: same games in, same games out. Nothing here is a credit move. "Per 162" means scaled to 162 games; 2020 (60 games) is excluded from spreads and reliabilities.

**The ladder (`ladder.py`).** For each team-season: P0 actual wins; P1 PythagenPat on real runs; P2o BaseRuns for offence with real runs allowed; P2 BaseRuns for both sides (BaseRuns uses the standard four-part formula with a season multiplier so league BaseRuns equals league runs); N neutral = BaseRuns with the season's park and schedule factors removed (the prior study's "third-order" factors, applied to my BaseRuns). Steps (each is higher rung minus lower rung, so a positive number is a team that did better than the lower rung):
- L1 = P0 − P1: wins the run totals did not predict (runs bunched into blowouts, close games, luck in distribution).
- L2o = P1 − P2o: offence sequencing (hits and walks bunched or scattered).
- L2d = P2o − P2: defence sequencing (same, against pitching).
- L3 = P2 − N: park and schedule (context; positive = park or schedule helped).
Check: L1 + L2o + L2d + L3 = P0 − N exactly (max error 0.0).

**Sizes (810 team-seasons, wins per 162).** SD of rungs: actual 12.1, Pythagorean 11.8, BaseRuns 10.9, neutral 10.9. SD of steps: L1 4.03, L2o 2.24, L2d 2.42, L2 (both) 3.34, L3 1.29; total actual-minus-neutral 5.07. Shares of the total's variance: L1 57%, L2 36%, L3 7%. Mean of each step is about 0 (as it must be). Uncertainty band: resampling each team's games (seeded, 60 resamples) gives a mean SE per 162 of: actual 6.3 (the coin-flip noise of a season), Pythagorean 5.6, BaseRuns 4.9, neutral 4.9, step L1 3.9, step L2 2.8, step L3 0.05. The first two steps are as large as their own sampling noise. Treat each team's L1 as "±4 wins". The 2025 per-team bands are in `results/ladder_2025.csv` (`L1_se162`, `L2_se162`).

**Reliability.** Odd/even game split inside a season (games numbered by date; same season-level park factors in both halves) and year-to-year for the same franchise code (pairs touching 2020, and 2019→2020, dropped; 747 pairs). 95% intervals are bootstrap over team-seasons.

| Step | Odd/even r (95%) | Year-to-year r (95%) |
| --- | --- | --- |
| L1 actual − Pythagorean | 0.02 (−0.06, 0.09) | 0.08 (0.01, 0.15) |
| L2o offence sequencing | 0.06 (−0.01, 0.13) | 0.19 (0.13, 0.26) |
| L2d defence sequencing | 0.20 (0.13, 0.27) | 0.21 (0.14, 0.27) |
| L2 BaseRuns step | 0.12 (0.05, 0.19) | 0.19 (0.11, 0.26) |
| L3 park + schedule | 0.995 (mechanical) | 0.54 (0.49, 0.59) |
| Actual − BaseRuns (L1+L2) | 0.09 (0.03, 0.16) | 0.18 (0.10, 0.25) |
| Actual − neutral (all three) | 0.13 (0.06, 0.19) | 0.20 (0.13, 0.28) |

Reading it: odd/even r understates the real share because a half season is noisy. Spearman-Brown (full season from two halves) gives 0.03 for L1 and 0.22 for L2. So at most 3% of L1's variance and roughly 20% of L2's is anything that repeats. The 0.18 year-to-year r the brainstorm saw for actual-minus-BaseRuns is reproduced (0.18). Part of the year-to-year repeat can be roster and park carry-over (not independent of context), so I do not call it skill.

**2025 extremes (wins; positive = better than the lower rung).**
- L1 (actual − Pythagorean): lowest CHA −10.8, TEX −9.0, TBA −7.3; highest CLE +7.7, ANA +7.5, MIA +7.0.
- L2 (Pythagorean − BaseRuns): lowest ATH −5.2, MIN −5.1, COL −4.3; highest MIL +5.5, CLE +5.1, TEX +5.1.
- L2o: lowest ATH −4.2, KCA −3.6, COL −3.2; highest MIL +4.1, TEX +2.9, WAS +2.5.
- L2d: lowest MIA −4.7, WAS −3.4, MIN −2.8; highest KCA +4.1, CLE +2.9, PHI +2.8.
- L3 (park + schedule): lowest COL −1.4, BAL −1.4, TOR −1.1; highest LAN +1.6, HOU +1.2, DET +1.1.
- Actual (P0) to neutral (N): the full table is `results/ladder_2025.csv`; CLE won 88 but its neutral figure is 75; NYA won 94 against a neutral 100.8; CHA won 60 against a neutral 67.3.
ANA = Angels, ATH = Athletics (Retrosheet codes).

**Is any of it skill? What I tried.** (1) One-run-game excess (one-run wins minus half of one-run games). Same-season r with actual-minus-Pythagorean is 0.63, which is largely arithmetic: a team's one-run wins are wins its run totals did not predict. Odd/even 0.11 and year-to-year 0.04: not repeatable. Observed SD of one-run win% is 0.082 against 0.074 from coin flips alone, so a small excess spread. (2) Bullpen quality (BaseRuns per PA allowed by relievers, relative to the league): it repeats (r 0.38) and correlates 0.33 with one-run excess, but its link to the gap after controlling team strength is 0.12 and this year's bullpen does not predict next year's gap (0.04). Bullpen quality here is measured from the same games, so the same-season 0.12 is not a clean attribution. I have not tested manager leverage use (I5).

### Wasted runs (I13)

Definition (declared before running; T=4 pre-declared in the brainstorm): per team-game, margin m = runs scored − runs allowed. Wasted runs scored = max(m − T, 0); wasted runs allowed = max(−m − T, 0) (runs the opponent scored beyond T in a game the team lost big). Team net wasted = (scored − allowed) per game. A win-probability version counts runs scored while the batting team's win probability was ≥95% or ≤5%. Variants tried: T=2, 4, 6, win-probability (4) plus the one-run excess above (5 in total). Primary: T=4.

Model: actual-minus-Pythagorean win share on net wasted runs per game and the team's Pythagorean share (team strength). Fitted on 1998-2014 (n = 510), tested on 2015-2025 (n = 300, 2020 excluded).

| Variant | Held-out r, same-season gap (95%) | RMSE of gap, strength only → with wasted (wins/162) | Net wasted: odd/even r | Odd-game wasted → even-game gap r (95%) |
| --- | --- | --- | --- | --- |
| T=2 | 0.81 (0.77, 0.86) | 4.25 → 2.50 | 0.56 | 0.02 (−0.06, 0.09) |
| T=4 (primary) | 0.69 (0.63, 0.75) | 4.25 → 3.07 | 0.46 | 0.02 (−0.05, 0.09) |
| T=6 | 0.54 (0.45, 0.62) | 4.25 → 3.59 | 0.36 | 0.03 (−0.04, 0.09) |
| Win probability ≥95%/≤5% | 0.49 (0.39, 0.57) | 4.25 → 3.71 | 0.31 | 0.03 (−0.04, 0.09) |

Coefficient (T=4, fit ≤2014): each extra net wasted run per game costs about 29 wins per 162 relative to the Pythagorean line. The effect is real for the same games. The tighter the threshold, the closer the stat is to the one-run-game record: T=2 almost restates "how many close games did you win", so the 0.81 is mostly arithmetic. It explains where the gap came from, not why. What does repeat is the wasted stat itself (r 0.3 to 0.6), because it tracks how lopsided a team's wins and losses are, which follows team strength and run scoring style. It does not repeat in the part that matters: the gap. So wasted runs are a decomposition of luck, not a skill, and are not a basis for re-weighting credit by themselves. The win-curve lab agent found the same (odd/even r 0.02) [read: `agents/win-curve/RESULT.md`].

Conservation. This is a descriptive team-level split: a run is "wasted" or "not". If it were used to weight credit by the win value of runs, the weight would move credit from batters and pitchers in blowouts to those in close games, with the team total fixed. I did not build that credit move, so no player-level test was run (per the Owner correction). The stat's player-level analogue, a hitter's share of plate appearances in the garbage zone, is a role fact (set by game script and lineup) and I did not test it.

### Streak meter (I16)

Definitions. Team streak: consecutive wins or losses in date order. Null A: each game is an independent coin with the team's own season win share; the exact chance of a streak of length ≥k comes from dynamic programming. Null B (sensitivity): game-level win chances from log5 on both teams' Pythagorean shares and a home edge, recentred to the team's actual share, simulated 1,000 times per team-season (seeded). Hitting streak: consecutive games with an at-bat that include a hit; games with no at-bat neither extend nor break it. Null: each game with n at-bats is a hit with chance 1−(1−BA)^n using the batter's own season BA; 300 seeded simulations per player-season; 6,796 hitters with 300+ AB over 28 seasons.

Team streaks, 840 team-seasons (all, incl. 2020; one null variant A exact, one B simulated):

| Streak ≥ | Win: observed / expected (A) | Loss: observed / expected (A) |
| --- | --- | --- |
| 5 | 748 / 724 (z +2.8) | 741 / 725 (z +1.8) |
| 7 | 406 / 402 | 414 / 397 |
| 9 | 171 / 164 | 166 / 164 |
| 11 | 59 / 60 | 58 / 62 |
| 13 | 17 / 21 | 14 / 23 (z −2.1) |
| 15 | 5 / 8 | 7 / 9 |

Variant B expected counts (win/loss) are slightly higher at every length (e.g. ≥9: 179/180; ≥13: 24/26) because unequal game chances (strong opponents, home games) add a little structure. Number-of-runs test: mean z −0.05 (SE 0.035), 4.2% of team-seasons beyond ±1.96 (5% expected). Lag-1 autocorrelation of results: +0.004 observed against −0.006 expected under independence (SE 0.003). That +0.011 difference is a detectable but tiny amount of persistence (partly because a team's true strength changes within a season through trades and injuries, which the constant-p null ignores). Five lengths are within noise; z of +2.8 and −2.1 come from 12 tests (6 lengths × win/loss), so 1 or 2 beyond 2 SD is not surprising.

Hitting streaks (observed vs expected share of hitter-seasons with a streak ≥k):

| k | Observed | Expected | Difference (95% bootstrap) |
| --- | --- | --- | --- |
| 10 | 49.9% | 50.7% | −0.8 pts (−1.9, +0.3) |
| 15 | 10.5% | 12.7% | −2.2 pts (−3.0, −1.5) |
| 20 | 2.4% | 2.8% | −0.3 pts (−0.6, +0.1) |
| 25 | 0.77% | 0.61% | +0.16 pts (−0.07, +0.36) |
| 30 | 0.19% | 0.15% | +0.04 pts (−0.06, +0.16) |

Mean longest streak: 10.1 observed, 10.3 simulated. A hitter's streak excess in one season vs the next: r −0.02 (−0.05, 0.01), n 4,605: no repeatable streakiness. By BA band the observed share matches the simulated share in every band (e.g. hitters over .300: 29% vs 35% for a 15+ streak, 9% vs 10% for 20+). The null uses the season BA, which includes the streak, which slightly favours streaks; the observed shortfall at 15 may reflect pitcher and platoon variation in game-to-game chances that the constant-BA null ignores. I did not model that.

What a fan site says. "This streak happens to X% of hitters this good every season" is the empirical band table (`by_ba_band` in `results/streaks.json`); the per-player version is the simulated chance for his own BA and games. A named player's streak is rarer than the league's: in 2025 Bobby Witt's 22-game streak (BA .295, 157 games with an at-bat) has a 4.7% chance for him in a season; but across 256 qualified hitters the best streak of the year is nearly certain to be about that long. For teams, 2025's longest win streak was MIL's 14 (4.5% for MIL itself), but the chance that some team in the league has a 14-game win streak is 28.5% and has a 12-game streak is 66.5% (`streaks_league.json`). Across 1998-2025 there were 10 seasons in which some team won 14 or more in a row against 10.2 expected.

2025 top 10 hitting streaks (our computation, qualifying hitters 300+ AB; chance is for that player in his season): Bobby Witt 22 (4.7%), José Ramírez 21 (2.6%), Jackson Chourio 20 (5.0%), Tyler Soderstrom 20 (1.7%), Brandon Lowe 20 (0.8%), Brooks Lee 19 (0.4%), Chandler Simpson 18 (8.0%), Cody Bellinger 17 (10.1%), Luis Arraez 16 (27.2%), J. P. Crawford 16 (9.6%). 2025 team win streaks: MIL 14 (4.5%), MIN 13 (0.2%), CLE 10, TOR 10, BOS 10. Loss streaks: ATH 11 (6.6%), WAS 11 (18.2%), CLE 10 (3.3%), BAL 8, CHA 8. The small chances for MIN and Lee say they were rare for those players' own rates, not that a rare thing had to be skill.

### Game drama (I19)

Definitions (`drama.py`, all 66,486 regular-season games):
- tv = sum of absolute changes in home win probability across every event of the game (prior study's win-probability model, which does not use a pre-game favourite: both teams start at 50%).
- lead changes = switches of the leader (ties skipped); a walk-off that takes the lead counts.
- D = (tv − mean tv of games with the same final margin and same extra-innings status) / sd of that cell. "A 10-9 game is compared with 10-9-type games."
- D2 = same with total-runs bins added; D3 = tv standardised by innings played only (9, 10, 11, 12+). D3 was added after I saw D rank blowouts first: **post hoc**.
- Shape labels (rules): walk-off (home wins with the last event, from tied or behind), comeback (winner's win probability fell to 15% or lower), rollercoaster (3+ lead changes), wire-to-wire (no lead change, winner never below 30%, nine innings), back and forth (1-2 lead changes), ordinary (rest).

Facts: mean tv 2.68 (SD 1.15). A lookup on final margin and extras explains 60% of the variance of tv; adding total runs gets 66%. So 60% of "how swingy" a game was is already known from its final margin. D vs D2 correlation 0.89, so adding total runs changes little. Raw tv has correlation 0.06 with total runs (it is not a "high-scoring" detector). D has a correlation of 0.37 with total runs and 0.52 with lead changes. D3 correlates 0.76 with D, 0.08 with total runs and −0.56 with final margin. Shares of games: wire-to-wire 52%, back and forth 29%, walk-off 9%, comeback 7%, rollercoaster 1.7%, ordinary 1.9% (the sum of labels is 100%). The label thresholds were set by hand, once, not tuned.

Team trait: mean D3 per game, odd/even r 0.53 (0.48, 0.57), year-to-year r 0.52 (0.47, 0.57). The repeatable part is mostly how often a team plays close games (the one-run share of games ranges 26% to 31% by season); I did not separate that.

2025 top 10 by D3 (`results/drama_2025_top10_D3.csv`; date away@home score, innings, tv):
1. 2025-04-04 SEA 9 @ SFN 10, 11 inn, tv 8.63 (walk-off, 3 lead changes)
2. 2025-06-09 TBA 10 @ BOS 8, 11 inn, tv 8.01 (extra innings; label "ordinary" because the home team never led)
3. 2025-06-04 ANA 9 @ BOS 11, 9 inn, tv 5.48 (walk-off)
4. 2025-05-24 PHI 9 @ ATH 6, 11 inn, tv 7.56 (comeback)
5. 2025-06-27 WAS 15 @ ANA 9, tv 5.23 (4 lead changes)
6. 2025-04-08 ANA 4 @ TBA 3 (comeback)
7. 2025-08-10 TOR 5 @ LAN 4
8. 2025-08-15 TBA 7 @ SFN 6 (comeback)
9. 2025-07-28 BOS 4 @ MIN 5 (walk-off)
10. 2025-05-16 WAS 4 @ BAL 3
Top by margin-standardised D (`drama_2025_top10.csv`): 2025-06-27 WAS 15 @ ANA 9 (D 5.35), 2025-08-26 ATL 11 @ MIA 2 (D 3.93, a blowout, listed only because it was less one-sided early than most 9-run games), then ANA @ SLN, ANA @ BOS and so on. Only 1 of D's top 10 appears in the raw-tv top 10. I recommend raw tv or D3 for "worth a rewatch", and D for a "bigger swings than the score suggests" tag.

### How a fan site shows each and what it needs nightly

- **Ladder.** A five-bar chart per team (actual, Pythagorean, BaseRuns, neutral, plus a shaded ±4-win band from the game-resampling SE), with step labels "run distribution", "sequencing", "park and schedule". Needs each night: final score for every game, team batting line (AB, H, TB, HR, BB, HBP) for and against, the park factor and opponent-strength factors (updated weekly; they change slowly). Cost: a few thousand floating-point operations per team.
- **Wasted runs.** A "runs that mattered" bar next to total runs, shown only with the label "this describes the season, it does not predict". Needs the final score per game (T=4 version) or the win-probability chain (win-probability version).
- **Streaks.** A badge on streak items: "1-in-N seasons for a team with this record" (exact formula, instant) and "happens to X% of hitters this good" (table by BA band, refreshed once a year). Needs the game log per team, and per-game at-bats and hits per hitter.
- **Drama.** A schedule badge and a win-probability sparkline. Needs the event-level win probability for each game (already needed for other features) and the final score. The label rules are one pass over the game's events.

## Threats

- **Same-games arithmetic.** Every "explains the gap" result (wasted runs, one-run record) is arithmetic within the same games, because those stats are built from the games that make the gap. Only the odd→even and year-to-year rows test anything beyond that, and those are nulls.
- **Reliability is not credit validity.** I tested neither credit moves nor player-level attribution here; none of these stats moves credit. A stat that does not repeat is not thereby useless as a description. A repeatable stat is not thereby skill.
- **Split-half design.** Odd/even games are used only as a reliability check of a descriptive stat (allowed by COMMON.md), not as evidence of correct attribution. It assumes a team is the same in odd and even games.
- **Neutral rung.** Park and schedule factors are the prior study's full-season factors, not rebuilt; L3's odd/even r of 0.995 is mechanical. The neutral rung also uses BaseRuns with a scale to league runs, and the prior study normalises each season to g/2, so my rungs differ from its by up to 0.7 wins.
- **Multiple comparisons.** About 11 variants were tried in total: wasted runs (4 plus one-run excess), team-streak nulls (2), hitting-streak null (1), drama indices (3). The primary of each was set before looking, except D3 (post hoc, labelled). The two z of 2 or more in the team-streak table are consistent with 12 tests.
- **Win-probability model.** The model has no pre-game favourite, so a 1-0 first-inning lead looks the same for an ace and a rookie. It also may be mis-calibrated at the extremes, which touches the win-probability wasted-runs variant, the drama index and the "comeback" label.
- **Null models for streaks.** Constant team win chance ignores trades, injuries and opponents (variant B covers opponents and venue); constant batting chance ignores pitchers faced and platoon splits. Real structure of that kind could create or hide small excesses. The team autocorrelation (+0.011) is exactly the kind of small excess that could come from this.
- **Coding risk.** The label rules for shapes were not checked against a hand-labelled sample of games (the brainstorm asked for 30). Lead changes use pre-event scores plus a walk-off fix, so a lead change by a visiting team on the last event would be missed (that case cannot happen, since the home half always ends the game or the visiting half ends without a lead change on the final out, but I did not audit it). The `streaks.py` team "number of runs" test uses an approximate formula.
- **Name mapping.** Player names come from the Chadwick register by Retrosheet id; a wrong mapping would mislabel a leaderboard row, not any statistic.

## Next

- **Build I10 (run-chain fragility) and I11 (comeback excess).** I13's null and the L2 step's small repeatable part (year-to-year 0.19, defence side 0.20 odd/even) point to team style as the place to look. Chain length is the natural candidate, with the same train/test split. Expected payoff: either a named part of the 20% of sequencing luck that repeats, or a clean null.
- **Test the repeatable part of L2 against park and team traits.** Hitting a ball-in-play defence rating or HR-heavy lineups against L2d and L2o would show whether a BaseRuns bias (not luck, not skill) sits in the step.
- **Add a pre-game-favourite win probability.** It would make the drama index and the comeback labels honest for strong and weak teams, and would let streak nulls use real per-game chances.
- **Hand-label 30 games** to calibrate the drama shape rules (the brainstorm's test).
- **Run the player-level test for wasted-run credit weighting,** if the lead wants that credit move: re-weight each player's run credit by the win value of the run and ask whether the new credit predicts what a team loses when a player leaves (roster-change tests), with the stability assumption stated.
- **C15** (the brief names it, but its text was not in the files I was pointed to; I did not guess it): not built.
