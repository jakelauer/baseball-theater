# Trade-deadline ledger: a non-circular test that admits the real rWAR

## Summary (max 250 words; the lead reads this first)

I ran protocol P3 (ideas C11 and C10) on Retrosheet 1998–2025, leaving out 2020. I found 491 team-seasons where most of the mid-season roster change fell inside 21 days. In 476 of them the move was big enough to count (181 in the held-out 2015–2025 seasons).

**The ledger works, but it is weak.** Take the players' pre-deadline rates (WAR per PA, per out) and multiply by the change in playing time. That predicts the team's change in neutral expected wins after the deadline with slope β ≈ 0.8–0.9. The CI is about ±0.55, and R² is only 0.04–0.06, because half a season of luck is about 11 wins per 162 of noise. A placebo (fake pivot dates in trade-free stretches) gives β ≈ 0.25, so roughly a third of the raw slope is a trend that is not about the trades.

**Systems cannot be ranked.** On the held-out seasons, published rWAR per-stint rates do no better or worse than ours (Δβ −0.02, CI −0.25 to +0.22; ΔR² −0.006, CI −0.04 to +0.02). The same holds for the FanGraphs and Baseball-Reference design replicas. Pooled over all seasons, ours is slightly ahead of both designs on R² (CIs just exclude 0). The test cannot separate us from rWAR.

**The team-smear control fails clearly.** Giving each mover his team's average rate leaves team totals unchanged but gives β ≈ −0.15 and ΔR² −0.039 (CI −0.077 to −0.007). So this player-level test can see who owns the credit, which the team totals cannot.

**Rates carried over (Q1):**
- For hitters, ours ≈ the designs, and both beat rWAR stints.
- For pitchers, FIP-only rates carry over best, even to runs allowed.
- The fielding on/off outcome is too noisy to judge anything.

fWAR is left out because the file has no stints.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| C11 ledger tracks real change | supported (weakly) | β = 0.89 (0.32, 1.41) on the test seasons; R² 0.06; placebo β 0.30 ± 0.17 |
| C11 rank systems / admit rWAR | inconclusive | ours − rWAR: Δβ −0.02 (−0.25, +0.22), ΔR² −0.006 (−0.037, +0.024) on the test seasons; SE(β) ≈ 0.19 |
| C11 ours vs the two design replicas | inconclusive (test seasons), weakly for ours (pooled) | pooled ΔR², FanGraphs design −0.020 (−0.043, −0.001), Baseball-Reference design −0.012 (−0.024, −0.001); test seasons span 0 |
| C11 team-smear negative control | supported (the control fails, as it should) | β −0.15 (−0.79, +0.49); ΔR² vs ours −0.039 (−0.077, −0.007) |
| C10 hitter rate carries over | supported; ours ≈ designs > rWAR stints | ρ_move ours 0.23 (0.12, 0.34); rWAR 0.16, Δ −0.07 (−0.14, −0.01) |
| C10 pitcher rate carries over | supported; FIP-only rate is most portable | to runs-allowed-type outcome: FanGraphs design 0.30 vs ours 0.20, Δ +0.10 (+0.04, +0.17) |
| C10 fielder rate carries over (on/off) | inconclusive / outcome too noisy | ρ_move ≈ 0.00 for every system; stayers 0.04 |
| C10 contamination index (ρ_stay − ρ_move) | inconclusive except hitters/ours | hitters ours +0.13 (0.01, 0.24); all other cells include 0 |

## Details

### Definitions

**Moves.**
- A *stint* is a run of a player's games for one team, in date order, from Retrosheet per-game credit rows.
- Each boundary between stints is one *arrival* at the new team and one *departure* from the old. Both are dated by his first game with the new team.
- A move's weight is the player's share of that team's PA plus his share of its outs. For a departure this is measured before the move; for an arrival, after it.
- A move counts if its weight is at least 1%. This rule found 7,172 move rows.

**Deadline event (team-season).**
- The best 21-day window must hold at least 60% of the team's counted move weight.
- The pivot D is the weighted median move date in that window. In practice D falls in July or August for 453 of the 491 events.
- Pre = the team's games before D − 3 days; post = its games after D + 3 days. Each side needs at least 20 games.
- Arrivals and departures are the moves inside the window.

**Rates, pre-D games only.**
- Each player's rate comes from his games before D − 3, summed over every team he played for that season.
- Each rate is schedule- and park-adjusted, using the prior study's `build`.
- The rate is WAR ÷ (PA + ballast) for batting and WAR ÷ (outs + ballast) for pitching. The ballasts are the prior study's, fitted on 1998–2014: ours (200, 50), FanGraphs design (200, 200), Baseball-Reference design (200, 100).
- rWAR uses the per-stint rows of the published `war_daily` files:
  - an arrival's rate comes from his stints *before* this team;
  - a departure's rate comes from his stint with this team;
  - it uses the Baseball-Reference design's ballast;
  - it is aligned to our league scale by the season's mean-rate difference.
