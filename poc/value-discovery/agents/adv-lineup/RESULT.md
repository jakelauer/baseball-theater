# Adversarial check of: lineup-card, record-ladder

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

I rebuilt both agents' headline numbers with my own code: my own fold hash, baselines, starter extraction and BaseRuns.

**lineup-card.** The mechanics hold up. The offence slope reproduces (mine 1.26, theirs 1.39), the shuffled placebo sits at zero (mine 0.05), and the "team-season-fold" fix is principled: the artefact it removes is already visible in the training seasons (−0.38). What does not hold is how the results are read:
- **About 63% of the referee's fit is playing time, not credit.** A predictor that only knows how much each starter played, and nothing about what he did, explains 0.141% of the variance; the full system explains 0.224%.
- **A slope near 1 at the tuned ballast is close to automatic.** So each "credit X is his own" verdict is really "X repeats within a season". The pitcher's ball-in-play residual has split-half r 0.03, and that alone predicts a slope of 0.08 (they found 0.06, I found 0.03). Under the owner's objection, the test cannot tell "not his" apart from "his but noisy".
- **"Baserunning belongs to the runner (1.10 vs 0.42)" is overturned.** Their two predictors share the same non-PA running runs. Splitting out only the disputed piece gives runner 0.98 (0.29, 1.69) and batter 0.75 (0.18, 1.30).
- **The edges over RE24, and the cost of dropping baserunning, shrink by about half and lose significance** when the target is real runs instead of our own formula.

**record-ladder.** The step sizes and reliabilities are confirmed to within ±0.03. The "exact identity" is a telescoping sum, so it is no evidence. The repeating "defence-side luck" is partly skill: errors, steals and wild pitches, which basic BaseRuns ignores, explain 22% of it. The rest keeps repeating (year-to-year 0.21) and should be called "unexplained", not "luck".

## Verdict table

(idea id | status | one-line evidence). The status is my grade of the target agent's claim.

