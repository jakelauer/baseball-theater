# WAR v2: the lab's findings applied, graded the owner's way

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

v2 is built as seven switchable steps on the prior study's player-game rows. Every step conserves: largest drift 6e-14 runs over 840 team-seasons.

- **Team accounting (full seasons, per stint, 2015-2025, 300 team-seasons).** Typical miss against neutral expected wins (N2x): v2 **2.02**, prior 2.21, Baseball-Reference published 3.52. Against neutral PythagenPat on real runs (N0): 2.85, 2.97, 3.39. Against actual wins: 4.90, 5.02, **4.85**. v2 beats the prior on all four; it does not beat Baseball-Reference on actual wins (+0.05, interval −0.31 to +0.42).
- **Calibration is still our loss.** Real wins on predicted: v2 0.91 (0.87-0.96), prior 0.89, Baseball-Reference 0.98. With no fitted scale v2 is calibrated before 2015 (0.99). The post-2015 fall in wins per run is left in.
- **Only three steps move team totals:** runs-to-wins, replacement per team-game, and a **double count found in the prior** (double plays booked twice, 5 runs SD per team). The four credit moves change no team total, by construction.
- **Credit moves are judged against physical records, same games.** Starters' credit tracks contact allowed better (0.83 → 0.87; Statcast rule 0.92). Double-play credit now follows the batter's speed (0.43; it was 0.00 on runners). Catchers' credit tracks blocking (0.32 → 0.60). Fielders get 0.73 runs per run of Statcast outs above average, up from 0.28.
- **Who moved:** 8% of regulars move over half a win without tracking data; 30% in Statcast seasons (catchers 49%, starters 43%).

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| a1 Structural runs-to-wins (half-inning baseline, no scale fitted to wins) | supported pre-2015; no help after | Alone it is worse than the prior's fitted 0.93 (N2x +0.21; +0.17, +0.24). It replaces a fitted constant with a counted one (0.953 implied) |
| a2 Replacement wins per team-game | supported at team level, with a player-level cost | N2x −0.37 (−0.44, −0.30); N0 −0.15; actual wins −0.15 (−0.23, −0.07). Cost: a deep starter loses replacement credit (Arrieta 2015: 3.07 → 2.70 wins) |
| b0 Double plays to the batter, once (new: the prior booked them twice) | supported | Removes 5.1 runs SD per team-season of double booking. N0 −0.07 (−0.12, −0.02), N2 −0.22, actual −0.07 (−0.13, −0.01). Batter-side credit follows his sprint speed r 0.43; runner-side 0.00 |
| b1 Runner share of advancement 0.45 | supported in direction; size 0.45-0.75 open | No team total changes. The batter's side of this leftover correlates −0.23 with his own speed, so it is ball quality, not running. Moves 1.9 runs SD per hitter |
| b2 Forced errors: runner gets only the speed-caused part | no separate rule adopted | The speed-caused part is about 0.4 runs a season [read: agents/play-validate-run/RESULT.md]; reaching on error stays with the batter-runner, the same person |
| c1 Pitcher/fielder split per play (fix of the team-average refund) | supported | Starters' credit vs Statcast contact allowed: 0.834 → 0.873 (+0.039; +0.031, +0.046), 1,093 starter-seasons. Beyond-contact results left on the pitcher: 0.72 → 0.49 runs per run |
| c2 Ball-type-specific shares | not adopted | The adversary showed the per-ball shares measure chance [read: agents/adv-bip/RESULT.md]; follow-value found by-type inconclusive. Shown as a variant: moves a starter 1.6 runs SD |
| c3 Statcast rule (2024-25): fielders get fielder play in full, pitcher the rest | supported | Pitchers vs contact 0.886 → 0.916 (+0.030; +0.014, +0.047), 234 starter-seasons. Fielders vs outs above average: r 0.49 → 0.61, slope 0.28 → 0.73, 420 fielder-seasons |
| d1 Steals 50/50 | unchanged; unsettled | Estimates of the catcher's share run 0.35 to 0.75 by criterion; battery-running finds success is half and half and the whole running game 60/40 to the pitcher [read: agents/adv-run/RESULT.md, agents/follow-value/RESULT.md, agents/battery-running/RESULT.md] |
| d2 Half of wild pitches to the catcher | supported in direction; size the best of seven fixed rules, checked after choosing | Catcher credit vs Savant blocking: 0.32 → 0.60 (+0.28; +0.22, +0.35), 389 catcher-seasons. Typical gap to his own blocking: 1.38 runs, against 1.79 for the scorer's rule and 1.78 for a 15% pooled share. But he also gets 0.51 runs per run of pitch difficulty |
| d3 Framing (2024-25), catcher gains what his pitchers give up | applied, conserving | Zero-sum per pitch. Regular catchers SD 6.5 runs (2025), 6.7 (2024). zone-model: repeats year to year r 0.63 and follows catchers who changed teams (r 0.65, n 12) [read: agents/zone-model/RESULT.md] |
| e Park and schedule as before; umpire not booked | kept | context-v2 found more detail does not help. Umpire exposure SD 0.1-0.4 runs a player-season |
| G1 v2 sums closer to team results than the prior | supported, all four targets | N2x −0.19 (−0.28, −0.11); N0 −0.12 (−0.20, −0.03); N2 −0.37; actual −0.12 (−0.21, −0.03) |
| G2 v2 sums closer than Baseball-Reference published | supported on expected wins; not on actual wins | N2x −1.51 (−1.81, −1.19); N0 −0.55 (−0.86, −0.24); actual +0.05 (−0.31, +0.42) |
| G3 v2 is calibrated against actual wins | refuted for 2015-2025 | Slope 0.91 (0.87, 0.96); top tenth over-predicted by 3.4 wins. Baseball-Reference 0.98, +1.1 |

