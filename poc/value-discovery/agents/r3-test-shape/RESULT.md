# Round-3 tests B: the shape of production, coasting, and what a run is worth

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711. Pitch-level data: Baseball Savant public search exports (MLB Advanced Media).

## Summary (max 250 words; the lead reads this first)

Built on WAR v2's player-game credit; everything fitted on 1998-2014, scored per stint on 2015-2025 without 2020 against actual wins, N0 and N2x.

- **Game shape, player by player, is real but tiny and does not explain the luck layer.** A starter's pure lumpiness (same season total, spread differently over starts) has SD 0.12 wins a season and barely repeats (odd/even r 0.07). Summed to teams it removes 0.5% of the actual-minus-Pythagorean variance. Other roles: smaller.
- **The game-shape that matters is the team's.** Pricing each team-game's whole credit through a win curve (a win counts once) removes **24%** of the actual-minus-Pythagorean variance held out and cuts the miss against actual wins 4.90 → 4.17 (−0.72; −1.01 to −0.45). It removes the top-tenth over-credit (−3.4 → −0.2 wins) but overshoots (slope 1.06). Any player split depends on teammates.
- **Aces lose a little in a support-neutral game pricing** ("quality curvature", SD 0.14 wins, repeats 0.45; Skubal −0.5 wins). Context-neutral; helps every target after 2015, only N2x before.
- **Coasting is small:** hitters up 6+ late do 0.005 runs per PA worse than expected (both eras, once position players pitching are removed), under 1 run a team-season. They swing slightly harder, not softer. Zeroing decided-game plays helps actual wins (−0.22) and hurts both neutral targets (+0.44 to +0.53).
- **Exchange rates barely differ:** home run 10.8, walk 11.1 runs per win; hitter premium SD 0.3 runs. Refuted as material.

