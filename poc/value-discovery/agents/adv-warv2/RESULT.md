# Adversarial check of: war-v2

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

I rebuilt war-v2's main numbers with my own code. That covers the team grade, the conservation identities, the known stories and the play-level checks. Every headline number reproduces, most to the last digit. The verdicts don't all survive.

- **Team grade: confirmed exactly.** Misses against N2x: v2 2.016, prior 2.207, Baseball-Reference (B-R) 3.520. Against N0: 2.848 / 2.966 / 3.392. Against actual wins: 4.895 / 5.016 / 4.847. Calibration slopes: 0.912 / 0.891 / 0.979. Nothing was fitted on 2015-2025.
- **The double count in the prior: confirmed.** The code books it twice. The second booking is 5.06 runs (SD) per team-season.
- **New leak.** The baserunning and advancement "leftover" is credited to the offence but never charged to the defence that allowed it (SD 11.3 runs per team-season). "Conserves" is true only of war-v2's own definition. Charging it improves the miss on real runs (N0) by 0.13 wins and worsens N2x by 0.18.
- **Runner share 0.45: overturned by adv-follow** (recommends 0.85). That result landed 14 seconds before war-v2's RESULT, so war-v2 could not use it. At 0.85 the runner-share moves are 27% as large.
- **"Fielders 0.28 → 0.73 per run of OAA" is mostly a scale change.** v1 unscaled already gives 0.61. The real gain is r 0.49 → 0.61.
- **Statcast starters at 0.92 are true by construction.** The wild-pitch rule charges catchers 0.51 runs per run of their pitchers' wildness.
- **Final grade.** "v2 is a better-conserving, better-attributed WAR than v1" is **partly supported**: better accounting, and better attribution on three seams. It is not better on the runner seam, and it is mixed on wild pitches.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| W1 Team grade numbers (v1 / v2 / B-R, N2x, N0, N2, actual wins, slopes, paired differences) | confirmed | Mine vs theirs: v2 2.016/2.848/2.077/4.895 vs 2.02/2.85/2.08/4.90; v1 2.207/2.966/2.444/5.016 vs 2.21/2.97/2.44/5.02; B-R 3.520/3.392/3.592/4.847 vs 3.52/3.39/3.59/4.85; v2−B-R on actual wins +0.048 (−0.30, +0.41) vs +0.05 (−0.31, +0.42) |
| W2 Nothing fitted on 2015-2025 | confirmed | κ 0.9299 and φ 0.465 fitted on 1998-2014 (`poc/war/results/*.json`). Schedule coefficients use `TRAIN_END` 2014. b = 0.9335 is a count from each season's games. The double-play table pools all seasons but is an expectation table, not fitted to wins |
| W3 Calibration slope 0.91 (0.87, 0.96) | confirmed | 0.912 (0.872, 0.956) over team-seasons; resampling whole seasons 0.912 (0.863, 0.956). B-R 0.979 (0.946, 1.007) |
| W4 Conservation, 6e-14 at every step | confirmed (as defined) | My own build from SPEC.md, 5 seasons: offence 5.7e-14, defence 2.8e-14. Statcast and framing seams under 1e-14 per team, 0 unjoined rows. My player-stint values equal war-v2's build to 1e-14 |
| W5 "Every run once": defence also debited | **refuted (new leak, inherited from the prior)** | The batted-ball leftover a defence allows is charged to nobody: SD 11.3 runs per team-season. Its correlation with the leftover the same team earns is −0.07 |
| W6 Prior's double-play double count, 5.1 runs SD | confirmed | `credit.py`: runners get `run_res` against an `OUTG`×state mean that mixes double plays and plain outs. `assemble.py:166` then charges the batter `dp_raa`. My own double-play part of the runners' leftover: SD 5.9, r 0.64 with `dp_raa` (SD 5.06) |
| W7 Only three steps move team totals | confirmed | v2's team total is 81 + (162/G)·(RAA_seq − dp_raa + sched)/(rpw + r_hi·b), rebuilt from the prior's stored table with no credit-move terms |
| W8 b1 runner share 0.45 | **overturned** | adv-follow: the 0.45 is where luck falls (with every player's true credit set to zero the criterion still gives 0.45). It recommends 0.85, range 0.70-0.95 [read: agents/adv-follow/RESULT.md] |
| W9 c1 per-play split: starters vs contact 0.834 → 0.873 | confirmed | Mine 0.8324 at φ = 0 (pitcher keeps all) → 0.8727 at 0.465. This is a sweep of φ in the per-play rule, not v1's team-average rule. Not by construction: r peaks at φ ≈ 0.6 (0.877) and falls to 0.859 at φ = 1. φ itself is still unsettled |
| W10 c3 Statcast rule: starters vs contact 0.916 | **overturned as validation** | The rule gives the pitcher the EV/LA expectation, and the check is Savant's EV/LA-based xwOBA. war-v2's Threats says so; its Summary still headlines the number |
| W11 c3 fielders vs OAA "0.28 → 0.73 runs per run" | **weakened** | v1 unscaled (φ = 1) gives slope 0.605 at the same r 0.486. So 0.28 → 0.61 is the share, by construction. The real gain is r 0.486 → 0.608 and slope 0.61 → 0.73. OAA shares the outcomes, so it is not fully independent |
| W12 c3 park adjustment per adv-bip | confirmed applied | `s3_statcast.py` removes a shrunk park rate measured on visiting defences before fielders get the play |
| W13 d2 wild pitches: catchers vs blocking 0.32 → 0.60 | **weakened** | Partly mechanical: Savant's blocks-above-expected contains the actual count, and the wild-pitch piece correlates 0.51 with the raw count alone. v2's rule gives 0.60 runs per run of own blocking and 0.51 per run of pitch difficulty (ideal 0). Lowest RMS gap of the rules tried (1.38), chosen before that comparison |
| W14 d1 steals 50/50 | consistent with evidence | Success split about 0.5 [read: agents/battery-running/RESULT.md]; catcher share 0.35-0.75 by criterion [read: agents/adv-run/RESULT.md] |
| W15 d3 framing | confirmed (consistent) | Matches zone-model's catcher table (Bailey +22, Kirk +12). adv-count's independent framing model ranks Bailey 2nd and Kirk 3rd [read: agents/adv-count/RESULT.md]. Only the call part is booked, as r2-drift N10 requires. N13 does not apply (no count ledger is booked) |
| W16 Known stories | confirmed | My SPEC build: Arrieta 2015 7.23 (2.89 / 4.34 by half); Ramirez 2.56 BOS / 3.77 LAN; Sabathia 2.66 CLE / 4.38 MIL; Crow-Armstrong 3.80 → 4.70; Raleigh 7.89 → 8.71. All equal war-v2's |
| W17 2025 leaders plausible | confirmed | My v2 2025 top 10 (Statcast rule and framing): Judge 9.99, Ohtani 9.21, Raleigh 8.71, Skenes 7.50, Perdomo 7.32, J. Rodríguez 7.15, Skubal 6.87, Witt 6.84, Tatis 6.63, Turang 6.60. League total 1000.19 |
| W18 a2 replacement per team-game | **weakened** (player level) | The team gain is mechanical: every team gets exactly .5 from replacement plus the .2942 base, so team accounting is just wins above average. It ties a player's replacement credit to his teammates' usage, which breaks the owner's invariance test |

## Details

All my code is in this folder and shares nothing with war-v2's scripts. I imported war-v2's `v2.build` once, as a black box, to compare my player values with its own.

| script | what it does |
| --- | --- |
| `team_regrade.py` | Team grade from the prior's stored `player_season.parquet`, my own season constants (from the event files) and games (from gameinfo), and my own B-R per-stint aggregation with my own team map |
| `conserve_check.py` | My own double-play part of the leftover; my own SPEC.md build for 2005, 2012, 2019, 2024 and 2025; the asymmetry check |
| `validate_check.py` | φ sweep against contact; fielders vs OAA, scaled and unscaled; seven-way regressions on catcher blocking |
| `stories_check.py` | My own SPEC.md build, with per-team-game replacement and the structural runs-to-wins step, for the known stories and the 2025 leaders |

Results are in `results/*.json`. Inputs shared with war-v2: its `scratch/rows_*.parquet` (the prior's baselines, park and schedule terms, plus its per-play pieces) and its Statcast and framing per-ball rows. I checked each identity on those rows. I did not rebuild the rows.

### 1. Team grade (worry 1)

- **Formula.** v2's team total collapses to `81 + (162/G)·(RAA_seq − dp_raa + sched)/(rpw + r_hi·b)`. My own season constants give b = 0.9335 and an implied shrink of 0.9528, against war-v2's 0.93 and 0.953. My rebuild of the stored `war_seq` team totals matches to 1.4e-14.
- **B-R.** My per-stint sums from the war_daily files match full-season's loader on 840 of 840 team-seasons (largest difference 0.000).
- **Actual wins.** Mine count tie games in G, so 18 team-seasons differ from target-principles' `real` by 0.5 wins per 162. The real-wins miss is unaffected at the second decimal (4.895 vs 4.90).
- **Paired differences, 2015-2025 without 2020, 2,000 draws over team-seasons:**

| | N2x | N0 | Actual wins |
| --- | --- | --- | --- |
| v2 − v1, mine | −0.192 (−0.271, −0.108) | −0.118 (−0.198, −0.035) | −0.121 (−0.217, −0.029) |
| v2 − v1, theirs | −0.19 (−0.28, −0.11) | −0.12 (−0.20, −0.03) | −0.12 (−0.21, −0.03) |
| v2 − B-R, mine | −1.504 (−1.807, −1.211) | −0.544 (−0.868, −0.236) | +0.048 (−0.297, +0.408) |
| v2 − B-R, theirs | −1.51 (−1.81, −1.19) | −0.55 (−0.86, −0.24) | +0.05 (−0.31, +0.42) |
| b0 alone (v2 − v2 without the fix), mine | −0.028 (−0.093, +0.034) | −0.069 (−0.120, −0.015) | −0.073 (−0.136, −0.010) |

- **The double-count fix does not register on the primary target.** It helps on N0 and actual wins (war-v2 reports this correctly), but not on N2x.
- **Training seasons 1998-2014** reproduce too: v2 2.09 / 2.92 / 4.45; B-R 3.84 / 3.56 / 5.14. v1's κ was fitted to real wins on these seasons, so v1 vs v2 there is not a fair comparison.

### 2. Conservation and the double count (worry 2)

- **Double count.** Retrosheet's double-play grounder is class `OUT`+`G` (`events.py:71`). Its expected value per base-out state therefore mixes double plays and single outs. So the runner's leftover (`credit.py:77, 121`) carries most of the double-play cost, and `assemble.py:166` charges the batter `−0.37 × (GDP − expected)` again. Both pieces enter `off_lw` (`assemble.py:268`).
  - The second booking is 5.06 runs SD per team-season.
  - The piece it duplicates, my own (event, state, GDP) − (event, state) mean, is 5.91 SD, r 0.64 with it.
  - The correlation is not 1. `dp_raa` is a flat 0.37 per double play, while the leftover varies with state and also credits non-double-play outcomes in the same cells.
  - The double booking is real. "5 runs SD" is the size of the second booking, not of the error that remains.
- **The leak war-v2 did not report.** The leftover is a play's run value beyond the usual value of its event in that state: extra bases, outs on the bases, advances on throws. v1 and v2 credit all of it to the batting team's runners and batters. No defensive player is ever debited or credited for it.
  - So outfield arms, relays and throws that prevent advancement belong to nobody. play-validate-run found kill credit tracks arm strength, r 0.25 [read: agents/play-validate-run/RESULT.md].
  - The identities war-v2 asserts are built around this gap: defence = events allowed + battery. They pass by definition.
  - Size: the batted-ball leftover a team's defence allowed has SD 11.3 runs per team-season. It barely tracks the leftover that team earned (r −0.07).
- **Charging it to the defence (post hoc, one variant):**

| | N2x | N0 | Actual wins |
| --- | --- | --- | --- |
| Test seasons | +0.184 (+0.061, +0.303) | −0.131 (−0.243, −0.029) | −0.081 (−0.193, +0.030) |
| Training seasons | +0.10 | −0.23 | −0.04 |

- **Reading the leak.** The opponent's leftover is in the real runs a team allows but not in N2x, which is built from event counts. So N2x rewards leaving it out. This is target dependence of exactly the kind COMMON.md warns about. Part of v2's (and v1's) N2x margin comes from a one-sided booking of the leftover.

### 3. Were the adversaries' corrections followed? (worry 3)

- **Runner share (b1).** war-v2 used play-validate-run's 0.45 and called its size "0.45-0.75 open". adv-follow overturns the 0.45 as attribution evidence and recommends 0.85 (0.70-0.95), with a per-play rule where Statcast exists.
  - adv-follow's file is dated 02:24:30 and war-v2's RESULT 02:24:44. war-v2 could not have used it. This is timing, not negligence.
  - The b1 move scales with (1 − s): at 0.85 it is 0.15/0.55 = 27% of what war-v2 shows. The hitter SD falls from 1.9 to about 0.5 runs. The fast-runner and slow-runner means (−1.4 / +1.3 runs) shrink to about −0.4 / +0.4.
- **φ for seasons without tracking.** adv-follow says that against team OAA, the prior's team-average rule leaves the pitcher 52% of the measured defence at φ = 0.465, and needs φ ≈ 0.97.
  - My sweep is the per-play rule. Against contact, its correlation is flat from 0.465 to 0.75 and peaks near 0.6.
  - Neither result pins φ for the per-play rule. Keeping 0.465 is "assumed", which war-v2's SPEC lists. Its verdict for c1 should say φ is disputed.
- **Park adjustment before fielders get the play in full (adv-bip):** applied.
- **N13 and N10 (r2-drift):** v2 books no count ledger, so the N13 double count does not arise. Framing is the call effect only, not where taken pitches were thrown, so N10's double count does not arise either.
- **Catcher's steal share:** 50/50 kept, consistent with battery-running's success split and adv-run's range.
- **Blocking and battery-running's wild-pitch / passed-ball split (pitcher 0.83-0.86).**
  - war-v2's rule (passed balls to the catcher plus half the wild pitches) gives the catcher far more than battery-running's per-pitch 15%.
  - In my regression it puts 0.60 runs on the catcher per run of his own blocking and 0.51 per run of his pitchers' difficulty.
  - battery-running's 15% share puts 0.15 / 0.15. The scorer's rule puts 0.20 / 0.06.
  - Every fixed share puts about equal weight on both, because wild pitches plus passed balls ≈ own blocking + difficulty.
  - v2 has the smallest RMS gap of the rules tried (1.38 vs 1.79 / 1.78 / 1.74). This is "best of seven fixed rules, compared after choosing", as war-v2's updated RESULT says. It is not "supported".
- **One step beyond the evidence.** The Summary's "catchers' credit tracks blocking (0.32 → 0.60)" without the 0.51 contamination.

### 4. Are the validations independent? (worry 4)

- **Starters, Statcast rule (0.92).** Not independent: same inputs (EV/LA) on both sides.
- **Starters, per-play rule (0.87).** Partly independent. It is not a pure shrinkage artefact, because the correlation does not rise all the way to φ = 1. But xwOBA and the credit share every strikeout, walk and home run, which is why even φ = 0 gives 0.83.
  - The "beyond-contact slope" falls with φ by construction: 0.79 at 0 → 0.49 at 0.465 → 0.14 at 1.
- **Fielders (0.73 vs 0.28).**
  - 0.28 → 0.61 is v1's own rating at full weight. Only the share changed.
  - The rest (0.61 → 0.73, r 0.49 → 0.61) is a real improvement in the expectation model: exit velocity, launch angle and direction instead of batted-ball type and fielder.
  - Statcast's fielder play and OAA are both "out made minus a model's chance", so they share the outcome noise on the same balls. OAA's better model (starting positions) is what makes it partly independent.
- **Catchers.** Partly mechanical: the actual count is inside both sides.
- **Double plays vs the batter's own speed (r 0.43) and runner speed:** independent measurements. They agree with play-validate-run.

### 5. Sanity (worry 5)

- **Known stories.** All reproduce exactly (W16).
- **Agreement with known-stories, v1.** Arrieta's halves 3.34 / 5.19 vs known-stories' 3.35 / 5.22, and Sabathia CLE 2.85 vs 2.98. The small gaps are war-v2's v1 including the schedule term, while known-stories used `war_seq` without it. Manny LAN 4.04 and Sabathia MIL 4.72 agree exactly.
- **Arrieta 2015 is shown as it happened** (2.89 then 4.34).
- **2025 leaders and movers** look plausible.
  - The biggest gainer, Patrick Bailey (+2.59 wins, framing +22 runs), rests on zone-model, which adv-count's independent model supports in rank.
  - **Version drift.** war-v2's RESULT text and its result files went through a framing refit: an earlier draft said +2.17 / +18. The final RESULT (02:24) matches the final files (02:23).
- **Per-game replacement (a2) shifts value away from deep starters.** Arrieta loses 0.37 wins. A starter's game share is 0.12·sp/(0.12·sp + 0.03·rp): about 0.89 for a 6-inning start, 0.97 for 8. So depth past six innings is nearly unpaid, and his replacement credit depends on who relieves him.
- **What a2's team gain means.** It is mechanical: replacement no longer differs between teams, so team accounting becomes pure wins above average. That is a fine team-level choice, but it is evidence about the replacement pool, not about players.

### 6. What v2 still assumes rather than validates (worry 6)

- **Runner share.** 0.45 is now contradicted; adv-follow's 0.85 is itself a fixed-share approximation.
- **φ = 0.465** for seasons without tracking: disputed.
- **Wild-pitch share 0.5**, and passed balls entirely to the catcher. A fixed share cannot be clean.
- **Steal split 50/50.**
- **The leftover** is credited to the offence and debited from no defender.
- **Placement and hit detail** stay with the pitcher in Statcast seasons.
- **Statcast fielder rating:** no starting positions; one season's park rate.
- **Replacement:** level, the 57/43 split, starter and reliever weights, and per-game sharing.
- **Positional adjustments:** conventions.
- **Runs to wins after 2015:** slope 0.91, uncorrected.
- **Park and schedule:** one park factor; schedule coefficients fitted 1998-2014.
- **Framing:** a season rate spread evenly over taken pitches, so a catcher's framing in a given game is his average, not what happened. Season totals are unaffected.

### Final grade, and what can be claimed against the published sites

- **"v2 is a better-conserving WAR than v1": supported.** It removes a real 5-run double booking. It keeps v1's one-sided leftover.
- **"v2 is better attributed than v1": partly supported.**
  - Better: double plays to the batter; per-play pitcher/fielder split; Statcast fielder rule (r 0.49 → 0.61); framing.
  - Not shown, likely worse than the evidence-best choice: runner share 0.45.
  - Mixed: wild pitches (closer to blocking, but charges pitcher difficulty to catchers).
  - Cost: replacement per game, at player level.
- **Against Baseball-Reference's published per-stint numbers, one can claim:**
  - On neutral expected wins, per-stint team sums are closer: −1.50 on N2x (mostly shared arithmetic) and −0.54 on N0 (−0.87, −0.24), which survives.
- **One cannot claim:**
  - Better on actual wins (+0.05, interval −0.30 to +0.41).
  - Better calibrated (B-R 0.98 vs 0.91; B-R is better).
  - Anything about within-team attribution versus B-R: no play-level test of B-R's splits was run.
  - That v2's N2x margin is clean, since part of it comes from leaving the opponent's leftover uncharged.
  - FanGraphs comparisons rest on a second-hand file and should stay labelled.

## Threats

- **Shared inputs.** I used war-v2's row tables, which carry the prior's baselines, park and schedule terms. A bug upstream of those rows would be shared. I checked identities on them, and the stored `war_seq` against my own team rebuild, but I did not rebuild park or schedule.
- **Targets.** N2x, N0 and N2 come from target-principles' code (adversarially checked by adv-fullseason), not mine.
- **Post hoc.** The defence-leftover variant is one post-hoc variant. Its sign pattern (better on N0, worse on N2x) is what the arithmetic predicts, but the size is from one try.
- **The wild-pitch regression** uses Savant's blocking model as truth, and so does war-v2's. adv-run rightly calls it a model, not a measurement.
- **Multiple comparisons.** About 25 intervals here, uncorrected.
- **The adv-follow timing** rests on file times. I did not ask either agent.

## Next

1. **Book the leftover on both sides:** the defence on the field is charged (or credited) for what it allows, with an arm/relay rating getting the fielders' part. Re-grade on N0 and actual wins, pre-declared.
2. **Re-run b1 at adv-follow's 0.85** (and its per-play rule for 2024-25). Re-state who moved.
3. **Replace the fixed wild-pitch share with actual minus expected per pitch,** from pitch difficulty (2016+), so the coefficient on difficulty is zero by design.
4. **A replacement rule** that fixes team totals without tying a player's credit to his teammates' usage. For example: a flat per-out and per-PA rate, scaled per team-season, and graded by the owner's invariance test.
5. **Fix the Summary wording** before the lab quotes it. The fielder slope's baseline is 0.61, not 0.28. The 0.92 for Statcast starters is by construction. The catcher row should state the 0.51 contamination.
