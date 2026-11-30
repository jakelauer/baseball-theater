# A better WAR? What the evidence says

Research proof of concept, 2026-11-30. Code and result tables are beside this file (`poc/war/`). Nothing here is wired into the product.

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## 1. The verdict

**The question, in the owner's words.** WAR is reflective, not predictive. It should be better than the others at attribution, so that a group of players' WAR "predicts" their team's record. Success is measured only against a team's expected wins from its own performance, in a neutral park against a neutral schedule. Every run must be credited once.

**The answer: yes against the two sites' designs, by a small margin; not shown against their published numbers; no on calibration.**

- **Against the two sites' designs, significantly better.** On a test where the WAR cannot match the target by arithmetic, our version adds up to team neutral expected wins better than both designs: −0.21 wins of error against FanGraphs' design and −0.19 against Baseball-Reference's, out of about 9.1. Both intervals exclude zero.
- **Against the two sites' real published numbers, not established.** They cannot be put through that test. In the one non-circular test they can enter (appendix A), our conserving version does not beat FanGraphs.
- **Against real wins pooled over all teams, worse.** Both sites are better calibrated. Our totals spread teams too far apart in recent seasons.
- **On conservation, ours is exact and Baseball-Reference's published numbers are not.** In its own data files, the team defence taken away from a team's pitchers and the fielding given to its fielders differ by a typical 14 to 20 runs per team-season.

**What the tests say about where credit belongs.**

| Question | Answer |
| --- | --- |
| Count balls in play for pitchers and fielders, not just strikeouts, walks and homers? | Yes. Helps significantly. |
| Count the base-out situation (RE24)? | No. No better, and WAR is meant to be situation-neutral. |
| Count timing and clutch (WPA)? | No. Makes team totals worse, significantly. |
| Give relievers leverage credit? | No measurable effect. |
| Credit forced errors and extra bases to the runner rather than the batter? | No difference at all. |
| How to split balls in play between pitcher and fielders? | Fielders must get something; beyond that the split does not matter. |
| Take out the park? | Yes: it removes the park from player values. Already in. |
| Take out the schedule? | Yes for comparability: it removes the opponent from player values. No effect on attribution. |

**Conclusions that changed since the last version of this report.**
- The carry-over weighted version, which had the largest margin, is **disqualified**. Its weights are below 1, so a team's credited runs do not sum to the team's run value. It is a different kind of number.
- The verdict is now stated against a **neutral** target, as the owner specified.
- Clutch and timing are rejected on three grounds, not one: they do not help attribution, WAR is meant to be situation-neutral, and as built they change the team total rather than only moving credit.

## 2. What WAR is for

This section pins down the target. Every design choice below is checked against it.

**What the sources say.**
- **Baseball-Reference** (pages read for this study): WAR is the number of wins a player added above what a replacement player would have added. Its method removes the park (multi-year factors, customised to the parks a pitcher actually pitched in), the league, and the quality of the opposition a pitcher faced, and it sets league average to zero. Replacement is a .294 team: a "record" of 48–114.
- **FanGraphs** (Library, as I know it; blocked from this client and not re-read): WAR summarises a player's total contribution in one number, and is described as context-, league- and park-neutral. The stated thought experiment is: if this player were hurt and replaced by a freely available minor leaguer or bench player, how much would the team lose?
- **Tango** (_The Book_ and his writing on WAR, from memory): WAR is a framework, not a formula. Replacement level is the talent available for nothing; value is measured against it because average players are scarce and cost something.
- **openWAR** (Baumer, Jensen and Matthews 2015, from memory): every play's run value should be handed out in full to the players involved, which is the conservation rule the owner has now set.

**The definition used here.** WAR is:
1. **Reflective.** It records what a player's own actions were worth this season. It is not a projection.
2. **Context-neutral.** The park, the opponents, the league and the era are taken out, so that any two players are directly comparable.
3. **Situation-neutral.** Both sites value an event the same whenever it happened, with one exception (reliever leverage).
4. **Conserving.** Every run of team value goes to exactly one player, once.
5. **Above replacement.** The baseline is a freely available player, by convention a .294 team.

