# Sharper context adjustments: component and directional park factors, opponent-by-opponent schedule, rest/travel, platoon

Agent `context-v2`, 2026-11-30. Code in this folder; result tables are the `*.json` and `*.csv` files beside this one. Retrosheet play-by-play 1998–2025 (5.08 million plate appearances). Fit seasons 1998–2014, test seasons 2015–2025; 2020 is excluded from the schedule and rest tests and flagged elsewhere.

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

**More detail did not make the adjustments better. The real findings are two leaks in how they get tested.**

- **Park.** I split the factor by event, batter side, the player's own event mix and hit direction. None beats one well-built run factor at explaining a hitter's home/road gap. Fitted fairly, all the detail together adds +4 per mille (interval −2 to +10). A side split alone hurts.
- **The prior study's park check was partly circular.** Its factor includes the player's own games. Leave them out and the explained share falls from 102 to 80 per mille.
- **The "remaining sixth" is a size problem, not missing detail.** A hitter's home park helps him 13–29% more than the visitors' factor says.
- **Schedule.** Rating each opposing pitcher without his matchups against this batter looks great (slope 1.47), but it is a leak. The batter's teammates' PAs from the same games stay in, so a pitcher's bad day makes the batter look good. Leave the batter's whole team out and pitcher level adds nothing over team level. A starters/bullpen split at team level (H12) does best, but the whole adjustment is under 1 run a season.
- **Rest/travel:** nothing replicates once home field is controlled. **Platoon:** count it as the player's value; 94% is his handedness.
- **v1 to v2 moves a regular 1.4 runs (SD),** mostly the park part; Texas moves most.

## Verdict table

| id | idea | status | one-line evidence |
| --- | --- | --- | --- |
| P1 | Component park factors (1B/2B/3B/HR/BB/K/ROE), regressed, three-year | refuted as an improvement | Each event shrunk on its own: explains 39‰ of the hitters' home/road gap against the scalar's 68‰ (−29, interval −42 to −18). Two-level (hierarchical) shrinkage: 65‰ (−3; −12 to +5) |
| P2 | Separate factors by batter side | refuted | The side-split scalar explains 50‰ against 68‰ (−18; −25 to −11). Its training-fitted weight is 0.20, and it adds −1.1‰ (−2.2 to +0.05) on test |
| P3 | Per-PA park term from the player's own event mix | inconclusive (no gain shown) | League mix 38‰, own mix 39‰. In the combined model, components plus mix add +4.1‰ (−2.4 to +9.6) |
| P4 | Directional park factors from `loc` (pull/centre/opposite) | refuted as an improvement | `loc` is 97–100% filled every season. Direction terms explain 33–40‰, and on top of the components they add +0.2‰. The follows-the-player check gives the best point estimate (+8‰ over the scalar), but its interval is −17 to +37 |
| P5 | Is the prior study's park check circular? | supported (new) | A factor that includes the player's own games explains 102‰; with them left out, 80‰. His median share of the pooled home-park sample is 3.2% |
| P6 | Does the component version remove the remaining sixth? | refuted | The leftover is a scale shortfall shared by every version: the fitted weight is 1.17 for the scalar and 1.18 for components alone. Home hitters get more from their own park than visitors do |
| S1 | Opponent-by-opponent schedule (the actual pitcher or batter faced, his matchups excluded) | refuted as an improvement over team level | With the batter's team left out: held-out slope 0.70 (0.17 to 1.31). Joint fit puts 0.66 (0.08 to 1.16) on team level and −0.18 (−0.98 to 0.76) on pitcher level |
| S2 | Leak: leaving out only the player's own matchups | supported (new) | Fake signal. Batters' slope is 1.47 (0.98 to 2.03); pitchers' is 1.42 (1.01 to 1.88) against 0.17 once clean |
| S3 | H12: starter vs bullpen exposure | supported, but small | The team-level starter/bullpen split is the best schedule term (after it, the residual slope on team level is 0.06 and on pitcher level −0.02). Exposure alone is worth SD 0.05 runs a season; the split differs from plain team level by SD 0.6 |
| R1 | I12: rest, travel, day after night | refuted / inconclusive | 11 coefficients. None is significant in both periods. Four agree in sign, and each roughly halves in the test seasons. At most about 0.05–0.1 runs a game |
| PL1 | M17: neutralise the platoon advantage share? | recommend no (keep as value) | SD 2.4 runs a season for regulars. 94% of it is batter handedness. The deployment part travels with the player (r 0.46 for movers, 0.60 for stayers). Individual platoon splits are noise (season r 0.06, career 0.21) |
| C2 | One joint game-level opponent fit | not run | Out of time. S1 suggests little gain at player level |

