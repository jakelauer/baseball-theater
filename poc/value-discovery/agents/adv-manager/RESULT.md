# Adversarial check of: manager, breakouts

> Retrosheet data (the information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711).

Code in this folder (run from the worktree root, one core, `nice`): `vc.py` (variance model, written fresh), `mov.py`, `mov2.py`, `stay.py` (mover and stay/successor designs), `power.py` (simulation), `ident.py`, `lah.py`, `api.py` (identity checks), `bo_vel.py`, `bo_early.py`, `bo_back.py` (breakouts re-derivations), `src.py` (source spot-check). Small tables: `results/`. I read the other agents' *data* (`manager/scratch/stints.parquet`, `breakouts/scratch/pg.parquet`) but none of their analysis code.

## Summary (max 250 words; the lead reads this first)

**Manager (null result): the numbers reproduce, but the null is much weaker than "no manager WAR is warranted" says.**
- Reproduced: variance split (manager SD 0.00, franchise 0.78, franchise-era 1.22, noise 4.36 wins), mover r −0.05 (−0.31, +0.19) on 70 moves. Manager IDs hold up: 1998-2016 matches Lahman 639/639; 2017-25 matches the MLB API for 234 of 240 team-seasons and the other six are name-format quirks.
- **Power is the problem.** I simulated a real manager effect into their exact design (30 runs per cell). A manager SD of 0.75 wins/season on the actual-wins gap is detected 20% of the time; 1.5 wins, 93%; **80% power needs about 1.3 wins**. The mover test is weaker still (10% and 50%). On the expected-wins gap 80% power needs about 0.65 wins. A 1-win manager SD (about 45% power) could easily hide in "0 to 1.0".
- **Selection biases the mover test toward zero.** Managers are fired after bad luck: his last season at the old club averages −1.7 wins. Dropping the firing and first seasons, the expected-wins mover r is +0.19 (−0.07, +0.42), n 52, not +0.03.
- "Manager SD 0.12 wins from decisions" is a floor for nine valued families, not a bound on managers.

**Breakouts: the numbers largely hold, one claim weakens, one is unfindable by design.** Velocity effect and early signal reproduce; "backed gains 72% vs 33%" reproduces exactly but flips to borderline under other reasonable cuts; "nothing found that WAR misassigns" could not have been found by this design. 14 of 14 sampled sources resolve and carry their quotes.

## Verdict table

| idea id | claim checked | grade | one-line evidence (mine; theirs in brackets) |
| --- | --- | --- | --- |
| M-var | manager SD 0.01 / 0.15 wins (A, E), interval 0 to 1.0 / 0.5 | confirmed (numbers), weakened (meaning) | Same fit: A 0.00 [0.01]; E 0.15 [0.15]; franchise and era SDs identical. But manager alone: A 1.05 (LR 5.6), E 0.68 (LR 25). The null rests on a 7-year franchise block that absorbs long-tenured managers |
| M-power | the design can say "no manager effect" | overturned as stated | Power (LRT 5%): A 7% at 0, 20% at 0.75, 93% at 1.5; E 3%, 43% (0.35), 83% (0.7). Mover r > 0.2: A 10% (0.75), 50% (1.5); E 27% (0.35), 20% (0.7) |
| M1 same managers in A gap | refuted | weakened to "no effect above about 1.3 wins" | Stay minus successor r: A −0.045 (−0.23, +0.14) [similar]; mover A −0.05 (−0.31, +0.19) |
| M2 E gap is a club effect not a manager effect | refuted as manager | weakened (inconclusive) | Stay − successor r = +0.12 (−0.03, +0.26), clusters by club. Mover E: all moves +0.03 (−0.22, +0.24); firing/honeymoon seasons dropped +0.19 (−0.07, +0.42), n 52 |
| M10 fired after bad luck | supported | confirmed, and it matters for movers | Mean A in his last old-club season −1.67 vs −0.67 over three |
| M7 decision value following manager SD 0.12 wins | supported as measured | could not check; reading: a floor | Only 9 families; ex-ante baselines from prior-season quality grade any better-informed choice as error; shift, pitch calling, mound visits, challenges, health and rest unvalued. Mover shares have intervals spanning zero |
| M9 leverage matching is "wins nobody holds", not a manager trait | supported | could not check; plausible, not shown | Mover r −0.08 (−0.27, +0.15) cannot exclude a small trait; same-club repeat 0.23 vs 0.05 under a new manager points to roster |
| manager data | identities and match rate | confirmed | Lahman 639 of 639 rows (only the ANA/LAA code differs; games within 1); API 234 of 240 team-seasons 2017-25, rest "Ned Yost III", "La Russa Jr.", ATH code |
| identity | A = L1 + L2 + park/schedule + E | confirmed | Max error 0.0 over 930 stints. Real wins vs team totals: mean 0.04, max 1.1 (163-game seasons) |
| B1 velocity: ~6 runs per 180 IP per mph | supported | confirmed | Slope per mph 5.56 [5.6/SD], 5.9; per 1 SD 5.59 (2.49, 8.78) n 155 and 4.94 (1.93, 8.29) n 162 [5.6 (2.5, 8.7); 4.9 (2.0, 8.2)]. Starters only 3.7 (0.3, 7.5) and 4.6 (−0.7, 10.3) per mph; relievers (test) 9.2 |
| B2 early velocity signal | supported (pooled) | confirmed | Late-season credit change on velocity change by 31 May, controlling early credit: 6.4 per SD (3.3, 9.0), n 225 [5.4 (2.3, 7.9), n 246]. Not held out (both years pooled) |
| B17 "backed gain" 72% vs 33% | supported, small sample | weakened | Exact reproduction at PA ≥ 300 all three years: 72% vs 33%, 0.39 (0.02, 0.81), n 49. 2025 PA ≥ 200: 0.41 (−0.00, 0.87), n 57; ≥ 100: 0.50 (0.09, 0.95), n 59; looser sample (250/150): 0.27 (−0.14, 0.70), n 66. Same sign every time; interval clears zero in two of four |
| B18 "nothing found that WAR misassigns" | not found | could not be found by this design | See Details 2.3 |
| sources | 10 spot-checked | confirmed | 14 of 14 random URLs resolve; 14 of 14 quotes present on the page (13 exact; 1 matched by hand); 14 of 14 article years found |

