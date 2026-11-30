# Unexplained value 1: team-level residuals as leads

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

I took every team-season 1998-2025 (810 without 2020), rebuilt v2's per-stint team totals from its own rows (they match war-v2: 2.02 / 2.85 / 4.90), and split actual wins minus credited wins into five exact layers. Then I screened 89 candidates against 10 residuals (890 pairs; fit 1998-2014, confirm 2015-2025) and tested seven theories.

- **Most of every miss is game-sampling noise.** Resampling a team's own games: 87% of the miss against actual wins, 85% against real-runs expected wins, 57% against the neutral BaseRuns+ target.
- **One real uncredited value source found.** v2 credits hitters and runners for double plays and runner advancement beyond the usual, but **credits no defender with the mirror**. It is 11 runs (SD) per team-season, zero-sum across the league. Against the real-runs residual its slope is 0.97 (0.77, 1.16) in the fit era and 0.84 (0.55, 1.12) held out: a true missing mirror. It removes 15% (9, 21) and 9% (1, 16) of that residual, about 30% of the part above the noise floor.
- **Much of the "structure" is the yardstick's.** BaseRuns+ ignores advancement and treats all outs alike. A fifth of its "offence sequencing luck" is baserunning v2 already credits.
- **Bullpen deployment explains about 6% of actual-minus-Pythagorean**, roughly all that the noise floor leaves there.
- **Over-spread (slope 0.91):** three quarters is runs-to-wins drift, not credit.
- **Nulls:** lineup order, travel, rest, weather, roof, altitude, platooning, run-scoring synergy. Roster stability is confounded by reverse causation.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| T1 Defence mirror: double plays turned and advancement allowed are credited to nobody | supported | Slope against the real-runs residual 0.97 (0.77, 1.16) fit, 0.84 (0.55, 1.12) confirm. Miss against neutral Pythag on real runs 2.92 → 2.69 and 2.85 → 2.72 (−0.13; −0.25, −0.02) |
| T2 Part of the residual is the yardstick's blind spot, not a missing credit | supported | Own advancement leftover explains 21% (15, 26) / 11% (2, 20) of "offence sequencing luck". Style terms explain 34% (25, 43) of the BaseRuns+ residual but 4% (0, 9) of the real-runs one |
| T3 Bullpen deployment and quality explain actual minus Pythagorean | supported, small | Four bullpen terms: 6.1% (3.1, 9.0) held out; alignment alone, nothing fitted, 1.6% (−0.1, 3.2) |
| T4 Roster stability / depth is uncredited value | inconclusive (reverse causation) | 6.9% (2.5, 11.0) of the actual-wins residual held out, but first-half bad luck predicts later churn (r −0.16; −0.26, −0.05) since 2015 |
| T5 Run-scoring synergy (events are not linear) | refuted | The exact term is 0.18 wins SD; it removes −2% of the residual and none of the over-spread |
| T6 Lineup order beats BaseRuns | refuted | −0.6% (−1.2, +0.1) of the offence sequencing layer held out |
| T7 Schedule, rest, travel, weather, roof, altitude | refuted | Ten candidates together: −3% to +1% held out on every layer, all intervals span 0 |
| T8 Franchise or manager effect in the residuals | inconclusive (small, unnamed) | Franchise explains 8% of the actual-wins residual (chance: 3.6%, 95th percentile 5.3%); year-to-year r 0.18; no manager ids in the data |
| R3 The over-spread is a credit problem | mostly refuted | 2015-2025 slope gap −0.088 = runs-to-wins −0.066 + credit against real runs −0.036 + context +0.014 |
| R4 Ledger gaps | one found (T1) | Position-adjustment and league-mean leaks are 0.09 wins SD. The mirror is the gap |

## Details

All numbers are wins per 162 games unless marked runs. "Fit" is 1998-2014 (510 team-seasons). "Confirm" is 2015-2025 without 2020 (300). Intervals are 95% bootstraps over team-seasons, seed 20261130. Everything is graded on the same games the credit came from; no rate is carried anywhere.

Scripts, run from the worktree root in this order (each under 2 minutes, one core):

```
nice -n 19 python3 poc/value-discovery/agents/residual-team/base.py        # per team-game v2 WAR + target ladder
nice -n 19 python3 poc/value-discovery/agents/residual-team/features.py    # 77 candidates per team-season
cd poc/value-discovery/agents/residual-team
nice -n 19 python3 structure.py     # sizes, reliability, noise floors, exact splits
nice -n 19 python3 screen.py        # 890 pairs
nice -n 19 python3 theories.py      # the seven tests
nice -n 19 python3 accounting.py    # floors after the fix, over-spread, persistence, churn check
```

