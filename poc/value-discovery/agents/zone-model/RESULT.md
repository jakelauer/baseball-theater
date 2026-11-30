# One conserving called-strike model: catcher framing, umpire, batter and pitcher

## Summary

We modelled every taken pitch an umpire called in 2024 and 2025: 366,873 and 368,845 pitches, all from Savant. Those were the only complete seasons when we ran; 2023 was still downloading. For each pitch we asked how much more or less likely it was to be called a strike than its location says it should be. We then split that difference among four people at once: the catcher, the plate umpire, the pitcher and the batter. "Expected" comes from a smooth strike-zone map: plate location scaled to the batter's own zone height, plus batter side and count. Every pitch is scored by a map fitted on other games. The four effects are fitted together and shrunk toward zero, so no strike is credited twice. On every pitch the four shares plus a "luck" remainder add up exactly to what happened. A count table prices the credit in runs: a 3-2 strike is worth 0.58 runs, a 0-0 strike 0.07.

- **Catcher framing is real, large and travels.** Regular catchers spread by **SD 6.5-6.7 runs a season**; Patrick Bailey's +22 in 2025 is the top. Odd/even-day reliability is r = 0.63-0.70 and year to year r = 0.63. **Catchers who changed teams kept their framing (r = 0.65, n = 12)** as well as those who stayed (0.64).
- **A catcher-only number has 3-11% of its variance from pitchers**, about 2% from umpires and 14-16% from luck. The data cannot pin the catcher/pitcher split well: penalty choices that fit equally well give 1-19%.
- **The umpire is real (r = 0.59-0.71) but cancels out.** His zone is worth SD 4.5-5.5 runs a season to defences. A team's net umpire exposure is SD 0.4-0.6 runs, and every player's is under 1 run. Treat him as context, like a park.
- **The batter effect is mostly a measurement artifact.** Statcast's zone height for each batter is off: his high-pitch and low-pitch effects correlate at -0.60 to -0.64. It is not umpires favouring famous hitters.

## Verdict table

| idea | status | one-line evidence |
| --- | --- | --- |
| P2 one conserving called-strike model | supported | four joint effects; shares + remainder = actual - expected on every pitch; each party sums to 0 over the league |
| P2 catcher framing is a real, repeatable skill | supported | odd/even r = 0.70 [0.58, 0.81] (2024), 0.63 [0.41, 0.79] (2025); 2024 to 2025 r = 0.63 [0.43, 0.77], n = 47 |
| P2 framing follows the player (movers) | supported (small n) | between seasons, team changers r = 0.65 [0.41, 0.86], n = 12; stayers 0.64 [0.38, 0.80], n = 35. Within-season stints (n = 5, 8) too short: uninformative |
| P2 catcher-only framing is contaminated by pitchers | supported, small and weakly identified | pitcher share of catcher-only variance 3% (2024), 11% (2025) at the best penalties; 1-19% across equally good penalties |
| P2 joint model is more teammate-invariant than a shrunk catcher-only model | inconclusive | pitcher-split r: joint 0.75 vs 0.70 (2024; paired diff +0.06 [-0.01, 0.13]), 0.64 vs 0.63 (2025; +0.01 [-0.05, 0.09]); mean gap 4.1 vs 5.2 and 4.4 vs 5.6 runs/8,000 takes |
| P2 / pitcher "reputation" effect | supported, small | SD 1.3-1.4 runs/season (1,000+ takes); odd/even r = 0.47-0.48; year to year r = 0.57 [0.41, 0.70] |
| P2 batter "reputation" effect | refuted as reputation | real (odd/even r = 0.54-0.65), but his high and low zone halves have opposite signs (r = -0.64, -0.60): zone-height mismeasurement |
| M4 / H14 / P15 umpire as context | real; negligible for teams and players | umpire SD 4.5-5.5 runs/season, odd/even r = 0.59-0.71, year to year 0.50; team net SD 0.39-0.57 runs; player SD under 0.85 runs |
| Savant framing leaderboard check | skipped | not in `$WARDATA/savant` (only OAA, sprint, xstats); not downloaded, per the brief |

