# Lineup-card regression: which player owns a run?

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

I built protocol P2: for every team-game, add up the day's **starters'** credited rates (taken only from other games) and ask whether the team's luck-stripped result that day moves by that amount, comparing only games of the same team-season. Scored on 2015–2025: 48,586 team-games, 300 team-seasons.

- **The referee works.** Our WAR's slope is 1.10 (0.94, 1.26); shuffled-teammates placebo is 0.00. Two fixes to P2 as written were essential (see Details): without them the slope is −0.34 or −6.67.
- **Within a team, our version beats the RE24 version and the Baseball-Reference-design replica** (intervals exclude zero). **It does not beat the FanGraphs-design replica** (difference +0.03, interval −0.05 to +0.11). The prior study's edge over that design is not visible once shared-team effects are removed.
- **Where credit sits.** A starter's strikeouts, walks, homers and batted-ball types carry to his other starts at full value. His own ball-in-play results beyond his team's rate do not (slope 0.06 at realistic ballast). Fielders' plays-made ratings carry at about 1 for 1 after regression (0.91; 0.42, 1.40). **φ (0, 0.465, 1) cannot be separated by this test**: it moves a team-wide constant.
- **Baserunning belongs to the runner** more than the batter: slopes 1.10 (0.47, 1.69) vs 0.42 (−0.05, 0.89) when both compete.
- **Movers vs stayers:** no credit travels worse with players who changed teams; intervals are wide.
- **The ridge "who played" estimator is a null** for hitters and fielders (split-half r ≈ 0.01–0.04). Do not ship it.

## Verdict table

| Idea | Status | One-line evidence |
| --- | --- | --- |
| C8/P2 referee is valid (real systems earn slope ≈ 1, placebo ≈ 0) | supported | Ours 1.10 (0.94, 1.26); shuffled teammates mean −0.00 over 20 seeds (range −0.22 to +0.22); fit at slope 1 is +0.39% real vs −0.25% placebo |
| P2 exactly as written (team-season effects only; actual PA as exposure) | refuted | Team-season-only effects give −0.34 (−0.56, −0.12) for the same predictor; actual PA gives −6.67. Both are artefacts |
| Ours (sequencing-neutral) beats RE24 context within team | supported | Fit difference −0.065 points (−0.104, −0.027) for RE24 |
| Ours beats Baseball-Reference-design replica within team | supported | −0.057 (−0.093, −0.022) for the replica |
| Ours beats FanGraphs-design replica within team | **not supported** | Replica +0.031 (−0.047, +0.110); on run prevention alone +0.079 (−0.031, +0.187) |
| φ = 0 vs 0.465 vs 1 | inconclusive | −0.016 (−0.033, 0.000) and −0.003 (−0.009, +0.003) vs 0.465; movers' slopes 0.94 / 0.97 / 0.99. The test cannot see it |
| Fielders' individual plays-made rating is their own | supported | Slope 0.91 (0.42, 1.40) on the ball-in-play residual at 4,000 outs of ballast; movers 1.02 (0.17, 1.87) |
| A starter's own ball-in-play residual (beyond his team's) is his own | mostly refuted | Slope 0.06 (−0.11, 0.25) at 800 BF ballast; needs ≥ 6,400 BF ballast before it is consistent with 1, i.e. under a tenth of a season's amount |
| A design giving pitchers K/BB/HR + batted-ball type and fielders full plays-made | supported as a diagnostic; not conserving | Beats ours on run prevention by +0.132 (+0.061, +0.201); overall +0.052 (+0.002, +0.103) |
| Baserunning credit to the runner rather than the batter | supported (modest power) | Joint slopes: runner 1.10 (0.47, 1.69), batter 0.42 (−0.05, 0.89). Dropping baserunning costs −0.018 (−0.030, −0.006) on offence fit |
| Credit is portable (movers' slope = stayers' slope) | not contradicted; inconclusive | 15 credits tested; no difference excludes zero; typical interval ±0.2 to ±0.35 |
| M7/M19 ridge with-or-without-you as an estimator: hitters, fielders | refuted | Odd/even r 0.01 and 0.04; year to year 0.01 and 0.10; event credit on the same players 0.36 and 0.27 |
| Ridge estimator: starting pitchers | real but worse than event credit | Odd/even r 0.13 vs 0.31; held-out slope 0.99 (0.76, 1.21) |
| Ridge catcher effect on all run prevention (framing, calling) | inconclusive, faint | Held-out slope positive (interval excludes 0) beside the running-game credit, but fit 0.007% and odd/even r 0.09 (−0.02, 0.19) |