## Details

### 0. Common footing

- **Value of a plate appearance (PA):** its season linear weight (the average run value of that event class that season: out, 1B, 2B, 3B, HR, BB, HBP, K, ROE, IBB; `linear_weights.csv`), minus the season mean for the batter's type. Pitchers batting are judged against pitchers. Built by `build_pa.py` from the prior study's events parquet. Switch hitters are given the side opposite the pitcher.
- **Hit direction (`add_direction.py`):** the leading fielder digits of Retrosheet `loc`, mapped to left, centre or right, then to pull, centre or opposite for the batter's side. Every PA matched the raw file (match share 1.0000 in every season).
- **loc fill rate**, balls in play plus home runs (`loc_fill.csv`): 0.97–1.00 in every season. Lowest 0.967 (2020); 0.999+ from 2021. The coding style changes in 2021 (more `1`, `2` and `23` codes), which my mapping files under centre.

### 1. Park

**Factors** (`park.py`). A park is a home team's main site. Data are pooled over seasons t−1..t+1 while the site is unchanged, as in the prior study.
- **Home sample:** PAs at the park. **Road sample:** PAs in the home team's road games.
- **Event factor:** home rate / road rate, corrected for the park being missing from the road schedule (`f = raw·30/(29+raw)`).
- **Shrinkage:** in logs, toward 1, with weight σ²/(σ²+noise). The true spread σ² is estimated on 1998–2014 as variance minus Poisson noise.
- **Two factor builds:**
  - *opp:* only other teams' batting enters (visitors at the park; home teams against this team on the road), so a hitter's own results never enter the factor he is tested on.
  - *all:* every PA. This is the production version.

**Per-PA term variants** (8, plus 2 leave-self-out builds and 5 combined models):

| Variant | What it is |
| --- | --- |
| v1 | one additive run value per PA per park (the scalar) |
| v1h | v1 split by batter side |
| v2L | event factors by side, applied to the league event mix for that batter-side × pitcher-hand cell |
| v2 | the same factors applied to the matchup's own mix (batter and pitcher event rates combined by odds ratio around the cell's league rate, each shrunk with 200 PA, a fixed choice) |
| v2h | v2 with two-level shrinkage (the park's both-sides factor toward 1, each side's deviation toward 0) and a 7-season window |
| v3 / v3h | walks and strikeouts as in v2 / v2h; balls in play and home runs by direction (an additive factor on the value of a batted ball hit that way × the matchup's chance of hitting one that way, using the batter's own spray shrunk with 100 balls) |
| prior | the prior study's runs-per-game factor, for reference |

Every term is centred to zero per season.

**Conservation.** The same number is booked twice: −T on the batter and +T on the pitcher of the same PA. Every term is centred per season, so the league's batting and pitching totals are unchanged. A team's neutral target must remove the same ΣT on each side.

Switching v1 → v2 moves park correction between teammates (a fly-ball lefty against a ground-ball righty in the same park) and between a team's hitters and its pitchers. What one player gains, his teammates and his park-mates lose. The team-level change is mirrored in that team's neutral target.

**Headline test: same player, same team stint, same season, home vs road.**
- Sample: 2,538 hitter-stint-seasons with 150+ PA at home and 150+ on the road, 2015–2025.
- Weighted by `1/(1/n_home + 1/n_road)`.
- Every term is built from the *opp* factors and from each player's mix in his *other* seasons. Without that, a lucky home homer streak would raise both the gap and the term.
- Bootstrap: 400 resamples of player-stint-seasons.
- Same-season, within-player, so no carry-over between seasons is assumed. It does assume a hitter is equally good at home and on the road apart from park and home field. The intercept takes out home field.