Results are in `results/` (`structure.json`, `screen.csv`, `screen_survivors.csv`, `theories.json`, `accounting.json`).

### 1. The residuals, and how much of each is noise

Predicted wins = a .2942 team + v2 WAR earned in that team's games (per game rows, so per stint by construction). The targets are target-principles' own code [read: agents/target-principles/ladder.py]. The identity is exact (largest error 0.0):

actual − predicted = **L1** (actual − Pythagorean) + **L2o** + **L2d** (Pythagorean − BaseRuns+, offence and defence) + **Lctx** (BaseRuns+ − neutral: park and schedule) + **R1** (neutral BaseRuns+ − predicted).

R1 is the assignment's R1 against N2x. "R1 real-runs" is the same against N0 (neutral Pythagorean on real runs). R2 is actual − predicted.

The **noise floor** is the SD of a layer when each team's own 162 games are drawn again with replacement (200 draws; league constants, park and opponent ratings fixed). It answers: how much would this number move if the same team played the same kind of games again?

| Layer | SD | Noise floor SD | Noise share of variance | SD beyond the floor | Odd/even games r (fit, confirm) | Year to year r |
| --- | --- | --- | --- | --- | --- | --- |
| R2 actual − credited | 4.63 | 4.32 | 87% | 1.66 | 0.05, 0.13 | 0.18 (0.11, 0.25) |
| L1 actual − Pythagorean | 4.03 | 3.89 | 93% | 1.03 | −0.02, 0.08 | 0.08 (0.01, 0.15) |
| L2o offence order of events | 2.16 | 1.95 | 81% | 0.93 | 0.12, −0.01 | 0.19 |
| L2d defence order of events | 2.28 | 1.94 | 73% | 1.19 | 0.22, 0.10 | 0.21 |
| Lctx park and schedule | 1.35 | 0.88 | 42% | 1.02 | 0.83, 0.75 | 0.50 |
| R1 neutral BaseRuns+ − credited | 2.07 | 1.57 | 57% | 1.35 | 0.38, 0.24 | 0.30 (0.23, 0.37) |
| R1 real-runs (N0 − credited) | 2.89 | 2.66 | 85% | 1.13 | 0.08, 0.00 | 0.14 (0.06, 0.20) |

For scale: the binomial floor for actual wins around a team's true quality is 6.36 wins (√(162 × ¼)). The floors above are smaller because both sides of each residual come from the same games.

Reading: the only residual with a large repeatable part is R1 against BaseRuns+. Section 3 shows much of that is the yardstick.

**R1 split exactly into three pieces** (runs first, then the curve):

| Piece | RMS fit / confirm | Share of R1 variance | Odd/even r | Year to year r |
| --- | --- | --- | --- | --- |
| Offence runs gap (neutral BaseRuns+ offence − credited offence) | 1.87 / 1.69 | 52% / 46% | 0.44, 0.31 | 0.39 |
| Defence runs gap | 1.87 / 1.88 | 46% / 59% | 0.48, 0.50 | 0.47 |
| Curve shape (PythagenPat − a straight line through the same runs) | 0.57 / 0.59 | 1% / −5% | 0.36, 0.39 | 0.32 |
| Other (position adjustment, league means) | 0.09 / 0.11 | 0% | | |

By group: season explains nothing (credit is centred each season). League explains 12% of the offence gap and 16% of the defence gap with opposite signs; they cancel in R1 (0.4%). That is v2's by-league baseline against the target's whole-MLB baseline. Alignment era (pre-shift, shift, ban): no difference in any layer (R1 RMS 2.09, 1.94, 2.18).

### 2. The screen

89 candidates × 10 residuals = 890 pairs. Each is a partial correlation, with season × league means and team quality held. A pair survives only if it clears p < 5.6e-5 in the fit era (Bonferroni for 890) **and** has the same sign at p < 0.05 in the confirm era.