**Checking our design against it.**

| Design choice | Fits the definition? |
| --- | --- |
| Events valued at their season-average run value (sequencing-neutral) | Yes (3) |
| Base-out context (RE24) and timing (WPA) versions | No (3). Tested anyway; they do not help. |
| Per-game park adjustment | Yes (2). Run factor only; see 3.4 for what is missing. |
| Schedule adjustment | Yes (2). Added in this pass. |
| Season-specific run values; baselines by batter type (pitchers batting judged against pitchers) | Yes (2). Handles era and the DH. |
| One MLB-wide baseline, not one per league | Arguable. It lets a stronger league show as stronger, which is true to the games; Baseball-Reference uses league baselines. |
| MLB-wide replacement level | Convention. Baseball-Reference has used league-specific levels historically. Not done. |
| Home-field advantage left in | Harmless for players with balanced home and road games. Not removed. |
| Pot split and team-constrained fielding | Yes (4) |
| Carry-over weighted version | No (1, 4). Disqualified. |

**The wrinkle the owner named.** A context-neutral WAR will not match a team's context-dependent record. So the team target is also neutralised, with the same factors (4.1).

## 3. What was built

Everything is computed from Retrosheet play-by-play for 1998–2025 (5.3 million plays), so the site could reproduce it from the play-by-play it already ingests.

### 3.1 Valuing a play

For each season, from that season's own plays:
- **Run expectancy** `RE(s)` for the 24 base-out states. A play is worth `dRE = RE(after) − RE(before) + runs scored`.
- **Linear weight** of an event: its average `dRE` that season, whatever the state.
- **Win expectancy**, for the timing versions only, from a Markov model that knows seven-inning doubleheaders and the extra-inning runner.

### 3.2 Who gets the credit

- **Batter:** the event's value.
- **Runners:** what the play was worth beyond the usual for that event in that state, plus steals, pickoffs and advances on errors.
- **Pitcher:** all of strikeouts, walks, hit batters and home runs; on a ball in play, the usual value of the batted-ball type he allowed.
- **The pot:** what a ball in play was worth beyond its type. Fielders collectively get `φ ×` the team's pot; pitchers keep the rest. `φ = 0.465` (interval 0.30 to 0.61), estimated on 1998–2014.
- **Individual fielders:** a plays-made rating without ball locations, scaled so a team's fielders add up to exactly their share of the pot.
- **Steals:** half pitcher, half catcher. Passed balls to the catcher, wild pitches to the pitcher. No pitch framing.

### 3.3 Conservation: every run credited once

`conservation.py` asserts these identities for every team-season and fails if any drifts by more than a millionth of a run.

| Seam | Identity | Largest drift |
| --- | --- | --- |
| Batter vs runner (extra bases, presence, reached on error) | batter credit + runner credit = the team's offensive run value, play by play | 0.00000 |
| Pitcher vs catcher (steals, passed balls, wild pitches) and the pot | pitcher + catcher + pot = the team's defensive run value | 0.00000 |
| Pitcher vs fielders on balls in play | fielders' share + pitchers' share = the pot; fielders get exactly 0.465 of it for every team | 0.00000 |
| The same for the sequencing-neutral version | fielders + pitchers = the ball-in-play residual | 0.00000 |
| Batter vs defence on errors | league-wide, offence gained = defence lost | 2.9 runs in a league-season of about 22,000 |

The last line has a stated tolerance of 5 runs. The leak is a handful of malformed source rows a year (2019 has three) recorded with three outs already made, which have a run value and nobody to give it to.

**How the owner's example is handled.** A run saved on a ball in play goes to the fielders (46.5%) or the pitcher (53.5%), never both. Pitchers are not credited through runs allowed for what their fielders were already given.

**The team ledger.** Credited runs above average, summed over a team's players, against the team's real run differential:

