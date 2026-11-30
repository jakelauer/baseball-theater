# Calibration: why our WAR over-spreads teams, and a fix

## Summary (max 250 words; the lead reads this first)

The prior's over-spread splits into two separate problems.

**1998-2014 (fit seasons): fully structural, so no fitted scale is needed.** Two accounting effects explain the prior's fitted 0.93 scale:
- Replacement wins are handed out per plate appearance and per starter inning. Good teams bat more PA and their starters go deeper, so their summed replacement wins run high (+3.5% of spread).
- Good teams pitch more half innings than they bat. Per-PA baselines credit them about half a run for each extra inning (−4.5%).

Fix both (replacement wins shared per game; runs per win raised by league runs per half inning × 0.895 innings per win) and the 1998-2014 slope of real wins on predicted is 0.987, with no scale fitted.

**2015-2025 (held out): real wins per run fell.** Real wins on PythagenPat wins from real runs: 1.00 before 2015, 0.93 (0.89, 0.96) after. The decline matches lumpier scoring. No constant fitted on 1998-2014 can catch it. With the structural fix the held-out slope is 0.89, against 0.88 as built.

**Noise is not the cause.** A team's credited total is arithmetic on its own plays. Estimation noise allows a slope of 0.9996, and a perfect system lands between 0.965 and 1.035 on 300 team-seasons.

**Wasted runs (I13) are luck.** They explain the actual-minus-Pythagorean gap within a season (r −0.69). But they do not repeat: odd/even r 0.02, year-to-year 0.04, and they do not predict other games.

**Recommendation:** ship the two structural fixes. Fit any remaining level against the owner's neutral target, not real wins (K9, post hoc): held-out slope 0.99, top-bin gap +1.3.

## Verdict table

| Idea | Status | One-line evidence |
| --- | --- | --- |
| M12 per-inning win curve, as specified (PythagenPat on per-inning rates, fitted exponent) | refuted | It is just a fitted scale (exponent ×0.952). Held-out slope 0.864 vs 0.823 unscaled: less than half the gap. Same as the 0.93 scale as built |
| M12's mechanism (innings pitched minus batted), as a fixed term | supported | Explains 4.2-4.6% of the spread in both eras (slope 0.954 / 0.958). Neutral on the other-half test (−0.000 wins) |
| M13 noise budget / errors-in-variables | refuted as an explanation | Team-level estimation noise ≤ 0.29 wins SD gives an expected slope of 0.9996. A perfect system's 95% range over 300 team-seasons is 0.965-1.035. The gap is real over-crediting, not attenuation |
| M17 deployment-neutral baseline (replacement wins per game share) | supported | Removes +3.1-3.7% of spread and lifts the held-out slope by 0.03 under every conversion. Cost: a hitter's replacement rate moves ±3% (pitchers ±6%) with teammates. On the approximate other-half test, +0.06 (+0.02, +0.11) wins worse |
| I13 wasted runs as a team trait | refuted | Odd/even r 0.015 (−0.06, 0.09); year-to-year 0.04 (−0.03, 0.11); odd-game excess → even-game Pythagorean residual r 0.03 (−0.02, 0.08) |
| I13 explains actual minus Pythagorean | supported only within the same season (arithmetic) | Coefficients fitted ≤2014, held-out r −0.69; RMSE of W−Pyth 4.25 → 3.09. Not usable for prediction or credit |
| Blowout share at league level (the rate at which run differential goes into blowouts) tracks the drift | supported (descriptive) | Across 27 seasons, r −0.65 with the Pythagorean-residual slope. As a conversion (K6): held-out slope 0.95, but +0.21 wins worse on the other-half test |
| Win-expectancy model's wins per run tracks the drift | supported (descriptive), not wins-free | r 0.69 across seasons. It uses each season's game outcomes, pooled league-wide. K8: held-out slope 0.934, +0.16 worse on the other-half test |
| The owner's neutral target, pooled against real wins | calibrated 2015-25, under-spread 1998-2014 | Slope of real on target: 0.984 (0.94, 1.03) held out; 1.046 (1.00, 1.09) in the fit seasons. BaseRuns compresses team differences by about 6% relative to real runs in both eras |
| Recommended: structural fixes + level fitted on the neutral target (K9) | supported on held-out, **post hoc** | Held-out slope 0.990 (0.944, 1.034), 10-bin error 0.97, top-bin gap +1.29. Other-half test unchanged. But on 1998-2014 real wins it under-spreads (slope 1.10) |