## Details

### What was built

Scripts (run from the worktree root, in this order): `build_games.py`, `referee.py`, `rapm.py`, `rapm_score.py`, `followup.py`, `check_leak.py`. Tables are in `results/` (`t1`–`t8`).

**Units.** Team-games, 1998–2025, 2020 dropped: 131,176. Ballast and one schedule coefficient per side were chosen on 1998–2014 (82,590 team-games). Everything reported is 2015–2025. Intervals are 95%, from 2,000 bootstrap resamples of team-seasons (seed 2026), shared across variants so differences are paired.

**Target (y), per team-game.** Runs above average with the order of events stripped out:
- Offence: each batting event at its season-average value, plus the double-play term and baserunning, minus the park term (the prior study's own columns [read: poc/war/assemble.py]).
- Run prevention: the same for events allowed, plus the catcher's running-game value.
- Schedule: minus 0.74 × (opponent's run-prevention rate in its games against other clubs) on offence, and 0.66 × the opponent's offence rate on defence. The coefficients were fitted on 1998–2014. The prior study used 0.62 and 0.60 [read: poc/war/REPORT.md §3.4].
- Also scored against RE24 and real runs. No ranking changes (`t1_referee.csv`).

**Predictor (x), per team-game.** For each of the nine starting batters, the starting pitcher and the eight starting fielders: his rate under the WAR variant, computed from the **other four folds** of the same season, times a **fixed** exposure (league-average plate appearances for that lineup slot; the pitcher's own average batters faced per start from other folds, with the team's bullpen rate on the rest; league-average outs for a starter at that position). Rates are shrunk toward the average rate of low-playing-time players (about −18 runs per 600 PA; −9 per 800 BF) with a ballast chosen on 1998–2014. Rates are in runs above average. Replacement level and positional adjustments are left out: they are the same for whoever fills the slot, so this test cannot see them.

**Model.** Subtract the team-season-fold mean from y and x. Report the slope of y on x (target 1) and the fit with the slope fixed at 1, so nothing is fitted on test seasons.

**Folds.** Five, by a hash of the game id. `check_leak.py` corrupts every credit column in one fold's games and asserts that fold's predictors do not move. It passes for all five.

### Two changes to P2 as written, and why

1. **Fixed effects must be team-season-fold, not team-season.** A fold's own games are left out of its rates. So in a fold where a team played well, every regular's carried-over rate is a little lower. Within a team-season that is a built-in negative correlation. Evidence: the team-average smear gets −4.00 (−4.06, −3.95) with team-season effects, and our real offence predictor gets −0.34 instead of +1.39. With fold effects the smear has exactly zero variance (it cannot earn a slope at all), which is the negative control the assignment asked for.
2. **Exposure must not come from the game being predicted.** With actual plate appearances, a team that hits well bats more, and every rate (mostly negative after shrinking) is multiplied by more PA: slope −6.67. Starters with fixed exposure is the fix, and is also what "the lineup card" means.

### T1. The referee (2015–2025)

Fit is the percent of within-team game-to-game variance explained with the slope fixed at 1. It is small for every system because who starts moves the expected margin by about 0.24 runs (SD) while a single game swings by 4.2.

| System | Slope (target 1) | Fit at slope 1 | Fit vs ours | Run-prevention slope | Run-prevention fit vs ours |
| --- | --- | --- | --- | --- | --- |
| **Ours, sequencing-neutral, φ 0.465** | 1.10 (0.94, 1.26) | 0.39% (0.28, 0.51) | | 1.07 (0.92, 1.22) | |
| Ours, RE24 context | 0.97 (0.81, 1.14) | 0.32% | −0.065 (−0.104, −0.027) | 0.93 (0.78, 1.08) | −0.119 (−0.166, −0.073) |
| FanGraphs-design replica | 0.85 (0.73, 0.98) | 0.42% | +0.031 (−0.047, +0.110) | 0.80 (0.71, 0.89) | +0.079 (−0.031, +0.187) |
| Baseball-Reference-design replica | 1.00 (0.83, 1.17) | 0.33% | −0.057 (−0.093, −0.022) | 0.93 (0.78, 1.08) | −0.123 (−0.172, −0.074) |
| Ours, φ = 0 | 1.10 (0.93, 1.26) | 0.37% | −0.016 (−0.033, 0.000) | 1.07 | −0.012 (−0.038, +0.014) |
| Ours, φ = 1 | 1.10 (0.94, 1.27) | 0.38% | −0.003 (−0.009, +0.003) | 1.08 | 0.000 (−0.009, +0.010) |
| Pitcher K/BB/HR + batted-ball type; fielders full plays-made | 1.03 (0.89, 1.18) | 0.44% | +0.052 (+0.002, +0.103) | 1.00 (0.88, 1.12) | +0.132 (+0.061, +0.201) |
| Ours, baserunning to nobody | 1.09 (0.93, 1.26) | 0.37% | −0.012 (−0.021, −0.002) | same | same |
| Ours, baserunning residual to the batter | 1.09 (0.93, 1.25) | 0.38% | −0.004 (−0.015, +0.007) | same | same |

Offence alone: slope 1.39 (1.16, 1.62) at the training-chosen ballast of 400 PA; RE24 batting 1.26. On offence fit, dropping baserunning costs −0.018 (−0.030, −0.006) and moving it to the batter costs −0.017 (−0.033, −0.002).

**Reading it.**
- The two replicas are our code's stand-ins for the sites' designs, not their published numbers. They are competitors here, not yardsticks.
- The slope level depends on the ballast (next section), so "1.10" is a calibration of shrunk rates. The fit differences between systems are the comparison.
- Ours vs the FanGraphs design is a tie within team. The "K/BB/HR + batted-ball type" row says why: the part of our pitcher credit that this design leaves out is the part that does not carry to the pitcher's other starts.

### T2. Controls

| Control | Result |
| --- | --- |
| Team-average smear, team-season-fold effects | No variance by construction; slope undefined |
| Team-average smear, team-season effects only | −4.00 (−4.06, −3.95): the artefact |
| Shuffled teammates (each starter carries a random teammate's rate; same role, same position), 20 seeds | Slope mean −0.00, range −0.22 to +0.22; fit −0.25% |
| Offence, by side: shuffled | mean +0.04; defence mean −0.02 |

### T3. Rest-day confounders

Adding the opposing starters' carried-over rates, home field, day-game-after-night-game and opposing starter's hand: offence slope 1.39 → 1.37; run prevention 1.07 → 1.08. Day-after-night is worth 0.005 runs of offence. Rest days are not driving the result on these controls.

### T4. Which component's credit is right

Each row is a within-team slope of a target on the starters' carried-over rates for one component.

| Component (target) | Slope | Ballast (chosen 1998–2014) |
| --- | --- | --- |
| Starter's K/BB/HR + batted-ball type (same part of team defence) | 0.97 (0.88, 1.06) | 400 BF |
| Starter's own ball-in-play residual beyond his team's rate (team ball-in-play residual) | 0.06 (−0.11, 0.25) at 800 BF; 0.51 (−0.40, 1.37) at 6,400 BF | 6,400 BF (largest tried) |
| Fielders 3–9, full plays-made rating (team ball-in-play residual) | 0.91 (0.42, 1.40) | 4,000 outs |
| The same, against all run prevention, beside the pitcher | 0.99 (0.18, 1.77) | 4,000 outs |
| Catcher's steals and passed balls (team running-game value) | 1.08 (0.71, 1.41) | 4,000 outs |
| Baserunning credited to the runner (team baserunning residual) | 1.25 (0.62, 1.85) | 800 PA |
| The same runs credited to the batter of the play | 0.72 (0.24, 1.18) | 800 PA |
| Both together: runner / batter | 1.10 (0.47, 1.69) / 0.42 (−0.05, 0.89) | |

**How much of a season's credit is shown to be the player's own.** A rate needs ballast k before its slope reaches 1. The share of a full season's credited amount that the lineup card confirms is roughly PT / (PT + k):

| Credit | Ballast where slope ≈ 1 | Share of a full season confirmed |
| --- | --- | --- |
| Batting (600 PA) | 200–400 PA (slope 0.99 at 200, 1.39 at 400) | 60–75% |
| Starter K/BB/HR/type (750 BF) | 400 BF | about 65% |
| Fielder plays-made (3,800 outs) | 4,000 outs (0.55 at 2,000; 1.61 at 8,000) | about half (range one third to two thirds) |
| Baserunning to the runner (600 PA) | about 800 PA | about 40% |
| Starter's own ball-in-play residual (750 BF) | over 6,400 BF | under 10% |

**What this means for the pitcher/fielder split.**
- Our WAR lets a pitcher keep all of his own deviation from his team's ball-in-play rate. That deviation is the one piece of credit here that the lineup card cannot confirm as his.
- Fielders' identified plays are confirmed at about half of face value over a season. That is close to φ = 0.465 for a different reason than the prior study gave: it is how much of a plays-made rating repeats, not a share of a team pot.
- This is a repeatability test. WAR is reflective, so the unrepeatable part still happened and must be credited to someone. The evidence says only that its owner cannot be identified from who played; assigning it is a convention. It should be labelled as such, not presented as pitcher skill.

**Other rows (descriptive, not corrected for seven looks).** By position, the plays-made slope is 2.25 (1.04, 3.36) at shortstop and 0.5 to 1.2 elsewhere, none of the others excluding 0 or 1.

**Regulars sitting.** A regular (started over 60% of team games) is missing from the lineup in 75% of team-games; 1.24 regulars sit per game on average. Offence slope in those games 1.36 (1.11, 1.64); with all regulars present 0.79 (−0.01, 1.59). Splitting the lineup sum: regulars' rates 0.49 (0.08, 0.91), other starters' rates 1.54 (1.32, 1.77). Fill-in starters do worse than their shrunk rates say. This fits "bench players are exposed when they start", but a too-kind prior for them would look the same.

**Not done:** the DH-day decomposition (P2 step 6c).

### T8. Does the credit travel with the player?

Each starter carries his **previous season's** rate (a rate carried over; nothing earned elsewhere is credited to the new club). The lineup sum is split into stayers (with this franchise last season), movers (in the majors elsewhere) and new players. Within team-season; 2015–2025; 2021 uses 2019.

| Credit | Stayers' slope | Movers' slope | Movers − stayers |
| --- | --- | --- | --- |
| Batting + baserunning, ours | 1.17 (0.80, 1.52) | 1.33 (0.96, 1.71) | +0.16 (−0.19, +0.51) |
| Batting + baserunning, RE24 | 1.08 (0.73, 1.42) | 1.25 (0.90, 1.62) | +0.17 (−0.15, +0.50) |
| Baserunning to the runner | 0.36 (−0.22, 0.99) | 0.77 (−0.02, 1.59) | +0.41 (−0.51, +1.34) |
| Baserunning residual to the batter | 1.16 (0.36, 1.96) | 1.94 (0.93, 2.85) | +0.78 (−0.03, +1.58) |
| Starter, ours φ 0.465 | 0.85 (0.68, 1.01) | 0.97 (0.80, 1.16) | +0.13 (−0.07, +0.32) |
| Starter, φ = 0 / φ = 1 | 0.82 / 0.86 | 0.94 / 0.99 | +0.12 / +0.13 |
| Starter, FanGraphs design | 0.95 (0.79, 1.11) | 0.93 (0.73, 1.15) | −0.01 (−0.26, +0.24) |
| Starter, Baseball-Reference design | 1.10 (0.86, 1.34) | 1.24 (1.02, 1.46) | +0.13 (−0.04, +0.31) |
| Starter, K/BB/HR + type | 1.05 (0.88, 1.21) | 1.09 (0.90, 1.30) | +0.05 (−0.17, +0.26) |
| Starter, own ball-in-play residual (6,400 BF ballast) | 1.48 (0.66, 2.28) | 1.59 (0.75, 2.41) | +0.11 (−0.20, +0.44) |
| Fielders 3–9, full plays-made | 1.22 (0.58, 1.82) | 1.02 (0.17, 1.87) | −0.19 (−1.16, +0.75) |
| Fielders 3–9, ours (φ × (plays-made + old team's slack)) | 1.78 (0.89, 2.66) | 1.16 (−0.13, 2.41) | −0.62 (−2.14, +0.86) |
| Catcher running game | 0.93 (0.53, 1.31) | 0.84 (0.16, 1.55) | −0.09 (−0.85, +0.74) |

**Reading it.**
- No credit loses value when the player's teammates change. That is what a correctly assigned credit should do. But the intervals would hide a 20–30% loss, so this is "not contradicted", not "proven".
- The baserunning rows disagree with T4 (here the batter-credited version has the higher slope, with intervals that overlap heavily). Across seasons the two are too noisy to rank; the same-season result in T4 is the better-powered one.
- A starter's ball-in-play residual does show a real slope across seasons, but only after ballast of 6,400 batters faced. That is the same statement as "under a tenth".
- The φ rows are identical. This test cannot choose φ either.

### T5–T7. The lineup card as an estimator (ridge with-or-without-you)

**Definition.** For each season, regress the team-game target on indicator columns for who started, with a dummy per team-season, and a ridge penalty per role. The regular and his stand-in are both columns, so the replacement is controlled for. Three models: offence on the nine batters; run prevention on the starting pitcher and eight fielders by position; ball-in-play residual on the same. Effects are runs per game started **relative to the teammates who filled in**: the team dummy absorbs the team's level, so effects are not comparable across teams. Penalty: one multiplier per model from {0.3, 1, 3, 10} × a base value, chosen on 1998–2014 out of fold. Solved densely per season (about 870 and 1,450 columns), not sparsely; it fits in memory.

**Held-out fit, 2015–2025** (same referee, rates from the other four folds):

| Target | Ridge slope | Ridge fit | Event-credit fit | Ridge − event |
| --- | --- | --- | --- | --- |
| Offence | 0.90 (0.27, 1.48) | 0.03% | 0.27% | −0.235 (−0.297, −0.175) |
| Run prevention | 1.03 (0.81, 1.24) | 0.32% | 0.58% | −0.264 (−0.346, −0.184) |
| Ball-in-play residual | 1.29 (−0.52, 2.87) | 0.008% | 0.032% | −0.024 (−0.062, +0.012) |

Put beside the event credit in one regression, the ridge predictor adds nothing for offence (−0.19; −0.89, +0.46) or total run prevention (−0.24; −0.57, +0.07). Its fielder part does add something beside plays-made (coefficient 5.7; 1.5, 9.4, on a heavily shrunk predictor) and so does its catcher part beside the running game (12.0; 3.5, 19.1). Both are tiny in size.

**Reliability, 2015–2025** (odd/even games by date order; consecutive seasons; minimum starts 40 per half and 80 per season, pitchers 10 and 20, catchers 30 and 60):

| Stat | Odd/even r | Year-to-year r | Event credit, same players: odd/even, year-to-year | Player-seasons (halves) |
| --- | --- | --- | --- | --- |
| Ridge batting effect | 0.01 (−0.03, 0.05) | 0.01 (−0.04, 0.06) | 0.36, 0.53 | 2,336 |
| Ridge starting pitcher | 0.13 (0.07, 0.19) | 0.24 (0.16, 0.31) | 0.31, 0.43 | 980 |
| Ridge fielder 3–9 (ball-in-play model) | 0.04 (−0.01, 0.09) | 0.10 (0.03, 0.17) | 0.27, 0.32 | 1,428 |
| Ridge catcher, all run prevention | 0.09 (−0.02, 0.19) | 0.02 (−0.12, 0.16) | 0.28, 0.31 | 328 |

Against Statcast outs above average, 2016–2025, 1,805 fielder-seasons [read: $WARDATA/savant/oaa_*.csv]: ridge fielding r = 0.12 (0.07, 0.17); the plays-made rating r = 0.51 (0.47, 0.54); ridge after removing plays-made 0.03 (−0.02, 0.08).

**Sanity leaderboard, 2025** (`results/t7_leaderboards_2025.csv`; ridge batting, runs per 150 starts relative to fill-ins, at least 100 starts).

| Top 10 | Runs | Bottom 10 | Runs |
| --- | --- | --- | --- |
| Corey Seager | +13.9 | Jackson Chourio | −11.4 |
| Lars Nootbaar | +11.1 | Willi Castro | −9.9 |
| Brandon Lowe | +10.3 | Nick Castellanos | −9.8 |
| Carlos Narváez | +9.7 | Wilmer Flores | −7.8 |
| Andrew Benintendi | +9.6 | Carlos Correa | −7.1 |
| J. T. Realmuto | +9.4 | Austin Riley | −6.9 |
| Cedric Mullins | +9.4 | Ke'Bryan Hayes | −6.3 |
| Josh Lowe | +8.2 | Kyle Isbel | −5.7 |
| Kyle Stowers | +7.0 | Junior Caminero | −4.9 |
| Adam Frazier | +7.0 | Austin Wells | −4.4 |

The list fails the sanity check, as the reliability says it should: it is mostly noise, and the fielding board spans only ±1 run. **Verdict: a single season of lineup cards cannot rate hitters or fielders.** Regulars sit too rarely and one game is too noisy. The same data is strong enough to referee event-based credit, because that only needs one slope from 48,000 games.

### Conservation

- The referee and the follow-the-player test move no credit.
- Baserunning to the runner: the runner gains exactly what the batter of that play loses; team totals unchanged.
- The "K/BB/HR + type, full plays-made" design is **not conserving**: a team's ball-in-play results beyond its fielders' plays-made ratings go to nobody. It is evidence about ownership, not a proposal. A conserving version would keep that leftover on the pitcher (as now) and label it unconfirmed.
- The ridge estimator shrinks, so it does not conserve. It was tested as an estimator only.

### Count of things tried

- Referee: 9 systems × 3 targets; ballast grids of 6 to 8 values per role, chosen on 1998–2014 only.
- Component regressions: 8, plus 7 by position, 2 game subsets, 1 regulars split, and the ballast sweeps shown.
- Ridge: 3 models × 4 penalty multipliers.
- Follow-the-player: 15 credits.
- About 70 intervals are reported. None is corrected for multiple looks. Results near the edge (the +0.052 for the type design, shortstop, baserunning-to-nobody) should be read as suggestive.
- Changed after seeing test output: the ballast grids were widened upward and pitchers batting were set to carry zero; the first run's test numbers moved by 0.01–0.02 and no conclusion changed.

## Threats

- **It rewards what repeats.** A zero slope means "not shown to be this player's", not "did not happen". For a reflective WAR this limits what the referee can decide.
- **Slope depends on ballast.** Levels (1.10, 1.39) are calibrations of shrunk rates. The offence ballast chosen on 1998–2014 (400 PA) over-shrinks for 2015–2025 (slope 0.99 at 200 PA).
- **Who sits is not random.** Controls for opposing starters, home, day-after-night and pitcher hand moved slopes by 0.02 or less, but hidden injuries and platoon choices are not controlled.
- **Tiny fit.** Lineups explain under half a percent of game-to-game variance. Differences between systems are hundredths of a percent; several are within noise.
- **φ and anything team-wide is invisible** to a within-team test. So are replacement level and positional adjustments.
- **Small leaks.** Season linear weights, league baselines, park factors and the opponent rates use the full season, including the fold being predicted. Opponent rates exclude games between the two clubs. I judge these small; not measured.
- **Fielding rates are per position** with no pooling across positions; a starter at an unfamiliar position is shrunk to the prior.
- **Starters are inferred** as the first batter seen in each lineup slot and the fielders on the first defensive play. A first-inning substitution would be misread; rare.
- **Replicas, not the sites.** "FanGraphs design" and "Baseball-Reference design" are the prior study's replicas from the same data.
- **Ridge effects are relative to teammates.** The team dummy removes the team's level, so the leaderboard is not a ranking across teams even apart from noise.
- **One implementation, no second pair of eyes.** The leak check and placebo are the only tests.

## Next

- **Make the referee the standard within-team test** for any credit move, with team-season-fold effects and fixed starter exposure. It runs in about 90 seconds.
- **Pool seasons for the ridge estimator.** One season is noise; a career-level fit with player effects shared across seasons (and no team dummy for movers) might reach usable reliability for catchers and fielders. Test before believing.
- **Split the pitcher's ball-in-play credit in the ledger** into the confirmed part (batted-ball type) and the unconfirmed part (his own residual), and show the second as its own labelled line.
- **Re-estimate the fielders' share as a reliability**, per position, from the ballast curve (about 4,000 outs), and check shortstop separately.
- **Use Statcast outs above average as the fielder rate** in this same referee for 2016+ and see whether its slope and fit beat the plays-made rating.
- **Add pitch-level catcher framing** (when the Savant pitch files are complete) as a credit and referee it: the faint catcher signal here says something is there.
- **The DH-day decomposition** was skipped.
