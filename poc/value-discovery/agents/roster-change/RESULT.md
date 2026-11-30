# Roster-change tests: does WAR say what a team gains or loses with a player?

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

**Yes, across seasons, and the test can see individual credit. It cannot rank the fine attribution choices.**

- **Credit travels.** A win of our WAR earned for another club last season shows up as 1.16 wins (0.79 to 1.50) for the new club; the same for players who stayed is 1.03. All seasons: 0.96 against 0.90. No sign that arrivals transfer worse (270 held-out team-seasons).
- **The negative control loses, as it must.** A "WAR" that gives every player his old team's average explains 5% of what is left to explain; ours 12% (difference −0.068, interval −0.131 to −0.011), and costs 0.94 wins of error.
- **But the test is blunt.** A WAR that is half smear is not detectably worse. Differences between real variants are three to four times too small to resolve for the pitcher/fielder split and for baserunning.
- **One variant difference is detected, and it goes against ours:** arrivals' credit under FanGraphs' design (pitchers credited for strikeouts, walks, homers only) predicts the new team better than ours. Component test: a pitcher's ball-in-play credit transfers at about 0.25 runs per run, his other credit at 0.94, a fielder's own plays-made rating at 0.60. Whether that is misattribution or true-but-unrepeatable results, this test cannot say.
- **Pitchers keeping the whole ball-in-play pot (phi = 0) is worse** on error; 0.465 against 1 is unresolved.
- **The deadline test (R2) fails its own control.** Inconclusive.
- **Baserunning credit:** untestable here.

## Verdict table

| Idea | Status | One-line evidence |
| --- | --- | --- |
| R1-a: our WAR, earned elsewhere, predicts the new team at the stayer slope | supported | arrivals 1.16 (0.79, 1.50), stayers 1.03 (0.88, 1.19); difference +0.13 (−0.31, +0.55) held-out; +0.06 (−0.17, +0.28) all seasons |
| R1-b: the test can see individual attribution (team smear must lose) | supported, weakly powered | smear partial R² 0.052 against 0.121; difference −0.068 (−0.131, −0.011); error +0.94 wins (+0.57, +1.32) |
| R1-c: the test can separate realistic variants | refuted for most | 25%, 50% and 75% smear blends are not significantly worse on partial R²; needs about 1.1 wins SD of difference, variants have 0.3 to 0.9 |
| R1-d: the part of an arrival's WAR he shared with old teammates travels as well as his own part | inconclusive, leaning no | shared 0.66 (0.19, 1.14), own 1.05 (0.82, 1.28), difference −0.39 (−0.97, +0.20), all seasons |
| RE24 context credit travels better than sequencing-neutral | refuted | encompassing coefficient +0.02 (−0.66, +0.72); error +0.36 (+0.20, +0.52) |
| FanGraphs-design credit travels better than ours for arrivals | supported | encompassing +0.89 (0.32, 1.44) all seasons, +1.75 (0.71, 2.74) held-out; partial R² +0.017 (−0.019, +0.053) |
| B-R-design credit travels better than ours | refuted | encompassing −0.10 (−0.74, +0.54) |
| phi = 0 (fielders get nothing) | refuted, on error only | error +0.21 (+0.13, +0.29); partial R² −0.014 (−0.029, +0.001) |
| phi = 1 against 0.465; full plays-made fielding | inconclusive | encompassing +0.76 (−0.32, +1.85) and +0.24 (−0.94, +1.44) |
| Baserunning to runner against left with batter | inconclusive (no power) | arrivals' baserunning piece SD 0.9 runs; coefficient −0.87 (−5.0, +3.4) |
| R2: mid-season arrivals | inconclusive: fails negative control | smear partial R² 0.035, ours 0.035; difference 0.000 (−0.047, +0.044) |
| R3: pitcher credit other than ball-in-play results travels | supported | arrivals 0.94 (0.64, 1.23) runs per run |
| R3: pitcher ball-in-play credit travels | not shown | own part 0.27 (−0.10, +0.62), team part 0.23 (−0.64, +1.04); stayers no better |
| R3: a fielder's own plays-made rating travels | supported | arrivals 0.60 (0.21, 1.02), stayers 0.49 (0.19, 0.80) |

