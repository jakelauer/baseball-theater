# A better WAR? What the evidence says

Research proof of concept, 2026-11-30. Code and result tables are beside this file (`poc/war/`). Nothing here is wired into the product.

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## 1. The verdict

**The question, in the owner's words:** WAR is reflective, not predictive. It should be better than the others at attribution, so that a group of players' WAR "predicts" their team's record. The only measure of success is a team's expected wins from its own performance; no other WAR is used as a yardstick.

**The answer: partly.**

- **Against the two sites' designs, yes, and significantly.** On a test where the WAR cannot match the target by arithmetic, our full-credit WAR adds up to team expected wins better than both designs, by a small margin (about 0.24 wins of error in 9.2). A version that weights each component by how much it carries over does much better (about 1.05 wins).
- **Against the two sites' real published numbers, not established.** Those numbers cannot be put through that test. In the one non-circular test they can enter (last seasons' WAR against this season's expected wins), the weighted version beats Baseball-Reference significantly and is ahead of FanGraphs without significance. The full-credit version does not beat FanGraphs there.
- **Against real wins in aggregate, no.** Pooled over all teams, both sites are better calibrated than ours. Our totals spread teams too far apart in recent seasons.

**What the tests say about where credit belongs:**

| Question | Answer on the non-circular test |
| --- | --- |
| Count balls in play for pitchers and fielders (not just strikeouts, walks, homers)? | Yes. Helps significantly. |
| Count the base-out situation (RE24)? | No. No better than leaving it out. |
| Count timing and clutch (WPA)? | No. Makes team totals worse, significantly. |
| Give relievers leverage credit? | No measurable effect. |
| Credit forced errors and extra bases to the runner rather than the batter? | No difference at all. |
| Credit baserunning to anyone? | No measurable effect on team totals. |
| How to split balls in play between pitcher and fielders? | Fielders must get something; beyond that the split does not matter. |

**Earlier conclusions that change.**
- "Clutch was dismissed because it does not repeat" was the wrong reason for a reflective number. The right test is whether crediting it makes team totals add up. It does not: it makes them worse. Same conclusion, different and better grounds.
- "The headline is forecasting, and we fall just short of FanGraphs" is withdrawn as the headline. Forecasting is appendix A.
- "Pitchers clear the bar against both sites" is withdrawn. That evidence used the sites' own WAR as the target, which the owner has ruled out.
- The first pass's "context WAR beats both sites on real wins" was arithmetic plus luck, as the owner suspected. It does not survive.

## 2. How the two sites build WAR today

Both share a frame: runs above an average player, by component, plus an allowance for being better than a freely available "replacement" player, converted to wins.

| Component | Baseball-Reference (rWAR) | FanGraphs (fWAR) |
| --- | --- | --- |
| Batting | Linear weights (wRAA from wOBA), pitchers left out of the league average; reaching on error counted; park-adjusted | Linear weights (wRAA), park and league adjusted |
| Double plays | Separate component, relative to opportunities | Inside baserunning (wGDP) |
| Baserunning | Steals and caught stealing, plus advances on hits and outs | wSB + UBR (BsR) |
| Fielding | Defensive Runs Saved from 2003, Total Zone before | UZR, then Statcast OAA-based runs; catcher framing included |
| Positional adjustment | Per 1,350 innings: C +9, SS +7 … 1B −9.5, DH −15 | Per 162 games: C +12.5, SS +7.5, 2B/3B/CF +2.5, LF/RF −7.5, 1B −12.5, DH −17.5 |
| Pitching | Runs allowed, against an average pitcher facing the same opponents, parks and defence: `xRA_def = (pitcher's BIP / team BIP) × team defensive runs saved` | FIP: strikeouts, walks, hit batters, home runs, infield flies. Balls in play and sequencing left out |
| Starter/reliever | Average shifted by 0.1125 runs per game | Different replacement levels (.380 starters, .470 relievers) |
| Reliever leverage | `WAA × (1 + leverage at entry) / 2` | Same idea, `(1 + gmLI) / 2` |
| Runs to wins | PythagenPat, exponent `(runs per game)^0.285`, per player | League runs-per-win each season, `9 × (runs per inning) × 1.5 + 3` |
| Replacement level | .294 winning percentage, 1,000 WAR per 2,430 games; 59% position players, 41% pitchers | Same 1,000 WAR; 57% / 43% |

