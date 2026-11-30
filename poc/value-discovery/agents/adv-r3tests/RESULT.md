# Adversarial check of r3-test-choices, r3-test-fit, r3-test-shape

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

Scripts, run from the worktree root under `nice -n 19` (each under 10 minutes, under 2 GB): `ibb_check.py`, `power_check.py`, `fit_style_null.py`, `shape_check.py`, `exch_coast_check.py`. Every number is in `results/*.json`. Seed 20261130. I wrote all of the analysis code myself. I did not run the targets' scripts. Inputs: the prior study's processed events (`$WARDATA/events`), war-v2's own `build` (imported read-only; it is the credit source the assignment names), the per-stint team targets cached by r3-test-shape from target-principles, and the U residual and style rates from r3-test-fit's and outliers' scratch tables.

## Summary (max 250 words; the lead reads this first)

The headline numbers reproduce. Three of the readings built on them do not survive.

- **Intentional walk (choices): weakened.** Mine: credit 0.178 / 0.183 / 0.215 runs per walk (1998-2014 / 2015-21 / 2022-25), own bat 0.021 / 0.013 / 0.021. The DH difference in differences matches exactly: −0.0133 (−0.0163, −0.0104). But the average own-bat value of 0.02 is mostly weak hitters. For hitters walked on purpose 10+ times it is 0.06 to 0.07. Judge's 2025 gift falls from 4.6 to 3.4-4.2 runs. Under their own rule about 93% of the gift stays with the hitter, so what really moves is the pitcher's charge. The slot-8 effect is history (NL and AL now equal). The walk gift itself is still there today: 17 walks a team-season, 0.19 runs each.
- **Holding runners and the third-base coach: underpowered.** Power to detect the fit-era double-play effect was 54%. Power to detect a coach who carries the whole repeatable club effect was 44%.
- **Fit (K1, K2): bounds, not nulls.** Power at the proposer's 0.5-run bar was 30% (K2). At BaseRuns' own built-in size it was 6-11% (K1). The style lead: 43.5% in sample (permutation p 0.0005), but 16% on held-out seasons (p 0.14).
- **Team win curve (shape): number confirmed, meaning overturned.** I get 24.2%, 4.90 → 4.18, and a top tenth of −0.19. Two other numbers explain it. A credit-free estimator, built only from each team's game-by-game runs, removes 24.5%. Of the curve's share, 19 points come from which games the runs fell in, and that repeats at r 0.07. It is game-timing luck, not value.

## Verdict table