## Details

### What was built

Scripts, run in this order from the worktree root (each under 2 minutes, one core, under 3 GB):

```
python3 -I poc/value-discovery/agents/war-v2/s1_extras.py      # per-play pieces from the prior's plays
python3 -I poc/value-discovery/agents/war-v2/s2_rows.py        # player-game rows; prior baselines unchanged
python3 -I poc/value-discovery/agents/war-v2/s3a_stages.py 2024 2025   # play-validate-bip's code, output redirected here
python3 -I poc/value-discovery/agents/war-v2/s3_statcast.py    # Statcast ball-in-play rule, framing rows
python3 poc/value-discovery/agents/war-v2/conserve.py          # asserts; fails loudly
python3 poc/value-discovery/agents/war-v2/grade.py
python3 poc/value-discovery/agents/war-v2/moved.py
python3 poc/value-discovery/agents/war-v2/validate.py
python3 poc/value-discovery/agents/war-v2/stories.py
```

`v2.py` is the library. A configuration is a dict of switches; `STEPS` is the ladder. `poc/war/` is imported, never edited. The one-page spec is `SPEC.md`.

**Check first:** v1 rebuilt from my rows equals the prior study's stored `war_seq` for all 40,470 stint lines (largest difference 3e-15 wins).

**Terms.** A play's *leftover* is its run value minus the usual value of that event in that base-out state. A *stint* is a player's games for one team in one season.

**The ladder.** Each step adds one change to the one before.

| Step | Change | Moves team totals? |
| --- | --- | --- |
| v1 | The prior's carried-forward version: sequencing-neutral, park and schedule on | |
| a1 | Wins = runs ÷ (runs per win + league runs per half inning × 0.93). The 0.93 is the count of half innings a team pitches beyond those it bats per home win. The prior's 0.93 scale fitted to real wins is dropped | yes (up to 1.0 win) |
| a2 | Every team-game hands out the same 0.2058 replacement wins, shared inside the game | yes (up to 2.4) |
| b0 | The double-play part of the leftover goes to the batter once | yes (up to 1.8) |
| b1 | Runners get 0.45 of the rest of the leftover; the batter 0.55 | no |
| c1 | A pitcher gives fielders 0.465 of the result on his own balls, not the team-average amount | no |
| d1 = **v2** | Half of each wild pitch is the catcher's | no |
| Statcast seasons | Fielders get fielder play per ball; framing | no |

**The double count (b0).** The prior's plays are classed "ground out", not "double play". So the leftover on a double-play grounder already holds the cost of the second out, and the prior gave it to the runner on base. It then charged the batter `dp_raa` (0.37 runs per double play above the usual) as well. That is the same run twice: 5.1 runs (SD) per team-season. v2 books it once, on the batter.

