# A better WAR? What the evidence says

Research proof of concept, 2026-11-29. Nothing here is wired into the product.

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## 1. The verdict, in plain language

**The goal the owner set is "significantly better than the others at predicting success". This study did not reach it against FanGraphs. It did reach it against Baseball-Reference.**

- **Against Baseball-Reference WAR (rWAR):** the predictive version forecasts next season's team expected wins better, and the gap is statistically solid on every expected-wins target, one and two seasons ahead (about 0.5 to 0.8 wins of error less per team; every interval excludes zero).
- **Against FanGraphs WAR (fWAR):** it is ahead by about 0.2 to 0.3 wins of error on every expected-wins target one season ahead, but every interval just includes zero. That is "probably a little better", not "significantly better". Two seasons ahead the edge shrinks to about 0.1.
- **For pitchers alone it does clear the bar against both sites.** This season's predictive pitcher rating foretells next season's pitcher WAR better than rWAR or fWAR do, even when next season is measured in the other site's own terms (intervals exclude zero in all six comparisons).
- **For position players it is a tie** with both sites.

**What makes it better where it is better** is one idea: count each kind of value only as far as it carries over to next year. A pitcher's strikeouts carry over almost fully (weight 0.95), his walks about half (0.53), his home runs about a quarter (0.26), and his ball-in-play results about an eighth (0.13). fWAR counts home runs at full weight and balls in play at zero; rWAR counts everything at full weight.

**The owner's three specific questions:**

1. **Does forcing errors (the Pete Crow-Armstrong effect) repeat?** Yes, it is a real skill and it goes with speed. But it is small: about ±1.3 runs a season for reaching on errors and ±1.3 for extra bases taken on errors. Splitting it out as its own component changed the forecast error by 0.00 wins.
2. **Is clutch performance repeatable?** No, on this data. Split-half reliability of the timing term is −0.01 for hitters and 0.01 for pitchers; season to season it is 0.04 and 0.05. Its fitted weight is 0.01. It belongs in a descriptive "what happened" number, not the predictive one.
3. **Was the earlier context result real?** Mostly not. A context-aware (RE24) WAR tracked real team wins better than both sites, but against expected wins that strip out sequencing luck its advantage over fWAR disappears, and adding timing credit makes it worse than fWAR. It was fitting luck, as the owner suspected.

## 2. How the two sites build WAR today

Both share a frame: runs above an average player, by component, plus an allowance for being better than a freely available "replacement" player, converted to wins.

| Component | Baseball-Reference (rWAR) | FanGraphs (fWAR) |
| --- | --- | --- |
| Batting | Linear weights (wRAA from wOBA), pitchers left out of the league average; reaching on error counted; park-adjusted | Linear weights (wRAA), park and league adjusted |
| Double plays | Separate component, relative to opportunities | Inside baserunning (wGDP) |
| Baserunning | Steals and caught stealing, plus advances on hits and outs from play-by-play | wSB + UBR (BsR) |
| Fielding | Defensive Runs Saved from 2003, Total Zone before; arms, double plays, catcher throwing | UZR, then Statcast OAA-based runs in recent seasons; catcher framing included |
| Positional adjustment | Per 1,350 innings: C +9, SS +7 … 1B −9.5, DH −15 | Per 162 games: C +12.5, SS +7.5, 2B/3B/CF +2.5, LF/RF −7.5, 1B −12.5, DH −17.5 |
| Pitching | Runs allowed, against what an average pitcher would allow versus the same opponents, parks and defence: `xRA_def = (pitcher's BIP / team BIP) × team defensive runs saved` | FIP: strikeouts, walks, hit batters, home runs, infield flies. Balls in play and sequencing left out |
| Starter/reliever | Average shifted by 0.1125 runs per game | Different replacement levels (.380 starters, .470 relievers) |
| Reliever leverage | `WAA × (1 + leverage at entry) / 2` | Same idea, `(1 + gmLI) / 2` |
| Runs to wins | PythagenPat, exponent `(runs per game)^0.285`, per player | League runs-per-win each season, `9 × (runs per inning) × 1.5 + 3` |
| Replacement level | .294 winning percentage, 1,000 WAR per 2,430 games; 59% position players, 41% pitchers | Same 1,000 WAR; 57% / 43% |

**Known criticisms.**

- **Pitching is where they disagree most.** fWAR ignores balls in play and sequencing; rWAR counts all of it, then removes team fielding using a metric with its own error. On held-out data the two sites' pitcher WAR differ by 1.1 wins (RMS) for 120-inning pitchers.
- **Fielding metrics are noisy** and disagree with each other (Jensen, Shirley and Wyner 2009).
- **Context is ignored except for relievers.** Bill James (2017, "Judge and Altuve") argued WAR should be tied to real wins; Tango and others replied that timing is mostly not the player's doing.
- **No uncertainty is published.** openWAR (Baumer, Jensen and Matthews 2015) showed how; it is the closest published relative of the context design tested here.
- **Replacement level and positional adjustments are conventions.**