## Details

### 1. Manager

**1.1 Re-derivation.** Data: their `stints.parquet` (930 stints; actual, credited and luck-step gaps per 162 games). Everything below is my code. Filter (100+ games, 2020 out), centre by season (weighted by games), model gap = manager + franchise + franchise-in-7-year-block + noise, noise variance proportional to 162/games, ML by L-BFGS on a dense covariance.

| model | gap | manager SD | franchise SD | block SD | noise SD | LR for manager |
| --- | --- | --- | --- | --- | --- | --- |
| manager, franchise, block | A | 0.00 | 0.78 | 1.22 | 4.36 | 0.0 |
| manager, franchise | A | 0.63 | 0.92 | – | 4.46 | 0.5 |
| manager only | A | 1.05 | – | – | 4.48 | 5.6 (p about 0.01) |
| manager, franchise, block | E | 0.15 | 0.56 | 0.71 | 1.83 | 0.06 |
| manager, franchise | E | 0.47 | 0.62 | – | 1.89 | 5.6 |
| manager only | E | 0.68 | – | – | 1.93 | 25.3 |

My numbers equal theirs to two decimals. What they show: the manager SD is not zero until the model is also given a franchise-by-era term, and a manager who stays seven years is the same data as his club's era. The mover design is the only thing that separates them, and it is weak (below). The block length (7 years) is arbitrary; only one length was tried.

**1.2 Power (the central worry).** Setup: simulate gap = N(0, σm) manager effect + franchise (0.78 / 0.56) + block (1.22 / 0.71) + noise (4.36 / 1.83, scaled by 162/games), on the real 783-stint, 141-manager layout. Fit the full model and the manager-free model; call it detected when the likelihood-ratio exceeds 2.71 (5%, one-sided). 30 simulations per cell, seed 2024, so each power figure is good to about ±9 points (`results/power_sim.csv`).

| gap | true manager SD (wins/season) | detected by LR | mean fitted SD | mover r mean | mover r > 0.2 |
| --- | --- | --- | --- | --- | --- |
| A | 0 | 7% | 0.29 | −0.02 | 0% |
| A | 0.75 | 20% | 0.54 | 0.04 | 10% |
| A | 1.5 | 93% | 1.49 | 0.20 | 50% |
| E | 0 | 3% | 0.13 | 0.01 | 7% |
| E | 0.35 | 43% | 0.37 | 0.07 | 27% |
| E | 0.7 | 83% | 0.60 | 0.08 | 20% |

Reading: 80% power sits near 1.3 wins (A) and 0.65 wins (E). The 0.0-to-1.0 interval for A therefore cannot rule out a 1-win SD; their stated bound is right (the interval is the evidence), but the summary's "0.0 wins" and "no manager WAR is warranted" read it as a finding of absence. The mover test at 70 moves sees a manager SD of 1.5 only half the time because the old-club and new-club means are noisy (SD 3.4 and 3.1 wins). A manager SD of 1 win is about 5% of the variance of A (SD 4.6), and the study cannot say much about effects that size.