### 1. Conservation

`conserve.py` asserts, for all ten configurations and all 840 team-seasons (`results/conservation.json`):

| Identity | Largest drift |
| --- | --- |
| Team offence credit = team's events + park + schedule + its whole leftover | 6e-14 runs |
| Team pitchers + fielders + catchers = events allowed + park + schedule + steals, wild pitches, passed balls | 6e-14 runs |
| League offence, defence, position each sum to zero per season | under 1e-9 runs |
| League replacement wins = 1000 per 2,430 games; every team-game = 0.2058 | under 1e-9 wins |
| Batter's and runners' views of each leftover piece agree, per team-game | 9e-16 runs |
| Statcast rule: pitchers' give-up = fielders' credit | 4e-14 runs over two seasons |
| Framing: catcher's gain = his pitchers' give-up, per team-game | 6e-17 runs |
| Stint lines sum to a team total built with no player key | under 1e-9 wins |

One repair was needed. zone-model's game id pointed at the wrong half of a doubleheader for 8,087 taken pitches. Those were moved to the other game of the day, where catcher and pitcher both have rows; none was dropped.

### 2. Grading: full seasons, per stint, same games

Predicted wins per 162 = a .2942 team + the WAR earned in that team's games. Targets are target-principles' own (imported): **N2x** neutral BaseRuns+ through PythagenPat (its primary), **N0** neutral PythagenPat on real runs, **N2** neutral basic BaseRuns. Typical miss (RMSE) in wins. Nothing here is fitted. 2015-2025 without 2020, 300 team-seasons.

| System | N2x | N0 | N2 | Actual wins | Slope, real on predicted | Ten-bin error | Top-tenth gap |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Prior ours (v1) | 2.21 | 2.97 | 2.44 | 5.02 | 0.89 (0.85, 0.93) | 1.85 | +3.8 |
| a1 | 2.41 | 3.06 | 2.65 | 5.12 | 0.87 | 2.09 | +4.4 |
| a2 | 2.04 | 2.92 | 2.29 | 4.97 | 0.90 | 1.70 | +3.6 |
| b0, b1, c1, d1 = **v2** (identical team totals) | **2.02** | **2.85** | **2.08** | 4.90 | 0.91 (0.87, 0.96) | 1.43 | +3.4 |
| Baseball-Reference, published | 3.52 | 3.39 | 3.59 | **4.85** | **0.98** (0.93, 1.03) | 0.67 | +1.1 |
| FanGraphs, second-hand (2015-2023, 240) | 3.72 | 4.36 | 3.48 | 5.30 | 0.96 (0.92, 1.02) | 1.15 | +1.4 |
| v2 on those 240 | 1.98 | 2.82 | 2.03 | 4.99 | 0.91 | 1.48 | +3.3 |
| Target N2x itself | 0 | 2.87 | 1.56 | 4.95 | 0.98 | 1.05 | +2.1 |
| Target N0 itself | 2.87 | 0 | 3.16 | 4.41 | 0.94 | 1.11 | +2.5 |

Paired differences (negative = first is closer; 2,000 bootstrap draws over team-seasons):

| | N2x | N0 | Actual wins |
| --- | --- | --- | --- |
| v2 − v1 | −0.19 (−0.28, −0.11) | −0.12 (−0.20, −0.03) | −0.12 (−0.21, −0.03) |
| v2 − Baseball-Reference | −1.51 (−1.81, −1.19) | −0.55 (−0.86, −0.24) | +0.05 (−0.31, +0.42) |
| v2 − FanGraphs second-hand | −1.74 (−2.08, −1.39) | −1.54 (−1.92, −1.15) | −0.31 (−0.73, +0.12) |

1998-2014 (510 team-seasons, shown for completeness): v2 2.09 / 2.92 / 2.05 / 4.46, slope 0.99 (0.96, 1.03); v1 2.15 / 3.04 / 2.34 / 4.62, slope 0.96; Baseball-Reference 3.84 / 3.57 / 3.97 / 5.14, slope 0.94.