**Known criticisms.**
- **Pitching is where they disagree most.** fWAR ignores balls in play and sequencing; rWAR counts all of it, then removes team fielding using a metric with its own error.
- **Fielding metrics are noisy** and disagree with each other (Jensen, Shirley and Wyner 2009).
- **Context is ignored except for relievers.** Bill James (2017, "Judge and Altuve") argued WAR should be tied to real wins; Tango and others replied that timing is mostly not the player's doing.
- **No uncertainty is published.** openWAR (Baumer, Jensen and Matthews 2015) showed how.
- **Replacement level and positional adjustments are conventions.**

**Sources.**
- Baseball-Reference's pages were fetched and read: `baseball-reference.com/about/war_explained.shtml`, `…_pitch`, `…_position`, `…_runs_to_wins`, `…_wraa`, `…_comparison`.
- FanGraphs could not be reached, so its column is from its Library as I know it (`library.fangraphs.com/misc/war/` and its position-player, pitcher and FIP pages) and was **not re-read**.
- Cited from memory, not re-fetched: Tango, Lichtman and Dolphin, _The Book_ (2007); McCracken (2001); Tippett (2003); Sean Smith's Total Zone (2008); Smyth's BaseRuns and the Smyth/Patriot PythagenPat; Baumer, Jensen and Matthews (2015), _JQAS_ 11(2); Jensen, Shirley and Wyner (2009), _Annals of Applied Statistics_ 3(2).

## 3. What was built

Everything is computed from Retrosheet play-by-play for 1998–2025 (5.3 million plays), so the site could reproduce it from the play-by-play it already ingests.

### 3.1 Valuing a play

For each season, from that season's own plays:
- **Run expectancy** `RE(s)` for the 24 base-out states. A play is worth `dRE = RE(after) − RE(before) + runs scored`.
- **Win expectancy** from a Markov model of the season's runs-to-end-of-inning distributions. It knows seven-inning doubleheaders and the extra-inning runner. A play is worth `dWE`.
- **Linear weight** of an event: its average `dRE` that season, whatever the state.

### 3.2 Who gets the credit

- **Batter:** the event's value.
- **Runners:** what the play was worth beyond the usual for that event in that state, plus steals, pickoffs and advances on errors.
- **Pitcher:** all of strikeouts, walks, hit batters and home runs; on a ball in play, the usual value of the batted-ball type he allowed.
- **The pot:** what a ball in play was worth beyond its type. Fielders collectively get `φ ×` the team's pot; pitchers keep the rest. `φ = 0.465` (interval 0.30 to 0.61), estimated on 1998–2014.
- **Individual fielders:** a plays-made rating without ball locations (the Total Zone idea), scaled so a team's fielders add up to exactly their share of the pot.
- **Steals:** half pitcher, half catcher. No pitch framing.
- **Conventions kept:** positional adjustment and replacement level (1,000 WAR, 57/43), with one fitted runs-to-wins scale `κ = 0.93`.

### 3.3 The versions tested

| Version | What it counts |
| --- | --- |
| fWAR's design (replica) | Events at average value; pitchers get strikeouts, walks, homers only; fielders get their full plays-made rating |
| rWAR's design (replica) | Events at average value for batters; pitchers get all runs, less the team's fielding |
| **Ours, sequencing-neutral** | Every event at average value on both sides of the ball, balls in play included, pot shared by `φ` |
| Ours, context (RE24) | Adds the base-out situation each event came in |
| Ours, context + timing | Adds half or all of `WPA − (average win value of the RE24)` |
| **Ours, carry-over weighted** | Sequencing-neutral components, each multiplied by a weight fitted on 1998–2014: how much of it shows up in the player's value the next season |

