# Adversarial check of k-contact (strikeout hitters versus contact hitters)

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

Most of k-contact's numbers hold up when rebuilt with independent code. The headline holds: from raw Retrosheet, with my own run-expectancy table and my own event parsing, a non-hit ball in play is worth **+0.0199 / +0.0197 / +0.0194 runs** more than a strikeout (k-contact: 0.0194 / 0.0194 / 0.0191). The key states match too: −0.054 and −0.025 with a man on first, +0.368 with a man on third and one out.

Three framing problems:

1. **"Contact out" is mostly reaching on error.** Count only plays where the batter was retired and the gap is **0.000 / 0.001 / 0.003**. Leave out sacrifice flies too and a plain contact out was *worse* than a strikeout before 2015 (−0.003). The total looks flat over 28 seasons only because two changes cancel: the clean-out gap grew (0.005 → 0.011) while errors shrank.
2. **The price v2 actually pays is the own-mix 0.014, not the standardised 0.019.**
3. **For the owner's question the 0.019 is the wrong number.** In Savant 2023-25, turning one two-strike whiff into contact (half fouls, half balls in play, hits included) is worth **+0.25 runs**. Hitters who keep their contact up with two strikes gain about +0.012 runs per two-strike plate appearance per SD, after controlling for talent. This held out in 2025.

"Hitters do not strike out less when it matters" is partly a sample-size artefact. Pooled over careers there is a small real skill (SD 1.5 points of K rate, odd/even r 0.16), but it is worth at most about 0.25 runs per 600 PA. The out-type gap, v2's code reading, the matchup term (stronger with rates from other seasons) and the team-style slopes are all confirmed. The claim that team quality explains the K-staff residual depends on which control is picked.

## Verdict table

