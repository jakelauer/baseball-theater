# Brainstorm C: targets and tests

## Summary (max 250 words; the lead reads this first)

Seventeen ideas for telling whether one WAR attributes better than another: four team targets, thirteen tests, placebos and lab rules. Three small checks (`explore.py`, `explore.out`) change how the prior headline reads:

- **Most of the old test's error is unremovable noise.** A half-season BaseRuns target (raw) carries 7.03 wins per 162 of pure noise. A **team-only predictor**, knowing nothing about players, scores 9.27. So the real range is 7.03 to 9.27. On that target ours (8.99) closes 12% of the gap; the FanGraphs and Baseball-Reference designs (9.20, 9.19) 3–4%.
- **Random game halves barely test attribution.** They share 94% of each team's playing time; first-half/second-half splits move 25%. A deliberately wrong WAR (credit shuffled among teammates, team totals kept) shifts team predictions 5.8 wins under random halves, 10.3 under chronological ones: about twice the sensitivity.
- **Natural experiments are plentiful.** About 21 players a season have 150+ PA or batters faced with two teams; regulars sit about 30 games each.

The three designs I would trust as a skeptical referee:

1. **P1:** a blocked split scored against the team-only baseline, with placebos.
2. **P2:** a cross-fitted game-level "lineup-card" regression, which uses sat games, the rotation and DH days to show which player owns a run.
3. **P3:** a trade-deadline ledger that admits the real rWAR without circularity.

Top-ranked: C1/C7, C6, C5, C8, C9, C11.

## Verdict table