| Term | Slope of the raw home−road gap on the term (1 = the term fully explains it) | Share of gap variance removed (‰) | Difference from v1 (‰) |
| --- | --- | --- | --- |
| v1 scalar | 1.29 (1.09, 1.49) | 68 (52, 85) | |
| v1h by side | 1.31 (1.06, 1.53) | 50 (35, 64) | −18 (−25, −11) |
| v2L components, league mix | 1.48 (1.15, 1.75) | 38 (25, 48) | −31 (−42, −21) |
| v2 components, own mix | 1.35 (1.07, 1.63) | 39 (27, 51) | −29 (−42, −18) |
| **v2h hierarchical components, own mix** | 1.29 (1.11, 1.49) | **65 (50, 81)** | **−3 (−12, +5)** |
| v3 direction | 1.83 (1.45, 2.20) | 33 (24, 41) | −36 (−46, −26) |
| v3h direction, hierarchical | 1.57 (1.29, 1.87) | 40 (29, 51) | −28 (−39, −17) |
| prior (all games, own games included) | 1.14 (1.00, 1.28) | 99 (77, 121) | +31 (+21, +40) |

- The prior study's numbers replicate: slope 1.14 before adjustment (theirs 1.16) and 0.14 (0.00 to 0.28) after (theirs 0.16).
- Excluding 2020 changes nothing (same sample size; no 2020 stint passes 150/150).
- Training seasons, 4,281 stints: the same ranking (v1 68, v2h 49, prior 109).

**Why the extra detail loses.** A single park-season-side home-run factor rests on about 150 home runs, so its standard error is about 0.1 in logs. The true spread across parks is 0.15. Splitting by event and side multiplies noise faster than signal.

The two-level build shows the side-specific part is real but small. Its true spread in logs is 0.041 for HR, 0.045 for 3B, 0.017 for 2B, 0.013 for K, 0.007 for BB, and about 0 for 1B and ROE. The both-sides spread is 0.13 for HR and 0.27 for 3B (`park_results.json`, "factor spread").

**Combined (stacked) models, fitted on 1998–2014 and scored on 2015–2025.** These give each layer the weight the training seasons say it has earned.

| Model | Training weights | Test share removed (‰) | Gain over S1 (‰) |
| --- | --- | --- | --- |
| S1 scalar | 1.17 | 71.5 (51.8, 90.4) | |
| S2 + side | 1.22, 0.20 | 70.4 | −1.1 (−2.2, +0.05) |
| S3 + components/mix (hierarchical) | 1.29, 0.81, 0.72 | 75.6 | +4.1 (−2.4, +9.6) |
| S4 + direction | 1.26, 0.79, 0.65, −0.10 | 75.8 | +4.3 (−1.6, +10.0) |
| S5 components alone | 1.18 | 68.3 | −3.3 (−14.1, +6.5) |

**Pitchers** (value allowed; 1,645 stints).
- v1 removes 85‰ and v2h 72‰ (−12; −24 to −1); prior 66‰.
- Combined models: components +0.5‰ (−1.4 to +2.2) and direction −0.1‰. Nothing beyond the scalar.

**The circularity (P5).** The scalar was built from all batters (*all*) and tested on 2015–2025 hitters:

| | Slope before | Slope after | Removed |
| --- | --- | --- | --- |
| His own games in the factor | 1.30 | 0.30 | 102‰ |
| His own games left out | 1.13 | 0.13 | 80‰ |

About a fifth of what the prior's style of factor "explains" is the player's own home/road luck fed back to him. Per player that is harmless in production: 3% of his own luck is removed. But it flatters any test that grades a factor against the same players' splits. The remaining gap between *opp* (68) and *all* with his games left out (80) is his teammates. They share real home-team effects with him: familiarity, and a roster built for the park.