| Version | Typical gap (SD, runs per team-season) | What the gap is |
| --- | --- | --- |
| Ours, context (RE24) | 8.0 | 6.0 from half innings a team never needed to bat; 3.6 from per-plate-appearance baselines and park; 0.3 positional |
| Ours, sequencing-neutral | 28.2 | The order events came in, left out on purpose (a gap, not a double count) |
| Baseball-Reference's design (replica) | 19.3 | Offensive sequencing left out, defensive kept |
| FanGraphs' design (replica) | 38.9 | Sequencing left out, and 20.2 runs of ball-in-play results that neither pitcher nor fielder receives |

**Audit of the published designs.**
- **FanGraphs' design drops runs.** Its pitchers get no ball-in-play credit and its fielders get their fielding rating. The difference between what actually happened on a team's balls in play and its summed fielding rating belongs to nobody: 20 runs per team-season in our replica.
- **Baseball-Reference's design is conserving on paper,** since the same team defence figure is taken from pitchers and given to fielders. In our replica the mismatch is exactly zero.
- **Baseball-Reference's published numbers are not.** In its own data files for 2003–2025 (690 team-seasons), the team defence removed from a team's pitchers and the fielding runs given to its fielders differ:

| Fielding column summed over the team | Mean gap | Typical gap (SD) |
| --- | --- | --- |
| Fielding runs | −5.8 runs | 20.4 runs |
| Total defence runs (the widest column) | −5.8 runs | 14.1 runs |

The gap is larger from 2013 (mean −8.5). A likely cause is team-level components such as shift credit that were never assigned to a player, but I cannot see the cause in the files. Either way, 14 to 20 runs per team are double counted or dropped.

**The rule for new components.** A component may only move credit between players.
- **Runner presence, forced errors, slot weights:** move credit from batter to runner within the same play. Conserving. Tested.
- **Schedule and park adjustments:** booked once, on the batter and on the pitcher, never again on runners or fielders. The schedule terms sum to zero over each league-season (largest absolute 3.8 runs).
- **Timing and clutch, as built:** these change a team's total from its run value to its win value. That is not a pure move. Rejected, and they also fail the tests.
- **The "batter does better with this runner on" layer:** would credit the runner for something the batter already has. A double count. Rejected.
- **Carry-over weights:** shrink credit. Not conserving. Disqualified.

### 3.4 Context adjustments

| Context | What our version does | Evidence | Not done |
| --- | --- | --- | --- |
| **Park** | Each game has a run factor (three seasons, regressed, corrected for the home park being missing from road games). A batter is debited and a pitcher credited for the games he actually played in, so real home/road splits are used. | Before adjustment, hitters' home-minus-road gap tracks the park term with slope 1.16 (1.00, 1.31). After, 0.16 (0.00, 0.31). 2,539 hitter-seasons, 2015–2025. | Separate factors for home runs or by handedness. A little park (about a sixth) is left. |
| **Schedule** | Each team has an offence rate and a run-prevention rate, measured only in its games against other opponents. A batter gets `0.62 × PA × opponent's run-prevention rate`; a pitcher gets `0.60 × BF × opponent's offence rate`. The coefficients are fitted on 1998–2014, not assumed to be 1, because a noisy rate deserves less than full weight. | Held-out slope of player value on opponent rate: batters −0.69 before, −0.06 after; pitchers −0.61 before, −0.00 after. | The individual pitchers a hitter faced; the defence behind them. 2020's regional schedule, where regions never met, cannot be corrected this way. |
| **League and era** | Run values and baselines are refitted every season. Pitchers batting are judged against pitchers, and pitchers are judged against the mix of batters they faced, which handles the DH. | Built in; not separately tested. | League-specific replacement level. |
| **Rule changes** (extra-inning runner, seven-inning games, pitch clock, bigger bases, shift ban) | Absorbed by season-specific run-expectancy tables; the win model knows the first two. | Not separately tested. | |
| **Home field** | Left in: 5.3 runs per 600 PA, the same before and after park adjustment. | | Would matter only for players with lopsided home/road playing time. |

**Size.** The schedule adjustment is small: SD 0.9 runs a season for a regular hitter, 1.1 for a pitcher, 9.2 for a team.