| id | idea | status | one-line evidence |
| --- | --- | --- | --- |
| C1 | Headroom score: report error against the team-only baseline and the noise floor | proposed | Measured (raw target): floor 7.03, team-only 9.27; ours closes 12% of the gap, the two sites' designs 3–4% |
| C2 | One opponent model: game-level fit of BaseRuns margin on offence + defence + park | proposed | Not run |
| C3 | Neutral-season simulator: a Markov model in place of Pythag | proposed | Not run |
| C4 | Inning-replay expected wins: a leverage-aware target with sequencing stripped | proposed | Not run |
| C5 | Blocked or chronological splits with the churn tuned | proposed | Measured: churn 6% (random) vs 25% (chronological) |
| C6 | Placebo ladder and power curve from planted misattribution | proposed | Measured: shuffle placebo is ~1.8× more visible in chronological halves |
| C7 | Misattribution component: sqrt(error² − floor²) | proposed | Arithmetic from C1 (raw target): 5.60 (ours), 5.93 / 5.92 (FG / BR designs), 6.04 (team-only) |
| C8 | Lineup-card regression (sat games, rotation, DH days), cross-fitted | proposed | Base rate: regulars miss about 30 games each |
| C9 | Teammate-independence slopes (pitcher vs his defence, hitter vs lineup protection) | proposed | Not run |
| C10 | Mover consistency (a player's rate carries across teams) | proposed | Base rate: about 21 two-stint movers a season |
| C11 | Trade-deadline ledger (admits the real rWAR) | proposed | Not run; bbref file has `stint_ID` per team |
| C12 | DH-day fielding test | proposed | Not run |
| C13 | Same pitcher, different catcher | proposed | Not run |
| C14 | Synthetic league with planted truth | proposed | Not run |
| C15 | Luck budget for pooled real-win calibration | proposed | Not run |
| C16 | Lab lockbox and multiple-comparison ledger | proposed | Procedural |
| C17 | Reversal and drift placebo (A→B vs B→A, future vs past) | proposed | Not run |

## Details

### Three feasibility checks (all seeded; `explore.py`, ~2 minutes, 1 core)

**E1. Noise floor and team-only baseline.**
- Source: the prior study's `attribution_splits.parquet`, `bsr` column (raw, not neutralised, BaseRuns wins per 162 in each half). Six splits, 2015–2025 excluding 2020: 300 team-seasons.
- The per-half noise SD is `sqrt(mean((A−B)²)/2)` = **7.03**. A perfect knower of true talent would still score 7.03.
- The team-only predictor is `B = a + b·A`, fitted on 1998–2014 (b = 0.63) and scored in both directions. It scores **9.27**.
- The implied true-talent SD is 11.1 wins per 162. Predicting the mean scores 13.2.
- Caveat: these are the raw BaseRuns targets, not the neutral ones (the neutral column is not in that file). So C1 and C7 compare against REPORT 4.3's raw-target column (ours 8.99, FG design 9.20, BR design 9.19). That column comes from a four-split run, while E1 uses the six stored splits. Redo both on the neutral target in one run before quoting.

**E2. Churn between halves.**
- Measure: PA-share churn = ½ Σ |share_A − share_B| over a team's hitters, 2017–2019.
- Random game halves: **0.060** (SD 0.015). Chronological halves (by date rank within the season): **0.251** (SD 0.074).

**E3. Placebo sensitivity.**
- Each hitter's half-A credit is approximated as `war_pos_seq/pa × PA_A`, with the full-season rate standing in.
- The placebo permutes these credits among teammates, so the team's half-A total is unchanged. Each player's rate is recomputed and multiplied by his half-B playing time, with the ratio capped at 5.
- The SD of the change in team prediction is **5.77** wins per 162 (random halves) against **10.32** (chronological).
- Rough: the cap and the full-season proxy matter. The direction is the robust part.

**E4. Base rates.**
- 3,353 multi-team player-seasons (124 a season). 562 have ≥150 PA or BF in two or more stints (20.8 a season).
- 719 regulars (in >60% of team games, 2017–2019) missed a mean of 30.1 games.

**Variants tried:** one specification each. No tuning was done, and no held-out result was used to choose anything.

---

### C1. Headroom score — "how much of the possible improvement did we get?"

- **(a) Pitch.** Error numbers like "8.99 vs 9.20" hide that 7 of the 9 wins are unremovable noise, and that you can score 9.27 knowing nothing about players. Report where a system sits between those two.
- **(b) Definition.**
  - `floor = sqrt(mean((T_A − T_B)²)/2)` over test team-season-splits, where T is the half target.
  - `base` = test RMSE of `T_B ~ a + b·T_A`, fitted on training seasons with both directions pooled.
  - `headroom(sys) = (base − err_sys)/(base − floor)`.
  - Bootstrap all three jointly over team-seasons, as paired resamples.
- **(c) Why it matters.** It shows how small the discriminating signal is (about 2.2 wins of room). It also gives a hard negative control: a system that cannot beat `base` attributes nothing useful.
- **(d) Conservation.** None; this is a scoring rule.
- **(e) Test and refutation.** Already computed on the raw target. It is refuted as useful if the headroom is 0 ± noise for every system, meaning the test cannot see players at all. Ours is at 12% of the gap; the sites' designs at 3–4%.
- **(f) Confounders.** The floor assumes talent is equal in both halves. True for random halves; not for chronological ones, where drift adds to the floor. Estimate the drift from adjacent blocks.
- **(g) Data.** Existing outputs.
- **Novelty.** I believe the team-only negative control and headroom framing are unpublished for WAR [memory: not aware of any]. Noise-floor reasoning itself is standard (true-score theory [memory]).

### C2. One opponent model — "a schedule-strength fit done once, at game level"

- **(a) Pitch.** Fit every team's neutral offence and defence together from all games, the way college rankings do, and use the same fit for both the WAR and the target.
- **(b) Definition.**
  - Per game g and batting team i against pitching team j in park k: `y_gik = BaseRuns(events of i's half-innings in g)`, built from the events parquet (single, double, triple, hr, walk, hbp, k, outs).
  - Model: `y = μ + o_i + d_j + p_k + h·home + ε`, weighted least squares with ridge penalties λ_o, λ_d, λ_p chosen on 1998–2014 by leave-games-out.
  - Neutral team runs = `μ + o_i` (offence), `μ − d_i` (prevention). These go into PythagenPat.
  - The WAR's schedule term uses the same fitted `d_j` for the pitching team each batter faced, PA-weighted.
- **(c) Why it matters.** The prior study's adjustment is two-step and uses each opponent's full-season rate (a stated leak). A simultaneous fit removes the leak if it is refitted per block (fit on games outside the target block).
- **(d) Conservation.** The schedule terms sum to zero over the league by construction of the centring. They are booked once, on batters and pitchers.
- **(e) Test and refutation.** On held-out seasons, compare predictions of a team's runs in a held-out block from (o, d, p) fitted on other blocks, against the two-step method. It is refuted if out-of-block log-likelihood is no better, or if C1 headroom does not move.
- **(f) Confounders.** 2020's regions never met (the model is unidentified across regions; drop 2020). Interleague sparsity in early years.
- **(g) Data.** Retrosheet only.
- **Novelty.** Known [memory: SRS/Massey/Bradley-Terry ratings]. The twist is running the target and the WAR through one fitted object, refitted out-of-block.

### C3. Neutral-season simulator — "play the team's season again against an average team in an average park"

- **(a) Pitch.** Turn a team's batting and pitching lines into wins by simulating games, not by the Pythag formula, so the shape of the run distribution counts.
- **(b) Definition.**
  - For each team-season (or block), estimate per-PA event probabilities for offence and for run prevention, after park and opponent neutralisation (C2 terms applied as log-odds shifts).
  - Simulate 9-inning games (season rules: extra-inning runner 2020+, 7-inning doubleheaders 2020–21) with a base-out Markov chain. Advancement probabilities come from the season's own event×state transitions (`s_pre`→`s_post`, `runs` in events).
  - Neutral win% = P(team runs > league-average opponent runs), with ties going to extra innings. Use 20k simulated games per team-season, seeded.
- **(c) Why it matters.** Pythag is an approximation whose exponent errors are correlated with run environment and team extremeness. The prior study's calibration problem (over-spread at the top) could be partly a target problem.
- **(d) Conservation.** None; this is a target.
- **(e) Test and refutation.** Pooled real-win calibration (C15), simulator vs BaseRuns+PythagenPat, on 2015–2025. It is refuted if bin-mean error and slope do not improve, or if the same-season fit is worse.
- **(f) Confounders.** The Markov chain ignores batter heterogeneity within the lineup (order effects), which is a small bias. Speed of runners is folded into team transitions.
- **(g) Data.** Retrosheet only.
- **Novelty.** Markov run estimators are known [memory: Tango, Bukiet et al.]. Using one as the neutral wins target for WAR attribution, I have not seen.

### C4. Inning-replay expected wins — "keep when you were good, forget the order within the inning"

- **(a) Pitch.** A bullpen that shuts down 8th innings is worth more wins than its run total says. This target keeps that and strips within-inning sequencing luck.
- **(b) Definition.**
  - For each half-inning, compute expected runs `xr = BaseRuns(events in that half-inning)`. Small-sample BaseRuns is unstable, so use instead the sum of the season linear weights of its events plus the inning-start RE (0.48-ish, season-specific). Clip at 0.
  - Replay each game with the actual half-innings in order, replacing runs with `xr`. Compute win probability by convolving Poisson-ish run distributions with mean `xr` per half-inning, using the season's run-distribution table conditional on xr bins.
  - Team expected wins = Σ games P(win).
  - Neutralise by subtracting per-game park and schedule terms spread evenly across innings.
- **(c) Why it matters.** It is the only target under which reliever leverage credit could show up as attribution. REPORT 4.4 found "no measurable effect" for leverage against a target that is itself timing-blind, which is close to circular in the null direction.
- **(d) Conservation.** None; this is a target. Note the WAR side: leverage-weighted reliever credit changes the team total (REPORT 3.3) unless it is renormalised to the team's run value. It must be renormalised before the comparison.
- **(e) Test and refutation.** Other-half (P1 blocks). Compare a flat reliever WAR with a renormalised leverage WAR against this target vs the plain target. Leverage earns its place only if it wins here and does not lose on the plain target. It is refuted if the two are indistinguishable (CI on the difference contains 0 and C6 power says a 0.05-win effect was detectable).
- **(f) Confounders.** Manager deployment: good relievers get high-leverage spots because they are good, so leverage tracks talent. Team-level xr ignores the defence-vs-pitcher split.
- **(g) Data.** Retrosheet only.
- **Novelty.** I believe unpublished [memory: not aware of any]. Cluster-luck work exists [memory: Joe Peta / BaseRuns], but not an inning-ordered replay target.

### C5. Blocked or chronological splits — "test on games where the roster was different"

- **(a) Pitch.** Random halves are near-copies of each other. Split the season into alternating blocks of days, so injuries, trades and call-ups land on one side.
- **(b) Definition.**
  - Sort a team's games by date. Assign blocks of k consecutive calendar days alternately to A and B. Pre-declare k ∈ {7, 14, 28, half-season}; the primary is k = 14.
  - Run the prior study's other-half pipeline unchanged. Report churn (E2 measure) and the drift-adjusted floor: the floor from the T_A vs T_B difference minus random-half floor², with the remainder attributed to drift.
- **(c) Why it matters.** E2/E3: chronological halves have 4× the churn and about 1.8× the placebo sensitivity. Differences between systems become a larger share of the error.
- **(d) Conservation.** None.
- **(e) Test and refutation.** It is refuted as better if the C6 power curve at the primary k is no steeper than for random halves.
- **(f) Confounders.** Talent drift (aging, injury play-through, September call-ups) inflates the floor. Blocks put opponents and parks unevenly on the two sides; the neutral target handles that.
- **(g) Data.** Retrosheet only.
- **Novelty.** Blocked cross-validation is standard in time series [memory]. Using churn as the explicit design lever for attribution tests is the twist.

### C6. Placebo ladder and power curve — "a deliberately wrong WAR must lose, and we learn by how much it must be wrong before we notice"

- **(a) Pitch.** Break the WAR on purpose by known amounts and see whether the test notices. This tells you what a 0.2-win margin means.
- **(b) Definition.** Each placebo keeps team totals within each half-A team-season:
  - **L1** credit-preserving teammate shuffle.
  - **L2** shuffle within position group only (hitters↔hitters, SP↔SP, RP↔RP).
  - **L3** a fraction f of each player's credit is pooled and redistributed by playing time (f = 0.1, 0.25, 0.5, 1). f = 1 is the "team-average WAR".
  - **L4** Gaussian noise `N(0, σ²·PT)` per player, centred within team so the sum is zero; σ is a grid.
  - **L5** a known double count (pitchers keep the whole pot and fielders also get φ·pot), which changes totals. It must fail the conservation assertion and lose calibration.
  - Run each through the split test. Plot Δerror vs f or σ. The **minimum detectable misattribution** is the smallest f with a CI excluding 0.
- **(c) Why it matters.** It is the only way to say whether a real difference between systems corresponds to a lot or a little misattribution. It also checks that the test can see attribution at all.
- **(d) Conservation.** L1–L4 conserve; L5 deliberately does not.
- **(e) Test and refutation.** The test itself is refuted (as an attribution test) if L1 does not lose significantly.
- **(f) Confounders.** None to speak of; these are synthetic.
- **(g) Data.** Existing outputs.
- **Novelty.** Placebo and permutation tests are standard [memory]. A misattribution power curve for WAR I believe is unpublished.

### C7. Misattribution component — "subtract the noise, compare what is left"

- **(a) Pitch.** If error² = noise² + misattribution², compare systems on the second term.
- **(b) Definition.** `m(sys) = sqrt(max(err² − floor², 0))`, with a joint bootstrap.
  - On the E1 raw numbers: ours 5.60, FG design 5.93, BR design 5.92, team-only 6.04.
  - Ours removes about 7% of the team-only residual; the sites' designs about 2%.
- **(c) Why it matters.** It turns "0.2 in 9" into "about 5% less unexplained talent than the sites' designs". This is the honest size of the improvement.
- **(d) Conservation.** None.
- **(e) Test and refutation.** It is arithmetic; it is refuted if the floor estimate is unstable (bootstrap CI on the floor wider than the gaps).
- **(f) Confounders.** It assumes errors are independent of noise. The regression ballast in the system violates that slightly.
- **(g) Data.** Existing outputs.

### C8. Lineup-card regression — "which player owns the run: look at the games he wasn't there"

- **(a) Pitch.** Teams play without their star 30 times a year, start five different pitchers, and DH their fielders. If a WAR is right about who owns runs, a team's game-to-game results should move by exactly the WAR difference between who played and who didn't.
- **(b) Definition.** Summarised here; the full protocol is P2.
  - Per team-game: `y = neutral BaseRuns margin` (C2-neutralised).
  - `x_sys` = Σ over the team's players in that game of (out-of-fold rate × that game's PT share). Hitters use the PA share, pitchers the BF share, fielders the innings share at each position.
  - Fit `y = α + β·x_sys + team-season fixed effect + ε`.
  - **Within-team variation only.** Score β (target 1) and out-of-fold R² of within-team variation.
