# Where baseball value hides: the discovery report

Research proof of concept, 30 November 2026. Nothing here is wired into the product. The idea ledger is `poc/value-discovery/IDEAS.md`. Each agent's write-up, code and tables are under `poc/value-discovery/agents/<name>/`. The lab rules are in `lab/COMMON.md`. The earlier study is `poc/war/REPORT.md`.

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

**How to read the numbers**

- "Fit" seasons are 1998-2014. "Held-out" seasons are 2015-2025 without 2020. Nothing was tuned on held-out seasons unless a line says so.
- A "typical miss" is a root-mean-square error in wins per team-season.
- Brackets are 90 or 95% bootstrap intervals.
- Every team sum counts only what a player earned in that team's games (per stint).
- No other WAR is used as a yardstick. The two sites' published numbers appear only as competitors in the same test.

## 1. The findings in brief

1. **Our WAR (v2.1) adds up to team results better than Baseball-Reference's published numbers on both expected-wins targets, and ties it on actual wins.** About a third of the lead on expected wins is real accounting (no leaks, no double counts, park and schedule). About two thirds is that our arithmetic resembles the target's.
2. **A team total cannot tell you who earned what.** Every conserving split gives the same team total to 14 decimal places. Credit between teammates was therefore judged play by play against independent measurements, and by what happens when players change teams. That moved credit on about ten seams (section 3).
3. **Three bookkeeping errors were found and fixed.**
    - Double plays were booked twice in the prior study (5 runs per team-season).
    - Replacement wins were handed out per plate appearance, which inflated good teams.
    - Defences were never charged for the extra bases and double plays the offence was credited for (11 runs per team-season).
4. **Most of every team miss is luck, and the data backs the folklore.** 85 to 87% of the gap between credited and actual wins is game-sampling noise.
5. **Every WAR over-credits the best teams**, by 1 to 3 wins in the top tenth. This is a runs-to-wins problem, not a credit problem.
6. **No manager WAR is warranted on this evidence, but the test is weak.** A manager worth about 1 win a season could still hide.
7. **A strikeout is slightly worse than another out (0.019 runs), and both hitter styles are credited fairly.** What the ledger cannot see matters more: trading a two-strike whiff for contact is worth about +0.25 runs.
8. **ABS challenge data is fully public for 2026.** The repeatable trait is willingness to challenge. Catcher framing is worth roughly 0.6 of what it was.
9. **Seeing more pitches goes with winning, but the pitches themselves buy nothing later.** Draining the opposing bullpen early in a series does not raise the chance of winning the later games.
10. **Overall:** the mechanisms fans talk about are nearly all real and nearly all small. The large corrections were in bookkeeping.

## 2. The WAR answer as it now stands

### What v2 and v2.1 are

Both start from the prior study's design. Each play's change in run expectancy is split among batter, runners, pitcher, fielders and catcher. Event values are averaged over situations (sequencing-neutral). Park, schedule and league are then removed. Every run goes to exactly one player, asserted in code (largest drift 6e-14 runs over 840 team-seasons).

**v2** (`agents/war-v2`):

| Step                 | Change                                                                                                                   | Moves team totals? |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------ | ------------------ |
| Runs to wins         | Good teams pitch more half innings than they bat; the divisor now says so. The prior's fitted 0.93 scale is dropped      | yes, up to 1.0 win |
| Replacement          | Every team-game hands out the same replacement wins, shared inside the game                                              | yes, up to 2.4     |
| Double plays         | Booked once, on the batter                                                                                               | yes, up to 1.8     |
| Runners              | Runners share the extra-base "leftover" with the batter                                                                  | no                 |
| Pitcher and fielders | A pitcher gives fielders a share of the result on his own balls in play, not a team-average amount                       | no                 |
| Wild pitches         | Part of each is the catcher's                                                                                            | no                 |
| Statcast seasons     | Pitcher gets the contact he allowed; fielders get the play against its difficulty; framing moves from pitcher to catcher | no                 |

**v2.1** (`agents/war-v21`) adds:

- the defensive mirror: the defence is charged the exact negative of the offence's leftover, to the fielder who erred, the outfielder who fielded the ball, the double-play starter and pivot, or the battery;
- runner share 0.85, with a per-play rule where Statcast exists;
- a pooled park rate for fielder play;
- catcher 0.40 of the running game, with pickoffs to the pitcher;
- wild pitches 0.85 to the pitcher.

### Team accounting: full seasons, per stint

Typical miss in wins, 2015-2025 without 2020, 300 team-seasons. Lower is better.

| System                                         | Neutral BaseRuns+ (event-based) | Neutral Pythagorean on real runs | Actual wins | Slope of actual wins on the system's totals |
| ---------------------------------------------- | ------------------------------- | -------------------------------- | ----------- | ------------------------------------------- |
| Prior study (v1)                               | 2.21                            | 2.97                             | 5.02        | 0.89                                        |
| v2                                             | 2.02                            | 2.85                             | 4.90        | 0.91                                        |
| **v2.1**                                       | 2.20                            | **2.72**                         | **4.82**    | 0.91                                        |
| Baseball-Reference, published                  | 3.52                            | 3.39                             | 4.85        | 0.98                                        |
| FanGraphs, second-hand file (240 team-seasons) | about 3.3                       | not run                          | 5.30        | 0.96                                        |

- **v2.1 against Baseball-Reference published:** −1.32 (−1.62, −1.02) on BaseRuns+; −0.68 (−1.00, −0.36) on real-runs expected wins; −0.04 (−0.41, +0.33) on actual wins.
- **Target sensitivity.** The event-based target shares its arithmetic with any linear-weights WAR, so it flatters ours. On real-runs expected wins the lead is 0.4 to 0.7 wins. On actual wins nobody separates.
- **Why v2.1 looks worse than v2 on the event target.** That target cannot see runner advancement. Add advancement counts to it and the sign flips (−0.07; −0.18, +0.05).
- **Caution on the mirror.** Its gain on real runs is close to arithmetic, because the target contains the leftover. After park is removed, the defence-side mirror does not repeat between odd and even games (r −0.01). It is a true missing entry in the books. It is weak evidence that the named fielders "earned" it.
- **Calibration is still our loss.** Real wins move 0.91 per win we credit; Baseball-Reference 0.98. Before 2015 we are calibrated (0.99) with nothing fitted. Three quarters of the later shortfall is that wins per run fell (section 7).
- **What the sites leak.**
    - Baseball-Reference's published fielding credit and the defence it removes from pitchers differ by 4 runs per team-season through 2012 and by 17 since 2013.
    - It also sets replacement level by league: AL teams +3.5 wins and NL −3 through 2012, partly justified by interleague records.
    - FanGraphs' design leaves 20 to 28 runs of ball-in-play results per team-season with nobody. This is from a design replica and is not measurable in its real numbers.