- 80 pairs passed the fit bar; **70 survived**; about 2 would by chance.
- 31 of the 70 are **arithmetic**: one-run record, blowout record, run dispersion, half innings not batted, home runs with men on. They are built from the same wins or runs as the layer. They describe it; they do not explain it. (Half innings not batted correlates 0.92 with R2 because a home win is a half inning not batted.)
- The 39 others are all **batting and pitching style**: double plays, ground-ball and fly-ball share, home runs, strikeouts, walks, running value, extra-inning share. Largest: defence runs gap against double plays induced per batter, r 0.68 fit, 0.74 confirm.
- **Nothing from the assignment's management list survives on R2, L1 or R1**: WAR concentration, players used, bench share, platoon share, pinch-hitting, top-of-order on-base gap, lineup stability, starter length, rotation stability, reliever innings share, back-to-back use, travel miles, time-zone shifts, off days, doubleheaders, day games, temperature, roof, altitude, interleague share, roster continuity. Fit-era |r| is under 0.14 for all of them. Bullpen alignment and bullpen quality are the nearest (0.07 to 0.19) and are tested directly below as named theories.
- Retrosheet `gameinfo` does carry temperature, wind and day/night. Travel uses park coordinates typed from memory [memory].

### 3. Theories tested

**T1. The defence mirror (the one real find).**

- *What v2 does.* On a plate-appearance play, the "leftover" is the play's run value minus the usual value of that event in that base-out state. v2 books it on the offence: double plays to the batter, advancement to batter and runners [read: agents/war-v2/s1_extras.py]. The defence is credited for events allowed at average weights, plus steals, wild pitches and passed balls [read: agents/war-v2/RESULT.md §1]. So when a shortstop turns a double play or a right fielder holds a runner at second, the hitters lose credit and **no fielder or pitcher gains it**. The run is booked once on one side and zero times on the other.
- *The term.* Minus the opponents' leftover in this team's games, in three pieces: double plays, advancement with men on, advancement with bases empty. Nothing is fitted. League sum is zero every season.
- *Size.* SD per team-season: double plays 6.1 runs, advancement 9.1, bases empty 1.7; together **11.5 runs (1.12 wins)**; 95th percentile 21 runs; largest 35. Correlation with v2's existing fielding credit: 0.12. So it is not already there under another name.
- *Test.* A component of real runs that v2 leaves out should have slope 1 against the real-runs residual.

| Against | Era | Slope on the term | Share of mean square removed | RMSE before → after (change, interval) |
| --- | --- | --- | --- | --- |
| R1 real-runs | fit | 0.97 (0.77, 1.16) | 15% (9, 21) | 2.92 → 2.69 (−0.23; −0.33, −0.13) |
| R1 real-runs | confirm | 0.84 (0.55, 1.12) | 9% (1, 16) | 2.85 → 2.72 (−0.13; −0.25, −0.02) |
| R2 actual wins | fit | 0.63 (0.33, 0.92) | 2% (−2, 6) | 4.46 → 4.42 (−0.04; −0.13, +0.05) |
| R2 actual wins | confirm | 0.87 (0.34, 1.39) | 3% (−1, 8) | 4.90 → 4.82 (−0.08; −0.20, +0.04) |
| L2d defence order of events (advancement pieces only) | fit / confirm | 1.12 / 1.11 | 20% (14, 26) / 21% (13, 28) | 2.37 → 2.12 / 2.11 → 1.88 |
| R1 BaseRuns+ (double-play piece only) | fit / confirm | 1.19 (0.88, 1.49) / 0.85 (0.46, 1.26) | 11% (6, 16) / 6% (−1, 13) | 2.09 → 1.97 / 2.02 → 1.95 |
| R1 BaseRuns+ (all three pieces) | fit / confirm | 0.34 / 0.14 | −10% / −19% | 2.09 → 2.19 / 2.02 → 2.20 |

Joint slopes against the real-runs residual: double plays 0.96 (0.59, 1.35) fit and 0.91 (0.35, 1.47) confirm; advancement 0.95 (0.66, 1.24) and 0.89 (0.48, 1.24). Both pieces behave like a true mirror in both eras.

- *Why it makes the BaseRuns+ target worse.* BaseRuns+ counts double plays but knows nothing about advancement, on either side. It files advancement under "order of events". So adding the advancement mirror moves v2 away from that target while moving it toward real runs. The last row is the target's blind spot, not evidence against the term.
- *Above the noise floor.* The real-runs residual's SD beyond the floor falls from 1.13 to 0.95: the mirror is about **30% of the structured part**. For the defence "order of events" layer it is 45% (1.19 → 0.89).
- *Is it a repeatable team trait?* Weakly: odd/even r 0.21 (double plays), 0.16 (advancement); year to year 0.14 and 0.20. That does not matter for a reflective stat. It happened, and the hitters were already debited for it.
- *Who gets it under conservation.* It is zero-sum against credit already booked on hitters and runners, so nothing is added league-wide. Double plays: the pitcher who got the ground ball and the infielders who turned it. Advancement: outfielders' arms, infielders' relays, and whoever fielded the ball. The split among them needs a player-level test (see Next).
- *Calibration.* No effect (0.912 → 0.907).
- *Our own leaderboard, 2025, runs* (`results/mirror_2025_top_bottom5.csv`): CHA +17.7, ANA +16.0, SDN +12.3, TEX +11.9, CLE +11.6 … MIN −12.6, WAS −13.0, SLN −15.1, ARI −17.0, NYN −20.1.