**1.3 Mover selection.** Same moves (70, 49 managers), three-season means each side:

| gap | design | n | r (95%, bootstrap over managers) | mean old | mean new |
| --- | --- | --- | --- | --- | --- |
| A | all, last 3 / first 3 | 70 | −0.053 (−0.31, 0.19) | −0.67 | −0.14 |
| A | last season only / first only | 70 | −0.028 (−0.23, 0.20) | −1.67 | +0.31 |
| A | drop last old and first new season | 52 | 0.023 (−0.21, 0.28) | 0.01 | −0.40 |
| E | all | 70 | 0.025 (−0.22, 0.24) | 0.20 | 0.12 |
| E | drop last old and first new season | 52 | 0.189 (−0.07, 0.42) | 0.22 | 0.15 |

Managers leave after bad luck (−1.67 in the last season on A), so the "old" value is partly a firing event, not his own level. That compresses covariance toward zero and, with their own event study, explains why a moves test of A looks null. Dropping those two seasons costs 18 moves; on E it raises r from 0.03 to 0.19. The interval still includes zero. I call that "not shown either way", not "club effect".

**1.4 Stay versus successor.** Pairs of consecutive seasons at one club (731; 569 with the same manager). Difference in correlation, stay minus successor, bootstrap by club: A −0.045 (−0.23, +0.14); E +0.118 (−0.03, +0.26). On E, 0.12 of the variance (SD about 0.7 wins) would be the upper-middle of the interval. This contrast has its own confound (long-tenure managers sit with stable front offices), so it too is not a clean estimate, but it shows the null on E is not as settled as the variance-model interval suggests.

**1.5 Data checks.**
- Lahman 1998-2016 against their stint table: 639 of 639 matched on season, team and in-season order (24 rows differ only in the ANA/LAA label); games differ by at most 1 (18 rows, ties or extra games).
- 2017-2025 (from memory in their study): I pulled the MLB Stats API manager for all 30 clubs in eight seasons (2017-19, 2021-25; 249 requests, one per 3.6 s, generic client name). 234 of 240 team-seasons match their opening-day manager. The six that do not: Ned Yost III ×3, La Russa Jr. ×2 (name format) and Oakland 2025 (the Athletics code). The API lists one manager per season, so it checks the main manager, not mid-season dates; their record-matching check of the 21 changes stands.
- 147 stints under 100 games (7,797 games, 6%) are dropped: interim managers and short tenures. That removes some fired managers' last stints and many interims; the effect is probably small but is not tested.
- Identities: A = L1 + L2 + park/schedule + E holds to 0.0 for all 930 stints. Per-stint "real" wins for full-season rows equal the team's actual wins (mean difference 0.04).

