# The owner's stat: extra bases created above average while a runner is on base (XBC+)

## Summary (max 250 words; the lead reads this first)

Built as the owner described, on 3.4 million runner-plays (1998-2025); tested at player level.

- **XBC+ is real.** Extra bases above average while a runner is on repeat (year-to-year r = 0.58, 2015-2025) and follow sprint speed (r = 0.47). Regulars range from about −33 to +43 bases a season (−11 to +13 runs).
- **The repeatable part is the runner's own movement.** His advancement and steals travel with him to a new team (mover slopes 0.38 and 0.58, like stayers). What team-mates do while he is on does not repeat (r = 0.05).
- **The PCA effect exists at league level and is small.** With a faster runner on first, defences give away +0.42 more gifts (wild pitch, passed ball, balk, error) per 100 plate appearances per ft/s, on a base of 4.7; replicated on held-out seasons. Fast batters reach on error 7% more per ft/s. About 1.5 to 2 runs a season for the very fastest.
- **As a player stat, "bad-defence bases while he is on" fails.** It barely repeats (r = 0.03 to 0.08) and does not follow a mover (slope 0.01, interval −0.03 to 0.07). Only the bases he himself took are weakly his (0.12).
- **Which base matters; an open base ahead matters at first, not at second.**
- **Batters do slightly better with a fast runner on first** (+0.16 runs per 100 PA per ft/s, mostly walks): about one run a season at most.

Recommended: credit a runner with his own leftover only

## Verdict table

| idea | status | one-line evidence |
| --- | --- | --- |
| XBC+ (team extra bases above average while R is on) is a repeatable trait | supported | bases: split-half r 0.51, year-to-year 0.58 (2015-25); sprint r 0.47 season, 0.65 career |
| R's own advancement (clean plays) is his trait and travels | supported | year-to-year 0.57 (bases) / 0.43 (runs); movers 0.38 vs stayers 0.42; team-mate baseline ≈ 0 |
| R's own steals bucket is his trait and travels | supported | year-to-year 0.78 (bases); movers 0.58 vs stayers 0.63 |
| R's own bad-defence bases (errors, WP/PB, balks he advanced on) are his trait | weak / inconclusive | year-to-year 0.12-0.20; movers 0.12 [0.07, 0.19]; sprint r 0.22 |
| Team-mates' bad-defence bases while R is on belong to R | refuted | year-to-year −0.02 to 0.01; sprint slope 0.03 bases/100/ft/s |
| Owner's literal PCA stat (all bad-defence bases while he is on) travels with the player | refuted | movers 0.01 [−0.03, 0.07] all seasons; 0.02 [−0.06, 0.12] in 2015-25 |
| Defences err more with fast runners on (league-level PCA effect) | supported, small | +0.42 gifts/100 PA per ft/s [0.36, 0.48]; 0.41 fit seasons, 0.43 confirm seasons |
| Fast batters force errors running to first | supported at league level, refuted as an observed player stat | ROE +0.19/100 grounders per ft/s [0.16, 0.23]; player split-half r ≈ 0.00 |
| Batter hits better with a disruptive runner on first | supported, small | +0.16 runs/100 PA per ft/s [0.04, 0.29]; each sub-period's interval touches zero |
| Team-mates advance more with a fast runner on (trailing/leading) | mostly refuted | trailing runner +0.12 bases/100/ft/s behind a fast man on second; leading runner 0; total repeatability 0.05 |
| Credit depends on which base R is on | supported | speed is worth 1.19 runs/100 on first-open, 0.61 second-open, 0.55 third |
| Credit depends on the base ahead being open | supported at first, refuted at second (for advancement) | first: 0.37 blocked vs 0.55 open; second: 0.34 vs 0.35 |
| Give the batter's mirror-image leftover on force plays to the runner | refuted | runner credit gets less repeatable (0.35 vs 0.43); the batter's leftover is the batter's own trait (year-to-year 0.46, r 0.59 with his own speed) |

## Details

### Definitions

