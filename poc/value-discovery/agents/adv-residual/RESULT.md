# Adversarial check of: residual-team, residual-player, outliers, by-quality

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

I re-ran the key numbers with my own code. Most reproduce; three readings fail.

- **The missing defensive mirror is a real leak.** v2 gives every double-play and advancement "leftover" to the offence and books nothing on defence. My rebuild matches (SD 11.6 vs 11.5 runs). It barely correlates with v2's pitching and fielding credit (0.04), so adding it is no double count. **But its slope of about 1 against the real-runs residual is forced by arithmetic:** it shows the term is missing, not that fielders earned it.
- **"87% of the miss is noise" holds, a little high.** Split-half gives 85%: about 90% before 2015, 78% after.
- **Gap E repeats (r 0.30, reproduced); pricing explains about half** (my own BaseRuns: held-out R² 0.47; theirs 0.41). Against the real-runs target the repeat falls to 0.14, so it belongs mostly to the target.
- **Top-tenth over-credit reproduces exactly** (v2 −2.0 / −3.4 wins; B-R −2.5 / −1.1). **New:** after 2015, Pythagorean wins on the team's own real runs, a perfect run accountant, show it too: −2.5 (−4.1, −1.3). Most of it is how runs turn into wins, not credit. Binning on a system's own prediction cannot create it.
- **The decided-games fix reproduces for v2 (50%) but removes only 12-30% of Pythag's similar tilt.**
- **Overturned:** bullpen deployment "8-10%" falls to 1-2% once the reliever's rate excludes the plays being weighted. It was circular.
- **residual-player's context share (55%) is confirmed:** context terms carry over with movers at slopes 0.8-1.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| RT-T1a / OL-O12-13 Mirror exists: leftover credited to offence, nothing to defence | **confirmed** | Code: war-v2 SPEC lines 37-38, `s1_extras.py` (defence gets wp, ball-in-play result only). My rebuild correlates 0.998 / 0.991 / 0.958 with theirs (dp / adv / alone). League sum 0 to 1e-13. Corr with v2 pitching+fielding 0.04 |
| RT-T1b Fixing it is not a double count | **confirmed** | Not in v2's defence pot under any name (corr with fielding 0.12, pitching 0.01). Defence pot = linear weight + park + schedule + running game |
| RT-T1c Slope ~1 against the real-runs residual is evidence the mirror is a missing credit | **weakened** | Reproduced: 0.93 (0.74, 1.14) fit, 0.80 (0.53, 1.07) confirm; RMS 2.92→2.69, 2.85→2.72, the same as theirs. But real runs allowed − linear-weight runs allowed = state sequencing + opponents' leftover, an exact identity (error 3e-14). The leftover is 27% of it and nearly uncorrelated with the rest, so the slope must be about 1. It proves "omitted", not "earned by fielders". Against actual wins: within noise |
| RT noise share of R2 is 87% | **confirmed, slightly high** | Mine: analytic game bootstrap 88%, odd/even 85% (signal 95% interval 2-26%). By era 94% / 79% (bootstrap), 90% / 78% (split-half). Year-to-year r 0.177 (0.107, 0.249) bounds noise at about 82% or less if the trait is stable |
| RT resampling design understates noise | **refuted** | R2 is a plain sum over games, so the game bootstrap is exactly n × var(game residual). If anything it overstates noise: changes within a season count as noise |
| RT 890-pair screen survivors beyond chance | **confirmed, with a caveat** | Null expectation at the fit stage is 890 × 5.6e-5 ≈ 0.05; 70 survive. But they are 33 distinct candidates on overlapping layers, 31 of them arithmetic. They are not 70 independent findings |
| OL-O9 Gap E repeats (r 0.30) | **confirmed; reading weakened** | Mine: 0.301 (0.234, 0.365), n 750. Against the real-runs target (N0 − v2) the repeat is only 0.135. Pricing itself repeats 0.57. The repeat is mostly the target's formula persisting with team style |
| OL-O10 Pricing (BaseRuns+ vs linear weights) explains ~41% of Gap E | **confirmed** | My own BaseRuns+ (not target-principles' code): held-out R² 0.472 (0.378, 0.543), coefficient 0.45. Quality alone 0.245, the same as theirs |
| OL "76% of Gap E is bookkeeping" | **weakened (wording)** | That 0.76 counts a fitted over-spread slope (quality) and v2's own advancement leftover, which sits in Gap E by construction. "Explained by known differences between v2 and the target" is accurate. "Bookkeeping" oversells the quality term. Adding quality to pricing did not help held out in my version (0.44) |
| BQ-Q2 Every system over-credits the best tenth | **confirmed (numbers); reading weakened** | Mine: v2 −1.96 (−2.97, −0.64) / −3.36 (−5.13, −1.53); B-R −2.52 (−3.94, −1.23) / −1.07 (−3.11, +0.73). After 2015, Pythag on real runs shows −2.54 (−4.14, −1.27), N0 −2.46, N2x −2.05. It is run accounting in general, the targets included, not WAR in general |
| BQ binning creates the tilt (errors in variables) | **refuted** | Simulation: a system equal to true quality shows +0.0 at the top. Only noise that has nothing to do with wins creates a tilt (SD 2 / 3 / 4 wins → −0.6 / −1.3 / −2.3). v2 after 2015 would need about 4.5 wins SD of such noise. The shared Pythagorean tilt explains it better |
| BQ-C3 Decided-game runs explain 46% of v2's held-out tilt | **confirmed for v2; weakened as a cause** | Mine: +0.040 (+0.020, +0.060) = 50%, paired bootstrap. The same removal on Pythag moves its slope 12% (+0.008; −0.012, +0.030), or 30% at a linear price. Pythag's top tenth stays at −1.9 to −2.3. For v2, part of the effect is the refitted price (k 0.99 → 1.22) |
| BQ-T3 Bullpen deployment explains 8-10% of residual A | **overturned** | Same-season rate reproduces it: r 0.29 / 0.28, 8.2% / 7.7%, slope 1.15. Rate from the pitcher's low-leverage PAs only: r 0.11 / 0.09 (1.2% / 0.8%), slope 0.3. Prior-season rate: 2.1% / 0.7%. Circular. About 1-2% is left, which matches residual-team's nothing-fitted 1.6% and outliers' refutation |
| RP-R1-ctx Context explains 55% of the pitchers' mover gap | **confirmed** | Reproduced 0.55 on their pairs table. 78% of the closure comes from stayers' r falling (0.395 → 0.313), the signature of context they carry. In movers, value changes follow context changes: role 0.96 (0.32, 1.54), staff 0.78 (0.45, 1.08), park 0.97 (joint). Context changes are uncorrelated with each other (abs r ≤ 0.05): no collinearity |
| RP K/BB/HR staff term | **weakened** | Movers' slope on the staff term is 0.58 (0.20, 0.93) for K/BB/HR. Only part of what it removes travels as context; the rest may be selection (good organisations keep good pitchers) |
| RP regression to the mean in mover/stayer | **covered, partly** | A gap in correlations is not biased by regression to the mean itself. Selection of noisy seasons into the movers is their "composition" term (46%), which does not replicate for pitchers in 2015-25 (they say so). Their intervals are 90%, not 95% |

## Details

All scripts are in this folder. They run from the worktree root (or this folder) under `nice -n 19`, one core, each under 3 minutes, under 1.5 GB. Seed 20261130. 2020 is excluded. Fit 1998-2014, confirm 2015-2025. Outputs are in `results/*.txt|csv`, aggregates only. No rWAR or fWAR value per team or player is written anywhere outside `scratch/`, and my B-R team totals stay in memory.

| script | what it re-derives | inputs |
| --- | --- | --- |
| `a_mirror.py` | leftover per PA from scratch (dre − mean dre by season × event × base-out state); double-play / advancement / bases-empty pieces; per team-season offence and defence sums | `$WARDATA/events` |
| `a_mirror_test.py` | agreement with residual-team; correlation with v2 credit; the identity; slopes against N0 − v2 and actual − v2 | mine + by-quality's team table (v2 totals, N0) |
| `b_noise.py` | noise share of R2: analytic bootstrap, odd/even games, year-to-year bound | by-quality's per-team-game v2 rows |
| `c_quality.py` | own B-R per-stint loader; top/bottom tenth by own prediction (deciles recomputed in every draw); Pythag/N0/N2x benchmarks; errors-in-variables simulation | raw `bbref/war_daily_*.txt`; team table |
| `c_decided.py` | own decided-state runs (win expectancy ≥ .95 or ≤ .05 before the play); refit-and-score design applied to v2 and to Pythag | events; team table |
| `d_gapE.py` | own BaseRuns+ and linear weights per team; pricing term; held-out R²; year-to-year | events; team table |
| `e_deploy.py` | bullpen deployment with same-season, low-leverage-only and prior-season reliever rates | events; team table |
| `p_check_pairs.py` | residual-player's mover pairs: where the closure comes from, slopes of change on context change | residual-player's `scratch/pairs_pitcher_*.parquet` |

My B-R totals match by-quality's to within 0.39 wins for every one of the 840 team-seasons (correlation 1.0000; 840 of 840 matched). My decided-state run differential matches theirs at r 1.000. The leftover rebuild matches residual-team's rows per team-season at r 0.96-1.00.

### 1. The missing defensive mirror (worry 1)

**Reading the code.** War-v2's SPEC says it directly: "Team offence credit = the team's events at linear weight + park + schedule + its whole leftover" and "Team pitchers + fielders + catchers = events allowed at linear weight + park + schedule + steals, wild pitches, passed balls" [read: agents/war-v2/SPEC.md lines 37-38]. In `s1_extras.py` the leftover goes to batters and runners (`dp_bat`, `adv_bat`, `br_*`). The defence builds only `wp_def` and `res_*`, the ball-in-play result beyond batted-ball type at linear weight. A double play is an out at the out's linear weight; its extra value lives only in the leftover. So the leak is real. v2's claim that "each seam is a pure move" holds inside the defence, not across offence and defence: per team the books do not balance. They do balance league-wide each season (my sum: about 1e-13).

**Is it already in the defence pot?** No. The correlation of the mirror with v2 fielding credit is 0.12, with pitching 0.01, with the two together 0.04. Adding it moves credit that nobody holds now. It is not a double count. One small piece is unchecked: between-PA plays (`np`: balks, pickoffs, defensive indifference) go in full to runners. Steals, wild pitches and passed balls are mirrored on the defence; the rest may not be.

**Why the slope is not evidence of attribution.** For every team-season:

real runs allowed − linear-weight runs allowed = state sequencing (event value in its base-out state minus its flat weight) + opponents' leftover.

This holds to 3e-14 in my rebuild. The leftover is 27% of the left side's variance and the cross term only 3%. Any real-runs target therefore contains the opponents' leftover with coefficient 1, and v2's credit contains it with coefficient 0. So a regression of N0 − v2 on it must give a slope near 1, minus attenuation from the Pythagorean step and the other noise. My numbers: 0.93 (0.74, 1.14) fit and 0.80 (0.53, 1.07) confirm, against residual-team's 0.97 and 0.84. RMS 2.92 → 2.69 and 2.85 → 2.72, the same as theirs. Against actual wins: 0.61 (0.33, 0.89) and 0.84 (0.34, 1.30), RMS 4.46 → 4.42 and 4.90 → 4.81, within noise.

So this test can only confirm what the code already shows: v2 leaves the term out. Whether it belongs to the fielders and pitcher, or should be dropped from both sides as luck, is a design choice. The consistency argument (if it is credit on offence, it is credit on defence) is the real case, and it is sound. residual-team says this in its Threats. outliers' "supported (new credit)" claims more than the evidence shows. Nobody has run a player-level or play-level check of who earned it.

### 2. Noise floor and the screen (worry 2)

R2 per team-season is a plain sum over games of (win − replacement share − v2 WAR that game), times 162/g. So the variance of resampling games is exactly g × var(game residual). That is what residual-team's 200-draw bootstrap estimates.

| estimate | all | 1998-2014 | 2015-2025 |
| --- | --- | --- | --- |
| total SD of R2 (wins) | 4.63 | 4.46 | 4.90 |
| noise SD, analytic game bootstrap | 4.33 | 4.33 | 4.35 |
| noise share, bootstrap | 0.88 | 0.94 | 0.79 |
| odd/even-game r | 0.079 | 0.051 | 0.124 |
| noise share, split-half (1 − Spearman-Brown) | 0.85 (0.74, 0.98) | 0.90 | 0.78 |

- **Does the design understate noise?** No. For iid games it is unbiased. Changes within a season (trades, injuries) are counted as noise, so it overstates slightly.
- **A consistency check.** The year-to-year r of R2 is 0.177 (0.107, 0.249). A correlation across seasons cannot exceed the share of variance that is signal within a season. So if the trait is stable, noise is at most about 82%. The 87% sits at the top of the plausible range.
- **Honest wording:** "80-88% noise; about 90% before 2015, about 78% after." The conclusion that most of the miss is game-sampling noise stands. More structure since 2015 fits the runs-to-wins drift.
- **The screen.** Bonferroni at the fit stage leaves an expected 0.05 false passes under the null, so 70 survivors are not chance. Their "about 2 by chance" is the expected false passes at the confirm stage among the 80 fit-passers, which is correct. The 70 pairs are only 33 candidates spread over overlapping layers; 31 are mechanical and the rest are batting and pitching style. They should not be read as 70 independent leads.

### 3. Gap E repeat and pricing (worry 3)

- **Repeat.** Gap E (N2x − v2), year to year by franchise (MON→WAS, FLO→MIA, OAK→ATH): **0.301 (0.234, 0.365)**, n 750. That is exactly theirs. N0 − v2 repeats at only **0.135**.
- **Pricing.** I wrote my own BaseRuns+: the Smyth form plus steals, caught stealing, double plays and reached on error [memory]. Each season's multiplier is solved so league BaseRuns equals league runs. Linear weights are the season mean dre by event, plus steals and caught stealing, scaled to league runs. Pricing is (BaseRuns+ − linear weights), each taken above the season's average team, offence minus defence, in wins.
  - SD 2.89 wins; correlation with Gap E 0.62.
  - Fit 1998-2014 and test 2015-2025: held-out R² **0.472 (0.378, 0.543)**, coefficient 0.45 (outliers: 0.41 and 0.60).
  - Quality alone: 0.245, identical to theirs.
  - Pricing itself repeats at 0.57. What is left after pricing repeats at 0.27.
- **Reading.** "Gap E is real and repeats" is true of the difference between the target's formula and v2's. It is not evidence of value nobody has credited. outliers labels pricing "target arithmetic" in its table, but its summary line could be read as a value lead.

### 4. Top-tenth over-credit, binning and decided games (worry 4)

Top and bottom tenth of each system's own predicted wins, actual − predicted, 1,000 bootstraps with deciles recomputed in each draw (`results/quality_topdecile.csv`):

| system | top tenth 1998-2014 | top tenth 2015-2025 | bottom 1998-2014 | bottom 2015-2025 | slope 2015-2025 |
| --- | --- | --- | --- | --- | --- |
| v2 | −1.96 (−2.97, −0.64) | −3.36 (−5.13, −1.53) | +0.95 | +1.27 | −0.09 |
| B-R published, per stint (aggregate only) | −2.52 (−3.94, −1.23) | −1.07 (−3.11, +0.73) | +2.20 | −0.34 | −0.02 |
| P0: Pythag on the team's own real runs | −0.69 (−1.69, +0.29) | **−2.54 (−4.14, −1.27)** | +0.37 | +0.46 | −0.07 |
| N0: neutral Pythag on real runs | −1.31 (−2.35, −0.25) | −2.46 (−4.30, −1.01) | +0.29 | +0.59 | −0.06 |
| N2x: neutral BaseRuns+ | −1.20 (−2.43, +0.19) | −2.05 (−4.14, −0.16) | +0.36 | −0.81 | −0.02 |

- **by-quality's numbers reproduce exactly** for v2 and B-R.
- **The reading needs to change.** P0 credits every real run once, so it has no attribution and no credit leaks. After 2015 it still over-predicts the best tenth by 2.5 wins. So about three quarters of v2's −3.4 since 2015 is the step from runs to wins, which every run-based system shares, the targets included. Before 2015 P0 shows only −0.7 (interval spans 0), so v2's −2.0 there is about 1.3 wins beyond it.
- **Binning (errors in variables).** I simulated a true quality T with P0's spread and luck with the observed SD of actual − P0.
  - A system equal to T shows no tilt: top −0.02, slope 0.000.
  - Adding noise that has nothing to do with wins, SD 1 / 2 / 3 / 4 wins, gives a top tenth of −0.15 / −0.63 / −1.33 / −2.25.
  - So binning on a system's own prediction does not create the tilt by itself. v2's 2015-25 tilt would need about 4.5 wins SD of win-irrelevant credit, far more than any known leak (the mirror is 1.2). The shared Pythagorean tilt is the better explanation.
  - Binning by **actual** wins does build in a large effect; by-quality handled that correctly.
- **Decided games.** I rebuilt decided-state runs myself; they match theirs at r 1.000, 128 runs a team-season. Same design: remove at a per-run price, refit one constant on 1998-2014, score 2015-2025, paired bootstrap:

| variant | constant | held-out slope | top tenth |
| --- | --- | --- | --- |
| v2, refitted | 0.991 | −0.080 | −3.16 (−5.03, −1.37) |
| v2 minus decided runs | 1.221 | −0.040 | −1.90 (−3.40, −0.37) |
| P0, refitted | 1.001 | −0.074 | −2.58 (−4.34, −1.15) |
| P0 on runs outside decided states | 1.122 | −0.065 | −2.28 (−3.60, −0.97) |
| P0 minus decided runs at a linear price | 1.289 | −0.051 | −1.87 (−3.20, −0.70) |

- **For v2** the slope change is +0.040 (+0.020, +0.060), 50% (theirs +0.037, 46%). Confirmed.
- **For Pythag** the same idea removes 12% (+0.008; −0.012, +0.030), or 30% at a linear price, and the top tenth stays at −1.9 to −2.3. If garbage time were the cause of the shared tilt, it should fix Pythag as well. It does not.
- **For v2**, part of the gain comes from the refit itself: the remaining credit is stretched by 22% (0.99 → 1.22). That interacts with the drift in wins per run after 2015.
- by-quality already notes that decided states lean on game results; that stands too.

### 5. Bullpen deployment (by-quality T3; also residual-team T3 and outliers O4)

Term per team-season: the sum over relief PAs of (leverage − 1) × the reliever's run-prevention rate per batter (linear-weight runs), centred per league-season, in wins. Correlation with residual A (actual − v2):

| reliever rate used | 1998-2014 r (95%) | share | slope | 2015-2025 r (95%) | share | slope |
| --- | --- | --- | --- | --- | --- | --- |
| all his PAs this season (like by-quality) | +0.286 (+0.207, +0.354) | 8.2% | 1.15 | +0.277 (+0.179, +0.376) | 7.7% | 1.15 |
| only his low-leverage PAs this season | +0.107 (+0.024, +0.198) | 1.2% | 0.31 | +0.091 (−0.023, +0.207) | 0.8% | 0.30 |
| his previous season (a rate carried over) | +0.144 (+0.057, +0.237) | 2.1% | 0.49 | +0.086 (−0.030, +0.190) | 0.7% | 0.29 |

- The same-season version reproduces by-quality's 8-10%. It is circular: the rate contains the high-leverage outcomes it then weights.
- The low-leverage-only rate is noisier, so some fall is attenuation. Its SD is larger (1.5 vs 1.1 wins) because of that noise. But attenuation of that size cannot take r from 0.28 to 0.10.
- The honest size is about 1-2%. That agrees with residual-team's nothing-fitted alignment (1.6%) and with outliers' refutation (O4).
- residual-team's four-term bullpen model (6.1% held out against 3.3% in the fit era) was not re-run. A held-out share twice the fit-era share is unusual and worth a second look.
- **The prior-season version assumes the reliever is as good as he was the year before** (owner's stability objection). It is used here only to break the circularity, never as credit.

### 6. residual-player's context share (worry 5)

This check ran on residual-player's own pair table (2,301 stayer and 494 mover pitcher pairs). It is not an independent rebuild of their ledger.

- The 55% reproduces: r stay 0.395 → 0.313, r move 0.202 → 0.226.
- **Where the closure comes from.** 0.43 of the gap is stayers falling and 0.12 is movers rising. That is what real context predicts: a stayer keeps his park, role and staff, so they inflate his year-to-year r.
- **Regression or selection instead of context?** If a context term is real, a mover's change in value should follow his change in that term with slope 1.
  - Role: 0.96 (0.32, 1.54). Staff level: 0.78 (0.45, 1.08). Park: 0.97 (joint fit).
  - Context changes are almost uncorrelated with each other (park-role 0.05, park-staff −0.04, role-staff 0.01), so the shares are not an artefact of collinearity.
  - For the K/BB/HR piece the staff slope is 0.58 (0.20, 0.93). Part of that adjustment does not travel, so the 18% context share there is an upper bound.
- **Regression to the mean** does not bias a gap in correlations directly. The live risk is that noisier seasons are the ones that get traded, which is their "composition" term. They report that it does not replicate for pitchers in 2015-25.
- **Intervals and stability.** Their intervals are 90%, labelled as such in their tables but not in the summary. The stability assumption is stated in their Threats.

### Variants tried here

- Mirror: three pieces, two targets, two eras; one definition.
- Noise: three estimators.
- Quality: five systems, two eras, one decile scheme; one simulation with five noise levels.
- Decided games: five variants.
- Gap E: one BaseRuns+ form, three models.
- Deployment: three rate definitions.
- Pairs: two components.

About 60 intervals in all, none corrected for multiplicity. No target or definition was changed after seeing a result, except two things in `c_decided.py`: the linear-price Pythag variant was added after the first Pythag variant, and I fixed an unpaired bootstrap. Both are reported.

## Threats

- **Shared inputs.** My v2 team totals, N0 and N2x are read from by-quality's scratch, which was built with war-v2's and target-principles' code. A bug upstream of those would pass through every agent and through me alike. The events, the leftover, B-R totals, decided runs, BaseRuns+ and deployment are my own code.
- **The pairs check reuses residual-player's table.** It tests their reasoning, not their ledger arithmetic.
- **My BaseRuns+ differs from target-principles'** (from memory; coefficients untuned). The agreement on pricing (0.47 vs 0.41) supports the idea, not their exact number.
- **Wins per run** uses the PythagenPat slope at the league average, x/(2 × runs per game) with x = (runs per game)^0.287 [memory, standard form]. It is a little off for extreme teams.
- **The low-leverage reliever rate is noisier than the full rate.** Part of the fall in the deployment correlation is attenuation; I did not estimate it formally.
- **B-R totals** are summed per stint row from the published daily files, with batting rows (pitchers' hitting included) plus pitching rows, on a .294 replacement scale. Nothing earned with another team is counted (owner's traded-player rule). FanGraphs (second-hand) was not checked.
- **Year-to-year correlations** pair franchise codes. A few relocations are mapped by hand.

## Next

1. **Decide the mirror by design, then validate it at play level.** The team-level slope cannot decide it. Either give the defence the leftover (double plays to pitcher and pivot men, checked against ground-ball rate and Statcast infield data; advancement to outfielders, checked against Statcast arm strength in 2023-25), or drop it on both sides. Add "offence leftover + defence mirror = 0 per game" to `conserve.py`.
2. **Report every system's top-tenth tilt next to Pythag's.** After 2015 the main fix belongs in the runs-to-wins step (r2-drift's season shape factor), not in player credit. Only the part beyond Pythag (about 0.9 wins after 2015, about 1.3 before) is a credit question.
3. **Drop bullpen deployment as an "8-10% lead".** If it is pursued as manager value, use leave-out reliever ratings (low-leverage or other-season) and the reliable alignment measure, timed before promotion.
4. **Re-run residual-team's four-term bullpen model** with leave-out ratings. Its held-out share is above its fit-era share.
5. **Mirror for between-PA plays** (balks, pickoffs, defensive indifference): check whether the defence is charged or credited for them.
