# Pitchers faced per series and winning: is seeing more pitches worth runs after all?

## Summary (max 250 words; the lead reads this first)

**Part 3, the cross-game test: no. Draining the other bullpen early in a series does not help you win the later games.**

- Per 10 extra opposing bullpen pitches yesterday, same series: win probability **−0.07 points (−0.24, +0.10)**; runs **−0.006 (−0.014, +0.003)**. 131,158 team-games, 1998-2025.
- Per extra reliever the opponent used yesterday: win **−0.2 points (−0.6, +0.1)**; runs +0.002 (−0.016, +0.018).
- Per extra pitch seen (0.75 bullpen pitches), over the rest of the series: **−0.0003 runs (−0.0009, +0.0003)**, −0.01 points of win probability (−0.02, 0.00).
- **Next opponent:** null. Per 10 bullpen pitches in the previous three days: win +0.01 points (−0.12, +0.13). Most-drained fifth against least-drained (237 against 95 pitches): win −1.0 points (−3.3, +1.6).
- Detectable at 80% power: 0.2 points per 10 pitches, which is 0.1 wins a season for a lineup seeing 0.1 more pitches per plate appearance, or 0.3 runs for the most patient hitter.
- Why: the manager leaves the next starter in 0.12 batters longer per 10 bullpen pitches. Runs off the starter rise 0.009; runs off the bullpen fall 0.012.
- One lead: runs in innings 7+ rise 0.011 per earlier relief appearance (0.003, 0.020); total runs and wins do not.
- **Raw answer:** pitchers faced per game against series win%: r = +0.05 (appearances), +0.14 (distinct). Season level +0.20. It is reverse causation: holding the game's own runs fixed, r = −0.19.
- Hitter credit: nothing to move. Patient lineups score more through walks and better hitting, already credited.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| P3a: draining the opponent's bullpen in games 1..k−1 raises win probability in game k | **refuted** (bounded near zero, sign negative) | per 10 bullpen pitches yesterday −0.0007 (−0.0024, +0.0010); all earlier games of the series −0.0014 (−0.0027, 0.0000); fit −0.0008, test −0.0023, 2023-25 −0.0021 |
| P3b: ...and raises runs in game k | **refuted** (bounded) | −0.006 runs per 10 pitches yesterday (−0.014, +0.003); cumulative −0.004 (−0.013, +0.003) |
| P3c: per extra reliever used / per distinct reliever used earlier in the series | **refuted** | win −0.0021 (−0.0056, +0.0010) per appearance yesterday; −0.0028 (−0.0054, +0.0005) per distinct reliever; runs +0.002 and +0.004, both intervals span zero |
| P3d: effect concentrates in game 3+ | **refuted** | games 3+ only: win −0.0009 per 10 pitches (−0.0024, +0.0008); runs −0.001 (−0.009, +0.009) |
| P3e: effect shows in late innings (7+) | **inconclusive lead** | +0.011 runs in innings 7+ per relief appearance (0.003, 0.020); +0.024 per reliever who pitched both of the last two days (0.007, 0.039); similar in fit and test; total runs and wins do not move |
| P3f: leverage arms unavailable (drain after a close game) | **refuted** | after a close game: win +0.0003 per 10 pitches (−0.0022, +0.0026); after a game decided by 3+: −0.0015 (−0.0037, +0.0004) |
| P3g: next opponent of a drained bullpen wins more | **refuted** | game 1 of a series, per 10 pitches of 3-day load: win +0.0001 (−0.0012, +0.0013); runs −0.003 (−0.012, +0.005); top against bottom fifth: win −0.010 (−0.033, +0.016) |
| P3h: manager rides the starter after a drained pen | **supported** | +0.117 batters (0.104, 0.130) and +0.42 pitches per 10 bullpen pitches yesterday; bullpen −0.50 pitches, −0.035 relievers |
| P3i: ...and that costs runs | **refuted (a wash)** | runs off the starter +0.009 (0.003, 0.015); off the bullpen −0.012 (−0.018, −0.005); net −0.003 (−0.011, +0.007) |
| P3j: extra innings yesterday (both pens +60 pitches) raise scoring today | **inconclusive, small** | +0.07 total runs (−0.10, +0.26): +0.0011 runs per bullpen pitch (−0.0017, +0.0043) |
| P1: pitchers faced per series correlates with winning | **supported as a raw fact** | series r +0.05 (appearances per game), +0.14 (distinct per game), +0.16 (pitches per game); season r +0.20 |
| P2: that correlation is caused by seeing pitchers | **refuted** | holding own runs fixed the slope goes from +0.022 to −0.079 win per pitcher faced; pitches per PA: −0.009 win per 0.1 |
| P2c: a lineup's patience measured elsewhere predicts winning | **supported as prediction, not as a pitch-count effect** | prior-season patience, within team: +3.0 pitches seen, +2.3 bullpen pitches, +0.06 runs per game per 0.1 P/PA (0.01, 0.11); fit +0.09, test +0.00 (−0.09, +0.08) |
| Reconciliation with S3 / X2 / X3 / E12 | **same number** | lab +0.0008 runs per bullpen pitch (−0.0005, +0.0019); here −0.0005 in-series (−0.0012, +0.0004), +0.0011 from extra innings (−0.0017, +0.0043) |
| Fan stat "bullpen arms forced per series" | **survives as a descriptive count only** | team odd/even reliability 0.42; its link with winning (r 0.20) falls to 0.04 once the team's own runs are removed |

