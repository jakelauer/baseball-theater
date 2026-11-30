# Play-level validation 2: runners, forced errors, catchers and arms

## Summary

For each credit seam I checked, play by play over 2016-2025, whether credit lands on the player whose independently measured physical trait (Statcast sprint speed, home-to-first time, catcher pop time, the leads pitchers allow, pitch-difficulty-based expected passed balls and wild pitches, outfield arm strength) explains it. No stability assumption is needed: every comparison uses the same plays.

- **Batter vs runner on advancement.** Sprint speed explains part of the advancement leftover, but the batted ball explains much more. The split that puts the least credit on the wrong player, measured per player-season, gives **0.45 of it to the runner** (interval 0.40-0.45, the same in odd and even seasons). Both "all to the runner" and "all to the batter" put credit on the wrong man. The owner's runner-presence credit tracks the runner's speed (r = 0.37) and is clean of his hitters' contact quality (r = -0.01).
- **Forced errors are real but small.** A batter-runner at 29+ ft/s reaches on error on 2.5% of ground balls, against 1.8% below 26 ft/s, with fielder, ball and situation held fixed. Lead runners draw throwing errors, and fast runners draw catchers' throwing errors on steals (4.3% vs 1.9%). Credited to the runner, the speed-caused part is worth only about **0.4 runs a season** for the fastest regulars. Infield hits are worth 2.6 runs.
- **Double plays avoided** belong to the batter (99.6% of the speed effect).
- **Steals:** the catcher's share of the battery's measurable part is 0.35 (0.25-0.47). The player-level loss curve is flat between 0.5 and 0.75, so the current half-and-half split is defensible.
- **Passed balls and wild pitches:** the scorer's rule gives catchers about a quarter of the blocking value Statcast credits them with. About 1.9 runs per catcher-season are misplaced.
- **Arms:** credit for kills, and for holds once speed and the batted ball are removed, lines up with arm strength (r ≈ 0.23-0.25). Raw hold credit does not (r = 0.07).

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| S1a: runner share of advancement leftover = 1 (current prior study) | refuted | Player-level misattribution: 1.52 runs RMS at s=1 vs 0.70 at s=0.5. Runner credit correlates 0.21 (0.18, 0.25) with his batters' ball quality. |
| S1b: runner share = 0 (all to batter) | refuted | 1.26 runs RMS. Batter credit correlates 0.19 (0.15, 0.22) with the speed of the runners ahead of him. |
| S1c: runner share ≈ 0.45 | supported | Minimum misattribution at s = 0.45 (0.40, 0.45) over 2,607 player-seasons. Odd and even seasons both give 0.45. |
| S1d: owner's runner-presence credit (slot / base-open weights) | supported (attribution-clean) | r = 0.37 with own sprint speed, r = -0.01 with his hitters' ball quality (4,481 player-seasons). |
| S1e: share differs by play type | supported | Runner share of the play-level explained variance: 1B with a runner on 1st 0.05, 1B with a runner on 2nd 0.13, 2B with a runner on 1st 0.43 (0.34, 0.47), tag-ups < 0.01. |
| S2a: fast batter-runners force errors on ground balls | supported (small) | Adjusted reached-on-error rate +0.17 pp per ft/s (0.14, 0.19). The ≥29 ft/s tier is +0.3 pp vs 27-28 in both odd and even seasons. |
| S2b: fast batter-runners force throwing errors | supported (weak) | +0.10 pp per ft/s (0.07, 0.13), seasons with consistent '/TH' coding only. The tier contrast is significant in even seasons only. |
| S2c: lead runner forces errors on double-play balls | supported | Throwing errors +0.14 to 0.19 pp per ft/s of the runner on first. None from the batter. |
| S2d: fast runners force catcher throwing errors on steals | supported | E2 throwing error on 4.3% of attempts at ≥29 ft/s vs 1.9% below 26. Adjusted ≥29 vs 27-28: +0.76 pp (0.08, 1.40). |
| S2e: forced-error credit is worth much | refuted | Speed-caused reached-on-error value is about 0.44 runs a season for the fastest regulars, SD 0.28 runs among regulars. |
| S3a: infield hits are the runner's (speed) | supported | Infield hit rate on grounders: 4.8% (<26 ft/s) to 10.2% (≥29), +1.0 pp per ft/s (0.98, 1.07). Worth 2.6 runs a season for the fastest regulars. |
| S3b: double plays avoided are shared with the runner on first | refuted | Double-play rate -4.6 pp per ft/s of batter speed vs -0.2 to -0.3 pp for the runner on first. The runner's share of the speed effect is 0.4%. |
| S4a: steal credit 50/50 pitcher/catcher | supported (cannot be improved much) | Catcher share of the battery's explained variance is 0.35 (0.25, 0.47). Player-level loss is 0.245 runs at c=0.5 and 0.233 at c=0.75. |
| S4b: any fixed steal split is clean | refuted | Pitcher steal credit per attempt correlates 0.20 with his catchers' pop time. Catcher credit correlates 0.13 with his pitchers' leads allowed. |
| S4c: scorer's passed-ball / wild-pitch rule gives catchers their blocking value | refuted | Slope on the catcher's own (Savant) part is 0.22, i.e. a quarter. All-to-catcher fixes that (slope 1.04) but also charges him for pitch difficulty (slope 1.04). |
| S5a: outfield kills credit tracks arm | supported | r = 0.25 (0.19, 0.32) with arm strength. Not contaminated by runner speed (-0.03) or ball quality (-0.07). |
| S5b: raw hold credit tracks arm | refuted | r = 0.07 (-0.02, 0.16). Contaminated by the balls he fielded (-0.45). |
| S5c: speed- and ball-adjusted hold credit tracks arm | supported | r = 0.23 (0.16, 0.30) with arm, 0.02 with ball quality. But odd/even-day reliability is only 0.06. |

