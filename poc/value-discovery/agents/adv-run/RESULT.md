# Adversarial check of play-validate-run

## Summary

I rebuilt the key numbers with independent code. I wrote my own run-expectancy table (runs to the end of the half-inning), my own sprint-speed join, my own opportunity definitions and my own regressions. Every headline number replicated. The weak points are in what the numbers are allowed to mean, not in the arithmetic.

- **0.45 runner share of advancement.** Confirmed as a number (mine 0.50 on a 0.05 grid, 0.55 with coarser ball codes; theirs 0.45). It does not move with sprint-speed noise (year-to-year r of 0.94-0.95) or with the minimum-opportunity cutoff. But it is the answer to a variance-partition question, not a measured truth. See Threats.
- **Forced errors 2.5% vs 1.8%.** Confirmed. My raw rates are 1.82% (<26 ft/s), 2.15% (27-28) and 2.49% (>=29). Adding a fielder-by-season fixed effect changes nothing. My speed-caused value for the fastest regulars is +0.43 runs a season (theirs 0.44).
- **Catcher share 0.35 vs "half-and-half is defensible":** weakened. The two statements use different criteria. Their player-level criterion puts the best catcher share at about 0.75. Their advancement seam headlines the player-level criterion; the steal seam headlines the play-level one.
- **Blocking:** the figures replicate (slopes 0.22 and 0.14, 0.52 and 0.15). The "slope 1.04 for all-to-catcher" is an identity, not evidence. Savant's "actual minus expected" is a model, not an independent physical measurement.
- **Join rates** are 100% on every Savant board, and 91-99% on play-level joins.

## Verdict table

| Claim | Grade | Evidence (mine vs theirs) |
|---|---|---|
| S1c runner share 0.45 | confirmed as a number; weakened as a finding | Mine 0.50 (0.55 with coarse location codes; 0.55-0.60 pooled by career). Their 0.45 (0.40, 0.45). The result sits on a criterion that assumes the unexplained ~90% of each play's leftover is shared like the explained part. |
| S1a/S1b "s=1 and s=0 refuted" | weakened | Both lose to s=0.5 only on the systematic (speed + ball) part. Nothing says who caused the other 90% of the leftover. |
| S1d runner-presence credit is clean | could not check | I did not rebuild the presence table. |
| S2a fast batter-runners force errors (+0.17 pp per ft/s) | confirmed | Mine +0.164 pp (0.132, 0.197). Tier >=29 vs 27-28: +0.32 pp (0.15, 0.49); theirs +0.32 (0.10, 0.56). |
| S2e value about 0.4 runs a season | confirmed | Mine 0.43 for 177 fast regulars; a raw check gives 0.40. Run value of reaching on error vs an out is 0.74 (theirs 0.76). |
| S2b/S2d throwing-error effects | weakened | The odd-season >=29 interval is (-0.11, 0.32), and the steal effect is (0.08, 1.40) from about 60 comparisons. I did not rebuild these. Read as suggestive. |
| S4a steal split 50/50 "cannot be improved much" | weakened | Catcher share of battery 0.353 (theirs 0.354). Loss at c=0.35 is 14% worse than at c=0.5, and c=0.75 is best. |
| S4c scorer's PB rule gives a quarter of blocking value | confirmed, with caveats | Slopes 0.224/0.144 (theirs 0.22/0.14). Savant's model is the truth here, not a measurement. |
| S4b fixed steal splits are contaminated | could not check | Not rebuilt. |
| S5 arms | could not check | Not rebuilt. |

## Details

**Data checks (worry 5).**
- All four Savant boards I rebuilt (blocking, pop time, pitcher running game, arm) join to the Chadwick register at 100% by MLBAM id and season. Unmatched: 0.
- Sprint speed: 5,554 player-seasons, all matched.
- Play-level join rates:
  - sprint speed on grounders: 98.0%
  - speed on advancement opportunities: 98.5% for the runner, 98.7% for the batter
  - steals: speed 99.1%, pop time 97.4%, leads 92%
  - Final steal sample: 20,791, identical to theirs.
- Selection on having a sprint speed: runners with none are 1.5% of opportunities. Their mean leftover is -0.043 runs, against +0.001 for the rest. That is real (n = 2,106) but too small to move the share.
- Reached-on-error rate, batters without speed: 1.90%; with speed: 2.16%.

**Worry 1: how the criterion is defined, and whether the optimum depends on it.**
- Their "misattribution" is the root-mean-square gap, per player-season, between the credit a rule gives and a "true" amount. The "true" amount is the runner's own speed part (when he ran) plus his ball part (when he batted).
- That "true" amount is the same regression's partition. The optimum is therefore set by the relative size of the speed and ball components, not by an outside fact.
- The unexplained part (R² of 0.03-0.10 on hits) is invisible to the criterion. If reads and jumps live there, the true runner share is higher. They say this ("floor on the runner's true part"). Their s=1 and s=0 "refutations" do not follow from it.
- Robustness, my runs (1B with a runner on 1st or 2nd, 2B with a runner on 1st; 142,323 opportunities; coefficients fitted on odd seasons):