## Details

### Terms

- **Source games / destination games.** Rates are measured in source games (last season; or this season up to the trade deadline) and must explain the team's result in destination games (this season; or after the deadline).
- **Rate.** A player's credit per unit of playing time, shrunk toward replacement level: `credit / (playing time + k)`. Playing time is plate appearances for position-player credit and outs for pitcher credit. `k` (the ballast) is chosen per variant on destination seasons up to 2014.
- **Stayers:** had source playing time with this club. **Arrivals:** had source playing time, none of it with this club. **No prior:** no source playing time (rookies; valued through their playing time alone).
- **Piece.** Sum over a group of `destination playing time × source rate`, per 162 team games, in wins.
- **Target.** Neutral BaseRuns expected wins per 162: BaseRuns on the team's batting line and the line it allowed, with the prior study's park and schedule terms removed, then PythagenPat. Sensitivities: raw BaseRuns, and neutral PythagenPat on real runs. Real wins are never used.
- **Partial R².** The share of the variation the other terms leave unexplained that the arrivals' piece then explains.
- **Encompassing coefficient.** Add `(variant's arrivals piece − ours)` to the regression that already has ours, both at our ballasts. 0 means our credit for arrivals is right; 1 means the variant's is.

### Data and split

- Retrosheet 1998–2025 through the prior study's credit tables, rebuilt with its own code (`build_tables.py`), schedule adjustment on. The unadjusted rebuild matches the prior `player_season.parquet` to 2e-15.
- R1: 750 team-seasons (destination 1999–2025). Ballasts fitted on 480 (to 2014). Scored on 270 (2015–2019, 2022–2025). 2020 is out, and 2021 too, since its rates would come from 60 games.
- R2: source = games through the deadline day (July 31; August 1 in 2016 and 2023, August 2 in 2022 `[memory]`), destination = the rest. 510 training, 300 held-out team-seasons; 2020 out.
- Franchise moves joined (MON→WAS, FLO→MIA, OAK→ATH).
- Intervals: 95% bootstrap over team-seasons, 2,000 draws, the same draws for every variant (paired). Seeds fixed. "All seasons" columns pool training and held-out seasons; only the ballast was tuned on the former.
- In R1, arrivals carry 21% of plate appearances and 22% of outs, about 14.6 players a team; no-prior players 9% and 14%.

### The two designs