## Details

### Data, sample, split, number of variants

- **Plays.** Retrosheet 2016-2025 regular season, 1.78M rows. Each row is matched to the prior study's run-expectancy columns (`dre`, `s_pre`); `lib.build` asserts that gid and batter agree row by row.
- **Physical measures.** All are Baseball Savant player-season leaderboards, downloaded for this study into `scratch/savant/`, at most one request every 3.6 s, with the BaseballTheater User-Agent; robots.txt allows all; none were refused:
  - sprint speed and home-to-first time (in `$WARDATA/savant`), for players with ≥10 competitive runs;
  - catcher pop time, exchange and max-effort arm (`poptime`, 2016+);
  - pitcher running game (lead distances, 2016+);
  - catcher blocking (`blocking`: actual vs expected PB+WP, 2018+);
  - arm strength (2020+);
  - baserunning run value (`brv`, used only as a comparator).
  - Ids are crosswalked with the Chadwick register.
- **Pre-declared split.** Physical data exist only from 2016, so the 1998-2014 / 2015-2025 rule cannot apply. Anything fitted (regression coefficients) is fitted on odd seasons (2017-2025) and judged on even seasons (2016, 2018, 2022, 2024). 2020 is left out of both. Dose-response tables are reported separately for odd and even seasons.
- **Intervals.** 95% intervals are bootstraps:
  - play-level shares: 400 random blocks of games, 200-300 replicates;
  - tier effects and slopes: whole batter-seasons or runner-seasons, 400 replicates;
  - player-level correlations: whole players, 300 replicates.