**Stats that already account for these.** None of the public, permitted sources gives play-level values already park- and schedule-adjusted, so we do it ourselves.

### 3.5 The versions tested

| Version | What it counts | Conserving? |
| --- | --- | --- |
| FanGraphs' design (replica) | Events at average value; pitchers get strikeouts, walks, homers only; fielders get their full plays-made rating | No: drops runs |
| Baseball-Reference's design (replica) | Events at average value for batters; pitchers get all runs, less the team's fielding | Yes |
| **Ours, sequencing-neutral** | Every event at average value on both sides of the ball, balls in play included, pot split by `φ` | Yes |
| Ours, context (RE24) | Adds the base-out situation | Yes |
| Ours, context + timing | Adds half or all of the gap to win probability added | Changes the total |
| Carry-over weighted (reference only) | Each component multiplied by how much of it lasts | No |

## 4. Evidence

### 4.1 The target, and why

**Primary target: neutral BaseRuns expected wins.**
- Take the team's batting line and the batting line its pitchers allowed.
- BaseRuns gives the runs those lines normally produce. This strips the luck of the order hits came in.
- Subtract the same park terms and add the same schedule terms the players' WAR uses, with the same factors and coefficients. This gives the runs the team would have had in a neutral park against a neutral schedule.
- PythagenPat turns those runs into a win percentage. This strips the luck of turning runs into wins.

**Why the same machinery on both sides.** If the target were neutralised one way and the WAR another, a system could win or lose by adjusting differently. Using identical factors means the adjustment itself cannot decide the result.

**Also shown:** the raw (unadjusted) BaseRuns target and a park-only version, so the effect of neutralising is visible.

**Real wins** are used only pooled over all teams (4.5).

### 4.2 The circularity problem

A WAR built from play-by-play and a target built from the same games share arithmetic. A WAR that counts balls in play at average value is nearly BaseRuns in different clothes; a WAR built on RE24 sums to run differential; a WAR built on WPA sums to real wins. Each would "win" against its own target without attributing anything well. Section 4.6 shows exactly this.

### 4.3 The headline test: other-half reconstruction

**Design.**
1. Deal each season's games at random into two halves.
2. Compute every player's WAR from half A only.
3. Multiply his rate by the playing time he had in half B, and sum by team.
4. Compare with the team's neutral expected wins in half B.
5. Swap the halves. Repeat over random splits.

Fitted on 1998–2014 only: a ballast pulling half-season rates toward replacement level, and one intercept and two slopes per version. Scored on 2015–2025 (2020 left out): 300 team-seasons. Errors are wins per 162; intervals are 95% bootstrap over team-seasons.

**Why it is not arithmetic, system by system.**
- **Ours:** half B's events are not in the WAR. A version scores well only if what it credited to these players in half A is what the same players then produced in half B.
- **The two sites' designs:** the same, because the replicas are built from the same half A.
- **What is still shared:** the team. Its park, defence and teammates are the same in both halves, so the test cannot say which player on the team owns a run.
- **A small leak, stated:** the schedule adjustment uses each opponent's full-season rate, which includes that opponent's half-B games against third teams. It never includes games against the team being scored.
- **What the test rewards:** things that carry from one set of games to another. No non-circular test avoids that.

**The real rWAR and fWAR cannot be recomputed on half a season.** Their designs stand in for them.

**Result, four random splits, all versions schedule-adjusted.**

| Version | Raw BaseRuns target | Park-neutral only | **Neutral target** | vs FanGraphs' design (neutral) | vs Baseball-Reference's design (neutral) |
| --- | --- | --- | --- | --- | --- |
| FanGraphs' design | 9.20 | 9.20 | 9.09 | | +0.02 (−0.12, +0.16) |
| Baseball-Reference's design | 9.19 | 9.20 | 9.06 | −0.02 (−0.16, +0.12) | |
| **Ours, sequencing-neutral** | 8.99 | 9.00 | **8.88** | **−0.21 (−0.35, −0.08)** | **−0.19 (−0.28, −0.10)** |
| Ours, context (RE24) | 9.31 | 9.32 | 9.17 | +0.09 (−0.08, +0.25) | +0.11 (+0.03, +0.18) |

