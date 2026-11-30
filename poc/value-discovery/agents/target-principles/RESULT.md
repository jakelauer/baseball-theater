# What should "wins a team should have based on team performance" mean? A target from first principles

## Summary (max 250 words; the lead reads this first)

I built a ladder of team-win targets, from real wins down to fully "luck-stripped". For each step I measured how much of what it removes repeats for the same team (odd vs even games; year to year). Data: 810 team-seasons, 1998–2025, 2020 out.

The rule: strip a step only if what it removes mostly does not repeat.

- **Real → PythagenPat strips luck.** The gap repeats about 0% (1998–2014) and 18% (2015–2025, interval includes 0). Year to year r = 0.08. Bullpen quality does not predict it (r = 0.03).
- **Order of events is mostly luck.** Offence repeats 0–23%, defence 20–39%. "Hitting with runners on" is not a team skill here.
- **Basic BaseRuns strips skill.** It ignores steals, caught stealing, double plays, errors and wild pitches, which repeat 45–61%. BaseRuns+ adds them back.
- **Regressing balls in play or homers per fly strips skill.** Those layers repeat 40–83%. That target misses franchises' real wins by 3.7 wins/162 for good; BaseRuns+ by 1.5.
- **Park and schedule repeat 90%.** They go by the owner's neutrality rule, not as luck.

**Recommendation.**
- Primary: **neutral BaseRuns+ PythagenPat (N2x)**.
- Secondary: neutral Pythag on real runs (N0); neutral basic BaseRuns (N2, the prior "third"); real wins.
- N2x shares its arithmetic with sequencing-neutral linear-weights WAR. So a system wins only if it ranks first on N2x **and** does not lose on N0 and real wins.

The reliability-weighted blend predicts other games best but strips plays that happened. Sensitivity check only.

## Verdict table

| id | idea | status | one-line evidence |
| --- | --- | --- | --- |
| T1 | Real→Pythag strips only luck (run-to-win conversion) | supported | Split-half signal share 0.00 [−0.19, 0.16] train, 0.18 [−0.04, 0.35] test; year-to-year r 0.08 |
| T1b | Exception: good bullpens beat Pythag | refuted | r(gap, other-half bullpen runs saved) = 0.03 [−0.02, 0.08]; slope 0.06 wins per 10 runs |
| T2a | Offence order of events (after BaseRuns+) is luck | supported (mostly) | Share 0.23 [0.05, 0.36] train, 0.00 [−0.28, 0.20] test, 0.05 on the road |
| T2b | Defence order of events is luck | inconclusive | Share 0.39 train, 0.20 test, 0.08–0.17 road; year-to-year 0.21. About a third may be real |
| T2c | Exception: hitting with runners on is a team skill | refuted | Offence order-of-events share ≈ 0 in test. Low-strikeout teams beat BaseRuns slightly (r −0.10), worth about 0.2 wins |
| T3 | Basic BaseRuns strips only order luck | refuted | The part it misses (steals, DPs, errors, wild pitches) repeats 0.47 / 0.61 (off / def) train, 0.45 test; BaseRuns+ cuts persistent miss 1.62→1.49 |
| T4 | Component-regressed target (league BABIP, league HR per air ball) | refuted as primary | Those layers repeat 0.40–0.83, year-to-year 0.40–0.61; persistent franchise miss 3.70 vs 1.49 wins/162 |
| T5 | Park + schedule step is luck | n/a (context) | Repeats 0.91; removed by the owner's rule. Pooled real-win slope barely moves (0.996→0.991) |
| T6 | An RE24 target ≈ Pythag on real runs; a WPA target ≡ real wins | supported | Team RE24 = runs minus each inning's start value (corr 0.86 with runs); max \|(W−G/2) − team WPA\| = 0.82 wins |
| T7 | Pooled real-win check picks a target | partly | It ranks targets by how much persistent skill they strip (P0 0.89 < P2SEQ 1.27 < P2x 1.49 < P2 1.62 < BLEND 1.72 < P4 3.70). Taken alone it favours stripping nothing |
| T8 | Predicting real wins in other games | supported for BaseRuns family | Other half, test: P2 0.660, P2x 0.655, P0 0.638, real 0.615, P4 0.644, BLEND 0.678. Next season: P2 0.575, P2x 0.571, P0 0.560, P4 0.487 |
| T9 | Reliability-weighted blend (step 4) | built; sensitivity only | Best other-half predictor (+0.02 r vs P2, CI excludes 0). Worse persistent miss (1.72) than BaseRuns+, and it strips real performance |