- **Variants tried, for the multiple-comparisons count.**
  - Five advancement play types, plus all pooled, each with and without arm (12 decompositions).
  - Five ground-ball outcomes × two halves, four speed slopes, two home-to-first slopes.
  - Three double-play-ball outcomes; two steal-error outcomes.
  - Steal shares at five fixed values.
  - Passed ball / wild pitch at five fixed rules.
  - Three outfield rules × two sample sets.
  - One discarded first run of the advancement script: its "no measured arm" indicator also flagged infield singles, which leaked where the ball went into the arm share (arm share 0.31). Moved into the ball part; corrected arm share 0.004.
- **No tuning.** No result was tuned to look better. Each grid (s, c) is reported whole.

### The criterion for "which allocation does the physical record support"

A play's leftover L (its run value minus the mean for that play type in that base-out state) is shared between players. I regress L on descriptors that each belong to one player, and each part's covariance share of the prediction (cov(part, prediction) / var(prediction), which adds to 1) is that player's measurable part. For a fixed share rule (player k gets s_k·L), the expected squared credit landing on the wrong player is Σ_k [s_k²·T − 2·s_k·V_k + V_k], where V_k is player k's variance part and T is the total. With Σ s_k = 1, this is minimised at s_k = V_k / T. So at the level of a single play, the best fixed share equals the explained-variance share. At the player-season level, a player's parts add up over many plays, so I also compute directly, for each candidate share, the root-mean-square difference between credited and physically attributable runs per player-season. The **player-season figure is the one that matters**: credit is read by player, not by play.

Two caveats on this criterion:
- The unexplained part of L (most of it: R² is 0.03-0.10 on hits, 0.25-0.66 on tag-ups) is split by the same rule. The criterion does not say who caused it.
- The runner's part is measured only through speed, not reads or jumps, so it is a floor on the runner's true part.

### Seam 1: batter vs runner on advancement (`advance.py`)

Opportunities, regular seasons 2016-2025:

| Play type | n |
| --- | --- |
| Single, runner on 1st | 78,088 |
| Single, runner on 2nd | 46,123 |
| Double, runner on 1st | 23,854 |
| Caught fly, runner on 3rd (tag-up) | 15,457 |
| Caught fly, runner on 2nd, 3rd empty (tag-up) | 24,577 |

Descriptors:
- runner: his sprint speed;
- batter: his speed, plus the batted ball's Retrosheet location code (zone, depth, hardness modifiers) and hit type;
- other runners: their speeds;
- arm: the fielding outfielder's arm (2021-25).

Play-level shares (test seasons):

| Play | Runner (speed) | Batter (ball + speed) | Arm | Runner effect, runs per ft/s | Runner share among the two |
| --- | --- | --- | --- | --- | --- |
| 1B, runner on 1st | 0.047 | 0.87 | 0.003 | 0.0073 | 0.05 (0.03, 0.07) |
| 1B, runner on 2nd | 0.129 | 0.87 | 0.010 | 0.025 | 0.13 (0.09, 0.15) |
| 2B, runner on 1st | 0.428 | 0.57 | 0.005 | 0.037 | 0.43 (0.34, 0.47) |
| Tag-up from 3rd | 0.003 | 0.997 | ≈0 | 0.009 | < 0.01 |
| Tag-up from 2nd | 0.002 | 0.998 | ≈0 | 0.003 | < 0.01 |
| All pooled | 0.097 | 0.90 | 0.004 | 0.0076 | 0.10 (0.08, 0.11) |

On tag-ups the depth of the fly decides nearly everything. Slow runners simply are not sent on shallow flies, so their speed shows up as decisions, not as outcomes.

Player-season level (runner-seasons and batter-seasons with ≥20 opportunities; 3,274 and 3,267):

| Check | r | 95% interval |
| --- | --- | --- |
| Runner leftover per opportunity vs own sprint speed | 0.44 | (0.40, 0.47) |
| Runner leftover vs the ball quality of his batters (contamination of "all to runner") | 0.21 | (0.18, 0.25) |
| Batter leftover vs speed of the runners ahead of him (contamination of "all to batter") | 0.19 | (0.15, 0.22) |
| Batter leftover vs his own ball part | 0.35 | |
| Owner's runner-presence credit vs own speed | 0.37 | |
| Owner's runner-presence credit vs his batters' ball quality | -0.01 | |