- The Baseball-Reference id crosswalk (Chadwick register) matched every mover row.

**Predicted change** (wins per 162).
- The formula is Σ rate × (actual post share − counterfactual post share) × the team's post PA (or outs) per 162 games.
- In the counterfactual, arrivals get 0, departures keep their pre-D share, and every other post-D player's share is scaled pro rata so the shares sum to 1.
- This is exactly "arrivals − departures − displaced players". The displaced players are the stayers whose share the arrivals took.
- Two variants:
  - **mixed:** stayers on ours for every system, and only the movers' rates vary. This is the protocol's form, and the only fair one for rWAR, whose stint rows include post-D games for stayers.
  - **full:** every player on the system; possible for our system and the two replicas.

**Observed change.**
- The target is neutral BaseRuns PythagenPat wins per 162, post minus pre, with the same park and schedule terms as `poc/war/adjust.py`.
- From that I subtract the team-only regression-to-the-mean expectation (b − 1)(T_pre − 81). b = 0.763 was fitted on 510 training team-seasons (1998–2014), all teams, split at each season's median pivot date.

**Model.** obs_adj = α + β·pred, weighted by min(pre, post) games. Intervals come from 2,000 bootstrap resamples over team-seasons (seed 2026), with paired Δβ and ΔR² against ours.

**Controls.**
- **Team-smear:** each mover's rate is replaced by the average pre-D rate of the team he left (arrivals) or of this team (departures). This is a conserving redistribution inside each team.
- **League-average:** every mover is given the league mean rate, so only the displacement of stayers remains.
- **Placebo pivot:** a random date at least 30 days from any counted move. It must sit inside one side of the real pivot, so no real deadline falls between its pre and post. Seeds 1–20. The placebo's observed change is regressed on the real predictor.

### Results: team ledger (`results/q2_ledger.csv`, `q2_placebo.csv`, `q2_power.json`)

Primary set (|pred| ≥ 0.5 wins per 162 for at least one system), mixed variant:

| Seasons | n | Predictor | β (95% CI) | R² | ΔR² vs ours (CI) |
| --- | --- | --- | --- | --- | --- |
| test 2015–25 | 181 | ours | 0.89 (0.32, 1.41) | 0.060 | — |
| | | rWAR stints | 0.87 (0.24, 1.43) | 0.054 | −0.006 (−0.037, +0.024) |
| | | Baseball-Reference design | 0.90 (0.20, 1.54) | 0.051 | −0.009 (−0.030, +0.016) |
| | | FanGraphs design | 1.04 (0.16, 1.82) | 0.037 | −0.024 (−0.079, +0.013) |
| | | team-smear | −0.36 (−1.26, +0.64) | 0.003 | −0.057 (−0.146, +0.003) |
| | | league-average movers | 1.34 (0.41, 2.25) | 0.037 | −0.024 (−0.108, +0.044) |
| train 1998–2014 | 295 | ours | 0.72 (0.20, 1.21) | 0.026 | — |
| | | rWAR stints | 0.44 (−0.08, 0.94) | 0.008 | −0.017 (−0.043, 0.000) |
| all seasons | 476 | ours | 0.80 (0.43, 1.16) | 0.039 | — |
| | | rWAR stints | 0.67 (0.27, 1.04) | 0.024 | −0.015 (−0.033, +0.000) |
| | | Baseball-Reference design | 0.71 (0.28, 1.10) | 0.028 | −0.012 (−0.024, −0.001) |
| | | FanGraphs design | 0.74 (0.26, 1.19) | 0.020 | −0.020 (−0.043, −0.001) |
| | | team-smear | −0.15 (−0.79, +0.49) | 0.001 | −0.039 (−0.077, −0.007) |

- The "full" variant (every player on the system) gives the same picture. All seasons: ours β 0.80, R² 0.039; FanGraphs design 0.95, 0.032; Baseball-Reference design 0.75, 0.031. ΔR² CIs span 0.
- **Placebo pivots (20 seeds):**
  - primary set, all seasons: β = 0.25 (SD 0.10 across seeds, range 0.07–0.43), R² 0.003;
  - test seasons: 0.30 (SD 0.17);
  - rWAR-mover predictor: 0.30 / 0.27.
