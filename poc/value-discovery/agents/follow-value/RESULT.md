# Player-follows-value and portability tests for each credit split

## Summary (max 250 words; the lead reads this first)

Team totals cannot judge a split between teammates (owner's correction). I judged five splits by whether credit **travels with the player** and **ignores who his teammates are**. Fit 1998–2014, scored 2015–2025, 2020 left out.

- **A. Batter vs runner (extra bases, runner presence).** About **75% belongs to the runners**: joint model 0.81 (fit) and 0.70 (test); the share that keeps each side's credit cleanest is 0.75 (0.70–0.79). Runner credit travels with movers (ratio 0.92). The prior design gives runners 100%. That is close, but batters lose a real, smaller part.
- **B. Forced errors.** Credit the batter or runner. Credit that follows the player travels (ratio 1.04). Spread over the lineup as luck, it does not (−0.19). The trait is small: about ±0.5–0.7 runs a season.
- **C. Pitcher vs fielders (φ).** Credit stops depending on the defence behind the pitcher at **φ ≈ 0.55** (0.50–0.60) in 1998–2014 and **0.49** (0.41–0.57) in 2015–2025. The prior 0.465 is fine. "Half or all makes no difference" was wrong: φ = 1 or 0 misassigns about half of each run of defence. The prior's individual fielder ratings also absorb some of their pitchers' quality.
- **D. Steals and pickoffs.** Catcher share for steals is about **0.35–0.40** (prior 0.5). Pickoffs are the pitcher's (catcher about 0.1).
- **E. Wild pitches and passed balls.** The catcher's share is about 0.15–0.2. Strikeouts and walks: the catcher effect is real and travels in with-or-without-you form, but its size looks too big to trust.
- The roster-change test (T3) had little power.

## Verdict table

| id | split | status | one-line evidence |
| --- | --- | --- | --- |
| A1 | Runners' share of advancement residual ≈ 0.75 (vs 0, 0.5, 1) | **supported** | joint model runner share 0.81 (0.78–0.85) fit, 0.70 (0.63–0.78) test; T2 min-contamination share 0.75 (0.70–0.79); T1 combined credit travels best at s ≥ 0.75 (mover/stayer 0.80–0.85 vs 0.62 at s=0) |
| A2 | Prior design (runners get it all, s=1) | supported as close; slightly over-credits runners | s=1 sits just above both estimates' intervals; T1 and T3 cannot tell 0.75 from 1 |
| A3 | Base-ahead-open slot weights beat an equal split | **refuted** as an improvement | slot vs equal: T1 mover r 0.257 vs 0.256; T3 partial −0.004 vs −0.001 |
| A4 | Roster-change test on A | inconclusive | partial r ≤ 0.04 for every share, CIs ±0.05 |
| B1 | Forced errors (ROE gain, error-play residual) credited to the batter/runner, not spread as luck | **supported** | T1 credited value mover/stayer 1.04 (0.71–1.46) own vs −0.19 (−0.55–0.11) spread; own ROE gain 1.31, error residual 1.20 (0.96–1.58) travel; r with own sprint speed 0.16 / 0.33 |
| B2 | Roster-change test on B | inconclusive | all partial r within ±0.1 of each other, CIs ±0.12 |
| C1 | φ (fielders' share of the team's ball-in-play level) ≈ 0.5–0.55 | **supported** | φ that zeroes the pitcher's dependence on the defence behind him: 0.55 (0.50–0.60) fit, 0.49 (0.41–0.57) test; same in movers' changes (0.53) |
| C2 | Prior φ = 0.465 | supported (inside test CI, just under fit CI) | slope at 0.465: +0.066 (0.03–0.10), i.e. 7% of the defence still on the pitcher |
| C3 | "φ = 0.5 vs 1 makes no difference" (prior 4.4) | **refuted** (wrong in kind) | at φ=1 the pitcher's credit moves −0.44 per run of defence behind him; at φ=0 +0.51 |
| C4 | φ by batted-ball type (grounders lower, flies and liners higher) | inconclusive | joint staff-level φ: G 0.62, F 0.89, L 0.85 (fit), but the by-type split over-corrects the slope test (−0.22) and T3 cannot tell it apart |
| C5 | Joint model's team-level φ | inconclusive (unstable) | 0.60 (0.52–0.66) fit vs 0.87 (0.79–0.94) test |
| C6 | Individual fielder ratings (no ball locations) are free of their pitchers | **refuted** | tz per chance on staff's BIP quality from other seasons: slope 0.52 (0.42–0.63), ≈0.8 runs a season per SD of staff |
| D1 | Steals/CS: catcher share 0.35–0.40 (prior 0.5) | supported, weakly | joint catcher share 0.40 (0.28–0.51) fit, 0.36 (0.23–0.48) test; T3 does not separate 0.3–1.0 |
| D2 | Steals: with-or-without-you (WOWY) split passes both invariance checks | **supported** | WOWY slopes: pitcher on catcher quality 0.07 (−0.06–0.20), catcher on pitcher quality −0.06 (−0.18–0.05); every constant share fails one side |
| D3 | Pickoffs are the pitcher's | **supported** | catcher share 0.11 (0.02–0.21) fit, 0.12 test; T3 test best at s = 0–0.1 |
| E1 | WP+PB: catcher share ≈ 0.15–0.2 | supported, weakly | joint 0.15 (0.09–0.20) fit, 0.17 (0.09–0.25) test |
| E2 | Scorer's label (WP→pitcher, PB→catcher) beats a pooled share | **refuted** in fit, not confirmed in test | T3 partial vs s=0.5: −0.072 (−0.13–−0.01) fit, −0.017 (−0.11–0.06) test |
| E3 | Catcher effect on strikeouts/walks exists and travels | supported (existence); inconclusive (size) | joint catcher share 0.14 (0.12–0.17) fit, 0.11 test; WOWY catcher credit mover/stayer 0.75 (0.23–1.35) while raw catcher K/BB does not travel (0.22); implied SD ~16 runs/season looks too large |
| E4 | K/BB: give catchers a constant 10–20% share | inconclusive | T3 partial: s=0.1–0.2 / joint 0.48 vs s=0 0.47 (test), not separable; WOWY forms score worse (0.30–0.40) |

Allocation-by-test cells compared: about 98 (A 7, B 5, C 15, D 3×14, E 15+14). Read single "best" picks with that in mind. Only the out-of-sample confirmations (A1, C1, D1/D3, E1) should be leaned on.

## Details

### Shared method

**Data.** `build.py` reads the prior study's processed plays (`$WARDATA/events`). It recomputes the "usual value of event e in base-out state s" table exactly as `poc/war/credit.py` does [read: poc/war/credit.py]. That table pools every season. It is a fixed expectation, not a tuned split.

**Halves.** Odd and even game ids within each season.

**Three instruments** (`lib.py`):

1. **T1: movers vs stayers.** Take a player's rate in one season and the next (centred on the league). Their covariance estimates the part that lasts, with no bias from noise and no need to match playing time.
   - **Mover/stayer ratio** = mover covariance / stayer covariance. It is the share of the lasting part that travels with the player.
   - Correlations and mean opportunities are in the JSON.
   - Bootstrap over players, 500 draws, 90% intervals.
   - Important limit: for a constant share, a component's own persistence does not depend on the share (scaling does not change a correlation). So T1 can only compare allocations through a quantity that mixes roles, such as a player's batter plus runner credit, or a pitcher's "own difference + (1−φ) of the team level".
2. **T2: joint model and invariance slopes.**
   - **Joint model.** Each play's value is the sum of one effect per named player: batter + runner, pitcher + catcher, or pitcher + seven fielders. Each effect is the player's career within the period (1998–2014, or 2015–2025). There is also a **context block** (team-season for A, D and E; park for C), so a park or team context is not credited to whoever stayed longest in it.
   - Least squares is fit on each half separately. The covariance of a player's estimate between halves is the variance of true effects.
   - **The data's share for side X is V_X / (V_X + V_Y)**, the same logic as `poc/war/phi.py`, but identified by players who changed partners [read: poc/war/phi.py].
   - **Invariance slopes.** Regress a player's credited value on the quality of the players on the other side of the split, measured out of sample (other seasons, other pitchers, or Statcast sprint speed).
3. **T3: roster projection.** A team's rate this season is predicted from its players' credited rates last season, weighted by this season's playing time.
   - Plain correlation rewards giving credit to whoever sees every team play, because his rate is just last year's team rate.
   - So the primary score is the **partial correlation given the team's own previous rate**: what the roster changes add.
   - Paired bootstrap over team-seasons, 1,000 draws.

### A. Batter vs runner

**Play set.** Plate appearances with runners on and no error, 2,206,020 plays. The residual y is the play's value minus the usual value of the event in that state.

**Allocations.**
- Runner share s ∈ {0, .25, .5, .75, 1}, split equally among the runners.
- `slot`: s = 1 with the prior's base and base-ahead-open weights [read: poc/war/results/r1_presence_slot_weights.json].
- `joint`: s = 0.81.

The prior study's design is s = 1 [read: poc/war/credit.py: runners get the residual, the batter only the expected event value].

**Joint model.** Single-runner plays; 807 batters and 813 runners with ≥150 plays in each half.

| | batter SD (runs/play) | runner SD | runner share |
| --- | --- | --- | --- |
| fit, with context | 0.0037 (split-half r 0.23) | 0.0077 (r 0.57) | **0.81 (0.78–0.85)** |
| test, with context | 0.0037 | 0.0058 | **0.70 (0.63–0.78)** |
| fit, no context | | | 0.76 |

At about 300 times on base and 250 runners-on plate appearances a season, the true spread is:
- runners: about ±2.3 runs a season (fit) or ±1.7 (test);
- batters: about ±0.9.

**T2 slopes (all seasons).**

| Credit | Measured against | Slope (raw) |
| --- | --- | --- |
| Batter's raw residual per play | His runners' quality from other seasons | 1.36 (1.24–1.48) |
| Batter's raw residual per play | His runners' sprint speed | +0.0047 runs/play per ft/s (0.0040–0.0055); 2,058 batter-seasons 2016+ |
| Runner's raw residual | The batters behind him | 0.60 (0.55–0.65) |

- Credited slopes are (1−s) × raw for the batter and s × raw for the runner.
- Minimising total contamination, ((1−s)·c_B)² + (s·c_R)² in runs per play per SD of exposure, gives **s = 0.75 (0.70–0.79)**.
- A runner's own residual correlates 0.41 with his own sprint speed. A batter's correlates 0.07 with his.

**T1.**
- Runner role: mover/stayer 0.92 (0.73–1.10).
- Batter role: 0.67 (0.44–0.92); part of it stays with the team (his runners).
- Combined credit:

| s | stayer r | mover r | ratio |
| --- | --- | --- | --- |
| 0 | 0.245 | 0.147 | 0.62 (0.43–0.83) |
| 0.5 | 0.286 | 0.193 | 0.70 |
| 0.75 | 0.314 | 0.240 | 0.80 (0.64–0.99) |
| 1 | 0.316 | 0.256 | 0.85 (0.69–1.04) |
| slot | 0.317 | 0.257 | 0.85 |

**T3.** Partial r is 0.04 at s=0 down to −0.03 at s=1 in the fit period, and 0.04 down to −0.00 in the test period. Every interval overlaps. There is no power: a team's year-to-year advancement residual is mostly noise.

### B. Forced errors (offence)

**Events.** 43,304 reached-on-error events and 99,914 player rows on error plays.

**Two pieces.**
- ROE gain: the expected value of the ROE minus the expected value of the out a clean play would have been, in the same state.
- Error-play residual: shared by the runners on, or the batter's own if the bases were empty.

**Allocations.** The player gets s; the rest is spread over the lineup by plate appearances. Tried: (1, 1), (.5, .5), (0, 0), ROE own / error team, ROE team / error own.

| T1 (pairs: 3,929 stayers, 1,182 movers) | mover/stayer cov | interval |
| --- | --- | --- |
| own ROE gain per PA | 1.31 | 0.66–2.26 (r .09 / .11) |
| ROE per ground ball | 1.54 | 0.86–2.52 |
| own error-play residual per opportunity | 1.20 | 0.96–1.58 (r .23 / .26) |
| credited, all own (1,1) | 1.04 | 0.71–1.46 |
| credited, all spread (0,0) | −0.19 | −0.55–0.11 (mover r −0.03) |

- Both pieces track the player's own sprint speed: r 0.16 for ROE gain, 0.33 for the error residual.
- True spread: ROE gain about ±0.7 runs a season, error residual about ±0.5.
- T3: no power (partial r −0.04 to +0.08 everywhere).

**Verdict.** This is the player's, and it travels. Treating it as team luck produces credit that does not follow anyone.

### C. Pitcher vs fielders (φ)

**Data.** 3.33 M balls in play, not counting pitchers batting.

**Pot.** The value beyond the usual for the batted-ball type in that base-out state, centred by season.

**Allocation**, as the prior builds it [read: poc/war/assemble.py lines 250–256]:
- Pitcher: his own pot − φ × his balls in play × the team's pot rate. He keeps his difference from his staff in full, plus (1−φ) of the team's level.
- Fielders: φ × the team's pot, spread by plays-made rating plus an even share of the rest.

Tried: φ = 0, 0.1, …, 1; the prior 0.465; the joint φ (both kinds); and φ by type.

**T2 invariance, the identifying test.**
- Regress a pitcher's credited pot per ball in play on D_other: the pot rate of his staff-mates' balls in play, same team and season. That measures the fielders and park behind him without using his balls.
- The credited slope is linear in φ. It falls from +0.51 at φ=0 to −0.44 at φ=1. A movers-only change version gives the same line.

| period | φ with zero slope | 90% interval | pitcher-seasons |
| --- | --- | --- | --- |
| 1998–2014 (fit) | **0.55** | 0.50–0.60 | 5,166 |
| 2015–2025 (test) | **0.49** | 0.41–0.57 | 2,794 |

At the prior 0.465 the slope is +0.066 (0.03–0.10): 7% of the defence behind him still lands on the pitcher. φ = 1 or 0 misassigns about half.

**Mirror test.**
- The team fielders' credit regressed on their staff's quality from other seasons has slope 0.69 × φ. It is zero only at φ = 0.
- No constant φ clears both sides. The two pull against each other, and the pitcher-side zero is the stated rule.
- Individual plays-made ratings, which involve no φ, carry their staff's quality: 0.52 (0.42–0.63) per run/BIP. That is about 0.8 runs a season per SD of staff quality for a regular (340 chances).

**Joint model** (pitcher + seven player-at-position fielder effects + park, play level).

| | fit 1998–2014 | test 2015–2025 |
| --- | --- | --- |
| pitcher SD per BIP | 0.0075 (r 0.10) | 0.0065 |
| team defence SD per BIP | 0.0064 (r 0.34) | 0.0072 |
| staff-mean SD per BIP | 0.0052 | 0.0027 |
| φ vs individual pitcher (phi.py's form) | 0.43 (0.33–0.52) | 0.55 (0.40–0.72) |
| φ vs staff mean (matches the allocation) | 0.60 (0.52–0.66) | 0.87 (0.79–0.94) |

- The staff-level ratio is the one that matches this allocation, because each pitcher keeps his own difference from his staff.
- It is unstable between periods. Plausibly team positioning and shifts grew after 2015 [memory], but I cannot show the cause.
- By type, fit period, staff-level: grounders 0.62, flies 0.89, liners 0.85. Per-pitcher form: 0.35, 0.39, 0.62.
- Fed back as an allocation, the by-type split over-corrects: slope −0.22 (−0.26 to −0.18).

**T1.**
- Pitcher credit: mover/stayer goes from 0.45 at φ=0 to about 0.6 at φ ≥ 0.6. The intervals are huge (≈0.0–1.4), so this is uninformative.
- Raw road-only pot: 0.27 (−0.8–1.9).
- Fielder tz per chance: 0.79 (0.57–1.02), so it mostly travels.
- Fielder full credit at φ=1 (tz + even share of the rest): 0.63 (0.42–0.85). The even-share part does not travel.

**T3.** Partial r rises with φ in the fit period (0.06 at φ=0 to 0.14 at φ=1, CIs ±0.07). In the test period it is −0.05 to −0.02 with intervals ±0.10. There is no out-of-sample power.

### D/E. Pitcher vs catcher

**Opportunities.**
- Steals, caught stealing and pickoffs: a plate appearance with a runner on first or second and the base ahead open.
- WP/PB: a plate appearance with a runner on.
- K/BB: plate appearances against non-pitchers, intentional walks excluded.

**Allocations.** Catcher share s = 0, 0.1, …, 1; `wowy_k`; `joint`; and `label` for WP/PB.
- `wowy_k`: the catcher gets k × (his cell's rate − the same pitcher's rate with his other catchers that season) × opportunities.
- `label`: the scorer's wild-pitch / passed-ball call, which is what the prior uses [read: poc/war/credit.py].

**Joint model** (context = team-season). 1,176 pitchers and 219 catchers in the fit period with enough opportunities in both halves.

| component | catcher share fit | test | no-context fit | pitcher SD | catcher SD | ≈ runs/season, regular catcher |
| --- | --- | --- | --- | --- | --- | --- |
| SB+CS | 0.40 (0.28–0.51) | 0.36 (0.23–0.48) | 0.34 | 0.0024/opp | 0.0019/opp | ±1.9 |
| pickoffs | 0.11 (0.02–0.21) | 0.12 (0–0.44) | 0.06 | 0.0011 | 0.0004 | ±0.4 |
| SB+CS+PK | 0.32 (0.20–0.43) | 0.27 (0.12–0.39) | 0.30 | 0.0029 | 0.0020 | ±2.0 |
| WP+PB | 0.15 (0.09–0.20) | 0.17 (0.09–0.25) | 0.22 | 0.0026 | 0.0011 | ±1.4 |
| K/BB | 0.14 (0.12–0.17) | 0.11 (0.09–0.12) | 0.23 | 0.0146/PA | 0.0059/PA | ±16 (doubtful) |

Without the context block, catchers soak up their team's context: for K/BB, 0.23 against 0.14.

**T1, raw rate per role.**

| | pitcher mover/stayer | catcher mover/stayer | catcher WOWY mover/stayer |
| --- | --- | --- | --- |
| steals | 1.18 (0.76–1.79) | 0.92 (0.50–1.40) | 1.40 (0.74–2.36) |
| WP+PB | 0.79 (0.58–1.09) | 0.60 (0.35–0.90) | 0.29 (−0.7–1.9) |
| K/BB | 0.81 (0.72–0.90) | 0.22 (0.06–0.37) | 0.75 (0.23–1.35) |

**T2 slopes.**
- Pitcher quality is his raw rate in other seasons. Catcher quality is his WOWY rate in other seasons, because his raw rate is mostly his staff's.
- Every constant share leaves one side dependent on the other.
- For steals, WOWY clears both sides (0.07 and −0.06, both inside zero).
- For WP+PB and K/BB, WOWY clears the catcher side only. The pitcher side stays 0.28 and 0.14.

**T3, partial r.**
- Steals: the fit period peaks at s = 0.8–1.0 (0.14) and the test period at s = 0.3–0.4 or joint (0.094). Every difference from s = 0.5 is inside ±0.05.
- Pickoffs: the test period favours s ≤ 0.1, by +0.06 over s = 0.5, with an interval that just touches 0.
- WP+PB: the fit period favours s = 0.5 over the label (−0.072, −0.13 to −0.01). The test period favours s = 0.2–0.3, WOWY or joint over the label by about 0.03, not significant.
- K/BB: the only component with power. s = 0.1–0.2 and joint (0.48) beat s = 0.5 by +0.11 (0.03–0.19) in the test period. They do not beat s = 0 (0.47). WOWY allocations do worse (0.30–0.40), because within-season WOWY is noisy.

### Where the prior report's "makes no difference" was wrong, and where the data cannot tell

- **Wrong (it matters who gets it):**
  - φ: pitchers carry +0.51 or −0.44 of each run of defence behind them at φ = 0 or 1.
  - Batter vs runner: the runner trait is ±2 runs a season and travels. Giving it to the batter (s = 0) leaves credit that travels worse, and puts the runners' speed on the batter.
  - Forced errors: spread as team luck, the credit does not follow anyone.
  - Steals: the catcher share is not 0.5, and pickoffs are the pitcher's.
  - Each of these is a player-level difference of 1–3 runs a season for regulars. A team-total test can never show it.
- **Data cannot tell:**
  - φ between about 0.45 and 0.6;
  - runner share between 0.75 and 1;
  - φ by batted-ball type;
  - the steals share anywhere in 0.3–0.5 by roster change;
  - the size of the catcher K/BB effect;
  - every roster-change (T3) comparison except K/BB.

## Threats

- **Context leaking into players.**
  - The context block uses the team-season for A, D and E and the park only for C. In C, a team-season positioning effect (shifts) can load onto fielders who stayed, which pushes the joint φ up. That may explain the 0.87 in the test period.
  - The slope test treats the park behind a pitcher as "defence". Park should come out separately (the prior books it elsewhere), so the φ that zeroes the slope may be slightly high.
  - Staff-mates who resemble each other (an organisation that collects ground-ball pitchers) also push φ0 up. Both biases point the same way: the true φ is at or below 0.55.
- **Career-constant effects.** The joint models assume a player's effect is fixed within a 17- or 11-season period. Ageing (runners slowing, catchers' arms) adds noise and may tilt shares toward the side with shorter careers.
- **K/BB catcher size.** About ±16 runs a season is roughly double what I recall for published framing estimates [memory]. Non-random pairing within team-seasons (personal catchers, backups in day games or against weak lineups) could inflate it. Trust its existence, not its size.
- **T3 design.**
  - Projections use raw, unshrunk rates of the season before, so the scores also reward allocations with less noise. Plain correlation also rewards giving credit to players who see every team play. I added the partial correlation given the team's prior rate for that reason; it does not fully remove the noise effect.
  - A dedicated position-level "fielder joins" test and an "opposing errors with this runner on" test were folded into the team projection and into T1 movers, not built separately.
- **Multiple comparisons.** About 98 allocation-by-test cells. Fit-period "best" picks often flipped in the test period (steals, pickoffs, K/BB). Only out-of-sample agreements are claimed.
- **Coding risks.**
  - The usual-value tables pool all seasons, including test years. They are expectations, as in the prior study, but they are not strictly held out.
  - In A, error plays are excluded and go to B, so A and B are disjoint. The non-PA running events (wild pitches, balks) live in D and E.
  - The fielder ratings and their balls-on-field counts come from the prior's `credit/fld.parquet`. Its balls-on-field count includes balls hit by pitchers batting, which I rescaled crudely in T3.
  - 2020 is excluded from fits and scored seasons. 2021 is projected from 2020 rates.
- **Double counting.** None added. Every allocation tested only moves credit between players named on the same play, or within a team.

## Next

- **Adopt for the carry-forward version:** runner share 0.75 on advancement; φ ≈ 0.5 (keep 0.465 or move to 0.5); steals catcher share 0.4; pickoffs to the pitcher; pool WP+PB with catcher share 0.2.
- **Steals: try WOWY.** It is the only form that passed both invariance checks. Next, test a season-level shrunk WOWY for WP+PB and K/BB, where within-season WOWY was too noisy.
- **Fielder contamination needs ball locations.** Fix the individual fielders' staff contamination with Retrosheet `loc` or the Statcast hit coordinates (the pitch-level download). Rate each fielder on balls in his zone, by batted-ball quality, then re-run C's mirror test.
- **K/BB catcher size:** re-estimate with Statcast called-pitch location for 2021–2025 (a direct framing model) and compare it with this joint-model size.
- **Fix T3's power:** shrink the prior rates by their reliability, or use career rates, and add a position-level fielder-replacement test on the outs at that position.

## Files

- `build.py`: per-play extraction for every split, writing to `scratch/`.
- `lib.py`: the three instruments and the bootstrap.
- `split_ab.py`, `split_c.py`, `c_extra.py`, `split_de.py`: the tests for each split.
- `results/*.json`: every number above.

To reproduce, from the worktree root:

```
python3 -I poc/value-discovery/agents/follow-value/build.py
python3 -I poc/value-discovery/agents/follow-value/split_ab.py
python3 -I poc/value-discovery/agents/follow-value/split_c.py
python3 -I poc/value-discovery/agents/follow-value/c_extra.py
python3 -I poc/value-discovery/agents/follow-value/split_de.py
```

All bootstrap seeds are fixed in `lib.py`.