Carry-over weights, for reference: hitter strikeouts 0.50, walks 0.92, home runs 0.61, balls in play 0.37, reached on error 0.37, baserunning 0.53, fielding 0.30; pitcher strikeouts 0.95, walks 0.53, home runs 0.26, batted-ball type 0.20, ball-in-play results 0.13.

The weighted version is not a pure record of what happened: it deliberately discounts what tends not to last. It is included because it turns out to add up best.

## 4. Evidence

### 4.1 The target, and why

**Primary target: BaseRuns expected wins.** Take the team's batting line and the batting line its pitchers allowed; BaseRuns gives the runs those lines normally produce; PythagenPat turns runs into a win percentage. It strips two kinds of luck the owner named: the order hits came in, and the turning of runs into wins.

**Secondary target:** PythagenPat on the team's real runs, which keeps sequencing luck.

**Real wins** are used only pooled over all teams (4.5), or as a labelled secondary column.

The target changed twice at the owner's direction: from real wins to expected wins, then from forecasting to attribution with no WAR allowed as a yardstick.

### 4.2 The circularity problem

A WAR built from play-by-play and a target built from the same games share arithmetic.
- A WAR that counts balls in play at average value is nearly BaseRuns in different clothes.
- A WAR built on RE24 sums to the team's run differential, which is PythagenPat's input.
- A WAR built on WPA sums to real wins.

Each would "win" against its own target without attributing anything well. Section 4.6 shows exactly this.

### 4.3 The headline test: other-half reconstruction

**Design.**
1. Deal each season's games at random into two halves.
2. Compute every player's WAR from half A only.
3. Multiply his rate by the playing time he had in half B, and sum by team.
4. Compare with the team's expected wins in half B.
5. Swap the halves. Repeat for six random splits.

Fitted on 1998–2014 only: a ballast pulling half-season rates toward replacement level, and one intercept and two slopes per version. Scored on 2015–2025 (2020 left out): 300 team-seasons. Errors are wins per 162; intervals are 95% bootstrap over team-seasons.

**Why it is not arithmetic, system by system.**
- **Ours (all versions):** half B's events are not in the WAR. A version only scores well if what it credited to these players in half A is what the same players then produced in half B.
- **fWAR's and rWAR's designs:** the same, because the replicas are built from the same half A. No design shares events with the target.
- **What is still shared:** the team. Its park, defence and teammates are the same in both halves. So a version that counts balls in play can do well partly because the team's defence persists. That is a property of the team's players, so it is fair, but it means the test cannot say which player owns it.
- **What the test rewards:** things that carry from one set of games to another. That is unavoidable in any non-circular design, and it is why the weighted version does well.

**The real rWAR and fWAR cannot be recomputed on half a season.** Their designs stand in for them here. The real numbers appear in 4.5, 4.6 and appendix A.

**Result. Target: BaseRuns expected wins in the other half.**

| Version | Error | vs fWAR's design | vs rWAR's design |
| --- | --- | --- | --- |
| fWAR's design | 9.21 | | −0.01 (−0.15, +0.13) |
| rWAR's design | 9.23 | +0.01 (−0.13, +0.15) | |
| **Ours, sequencing-neutral** | 8.98 | **−0.23 (−0.36, −0.10)** | **−0.25 (−0.33, −0.16)** |
| **Ours, carry-over weighted** | 8.17 | **−1.05 (−1.23, −0.87)** | **−1.06 (−1.23, −0.89)** |
| Ours, context (RE24) | 9.27 | +0.06 (−0.10, +0.21) | +0.04 (−0.03, +0.11) |
| Ours, context + reliever leverage | 9.30 | +0.09 (−0.07, +0.25) | +0.07 (+0.00, +0.14) |
| Ours, context + half timing | 9.40 | +0.19 (+0.01, +0.36) | +0.17 (+0.07, +0.28) |
| Ours, context + full timing (WPA) | 9.69 | +0.48 (+0.26, +0.69) | +0.46 (+0.29, +0.64) |