**1.6 What was not re-derived.** The nine decision families (they need `game_dec.parquet` and game-ledger's tables), their mover shares and the 12 regressions. Reasoning only: shares are point estimates with intervals through zero for seven of nine; "ex-ante" valuation from prior-season quality counts a better-informed manager's choice as a mistake; the "SD 0.12 wins" combines these into a number that is a floor under those definitions. It says nothing about unvalued families or about managers who change how players perform.

### 2. Breakouts

**2.1 Population tests, from my own code.** Credit: sum of `pit` per 540 outs from `pg.parquet` (player-game credit), joined to MLBAM through the Chadwick register (100% match). Velocity: mean release speed of four-seam and sinker pitches, regular season, from the Savant files. Same filters (180+ outs and 400+ pitches both seasons).

| pair | n | slope per mph | per SD of change (95%, bootstrap over pitchers) |
| --- | --- | --- | --- |
| 2023→24 | 155 | 5.56 | 5.59 (2.49, 8.78) |
| 2024→25 | 162 | 5.90 | 4.94 (1.93, 8.29) |

Splits by role, per mph: starters 3.7 (0.3, 7.5; n 110) and 4.6 (−0.7, 10.3; n 113); relievers 9.2 (2.3, 19.3; n 32, test pair only). So "about 6 per mph" is a pooled figure and the starter figure is nearer 4. The test pair's SD of change is 0.84 mph (the explore pair 1.01), matching their wording per pair.

Early signal (pooled 2024 and 2025, n 225): credit change after 1 June on the velocity change by 31 May, controlling the credit change before 1 June: 6.4 per SD (3.3, 9.0); by year 7.3 and 5.3. Theirs 5.4 (2.3, 7.9), n 246. Same answer within noise; not held out, as they said.

**2.2 Backed gains.** Gainers of 8+ runs per 600 PA from 2023 to 2024; backing = expected wOBA on contact up 0.015+; kept = share of the gain still there in 2025 (pooled: sum of 2025 minus 2023 over sum of 2024 minus 2023).

| inclusion rule (PA 2023 and 2024 / PA 2025) | n | kept, backed | kept, not | difference (95%) |
| --- | --- | --- | --- | --- |
| 300 / 300 (theirs) | 49 | 72% | 33% | 0.39 (0.02, 0.81) |
| 300 / 200 | 57 | 78% | 37% | 0.41 (−0.00, 0.87) |
| 300 / 100 | 59 | 80% | 31% | 0.50 (0.09, 0.95) |
| 250 / 150 | 66 | 63% | 36% | 0.27 (−0.14, 0.70) |

Mean of the individual ratios gives bigger gaps (0.36 to 0.64) and wider spread. Moving the backing cut-off (0, 0.01, 0.015, 0.02, 0.03) at 300/200, mean-of-ratios version, gives differences 0.47, 0.50, 0.57, 0.69 and 0.52; the lower interval ends are −0.08, −0.04, +0.07, +0.20 and −0.04. So the sign is stable, the size is 0.3 to 0.5, and the interval hugs zero under ordinary choices. One of six backing tests was reported as clearing zero; "supported, small sample" is generous, "suggestive" is fair. It is also a carry-over test (rewards stable components), and xwOBA on contact is a better signal of true talent than outcomes by construction.

**2.3 "Nothing found that WAR misassigns."** The test regresses a change in credit on a change in a process stat, then re-runs with strikeout rate, walk rate and contact quality held fixed. Credit is built from those same events, so every process stat that acts through strikeouts, walks or contact quality drops to zero by construction. That shows process stats are mediated, not that credit lands on the right player. A misassignment would be credit that sits between players (pitcher versus fielders on balls in play, catcher framing, runner versus batter) and needs a seam test with an independent physical measure of the same play; this design has none. The statement is true but uninformative.

**2.4 Out of sample.** The explore pair (2023→24) and test pair (2024→25) share the 2024 season and most of the same players, so they are not independent samples; the shared-year noise enters with opposite signs, which works against, not for, a spurious match. The held-out rule was declared before looking, per their file; I did not see tuning on the test pair. I did not re-run the 357-interval table.

**2.5 Sources.** 14 distinct URLs drawn at random (seed 11) from the 82 distinct URLs with quotes, excluding search-snippet-only rows (`results/source_spotcheck.csv`). All resolved and were allowed by robots.txt; one request per 3.6 s per host. 13 of 14 quotes matched after normalising quotation marks; the fourteenth (Snell, MLB.com) I found verbatim by hand. All 14 pages carry the stated year. For two I read the claim against the page: Snell (Niebla's "Go get outs" quote supports the claim) and Springer (the stored quote "his goal is to hit the ball out of the ballpark" is a weak fit, but the page does contain the coach's "sacrifice bat speed" and the manager's "one 'A' swing every single at-bat", so the claim stands; the quote field points at the wrong sentence). I did not judge the other 12 for claim-to-quote fit, and did not test the 'strong/medium' grading.

## Threats

- **My power simulation** uses 30 runs per cell, normal manager effects, the fitted variance structure and the same block definition; real managers may be fat-tailed (a few strong outliers is easier to see) or correlated with franchise in ways the block does not capture. It tells you what this design can see, not what is true.
- **The manager-effect scale** that matters is unknown; I do not cite one. Any claim about plausible manager SD in the literature would be [memory] and I have not used it.
- **Credited wins include manager effects on player performance** (preparation, health, development). A manager who makes players better is invisible to gaps by construction: the "A gap" is the part *not* credited to players.
- **Same data, same stints:** my checks reuse their gap table; a coding error in the credited-wins build (war-v2) would pass through. I verified the identities and that full-season actual wins equal the team's, not the credited wins themselves.
- **API check covers the main manager only.**
- **Breakouts:** the credit table is theirs; I re-derived its use, not its construction. Contemporaneous velocity-credit slopes are partly role mix (starter versus reliever).

## Next

1. **Raise power** instead of shrinking intervals: a pooled "manager + decisions" design with real franchise-by-era controls such as payroll and GM tenure, longer series (pre-1998 Retrosheet, which exists) and a same-club firing/hiring event study with a *non-fired control* manager change (retirements), which does not select on bad luck.
2. **Mover test for E without firing seasons**, adding retirements and promotions, to see whether +0.19 is real.
3. **Misassignment test for breakouts:** velocity change split by who is credited on balls in play (pitcher versus fielders) using the same-play expected-wOBA residual; this is the seam the current design cannot reach.
4. **Backed-gain test on 2022→23 and 2023→24 together** once 2022 pitch data exist, with a pre-declared inclusion rule.