- **Opportunity.** A plate appearance that ends with runner R on base. 3.11 million of them.
- **Bases gained.** For the batter and each runner on every play: where he ended minus where he started. A man put out gains zero and is counted as an out.
- **League average for the exact cell.** The mean for (season, batting-event class, bases occupied, outs, which base the man is on). The batting-event class does not depend on errors or on how far anyone ran: strikeout, walk, hit by pitch, single by ball type, double, triple, home run, out by ball type (ground, fly, line, pop, bunt). A reached-on-error is classed as the out it should have been. Season means are shrunk toward the all-years mean (100 pseudo-plays).
- **Leftover.** Actual minus the cell average. This is "above average". It sums to zero over the league in every season.
- **Buckets** (each in bases and in runs):
  - *clean*: advancement on the batter's play when no error, wild pitch, passed ball or balk is on it (first to third on a single, scoring from second, tagging up, staying out of the force).
  - *bad defence*: on plays with an error, the bases beyond the clean norm; plus bases on wild pitches, passed balls, balks, and errors on pickoffs and steal throws.
  - *steal*: stolen bases, caught stealing, pickoffs, defensive indifference.
- **Whose.** Each bucket is kept separately for R himself ("own"), for the other runners, and for the batter.
- **XBC+** (the owner's stat, literal): the sum of all those leftovers, for everyone on R's team, on every play R is on base. A play with two runners counts for both of them, so XBC+ is a description of what happens around a runner. It is not a credit.
- **Runs.** One regression on 1998-2014 turns a leftover base and a leftover out into runs, by base and outs (`results/run_values.csv`; it explains 90% of the leftover run value of a play). An extra base is worth 0.22 to 0.28 runs from first, 0.22 to 0.54 from second, 0.33 to 0.95 from third.
- **Batter's outcome.** The league run value of the batting event itself, in that base-out state.

### Method

- Data: Retrosheet play-by-play, regular season, 1998-2025. Statcast sprint speed 2016-2025 (ft/s), joined through the Chadwick register.
- Split: anything fitted (run values, the speed proxy) uses 1998-2014. Tests are reported for 2015-2025 (2020 dropped). Sprint-speed analyses only exist from 2016, so the pre-declared rule was: estimate on 2016-2021, confirm on 2022-2025.
- Reliability: odd/even games within a season (75+ opportunities per half) and consecutive seasons (150+ each). Intervals are bootstraps over players (300 draws) or cluster-robust by player.
- Two speed measures, neither made from the outcome being tested: sprint speed; and for 1998-2014 a proxy "q" (the man's own clean extra-base rate in his *other* seasons, shrunk).
- Mover test: a player's largest stint in season t and in t+1, 150+ opportunities each, 1,247 movers and 4,327 stayers. New rate is regressed on his old rate and on his new team-mates' rate. Only what he did for each team counts for that team. Team-mates' rates use only plays he was not on base for.

### (1) XBC+ and its parts: are they traits? (2015-2025, regulars)

| bucket | split-half r (bases) | year-to-year r (bases) | year-to-year r (runs) | SD of a season, runs (300+ opps) | sprint r (season / career) |
| --- | --- | --- | --- | --- | --- |
| R's own clean advancement | 0.43 [0.39, 0.47] | 0.57 [0.52, 0.60] | 0.43 | 3.7 | 0.53 / 0.72 |
| R's own bad-defence bases | 0.15 [0.11, 0.18] | 0.20 [0.14, 0.24] | 0.12 | 2.0 | 0.22 / 0.42 |
| R's own steals bucket | 0.81 [0.79, 0.84] | 0.78 [0.74, 0.82] | 0.61 | 2.5 | 0.51 / 0.61 |
| **R's own total** | 0.72 [0.69, 0.75] | 0.77 [0.74, 0.79] | 0.61 | 6.0 (5th-95th: −8.2 to +12.0) | 0.61 / 0.75 |
| others' clean advancement | 0.12 | 0.05 [0.00, 0.10] | 0.05 | 3.1 | −0.12 / −0.24 |
| others' bad-defence bases | 0.03 | 0.00 [−0.05, 0.05] | −0.02 | 2.1 | 0.03 / 0.05 |
| others' steals | 0.22 | 0.22 | 0.13 | 0.7 | 0.20 / 0.34 |
| all bad-defence bases while he is on | 0.08 [0.04, 0.11] | 0.08 [0.03, 0.13] | 0.03 | 3.6 | 0.13 / 0.28 |
| **XBC+ (everything, literal)** | 0.51 [0.47, 0.54] | 0.58 [0.54, 0.62] | 0.42 | 7.2 (−10.9 to +13.3); bases SD 22.9 (−33 to +43) | 0.47 / 0.65 |
| batter's outcome while he is on | 0.13 | 0.11 | 0.11 | 16.2 | 0.06 / 0.07 |

- The 1998-2014 numbers are almost the same (`results/reliability_*.csv`). Player-seasons: 2,788 split-half, 1,799 year-to-year, 1,358 regulars.
- Bases repeat better than runs because the run version puts heavy weight on a few outs on the bases.
- The batter's outcome while R is on base is large and is not R's: it is who bats behind him.
- "Others' clean advancement" correlates *negatively* with R's speed. Reason: on a ground ball the defence retires either the runner or the batter. A fast runner beats the force, so the out is made on the batter. See the credit rule.

### Slot weights: which base, and is the base ahead open?

How much a runner's speed shows up, in runs per 100 opportunities, by where he stands. Two independent estimates.

| where R is | everything around him (XBC+), per SD of q, 1998-2014 | per ft/s, 2016-25 | his own clean advancement, per SD of q | per ft/s |
| --- | --- | --- | --- | --- |
| first, second open | 1.71 [1.59, 1.82] | 1.19 [1.09, 1.29] | 0.82 [0.78, 0.86] | 0.55 [0.51, 0.59] |
| first, second occupied | 0.71 [0.59, 0.84] | 0.30 [0.18, 0.43] | 0.48 [0.44, 0.53] | 0.37 [0.32, 0.41] |
| second, third open | 0.95 [0.87, 1.03] | 0.61 [0.54, 0.69] | 0.56 [0.52, 0.60] | 0.35 [0.30, 0.39] |
| second, third occupied | 0.63 [0.45, 0.82] | 0.38 [0.18, 0.57] | 0.52 [0.46, 0.58] | 0.34 [0.28, 0.41] |
| third | 0.74 [0.63, 0.86] | 0.55 [0.43, 0.66] | 0.53 [0.46, 0.60] | 0.30 [0.23, 0.37] |

- Relative weights for the whole stat (first-open = 1): about 0.25-0.42, 0.51-0.56, 0.32-0.37, 0.43-0.46.
- **Base ahead open matters at first.** A man on first with second occupied shows about two thirds of the advancement skill, a quarter of the bad-defence bases, and almost none of the steals.
- **At second it does not matter for advancement** (0.34 vs 0.35), only for steals and bad-defence bases.
- Fast against slow quartile, direct cell means (2016-25, first with second open): the team gains 18.0 more bases per 100 opportunities [17.2, 18.9]; 5.4 are his clean advancement, 2.1 his bad-defence bases, the rest steals, and the batter gains 1.6 *fewer* [−1.8, −1.3]. Full table: `results/fast_slow.csv`.
- What else moves with a fast R (bases per 100 per ft/s, 2016-25): a trailing runner behind a fast man on second, +0.12 [0.06, 0.17]; the leading runner, 0; other runners' steals with a fast man on second or third, +0.22 and +0.29 (double steals); team-mates' bad-defence bases, +0.06 [0.03, 0.10] at first-open and not different from zero elsewhere.

### The batter's outcome with a fast runner on first (a transfer, if credited)

Measured with the runner on first and second empty at the **start** of the plate appearance, batter-season and pitcher-season fixed effects, 379,788 PAs 2016-2025.

- Batting value: **+0.16 runs per 100 PA per ft/s [0.04, 0.29]**. Fit seasons 0.16 [−0.01, 0.34]; confirm seasons 0.16 [−0.02, 0.35]; 1998-2014 with the proxy, 0.18 per SD [0.05, 0.31].
- Where it comes from: walks +0.24 per 100 [0.18, 0.31]; ground outs −0.22 [−0.32, −0.12]; strikeouts, singles, extra-base hits and home runs not different from zero.
- Size: for a 30 ft/s runner (league average is about 27) with 200 such PAs, about +1 run a season, spread over the hitters behind him.
- A first attempt measured the base state at the end of the PA and found a bigger effect with fewer strikeouts. That was a selection artifact (PAs in which he had not yet stolen are short ones). It is dropped.
- If this were credited to the runner it would come out of the batters' credit, about a run a season for the most extreme cases. I do not recommend it: it is small, and walks after a steal are partly the pitcher choosing to pitch around.

### (3) The PCA effect, tested directly

**Runner on first, second empty at the start of the PA** (same fixed effects). Per 100 PA, per ft/s of the runner's sprint speed, 2016-2025:

| what the defence gave away | base rate | change per ft/s | fit 2016-21 | confirm 2022-25 |
| --- | --- | --- | --- | --- |
| any gift (WP, PB, balk, any error) | 4.74 | **+0.42 [0.36, 0.48]** | 0.41 | 0.43 |
| error on a pickoff or steal throw | 0.59 | +0.26 [0.23, 0.29] | 0.26 | 0.26 |
| error on the batter's play | 1.57 | +0.06 [0.03, 0.09] | 0.05 | 0.07 |
| throwing error on the batter's play | 0.60 | +0.04 [0.02, 0.06] | 0.03 | 0.05 |
| wild pitch or passed ball | 2.47 | +0.06 [0.02, 0.09] | 0.06 | 0.05 |
| balk | 0.25 | +0.05 [0.03, 0.06] | 0.04 | 0.06 |

- So yes: a runner 3 ft/s faster than average sees about 1.25 more gifts per 100 PAs on first, roughly 2.5 extra a season.
- Most of it is throws made because he runs (pickoffs, steal throws). Balks rise by a fifth per ft/s. Errors on the batter's own play rise 4% per ft/s.
- Caveat on wild pitches: a wild pitch is only scored when a runner advances, so part of that row is the runner taking the base, not the pitcher throwing worse.

**Batter running to first on an infield ground ball**, with the fielder held fixed (fielder-season-position), 389,723 grounders 2016-2025, per 100 grounders per ft/s of the batter's speed:

| outcome | base rate | change per ft/s | fit | confirm |
| --- | --- | --- | --- | --- |
| reached on error | 2.60 | **+0.19 [0.16, 0.23]** | 0.20 | 0.18 |
| reached on a throwing error | 0.76 | +0.06 [0.04, 0.07] | 0.04 | 0.08 |
| infield single | 8.40 | +1.34 [1.26, 1.42] | 1.34 | 1.33 |

- Reaching on error instead of grounding out is worth 0.755 runs.
- **Size per season** for the fastest runners (+3 ft/s): about +1 reach on error (0.8 runs) plus about +0.85 runs of bad-defence bases on the bases. Call it 1.5 to 2 runs. For comparison the same speed is worth about 7 infield hits.
- **As an observed player stat it is noise.** A batter's reached-on-error above expected has split-half r of −0.01 [−0.06, 0.06] and year-to-year 0.08 (2015-25). Its season SD is 1.7 runs, almost all luck. Its correlation with sprint speed is 0.21.
- **2025 names.** Most bad-defence bases above average while on base: Joey Ortiz +26, Masyn Winn +25, Taylor Walls +23, Brice Turang +22, Xavier Edwards +21. Most reached-on-error above expected: Trent Grisham +5.4, Tommy Edman +4.8, Jose Iglesias +4.4, Jarren Duran +3.7, Yainer Diaz +3.7. These lists are mostly luck and should not be read as skill: Grisham and Diaz are not fast.
- **Pete Crow-Armstrong, 2025** (309 opportunities, 299 qualifiers): XBC+ +56.5 bases (4th, 99th percentile), +14.8 runs (97th). His own credit +11.1 runs (10th): clean advancement +4.8, steals +5.1, bad-defence bases +1.3 (77th percentile). All bad-defence bases while he was on: +7.6 (83rd percentile). So the owner's eye is right about the player, and the forced-error part is the smallest piece of it.
- A team check: a team's bad-defence bases per opportunity correlate only 0.15 between its home and road games (0.14 odd vs even games), against 0.77 for steals. It is mostly not a team style either.

### (4) Player-level credit test: does it follow the player?

Runs per opportunity, all seasons. "Own old" is the weight on his rate last year; "new mates" is the weight on his new team-mates' rate on plays he was not part of.

| bucket | stayers: own old | movers: own old | movers: new mates |
| --- | --- | --- | --- |
| own clean advancement | 0.42 [0.38, 0.45] | 0.38 [0.32, 0.43] | −0.12 [−0.33, 0.06] |
| own steals | 0.63 [0.59, 0.67] | 0.58 [0.52, 0.64] | 0.18 [0.05, 0.32] |
| own bad-defence bases | 0.12 [0.09, 0.15] | 0.12 [0.07, 0.19] | 0.24 [0.09, 0.40] |
| **own total** | 0.60 [0.56, 0.63] | 0.56 [0.51, 0.61] | 0.04 [−0.12, 0.20] |
| all bad-defence bases while on (the owner's PCA stat) | 0.06 [0.03, 0.10] | **0.01 [−0.03, 0.07]** | 0.33 [0.17, 0.51] |
| batter's outcome while on | 0.18 [0.15, 0.21] | 0.09 [0.03, 0.14] | 0.51 [0.34, 0.66] |
| XBC+ literal | 0.45 [0.42, 0.48] | 0.38 [0.33, 0.44] | 0.38 [0.23, 0.53] |

- 2015-2025 alone (371 movers) gives the same picture with wider intervals: own total 0.51 [0.41, 0.60]; all bad-defence bases 0.02 [−0.06, 0.12].
- Reading: his own advancement and steals are his, on any team. The bad-defence bases around him on a new team look like the new team's, not like his old number.
- A first version of this test let team-mates' rates include plays the player was on. Shared plays (one wild pitch moves everyone) inflated the team-mate weights to 0.5-0.7. That version is dropped.

### (5) Recommended credit rule, and who gives up what

1. **The batter** gets the league value of his batting event in that base-out state, plus his own leftover (his own extra base, beating the relay). His leftover with a man on first is his own trait: year-to-year 0.46, r = 0.59 with *his* sprint speed.
2. **Each runner** gets his own leftover in all three buckets (clean, bad defence, steals), valued by base and outs. Nothing for what team-mates did while he stood there.
3. **Bad-defence bases** go to the man who took them. They are his in fact, though only about one eighth carries forward, so they should be shown as a separate, mostly-luck line.
4. **Nobody** on offence gets a "presence" credit. The league-level pressure effect is real but is 1 to 2 runs for the fastest handful, and cannot be measured for one player-season.

Conservation:

- Each bucket is "minus league average", so runners' credits sum to zero across the league each season. Within a team the sum is whatever the team's runners really did.
- Against a model that gives the whole play to the batter, rule 2 moves each runner's leftover from the batter to the runner: SD 6 runs per regular runner per season. The team total does not change.
- On a ground ball with a man on first, a fast runner beating the force shows up as an out on the batter. That mirror effect is −0.21 runs per 300 opportunities per ft/s of the runner's speed, about −0.6 runs a season charged to the hitters behind a 30 ft/s runner. I tested moving it to the runner: his credit got less repeatable (0.35 vs 0.43) and less portable (movers 0.31 vs 0.38). I leave it with the batter and flag it as a known small unfairness.
- On the defensive side nothing moves. A fielder's error stays charged once. If the lead wants a pressure discount, it should be a formula from the runner's speed (4-7% per ft/s), taken off the fielder and not added to anyone, since the runner already holds the bases.

**Fan-facing definition.** *XBC+ counts the extra bases a team gains, beyond what an average team gains on the same kind of play in the same situation, while this player is on base. The part he is credited with is the part he took himself: going first to third, scoring from second, stealing, and advancing on wild pitches and errors.*

### 2025 leaderboards (sanity check; min 150 opportunities)

XBC+ in bases (literal): top José Caballero +65, Trea Turner +63, Chandler Simpson +60, Pete Crow-Armstrong +57, Jake Mangum +56, Joey Ortiz +55, Taylor Walls +53, Elly De La Cruz +48, Brice Turang +45, Victor Scott +44. Bottom: Alejandro Kirk −46, Andrew McCutchen −45, Vinnie Pasquantino −41, Vladimir Guerrero −41, Pete Alonso −38, Jacob Wilson −36, Brent Rooker −36, Bryan Reynolds −35, Salvador Pérez −32, Ty France −32.

Runner's own credit in runs: top Corbin Carroll +16.7, Fernando Tatís +16.2, Chandler Simpson +15.8, Francisco Lindor +13.6, Elly De La Cruz +13.1, Oneil Cruz +12.0, Gunnar Henderson +11.6, José Ramírez +11.3, Byron Buxton +11.3, Pete Crow-Armstrong +11.1. Bottom: Vinnie Pasquantino −11.1, Josh Bell −10.7, Alejandro Kirk −10.2, Alec Bohm −9.9, Salvador Pérez −9.9, Rafael Devers −9.4, Andrew Vaughn −8.9, Isaac Paredes −8.8, Corey Seager −8.6, Andrew McCutchen −8.6.

The names are the fast and slow players a fan would expect. The literal list also shows the team effect: Milwaukee and Tampa Bay players rank high partly on team-mates' bases.

### Tried and dropped; how many variants

- One cell definition, one slot scheme (five slots), one shrinkage constant, one run-value regression. None was tuned.
- Two units (bases, runs). Two speed measures. Two anchors for the batter effect (end of PA: dropped as biased; start of PA: kept). Two team-mate baselines for the mover test (shared plays: dropped; non-shared: kept). One alternative credit rule (net of the batter's mirror leftover: rejected).
- The fixed-effect tables test 13 outcomes in 4 periods and 4 outcomes in 4 periods. With that many, a single interval that just clears zero means little. The claims above rest on results that hold in both the fit and the confirmation seasons.
- Files: `build.py`, `components.py`, `analyze1.py` to `analyze4.py`, `lib.py`; outputs in `results/`.

## Threats

- **Ball location is coarse.** Cells know ground / fly / line / pop, not where or how hard the ball was hit. A runner's "clean advancement" could partly be the hitters behind him (more balls to right field). The mover test argues it is mostly his, but it is not a proof for any one season.
- **Third-base coach and team style.** For movers, the old team-mates' rate enters with a negative weight (−0.28 for clean advancement). I have no explanation; it may be a coaching effect or chance. Not modelled.
- **The player is in his own average.** Cell means include the runner himself. With thousands of plays per cell this is negligible.
- **Scoring rules.** A wild pitch exists only if someone advances; error against hit is a scorer's call and has changed over time (reached-on-error fell from 3.2% to 2.2% of infield grounders). Season-specific means absorb the drift, not scorer differences by park.
- **The proxy q** for 1998-2014 is built from the same family of plays in other seasons. It is out of sample but not independent. Sprint speed is independent, and agrees.
- **Run values are a linear fit**, not exact run expectancy. With two outs the cost of an out is spread oddly between batter and runners. The bases version does not have this problem and gives the same conclusions.
- **Opportunities are plate appearances at their end state.** A man who steals second is counted on second for that PA. Expected between-pitch bases are charged at that state, which is slightly off for prolific stealers.
- **PAs that end with a caught stealing for the third out** have no batting event and are missing from the batter-outcome test.
- **Double counting.** The steals bucket overlaps any existing stolen-base component, and the own-advancement bucket overlaps any existing baserunning component. XBC+ credit must replace those, not add to them. XBC+ literal must never be summed across players: plays with two runners are in both.
- **Coding risk.** Runner destinations come from matching ids before and after the play. A first build counted runners stranded at the third out as put out; that is fixed (left-on-base ids), and the sanity rates now look right, but advance parsing remains the riskiest code here.
- **Memory limits** forced integer id codes; names come from the register by Retrosheet id.

## Next

- **Hit location and Statcast.** Redo the cells with ball direction and depth (Retrosheet `loc`, then Statcast exit speed and spray once the pitch files are complete). That is the main remaining confound for clean advancement.
- **Lead distance and jumps.** The pressure effect is concentrated in throws the runner draws. Pickoff-attempt and pitch-timing data would show whether pitchers also throw worse pitches to the batter (more fastballs, more balls), which the walk result hints at.
- **Fit the pressure discount.** A speed-based formula that takes the forced share off the fielder (4-7% per ft/s) needs a fielder-side player test: do fielders' error totals become more portable once it is removed?
- **Trade-deadline movers.** Same-season stints would give a sharper mover test with the same opponents and scoring era; the sample is small, so pool all 27 seasons.
- **Fan display.** A runner card with three lines (advancement, steals, gifts taken) and the gifts line marked as mostly luck.
