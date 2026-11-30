# Round 2: why wins per run drifted after 2015, and two ledger audits

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

**The drift (N5).** Real wins per PythagenPat win fell from 1.001 (1998-2014) to 0.928 (2015-2025, no 2020): −0.074 (−0.124, −0.028). I split it into steps that add up exactly.

- **"A team is five teams" is refuted.** Working out expected wins inside strata (opponent tier, home/away, own and opposing starter tier, season half) changes the drift by +0.004. Starters differ *less* from each other now, not more.
- **About half is lumpier scoring**: −0.035 (−0.059, −0.013). Runs per game fell but their game-to-game spread did not; home runs now bring in 41% of runs, up from 35%. This part needs no results.
- **About half is how runs scored and allowed pair up in the same game**: −0.035 (−0.076, +0.005). Big leads used to shrink late; now they do not.
- **The extra-inning runner** accounts for −0.016 (−0.037, +0.005), all of it from 2021.
- Position players pitching: −0.008. Team-quality spread: not a cause.

**For WAR:** no stratum-based conversion. A results-free season "shape factor" on runs per win lifts the held-out calibration slope from 0.890 to 0.927 and lowers the miss against neutral expected wins (2.48 → 2.23 wins).

**N13.** The pitch → count → contact → fielding identity holds exactly on 2025. Adding the count battle to contact credit measured against an all-counts average pays the battle twice on every ball in play (1.8 runs SD per pitcher, up to 5).