Odd/even-day reliability within a season: runner leftover 0.16; batter leftover 0.04.

Misattributed runs per player-season (RMS, 2,607 players with ≥60 opportunities as batter or runner):

| Runner share s | 0 | 0.25 | 0.5 | 0.75 | 1 |
| --- | --- | --- | --- | --- | --- |
| RMS runs | 1.26 | 0.82 | 0.70 | 1.02 | 1.52 |

- The best share on a 0.05 grid is 0.45 (bootstrap over players: 0.40-0.45), the same in odd and even seasons.
- The play-level shares are lower than this because a runner's speed is the same on every play and adds up over a season, while the ball part varies from play to play.

Why it matters who gets it. Changing the rule from s = 1 to s = 0.5 moves an SD of 1.9 runs per player-season between teammates (95th percentile of the absolute change: 3.7 runs). The season SDs of runner and batter leftover are 2.5 and 2.7 runs.

The presence version is cleaner than either fixed share. It already strips the batter's event, so it does not pick up the hitters' contact. Its speed link (0.37) is a little below the raw leftover's (0.44).

Comparator, not a yardstick (`brv_check.py`): our runner leftover agrees with Savant's own extra-bases run value at r = 0.58 (1,938 runner-seasons). Savant's figure per opportunity tracks sprint speed at r = 0.66, better than ours (0.44). Savant sees throws and fielder positions that Retrosheet does not, so a Statcast-context leftover would attribute more cleanly.

Sanity (our stat, total advancement leftover as runner):
- Top: Corbin Carroll 2023 (+9.6 runs, 30.1 ft/s), Brett Gardner 2016, Christian Yelich 2023, Nico Hoerner 2023, José Ramírez 2016.
- Bottom: Vladimir Guerrero 2023 (-11.1), Edwin Encarnación 2017, Eugenio Suárez 2019, Wilson Ramos 2018, Víctor Martínez 2016.

### Seams 2 and 3: forced errors, infield hits, double plays (`errors.py`)

**Ground balls, 471,054 in play** (5,093 batter-seasons with sprint speed, 2016-25 excluding 2020). Linear probability models with these controls:
- Retrosheet location code;
- first fielder's position;
- base-out state;
- season;
- batter's side;
- the first fielder's own error rate on his other grounders that season (leave-one-out, shrunk; this is the "controlling for fielder" step).

Adjusted effects in percentage points vs the 27-28 ft/s tier (odd seasons / even seasons):

| Outcome | <26 | 26-27 | 28-29 | ≥29 | Raw rate <26 → ≥29 |
| --- | --- | --- | --- | --- | --- |
| Reached on error | -0.34 / -0.52 | -0.05 / -0.15 | +0.24 / +0.13 | **+0.32 (0.10, 0.56) / +0.30 (0.07, 0.54)** | 1.8% → 2.4-2.6% |
| Any error | -0.52 / -0.69 | -0.18 / -0.25 | +0.30 / +0.18 | +0.39 / +0.44 | 2.7% → 3.6-3.7% |
| Throwing error* | -0.20 / -0.24 | -0.08 / -0.06 | +0.09 / +0.17 | +0.09 (-0.11, 0.32) / +0.32 (0.05, 0.56) | 1.2-1.3% → 1.7-1.8% |
| Infield single | -2.1 / -2.0 | -1.2 / -1.0 | +1.0 / +1.2 | +2.8 / +2.6 | 4.8% → 10.2% |
| Safe at first (any way) | -4.6 / -4.5 | -2.1 / -2.3 | +2.4 / +2.3 | +4.8 / +4.5 | 26.6% → 36% |