**The remaining sixth (P6).** With clean factors the leftover slope is 0.13 (all, own games out) to 0.29 (opp), and both training-fitted scale weights exceed 1 (1.17 scalar, 1.18 components). Every build under-states how much a home player gains at home, and no detail fixes it. Candidate causes, none tested:
- home-team familiarity (Coors, Fenway's wall) [memory];
- rosters built to fit the park;
- the road sample's mix of parks.

So components do not remove it, and do not reduce dependence on handedness. For left-handed hitters, after v1 the residual slope on the side term is −1.0: the side-specific factor points the wrong way, i.e. it is noise.

**Follows the player** (supporting; assumes the player is equally good in both seasons, which favours stable components; the park term itself is not a skill, so this works the same on every variant).
- Sample: 416 hitters who changed teams between consecutive seasons, 300+ PA each, 2014–15 to 2024–25.
- Slope of the value change on the park-term change: v1 0.61 (−0.11, 1.29), v2h 0.65 (−0.00, 1.35), v3h 1.07 (0.07, 2.06).
- Share of value change removed: v1 6.6‰, v3h 14.8‰ (gain over v1 +8, interval −17 to +37).
- Inconclusive.

**Sizes**, production (*all*) build, regulars (400+ PA or BF), season sums. In this table "v2" means the independently shrunk components; v2h is in the next paragraph.

| Who | SD of park term v1 (runs) | v2h | prior | SD(v2 − v1) | Odd/even-game r of (v2 − v1) | Year-to-year r of (v2 − v1) |
| --- | --- | --- | --- | --- | --- | --- |
| Hitters | 2.6 | 2.8 | 2.9 | 1.3 | 0.95 | 0.58 |
| Pitchers | 3.3 | 3.3 | 3.7 | 1.2 | 0.72 | 0.56 |

SD(v2h − v1) is 1.3 runs for hitters and 1.4 for pitchers. The v2-minus-v1 difference is real and repeatable at player level, which is expected since it comes from his event mix. But "real and repeatable" here does not mean "more correct". The home/road test cannot tell v2h from v1.

**2025 leaderboard of our stat:** runs the park added (v2h), hitters with 300+ PA (`lb_context_2025_hitters.csv`).
- Most helped: Hunter Goodman (COL) +8.9, Jordan Beck (COL) +8.4, Mickey Moniak (COL) +7.4, Brenton Doyle (COL) +6.4, Tyler Freeman (COL) +5.7, Kyle Schwarber (PHI) +5.0, Ezequiel Tovar (COL) +4.8, Jarren Duran (BOS) +4.2.
- Most hurt: Cal Raleigh (SEA) −6.8, Julio Rodríguez (SEA) −6.5, Randy Arozarena (SEA) −5.7, J.P. Crawford (SEA) −5.4, Jorge Polanco (SEA) −5.1, Eugenio Suárez (ARI/SEA) −4.4, Francisco Lindor (NYN) −3.2, Luis Arráez (SDN) −3.2.
- Coors and T-Mobile Park sit at the two ends, as expected. Schwarber's own fly-ball mix in Philadelphia is a v2-type effect: v2 minus v1 is +5.6, the largest in `lb_park_movers_2025_hitters.csv`.
- 2025 component factors (`park_components_2025.csv`): Great American Ball Park HR 1.15–1.16 for both sides; T-Mobile Park K 1.09–1.13; Fenway LHB doubles 1.22.

### 2. Schedule, opponent by opponent (`schedule.py`)

Values are park-adjusted with v2h. Per-PA opponent quality, centred per season:

| Term | Built from | Fitted coefficient, batters | Fitted coefficient, pitchers |
| --- | --- | --- | --- |
| v1 | opposing team's rate in games against everyone but this player's team (prior design) | 0.15 | 0.00 |
| v15 | v1 split into the opposing team's starters and relievers, whichever he faced (H12) | 0.53 | — |
| v2 | the individual pitcher (batter) faced, his PAs against this player's whole team removed, shrunk (k = 385 PA for pitchers, 236 for batters, from noise / true-talent variance on 1998–2014) | 0.41 | 0.34 |
| v2p | the same, removing only the matchups with this player | 0.76 | 1.17 |

- Coefficients are fitted on 1998–2014 as the PA-weighted, season-demeaned slope of player value on the term.
- **Booking:** batters −c·term, pitchers +c·term on credit. Booked once on each, each side centred to zero per league-season. The largest league-season sum is 0.000 runs.
- The batter's and the pitcher's terms on one PA are different numbers. Neither is a run credited; both remove context. The team's neutral target must use the same sums.

**Held-out slopes, 2015–2025 excluding 2020** (4,669 batter stints and 5,279 pitcher stints, 100+ PA; bootstrap 300). 0 means value no longer depends on opposition; a perfect term would give 1 before adjustment.

| Batters | Before adjustment | After v1 | After v15 | After v2 |
| --- | --- | --- | --- | --- |
| slope on v1 | 0.58 (0.20, 0.93) | 0.43 | 0.06 (−0.32, 0.41) | 0.40 (0.02, 0.75) |
| slope on v15 | 1.08 (0.73, 1.46) | 0.94 | 0.55 (0.20, 0.93) | 0.90 |
| slope on v2 | 0.70 (0.17, 1.31) | 0.50 | −0.02 (−0.55, 0.58) | 0.29 (−0.24, 0.90) |
| slope on v2p (leaky) | 1.47 (0.98, 2.03) | 1.28 | 0.81 | 1.10 |

- Joint fit for batters on [v1, v2]: 0.66 (0.08, 1.16) and −0.18 (−0.98, 0.76). Regulars only (1,967 stints): 1.14 (0.29, 2.11) and −1.14 (−2.72, 0.35).
- Pitchers: before adjustment, slope on v1 0.12 (−0.25, 0.45) and on v2 0.17 (−0.26, 0.59); joint 0.06 and 0.11, both indistinguishable from 0. The leaky v2p gives 1.42 (1.01, 1.88).

**Reading it.**
- The opponent effect on batters is real out of sample but small.
- Pitcher-level detail adds nothing measurable once it is built cleanly.
- The starter/bullpen split at team level does best: after it, nothing is left on v1 or v2. But its fitted coefficient (0.53) is half its held-out slope (1.08), so the size is uncertain.
- For pitchers the opposition term is barely detectable at all.
- **The leak (S2)** is the main methodological finding. A "batters he faced, his own matchups excluded" rating keeps his teammates' plate appearances from the same games: the same weather, umpire, bullpen state and score. It manufactures a slope near 1.4–1.5 that looks like a perfect adjustment. Any future pitcher- or batter-level opponent rating (H5, H6, DRC+-style) must leave out the player's whole team, or at least the whole game.

**Disagreement with the prior study, unresolved.** The prior fitted 0.62 and 0.60 for the team-level coefficients; I get 0.15 and 0.00 in training (0.58 and 0.12 as held-out slopes).
- Reproducing the prior's estimator (through the origin on season sums) on my values gives −0.03 in training and 0.47 in test.
- So the difference lies in the value being regressed: the prior used RE24 batting plus baserunning and context run prevention; I use linear weights, park-adjusted. The estimator is not the cause.
- I did not chase it further. The training/test instability is itself evidence that the team-level schedule coefficient is poorly identified.

**H12 (starter vs bullpen exposure).**
- Starters allowed more than relievers by 0.0045–0.0064 runs per PA in 1998–2016, but only 0.0008–0.0015 since 2019.
- Regulars' share of PA against relievers: mean 0.355, SD 0.044.
- So pure exposure is worth SD 0.05 runs a season.
- The v15 split differs from v1 by SD 0.6 runs a season. That comes from teams' bullpens differing from their rotations, not from who faces more relievers.

**Sizes**, regulars 400+ PA or BF, booked at the fitted coefficients:

| | v1 | v15 | v2 | v2p |
| --- | --- | --- | --- | --- |
| Hitters, SD runs per season | 0.22 | 0.82 | 0.35 | 0.68 |
| Pitchers, SD runs per season | 0.00 | — | 0.40 | 1.38 |
| Team-season net, SD runs | 2.4 | — | 3.4 | — |

- Hitters: SD(v2 − v1) 0.20; correlation of v1 and v2 0.86.
- The prior study reported 0.9 for hitters, 1.1 for pitchers and 9.2 for teams, at its larger coefficients.

**Reliability of the opposition faced** (exposure is not a skill; high values mean it is systematic). Batters: odd/even games r 0.79 for v1 and 0.42 for v2; year to year 0.51 and 0.42. Pitchers: 0.15 and 0.11; year to year 0.25 and 0.20. v2 − v1 for batters: odd/even 0.45.

**Follows the player.** 350 batter moves and 249 pitcher moves. Slopes from −0.7 to +0.3 with no ranking; uninformative, because opposition barely changes when a player switches teams.

**2025 leaderboard, runs the opposition added (v2, hitters 300+ PA).**
- Easiest: Zach McKinstry (DET) +0.44, Mike Yastrzemski +0.43, Kerry Carpenter (DET) +0.41, TJ Friedl +0.39, Alec Bohm +0.39.
- Hardest: Vladimir Guerrero Jr. (TOR) −0.48, José Caballero −0.43, Lars Nootbaar −0.43, Jacob Wilson −0.41, George Springer (TOR) −0.40.
- The AL East and the Central divisions show at the two ends. All values are under half a run.

### 3. Rest, travel, day after night (`rest.py`)

**Design.**
- Unit: one team's batting in one game (81,892 team-games in 1998–2014; 48,058 in 2015–2025 excluding 2020).
- y: park-adjusted value per PA. Two-way fixed effects for batting team-season and fielding team-season.
- 11 covariates were declared before the fit: day game after a night game the previous day, an off day before, first game at a new site, hours of time zone moved east, hours moved west (each for the batting and the fielding team), plus a second game of a doubleheader.
- Controls: batting team at home; day game.
- Effects are in runs per team-game (× 38 PA). Intervals bootstrap batting team-seasons.

**Spec revision, disclosed.** My first spec had no home or day control, and its doubleheader flags were collinear (the same for both teams). Travel then looked large: −0.14 runs batting and +0.28 fielding. That was home-field advantage, because visitors travel far more often. The table is the corrected spec, which is the one I believe.

| Covariate | Fit 1998–2014 | Test 2015–2025 |
| --- | --- | --- |
| batting team rested | +0.11 (0.03, 0.18) | +0.04 (−0.07, 0.15) |
| fielding team rested | −0.17 (−0.24, −0.09) | −0.04 (−0.14, 0.07) |
| fielding team just travelled | +0.10 (0.05, 0.16) | +0.06 (−0.04, 0.16) |
| fielding team moved west (per hour) | −0.08 (−0.13, −0.03) | −0.03 (−0.10, 0.06) |
| batting team moved west (per hour) | +0.01 | −0.06 (−0.12, −0.00) |
| batting team day-after-night | −0.19 (−0.49, 0.14) | +0.39 (−0.10, 0.86) |
| fielding team day-after-night | +0.11 (−0.23, 0.44) | −0.46 (−0.93, 0.01) |
| doubleheader game 2 | −0.09 (−0.26, 0.07) | −0.05 (−0.24, 0.16) |
| batting team travelled; east moves | all within ±0.05, not significant | |
| *home (control)* | +0.34 (0.30, 0.38) | +0.31 (0.26, 0.37) |

**Reading it.**
- At 5% with 11 tests you expect about 0.5 false positives per period. Training has 4 nominal hits, test has 1 (opposite in sign to training).
- None is significant in both periods. The four that agree in sign (rested teams do slightly better; a fielding team that just travelled allows slightly more) roughly halve out of sample.
- The day-after-night flags are nearly collinear between the two teams and unstable.
- At most a few hundredths to a tenth of a run per affected game. Applying the training coefficients to 2015–2025 gives a team-season exposure SD of 1.3 runs. That is an upper bound, since it is mostly noise in the coefficients.
- **Not worth booking.** If it ever were booked, it would be a team-level environment term spread over the team's players by PA and BF, and zero-sum over the league.
- The home control (+0.31 runs a game) sits where home-field advantage is usually put [memory].

### 4. Platoon exposure (`platoon.py`)

**Measures.**
- League platoon gap (value with the advantage minus without): 8.4 runs per 600 PA on average, 0.009–0.021 runs per PA by season.
- League share of PA with the advantage: 0.555 (1998), 0.546 (2025).
- Exposure value = (his share with the advantage − league share) × gap × PA. This is what a cell baseline (M17) would remove.
  - Regulars: SD 2.4 runs a season; 5th to 95th percentile −3.3 to +4.0.
  - Part-timers (100–399 PA): SD 1.0.

**Who owns it?**
- Batter kind explains 94% of the share. Mean share: lefties 0.77, righties 0.29, switch hitters 1.00.
- The deployment part left over (the manager's platoon choices) persists year to year: r 0.60 for stayers (n 5,190) and 0.46 for movers (n 1,740). It mostly travels with the player.
- A player's own platoon split is barely a trait. Season odd/even r 0.06 (n 5,752); career, even against odd seasons, r 0.21 (n 584; 300+ PA per cell). This matches the usual advice to regress splits heavily [memory: Tango, Lichtman, Dolphin, _The Book_].

**The case for neutralising it** (M17).
- A sheltered platoon bat only faces pitchers he can hit. Judging him against his cell lets you compare him with an everyday player per PA.
- It is how he was used, not what he did against a neutral mix.

**The case against.**
- WAR here is reflective. The runs happened, and a left-handed or switch-hitting bat really does produce more against a league that is about 70% right-handed pitchers.
- The owner's test is what a team gains or loses when the player arrives or leaves. A lefty's advantage leaves with him, and the deployment part travels too (r 0.46 for movers).
- Context-neutral means park, schedule, league and era, the things he does not bring with him. Handedness and switch-hitting are his.
- Neutralising would debit every switch hitter about 4 runs (Lindor, Perdomo, Raleigh, De La Cruz and José Ramírez lead 2025, `lb_platoon_exposure_2025.csv`). It would credit right-handed everyday hitters about 3 (Taylor Ward, Altuve, Witt, Judge).

**Recommendation: keep it in WAR.** Show a "platoon-neutral rate per PA" beside it as a descriptive stat for comparing part-timers. No booking, so nothing to conserve. If M17 is ever adopted, the cell baselines are zero-sum within each league-season and the team target needs no change.

### 5. What changes in 2025, v1 to v2 (`movers.py`; our values only)

- **v1:** the prior study's runs-per-game park factor, plus the team-level schedule at the prior's coefficients (0.62 / 0.60).
- **v2:** hierarchical component park factors with the player's own mix (v2h), plus clean pitcher-level and batter-level schedule (team left out, coefficients 0.41 / 0.34).
- v2 is a *candidate*, not a recommendation; see Next.

| | n | SD of total change (runs) | Park part | Schedule part | Share moving > 2 runs |
| --- | --- | --- | --- | --- | --- |
| Hitters 300+ PA | 277 | 1.37 | 1.35 | 0.33 | 14% |
| Pitchers 300+ BF | 187 | 1.45 | 1.44 | 0.46 | 12% |

**Biggest movers** (runs added to the player's value by the switch; `lb_v1_to_v2_movers_2025_*.csv`):
- Hitters down: Jarren Duran −4.2, Corey Seager −4.1, Wyatt Langford −3.9, Adolis García −3.5, Marcus Semien −3.4, and three more Rangers.
- Hitters up: Ketel Marte +3.2, Eugenio Suárez +3.2, José Ramírez +2.8, Luis Arráez +2.8, Trea Turner +2.8.
- Pitchers up: Jack Leiter +5.8, Jacob deGrom +5.7, Patrick Corbin +4.5, Tyler Mahle +3.9 (all Rangers), Colin Rea +3.4.
- Pitchers down: Cristopher Sánchez −3.5, David Peterson −3.5, Tanner Bibee −3.4, Gavin Williams −3.3, Jesús Luzardo −3.3.

**Why Texas moves most.** The runs factor says Globe Life Field took about 55 runs off the Rangers' batting in 2025. The scalar event factor (v1) says 49. v2h says 9.

The likely cause is v2h's longer window: 7 seasons at the same site, so 2022–2025 here, against 2024–2025 for the three-season factor. It is not the player mix. **Not verified.**

Much of the 2025 movement is a window choice, and the home/road test cannot say which window is right.

## Threats

- **The test is noise-dominated.** Park terms explain only 4–10% of a hitter's home/road gap, because a season's split is mostly luck. Differences of a few per mille need the intervals given, and several are close to zero.
- **Factor choice decides the test.** *Opp* factors exclude the home team's own batting. That removes the circularity (P5), but it also leaves out real home-team park effects. That is part of why every slope is above 1.
- **No tuning on test, but stated choices.** The window (3 or 7 seasons) is fixed by design. The mix shrinkage (200 PA, 100 balls) is a fixed choice. Shrinkage spreads, schedule coefficients and combined-model weights are all fitted on 1998–2014. The three-season window uses season t+1, as the prior did. That is fine for a reflective, after-the-season number; an in-season product would only have past seasons.
- **Multiple comparisons, counted.**
  - Park: 8 term variants, 2 leave-self-out builds, 5 combined models, each for 2 roles.
  - Schedule: 4 terms × 2 sides.
  - Rest: 11 coefficients × 2 periods, with one disclosed respecification.
  - Platoon: one definition.
  - Intervals are not corrected.
- **Coding risks.**
  - The `loc` mapping changes style in 2021.
  - Switch hitters are assigned to the opposite side by rule.
  - Home team is taken from `gid[:3]`; neutral-site games get no park factor.
  - Starter = his team's first pitcher of the game, so openers count as starters.
  - The schedule rating for 2020's regional season is not comparable, and 2020 is excluded from those tests.
- **The prior-vs-mine schedule coefficient gap is unexplained.** If the prior's coefficients are right, both schedule versions here are under-booked by a factor of 2 to 4. The conclusion that pitcher-level adds nothing over team level does not depend on the coefficient size.
- **Stability assumption.** The follows-the-player checks for park and schedule assume equal talent across seasons. That assumption is biased toward stable, i.e. predictive, components. Here both were inconclusive anyway.
- **Double counting.** None is introduced:
  - Park: one number per PA, booked on two sides, centred.
  - Schedule: booked once per side, each centred to zero.
  - Rest and platoon: not booked.

## Next

1. **Fix the scale, not the detail.** Home hitters get more from their park than visitors do (trained weight 1.17). Build the park factor from all batters with the player's own games left out (80‰, the best clean build). Then test whether a separate "home familiarity" term, booked to home-team players under conservation, beats a plain rescale. Needs a mover test on home-team players only.
2. **Settle the window and basis question behind the Texas swing.** Compare 3-, 5- and 7-season scalar factors on the home/road test, fitted on 1998–2014. This is a cheap rerun of `park.py`.
3. **Statcast batted-ball physics for direction** (2021–2025; the lead's pitch parquet). Spray angle plus launch angle, not `loc`'s 3 bins, might give direction a real signal where `loc` failed. Hold out by a pre-declared rule, e.g. fit 2021–2023 and test 2024–2025.
4. **Any player-level opponent rating must leave the whole team (or game) out** (S2). This applies to H5 pitch drain, H6 and DRC+-style work.
5. **Resolve the schedule coefficient.** Refit with the prior's value definition (RE24 plus baserunning) against mine on the same rows. Then try C2's joint game-level fit, out of block, which removes the two-step noise that likely attenuates the coefficients.
6. Rest/travel and the platoon share: no further work recommended.

**Considered and rejected:** half-season (other-half) team tests. Not built, per the owner's rule.

## Reproducing

```bash
python3 poc/value-discovery/agents/context-v2/build_pa.py       # PA table (scratch/, ~1 min)
python3 poc/value-discovery/agents/context-v2/add_direction.py  # adds loc direction (~3 min)
python3 poc/value-discovery/agents/context-v2/park.py           # part 1 (~3 min)
python3 poc/value-discovery/agents/context-v2/schedule.py       # part 2 (~1 min)
python3 poc/value-discovery/agents/context-v2/rest.py           # part 3 (~3 min)
python3 poc/value-discovery/agents/context-v2/platoon.py        # part 4 (~1 min)
python3 poc/value-discovery/agents/context-v2/movers.py         # 2025 movers and leaderboards (~1 min)
```

Single-threaded; memory kept small by working one season at a time where it mattered (peak not measured). All randomness is seeded. The scratch tables (`scratch/`, about 220 MB) were deleted after the run; the scripts rebuild them in order.