| Idea | Status | One-line evidence |
| --- | --- | --- |
| LC-1 Referee valid: real systems slope ≈ 1, placebo ≈ 0 | **weakened** | Slope reproduces: offence 1.26 (1.02, 1.50) vs their 1.39 (1.16, 1.62). Placebo mean +0.05 (range −0.22 to +0.27) vs their 0.00. But a no-credit, playing-time-only predictor earns 63% of the fit, and the slope runs from 0.70 to 4.99 depending on ballast |
| LC-2 "Two fixes essential" are principled, not forking paths | **confirmed** | Team-season-only effects give −0.38 (−0.55, −0.19) on training seasons alone, against +1.26 with fold effects. The fix could have been chosen without seeing the test seasons. Actual-PA exposure is an outcome of the game, so excluding it is principled (not re-run) |
| LC-3 Ours beats RE24 within team (offence part) | **weakened** | Fit difference on our own target −0.028 (−0.056, −0.003); on the RE24 target −0.017 (−0.043, +0.007); on real runs −0.014 (−0.041, +0.012). Their combined offence + defence number was only scored for slopes on the other targets |
| LC-4 Dropping baserunning costs fit | **weakened** | −0.014 (−0.026, −0.003) on our target vs their −0.018. On real runs −0.005 (−0.016, +0.006) |
| LC-5 Baserunning belongs to the runner (1.10 vs 0.42) | **overturned** | Their batter predictor contains the same non-PA running runs as the runner predictor. Disputed piece alone: runner 0.98 (0.29, 1.69), batter 0.75 (0.18, 1.30), with heavy overlap at every common ballast tried (400/800/1600 PA). Moving it to the batter: fit −0.010 (−0.026, +0.005) on our target and +0.001 on real runs |
| LC-6 Starter's own ball-in-play residual is not his (slope 0.06) | **number confirmed, reading overturned** | Mine 0.03 (−0.21, 0.24) at 800 BF. Split-half r of the residual is 0.03 (−0.01, 0.07), which by itself predicts a slope of 0.08. That is pure stability. Play-level physics shows part of the residual is his contact quality [read: agents/play-validate-bip/RESULT.md] |
| LC-7 Fielders' plays-made / runner credit "carry 1 for 1 after regression" | **weakened (reinterpreted)** | Ballast is tuned for fit, so a slope near 1 follows for any component with positive reliability (my K/BB/HR check: predicted 0.82 at 400 BF, observed 0.97). The "share confirmed" table is a reliability table, not an attribution table |
| LC-8 Fill-ins do worse than their shrunk rates (regulars 0.49, others 1.54) | **overturned as stated** | Reproduced with their low-playing-time prior (0.44 / 1.39). With prior = league average both are 1.02 (0.56, 1.51) and 1.01 (0.58, 1.42): the split comes from the prior's level |
| LC-9 Who-starts endogeneity is small | **confirmed (on what I could test)** | Cells × opposing starter's hand: 1.20 (0.94, 1.45). vs LHP only 1.03 (0.49, 1.55); vs RHP only 1.25 (0.95, 1.53). Injuries and hot-hand choices cannot be tested |
| LC-10 Ours vs FanGraphs-design tie; φ invisible; defence-side rankings | could not check | Defence referee not re-run. The same target-sharing worry as LC-3 applies to the "beats RE24 / B-R replica on run prevention" rows |
| LC-11 Ridge estimator is a null for hitters and fielders | could not check | Not re-run. A null is consistent with my finding that within-team credit signal is small next to playing time |
| LC-12 Movers vs stayers: credit portable | could not check | Not re-run. Stability assumption is stated by them. Selection of movers on prior-season luck is not addressed |
| RL-1 Ladder is an exact identity | **confirmed but vacuous** | Max error 0.0. Steps telescope (P0−P1 + P1−P2o + P2o−P2 + P2−N = P0−N) for any numbers. Rungs agree with the prior study's to within 0.74 wins (theirs 0.7) |
| RL-2 Step sizes (SD/162: L1 4.03, L2o 2.24, L2d 2.42, L2 3.34, L3 1.29, total 5.07) | **confirmed** | Mine identical to 2 decimals, from my own events-built team lines (810 team-seasons) |
| RL-3 L1 (actual − Pythagorean) is luck | **confirmed** | Odd/even 0.017 (−0.055, 0.090) vs their 0.02. Year-to-year 0.080 (0.008, 0.153) vs their 0.08 |
| RL-4 L2 has a small repeatable part | **confirmed; partly skill** | L2 odd/even 0.110 (0.041, 0.173) vs 0.12; year-to-year 0.187 vs 0.19. With full BaseRuns (errors, SB/CS, GDP, WP/PB/BK) year-to-year falls to 0.125 (0.055, 0.195) |
| RL-5 "Defence-side luck repeats a little" | **weakened (label)** | Reproduced: odd/even 0.171 vs 0.20; year-to-year 0.205 vs 0.21. Errors, SB/CS, WP/PB/BK and GDP explain 22% of same-season L2d, and each repeats (0.27–0.37). After that, L2d still repeats at 0.15–0.21, about equally in starters (0.17) and bullpen (0.18), not from park (0.20 after removing park). That leftover is unexplained, not luck |
| RL-6 2020 handling | **confirmed** | Excluded from spreads and odd/even. Year-to-year drops both 2019→20 and 2020→21 (747 pairs, same as mine). The streak tables include 2020 (840); that does no harm, since each team-season uses its own rate |

## Details

### Scripts (mine, independent; run from the worktree root)

- `ladder_check.py`: team-game lines for and against from `$WARDATA/events/*.parquet`, regular-season games only. Builds basic and full BaseRuns, the ladder, reliabilities, and the defence-skill tests. About 40 s. Output: `results/ladder_check.json`.
- `referee_check.py`: offence referee, three targets, sensitivity checks, placebo, platoon, playing-time decomposition, baserunning split. About 50 s. Output: `results/referee_check.json`.
- `pitcher_check.py`: reliability and referee for the starter's ball-in-play residual and his non-BIP value. Output: `results/pitcher_check.json`.

Peak memory stayed well under 2 GB. All randomness is seeded.

**What I deliberately did differently from lineup-card.**
- Folds come from an md5 hash of the game id, not crc32.
- There is no park term. Home/away goes into the fixed-effect cell instead.
- No schedule adjustment (they used 0.74 × opponent rate).
- Pitchers batting are set to zero, as they do.
- Ballast is chosen on 1998–2014 by fit at slope 1, as they do.
- Scored on 2015–2025 (48,586 team-games, 300 team-seasons, the same counts as theirs). The bootstrap is over team-seasons, 2,000 draws, paired.