### What decides attribution

1. **Play-level checks against independent measurements, same games, no stability assumption.**
    - Starters' credit against contact allowed: r 0.83 → 0.87. (The Statcast rule gives 0.92, which is true by construction.)
    - Double-play credit now follows the batter's sprint speed: r 0.43, and 0.00 on the runner.
    - Runner credit against his own speed: 0.43 → 0.48.
    - Outfielders' advancement charge against arm strength: r 0.34.
    - Fielders against Statcast outs above average: r 0.49 → 0.61.
2. **Roster and follows-the-player tests.** These are supporting only. They assume a player performs the same before and after a move, which favours stable components.
    - A win earned for another club last season shows up as 1.16 wins (0.79, 1.50) for the new one. Stayers: 1.03.
    - A control that gives each mover his old team's average fails clearly.
    - These tests cannot rank fine splits. One apparent verdict against us ("FanGraphs-design credit travels better") reproduced in a synthetic league where our split is correct by construction. It is stability bias.

## 3. Who gets the credit: the corrections

| Seam                                           | The prior study said                           | What the evidence supports now                                                                                                                                                        | Size                                                                                                         | Status                                      |
| ---------------------------------------------- | ---------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------ | ------------------------------------------- |
| Pitcher against his fielders                   | Team-average refund; one global share 0.465    | With Statcast: pitcher gets the contact he allowed, fielders get the play against its difficulty, park-adjusted first. Without: a per-play share near 0.5                             | A regular starter kept 6.7 of 7.3 runs of his fielders' plays. Fielder play carries 11 runs of park per team | supported                                   |
| Batter against runner on extra bases           | Runner 100%                                    | Runner 0.85 (0.70 to 0.95); per-play rule with Statcast                                                                                                                               | Fast runners +1.0 runs, slow −0.9 against 0.45                                                               | supported                                   |
| Double plays avoided                           | Runner on first                                | The batter: 99.6% of the speed effect                                                                                                                                                 | 5 runs per team double-booked before                                                                         | supported                                   |
| Forced errors (the owner's PCA idea)           | Luck, spread over the lineup                   | The batter-runner or runner who forced it                                                                                                                                             | About 0.3 to 0.4 runs a season for the fastest                                                               | supported, small                            |
| Steals                                         | Pitcher and catcher 50/50                      | Catcher about 0.40 per play (0.35 to 0.50); pickoffs to the pitcher. The catcher's share looks smaller since 2023 (0.45 → 0.30 of success variance, wide interval)                    | Catcher SD 1.9 to 2.6 runs a season                                                                          | range, not settled                          |
| Wild pitches and passed balls                  | The scorer's label                             | Unsettled between 0.15 and 0.55 to the catcher. 0.85 to the pitcher cleans pitcher difficulty off the catcher but also removes his own blocking                                       | About 1.9 runs per catcher-season misplaced by the scorer                                                    | open                                        |
| Catcher framing                                | Not credited                                   | A conserving move from pitcher to catcher; scale by about 0.6 in 2026 (section 12)                                                                                                    | SD 5 to 7 runs through 2025                                                                                  | supported                                   |
| Defence's side of extra bases and double plays | Charged to nobody                              | Charged to the named defender                                                                                                                                                         | 11 runs per team-season                                                                                      | supported as bookkeeping                    |
| Intentional walks                              | Hitter paid 0.17 to 0.19 runs, pitcher charged | Part is a "gift" from the next hitter's weakness. For hitters walked often the gift is 0.12 to 0.15 per walk. What really moves is the pitcher's charge: realised cost 0.09, not 0.18 | Largest hitter-season about 5.6 runs; Judge 2025 3.4 to 4.2. Today 17 walks and 3.6 runs per team-season     | supported; the receiver is the owner's call |
| Position players pitching                      | Charged as pitching                            | A context, like pitchers batting used to be                                                                                                                                           | 100 runs of hitter credit in 2025                                                                            | supported                                   |
| Outfield arms                                  | Not separated                                  | Kills, and holds once speed and ball are removed                                                                                                                                      | r 0.23 to 0.34 with arm strength                                                                             | supported, noisy                            |
| Batter's ground outs against fly outs (new)    | One flat out price                             | Price the batter's out by type, as the pitcher's already is                                                                                                                           | 0.4 runs SD per 600 PA; follows movers r 0.73                                                                | supported, small; not yet adopted           |

**Refuted splits**

- The catcher does not own steal deterrence in any valuable way.
- The runner on first does not break up double plays.
- Positional credit should not scale with chances. The workload is the team's: r 0.56 for stayers, 0.03 for movers.

## 4. Unexplained value and where it might be

The owner's rule is that every miss is a lead. The misses are:

- **A:** actual wins minus credited wins (SD 4.8 wins);
- **E:** neutral expected wins minus credited wins (SD 2.1);
- the over-spread at the top;
- the part of a pitcher's value that stays behind when he moves;
- a franchise-shaped remainder.

Ranked by how much repeatable residual each moves, held out:

| Rank | Candidate source                                                                     | Residual               | Share explained                                              | Verdict                                                                                                                                           | Who holds it under conservation |
| ---- | ------------------------------------------------------------------------------------ | ---------------------- | ------------------------------------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------- |
| 1    | Game-sampling noise (one-run and extra-inning records, timing)                       | A                      | 85 to 87%                                                    | luck: explains the same games, predicts other games at r 0.02                                                                                     | nobody                          |
| 2    | Yardstick prices events by BaseRuns, WAR by linear weights                           | E                      | 41% (32, 49)                                                 | target arithmetic                                                                                                                                 | nobody                          |
| 3    | Runner advancement, credited by WAR, invisible to the event target                   | E                      | +18 points on top                                            | target blind spot                                                                                                                                 | stays with runners and batters  |
| 4    | **Defensive mirror of double plays and advancement**                                 | E, real runs, A        | 9 to 15% of the real-runs residual                           | **new credit, adopted in v2.1**                                                                                                                   | named defenders                 |
| 5    | Runs to wins: a win counts once, and wins per run fell after 2015                    | over-spread; A         | 46% and 48% of the top-tenth tilt                            | real, but it is game-timing luck at team level (section 7)                                                                                        | nobody; owner to rule           |
| 6    | Schedule term removes only 60% of schedule strength                                  | E                      | about 7 points                                               | accounting, fixable                                                                                                                               | batters and pitchers            |
| 7    | Context that stays behind when a pitcher moves (role, staff, park)                   | player                 | 55% (32, 90) of the mover gap                                | supported                                                                                                                                         | context terms                   |
| 8    | Bullpen deployment                                                                   | A                      | 1 to 6% (the first 8 to 10% was circular)                    | small; not a manager trait                                                                                                                        | relievers or a team line        |
| 9    | Intentional-walk gift                                                                | player                 | up to about 5 runs a season                                  | supported                                                                                                                                         | manager or context line         |
| 10   | Starter "quality curvature" (aces get slightly less in support-neutral game pricing) | all targets after 2015 | miss −0.06 to −0.16                                          | supported as re-pricing; owner to rule                                                                                                            | starters                        |
| 11   | Strikeout staffs over-credited against real runs                                     | E on real runs         | −0.41 wins per SD held out; over-spread explains half to 85% | open lead                                                                                                                                         | pitchers, if real               |
| 12   | Franchise remainder                                                                  | E                      | 0.28 wins SD, r 0.22 year to year                            | **unnamed.** Park moves, home field, weather and coaches each explain about 0%. A staff-style lead (43% in sample) falls to 16% held out (p 0.14) | unknown                         |
| 13   | Pitchers' strikeout, walk and homer results on the last pitch                        | player                 | 71% (42, 96) of that mover gap unexplained                   | suspect: framing on two-strike and three-ball takes                                                                                               | catcher                         |
| 14   | Late innings after heavy relief use                                                  | runs in innings 7+     | +0.013 runs per earlier relief appearance (0.003, 0.023)     | lead; total runs and wins do not move                                                                                                             | relievers                       |

**Tested and empty:** lineup order, travel, rest, weather, roof, altitude, platooning, bench, catcher continuity, closer quality, roster churn, run-scoring synergy, error contagion, home-scorer bias, late-season easing, bullpen drain across games.

**Bounded but not excluded** (the adversary found these tests underpowered):

- defence-staff fit: excluded only above about 1 run per team-season;
- lineup complementarity;
- holding runners buying double plays;
- a third-base coach line: at most 1.7 runs per team-season.

## 5. The biggest-misses panel

Wins per 162.

| Team              | Record | Credited | Gap   | One-run record | What explains it                                                                     |
| ----------------- | ------ | -------- | ----- | -------------- | ------------------------------------------------------------------------------------ |
| 2021 Mariners     | 90-72  | 72.5     | +17.5 | 33-19          | run-distribution luck +14.4                                                          |
| 2008 Angels       | 100-62 | 86.1     | +13.9 | 31-21          | luck +11.9, sequencing +4.7; the bullpen story does not hold                         |
| 2016 Rangers      | 95-67  | 81.2     | +13.8 | 36-11          | luck +13.2; next season −0.9                                                         |
| 2007 Diamondbacks | 90-72  | 76.6     | +13.4 | 32-20          | luck +11.1                                                                           |
| 2025 Guardians    | 88-74  | 75.5     | +12.5 | 26-20          | luck +7.7, sequencing +3.4; record platoon share, which predicts nothing league-wide |
| 2017 Yankees      | 91-71  | 105.0    | −14.0 | 18-26          | luck −9.8                                                                            |
| 2001 Rockies      | 73-89  | 86.6     | −13.6 | 18-28          | luck −9.5, park and schedule −2.6                                                    |
| 2018 Dodgers      | 91-71  | 104.5    | −13.5 | 22-22          | luck −10.1                                                                           |
| 2023 Padres       | 82-80  | 92.9     | −10.9 | 9-23           | luck −10.1: the famous one-run collapse                                              |

- **The luck does not repeat.** The 12 biggest over-performers average +12.4, then −0.3 (−2.5, +2.2) the next season.
- **Against expected wins, the biggest misses are mostly the yardstick's.**
    - 2003 and 2002 Twins, 1998 Cubs: event pricing.
    - 2014 Royals: runners' extra bases that WAR credits and the target cannot see.
    - 2025 Rockies: +7.4, mostly unexplained.
- **Outlier traits failed on the full population.** Platoon use, closer use, bench and catcher continuity stood out among outliers and then failed on every team. That is regression to the mean in a small contrast.

## 6. The team-quality panel

- **Misses are the same size for good and bad teams:** 4 to 5 wins in every tenth.
- **They have a direction only at the very top.** Every system over-credits the best tenth.

    | System             | 1998-2014 | 2015-2025 |
    | ------------------ | --------- | --------- |
    | Ours               | 2.0 wins  | 3.4       |
    | Baseball-Reference | 2.5       | 1.1       |
    | FanGraphs          | 1.4       | 1.4       |

    Bad teams are not reliably under-credited.

- **Where it lives: blowout wins.**
    - Runs after a game is decided explain 46% (22, 70) of our tilt.
    - The fall in wins per run explains 48% (38, 58).
    - A perfect run accountant (Pythagorean wins on a team's own runs) shows the same tilt after 2015 (−2.5).
- **A common chart misleads.** Sorting teams by actual wins makes winners look under-credited by 6 wins. Chance alone produces that.
- **Deadline buyers "beat" their credit by 2 to 4 wins, but before the deadline.** After it the figure is +0.9 and not significant. Lucky teams buy.
- **Pitching-heavy and defence-heavy teams.** Our split shows no tilt. Both sites under-credit them by 1 to 3 wins.

## 7. Wins per run, and the shape of games

Real wins per Pythagorean win fell from 1.00 (1998-2014) to 0.93 (2015-2025), a steady −0.005 a year.

- About half is lumpier scoring. Home runs now bring in 41% of runs, up from 35%. Only a quarter of that step has a tested mechanism.
- About half is how runs scored and allowed pair up inside games.
- The extra-inning runner adds −0.016.

Round three asked whether "game shape" is a player's value (`agents/r3-test-shape`, checked by `adv-r3tests`):

- **Starters, hitters, relievers.** A starter's lumpiness is 0.12 wins a season and barely repeats (r 0.07). Hitters and relievers show nothing.
- **A team-game win curve.**
    - Pricing each team-game through a win curve removes 24% of the actual-minus-Pythagorean gap and cuts our actual-wins miss from 4.90 to 4.17.
    - **The adversary overturned the reading.** A credit-free estimator built only from each team's game-by-game runs removes the same 24.5%.
    - 19 of the 24 points come from which games the runs fell in, and that repeats at r 0.07.
    - So it is game-timing luck, not value. It is exactly what the owner asked to keep out of a single team's grade.
- **Coasting with a big lead.** About 0.005 runs per PA in the fit seasons and 0.002 held out. Bat speed goes up, not down, when far ahead.
- **Event exchange rates.** A home run buys a win for about 10.9 runs, a walk for 11.1. Immaterial.

**Owner rulings needed**

- Whether plays in decided games should carry less value. It helps actual wins by 0.22 and hurts both neutral targets by about 0.5.
- Whether a team-level game-shape line should exist beside WAR, labelled as luck.

## 8. Manager effects

- **The gaps do not follow managers.** 783 manager-seasons, 141 managers.
    - Manager share of actual-minus-credited wins: 0.0 wins a season (0 to 1.0).
    - Across 70 moves, a manager's old gap does not come with him: r −0.05 (−0.32, +0.20).
    - The expected-wins gap stays with the club after he leaves (r 0.27).
- **The null is weak.**
    - A planted 0.75-win manager effect is detected 20% of the time. 80% power needs about 1.3 wins.
    - Managers are fired after bad luck (the last season averages −1.7 wins), which pushes the mover test toward zero.
    - Dropping firing and first seasons gives r +0.19 (−0.07, +0.42).
- **Four habits travel with the manager:** intentional walks (r 0.44), late defensive substitutions (0.35), steal attempts (0.26), pinch-hitting (0.25). Lineup order, rest days, platoon share and bullpen matching follow the roster.
- **They are worth little.** SD 0.12 wins per team-season, at most 0.44. That is a floor for the nine decision families that could be valued, not a ceiling.
- **Managers offset bullpen drain.** The next starter faces 0.11 more batters per 10 bullpen pitches the day before, at no measurable cost (section 13).
- **Third-base coach.** Send rates follow the runner (83%). Whether a coach effect exists is inconclusive; it is at most 1.7 runs a team-season.
- **New managers.** A new manager's team wins 1.75 more than matched teams. 1.3 of that is credited player performance, and the rest is luck returning.

**Verdict:** no manager WAR. A decision ledger with stated uncertainty is supported. Its value must come out of the players credited for those outcomes, starting with the pitcher's ordered walks.

## 9. Breakouts and what they teach

The 40 largest sustained gains and 10 declines in our own credited value were matched to pitch data (2023-2025) and to 84 open articles. 127 claims were logged, and 110 of 112 quotes were verified word for word.

- **What people say changed.**
    - Hitters: swing mechanics (12 of 20), swing decisions (10), stance or setup (7).
    - Pitchers: pitch mix (10 of 20), strike-throwing (7), coaching (7), a new pitch (5).
    - Declines: health (6 of 10).
- **Tested on every player** (2023→24 explore, 2024→25 held out).
    - Predict the change: fastball velocity (about 5 runs per 180 innings per 0.84 mph), pitch-mix shift, pulled-air rate, launch-angle tightness, bat speed.
    - Do not: chase rate, attack angle, swing tilt, contact point, arm angle, zone rate.
- **None adds anything beyond strikeouts, walks and contact quality.** WAR already credits the result. These are "what changed for him" stats. The adversary notes this design could not have found a misassignment.
- **Two fan stats.**
    - Early signal: velocity up or a new pitch by 31 May predicts the rest of the season beyond early results (+5.4 and +3.6 runs per 180 innings).
    - "Backed gains": hitters whose gain came with better contact kept 72% against 33%. This is borderline under other reasonable cuts.
- **Coaching:** no repeatable club effect.
- **Examples.**
    - Springer 2025: −8 to +49 runs per 600 PA.
    - Raleigh 2025: +7 to +42, with pulled-air rate up 7 points.
    - Profar 2024: new leg kick, 89% kept.
    - Greene 2024: new splitter.
    - Snell from 31 May 2023.
    - Weaver 2024: 25-point pitch-mix shift.
- **Untestable with our data:** stance and depth in the box; health.

## 10. The known-stories panel

Credit follows what happened on each play, per stint. A "carried rate" is what an earlier-stretch rate would have predicted.

| Story                     | What our credit shows                                          | A carried rate would have said | Miss                                    |
| ------------------------- | -------------------------------------------------------------- | ------------------------------ | --------------------------------------- |
| Jake Arrieta, 2015        | 3.0 wins first half, 4.2 second (v2.1)                         | 2.9 for the second half        | 2.3 wins                                |
| Manny Ramirez, 2008       | 1.9 wins in 425 PA at Boston; 4.0 in 229 PA at Los Angeles     | +1.0                           | +3.0 wins                               |
| CC Sabathia, 2008         | 3.0 wins at Cleveland; 4.7 at Milwaukee                        | 3.2                            | +1.5 wins                               |
| Pete Crow-Armstrong, 2026 | batting only: +17.9 runs first half, +29.2 second              |                                | +10 runs (−17, +35): not established    |
| Cal Raleigh, 2026         | batting: −15.0 runs in his first 63 games, +2.1 in his last 63 | −14.3                          | +16.5 runs (+0.4, +32.9): edge of noise |

- **Team side of the 2008 trades.** The new team's credited value per game rose by about what its neutral expected win rate did.
    - Dodgers: +.119 against +.127.
    - Brewers: +.056 against +.054.
    - Ramirez's actual stint is 63% of the Dodgers' credited gain. His carried rate would be 16%.
- **What the surges were made of.** Strikeouts, walks and homers (36 to 54%) plus ball-in-play results. The count battle did not change.
- **Raleigh's catching, 2025.** Framing about +4 to +6 runs, which the prior study did not credit at all.
- **Crow-Armstrong, 2025 and 2026.** Top five in productive-out runs in 2025 (+13.1). In 2026 he was gifted 4.9 runs by calls that disagree with the ABS zone.
- **The 2026 numbers are approximations.** They come from the public pitch export with 2025 weights: batting only, no park.

## 11. Strikeout hitters and contact hitters

Source: `agents/k-contact`, rebuilt from raw data by `agents/adv-kcontact`.

**Is a strikeout just another out?** Nearly.

- A ball in play that is not a hit is worth **0.019 runs** more than a strikeout, averaged over the states hitters face. It is the same in 1998-2014, 2015-2022 and 2023-2025. The adversary's independent rebuild gives 0.0199 / 0.0197 / 0.0194.
- **The ledger**, in runs per out:

    | Piece                                                                             | Runs   |
    | --------------------------------------------------------------------------------- | ------ |
    | Runner advancement and sacrifice flies                                            | +0.021 |
    | Double plays                                                                      | −0.019 |
    | Reaching on an error or fielder's choice                                          | +0.017 |
    | The strikeout's own upside (dropped third strike, wild pitch, steal on the pitch) | −0.003 |
    | Strike-him-out-throw-him-out                                                      | +0.002 |

- **Productive outs and double plays cancel.** Almost the whole gap is reaching on error. Count only plays where the batter was retired and the gap is 0.000 to 0.003.
- **Two trends hide inside the flat total.** The clean-out gap doubled (0.005 → 0.011) while errors fell (1.9% → 1.3% of balls in play).
- **Pitches.** A strikeout takes 1.4 more pitches. That is worth +0.0003 runs.

**By state**

| State                        | Share of plate appearances | Strikeout against a ball-in-play out                               |
| ---------------------------- | -------------------------- | ------------------------------------------------------------------ |
| Nobody on                    | 57%                        | under 0.01 runs worse                                              |
| Man on first, under two outs | 12%                        | the _better_ out: 0.06 runs better with nobody out, 0.025 with one |
| Man on third, under two outs | 5%                         | 0.15 to 0.48 runs worse                                            |

A hitter with 80 more strikeouts and the same number of outs gives away about 1.5 runs a season.

**Are the styles credited fairly?** Yes, on average.

- **How v2 books it.** Strikeouts and other outs are priced separately. Sacrifice flies, errors reached and double plays are the batter's.
- **The extreme quarters.** The most strikeout-prone and the most contact-prone quarters differ by about half a run per 600 PA beyond their credit. Contact is slightly under-credited.
- **Making contact when it matters** is not a measurable season skill: 1.0 runs SD, reliability 0.01. Over careers a small real skill exists (odd/even r 0.16), worth at most 0.25 runs per 600 PA.
- **One small mispricing.** Ground outs and fly outs share one price for batters (0.4 runs SD). Ground-out hitters hold a little unearned credit. The fix moves 0.15 wins SD between teams.
- **Matchups.** Strikeout hitters lose a little extra against strikeout pitchers: −0.003 runs per PA per SD × SD, held out; nil in 2023-2025 alone. Over a real schedule that is 0.1 runs. Over 60 October plate appearances it is 0.4 to 0.5 runs for an extreme hitter.
- **Lineup mixing:** null. "Contact hitters behind on-base hitters" has a steady sign but is at most 2 to 4 runs a team-season.

**Team residuals**

- **Offences.** K-heavy offences "beat" their credit by 0.6 to 0.7 wins per SD against the event-based target only. That target treats all outs alike. Against real runs the figure is +0.07 / −0.08, and against actual wins +0.13 / 0.00.
- **Staffs.** Strikeout staffs look over-credited against real runs (−0.41 wins per SD held out). This is inconclusive. The post-2015 over-spread accounts for half to 85% of it, and two reasonable controls give opposite answers. It is an open lead.
- **Lumpiness.** K-heavy or homer-heavy clubs are not the ones losing wins per run within a season.

**What the ledger cannot answer, and the adversary did** (Savant 2023-2025, observational)

- Turning one two-strike whiff into contact (half fouls, half balls in play, hits included) is worth **+0.25 runs**.
- Hitters who keep their contact rate up with two strikes gain +0.012 runs per two-strike PA per SD. That held out in 2025 and is about 3.5 runs a season.
- Two-strike contact is only 0.03 xwOBA weaker.
- So "a strikeout is just an out" is nearly true as a price and misleading as advice. This moves no credit: every outcome is already booked.

**Fan stats, 2025**

- **Strikeout tax:** Swanson 6.2 runs, Wood 6.1, Schwarber 5.4; Jacob Wilson 0.1, Arráez 0.2.
- **Productive-out runs:** Otto Lopez 14.2, Oneil Cruz 13.9, Perdomo 13.8; O'Hoppe −2.9. Alonso: +6.7 from advancement, −9.4 from 23 double plays.
- These describe a season. Only the double-play part and the strikeout count are traits.

## 12. ABS challenges

Source: `agents/abs-challenge`, with the inventory in its `INVENTORY.md`. Rebuilt by `agents/adv-abs`. One season; everything is scoped to 2026 on.

**What public data exists**

- **Baseball Savant** publishes every 2026 challenge pitch by pitch, plus every wrong call left unchallenged. The whole season is 30 requests. Its leaderboard has a CSV export.
- **The MLB Stats API game feed** carries the same per pitch (`reviewDetails`, review type `MJ`, and team challenge counts). It is complete for 2026 and patchy for 2025.
- **Also on Savant:** MLB spring 2025 and 2026, the 2026 postseason, and Triple-A 2025 and 2026.
- **Gaps:** the bulk pitch export has no challenge column, and there is no public "before" for Triple-A.
- **What we built:** all 10,557 regular-season challenges, joined to all 370,764 called pitches. The adversary matched every count exactly.

**The league facts**

- **Volume.** 4.35 challenges and 2.34 overturns a game; 53.9% overturned.

    | Challenger | Overturned             |
    | ---------- | ---------------------- |
    | Batters    | 48.9%                  |
    | Catchers   | 58.6%                  |
    | Pitchers   | 39.7% (179 challenges) |

- **Wrong calls.** Umpires made 10 calls a game that disagree with the ABS zone (6.6% of called pitches). Challenges fixed 23% of them.
- **Runs moved.** Overturns moved 984 runs: 422 to batters, 562 to defences. That is about 33 per team gross.
- **Run value of a flip:** 0.07 at 0-0, 0.58 at 3-2, and 1.8 at 3-2 with the bases loaded.
- **Team net** has SD 6.4 runs per 162. Coin-flip luck alone gives 5.8.

**What a lost challenge costs**

- The published break-even uses 0.2 runs. Our first estimate was 0.029. The adversary's better estimate is **0.044 runs (0.040, 0.050)**.
- It depends on state:
    - about 0.07 for the first loss early;
    - 0.12 for the last one early;
    - 0.005 to 0.02 in the ninth.
- So players under-challenge at high-value counts and late in games. They are not too careful at cheap counts early.

**Who challenges well**

- **Willingness is the repeatable trait:** odd/even r 0.70 for batters, 0.77 for catchers.
- **Accuracy is a real skill for catchers:** true SD about 5 points of overturn rate. It is not detectable for batters.
- **Challenge runs above average:** SD 0.6 runs a season for batters, 1.7 for catchers; reliability about 0.3.
    - Top catchers: Heim +4.9, Jeffers +4.9, Goodman +4.8.
    - Top batters: Schanuel +1.8, Altuve +1.6, Harper +1.5.
- **It is its own thing.** It does not track the batter's chase rate (r 0.03) or the catcher's framing (r 0.08 to 0.17).
- **Follows-the-player** cannot be run until 2027: there are only 8 movers.

**Framing under ABS**

- Framing shrank before any challenge was made. Umpires call fewer strikes just off the zone: 26.7% → 17.5% at 1 to 2 inches outside.
- That comparison needed a correction. Savant measures pitch height at the front of the plate in 2025 and at the middle in 2026.
- On a common pool of 39 catchers, the repeatable spread is 0.70 (0.46, 1.04) of 2025 before batters' take-backs and **0.58 (0.38, 0.86)** after.
- Batters take back 18% of out-of-zone called strikes. About 70% of that falls on good framers mechanically.
- **Recommendation:** multiply framing credit by about 0.6 (0.4 to 0.9) for 2026. Better, re-fit the framing model on 2026 calls that stood.
- 77% of wrong calls still stand. Framing is reduced, not gone.

**Who owns the credit: a conserving rule**

1. The pitcher's location credit is unchanged.
2. Framing is booked on the call that stood. When a batter wins a challenge, the catcher loses the framing credit for a strike that did not count.
3. A challenge line (final call minus original call, at the count price) goes to the challenger. On a catcher's win, the framing debit plus the challenge line equals what a correct call would have given. There is no double count.
4. A lost challenge costs the challenger its state-dependent price. That is refunded to teammates later hurt by calls the team could no longer fix.
5. The line enters WAR above average.

The adversary's checks:

- the pitch-by-pitch mirror between the two teams holds to 8e-17;
- as first written, scarcity charges (141 runs) did not equal refunds (78), so **the refund must be rescaled to match before this is used**.

**Fan stats:** challenge runs; calls fixed above average; wasted above average; left on the table (about 16,900 wrong calls nobody challenged); umpire tax.

## 13. Pitchers faced per series and winning

The owner: "I'm surprised seeing more pitches isn't worth runs. I would love to know the correlation between number of pitchers faced per series and winning percentage."

Source: `agents/series-pitchers`, rebuilt from raw data by `agents/adv-series`. 131,158 team-games, 1998-2025 without 2020.

**The raw answer**

| Measure                               | Per series, r with series win%                   | Per team-season, r with win% |
| ------------------------------------- | ------------------------------------------------ | ---------------------------- |
| Distinct opposing pitchers per game   | +0.14 (fit +0.16, held out +0.13, 2023-25 +0.11) | n/a                          |
| Opposing pitcher appearances per game | +0.05                                            | +0.20 (2023-25: +0.40)       |
| Pitches seen per game                 | +0.16                                            | +0.42                        |
| Pitches seen per plate appearance     | −0.03                                            | +0.20                        |

Teams that sweep a three-game series face 9.85 distinct pitchers. Teams that are swept face 9.05.

**The trap**

- It is reverse causation. Hold the game's own runs fixed and the sign flips: −0.079 wins per pitcher faced, r −0.19 (the adversary gets −0.20, negative in every era).
- A winning team sees new mop-up arms. A losing team sees the same closer twice.

**The cross-game test** (the owner: "Yes that's what I want to know")

Does making the opponent use more pitchers or pitches in games 1..k−1 raise the chance of winning game k? **No.**

| Per unit of opponent load                         | Win probability in game k   | Runs in game k             |
| ------------------------------------------------- | --------------------------- | -------------------------- |
| 10 extra bullpen pitches yesterday                | −0.07 points (−0.24, +0.10) | −0.006 (−0.014, +0.003)    |
| One extra reliever used yesterday                 | −0.2 points (−0.6, +0.1)    | +0.002 (−0.016, +0.018)    |
| One extra pitch seen, over the rest of the series | −0.01 points (−0.02, 0.00)  | −0.0003 (−0.0009, +0.0003) |

- **The adversary's rebuild.** −0.02 points (−0.18, +0.15). With no fixed effects and quality taken from outside the series: +0.05 (−0.08, +0.19). So the null is not an over-control artefact.
- **Cleaner sources of variation agree:** early exits by starters who were not shelled, and extra-inning games.
- **Games 3 and later, and games after close ones:** the same.
- **Power.** The design could detect 0.2 points of win probability per 10 pitches. That equals 0.1 wins a season for a lineup seeing 0.1 more pitches per PA, or 0.2 to 0.3 runs for the most patient hitter.
- **The next opponent of a drained bullpen** does not benefit either: +0.01 points per 10 pitches (−0.12, +0.13).
- **Why nothing.** The manager leaves the next starter in for 0.11 to 0.12 more batters per 10 bullpen pitches, and the bullpen throws 5 fewer pitches. Runs off the bullpen fall 0.012. Runs off the starter rise 0.004 to 0.009. It is a wash.
- **One lead.** Runs in innings 7+ rise 0.011 to 0.013 per earlier relief appearance, held out, with a clean innings 1-6 placebo. Total runs and wins do not follow.

**Reconciliation with the pitch-drain result**

- It is the same number seen another way.
    - In-series: −0.0005 runs per bullpen pitch (−0.0012, +0.0004).
    - The lab's earlier figure: +0.0008 (−0.0005, +0.0019).
- The hitter-side cost is real and growing: one extra pitch costs a starter 0.18 batters faced now, up from 0.13. That is a steady 25-year trend, not the pitch clock.
- Its run value stays under half a run a season for any hitter.

**Is the surprise justified?** Half.

- Patient lineups do win more. Prior-season patience is worth +0.06 runs a game per 0.1 pitches per PA in 1998-2014, and nothing measurable since.
- Those runs are walks, deeper counts and better contact. They are already credited to those hitters.
- The pitches themselves, as wear on the other side, buy nothing measurable later.

**Credit rule if it were real.** Each bullpen pitch a hitter caused would earn a share of the runs his team later scored off that tired bullpen, taken out of the teammates who drove them in. The defence's debit stays with the defence. The measured transfer is zero, so nothing moves.

**Fan stat:** bullpen arms forced per series. 2025: Boston 7.96, Colorado 6.83. It is a readable count and mostly a scoring stat. It must not be sold as a cause of winning.

## 14. Does it hold in today's game?

Source: `agents/era-check`, with corrections from `agents/adv-era`.

| Finding                                    | Rule change                       | Today                                                                               | Verdict                                        |
| ------------------------------------------ | --------------------------------- | ----------------------------------------------------------------------------------- | ---------------------------------------------- |
| 8-hole intentional-walk gift               | universal DH 2022                 | gone; was 0.83 runs a season per affected hitter, largest 2.44                      | historical only                                |
| Intentional walks ahead of the weakest bat | none in kind                      | +0.3 to +0.5 per 100 PA per −1 SD of the on-deck hitter; per-hitter SD 0.04 runs    | holds, small                                   |
| On-deck hitter quality as unearned credit  | pitchers batting                  | beyond the next hitter's own PA: +0.0007 runs per SD (−0.0014, +0.0028)             | not a misbooking in any era                    |
| Intentional-walk volume                    | automatic walk 2017; DH           | 0.11 per team-game (was 0.25); about 4 runs per team-season                         | weaker                                         |
| The PCA effect                             | bigger bases, pickoff limits 2023 | +0.39 gifts per 100 per ft/s (0.30, 0.48); was +0.34                                | holds                                          |
| Steal exposure and value                   | 2023 rules                        | attempts per ft/s up 40%; net +0.040 runs per attempt (was +0.023); break-even 0.74 | steals pay more; deterrence still worth little |
| Pickoffs                                   | pickoff limits                    | clean pickoffs up, 0.27 → 0.39 per 100 chances                                      | credit rule holds                              |
| Double plays avoided by fast batters       | shift limits 2023                 | −4.71 per 100 grounders per ft/s; was −4.25                                         | holds                                          |
| Forced errors                              | shift limits                      | same slope, fewer errors                                                            | holds; about 0.3 runs at the top               |
| Second look at a starter                   | balanced schedule 2023            | repeat starts 37% → 24%                                                             | weaker                                         |
| Position players pitching                  | 2023 limits                       | 712 batters faced in 2025, 100 hitter runs                                          | holds                                          |
| Pitch drain's batters-faced cost           | none (long trend)                 | −0.18 per pitch                                                                     | stronger, still immaterial                     |
| One-batter relievers                       | three-batter minimum 2020         | share of relief outings under 3 batters 0.07 to 0.08; was 0.13 to 0.17              | historical                                     |
| Strikeout price                            | shift limits, clock, bases        | 0.0191, unchanged                                                                   | holds                                          |
| Framing and umpire zone                    | ABS challenges 2026               | section 12                                                                          | changed in 2026                                |
| Wins per run                               | extra-inning runner 2020          | −0.016 of the drift                                                                 | partly rule-made                               |

**Not re-checked by era:** fielder credit against difficulty after the shift limits (the most important gap), runner share, XBC+, runner as magnet.

## 15. New stats a fan site could show

None is added to WAR on top. Where one moves credit, it moves between players.

| Stat                                                                                | What it says                                                                           | How solid                                                                  |
| ----------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| Extra bases created (XBC+)                                                          | Bases a runner takes beyond the average runner in the same spot, by base and open base | year to year r 0.58; regulars −11 to +13 runs                              |
| Pressure (the PCA effect)                                                           | Wild pitches, passed balls, balks and errors given up with him on base                 | real at league level; 60% is steal exposure; too noisy per player          |
| Runs from the eye, runs from the bat                                                | Every pitch priced: location, swing decision, contact, the call, the ball in play      | eye runs r 0.82 year to year                                               |
| Count battle and last pitch                                                         | A plate appearance split into reaching the count and finishing it                      | battle repeats 0.73, travels 0.76                                          |
| Catcher framing, pitcher and umpire removed                                         | Called strikes above expected, in runs                                                 | SD 5 to 7 runs through 2025; about 0.6 of that in 2026                     |
| Challenge runs; calls fixed and wasted above average; left on the table; umpire tax | ABS challenges                                                                         | reliability 0.3 to 0.7; one season                                         |
| Umpire fingerprint card                                                             | Each plate umpire's zone                                                               | reliability 0.78 over a season                                             |
| Strikeout tax; productive-out runs; out quality                                     | What his outs cost or earned by situation                                              | describe a season; double plays and strikeout count are traits             |
| Two-strike contact                                                                  | Contact rate with two strikes against earlier counts                                   | +0.012 runs per two-strike PA per SD; held out 2025; not itself re-checked |
| Pitches Drained; bullpen saved; bullpen arms forced per series                      | Pitch-count descriptions                                                               | reliable (0.82, 0.42); not value                                           |
| Record ladder                                                                       | Actual wins → Pythagorean → BaseRuns → neutral                                         | steps 4.0, 3.3, 1.3 wins; the first is luck                                |
| Single-game credit ledger; pivotal and regret plays                                 | Who won tonight, in win probability                                                    | exact in 2,425 of 2,430 games; not WAR                                     |
| Manager habit rates                                                                 | How often he walks, pinch-hits, substitutes, runs                                      | four travel with him                                                       |
| Bullpen leverage alignment                                                          | Best relievers in the biggest spots                                                    | reliability 0.81; +0.4 wins on average                                     |
| Honest streak meter                                                                 | A streak against a coin                                                                | streaks match the coin                                                     |
| Intentional-walk gift                                                               | Runs handed over because of who bats behind him                                        | up to about 5 a season                                                     |
| What changed for him; early signal                                                  | Velocity, pitch mix, pulled-air rate, bat speed against last year                      | section 9                                                                  |
| Home-field fingerprint                                                              | A club's home edge beyond the league's                                                 | true SD 0.95 wins per 81 home games                                        |

## 16. What was refuted, and why

| Idea                                                                                                 | Why it failed                                                    |
| ---------------------------------------------------------------------------------------------------- | ---------------------------------------------------------------- |
| Clutch and timing as player value                                                                    | does not repeat (r about 0)                                      |
| Pitch drain and bullpen drain as value, within or across games, in a series or for the next opponent | near zero in five designs by four agents; managers offset it     |
| Wasted runs in blowouts as a team trait                                                              | explains the same season, repeats at 0.02                        |
| Component and directional park factors                                                               | +2 to +4 per mille over one good run factor                      |
| Opponent-by-opponent schedule                                                                        | the gain was a same-game leak                                    |
| Rest, travel, weather as contexts                                                                    | nothing once home field is controlled                            |
| Unpredictable pitchers; tunnelling                                                                   | traits repeat but predict results at 0.02 and 0.06               |
| Hole maker; double-play breaker; throwing over deters                                                | no effect under controls                                         |
| Run table blind to the on-deck hitter                                                                | the gap is already charged on the weak hitter's own PA           |
| Lineup protection; pitched-around walks                                                              | zone rate and unintentional walks do not move                    |
| Game shape as a player's value                                                                       | 0.06 to 0.14 wins, does not repeat                               |
| Team win curve as value                                                                              | equals a credit-free run-distribution estimate; game-timing luck |
| Event exchange rates                                                                                 | homer 10.9, walk 11.1 runs per win                               |
| Workload-based positional credit                                                                     | follows the team, not the player                                 |
| Ridge "who played" estimator; Shapley batter-pitcher split                                           | reliability 0.01 to 0.04; interaction 0.005 to 0.010 runs per PA |
| "A team is five teams"                                                                               | changes the drift by 0.004                                       |
| Manager WAR; coaching effect on breakouts                                                            | do not follow the person (weak power for managers)               |
| "A strikeout is just another out"; "productive outs are why"                                         | false by 0.019 runs; the reason is errors                        |
| K-heavy offences beat their credit; lineup style mixing                                              | only against a target that treats outs alike; nulls              |
| A lost challenge costs 0.2 runs; challenge accuracy is the batter's eye                              | about 0.04; r 0.03 with chase rate                               |
| Eye runs forecast better than total batting                                                          | R² 0.07 either way                                               |
| Teammates' bases while he is on belong to the runner                                                 | year to year about 0; his own bases are his                      |

## 17. Replication

- **The prior study** was rebuilt from its report alone, from raw Retrosheet. Its ordering replicated. Its sizes did not: −0.11 and −0.34 against the reported −0.21 and −0.19.
- **Every headline agent was checked** by a different agent with independently written code: 25 adversarial checks in all.
    - Team grades reproduced to the digit.
    - The per-stint rule held in 840 of 840 team-seasons.
    - The strikeout price, the ABS counts and the series correlations each matched to the third decimal.
- **What the adversaries overturned or corrected:**
    - the 0.45 runner share;
    - "64% of the pot is fielder play";
    - "FanGraphs-design credit travels better";
    - bullpen deployment at 8 to 10%;
    - the strength of the manager null;
    - the team win curve as value;
    - the round-3 "nulls" that were really bounds;
    - the 0.029 challenge cost and "accuracy is not a skill" for catchers;
    - the ABS refund identity;
    - the era check's steal and pickoff numbers;
    - "hitters never strike out less when it matters".
- **Breakout sources:** 14 of 14 sampled resolved and carried their quotes.

## 18. Caveats

1. **Target choice matters.** Our lead on expected wins is partly shared arithmetic. Read all three targets together.
2. **Calibration after 2015 is not fixed.** The honest fix (a results-free season shape factor) was designed after the drift was seen and needs a new season to confirm.
3. **Statcast-rule steps cover 2023-2025 only.** Some validations are true by construction.
4. **The wild-pitch and steal splits are ranges, not answers.**
5. **Roster and follows-the-player tests assume a player is the same before and after a move.** They reward stable components and are supporting evidence only.
6. **The defensive mirror is bookkeeping first.** Its assignment to named fielders is supported for outfield arms and weak for the rest.
7. **FanGraphs numbers are second-hand.** The site blocks automated readers and was not approached. Its current method differs from the replica.
8. **ABS findings rest on one season,** and a learning season. The per-challenge rows come from an undocumented Savant endpoint. The durable source is the game feed.
9. **The two-strike contact finding is observational and has not had its own adversarial check.**
10. **2026 story numbers are approximations.**
11. **Many ideas were screened.** Only results that held on held-out seasons are called supported.
12. **Repo hygiene.** No per-player or per-team values of the sites' WAR are published, and no third-party data is committed.
13. **`REPORT.md` is not on disk.** The harness refused the write; this text is the report.

## 19. Considered and rejected: the half-season test

The prior headline built WAR on half of each season and asked how well it predicted the team's other half. The owner rejected it: "I can't think of any good reason to use half a season so you would have to really convince me". The lab could not make the case:

- It assumes a player plays as well and as often in both halves. Half-to-half correlation of a player's rate is 0.3. Arrieta 2015 alone is a 2.3-win miss.
- About 89% of its error is rates not carrying over.
- Only about 0.05 wins of the prior 0.2-win margin was attribution.
- It rewards what repeats, which is prediction. WAR is reflective and "is always graded against the games it was built from".

A sharper version (`agents/test-blocked`) was stopped when the ruling came and stays unfinished on purpose. Split-half reliability is still used, but only to ask whether a descriptive stat measures something real.
