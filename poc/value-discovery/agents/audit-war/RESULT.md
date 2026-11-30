# Adversarial audit of the prior WAR study (`poc/war/REPORT.md`)

## Summary

I attacked the headline claim ("ours, sequencing-neutral, beats both sites' designs by about 0.2 wins on the other-half test against neutral BaseRuns wins") with negative controls, decompositions and a leak-free re-run. I used the study's own code unchanged and drew fresh random splits.

- **The test is not blind to attribution. Cleared.** A "team-average WAR" gives every player his team's half-A total, shared by playing time. It scores **0.40 wins worse** than ours (+0.26 to +0.53). A deliberately wrong (mirrored) attribution scores **1.0 worse**. The team's own half-A BaseRuns wins score **0.25 worse**.
- **The margin over Baseball-Reference's design is robust.** It is +0.19 to +0.23 in every variant I ran, the leak-free one included. Most of it comes from what the team total counts (defence valued at average event values, not in base-out context). Only about 0.05 comes from how the team's credit is split between its players.
- **The margin over FanGraphs' design is fragile. Material.** On identical splits it is +0.23 with the study's park adjustment and **+0.04 (−0.08, +0.16) without it**. The replica books the full run park factor on FIP pitchers, whose FIP never contained the park's effect on balls in play. Its fielders' rating also misses part of the team's ball-in-play result. If fielders get the whole team result, the gap falls to +0.06 (−0.04, +0.17).
- **Leakage between halves: minor.** Half-B playing time does leak half-B results. Fixing it moves every version by the same amount.
- **Coding: no material errors found.** Defence conservation is exact. Offence conservation is off by at most 1.9 runs per team-season.
- **Baseball-Reference gap: reproduced** (SD 20.3 runs). Pitcher fielding, catcher columns and a scale mismatch are ruled out as innocent causes. The report's text misstates the sample (690 team-seasons, mean −5.8; its own JSON says 660 and −5.18).

## Verdict table

| id | claim / attack | status | grade | one-line evidence |
| --- | --- | --- | --- | --- |
| H1 | Ours beats the rWAR design by ~0.2 | supported | cleared | +0.19 to +0.23 in all five runs, including leak-free: +0.23 (+0.14, +0.32) |
| H2 | Ours beats the fWAR design by ~0.2 | refuted as stated | **material** | +0.23 → +0.04 (−0.08, +0.16) on the same splits when park factors are dropped; +0.06 n.s. with team-constrained fielding |
| C1 | Test cannot see attribution (circularity) | refuted (test does see it) | cleared | team-average control +0.40 (+0.26, +0.53); mirrored attribution +1.02; team half-A BaseRuns +0.25 |
| C2 | The margin is "better attribution" | mostly refuted | material (wording) | hybrid: design's within-team split + ours' team totals is only +0.05 (rWAR) / +0.09 (fWAR) behind ours; ours' split + design totals is +0.24 / +0.18 behind |
| L1 | Halves leak (both teams in a game, `half` column) | refuted | cleared | split is by game id, so both teams share a half; `half` in events is a half-inning id, unused by the split |
| L2 | Season-level quantities leak half B | real but small | minor | leak-free run (no park, no schedule, raw target) keeps H1 and the team-average control; H2's change is the park booking (see H2), not leakage |
| L3 | Half-B playing time leaks half-B results | real | minor | playing-time-only predictor 12.18 vs constant 13.01; rescaling PT to the league per-game rate raises all versions 0.1-0.2 and leaves margins (+0.28 fWAR, +0.19 rWAR) intact |
| R1 | fWAR replica is a strawman | partly supported | material | park over-correction on FIP pitchers (H2); location-free fielding correlates 0.87 with the team ball-in-play result in half seasons |
| R2 | rWAR replica is a strawman | refuted | cleared | its pitchers use RE24 (less sequencing noise than the real RA9), so if anything it is generous; fielding only moves credit within the team |
| R3 | Per-version calibration hides a disadvantage | refuted | cleared | it helps replicas (fWAR pitcher slope 1.48 vs ours 0.87) |
| O1 | Overfitting / split luck / intervals | mostly refuted | minor | margins reproduce on three fresh seeds; season-cluster bootstrap gives similar intervals; analyst forking paths across passes remain unquantified |
| K1 | Conservation identities | supported | cleared | defence credit + dre against: max 6e-14 runs; offence credit − team dre: max 1.9 runs per team-season (840) |
| K2 | Coding errors (states, walk-offs, steals, bbt) | none material | minor | ≤3 rows/season with outs_pre ≥ 3; walk-off leftover RE ~55 runs per league-season; ~350 PA rows/season with a steal share credit among all runners; unknown batted-ball type ≤1.2% |
| B1 | B-R 14-20 run conservation gap | reproduced; cause unknown | minor (overstated text) | SD 20.27 (runs_field), 13.74 (runs_defense); 660 team-seasons, not 690; innocent causes tested and ruled out |