| idea id | grade | one-line evidence (mine vs theirs) |
| --- | --- | --- |
| K1 headline 0.019 | **confirmed** | Own RE table + own parsing: +0.0199 (0.0196, 0.0203) / +0.0197 (0.0192, 0.0202) ex 2020 / +0.0194 (0.0186, 0.0201); theirs 0.0194 / 0.0194 / 0.0191 |
| K1 key states | **confirmed** | 1st, 0 out −0.054 (−0.056, −0.052) vs −0.056; 1st, 1 out −0.0245 vs −0.025; 3rd, 1 out +0.368 (0.360, 0.376) vs +0.362. 2023-25: −0.061 / −0.026 / +0.394 vs −0.061 / −0.027 / +0.385 |
| K1 "unchanged over 28 seasons" | **weakened** | True only of the total. Without errors the gap is 0.0052 → 0.0072 → 0.0108, so it doubled. Errors in play fell from 1.9% to 1.3%, which hides it |
| K1 "against real outs only 0.002 to 0.005" | **weakened (definition-dependent)** | Batter retired, no error: 0.0002 / 0.0011 / 0.0030. No error but fielder's choices kept: 0.005 / 0.007 / 0.011. No error and no sacrifice fly: −0.0034 / −0.0007 / +0.0030 |
| K1 standardised vs own-mix weighting | **confirmed, and it matters** | Own-mix gap 0.0147 / 0.0130 / 0.0140 (theirs 0.014). v2's class prices pay the own-mix gap, so 0.019 is a counterfactual and not what anyone is credited |
| K2a v2 books K and other outs as separate classes; out mix × state goes to nobody | **confirmed from code and numerically** | `v2.py:163-167` gives the batter `bat_lw_raa` (by `ev0`) + `c_dp_bat` + (1−s)·adv. Identity credit + (bat_exp − lw(ev0)) = dre holds to 4e-16 over 5.1M PAs; the situation term has zero mean per (season, ev) (2e-16) |
| K2b "style not a skill" (odd/even r 0.01) | **weakened** | Per season the reliability is crushed by sample size (about 33 PAs per 600 with a man on third and under two outs). Pooled over careers, the K rate in those states minus elsewhere has odd/even r 0.16 (0.06, 0.27) and true SD 0.015 (0.009, 0.020), fit era, 466 hitters. Test era: 0.11 (−0.03, 0.24), SD 0.015 (−0.007, 0.022), 219 hitters. In runs: ≤ 0.25 runs per 600 PA SD, so the practical conclusion stands |
| K2d out-type gap | **confirmed** | Ground out −0.0078 / −0.0088 and fly out +0.0116 / +0.0095 against the flat price. SD 0.41 / 0.35 runs per 600 PA (theirs 0.45 / 0.38). Odd/even 0.68 / 0.67. Movers 0.73 (0.66, 0.78), n 352 / 0.69 (0.57, 0.79), n 129 (theirs 0.76 / 0.72) |
| K2d "v2's double-play credit does not cover it; no double count" | **confirmed** | v2's double-play piece averages +0.00001 runs per ground out (per season −0.0024 to +0.0028), against a type gap of −0.0081. The correction conserves: max seasonal sum 4e-12 runs. It overlaps neither the double-play piece nor the leftover |
| K2e K × K matchup, runs | **confirmed, stronger without the leakage** | With rates from adjacent seasons in the same era block: −0.0028 (−0.0033, −0.0022) fit; **−0.0032 (−0.0041, −0.0023) test**; −0.0021 (−0.0046, +0.0003) 2023-25. Theirs −0.0030 / −0.0024 / −0.0004 |
| K2e K × K, log-odds | **weakened** | Product −0.056 (−0.108, −0.025) fit, −0.007 (−0.086, +0.070) test. Not held out (theirs −0.031 / −0.034). The run-value term is how probabilities combine, as they said |
| K3a K offences beat credit only against N2x | **confirmed** | Own team K rates: +0.585 (0.41, 0.75) / +0.68 (0.46, 0.89) against N2x; +0.07 / −0.08 against N0; +0.12 / +0.01 against actual wins (theirs identical). Decomposed: real Pythagorean minus N2x on offence K is −0.51 / −0.76, so K offences strand runners and v2 already captures it |
| K3b K staffs over-credited against real runs | **verdict confirmed (inconclusive); explanation overturned as unsupported** | Raw −0.23 / −0.41 reproduced. Their post hoc control (credited wins) gives −0.17 / −0.27. An equally natural control (runs allowed per game) gives −0.93 (−1.21, −0.65) / −1.02 (−1.42, −0.62). Both controls condition on part of the outcome or the predictor. Over-spread alone predicts −0.11 / −0.29 / −0.53 of −0.23 / −0.41 / −0.60: about half to 85% |
| Q6 "what if he just made contact" | **new, supported (2023-25)** | Two-strike non-hit ball in play minus strikeout +0.015, the same as the ledger. Whiff turned into contact: +0.25 runs. Hitter approach: +0.012 runs per 2-strike PA per SD (0.0105, 0.0142) fit 2023-24; +0.012 (0.009, 0.015) confirm 2025 |
| K1d, K2f-h, K2i, K3c (pitches, schedule size, lineup, hidden income, lumpiness) | **could not check** (not rebuilt) | Code read; no faults seen. The latent bug below does not touch them |
| Coding: `real_162` | **minor defect** | `team_pred.real` is already per 162, and `real_162` rescales it again. Off by up to 0.64 wins on 64 team-seasons with 161 or 163 games, and ×2.7 in 2020, which is excluded. Actual-wins slopes barely move (mine with `real`: +0.12 / +0.01) |

## Details

All code is mine, written without importing k-contact's `lib.py` and without reading their pieces. It runs from the worktree root under `nice -n 19`, uses one core and stays under 2 GB. Results are in `results/`.

### 1. The price of a strikeout, rebuilt (`a1_build.py`, `a2_price.py`)