Starter extraction matched all slots (match rate 1.000).

### Bugs I hit in my own code (so a reader can trust the match)

- The event files also hold postseason games. I filtered them with `gameinfo.gametype == regular`.
- Suspended games carry one game id across two dates. Grouping by date doubled them.

After both fixes my actual wins match the prior study's to within 0.5 (a called tie, which I count as half a win). Record-ladder's numbers already agreed with the fixed version, so they did not make these errors.

### 1. The referee's fit is mostly playing time

A shrunk rate is (V + k·m)/(PA + k). That splits into two parts:
- V/(PA + k): what the player did.
- k·m/(PA + k): how little he played, times the low-playing-time prior m (−18.8 runs per 600 PA, which reproduces their −18).

Results:
- The playing-time part alone, which knows nothing about any event credit, has a test slope of 4.82 (4.10, 5.55). Its fit at slope 1 is 0.141%. The full system's is 0.224%.
- Put side by side in one regression, the credit part gets 0.48 (0.14, 0.81) and the playing-time part 4.44 (3.65, 5.23).
- So a starter's playing time elsewhere in the season (a manager's judgement of him) predicts the team's result about 4–5 times more strongly than the prior's level implies. The referee's headline "slope ≈ 1" mixes credit with this.
- System comparisons are still fair as paired differences, because every offence variant shares the same playing-time part. But "real systems earn slope ≈ 1" is not evidence that the credit is right.
- The shuffled-teammates placebo cannot catch this, because it scrambles playing time and credit together. A playing-time-only predictor is the missing control.

The slope also depends heavily on the ballast. With the low-playing-time prior it is 0.70, 0.90, 1.26, 1.95, 3.20 and 4.99 at k = 100, 200, 400, 800, 1600 and 3200 PA. With prior 0 it is 1.01 at 400. Their own Threats section notes this; their Summary still presents "1.10" as the referee "working".

### 2. Slope ≈ 1 at the tuned ballast is close to automatic, so the component tests measure stability

If the ballast is chosen to maximise fit, the resulting prediction is close to calibrated. Its slope is then near 1 whenever the component has any reliability at all. The ballast itself is the informative number, and it is a reliability.

Check on the starter's two pitching components (2,412 starter-team-seasons with 150+ balls in play in each half):

| Component | Split-half r | Implied ballast | Predicted slope from reliability alone | Observed slope (mine) |
| --- | --- | --- | --- | --- |
| Ball-in-play residual vs his team | 0.03 (−0.01, 0.07) | ≈ 10,000 BIP | 0.08 at k = 800 BF; 0.45 at 6,400 | 0.03 (−0.21, 0.24) at 800; 0.38 (−0.94, 1.54) at 6,400 |
| K/BB/HR + batted-ball type | 0.43 (0.39, 0.47) | ≈ 580 BF | 0.82 at 400; 1.22 at 800 | 0.97 (0.87, 1.07) at 400; 1.43 (1.29, 1.57) at 800 |

Their 0.06 at 800 BF, and their "consistent with 1 only past 6,400 BF", are exactly what the residual's within-season noise predicts. The referee adds nothing about ownership beyond that.

Under the owner's objection ("you're assuming the player plays equally as well"), this is the stable-component bias. A reflective credit can be fully the pitcher's and still fail this test, so "mostly refuted" should read "not shown to repeat". The independent physical record splits it: play-validate-bip finds a starter's residual mixes his own contact quality (3.5 runs SD beyond type) with 6.3 runs RMS of his fielders' plays [read: agents/play-validate-bip/RESULT.md]. That supports "split the pitcher's ball-in-play line" (their Next) for a reason the referee could not give.

The same reading applies to fielders' plays-made (ballast 4,000 outs) and runner credit (800 PA). Their "share of a season confirmed" table is PT/(PT + K), which is a reliability.

### 3. Baserunning: runner vs batter