## Details

**Setup common to my runs.** I imported `poc/war/{assemble,adjust,attribution,targets}.py` unchanged and pointed them at `$WARDATA`. I used the same fit/test rule (fit 1998-2014; test 2015-2025 without 2020, 300 team-seasons), the same ballast grid, the same intercept plus two slopes per version, and the same scoring. Each run drew 4 random game splits × 2 directions with its own seed (20261130, 424242, 777). Errors are wins per 162. Intervals are the 95% paired bootstrap over team-seasons; in `control_rebuild` I also report a season-cluster bootstrap, which is wider but similar. Run time is about 2 minutes per run, on one core and under 2 GB.

**Variants tried (multiple comparisons).** Seven predictors in `control_teamlevel`, 14 in `control_rebuild` (7 versions × two playing-time treatments) on two targets, 7 in `control_hybrid`, 4 × 2 in `control_noleak`. That is about 45 scored lines. The key contrasts were chosen before seeing any result, except the park-on re-run in `control_noleak.py park`: I added it after the no-park result to isolate its cause.

### 1. Reproduction
`control_teamlevel.py` re-scores the study's stored `adjust_splits.parquet` and reproduces its table exactly: ours 8.88 on the neutral target, fWAR design +0.21, rWAR design +0.19.

### 2. Negative controls (C1): can the test see attribution?
| Predictor (neutral target unless stated) | RMSE | minus ours |
| --- | --- | --- |
| ours, sequencing-neutral (`control_rebuild`, seed 20261130) | 8.80 | — |
| CONTROL team-average of ours (same team totals, shared by playing time) | 9.20 | +0.40 (+0.26, +0.53); season-cluster (+0.23, +0.60) |
| CONTROL mirrored attribution (team total kept, best player made worst) | 9.82 | +1.02 (+0.78, +1.26) |
| CONTROL playing time only | 12.18 | +3.38 |
| CONTROL team's own half-A neutral BaseRuns wins, no players (stored splits) | 9.13 | +0.25 (+0.12, +0.38) |
| CONTROL team's half-A real wins | 10.00 | +1.12 |
| CONTROL constant | 13.01 | +4.13 |

Why the test can see attribution even though rosters are the same in both halves: playing time is reshuffled between random halves (a starter makes 15 starts in one half and 17 in the other), so whose rate is high matters. A bad attribution is clearly punished. The test therefore *can* see attribution. The next question is whether ours' margin over the designs *is* attribution.

### 3. Decomposition (C2): totals or split?
`control_hybrid.py`, seed 424242. In each hybrid, one version supplies the within-team split and the other supplies the team totals (on each side: hitters by PA, pitchers by outs).

| Version | RMSE | minus ours |
| --- | --- | --- |
| ours | 8.96 | — |
| fWAR design | 9.14 | +0.19 (+0.06, +0.31) |
| rWAR design | 9.15 | +0.19 (+0.10, +0.28) |
| fWAR design's split, ours' team totals | 9.04 | +0.09 (+0.01, +0.16) |
| ours' split, fWAR design's totals | 9.14 | +0.18 (+0.08, +0.29) |
| rWAR design's split, ours' team totals | 9.01 | +0.05 (+0.01, +0.10) |
| ours' split, rWAR design's totals | 9.19 | +0.24 (+0.14, +0.34) |

So roughly three quarters of the margin is *what the team total counts*: the defence's events valued at their average worth, with the whole ball-in-play result given to someone. A small, significant part (0.05 to 0.09) is the within-team split. The report's sentence "adds up to team expected wins better" is fair. A reading of "attributes better between players" is supported only for that small part.

### 4. The fWAR-design margin (H2, R1)
Same seed (777), no schedule adjustment, raw half-B BaseRuns target (`control_noleak.py` and `control_noleak.py park`):