**What is by construction.**
- **Steps b1, c1, d1, the Statcast rule and framing change no team total** (largest change 3e-14 wins). This table cannot judge them. Section 4 does.
- **N2x and N2 share arithmetic with v2.** Both value events at average weights. v2's team totals correlate 0.990 with N2x, 0.976 with N0, 0.929 with actual wins. Most of the 1.5-win lead over Baseball-Reference on N2x is that shared arithmetic. On N0, which is built from real runs and shares arithmetic with Baseball-Reference's pitching instead, the lead is 0.55. On actual wins there is none.
- **The neutral targets and v2 use related park and schedule terms** (the targets use target-principles' own; v2 the prior's).
- **Real accounting differences**, not arithmetic: the double count removed (b0), replacement shares (a2), and the sites' leaks, measured by full-season [read: agents/full-season/RESULT.md].

**Calibration, stated plainly.** Slope of real wins on predicted, by period:

| | 1998-2005 | 2006-2014 | 2015-2019 | 2021-2025 |
| --- | --- | --- | --- | --- |
| v2 | 1.01 | 0.97 | 0.91 | 0.91 |
| v1 | 0.98 | 0.93 | 0.90 | 0.89 |
| Baseball-Reference published | 0.95 | 0.93 | 0.98 | 0.98 |
| Target N0 itself | 1.00 | 0.96 | 0.95 | 0.93 |

- With no fitted scale, v2 is calibrated through 2014.
- After 2015 real wins per run fell. PythagenPat on real runs (N0) shows the same drift, so it is not our credit; it is the runs-to-wins step. v2 does not follow it. Our totals still stretch the best teams by about 3.4 wins.
- a1 on its own is worse than the prior. The counted correction implies a shrink of 0.953; the prior's fitted scale was 0.930. The adversary's point stands: a1 is a scale of about 5% with a structural reason [read: agents/adv-wincurve/RESULT.md].
- Sensitivity: taking the half-inning correction per game instead gives 2.06 / 2.96 / 2.10 / 5.11, slope 0.90. No correction at all: 2.42 / 3.02 / 2.51 / 5.09, slope 0.87.

### 3. Who moved

Player-seasons, stints summed. "Credit only" holds calibration at v1, so it shows only runs moving between teammates. 2015-2025 without 2020, v1 → v2 without tracking data (`results/moved_summary.csv`):

| Role (n) | SD of change, wins | Mean | Over 0.5 wins | Over 1.0 | SD, credit only |
| --- | --- | --- | --- | --- | --- |
| All with 300+ PA or 50+ IP (6,186) | 0.28 | −0.02 | 7.7% | 0.5% | 0.26 |
| Hitters 300+ PA (2,769) | 0.25 | +0.02 | 4.6% | 0.1% | 0.24 |
| Starters 100+ IP (1,226) | 0.38 | −0.18 | 23% | 2.1% | 0.34 |
| Relievers 40+ IP (1,781) | 0.20 | +0.01 | 1.3% | 0 | 0.20 |
| Catchers (257) | 0.25 | +0.06 | 4.7% | 0 | 0.24 |
| Shortstops and centre fielders (405) | 0.25 | −0.03 | 4.4% | 0 | 0.24 |
| Fast runners, 29+ ft/s (210) | 0.23 | −0.08 | 2.9% | 0 | 0.22 |
| Slow runners, under 26 ft/s (463) | 0.24 | +0.10 | 6.3% | 0 | 0.23 |
| Sluggers, top tenth of home-run value (176) | 0.27 | +0.03 | 6.2% | 0 | 0.27 |

Calibration alone moves a player 0.08 wins (SD). Starters lose 0.10 on average: per-game replacement shares stop rewarding innings.

By seam, in runs (SD; mean in brackets where it is not near zero):

| Seam | Hitters | Starters | Catchers | Fast | Slow | Sluggers |
| --- | --- | --- | --- | --- | --- | --- |
| Double plays to the batter | 1.7 | 0.3 | 1.4 (−0.6) | 1.6 (+0.4) | 1.6 (−0.3) | 2.0 (−0.6) |
| Runner share 0.45 | 1.9 | 0.3 | 1.5 (+0.9) | 1.7 (−1.4) | 1.7 (+1.3) | 1.8 (+0.5) |
| Per-play pitcher/fielder split | 0.2 | 3.4 (−0.6) | 0.1 | | | |
| Wild pitches | 0.4 | 0.4 (−0.2) | 1.2 (+0.2) | | | |