**Conservation.** I re-derived the identity numerically. Per team-game, the sum of runner credit `br` equals the sum of the batter-rule credit (`re_bat − bat_exp + re_run`) to 2e−15 on the raw columns (2015 checked, 4,858 team-games). So the baserunning target is the same whichever rule is used. (My league-centred versions differ by up to 2.6 runs only because pitcher-batter rows are set to zero.)

**Why their contest is unfair.** Their batter predictor `bq = re_bat − bat_exp + re_run` includes the player's own non-PA running (steals, wild-pitch advances): `re_run` goes to the runner under both rules. Their runner predictor `br` also contains it. So the joint regression's "batter" coefficient measures only the batter-of-the-play residual after the shared piece has gone to whichever predictor fits it best.

I split three predictors instead:
- the runner's share of PA-play residuals (the disputed piece under the runner rule);
- the batter's PA-play residual (the disputed piece under the batter rule);
- non-PA running (common to both rules).

| Ballast | Runner share | Batter residual |
| --- | --- | --- |
| tuned (800 / 800) | 0.98 (0.29, 1.69) | 0.75 (0.18, 1.30) |
| common 400 PA | 0.63 (0.19, 1.08) | 0.50 (0.13, 0.85) |
| common 1,600 PA | 1.68 (0.50, 2.86) | 1.25 (0.27, 2.20) |

Non-PA running: 0.90 (0.06, 1.76). Both disputed pieces carry; neither wins.

Split-half reliability per PA (2015–2025, 1,329 player-seasons with 200+ PA per half): runner share 0.18, batter residual 0.14, all runner credit 0.23, batting events 0.38. The small edge the runner rule shows anywhere is the size the stability difference alone would give.

**Verdict.** The data do not say who owns the advancement residual on a batted ball. The play-level route (sprint speed, exit velocity on the same plays) is the right test [see agents/play-validate-run if it covers this].

### 4. Target sharing (owner rule: report every system against each target)

Their main target is the team-game sum of OUR own sequencing-neutral credit. A system whose player credit sums to that target is favoured, because RE24 player credit carries sequencing that the target removed. Offence fit differences versus ours, by target:

| System | Our formula | RE24 | Real runs |
| --- | --- | --- | --- |
| RE24 credit | −0.028 (−0.056, −0.003) | −0.017 (−0.043, +0.007) | −0.014 (−0.041, +0.012) |
| Baserunning to the batter | −0.010 (−0.026, +0.005) | −0.001 (−0.017, +0.013) | +0.001 (−0.014, +0.016) |
| No baserunning credit | −0.014 (−0.026, −0.003) | −0.007 (−0.018, +0.003) | −0.005 (−0.016, +0.006) |

About half of each offence margin comes from sharing the target's arithmetic. Their T1 reports only slopes, not fit differences, for the other targets. The "No ranking changes" sentence is true of the point estimates, but the significance does not survive.

On the credit part alone (prior removed), ours scores 1.01 (0.71, 1.31) and RE24 0.83 (0.56, 1.10) against our target, and 0.95 vs 0.83 against real runs. The two predictors correlate 0.905.

### 5. Fill-ins vs regulars

With their prior I reproduce the split: regulars 0.44 (−0.01, 0.86), fill-ins 1.39 (1.15, 1.63). With a league-average prior: 1.02 (0.56, 1.51) and 1.01 (0.58, 1.42). Their reading ("bench players are exposed when they start") depends on the prior's level. They flag that a too-kind prior "would look the same". The prior-0 run says that alternative cannot be told apart from theirs.

### 6. Endogeneity of who starts

- Putting the opposing starter's hand into the cell gives 1.20 (0.94, 1.45), against 1.26 without it.
- Against left-handed starters only: 1.03 (0.49, 1.55), n = 13,699. Against right-handers only: 1.25 (0.95, 1.53).
- Platoon choices do not drive the slope.
- Untestable here: lineup choices made on information the data lacks (minor injuries, the hot hand). Section 1 shows how much "the manager's choice" information there is. A player's playing time is itself a strong predictor, which is the clearest sign that who starts is not random.

### 7. Record-ladder: is defence-side "luck" skill?

Basic BaseRuns leaves out several events. Same-season regression of L2d (wins/162) on team rates allowed of each:

| Rate allowed | r with L2d | Year-to-year r of the rate itself |
| --- | --- | --- |
| Reached on error | −0.32 | 0.27 |
| Net steals | −0.22 | 0.31 |
| WP/PB/balk | −0.25 | 0.37 |
| GDP | +0.15 | 0.37 |

- Together these four explain R² 0.22 of L2d. The signs are as expected: errors and running against make a team allow more runs than its hits and walks imply.
- These are fielding, catcher and pitcher skills, so part of "defence sequencing luck" is defence.
- Rebuilding with full BaseRuns, L2d's SD falls from 2.42 to 2.26. Its repeatability does not fall: odd/even 0.150 (0.078, 0.220), year-to-year 0.206 (0.138, 0.274).
- The combined L2 year-to-year falls from 0.187 to 0.125. On the offence side, those events explain 14% of L2o.
- What remains is not mainly bullpen: starters' own sequencing gap repeats at 0.17 and relievers' at 0.18 (per PA 0.17 / 0.16). It is not park either: year-to-year is 0.20 after removing the park/schedule factor, and 0.21 without Colorado.
- It is weaker in 2015–2025: full-BaseRuns L2d odd/even 0.057 (−0.052, 0.172), against 0.199 in 1998–2014.

**Honest label.** About a fifth of the spread is defence events that BaseRuns ignores. A small leftover repeats and has no named source. Neither part should be called luck.

### What I re-ran vs did not

| Re-run (independent code) | Not re-run |
| --- | --- |
| Offence referee, three targets | Defence referee (FG/B-R replicas, φ, plays-made slopes) |
| Fold artefact (train and test) | Ridge with-or-without-you |
| Placebo (10 seeds) | Follow-the-player (T8) |
| Ballast/prior sensitivity | Record-ladder's streaks, drama, wasted runs |
| Platoon | |
| Playing-time decomposition | |
| Baserunning conservation and split | |
| Pitcher BIP / non-BIP reliability and slopes | |
| Ladder steps, reliabilities, full BaseRuns, defence-skill tests, park | |

## Threats

- **My offence target is not theirs.** It has no park or schedule adjustment; home/away goes into the cell instead. Slopes differ by about 0.1 (1.26 vs 1.39). Within-cell park variation is only home/away, so I judge this minor, but it is not identical.
- **My baselines are simpler.** Pitcher baselines ignore the pitcher-batting mix (`expected()` in assemble.py). The BIP residual reliability (0.03) could be slightly off, but it matches their implied ballast (above 6,400 BF).
- **Traded players (owner rule).** Both their code and mine carry a player's season rate across teams within a season. Rates are indexed by season and player, not by stint. 9.1% of 2015–2025 PA belong to multi-team player-seasons. That is a "rate carried over", not WAR credited to a team, so it is not a team-sum violation, but it should be per-stint and labelled as such. Not fixed by either of us; expected effect small.
- **Multiple comparisons.** I report about 35 intervals and tried 3 targets, 6 ballasts, 2 priors, 3 baserunning specifications and 4 ladder tests. The verdicts that overturn rest on intervals that overlap heavily (LC-5) or on mechanics (LC-6, LC-8: a deterministic prediction and a prior swap), not on one lucky interval.
- **Playing-time decomposition.** It uses the same ballast for both parts (400 PA). A different split (e.g. playing time as its own regressor) would change the 63% figure somewhat, though not the point.
- **I checked only what COMMON/ASSIGNMENT flagged as most important.** Ungraded claims are not endorsed.

## Next

- **Add a playing-time-only control to the referee** as a standard row. Report each system's gain over it, not its raw fit or slope.
- **Stop reading referee slopes at tuned ballast as attribution.** Report the implied reliability (ballast) per component, and send ownership questions to play-level physics: pitcher contact vs fielder play [play-validate-bip], runner vs batter advancement by sprint speed and exit velocity.
- **Score the defence referee against real runs allowed and RE24**, with fit differences, before keeping the "beats RE24 / B-R replica on run prevention" rows.
- **Make the referee per stint** (rates by team-stint) to satisfy the traded-player rule, and check the slopes do not move.
- **Record-ladder: build the ladder on full BaseRuns.** Report "defence events BaseRuns ignores" as its own rung (or move them into BaseRuns) and rename the leftover "unexplained sequencing".