| | ours | fWAR design | rWAR design | team-average |
| --- | --- | --- | --- | --- |
| with the study's park factors | 9.11 | +0.23 (+0.10, +0.36) | +0.21 (+0.12, +0.29) | +0.36 |
| no park factors | 9.06 | **+0.04 (−0.08, +0.16)** | +0.23 (+0.14, +0.32) | +0.43 |

Mechanism (from the code, `assemble.py` lines 196-204): every pitcher gets `bf × lg_rpa × (pf − 1)` added. For ours and the rWAR design, the pitcher's value contains every event, balls in play included, so the full park term is the right correction. For the FIP replica, balls in play are valued at the league average, so they hold no park effect. The fielders' rating is park-corrected separately, from visiting fielders. The ball-in-play part of the park term is therefore subtracted from something that never contained it. That costs the replica about 0.2 wins on this test, which is the whole headline margin. Does the real fWAR book a run park factor on FIP the same way? FanGraphs park-adjusts FIP [memory]; I don't know the exact factor it uses. Either way, the claim "beats FanGraphs' design" depends on this booking choice.

Independently, `control_rebuild` shows that giving the fWAR design's fielders the whole team ball-in-play residual, with pitchers kept on FIP, cuts the gap to +0.06 (−0.04, +0.17). The replica's location-free fielding rating correlates 0.87 with the team's ball-in-play result over half seasons (slope 1.06). A better fielding input such as OAA or UZR would close part of the gap. The report's line "balls in play for pitchers … is the main reason our version beats FanGraphs' design" is better put as: someone must get the ball-in-play result, and the park term must match what each piece contains.