**N10.** Only 20% of the catcher's count share is framing; 72% is where taken pitches were thrown. Crediting both double counts the framing part.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| N5 stratified expected wins restores slope 1.0 | refuted | Strata change the era gap by −0.002 (opponent × home) and +0.006 (starter tiers); seven other stratifications all within ±0.004 |
| N5 own-starter unevenness grew | refuted | Between-starter variance of runs allowed per game: 0.29 → 0.21 runs²; starters used per team 10.3 → 12.4 |
| Lumpier scoring (shape of per-game run distributions) | supported, about half | Step −0.035 (−0.059, −0.013); results-free exponent multiplier 0.872 → 0.835; variance/mean of runs 2.15 → 2.26 |
| Same-game pairing of runs scored and allowed | supported in direction, about half, interval touches zero | Step −0.035 (−0.076, +0.005); same-game covariance 0.49 → 0.26 (−0.23; −0.34, −0.10) |
| Score-dependent late play changed | supported | Covariance of the lead after six innings with the margin in innings 7-9: −0.38 → −0.02 (+0.36; +0.25, +0.47) |
| Extra-inning runner | supported for 2021-25, small | Step −0.016 (−0.037, +0.005); extra-inning win% gained per point of team quality 0.55 → 0.56 (2015-19) → 0.22 (2021-25) |
| Extra-inning runs inflating the formula | refuted | Step +0.008 |
| Position players pitching | small | Removing those runs: gap −0.074 → −0.066 |
| Garbage-time runs (win expectancy ≥ .95 or ≤ .05) | small | Removing them, exponent refitted ≤2014: gap −0.063 |
| Competitive imbalance × exponent | refuted | Slope falls in every quality band: 1.06 → 0.91 for teams within 12 wins of .500 |
| Best-fit exponent drifts | supported (description) | Multiplier 1.02, 1.01, 0.97, 0.935, 0.915 over five blocks |
| WAR: results-free shape factor on runs per win | supported, partial | Held-out slope 0.890 → 0.927 (gain +0.037; +0.013, +0.060 resampling seasons); miss vs neutral 2.48 → 2.23, vs real wins 4.97 → 4.83 |
| N13 identity pitch → count → contact → fielding | supported | Max error 2e-16 per PA on 182,284 PAs (2025) |
| N13 double count if battle is added to all-counts contact credit | supported | Excess per ball = count value minus a constant; SD 1.8 runs per pitcher, 2.0 per hitter; r with battle 0.68 / 0.75 |
| N13 pitcher's lasting contact skill is all count-at-contact | refuted | Count explains 0.9% of pitcher contact-credit variance; odd/even r 0.25 with or without it |
| N13 framing seam | supported (no leak if priced with the ledger's table) | Location part + call part = the pitch's count swing on 367,616 of 367,618 takes |
| N10 catcher's count share is framing | refuted | Variance shares: calls 20%, location of takes 72%, rest 8%; r with framing runs 0.23 (−0.21, 0.58) |
| N10 crediting both double counts | supported | The call piece (SD 3.2 runs) is inside both |

## Details

Scripts, run in order from the worktree root (each under 2 minutes, one core): `build_games.py`, `drift.py`, `drift2.py`, `war_conv.py`, `ledger.py`. Tables are in `results/`.

### 1. The drift

**Data.** One row per team-game from the prior study's events tables, 1998-2025. 2020 is left out everywhere. 510 team-seasons before 2015 and 300 after. Intervals are 95% bootstraps over team-seasons (2,000 draws, seeded). Nothing was fitted on 2015-2025.

**Terms.**
- *PythagenPat*: the usual runs-to-wins formula; its exponent rises with runs per game.
- *Slope*: how many real wins above .500 a team gets per formula win above .500. 1.0 means the formula is calibrated.
- *Regulation runs*: runs through the scheduled innings (9; 7 for 2021 doubleheaders).
- *Random-pairing wins (U)*: take a team's 162 runs-scored figures and its 162 runs-allowed figures. Pair every scored figure with every allowed figure from a *different* game and count how often scored beats allowed (ties count half). This is the team's expected wins if its offence and defence nights were unrelated. It uses no results. It has no bias from small samples, unlike a formula applied to small groups of games, so it cannot "manufacture a tax from noise" (the risk N5 flagged).
- *Stratified U*: the same, done inside groups of games and added up.

**The chain.** Each row is the slope of that estimator on PythagenPat wins. Steps add up to the total.

| Estimator | 1998-2014 | 2015-2025 | Step's share of the drift (95% CI) |
| --- | --- | --- | --- |
| PythagenPat, all runs | 1.000 | 1.000 | |
| PythagenPat, regulation runs | 0.995 | 1.004 | +0.008 (0.000, +0.016) |
| Random-pairing wins (U) | 0.872 | 0.845 | **−0.035 (−0.059, −0.013)** shape of run distributions |
| U inside opponent tier × home/away | 0.875 | 0.845 | −0.002 (−0.010, +0.005) |
| U inside those × own and opposing starter tiers | 0.875 | 0.852 | +0.006 (−0.010, +0.023) |
| Real results in regulation (ties half) | 0.955 | 0.897 | **−0.035 (−0.076, +0.005)** same-game pairing |
| Real wins | 1.001 | 0.928 | −0.016 (−0.037, +0.005) extra innings |
| **Total** | | | **−0.074 (−0.124, −0.028)** |

Starter tiers use each starter's runs allowed in his *other* starts (leave one out; under five starts is its own tier). Opponent tiers use the opponent's record in games not against this team. Seven other stratifications were tried (opponent only, home only, season half, opponent × home × half, own starter, opposing starter, both starters): each changes the gap by between −0.004 and +0.002.

**Why stratifying does nothing.** A team's uneven nights are already inside its 162 runs-allowed figures. Random pairing sees them. Strata only matter if a good offence night and a good defence night go together, and by these strata they do not. The between-starter part of runs-allowed variance fell from 0.29 to 0.21 runs² per game (of about 9.8), even though teams used more starters.

**Lumpier scoring.** Era means over team-seasons, regulation runs:

| | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| Runs per team-game | 4.55 | 4.39 |
| Variance of runs scored per game | 9.77 | 9.92 |
| Standard deviation of game margin | 4.31 | 4.39 |
| What PythagenPat's run-level rule expects for the margin SD | | 4.20 |
| Share of runs scoring on home runs | 35.4% | 40.9% |

Fewer runs should mean tighter games and more wins per run. Games did not get tighter. The margin SD is 4.4% above what the formula's run-level rule implies. Of that excess variance, 75% is in the spread of each side's own runs and 25% is in lower same-game covariance. This also explains the round-2 probe's "margin shape did not change": with scoring down, an unchanged shape *is* the anomaly.

**Same-game pairing.** Real results spread teams more than random pairing does (0.955 against 0.872), because runs scored and allowed in the same game move together. That link weakened:
- Same-game covariance of runs scored and allowed: 0.49 → 0.26.
- Park run-level spread across a team's games (variance of the site's season average): 0.21 → 0.16. This explains about a fifth of the covariance drop.
- Late play. In games led by four or more after six innings, the leader allowed 1.44 and scored 1.29 runs in innings 7-9 before 2015. After: allowed 1.36, scored 1.39. Leads used to shrink late and no longer do. The covariance between the lead after six and the late margin went from −0.38 to −0.02. That alone adds about 0.7 to a margin variance of 19, close to 2% of the wins-per-run rate.
- This fits position players pitching and conceded late innings, but removing position-player runs moves the gap only 0.008, so most of it is ordinary relievers.