**T2. The yardstick's blind spots.**

- A team's own advancement leftover, which v2 already credits to its runners and batters, explains **21% (15, 26) fit and 11% (2, 20) confirm of "offence order-of-events luck"**, slope 1.06 and 0.79. The same term explains 24% and 20% of the offence runs gap with the opposite sign. So good baserunning shows up in the BaseRuns+ ladder as "luck" on one rung and as a v2 "miss" on the next. Against real runs the two cancel.
- After the mirror, twelve style rates (strikeouts, walks, homers, fly-ball share, double plays, steal attempts, each side, plus extra-inning share) explain **34% (25, 43)** of what is left of R1 against BaseRuns+, held out. The same twelve explain **4% (0, 9)** of the real-runs residual. These are places where BaseRuns+ and event weights disagree and real runs side with neither clearly: mostly not missing credit.
- The franchise share of R1 falls from 12.4% to 7.8% when style is removed (chance 3.6%). Teams keep their style, so the yardstick's blind spots look like a franchise effect.

**T3. Bullpen deployment → actual minus Pythagorean.**

- game-ledger's alignment score (did the better relievers get the bigger moments, against a shuffle) [read: agents/game-ledger/RESULT.md], centred by season, with coefficient 1 and nothing fitted: removes 1.9% (0, 3.7) fit and 1.6% (−0.1, 3.2) confirm of L1. Slope 1.6 and 1.7 (0.4 to 3.1): consistent with 1, and with more.
- Fitted on 1999-2014, four terms (alignment, bullpen quality, back-to-back share, reliever innings share): **6.1% (3.1, 9.0)** of L1 held out (3.3% in the fit era), and 6.9% (3.1, 10.6) of R2.
- L1 is 93% noise, so about 6.5% is all there is to explain. The bullpen accounts for roughly that.
- Conservation: v2 values a reliever's events without leverage. This value is real wins from *when* he pitched. It can move to relievers only out of the "luck" layer, never out of teammates; the choice of moment is partly the manager's, which WAR by design cannot hold.