## Details

### Data, definitions, split

- Retrosheet play-by-play 1998-2025, regular season: 132,972 team-games. Events and pitch counts are adv-drain's independent rebuild (`agents/adv-drain/scratch/ev.parquet`), reused read-only. `[read: agents/adv-drain/build.py]`
- **Series** = consecutive games in a team's schedule against the same club at the same park (doubleheaders in order; a gap over 4 days starts a new one). 43,184 team-series: 30,866 of three games, 7,872 of four, 3,872 of two.
- **Bullpen pitches** = pitches by anyone but the starter. **Relief appearance** = one reliever in one game (18.2 pitches on average). **Position player pitching** = a player with more career games at a fielding position or DH than on the mound, under 40 games pitched.
- **Fit 1998-2014, test 2015-2025 without 2020, and 2023-2025 alone.** Every model was written once and run on all eras together. Nothing was tuned on the test era. 2020 is shown for part 1 only.
- Intervals are 95% bootstraps: over series (part 1), team-seasons (the ladder), home-team-seasons (part 3, so both rows of a game stay together).
- **Variants tried:** part 1: 12 measures × 5 eras. Ladder: 15 steps × 4 eras. Part 3: 16 models, about 300 term-outcome pairs per era. A quarter of the all-era intervals exclude zero, mostly the mechanical ones (starter length). Of 71 win terms, 12 exclude zero: 10 negative, and the 2 positive ones are the lineup-patience trait. Treat any single interval that just misses zero as weak.

### Part 1. The raw answer (`raw.py`, `results/raw_series_corr.csv`)

Per team per series; correlation with the team's win% in that series, and the slope in win% per unit.

| measure | all seasons r | slope | fit r | test r | 2023-25 r |
| --- | --- | --- | --- | --- | --- |
| distinct opposing pitchers per game | +0.140 (0.130, 0.151) | +0.073 per pitcher | +0.162 | +0.132 | +0.111 |
| opposing pitcher appearances per game | +0.048 (0.039, 0.057) | +0.018 per pitcher | +0.066 | +0.025 | −0.013 (−0.045, +0.012) |
| pitches seen per game | +0.160 (0.151, 0.169) | +0.033 per 10 pitches | +0.155 | +0.170 | +0.178 |
| pitches seen per plate appearance | −0.031 (−0.040, −0.022) | −0.004 per 0.1 | −0.034 | −0.030 | −0.025 |
| distinct pitchers in the series, total | +0.123 | +0.019 per pitcher | +0.138 | +0.118 | +0.110 |