| Variant | Best share (grid 0.05) |
|---|---|
| observed speed, full location codes, >=60 opportunities | 0.50 |
| same, >=30 / >=100 / >=150 opportunities | 0.50 / 0.50 / 0.45 |
| career-mean speed as the proxy (less noisy) | 0.50 |
| coarse location codes (zone only, no modifiers) | 0.55 |
| career-pooled (344 players with >=300 opportunities) | 0.55-0.60 |

- Play-level share on even seasons: runner 0.16, batter speed 0.05, ball 0.79. This is the same split as theirs (runner 0.10 pooled).
- I expected the optimum to rise with the number of opportunities, because a speed effect adds up linearly and a ball effect does not. It did not within a season. It rises modestly when seasons are pooled.
- Sprint speed is very reliable (r = 0.94-0.95 from one year to the next; 0.76 across nine years). Measurement error in the proxy is therefore not what drives 0.45.
- The location code (zone, depth, hardness modifiers) is a stringer's judgment, made after seeing whether runners advanced. Coarsening it moves the share up (0.50 to 0.55). That points toward the stringer-coding threat they already list, but it does not remove it.
- What I could not do: replace the location code with Statcast exit velocity and launch angle for 2016-24 (no joined data).

**Worry 2: forced errors, re-derived from scratch.**
- Population: 471,054 ground balls with a batter sprint speed, 2016-25 excluding 2020. The data's hit type "G" contains no bunts (bunt share 0.0), so there is no bunt confound.
- Controls: location code, first fielder's position, base-out state, season, batter's side, plus a fielder-by-season fixed effect (alternating demeaning). I used this instead of their leave-one-out shrunk rate.

| Result (reached on error) | Mine | Theirs |
|---|---|---|
| Raw rate <26 ft/s | 1.82% | 1.8% |
| Raw rate 27-28 ft/s | 2.15% | not reported |
| Raw rate >=29 ft/s | 2.49% | 2.4-2.6% |
| Adjusted tier >=29 vs 27-28 | +0.32 pp (0.15, 0.49) | +0.32 (0.10, 0.56) odd seasons |
| Adjusted tier <26 vs 27-28 | -0.43 pp | -0.34/-0.52 |
| Slope per ft/s | +0.164 pp (0.132, 0.197) | +0.17 (0.14, 0.19) |
| Without the fielder fixed effect | +0.31 pp (0.15, 0.48); slope 0.165 | not shown |

- My intervals are cluster bootstraps over batter-seasons, 300 draws, odd and even seasons pooled. Theirs are 400 draws.
- Value: reached on error vs an out in the same season and base-out state is 0.74 runs. Fast regulars (>=29 ft/s, >=100 grounders): 177 player-seasons, 158 grounders each. The speed-caused part is +0.43 runs a season, SD 0.27 among regulars. A model-free check, (2.49% - 2.15%) x 158 x 0.76, gives 0.40. So "0.4 runs a season" stands.
- Caveat: the reached-on-error effect is conditional on the scorer's choice between a hit and an error. Infield hits move +1.0 pp per ft/s in the same direction. Official scoring probably gives fast runners the hit, not the error, so some of the 0.17 pp may be scoring, not fielding.

**Worry 3: catcher share 0.35 versus "50/50 is defensible".**
- Rebuilt from the same 20,791 attempts (pure steals of second; pop time, leads, runner speed; fitted on odd seasons, tested on even).
- My catcher share of the battery is 0.353 (theirs 0.354). My coefficients differ somewhat (pop time 0.50 vs 0.39 runs per second); I left out exchange time, arm and throwing hand.
- Player-level RMS, by catcher share c:

| c | 0 | 0.25 | 0.35 | 0.5 | 0.65 | 0.75 | 1 |
|---|---|---|---|---|---|---|---|
| mine, runs | 0.74 | 0.59 | 0.54 | 0.47 | 0.43 | **0.42** | 0.45 |

- My absolute RMS is about 1.7 times theirs, because my model is simpler. The shape, with its minimum at 0.75, matches theirs: 0.245 at 0.5 and 0.233 at 0.75.
- The inconsistency: for advancement they headline the player-level optimum (0.45) and set aside the play-level share (0.10). For steals they headline the play-level share (0.35) and describe the player-level curve as "flat". Applied the same way, the steal split would be about 0.75 to the catcher, and the 0.35 is the number the player-level criterion rejects.
- Under their own criterion, 0.5 is within 5% of the best (0.245 vs 0.233), so "defensible" survives. The "supported: 0.35" label does not.