Fast runners lose on the runner share because they had been holding their hitters' ball quality; slow runners had been charged for it. If the share is 0.75 instead of 0.45, these moves are 45% as large.

**Statcast seasons (2024-25), v1 → v2 with the Statcast rule and framing** (`results/moved_statcast_seasons_by_role.csv`):

| Role (n) | SD, wins | Over 0.5 | Over 1.0 |
| --- | --- | --- | --- |
| All (1,253) | 0.53 | 30% | 7% |
| Hitters (563) | 0.58 | 34% | 9% |
| Starters (234) | 0.60 | 43% | 12% |
| Relievers (372) | 0.36 | 16% | 0 |
| Catchers (53) | 0.84 | 49% | 23% |
| Shortstops and centre fielders (80) | 0.63 | 40% | 14% |
| Fast runners (54) | 0.68 | 39% | 15% |

**2025 top and bottom ten, v1 → v2 (Statcast rule and framing).** Our own values. Full components in `results/moved_2025_top_bottom10.csv`.

| Gainers | v1 | v2 | Change | Why |
| --- | --- | --- | --- | --- |
| Patrick Bailey | 0.69 | 3.28 | +2.59 | framing +22 runs |
| Nico Hoerner | 4.63 | 6.21 | +1.59 | fielding +15 runs |
| Alejandro Kirk | 2.24 | 3.82 | +1.59 | framing +12 runs, running +3 |
| Casey Mize | 1.52 | 3.01 | +1.49 | bad fielding behind him returned |
| Otto Lopez | 2.43 | 3.84 | +1.42 | fielding +12 |
| Julio Rodriguez | 5.78 | 7.15 | +1.37 | fielding +9 |
| Vladimir Guerrero | 3.15 | 4.52 | +1.36 | running +5, fielding +4, batting +4 |
| Cody Bellinger | 4.21 | 5.50 | +1.29 | fielding +11 |
| Dylan Cease | 2.29 | 3.56 | +1.27 | fielding behind him |
| Ceddanne Rafaela | 2.40 | 3.55 | +1.15 | fielding +13 |

| Losers | v1 | v2 | Change | Why |
| --- | --- | --- | --- | --- |
| Kevin Gausman | 5.79 | 3.95 | −1.84 | good fielding behind him returned |
| Jarren Duran | 3.66 | 2.13 | −1.52 | fielding −15 |
| Hunter Brown | 5.91 | 4.39 | −1.52 | good fielding behind him returned |
| Will Smith | 5.00 | 3.49 | −1.50 | framing −11 runs |
| Eugenio Suarez | 3.86 | 2.41 | −1.46 | fielding −13 |
| Sandy Alcantara | 2.49 | 1.04 | −1.45 | fielding behind him |
| Alek Thomas | 0.73 | −0.66 | −1.39 | fielding −10 |
| Mitchell Parker | 0.85 | −0.50 | −1.34 | fielding behind him |
| Brenton Doyle | −0.67 | −2.01 | −1.34 | fielding −11 (see Threats) |
| Nolan Jones | −0.20 | −1.52 | −1.31 | fielding −12 |

v1 and v2 correlate 0.987 over regulars. In Statcast seasons the Retrosheet-rule v2 and the Statcast v2 correlate 0.966.

### 4. Do the credit moves land where physical records say?

Same games; no rate is carried anywhere. Savant numbers are measurements or Savant's models, never a WAR. 95% intervals bootstrap player-seasons (`results/validate.json`, `results/stories.json`).

| Seam | Check | v1 | v2 |
| --- | --- | --- | --- |
| Pitcher vs fielders | Starter's pitching credit vs runs implied by the contact he allowed (Savant expected wOBA), 1,093 starter-seasons 2016-25 | r 0.834 | r 0.873 (+0.039; +0.031, +0.046) |
| | Beyond-contact results left on him, runs per run | 0.72 | 0.49 (0.39, 0.59) |
| | Same, 2024-25, 234 starter-seasons | r 0.839, 0.74 | per play r 0.886, 0.51; **Statcast rule r 0.916, 0.29** |
| Fielders | Ball-in-play credit vs Statcast outs above average, 420 regular fielder-seasons 2024-25 | r 0.49, 0.28 runs per run | Statcast rule r 0.61 (0.54, 0.67), 0.73 runs per run |
| Double plays | Double-play leftover vs the player's own sprint speed, 2,501 hitter-seasons | on him as runner: r 0.00 (−0.03, 0.04) | on him as batter: r 0.43 (0.40, 0.46) |
| Runners | Runner credit vs own sprint speed | r 0.46 | r 0.43 |
| | The batter's side of the advancement leftover vs his own sprint speed | | r −0.23 (−0.26, −0.19) |
| Catchers | Catcher's steal, passed-ball and wild-pitch credit vs Savant blocks above expected, 389 catcher-seasons | r 0.32 | r 0.60 (+0.28; +0.22, +0.35) |