The owner must rule on the team game curve and on decided-game discounting.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| FP1 starter game shape, pure lumpiness (ID), v2 credit | refuted as material; real only as a description | SD 0.12 wins per stint; odd/even r 0.07, year to year 0.11; held-out slope of (actual − N0) on it 1.02 (−0.61, 2.58), share of that variance removed 0.5%; RMSE vs actual −0.02 (−0.05, +0.01) |
| FP1 with sequencing kept (RE24 credit, as the probe) | inconclusive, leaning refuted | Held out: slope 1.15 (0.38, 1.96), 2.9% of the variance, RMSE vs actual −0.04 (−0.12, +0.04) but vs N0 +0.10 (+0.02, +0.17); fit era: corr 0.01, RMSE vs actual +0.09 (+0.03, +0.15) worse; odd/even r 0.01 |
| FP1 starter quality curvature (QC: support-neutral diminishing returns at his own rate) | supported as context-neutral re-pricing; owner to rule | SD 0.14 wins; corr with his credit −0.91; year to year 0.45. Held out: RMSE vs actual −0.08 (−0.12, −0.04), N0 −0.06 (−0.10, −0.01), N2x −0.16 (−0.20, −0.12), slope 0.912 → 0.934. Fit era: actual +0.01 (−0.02, +0.05), N2x −0.04 (−0.07, −0.01) |
| FP2 hitters' game lumpiness | refuted | ID SD 0.14 wins; odd/even −0.02, year to year 0.03; team sums do nothing (RMSE changes within ±0.04, intervals cover 0) |
| Bullpen (relievers') game shape | refuted | ID SD 0.06 wins; odd/even −0.01; team SD 0.18 wins, RMSE vs actual −0.01 (−0.03, +0.01) held out |
| K4 / team game shape ("one-win cap", the team ceiling) | supported as team-level value; not a player credit | Removes 22.7% (fit) and 24.1% (held out) of var(actual − N0); slope 0.85 (0.67, 1.03) held out; RMSE vs actual 4.90 → 4.17; vs N0 and N2x much worse (+0.72 to +0.75); top tenth −3.36 → −0.19, bottom +1.27 → −2.23 |
| K4 player split of team shape (Aumann-Shapley) | inconclusive; teammate-dependent | Conserves to 1e-4 wins per game; SD 0.74 wins per stint; year to year 0.37 for stayers vs 0.22 for movers |
| FP5 coasting, hitters up 6+ in innings 7+ (within-player, opponent-adjusted, interaction term) | supported, small | Fit −0.0052 (−0.0083, −0.0022) runs per PA; held out −0.0050 (−0.0080, −0.0009) with position players pitching removed (+0.0007 with them in); probe said −0.017 |
| FP5 coasting as behaviour (Statcast physical record, 2023-25) | refuted as "easing off" | Up 6+ late: bat speed +0.24 mph (+0.12, +0.37), zone swings +1.1 pp, exit velocity +0.73 mph; pitchers up 6+: +0.29 mph, zone +1.4 pp |
| FP5 treatment C1: decided-game baseline as a context | refuted | Team SD 0.10 wins; RMSE vs actual +0.02 (+0.01, +0.03) held out; slope 0.912 → 0.915; top tenth −3.36 → −3.27 |
| FP5 treatment C2: decided plays carry no wins (price refitted 1998-2014) | supported against actual wins only; owner to rule | Held out vs actual −0.22 (−0.40, −0.03), N0 +0.53 (+0.36, +0.70), N2x +0.44 (+0.28, +0.61); slope 0.912 → 0.945; top tenth −3.36 → −2.51 |
| FP3 event exchange rates | refuted as material (real but tiny) | HR 10.81, walk 11.13 runs per win (gap −0.32, −0.42 to −0.22); 1998-2005 interval reaches +0.01; hitter premium SD 0.30 runs, team SD 0.14 wins, no target improves |

## Details

### Shared machinery

- **Credit:** WAR v2's player-game rows (`agents/war-v2/v2.py`, `build` with the v2 configuration, imported read-only), split into offence, fielding and pitching runs above average per player per game. 1,908,506 player-games, 840 team-seasons. `base.py` caches them, with targets from target-principles' `ladder.py` (N0 = neutral PythagenPat on real runs; N2x = neutral BaseRuns+; actual wins per 162).
- **Per stint:** every team sum is a sum of that team's own games, so nothing a traded player earned elsewhere is counted (COMMON, owner rule on traded players).
- **Seasons:** fit 1998-2014 (510 team-seasons), test 2015-2025 without 2020 (300). Intervals are 2,000 bootstrap draws over team-seasons (seed 20261130) unless noted.
- **Variants tried:** idea 1: four channels plus a sequencing-kept starter variant, one robustness run with margins smoothed (Normal, SD 0.5 runs), the team-level curve, one player split of it. A first decomposition was discarded for a bug (residual pools not demeaned inside innings bins, which inflated both parts with opposite signs); the reported numbers are after the fix. Idea 2: four samples × two eras, with and without the interaction term, two treatments plus a refit-only control. Idea 3: one cell design, as declared in FP3's protocol.

### Idea 1: game shape (FP1, FP2, K4, R3A-12)

**Definition.** For a player's credit in one game, `c` runs, his game wins with average teammates are `V(c) = E[W(r + c)] − E[W(r)]`. Here `r` is "the rest of the game" (the final margin minus his own credit), drawn from all games of his channel in 1998-2014, scaled to each season's run level. `W(m) = clip((m + 1)/2, 0, 1)`: a win is 1, a tie is half (extra innings), a loss 0. This is support-neutral and opponent-neutral: average teammates, average opponent, average bullpen. Per stint, three sums:

- **G**, game wins: `Σ V(c_g)` over his games;
- **Q**, rate wins: the same, with each game given his stint rate × his own outs (or PA) that game;
- **E**, the same as Q, plus an ordinary league spread around his rate (residuals drawn from the same season and innings bin, demeaned).

Then **QC = E − Q** is *quality curvature*: what an ordinary spread costs at his rate. **ID = G − E** is *pure lumpiness*, how his actual spread differed from an ordinary one: the FP1 question. **Shape = G − Q = QC + ID.** Everything is centred to zero per league-season per out or PA (`shape.py`).

**Size and reliability** (`results/shape.json`):

| channel (stints) | SD shape | SD QC | SD ID | ID odd/even r (Spearman-Brown) | ID year to year | QC year to year |
| --- | --- | --- | --- | --- | --- | --- |
| starters, 20+ starts (3,186) | 0.21 | 0.14 | 0.12 | 0.07 (0.13) | 0.11 | 0.45 |
| starters, sequencing kept | 0.43 | 0.24 | 0.26 | 0.01 (0.02) | 0.10 | 0.35 |
| relievers, 40+ games (4,123) | 0.05 | 0.06 | 0.06 | −0.01 | 0.06 | 0.10 |
| hitters, 100+ games (6,134) | 0.08 | 0.14 | 0.14 | −0.02 | 0.03 | 0.10 |
| fielders, 100+ games (5,156) | 0.03 | 0.04 | 0.03 | 0.04 | 0.06 | 0.17 |

All in wins per stint. Multiply by about 10 for runs. Odd/even uses each half's own rate, so it is a true split-half reliability of a descriptive stat. It is not an attribution test.

- **QC is the curve's bend.** With average support, a pitcher who is already saving runs gains less from his great starts than he loses in his poor ones. So QC punishes aces and helps bad starters (corr −0.91 with his credit). It repeats because quality repeats. 2025, our stat: Tarik Skubal −0.54, Paul Skenes −0.45, Cristopher Sánchez −0.38; Jack Kochanowicz +0.23, Tyler Anderson +0.21.
- **ID is the FP1 idea, and it is small and mostly noise.** 5th to 95th percentile −0.18 to +0.22 wins. The probe's SD 0.36 used actual runs and an in-sample regression; with v2's sequencing-neutral credit it is a third of that. 2025: JP Sears +0.32, Shane Baz +0.30, Bryce Elder +0.29; Andre Pallante −0.20, Shane Smith −0.20, Kevin Gausman −0.19.
- **Hitters:** ID 2025 top Christian Walker +0.37, Francisco Lindor +0.35; bottom Dillon Dingler −0.31, TJ Friedl −0.31. Unreliable (r ≈ 0).
- The level term (the bend at his own rate with no spread, FP4-like) is under 0.035 wins SD everywhere: negligible.
- **Robustness:** with margins smoothed (`results/shape_smooth0.5.json`) the starter numbers barely move (held out, ID against actual wins −0.035 (−0.069, +0.001); QC −0.061 (−0.106, −0.016); team curve against actual wins 4.19 instead of 4.17). Hitters' QC changes sign in its team effect, so the hitter results are model-sensitive, on top of being small.

**Team accounting** (held out, 2015-2025 ex 2020; v2 alone: RMSE 4.896 actual, 2.848 N0, 2.016 N2x; slope 0.912):

| added to v2 | team SD (wins) | slope of (actual − N0) on it | share of var(actual − N0) removed | Δ RMSE actual | Δ RMSE N0 | Δ RMSE N2x |
| --- | --- | --- | --- | --- | --- | --- |
| starters ID | 0.30 | 1.02 (−0.61, 2.58) | 0.5% | −0.02 (−0.05, +0.01) | 0.00 (−0.04, +0.04) | −0.01 (−0.04, +0.02) |
| starters ID, sequencing kept | 0.67 | 1.15 (0.38, 1.96) | 2.9% | −0.04 (−0.12, +0.04) | +0.10 (+0.02, +0.17) | 0.00 (−0.08, +0.08) |
| starters QC | 0.40 | 1.28 (0.19, 2.45) | 1.3% | −0.08 (−0.12, −0.04) | −0.06 (−0.10, −0.01) | −0.16 (−0.20, −0.12) |
| all players ID + QC | 0.60 | 0.32 (−0.46, 1.06) | −0.6% | −0.05 (−0.10, +0.01) | −0.04 (−0.11, +0.03) | −0.06 (−0.12, −0.00) |
| **team ceiling** (team's game credit through the curve) | 2.31 | 0.85 (0.67, 1.03) | **24.1%** | **−0.72** (−1.01, −0.45) | +0.75 (+0.49, +1.00) | +0.72 (+0.47, +0.96) |

- **The actual-minus-N0 layer** has SD 4.2 wins (fit) and 4.4 (held out). Player game shapes explain essentially none of it in either era: fit-era shares are −2% to +0.4%.
- **The first-principles agent's refutation rules** were: held-out slope under 0.5 or its interval including zero, or no drop in the miss against actual wins. On v2 credit, starters' ID fails both. The sequencing-kept variant passes the slope rule and fails the miss rule, and in the fit era it is flat (corr 0.01) and makes the miss worse (+0.09). It is not a stable effect.
- **QC helps every target after 2015 but only N2x before** (fit era: actual +0.01, N2x −0.04, slope 0.991 → 1.015). It could be acting partly as a general shrink on the post-2015 over-spread (W14) rather than as curvature. It is pre-specified (nothing in it was fitted to wins), but the era split is a warning.
- **The team ceiling** (`shape.py`, `tw_check.py`) is the K4 question answered at team level. Its curve uses game margins from 1998-2014 only; in 2015-2025 it reads only that season's sequencing-neutral game credits.
  - Against actual wins it beats v2 in both eras: 4.46 → 4.02 fit, 4.90 → 4.17 held out. It also beats N0 itself, whose miss against actual wins is 4.4.
  - It is the "one win per game" cap by-quality found: top-tenth over-credit −3.36 → −0.19. It overshoots, though: slope 1.06 (1.01, 1.10) held out and 1.09 fit, bottom tenth +1.27 → −2.23. The rest-of-game noise contains sequencing, which over-compresses.
  - It is mostly a quality-shaped curve: corr −0.67 with v2's team wins. It repeats year to year only 0.23 at team level. 2025: Colorado +8.2 wins, Angels +6.0; Cubs −6.9, Yankees −6.5.
  - Summed player shapes correlate only 0.16 with it (0.30 smoothed). The win-curve value lives in how teammates' credits combine in each game, not in any one player's line against average support.
- **A player split of the team curve** (`shape_team.py`): Aumann-Shapley, which for a function of a sum is proportional, `c_i × f(C)/C`. It adds up to each team-game (largest error 1.2e-4 wins) and has SD 0.74 wins per stint. It travels worse with movers (year to year 0.22) than with stayers (0.37), as a teammate-dependent quantity should. Shown to size the question only. 2025: Shohei Ohtani +2.75, Paul Skenes +2.62, José Ramírez +2.08; Adolis García −1.94, Brandon Nimmo −1.87.

**Play-level check** (no physical measure exists for game shape). The only same-play record is the pitcher's own win value of plays (sum of `dwe`, which is context-ful). Against it, game wins G do slightly better than flat-rate wins: RMSE 0.98 against 1.06 wins per stint, corr 0.833 against 0.828. ID correlates 0.22 with (WPA − flat wins). This is weak evidence, and WPA carries leverage that support-neutral pricing deliberately drops.

**Arrieta 2015** (the owner's example). 33 starts, +42.1 runs above average. Flat-rate wins 4.76; game wins 4.50, so QC −0.39 and ID −0.23. His actual WPA was 6.10 (leverage and sequencing included). Game pricing shows his season as it happened, start by start, with no half-season carry-over. It says his dominance bought slightly *fewer* support-neutral wins than a flat rate pays, because many of his starts were wins already.

**Conservation.**
- Player shape is not a move between teammates. It re-prices each player's run-to-win step, and the league sum is set to zero per season. Adding it changes team totals (SD 0.3 to 0.6 wins), and the wins come from nobody: they turn the team's run-to-win step, now booked as "luck", into player credit.
- The team ceiling is a team quantity. Splitting it conserves within the team-game exactly, but the split depends on teammates.
- Nothing here is double counted with v2: v2's linear credit is unchanged, and each shape term is a difference from it.

### Idea 2: coasting and decided games (FP5)

**Definitions.**
- Run value per PA = the league-season linear weight of the event (mean `dre` of its class), intentional walks dropped.
- *Decided* = batting team's win expectancy before the PA ≥ .97 or ≤ .03 (prior study's table, which uses the game state, never the final result).
- Model: run value = batter-season + pitcher-season + platoon + home + g × (batter × pitcher) + lead-bin × inning-group cell. Ridge alternating least squares, λ 150 PA, `coast.py`.
- Position players pitching: pitcher-season with ≤ 20% of games as a pitcher and 20+ other games.
- Bootstrap: 400 draws over games of the cell residuals, with player effects held fixed, so too narrow by the player-effect noise.

**Size.** Decided PAs are 6.3% ahead plus 6.3% behind (6.6% and 6.4% after 2015). They carry 12.6 to 13.0% of all absolute batting credit. A team-season's net decided-state runs (scored minus allowed) have SD 20.2 runs, and correlate 0.61 with team quality: good teams pile up credit in decided games. 2025, 400+ PA, our own linear weights:

- most runs above average in decided states: Aaron Judge +16.5 (83 decided PAs), Nick Kurtz +14.6, Rafael Devers +13.7;
- fewest: Pete Alonso −9.2, Oneil Cruz −8.2;
- SD across hitters 4.0 runs a season.

**Behaviour** (`results/coast.json`), in runs per PA, lead 6+ in innings 7+:

| sample | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| all PAs | −0.0052 (−0.0083, −0.0022) | +0.0007 (−0.0030, +0.0045) |
| batters who started the game | −0.0045 (−0.0080, −0.0013) | +0.0004 (−0.0036, +0.0045) |
| position players pitching removed | −0.0055 (−0.0085, −0.0024) | −0.0050 (−0.0080, −0.0009) |
| started + no position-player pitching | −0.0048 (−0.0080, −0.0016) | −0.0050 (−0.0089, −0.0010) |

- **Position players pitching:** after 2015 they faced 6,024 PAs (531 in 1998-2014). The ridge shrinks their few batters faced toward an average pitcher, so the free runs leak into the cell. With them removed the effect replicates out of sample at the same size.
- **It is a third of the probe's −0.017.** The interaction term does not explain it: without it, −0.0056. The interaction is positive (good hitter against a bad pitcher does *better* than additive), the opposite of FP5's worry. At about 150 such PAs per team-season it is worth under 1 run a team-season. FP5's refutation line was ±0.005; it sits right on it.
- **By win expectancy instead of lead:** decided-ahead −0.0043 (−0.0064, −0.0025) fit, −0.0008 (−0.0031, +0.0015) held out. Trailing far behind: +0.0025 fit, −0.0018 held out. Neither replicates cleanly.
- **A side lead:** tied games in innings 7+ give hitters **+0.010 runs per PA** in both eras (+0.0104 fit, +0.0112 held out), after batter and pitcher. Not explained here. Candidates: platoon and pinch-hit choices inside the batter-season effect, infield-in, extra-inning states.

**Physical check** (`coast_sc.py`, `results/coast_sc.json`). Savant 2023-2025 regular season, 2.13M pitches, position-player pitching dropped. Within-player differences, controlling for pitch speed and count, with game-clustered intervals:

- **Hitters up 6+ late:** zone swing rate +1.1 points (+0.5, +1.7), chase +0.2 (−0.4, +0.8), bat speed +0.24 mph (+0.12, +0.37), exit velocity +0.73 mph (+0.43, +1.03). They do not ease off; if anything they swing harder.
- **Pitchers up 6+:** +0.29 mph (+0.23, +0.35) and +1.4 points zone rate (+0.9, +1.8). They attack the zone.
- **Close and late:** hitters' bat speed −0.82 mph and exit velocity −1.35 mph, because they face the best relievers. Pitch quality beyond speed is not controlled, so part of every physical difference is the opposing pitcher.
- **Reading:** the small run deficit when far ahead is not a visible effort drop. It may be aggressive swings against strike-throwing pitchers (fewer walks), or residual selection.

**Treatments** (team totals per stint; held out 2015-2025 ex 2020):

| system | RMSE actual | RMSE N0 | RMSE N2x | slope | top tenth actual − pred |
| --- | --- | --- | --- | --- | --- |
| v2 | 4.896 | 2.848 | 2.016 | 0.912 (0.869, 0.954) | −3.36 |
| v2, price refitted on 1998-2014 (control) | 4.870 | 2.832 | 1.958 | 0.920 | −3.16 |
| C1 decided-game baseline (context, zero-sum) | 4.918 | 2.841 | 1.987 | 0.915 | −3.27 |
| C2 decided plays carry no wins, price refitted (1.09) | 4.680 | 3.379 | 2.454 | 0.945 (0.903, 0.988) | −2.51 |
| team ceiling (idea 1, for comparison) | 4.173 | 3.60 | — | 1.056 (1.014, 1.095) | −0.19 |

- **C1 is the context-neutral treatment** the assignment suggested (value decided plays against a decided-game baseline, as pitchers batting are judged against pitchers). It does nothing useful: coasting is too small, and it moves credit in the wrong direction for good teams' pitchers.
- **C2 is by-quality's garbage-time fix,** rebuilt on linear weights. It reduces the top-tenth over-credit by a quarter (0.85 wins) and closes 37% of the slope gap. The refit control alone gives only −0.03. In the fit era it also helps actual wins (−0.24). It moves every team away from both neutral targets, because decided-state runs are part of what N0 and N2x count.
- **No context-neutral treatment can remove the top-decile over-credit.** That over-credit *is* context: a good team's leads, built by its teammates.

**Conservation.**
- C1 is a pure context, zero-sum over the league.
- C2 moves no credit. It deletes the decided-state runs (they bought no wins) and raises the price of every other run, so good teams lose total. Inside a team, the players who hit in blowouts lose (Judge would give up about 1.5 wins in 2025). Whether that is right depends on teammates having built the lead: a context the owner's neutrality rule excludes.

### Idea 3: exchange rates (FP3), `exch.py`

**Method.**
- Cells: inning (1-8, 9+) × half × lead clipped ±4 × 24 base-out states, with common 1998-2014 weights.
- Event classes are compared with an out on the same cells; the runs per win of an event is its run gain over an out divided by its win gain. Thin cells borrow over lead.
- **Premium** (runs) = win gain ÷ the league's average wins per run (10.9 runs per win, least squares over events) − run gain. It is centred to zero per season and mirrored for pitchers.

**Table, 1998-2014** (runs per win; premium per event in runs):

| event | runs per win | premium per event (runs) |
| --- | --- | --- |
| HR | 10.81 | +0.014 |
| 3B | 10.76 | +0.017 |
| 1B | 10.90 | +0.000 |
| 2B | 11.00 | −0.009 |
| walk / hit-by-pitch | 11.13 | −0.012 |
| reach on error | 10.95 | — |
| GDP | 10.90 (19% of states) | — |

The strikeout, sacrifice fly and bunt rates are ratios of tiny differences from an out: ignore them.

- **HR minus walk** −0.32 (−0.42, −0.22). The interval is a delete-one jackknife over 50 game groups, with weights fixed, so it is too narrow.
- **By era:** 1998-2005 −0.17 (−0.35, +0.01); 2006-2014 −0.36 (−0.49, −0.23); 2015-2025 −0.29 (−0.44, −0.14). The walk is always the dearest way to buy a win, but the order among hits changes between eras.
- **The probe's −0.55 halves under this design.**
- **Size:**
  - Hitters with 400+ PA: premium SD 0.30 runs a season (year to year 0.53). It is mostly a walk penalty: corr −0.72 with walk rate, −0.09 with home-run rate. 2025: Pete Crow-Armstrong +1.0, Luis Arraez +0.9; Rafael Devers −0.6.
  - Pitchers: SD 0.28 runs.
  - Teams: SD 0.14 wins. No target improves: held-out RMSE vs actual −0.01 (−0.02, +0.01); vs N2x +0.014 (0.000, +0.027).
- **Verdict.** By FP3's own rules (no target improves; one era's interval reaches zero) it is refuted. It does answer FP3's own question: one runs-per-win figure for every event is safe to well under a run a season.

### Which of these the owner must rule on

1. **The team game curve (team ceiling, K4).** It is the largest piece of the "luck" layer we have found from credit alone: 24% of actual-minus-Pythagorean, out of sample. It is not luck in the sense of noise: it is how a team's credits fall into games. But it exists only at team level, and any player split depends on teammates in the same game, which conflicts with "context-neutral" and "directly comparable". It is also reflective, and it is the only shape term that moves full-season totals toward actual wins. Recommendation: a conserving team "game conversion" line beside WAR, not inside it.
2. **Decided-game discounting (C2).** It helps against actual wins (−0.22) and hurts against both neutral targets (+0.44 to +0.53). It depends on teammates having built the lead. Same ruling as 1. If the owner wants it, the team curve does the same job better (−0.72) without a 97% threshold.
3. **Quality curvature (QC).** Support-neutral, so compatible with context-neutrality. It prices a starter by the game, not the run: aces lose up to about half a win. It repeats, it is pre-specified, and it helps the neutral target in both eras, but actual wins only after 2015. It sits on the reflective / context-neutral line in the other direction: it is neutral, but it makes WAR non-linear in runs.
4. **Pure lumpiness (ID).** Reflective, context-neutral, non-repeating, and too small to matter (0.12 wins). Under "reflective, not predictive" it counts as value earned. Under a reading of "luck-stripped" that covers how production falls across games, it is out. Either ruling changes almost nothing.

### How a fan site would show it

- **Starter "game wins" strip:** each start as a dot of support-neutral win chance, with the season line "game wins 4.50 vs flat 4.76 (−0.26)". Arrieta 2015 is a good explainer.
- **Team page "where the wins went":** credited wins, game-converted wins and actual wins side by side. A blowout-heavy team's runs that "bought nothing" are visible.
- **Hitter card line:** "runs in decided games: +16.5 (Judge 2025)", descriptive only.
- **Exchange rates:** one footnote, "a homer and a walk buy a win at almost the same price (10.8 vs 11.1 runs)". Not a stat.

## Threats

- **Independence of the rest of the game.** V treats the rest of the game as independent of the player's own credit, and draws it from all teams (so team-quality spread is included). Managers' hooks and leads change bullpen use; that is part of "support" and is averaged away by design.
- **Integer margins.** They put kinks into V for small credits (hitters, fielders, relievers). The smoothed robustness run leaves the starter results unchanged; it changes hitter details, which are small and unreliable anyway.
- **The team ceiling's noise term** (margin minus credit) contains each team's own sequencing. This over-compresses: slope 1.06 to 1.09. It is fitted on 1998-2014 game margins (no test-season outcomes enter it except through that season's credits), but it is still a same-games construction. Its 24% must not be read as all player value: it is a team-level conversion.
- **Target dependence.** Every shape and decided-game term helps on actual wins and hurts or does nothing on BaseRuns-type targets, as expected: those targets strip how runs fall into games. Margins on actual wins carry the most weight here, and they are the noisiest.
- **QC may be a shrink.** It helps actual wins only after 2015, when v2 over-spreads (W14). Part of its gain may be shrinkage, not curvature.
- **Win-expectancy table.** Decided states use the prior study's table, which I did not audit. The linear weights are league-season class means of `dre`, not v2's exact batting run values.
- **Bootstrap scope.** Coasting cell intervals hold the player effects fixed, and the exchange-rate jackknife holds the cell weights fixed. Both are too narrow.
- **Physical check.** Statcast coasting differences partly reflect opposing pitcher quality beyond velocity (mop-up against closers).
- **Multiple comparisons.** Many team-level comparisons were run (about 15 variants × 3 targets × 2 eras). Treat single intervals that barely exclude zero (for example C2 held out −0.03 at the edge) as weak.
- **Coding risk.** One decomposition bug was caught and fixed (see Variants). Conservation of the player split is checked to 1e-4 wins. The v2 team totals reproduce war-v2's published RMSEs (2.016 / 2.848 / 4.896) exactly.

## Next

- **Build the team game curve** as a conserving team-level ledger line, and fix its over-compression: subtract each team's own sequencing variance from the noise term, or fit it by run environment. Then decompose the remaining 76% of the luck layer (sequencing inside games, extra-inning and walk-off truncation, bullpen leverage S14).
- **Test the player split's portability** with a roster-change design that uses what each player actually earned in each stretch. If it does not travel, it is a team trait (manager deployment, lineup construction), not player value. Note: the stability assumption biases toward stable components.
- **Close and late +0.010 runs per PA:** explain it (pinch-hit and platoon selection, infield-in, extra-inning states). It is the largest score-margin effect found here.
- **Decided-state threshold sensitivity** (.95, .97, .99), and C2 at team level against the team curve, to see whether C2 adds anything once the curve is in.
- **QC confirmed on 2026** before any adoption, since its held-out gain could be the post-2015 shrink.

**Files.**
- Scripts: `base.py`, `shape.py` (`--smooth 0.5`), `shape_team.py`, `tw_check.py`, `coast.py`, `coast_sc.py`, `exch.py`.
- Results: `results/*.json`.
- Large scratch tables were deleted after the runs; `base.py` rebuilds them in about a minute.