## Details

### Data and join (`build.py`)
- **Pitches.** Savant pitch-level data, every complete season file (never `raw/`). We kept taken pitches an umpire judged: `called_strike` = 1, `ball` and `blocked_ball` = 0. Dropped: automatic balls and strikes (pitch-clock violations), pitchouts, hit-by-pitch, and rows missing location or catcher.
- **Plate umpire.** Retrosheet `gameinfo` `umphome`, joined on three things:
  - date;
  - home team, through a per-season team-code map learned from the data (OAK became ATH in 2025, so a pooled map failed at first; fixed);
  - order within the day, for doubleheaders (Savant `game_pk` order against Retrosheet game number).
- **Match rate.** All regular-season games matched: 2,429 in 2024, 2,430 in 2025. Mid-game umpire changes are not handled (rare).
- **Names.** Chadwick register (`key_mlbam`, `key_retro`).

### Step 1: the zone map, "expected" (`zm.py`)
- **Height scaling.** `zn = (plate_z - sz_bot) / (sz_top - sz_bot)`: 0 is the bottom of the batter's rulebook zone, 1 is the top.
- **Model.** A penalised logistic regression:
  - one smooth 2-D surface of (plate_x, zn) per batter side (15 x 15 cubic B-splines);
  - for each of the 11 counts other than 0-0, an intercept plus smooth 1-D bends in plate_x and zn (the zone shrinks at 0-2 and grows at 3-0).
  - A penalty on second differences keeps it smooth.
- **Cross-fitted.** 5 seeded folds by game. Each pitch is scored by a map fitted on the other games.
- **Penalty.** Chosen on held-out games (2025, fold 0). We tried 30, 3 and 0.3; 0.3 was best (deviance per pitch 0.3156, 0.3048, 0.3038). Out-of-fold deviance per pitch is 0.312 (2024) and 0.302 (2025). The average expected strike rate equals the actual one (31.7% and 31.3%).

### Step 2: the four effects, fitted jointly
- **Model.** On top of the map's log-odds, held fixed, we fit additive shrunk effects for:
  - the catcher (`fielder_2`);
  - the plate umpire;
  - the pitcher;
  - the batter.
- All four are fitted together by block-coordinate Newton steps: a ridge (crossed random-effects) logistic model, written in numpy.
- **Penalties (pre-declared holdout).** Fit on odd calendar days, score the deviance on even days, and the reverse:
  - Per season (`fit.py`): a common grid of 10 / 30 / 100 / 300 / 1000, then each party x1/3 and x3 from the best point.
  - 2024 chose 30 for all four. 2025 chose catcher 90, umpire 90, pitcher 30, batter 10.
  - One shared set for both seasons (`tune_effects.py`, 36-point grid, `out/tune_effects.csv`): best is **30 for all four** (log-odds SD 0.18). All results below use it.
- **The surface is flat (key caveat).** Held-out deviance barely changes between catcher penalty 30 and 90 (0.303463 vs 0.303470 per pitch), yet the split moves a lot:
  - catcher SD 6.7 / 6.5 runs at 30 vs 5.4 / 5.1 at 90;
  - the pitcher share of the catcher-only number goes from 3% / 11% to 9% / 18%.
  - The data identify framing well, but they do not tightly fix how much of a staff's shared tendency belongs to its catcher rather than its pitchers. Ranks barely move (catcher-only vs joint r ≥ 0.98).
- **Exact split on every pitch** (`split_credit`). The four effects together move the strike chance from p(map) to p(full). That change is split in proportion to each party's log-odds shift, using the secant slope, so the four shares add up to it exactly.
- **Zero-centred.** Each party is centred to zero per take over the league, so an average catcher is 0.
- **Luck.** The remainder is actual minus p(map) minus the four shares. It is luck, and it stays with the play, as today.

### Step 3: pricing in runs
- **Count price** (`run_values`): the mean Savant `delta_run_exp` of balls minus that of called strikes at the same count. One 12-number league table per season. 2025 values:

| count | 0 strikes | 1 strike | 2 strikes |
| --- | --- | --- | --- |
| 0 balls | 0.072 | 0.091 | 0.182 |
| 1 ball | 0.112 | 0.111 | 0.221 |
| 2 balls | 0.162 | 0.170 | 0.310 |
| 3 balls | 0.192 | 0.273 | 0.584 |

  2024 is within 0.01 of these everywhere.
- **Credit** (runs saved for the defence) = probability share x count price. Batter credit is shown as runs **gained by the batter** (sign flipped).

### Results
Spread in runs per season, and odd/even-day reliability of the **rate** (runs per take, so playing time cannot inflate r). Intervals are 95%, from a bootstrap over players (2,000 draws).

| party | season | players | SD runs/season | odd/even r [95%] | year to year r [95%] |
| --- | --- | --- | --- | --- | --- |
| catcher (4,000+ takes) | 2024 | 41 | 6.7 (7.9 per 8,000 takes) | 0.70 [0.58, 0.81], n = 62 | 0.63 [0.43, 0.77], n = 47 (2,000+ each year) |
| | 2025 | 43 | 6.5 (7.9 per 8,000) | 0.63 [0.41, 0.79], n = 58 | |
| plate umpire (2,000+) | 2024 | 83 | 5.5 | 0.71 [0.59, 0.79] | 0.50 [0.31, 0.65], n = 76 |
| | 2025 | 83 | 4.5 | 0.59 [0.42, 0.71] | |
| pitcher (1,000+) | 2024 | 104 | 1.4 | 0.48 [0.33, 0.61] | 0.57 [0.41, 0.70], n = 80 (800+) |
| | 2025 | 108 | 1.3 | 0.47 [0.32, 0.60] | |
| batter (1,000+) | 2024 | 131 | 1.4 | 0.54 [0.44, 0.62] | 0.59 [0.48, 0.69], n = 136 (800+) |
| | 2025 | 133 | 1.4 | 0.65 [0.56, 0.72] | |

How the joint catcher number compares with the raw catcher-only number:
- Odd/even reliability: 0.70 vs 0.67 (2024) and 0.63 vs 0.57 (2025). Paired differences are +0.04 [-0.06, 0.13] and +0.06 [-0.04, 0.20]: not separable.
- Year to year: equal (0.63 vs 0.63).

**What a "catcher only" number really holds.** Take the raw strikes above the map, priced, summed per catcher (2,000+ takes). Its variance splits as follows (covariance shares):

| source | 2024 | 2025 |
| --- | --- | --- |
| catcher | 0.79 | 0.72 |
| pitchers | 0.03 | 0.11 |
| umpires | 0.014 | 0.019 |
| batters | 0.009 | 0.007 |
| luck | 0.16 | 0.14 |

- The ranking barely moves: the correlation with the joint catcher number is 0.96-0.97. A shrunk catcher-only model gives SD 7.0 / 7.5 runs vs 6.7 / 6.5 for the joint model (slope 0.95 / 0.85).
- Where it matters is personal pairings. Alejandro Kirk (2025) shows +20.8 raw. Of that, +12.5 is his, +5.0 is his pitchers', and the rest is umpires and luck.