\*Throwing errors use seasons other than 2017-18. Retrosheet's '/TH' tag appears on only about 450 plays in each of those seasons, against 1,200-1,600 in every other season: a coding change, not baseball.

Slopes per ft/s (all seasons, batter-season clusters):
- reached on error +0.17 pp (0.14, 0.19);
- any error +0.24 pp (0.21, 0.27);
- throwing error +0.10 pp (0.07, 0.13);
- infield hit +1.02 pp (0.98, 1.07).

Home-to-first time gives the same picture: reached on error -1.0 pp per second slower (-1.2, -0.85); infield hit -7.5 pp per second.

**Run value.**
- Reaching on error instead of being put out is worth 0.76 runs in the same state; an infield hit instead of an out, 0.72.
- Crediting only the speed-caused part, relative to an average runner, the fastest regulars (≥29 ft/s, ≥100 grounders, 177 player-seasons, about 158 grounders each) gain **+0.44 runs a season from errors** and +2.6 runs from infield hits. Among regulars the SDs are 0.28 and 1.6 runs.
- Of a fast runner's reached-on-error events, only about an eighth (vs an average runner), or about a quarter (vs the slowest), is speed-caused. The rest is ordinary fielder error.
- So the prior study's forced-error component (about ±1.3 runs a season, which gives the runner every error) gives runners several times more than the physics supports. Crediting the runner with the **speed-predicted excess**, not the raw count, is the justified version.
- Where it comes from: the first fielder. Because each infielder faces a near-average mix of runners, the SD of runs moved away from infielders is tiny: 0.04 runs (errors) and 0.25 runs (infield hits) per infielder-season, at most 0.9. The credit moves almost entirely toward runners, not away from particular fielders.

**Double-play balls, 88,170** (runner on first, under two out, both speeds known):
- Double-play rate: -4.6 pp per ft/s of the **batter** (-4.8, -4.3) vs -0.3 / -0.2 pp of the runner on first (odd interval excludes 0, even does not). The runner's share of the speed effect is 0.4%, so "double play avoided" credit belongs to the batter.
- Errors on these plays rise with **both** speeds, and the runner on first's part is 0.42.
- **Throwing** errors rise only with the lead runner: +0.19 pp (0.08, 0.31) odd, +0.14 pp (0.03, 0.24) even, per ft/s; the batter's slope is ≈0. That is the owner's "rushed throw" effect, on the lead runner.

**Steal attempts, 32,870** (runner speed known, excluding 2020):
- Any error: 3.1% (<26 ft/s) to 4.9% (≥29).
- Catcher throwing error: 1.9% to 4.3%. Adjusted ≥29 vs 27-28: +0.76 pp (0.08, 1.40), controlling for the catcher's own error rate.

### Seam 4: catcher vs pitcher (`battery.py`)

**Steals of second**, 20,791 pure attempts with all measures. The attempt's run value was regressed on these descriptors:
- catcher: pop time to 2B, max-effort arm, exchange time;
- pitcher: primary lead and secondary lead allowed (Statcast, season), throwing hand;
- runner: sprint speed.

Effects:
- Pop time: +0.39 runs per second slower (0.16, 0.62).
- Primary lead: +0.026 runs per foot (0.014, 0.039).
- Secondary lead: +0.013 per foot (0.011, 0.015).
- Runner: +0.016 per ft/s.
- Arm (given pop time) and throwing hand: ≈0.

Test-season shares of the explained variance:
- catcher 0.30, pitcher 0.55, runner 0.14;
- **catcher share of the battery 0.35 (0.25, 0.47)**, 0.32 on all seasons;
- this agrees with battery-running's identity-based pitcher share of 0.60 (0.51, 0.68) [read: agents/battery-running/out/steal.txt].