Reading:
- **Per-play split.** The fix does what play-validate-bip said it would. The pitcher on the mound for the great catches no longer keeps them.
- **Statcast rule.** It takes a pitcher's credit to 0.92 with his contact. It triples what a fielder gets per run of measured fielding. Still short of one for one, because the model sees the ball only.
- **Double plays.** Clean.
- **Runner share.** The runner's own credit loses a little speed signal (0.46 → 0.43), because steals and other running now weigh more beside a smaller advancement piece. The gain is on the batter's side: that piece is about how the ball was hit.
- **Wild pitches.** Catchers' credit moves toward their blocking. The same piece also carries pitch difficulty (r 0.33), which is the pitcher's. A fixed share cannot separate them. Of seven fixed rules compared afterwards, v2's leaves the smallest gap between a catcher's credit and his own blocking (1.38 runs a season; scorer's rule 1.79; 15% of both pooled, battery-running's per-pitch share, 1.78; half of both pooled 1.43).

Not validated here: the steals split, framing against an outside record (no Savant framing board on disk), the 0.465.

### 5. Known stories under v2

**Jake Arrieta 2015** (first half through 12 July [memory]). Credit by half, as it happened. 2015 has no pitch file, so this is the Retrosheet rule.

| | Starts | v1 WAR | v2 WAR | v2 per 180 IP | v2 pitching runs | Given to fielders (v1 → v2) |
| --- | --- | --- | --- | --- | --- | --- |
| First half | 18 | 3.34 | 2.89 | 4.3 | 14.6 | −1.1 → −3.6 |
| Second half | 15 | 5.19 | 4.34 | 7.3 | 27.5 | −0.9 → −7.8 |
| Season | 33 | 8.53 | 7.23 | | 42.1 | −1.9 → −11.4 |

- The second half is still far the better one. v2 shows the season as it was.
- v2 is 1.3 wins lower. His results on balls in play were far better than their type; v2 gives fielders 0.465 of that on his own balls (11 runs), where v1 gave back the Cubs' team-average 2. Another 0.37 wins is the replacement change.
- A first-half rate carried to the second half would say 2.55 wins against 4.34 earned. v2 never does that.