**Extra innings.** Before 2015 a team gained 0.55 points of extra-inning win% per point of quality; 0.56 in 2015-2019; 0.22 in 2021-2025. Extra-inning games are now close to coin flips. That costs about 0.03 of slope in 2021-25 and nothing before.

**Exponent.** Best multiplier on the PythagenPat exponent against real wins: 1.020 (1998-2003), 1.007 (2004-09), 0.970 (2010-14), 0.935 (2015-19), 0.915 (2021-25). Against results-free U: 0.880, 0.882, 0.855, 0.830, 0.840.

**Team-quality spread.** SD of formula wins above .500 rose from 10.9 to 13.2. But the slope fell in every band: teams within 8 wins of .500, 1.10 → 0.85; 8 to 16, 1.01 → 0.93; beyond 16, 0.97 → 0.94. A curve that only fails for extreme teams would show the reverse pattern.

**Consequence for WAR.** Stratified expected wins does not work, so no stratum-dependent conversion is proposed. What the result supports is a *shape factor*: one number per season, the same for every player, computed only from per-game run totals (slope of U on PythagenPat across the 30 teams, divided by its 1998-2014 mean of 0.872). It does not depend on in-game timing or on who won. Runs per win are divided by it. It conserves credit within a team.

Per-stint team sums of the prior study's sequencing-neutral credit, replacement wins fixed per game (win-curve's two structural fixes, "K3"). Held out, 300 team-seasons:

| Conversion | Slope 1998-2014 | Slope 2015-2025 (95% CI) | Miss vs real wins | Miss vs neutral expected wins |
| --- | --- | --- | --- | --- |
| As built (0.93 scale) | 0.971 | 0.883 (0.843, 0.921) | 5.01 | 2.56 |
| K3, no shape factor | 0.987 | 0.890 (0.848, 0.930) | 4.97 | 2.48 |
| K3 × shape factor (season) | 0.987 | 0.927 (0.887, 0.969) | 4.83 | 2.23 |
| K3 × shape factor (3-season mean) | 0.984 | 0.926 (0.884, 0.965) | 4.85 | 2.21 |
| Same × one level fitted ≤2014 on real wins | 1.000 | 0.941 (0.897, 0.984) | 4.82 | 2.13 |

Misses are root-mean-square, in wins per team-season. The gain in slope is +0.037: (+0.029, +0.044) resampling team-seasons, (+0.013, +0.060) resampling whole seasons, which is the honest one because the factor has ten held-out values. It does not worsen the match to neutral expected wins; it improves it. The factor by season is in `results/war_conv.json`: 0.92 to 1.05 before 2015; 0.89 to 1.01 after.

It closes about half the gap, as the chain says it should. The other half (pairing, extra innings) cannot be read off run totals without using results.

### 2. Double-count audit (N13)

