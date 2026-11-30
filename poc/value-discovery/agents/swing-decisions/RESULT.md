# Pitch-level value: swing/take decisions, contact physics, and the pitch ledger with real locations

Agent `swing-decisions`. Ideas P1, P3, P4, P11, P18 (brain-pitch) and I20 (brain-beyond). Data: Savant pitch-level 2025 (712,528 regular-season pitches), plus 2024 (711,899 pitches; it finished downloading during this run) for year-to-year checks and a repeat of the 2025 tests. Code: `build.py` (ledger and split), `analyze.py` (reliability, predictive, movers, catcher invariance, count slices), `owners.py` (who owns each slice), `physics.py` (P11), `command.py` (P4), `yoy.py` (year to year). Tables: `results/`.

## Summary (max 250 words; the lead reads this first)

Every pitch now has an exact run price, split five ways that add back to it exactly: **location** (the league's expected value of a pitch there, in that count, before the batter acts), **swing decision**, **contact**, **the call** on a taken pitch, and **ball in play** (fielders, luck). A plate appearance's pitches sum exactly to its linear-weight value.

The swing decision ("runs from the eye") is the most repeatable batting skill we measured: odd/even-date r = 0.75 (full-season reliability 0.85), against 0.27 for total batting value. From 2024 to 2025 it is r = 0.82, against 0.49 for total batting value. But it is not only the batter's. Pitchers reliably induce bad decisions (r = 0.50), and pitches thrown to a hitter differ reliably by hitter (pitched around, r = 0.36). A batter + pitcher (+ catcher) ownership model hands each piece to one player, conserving exactly. Catchers own framing (it follows the catcher within the same pitcher, r = 0.36), but have no measurable effect on location (r = 0.02).

Independent physical checks: a batter's contact runs track his tracked bat speed (r = 0.32); a pitcher's contact suppression tracks his pitch physics (r = 0.43). P11: bat speed explains 64% of hitter-to-hitter differences in exit velocity, squared-up contact 36%, pitch speed about 0%. Hard throwers' "borrowed energy" is real but small (1.9 runs per season, SD).

Refuted: eye runs do not forecast the rest of a season better than the total does (R² 0.07 either way).

## Verdict table

| id | status | one-line evidence |
| --- | --- | --- |
| P1 pitch ledger | supported (as accounting) | exact: per-pitch parts sum to the pitch (max error 3e-16), PA sums to LW(event) - V(0-0) exactly; agrees with Savant `delta_run_exp` at r = 0.95 per pitch, 0.95 per batter-season |
| P3 swing/take decision runs (batter "eye") | supported | split-half r 0.75 [0.69, 0.79], n = 328 batters; follows movers to new teams (r 0.54 [0.32, 0.73], n = 32) ; 2024→2025 r 0.82 [0.77, 0.87], n = 225; 2024 split-half 0.73 |
| P3 pitcher side: deception (bad decisions induced) | supported (new) | pitcher effect on hitters' decisions, fold-fitted r 0.50 [0.41, 0.58], n = 293 ; 2024 fold-fitted 0.39 [0.30, 0.48]; 2024→2025 r 0.64 [0.53, 0.73], n = 155 |
| P3 pitcher side: location runs | supported | pitcher location value r 0.53 [0.45, 0.61]; no catcher effect within pitcher (r 0.02 [-0.22, 0.29], n = 70 catchers) |
| batter "pitched around" (location faced) | supported, small | batter effect on location faced r 0.36 [0.25, 0.47]; SD 2.7 runs per regular |
| framing inside the call slice | supported | catcher within-pitcher call effect r 0.36 [0.16, 0.53]; ownership-model catcher r 0.55 [0.31, 0.71] (n = 85) |
| batter share of calls | inconclusive | reliable (r 0.40) and not a batter-hand artifact after the fix, but could be umpire reputation or zone-height modelling |
| contact / "runs from the bat" | supported | batter contact effect r 0.38; tracks bat speed (r 0.32 [0.20, 0.43]), an independent measurement |
| pitcher contact suppression | supported | r 0.38; tracks the pitch-physics stuff value (r 0.43 [0.35, 0.51]) |
| pitch-physics "stuff" model (variant S) | inconclusive | r 0.88, but that is mechanical (a function of velocity and movement); per-pitch size is small (SD 0.007 runs) |
| P11 contact physics | supported (descriptive) | between-batter EV variance: bat speed 0.64, squared-up 0.36, pitch speed 0.00; envelope ratio pitch/bat 0.19, same as Savant's 0.23/1.23 |
| P11 "borrowed energy" credit to pitcher | supported but small | split-half r 0.86; SD 1.9 runs/season per pitcher; outweighed by hard throwers' suppression (corr -0.46) |
| P4 command (miss distance) | supported, with a caveat | split-half r 0.81; adds to next-half walk rate beyond walk rate (added r 0.19 > the 0.05 bar); partly arsenal shape |
| P18 first-pitch decisions | supported but weak | first-pitch eye split-half r 0.26 [0.15, 0.36]; total first-pitch value r 0.10 |
| I20 count ledger slices | mixed | eye slices are reliable in every count (r 0.26-0.52); value slices are not (r 0.07-0.19) |
| eye/bat as a predictor of the rest of value | refuted | eye + bat predict other-half total no better than the total does (R² 0.069 vs 0.071) |

Variants tried, counted: ledger 2 (RE24, linear weights); location model about 12 configurations (shrinkage order, k = 30/10/3, kernel base, calibration, batter-hand keys), chosen only by calibration bias on the fitting fold, never by reliability on the test fold; ball-in-play model 2 (one leaked count, fixed); stuff 1; ownership model 2 (with and without a catcher term in location); physics 1; command 1. About 21 in all.

## Details

### 1. The pitch ledger (P1)

**States.** Two versions, both from 2025 itself (the league average of the same season, the way linear weights are built each season).

- *RE24 ledger* (`v_re`): state = bases, outs and count. `V(state)` = average runs to the end of the inning from every pitch in that state (complete half-innings only; a walk-off half-inning is left out). A pitch's value = runs scored on it + V(next pitch's state) - V(this state); 0 after the inning's last pitch. It telescopes exactly over a half-inning.
- *Context-neutral linear-weight ledger* (`v`, the one used everywhere else): state = count only. `LW(event)` = average RE24 of PAs ending in that event (e.g. single 0.47, walk 0.34, HR 1.38, strikeout -0.27). `V(b,s)` = average LW of every PA that reached that count (0-0 -0.003, 3-0 +0.21, 0-2 -0.10). A pitch's value = V(count after) - V(count before), or on the PA's last pitch LW(event) - V(count before). Over a PA it sums to **LW(event) - V(0-0), exactly** (the constant 0.0029 runs per PA has zero spread). This is the WAR-relevant version: base-out context, running and park are not in it.
- Not in either player ledger: 319 truncated PAs (inning ended on the bases), and in the LW ledger, runner events between pitches (they belong to the running/battery ledgers of other agents).

