# WAR v2.1: the adversaries' corrections applied to v2, regraded

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

v2.1 is v2 plus five switchable corrections. Every step conserves to 1e-13 runs; at v2's settings the code reproduces war-v2 exactly.

- **The defensive mirror (step 1) is the only change that moves team totals.** The defence is now charged the exact negative of the leftover the offence is credited for: 11.3 runs SD per team-season. It goes to named defenders (the fielder who made the error, the outfielder who fielded the ball, the double-play starter and pivot, the battery), and anything else to the team's fielders.
- **Team grade, 2015-2025, 300 team-seasons.** Against real-runs expected wins (N0) v2.1 misses by 2.72 (v2 2.85; −0.13, interval −0.24 to −0.02). Against actual wins 4.82 (v2 4.90; −0.08, −0.20 to +0.03). Baseball-Reference's published numbers miss actual wins by 4.85; v2.1 now edges it (−0.04, −0.41 to +0.33), which is a tie. On the event-count target N2x v2.1 is worse (2.20 vs 2.02), because that target cannot see advancement. Calibration is unchanged (slope 0.91).
- **Play level.** The outfielders' new charge tracks their arm strength: r 0.34 (0.25, 0.43). Runner credit tracks the runner's speed better: 0.43 → 0.48. Wild-pitch contamination falls: the catcher is charged 0.17 runs per run of his pitchers' difficulty, down from 0.51. He also gets only 0.17 per run of his own blocking (was 0.60). The steal split and the pooled park rate show no clear gain on these checks.
- **Who moved:** SD 0.20 wins per regular. Outfielders and middle infielders move most (0.31-0.36). The known stories hold.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| C1 Defensive mirror to named defenders | supported | Conserves play by play (1e-12). N0 −0.13 (−0.24, −0.02) test, −0.23 (−0.33, −0.13) fit; actual wins −0.08 (−0.20, +0.03) / −0.04. Outfield piece vs arm strength r 0.34 (0.25, 0.43) |
| C1a Double-play piece to starter and pivot | supported | Helps every target: N2x −0.06, N0 −0.04, actual −0.07 (−0.15, −0.00). Real but noisy per player: season reliability 0.33; vs outs above average r 0.10 |
| C1b Outfield piece (advancement on balls an outfielder fielded) | supported at play level; mixed at team level | Arm r 0.34; vs range (OAA) only 0.15. Team: N0 −0.08 (−0.15, −0.02) fit, −0.03 (−0.11, +0.06) test; N2x +0.20 (the target's blind spot) |
| C1c Variant: pitcher takes 0.15 of the non-double-play mirror | refuted (not adopted) | His share correlates 0.07 (0.01, 0.12) with the contact he allowed; starters' contact match unchanged |
| C2a Runner share 0.85 | supported | Runner credit vs own sprint speed 0.432 → 0.481 (+0.049; +0.040, +0.059), 2,501 hitter-seasons. Fast runners +1.0 runs, slow −0.9 |
| C2b Per-play rule, 2024-25 | supported as specified; small | Measured ball explains 1.3% / 2.4% of the leftover. Best-copying fixed share 0.92-0.93 (adv-follow 0.95). Moves a hitter 0.66 runs SD from fixed 0.85 |
| C2c The per-play rule's speed part | inconclusive (kept) | Stable −0.0023 runs per ft/s per ball in all 10 folds. Not lineup order (batter/runner speed r −0.015). Running or unseen ball detail, unknown |
| C3 Park rate pooled over 2024-25 | inconclusive | Removing a park part (none → one season) raises fielders vs OAA 0.591 → 0.608. Pooling adds +0.002 (−0.005, +0.009). One-season rates agree only r 0.65 year to year, so pooling is kept on principle |
| C4 Running game: catcher 0.40, pickoff-caught-stealing to the pitcher | inconclusive at play level | POCS to the pitcher raises the catcher's match to Savant catcher throwing runs (0.778 → 0.809) but lowers the pitcher's to Savant running-game runs (0.431 → 0.381). 0.40 vs 0.50 alone moves both by ≤0.02. Adopted on the variance evidence [read: agents/adv-battery/RESULT.md] |
| C5 Wild pitches + passed balls: pitcher 0.85 | supported for contamination; costs own-blocking signal | Catcher credit per run of pitch difficulty 0.51 → 0.17; per run of own blocking 0.60 → 0.17; RMS gap to own blocking 1.38 → 1.76 (scorer's 1.79) |
| G1 v2.1 closer than v2 to team results | supported on real runs; not on event-count targets | N0 −0.13; actual −0.08 (spans 0); N2x +0.18 (+0.07, +0.30); N2 +0.30 |
| G2 v2.1 closer than Baseball-Reference published | supported on expected wins; tie on actual wins | N2x −1.32 (−1.62, −1.02); N0 −0.68 (−1.00, −0.36); actual −0.04 (−0.41, +0.33) |
| G3 v2.1 calibrated against actual wins | refuted for 2015-2025 | Slope 0.907 (0.86, 0.95); Baseball-Reference 0.980. Top tenth over-predicted 3.7 wins (v2 3.4) |
| S Known stories unchanged in shape | supported | Arrieta 2015 2.97 / 4.24 by half (v2 2.89 / 4.34). Ramirez, Sabathia stints within 0.11 wins |

## Details

All numbers are full seasons, per stint (each team's games only), same games as the credit. Test seasons are 2015-2025 without 2020 (300 team-seasons); 1998-2014 (510) is shown as "fit". Intervals are 95% bootstraps (2,000 draws over team-seasons for team grades, 1,000 over player-seasons for play-level checks), seed 20261130.

### What was built

Scripts, run from the worktree root in this order. Each takes under 8 minutes on one core under `nice -n 19` and stays under 3 GB.

```
python3 -I poc/value-discovery/agents/war-v21/p2_perplay.py    # per-play batter part, 2024-25
python3 -I poc/value-discovery/agents/war-v21/p1_plays.py      # mirror + battery pieces, all seasons; checks equality with war-v2's offence
python3 -I poc/value-discovery/agents/war-v21/p3_statcast.py   # Statcast fielder rule in three park modes
python3 -I poc/value-discovery/agents/war-v21/conserve21.py    # asserts; fails loudly
python3 -I poc/value-discovery/agents/war-v21/grade21.py
python3 -I poc/value-discovery/agents/war-v21/validate21.py
python3 -I poc/value-discovery/agents/war-v21/moved21.py
python3 -I poc/value-discovery/agents/war-v21/stories21.py
python3 -I poc/value-discovery/agents/war-v21/checks21.py      # two threat checks
```

`v21.py` is the library. It imports war-v2's `v2.py` and its row tables unchanged. `build21` is a copy of `v2.build` with the new switches. The leftover arithmetic in `p1_plays.py` is copied from war-v2's `s1_extras.py`, and `p3_statcast.py` copies war-v2's `s3_statcast.bip`. Each copy is marked and checked against the original's output.

**Checks against v2.** At v2's switches, `build21` equals `v2.build` row for row: largest gap 1e-16 wins for v1, v2, and v2 with the Statcast rule and framing. The offence pieces rebuilt in `p1_plays.py` equal war-v2's `extras_bat` in every season (gap 0). My wild-pitch pieces equal war-v2's (2e-16). My one-season park mode equals war-v2's Statcast tables (gap 0).

**The ladder** (each step adds to the one before; "v2.1" is the last):

| Step | Change | Moves team totals? |
| --- | --- | --- |
| v2 | war-v2's final Retrosheet-rule version | |
| 1 | Defensive mirror to named defenders | yes (up to 3.8 wins) |
| 2a | Runner share of the advancement leftover 0.45 → 0.85 | no |
| 2b | Per-play batter/runner rule where a measured ball exists (2024-25) | no |
| 3 | Statcast fielder rule: park rate from visiting defences pooled over 2024-25 (affects only the Statcast configuration) | no |
| 4 | Steals: catcher 0.50 → 0.40; pickoff-caught-stealing to the pitcher | no |
| 5 | Wild pitches and passed balls together: pitcher 0.85, catcher 0.15 | no |

The largest change in any team total at steps 2-5 is 0 wins, asserted. Step 1 moves runs between the two teams of a game. Its league sum is 0.

### 1. Correction 1: the defensive mirror

**What was missing.** On each plate appearance v2 credits the offence with the leftover: double plays, extra bases taken, runners thrown out. The defence was charged only for events at average weights. So an arm that held a runner, or a pivot that turned two, belonged to nobody [read: agents/adv-warv2/RESULT.md, agents/residual-team/RESULT.md].

**The rule** (`p1_plays.py`; M is minus the play's leftover):

| Piece | Who gets it | Team-season SD (wins per 162) |
| --- | --- | --- |
| A plate-appearance play that also has a steal, wild pitch or passed ball on it | The battery, under the steps 4-5 shares | 0.17 |
| Double-play part | Half to the starter (first fielder in Retrosheet's `fseq`), half to the pivot (Retrosheet's `pivot`); all to one man if he did both. The starter was known on every such play | 0.61 |
| Rest, on a play with an error charged | The fielder(s) charged, equal shares | 0.37 |
| Rest, when an outfielder fielded the ball first (hits to the outfield, grounders through, fly balls and tag-ups) | That outfielder | 0.75 |
| Anything else (mostly infield plays) | The team's fielders, shared by balls in play on the field (v2's pot logic), per team-season | 0.45 |
| Whole mirror | | **1.15 (11.3 runs)** |

A fielder at position 1 is the pitcher, and his piece goes on his pitcher row. The pieces are centred on the league per plate appearance on the field, by position, so each position sums to zero every season.

**Conservation.** Play by play, battery + double play + error + outfield + pot = M, to 1e-12. Per team-season, the mirror built with no player key plus the leftover credited to that team's opponents is 7e-15. The team-defence identity holds to 6e-14 at every step.

**A note on POCS.** Retrosheet flags a pickoff-caught-stealing ("POCS…") as caught stealing only, never as a pickoff (about 170-200 a season). It is read from the event text.

### 2. Team grade (full seasons, per stint)

Predicted wins per 162 = a .2942 team + the WAR earned in that team's games. The targets come from target-principles' code: N2x (neutral BaseRuns+ through PythagenPat), N0 (neutral PythagenPat on real runs), N2 (neutral basic BaseRuns). Typical miss (RMSE) in wins. Nothing is fitted.

| System | Seasons | N2x | N0 | N2 | Actual wins | Slope, real on predicted | Ten-bin error | Top-tenth gap |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| v1 (prior) | 2015-25 | 2.21 | 2.97 | 2.44 | 5.02 | 0.89 (0.85, 0.93) | 1.85 | +3.8 |
| v2 | 2015-25 | **2.02** | 2.85 | **2.08** | 4.90 | 0.91 (0.87, 0.95) | 1.43 | +3.4 |
| **v2.1** | 2015-25 | 2.20 | **2.72** | 2.38 | **4.82** | 0.91 (0.86, 0.95) | 1.63 | +3.7 |
| Baseball-Reference, published | 2015-25 | 3.52 | 3.39 | 3.59 | 4.85 | **0.98** (0.93, 1.03) | 0.67 | +1.1 |
| v1 | 1998-2014 | 2.15 | 3.04 | 2.34 | 4.62 | 0.96 | 1.31 | +2.7 |
| v2 | 1998-2014 | **2.09** | 2.92 | **2.05** | 4.46 | 0.99 | 1.05 | +2.0 |
| **v2.1** | 1998-2014 | 2.19 | **2.69** | 2.49 | **4.42** | 0.99 | 1.06 | +1.9 |
| Baseball-Reference, published | 1998-2014 | 3.84 | 3.57 | 3.97 | 5.14 | 0.94 | 1.22 | +2.5 |

Paired differences (negative = first is closer):

| | N2x | N0 | Actual wins |
| --- | --- | --- | --- |
| v2.1 − v2, 2015-25 | +0.18 (+0.07, +0.30) | −0.13 (−0.24, −0.02) | −0.08 (−0.20, +0.03) |
| v2.1 − v2, 1998-2014 | +0.10 (+0.01, +0.20) | −0.23 (−0.33, −0.13) | −0.04 (−0.13, +0.05) |
| v2.1 − v1, 2015-25 | −0.01 (−0.16, +0.14) | −0.25 (−0.39, −0.12) | −0.20 (−0.36, −0.05) |
| v2.1 − Baseball-Reference, 2015-25 | −1.32 (−1.62, −1.02) | −0.68 (−1.00, −0.36) | −0.04 (−0.41, +0.33) |
| v2.1 − Baseball-Reference, 1998-2014 | −1.65 (−1.85, −1.43) | −0.88 (−1.10, −0.64) | −0.72 (−0.98, −0.47) |
| (v2 − Baseball-Reference, 2015-25, for comparison) | −1.51 | −0.55 | +0.05 (−0.36, +0.41) |

**The mirror by piece**, added to v2 one at a time (2015-25; paired against v2):

| Piece | N2x | N0 | N2 | Actual wins |
| --- | --- | --- | --- | --- |
| Double plays | −0.06 (−0.13, +0.01) | −0.04 (−0.12, +0.03) | +0.07 | −0.07 (−0.15, −0.00) |
| Battery | −0.02 | −0.01 | +0.02 | −0.01 |
| Errors | +0.08 (+0.04, +0.12) | +0.01 | +0.08 | +0.01 |
| Outfielders | +0.20 (+0.13, +0.28) | −0.03 (−0.11, +0.06) | +0.17 | +0.03 (−0.05, +0.10) |
| The rest (team fielders) | −0.00 | −0.04 (−0.08, −0.01) | +0.01 | −0.03 |

In 1998-2014 the outfield piece helps N0 clearly: −0.08 (−0.15, −0.02).

**What is by construction, and why the targets disagree.**
- Steps 2-5 change no team total, so this table cannot judge them. Sections 3-4 do.
- **N2x and N2 count events.** They know about double plays but nothing about advancement, on either side. So a mirror that charges a defence for the extra bases it allowed moves v2.1 away from those targets, and closer to real runs (N0) and actual wins, which contain those bases. That is the yardstick's blind spot, as residual-team found (its T2). Part of v2's earlier lead on N2x came from leaving the opponent's leftover off the books [read: agents/adv-warv2/RESULT.md].
- **My team totals reproduce adv-warv2's post-hoc variant exactly**, from independent code: +0.184 N2x, −0.131 N0, −0.081 actual wins. Where in the team the mirror lands cannot change a team total, so this is a check on the bookkeeping, not on attribution.
- **Primary target.** The first-principles target for the mirror is N0: real runs, neutralised. That is the target that contains the thing being booked. The verdicts above are reported against all four.
- **Against Baseball-Reference.** v2.1 is the first version of ours to match it on actual wins (−0.04, interval spanning 0: a tie). It stays far less calibrated (0.91 vs 0.98). The top tenth is over-predicted by 3.7 wins, slightly worse than v2. The slope by period is 1.01 / 0.96 / 0.91 / 0.91 (1998-2005 / 2006-14 / 2015-19 / 2021-25). The post-2015 drift is runs-to-wins, untouched here [read: agents/residual-team/RESULT.md §4].
- Correlation of team wins above average with actual wins: v2.1 0.932, v2 0.929, Baseball-Reference 0.927.

### 3. Play-level validations (same games, independent records)

| Seam | Check | v2 | v2.1 |
| --- | --- | --- | --- |
| Outfield mirror (new) | Charge per 1,000 PA on the field vs arm strength (Savant throw speed), 537 outfielder-seasons with 1,500+ outs, 2016-25 | none booked | r 0.34 (0.25, 0.43); 0.28 runs a season per mph; SD 2.8 runs |
| | Same piece vs outs above average (range, not arm) | | r 0.15 (0.06, 0.24) |
| Double-play mirror (new) | Odd vs even games, 1,035 infielder-seasons with 2,000+ outs | none booked | r 0.20; season reliability 0.33; SD 1.9 runs |
| | 2B and SS vs outs above average, 480 | | r 0.10 (0.01, 0.19) |
| Runners (step 2) | Runner credit vs own sprint speed, 2,501 hitter-seasons 300+ PA | r 0.432 (0.40, 0.46) | r 0.481 (0.45, 0.51); +0.049 (+0.040, +0.059) |
| | Batter's share of the advancement leftover vs own speed | r −0.23; SD 1.28 runs | r −0.37; SD 0.43 runs |
| | 2024-25 only, batter's share, fixed 0.15 vs per-play rule (563) | | −0.19 vs −0.71 (the speed part, see Threats) |
| Pitchers (all steps) | Starters' pitching credit vs contact allowed (Savant expected wOBA), 1,093 | r 0.873 | r 0.871 (−0.002; −0.004, −0.001) |
| | Mirror variant: the pitcher's 0.15 share vs his contact | | r 0.07 (0.01, 0.12): no signal, variant dropped |
| Catchers, wild pitches (step 5) | Credit per run of own blocking (Savant blocks above expected), 389 catcher-seasons 2018-25 | 0.60 | 0.17 |
| | Credit per run of pitch difficulty faced (ideal 0) | 0.51 | 0.17 |
| | RMS gap to own blocking (runs) | 1.38 | 1.76 (scorer's rule 1.79) |
| | Correlation with own blocking | 0.73 | 0.71 |
| Steals (step 4) | Catcher credit vs Savant catcher throwing runs, 365 catcher-seasons (30+ attempts) | r 0.778 | r 0.809 |
| | Pitcher credit vs Savant pitcher running-game runs, 4,472 pitcher-seasons | r 0.431 | r 0.381 |
| Statcast fielders (step 3) | Fielder credit vs outs above average, 420 regular fielder-seasons 2024-25 | r 0.608 (one-season park) | r 0.610 pooled (+0.002; −0.005, +0.009); none 0.591 |

**The steal grid**, read straight (catcher corr / pitcher corr): v2 (0.50, POCS split) 0.778 / 0.431; 0.50 with POCS to the pitcher 0.809 / 0.354; 0.40 with POCS split 0.762 / 0.441; v2.1 (0.40, POCS to the pitcher) 0.809 / 0.381; 0.35 0.809 / 0.391. The pickoff move and the share move pull the two roles in opposite directions. These checks cannot pick a split.

**What is by construction or not independent** (adv-warv2's point, applied to the new seams):
- **Arm strength is an independent physical record.** It is a throw's speed and knows nothing about runs. The outfield check is the cleanest new evidence. It is still a correlation: a strong arm also deters attempts, and that deterrence is in the credit, as it should be.
- **Outs above average shares outcomes with any fielding credit.** It is weak support for the double-play piece (0.10).
- **The blocking regression is partly mechanical.** Savant's blocks above expected contains the actual count, and any fixed share puts about equal weight on own blocking and on difficulty. So 0.17 / 0.17 is the share itself showing through. What step 5 does is shrink both, not separate them.
- **Savant's running-game numbers are models**, and their scale is not ours (slopes 0.3-0.5 per Savant run in every version).
- The starter-vs-contact check barely moves because the mirror pieces on a pitcher are small: his fielding as a fielder, plus the battery share.

**Step 2b numbers** (`results/perplay.json`). Balls in play with runners on and a measured ball: 51,216 (2024) and 51,699 (2025), 99.5% of them. Cross-fitted share of the leftover explained by the measured ball: 1.3% and 2.4%. adv-follow had 7.6% with a neighbour model that also used hit distance (partly leaky) and left out error plays. My six cell settings gave 2.1-2.4% on 2025, and error plays only lower it a little (2.5-3.1% without them). The fixed runner share that best copies the rule at batter-season level is 0.928 and 0.916. Batter part per batter-season: SD 0.43 runs.

**Step 3 numbers** (`results/park.json`). Park part removed per team-season: 12.7 (2024, one season) and 10.0 (2025) runs SD; pooled 13.0 and 13.1. Most hurt: Boston (2024), Colorado (2025); most helped: San Diego, Seattle. One-season park rates agree year to year at r 0.65 over parks. A third of a one-season rate is noise, which is why the pooled rate is kept even though it adds nothing against outs above average.

### 4. Who moved, v2 → v2.1

Player-seasons, stints summed (`results/moved_by_role.csv`, `moved_by_step.csv`). Our own values. v2 and v2.1 share runs-to-wins and replacement, so every move is credit.

| Role (n, 2015-25) | SD of change, wins | Mean | Over 0.5 | Over 1.0 | 2024-25 with Statcast rule + framing: SD |
| --- | --- | --- | --- | --- | --- |
| All with 300+ PA or 50+ IP (6,186) | 0.20 | +0.00 | 3.6% | 0.1% | 0.19 |
| Hitters 300+ PA (2,769) | 0.28 | +0.00 | 8.0% | 0.2% | 0.28 |
| Outfielders 2,500+ outs (601) | 0.36 | +0.05 | 17.6% | 0.5% | 0.33 |
| Shortstops and centre fielders (405) | 0.34 | +0.08 | 15.1% | 0.5% | 0.34 |
| Second basemen and shortstops (447) | 0.31 | +0.06 | 11.9% | 0.4% | 0.38 |
| Fast runners, 29+ ft/s (210) | 0.32 | +0.10 | 12.9% | 0.5% | 0.31 |
| Slow runners, under 26 ft/s (463) | 0.21 | −0.08 | 2.8% | 0 | 0.19 |
| Catchers (257) | 0.18 | −0.08 | 1.2% | 0 | 0.17 |
| Starters 100+ IP (1,226) | 0.09 | +0.03 | 0.1% | 0 | 0.09 |
| Relievers 40+ IP (1,781) | 0.06 | −0.02 | 0 | 0 | 0.06 |

v2 and v2.1 correlate 0.993 over regulars (0.9935 in Statcast seasons). The 2025 league total is unchanged (1000.19 wins).

By step, runs SD per regular (Retrosheet rule 2015-25 / Statcast seasons):

| Step | All | Hitters | Outfielders | SS + CF | Catchers | Starters |
| --- | --- | --- | --- | --- | --- | --- |
| 1 Mirror | 1.66 / 1.53 | 2.43 / 2.24 | 3.41 / 3.00 | 3.01 / 2.90 | 1.16 / 0.76 | 0.52 / 0.52 |
| 2a Runner share 0.85 | 0.91 / 0.86 | 1.36 / 1.29 | 1.36 / 1.36 | 1.29 / 1.32 | 1.08 / 1.00 | 0.23 / 0.03 |
| 2b Per-play rule (2024-25) | 0.20 / 0.44 | 0.30 / 0.66 | 0.34 / 0.74 | 0.40 / 0.86 | 0.27 / 0.59 | 0 |
| 3 Pooled park (Statcast only) | 0 / 0.43 | 0 / 0.48 | 0 / 0.57 | 0 / 0.79 | 0 / 0.04 | 0 / 0.55 |
| 4 Running game | 0.18 / 0.19 | 0.19 / 0.20 | 0 | 0 | 0.58 / 0.58 | 0.23 / 0.22 |
| 5 Wild pitches + passed balls | 0.49 / 0.40 | 0.52 / 0.42 | 0.03 / 0 | 0 | 1.49 / 1.16 | 0.57 / 0.40 |

Means worth noting: runner share 0.85 gives fast runners +1.0 runs and costs slow runners −0.9 and catchers −0.65. Step 5 costs catchers −0.26 and gives starters +0.20.

**2025 top and bottom ten**, v2 → v2.1, both with the Statcast rule and framing. Our own values; components in runs (`results/moved_2025_top_bottom10.csv`).

| Gainers | v2 | v2.1 | Change | Main reason |
| --- | --- | --- | --- | --- |
| Tyrone Taylor | −0.08 | 0.77 | +0.85 | fielding +6.6 (mirror) |
| Steven Kwan | 1.32 | 2.08 | +0.75 | fielding +6.9 (arm) |
| Zach Neto | 3.29 | 4.04 | +0.75 | fielding +5.9, running +2.2 |
| Cody Bellinger | 5.50 | 6.19 | +0.69 | fielding +6.7 |
| Pete Crow-Armstrong | 4.70 | 5.38 | +0.69 | fielding +6.1, running +1.0 |
| Daniel Schneemann | 0.83 | 1.45 | +0.62 | fielding +4.1, running +1.1 |
| Kyle Stowers | 3.30 | 3.92 | +0.61 | fielding +4.3, running +1.2 |
| Mike Yastrzemski | 0.95 | 1.56 | +0.61 | fielding +5.4 |
| Addison Barger | 1.25 | 1.81 | +0.56 | fielding +5.5 |
| Ceddanne Rafaela | 3.55 | 4.10 | +0.55 | fielding +5.2 |

| Losers | v2 | v2.1 | Change | Main reason |
| --- | --- | --- | --- | --- |
| Jordan Walker | −0.80 | −1.59 | −0.79 | fielding −7.0 |
| Jurickson Profar | 2.16 | 1.49 | −0.67 | fielding −5.3 |
| Cedric Mullins | 1.44 | 0.79 | −0.65 | fielding −5.7 |
| Riley Greene | 3.43 | 2.79 | −0.64 | fielding −4.5, batting −1.8 |
| Ketel Marte | 4.79 | 4.16 | −0.63 | fielding −3.0, running −1.7, batting −1.5 |
| Francisco Lindor | 5.86 | 5.26 | −0.61 | fielding −5.8 |
| Jazz Chisholm | 4.82 | 4.26 | −0.57 | fielding −6.5 |
| Kristian Campbell | 0.13 | −0.43 | −0.56 | fielding −5.3 |
| Vladimir Guerrero | 4.52 | 3.96 | −0.55 | running −2.4, batting −1.9 |
| Josh Naylor | 3.43 | 2.89 | −0.55 | running −2.8, fielding −2.3 |

The 2025 leaders under v2.1 with the Statcast rule and framing: Judge 10.18, Ohtani 9.27, Raleigh 8.43, Skenes 7.50, J. Rodríguez 7.27, Perdomo 7.14, Tatis 7.05, Skubal 6.84, Turang 6.70, C. Sánchez 6.52.

### 5. Known stories

| | v2 | v2.1 | What moved |
| --- | --- | --- | --- |
| Arrieta 2015, first half (18 starts) | 2.89 | 2.97 | pitching 14.6 → 15.2 runs: battery pieces +0.6 (running-game and wild-pitch shares +0.3, battery mirror +0.3) |
| Arrieta 2015, second half (15 starts) | 4.34 | 4.24 | mirror −0.7 runs as a fielder, battery −0.2 |
| Arrieta 2015, season | 7.23 | 7.21 | The second half is still far the better one. Credit follows each half as it happened; no rate is carried |
| Ramirez 2008, BOS (425 PA) | 2.56 | 2.66 | Mirror +3.5 runs as Fenway's left fielder (see Threats: park), running −1.4 |
| Ramirez 2008, LAN (229 PA) | 3.77 | 3.68 | Mirror −2.2 runs in left field |
| Sabathia 2008, CLE | 2.66 | 2.77 | pitching +0.8, mirror +0.4 |
| Sabathia 2008, MIL | 4.38 | 4.37 | |
| Crow-Armstrong 2025 (Statcast rule + framing) | 4.70 | 5.38 | Mirror +5.6 runs (advancement held), running 2.1 → 3.2, fielding 8.9 → 9.4 (pooled park) |
| Raleigh 2025 (Statcast rule + framing) | 8.71 | 8.43 | Running −2.5 → −4.8 (runner share), catcher 9.4 → 8.4 (wild pitches and passed balls mostly the pitchers') |

The shapes hold. Crow-Armstrong moves toward Statcast's own count of his fielding (+22 runs [read: agents/war-v2/RESULT.md]) but remains short of it.

### What was tried, and multiple comparisons

- Every share was fixed by the assignment before any result was seen: runner 0.85, catcher 0.40, pitcher 0.85 of wild pitches and passed balls, pooled park.
- The mirror rule was written once, from the assignment's text. Two refinements were added before grading: errors to the fielder charged, and battery plays to the battery. One variant (pitcher 0.15) was tried and dropped on its play-level check.
- Six cell settings were tried for the per-play ball model. They were chosen by cross-fitted fit on 2025 only, never against a team target.
- Three park modes. Five steal combinations and four wild-pitch rules were compared after the rule was chosen, as checks.
- Nothing was tuned on 2015-2025 team results. About 60 intervals are reported, uncorrected.

### Considered and rejected

- Half-season tests of any kind (owner's ruling).
- Splitting the outfield advancement with the pitcher by the batter's share (variant C1c): no play-level signal.
- Removing a park part from the mirror. It was sized (Threats) but not built, because the offence's side of the same advancement carries the same park effect and v2's single run factor already books the park once. A component park factor for advancement would need both sides [read: agents/war-v2/RESULT.md, which cites context-v2: component park factors did not help].
- Re-fitting φ = 0.465. That is out of scope here; it is still disputed by adv-follow.

## Threats

- **Who in the field gets the mirror is partly convention.** Half to the starter and half to the pivot is a rule, not a measurement. The infield rest goes to a team pot. The double-play piece is reliable at only 0.33 per season, and its link to outs above average is weak (0.10). Only the outfield piece has strong independent support (arm strength).
- **Park inside the mirror** (`results/checks.json`). Visiting defences' mirror per plate appearance varies by park beyond chance: about 2.1 runs SD per team-season in all, 1.4 for the outfield piece, 0.6 for double plays. This is small next to the 11.3-run mirror, but it is concentrated in a few players. Fenway's left fielder holds runners because the wall is close [memory], so Ramirez's +3.5 runs in Boston is partly the park. Not removed.
- **Target dependence.** The mirror helps the real-runs targets and hurts the event-count targets, for an arithmetic reason. Choosing N0 as primary is argued from first principles (it contains the thing booked), but that argument was made after war-v2's and adv-warv2's numbers were known.
- **Per-play rule.** The measured ball explains 1-2% of the leftover with my cells (7.6% for adv-follow with a different model). So step 2b mostly rides on its speed part, which is a stable negative slope of unknown cause. Its effect is 0.66 runs SD per hitter in 2024-25. Lineup order is ruled out, but ball detail the cells miss is not.
- **Steal and wild-pitch shares** are fixed. A fixed share cannot separate the catcher's skill from his pitchers'. Step 5 lowers the contamination by lowering the catcher's whole piece, own skill included.
- **Calibration is untouched:** slope 0.91 after 2015. The top tenth is still over-credited by about 3.7 wins.
- **Coding risk.** One implementation of the mirror, though it is checked three ways (play by play; team total vs the opponents' leftover; reproduction of adv-warv2's independent team numbers to three decimals). Retrosheet's `fseq` is missing on about a third of all rows. On double plays the starter fell back to `firstf` and was always found.
- **Shared inputs.** All rows come from war-v2's tables, which carry the prior study's baselines, park and schedule. An upstream bug would be shared.
- **Two Statcast seasons** for steps 2b and 3.

## Next

1. **A runner-destination split of the leftover** (adv-follow's Next): book each runner's own advance, the batter-runner's included, and its mirror to the fielder who made that throw. It would replace the equal shares among runners and the team pot.
2. **Model splits instead of fixed shares:** wild pitches and passed balls as actual minus expected per pitch, from pitch location and movement (2016+); steals from pop time, leads and the pitcher's time to the plate.
3. **Park for advancement on both sides,** from visiting teams, only if it can be shown to book the park once.
4. **Extend the Statcast rule and the per-play rule to 2021-2023** as those pitch files complete. This would give five seasons for the park rate and the speed part.
5. **Runs-to-wins after 2015** remains the largest team-level gap. Pre-register 2026 as its test.