| Claim (target) | Grade | One-line evidence (mine vs theirs) |
| --- | --- | --- |
| C-1b IBB: table pays 0.17-0.19, own bat 0.02, gift 0.15-0.17 per walk | confirmed on average; **weakened** for the hitters who hold the gift | Credit 0.178 / 0.183 (theirs 0.171 / 0.186); own bat priced by his outcome mix 0.021 / 0.013, situational 0.025 / 0.023. 10+ IBB hitters: own bat 0.057-0.072, gift 0.115-0.145 |
| C-1b "up to 4.8 runs; Judge 2025 4.6 of 8.3" | **weakened** | Judge 2025: credit 8.46, own bat 5.11 (mix) → gift 3.35; situational 4.15. Largest gift season 5.6 (Bonds 2006), not 4.8 |
| C-1f realized cost ~0.08-0.09; later hitters debited ~0.10 | confirmed | Realized 0.093 / 0.085 / 0.091; later plays of the inning −0.084 / −0.098 / −0.123 |
| C conservation of the walk split | confirmed with a caveat | Table identity holds (per half inning, Σdre = runs − RE at start; mean gap 0.001, 0.5% of half innings off: extra-inning and data quirks). The split conserves only if the "context" (on-deck) part is booked on a team line |
| C-1c DiD slot 8, 2021 vs 2022: −0.0133 (−0.0169, −0.0104) | **confirmed** | −0.0133 (−0.0163, −0.0104); 2018-19+21 vs 2022-23 −0.0150 (theirs −0.0150); rule-based treatment −0.0154; slot-6 placebo −0.0031 (theirs −0.0031); slot 9 −0.0014 |
| C era scope | added | Slot-8 ordered walks per 100 PA, NL / AL: 1.51 / 0.24 (2021), 0.13 / 0.18 (2022), 0.10 / 0.08 (2025): the 8-hole part is **historical only**. The gift itself remains: 16.8 walks a team-season in 2022-25, table cost 3.6 runs, realized 1.5, hitter-season SD 0.47 runs |
| C-3 holding runners buys DPs: "refuted held out" | **weakened** to "refuted at the proposer's size, underpowered at the fit-era size" | Test-era SE 0.068. Power: 54% at the fit-era −0.141; 100% at r3-social's 4-point quartile gap. Detectable at 80%: 0.76 DP points per SD of hold. Test era straddles the 2023 pickoff limits (no era split given) |
| C-4 coach: "inconclusive, leaning refuted" | **weakened**: inconclusive, no lean | Follows-the-coach SE 0.10. Power 44% if the coach carries all of the same-coach repeatability (r 0.16). Same-minus-changed contrast: power 53%. The real argument is the size bound (≤1.7 runs), not the test |
| C-1a, C-2 (on-deck gap, infield in) | could not check | Not re-derived |
| F-K2 staff fit "refuted (material)" | **weakened**: excluded only above about 1 run SD | Power at the protocol's 0.5-run team-season SD: Statcast grounders 30%, Retrosheet fit 46%, Retrosheet held out 22%; 80% power at 0.98 / 0.76 / 1.18 runs. Fly balls 79%. Retrosheet fit era clears zero at 0.59 runs SD (negative sign), so by the protocol's letter that arm is not refuted. Still under 0.1 wins |
| F-K1 lineup complementarity "null confirmed" | **weakened**: a bound, not a null | My build: −0.73 (SE 0.94) fit, +1.48 (SE 1.31) held out (theirs −0.57, +0.23). Planted effect detection: 0.5 runs per SD² 10% / 6%; 2 runs 56% / 36%; 3 runs 90% / 63%. Cannot tell zero from BaseRuns' +0.4 to +0.6 |
| F-K5 workload positional | could not check (plausible) | A size calculation, not a test; the protocol's diagnostic was skipped with a stated reason |
| F franchise piece 0.28 wins SD | confirmed | τ² of U 0.0803 → SD 0.283 |
| F style lead "43% (16, 94)" | **weakened** | Replicated 0.435. Permutation null (franchises swap whole style series): median 0.06, p95 0.23, p 0.0005. **Held-out seasons only: 0.16, null p 0.14.** Double plays allowed alone 0.23. In-sample association, not replicated |
| S team curve: 24% of var(actual − N0), 4.90 → 4.17, top tenth −3.4 → −0.2 | numbers **confirmed**; reading as value **overturned** | 22.7% / 24.2%; RMSE 4.896 → 4.176; top −0.19, bottom −2.22; slope 1.055; my v2 team totals equal theirs to 1e-14. Credit-free run-distribution estimator: 26.0% / 24.5%, RMSE vs actual 3.83. Pairing part alone 21.8% / 19.2%, year to year r 0.07 |
| S coasting −0.005 per PA, both eras | fit **confirmed**; held out **weakened** | Fit −0.0053 (−0.0085, −0.0025). Held out, their position-player rule: −0.0020 (−0.0057, +0.0016) against their −0.0050 (−0.0080, −0.0009). "Tiny" is confirmed either way. Tied late: mine +0.002, theirs +0.010: not reproduced |
| S exchange rates HR 10.8, walk 11.1 | direction confirmed; gap halves | HR 10.91, walk 11.06, gap −0.15 (jackknife SE 0.035) against their −0.32. "Immaterial" confirmed |

## Details

### 1. r3-test-choices: the intentional walk