## Details

**Files.** `build.py` builds the per team-game table (about 2 min). `ladder.py` holds the targets and layers. `analyze.py` runs every statistic (about 6 min, 1 core, seeded). `results.out` is the full output; every number here comes from it.

**Data.** Retrosheet events via the prior study's `events/*.parquet` (read-only), regular season only, 132,972 team-games. Totals match the prior `team_targets.parquet`: real wins within 0.5 (ties), and r = 0.99999 with the prior `w_bsr` and `w_third`. The park factor is a copy of `poc/war/assemble.py`. 2020 is excluded everywhere. Train 1998–2014 (510 team-seasons); test 2015–2025 (300).

### 1. The candidates, in plain words

All are in wins per 162 games. Each layer L is the difference between two neighbouring targets, so the layers add up exactly. "SD" is the spread across team-seasons, in wins.

| target | what it calls performance | what it calls luck | WAR design that shares its arithmetic |
| --- | --- | --- | --- |
| real wins | everything | nothing | WPA-based WAR: team WPA ≡ W − G/2, checked to within 0.82 wins |
| P0: PythagenPat on real runs | the runs scored and allowed | turning runs into wins: close games, bullpen timing (L1, SD 4.0) | RE24 WAR (team RE24 = runs minus each inning's start value); runs-allowed pitcher WAR |
| P2x: BaseRuns+ (my extension) | every event, including steals, CS, DPs, reaching on error, WP/PB/BK | the order events came in: offence L2o (SD 2.2), defence L2d (SD 2.3) | sequencing-neutral linear-weights WAR with baserunning and errors (the prior `war_seq`) |
| P2: basic BaseRuns | hits, walks, HBP, total bases, HR | order, **plus** steals, DPs, errors, wild pitches (L3o SD 1.2, L3d SD 1.3) | linear-weights batting without baserunning |
| P4: component-regressed | strikeouts, walks, batted-ball counts | each team's BABIP and HR per air ball, both sides (L4ob 2.9, L4oh 4.5, L4db 3.0, L4dh 2.8) | FIP (defence BABIP stripped) / xFIP (HR per fly stripped too) on the pitcher side |
| N0 / N2x / N2 / N4 | the same, in a neutral park against a neutral schedule | park and schedule too (Lctx, SD 1.3) | any WAR with park and schedule adjustment |

BaseRuns+ [memory, adapted from the Smyth/Tango extended forms; coefficients not tuned]:
- A = H + BB + HBP + ROE − HR − CS − GDP
- B = m(1.4 TB − 0.6 H − 3 HR + 0.1 (BB + HBP + ROE) + 0.9 (SB + WP + PB + BK − CS − GDP))
- C = AB − H − ROE + CS + GDP, D = HR
- runs = AB/(B+C) + D, with m set each season so league BaseRuns+ equals league runs

Its runs error per team-season is 21.3 / 22.4 (scored / allowed), against 22.1 / 23.7 for basic BaseRuns. Neutralisation follows `poc/war/targets.py`: divide runs by the park factor and by opponents' BaseRuns+ quality, measured in their games against everyone else.

Ladder order is real → P0 → P1 (offence order) → P2x (defence order) → P2 (non-hit events) → P3 (offence BABIP, then HR per air ball) → P4 (defence BABIP, then HR per air ball). The parenthesis names the layer each step strips. Only this one order was run.

**Why repeatability is the test.** If a layer is a property of the team's players, it shows up again in their other games. Stripping it would then mis-state what they did. If it does not repeat, nothing about the players produced it, so no player can be credited for it.

Repeatability is a *lower bound* on performance: a hot streak that did not repeat was still played. So a layer should be stripped only when it repeats little **and** it is not a record of what happened on individual plays. Order of events and runs-to-wins conversion are properties of how plays were arranged, not of any one play. A ball-in-play outcome is the play itself.

### 2. Signal share of each layer (step 1)

Method:
- Split each team-season into odd- and even-numbered games, and correlate the two halves across team-seasons, demeaned within season.
- Step the correlation up to a full season with Spearman-Brown (2r/(1+r)): the share of a layer's full-season spread that is persistent within the season.
- Intervals: 1,000 bootstrap resamples over team-seasons.
- This is split-half *reliability of a descriptive quantity*, allowed by COMMON.md. It is not a half-season attribution test.

| layer | train 98–14 | test 15–25 | road only, all yrs (81-game basis) | year-to-year r (all / high roster continuity) | reading |
| --- | --- | --- | --- | --- | --- |
| L1 conversion | 0.00 [−0.19, 0.16] | 0.18 [−0.04, 0.35] | 0.07 | 0.08 / 0.04 | luck: strip |
| L2o offence order | 0.23 [0.05, 0.36] | 0.00 [−0.28, 0.20] | 0.05 | 0.19 / 0.20 | mostly luck: strip |
| L2d defence order | 0.39 [0.27, 0.48] | 0.20 [−0.03, 0.37] | 0.13 | 0.21 / 0.21 | mixed |
| L3o offence non-hit events | 0.47 [0.38, 0.55] | 0.45 [0.32, 0.55] | 0.28 | 0.32 / 0.36 | skill: keep (use BaseRuns+) |
| L3d defence non-hit events | 0.61 [0.53, 0.67] | 0.45 [0.31, 0.55] | 0.36 | 0.28 / 0.33 | skill: keep |
| L4ob offence BABIP | 0.58 [0.50, 0.64] | 0.49 [0.35, 0.59] | 0.36 | 0.40 / 0.38 | mostly skill: keep |
| L4oh offence HR per air ball | 0.83 [0.81, 0.86] | 0.81 [0.76, 0.85] | 0.61 | 0.55 / 0.61 | skill: keep |
| L4db defence BABIP (pitching + fielding) | 0.55 [0.46, 0.62] | 0.63 [0.53, 0.71] | 0.34 | 0.42 / 0.41 | mostly skill: keep |
| L4dh defence HR per air ball | 0.55 [0.46, 0.62] | 0.40 [0.23, 0.52] | 0.28 | 0.43 / 0.40 | mostly skill: keep |
| Lctx park + schedule | 0.91 | 0.86 | — | 0.50 / 0.54 | context: remove by rule |

Notes:
- **Roster continuity** is the share of next season's PA plus batters faced by players already with the franchise; median 0.69. "High" means at or above the median (375 pairs).
- **Road-only numbers come from 81-game halves pairs.** Stepped up to 162 games (2r/(1+r) once more), they are close to the all-games values. For example L4ob goes 0.36→0.53 (against 0.58), L4db 0.34→0.50 (against 0.55), L2d 0.17→0.28 (against 0.39). So the home park explains only a small part of what repeats. One exception: defence order of events loses about a quarter of its repeatable share on the road.
- **Not a formula artifact.** Partialling the half's own OBP/SLG (for L2) and |run differential| and run environment (for L1) changes nothing material (results.out, "formula inputs partialled out").
- **Why basic BaseRuns misleads.** Its single step (the prior study's real → bsr) repeats only 0.12 / 0.39 (off / def). The repeatable non-hit part is hidden by the order luck it is mixed with. The team's steal/CS/DP rate in one half predicts L3o in the other at r = 0.28 [0.23, 0.33].

**The known exceptions** (other-half designs, so the two sides share no luck):
- **Bullpen.** The gap between real wins and Pythag barely tracks bullpen runs saved vs league relievers (r = 0.028 [−0.02, 0.08]) or bullpen strikeout rate (r = −0.005). In the same season it is r = 0.04, about 0.06 wins per 10 bullpen runs saved. Bullpen quality itself repeats well (0.62), so the test had a real bullpen to find. [memory: the claim that good bullpens beat Pythag is common lore; not reproduced here.]
- **Hitting with runners on.** Offence order of events does not repeat in test years. It does not track how often a team bats with runners in scoring position (r = 0.02). It tracks low strikeout rate a little (r = −0.10 [−0.15, −0.05]; about 0.2 wins for one SD of strikeout rate). That is more likely BaseRuns not valuing productive outs than clutch skill.

### 3. Formula-neutral checks on the targets (step 2)

**a. Same season** (wins per 162):
- RMSE against real wins: P0 4.02, P2x 4.80, P2 4.88, P4 8.06, BLEND 4.87.
- Slope of real wins on the target, pooled over all teams: 0.97 to 1.01 for P0 / P2x / P2 / N-versions; 1.38 for P4.
- P4 is far too compressed: SD 6.8 against 12.1 for real wins. It treats much of what separates good teams from bad as luck.

**b. Pooled franchise windows.**
- Method: RMSE of the mean (real − target) over k consecutive seasons per franchise, for k = 1 to 10, then a fit of RMSE² = a/k + b. The a part averages away; b is a persistent miss that no amount of pooling removes.
- Bootstrap over 30 franchises, 300 reps.
- Results, √b in wins/162: P0 0.89 [CI of b 0.3–1.4]; P2SEQ 1.27; P2x 1.49; P2 1.62; BLEND 1.72; BLENDR 2.30; P4 3.70 [b 9.2–19.4].
- At k = 10, RMSE runs from 1.41 (P0) to 3.67 (P4).
- Reading: this check orders targets by how much *persistent* (skill) they strip. It cannot pick a target alone, because real wins itself would score 0. It does rule out P4. And it shows BaseRuns+ strips less skill than basic BaseRuns.
- Neutral targets are left out of this check on purpose: a team's schedule persists, so removing it must miss that franchise's real wins. Pooled over all teams, their slope is unchanged.

**c. Predicting real win% in other games.** This is a property of the target, not of any WAR. Correlation is used, so uniform shrinkage gets no reward.

| target | odd↔even games, train | odd↔even games, test | next season, all | next season, high continuity |
| --- | --- | --- | --- | --- |
| real | 0.550 | 0.615 | 0.545 | 0.537 |
| P0 | 0.561 | 0.638 | 0.560 | 0.563 |
| P2x | 0.565 | 0.655 | 0.571 | 0.562 |
| P2 | 0.566 | 0.660 | 0.575 | 0.575 |
| P4 | 0.540 | 0.644 | 0.487 | 0.477 |
| BLEND | 0.598 | 0.678 | — | — |

- On test years, real and P0 lose to P2 with paired CIs excluding 0. P2x vs P2 is a tie: [−0.013, +0.002].
- Stripping order luck makes a target track the team's real wins elsewhere better. Stripping ball-in-play and home-run outcomes makes it worse.
- Neutral versions predict real wins slightly less well (N2 0.651 vs P2 0.660, test), as expected: real wins include the schedule.
- Caveat: this check rewards predictiveness, which is not the goal of a reflective WAR. It is used only to show that what BaseRuns strips is mostly noise.

### 4. Blended target (step 4)

- **Weights:** the train-years split-half signal shares, clipped to [0, 1]: L1 0.00, L2o 0.23, L2d 0.39, L3o 0.47, L3d 0.61, L4ob 0.58, L4oh 0.83, L4db 0.55, L4dh 0.55. No WAR was used.
- **BLEND** = P4 + Σ wᵢLᵢ, which equals real − Σ(1−wᵢ)Lᵢ. NBLEND is the same on N4 (park and schedule removed).
- **P2SEQ** keeps BaseRuns+ in full and adds back only the conversion and order layers by their shares: P2x + 0·L1 + 0.23·L2o + 0.39·L2d.
- **Noise against pooled real wins:**
  - BLEND: a = 4.62 / season, persistent √b = 1.72.
  - P2SEQ: a = 4.19, √b = 1.27.
  - P2x: a = 4.59, √b = 1.49.
- BLEND is the best other-games predictor (test r 0.678, +0.018 vs P2 [+0.007, +0.029]). It still strips 17–45% of ball-in-play and home-run layers that mostly repeat, and its weights are fitted.
- BLENDR used 81-game road reliabilities, so it over-strips; treat it as a bound, not a candidate.
- **Recommendation:** NBLEND and N2SEQ as sensitivity targets only.

### 5. Recommendation and reading rule (step 3)

- **Primary: N2x**, neutral BaseRuns+ PythagenPat, built from each team-season's full games. Justification: it strips exactly the layers that measured as mostly non-repeatable and not tied to any single play (conversion and order of events), and keeps every play's outcome. It removes park and schedule by the owner's rule.
- **Secondary targets:**
  - N0, neutral PythagenPat on real runs: keeps order of events; RE24 and runs-allowed designs share it.
  - N2, neutral basic BaseRuns: the prior study's `w_third`; batting-only linear weights share it.
  - Real wins, per team and pooled (owner: grade against both).
  - N2SEQ / NBLEND: sensitivity.
- **Home target per design family** (the target whose arithmetic it shares):
  - WPA WAR → real wins.
  - RE24 / runs-allowed WAR → N0.
  - Sequencing-neutral linear weights with baserunning (the prior `war_seq`) → **N2x (the primary)**.
  - Linear-weights batting without baserunning → N2.
  - FIP / xFIP pitcher designs share the defence side of P3 / P4, which no recommended target uses.
- **Reading rule:**
  - A system "wins" only if it ranks first on N2x **and** its paired error difference from the best system is not significantly worse (95% CI) on any secondary target that is not its home target.
  - When N2x is its home target, as for `war_seq`, it must also rank first or tie on N0 or on pooled real wins.
  - Report the **shared-arithmetic margin**: a system's lead on its home target minus its lead on the most distant target (real wins for linear-weights systems, N2x for WPA ones).

## Threats

- **The primary target favours the lab's own design.** Its arithmetic matches sequencing-neutral linear-weights WAR. The reading rule is the guard; the choice rests on measured repeatability, not on any WAR result.
- **BaseRuns+ was added after seeing results.** The first run showed L2 repeating. I added BaseRuns+ after seeing both train and test numbers, so this is not a clean held-out choice. Its coefficients are from memory, not fitted. One version was run.
- **Repeatability measures persistence, not "players".** Odd and even games share the roster, the park, the manager and the weather. Road-only checks bound the park part; manager tactics (steal attempts, bullpen use) count as "players" here. Year-to-year values are lower because rosters and aging change.
- **Spearman-Brown assumes the halves are parallel.** True for odd/even games; it does not hold for chronological splits.
- **Fixed ingredients.** The PythagenPat exponent (0.287) and season-level park factors are fixed. Some persistent miss in P0 (0.89 wins/162) may be Pythag error for extreme teams, not skill.
- **Pooled windows need care.** Rolling windows overlap; the franchise bootstrap handles that dependence. The a/k + b fit is a simple model.
- **The other-games check rewards prediction**, which is not the goal; it is used only as a secondary property of targets.
- **Multiple comparisons.** About 10 layers × 3 periods × 3 sets, and 13 targets. Read single "significant" cells, such as L1's 0.18 in test, with that in mind. The headline conclusions rest on effects many SEs wide.
- **Coding risk.** The bullpen is defined as every pitcher after the starter. Runs charged by event, not by responsible pitcher, are not used, because bullpen quality is BaseRuns-based. HR per air ball counts line drives and fly balls as air balls, from Retrosheet's batted-ball codes, whose coding drifts by era.

## Next

- **Split the ball-in-play layer with Statcast (2015+).** Use contact quality (exit velocity, launch angle) to separate "contact performance" from "what happened after contact". That would show whether any slice of offence BABIP is luck that should be stripped. The defence side should stay, since that is fielding.
- **Fit the BaseRuns+ coefficients** on 1998–2014 only, and re-measure L2 and L3. A Markov or simulation target (brain-targets C3) is the stronger version.
- **Investigate what repeats in defence order of events** (pitching from the stretch? holding runners?). If it is real, credit it to the pitchers rather than strip it.
- **Score every WAR system's per-stint team totals** on N2x, N0, N2 and real wins with the reading rule above, and publish the shared-arithmetic margins.