**Worry 4: blocking and passed balls.**
- Source: Baseball Savant "catcher-blocking" leaderboard, one CSV per season. Their fetch script uses urllib with the BaseballTheater User-Agent, a 3.6 s sleep between requests and `timeout=120`. The log shows 70 requests, all "ok", none refused. Boards before 2018 (blocking) and 2020 (arm) came back near-empty (279-377 bytes) and were excluded by a size filter. I could not check robots.txt myself; the brief says it allows all.
- I rebuilt the sample: 389 catcher-seasons with >=1,500 pitches, 2018-25 excluding 2020. Retrosheet PB+WP matches Savant's n_pbwp at r = 0.996 (mean gap +1.0 event).
- Slopes under each rule (charge = PB + s x WP per 1,000 pitches), mine against theirs:

| s | slope on catcher part | slope on pitch difficulty | corr with catcher part | corr with difficulty |
|---|---|---|---|---|
| 0 (scorer) | 0.224 (0.22) | 0.144 (0.14) | 0.525 (0.52) | 0.153 (0.15) |
| 0.5 | 0.631 | 0.591 | 0.78 | 0.42 |
| 1 | 1.038 (1.04) | 1.037 (1.04) | 0.78 | 0.46 |

- **The s=1 slope of 1.04 is close to an identity.** Savant's catcher part (n - x) and difficulty part (x) sum to its own n by construction, and Retrosheet's count equals n up to about one event. The regression must return about 1 on each. It says nothing about the rule being "contaminated".
- **The 0.22 versus 0.14 comparison needs a benchmark.** PBs are 14.5% of all PB+WP events (4.18 of 28.8). If PBs were a random thinning of the events, both slopes would be 0.145. The slope on pitch difficulty is 0.144, exactly the benchmark. The slope on the catcher part is 1.55 times it. So the scorer's rule does tilt toward the catcher's part, and a "quarter of the value" is relative to Savant's model.
- Savant's catcher part is repeatable (year-to-year r about 0.50-0.55, five year pairs), so it is more than noise. Poisson noise alone would make (n - x) SD 5.3 events; the observed SD is 7.8 events, so reliability is about 0.54.
- The 1.9 runs "moved" is a realised-credit difference between two rules, SD 2.1 runs for (n - x) x 0.267. About 1.4 of that SD is Poisson noise; it moves real credit and real noise alike.
- Coverage: 65% of Retrosheet catcher-seasons with at least 375 event rows appear in the board after the 1,500-pitch filter (my crude count).

**Worry on multiple comparisons.** They count about 60 effects. The headline ones (reached-on-error tiers, infield hits, slope) replicate in odd and even seasons and I reproduced them. The marginal ones (throwing errors, runner-on-first double-play slope, the steal-error effect with interval 0.08 to 1.40) should not carry a verdict of "supported".

## Threats

- **Circular criterion (advancement).** The "true" credit and the credited amounts come from one fitted model. The best share is the variance ratio of the speed and ball parts. A different set of descriptors would give a different share. This is a modelling result, not a test against the world.
- **Unexplained leftover.** About 90% of each advancement play's leftover is unexplained. Both sides' reads, jumps and positioning are in it. The criterion cannot say who caused it.
- **Stringer-coded batted ball.** Location codes are recorded after the play. A runner's extra base can make a ball look deeper, which inflates the ball part and pushes the best runner share down. My coarse-code check moves the share up by 0.05, consistent with this but not proof.
- **Scoring choice.** Infield hits and reached-on-error are both the scorer's call. Speed effects on each are partly a scoring effect.
- **Savant's blocking part is a model.** Its expected passed balls and wild pitches depend on pitch location, speed and movement, but not on the pitcher's identity or on catcher positioning. Pitch-quality the model misses is charged to the catcher.
- **Pitcher leads.** The lead boards are the runners' leads against a pitcher. They may reflect the catcher's arm, or which runners test a pitcher. They enter the pitcher's part. The catcher share is sensitive to this.
- **Not rebuilt by me:** the runner-presence credit, outfield arms (seam 5), steal-error and double-play effects, the pitcher/catcher player-level cross-correlations (0.20, 0.13). Those verdicts stand or fall on their code, which I read but did not rerun.
- **Coding risk in my own code:** my RE24 table is built from all events in a state, not only plate appearances. It matches their ROE run value (0.74 vs 0.76), so I do not think it matters.
- **CPU:** two of my runs overlapped for a few minutes; memory peaked near 2.2 GB.
- No rWAR or fWAR values were used or written.

## Next

- Redo the advancement criterion on Statcast pitch-level data for 2021-25 (exit velocity, launch angle, spray angle). It would drop the stringer-coding threat and show whether 0.45 survives.
- Use one criterion across all seams. Report both play-level and player-level optima for steals, advancement and blocking, and say when they disagree.
- Add a test the circular criterion cannot pass by construction: does a runner's credit under a given share predict his team's runs on plays where he is not the focal runner? That is a player-level test in the owner's sense.
- For forced errors, add a model for the scorer's hit-versus-error call, or use plays with an error and a hit coded the same way across scorers.
- For blocking, use pitch-level expected passed balls per pitcher so that the pitcher's part is modelled by pitcher, not by the catcher's average.