**Does the schedule adjustment help attribution?**

| Version | Change in error from adding it, neutral target | Raw target |
| --- | --- | --- |
| Ours, sequencing-neutral | −0.00 (−0.03, +0.03) | +0.02 (−0.01, +0.05) |
| Ours, context (RE24) | +0.00 (−0.02, +0.03) | +0.02 (−0.00, +0.05) |
| FanGraphs' design | −0.01 (−0.04, +0.02) | +0.01 (−0.02, +0.04) |
| Baseball-Reference's design | −0.00 (−0.03, +0.03) | +0.02 (−0.01, +0.05) |

**Reading it.**
- The errors are large because half a season is a small sample. Differences between versions are what matter.
- Our conserving version beats both designs with intervals excluding zero, on the raw, park-neutral and neutral targets alike.
- The margin is small: about a fifth of a win in nine.
- Neutralising the target makes every version score slightly better (about 0.1) and changes no ranking.
- The schedule adjustment neither helps nor hurts attribution. Its direction is as the owner predicted (it hurts slightly against the raw target and not against the neutral one), but the effect is too small to detect. It earns its place through comparability (3.4), not through this test.

**The earlier, six-split run without schedule adjustment** (raw BaseRuns target) gave the same picture, plus two more lines:

| Version | Error | vs FanGraphs' design | vs Baseball-Reference's design |
| --- | --- | --- | --- |
| Ours, context + full timing (WPA) | 9.69 | +0.48 (+0.26, +0.69) | +0.46 (+0.29, +0.64) |
| Carry-over weighted (reference only; not conserving) | 8.17 | −1.05 (−1.23, −0.87) | −1.06 (−1.23, −0.89) |

### 4.4 Where credit belongs: one change at a time

Six-split run, raw BaseRuns target. Each row changes one thing about the sequencing-neutral version (8.98 in that run). Every alternative is conserving.