- 2020 (588 series, flagged): appearances per game −0.01, distinct per game +0.10.
- Three-game series: swept teams faced 9.05 distinct pitchers and saw 426 pitches. Sweeping teams faced 9.85 and saw 449.
- Distinct pitchers correlate three times better than appearances. A winning team sees new mop-up arms each night; a losing team sees the same closer twice. That is already the trap.

Season level (810 team-seasons, league-season mean removed):

| measure | all r | slope in win% | fit | test | 2023-25 (n = 90) |
| --- | --- | --- | --- | --- | --- |
| opposing pitchers faced per game | +0.203 (0.134, 0.268) | +0.090 per pitcher | +0.159 | +0.291 | +0.395 |
| pitches seen per game | +0.419 | +0.074 per 10 | +0.351 | +0.549 | +0.634 |
| pitches per PA | +0.197 | +0.020 per 0.1 | +0.146 | +0.294 | +0.344 |
| own pitchers used per game | −0.152 | −0.053 | −0.204 | −0.059 | +0.076 |

So yes: clubs that face more pitchers and see more pitches win more. The season link has strengthened since 2015.

### Part 2. The trap (`results/raw.log`, `results/ladder.csv`)

**Pitchers faced follow the score.**

| final margin | lost by 8+ | lost by 1 | won by 1 | won by 2 | won by 5-7 | won by 8+ |
| --- | --- | --- | --- | --- | --- | --- |
| pitchers faced | 3.17 | 4.32 | 4.10 | 3.89 | 4.07 | 4.39 |
| position players faced | 0.007 | 0.001 | 0.001 | 0.000 | 0.010 | 0.125 |

| own runs | 0 | 2 | 4 | 6 | 9-10 | 11+ |
| --- | --- | --- | --- | --- | --- | --- |
| pitchers faced | 2.87 | 3.62 | 4.00 | 4.28 | 4.57 | 4.77 |
| win% | 0 | .229 | .505 | .719 | .907 | .969 |

- Runs in innings 1-3: none → 3.73 pitchers faced, starter faces 25.1 batters, win .343. Five or more → 4.57 pitchers, starter faces 18.1, win .907. The knockout comes first; the extra pitchers follow.
- Position players pitched in 0.15% of team-games in 1998-2014, 1.63% in 2015-2025, 2.26% in 2023-2025. The team facing one wins 93% of the time, by 8.8 runs on average.
- Extra innings: 8.5% of team-games; 5.49 pitchers faced against 3.82.
- Game-level r(pitchers faced, win) = +0.058. r(pitchers faced, own runs) = +0.330. **Holding own runs fixed, r = −0.188.** All of the positive correlation, and more, is same-game scoring.

**The ladder** (change in win probability per extra pitcher faced, team-game level):

| step | all | fit | test | 2023-25 |
| --- | --- | --- | --- | --- |
| 0 raw | +0.022 (0.020, 0.025) | +0.031 | +0.009 | −0.012 |
| 1 position players removed | +0.021 | +0.030 | +0.004 | −0.018 |
| 2 nine-inning games only | +0.025 | +0.037 | +0.003 | −0.026 |
| 3 same-game runs scored held fixed | −0.079 (−0.081, −0.077) | −0.081 | −0.076 | −0.089 |
| 3b runs scored and allowed held fixed | −0.032 | −0.035 | −0.029 | −0.036 |
| 4a runs through the starter's exit and when he left held fixed | −0.043 (−0.045, −0.041) | −0.039 | −0.049 | −0.072 |
| 4b pitches per PA instead, per 0.1 | −0.009 (−0.010, −0.008) | −0.009 | −0.009 | −0.008 |
| 4b′ same, runs through starter's exit held | −0.005 | −0.006 | −0.004 | −0.004 |
| 4c lineup patience from other games, per 0.1, no controls | +0.021 (0.015, 0.028) | +0.016 | +0.032 | +0.035 |
| 4c′ + lineup quality, both starters, opposing lineup, home | +0.008 (0.003, 0.013) | +0.007 | +0.013 | +0.017 |
| 4c‴ prior-season patience, within team-season (`trait.py`) | +0.010 (0.002, 0.018) | +0.013 | +0.006 (−0.008, +0.021) | +0.012 (−0.010, +0.032) |