**Sources.**
- Baseball-Reference's pages were fetched and read today: `baseball-reference.com/about/war_explained.shtml`, `…_pitch`, `…_position`, `…_runs_to_wins`, `…_wraa`, `…_comparison`.
- FanGraphs could not be reached, so its column is from its Library as I know it (`library.fangraphs.com/misc/war/`, `/war/war-position-players/`, `/war/calculating-war-pitchers/`, `/pitching/fip/`) and was **not re-read today**.
- Others: Tango, Lichtman and Dolphin, _The Book_ (2007); McCracken (2001); Tippett (2003); Sean Smith's Total Zone (2008); Smyth's BaseRuns and the Smyth/Patriot PythagenPat; Baumer, Jensen and Matthews (2015), _JQAS_ 11(2); Jensen, Shirley and Wyner (2009), _Annals of Applied Statistics_ 3(2). These are cited from memory, not re-fetched.

## 3. What was built

Everything is computed from Retrosheet play-by-play for 1998–2025 (5.3 million plays), so the site could reproduce it from the play-by-play it already ingests.

### 3.1 Valuing a play

For each season, from that season's own plays:

- **Run expectancy** `RE(s)` for the 24 base-out states. A play is worth `dRE = RE(after) − RE(before) + runs scored`.
- **Win expectancy** `WE(inning, half, s, lead)` from a Markov model of the season's runs-to-end-of-inning distributions, rolled backward from the last inning. It knows seven-inning doubleheaders and the extra-inning runner. A play is worth `dWE`.
- **Leverage index**: expected `|dWE|` from the state, over the average.
- **Linear weight** of an event: its average `dRE` that season, whatever the state.

### 3.2 Who gets the credit

- **Batter:** the event's value.
- **Runners:** what the play was worth beyond the usual for that event in that state, plus steals, pickoffs and advances on errors.
- **Pitcher:** all of strikeouts, walks, hit batters and home runs; on a ball in play, the usual value of the batted-ball type he allowed.
- **The pot:** what a ball in play was worth beyond its type. Fielders collectively get `φ ×` the team's pot; pitchers keep the rest. `φ = 0.465` (interval 0.30 to 0.61), estimated on 1998–2014.
- **Individual fielders:** a plays-made rating without ball locations (the Total Zone idea), scaled so a team's fielders add up to exactly their share of the pot.
- **Steals:** half pitcher, half catcher. No pitch framing.
- **Conventions kept:** positional adjustment, replacement level (1,000 WAR, 57/43) and runs per win follow the sites, with one fitted scale `κ = 0.93`.

### 3.3 The versions

A ladder of **descriptive** versions, each counting more of what happened:

| Version | Counts | Matches by construction |
| --- | --- | --- |
| Neutral + FIP | Events at average value; pitchers get strikeouts, walks, homers only | (fWAR's design) |
| Sequencing-neutral | Adds what happened on balls in play | BaseRuns expected wins |
| Context (RE24) | Adds the base-out situation each event came in | Run differential |
| Context + timing | Adds `λ ×` the timing term, `WPA − (average win value of the RE24)` | Real wins, at `λ = 1` |

And the **predictive** version, the headline after the owner's direction:

```
predictive runs = Σ over components ( weight_c × component_c ) + positional adjustment
predictive WAR  = κ × predictive runs / runs per win + replacement wins
```

The weights are fitted once, on seasons through 2014 only, by regressing next season's sequencing-neutral value per plate appearance on this season's component rates. Reliabilities below are measured on held-out seasons (2015–2025, 400+ PA or batters faced).

| Hitter component | Size (SD, runs/season) | Split-half r | Year-to-year r | Weight |
| --- | --- | --- | --- | --- |
| Strikeouts | 9.3 | 0.83 | 0.84 | 0.50 |
| Walks and hit-by-pitch | 5.9 | 0.71 | 0.72 | 0.92 |
| Home runs | 12.6 | 0.59 | 0.66 | 0.61 |
| Balls in play | 10.7 | 0.27 | 0.45 | 0.37 |
| Reached on error (pressure) | 1.1 | 0.10 | 0.16 | 0.58 |
| Extra bases on errors (pressure) | 1.2 | 0.13 | 0.24 | 0.31 |
| Other baserunning | 3.1 | 0.21 | 0.37 | 0.57 |
| Double plays | 1.7 | 0.30 | 0.49 | 0.13 |
| Fielding (plays made) | 8.0 | 0.27 | 0.29 | 0.30 |
| Situational hitting | 6.0 | 0.04 | 0.01 | 0.04 |
| Timing / clutch | 8.0 | −0.01 | 0.04 | 0.01 |

| Pitcher component | Size (SD, runs/season) | Split-half r | Year-to-year r | Weight |
| --- | --- | --- | --- | --- |
| Strikeouts | 9.7 | 0.75 | 0.75 | 0.95 |
| Walks and hit-by-pitch | 5.1 | 0.57 | 0.57 | 0.53 |
| Home runs | 9.1 | 0.21 | 0.27 | 0.26 |
| Batted-ball type | 5.0 | 0.14 | 0.27 | 0.20 |
| Ball-in-play results | 9.8 | 0.07 | 0.12 | 0.13 |
| Everything else | 4.3 | 0.66 | 0.63 | 0.26 |
| Sequencing | 7.6 | 0.06 | 0.18 | 0.00 |
| Timing / clutch | 5.5 | 0.01 | 0.05 | −0.02 |

A weight is not a reliability: it is how many runs of next year's total value one run of this component foretells, so a stable component can still get a middling weight (hitter strikeouts go with power).

## 4. Evidence

- **Training seasons:** 1998–2014. Everything fitted there (`φ`, `κ`, the weights, the forecast ballast).
- **Held out:** 2015–2023 (fWAR data ends in 2023), 2020 excluded.
- **Errors:** root mean square, wins per 162 games.
- **Intervals:** 95% bootstrap over team-seasons. "vs" columns are paired differences; negative means less error than that site.

**The target changed at the owner's direction.** The first pass scored systems against real team wins. The owner pointed out that one team's season carries a lot of luck, so the tests now use expected wins from team statistics, three ways:
- PythagenPat on real runs;
- BaseRuns, which also strips sequencing luck;
- a third-order-style figure (BaseRuns, corrected for parks and opponents).

Real wins appear only as a labelled secondary column and in aggregate (4.4).

### 4.1 Prediction: next season's team expected wins (the headline)

Each system supplies player WAR. The test projects each player from his last three seasons (weighted 5/4/3, pulled toward replacement level by a ballast tuned on training seasons), multiplies by the playing time he really got, sums by team, and fits one intercept and two slopes on training seasons. 180 held-out team-seasons.

| One season ahead, target: BaseRuns expected wins | Error | vs rWAR (interval) | vs fWAR (interval) |
| --- | --- | --- | --- |
| rWAR | 8.44 | | +0.51 (+0.19, +0.82) |
| fWAR | 7.93 | −0.51 (−0.82, −0.19) | |
| **Ours, predictive (A)** | 7.72 | **−0.72 (−1.04, −0.36)** | −0.21 (−0.48, +0.06) |
| Ours, predictive + pressure split (B) | 7.72 | −0.71 (−1.04, −0.36) | −0.20 (−0.48, +0.06) |
| Ours, predictive + situational + clutch (C) | 7.73 | −0.71 (−1.04, −0.36) | −0.20 (−0.48, +0.06) |
| Ours, predictive with sample-size weights (D) | 8.03 | −0.40 (−0.76, −0.04) | +0.11 (−0.17, +0.37) |
| Ours, neutral + FIP (fWAR's design) | 7.88 | −0.56 (−0.90, −0.21) | −0.05 (−0.29, +0.22) |
| Ours, sequencing-neutral | 8.23 | −0.21 (−0.47, +0.06) | +0.30 (+0.03, +0.56) |
| Ours, context (RE24) | 8.53 | +0.10 (−0.13, +0.33) | +0.61 (+0.30, +0.91) |
| Ours, context + half timing | 8.57 | +0.14 (−0.08, +0.35) | +0.64 (+0.35, +0.92) |
| Ours, context + full timing | 8.83 | +0.39 (+0.13, +0.66) | +0.90 (+0.60, +1.18) |
| Baseline: the team's own figure last season | 9.76 | +1.32 | +1.83 |

Version A on every target and horizon:

| Target | Ahead | rWAR | fWAR | Ours A | vs rWAR | vs fWAR |
| --- | --- | --- | --- | --- | --- | --- |
| BaseRuns expected wins | 1 | 8.44 | 7.93 | 7.72 | −0.72 (−1.04, −0.36) | −0.21 (−0.48, +0.06) |
| Third-order style | 1 | 8.11 | 7.72 | 7.47 | −0.63 (−0.99, −0.29) | −0.24 (−0.50, +0.03) |
| PythagenPat on real runs | 1 | 8.91 | 8.41 | 8.15 | −0.76 (−1.13, −0.36) | −0.26 (−0.55, +0.04) |
| Real wins (secondary) | 1 | 9.11 | 8.60 | 8.55 | −0.56 (−0.98, −0.14) | −0.05 (−0.34, +0.24) |
| BaseRuns expected wins | 2 | 10.05 | 9.61 | 9.51 | −0.54 (−0.88, −0.19) | −0.11 (−0.40, +0.18) |
| Third-order style | 2 | 9.76 | 9.38 | 9.23 | −0.54 (−0.89, −0.19) | −0.16 (−0.45, +0.14) |
| PythagenPat on real runs | 2 | 10.94 | 10.55 | 10.43 | −0.51 (−0.86, −0.16) | −0.12 (−0.42, +0.16) |
| Real wins (secondary) | 2 | 11.05 | 10.71 | 10.73 | −0.32 (−0.69, +0.04) | +0.03 (−0.28, +0.32) |

**Reading it.**
- Significantly better than rWAR in seven of eight rows.
- Ahead of fWAR in seven of eight, significant in none.
- Every step up the descriptive ladder (balls in play, context, timing) makes prediction worse.
- Version A was also best on training seasons, so it is what would have been chosen without seeing held-out data. D was a reasonable idea that failed.

### 4.2 Prediction: next season's player WAR

Correlation of this season's rate (per 600 PA, per 200 IP) with next season's, where "next season" is measured in each system's own terms. Held-out pairs, 2015–2023.

| Pitchers, 100+ IP both seasons (520 pairs) | Predicts next rWAR | Predicts next fWAR | Predicts next ours |
| --- | --- | --- | --- |
| rWAR | 0.273 | 0.328 | 0.339 |
| fWAR | 0.362 | 0.480 | 0.432 |
| **Ours, predictive** | **0.422** | **0.532** | **0.519** |
| …minus rWAR (interval) | +0.148 (+0.09, +0.21) | +0.203 (+0.15, +0.26) | +0.180 (+0.12, +0.24) |
| …minus fWAR (interval) | +0.060 (+0.02, +0.10) | +0.051 (+0.01, +0.09) | +0.087 (+0.05, +0.13) |

| Position players, 400+ PA both seasons (858 pairs) | Predicts next rWAR | Predicts next fWAR | Predicts next ours |
| --- | --- | --- | --- |
| rWAR | 0.504 | 0.481 | 0.456 |
| fWAR | 0.466 | 0.513 | 0.468 |
| Ours, predictive | 0.474 | 0.505 | 0.522 |
| …minus rWAR (interval) | −0.030 (−0.06, +0.01) | +0.024 (−0.01, +0.06) | +0.066 (+0.03, +0.10) |
| …minus fWAR (interval) | +0.008 (−0.03, +0.04) | −0.008 (−0.04, +0.02) | +0.054 (+0.02, +0.08) |

**Reading it.** For pitchers the predictive version is significantly better than both sites, including at predicting fWAR's own next-season number. For position players each system predicts itself best and nobody leads.

### 4.3 The same season: was the context result real?

Replacement wins plus the team's summed player WAR, against the team's expected wins in the same season. Each system gets a slope and intercept fitted on training seasons. 240 held-out team-seasons.

| Error against → | BaseRuns | Third-order | PythagenPat | Real wins (secondary) |
| --- | --- | --- | --- | --- |
| rWAR | 3.95 | 3.84 | 3.54 | 4.90 |
| fWAR | 3.10 | 3.46 | 4.07 | 5.30 |
| Ours, predictive (A) | 2.71 | 2.88 | 3.87 | 5.88 |
| Ours, neutral + FIP | 3.12 | 3.38 | 3.66 | 5.50 |
| Ours, sequencing-neutral | 1.82 | 2.26 | 2.75 | 5.01 |
| Ours, context (RE24) | 3.05 | 3.22 | 0.88 | 4.22 |
| Ours, context + half timing | 3.63 | 3.75 | 2.36 | 2.34 |
| Ours, context + full timing | 4.85 | 4.91 | 4.29 | 0.82 |

Context (RE24) against fWAR:
- on real wins: −1.08 (−1.54, −0.61);
- on BaseRuns: −0.05 (−0.39, +0.29);
- on third-order: −0.24 (−0.61, +0.12).

**Reading it.**
- Each rung of the ladder is nearly perfect against the target it shares arithmetic with (1.82, 0.88, 0.82) and ordinary against the others. That is accounting, not insight.
- **The context advantage does not survive.** Against luck-stripped targets the RE24 version is no better than fWAR, and timing credit makes it worse.
- The one descriptive result that holds against all three expected-wins targets is the sequencing-neutral version. It shares its event data with two of those targets, though, and it predicts worse than fWAR (4.1).

### 4.4 Real wins, used only in aggregate

Pooling held-out team-seasons into ten bins by predicted wins lets the luck average out.

| System | Slope of real on predicted | Error of bin means | Gap in top bin |
| --- | --- | --- | --- |
| rWAR | 0.98 | 0.80 | +1.6 |
| fWAR | 0.96 | 1.15 | +1.4 |
| Ours, sequencing-neutral | 0.89 | 1.95 | +4.3 |
| Ours, context (RE24) | 0.90 | 1.63 | +3.9 |

**A negative result for ours.** As published, our descriptive totals are too spread out on held-out seasons: they overstate the best teams by about four wins. The scale `κ` fitted on 1998–2014 (0.93) has drifted; it would be 0.86 on 2015–2025. Both sites are better calibrated. This needs a yearly refit before any descriptive version ships.

### 4.5 Pressure: forcing errors

| Test | Reached on error | Extra bases on errors | Other baserunning |
| --- | --- | --- | --- |
| Year-to-year r (350+ PA both, 4,408 pairs) | 0.18 | 0.26 | 0.36 |
| Career, odd seasons vs even seasons (460 players) | 0.44 | 0.52 | |
| r with Statcast sprint speed, season (2,164) | 0.19 | 0.34 | 0.42 |
| r with sprint speed, career 1,500+ PA (300 players) | 0.28 | 0.53 | |
| Size: SD across hitters, runs per 600 PA | 1.3 | 1.3 | 3.4 |
| Marginal gain when split out (forecast error, wins) | 0.00 | 0.00 | |

- It is a real, speed-linked skill that adds up over a career.
- One foot per second of sprint speed is worth about 0.2 percentage points of reached-on-error rate per ground-ball out.
- fWAR does not credit the batter for reaching on error; rWAR does, inside batting.
- It is too small, a run or two a season for the best, to change a team forecast. It was already inside "balls in play" and "baserunning" before being split out.

### 4.6 Honest negatives on the remaining components

- **Runs per win.** On held-out seasons no rule beat a flat 10 runs per win: FanGraphs' formula +0.07 wins of error, league PythagenPat slope +0.13, a team's own run environment +0.09.
- **Replacement level.** An empirical estimate depends almost entirely on how the fringe-player pool is defined. Position players: bracket −2.2 to −0.9 wins per 600 PA, convention −1.9. Relievers: bracket −1.6 to −0.1 per 200 IP, convention −0.7. The data cannot improve on the convention.
- **The pitcher/defence split.** Among pitchers who changed teams, removing none, half or all of the old team's pot predicts next year equally well (r 0.253, 0.259, 0.262). Baseball-Reference's DRS-based adjustment does no better (0.211 with it, 0.212 without).
- **Fielding.** Our location-free ratings correlate 0.66 with Baseball-Reference's fielding runs and repeat less well year to year (0.33 against 0.46). A team's summed DRS shows up in its ball-in-play results at 0.84 runs per run (0.74, 0.93); Statcast OAA at 1.14 (0.90, 1.37). OAA is the fielding input to use.
- **Positional adjustments** were not tested: they cancel in team totals.
- **Statcast expected stats.** xwOBA predicts next season's wOBA better than wOBA does (hitters 0.55 against 0.49; pitchers 0.43 against 0.39, 2021–2024). They were not put in the predictive version: they exist only from 2015, too few seasons to fit and then test honestly.
- **Uncertainty.** One standard error for a full season, from resampling the player's games: about 1.2 wins for a regular hitter, 1.0 for a starter, 0.6 for a reliever. The two sites disagree with each other by 0.8 (hitters) and 1.2 (starters).

## 5. Predictive and descriptive, side by side

| | Predictive version | Descriptive version |
| --- | --- | --- |
| Question it answers | How good is this player likely to be? | What did this player's plays add up to this season? |
| Built from | Components × carry-over weights | Sequencing-neutral values at full weight |
| Clutch and sequencing | Left out (weights 0.00 to 0.04) | Left out of the headline; can be shown as separate "context" and "timing" lines |
| Pressure (forced errors) | In, at weights 0.58 and 0.31 | In, at full weight, as its own line |
| Next-season team wins | Best tested; beats rWAR, edges fWAR without significance | Between rWAR and fWAR |
| Same-season team wins | Not its job | Best against all three expected-wins targets; poorly calibrated against real wins |
| Scale | Compressed, because every component is pulled toward average | Familiar WAR scale |

A site could show both: the descriptive number as "WAR", the predictive one as a "true talent" WAR, and context and timing as extra lines for what happened beyond the player's control.

## 6. Caveats

1. **fWAR is second-hand.** `fangraphs.com` answered with a Cloudflare challenge; it was not worked around. fWAR comes from Neil Paine's public JEFFBAGWELL file (through 2023). Pitcher fWAR is a column in it. Position-player fWAR is recovered as `2 × (his average of the two sites) − rWAR`. Spot checks matched known values (Bonds 2001–02, Pujols 2009, Trout 2012, Betts 2018, Judge 2022), and Baseball-Reference's drift since his 2023 snapshot is small (0.04 wins RMS on pitchers).
2. **The forecast test knows next season's playing time.** It tests how good players are, not who will play.
3. **"Significant" is a 95% interval excluding zero, uncorrected for the many comparisons made.** Versions A to D and the expected-wins targets were all built after the owner's notes arrived mid-run, and after an earlier real-wins pass had already used the held-out seasons. A was the best on training seasons.
4. **`κ` drifts** (0.95 early, 0.90 later, 0.86 held out), and our descriptive totals are over-spread on recent seasons.
5. **Fielding is crude:** no ball locations, no framing, steals split half and half by assumption.
6. **Baselines:** no opponent-quality or league-strength adjustment for players; the win-expectancy model has no team strength or home-field term beyond batting last.
7. **The weights are fitted on players with 200+ PA or batters faced** and applied to everyone.
8. **Not replicated.** One analyst, one pass, no code review, no tests, no subagents.
9. **The sites' numbers are today's versions**, which they revise.

## 7. What it would take to productionize

**To clear the bar against fWAR.** The gap to significance is small. The most promising additions, in order:
1. Statcast contact quality (xwOBA and its parts) for hitters and pitchers, which already out-predicts outcomes here.
2. Statcast OAA and framing in place of our location-free fielding.
3. Ageing.
4. Two or three more held-out seasons, which alone would narrow the intervals.

FanGraphs data through 2025, by licence or permission, is needed to test any of it.

**Data the site would need.**

| Data | Source | How often |
| --- | --- | --- |
| Play-by-play with base-out state, runners, fielders | The MLB feed the site already ingests | Nightly in season |
| Run-expectancy, win-expectancy, linear-weight tables | Derived from the above | Nightly, blended with the prior season early in the year |
| Park factors | Derived, three-season | Nightly; settled yearly |
| Component weights, `κ`, `φ` | Refit on all completed seasons | Once a year, off-season |
| OAA, framing, sprint speed, xwOBA | Baseball Savant leaderboard exports | Weekly is enough |
| Historical validation | Retrosheet's yearly release | Yearly |

**Engineering.**
- The calculation is pure arithmetic over plays and would be one set of tested functions in `packages/domain` (ADR-025), with the tables as stored derived data.
- Retrosheet's notice must be shown wherever its data is used.
- Whether MLB's and Savant's terms allow publishing a derived metric needs checking before any of this ships.
- Publish each number with its standard error.

## 8. Reproducing

```bash
cd poc/war
python3 fetch.py --savant        # public downloads into data/ (git-ignored), 3.5 s between requests
python3 -I events.py             # play values
python3 -I credit.py             # credit per player-game
python3 phi.py && python3 -I assemble.py && python3 targets.py
python3 predictive.py            # component reliability, pressure test, weights
python3 evaluate_predict.py      # sections 4.1-4.4
python3 evaluate_team.py && python3 evaluate_player.py && python3 sensitivity.py   # real-wins tables and section 4.6
```

Result tables in `poc/war/results/`:
- `e2_predict__*.csv` (4.1)
- `e3_player_prediction.csv` (4.2)
- `e1_same_season__*.csv` (4.3)
- `e4_real_wins_aggregated.csv` (4.4)
- `c1_component_reliability.csv`, `c2_pressure.json`, `c3_predictive_weights.json`
- the earlier real-wins tables `t1_*`, `t2_*`, `p1`–`p8`

**Hosts.**
- **Reached:** `retrosheet.org` (`/downloads/` only; its robots file disallows `/gamelogs/`, which was not used), `baseball-reference.com` (the published WAR data files and six methodology pages), `raw.githubusercontent.com`, `baseballsavant.mlb.com` (leaderboard CSVs).
- **Refused:** `fangraphs.com` (HTTP 403).
- Every request used the `BaseballTheater (+https://baseball.theater/about)` user agent.
- No third-party data file is committed. Two small result tables that quoted the sites' published 2023 totals beside ours (`team_ledger_2023.csv`, `sample_leaderboard_2023.csv`) were dropped before pushing, since this repository is public; the scripts regenerate them locally.
## 9. Runner presence: extra bases created while a player is on base

### 9.1 Verdict

**The owner's idea is right, and it turns out the model already had it.** A runner's presence does lift what his team gains, it repeats, and it tracks speed. But it adds nothing new to the forecast, because the baserunning component in section 3 was already the whole play's leftover handed to the runners on base.

- **It is a real skill.** Over a career it is one of the more stable things measured here: odd seasons against even seasons r = 0.65, and r = 0.62 with Statcast sprint speed.
- **It is modest in size.** One standard deviation is 3.0 runs a season for a regular; the 5th to 95th percentile is −4.6 to +5.3 runs.
- **It is not new information.** It correlates 0.90 with the model's existing baserunning, and 0.98 once the runner's own steals are added back. Marginal gain in the forecast: 0.00 wins (interval −0.03 to +0.03).
- **The "base ahead is open" idea is only weakly supported.** Estimated from data, the slot weights come out nearly equal, and the slot-weighted version correlates 0.999 with a plain equal split.
- **The batter's extra production with a given runner on is not usable.** It is large, barely repeats (split-half r = 0.08), and is mostly a measure of who bats behind the runner. Adding it made forecasts slightly worse (+0.03 wins of error).
- **The predictive version still beats rWAR significantly and still does not beat fWAR significantly.** Nothing here moves that.

### 9.2 Method

Every play with at least one runner on has a leftover, in runs (change in run expectancy). It is split into two layers so each can be tested alone.

- **Advancement layer:** the play's value minus the usual value of that event in that base-out state. The event (single, ground out, wild pitch) is taken as given; this is what the runners and the defence did with it. It includes other runners moving up, wild pitches, passed balls, balks, errors and rushed throws.
- **Batter layer:** the usual value of the batter's event minus what this batter is expected to produce in this base-out state. His expectation comes from his own season with the bases empty, regressed by 100 plate appearances, so no runner and not this plate appearance is in his baseline.

**Double counting.** A runner's own steals, caught stealings and pickoffs are kept out of the leftover and reported separately as "steals". On a play that is both a plate appearance and a steal (strikeout plus stolen base), the advancement leftover is dropped rather than shared.

**Units.** I report runs, not raw bases. Retrosheet blanks the runners when an inning ends, so a raw base count is ill-defined on third-out plays; runs avoid that and are what WAR needs. As a rough guide, one extra base for a runner is worth about 0.2 to 0.25 runs.

**Slot weights, estimated, not chosen.** Five slots: on first with second open, on first with second occupied, on second with third open, on second with third occupied, on third. On training seasons (1998–2014) the play's leftover is regressed on the quality of the runner in each slot, where a runner's quality is his own equal-split advancement rate in his other training seasons. A second regression on sprint speed (2016–2025) checks the answer from outside. A play's leftover is shared among the runners in proportion to their slots' weights.

### 9.3 Does the base, or the base ahead, matter?

| Slot | Advancement: coefficient on runner quality (SE) | Advancement: runs per play per ft/s of speed (SE) | Weight used |
| --- | --- | --- | --- |
| On first, second open | 1.26 (0.04) | 0.0039 (0.0002) | 1.06 |
| On first, second occupied | 1.32 (0.06) | 0.0024 (0.0003) | 1.11 |
| On second, third open | 1.14 (0.04) | 0.0040 (0.0002) | 0.96 |
| On second, third occupied | 1.20 (0.08) | 0.0048 (0.0005) | 1.01 |
| On third | 1.00 (0.05) | 0.0026 (0.0003) | 0.84 |

- By runner quality, a blocked runner shows up in the team's leftover as much as an unblocked one.
- By speed, the owner's intuition holds on first base (speed is worth about 40% less with second occupied) but not on second.
- Either way the weights are close to equal, so how the leftover is shared barely matters.

### 9.4 Reliability and size

Regulars are players with 250+ runner-plays in a season (median 361). Split-half and season-to-season figures are on held-out seasons, 2015–2025.

| Layer | SD, runs per season | 5th to 95th percentile | Split-half r | Season-to-season r | Career odd/even r | r with sprint speed (season / career) |
| --- | --- | --- | --- | --- | --- | --- |
| Advancement presence, slot-weighted | 3.0 | −4.6 to +5.3 | 0.16 | 0.33 | 0.65 | 0.45 / 0.62 |
| Advancement, equal split | 3.0 | −4.6 to +5.2 | 0.16 | 0.33 | 0.65 | 0.45 / 0.62 |
| Batter layer | 9.7 | −14.1 to +17.5 | 0.08 | 0.09 | 0.20 | 0.06 / 0.17 |
| Presence total | 10.3 | −15.1 to +18.6 | 0.10 | 0.13 | 0.32 | 0.18 / 0.38 |
| Own steals, caught stealing, pickoffs | 1.4 | −1.8 to +2.5 | 0.15 | 0.22 | 0.53 | 0.21 / 0.38 |

Samples: 1,900 player-seasons for split-half, 1,081 season pairs, 320 careers, 201 careers with speed data.

**Is it beyond what the model already had?**

| Comparison | r |
| --- | --- |
| Advancement presence vs all baserunning in the model | 0.90 |
| Advancement presence + steals vs all baserunning in the model | 0.98 |
| Advancement presence vs extra bases on errors (the earlier pressure test) | 0.46 |
| Batter layer vs all baserunning in the model | 0.09 |

This season's baserunning explains 16.6% of next season's baserunning rate; adding both presence layers raises that to 16.7%.

**The batter layer has a real-looking signal that I do not trust.** With a faster runner on first and second open, batters beat their bases-empty norm by 0.003 runs per plate appearance per ft/s (SE 0.0008). But the career leaderboard for this layer is leadoff men with good hitters behind them at the top (Damon, Jeter, Kinsler) and National League catchers who batted in front of the pitcher at the bottom (Molina, A.J. Ellis, Snyder). That is batting order, not presence.

### 9.5 Value in the predictive version

Three hitter variants; pitchers unchanged.
- **A:** as in section 4, all baserunning split equally among runners.
- **E:** steals on their own, plus slot-weighted advancement presence.
- **F:** E plus the batter layer.

Fitted carry-over weights (training seasons): steals 1.01, advancement presence 0.47, batter layer 0.10. Version A's single baserunning weight was 0.53.

Next-season team expected wins, held out, error in wins per 162 (intervals are paired differences):

| Target | Ahead | rWAR | fWAR | A | E | E vs A | F vs A | E vs rWAR | E vs fWAR |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BaseRuns | 1 | 8.44 | 7.93 | 7.72 | 7.72 | +0.00 (−0.03, +0.03) | +0.03 (−0.01, +0.07) | −0.71 (−1.06, −0.38) | −0.20 (−0.47, +0.06) |
| Third-order style | 1 | 8.11 | 7.72 | 7.47 | 7.48 | +0.00 (−0.03, +0.03) | +0.03 (−0.01, +0.07) | −0.63 (−0.97, −0.29) | −0.24 (−0.52, +0.02) |
| PythagenPat | 1 | 8.91 | 8.41 | 8.15 | 8.15 | −0.00 (−0.04, +0.03) | +0.03 (−0.02, +0.07) | −0.76 (−1.14, −0.35) | −0.26 (−0.55, +0.04) |
| BaseRuns | 2 | 10.05 | 9.61 | 9.51 | 9.51 | +0.00 (−0.03, +0.03) | +0.04 (−0.01, +0.08) | −0.54 (−0.87, −0.23) | −0.10 (−0.39, +0.17) |
| Third-order style | 2 | 9.76 | 9.38 | 9.23 | 9.23 | +0.00 (−0.03, +0.03) | +0.04 (−0.01, +0.09) | −0.54 (−0.86, −0.21) | −0.15 (−0.45, +0.12) |
| PythagenPat | 2 | 10.94 | 10.55 | 10.43 | 10.44 | +0.01 (−0.02, +0.04) | +0.05 (−0.00, +0.10) | −0.50 (−0.84, −0.16) | −0.11 (−0.41, +0.17) |

Next-season player WAR, position players with 400+ PA both seasons (858 pairs): E minus A is −0.001 (−0.005, +0.003) whether next season is measured as rWAR, fWAR or ours. E against rWAR and fWAR is unchanged from section 4.2: a tie.

### 9.6 Sanity check: who lands where

Career advancement presence, 1998–2025, minimum 1,500 runner-plays, in runs above an average runner.

- **Top by total:** Elvis Andrus +79, Juan Pierre +66, Ian Kinsler +56, Chone Figgins +55, Rafael Furcal +53, Jimmy Rollins +52, José Reyes +45, Derek Jeter +41, Ray Durham +41, Shane Victorino +39.
- **Bottom by total:** Paul Konerko −62, Yadier Molina −59, Jim Thome −53, Victor Martinez −52, David Ortiz −52, Prince Fielder −49, Miguel Cabrera −47, Joey Votto −43, Adrian Gonzalez −43, Brian McCann −41.
- **Top by rate (runs per 300 runner-plays):** Figgins 4.6, Pokey Reese 4.5, Andrus 4.3, Jarrod Dyson 4.3, Tom Goodwin 4.2, Emilio Bonifacio 4.1, Billy Hamilton 3.8, Ben Revere 3.6.
- **Bottom by rate:** A.J. Ellis −3.8, Chris Snyder −3.6, Justin Smoak −3.3, Wilson Ramos −3.3, Billy Butler −3.3, Kendrys Morales −3.3.

**Pete Crow-Armstrong:**

| Season | Runner-plays | Advancement presence (percentile) | Batter layer | Own steals (percentile) |
| --- | --- | --- | --- | --- |
| 2023 | 24 | +0.2 (too few to rank) | −0.9 | −0.9 |
| 2024 | 211 | 0.0 (52nd) | +0.8 | +2.1 (98th) |
| 2025 | 318 | +3.7 (92nd) | +5.9 | −0.5 (25th) |

His 2025 is what the owner described: top-decile advancement presence, worth about 4 runs. His 2024 value came from steals instead. The low 2025 steals figure is a net of steals against caught stealings and pickoffs, so it is worth a second look before anyone quotes it.

### 9.7 Caveats

- **The slot weights are in-sample for one check.** The quality-based weights use training seasons only; the speed-based check uses 2016–2025 because sprint speed does not exist earlier.
- **The batter layer is confounded by batting order,** as shown above, and no control for the opposing pitcher was applied. Treat its numbers as an upper bound on a real effect.
- **No lead-distance, jump or pitch-selection data.** Whether a runner changes what the pitcher throws cannot be seen in Retrosheet.
- **Dropping the leftover on strikeout-plus-steal plays** loses a small amount of real advancement.
- **Same general caveats as section 6:** fWAR is second-hand and ends in 2023, next season's playing time is taken as known, intervals are uncorrected for multiple comparisons.

### 9.8 What it means for the product

Show it. It is a good, legible stat: "runs his team gained beyond the usual while he was on base", with steals beside it. It is already inside both WAR versions as baserunning, so it needs no new weight and it will not change a forecast.

**Files:** `poc/war/presence.py`, `poc/war/presence_eval.py`; tables `poc/war/results/r1_presence_slot_weights.json`, `r2_presence_reliability.csv`, `r3_presence_leaderboard.csv` (our metric only, no rWAR or fWAR values), `r4_presence_team_prediction.csv`, `r5_presence_player_prediction.csv`, `r6_presence_summary.json`. One small change to `evaluate_team.py` lets the paired comparison include version A.

### 9.9 Dropped: a with-or-without-you study

A with-or-without-you study was considered and dropped at the owner's request, because the result would depend mostly on how deep each team's bench is.