**2008, per stint** (each line from that team's games only):

| | v1 WAR | v2 WAR | v2 rate |
| --- | --- | --- | --- |
| Manny Ramirez, BOS (425 PA) | 2.12 | 2.56 | 3.6 per 600 PA |
| Manny Ramirez, LAN (229 PA) | 4.04 | 3.77 | 9.9 per 600 PA |
| CC Sabathia, CLE (367 outs) | 2.85 | 2.66 | 4.4 per 200 IP |
| CC Sabathia, MIL (392 outs) | 4.72 | 4.38 | 6.7 per 200 IP |

Ramirez gains in Boston: as a runner he carries 3.1 fewer runs of negative advancement leftover, and as a batter he gets +1.5 from his 0.55 share. In Los Angeles he loses 3.5 batting runs: 1.8 from double plays now booked on him and 1.7 from his share of a negative advancement leftover.

**2025:**

| | v1 | v2, Retrosheet rule | + Statcast rule | + framing |
| --- | --- | --- | --- | --- |
| Pete Crow-Armstrong | 4.12 | 3.80 | 4.70 | 4.70 |
| Cal Raleigh | 7.89 | 7.89 | 7.87 | 8.71 |

- **Crow-Armstrong:** running credit falls from +3.9 to +2.1 runs (runner share). Fielding goes from −0.1 to +8.9 runs under the Statcast rule. Statcast's own count has him at +22, so v2 still under-credits him.
- **Raleigh:** batting 55.8 → 51.7 and running −5.8 → −2.5 cancel. Catcher credit goes from +1.3 to +9.4 runs with framing (+8.4).

### What was tried

One ladder of seven steps. Three extra configurations (Statcast rule; with framing; by-type shares). Three team-level sensitivity rows. One runner share (0.45) with one sensitivity (0.75). One wild-pitch share (0.5); seven fixed wild-pitch rules were compared against Savant blocking afterwards, which is a check of the choice, not a blind test. No setting was tuned against 2015-2025. The double count (b0) was found while building, not planned.

What is fitted, and where: 0.465 and the two schedule coefficients, by the prior study on 1998-2014. The 0.93 half-innings count comes from each season's own games and is not fitted to wins. The 0.45 comes from 2016-2025 physical data [read: agents/play-validate-run/RESULT.md] and changes no team total. Statcast tables are cross-fitted inside each season.

### Considered and rejected

- A level fitted to the neutral target or to recent seasons to fix calibration (post hoc and target-dependent [read: agents/adv-wincurve/RESULT.md]).
- Half-season tests of any kind (owner's ruling).
- Component or directional park factors, pitcher-level schedule terms [read: agents/context-v2/RESULT.md].
- By-type shares for the per-play split (c2 above).
- A catcher share of strikeouts and walks from Retrosheet (size not credible [read: agents/follow-value/RESULT.md]).

## Threats

- **Team grade.** v2 is closest on targets that share its arithmetic. Its lead over Baseball-Reference shrinks from 1.5 wins to 0.55 on the real-runs target and to nothing on actual wins. Target N2x was chosen after results were seen [read: agents/adv-fullseason/RESULT.md].
- **Calibration is not fixed.** 0.91 after 2015. Shipping v2 as is would overstate the best teams' players and understate the worst.
- **Per-game replacement shares** make a pitcher's replacement credit depend on how deep he pitches and on his bullpen. It improves team accounting and is hard to defend player by player. A flat per-out rule with fixed team totals was not built.
- **The validation checks share data with the rules.** The Statcast rule is built from exit velocity and launch angle and then checked against Savant's expected wOBA, which uses the same inputs; that row is close to a definition. The independent ones are outs above average (knows fielder positions), sprint speed, and blocking (itself a Savant model).
- **Fielder play is "from the ball alone".** No starting positions; one flat park rate per park from one season. Brenton Doyle gets −15 runs where Statcast counts +5; the largest gap among regulars is 21 runs, SD 5.9. About half of a regular fielder's credit is chance [read: agents/adv-bip/RESULT.md].
- **Shares that are assumed:** runner 0.45 (range to 0.75), steals 0.5 (0.35 to 0.75), wild pitches 0.5. Each moves 1 to 2 runs per player-season.
- **Framing** rests on zone-model alone. Its values changed during my work (a refit took 2025 regulars from SD 5.1 to 6.5 runs); the final ones are used. How much of a catcher's number is really his pitchers is weakly pinned down (1-19%) [read: agents/zone-model/RESULT.md]. No outside framing record was checked.
- **Statcast evidence is two seasons.** 2024 was added late and replicates 2025.
- **Coding risk.** One implementation. The v1 rebuild matches the prior exactly, and every seam is asserted, but the Statcast and framing joins have no second implementation. The doubleheader repair assumes a catcher and pitcher appear together in only one game of the day.
- **Double plays.** Only ground-ball double plays are flagged. Line-drive double plays stay in the runner's leftover.
- **Multiple comparisons.** About 40 intervals reported, uncorrected.

## Next

1. **Runs-to-wins after 2015.** Find a structural reason for the drift or state it as a known limit. Pre-register 2026 as the test season.
2. **A replacement rule that fixes team totals without tying a starter's credit to his depth.**
3. **Fielder starting positions** (Savant catch probability) in the Statcast rule, and a multi-year park rate.
4. **Model splits instead of fixed shares:** wild pitches as actual minus expected per pitch; steals from pop time and leads; runner share from Statcast runner tracking.
5. **Extend the Statcast rule to 2021-2023** as those files complete, and rerun section 4.
6. **Port to `packages/domain`:** `SPEC.md` is the contract; `conserve.py`'s identities become the unit tests.