**Same test, secondary targets.**

| Version | PythagenPat, other half | Real wins, other half (secondary) |
| --- | --- | --- |
| fWAR's design | 10.18 | 10.65 |
| rWAR's design | 10.10 | 10.51 |
| Ours, sequencing-neutral | 9.92; −0.26 (−0.40, −0.11) and −0.18 (−0.27, −0.09) | 10.39; −0.25 (−0.40, −0.10) and −0.11 (−0.22, −0.01) |
| Ours, carry-over weighted | 9.26; −0.92 (−1.11, −0.74) and −0.85 (−1.01, −0.68) | 9.92; −0.72 (−0.92, −0.51) and −0.58 (−0.78, −0.39) |
| Ours, context (RE24) | 10.18 | 10.56 |
| Ours, context + full timing | 10.66 | 10.91 |

(In each cell the two differences are against fWAR's design, then rWAR's.)

**Reading it.**
- The errors are large because half a season is a small sample for both sides of the comparison. Differences between versions are what matter.
- Both of ours beat both designs with intervals excluding zero, on all three targets.
- The sequencing-neutral margin is small. The weighted margin is four times larger.
- Context adds nothing. Timing subtracts.

### 4.4 Where credit belongs: one change at a time

Same test, BaseRuns target. Each row changes one thing about the sequencing-neutral version (or the context version, where stated) and reports the change in error.

| Change | Error | vs sequencing-neutral (8.98) |
| --- | --- | --- |
| Nobody credited for baserunning | 8.96 | −0.02 (−0.06, +0.03) |
| Fielders get their full plays-made rating | 8.98 | −0.00 (−0.02, +0.02) |
| Fielders' share of the pot = 1.0 | 9.04 | +0.01 (−0.02, +0.03) |
| Fielders' share of the pot = 0 | 9.10 | +0.06 (+0.04, +0.09) |
| Fielders get nothing; pitcher keeps every ball in play | 9.03 | +0.05 (+0.03, +0.07) |
| Neutral batting with sequencing-neutral pitching | 9.11 | +0.13 (+0.08, +0.18) |
| Sequencing-neutral batting with FIP pitching | 9.14 | +0.16 (+0.03, +0.27) |