**Agreement with Savant's `delta_run_exp` (check only).** Per pitch r = 0.95 (LW ledger) and 0.84 (RE24 ledger); per batter-season sum r = 0.95 and 0.92 (n = 222 batters with 1,500+ pitches). Non-terminal pitches agree at 0.97. The disagreement is on PA-ending pitches: Savant appears to price each event without what happened on the bases on the same play (a single followed by the runner thrown out stretching is +0.41 in Savant, -0.16 in our RE24 ledger) and gives some home runs values our table cannot reproduce (a solo homer with two outs: Savant 2.60, RE24 1.00). We did not chase this further; Savant's method is [memory] not documented in the export.

### 2. Decision vs execution (P3), and the full split

**Models** (all league-average, cross-fitted: fold = parity of the game date's day number, pre-declared; each pitch gets expectations fitted only on the other fold). Location = horizontal position mirrored so that "away from the batter" is positive for both hands (0.2 ft bins), and height as a share of that batter's zone (`sz_bot`..`sz_top`, 0.1 bins). Each of P(swing), E[v | swing], E[v | take] is a kernel-smoothed (3x3 bin) surface by count and batter hand, then the raw cell, then pitch group (hard / cutter / breaking / offspeed), then batter hand x pitcher hand, each shrunk toward the one before (10 pseudo-pitches), with a final calibration so the fitting fold's residual is zero in each count x hand x zone region (heart / edge / chase / waste). Swings include fouls, whiffs, foul tips, balls in play and bunt attempts; takes are balls, called strikes, blocked balls and HBP. Unmodelled: automatic balls/strikes (pitch clock), pitchouts, intentional walks, and pitches without location (2,683 pitches, 139 runs in total, kept in an `unm` bucket).

**The split of each pitch's value v** (batting team's runs):