- So β is not ≈ 0 on the placebo. Teams predicted to gain were, on average, also trending up inside trade-free stretches, beyond what the team-only regression to the mean removes. A placebo-corrected slope is about 0.55–0.6. Read the real β against 0.25–0.30, not against 0.
- **Power:**
  - 476 events, 2.4 arrivals and 2.2 departures each on average; arrivals hold 15% of post-D playing time.
  - The SD of the predicted piece is 2.6 wins per 162 (ours), 2.5 (rWAR), 2.0 (FanGraphs design).
  - The SD of the observed change is 11.0 wins per 162.
  - The approximate SE of β is 0.19. Any two systems' predictions correlate at about 0.8–0.95, so a paired ΔR² would need roughly ±0.01 resolution. We get about ±0.02–0.03.
- **Leaderboard sanity check** (ours, 2021–2025, `results/q2_leaderboard_ours_2021_2025.csv`):
  - The largest predicted gains are 2022 SDN (+5.2 wins per 162), 2021 OAK, 2024 LAN, 2021 CHA and 2021 LAN.
  - The largest predicted losses are 2021 WAS (−13.8), 2022 CIN, 2021 PIT, 2023 NYN, 2025 ARI and 2021 CHN.
  - These are recognisable buyers and sellers [memory]. The observed changes scatter widely around them (2021 WAS −14.2 adjusted; 2023 NYN +7.6, a seller that improved).

### Results: rate carried over (`results/q1_carryover.csv`)

**Population.** Movers with exactly two stints on two different teams (3,171 in total), with at least 150 PA, 150 BF or 300 fielding outs in each stint. Stayers are one-team players split at that season's median move date, with the same minimums. ρ is the Pearson correlation between the stint-1 rate and the stint-2 WAR-free outcome. CIs come from 2,000 bootstrap resamples over players.

| Group (all seasons) | n movers | ours | Design(s) | rWAR stints | ours ρ_stay |
| --- | --- | --- | --- | --- | --- |
| Hitters → batting + running runs per PA | 285 | 0.23 (0.12, 0.34) | 0.23 (the designs share batting) | 0.16 (0.04, 0.28) | 0.36 |
| Pitchers → FIP-type runs per BF | 255 | 0.28 | FanGraphs 0.36, Baseball-Reference 0.27 | 0.27 | 0.36 |
| Pitchers → runs-allowed-type per BF | 255 | 0.20 (0.10, 0.30) | FanGraphs 0.30 (0.19, 0.41), Baseball-Reference 0.21 | 0.20 | 0.26 |
| Fielders → team BIP on/off | 637 | 0.01 | 0.00 | −0.02 | 0.04 |

**Reading the rows.**
- **Hitters:** rWAR's stint rate carries over worse than ours, Δ −0.07 (−0.14, −0.01). The held-out seasons agree: −0.09 (−0.17, −0.00).
- **Pitchers:** the FanGraphs-design (FIP-only) rate beats ours on the runs-allowed outcome, +0.10 (+0.04, +0.17); on the test seasons +0.12 (+0.01, +0.24). This is the old DIPS point [memory: McCracken 2001]. The ball-in-play part of a pitcher's runs allowed does not travel with him over a few hundred batters.
- **This does not contradict the team ledger.** On a team, the ball-in-play credit stays with the team's defence. For a single mover it is mostly noise.
- **Contamination index (ρ_stay − ρ_move).**
  - hitters, ours: +0.13 (0.01, 0.24);
  - FanGraphs design: +0.09, CI includes 0;
  - pitchers: +0.05 to +0.10, all CIs include 0;
  - rWAR has no stayer split, so it has no index.
  - Movers' rates may drop because they change park, defence and role, or because movers are a selected group (older players, expiring contracts). This test cannot tell which.

**Reliability** (`results/q1_reliability.csv`). Odd/even games within season, with the Spearman–Brown corrected value, and year-to-year:

| Rate | Odd/even r (SB) | Year-to-year r |
| --- | --- | --- |
| hitters, ours | 0.42 (0.60) | 0.49 |
| hitters, the designs | 0.41 (0.58) | 0.47 |
| hitters, batting + running outcome | 0.41 (0.58) | 0.54 |
| hitters, rWAR | — | 0.44 |
| pitchers, ours | 0.36 (0.53) | 0.41 |
| pitchers, FanGraphs design | 0.55 (0.71) | 0.55 |
| pitchers, Baseball-Reference design | 0.29 (0.45) | 0.35 |
| pitchers, FIP outcome | 0.49 (0.65) | 0.53 |
| pitchers, runs-allowed outcome | 0.25 (0.40) | 0.32 |
| pitchers, rWAR | — | 0.33 |
| fielders, ours | 0.26 (0.41) | 0.29 |
| fielders, the designs | 0.24 (0.39) | 0.27 |