- **Data.** Raw `retrosheet/<year>plays.zip`, regular season only, plate-appearance rows (`pa == 1`).
- **Run expectancy.** Built per season as the mean runs from the start of a PA to the end of the half-inning, by base-out state. It is estimated only on half-innings that reach 3 outs.
- **Run value of a PA.** RE(after) − RE(before) + runs on the play.
- **Classes from the flags.** K = `k`. Bunt = `bunt` or `sh`. Non-hit ball in play = any other `bip` that is not a hit; this includes the 0.4% of plays with no hit-type code, which k-contact's family sum leaves out.
- **Sample and intervals.** 2020 is excluded from the middle era. Intervals come from 200 resamples of games.

Non-hit ball in play minus strikeout, standardised over the states of all PAs:

| definition of the contact side | 1998-2014 | 2015-2022 ex 2020 | 2023-2025 |
| --- | --- | --- | --- |
| All non-hit balls in play (k-contact's) | +0.0199 (0.0196, 0.0203) | +0.0197 (0.0192, 0.0202) | +0.0194 (0.0186, 0.0201) |
| Own state mix (what class prices pay) | +0.0147 | +0.0130 | +0.0140 |
| No reach on error | +0.0052 | +0.0072 | +0.0108 |
| Batter retired, no error | +0.0002 (−0.0000, 0.0005) | +0.0011 | +0.0030 |
| No error, no sacrifice fly | −0.0034 (−0.0036, −0.0031) | −0.0007 | +0.0030 |
| Ground balls, all | +0.0196 | +0.0188 | +0.0176 |
| Ground balls, no error | −0.0070 | −0.0037 | +0.0018 |

Key states (all non-hit balls in play minus K): man on first with 0 out −0.054 / −0.055 / −0.061; with 1 out −0.0245 / −0.023 / −0.026; man on third with 1 out +0.368 / +0.381 / +0.394. Against batter-retired outs only, the first-base reversal is about twice as large: −0.10 with nobody out and −0.05 with one out. A clean out there carries the full double-play risk, with no error upside to offset it.

Is "contact out" fairly defined?

- **Bunts** are kept apart. That is fine.
- **Fielder's choices that retire a runner** are inside the family as their own piece. That is fine.
- **Sacrifice flies** are inside the family. That is right for "ball in play against a strikeout", but they carry a large share of the positive gap.
- **Reaching on error** carries most of it: about 0.015 of the 0.019 before 2015, and 0.009 in 2023-25.

So the honest sentence is: "a strikeout costs about 0.02 runs against a ball put in play, because balls in play give fielders a chance to err and give runners sacrifice flies. Against a ball that was cleanly turned into an out it costs nothing, and it is the better out in double-play spots." k-contact's Threats section says this. The Summary bullet "0.002 to 0.005" understates the 2023-25 clean-out gap (0.003 to 0.011, depending on whether fielder's choices count).

**Weighting.** Standardising over all PA states answers "same situation, K or contact out?". The number v2 actually books is the own-mix gap of about 0.014, because its batter price is the season class average (`lw` by `ev0`). Both are legitimate, but only the 0.014 is credit. Strikeouts happen slightly more often in states where they cost little.

### 2. v2's booking, checked in code and numerically (`a7_identity.py`)

**From `war-v2/v2.py:163-167`:** offence = `bat_lw_raa` (season mean by `ev0`: K, OUT, SF, FC, ROE, SH are separate classes) + `c_dp_bat` (`dpres`) + (1−s)·`c_adv_bat`, with the runners getting s·adv.

**From `war-v2/s1_extras.py:48-78`:**
- `dpres` = mean(dre − cell) by (ev, state, gdp), pooled over seasons.
- `adv` = dre − bat_exp − dpres.
- `bat_exp` = the (ev, state) mean plus a season offset.

**Numerically, on 5.1M PAs:**
- Batter-side credit + (bat_exp − lw(ev0)) = dre, exactly (4e-16).
- The part on nobody splits into the type gap, lw(ev) − lw(ev0), and the situation, bat_exp − lw(ev). The situation has zero mean per (season, ev) (2e-16).
- `dpres` averages +0.00001 per ground out. So the double-play credit does not absorb the −0.0081 type gap.
- Adopting the type price would conserve: it sums to zero per season (max 4e-12 runs). It would double count nothing, because `dpres` and `adv` are measured against the (ev, state) cell, not against the flat price.
- The pitcher also gets a type price (`type_def`). That is the defensive ledger, which sums separately, so it is not a double dip.

