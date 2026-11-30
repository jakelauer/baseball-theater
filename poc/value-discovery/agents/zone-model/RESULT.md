# One conserving called-strike model: catcher framing, umpire, batter and pitcher

## Summary

We built one model of every taken pitch an umpire judged in __SEASONS__ (2025: 368,845 pitches; __N2024__), and split each called strike or ball above or below "expected" among four people at once: the catcher, the plate umpire, the pitcher and the batter. Expected comes from a smooth strike-zone map (location scaled to the batter's own zone height, batter side, count), and every pitch is scored by a map fitted on other games. The four effects are fitted together, shrunk toward zero, so no strike is credited twice; on every pitch the four shares plus an unexplained "luck" remainder add up exactly to what happened. Credit is priced in runs with a count-by-count table (a 3-2 strike is worth 0.58 runs, a 0-0 strike 0.07).

Headlines (2025):
- **Catcher framing is real and large.** Among 43 regular catchers (4,000+ takes) the spread is **SD 5.1 runs per season** (range -9 to +18; Patrick Bailey top). Odd/even-day reliability r = 0.64 [0.42, 0.79]; __YOY__.
- **A "catcher only" framing number overstates the spread by about 20-40%.** Of the variance in the raw catcher-only number, 57% is the catcher, **17% is his pitchers**, 1.5% umpires, 1% batters, 23% luck. A shrunk catcher-only model is 21% too wide (slope 0.79).
- **The umpire is real (r = 0.58) but washes out**: an umpire's zone is worth SD 3.5 runs a season to the defences he works for, yet a team's net umpire exposure is SD 0.3 runs and every player's under 0.6 runs. Treat as context, like a park: negligible.
- **The batter effect is mostly a measurement artifact** of Statcast's per-batter zone height (high- and low-pitch effects correlate -0.60), not "reputation". It does not disturb the catcher numbers (r = 0.999 either way).
- Movers inside 2025 (n = 8) say nothing; __MOVERS__.

## Verdict table

| idea | status | one-line evidence |
| --- | --- | --- |
| P2 one conserving called-strike model | supported | four effects fitted jointly; shares + remainder add up exactly per pitch; league sums 0.0 by construction |
| P2 catcher framing is a real, repeatable skill | supported | odd/even r = 0.64 [0.42, 0.79], n = 58; pitcher-split invariance r = 0.66 [0.44, 0.80]; __YOYV__ |
| P2 catcher-only framing is contaminated by pitchers | supported | 17% of its variance is pitcher effect; joint SD 5.1 vs catcher-only ridge 6.4 vs raw 8.7 runs |
| P2 joint model is more invariant to teammates than a shrunk catcher-only model | inconclusive | rank r equal (0.660 vs 0.662, paired diff 0.00 [-0.08, 0.08]); mean gap smaller (3.0 vs 3.9 runs/8000) but shrinkage differs |
| P2 framing travels with the player (movers) | __MOVV__ | within-2025 stints n = 8, r = -0.27 [-0.80, 0.31]: too few, too short; __MOVE__ |
| P2 pitcher "reputation" effect | supported, small | SD 1.4 runs/season (108 pitchers, 1,000+ takes); odd/even r = 0.52 [0.37, 0.65] |
| P2 batter "reputation" effect | refuted as reputation | real (r = 0.64) but high/low halves of the zone have opposite signs (r = -0.60): zone-height mismeasurement |
| M4 / H14 / P15 umpire as context | supported (real), negligible for players and teams | umpire SD 3.5 runs/season, r = 0.58; team net SD 0.30 runs; catcher 0.56, pitcher 0.23, batter 0.10 runs |
| Savant framing leaderboard check | skipped | no framing leaderboard in `$WARDATA/savant` (only OAA, sprint, xstats); not downloaded per brief |

## Details

### Data and join
- Savant pitch-level, every complete season file (`build.py`; never `raw/`). Taken pitches with a human call: `called_strike` (1), `ball` and `blocked_ball` (0). Dropped: automatic balls/strikes (pitch-clock violations), pitchouts, hit-by-pitch, rows missing location or catcher.
- Plate umpire: Retrosheet `gameinfo` `umphome`, joined by date + home team (team-code map learned from the data, all 30 matched) + order within the day (doubleheaders by `game_pk` order vs Retrosheet game number). All 2,430 regular-season 2025 games matched. Mid-game umpire changes are not handled (rare).
- Names: Chadwick register (`key_mlbam`, `key_retro`).

### Step 1: the zone map ("expected")
- `zn = (plate_z - sz_bot) / (sz_top - sz_bot)`: 0 is the bottom of the batter's rulebook zone, 1 the top.
- Penalised logistic regression (`zm.py`): one smooth 2-D surface of (plate_x, zn) per batter side (15 x 15 cubic B-splines), plus, for each of the 11 non-0-0 counts, an intercept and smooth 1-D bends in plate_x and zn (the zone shrinks at 0-2 and grows at 3-0). Smoothness penalty on second differences.
- **Cross-fitted**: 5 seeded folds by game; each pitch's expected value comes from a map fitted on the other 80% of games.
- Penalty chosen on held-out games (fold 0): tried 30, 3, 0.3; 0.3 best (held-out deviance per pitch 0.3156, 0.3048, 0.3038). Out-of-fold deviance 0.3016 per pitch; mean expected strike rate equals the actual 31.33%.

### Step 2: the four effects, jointly
- On top of the map's logit (fixed), additive shrunk effects for catcher (`fielder_2`), plate umpire, pitcher, batter, fitted together by block-coordinate Newton steps (a ridge / crossed random-effects logistic model, written in numpy).
- Penalties chosen by a **pre-declared holdout**: fit on odd calendar days, score deviance on even days, and the reverse. Grid: common penalty 10/30/100/300/1000, then each party's penalty x1/3 and x3 from the best. Chosen: catcher 90, umpire 90, pitcher 30, batter 10 (implied SD on the log-odds scale 0.10, 0.10, 0.18, 0.32). Held-out deviance per pitch: map only 0.30157, with effects 0.29840. The batter penalty sits at the grid edge; the held-out gain from lowering it further is tiny (0.29842 at 30 vs 0.29840 at 10).
- **Exact per-pitch split** (`split_credit`): the change in strike probability from all four effects, p(full) - p(map), is split in proportion to each party's log-odds shift (secant slope), so the four shares add to it exactly. Each party is then centred to zero per take over the league (an average catcher is 0). The remainder, actual - p(map) - (four shares), is luck: it stays with the play, as today.

### Step 3: runs
- Count price (`run_values`): mean Savant `delta_run_exp` of balls minus that of called strikes at the same count (one 12-number league table from the season). 0-0 0.072, 0-1 0.091, 0-2 0.182, 1-0 0.112, 1-1 0.111, 1-2 0.221, 2-0 0.162, 2-1 0.170, 2-2 0.310, 3-0 0.192, 3-1 0.273, 3-2 0.584.
- Credit (runs saved for the defence) = probability share x count price. Batter credit is shown as runs **gained by the batter** (sign flipped).

### Results (2025)
Spread, runs per season:

| party | players | SD runs/season | odd/even r (rate per take) [95%] |
| --- | --- | --- | --- |
| catcher (4,000+ takes) | 43 | 5.1 (6.1 per 8,000 takes) | 0.64 [0.42, 0.79] (n = 58 with 1,000+ per half) |
| plate umpire (2,000+) | 83 | 3.5 | 0.58 [0.43, 0.70] (n = 82) |
| pitcher (1,000+) | 108 | 1.4 | 0.52 [0.37, 0.65] (n = 112, 400+ per half) |
| batter (1,000+) | 133 | 1.8 | 0.64 [0.56, 0.72] (n = 189) |

Joint vs raw catcher-only reliability: 0.64 vs 0.57 (paired difference 0.07 [-0.06, 0.23]): not distinguishable. Intervals bootstrap over players (2,000 draws).

**What a "catcher only" number really holds** (raw strikes above the map, priced, summed per catcher; 2,000+ takes): its variance splits catcher 0.57, pitcher 0.17, umpire 0.015, batter 0.012, luck 0.23 (covariance shares). Correlation with the joint catcher number 0.97, so the ranking barely moves; the **size** does: a catcher-only shrunk model has SD 6.4 runs vs 5.1 joint (slope 0.79). Personal-catcher pairings (an ace and his catcher) are where it matters: e.g. Alejandro Kirk's raw +20.8 includes +6.5 from his pitchers; joint +9.5.

**Teammate invariance** (the Owner correction's player-level test): pitchers were split into two random halves (seed 7); each catcher's effect was refitted separately on pitches from each half (54 catchers with 1,000+ takes in each). A correctly split credit should not care which pitchers he caught. Joint r = 0.66 [0.44, 0.80]; catcher-only shrunk r = 0.66 [0.44, 0.79]; raw r = 0.49 [0.21, 0.71]. Mean absolute gap between the two halves, runs per 8,000 takes: joint 3.0, catcher-only shrunk 3.9, raw 8.2. So the joint model's catcher number moves less with the pitching staff, but its rank-order invariance is no better than a shrunk catcher-only model; part of the smaller gap is its slightly heavier effective shrinkage. Honest reading: the pitcher contamination is a level effect (whole staffs), not a rank scrambler.

**Movers** (within 2025, catcher-team stints of 300+ takes): 8 catchers; joint r = -0.27 [-0.80, 0.31], raw r = -0.72. Stints of 700-4,600 takes are too short (per-8,000 SD of noise is several runs). Uninformative. __MOVERSYOY__

**Batter effect check** (`batter_check.py`): splitting the batter term into pitches in the upper and lower half of his zone gives effects that correlate **-0.60** (220 batters): a batter who gets extra strikes up gets extra balls down. That is the signature of Statcast's `sz_top`/`sz_bot` (an estimate of his stance) not matching where umpires actually draw his zone, not of umpires favouring a famous hitter. Its correlation with zone height is -0.42. The catcher, umpire and pitcher effects are unchanged when the batter term is split (r = 0.999, 0.999, 0.996). So the "batter" bucket is best read as "this batter's real zone vs the measured one" and credited to nobody's skill (see the credit rule).

**Umpire schedule**: the umpire part inside each player's season, SD: catcher 0.56 runs (max 1.3), pitcher 0.23 (max 0.7), batter 0.10 (max 0.3); team net (umpire help when fielding minus help to opponents) SD 0.30 runs, range -0.5 to +0.6. **All well under 1 run a season.** An umpire calls both teams' pitches, so his zone cancels within a game.

**Team level**: catcher framing per team SD 6.5 runs (San Francisco +18.7, Washington -12.2). It moves inside the team (pitchers to catcher); it does not change team totals, and per the Owner correction that is not evidence it does not matter.

### Year to year
__YOYSECTION__

### Leaderboards, 2025 (our stat; runs per season)
Catchers (2,000+ takes; framing runs, joint): top Patrick Bailey +18.2, Alejandro Kirk +9.5, Austin Hedges +7.7, Cal Raleigh +7.3, Austin Wells +7.2, Dillon Dingler +3.7, Gabriel Moreno +3.5, Luis Torrens +3.1, Carlos Narváez +3.0, Pedro Pagés +2.8. Bottom: Edgar Quero -9.0, Will Smith -8.7, Riley Adams -7.1, Salvador Pérez -6.5, Logan O'Hoppe -6.0, J. T. Realmuto -5.7, Keibert Ruiz -5.5, Tyler Stephenson -4.6, Danny Jansen -4.4, Shea Langeliers -3.8. (Full table with the raw number and the pitcher and umpire parts: `out/lb_catcher_2025.csv`.) Bailey on top agrees with the public view of him as the best framer [memory]; no published numbers were used.

Umpires (runs of extra strikes for the defence; context, not skill credit): top Vic Carapazza +9.2, Gabe Morales +7.8, Mike Muchlinski +6.7; bottom Lance Barksdale -8.9, Nic Lentz -7.1, Alfonso Márquez -7.1 (`out/lb_umpire_2025.csv`).

Pitchers (extra strikes beyond location and catcher): top Logan Webb +4.9, Freddy Peralta +3.2, Zac Gallen +3.2; bottom Shane Smith -2.9, Jake Irvin -2.6, Yusei Kikuchi -2.6 (`out/lb_pitcher_2025.csv`). Command pitchers who live on the edges sit on top, which fits a "the umpire believes him" or a pitch-shape effect; we cannot tell which.

Batters (runs gained from calls; mostly zone-measurement artifact, see above): top Mike Trout +7.8, James Wood +4.8; bottom Christian Yelich -5.2 (`out/lb_batter_2025.csv`).

### The conserving credit rule
Today a called strike is booked to the pitcher (+) and the batter (-), zero sum. Under this model, on each taken pitch, priced by the count:
1. **Catcher share: moves from the pitcher to the catcher** (defence to defence). Team defence total unchanged.
2. **Umpire share: context, removed from both sides** like a park: the pitcher loses it and the batter gets it back. It nets to about zero for every team and player (under 1 run), so in practice it can be skipped; the site can still show it.
3. **Pitcher share: stays with the pitcher.**
4. **Batter share: the batter keeps his debit or credit (it is how his zone was actually called), and the pitcher's side is treated as an opponent adjustment** (the pitcher should not gain from facing a batter whose zone is mis-measured). Because it is mostly measurement, a reasonable alternative is to treat it as context too.
5. **Luck remainder: stays exactly where it is today.**
Every share is centred to zero over the league, so nothing is created; per pitch, shares + remainder = actual - expected.

### What the site could show
- A catcher "framing runs" card with the honest split: "+20.8 strikes-above-average runs, of which +9.5 his, +6.5 his pitchers', the rest umpires and luck".
- An umpire zone card (runs of extra strikes he gives both teams; reliability 0.58), labelled as context.
- A per-pitch "who earned this strike" breakdown on the play page (catcher / pitcher / umpire / batter / luck), adding to 100%.

### Variants tried (multiple comparisons)
Surface penalty: 3. Effect penalties: 9 in a first pass (common 100-3000, then x1/3, x3), 13 in the final pass (grid extended to 10 because the first hit its edge). One batter-term variant (split up/down). Baselines: raw catcher-only and shrunk catcher-only. The reliability, invariance and mover tests were run for the first-pass and the final penalties; results moved by under 0.02 in r. Nothing else was tuned on the even-day half except penalties.

## Threats
- **Shrinkage chosen on the same halves used for reliability**: penalties were picked by odd->even deviance and reliability is odd vs even. Mild; it picks one number per party, not players.
- **Pitcher vs catcher confounding with personal catchers**: when a pitcher throws only to one catcher, the model cannot separate them and the shrinkage decides (the smaller-penalty party, pitcher, takes more). Our split is a shrinkage-weighted guess for those pairs.
- **Pitch type and movement** are not in the zone map, so they land in the pitcher effect (and partly catcher, if a catcher handles a staff with unusual stuff). Adding pitch type to the map would shrink the pitcher effect; not tried.
- **Catcher setup / target**: what the catcher does before the pitch (where he sets up) is credited as framing; arguably fine.
- **Zone height** from `sz_top`/`sz_bot` is mismeasured per batter (shown); the map is robust to it for catchers but the batter bucket is not a skill.
- **Count price** is a league average across base-out states; a strike with the bases loaded is worth more. Fine for neutral WAR; not leverage-aware.
- **Join risk**: doubleheader order and mid-game umpire changes; Tokyo-series games included.
- **One or two seasons only**; no 1998-2014 fit/test split possible; holdout rule declared above.
- **Bootstrap over players** ignores that halves share pitchers and umpires.

## Next
- Add pitch type and movement to the expected-strike map (separates "stuff the umpire likes" from pitcher reputation).
- More seasons (2021-2023 as they arrive): year-to-year and between-season movers, which are the real follow-the-player test for framing.
- Base-out-aware pricing (RE24 per state) as a variant.
- Plug the catcher share into the WAR ledger: subtract it from pitchers' runs-allowed credit, add to catchers, and show the per-stint effect.