## Details

### Data and design
- **Data:** the prior study's tables, read-only, from `$WARDATA`:
  - `player_season.parquet`: one row per player per team stint, so traded players are split by stint.
  - `team_targets.parquet`.
  - `credit/{bat,pit}.parquet`: one row per player-game.
  - `adjust_splits.parquet`: the prior's other-half frames.
  - `events/<year>.parquet`: plays.
- **Units:** every team total is a sum of stint rows or of that team's own games. The stint audit confirms per-stint sums equal per-game sums.
- **Seasons:** 2020 is left out everywhere. Fit on 1998-2014 (510 team-seasons). Test on 2015-2025 minus 2020 (300). The prior's window, 2015-2023 (240), is also shown.
- **Intervals:** 95% bootstrap over team-seasons, 2,000 draws.
- **Credited runs C:** team sum of `raa_pos_seq + pit_seq`. This is the sequencing-neutral version carried forward, unscaled and park-adjusted.
- **Runs per win:** `rpw` = PythagenPat runs per win at the league average, `2·RPG / RPG^0.287`, as in the prior study.
- **Predicted wins:** `0.5·G + conversion × C + (team replacement wins − REP·G)`, with REP = 1000/4860.

**Reproducing (from the worktree root):**
```
python3 -I poc/value-discovery/agents/win-curve/build.py     # ~2 min, writes scratch/
python3 -I poc/value-discovery/agents/win-curve/wasted.py    # results/wasted.json
python3 -I poc/value-discovery/agents/win-curve/calib.py     # ~5 min, results/calib.json, calibration_variants.csv
python3 -I poc/value-discovery/agents/win-curve/players.py   # results/players.json, leaderboard_2025.md
```

### (1) Decomposing the over-spread

Each row is the slope of a team quantity, in wins, on credited wins above average (C/rpw). Going down the table, each drop is the share of spread lost at that step.