### 3. Do hitters strike out less when it matters? (`a3_player.py` part A)

**Is it a finding or an identity?** Not an identity. k-contact's "behaviour" part is the within-player deviation of the out mix by state, and it could hold a skill. But a single season gives each hitter only about 33 PAs with a man on third and under two outs. So any per-season reliability is near zero by sample size, and a per-season r of 0.01 is weak evidence.

**Direct test:**
- *Measure.* Per hitter, the K rate with a man on third and under two outs, minus his K rate elsewhere, each net of the league's same difference that season.
- *Sample.* No pitchers batting, intentional walks or bunts. Pooled over each era block, keeping hitters with 60+ such PAs and 300+ other PAs in each half.
- *Split.* Odd and even games, by the hitter's own game sequence.

Results:

| | fit 1998-2014 (466 hitters, median 224 PAs with a man on third) | test 2015-2025 (219 hitters, median 178) |
| --- | --- | --- |
| odd/even r of the difference | 0.16 (0.06, 0.27) | 0.11 (−0.03, 0.24) |
| true SD (√cov of the halves) | 0.0148 (0.0093, 0.0195) | 0.0149 (−0.007, 0.022) |
| control: overall K rate, odd/even r | 0.966 | 0.962 |

**Size.** A real but small skill: 1.5 points of K rate, one SD, in about 32 PAs per 600, at roughly 0.3 to 0.37 runs per K turned into contact in those states. That is **about 0.15 runs per 600 PA (upper bound about 0.25)**. k-contact's bound of "about 0.3 runs" survives, but "pure noise / reliability 0.00" does not: the skill exists and is tiny.

**Caveats.** Who pitches in those spots (relievers, platoon choices) and the infield playing in may differ by hitter. This is not a causal estimate.

### 4. Out-type gap (`a3_player.py` part B)

**Definition.** The out class is a non-hit ball in play with no error, no sacrifice fly and no fielder's choice. Its type comes from Retrosheet `hittype` (G; F or P; L). Each out's type mean is compared with the season's flat out mean. Sample: regulars with 400+ PA, 2020 excluded.

**Results.** Ground out −0.0078 (fit) / −0.0088 (test); fly out +0.0116 / +0.0095; liner −0.013 / +0.004 (the liner change is a labelling era, as they said).

Per regular, runs per 600 PA:
- SD 0.41 / 0.35.
- Odd/even r 0.68 / 0.67.
- Year to year for single-team movers 0.73 (0.66, 0.78), n 352 / 0.69 (0.57, 0.79), n 129. Stayers 0.74 / 0.72.

**Stability assumption** (as they stated): the mover test assumes the hitter's batted-ball mix stays the same after the move, so it rewards a stable habit. It shows the gap is the hitter's own. It does not show the price is right; the price is right by arithmetic.

### 5. Matchups with rates from other seasons (`a4_matchup.py`)

**Design.**
- *Rates.* A batter's and pitcher's K tendency is log(K / league-expected K) and their quality is run value per PA above league. Both come only from the neighbouring seasons y−1 and y+1 inside the same era block, so fit and test never mix, with 200+ PA required in those seasons.
- *Sample.* 2.34M PAs fit, 1.21M test, 342k in 2023-25. No pitchers batting, intentional walks, bunts or 2020.
- *Scale.* 1 SD of the log ratio is 0.32 for batters and 0.27 for pitchers.
- *Intervals.* 60 resamples of dates.

| term | fit | test | 2023-25 |
| --- | --- | --- | --- |
| K × K, runs per PA per SD × SD | −0.0028 (−0.0033, −0.0022) | −0.0032 (−0.0041, −0.0023) | −0.0021 (−0.0046, +0.0003) |
| quality × quality (×1000) | +0.0011 | −0.00002 | +0.0001 |
| logit P(K): batter, pitcher, product | 1.10, 1.03, −0.056 (−0.108, −0.025) | 1.15, 1.03, −0.007 (−0.086, +0.070) | 1.12, 1.01, −0.03 (−0.13, +0.08) |