### 5. Leakage (L1-L3)
- The halves are drawn by game id (`adjust.split_test`), so both teams in a game always land in the same half. The events' `half` column is `pd.factorize(gid_inning_topbot)`, a half-inning id. The split never uses it, and `phi.py` uses its own odd/even order. Cleared.
- Season-level pieces computed on full seasons:
  - League-level (shared by all teams, absorbed by the intercept): linear weights, RE tables (`pooled_tables` pools state detail over all 1998-2025, test seasons included), league means and baselines, replacement shares, fielding rates by position and type.
  - Team-specific: park factors (three seasons, half B included), fielding park rates (visitors, three seasons) and schedule rates (opponents' full seasons, as the report states).
  - The leak-free run removes park and schedule. H1 and C1 survive it; H2's change is explained in section 4.
- Playing time: the projection multiplies by half-B PA and outs. A team that hits well in half B bats more, so PA counts carry half-B results. Playing time alone beats a constant by 0.8 wins. Rescaling every team to the league's PA and outs per game raises all errors by 0.1 to 0.2 and leaves the margins unchanged (fWAR +0.28 (+0.14, +0.42), rWAR +0.19 (+0.10, +0.28)). Minor for the comparison. It does inflate the absolute accuracy of every version.

### 6. Overfitting and intervals (O1)
Ours' margin over the rWAR design replicated at +0.19, +0.19, +0.21 and +0.23 on my fresh seeds (stored run: +0.19). The fWAR margin was +0.22, +0.19 and +0.23 with park factors. The paired team-season bootstrap is the right unit, and the season-cluster bootstrap (only 10 seasons) gives similar intervals. What is not protected is analyst choice: the report went through several passes over the same 2015-2025 seasons (its caveat 9), and my H2 finding shows that one such choice (park booking) carries the whole fWAR margin. Calibration fitted per version helps the replicas, not ours.

### 7. Coding checks (K1, K2), `coding_checks.py`
- Identities, re-derived independently from `credit/` against `events/`:
  - Defence: pitcher nonbip + bipexp + np + pot, plus catcher `cat_np`, equals minus the dre against, to 6e-14 runs.
  - Offence: batter `bat_exp` + runner `br` equals the team's dre to within 1.9 runs per team-season, over all 840. The missing pieces are presumably non-PA plays with nobody on, which go to nobody. This is consistent with the report's stated small leak.
- Rows recorded with outs_pre ≥ 3: 0 to 3 per season. Their state code collides with a real state (bases × 3 + 3). Negligible.
- Walk-offs: about 200 per season end on a non-third out and keep the run expectancy of the leftover state, about 55 runs per league-season (about 2 per team) credited to home offences. That is the RE24 convention. Minor.
- About 350 PA rows per season also carry a steal or caught stealing. Their residual is shared equally among all runners on base rather than given to the stealing runner. This misattributes credit but conserves it. Minor.
- Batted-ball type is unknown on at most 1.2% of balls in play, and BIP hits with no first fielder are at most 0.3%. Minor.
- 2020 is out of the test. The extra-inning runner is in the RE start state, so nobody is credited for him. Credit rows are kept per game and team, so traded players are assigned correctly. Pitchers batting have their own baseline. No errors found.

### 8. The Baseball-Reference conservation gap (B1), `bbref_gap.py` (aggregates only)
- **Reproduced.** For 2003-2025 without 2020 (660 team-seasons): fielding runs given to non-pitchers minus `xRA_def_pitcher` removed from pitchers has mean −5.18 and SD 20.27. Correlation 0.86. The report's text says 690 and −5.8; its own `k1_conservation.json` says 660 and −5.18.
- **The wider column.** `runs_defense` gives SD 13.74 (correlation 0.94). That column also contains `runs_position` (the positional adjustment), so it is not the right comparison. Even so, it is closer.
- **Innocent explanations tested:**
  - Pitchers' own fielding: every pitcher row in the batting file has `runs_field` = 0, so it is absent from the "given" side and cannot explain the team-level scatter.
  - Catcher runs: subtracting them makes the gap worse (SD 22.0).
  - Dropping `runs_good_plays`: worse (24.9).
  - A scale mismatch: the best linear fit of removed on given has slope 1.14 and still leaves SD 19.8.
  - Multi-team stints: rows are per stint and team, so a traded player's runs stay with each team.
- **League totals don't match either.** Over 2016-2025, summed `xRA_def_pitcher` runs at several hundred runs per league-season (both leagues together) while summed `runs_field` is near zero. Part of the gap is a level difference, not team-level scatter. The 2013+ mean gap is −8.5 (SD 22.5); for 2003-2012 it is −1.2 (SD 16.4).
- **Plausible but untested cause.** The pitcher side may use a different or team-level version of the fielding figures (for example team shift runs from 2013) [memory, unverified]. The measurement is right. "Double counted or dropped" is right as accounting. "Cannot see the cause" stands.

## Threats

- **My controls reuse the study's code**, so a shared bug there would hide in both sides of my comparisons. I checked the identities independently, but not the linear weights or RE values against an outside source.
- **The team-average control is passed through the same per-player ballast.** Shrinking a team quantity per player is odd: the fit picked the largest ballast (800). The pure team-level control from the stored splits (+0.25) avoids that and tells the same story.
- **The park mechanism for H2 is inferred from the code** and confirmed by the same-seed contrast. I did not build a "correct" component park factor for FIP to say how big the fWAR margin would be under a fair booking. +0.04 (no park) and +0.23 (full booking) bracket it.
- **All differences are about 0.2 wins on errors of about 9**, near the noise floor. The bootstrap does not include split-to-split variation. Point estimates moved up to 0.15 in level between my seeds; margins moved up to 0.04.
- **The hybrid decomposition is not unique.** The two orders give +0.05/+0.24 and +0.09/+0.18. Interactions are unattributed.

## Next

1. **Book the park adjustment by component.** Give the FIP replica (and any FIP-like part) only the park effect on K, BB and HR, then re-score H2. This decides whether "beats FanGraphs' design" survives.
2. **Use OAA for the fWAR replica's fielding** (2016+, held out by season), to see how much of the remaining gap is a crude fielding input.
3. **Put the team-average control into the standing test suite.** Then report "attribution beyond team totals" (ours vs team-average, +0.40) as its own number, next to "beats designs".
4. **Make the split test causal for attribution.** Split by date blocks (first and second half) rather than random games, so playing-time changes are larger. Or score within-team differences directly, for example the half-B team total of players whose playing time rose against those whose time fell.
5. **Find the cause of the B-R league-level mismatch** by reading B-R's pitcher-defence page again, specifically on shift and team-level runs [to read: baseball-reference.com/about/war_explained_pitch.shtml].

Files: `control_teamlevel.py`, `control_rebuild.py`, `control_hybrid.py`, `control_noleak.py` (`park` argument for the same-seed contrast), `coding_checks.py`, `bbref_gap.py`; outputs in `results/*.json`. Run from the worktree root with `python3 -I poc/value-discovery/agents/audit-war/<script>`.