- `ex` = p·Es + (1-p)·Et: the expected value of a pitch there, before the batter acts. **Pitcher's location runs** = -ex.
- `dec` = Es-Et times (1-p) on a swing, or -(Es-Et) times p on a take: the chosen option's expected value minus the league's mix. **Eye runs.**
- `xs` = vq - Es on swings, where vq = league E[LW | exit velocity, launch angle, spray direction] - V(count) for a ball in play, and the actual value for a whiff or foul. **Bat runs.**
- `bip` = v - vq on balls in play: fielders, luck, and the batter's foot speed. Left to other agents (it is the seam play-validate-bip studies).
- `call` = v - Et on takes: ball or strike against the expected call. Catcher, umpire, pitcher and batter reputation.
- Then v = ex + dec + xs + call + bip + unm **exactly** for every pitch (max error 3e-16). Each of dec, xs and call is recentred to a league mean of zero in each count (the means move into ex), so every slice is "above average".

**Bugs found and fixed along the way** (each a correctness fix, not a tuning step): (i) plain shrinkage toward a coarse parent was biased (sparse cells far from the zone have swing rates far below their parent's): the predicted swing rate ran 1.4% high, which put about 1,300 spurious runs into the league's decision total. The kernel base plus calibration brings the bias to 0.07%. (ii) The ball-in-play model was first fitted on v, which let the count leak between bat runs and the in-play residual (+1,690 bat runs in hitter-ahead counts). It is now fitted on the event's LW, then V(count) is subtracted. (iii) Mirroring left-handed hitters assumes the called zone is symmetric; it is not, and the batter's call credit then tracked handedness (r = 0.34 with share of PAs left-handed). With batter hand a model key, that falls to 0.04.

**Reliability, 2025, odd vs even dates** (players with 400+ modelled pitches in each half; r with a 95% bootstrap interval over players; `results/reliability.csv`):

| role | slice | split-half r | n |
| --- | --- | --- | --- |
| batter | total v | 0.27 [0.15, 0.38] | 328 |
| batter | eye (dec) | **0.75** [0.69, 0.79] | 328 |
| batter | bat (xs) | 0.32 [0.21, 0.41] | 328 |
| batter | location faced (ex) | 0.37 [0.27, 0.47] | 328 |
| batter | calls (call) | 0.36 [0.25, 0.46] | 328 |
| batter | ball-in-play residual | 0.14 [0.02, 0.26] | 328 |
| pitcher | total v | 0.24 [0.13, 0.35] | 299 |
| pitcher | location (ex) | 0.50 [0.40, 0.59] | 299 |
| pitcher | hitters' eye against him (dec) | **0.49** [0.40, 0.57] | 299 |
| pitcher | hitters' contact against him (xs) | 0.33 [0.23, 0.44] | 299 |
| pitcher | ball-in-play residual | 0.09 [-0.03, 0.21] | 299 |
| catcher | calls | 0.29 [-0.02, 0.59] | 85 |

**Repeat on 2024** (same code; `results/reliability.csv`): batter total 0.41, eye 0.73, bat 0.49; pitcher total 0.36, location 0.51, hitters' eye against him 0.36, contact against him 0.39. The pattern holds.

**Year to year, 2024 → 2025** (players with 1,000+ modelled pitches in both seasons; `results/year_to_year.csv`, `results/owners_year_to_year.csv`):

| owner | share | r 2024→2025 | n |
| --- | --- | --- | --- |
| batter | total v | 0.49 [0.36, 0.60] | 225 |
| batter | eye (opponent-adjusted) | **0.82** [0.77, 0.87] | 225 |
| batter | bat (opponent-adjusted) | 0.56 [0.46, 0.66] | 225 |
| batter | pitched around | 0.56 [0.46, 0.65] | 225 |
| batter | call share | 0.49 [0.39, 0.59] | 225 |
| batter | ball-in-play residual | 0.24 [0.10, 0.37] | 225 |
| pitcher | total v | 0.27 [0.12, 0.42] | 156 |
| pitcher | location | 0.62 [0.52, 0.72] | 155 |
| pitcher | deception | 0.64 [0.53, 0.73] | 155 |
| pitcher | contact suppression | 0.53 [0.42, 0.63] | 155 |
| pitcher | call share | 0.41 [0.25, 0.54] | 155 |
| pitcher | ball-in-play residual | 0.00 [-0.14, 0.15] | 156 |
| catcher | framing | 0.63 [0.38, 0.78] | 61 |

Year-to-year correlations are a different thing from split-half ones (a whole season each side, but a year of ageing in between). Every pitch-level share repeats far better than the player's total value. The ball-in-play residual does not repeat for pitchers at all, which is the familiar "pitchers do not control balls in play" pattern [memory: Voros McCracken, DIPS].

The pitcher row for dec is the important surprise: **the batter's eye runs are partly the pitcher's**. That is a credit-split question, so it is handled with player-level tests next.

### 3. Who owns each slice (owners.py): the credit split, with player-level tests

For each slice c, fit c = mean + b[batter] + p[pitcher] (+ k[catcher] for calls) by ridge backfitting. The ridge strength for each role = per-pitch noise variance / true-effect variance, with the true variance estimated from the odd/even covariance of raw player means (a fixed rule, `results/owners_ridge.csv`). Each effect is centred to a pitch-weighted mean of zero. Every pitch's slice is then **allocated**, adding up exactly (max error 7e-16):

| slice | goes to |
| --- | --- |
| eye (dec) | pitcher gets his effect ("deception"); the batter gets the rest |
| bat (xs) | pitcher gets his effect ("contact suppression"); the batter gets the rest |
| location (ex) | batter gets his effect ("pitched around"); the pitcher gets the rest |
| call | catcher ("framing"), pitcher, batter effects; the rest to a no-player umpire/luck bucket |

**Conservation statement.** Nothing is created. The pitcher's deception and suppression shares come out of the batters' eye and bat runs on the same pitches. A hitter's pitched-around share comes out of the pitcher's location runs. Framing comes out of the call slice, which today's PA-end accounting splits between pitcher and batter through walks and strikeouts. Summed over a team's pitches, the team total is unchanged, so (per the Owner correction) a team-total test cannot judge these moves. The tests below are player-level.

**Player-level tests.**

1. *Is each owner's share a real property of that player?* Effects fitted separately on each fold, correlated (`results/owners_reliability.csv`): batter eye 0.76, pitcher deception 0.50, batter bat 0.38, pitcher suppression 0.38, batter pitched-around 0.36, pitcher location 0.53, catcher framing 0.55, batter call 0.40, pitcher call 0.14. All intervals exclude zero.
2. *Teammate invariance for the pitcher's location credit.* If location belonged partly to the catcher (target setting, game calling), the same pitcher would show different location value with different catchers. Within-pitcher catcher effects estimated on each fold do not correlate: r = 0.02 [-0.22, 0.29], n = 70 catchers. Calls do: r = 0.36 [0.16, 0.53]. So framing goes to the catcher and location stays with the pitcher. (A catcher term in the location model was tried and dropped. It produced a "reliable" catcher effect, r = 0.48, that the within-pitcher test shows is staff/team confounding.)
3. *Does it follow the player to a new team?* (2025 movers. Each stint's own pitches, never a rate carried over. **Stability assumption:** this compares what a player did on his old team with what he did on his new one, so it rewards stable components, which is prediction. It is supporting evidence only. Stayers are split at July 31.) Batter eye: movers 0.54 [0.32, 0.73] (n = 32) vs stayers 0.75 [0.69, 0.81]. Batter bat: 0.50 vs 0.42. Pitcher deception (opponent-adjusted): 0.35 [-0.04, 0.62] (n = 29) vs 0.30. Pitcher suppression: 0.44 vs 0.38. Pitcher location: 0.73 vs 0.45. Every share travels about as well with a mover as it holds for a stayer. Pitcher location travels better for movers, which we cannot explain (small n; the movers are a different mix of pitchers).
4. *Play-level independent measurement* (no stability assumption). A batter's opponent-adjusted bat runs per swing track his mean tracked bat speed: r = 0.32 [0.20, 0.43], n = 300. Bat speed is a measurement of the bat, not the ball. His eye runs do not need bat speed; they are slightly negative with it (r = -0.24). A pitcher's opponent-adjusted contact allowed tracks the physics-only stuff value of his pitches (velocity, movement, extension, spin): r = 0.43 [0.35, 0.51], n = 273. So the contact seam lands where independent tracking says it should.

**Size.** Regulars (1,500+ pitches): batter eye SD 7.7 runs a season, bat 11.0, pitched-around 2.7. Pitchers: location 5.4, deception 3.3, suppression 8.1. Catcher framing 5.1. The opponent adjustment hardly changes a batter's eye (corr 1.00 raw vs adjusted, SD moved 0.15 runs), because each hitter faces a hundred pitchers. But it creates a real pitcher credit (deception, SD 3.3 runs). That is the Owner-correction point: invisible at batter level and in team totals, but it changes what a pitcher is worth.

### 4. Contact physics (P11; `physics.py`)

Envelope: the 99th-percentile exit velocity in bat-speed x pitch-speed cells = 33.4 + 0.836 x bat speed + 0.156 x pitch speed (304 cells). The pitch/bat ratio is 0.19, the same as Savant's squared-up formula, 0.23/1.23 = 0.19 [memory]; the scale differs (our 99th percentile is not their maximum). Squared-up fraction = EV / envelope.

- **Per batted ball**, exit-velocity variance: squared-up 0.91, bat speed 0.09, pitch speed 0.01. Single swings are mostly about how square the contact was.
- **Between batters** (mean EV, 314 batters, 150+ balls in play): bat speed 0.64, squared-up 0.36, pitch speed 0.00. Bat speed is nearly fixed (split-half 0.98); squared-up is a skill (0.58).
- **Between pitchers** (293): squared-up allowed 0.84, hitters' bat speed against him 0.13 (split-half 0.42: some pitchers make hitters swing slower), his own pitch speed 0.04.
- **Borrowed energy** = 0.156 x (pitch speed - league mean) x squared-up: the exit velocity a pitcher hands the hitter by throwing harder. Priced on the league EV x launch-angle surface, it costs a hard thrower up to about 4 runs a season (Luis Castillo 4.1, Jacob deGrom 3.9) and saves a soft-tosser up to 6 (Kyle Hendricks -6.0) (SD 1.9 runs, split-half 0.86; correlation with velocity 0.95). But hard throwers suppress contact overall: borrowed runs correlate -0.46 with the pitcher's suppression share and are 0.22 of its SD. As a credit move it is real and repeatable, but second-order. It is reported, not stacked on the suppression share, which already contains it (stacking would double count).

### 5. Command (P4; `command.py`)

Two-centre k-means per pitcher x pitch type x batter hand x fold (40+ pitches), seeded; miss = inches to the nearer centre (league mean 8.4 in). Split-half r 0.81 [0.76, 0.85], n = 247. On the other half, command adds to walk rate beyond the pitcher's own walk rate (R² 0.165 → 0.202, added r 0.19, above the 0.05 refutation bar) and to location value (added r 0.28). Larger misses go with worse location value on the other half (r 0.42). Caveat: the "targets" are inferred from the pitch cloud, so a pitcher who works both edges deliberately looks wilder. This is a measure of spread, not of intent.

### 6. Count ledger slices (I20) and first pitch (P18)

Batter value split by the count before each pitch: first pitch 0-0, hitter ahead, even, pitcher ahead, full (`results/count_slices.csv`). The slices sum to the batter's total exactly. Eye runs are reliable in every count group: hitter ahead 0.52, pitcher ahead 0.52, even 0.44, full 0.27, first pitch 0.26. Total value in a single count group is not (0.07-0.19). Bat runs are reliable only when the pitcher is ahead (0.23). So for a fan "where he wins" card, show eye runs by count, not raw value by count. P18 (first-pitch strategy) is real but weak: first-pitch eye r 0.26 [0.15, 0.36].

### 7. What predicts the rest of a player's value

On the other half's total value per pitch (batters): own total r 0.27, eye 0.17, bat 0.17, location faced 0.15, calls 0.05, in-play residual 0.03. Eye plus bat explain 6.9% of the other half's total, the same as the total itself (7.1%); all five slices together 10.6% (in-sample OLS, so slightly optimistic). The eye is the most *repeatable* piece, but not a better *forecast*. That is fine for a reflective stat, and it is why "eye runs" is a description, not a projection.

### 8. Fan-site stats and 2025 leaderboards (our stats; top and bottom 10 in `results/owners_leaders_2025.csv`, `results/physics_leaders_2025.csv`, raw slices in `results/leaders_2025.csv`)

- **Runs from the eye** (opponent-adjusted): top Kyle Tucker +21.8, George Springer +20.8, Gleyber Torres +19.8, Fernando Tatís +17.0, Aaron Judge +16.9. Bottom: Lenyn Sosa -22.6, Javier Báez -22.5, José Altuve -21.4, Pete Crow-Armstrong -19.5, Michael Harris -18.0.
- **Runs from the bat**: top Aaron Judge +37.0, Ben Rice +34.1, Salvador Pérez +34.0, Juan Soto +32.1, Pete Alonso +30.3. Bottom: Nick Allen -19.1, Victor Scott -16.1, Cedric Mullins -15.2.
- **Pitched around**: Juan Soto +8.7, Bryce Harper +8.3, Rafael Devers +8.2, Cal Raleigh +8.0, Kyle Schwarber +7.7.
- **Pitcher runs from location**: Miles Mikolas +15.3, Chris Paddack +15.1, Tarik Skubal +14.7, Ranger Suárez +13.2, Tomoyuki Sugano +13.0. Bottom: Jack Kochanowicz -10.1, Dustin May -9.1.
- **Deception** (bad swing decisions induced): Hunter Brown +12.8, Sonny Gray +8.4, Logan Webb +8.0, Nick Lodolo +6.5, Zack Wheeler +5.7. Bottom: Erick Fedde -8.1, Antonio Senzatela -8.0, Miles Mikolas -7.8.
- **Contact suppression**: Garrett Crochet +21.9, Paul Skenes +20.8, Yoshinobu Yamamoto +18.6, Max Fried +16.7, Zack Wheeler +15.5. Bottom: Tomoyuki Sugano -24.3, Antonio Senzatela -16.1, Chris Paddack -15.3, Miles Mikolas -15.3.
- **Catcher framing**: Patrick Bailey +23.1, Alejandro Kirk +13.3, Cal Raleigh +11.4, Austin Hedges +9.6. Bottom: Edgar Quero -11.6, Riley Adams -10.7.

Sanity: the soft-tossing command pitchers (Mikolas, Paddack, Sugano) top location and bottom suppression, which is the expected trade-off. Skubal, Wheeler and Crochet rank high on several pieces. Bailey's framing lead matches what the public framing leaderboards are known for [memory].

## Threats

- **Model-defined baselines.** Every slice except v depends on league models: location bins of 0.2 ft by 10% of zone height, four pitch groups. Anything finer than the bins (exact edge, sequencing, tunnelling) lands in the eye/bat slices and then, through the ownership model, partly with the pitcher. The deception share is "what the location model cannot see", which is a pitcher property but not proven to be deception in the plain sense.
- **Ownership model choices.** A ridge additive model assumes effects add and do not interact (no batter x pitcher matchup terms). The default owner of each residual (batter for eye and bat, pitcher for location, a no-player bucket for calls) is a choice. Different defaults move the unexplained part, which is most of each slice per pitch, though not most of each player's total.
- **Calls.** The batter call share (r 0.40) correlates with his eye (0.20) and slightly with zone height (0.10). It could be umpire reputation or an error in Savant's batter-specific zone heights. We do not recommend crediting it until checked against umpire-level data (the Savant `umpire` field is empty; Retrosheet `umphome` could be joined by game).
- **Mostly single season.** Headline numbers are 2025, repeated on 2024 and checked 2024→2025; the 2025 location models were fitted within 2025 (cross-fitted), not on 2024. Odd/even-date halves share opponents, parks, weather and the season's form; split-half reliability is a check that a stat measures something real, not evidence of correct attribution (COMMON's rule). The mover test has n = 29-32 per role.
- **Cross-fitting leaks.** The stuff model's fitting fold uses Es values fitted on the other fold, a minor leak. RE and LW tables are fitted on the whole season (descriptive baselines, like linear weights).
- **Savant data quirks.** Base states come from the next pitch's runners (a pickoff between PAs is credited to the PA's last pitch in the RE24 ledger). About 4% of balls in play lack bat speed. `delta_run_exp` disagrees with RE24 arithmetic on some PA-ending events, so we used it only as an agreement check.
- **Double counting avoided, but watch it downstream.** Borrowed-energy runs and the stuff model are both inside the pitcher suppression share. Report them as explanations, never add them to it. The `bip` residual must go to fielders and runners by another agent's split, never also to the batter.

## Next

- Join umpires (Retrosheet `gameinfo`/`umphome` by date and teams) so the call slice splits catcher / umpire / batter reputation properly, and test whether the batter call share survives.
- Matchup terms: does a pitcher's deception depend on hitter type (chasers vs disciplined)? That is the first interaction worth a model.
- Feed the `bip` residual to play-validate-bip (OAA, sprint speed) so the whole pitch is owned.
- More seasons (2021-2023 arriving): rerun `build.py <season>` and `owners.py <season>`; fit the location model on 2021-2023 and test it on 2024-2025.
- Fan card: "eye / bat / pitched-around" bars for hitters and "location / deception / suppression" bars for pitchers. Each bar sums into the player's linear-weight runs, so the card adds up.

## Considered and rejected

- The half-season (other-half) team test: removed by the owner. Odd/even halves here are used only for reliability of descriptive stats and for cross-fitting the league models, never as attribution evidence.
- Crediting the catcher for location (dropped after the within-pitcher test).
- Stacking the stuff model or borrowed energy on top of the suppression share (it would double count).