**Teammate invariance** (the Owner correction's player-level test). We split pitchers into two random halves (seed 7) and refitted each catcher's effect separately on each half. A correct split should not care which pitchers he caught.

| | 2024 (n = 55) | 2025 (n = 54) |
| --- | --- | --- |
| joint, r | 0.75 [0.62, 0.85] | 0.64 [0.42, 0.79] |
| shrunk catcher-only, r | 0.70 | 0.63 |
| raw, r | 0.63 | 0.49 |
| joint minus shrunk catcher-only, paired | +0.06 [-0.01, 0.13] | +0.01 [-0.05, 0.09] |
| mean gap between halves, joint (runs per 8,000 takes) | 4.1 | 4.4 |
| mean gap, shrunk catcher-only | 5.2 | 5.6 |
| mean gap, raw | 8.1 | 8.2 |

- The joint catcher number moves less when the staff changes, and its ranking may be slightly more stable. The paired interval includes zero, so that last part is inconclusive.
- The pitcher contamination is mostly a level shift for a whole staff, not a rank scrambler.

**Follows the player.** Catchers whose main team (most takes) changed from 2024 to 2025 kept their framing rate: r = 0.65 [0.41, 0.86], n = 12. Stayers: 0.64 [0.38, 0.80], n = 35.
- Framing goes with the catcher, not the staff. A staff effect would make movers' r fall below stayers'; it doesn't.
- Stability assumption (owner objection): this test carries a rate across seasons. It assumes the catcher framed the same in both, so it rewards stable skills. Here it is used only to ask whether the effect belongs to the catcher or to his staff.
- Within-season stints (2024: 5 catchers, 2025: 8, stints of 300+ takes) are too short and say nothing: 2025 joint r = -0.31 [-0.82, 0.30].

**Batter effect check** (`batter_check.py`). We split the batter term into pitches in the upper and lower half of his zone.
- The two halves correlate at **-0.64 (2024) and -0.60 (2025)** (216 and 220 batters). A batter who gets extra strikes up gets extra balls down.
- That is the signature of Statcast's `sz_top`/`sz_bot` (an estimate from his stance) not matching where umpires actually draw his zone. It is not umpires favouring a famous hitter. The effect also correlates -0.55 / -0.43 with his measured zone height.
- Catcher, umpire and pitcher effects are unchanged when the batter term is split (r ≥ 0.998).

**Umpire schedule.** The SD of the umpire part inside each player's season:
- catcher: 0.82 / 0.72 runs (max 1.6);
- pitcher: 0.27 / 0.30 (max 0.9);
- batter: 0.15 / 0.13 (max 0.4);
- team net (umpire help when fielding minus help given to its opponents): 0.57 / 0.39, range -1.7 to +1.0.

**All are under 1 run a season.** An umpire calls both teams' pitches, so his zone cancels within a game.

**Team level.** Catcher framing per team has SD 8.7 / 8.6 runs; 2025 runs from San Francisco +23.8 down to Washington -16.3. It moves credit inside the team, from pitchers to catcher, so it does not change team totals. Per the Owner correction, an unchanged team total is no evidence that it does not matter. Who gets the credit is the point.

### Leaderboards, 2025 (our stat, runs per season; `out/lb_*_2025.csv`)
**Catchers** (2,000+ takes), joint framing runs.
- Top: Patrick Bailey +22.3, Alejandro Kirk +12.5, Austin Hedges +10.6, Austin Wells +9.8, Cal Raleigh +8.4, Dillon Dingler +4.8, Gabriel Moreno +4.2, Luis Torrens +4.0, Carlos Narváez +3.8, Kyle Higashioka +3.7.
- Bottom: Edgar Quero -11.7, Will Smith -10.9, Riley Adams -9.6, Salvador Pérez -8.0, Logan O'Hoppe -7.5, Keibert Ruiz -7.4, J. T. Realmuto -7.0, Tyler Stephenson -6.1, Danny Jansen -5.1, Shea Langeliers -4.8.
- The CSV also has each catcher's raw number and its pitcher and umpire parts.
- Bailey on top fits the public view of him as the best framer [memory]. No published framing numbers were used.

**Umpires** (extra strikes, in runs for the defence; context, not skill credit).
- Top: Vic Carapazza +11.1, Gabe Morales +9.7, Mike Muchlinski +8.4.
- Bottom: Lance Barksdale -11.0, Nic Lentz -9.0, Alfonso Márquez -8.9.

**Pitchers** (extra strikes beyond location, catcher, umpire and batter).
- Top: Logan Webb +4.1, Zac Gallen +3.3, Freddy Peralta +3.2.
- Bottom: Shane Smith -2.7, Framber Valdez -2.4, Gavin Williams -2.4.
- Pitch shape is not in the map, so this mixes "the umpire trusts him" with "his pitch types get called differently". We cannot tell which.

**Batters** (runs gained from calls; mostly zone mismeasurement, see above).
- Top: Mike Trout +6.4, James Wood +3.9.
- Bottom: Christian Yelich -4.1, Chase Meidroth -2.4.

### The conserving credit rule
Today a called strike is booked to the pitcher (+) and the batter (-): zero sum. Under this model, each taken pitch, priced by its count, is re-booked as follows:
1. **Catcher share moves from the pitcher to the catcher**, defence to defence. The team's total is unchanged.
2. **Umpire share is context, removed from both sides** like a park: the pitcher loses it and the batter gets it back. It nets to under 1 run for every team and player, so a WAR may skip it. The site can still show it.
3. **Pitcher share stays with the pitcher.**
4. **Batter share stays with the batter**, because it is how his zone was actually called. On the pitcher's side it is an opponent adjustment: a pitcher should not gain from facing a batter whose zone is mismeasured. Since it is mostly measurement, treating it as context (like rule 2) is a fair alternative.
5. **Luck stays exactly where it is today.**

Every share is centred to zero over the league, so nothing is created. On each pitch, the shares plus the remainder equal actual minus expected.

### What the site could show
- **Catcher framing card** with the honest split, e.g. Kirk: "+20.8 runs of extra strikes: +12.5 his, +5.0 his pitchers', the rest umpires and luck".
- **Umpire zone card**: runs of extra strikes he gives both teams (reliability 0.6-0.7), labelled as context.
- **"Who earned this strike"** on each play: catcher / pitcher / umpire / batter / luck, adding to 100%.

### Variants tried (multiple comparisons)
- Surface penalty: 3 values.
- Effect penalties:
  - first 2025 pass: 12 (common 100-3000, then x1/3 and x3);
  - final per-season passes: 13 each (grid extended down to 10, because the first pass hit its edge);
  - shared 2-season grid: 36.
- Batter-term variants: 1 (split up / down).
- Baselines: raw catcher-only and shrunk catcher-only.
- Tests: reliability, invariance and mover tests ran with the per-season penalties and with the shared ones. Catcher r values moved by under 0.07 between those runs; catcher SDs moved by up to 1.4 runs (that is the sensitivity above).
- Nothing else was tuned.

## Threats
- **Weak identification of the catcher/pitcher split.** Penalties that fit equally well give catcher SDs of 5.1-6.9 runs and pitcher shares of 1-19%. When a pitcher throws almost only to one catcher, shrinkage decides who gets the credit, not the data.
- **Penalties picked on the same halves used for reliability.** Penalties came from odd-to-even deviance, and reliability is odd vs even. The risk is mild: it picks one number per party, not per player.
- **Pitch type and movement are not in the map.** They land in the pitcher effect, and partly in the catcher's when a staff has unusual stuff.
- **Catcher setup.** Where a catcher sets his glove before the pitch counts as framing. Arguably that is fine.
- **Zone height is mismeasured per batter** (shown above). The catcher numbers are robust to it, but the batter bucket is not a skill.
- **The count price is a league average over base-out states.** It is fine for a neutral WAR but not leverage-aware.
- **Join risks.** Doubleheader order and mid-game umpire changes. The Tokyo and Seoul series games are included.
- **Only two seasons.** The 1998-2014 fit / 2015-2025 test rule could not apply; the holdout rule is declared above.
- **Small mover sample** (n = 12).
- **The bootstrap is over players** and ignores that the halves share pitchers and umpires.

## Next
- Rerun on 2021-2023 as they arrive (the code takes any complete season: `build.py`, then `fit.py <season> 30,30,30,30`, then `yoy.py`). That gives more movers and multi-year year-to-year checks.
- Add pitch type and movement to the expected-strike map, to separate "stuff the umpire likes" from pitcher reputation. It may also tighten the catcher/pitcher split.
- A pitcher-mover test (pitchers who change catchers), which pins the split from the other side.
- Base-out-aware pricing (RE24 per state) as a variant.
- Plug the catcher share into the WAR ledger: take it out of pitchers' runs-allowed credit, add it to catchers, per stint.
