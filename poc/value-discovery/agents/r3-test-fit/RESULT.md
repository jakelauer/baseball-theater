# Round-3 tests C: do players add up? Fit, complementarity, the franchise residual

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

Four ideas tested: does value sit between players, or with the club? All four come back null or immaterial.

- **Defence-staff fit (K2): refuted as material.** A ground-ball pitcher gains nothing extra from a good infield. This holds on 143,000 Statcast grounders (2023-25) and 10,800 pitcher-team-seasons (1998-2025). Product term: +0.003 (−0.010, +0.014) on the log-odds of an out, or 0.15 runs SD per team-season (upper bound 0.8). Fly balls: also null.
- **Lineup complementarity (K1): null confirmed.** residual-team tested the BaseRuns formula; I tested real runs. Real runs beyond linear weights do not rise with on-base × power: −0.6 (−2.2, +1.3) runs per season before 2015 and +0.2 (−2.2, +3.2) after. BaseRuns builds in +0.4 to +0.6, which these intervals contain.
- **Workload positional adjustment (K5): refuted as material.** Scaling positional credit by chances moves a full-time fielder by 0.1 to 0.44 runs SD. A shortstop gets 6.2 runs behind the fewest-grounder staffs against 7.3 behind the most. The workload is the team's, not the player's: year-to-year r is 0.56 for fielders who stay and 0.03 for those who move.
- **Franchise residual: real, small, and still unnamed.** It is 0.28 wins SD (7.4% of the Gap E remainder, 3.6 to 10.6%). Park changes, the home-field fingerprint, weather and coaches (pitching, hitting, bench, third base) each explain about 0%. No interval goes above about 35%. Lead, found after the fact: staff style (double plays and steals allowed) removes 43% (16, 94) of the franchise piece. It holds up weakly held out.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| K2 Defence-staff fit (ground-ball staff × infield, fly-ball staff × outfield) | refuted (material); at the protocol's 0.5-run bar the Statcast grounder arm cannot fully exclude it | Statcast grounders: product +0.0026 (−0.010, +0.014) log-odds per SD×SD; out-of-sample log-likelihood gain −1.5; 0.15 (0.02, 0.82) runs SD per team-season. Fly balls −0.008 (−0.034, +0.018), 0.11 (0.01, 0.48) runs. Retrosheet 1998-2025: −0.0010 (−0.0019, −0.0001) runs per grounder fit era, −0.0007 (−0.0021, +0.0007) held out; 0.59 runs SD, sign negative (diminishing returns, not synergy). Correlation with team residuals \|r\| ≤ 0.08 |
| K1 Lineup complementarity (on-base × power; speed × contact) | refuted (real runs show none beyond BaseRuns' small built-in amount) | On-base × power, real runs: −0.57 (−2.17, +1.30) fit, +0.23 (−2.21, +3.24) held out; BaseRuns formula +0.61 (0.51, 0.71) / +0.43 (0.29, 0.58). Speed × contact +1.7 (−0.3, +3.7) / +1.2 (−1.3, +3.3): same sign both eras, neither clears 0 |
| K5 Workload-based positional adjustment | refuted (material) | Change per full-time fielder-season: SS 0.34 runs SD (Statcast difficulty load 0.44), LF/RF 0.32 to 0.38, 2B/3B/CF 0.11 to 0.15. Load follows the team (r 0.56), not the player (movers 0.03; −0.09, +0.14). League-normalised version leaks 0.10 wins SD into team totals: helps only against BaseRuns+ (−0.014 RMSE held out), not real runs or actual wins |
| R1/park: franchise residual is the park | refuted on point estimate, weak power | Moved franchises: same-park pairs r 0.035, different-park 0.084, difference −0.05 (−0.25, +0.12). Park share of franchise × park variance −39% to +36%. Park factor terms remove −1% (−5, +33) |
| R3 Home-field fingerprint | supported as real and franchise-persistent (true SD 0.95 wins per 81 home games); refuted as the source of the Gap E remainder | HF franchise excess share 9.1%; correlation with U 0.04; removes −2.5% (−13, +15) of the franchise piece. It tracks the park factor (franchise-level r −0.65): likely park-factor bookkeeping in home games that cancels over a season |
| R2 Weather as a moving park, team level | refuted at team level | 0.030 runs/game/°F, 0.027 per mph of wind blowing out (within park-season; held-out R² 0.7%). Team-season exposure SD 3.0 runs (10.3 including park climate). Correlation with U 0.03 to 0.04. Removes −2% (−12, +15) |
| R5/R6 Organisation (coaches follow-the-coach; coach-change persistence) | refuted for coaches; GM/manager untestable | Coach's mean residual at other franchises predicts U: pitching −0.02 (−0.18, +0.14), hitting −0.02, bench +0.13 (−0.03, +0.29), 3B 0.00; all inside shuffled-coach placebo bands. Year-to-year r of U with same vs changed pitching coach 0.23 vs 0.21. No team-linked manager or GM table on disk |
| L1 (new lead) Pitching-staff style explains the franchise piece | inconclusive (exploratory, declared after the main tests) | Strikeout, walk, homer, double-play and steal rates allowed remove 43% (16, 94) of the franchise variance of U. But they predict U only weakly on held-out seasons (R² 16% fit, 1.9% test). Double plays and steals allowed carry it |

## Details

### Common setup

- **Seasons.** Fit 1998-2014. Confirm 2015-2025, with 2020 dropped (60 games).
- **Residuals.** Per team-season, per 162 games, built from per-stint v2 WAR. They come from `agents/outliers` (the outliers agent's folder), which is built on war-v2 and target-principles, so per stint holds by construction and no WAR earned on another team counts.
  - **Gap E** = N2x (neutral BaseRuns+ through PythagenPat) − credited.
  - **gapE_N0** = N0 (neutral PythagenPat on real runs) − credited.
  - **gapA** = actual wins − credited.
  - **U** = outliers' `final_resid`: Gap E after their bookkeeping model. That model removes pricing, team quality, sequencing, the schedule shrink, park, the double-play mirror and runner advancement. U has an SD of 1.0 win. It is the "about 1.0 win SD left" the assignment names.
- **Intervals.** 95% bootstraps over team-seasons, games or franchises as stated. Seed 20261130.
- **Compute.** One core, under 2 minutes and under 2 GB per script.
- **Era scope** (rule added mid-program):
  - K2's Statcast arm (2023-25) is entirely after the shift limits, so it describes today's game. The Retrosheet arm mixes the shift era (about 2015-2022) with what came before and after.
  - K5's coarse loads assume fielders stand at their nominal positions, which heavy shifting broke in 2015-2022. The Statcast loads (2023-25) are clean of this.
  - Idea 4's coach and park results do not depend on the DH or the rule changes. The style lead's steal term is era-sensitive, because the bigger bases and pickoff limits came in 2023.

Scripts. Run them from the worktree root, in this order, under `nice -n 19` with `OMP_NUM_THREADS=1`:

```
python3 poc/value-discovery/agents/r3-test-fit/k1_complement.py   # K1
python3 poc/value-discovery/agents/r3-test-fit/f4_franchise.py    # idea 4 (writes scratch/f4_team.parquet used by k2 and f4b-d)
python3 poc/value-discovery/agents/r3-test-fit/f4b_homefield.py
python3 poc/value-discovery/agents/r3-test-fit/f4c_shares.py
python3 poc/value-discovery/agents/r3-test-fit/f4d_style.py       # exploratory, declared after f4c
python3 poc/value-discovery/agents/r3-test-fit/k2_fit.py          # K2
python3 poc/value-discovery/agents/r3-test-fit/k5_workload.py     # K5
```

Results are in `results/*.json` and `results/k5_top_bottom_2025.csv`.

**Variants tried (multiple comparisons).**
- K1: 2 interactions × 2 outcomes (real-runs excess, formula) × 2 eras.
- K2: 4 Statcast models (2 ball types × 2 outcomes) and 8 Retrosheet regressions (2 ball types × 2 outcomes × 2 eras).
- K5: 2 load definitions × 2 conservation variants × 3 targets × 2 eras.
- Idea 4: 7 named candidates plus 2 exploratory style sets.

Out of about 40 interval tests, two nominal hits appeared: K2 Retrosheet runs in the fit era, and the hitting coach. Neither replicates or clears its placebo. That is about what chance alone gives.

### 1. Defence-staff fit (K2)

**Definition.**
- The **interaction** is the product of (fielders' quality) × (pitcher's batted-ball tendency), both measured out of sample. It is fitted on each ball's outcome beside the two main effects.
- If teammates add up, the product term is 0. If a ground-ball staff in front of a good infield is "more than the sum", it is positive.

**Arm A (play level, Statcast 2023-2025; protocol 1 of r3-contrarian).**
- **Sample.** 143,051 grounders and 76,492 fly balls, bunts and home runs dropped.
- **Outcome.** Out or not (logistic regression, Newton steps in numpy), and run value from the defence's side (linear).
- **Contact offset.** The log-odds of an out in the ball's cell (exit velocity 10 bins × launch angle 10 × spray angle 9), built only from the *other* half of games (odd/even `game_pk`). This is cross-fitting, not a split-half test of attribution.
- **Covariates.**
  - Batter sprint speed.
  - Fielder quality: the mean of the infielders' Statcast OAA per 100 grounders on the field, from seasons other than the ball's (2016-2025, shrunk). OAA is Savant's outs above average.
  - Pitcher tendency: his ground-ball share from other seasons (Retrosheet 2016-25, at least 50 balls).
  - The product of the two, standardised.
- **One change from the protocol.** The OAA leaderboard files carry no opportunity counts, so the denominators are Retrosheet grounders (or air balls) while the fielder was on the field.
- **Sanity checks.** Main effects behave: fielder quality +0.031 log-odds per SD on grounders and +0.061 on fly balls; sprint speed −0.11 on grounders.
- **The product.**

| ball type | product log-odds (95%) | out-of-sample LL gain | linear runs per ball | SD per team-season, runs (interval) | max \|team-season\| |
| --- | --- | --- | --- | --- | --- |
| ground balls, infield | +0.0026 (−0.0100, +0.0139) | −1.51 | +0.0006 (−0.0008, +0.0021) | 0.15 (0.02, 0.82) | 0.56 |
| fly balls, outfield | −0.0082 (−0.0338, +0.0181) | −4.35 | −0.0010 (−0.0028, +0.0009) | 0.11 (0.01, 0.48) | 0.45 |

Adding the product makes held-out prediction worse on both ball types.

**Arm B (both eras, Retrosheet pitcher-team-seasons).**
- **Unit.** A pitcher on one team in one season: his grounder (or air-ball) out rate and runs per ball, from at least 40 balls.
- **Fielder quality, out of sample.** The same team's out rate on *other pitchers'* balls in the same season.
- **Tendency.** His ground-ball (or fly-ball) share in *other* seasons.
- **Control.** His own out rate in other seasons.
- **Fitting.** Weighted by balls; cluster bootstrap by team-season.

| ball type | outcome | product coefficient, fit 1998-2014 | held out 2015-2025 |
| --- | --- | --- | --- |
| ground | out rate | −0.0007 (−0.0018, +0.0004) | −0.0008 (−0.0022, +0.0007) |
| ground | runs per ball (defence) | −0.0010 (−0.0019, −0.0001) | −0.0007 (−0.0021, +0.0007) |
| air | out rate | +0.0002 (−0.0010, +0.0014) | +0.0001 (−0.0014, +0.0017) |
| air | runs per ball | −0.0005 (−0.0015, +0.0007) | −0.0002 (−0.0017, +0.0014) |

Sample: 6,688 fit and 4,101 held-out pitcher-team-seasons on grounders. Interaction runs per team-season: 0.59 SD on grounders, 0.28 on air balls. The sign is negative, which is mild diminishing returns, not synergy. Summed to the team, the term correlates with U, Gap E, gapE_N0 and gapA at |r| ≤ 0.08 in both eras.

**Conservation and who holds it.** If it were real, each ball's product runs would move half to the pitcher and half to the fielders. That is the Shapley split of a product of two centred inputs [memory], taken out of their existing ball-in-play credit; the code checks team sums are unchanged (max change 0). Nothing needs moving.

**Against.** OAA already conditions on difficulty, so the most likely channel was absorbed. Pitch-to-contact behaviour (K3) is not tested here. The "big park" arm of the idea (fly-ball staff × outfield × park size) was not run.

**Fan site.** Nothing to show as value. A "staff fit" card would mislead. The main effects (ground-ball pitchers, good infields) are already credited separately.

**Size for today.** Arm A is the current game: under 1 run per team-season.

### 2. Lineup complementarity (K1)

**Why a sharper test than residual-team's.** residual-team's T5 measured BaseRuns+'s own curvature: the formula minus its straight line. That tells how much interaction the *target* assumes, not whether real innings show it. If real run scoring had a large on-base × power interaction that BaseRuns understates, T5 could not see it.

**Definition.**
- D = (sum of each play's run value) − (sum of the league-average value of its event type), per team-season, per 162 games.
- D is real runs beyond the sequencing-neutral linear-weight sum that v2's offence pays.
- SD of D: 21 runs.
- Regressors, centred by season and z-scored: on-base, isolated power, their product; steal attempts per time on base, contact rate (1 − K/PA), their product.
- The same regression on basic BaseRuns' nonlinearity gives the formula's own slope. Basic BaseRuns is A·B/(B+C)+D [memory: Smyth]; its nonlinearity is the formula at the team minus its first-order expansion around the league team. SD 1.05 runs.

**Results** (runs per season, per 1 SD × 1 SD):

| term | real runs, fit | real runs, held out | BaseRuns formula, fit | held out |
| --- | --- | --- | --- | --- |
| on-base × power | −0.57 (−2.17, +1.30) | +0.23 (−2.21, +3.24) | +0.61 (0.51, 0.71) | +0.43 (0.29, 0.58) |
| speed × contact | +1.71 (−0.29, +3.75) | +1.16 (−1.30, +3.30) | 0.00 (−0.09, +0.08) | −0.10 (−0.22, −0.01) |

- The six terms explain only 1% (fit) and 4% (held out) of D.
- The fit-era interaction predicts held-out D at r 0.05.
- Bound: complementarity is under about 3 runs (0.3 wins) for a team 1 SD above average in both on-base and power. That agrees with BaseRuns' small built-in amount and with residual-team's null.
- Speed × contact has the same sign in both eras, about +1.4 runs per SD², and clears 0 in neither. Of everything here it is the term most worth a pooled look.

**Conservation.** v2's offence is sequencing-neutral, so any true interaction sits in the "order of events" layer, credited to nobody. If one were found, it would be a separate "fit" line split 50/50 between the on-base and power contributors. Nothing to build.

**Era scope.** The held-out era includes the universal DH (2022+), and the result is the same.

**Fan site.** An honest "lineups add up" note.

### 3. Workload-based positional adjustment (K5)

**What v2 does.**
- v2 pays a per-out constant by position: C +12.5, SS +7.5, 2B/3B/CF +2.5, LF/RF −7.5, 1B −12.5 runs per 162 games (read from `agents/war-v2/scratch/rows_fld.parquet`).
- These sum to exactly zero inside every team-game (largest sum 4e-17). So positional credit never changes a team's total.

**Rules.**
- **W (league-normalised):** positional runs = P(position, season) × his load ÷ league load at that position. It keeps each position's league total but moves team totals.
- **W0:** W, then re-zeroed inside each team-game. That makes it a pure redistribution between teammates.
- C and 1B stay per out.

**Load.**
- Coarse (1998-2025): grounders while on the field (2B, 3B, SS); fly balls and liners in play (outfield).
- Statcast (2023-25): the sum over balls in play of P(this position fields it | cell) × (1 − P(out | cell)), with cells as in K2.

**Change per full-time fielder-season** (2,400 or more outs), runs SD:

| position | coarse W | coarse W0 | Statcast W | corr of coarse and Statcast load per out |
| --- | --- | --- | --- | --- |
| 2B | 0.11 | 0.07 | 0.14 | 0.68 |
| 3B | 0.11 | 0.08 | 0.14 | 0.62 |
| SS | 0.34 | 0.27 | 0.44 | 0.77 |
| LF | 0.32 | 0.25 | 0.37 | 0.53 |
| CF | 0.11 | 0.20 | 0.15 | 0.54 |
| RF | 0.33 | 0.26 | 0.38 | 0.40 |

**Shortstop example.**
- Staff deciles by grounders per 27 outs: 10.3 (fewest) and 13.4 (most).
- Per 3,900 outs (about 1,300 innings): 6.2 runs in front of the fewest-grounder staffs, 7.3 in front of the most, against 6.7 today.
- The misassignment is about ±0.5 runs for the extremes.

**Does the workload belong to the player?** No. A fielder's load per out (centred by season) repeats year to year at 0.56 (0.53, 0.60) when he stays with the same team (n 2,069), and at 0.03 (−0.09, +0.14) when he moves (n 336). It is the staff's and the park's.

**Team accounting.** Rule W's leak into team totals (0.10 wins SD) lowers the miss against BaseRuns+ (fit −0.025; −0.035, −0.014; held out −0.014; −0.024, −0.003). It does not lower the miss against real runs (−0.005; −0.016, +0.006) or actual wins (−0.005; −0.016, +0.006). The leak correlates 0.29 with U. That points to shared arithmetic with BaseRuns+'s style blind spot (ground-ball staffs), not real accounting. W0 does not move team totals at all, so only a player-level test could judge it. The only one available is the follows-the-player check above, and it says the load is context.

**Protocol diagnostic.** The protocol asks whether a fielder's range credit plus positional credit rises with his load once his skill is held. I did not run it. v2's range credit is measured against each ball's expected outcome, so its mean does not depend on load by construction, and the coefficient would be 0 without telling us anything.

**Our own 2025 extremes** (Statcast rule, runs, change versus today):
- SS: Jeremy Peña −0.85, Bo Bichette −0.74, Mookie Betts −0.65 · Trevor Story +0.59, Ezequiel Tovar +0.64, CJ Abrams +0.91.
- CF: Oneil Cruz −0.20 · Brenton Doyle +0.36.

**Fan site.** Show "chances per 9 innings, vs league" as a descriptive context line on a fielder's page, labelled as his staff's doing. Do not put it in WAR.

### 4. The franchise residual (R1-R3, R5)

**Size.**
- U's franchise share is 11.1%, against 3.7% from shuffled labels (95th percentile 5.3%). The excess is 7.4% (3.6, 10.6 by franchise bootstrap).
- Variance components put the franchise SD at **0.28 wins** (variance 0.08; 0.03 to 0.13).
- Year-to-year r of U: 0.22 (0.15, 0.29). Most of what repeats in U is therefore season-to-season, not franchise-fixed.
- Franchise means of U: KCA −0.66, MIN −0.61, NYA −0.50, MIA −0.41, PHI −0.39 · BAL +0.42, SLN +0.43, PIT +0.49, HOU +0.51, COL +0.54.

**Park (R1, via park moves).**
- 19 franchises changed home site in 1998-2025.
- If the franchise residual were the park, seasons in the same park would correlate more than seasons in different parks at the same lag. Lag-matched means of the product of standardised U: same park 0.035 (−0.03, +0.12), different park 0.084 (−0.02, +0.25), difference −0.05 (−0.25, +0.12).
- Method-of-moments variance: franchise 0.080, franchise × park 0.089. The park part's interval is −39% to +36%.
- Park factor and park terms remove −1% (−5, +33).
- Point estimate: none of it is park. The test cannot rule out up to about a third.

**Visiting teams at the park.**
- I built this test but it is uninformative. Runs are zero-sum within a game, so visitors' residuals mirror the home team's mechanically (r −0.39).
- The "both teams' credit per game" by park varies 4.3 wins per 81 games, but that is v2's schedule term. It correlates 0.89 with the home team's run differential, because opponents get schedule credit for facing a good team. It is not a park leak.

**Home-field fingerprint (R3).**
- Home-game minus road-game real-runs residual. Per game: G = 0.5 + (runs − runs allowed)/park factor/runs per win − credited wins.
- It is real and repeats. Franchise excess share 9.1%; true franchise SD 0.95 wins per 81 home games; year to year 0.11 (0.04, 0.19).
- Its franchise means track the park factor (r −0.65; COL, BOS, TEX, ATL and ARI most negative). It survives park moves equally (same park 0.062, different park 0.058).
- It is unrelated to U (r 0.04) and removes −2.5% (−13, +15) of U's franchise piece.
- Reading [inference]: credit for home games is park-adjusted differently from my per-game scaling. A season-long half-and-half park factor would do this. It cancels over home plus road, so it never reaches the season residual.

**Weather (R2).**
- Fitted within park-season on 56,012 non-dome games, 1998-2014: +0.030 runs per game per °F, +0.027 per mph blowing out, +0.013 per mph blowing in, −0.09 at night. Held-out R² of within-park-season total runs: 0.7%.
- The temperature slope matches r3-contrarian's 0.030.
- Team-season exposure: SD 3.0 runs relative to the park-season's usual weather, 10.3 runs including climate.
- Correlation with U 0.04 and 0.03; with gapE_N0 −0.02 and 0.02. Removes −2% (−12, +15).
- Weather moves both teams' runs in a game together, so it barely moves wins. Confirmed at team level.

**Organisation (R5/R6).**
- Source: Retrosheet `coaches0.csv`, with the main coach per role per team-season.
- **Follows-the-coach test.** Does a coach's mean residual at *other* franchises predict this team-season, with the franchise's own leave-one-out mean held? Only coaches with at least 2 other-franchise seasons are used (318 to 384 team-seasons per role).
  - Pitching coach: −0.02 (−0.18, +0.14) on U; +0.04 on the defence piece.
  - Hitting coach: −0.02 on U; −0.14 (−0.27, −0.01) on the offence piece. The placebo band from shuffled coaches is (−0.25, +0.19), so this is not a signal.
  - Bench coach: +0.13 (−0.03, +0.29). Its placebo band is (−0.23, +0.16), so it is not significant either.
  - Third-base coach: 0.00.
- **Persistence break.** U's year-to-year r is 0.23 with the same pitching coach and 0.21 after a change (difference −0.12 to +0.15). For hitting coaches it is 0.21 and 0.24.
- **Managers and general managers.** No team-linked table is on disk (`managers0.csv` and the register give tenure only), so that event study would need new data.

**Share of the franchise piece explained.**

| candidate | share removed | 95% (franchise bootstrap) |
| --- | --- | --- |
| park factor + park term | −1% | (−5, +33) |
| park move (variance components) | ~0% | (−39, +36) |
| home-field fingerprint | −3% | (−13, +15) |
| weather | −2% | (−12, +15) |
| coaches (each role) | ~0 (coefficients inside placebo) | coefficient intervals above |
| *real-runs home and road residuals H, R (the same miss on another yardstick, not a source)* | 10% | (−10, +49) |
| **exploratory: defence style rates (K, BB, HR, GDP, SB allowed)** | **43%** | **(16, 94)** |

**What is left.** All of the 0.28-win franchise piece, by the named candidates. The exploratory style lead was declared after these tests:
- Double plays allowed (+0.35 wins per SD) and steals allowed (+0.25) carry it. Teams whose staffs get many double plays and allow many steals are under-credited against BaseRuns+.
- Clubs keep their staff styles (franchise share of each style rate is 19 to 33%), so a style blind spot looks like a franchise effect. residual-team found the same pattern (franchise share 12.4% → 7.8% when style is removed).
- Held-out R² is only 1.9%, and the coefficients halve (double plays 0.35 → 0.20, steals 0.25 → 0.10).
- Likely sources: the remaining double-play mirror (outliers' fitted coefficient is not 1), and the steal weights BaseRuns+ uses against v2's.
- Most of this is likely target arithmetic, not uncredited value.

**Fan site.** Nothing for players. A team page could show the record ladder's last rung with a note that about a quarter-win a year repeats with the club and is not yet named.

## Threats

- **Measurement noise could hide fit.** K2's fielder ratings come from other seasons and are noisy; reliability of OAA rate is roughly 0.5 to 0.7 [memory], so a true product term would be attenuated by about that much. Even doubled, the Statcast estimates stay under 1 run per team-season. Arm B's fielder quality (the team's out rate on other pitchers' balls) mixes in park and scorer. That is fine for a main effect but blurs the product.
- **Selection.** Ground-ball pitchers may be acquired by teams with good infields. The product term is identified within that mix; a selection-driven positive covariance would have biased toward finding fit, and none was found.
- **K1 sequencing noise.** D is 90% or more sequencing luck, so the intervals are ±2 to 3 runs per SD². Effects smaller than that cannot be excluded. Those would be under 0.3 wins.
- **K5 is partly a definition question.** If the positional adjustment is read as the "offensive bar" of a position, workload is irrelevant by design. The finding is that even under the workload reading, the change is under half a run. Coarse loads in 2015-2022 are distorted by shifting.
- **Franchise tests are low powered.** There are 29 franchises and 19 moved, so a park share up to about a third and a coach effect of ±0.15 per win of coach history cannot be excluded.
- **Home-field residual G is a linear proxy.** The rd/pf/rpw form matches gapE_N0 at r 0.86, not exactly. Its constant offset is not interpreted.
- **Inherited residual.** U comes from outliers' fitted model (fit 1998-2014). Anything that model absorbed (park, schedule) cannot reappear here.
- **Style lead was not pre-declared.** The 43% is in-sample on 29 franchises; treat it as a lead only.

## Next

- **Style lead.** Test whether double plays and steals allowed reach U through the target's arithmetic (BaseRuns+ weights for double plays and steals against v2's) or through credit. Recompute U with an exact double-play mirror coefficient of 1 and with v2's own steal weights in the target. If the franchise piece then shrinks, it was target arithmetic.
- **Managers and general managers.** Retrosheet game logs (public, per-game managers) or Lahman's Managers table would let the organisation arm follow managers across clubs. That is the one untested organisation channel.
- **K2's park-size arm.** Fly-ball staff × outfield × park size, on Statcast with the park's fly-ball out rate measured on visiting teams. Expect a null on this evidence.
- **Pooled speed × contact (K1).** Pooled over 1998-2025 with Statcast sprint speed for 2016+ instead of steal attempts; the one term with a consistent sign.
- **Home-field fingerprint as a ledger check.** Confirm whether v2 applies half-and-half park factors to all of a team's games. If so, home-game credit is mis-scaled per game, even though season totals are right. That matters for single-game ledgers (S11).
