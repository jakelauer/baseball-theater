# Beyond WAR 2: a per-game credit ledger, the pivotal play, and manager decisions graded ex ante

Ideas I2, I3, I4, I5, I18, P8. All code is in this folder (`ledger.py`, `ledger_report.py`, `ledger_games.py`, `ledger_board.py`, `ledger_mover.py`, `explainer.py`, `priors.py`, `decisions.py`, `decision_report.py`, `p8_collect.py`, `p8_report.py`, `bullpen.py`, `bullpen_report.py`); small result tables are in `out/`. Everything is built from Retrosheet and the prior study's `events` table only.

## Summary (max 250 words)

- **I2 game ledger: supported.** Every win-probability change is split among batter, runners, pitcher, fielders and catcher with the season-WAR structure. In 2,425 of 2,430 games of 2025 the winners sum to exactly +0.5 and the losers to -0.5 (error under 1e-15). The other 5 are rain-shortened games where the win model never reaches 0 or 1; they need a visible "game ended early" row. Same result in 5 more seasons.
- **I3 pivotal play: supported at play level; pitch level not built.** Median game's biggest single swing is 0.19 wins (p90 0.38, p99 0.67). Home runs are 48% of pivotal plays. Regret ("an average outcome flips or ties the game") is rare and clear-cut.
- **I4 manager decisions: partly supported.** Per-decision grades are reliable (split-half r 0.6 to 0.97) but mostly measure the roster. Opportunity *rates* are the manager-like trait (split-half 0.66 to 0.90, year-to-year 0.50 to 0.70). Intentional walks cost about 0.18 runs each; steals are slightly positive; bunts roughly break even.
- **P8 leave-in: refuted as worded, supported in spirit.** A starter's early-start rate does not predict his late-start rate better than his whole-start rate. But a pitcher's chance of going a 3rd time through the order follows the new team when he moves (slope 0.49 on the new team, 0.39 on his own history): a real manager habit.
- **I5 bullpen alignment: supported as a descriptive stat, weak as a win explainer.** Reliable (split-half 0.81), 92% of team-seasons above the median shuffle, worth +0.4 wins on average. Link to the actual-minus-expected gap is r 0.10 to 0.14.
- The ledger is context-ful and is not WAR.

## Verdict table

| idea | status | evidence |
|---|---|---|
| I2 single-game ledger | supported | Identity holds in 2,425/2,430 games (2025); 5 shortened games settle by an explicit row; checked 1999, 2008, 2015, 2019, 2023, 2025 |
| I2 falsification vs season credit | supported | 2025 hitters (n=277, 300+ PA): ledger offence vs the prior study's context-neutral bat+run runs r=0.80; pitchers (n=187) vs its context pitching r=0.92 |
| I3 pivotal play (event level) | supported | Median biggest swing 0.19; 25% of pivots are in the last two innings |
| I3 pivotal pitch (count level) | inconclusive | Not built: no count-state win model; Savant `delta_run_exp` would give it |
| I3 regret play | supported (definition-dependent) | 986 of 2,430 games have a play where an average outcome would have tied or flipped the game, under a loose 0.5-run rule; top 10 in `out/regret_top10_2025.csv` |
| I4 bunts | inconclusive | Mean grade -0.013 runs per bunt (2015-25); rate reliable (0.68), grade mostly roster |
| I4 intentional walks | supported as costly | -0.18 runs per IBB, about -100 to -130 runs a season league-wide |
| I4 steal attempts | supported as slightly positive | +0.018 runs per attempt league-wide; rate split-half 0.85 |
| I4 pinch hitters | supported | For weak hitters (mostly pitchers) +0.11 runs; for regulars about 0 |
| I4 leave-in past 3rd time | supported | -0.013 runs per PA, about -300 runs a season league-wide |
| I4 "manager trait" | partly | Rates persist year to year (0.50 to 0.70); manager ids not in the data, so team stands in |
| P8 early rate predicts late rate | refuted | Skill vs league mean: early 6.0% [3.9, 8.1], whole-start 6.3% [3.7, 8.8]; early not better |
| P8 manager bucket exists | supported | Mover test: new team's habit slope 0.49 [0.43, 0.56] vs own history 0.39 [0.34, 0.44] |
| I5 bullpen alignment | supported (descriptive) | Split-half r 0.81 [0.77, 0.85]; year-to-year 0.21 |
| I5 alignment explains the gap | inconclusive | r 0.10 [0.02, 0.17] with BaseRuns gap, 0.14 [0.07, 0.21] with PythagenPat gap, n=780 |
| I18 clip explainer text | supported | Text for 3 pivotal plays built from the play-level ledger (`out/explainer_examples.md`) |