The minimums are 150 PA or BF per half, 600 fielding outs per half, and 300 PA or BF (1,200 fielding outs) per season. rWAR has no game-level data, so it has no odd/even split.

**Conservation.** No credit is moved by any stat here, so the ledger itself conserves trivially. The one redistribution tested, the team-smear control, conserves exactly: each team's total is unchanged, and the credit leaves the movers and goes to their teammates. It is decisively worse at player level. That is the Owner correction in action: a team-total test would score it identical to ours.

**Variants tried (multiple comparisons).**
- Team ledger: 6 mixed-variant predictors and 3 full-variant predictors, on 5 subsets. One run, no re-tuning.
- Q1: 4 outcome groups × 3–4 systems × 2 eras.
- Placebo: 3 predictors × 2 subsets × 20 seeds.
- Choices I fixed before seeing results:
  - 1% move weight, 20-game minimum, ±3-day gap (the protocol's);
  - the protocol's 21-day window and 60% concentration;
  - the prior study's ballasts, so no ballast was fitted here.
- Nothing was tuned on 2015–2025. The intervals above are not corrected for the roughly 40 comparisons. Under any correction, the only results that stand are the smear failure (all seasons), the hitter rWAR deficit and the pitcher FIP advantage, and even those only marginally.

**Dropped.** The "fit β on training, score on test" form adds nothing, because β is the outcome and is not a parameter. I report both eras. An OLS without weights was not run.

## Threats

- **Leaks into pre-D rates.**
  - Season-level constants (league means, park factors, run values, schedule-opponent rates) use the full season, for every system alike.
  - rWAR's stint rows also use full-season constants and multi-year park factors.
  - A departure's stint row includes his games between D − 3 and his departure (at most a few days).
  - All are small and common-mode, but not measured.
- **The scale alignment for mixed rWAR is my choice.** I shift by the season's league mean-rate difference. A wrong level shift would only move α, because the change in shares sums to zero over players.
- **Placebo β ≈ 0.25, not 0.** Part of the real slope is pre-existing trend, or a selection effect: front offices buy when the team is already improving. The regression-to-the-mean correction does not catch it. The protocol's validity condition (placebo β ≈ 0) is therefore **not met cleanly**. The trade signal is real (0.8–0.9 against 0.25–0.30), but its size is overstated.
- **Confounders:** call-ups, injuries and returns inside the post window are not modelled beyond the pro-rata counterfactual. Departures sometimes come with a September roster expansion. Sellers may tank.
- **Coding risks.**
  - Stints are inferred from per-game credit rows. Players with fielding-only rows on a second team were dropped from the stayer set: 2 rows in total.
  - The rWAR stint match assumes Baseball-Reference's `stint_ID` order follows the date order.
  - Each test was a single run, and there are no unit tests.
- **The fielding on/off outcome** is so noisy (stayer ρ 0.04) that a null for fielders says nothing about fielding credit.
- **The pitcher runs-allowed outcome** counts runs scored on plays while the pitcher was in, not charged runs, and is not park-adjusted. The pitchers' FIP-type outcome shares its form with the FanGraphs-design predictor, so that row favours that design by construction.
- **fWAR is excluded.** The second-hand file has no stints, so it cannot enter.
- **Hygiene.** No per-player or per-team rWAR value is written to the committed folder. `scratch/ledger.parquet`, which held per-team rWAR-derived predictions, has been deleted.

## Next

- **More power** would come from:
  - deadline windows over several seasons modelled jointly, with a team-season random trend to soak up the placebo slope;
  - game-level win probability instead of 162-scaled BaseRuns;
  - a ballast fitted for the ~100-game pre-D block.
  Even so, separating systems needs a ΔR² resolution of about 0.01. That probably requires the P2 lineup-card regression, of which this is a coarse special case.
- **Fix the placebo-validity gap:** add a pre-trend term (the team's own change between the first and second halves of the pre-D period). Re-check that the placebo β goes to about 0, then re-read the real β.
- **Pitcher portability:**
  - test a conserving split that keeps the pitcher's ball-in-play share smaller (φ toward 1);
  - repeat the mover test against Statcast-based outcomes (2021–25);
  - expect the FIP advantage for individual movers to shrink as BF grows.
- **Fielding:** replace on/off with the Savant OAA leaderboard as the portable outcome (2016–25). The on/off outcome is too noisy.
- **rWAR hitters' lower carry-over:** check whether it comes from Baseball-Reference's fielding component (DRS-based) or from its positional terms. Use component columns per stint, and report only aggregates.