**T4. Stability and depth → actual wins.** Seven terms (players used, bench share of PA, lineup stability, top-five starters' share of starts, roster continuity, WAR concentration, negative WAR): 6.9% (2.5, 11.0) of R2 held out, 5.0% fit. Stable teams beat their credited WAR. But the causal order check fails: since 2015, a team's residual over its first 81 games predicts how much later playing time goes to new players (r −0.16; −0.26, −0.05; quality held). Unlucky teams sell and churn. In the churned games themselves the residual is −0.06 (−0.17, +0.05). Not a value source on this evidence.

**T5. Synergy.** BaseRuns+ of a team's events minus its straight-line expansion around the league-average team, both sides, nothing fitted: SD 0.18 wins. It removes −2% of R1 and leaves the over-spread untouched (−0.053 → −0.054; −0.081 → −0.087). Events are close enough to linear at team level.

**T6. Lineup order.** On-base gap of slots 1-2 over the team, and the slope of on-base rate down the order: 0.06% of L2o in the fit era, −0.6% (−1.2, +0.1) held out.

**T7. Schedule, rest, travel, weather.** Ten candidates jointly, per layer, held out: R2 −0.1% (−3, +3); L1 −3% (−7, 0); R1 −2% (−7, +3); L2o +1% (−5, +6); L2d −1% (−5, +3). Fit-era shares of 2-5% are what ten free coefficients buy. Travel does correlate with the park-and-schedule layer (r −0.27), which is context and already removed.

**T8. Franchise persistence.** Franchise share of variance: R2 8.3%, R1 real-runs 8.0% (chance mean 3.6%, 95th percentile 5.3%); after the mirror 7.0% and 7.9%. Year-to-year r of R2 is 0.18 (0.11, 0.25), and is not higher for teams that kept their roster (0.14) than for teams that changed it (0.21). So a small piece, about 4% of variance, persists with the franchise and not obviously with the players. No source named. Retrosheet `gameinfo` has no manager id, so team stands in.

### 4. R3: where the over-spread sits

slope(actual on predicted) − 1 equals the sum of each layer's slope on predicted wins. This is exact.

| Piece | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| Total (R2) | −0.009 (−0.044, +0.026) | **−0.088 (−0.129, −0.044)** |
| L1 runs to wins (actual − Pythagorean) | +0.019 (−0.013, +0.049) | **−0.066 (−0.103, −0.030)** |
| Park and schedule | −0.009 | +0.014 (+0.003, +0.024) |
| Credit against real runs (N0 − predicted) | −0.018 (−0.043, +0.006) | **−0.036 (−0.060, −0.013)** |
| … of which curve shape | +0.033 | +0.027 |
| … offence runs gap | −0.007 (−0.026, +0.011) | −0.029 (−0.047, −0.011) |
| … defence runs gap | −0.044 (−0.066, −0.021) | −0.034 (−0.053, −0.015) |

- **Three quarters of the post-2015 over-spread is runs-to-wins**, the drift r2-drift measured [read: agents/r2-drift/RESULT.md]. It is not player credit. In the top tenth of teams, 2.8 of the 3.4 over-credited wins are this layer.
- **A smaller part is credit against real runs**, and it grew. Spread of predicted wins / spread of real-runs expected wins: 10.83 / 11.03 before 2015, 13.11 / 12.95 after. v2 credits the best defences with about 4% more runs than they saved in both eras, and since 2015 the best offences with about 3% more than they scored.
- Neither the mirror nor synergy changes this slope. **Unexplained.** Two leads in Next.

### 5. The ranked table

| Rank | Theory | Residual it targets | Data used | Share explained (95% interval) | Status |
| --- | --- | --- | --- | --- | --- |
| 1 | Defence mirror: double plays turned, advancement allowed | R1 real-runs; R1 (double-play piece); L2d; R2 | war-v2 player-game leftover rows (Retrosheet) | Real-runs: 15% (9, 21) fit, 9% (1, 16) confirm; L2d 20% (14, 26), 21% (13, 28); actual wins 2% (−2, 6), 3% (−1, 8) | supported |
| 2 | Yardstick blind spots (advancement, outs treated alike) | R1 against BaseRuns+; L2o | v2 leftover rows; team style rates | L2o 21% (15, 26), 11% (2, 20); R1 after mirror 34% (25, 43) confirm, against 4% (0, 9) on real runs | supported; not a credit gap |
| 3 | Bullpen deployment and quality | L1; R2 | game-ledger alignment; reliever rows | L1 6.1% (3.1, 9.0) confirm, 3.3% fit; R2 6.9% (3.1, 10.6) | supported, small |
| 4 | Runs-to-wins drift | R3 | layer slopes | 75% of the 2015-2025 slope gap | supported (r2-drift's finding, located) |
| 5 | Roster stability / depth | R2 | v2 stint rows, lineups | 6.9% (2.5, 11.0) confirm | inconclusive: reverse causation |
| 6 | Franchise / manager | R2, R1 | franchise labels | about 4% of variance above chance | inconclusive: unnamed |
| 7 | Synergy | R1, R3 | BaseRuns+ expansion | −2% (−6, 0) | refuted |
| 8 | Lineup order | L2o | lineup slots | −0.6% (−1.2, +0.1) | refuted |
| 9 | Schedule, rest, travel, weather, roof, altitude | all | gameinfo, park coordinates | −3% to +1%, all spanning 0 | refuted |
| 10 | Platooning, pinch-hitting, starter length, rotation stability | R2, L1, R1 | events, v2 rows | screen only: fit-era abs r under 0.14, none confirmed | refuted at screen |

**Would need data we do not have here:**

| Theory | Needs |
| --- | --- |
| Defensive positioning and shifts | Statcast fielder starting positions per pitch (not in the public pitch export) |
| Pitch-calling and game plans | Pitch-level files for all seasons plus catcher-pitcher-batter models; only 2024-25 are on disk |
| Injuries and availability | Injured-list transactions (MLB Stats API transactions feed) |
| Manager in-game decisions | Manager ids per game (Retrosheet's team/manager file, or the Stats API) |
| Outfield arms and relays as individuals | Statcast arm-strength and runner-advance leaderboards, to validate the mirror's split play by play |
| Rest management of regulars | Days-off history per player (derivable from Retrosheet; not built) |

### 6. What remains unexplained

| Residual | SD | Noise floor | Explained by tested theories | What is left above the floor |
| --- | --- | --- | --- | --- |
| R2 actual − credited | 4.63 | 4.32 (87% of variance) | mirror 2-3%, bullpen about 6% (they may overlap) | about 1.2 to 1.6 wins SD: a small franchise piece and the runs-to-wins drift for the best and worst teams |
| L1 actual − Pythagorean | 4.03 | 3.89 (93%) | bullpen 3-6% | about nothing: at the floor |
| L2o offence order of events | 2.16 | 1.95 (81%) | baserunning v2 already credits: 11-21% | 0.70 wins SD |
| L2d defence order of events | 2.28 | 1.94 (73%) | advancement mirror 20% | 0.89 wins SD |
| R1 against BaseRuns+ | 2.07 | 1.57 (57%) | double-play mirror 6-11%; style (yardstick) about a third | about 1 win SD, largely target-specific |
| R1 against real runs | 2.89 | 2.66 (85%) | mirror 9-15% | 0.95 wins SD, year-to-year r 0.11 |
| R3 over-spread | slope −0.088 | | runs-to-wins 75% (located, not fixed) | −0.036 against real runs: no source found |

### What was tried

One screen (890 pairs, one control set). Seven theory tests, each with one pre-declared term or candidate group; no group was re-cut after seeing confirm-era results. The mirror has three pieces, reported separately and together. The style group in T2 was chosen from the screen's survivors, so its fit-era share is optimistic; its confirm-era share is the number to trust. About 120 intervals are reported, uncorrected outside the screen.

### Considered and rejected

- Half-season tests of any kind as evidence (owner's ruling). Odd/even figures above are reliability of a descriptive residual only. The first-81-games check in T4 is a causal-order check on a team descriptor, not an attribution test.
- Grading the mirror only against BaseRuns+: that target cannot see advancement.
- Fitting a coefficient to the mirror: it is used at 1.

## Threats

- **Slope 1 proves "not in v2", not "belongs to a fielder".** Any part of real runs that v2 leaves out would show slope 1 against the real-runs residual; the order of events would too. The case for the mirror is consistency: v2 already books this exact quantity on the offence, play by play. If the offence side is credit, the defence side is. If it is luck, v2 should drop it on both sides.
- **The mirror shares arithmetic with the real-runs target** (both are built from what actually scored). Against actual wins the gain is in the right direction but inside the noise (−0.08; −0.20, +0.04).
- **The split among pitcher and fielders is untested.** No player-level or play-level test of who earned the mirror was run here. Errors on advancement plays sit inside it and may already be partly charged through reached-on-error events.
- **The noise floor resamples games, not plays**, and holds league constants, park factors and opponent ratings fixed. It slightly understates noise. Terms tested "above the floor" are themselves partly noise in this sense.
- **Fit and confirm eras coincide with the shift era and the wins-per-run drift.** A candidate that works only in one era cannot be told apart from an era effect.
- **Team stands in for manager.** A manager change inside a franchise is invisible.
- **Park coordinates, roofs and altitude are from memory** [memory]; neutral-site games are placed at the home team's park.
- **Bullpen alignment starts in 1999** and uses game-ledger's single definition.
- **Coding risk.** One implementation. Anchors: my team totals reproduce war-v2's three headline numbers to three decimals; the layer identity holds to 0.0; the leftover sums to zero in every season.
- **Multiple comparisons.** The screen is Bonferroni-corrected with held-out confirmation. The theory tests are not corrected.

## Next

1. **Build the mirror into v2 and test it at player level.** Double plays: share between pitcher and pivot men, checked against ground-ball rate and Statcast infield metrics. Advancement: outfielders, checked play by play against Statcast arm strength in 2024-25. Add its identity to `conserve.py` (offence leftover + defence mirror = 0 per game).
2. **The 3-4% over-credit of the best teams against real runs.** Two leads: v2's park and schedule terms are additive while the targets divide; and tanking-era schedules. Rebuild the neutral target with v2's own additive terms and see if the slope closes.
3. **A better neutral yardstick.** BaseRuns+ with strikeouts separated from other outs and with advancement counted, so the "order of events" layers stop holding baserunning and arm value.
4. **Manager ids** from Retrosheet's roster files, to turn "franchise" into "manager" and test the bullpen terms as a manager trait.
5. **Injured-list data** to separate availability from the churn that follows bad luck.