Removing the shared-season leakage does not weaken the run-value term; held out it gets slightly stronger. In 2023-25 the point estimate sits near the earlier value, but its interval still touches zero.

The product term on the K-probability scale is not held out. So, as k-contact said, the run effect is how probabilities combine (log5-type curvature) [memory], not a special skill. Their conservation note stands: a reflective WAR already books each strikeout on the man who struck out.

### 6. Team style (`a5_team.py`, `a5b_decomp.py`)

**Inputs.** k-contact's per-stint v2 / v2.1 team totals and targets (`k-contact/scratch/team_pred.parquet`, built with war-v21's and target-principles' code; I did not rebuild v2). The team K rates and the regressions are my own. 510 / 300 / 90 team-seasons, 1,000 resamples of team-seasons.

**Results.**
- **Offence.** Reproduced to the third decimal (table above). The decomposition supports the "yardstick blind spot" reading. K offences score fewer real runs than BaseRuns+ predicts: N0 − N2x on offence K is −0.51 (−0.81, −0.22) / −0.76 (−1.06, −0.49) / −0.78. v2's class prices and real runs then agree (N0 − v2 is about 0).
- **Staffs: the decomposition.** N0 − v2 = (N0 − N2x) + (N2x − v2), giving −0.23 = +0.22 − 0.44 (fit), −0.41 = +0.36 − 0.77 (test) and −0.60 = +0.69 − 1.29 (2023-25). K staffs do allow fewer real runs than BaseRuns+ predicts (they strand runners), but v2 gives them about twice that edge.
- **Staffs: is it real?** Two post hoc controls give opposite answers:
  - credited wins: −0.17 / −0.27 (k-contact's);
  - runs allowed per game: −0.93 / −1.02 / −1.44, all clear of zero.

  Neither is clean. Credited wins contain the strikeout credit being tested, so that control absorbs any real effect. Runs allowed are part of the target, so that control manufactures a sequencing-luck slope. The cleanest statement is the over-spread arithmetic: N0 − v2 has a slope of −0.018 / −0.036 / −0.055 per credited win, and K staff correlates with credited wins at 0.53 / 0.73 / 0.74. Over-spread alone therefore predicts −0.11 / −0.29 / −0.53 of the observed −0.23 / −0.41 / −0.60.
- **Grade.** "Inconclusive" is the right verdict. "Quality control explains it away" is too strong. Roughly half the fit-era slope and a third of the test-era slope remain unexplained. The over-spread may itself be partly strikeout credit (good teams have K staffs), so it is a lead, not a closed case.

### 7. What the ledger cannot answer: two-strike contact (`a6_savant.py`)

**Data.** Savant public pitch files 2023-2025, regular season. Run value = Savant's `delta_run_exp`, which includes the count change.

**Part 1 (league).** Two-strike swings, standardised over the ball count, 200 resamples of games:

| | 2023 | 2024 | 2025 |
| --- | --- | --- | --- |
| swinging strikeout | −0.222 | −0.211 | −0.215 |
| two-strike non-hit ball in play minus K | +0.015 (0.014, 0.017) | +0.015 | +0.015 |
| two-strike ball in play (hits included) minus K | +0.300 | +0.282 | +0.286 |
| share of two-strike contact fouled off | 0.511 | 0.513 | 0.511 |
| **one whiff turned into contact (foul/in-play mix) minus K** | **+0.260 (0.257, 0.262)** | **+0.245** | **+0.250** |

The +0.015 is the same price the ledger gives, measured independently. But "a K versus a contact out" conditions on the contact being an out. A hitter who trades a whiff for contact gets the whole mix, and that is worth +0.25 runs per converted whiff.

**Part 2 (hitters).** The split was declared before fitting: fit 2023-24, confirm 2025. Hitter-seasons need 150+ two-strike swings and 150+ earlier swings.

- *Outcome.* Runs per PA that reached two strikes.
- *Controls* (earlier-count talent): xwOBA on contact, contact rate, run value per PA.
- *Approach measure ("protect").* Two-strike contact rate minus earlier contact rate:
  - +0.0124 runs per 2-strike PA per SD (0.0105, 0.0142), 705 hitter-seasons, fit;
  - +0.0118 (0.0088, 0.0149), 330, confirm 2025.
  - At about 280 two-strike PAs a season, that is roughly 3.5 runs per SD.
- *Quality cost.* Contact made with two strikes is only 0.03 xwOBA weaker than earlier contact. The protect measure barely correlates with that drop (r −0.05 / −0.12).
- *Swing-length version* (bat tracking, 2024 fit, 2025 confirm). Shortening the swing more at two strikes goes with more contact (r −0.29 / −0.22) and slightly weaker contact (r +0.18 / +0.17). Net +0.005 (0.002, 0.008) / +0.0035 (0.0003, 0.0067) runs per 2-strike PA per SD of shortening.

**Verdict.** At the margin, in the current game, trading strikeouts for two-strike contact gains runs. The weaker contact does not cancel the gain.

**Caveats.** These are observational associations across hitters. The talent controls are imperfect, and two-strike contact rate partly *is* the outcome. This describes, it does not prescribe. It is credit-neutral: every outcome is already booked by event, so this explains which style earns more but moves no credit.

### Variants tried (multiple comparisons)

- Price: 6 contact definitions × 3 eras × (overall, own-mix, 5 states).
- K-when-it-matters: 1 design × 2 eras.
- Out-type: 1 × 2.
- Matchup: 2 models × 3 eras.
- Team: 4 specifications × 3 targets × 3 eras for v2 (3 of them post hoc), 2 × 3 × 3 for v2.1, and 6 decomposition terms × 3 eras.
- Savant: 7 league quantities × 3 seasons and 2 approach measures × 2 periods.

Nothing was tuned on 2015-2025 or on 2025.

## Threats

- **My rebuild shares inputs with theirs.** Same Retrosheet files and the same regulars rule. The run-expectancy table and parsing are independent and the numbers match. That rules out a coding error, not a shared conceptual one (e.g. run expectancy as a season average for every hitter).
- **Team-style input is not independent.** My team regressions use k-contact's v2 totals. A bug inside war-v2 or war-v21 would be shared. They state they reproduce those agents' grades.
- **The career-pooled skill test** mixes seasons and changes of approach. Its test-era interval includes zero, and confounds (reliever usage, infield in) could produce or hide a skill of this size.
- **The Savant approach slopes are associations.** "Protect" correlates with unmeasured talent (bat-to-ball skill) even after controls. The stated design (fit 2023-24, confirm 2025) guards against chance, not confounding. Savant's `delta_run_exp` is MLB's own run-expectancy table. It is an independent measurement here, but not a context-neutral one.
- **No per-player WAR from any site** is used or quoted. The only names in the target folder are k-contact's own-stat leaderboards (not rechecked).

## Next

- **Adopt the batter out-type price.** It is checked as conserving and non-overlapping, worth 0.4 runs SD per 600 PA. It is the one clean correction here; the lead decides.
- **Report the strikeout gap as three numbers, not one:** 0.014 credited (own mix), 0.019 same-situation, and about 0.000 against outs cleanly made. Name reaching on error as the source. Whether the batter should own all of an error's value is a credit split for play-level validation: the speed-caused part is already sized by play-validate-run [read: agents/play-validate-run/RESULT.md, as cited by k-contact].
- **K-staff residual.** Settle it after the runs-to-wins over-spread is fixed. Until then, no strikeout-staff correction.
- **Fan stat candidate: "two-strike contact runs".** Runs per PA that reached two strikes, above what the hitter's earlier-count talent predicts. It is held out in 2025, and the approach measure is repeatable (worth checking odd/even next).