- In 2023-2025 even the raw game-level slope is negative. Bullpens now pitch about as much in wins as in losses, and position players soak up blowouts.
- Steps 3 to 4b: once scoring is held, facing more pitchers goes with **losing**. A team behind late sees a parade of matchup relievers.
- Step 4b: long plate appearances go with losing in the same game, because strikeouts are long and first-pitch hits are short. This is not evidence that patience hurts.
- Step 4c is the only clean predictor. A lineup whose nine starters saw 0.1 more pitches per PA **last season** sees +3.0 pitches today (2.6, 3.4), makes the bullpen throw +2.3 (1.8, 2.7), faces +0.07 more pitchers (0.05, 0.10), and scores **+0.06 runs (0.01, 0.11)**: fit +0.09 (0.02, 0.16), test +0.00 (−0.09, +0.08), 2023-25 +0.02 (−0.13, +0.20). Holding last season's walk rate too: +0.06 (−0.01, +0.13).
- Three extra pitches cannot produce 0.06 runs through fatigue: at the lab's largest per-pitch value that is 0.003 runs. The rest is that patient hitters are better hitters than last year's results alone say. Those runs come from their own walks and hits, and are already credited to them.
- **A measurement warning.** Patience measured in the same season, leaving the game out, gives +0.18 runs (0.13, 0.23) within team-season: three times the prior-season figure. Leaving one game out inside a fixed-effect model leaks the game's own result into the predictor. I report the prior-season version. This is the same artifact adv-drain overturned. `[read: agents/adv-drain/RESULT.md]`

### Part 3. The cross-game test (`cross.py`, `results/cross.csv`, `results/cross.log`)

**Design.** One row per team per game: team T batting against opponent O.
- Regressors: O's bullpen pitches (or relief appearances) 1, 2 and 3 days before, split into **in-series** (thrown against T earlier in this series, so T's hitters caused them) and **out-of-series** (thrown against another club: T did not cause them). The same six terms for T's own bullpen. A doubleheader's first game counts as "yesterday".
- Outcomes: T wins; T's runs; runs in innings 7+; runs off O's starter and off O's bullpen; O's starter's batters and pitches.
- Controls: home; game number in the series; for each earlier game, T's margin, total runs, extra innings and whether a game was played; O's wins so far in the series; both starters' run rates in their other starts; both lineups' quality and patience in other games; a park run index with the series left out.
- **Team-season and opponent-season fixed effects**, so the comparison is inside one matchup of two clubs' seasons. A second version drops the fixed effects and uses each club's season runs for and against with the series left out; it agrees.
- 66.6% of games have an in-series game the day before; 34.9% two days before; 6% three.

**Assumption, stated as the owner requires.** This test applies what happened in earlier games to a later game. It assumes that, after the controls, a club whose bullpen threw more yesterday is otherwise the same club today. It does not assume any player performs the same in both games, and it uses what each bullpen **actually threw**, not a carried-over rate.