| Quantity | 1998-2014 | 2015-2025 ex 2020 |
| --- | --- | --- |
| Predicted as summed (credit + replacement wins beyond REP·G) | 1.037 (1.032, 1.042) | 1.031 (1.026, 1.035) |
| Credited wins C/rpw | 1 | 1 |
| C less league runs per half inning × (innings pitched − batted) | 0.954 | 0.958 |
| Real run differential / rpw | 0.937 (0.916, 0.959) | 0.934 (0.911, 0.957) |
| PythagenPat wins from real runs | 0.924 (0.902, 0.946) | 0.911 (0.890, 0.935) |
| **Real wins above .500** | **0.942 (0.913, 0.975)** | **0.850 (0.811, 0.887)** |
| BaseRuns run differential / rpw (raw) | 0.877 | 0.878 |
| BaseRuns + PythagenPat (raw) | 0.866 | 0.859 |
| Neutral BaseRuns expected wins (owner's target) | 0.858 (0.842, 0.873) | 0.845 (0.829, 0.862) |

The same numbers, as a budget for the held-out seasons (as-built design, before any scale; shares of credited spread):

| Source | Effect |
| --- | --- |
| Replacement wins per PA and per starter inning | +3.1 (hitters and pitchers about equally) |
| Unbatted / extra-pitched half innings | −4.2 |
| Other credited-vs-real-runs differences (sequencing, park, double-play weights) | −2.4 |
| PythagenPat curvature | −2.3 |
| **Real wins below PythagenPat** | **−6.1** (in 1998-2014 this was +1.8) |

Net: 0.850 / 1.031 = 0.824, the "no scale" slope.

**Where the drift comes from.** Two facts:
- Credited runs track real run differential identically in both eras (0.937 vs 0.934).
- The whole drift is in turning runs into wins.

The slope of real wins on PythagenPat wins was 1.001 (0.97, 1.03) for 1998-2014 and 0.928 (0.89, 0.96) for 2015-2025. The per-season slope of the Pythagorean residual on team quality was negative in 9 of the 10 held-out seasons (2019 the exception), with a mean of −0.077, about 4 standard errors.

The mechanism matches lumpier scoring:
- Runs-per-game dispersion (variance/mean) rose from 2.15 to 2.25.
- The share of a team's run differential that goes into blowouts rose.
- The win-expectancy model's wins per run, relative to PythagenPat, fell from 0.866 to 0.826.
- Across seasons, these correlate −0.39, −0.65 and +0.69 with the Pythagorean-residual slope.

PythagenPat knows the run level, not how lumpy the runs are [memory: the Pythagorean exponent depends on the shape of the runs distribution, Miller 2007].

**Seen first in the held-out data.** I found the drift in an exploratory look at all seasons before designing the variants. Every variant's design was informed by it, although every fitted parameter uses ≤2014 only.

### Noise budget (M13)

**Why attenuation is near zero here.** Measurement error in the predictor shrinks a regression slope. Our team total is arithmetic on the team's own plays. The only estimated pieces at team level are:
- the park term (pitchers credited and hitters debited the same game factor, so it nearly cancels);
- the positional adjustment (zero per league);
- the fielder/pitcher pot split (zero-sum inside a team).

Sequencing and run-to-win luck sit on the real-wins side and do not attenuate.

**Results:**
- Upper bound on team-level noise: 0.29 wins SD, against a variance of credited wins of 198 → expected slope 0.9996.
- Simulated envelope: a perfectly calibrated system, with the held-out luck (SD 4.25 wins around PythagenPat), lands in 0.965-1.035 on 300 team-seasons. That is what "calibrated" looks like.
- For contrast, a half-season projection, where a WAR is read as a talent estimate, does show attenuation: slope 0.772 in the prior's other-half frames. That is why the prior fitted slopes there. It does not apply to the full-season pooled table.

### (2) Conserving runs-to-wins conversions

Each conversion is one number per season and the same for every player.
- It conserves: no credit moves between teammates, and every player's wins above average are multiplied by the same factor.
- Within a season it cannot change who gets credit.
- What scaling changes: good players lose a little and bad players gain a little, toward zero.

**Variants tried:** 11 conversions × 2 replacement schemes = 22. All are in `results/calibration_variants.csv`. K8 and K9 were added after the first scoring pass.

Held-out 2015-2025 ex 2020 (n = 300). Slope of real wins on predicted (95% CI), ten-bin RMSE in wins per 162, top-bin gap (predicted − real), RMSE against the full-season neutral target (approximated by the mean of the prior's half-season neutral targets):

| Replacement | Conversion | Slope | Bin RMSE | Top gap | Bottom gap | RMSE vs neutral target | 1998-2014 slope |
| --- | --- | --- | --- | --- | --- | --- | --- |
| per PA (old) | K0 as built 0.93/rpw | 0.883 (0.84, 0.93) | 1.89 | +3.65 | −2.27 | 2.60 | 0.971 |
| per PA | K1 1/rpw, no scale | 0.823 (0.79, 0.86) | 2.75 | +5.32 | −4.00 | 3.31 | 0.906 |
| per PA | K5 M12 per-inning PythagenPat, fitted | 0.864 | 2.15 | +4.18 | −2.82 | 2.81 | 0.949 |
| per PA | K2 yearly refit on previous 8 seasons (prior's idea) | 0.968 (0.92, 1.02) | 1.21 | +1.63 | −0.12 | 2.09 | 0.990 |
| per game share | K1 1/rpw | 0.850 | 2.28 | +4.68 | −2.66 | 2.95 | 0.943 |
| per game share | **K3 innings-aware 1/(rpw + r_hi·0.895), nothing fitted beyond b** | 0.890 (0.85, 0.93) | 1.75 | +3.60 | −1.78 | 2.52 | **0.987** |
| per game share | K4a win-expectancy wins per run (raw) | 1.030 | 1.07 | +0.52 | +1.46 | 2.00 | 1.090 |
| per game share | K4b same, level fitted ≤2014 | 0.945 | 1.24 | +2.28 | −0.35 | 2.12 | 1.000 |
| per game share | K6 blowout-aware, level fitted ≤2014 | 0.946 | 1.18 | +2.17 | −0.25 | 2.12 | 1.000 |
| per game share | K7 K3 + residual level fitted ≤2014 on real wins | 0.901 | 1.61 | +3.31 | −1.48 | 2.42 | 1.000 |
| per game share | K8 K3 × win-expectancy drift (post hoc) | 0.934 (0.89, 0.98) | 1.33 | +2.55 | −0.63 | 2.18 | 0.988 |
| per game share | **K9 K3 form, level fitted ≤2014 on the neutral target (post hoc)** | **0.990 (0.94, 1.03)** | **0.97** | **+1.29** | +0.61 | **1.99** | 1.099 |

Notes:
- **Reproduction:** the prior's 2015-2023 numbers come out exactly: K0 0.887, bin 1.95, top-bin +4.27.
- **Fitted values:** b = 0.895 extra half innings pitched over batted per win; per-inning exponent ×0.952; K9 level 0.8985.

**Reconstruction of neutral expected wins: the prior's other-half test.**
- Setup: neutral target, ours sequencing-neutral schedule-adjusted, intercept + two slopes fitted ≤2014. Each conversion is applied as a season factor.
- A constant factor is absorbed by the fitted slopes. Only how a conversion moves from season to season can change the score.
- RMSE change against as built (8.877 wins per 162):

| Conversion | Change |
| --- | --- |
| K3 | −0.000 (−0.001, +0.000) |
| K9 (constant) | identical to K3 |
| K8 | +0.164 (+0.10, +0.24) |
| K4a | +0.165 |
| K6 | +0.211 |
| K2 | +0.248 (+0.15, +0.35) |
| K3 + replacement per game share (approximate: full-season replacement excess removed from the half projections) | +0.063 (+0.02, +0.11) |

**Reading these results:**
- Every factor that tracks the recent drift costs 0.16-0.25 wins here. The reason is that the target's runs-to-wins step is PythagenPat, which does not drift. This is not an attribution loss.
- Applying the same drift to the target too is not a valid comparison (that target has less spread, so errors shrink mechanically). It is also not supported by real wins: the drift-adjusted target over-corrects, slope 1.032 against 0.984.
- The small replacement-fix loss is plausibly the leak the audit found: half-B playing time carries half-B on-base results, and per-PA replacement wins carry that leak. Unproven.

**The trade-off in one line.** The owner's neutral target is already well calibrated against held-out real wins (0.98). Our credited runs over-spread the target by a stable 14-15% in both eras (0.858 / 0.845). So a level fitted against the target on 1998-2014 (K9) calibrates the held-out real wins without peeking at them.

But in 1998-2014 real wins spread wider than the target (slope 1.046). So K9 under-spreads real wins there (1.10). That is the target's own compression: BaseRuns gives 6% less spread than real run differential in both eras. A refit against real wins alone (K7) does the reverse: 1.00 in 1998-2014, 0.90 held out.

### Replacement wins by per-game share (M17)

**Definition.** In each team-game:
- the team's hitters share 1000·0.57/4860 wins by their share of its non-pitcher PA;
- its pitchers share 1000·0.43/4860 by their share of role-weighted outs (0.12 per nine starter innings, 0.03 per nine reliever innings, the prior's levels).

**Checks:**
- Team totals are exactly REP·G, except 18 team-seasons that each contain one tie game (0.206 wins each).
- Conservation: the league total is unchanged (1,000 per 2,430 games). Hitters on high-OBP teams and pitchers on deep-rotation teams lose what hitters on low-OBP teams and bullpen-heavy staffs gain. Each team's total becomes fixed.

**Player-level test (teammate invariance; old scheme fully portable by construction).** New rate ÷ old rate per stint:

| Group | SD | 5th-95th percentile | SD of change per stint |
| --- | --- | --- | --- |
| Hitters (≥300 PA, n = 7,174) | 3.1% | 0.95-1.05 | 0.05 wins |
| Pitchers (≥300 outs, n = 3,692) | 6.1% | 0.88-1.07 | 0.13 wins |

That much now depends on teammates. A fully portable alternative (one replacement rate per out for every pitcher) would drop the starter/reliever distinction. Not tried.

### (3) Wasted runs (I13): trait or luck?

**Definitions** (two, pre-declared; one threshold each; no others tried):
- **Margin:** runs past a 4-run winning margin, minus the same allowed in losses.
- **State:** runs on plays that began with the batting side's win expectancy ≥ .95 or ≤ .05.

"Excess" = wasted runs per game minus what the team's run differential predicts, within the season. Results (`results/wasted.json`):

| Test | Margin | State |
| --- | --- | --- |
| Same season, coefficients fitted ≤2014, held-out r with W − Pyth | −0.69 (−0.75, −0.62) | −0.48 |
| Held-out RMSE of W − Pyth, quality only → + excess | 4.25 → 3.09 | 4.25 → 3.73 |
| Odd/even game reliability | 0.015 (−0.06, 0.09) | 0.016 |
| Year-to-year, same franchise | 0.042 (−0.03, 0.11) | 0.038 |
| Odd-game excess → even-game residual | 0.033 (−0.02, 0.08) | 0.055 (0.00, 0.11) |
| Last season's excess → this season's residual (held out) | −0.05 (−0.18, 0.08) | −0.06 |

**Reading it.** The Pythagorean residual itself has odd/even r −0.035. So wasted runs are luck: an accounting identity for this season's luck, with no repeatable team trait. It should not enter anyone's credit.

**Player level (owner's correction).** The share of a hitter's PA that come in decided states is a real player trait:
- odd/even r 0.32;
- year-to-year r 0.32 for stayers and 0.19 for movers;
- excess over his team's share: 0.45 for stayers and 0.31 for movers, against 0.17 / 0.10 for the team's own share.

It travels with the player, so it is a role (bench and platoon players come in when games are decided), not skill. Pricing blowout runs lower would move credit by role (toward players who rarely bat in decided games). That is deployment, which M17 says to remove, not add. It is not recommended.

### Leaderboards (sanity; our own stats; `results/leaderboard_2025.md`)

**2025 top 10 under the recommended conversion (K3 + per-game replacement; K9 would multiply wins above average by 0.90):**

| Player | WAR | Change from as built |
| --- | --- | --- |
| Judge | 9.6 | +0.2 |
| Ohtani | 8.9 | +0.3 |
| Raleigh | 7.9 | +0.1 |
| Skubal | 7.7 | −0.2 |
| Witt | 7.2 | +0.2 |
| Tatis | 7.0 | +0.1 |
| Perdomo | 6.9 | +0.1 |
| Skenes | 6.9 | −0.1 |
| Yamamoto | 6.6 | −0.1 |
| C. Sánchez | 6.5 | −0.3 |

- The bottom 10 change by ≤0.1.
- Hitters on good offences gain a little: the innings term outweighs the replacement change. Starters on deep rotations lose a little.

**2025 team excess wasted runs** (blowout piling, in runs per 162):
- Most: CHA +21, TBA +17, DET +16.
- Least: MIA −28, TOR −20, CLE −17.

These line up with W − Pyth within 2025, as the arithmetic says. They predict nothing next year.

## Threats

- **Post hoc selection.** I looked at the held-out seasons before designing variants. K8 and K9 were added after the first scoring. 22 conversion variants, 2 wasted-runs definitions, uncorrected intervals. Treat K9's 0.99 as a hypothesis to confirm on 2026, not a result.
- **K9 is right for the wrong reason, possibly.** It matches held-out real wins because the 2015+ drop in wins per run happens to equal BaseRuns' compression. If the run environment changes back, K9 will under-spread, as it does in 1998-2014.
- **The yardstick's own error.** BaseRuns (the simplified `ab, h, tb, hr, walk, hbp` form in `poc/war/targets.py`) compresses team spread about 6% relative to real runs. It omits steals, double plays and reached-on-error, which our credit includes. Any scale fitted to this target inherits that.
- **The win-expectancy factor is not wins-free.** Summed per game, WPA is the game's result. So K4 and K8 use the season's game outcomes, pooled league-wide. My first draft called them structural. Corrected.
- **Full-season neutral target is an approximation:** the mean of half-season neutral targets over the prior's splits, which is not identical to a full-season PythagenPat.
- **The replacement-fix other-half check is approximate**, and its small loss may be the known half-B playing-time leak.
- **2020 is excluded.** The 2021-2025 extra-inning runner is not modelled separately. The drift also appears in 2015-2019 (real on Pythag 0.935), so it is not the runner.

## Next

1. **Ship:** replacement wins by per-game share, plus innings-aware runs per win (`rpw + league runs per half inning × 0.895`). No fitted scale, conserving, one number per season. They fix all of the 1998-2014 over-spread.
2. **Decide the level with the owner.** Either fit it to the neutral target (K9; consistent with "judge against expected wins") or to past real wins (K2-style yearly refit; best real-win calibration over the long run, but costs 0.25 wins on the other-half test). Pre-register 2026 as the confirmation season.
3. **Fix the yardstick:** a full BaseRuns (steals, caught stealing, double plays, reached on error) and a Pythagorean exponent that knows how lumpy runs are, for example fitted from each season's runs-per-game distribution with no wins. Then re-run this table. If both drift problems vanish together, the level question in step 2 goes away.
4. **A portable pitcher replacement rule** (per out, by role, with a quality-neutral expected role mix), so the M17 fix carries no teammate dependence.