Player level, 454 catcher-seasons and 535 pitcher-seasons:
- Catcher credit per attempt correlates 0.47 with his own pop time, and 0.13 with his pitchers' leads.
- Pitcher credit correlates 0.30 with his own leads allowed, and **0.20 with his catchers' pop time**.
- So any fixed split leaves pitcher credit partly about the catcher. Only a model split (catcher gets the pop-time-predicted part, pitcher the lead-predicted part, the remainder shared) removes it.

Misattributed runs per player-season (RMS) by catcher share:

| Catcher share c | 0 | 0.25 | 0.5 | 0.75 | 1 |
| --- | --- | --- | --- | --- | --- |
| RMS runs | 0.37 | 0.29 | 0.245 | 0.233 | 0.26 |

The curve is flat from 0.5 to 0.75, and 0.5 is within 0.012 runs of the best. Moving from c = 0.5 to c = 1 shifts an SD of 1.05 runs per catcher-season from pitchers to catchers.

**Passed balls and wild pitches**, 389 catcher-seasons with ≥1,500 pitches, 2018-25 excluding 2020. Retrosheet's PB+WP count matches Savant's n_pbwp at r = 0.996, so the events are the same. Savant splits them into:
- the catcher's part: actual minus expected, where expected comes from pitch location, velocity and movement;
- the pitchers' part: expected.

Each candidate rule charges the catcher PB + s·WP per 1,000 pitches:

| s | corr with catcher part | corr with pitch difficulty | slope on catcher part | slope on difficulty |
| --- | --- | --- | --- | --- |
| 0 (scorer: PB only) | 0.52 (0.41, 0.63) | 0.15 (0.06, 0.25) | 0.22 | 0.14 |
| 0.5 | 0.78 | 0.42 | 0.63 | 0.59 |
| 1 (all to catcher) | 0.78 (0.71, 0.82) | 0.46 (0.37, 0.54) | 1.04 | 1.04 |

No fixed rule gets the catcher slope to 1 with the difficulty slope at 0. The right charge is actual minus expected, which needs pitch-level data. The scorer's rule is the least contaminated, but it gives the catcher only about a quarter of his blocking value. Charging by Savant's split instead of by the scorer moves an SD of **1.9 runs per catcher-season** (catcher blocking SD goes from 0.85 runs under the scorer rule to 2.1 under the Savant split), taken from or given to that catcher's pitchers. Values: PB 0.275 runs, WP 0.259 runs. A season averages 4.2 PB and 24.7 WP per catcher.

### Seam 5: outfield arms (`arms.py`)