- **(c) Why it matters.** It is the only test here that sees inside the team: the split test shares everything that is constant within the team-season. It directly checks the pitcher-vs-fielder split (fielder sits → team BIP results move by his fielding rate vs his replacement's).
- **(d) Conservation.** None; this is a test.
- **(e) Test and refutation.** It is refuted for a system if β is far from 1 or R² is no better than the placebo L1 of C6.
- **(f) Confounders.**
  - Selection of rest days: day games after night games, tough left-handed starters, blowouts.
  - Partial games (a player removed in the 6th is weighted by actual PT, which handles it).
  - Injury play-through just before an IL stint.
  - Back-to-back starters face correlated opponents.
- **(g) Data.** Retrosheet (`l1..l9`, `f2..f9`, `pitcher`, `batter` per event give exact PT).
- **Novelty.** WOWY and RAPM are known [memory: Tango's WOWY; basketball RAPM]. The owner dropped WOWY because it depends on bench depth. The twist answers that: the substitute's own out-of-fold rate is on the right-hand side, so bench depth is modelled, not ignored. I believe this cross-fitted system-scoring use is unpublished.
- **Power, rough [estimate].** Team-game run margin SD is about 4 runs [memory]. The spread of predicted within-team x is about 0.2–0.5 runs per game (rotation differences are the big lever). Over ~60k team-games in 1998–2014, β's SE is roughly 0.03–0.05. That is enough to tell β = 0.7 from 1.0; system-vs-system ΔR² will be small, so bootstrap paired by team-season.

### C9. Teammate-independence slopes — "a pitcher's WAR should not know who his shortstop is"

- **(a) Pitch.** If fielding credit is fully taken away from pitchers, a pitcher's WAR should not rise with his team's defence. If it does, runs are being double credited or mis-split.
- **(b) Definition.**
  - Pitcher-season rate `r_p` (per BF) on the team's fielding quality `D` faced while he pitched. D is measured independently of the WAR system: Statcast OAA of the fielders behind him, PT-weighted (`savant/` OAA 2016–25, joined via the register), or for 1998–2015 the out-of-fold fielding of the fielders on the field.
  - Target slope: 0.
  - The hitter analogue: `r_b` on the next hitter's out-of-fold rate (lineup protection). Target 0 for linear weights; RE24 versions leak.
  - Park and opponent analogues: slope on park factor and opponent rate, which the prior study already did; extend to the fielder-side.
- **(c) Why it matters.** It tests the no-double-dipping rule empirically rather than by ledger arithmetic. The ledger proves sums; this checks that the right person got it.
- **(d) Conservation.** None. A nonzero slope tells you which way to move credit (pitcher → fielders).
- **(e) Test and refutation.** It is refuted (the system is clean) if the slope CI includes 0. Use a negative control, a pitcher-only-FIP system (expected slope ≈ 0), and a positive control, a runs-allowed system (expected slope > 0, sized at about the BIP share of defence).
- **(f) Confounders.** Good teams have good pitchers and good fielders (talent correlation). Use within-pitcher variation: the same pitcher with different fielders across seasons, or within a season as fielders rotate. Requires game-level D.
- **(g) Data.** Retrosheet plus Savant OAA leaderboards.
- **Novelty.** I believe unpublished as a WAR validation [memory]. A DIPS-style logic underlies it [memory: McCracken 2001].

### C10. Mover consistency — "the same player on two teams"

- **(a) Pitch.** When a player changes teams mid-season his skills come with him, his park and defence don't. A WAR that soaks up team context will see his rate jump more than one that doesn't.
- **(b) Definition.**
  - For movers with ≥150 PA/BF in both stints, compute the rate correlation stint 1 vs stint 2 (`ρ_move`).
  - For a matched control set (non-movers with the same PT), compute the correlation between two date-blocks of the same lengths (`ρ_stay`).
  - Contamination index = `ρ_stay − ρ_move`. Lower is better. Also the mean absolute rate jump explained by Δ(team defence) and Δ(park).
- **(c) Why it matters.** It separates the player from the team, which the split test cannot.
- **(d) Conservation.** None.
- **(e) Test and refutation.** A system with ρ_move ≈ ρ_stay is clean. It is refuted (no information) if the CIs are too wide to separate even the C6 L5 control from the clean system.
- **(f) Confounders.**
  - Selection: traded players are older, on expiring contracts, sometimes injured.
  - Role change: reliever↔closer, platoon.
  - Small n: about 21 per season, so about 550 total; pool all seasons and both pitchers and hitters.
- **(g) Data.** Retrosheet (stints from player-team appearances) or the bbref file's `stint_ID`.
- **Novelty.** Movers are used for park factors and aging [memory]. As a context-contamination index for WAR I believe it is unpublished.

### C11. Trade-deadline ledger — "did the team change as much as the WAR said it would?"

- **(a) Pitch.** At the deadline a team adds and loses players. Using only pre-trade numbers, predict how much better the team got; then look at what happened after.
- **(b) Definition.** Full protocol P3.
  - Predicted Δ = Σ_in rate_pre × PT_post − Σ_out rate_pre × PT_post_counterfactual, with the counterfactual from the outgoing player's pre-trade PT share.
  - Observed Δ = neutral BaseRuns win rate after minus before (C2-neutralised).
  - Fit observed on predicted across team-seasons. β → 1.
- **(c) Why it matters.** It is a natural experiment in exactly the owner's sense (does a group's WAR add up to the team's wins?). Because only pre-trade games feed the WAR, **the real rWAR can enter**: its stint-level row for the incoming player's old team (and the outgoing player's current team) is computed from pre-trade games only.
- **(d) Conservation.** None.
- **(e) Test and refutation.** Compare β and R² across systems, including published rWAR stints. It is refuted (no power) if the β CIs exceed ±0.5. That is likely per season, so pool 1998–2025.
- **(f) Confounders.**
  - Not purely pre-trade: rWAR's season-level park factor and league constants use the full season (a small leak, stated). Player stints can include several teams.
  - Buyers improve for other reasons too (call-ups, health). Deadline sellers tank; regress to the mean via C1's baseline.
  - Use only team-seasons with a trade-weighted |predicted Δ| ≥ 0.5 wins per 162 as the primary set, declared ahead.
- **(g) Data.** Retrosheet plus the bbref `war_daily_*.txt` stints (competitor only).
- **Novelty.** Deadline analyses exist [memory], but as a non-circular way to admit published WAR into an attribution test I believe it is new. **Repo hygiene:** never commit per-player or per-team rWAR rows; commit only β/R² summaries.

### C12. DH-day fielding test — "his glove, measured by the days he left it in the dugout"

- **(a) Pitch.** When a player who sometimes fields is the DH instead, someone else plays his position. The team's defence that day should change by the difference in their fielding values.
- **(b) Definition.**
  - Players with ≥20 games at a fielding position and ≥20 at DH (`bat_f`=10 for DH in Retrosheet).
  - Per game: the team's BIP run value allowed (fielding pot, `dre` on BIP from the events) at that position's zone. Use `loc` for the zone, or all BIP if loc is missing.
  - Compare days fielding vs days at DH, against the predicted difference (his out-of-fold fielding rate − his replacement's).
  - Pool and fit β.
- **(c) Why it matters.** It is a clean within-player, within-team test of fielding credit. The bat is identical on both sides, so only the glove changes.
- **(d) Conservation.** None.
- **(e) Test and refutation.** It is refuted for a system if β ≈ 0 while the plays-made rating spreads players widely.
- **(f) Confounders.** DH days are rest days (players DH when nursing injuries). Interleague parks before 2022 force days off the DH. Small n per player; pool all.
- **(g) Data.** Retrosheet; Savant OAA as a cross-check.
- **Novelty.** I believe unpublished [memory].

### C13. Same pitcher, different catcher — "the catcher's share, from his batterymates"

- **(a) Pitch.** A pitcher throws to two catchers. Differences in his K, BB, steals and passed balls by catcher are the catchers' (framing, blocking, game-calling), so a WAR's catcher credit should predict them.
- **(b) Definition.**
  - Pitcher×catcher×season cells with ≥100 BF each.
  - Within-pitcher difference in non-BIP run value, plus steal and PB runs, vs the predicted difference from catcher components out-of-fold.
  - With Savant pitch data (2021–2025): called-strike probability residuals by catcher (`description`, `plate_x`, `plate_z`, `sz_top`, `sz_bot`, `fielder_2`).
- **(c) Why it matters.** The prior study split steals half and half by assumption and had no framing. This tests the split.
- **(d) Conservation.** Moves credit pitcher → catcher.
- **(e) Test and refutation.** Fit β of the within-pitcher difference on predicted. It is refuted if β ≈ 0, meaning catcher credit is noise.
- **(f) Confounders.** Personal catchers are chosen non-randomly; umpires (`umphome`) are a covariate.
- **(g) Data.** Retrosheet; Savant pitch-level for framing.
- **Novelty.** Known [memory: catcher WOWY, framing studies]. The twist is scoring WAR systems' catcher credit by it.

### C14. Synthetic league with planted truth — "the only test where we know who really owns each run"

- **(a) Pitch.** Simulate seasons from players whose true values we set, then see which WAR recovers them.
- **(b) Definition.**
  - Fit a generative play model from Retrosheet: batter×pitcher log5 event probabilities, fielder range by position (P(out | bbt, loc) with fielder effects), runner advance and error tendencies, and park effects.
  - Plant traits with known sizes, including owner-style ones: a runner who causes errors (+x runs), a catcher who frames.
  - Simulate 30 seasons with real schedules and lineups.
  - Each system's player WAR vs the planted true value: RMSE, and the share of each planted trait recovered.
  - Also run every test above on synthetic data, so each test's power and bias are known in advance.
- **(c) Why it matters.** It is direct attribution truth, and it validates the validators.
- **(d) Conservation.** None; this is a harness.
- **(e) Test and refutation.** Refuted only in the sense of realism. Simulated league statistics must match real ones (run distribution, BABIP spread by team, split-half reliabilities) within their CIs, or the simulator is unrealistic.
- **(f) Confounders.** The simulator's model structure favours systems with the same structure (circular by design). Mitigate by planting effects the systems do not model.
- **(g) Data.** Retrosheet only.
- **Novelty.** Simulation validation is known in general [memory: openWAR used resampling, not planted truth, as far as I recall]. The planted-trait design is the twist.

### C15. Luck budget for real-win calibration — "real wins minus expected, minus the luck we know about, should be nothing"

- **(a) Pitch.** Real wins scatter around expected wins by a known amount of luck. Whatever scatter is left beyond that is the WAR's fault.
- **(b) Definition.**
  - Per full team-season: `R = W_real − (rep + ΣWAR)`.
  - Known luck variance per team-season = binomial (162·p(1−p) ≈ 40) + cluster/sequencing (var of W_real − W_BaseRuns-Pythag, estimated on training seasons ≈ known) − their covariance.
  - Excess = var(R) − known. Also fit the calibration slope by Deming regression with the known noise ratio, rather than OLS on bins.
  - Report the slope and the excess by era.
- **(c) Why it matters.** The prior study's pooled bins have no noise model, so "worse calibration" mixes spread error with luck.
- **(d) Conservation.** None.
- **(e) Test and refutation.** A system with excess ≈ 0 and slope ≈ 1 is calibrated. The over-spread finding is refuted if the Deming slope is ≈ 1.
- **(f) Confounders.** Cluster-luck variance is itself estimated, and correlated with team quality (good teams win more close games [memory]).
- **(g) Data.** Existing outputs.

### C16. Lab lockbox and multiple-comparison ledger — "seventeen agents, one held-out set"

- **(a) Pitch.** Many agents testing many ideas on 2015–2025 will find something by chance. Ration the looks.
- **(b) Definition.**
  - Split the held-out seasons: **dev-test** 2015–2019 (any agent, any time) and **lockbox** 2021–2025 (one look per pre-registered hypothesis, at the end, run by the lead).
  - A shared `prereg.csv` (idea id, metric, direction, minimum effect, date) is written before any dev-test look. Each look is appended to `looks.csv`.
  - Final claims use Holm correction over all lockbox looks lab-wide. Effects are reported with the dev-test estimate and the lockbox estimate side by side.
  - For Savant-only metrics (2021–2025): fit on odd game-days, test on even, declared ahead; the lockbox is 2025 even days.
- **(c) Why it matters.** The prior report already admits "several earlier passes over the same held-out seasons" (Caveat 9).
- **(d) Conservation.** None.
- **(e) Test and refutation.** The procedure is falsified if dev-test winners regress on the lockbox more than their CIs allow.
- **(f) Confounders.** Era drift between 2015–19 and 2021–25 (pitch clock, shift ban).
- **(g) Data.** None.

### C17. Reversal and drift placebo

- **(a) Pitch.** A WAR should predict block B from block A as well as A from B, and past-to-future as well as future-to-past. Asymmetry means the test is measuring drift or leakage, not attribution.
- **(b) Definition.**
  - For chronological splits, compute err(A→B) and err(B→A) per system.
  - The asymmetry difference should be the same for every system.
  - A system-specific asymmetry flags a component that tracks in-season drift (aging, fatigue) or a leak, e.g. full-season constants.
- **(c) Why it matters.** It is a cheap leakage detector for C5.
- **(d) Conservation.** None.
- **(e) Test and refutation.** A system-by-direction interaction CI excluding 0 means a leak; otherwise it is clean.
- **(f) Confounders.** September call-ups make B→A different for every system (common mode, which cancels).
- **(g) Data.** Existing outputs.

---

### Ranking: top 6 by value of information per unit of cost

1. **C1 + C7 headroom and misattribution share.** Nearly free; reframes every existing margin; must be the lab's standard reporting.
2. **C6 placebo ladder and power curve.** Cheap with the existing pipeline. It tells every other agent what effect size is detectable, before they run anything.
3. **C5 blocked splits** (primary k = 14). One parameter change to the existing pipeline, and about 2× the sensitivity.
4. **C8 lineup-card regression.** Moderate cost (game-level PT assembly). It is the only test that sees inside a team, and it answers the owner's "which player owns the run".
5. **C9 teammate-independence slopes.** Cheap with OAA; a direct empirical check of no-double-dipping.
6. **C11 trade-deadline ledger.** Moderate cost. It is the one non-circular way to admit published rWAR into an attribution (not forecasting) test.

Next tier: C14 (highest ceiling, highest cost), C4 (decides the reliever-leverage question fairly), C10, C15.

### Considered and rejected

- **Score systems against each other's WAR** (agreement, rank correlation). Forbidden by the owner, and agreement is not attribution.
- **Full-season same-games reconstruction as a headline.** Circular (REPORT 4.2); a WAR built on RE24 or BaseRuns wins by arithmetic.
- **Pure on/off WOWY without modelling the substitute.** Dropped by the owner (it depends on bench depth). C8 is the version that answers that objection.
- **Injury-return event study as its own test.** Injuries are a subset of C8's sat games, with worse confounding (play-through decline before the IL). Folded into C8.
- **Salary/arbitration or front-office behaviour as a target.** It measures what teams believe, not wins.
- **Next-season forecasting as the yardstick.** WAR is reflective; this is kept only as an appendix-style admission route (REPORT appendix A), and C11 is a better one.
- **Postseason results.** Too few games; heavy leverage and pitching-usage differences.
- **A component-regressed ("true talent") team target.** Regressing BABIP and HR/FB toward the mean makes the target predictive, which breaks the owner's reflective rule. It could serve as a sensitivity check only.

### P1. Blocked other-half test with baseline and placebos (protocol)

1. **Data.** Prior pipeline inputs (`events/<year>.parquet`, `credit/*.parquet`), seasons 1998–2025, 2020 excluded.
2. **Blocks.** For each season, sort every team's games by `date` (then `gid`). For one shared calendar, cut the season's dates into consecutive 14-day blocks from opening day. Blocks alternate A, B, A, … Every game in a block goes to its side, for both teams.
   - Replicates: shift the block start by 0, 3, 7 and 10 days (4 replicates). There is no other randomness.
   - Record churn per team-season (E2 measure).
3. **Systems.** Compute each system's player components from A games only, exactly as the prior `attribution.py` does for its random half. Include the park and schedule terms, with the opponent rates computed from games outside B for the scored team.
4. **Prediction.** Player rate × B playing time (PA for hitters, BF for pitchers, defensive innings for fielders), summed by team, plus replacement wins scaled to B's games. Ballast, intercept and slopes are fitted on 1998–2014 only.
5. **Target.** Neutral BaseRuns PythagenPat wins per 162 in B, from the same park and schedule terms.
6. **Swap** A and B; average the squared errors per team-season over directions and replicates.
7. **Baseline.** Team-only predictor `T_B = a + b·T_A`, fitted on 1998–2014 with both directions.
8. **Floor.** `sqrt(mean((T_A − T_B)²)/2)` on random-half splits of the same seasons (6 random splits, seed 7). The block-split floor minus the random floor gives drift.
9. **Placebos.** C6 L1 (teammate credit shuffle, seeds 1–20), L3 at f = 0.25 and 1.0, and L4 at three σ values.
10. **Score** on 2015–2019 (dev) and, once, on 2021–2025 (lockbox). Report:
    - RMSE per system;
    - paired Δ vs each other system and vs the baseline;
    - headroom (C1) and misattribution share (C7);
    - the minimum detectable f.
    - Use 2,000 bootstrap resamples over team-seasons (seed 2026), resampling a team-season with all its replicates and directions together.
11. **Pass and fail.**
    - The test is valid only if L1 loses with CI excluding 0.
    - A system "attributes better" only if its paired Δ CI excludes 0 on dev and has the same sign on the lockbox.
    - Also run the C17 asymmetry check per system.

### P2. Cross-fitted lineup-card regression (protocol)

1. **Units.** Team-games, 1998–2025, 2020 excluded. For each team-game build:
   - `y` = the team's BaseRuns run margin in that game, using season linear weights over its batting events minus its pitching events. Subtract that game's park term and add the schedule terms, the same values the WAR uses.
   - The PT vector from the events: hitters' PA share; pitchers' BF share; fielders' share of defensive outs at each position (`f2..f9` on each event, weighted by `outs_post − outs_pre` plus BIP chances).
2. **Folds.** Assign each team-season's games to 5 folds by `hash(gid) mod 5`, deterministic. For fold k, compute every player's per-PT rate for each system from games in the other 4 folds of the same season, across all his teams. Shrink with the system's training ballast. A player with no out-of-fold PT gets the replacement rate.
3. **Predictor.** `x_sys(g)` = Σ over players (rate_oof × PT in g), with offensive and defensive parts summed, in runs.
4. **Within-team model.** Demean y and x by team-season (fixed effects). Fit `y_dm = β·x_dm` by OLS on 1998–2014 for reporting. Do not tune: β is the outcome, not a parameter.
5. **Scores on 2015–2025:**
   - β with its CI (target 1);
   - out-of-sample within-team R²: `1 − Σ(y_dm − x_dm)²/Σy_dm²` with β fixed at 1, so no fitting happens on test;
   - the same for the C6 L1 placebo (shuffled rates within team-season, seeds 1–20).
6. **Decompositions,** each the same model on a subset of the variation:
   - (a) the starting-pitcher subset: only pitcher terms vary; hitters are held at team-season means;
   - (b) games where a regular (>60% of team games) is absent;
   - (c) the DH-vs-field days (C12);
   - (d) catcher changes. These tell which component's credit is right.
7. **Confounder controls** (sensitivity, not primary): add covariates for day-after-night game, the opposing starter's handedness, and the opponent starter's out-of-fold rate (which also controls for opposing-pitcher quality beyond team-level schedule). Report β with and without them.
8. **Bootstrap.** 2,000 resamples over team-seasons (seed 2026).
   - A system is better if its paired ΔR² CI excludes 0 and its β CI is closer to 1.
   - The test is valid only if the placebo R² is significantly below every real system's.
9. **Circularity check.** No game in fold k ever contributes to a rate used to predict fold k. Assert this in code by fold id.

### P3. Trade-deadline ledger, admitting real rWAR (protocol)

1. **Events.** For each team-season 1998–2025 (2020 excluded), list every player who joined or left mid-season, from consecutive appearance dates per team in the events. The trade date is the first game with the new team.
   - Keep team-seasons whose roster change is concentrated: ≥60% of incoming and outgoing PT-weighted moves within a 21-day window. The pivot date D is the window's PT-weighted median.
   - Pre = games before D − 3 days; post = games after D + 3 days; drop the 7-day gap.
2. **Rates, pre-trade only.**
   - Our systems: for incoming players, the rate from their pre-D games anywhere; for outgoing players and staying players, the rate from their pre-D games.
   - rWAR (competitor): the bbref `war_daily_bat/pitch` row for the stint that ends before D (the incoming player's old team, `stint_ID`), as WAR / (PA or IPouts) for that stint. Outgoing players: their stint row with this team. Players whose stint spans D for the same team (stayers) use the stint row; that row includes post-D games, so for stayers use our pre-D rate for all systems (common mode), and vary only the movers' rates by system.
   - State the leak: rWAR's season constants use the full season.
3. **Predicted change.**
   - Movers' PT share post-D = the share they actually got. Counterfactual: outgoing players get their pre-D PT share, and the incoming PT share is removed and redistributed to stayers pro rata.
   - `pred_Δ` = Σ (rate × actual post PT) − Σ (rate × counterfactual post PT), in wins per 162.
4. **Observed change.** Neutral BaseRuns win% post minus pre (park and schedule neutralised, C2 or the prior terms), × 162. Subtract the C1 baseline's regression-to-the-mean expectation: `(b − 1)·(T_pre − league mean)`, with b from team-only fits on 1998–2014 at matching block lengths.
5. **Model.** `obs_Δ = α + β·pred_Δ`, all team-seasons pooled, weighted by min(pre, post) games. Report β, R² and the paired difference between systems (ours, rWAR stints, the FG and BR designs), with 2,000 bootstrap resamples over team-seasons (seed 2026).
6. **Pre-declared primary set:** |pred_Δ| ≥ 0.5 wins per 162 for at least one system. Report the full set as secondary.
7. **Validity.** A placebo pivot date (D shifted to a random date at least 30 days from any real move, seeds 1–20) must give β ≈ 0. A system "attributes better" if its β CI includes 1 and its R² is higher with a paired CI excluding 0.
8. **Hygiene.** Write only aggregate β/R² tables. No per-player or per-team rWAR values are written to the committed folder; any intermediate goes in `scratch/` and is deleted.

## Threats

- **The E1 numbers use the raw BaseRuns target,** and mix a six-split floor with four-split system errors. The 12% / 3–4% figures are approximate until redone on the neutral target in one run.
- **E3 is a rough proxy.** It uses full-season rates, hitters only, and a capped ratio. The 1.8× sensitivity ratio is directional evidence only.
- **Chronological splits trade noise for drift.** If drift is large, the floor rises and the gain in sensitivity may vanish; P1 measures this explicitly.
- **C8/P2 selection bias.** Managers rest players non-randomly. Rest days cluster on days with weaker opponents or left-handed starters, which can bias β either way. The controls in step 7 are partial.
- **C11/P3 power.** About 21 big movers a season, unevenly spread over team-seasons. The concentrated-window filter may leave only 100–200 team-seasons in total, and β CIs may be too wide to rank systems.
- **The rWAR admission is not perfectly clean.** Season-level constants leak post-trade information; I judge it small, unmeasured.
- **C14 circularity.** A simulator built with one model structure flatters systems with that structure.
- **Multiple comparisons.** Seventeen ideas, several variants each. Nothing here has been tested on held-out data, and C16 should govern any test that follows.
- **Coding risk.** The E-checks are single-pass scripts with no tests. The churn and baseline numbers are simple, but each was run once.

## Next

- Redo E1 on the neutral target and publish C1/C7 for every system in the prior table (hours).
- Implement P1 with the C6 placebo ladder (about one day; reuses `attribution.py`). This alone says whether 0.2-win margins mean anything.
- Build the game-level PT table for P2 (one to two days), then run decompositions (a)–(d). This is the first evidence on *which player* owns runs.
- P3 after P2, sharing the PT table.
- C4 to settle reliever leverage on a target that can see it.
- C14 as a longer project, once the tests' expected power is wanted before spending lockbox looks.