- **Level design (the clean one; headline numbers).** Team result in destination games on: stayers' piece, arrivals' piece, and playing-time controls (plate appearances and outs of arrivals and of no-prior players). No rate shares a game with the target. Arrivals' rates share no teammates with it either.
- **Change design (the assignment's wording).** Change in team result on: stayers' playing-time change, arrivals minus departures, same controls plus departures' playing time. Reported, but departures' and stayers' rates were earned in the very games that make last season's result, so part of its fit is arithmetic.

**Why the playing-time controls.** The first run had none. The smear control then kept a partial R² of 0.128 against our 0.205, because who gets playing time is itself news about who is good. With controls the arrivals' piece has to say which arrivals were good. This change was made after seeing held-out results; it made the test stricter for every variant.

### R1 results, level design, neutral target, held-out

| Variant | Stayers' slope | Arrivals' slope | Partial R² of arrivals | Partial R² minus ours | Error (wins) minus ours | Encompassing, all seasons |
| --- | --- | --- | --- | --- | --- | --- |
| **Ours, sequencing-neutral** | 1.03 (0.88, 1.19) | 1.16 (0.79, 1.50) | 0.121 (0.056, 0.203) | | (7.97) | |
| Ours, context (RE24) | 1.05 | 1.34 | 0.123 | +0.002 (−0.026, +0.031) | +0.36 (+0.20, +0.52) | +0.02 (−0.66, +0.72) |
| FanGraphs-design replica | 1.10 | 1.36 | 0.137 | +0.017 (−0.019, +0.053) | −0.11 (−0.32, +0.09) | +0.89 (+0.32, +1.44) |
| B-R-design replica | 1.03 | 1.25 | 0.130 | +0.009 (−0.015, +0.035) | +0.10 (−0.04, +0.26) | −0.10 (−0.74, +0.54) |
| phi = 0 (same as "fielders get nothing") | 1.13 | 1.21 | 0.107 | −0.014 (−0.029, +0.001) | +0.21 (+0.13, +0.29) | −0.88 (−2.13, +0.37) |
| phi = 1 | 1.08 | 1.32 | 0.131 | +0.011 (−0.006, +0.029) | −0.05 (−0.15, +0.04) | +0.76 (−0.32, +1.85) |
| Nobody credited for baserunning | 1.04 | 1.14 | 0.113 | −0.007 (−0.019, +0.003) | +0.02 (−0.05, +0.09) | −0.11 (−1.77, +1.45) |
| Context, batter gets the whole play | 1.03 | 1.30 | 0.116 | −0.005 (−0.034, +0.025) | +0.42 (+0.24, +0.59) | −0.08 (−0.72, +0.53) |
| Full plays-made fielding | 1.02 | 1.18 | 0.128 | +0.008 (−0.005, +0.020) | −0.02 (−0.09, +0.04) | +0.24 (−0.94, +1.44) |
| **NEGATIVE CONTROL: team smear** | 2.71 | 4.21 | **0.052** | **−0.068 (−0.131, −0.011)** | **+0.94 (+0.57, +1.32)** | −0.36 (−0.95, +0.22) |
| 75% ours + 25% smear | 1.10 | 1.42 | 0.119 | −0.001 (−0.012, +0.009) | +0.01 (−0.06, +0.08) | |
| 50% ours + 50% smear | 1.15 | 1.78 | 0.114 | −0.006 (−0.030, +0.017) | +0.11 (−0.04, +0.26) | |
| 25% ours + 75% smear | 1.20 | 2.14 | 0.094 | −0.027 (−0.070, +0.014) | +0.35 (+0.12, +0.60) | |

Notes on reading it.
- **Slopes are not comparable across variants** with different ballasts (the smear's ballast is 800 PA and 1,600 outs, so its piece is tiny and its slope large). Compare partial R², error, and each variant's arrivals slope with its own stayers slope.
- "Error" is the held-out error of the whole regression with coefficients fitted on training seasons. It includes the stayers' piece, so it is not purely about arrivals.
- The "batter gets the whole play" row should be read against the context row above it, not against ours: +0.42 against +0.36.
- Raw BaseRuns and real-runs targets give the same picture (smear −0.065 and −0.050; FanGraphs-design encompassing +0.91 and +0.87). Tables in `results/`.

**The arrivals' piece is worth knowing.** Dropping it (valuing arrivals by playing time alone) raises our held-out error from 7.97 to 8.45 wins: 0.48 (0.23, 0.74). For the smear: 0.22.

**Change design, held-out.** Arrivals minus departures: slope 0.97 (0.70, 1.25), partial R² 0.181. Arrivals alone 0.95 (0.56, 1.31); departures alone 0.99 (0.68, 1.34). Smear partial R² 0.071, difference −0.110 (−0.188, −0.038). Same ranking as the level design.

**Shared part against own part.** Each arrival's credit was split into his old team's average rate times his playing time (what he shares with old teammates) and the rest (his own). Ours, all seasons: shared 0.66 (0.19, 1.14), own 1.05 (0.82, 1.28), difference −0.39 (−0.97, +0.20). Every variant shows the same sign and none is significant. A team average is measured with less noise than an individual, so under perfect attribution the shared part should transfer at least as well. It leans the other way: some of what a player on a good team is credited with may belong to the team. Not established.

### Power

- Arrivals' piece: SD 3.1 wins. Stayers': 7.9. Target: SD about 10. Residual: about 8.
- Standard error of the arrivals slope: 0.18 held-out, 0.09 all seasons.
- Encompassing test: standard error is about `0.27 / (SD of the difference between the two variants' arrivals pieces)` on all seasons, `0.5 / SD` held-out. To tell 0 from 1 cleanly, the difference needs an SD near 1.1 wins.
- Actual SDs of difference from ours: smear 2.27; FanGraphs design 0.94; context, B-R design, whole-play 0.7; phi = 1 0.39; full fielding 0.37; phi = 0 0.34; baserunning 0.27.
- So this team-level test can catch a WAR that is mostly smear, can just resolve the FanGraphs-design difference, and cannot resolve the pitcher/fielder split or baserunning. Those need player-level tests with many more units than 750 team-seasons.

### R3: offence and defence, component by component (R1 horizon, runs, all seasons)

Team neutral BaseRuns runs scored, or runs saved, per 162, on stayers' and arrivals' pieces of each component, with the playing-time controls. A coefficient of 1 on an arrivals' component means a run of that credit earned elsewhere became a run for the new club.

| Component | Arrivals' piece SD (runs) | Stayers | Arrivals |
| --- | --- | --- | --- |
| Batting events at average value | 11.4 | 1.11 (0.97, 1.25) | 1.44 (1.14, 1.75) |
| Baserunning | 0.9 | −0.15 (−1.75, +1.44) | −0.87 (−5.01, +3.40) |
| What RE24 adds to the batter | 1.4 | −0.29 (−1.44, +0.82) | −0.77 (−3.30, +1.90) |
| Credit moved from runners to batter under "whole play" | 1.1 | −2.99 (−4.85, −1.25) | −1.87 (−5.96, +2.02) |
| Pitcher: all but ball-in-play results | 13.4 | 0.78 (0.65, 0.91) | 0.94 (0.64, 1.23) |
| Pitcher: own ball-in-play results against his team's rate | 11.2 | 0.09 (−0.17, +0.36) | 0.27 (−0.10, +0.62) |
| Pitcher: team ball-in-play rate × his balls in play | 4.0 | 0.07 (−0.33, +0.44) | 0.23 (−0.64, +1.04) |
| Fielder: own plays-made rating | 8.4 | 0.49 (0.19, 0.80) | 0.60 (0.21, 1.02) |
| Fielder: share of the team's leftover ("slack") | 1.4 | 0.18 (−0.34, +0.74) | 1.09 (−1.23, +3.32) |
| Catcher: steals, passed balls | 1.5 | 0.21 (−1.41, +1.75) | 0.63 (−1.88, +2.99) |

- **Batting credit travels in full.** The arrivals' slope above 1 probably reflects the ballast and who gets playing time, not extra value.
- **Baserunning: no power.** BaseRuns cannot see baserunning at all; against the real-runs target the stayers' coefficient is 1.84 (0.05, 3.55) and the arrivals' 1.44 (−3.0, +5.9). The one usable signal: for stayers, the credit that moves to the batter under "batter gets the whole play" has a negative coefficient, which rejects that version (it would need +1). For arrivals nothing can be said.
- **Pitching.** The non-ball-in-play credit travels. The ball-in-play credit, both the pitcher's own and his share of the team's, is not shown to travel, and does not persist for stayers either. This is why FanGraphs' design does better for arrivals.
- **Fielding.** A fielder's own rating travels at about 0.6 runs per run, as well for arrivals as for stayers. Our WAR gives him 0.465 of it. The 0.60 interval (0.21 to 1.02) covers both 0.465 and 1.
- **By role, in wins (held-out):** arriving position players 1.53 (0.96, 2.14), partial R² 0.088; arriving pitchers 0.78 (0.26, 1.32), partial R² 0.028. Under FanGraphs' design the pitchers' figures are 1.54 and 0.054. Smear: 0.031 and 0.014.

### R2: across the trade deadline

- Arrivals are 4.3% of plate appearances and 7.1% of outs after the deadline, about 3 players a team. Their piece has SD 1.5 wins per 162. The target, measured on about 55 games, has residual error 10.5.
- Ours: arrivals' slope 1.68 (0.65, 2.68) held-out, 1.31 (0.58, 2.03) all seasons; partial R² 0.035 (0.005, 0.087).
- **Negative control: partial R² 0.035. Difference 0.000 (−0.047, +0.044).** The smear is not beaten, so R2 says nothing about individual attribution, for any variant.
- Requiring 100 PA + batters faced before the move changes nothing (partial R² 0.019 for both).
- By role, all seasons: arriving pitchers 1.65 (0.83, 2.44); arriving position players −0.00 (−1.53, +1.73).

### The plain-language answer

"If we remove player X's WAR and add his replacement's, do we predict the team's change?"

- **On average, yes; for one team in one year, only roughly.** Add up, for a club, what its arrivals were credited with elsewhere last season, subtract its departures, and add the stayers' change in playing time. Held-out teams' actual change in neutral expected wins moves 1.18 wins for each predicted win (1.07 in training seasons). Correlation 0.59.
- **Typical error: 8.0 wins**, against a typical change of 10.0. Arrivals minus departures alone: slope 0.89, correlation 0.39.
- So the swap is priced about right (slope near 1), but a single team's season has about 8 wins of movement the ledger does not explain: players changing from year to year, health, and the luck left in 162 games.

### Does this answer the bench-depth objection?

Mostly. The objection to on/off studies was that the result depends on how good the replacement is. Here nothing is compared with "without him". Every player who actually took the playing time is in the sum with his own credited value: a stayer playing more, an arrival, or a rookie. A deep team's replacement brings a high rate and a thin team's a low one, and the ledger shows the difference.

Two things it does not do. Rookies have no prior rate, so they are all valued at one fitted figure per plate appearance or out. And it describes what happened with the playing time that was actually handed out; it does not say what the team would have done had the player stayed.

### Tried and dropped

- Level design without playing-time controls (see above). Kept as `nocontrol__` columns.
- "Fielders get nothing" as a separate variant: it is identical to phi = 0.
- Count of comparisons: 13 variants × 3 targets × 3 runs (R1, R2, R2 with a 100-PA floor), each with about 20 statistics, plus 10 components × 3 targets × 2 horizons. Intervals are not corrected for this. The FanGraphs-design and phi = 0 findings each hold on all three targets.

## Threats

- **Persistence is not attribution.** A roster-change test can only reward credit that repeats. Credit for something a player truly did once (a pitcher's ball-in-play results in a season) fails it just as smeared credit does. The FanGraphs-design result and the ball-in-play coefficients may mean "that credit belongs to someone else" or "it was his, and it was not repeatable". The owner's WAR is reflective; this test leans predictive. It is the right test for "what do we gain or lose", not for "what did he do".
- **Playing time is chosen.** Destination playing time is the real one, and managers play whoever is doing well. This lifts every slope (most are above 1) and is only partly handled by the controls.
- **Movers are not a random sample.** Free agents are older; traded players are selected. Ageing would lower arrivals' slopes; it does not show.
- **Change design shares arithmetic** with last season's result through stayers and departures. Headlines use the level design.
- **Schedule leak carried over from the prior study:** an opponent's rate uses its whole season.
- **The design changed after seeing held-out data** (playing-time controls). It tightened the test; it did not favour ours.
- **Ballast is one number per variant and playing-time type.** Components with different noise (ball-in-play results, fielding) may be over- or under-shrunk, which moves their coefficients. Stayers-against-arrivals comparisons within a component are safer than levels.
- **Replicas, not the sites' numbers.** No published WAR was used anywhere.
- **Coding risk.** One analyst, no review. Checks made: rebuild matches the prior table; phi = 0.465 rebuilt from pieces matches `war_seq` (asserted in `lib.py`).

## Next

- **Player-level portability tests** for the pitcher/fielder split and baserunning: thousands of movers instead of 750 team-seasons. Does a pitcher's ball-in-play result follow him, or stay with the fielders he left? That separates "misattributed" from "unrepeatable" for the same seasons.
- **A within-season version with power:** rolling windows around every transaction date rather than one deadline cut, pooled over 28 seasons.
- **Reliability-matched ballasts per component**, so component coefficients can be read as levels.
- **A real-runs target that sees baserunning** with a larger baserunning signal (pool three seasons of a runner's credit).
- **Decide the reflective/portable question with the owner:** if WAR must tell what a team gains or loses, the pitcher's ball-in-play credit is the piece under most doubt.

Files: `build_tables.py`, `lib.py`, `run_wins.py` (R1, R2), `run_sides.py` (R3), `show.py`; tables in `results/` (`r1__*.csv`, `r2__*.csv`, `r2_min100__*.csv`, `r3_*__components.csv`, `r3_*__roles.csv`, `*__summary.json`).