## Details

**Variants tried.** The ledger has one split rule (fielders' share of the pot fixed at the WAR default 0.5; one fitted constant k). Each decision type has one definition. The bullpen stat has one definition. No variant was tuned on test seasons. About 45 correlations and intervals are reported (a few "significant-looking" ones at the margins should be read with that count in mind). League tables fit on 1999-2014 (1998 has no prior season); reliability reported on 2015-2025 excluding 2020, with 1999-2014 beside it. Intervals are 95% bootstraps over team-seasons (or pitcher pairs). 2020 is excluded.

### 1. Single-game credit ledger (I2)

Definition (`ledger.py`). `dwe` is the batting team's win-probability change on each event. In run terms the season WAR gives the batter the expected value of his event in that base-out state, gives runners the rest (or the batter if the bases were empty), gives the pitcher the expected value of the batted-ball type, shares the leftover "pot" between fielders and pitcher, splits steals half pitcher half catcher, and gives passed balls to the catcher [read: poc/war/credit.py]. I use the same shares in win units: expected values are multiplied by k times the leverage index (k = 0.054 wins per run per unit of leverage, one number fitted by least squares through the origin on plays that moved run expectancy), and the remainder of `dwe` is handed to the runners (or batter). So each play's split sums to `dwe` for the offence and `-dwe` for the defence by construction, not by fitting. The win model starts every game at 50/50.

Conservation (`out/ledger_conservation.csv`): winner +0.5 and loser -0.5 exactly in all games that finish; early-ended games per season: 11 (1999), 3 (2008), 7 (2015), 13 (2019), 4 (2023), 5 (2025). Max error in finished games 7e-16. For the early-ended games the true result is not reached, so the last state's win probability is the end of the story; a row "game ended early (X)" is needed on the page.

Who loses what the player gains: every credit to an offence player is matched by an equal debit to the defence on the same play; inside a team, the batter/runner split is a move (batter gets the expected part, runners the residual). Nothing is added on top.

Three games (`out/games_demo.md`) were picked by rule, not by memory of famous games: largest comeback (ATL-ARI 2025-06-05, ARI won after its win chance fell to 0.08%; E. Suarez's ninth-inning double +0.556 ledger wins), longest game (NYN-LAN 2025-05-23, 10th-inning play swung -0.38), and the largest single swing (SFN-ATL 2025-06-07, bottom-9 home run, +0.90). Team sums come out +0.500 / -0.500 in each.

**Sanity check (2025).** Season sums vs context-neutral numbers from the prior study (our own, not rWAR/fWAR): hitters r = 0.80 (n=277); pitchers r = 0.92 (n=187). Leaderboard of our centred ledger (`out/leaderboard_ledger_2025.csv`, regulars with 800+ rows): top Perdomo +6.9, Ohtani +5.9, Judge +5.9, Witt +5.7, Tatis +5.7; bottom Thomas -3.7, Garcia -3.3, Beck -3.2, Irvin -3.1, Walker -3.1. The unit is "wins above a coin-flip game credited to this player", context-ful (a late home run counts more), so it is a story stat, not value.

**Three honest warnings found by checking.**
1. The win model has no home-field edge, so visiting offences lose about 0.04 wins per game on average (-110 wins league-wide in 2025 vs -6 for home) and the raw leaderboard is tilted. The "centred" board removes the league mean by role and home/away; the raw ledger does not, and a game page should not show this effect.
2. The runner share is large. On the 9th-inning walk-off home run SFN-ATL the on-base runner is credited +51 points and the batter +39 (`out/explainer_examples.md`). That is what the season-WAR rule does (runners get everything beyond the batter's expectation). It is a convention, not a measurement; the owner may not want it on a game page.
3. Per-role league totals are not zero (before centring), so role comparisons on raw ledgers mislead.

**Player-level test for the credit shares** (`out/ledger_mover_test.csv`, 2021-2025 consecutive-season pairs; per-opportunity centred credit; assumes the player performs similarly in both seasons, so it favours stable components):

| role | movers r [95%] (n) | stayers r [95%] (n) |
|---|---|---|
| batter | 0.24 [0.09, 0.37] (221) | 0.30 [0.22, 0.37] (698) |
| runner | 0.11 [-0.01, 0.25] (330) | 0.20 [0.14, 0.26] (967) |
| pitcher | 0.22 [0.06, 0.39] (202) | 0.34 [0.24, 0.44] (527) |
| fielder | 0.67 [0.60, 0.74] (218) | 0.65 [0.61, 0.70] (676) |

Reading: the fielder share travels with the player as well as it persists for stayers (position, not just skill, probably drives the 0.67). Batter and pitcher credit travel somewhat less than for stayers (consistent with teammates and park mattering in a context-ful ledger). The runner credit is weakest (0.11, interval touches 0), which supports the warning above that runner credit is the shakiest piece. Catchers: too few movers (24).

### 2. Pivotal play and regret (I3)

Event-level pivot = the event with the largest |win-probability change| in the game (`ledger_games.py`). Quantiles of the game's largest single swing, 2025 (2,430 games): p10 0.113, p25 0.145, median 0.191, p75 0.272, p90 0.379, p99 0.667. Pivotal-event types: home run 47.6%, double 18.0%, single 17.4%, out 9.2%, triple 2.8%, strikeout 1.9%. 24.9% of pivots fall in the last two innings. 134 games had a winner whose win chance dipped below 10% (58 below 5%).

Regret definition: replace the play's runs by the average runs of a plate appearance from the same base-out state; the play is "flip-capable" if what it added beyond that average is at least the final margin minus 0.5 runs (a tie after the swap counts as a half flip). 986 of 2,430 games have at least one such play; this is loose for one-run games (a 2-run homer in a 1-run win qualifies). Ranked by how much the play moved the winner's win chance (`out/regret_top10_2025.csv`), the top is the SFN-ATL walk-off home run (0.90). A stricter version (excess must equal the margin, so the average outcome gives a loss, not a tie) was not run.

Not built: the pivotal *pitch*. Retrosheet has the pitch sequence string but no count-state win model, and I did not build one. Sum-over-pitches identity (I3's test) is untested.

### 3. Manager (team) decisions graded ex ante (I4)

Grade = expected value of what was done minus the default alternative, in runs from the deciding team's view, using only prior-season player quality (shrunk, `priors.py`) and league tables fit on 1999-2014 (`decisions.py`). The decision's own result is never used.
- **Bunt** (a bunt put in play, flagged by Retrosheet's bunt flag): league mean run change of a bunt in that base-out state (separately for pitchers batting) minus the state's average plate appearance shifted by this batter's prior quality.
- **Intentional walk**: the alternative (average PA in that state, shifted for batter and pitcher) minus the walk's mean value.
- **Steal attempt**: runner's shrunk prior success rate (30-attempt prior) times the mean run change of a success in that state and base, plus the failure share times the mean run change of a caught stealing; the alternative is 0.
- **Pinch hitter**: his prior quality minus that of the man he replaced in that lineup slot, both with a platoon adjustment from league data (same hand -0.018 runs per PA).
- **Starter left in for the 3rd+ time through**: reliever baseline (league mean for relievers, batter quality removed: -0.011 runs per PA) minus the starter's expected value (his prior quality plus the league times-through-order effect: tto1 -0.007, tto2 +0.003, tto3 +0.008 runs per PA). A level correction of about 0.0005 runs per PA was applied after discovering the first run centred on an unweighted mean (`decision_report.py`).

Sizes, 2015-2025 excluding 2020 (`out/decisions_reliability.csv`, mean over seasons of the league-wide total in runs):

| decision | decisions | mean per decision (runs) | league-season total (runs) | team-season SD of total (runs) |
|---|---|---|---|---|
| bunt | 16,023 | -0.013 | -20 | 1.4 |
| intentional walk | 7,243 | -0.176 | -127 | 2.1 |
| steal attempt | 32,052 | +0.018 | +58 | 1.6 |
| pinch hit, weak replaced | 20,919 | +0.108 | +226 | 9.8 |
| pinch hit, regular replaced | 14,315 | +0.001 | +2 | 0.3 |
| starter left in 3rd+ time | 248,304 PAs | -0.013 per PA | -315 | 6.8 |

Win values: divide runs by 10. A team's leave-in cost is about -10 runs (one win) a year; intentional walks cost a team about 0.4 wins. These are expected costs on average players, not what happened.

**Reliability** (test seasons; split-half = odd vs even games; year-to-year = same team):
- *Mean grade*: bunt 0.57 [0.49, 0.64] / 0.61; IBB 0.17 [0.01, 0.32] / 0.26; steal 0.67 [0.60, 0.73] / 0.20; pinch hit regulars 0.57 [0.48, 0.65] / 0.24; leave-in 0.96 [0.95, 0.97] / 0.47; pinch hit weak 0.97 / 0.73. These are high mostly because the grade contains the roster (who the starter is, who bats), not the manager's choice.
- *Rates per opportunity* (`out/rates_reliability.csv`, the manager-like part): bunts per bunt chance 0.68 [0.62, 0.74] split-half, 0.50 year-to-year; steal attempts per chance 0.85 [0.82, 0.88], 0.52; IBB per chance 0.66 [0.59, 0.71], 0.69; share of a starter's PAs that are 3rd+ time through 0.90 [0.88, 0.92], 0.70. In 1999-2014 the same rates were 0.62 to 0.81 split-half.

**Cannot test**: manager identity. The Retrosheet files here carry no manager ids, so "did the cost persist when a manager changed teams" is not tested; team-season stands in and mixes manager, general manager, roster and park. Bunt-attempt strikeouts and bunt fouls are not in the bunt flag, so the bunt grade excludes failed attempts that ended in a strikeout.

**Fan site.** Team card: one row per decision type with count, runs vs league-average judgement, and the three worst decisions (`out/worst_decisions_2025.csv`: the three worst are all intentional walks, 0.54 to 0.57 runs each, then steals at -0.14 to -0.15 and bunts at -0.13 to -0.14). 2025 team totals ranged from -21.7 runs (COL) to +1.6 (SEA), almost all of it from leave-in (`out/decisions_team_2025_runs.csv`).

### 4. P8: leave-in transfer

Proposed move: per leave-in PA, the grade above moves from the pitcher to a manager bucket (pitcher gets +cost on bad calls, loses the same on good ones); conservation: the bucket is exactly what the pitcher gives up, team total unchanged. Realised results stay with the pitcher. Size: about 0.013 runs per PA, 300 runs league-wide a season.

Player-level test (`out/p8_pitcher_holdout.csv`; 1,412 starter-seasons 2015-2025, fit on 2,531 from 1999-2014; predict his even-game 3rd+ time rate from odd-game data; adjusted for batter quality; weighted by his late PAs):
- League mean only: 0 skill (baseline).
- His early rate (1st-2nd time): 6.0% [3.9, 8.1] better than baseline.
- His whole-start rate: 6.3% [3.7, 8.8].
- His own late rate: 2.6% [0.5, 4.6] (noisier).
The spec said early rate should beat whole-start rate; it does not. Stated assumption: carrying a rate between odd and even games assumes he pitches equally well in both, so this rewards stable components; the test is a reliability check, never evidence of attribution.

Mover test (`out/p8_mover_leave_in.csv`; 1,088 pitcher pairs that changed team vs 2,693 who stayed; weighted regression of next season's 3rd+ time share on his own old share and on the new team's other starters' share): movers: own history 0.39 [0.34, 0.44], new team 0.49 [0.43, 0.56]; stayers: own 0.52, team 0.36. So the habit goes with the team (manager, pitching coach, bullpen) at least as much as with the pitcher, which supports putting it in a bucket outside the pitcher. It cannot split manager from organisation.

### 5. Bullpen leverage alignment (I5)

Definition (`bullpen.py`): per reliever appearance, leverage index at entry and batters faced; quality = his prior-season run value allowed per PA (shrunk to the league reliever mean; lower is better). Alignment in runs = sum of (leverage - 1) x batters faced x (team bullpen average quality - his quality). Counterfactual: shuffle the quality labels among the team-season's appearances 1,000 times (seed fixed); the 0-1 score is the percentile of the actual among shuffles; win value = (actual - shuffle mean) / 10.

Results (`out/bullpen_*.csv`; 810 team-seasons 1999-2025): median +0.39 wins (p5 -0.07, p95 +1.10), 76.5% of team-seasons above the 95th shuffle percentile, 8.3% below the median. Season mean 0.35 to 0.57 (2020: 0.16). Split-half (odd vs even games, leverage-quality covariance per batter faced) r = 0.81 [0.77, 0.85], Spearman-Brown 0.89; year-to-year 0.21 [0.08, 0.33] (managers change usage and relievers change teams). 2025 board: best CLE +1.47, DET +0.87, ATL +0.86, PHI +0.86, SDN +0.73; worst CIN -0.19, CHA -0.14, COL +0.10, CHN +0.12.

Link to the same-season gap (actual wins minus neutral expected wins; full seasons, same games, n=780): vs BaseRuns gap r = 0.10 [0.02, 0.17]; vs PythagenPat gap r = 0.14 [0.07, 0.21]; 1.4 to 1.6 wins of gap per alignment-win. With bullpen quality and innings as controls: slope 1.4 [0.3, 2.4] (BaseRuns), 1.9 [1.0, 2.9] (PythagenPat). The slope above 1 is more likely attenuation and confounding (good bullpens, close-game luck) than a true multiplier.

**Fan site.** Team page: dots by quality and leverage with the shuffle band; one number "alignment +0.7 wins, better than 100% of shuffles".

### 6. I18: why-this-play text

The play-level ledger gives a sentence ready to show with a clip (`out/explainer_examples.md`), e.g. "Top 9: Suarez vs Iglesias, double. ARI win chance +68.0 points. Credit: Suarez (bat) +48.8; Vargas and Marte (runners) +9.6 each; White (fielding) -24.5; Iglesias (pitching) -43.5." The text is mechanical; its worth depends on shares the owner accepts (warning 2).

## Threats

- **Win model calibration.** Everything in the ledger and pivotal play inherits the prior study's win-expectancy table, including its lack of a home-field edge and rare-state noise. Early-ended games leave 0.2 wins unassigned in the worst case, shown as a separate row.
- **Convention, not measurement.** The batter/runner/fielder shares are the prior study's rules, copied unchanged; the ledger shows what they imply, it does not validate them. The runner share (warning 2) and fixed fielder share 0.5 are the most arguable. No variant of the shares was tried.
- **Player-level test limits.** The mover test needs the player to perform alike across seasons and rewards stable components; samples are small for runners and catchers.
- **Ex-ante grades are modelled.** Alternatives (what a bunt would otherwise have been worth) are league tables plus shrunk prior quality; coaches' reasons (pitch limit, bullpen availability, matchups, platoon beyond one coefficient, defence in the lineup) are not seen. Steal attempts may be a runner's or coach's choice; leave-in is shaped by the front office.
- **Level error.** The leave-in level depends on the reliever baseline (-0.011 per PA) and the times-through-order centring; an error of 0.003 per PA would move the league total by about 70 runs, but would not change rankings.
- **Roster contamination.** Mean grades are mostly roster; the rate versions are cleaner but still carry roster (a bunt-heavy team may simply have weak hitters).
- **No manager ids**, so "manager trait" is a team trait.
- **Bullpen quality** uses only prior-season rates, so new relievers get the league mean and the alignment is biased toward zero for them; closer-role conventions give high leverage to a fixed arm regardless of skill, so part of the stat is role design, not manager skill.
- **Coding risk.** One positional join of Retrosheet raw rows to the events table (checked: regular-season row counts and batter ids match in every game of 2025; asserted in every year loaded). Pivotal and regret numbers come from one season.

## Next

1. Put manager ids into the data (Retrosheet game logs or MLB game files) and rerun the three persistence tests with manager changes; that decides "manager trait" vs team habit.
2. Build the pitch-level pivot with Savant `delta_run_exp`, and check the sum-of-pitches identity.
3. Ask the owner whether the runner share on the ledger is the intended convention before a game-page widget uses it; test an alternative (runner gets only what the on-base play adds beyond the batter's average effect) with the same mover test.
4. Add a home-field term to the win model, or a "home field" row to the ledger, so the page does not show the 0.04-win visitor drift.
5. Add the bunt-failure and strikeout-on-bunt cases (from the raw pitch string) to grade whole bunt attempts.