- **Sample.** 82,238 advancement opportunities fielded by outfielders, 2021-25; 915 outfielder-seasons with ≥25 opportunities and a measured arm.
- **Kills.** Runner thrown out by his throw (Retrosheet's out-initiator equals his position): 1.7% of opportunities, worth -0.94 runs to the offence.

Correlation of each rule's per-opportunity credit with each measure:

| Rule | with arm | with runner speed faced | with ball quality faced | season SD, runs | odd/even-day r |
| --- | --- | --- | --- | --- | --- |
| R1 kills only | 0.25 (0.19, 0.32) | -0.03 | -0.07 | 1.4 | 0.07 |
| R2 minus raw leftover (holds + kills) | 0.07 (-0.02, 0.16) | -0.11 | **-0.45** | 4.0 | 0.15 |
| R3 minus leftover after speed and ball | 0.23 (0.16, 0.30) | -0.03 | 0.02 | 3.2 | 0.06 |

Even seasons alone: R1 0.21, R2 -0.01, R3 0.15.

Dose-response by arm quintile (82.6 to 93.3 mph):
- kill rate 1.2% → 2.1%;
- adjusted leftover +0.011 → -0.010 runs per opportunity; top minus bottom -0.020 (-0.028, -0.012), about 1.8 runs over a regular's season.

On the offensive side, the arm explains only 0.4% of the advancement leftover (interval 0.0-1.0%), so leaving it in the runner's credit costs little.

R3's season SD of 3.2 runs is mostly noise: its within-season reliability is 0.06. Crediting holds is physically justified in direction, but most of what moves season to season is luck.

### What could not be validated (no public data)

- Pitchers' time to plate (only leads, as a proxy).
- Outfielders' throw accuracy and transfer.
- Runners' jumps and reads on balls in play (only steal leads).
- Batted-ball exit velocity and launch angle joined play by play for full seasons. Statcast pitch-level data were only partially downloaded for 2025, so the batted ball is described by Retrosheet's location codes, which are a stringer's record, not a measurement.
- Throw-by-throw data for forced errors.
- Expected PB/WP per pitcher (Savant publishes it per catcher only).

## Threats

- **The ball description is partly recorded, not measured.** Retrosheet location codes are entered by stringers. A runner who takes an extra base may get a ball coded "deeper". That inflates the batter's part and pushes the best runner share down.
- **The runner's part is measured only by speed.** Reads, jumps and coaching decisions are left out, so the runner's share is a lower bound. Savant's extra-bases figure tracks speed better than ours (0.66 vs 0.44), which suggests some runner value sits in what the location codes miss.
- **Most of each leftover is unexplained** (R² 0.03-0.10 on hits). The share rule decides who gets that luck, and no physical measure can.
- **Season-level measures applied to plays.** Sprint speed, pop time, leads and arm are season averages applied to every play. Within-season changes (injury, fatigue) are noise that weakens every correlation, equally for every rule.
- **Selection.** Fast runners attempt more; slow runners are held. Teams adapt, for example by playing the infield in for fast batters, so effects are conditional on choices that speed itself drives.
- **Leave-one-out fielder control.** It is shrunk and per season. Fielders who mostly face fast or slow batters would bias the control a little; the infielder runs-moved check shows exposure is nearly uniform.
- **Coding risk.**
  - Runner destinations come from comparing runner ids with post-play occupants. A pinch runner between plays is not an issue; within-play substitutions are rare.
  - '/TH' is under-coded in 2017-18 (those seasons are excluded for throwing errors).
  - One first-run bug (the missing-arm indicator leaking the infield) was found and fixed before any result was used.
- **Comparators.** Savant's run values (brv) are another model's allocation and were used only as a comparator, never as a target. No rWAR or fWAR is used anywhere.
- **Multiple comparisons.** About 60 effects were estimated. The headline effects are tens of standard errors from zero and replicate odd vs even. The marginal ones (throwing errors in odd seasons, the runner-on-first double-play slope in even seasons) should be read as weak.
- **Conservation.** Every rule compared moves credit within one side of a play, so team totals do not change. Each rule's player-level misattribution is the only test that separates them, as the owner requires. Arm-caused holds are the exception: they move value between offence and defence, so crediting them needs the same league-sum-zero bookkeeping as the schedule term.

## Next

- **Join Statcast pitch-level data (2021-2025, once downloaded) play by play:**
  - replace location codes with exit velocity, launch angle, spray and hang time, which removes the stringer-coding threat;
  - use fielder starting positions and throw data for arms and forced errors;
  - measure expected PB/WP per pitcher from pitch locations, which would allow the model split (catcher: actual minus expected; pitcher: expected) instead of any fixed rule.
- **Build the model splits as credit rules** (conserving within each side) and rerun the roster-change tests on them:
  - runner credit = speed-predicted part + 0.45 of the remainder;
  - forced errors = speed-predicted excess only;
  - steals = pop-time-predicted part to the catcher, lead-predicted part to the pitcher, the remainder half and half;
  - outfield arm = kills + adjusted holds.
- **Add the steal-attempt deterrence effect** (fewer attempts against strong catchers or slow-to-plate pitchers). This study saw only attempts made; battery-running finds attempts are mostly the pitcher's.
- **Ask whether pitchers' leads allowed reflect the pitcher alone,** or partly the catcher's reputation (catcher fixed effects on lead distance).