**Rebuild.** I used the prior study's events and its run table (`dre`), not their slim tables. That gives 20,849 / 5,237 / 2,014 ordered walks in 1998-2014 / 2015-2021 / 2022-2025, the same count as theirs in the fit seasons. I built three counterfactuals for "his own bat":
- **K_rate:** his season RE24 per non-intentional PA.
- **K_mix:** his outcome mix (HR, 3B, 2B, 1B, BB, HBP, ROE, K, DP, other out) priced at the league's mean value of each outcome in that season and base-out state.
- **K_sit:** what he actually earned when pitched to in first-base-open, runner-in-scoring-position states, above the state means. This includes being pitched around. It is shrunk with 50 PA, a constant declared before the run.

| per walk, runs | 1998-2014 | 2015-2021 | 2022-2025 |
| --- | --- | --- | --- |
| Table credit | 0.178 | 0.183 | 0.215 |
| Own bat, K_mix / K_sit | 0.021 / 0.025 | 0.013 / 0.023 | 0.021 / 0.031 |
| Gift vs K_mix | 0.156 | 0.170 | 0.194 |
| Hitters with 10+ IBB that season: own bat K_mix / gift | 0.068 / 0.115 | 0.057 / 0.129 | 0.072 / 0.144 |
| Realized (runs from the walk on, above the pre-walk table) | 0.093 | 0.085 | 0.091 |

**Is "his own bat is worth 0.02" a fair counterfactual?** Their method is fair in kind: it uses the hitter's own rate, not an average PA. But the 0.02 is a league average, and it is pulled down by weak hitters walked ahead of the pitcher (14% to 19% of walks before 2022). The players with large gifts are feared hitters, and their own bat in those states is worth 0.06 to 0.07 per walk (Judge 2025: 0.14). Their state scaling (a fitted slope × raw rate) gives Judge 3.75 runs of own bat. Pricing his outcome mix in each state gives 5.11. So the gift headline is overstated for exactly the players it names:
- Judge 2025: 4.57 (theirs) → 3.35 (mix) or 4.15 (situational).
- By K_mix the largest gift season is Bonds 2006, 5.6, not Ichiro 2002, 4.8.
- The hitter-season SD barely changes: 0.58 / 0.50 / 0.47 against their 0.56 / 0.48.

**Conservation.**
- The run table itself conserves (identity above).
- Their rule moves "respect" plus the on-deck part off the pitcher and onto a manager line. On the defence that adds up exactly.
- On the batting side the hitter keeps "respect", which is 93% of the gift on their own estimate. The on-deck part is "neutralised like a park". That conserves only if a team context line holds it. Otherwise it leaks out of the team total (small: 6-7% of the gift before 2022, about 0 after).
- The real consequence is therefore a **pitcher-to-manager move** (relief SD 0.29-0.40 runs a season), not a hitter change. Verdict 1b's "mostly not the hitter's" contradicts the rule they propose. The owner's question about where "respect" goes is the right one to ask.

**DiD and era.**
- Reproduced to the fourth decimal (table above).
- A rule-based treatment gives −0.0154 (−0.0183, −0.0126). Here the treated PAs are games in which that team's pitcher batted, so AL teams in NL parks in 2021 count as treated.
- Since 2022, slot 8 in the NL draws ordered walks at the AL rate (0.10-0.26 per 100 PA), so the 8-hole gift is historical only (owner: "The 8th batter no longer bats in front of the pitcher anymore").
- What remains today is the respect gift: 0.19 runs a walk, about 17 walks a team-season.

**Holding runners.**
- Their test-era interval (−0.167, +0.100) means SE 0.068.
- The test detects the proposer's claimed 4-point quartile gap (−0.39 per unit of hold) with certainty, so that claim is refuted.
- It had only 54% power for the fit-era effect (−0.141), so it cannot refute that.
- Honest label: "refuted at the proposed size; effects under about 0.8 DP points per SD of hold cannot be excluded" (about 0.13 runs SD a pitcher-season, which they already called negligible).
- Their test era also straddles the 2023 pickoff limits and bigger bases, which change holding. No era split was given.