| Change | Error | Difference |
| --- | --- | --- |
| Nobody credited for baserunning (it stays with the batter's event) | 8.96 | −0.02 (−0.06, +0.03) |
| Fielders get their full plays-made rating | 8.98 | −0.00 (−0.02, +0.02) |
| Fielders' share of the pot = 1.0 | 9.04 | +0.01 (−0.02, +0.03) |
| Fielders' share of the pot = 0 | 9.10 | +0.06 (+0.04, +0.09) |
| Fielders get nothing; pitcher keeps every ball in play | 9.03 | +0.05 (+0.03, +0.07) |
| Neutral batting with sequencing-neutral pitching | 9.11 | +0.13 (+0.08, +0.18) |
| Sequencing-neutral batting with FIP pitching (not conserving) | 9.14 | +0.16 (+0.03, +0.27) |

(The two fielders'-share rows ran on three of the six splits; their paired differences are sound, their error levels are not quite comparable.)

Changing the context version so the batter gets the whole play, and runners only steals: 9.27 against 9.27, no difference.

**Reading it.**
- **Pressure, forced errors and runner presence.** Moving credit from batter to runner changes nothing in team totals. The trait is real at player level (appendix B) but small.
- **Pitcher/defence split.** Fielders must get some credit (zero is significantly worse). Whether they get half or all of the pot makes no difference.
- **Balls in play for pitchers.** Counting them beats FIP-only pitching. This is the main reason our version beats FanGraphs' design.
- **Not tested:** the steals split between pitcher and catcher; catcher framing (no pitch-location data).
- **Cannot be tested with team totals:** replacement level and positional adjustments. They move credit between a team's players and leave its total almost unchanged.

### 4.5 Real wins, pooled over all teams

Across team-seasons, how does (replacement wins + summed WAR) line up with real wins? Pooling into ten bins by predicted wins lets luck average out. Full seasons; the real rWAR and fWAR.

| System, 2015–2023 held out (240 team-seasons) | Slope of real on predicted | Error of bin means (wins) | Gap in top bin |
| --- | --- | --- | --- |
| rWAR (real) | 0.98 (0.93, 1.03) | 0.80 | +1.6 |
| fWAR (real) | 0.96 (0.91, 1.02) | 1.15 | +1.4 |
| Ours, sequencing-neutral, as built (scale 0.93) | 0.89 (0.84, 0.93) | 1.95 | +4.3 |
| Ours, scale refitted each year on the previous eight seasons | 0.94 (0.89, 0.98) | 1.41 | +2.7 |
| Ours, flat 10 runs per win, no scale | 0.86 (0.82, 0.90) | 2.28 | +4.6 |
| Ours, FanGraphs' runs-per-win formula, no scale | 0.84 (0.80, 0.89) | 2.56 | +5.6 |
| Ours, PythagenPat runs per win, no scale | 0.83 (0.78, 0.87) | 2.79 | +6.0 |

**How much do park and schedule move this?** Almost nothing, as expected when pooled: the slope goes from 0.887 to 0.894 with the schedule adjustment.

**Reading it. This is a loss for ours.**
- Our totals stretch good and bad teams too far apart in recent seasons, by about four wins at the top.
- Runs per win is the component that matters here, and no off-the-shelf rule fixes it. The fitted scale has drifted from 0.92 (2014) to 0.86 (2023).
- Refitting the scale each year on past seasons closes about half the gap. Both sites are still better calibrated.
- One cause is visible in the ledger (3.3): good teams bat in fewer half innings, worth 6 runs of spread per team.

### 4.6 Same games, same season (partly circular; for completeness)

Replacement wins plus summed WAR against the same season's expected wins, each system calibrated on training seasons. The real rWAR and fWAR compete here. 240 held-out team-seasons. These targets are not neutralised.

| Error against → | BaseRuns | Third-order style | PythagenPat |
| --- | --- | --- | --- |
| rWAR (real) | 3.95 | 3.84 | 3.54 |
| fWAR (real) | 3.10 | 3.46 | 4.07 |
| Ours, sequencing-neutral | 1.82 | 2.26 | 2.75 |
| Ours, context (RE24) | 3.05 | 3.22 | 0.88 |
| Ours, context + full timing | 4.85 | 4.91 | 4.29 |

**Do not read the 1.82 or the 0.88 as attribution.** Sequencing-neutral shares its events with BaseRuns, and RE24 sums to run differential. What can be read: the context version is no better than fWAR on the luck-stripped targets (−0.05, interval −0.39 to +0.29, on BaseRuns), and timing is worse than both sites.

## 5. The version to carry forward

**Ours, sequencing-neutral, park- and schedule-adjusted.**

- It fits the definition in section 2 on all five points.
- It conserves exactly, and the code fails if it stops doing so.
- It adds up to neutral team expected wins better than either site's design, by about 0.2 wins in 9, with intervals excluding zero.
- Honest claim for the product: "every run credited once; adds up a little better than either site's design". Not "better than rWAR and fWAR".

## 6. Caveats

1. **The headline compares designs, not the sites' published numbers.** My replicas lack things the real ones have (FanGraphs' infield-fly credit, Statcast fielding and framing; Baseball-Reference's DRS and its own opponent adjustments). The real numbers might do better than their replicas.
2. **The margin is small.**
3. **Our totals are over-spread in recent seasons** (4.5). This must be fixed before anything ships.
4. **fWAR is second-hand.** `fangraphs.com` answered with a Cloudflare challenge; it was not worked around. fWAR comes from Neil Paine's public JEFFBAGWELL file (through 2023), with position-player values recovered as `2 × (his average of the two sites) − rWAR`. It is used only in 4.5, 4.6 and appendix A.
5. **A split test rewards what carries across games,** and its two halves share the team's park, defence and teammates.
6. **The adjustments are first cuts.** One run park factor, not component factors. Team-level schedule strength, not the individual pitchers and hitters faced. No league-specific replacement level. Home field left in.
7. **The Baseball-Reference conservation gap is measured, not explained.**
8. **Fielding is crude:** no ball locations, no framing, steals split half and half by assumption.
9. **Many comparisons, uncorrected intervals,** after several earlier passes over the same held-out seasons under different framings.
10. **Not replicated.** One analyst, one implementation, no code review, no unit tests beyond the conservation assertions, no subagents.
11. **The on/off (with-or-without-you) study** was considered and dropped at the owner's request, because the result would depend mostly on how deep each team's bench is.

## 7. What it would take to productionize

**To make the claim against the real site numbers.** Get FanGraphs and Baseball-Reference data at game level, by licence or permission, so their real WAR can be put through the other-half test.

**To fix calibration.** Refit the runs-to-wins scale yearly; test half-inning-aware baselines.

**To sharpen the adjustments.** Component park factors; opponent quality at the level of the pitcher or hitter actually faced.

**To improve attribution further.** Statcast OAA and catcher framing in place of the location-free fielding, each entering as a move of credit so conservation holds.

**Data the site would need.**

| Data | Source | How often |
| --- | --- | --- |
| Play-by-play with base-out state, runners, fielders | The MLB feed the site already ingests | Nightly in season |
| Run-expectancy and linear-weight tables | Derived from the above | Nightly, blended with the prior season early in the year |
| Park factors and team schedule rates | Derived | Nightly; park settled yearly |
| Runs-to-wins scale, `φ`, schedule coefficients | Refit on completed seasons | Once a year, off-season |
| OAA, framing, sprint speed | Baseball Savant leaderboard exports | Weekly is enough |
| Historical validation | Retrosheet's yearly release | Yearly |

**Engineering.**
- The calculation is pure arithmetic over plays and would be one set of tested functions in `packages/domain` (ADR-025), with the conservation identities as tests.
- Retrosheet's notice must be shown wherever its data is used.
- Whether MLB's and Savant's terms allow publishing a derived metric needs checking first.
- One standard error for a full season, from resampling a player's games, is about 1.2 wins for a regular hitter, 1.0 for a starter, 0.6 for a reliever. Publish it with the number.

## 8. Reproducing

```bash
cd poc/war
python3 fetch.py --savant        # public downloads into data/ (git-ignored), 3.5 s between requests
python3 -I events.py             # play values
python3 -I credit.py             # credit per player-game
python3 phi.py && python3 -I assemble.py && python3 targets.py
python3 conservation.py          # section 3.3; fails if a run is credited twice or dropped
python3 predictive.py            # carry-over weights (reference version)
python3 attribution.py           # sections 4.4, 4.5 and the six-split run (about 40 minutes)
python3 adjust.py                # sections 3.4 and 4.3 (about 30 minutes)
python3 evaluate_predict.py      # section 4.6 and appendix A
python3 presence.py && python3 presence_eval.py   # appendix B
```

Result tables in `results/`:
- `k1_conservation.json` (3.3)
- `n1_neutral_adjustments.json` (3.4), `n2_neutral_split_test.csv` (4.3)
- `a1_split__bsr.csv`, `a1_split__pyth.csv`, `a1_split__real.csv` (4.3 second table, 4.4)
- `a2_real_wins_aggregate.csv` (4.5)
- `e1_same_season__*.csv` (4.6)
- `e2_predict__*.csv` (appendix A)
- `r1`–`r4`, `r6` (appendix B)

**Hosts.** Reached: `retrosheet.org` (`/downloads/` only), `baseball-reference.com` (published WAR data files and six methodology pages), `raw.githubusercontent.com`, `baseballsavant.mlb.com` (leaderboard CSVs). Refused: `fangraphs.com` (HTTP 403). Every request used the `BaseballTheater (+https://baseball.theater/about)` user agent. No third-party data file is committed.

**Sources for section 2 and the methods table.** Baseball-Reference pages fetched and read: `baseball-reference.com/about/war_explained.shtml`, `…_pitch`, `…_position`, `…_runs_to_wins`, `…_wraa`, `…_comparison`. FanGraphs' Library (`library.fangraphs.com/misc/war/` and its position-player, pitcher and FIP pages) is cited as known and was not re-read. Cited from memory: Tango, Lichtman and Dolphin, _The Book_ (2007); McCracken (2001); Sean Smith's Total Zone (2008); Smyth's BaseRuns and the Smyth/Patriot PythagenPat; Baumer, Jensen and Matthews (2015), _JQAS_ 11(2); Jensen, Shirley and Wyner (2009), _Annals of Applied Statistics_ 3(2).

## Appendix A. A different question: forecasting next season

This is not the owner's question. It is kept because it is the only non-circular test the **real** rWAR and fWAR can enter: last seasons' WAR cannot share arithmetic with this season's games. The targets here are not neutralised.

Each system's player WAR from the previous three seasons (weighted 5/4/3, with ballast tuned on training seasons) is multiplied by the playing time the player really got, summed by team, and scored against the team's expected wins. 180 held-out team-seasons one season ahead.

| Target, one season ahead | rWAR | fWAR | Ours, sequencing-neutral | vs rWAR | vs fWAR |
| --- | --- | --- | --- | --- | --- |
| BaseRuns expected wins | 8.44 | 7.93 | 8.23 | −0.21 (−0.47, +0.06) | +0.30 (+0.03, +0.56) |
| Third-order style | 8.11 | 7.72 | 7.99 | −0.12 (−0.40, +0.14) | +0.27 (+0.01, +0.53) |
| PythagenPat | 8.91 | 8.41 | 8.71 | −0.20 (−0.48, +0.10) | +0.30 (+0.03, +0.58) |

- Our conserving version is level with rWAR and worse than the real fWAR across seasons, while beating fWAR's design within a season. The difference is the horizon: within a season a team's ball-in-play results persist; across seasons they mostly do not.
- The non-conserving weighted version scores 7.72 on the first row: −0.72 (−1.04, −0.36) against rWAR and −0.21 (−0.48, +0.06) against fWAR.

## Appendix B. Runner presence and forced errors, at player level

The owner's idea: credit a runner with what his team gains beyond the usual while he is on base, weighted by which base he is on and whether the base ahead is open.

- **Method.** Each play's leftover (its value minus the usual value of that event in that base-out state) is shared among the runners on base. Slot weights were estimated on 1998–2014 by regressing the leftover on the quality of the runner in each slot. The runner's own steals are kept separate so nothing is counted twice. The credit moves from the play to the runners; the team total does not change.
- **It is a real, speed-linked trait.** Career odd seasons against even seasons r = 0.65; r = 0.62 with Statcast sprint speed over a career.
- **Size.** One standard deviation is 3.0 runs a season; 5th to 95th percentile −4.6 to +5.3.
- **The base-ahead idea is weakly supported.** Estimated weights are nearly equal (0.84 to 1.11). Speed matters about 40% less on first with second occupied, but not less on second with third occupied.
- **It was already in the model.** It correlates 0.98 with the existing baserunning component plus steals.
- **For attribution it makes no measurable difference** (4.4).
- **Forced errors alone** (reaching on error, extra bases on errors) are about ±1.3 runs a season each.
- **Sanity check.** Career leaders: Elvis Andrus, Juan Pierre, Ian Kinsler, Chone Figgins, Rafael Furcal. Trailers: Paul Konerko, Yadier Molina, Jim Thome, Victor Martinez, David Ortiz. Pete Crow-Armstrong's 2025 is 92nd percentile, about +3.7 runs.

## Appendix C. Other findings that stand

- **Replacement level.** An empirical estimate depends almost entirely on how the fringe-player pool is defined (position players −2.2 to −0.9 wins per 600 PA; convention −1.9). The data cannot improve on the convention, and team totals cannot test it.
- **Team fielding metrics.** A team's summed DRS shows up in its ball-in-play results at 0.84 runs per run (0.74, 0.93); Statcast OAA at 1.14 (0.90, 1.37). OAA is the fielding input to use.
- **Clutch reliability,** for the record: split-half r is −0.01 for hitters and 0.01 for pitchers.