**Setup (2025 Savant pitches, 182,284 plate appearances; intentional walks and cut-off PAs dropped).** All values from the hitter's side.
- `lw`: linear weight, the season's mean run value of the PA's event type.
- `V(c)`: mean `lw` of all PAs that passed through count `c` (the count ledger's definition).
- `x`: expected `lw` of a batted ball from exit velocity and launch angle (3 mph by 5° bins, leave-one-out).
- `x̄(c)`: mean `x` of balls hit in count `c`. `x̄`: mean over all balls in play.

**Identity for one PA that ends on a ball in play in count `c`:**

```
lw − V(0-0) =  [V(c) − V(0-0)]      count battle (sum of pitch swings; each taken pitch = location part + call part)
             + [x̄(c) − V(c)]        getting a ball in play at that count
             + [x − x̄(c)]           contact quality given the count
             + [lw − x]             placement, fielder play, hit detail
```

For a strikeout, walk or hit batter the last three lines are replaced by `lw − V(c)`. For a taken, umpire-judged pitch with strike chance `p` from location: swing = `[p·V(strike) + (1−p)·V(ball) − V(c)]` (location) + `(called − p)·[V(strike) − V(ball)]` (call: catcher, umpire, pitcher, batter, luck).

**Numerical check.** Both PA identities hold to 2e-16. The taken-pitch identity holds on 367,616 of 367,618 judged takes (two odd endings). My strike prices from the ledger's own table are 0.582 at 3-2 and 0.073 at 0-0; the zone-model agent quotes 0.58 and 0.07, so the two use the same prices.

**Where the double count is.** If a WAR adds the count battle to a contact credit measured against the all-counts average (`x − x̄`), then compared with the identity the excess on each ball in play is

```
[battle + (x − x̄)] − [battle + (x̄(c) − V(c)) + (x − x̄(c))] = V(c) − x̄
```

That is the count's value again, up to a constant. The battle is paid twice on every ball in play. League totals still balance, so a team-total test would not see it.

| 2025, 300+ PA | Pitchers (186) | Hitters (277) |
| --- | --- | --- |
| Battle, SD of season runs | 3.5 | 3.4 |
| Double-counted amount, SD | 1.8 | 2.0 |
| 95th percentile / largest | 3.6 / 5.2 | 4.1 / 8.1 |
| Correlation with the player's battle | 0.68 | 0.75 |

**The rule that avoids it.** Contact credit = `x − x̄(c)`, and the "ball in play at that count" piece `x̄(c) − V(c)` must be booked once (SD 6.0 runs per pitcher, 4.9 per hitter; it is mostly strikeout avoidance seen from the other side). Or, simpler: value the PA once (`x` for balls in play, `lw` otherwise) and treat the count ledger as a *view* of when that value was made, never as an added line.

**Count and contact, as a fan table (2025).** Mean expected value of balls hit in each count, against the all-counts mean: 3-1 +0.044, 2-0 +0.037, 0-0 +0.015, 1-2 −0.023, 0-2 −0.029 runs per ball. Hitters do hit the ball harder when ahead.

**Hypothesis tested and refuted.** "A pitcher's lasting ball-in-play skill is all count-at-contact." The count explains 0.9% of the variance of pitchers' all-counts contact credit (2.3% for hitters). Odd/even-day reliability per ball, pitchers with 100+ balls in each half (158): all-counts contact 0.25 (0.10, 0.40); contact given count 0.25 (0.10, 0.39). The small repeatable part is not the count. (Reliability only says the stat is real; it is not evidence about credit.)

**Framing seam.** Framing credit is the call part of taken pitches. It sits *inside* the battle (takes before the last pitch) and inside the last pitch (called third strikes and ball fours). No double count if catcher, umpire and luck shares are taken out of the pitcher's and hitter's swing on that pitch, priced with the same count table.

### 3. What the catcher's count share is made of (N10)

**Method.** I rebuilt the count-ledger agent's same-pitcher design on 2025 Savant data: defence-side battle runs per PA = pitcher + batter + catcher + home, ridge with its penalties (pitcher 1, batter 150, catcher 600; no umpire term). It reproduces its published leaders (its top two +12.4 and +12.3, mine +12.0 and +12.3; its last −11.7, mine −11.2). Ridge is linear in the outcome, so cutting the battle into three per-pitch pieces cuts each catcher's value into three pieces that add up exactly:
- **calls**: (called − chance from location) × strike price, on takes before the last pitch;
- **location of takes**: the chance-from-location part of those same takes;
- **rest**: swings, fouls, automatic calls.

The location chance is my own simple strike-zone map (2-inch by tenth-of-zone-height bins per batter side, fitted on the other day-parity). The framing comparison is the zone-model agent's joint catcher runs for 2025.

**Results (50 catchers with 1,500+ PA caught).**

| Piece | SD, runs | Share of battle variance | Odd/even-day r (48) |
| --- | --- | --- | --- |
| Battle (total) | 4.8 | 100% | 0.28 |
| Calls | 3.2 | 20% | 0.34 |
| Location of takes | 4.9 | 72% | 0.28 |
| Rest | 2.3 | 8% | −0.11 |

- Battle against zone-model framing runs: r 0.23 (−0.21, 0.58), slope 0.24.
- My calls piece (including last-pitch calls) against zone-model framing: r 0.80, slope 0.82 (same-pitcher); r 0.96, slope 1.13 with a joint pitcher penalty of 150. So the calls piece *is* framing.
- Battle minus calls against framing: r −0.29. The location piece alone: r −0.32. Good framers' pitchers throw more takes that are balls by location, which fits aiming at the edge for a catcher who wins those calls. Suggestive only (one season, n 50).
- The flagged catcher (Alejandro Kirk, last on the count-ledger list): battle −11.2 = calls +1.4, location −10.8, rest −1.9. His framing is positive in both systems. His low rank is the location piece, measured against his own backup.

**Does crediting both double count?** Yes. The calls piece is in the battle share and is the framing credit. The clean booking: the catcher gets the call part (framing, from the joint model that also removes pitcher and umpire), and nothing else from the battle until the location piece is shown to be his. The location piece is where his pitchers' takes were thrown; it repeats weakly (0.28) and may be the pitcher's aim, the hitters' choices or the backup he is compared with.

### Tried and dropped
- Stratified PythagenPat inside small groups: replaced by random pairing before running, because a curved formula on small samples is biased.
- 9 stratifications, 5 quality bands, 4 run trims, 5 conversions, 2 catcher designs. Intervals are not corrected for this.

## Threats

- **The pairing step's interval touches zero** (−0.076, +0.005), and the extra-inning step's too. Only the shape step and the total are clearly non-zero. The split "half and half" is a point estimate.
- **Shares are path-dependent.** The chain's order is one reasonable order. The margin-variance budget (75% own-run spread, 25% covariance) and the late-inning figure overlap with it; they are not extra pieces.
- **Cause versus description.** "Lumpier scoring" and "leads no longer shrink" are measured facts. That home runs or bullpen use caused them is my reading. [memory: the Pythagorean exponent depends on the shape of the run distribution, Miller 2007.]
- **Strata could be too coarse** to find a mixture effect. Finer strata get noisy, but the estimator stays unbiased, and none of nine cuts moved.
- **The shape factor is noisy by season** (SD about 0.03 before 2015), has ten held-out values, and I had seen the drift before designing it. Treat +0.037 as a hypothesis for 2026.
- **`war_conv.py` uses 8.9 half innings per game** for win-curve's innings term (it reproduces K3: 0.987 / 0.890) and reads the neutral target from the full-season agent's scratch table.
- **Shared arithmetic.** The shape factor improves the match to neutral expected wins and to real wins alike, so this is not a target artefact; but the neutral target itself has no shape term.
- **N13 and N10 use one season** (2025). The `x` map is a simple binned average; the strike-zone map is cruder than the zone-model agent's (no count term). Both identities hold for any map; the sizes would move a little.
- **N10's same-pitcher design** compares a catcher with his own backup and cannot separate personal catchers from their pitchers. The zone-model figures were copied from that agent's scratch at 01:36 on 30 November; it was re-running, so its final numbers may differ slightly.
- **Position players pitching** are identified by a rule (under 60 batters faced, 30+ PA as a hitter), not a list.

## Next

1. **Decide the level with the owner, now with a mechanism.** The shape factor is results-free and closes half the gap. The rest needs either a level fitted on past real wins or acceptance that the last 0.05 to 0.07 is how games are now played out (late innings, extra-inning runner).
2. **An extra-inning term by rule.** From 2021 a tie after nine is near a coin flip. A fixed, rule-based adjustment to the runs-to-wins step would recover about 0.03 of slope in 2021-25. Needs a derivation that does not use 2021-25 results.
3. **Find who stopped the late comebacks.** Split innings 7-9 runs in four-run games by reliever quality and by batter substitutions, by season. If trailing teams now rest regulars and use their worst arms, those runs are a candidate for a schedule-type adjustment at PA level (zero-sum between hitters and pitchers).
4. **Adopt the N13 rule before shipping the count ledger and the contact rule together:** contact against the count's own average, with the "in play at this count" piece booked once.
5. **N10 over several seasons** with pitcher effects tied across years, to learn whether the location piece follows the catcher. Until then, credit catchers with framing only.