**Coach.**
- Follows-the-coach r 0.11 (−0.08, 0.31) on 124 club pairs.
- Suppose the coach caused all the same-coach repeatability (r 0.16). The test would detect that 44% of the time (5,000 simulations). The same-versus-changed contrast would detect it 53% of the time.
- "Leaning refuted" is not earned by the test. The size bound (≤1.7 runs a team-season) is the better argument, and it stands.

### 2. r3-test-fit

**Power (planted effects).**
- **K2 (parametric from their intervals).** The Statcast grounder SD scales linearly with the coefficient (0.15 runs at +0.0026; their interval's ends map to 0.02 and 0.82). The protocol's 0.5-run bar is a coefficient of 0.0087 against an SE of 0.0061, so power is 30%. 80% power needs 0.98 runs. Retrosheet grounders: 46% (fit) and 22% (held out).
- **K1 (real-data simulation, own build).** I made team-season D (runs beyond event-class linear weights) and on-base and isolated-power z-scores. I removed the observed product slope, planted β, resampled team-seasons 1,000 times and used a robust SE:

| planted β, runs per SD² | 0.5 | 1 | 2 | 3 | 5 |
| --- | --- | --- | --- | --- | --- |
| detected, fit (510 team-seasons) | 10% | 20% | 56% | 90% | 100% |
| detected, held out (300) | 6% | 13% | 36% | 63% | 98% |

So "real runs show none beyond BaseRuns' small built-in amount" holds only as "no interaction above about 3 runs per SD² (0.3 wins)". The test cannot separate zero from BaseRuns' +0.4 to +0.6. Their own text says the intervals "contain" it. The verdict cell overstates it.

**Style lead (forking paths).** `fit_style_null.py` reproduces 0.435 with my own variance-components code.
- **Null (a), franchise permutation.** Each franchise takes another's whole style series, which keeps persistence, the correlation between the five rates, and season alignment. Median 0.06, p95 0.23, p99 0.32. Observed p = 0.0005. Given these five rates, it is not a chance fit in sample.
- **Held out.** Slopes fitted on 1998-2014, franchise share measured on 2015-2025 only: **0.16**, null p 0.14.
- **Concentration.** Double plays allowed alone give 0.23.
- **Reading.** It was found after the fact, two sets were tried, it fails held out, and it rests on one rate that BaseRuns+ prices (the double-play mirror). It is a target-arithmetic lead, as they themselves suspected, not a 43% explanation.

### 3. r3-test-shape: the team-game win curve

**Reproduction.** I built team-game credit with war-v2's `build` at (season, game, team), set c = offence + fielding + pitching, and took the rest of the game (margin − c) from 1998-2014 games only, scaled by √(runs per game). Their v2 team totals match mine to 1e-14. My curve and sums are my own code.

| | 1998-2014 | 2015-2025 ex 2020 |
| --- | --- | --- |
| share of var(actual − N0) removed, slope 1 | 22.7% (theirs 22.7) | 24.2% (theirs 24.1) |
| RMSE vs actual, v2 → v2 + curve | 4.457 → 4.017 | 4.896 → 4.176 (−0.72; −1.01, −0.40) |
| RMSE vs N0 / N2x with curve | 3.60 / 2.88 | 3.60 / 2.73 |
| top tenth / bottom tenth, actual − pred | −0.32 / −1.11 | −0.19 / −2.22 (v2 alone −3.36) |
| calibration slope | 1.093 | 1.055 |

**Is it more than the game-by-game run distribution?** No.
- **RDIST.** For each team-season, the chance that its runs scored in one random game beat its runs allowed in another random game. It uses no player credit, no pairing and no fitting. It removes **26.0% / 24.5%** of var(actual − N0) on its own (corr 0.52 / 0.51), and its RMSE against actual wins is 3.62 / 3.83, better than the curve. Its correlation with the curve term is 0.61 held out.
- **Decomposition of the curve term.** The *distribution part* applies the curve to every pairing of the team's offence credit in one game with its run-prevention credit in another. It removes 2% / 3% (year to year r 0.40). The *pairing part*, which game each side's credit fell in, removes 21.8% / 19.2% on its own, with **year to year r 0.07**.
- **A cruder rule.** Counting each game with positive credit as a win removes 3% (fit) and 15% (held out): unstable.

**Owner's rules.**
- The whole gain sits in the luck layer the owner said single-team actual wins carry ("Real wins only when pooled"; graded against both since). It costs +0.72 against both neutral targets.
- What drives it is which games the runs happened to fall in. That does not repeat, so it is reflective accounting of timing, not an undiscovered value source.
- No player can own it without depending on teammates. Their own Aumann-Shapley split travels worse with movers (0.22) than stayers (0.37).
- Recommendation: a descriptive "how the wins fell" team line is fine. It should not be called value, and it should not go into WAR or a player ledger.

**Coasting and exchange rates.**
- **Coasting**, with batter-season and pitcher-season effects (5 alternating sweeps, shrinkage 150 PA), measured as the residual up 6+ in innings 7+ minus all PAs:
  - Fit era −0.0053 (−0.0085, −0.0025): confirmed.
  - Held out with their position-player rule (5,786 PAs removed; theirs 6,024): −0.0020 (−0.0057, +0.0016). With a looser rule −0.0007. Theirs: −0.0050.
  - So "replicates at the same size" does not survive a second implementation, though "under 1 run a team-season" does.
  - Against other late PAs only, the held-out contrast is +0.001 to +0.003. Their +0.010 tied-late effect is +0.002 in mine, so it is likely a model artefact.
- **Exchange rates, 1998-2014** (each event's gain over a non-strikeout out in the same inning × half × lead × base-out cell, weighted by event counts): HR 10.91, 3B 11.03, 2B 11.31, 1B 10.96, walk/HBP 11.06 runs per win. HR minus walk −0.15 (SE 0.035) against their −0.32. The order changes with design. Both agree it is far under a run a season.

## Threats

- **Shared inputs.** I used the prior study's run table and win expectancy (`dre`, `dwe`) and war-v2's `build`. A bug there would hit both of us. The targets are target-principles' per-stint table as cached by r3-test-shape (checked: actual wins from my own game table match it to 1e-14).
- **K2 power is parametric.** I did not rebuild their Statcast or OAA pipeline. Planted-effect detection is simulated from their standard errors. That is exact for a normal estimator but inherits any error in their intervals.
- **Counterfactual choice for the walk.** K_mix ignores pitch-around walks when he is pitched to. K_sit includes them but is noisy (shrunk 50 PA). The truth for feared hitters likely lies between, so the gift is overstated by about 10% to 25% for them, not wrong in kind.
- **The RDIST comparison** uses actual runs (sequencing included). It shows the information is available without any credit. It is not a candidate WAR.
- **Coasting baseline.** My contrast (cell minus all PAs) is not identical to their lead × inning cell model with an interaction term. The difference is the point: the held-out sign depends on implementation.
- **Multiple comparisons here.** I ran 5 scripts and about 40 reported statistics, with no tuning on held-out seasons. The style null is the only test whose verdict hinges on a p-value. It used 2,000 permutations.

## Next

1. Before the walk split goes into WAR, re-price "his own bat" by his state-priced outcome mix (or the situational version). Put the decision to the owner as a pitcher-to-manager move. The hitters barely change.
2. Relabel K1, K2, hold and coach as bounds with their minimum detectable effects (table above), not as nulls.
3. Record the team win curve as a descriptive team line ("how the wins fell into games"). It is mostly pairing luck (r 0.07) and is matched by a credit-free run-distribution estimator.
4. If the style lead is pursued, recompute U with an exact double-play mirror first. Held out it is 16%.
5. Re-run coasting with a pre-registered single specification on 2026 before quoting −0.005 as replicated.