(The two fielders'-share rows were run on three of the six splits, so their errors are not on quite the same footing as the others; their paired differences are.)

| Change to the context version (9.27) | Error | Difference |
| --- | --- | --- |
| Batter gets the whole play; runners get only steals and the like | 9.27 | 0.00 |

**Reading it, component by component.**
- **Clutch, timing and context.** Crediting them does not make team totals add up better in other games; timing makes them worse. Whoever "created" those runs, the credit does not travel with the players.
- **Pressure, forced errors and runner presence.** Moving the credit from batter to runner changes nothing, and removing baserunning credit altogether changes nothing measurable. The effect is real at player level (appendix B), but at about ±3 runs a season it is too small for team totals to see. The owner's base-ahead weighting was tested at player level only (appendix B): the estimated weights came out nearly equal.
- **Pitcher/defence split.** Fielders must get some credit for balls in play (zero is significantly worse). Whether they get half or all of the pot makes no difference.
- **Balls in play for pitchers.** Counting them beats FIP-only pitching. This is the main reason our full-credit version beats fWAR's design.
- **Reliever leverage.** No measurable effect.
- **Not tested:** the steals split between pitcher and catcher, and catcher framing (no pitch-location data in Retrosheet).
- **Cannot be tested with team totals:** replacement level and positional adjustments. They move credit between players on a team but leave every team's total almost unchanged.

### 4.5 Real wins, pooled over all teams

Across team-seasons, how does (replacement wins + summed WAR) line up with real wins? Luck averages out when teams are pooled into ten bins by predicted wins. Full seasons; real rWAR and fWAR.

| System, 2015–2023 held out (240 team-seasons) | Slope of real on predicted | Error of bin means (wins) | Gap in top bin |
| --- | --- | --- | --- |
| rWAR (real) | 0.98 (0.93, 1.03) | 0.80 | +1.6 |
| fWAR (real) | 0.96 (0.91, 1.02) | 1.15 | +1.4 |
| Ours, sequencing-neutral, as built (scale 0.93) | 0.89 (0.84, 0.93) | 1.95 | +4.3 |
| Ours, scale refitted each year on the previous eight seasons | 0.94 (0.89, 0.98) | 1.41 | +2.7 |
| Ours, flat 10 runs per win, no scale | 0.86 (0.82, 0.90) | 2.28 | +4.6 |
| Ours, FanGraphs' runs-per-win formula, no scale | 0.84 (0.80, 0.89) | 2.56 | +5.6 |
| Ours, PythagenPat runs per win, no scale | 0.83 (0.78, 0.87) | 2.79 | +6.0 |

On 1998–2014 the picture was different: fWAR 1.00, ours as built 0.97, rWAR 0.94.

**Reading it. This is a loss for ours.**
- Our totals stretch good and bad teams too far apart in recent seasons, by about four wins at the top.
- The runs-to-wins scale is the component that matters here, and no off-the-shelf rule fixes it. The fitted scale has drifted from 0.92 (2014) to 0.86 (2023).
- Refitting the scale each year on past seasons closes about half the gap. Both sites are still better calibrated.
- Likely causes, not yet tested: per-plate-appearance baselines (good teams bat in fewer half innings), and no opponent-strength adjustment for players.

### 4.6 Same games, same season (partly circular; for completeness)

Replacement wins plus summed WAR against the same season's expected wins, each system calibrated on training seasons. The real rWAR and fWAR compete here. 240 held-out team-seasons.

| Error against → | BaseRuns | Third-order style | PythagenPat |
| --- | --- | --- | --- |
| rWAR (real) | 3.95 | 3.84 | 3.54 |
| fWAR (real) | 3.10 | 3.46 | 4.07 |
| Ours, sequencing-neutral | 1.82 | 2.26 | 2.75 |
| Ours, carry-over weighted | 2.71 | 2.88 | 3.87 |
| Ours, context (RE24) | 3.05 | 3.22 | 0.88 |
| Ours, context + full timing | 4.85 | 4.91 | 4.29 |

**Do not read the 1.82 or the 0.88 as attribution.** Sequencing-neutral shares its events with BaseRuns, and RE24 sums to run differential. What can be read: the context version is no better than fWAR on the luck-stripped targets (−0.05, interval −0.39 to +0.29, on BaseRuns), and timing is worse than both sites.

## 5. Which version, then

| | Sequencing-neutral (full credit) | Carry-over weighted |
| --- | --- | --- |
| What it is | A record of what each player's plays were worth, order of events removed | The same record with each component discounted by how much of it lasts |
| Is it "reflective"? | Yes | Only partly. It is closer to "how good was he" than "what did he do" |
| Other-half test vs both designs | Better by about 0.24, significant | Better by about 1.05, significant |
| Scale | Familiar WAR scale | Compressed toward average |
| Risk | Margin is small; not shown against the real site numbers | Not what most people mean by WAR |

If the product wants one reflective number, the sequencing-neutral version is the defensible one, with the honest claim "adds up better than either site's design, by a little". If it wants the number whose team totals best match team quality, that is the weighted version, and it should be labelled as something other than plain WAR.

## 6. Caveats

1. **The headline compares designs, not the sites' published numbers.** My replicas lack things the real ones have (FanGraphs' infield-fly credit, Statcast fielding and framing; Baseball-Reference's DRS and opponent adjustments). The real numbers might do better than their replicas.
2. **fWAR is second-hand.** `fangraphs.com` answered with a Cloudflare challenge; it was not worked around. fWAR comes from Neil Paine's public JEFFBAGWELL file (through 2023). Position-player fWAR is recovered as `2 × (his average of the two sites) − rWAR`; spot checks matched known values.
3. **A split test rewards what carries across games.** A reflective purist can fairly say that is still a kind of prediction. No non-circular test avoids it.
4. **The two halves share the team's park, defence and teammates.**
5. **The other-half test takes half B's playing time as known.**
6. **Our totals are over-spread in recent seasons** (4.5). This must be fixed before anything ships.
7. **Fielding is crude:** no ball locations, no framing, steals split half and half by assumption.
8. **Many comparisons, uncorrected intervals.** The versions and alternatives in 4.3 and 4.4 were fixed before the split test was run, but after several earlier passes over the same held-out seasons under different framings.
9. **Not replicated.** One analyst, one implementation, no code review, no tests, no subagents.
10. **The on/off (with-or-without-you) study** was considered and dropped at the owner's request, because the result would depend mostly on how deep each team's bench is.

## 7. What it would take to productionize

**To make the claim against the real site numbers.** Get FanGraphs and Baseball-Reference data at game level, by licence or permission, so their real WAR can be put through the other-half test. Without that the claim stays "better than their designs".

**To fix calibration.** Refit the runs-to-wins scale yearly; test half-inning-aware baselines and an opponent-strength adjustment.

**To improve attribution further.** Statcast OAA and catcher framing in place of the location-free fielding.

**Data the site would need.**

| Data | Source | How often |
| --- | --- | --- |
| Play-by-play with base-out state, runners, fielders | The MLB feed the site already ingests | Nightly in season |
| Run-expectancy and linear-weight tables | Derived from the above | Nightly, blended with the prior season early in the year |
| Park factors | Derived, three-season | Nightly; settled yearly |
| Runs-to-wins scale, `φ`, carry-over weights | Refit on completed seasons | Once a year, off-season |
| OAA, framing, sprint speed | Baseball Savant leaderboard exports | Weekly is enough |
| Historical validation | Retrosheet's yearly release | Yearly |

**Engineering.**
- The calculation is pure arithmetic over plays and would be one set of tested functions in `packages/domain` (ADR-025).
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
python3 predictive.py            # carry-over weights
python3 attribution.py           # sections 4.3-4.5 (about 40 minutes)
python3 evaluate_predict.py      # section 4.6 and appendix A
python3 presence.py && python3 presence_eval.py   # appendix B
```

Result tables in `results/`:
- `a1_split__bsr.csv`, `a1_split__pyth.csv`, `a1_split__real.csv` (4.3, 4.4)
- `a2_real_wins_aggregate.csv` (4.5)
- `e1_same_season__*.csv` (4.6)
- `e2_predict__*.csv` (appendix A)
- `r1`–`r4`, `r6` (appendix B)
- `c3_predictive_weights.json`, `phi.json`, `kappa.json`

**Hosts.** Reached: `retrosheet.org` (`/downloads/` only), `baseball-reference.com` (published WAR data files and six methodology pages), `raw.githubusercontent.com`, `baseballsavant.mlb.com` (leaderboard CSVs). Refused: `fangraphs.com` (HTTP 403). Every request used the `BaseballTheater (+https://baseball.theater/about)` user agent. No third-party data file is committed.

## Appendix A. A different question: forecasting next season

This is not the owner's question. It is kept because it is the only non-circular test the **real** rWAR and fWAR can enter: last seasons' WAR cannot share arithmetic with this season's games.

Each system's player WAR from the previous three seasons (weighted 5/4/3, with ballast tuned on training seasons) is multiplied by the playing time the player really got, summed by team, and scored against the team's expected wins. 180 held-out team-seasons one season ahead, 150 two seasons ahead.

| Target | Ahead | rWAR | fWAR | Ours, weighted | vs rWAR | vs fWAR |
| --- | --- | --- | --- | --- | --- | --- |
| BaseRuns expected wins | 1 | 8.44 | 7.93 | 7.72 | −0.72 (−1.04, −0.36) | −0.21 (−0.48, +0.06) |
| Third-order style | 1 | 8.11 | 7.72 | 7.47 | −0.63 (−0.99, −0.29) | −0.24 (−0.50, +0.03) |
| PythagenPat | 1 | 8.91 | 8.41 | 8.15 | −0.76 (−1.13, −0.36) | −0.26 (−0.55, +0.04) |
| BaseRuns expected wins | 2 | 10.05 | 9.61 | 9.51 | −0.54 (−0.88, −0.19) | −0.11 (−0.40, +0.18) |
| Third-order style | 2 | 9.76 | 9.38 | 9.23 | −0.54 (−0.89, −0.19) | −0.16 (−0.45, +0.14) |
| PythagenPat | 2 | 10.94 | 10.55 | 10.43 | −0.51 (−0.86, −0.16) | −0.12 (−0.42, +0.16) |

Our sequencing-neutral version, one season ahead on BaseRuns: 8.23, which is −0.21 (−0.47, +0.06) against rWAR and +0.30 (+0.03, +0.56) against fWAR. So the full-credit version is worse than the real fWAR here, while beating fWAR's design in the other-half test. The difference is the horizon: within a season a team's ball-in-play results persist; across seasons they mostly do not.

## Appendix B. Runner presence and forced errors, at player level

The owner's idea: credit a runner with what his team gains beyond the usual while he is on base, weighted by which base he is on and whether the base ahead is open.

- **Method.** Each play's leftover (its value minus the usual value of that event in that base-out state) is shared among the runners on base. Slot weights were estimated on 1998–2014 by regressing the leftover on the quality of the runner in each slot. The runner's own steals are kept separate so nothing is counted twice.
- **It is a real, speed-linked trait.** Career odd seasons against even seasons r = 0.65; r = 0.62 with Statcast sprint speed over a career.
- **Size.** One standard deviation is 3.0 runs a season; 5th to 95th percentile −4.6 to +5.3.
- **The base-ahead idea is weakly supported.** Estimated weights are nearly equal (0.84 to 1.11). Speed matters about 40% less on first with second occupied, but not less on second with third occupied.
- **It was already in the model.** It correlates 0.98 with the existing baserunning component plus steals.
- **For attribution it makes no measurable difference** (section 4.4).
- **Forced errors alone** (reaching on error, extra bases on errors) are about ±1.3 runs a season each.
- **A "batter does better with this runner on" layer** was tested and is mostly batting order: leadoff men with good hitters behind them at the top, catchers who batted in front of the pitcher at the bottom.
- **Sanity check.** Career leaders: Elvis Andrus, Juan Pierre, Ian Kinsler, Chone Figgins, Rafael Furcal. Trailers: Paul Konerko, Yadier Molina, Jim Thome, Victor Martinez, David Ortiz. Pete Crow-Armstrong's 2025 is 92nd percentile, about +3.7 runs.

## Appendix C. Other findings that stand

- **Replacement level.** An empirical estimate depends almost entirely on how the fringe-player pool is defined (position players −2.2 to −0.9 wins per 600 PA; convention −1.9). The data cannot improve on the convention, and team totals cannot test it.
- **Team fielding metrics.** A team's summed DRS shows up in its ball-in-play results at 0.84 runs per run (0.74, 0.93); Statcast OAA at 1.14 (0.90, 1.37). OAA is the fielding input to use.
- **Clutch reliability,** for the record: split-half r is −0.01 for hitters and 0.01 for pitchers.