**Headline numbers** (opponent's bullpen; all seasons without 2020; per 10 pitches unless stated):

| regressor | win probability | runs | runs, innings 7+ |
| --- | --- | --- | --- |
| in-series, yesterday | −0.0007 (−0.0024, +0.0010) | −0.006 (−0.014, +0.003) | +0.004 (−0.002, +0.008) |
| in-series, two days ago | −0.0024 (−0.0046, 0.0000) | −0.002 (−0.016, +0.011) | |
| in-series, three days ago | −0.0018 (−0.0077, +0.0032) | +0.000 (−0.026, +0.033) | |
| in-series, weighted by how often each lag occurs | −0.0014 (−0.0027, 0.0000) | −0.005 (−0.012, +0.004) | +0.003 (−0.001, +0.007) |
| out-of-series, yesterday | +0.0001 (−0.0026, +0.0025) | +0.000 (−0.016, +0.017) | |
| out-of-series, weighted | +0.0010 (−0.0004, +0.0027) | −0.002 (−0.011, +0.008) | +0.006 (0.001, 0.011) |
| all earlier games of the series (games 2+) | −0.0014 (−0.0027, 0.0000) | −0.004 (−0.013, +0.003) | +0.003 (−0.002, +0.006) |
| same, games 3+ only | −0.0009 (−0.0024, +0.0008) | −0.001 (−0.009, +0.009) | +0.004 (−0.001, +0.009) |
| per relief appearance yesterday, in-series | −0.0021 (−0.0056, +0.0010) | +0.002 (−0.016, +0.018) | +0.012 (0.000, 0.022) |
| per relief appearance, earlier games of the series | −0.0026 (−0.0053, −0.0001) | +0.002 (−0.012, +0.017) | +0.011 (0.004, 0.019) |
| per distinct reliever used earlier in the series | −0.0028 (−0.0054, +0.0005) | +0.004 (−0.012, +0.023) | +0.013 (0.003, 0.022) |
| per reliever who pitched yesterday | −0.0017 (−0.0053, +0.0016) | +0.004 (−0.015, +0.024) | +0.008 (−0.003, +0.019) |
| per reliever who pitched both of the last two days | −0.0023 (−0.0072, +0.0020) | +0.002 (−0.025, +0.032) | +0.024 (0.007, 0.039) |

By era, in-series weighted, win: fit −0.0007 (−0.0023, +0.0010); test −0.0026 (−0.0047, −0.0003); 2023-25 −0.0024 (−0.0062, +0.0016). Runs: fit +0.002, test −0.010, 2023-25 −0.005; every interval spans zero.

**Reading.**
- No positive effect on winning anywhere. The point estimates are negative, and in the test era the interval excludes zero on the wrong side.
- The negative sign has a plain cause. Bullpen pitches pile up in games decided early, and those are thrown by the long man and the last arms on the staff. The trusted relievers rest. Split by yesterday's game: after a close game (2 runs or fewer) +0.0003 (−0.0022, +0.0026); after a game decided by 3+ −0.0015 (−0.0037, +0.0004). Neither is positive.
- The in-series and out-of-series loads give the same answer (zero), so there is no sign that the team-caused drain differs from the placebo-like one.
- Without the earlier-margin controls the in-series win coefficient is −0.0015 (−0.0025, −0.0005). The controls matter little.

**The starter side** (per 10 opposing bullpen pitches yesterday, in- and out-of-series averaged):

| outcome | all | fit | test | 2023-25 |
| --- | --- | --- | --- | --- |
| O's starter, batters faced | +0.117 (0.104, 0.130) | +0.118 | +0.116 | +0.108 |
| O's starter, pitches | +0.42 (0.37, 0.47) | +0.39 | +0.47 | +0.46 |
| O's bullpen pitches today | −0.50 (−0.58, −0.41) | −0.51 | −0.48 | −0.38 |
| O's relievers used today | −0.035 | −0.037 | −0.032 | −0.043 |
| T's runs off the starter | +0.009 (0.003, 0.015) | +0.011 | +0.007 | +0.007 |
| T's runs off the bullpen | −0.012 (−0.018, −0.005) | −0.013 | −0.009 | +0.010 |

The manager's offset is real and steady across 28 seasons, pitch clock included. The extra batters cost about what an average batter costs (0.009 runs for 0.117 batters), and the bullpen gives the same back by facing fewer. Net −0.003 runs (−0.011, +0.007).

**Next opponent** (game 1 of a series; O's load over the previous three days was thrown against someone else):
- Per 10 pitches: win +0.0001 (−0.0012, +0.0013); fit +0.0011, test −0.0015, 2023-25 −0.0019. Runs −0.003 (−0.012, +0.005). Runs in 7+ +0.002 (−0.003, +0.007).
- Most-drained fifth (237 pitches) against least-drained (95), opponents who played all three days, n = 25,211: win −0.010 (−0.033, +0.016); runs −0.04 (−0.19, +0.12); runs in 7+ +0.03 (−0.05, +0.11).
- The raw gap is +2.2 points of win% for the team facing the drained pen. It vanishes inside the fixed effects: bad pitching staffs are drained all the time.

**Extra innings as a shock to both bullpens.** After an extra-inning game, against a one-run nine-inning game, in the same series (12,103 games, 2,609 after extras): both bullpens threw 60 more pitches; total runs next day +0.07 (−0.10, +0.26). That is +0.0011 runs per bullpen pitch (−0.0017, +0.0043).

**Power.** Smallest effect this design detects 80% of the time:

| quantity | detectable |
| --- | --- |
| win probability per 10 bullpen pitches yesterday | 0.23 points |
| win probability per 10, all in-series lags weighted | 0.19 points |
| runs per 10 bullpen pitches yesterday | 0.013 |
| win probability per relief appearance | 0.49 points |
| next opponent, win per 10 pitches of 3-day load | 0.19 points |
| next opponent, top against bottom fifth | 3.3 points; 0.22 runs |
| a lineup +0.1 pitches per PA, per season | 0.10 wins; 0.6 runs |
| the most patient hitter, per season | 0.3 runs |

"Zero" here means "under those sizes", not exactly zero.

### Part 4. Reconciliation and conversions

**The lab's result.** pitch-drain and adv-drain regressed a team's runs allowed on its own bullpen pitches over the previous three days, with team-season fixed effects, against any opponent: +0.0008 runs per bullpen pitch (−0.0005, +0.0019), and 0.2 to 0.3 runs a season for the most pitch-draining hitter. `[read: agents/pitch-drain/RESULT.md, agents/adv-drain/RESULT.md]`

**What this assignment adds.** The same question asked the owner's way: inside a series, from the hitting team's side, with wins as well as runs, and with opponent fixed effects.
- In-series: −0.0005 runs per bullpen pitch (−0.0012, +0.0004).
- Out-of-series: −0.0002 (−0.0011, +0.0008).
- Extra-inning shock: +0.0011 (−0.0017, +0.0043).
- All overlap the lab's interval. **It is the same number seen another way.** The places the lab's test might have missed came back empty: game 3 of a series, wins against runs, leverage arms after close games, the next opponent. Only the late innings show anything, and total runs do not follow.

**Conversions.**
- *A lineup that sees 0.1 more pitches per PA* (1.3 standard deviations among team-seasons) makes the opposing bullpen throw 2.3 to 3.4 more pitches a game. Value in its own later series games, at 3.4: **−0.08 wins a season (−0.15, 0.00); −0.25 runs (−0.64, +0.22).** What it hands the bullpen's next opponents: −0.12 runs (−0.62, +0.42).
- *The most patient hitter* (+350 pitches, about 250 on the bullpen): **−0.1 runs a season for his own team (−0.3, +0.1).** The lab's any-opponent figure is +0.2 (−0.1, +0.5). Either way under half a run.
- *Within the same game* the same 350 pitches are worth −0.1 runs (−0.7, +0.5) by the lab's per-pitch estimate. `[read: agents/pitch-drain/RESULT.md]`

**Crediting, if it were real.** Each bullpen pitch a hitter causes would earn him a share of the runs his team scores off that tired bullpen later in the series, taken out of the teammates who drove those runs in and added back to the opposing relievers who were pitching tired. The measured size of that transfer is zero, so there is nothing to move. The late-inning lead, if it firmed up, would be credited the same way.

**Is the owner's surprise justified?** Half.
- Seeing more pitches does go with winning. Team-season r = +0.20 for pitches per PA, +0.42 for pitches per game. A lineup built from last year's patient hitters scores about 0.06 more runs a game per 0.1 pitches per PA in 1998-2014, and nothing measurable in 2015-2025.
- Those runs are the hitters' own: walks, deeper counts, better contact. They are in the play-by-play already and credited there.
- The separate idea, that the pitches themselves wear the other side down and pay off later, is worth nothing we can measure: under 0.1 wins a team-season and under 0.3 runs for any hitter. Managers spend the cost on the next starter.

### Fan-facing stat

**Bullpen arms forced per series**: distinct opposing relievers a team brings into a series.
- 2025 leaders: Boston 7.96, Chicago Cubs 7.83, Milwaukee 7.83, Minnesota 7.83, Seattle 7.81. Trailers: Colorado 6.83, Houston 7.12, San Diego 7.25, Kansas City 7.35, Los Angeles Angels 7.37.
- Relievers faced per game, team-season, odd against even games: r = 0.42; 0.54 once the game's own runs are removed. Team-season correlation with win%: +0.20; with runs per game +0.31; after removing own runs, +0.04 with win%.
- It is a readable count of how a lineup's series go. It is mostly a scoring stat with a small patience part, and it must not be sold as a cause of winning.

### Tried and dropped

- A first pass without run-environment controls (park, earlier games' total runs): `results/cross_first_pass_superseded.csv`. Win results were the same; run results picked up the series' scoring level.
- A first version of "distinct relievers used earlier" understated the count whenever game k was a complete game. That tied the measure to the outcome and produced a false +0.011 win per reliever. Fixed; the corrected value is −0.003.
- A symmetric "opponent's drain minus own drain" estimate for runs. It mixes in the effect of a club's own bullpen on its own scoring, which has no meaning. For wins the two are identical by construction.
- Same-season leave-game-out patience as the trait (leaks; see part 2).

## Threats

- **Selection in who pitched.** Bullpen pitches in a blowout come from the worst arms. A pitch count treats them like a closer's. The close-game split and the back-to-back count address it and are also null, but neither identifies which relievers were actually unavailable.
- **Form carries over.** A lineup that drained the pen yesterday may be hot, or the opponent's staff cold, beyond what margins and total runs capture. That would bias the in-series estimate **upward**, and it is still not positive.
- **Fixed-effect arithmetic.** With about 162 games per team-season, a big win yesterday mechanically lowers the team's remaining average by about 1/162 of the gap. This is far smaller than the intervals. The version without fixed effects agrees.
- **Starter quality is measured in his other starts**, inside the same season. That is a mild leave-one-out leak in a control, not in the regressors of interest.
- **Bootstrap.** Fixed effects are swept out once (25 alternating passes), not inside each draw. Clusters are home-team-seasons (810 to 838).
- **Multiple comparisons.** About 300 term-outcome pairs per era. The late-inning result is the best of roughly 20 late-inning terms; it has the same sign in fit and test but was not declared in advance.
- **Era.** The three-batter minimum (2020), the pitch clock (2023) and limits on position players pitching (2023) change bullpen use. The 2023-2025 results have the same signs with intervals about three times wider. Nothing here depends on pitchers batting.
- **Hidden costs.** Injuries and roster shuttles after heavy use would not show in the next three days. adv-drain priced those at under 0.15 runs a season for a top hitter. `[read: agents/adv-drain/RESULT.md]`
- **Shared inputs.** I reused adv-drain's event table. Its pitch counts match pitch-drain's on 99.85% of plate appearances `[read: agents/adv-drain/RESULT.md]`, but a shared parsing error would carry into all three studies. 1998-99 pitch counts are partly imputed.
- **Series definition** uses the team's own schedule order. Suspended and makeup games can split a series; under 1% of rows.
- **Coding risk.** One analyst. One bug was found and fixed during the work (above). No independent replication.

## Next

1. **Tell the owner the two-part answer.** Patient lineups win more because they hit better, and that is already credited. Draining a bullpen buys nothing measurable later in the series or for the next opponent.
2. **Chase the late-inning lead** with Statcast pitch data for 2021-2025: velocity and spin of relievers pitching on consecutive days, and of a starter left in for the extra batter. That measures fatigue without leaning on runs.
3. **Identify who was actually unavailable.** Rank each club's relievers by leverage, as pitch-drain did, and test game k on "top-3 arms used in both earlier games" inside a series.
4. **Explain why prior-season patience predicted runs in 1998-2014 and not since.** Likely the same hitters' on-base skill, which every club now prices. Worth a short check against walk and chase rates.
5. **Ship "bullpen arms forced per series"** only as a descriptive count, with the note that it follows scoring.
