# Independent replication of the headline WAR test (clean-room)

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

I rebuilt the three WAR designs and the other-half test from `poc/war/REPORT.md` alone, using only raw Retrosheet plays (1998-2025, regular season). I read no prior code, no derived data and no file under `poc/war/results/`.

**The ordering replicates: "ours, sequencing-neutral" has the lowest error on every target and under every calibration variant I tried. The sizes do not replicate cleanly.**

Error in wins per 162, raw BaseRuns target, 300 held-out team-seasons (2015-2025 without 2020), six random splits:

| Design | Mine | Report |
| --- | --- | --- |
| Ours, sequencing-neutral | 9.07 | 8.99 |
| FanGraphs' design replica | 9.18 | 9.20 |
| Baseball-Reference's design replica | 9.41 | 9.19 |

- Ours vs FanGraphs' design: **−0.11 (−0.23, +0.01)**. Report: −0.21. Same sign, half the size, and my interval just touches zero.
- Ours vs Baseball-Reference's design: **−0.34 (−0.45, −0.24)**. Report: −0.19. Same sign, larger.
- The report has the two site designs level. Mine has Baseball-Reference's design 0.22 worse than FanGraphs' (−0.37 to −0.08).
- With my own park factors on both the WAR and the target, ours vs FanGraphs' design becomes −0.20 (−0.32, −0.08), close to the report.
- Conservation in my "ours" build is exact (largest drift 6e-14 runs over 840 team-seasons).

The report's side findings also replicate: fielders must get something (zero share is worse by 0.08 to 0.11), the size of their share barely matters, and moving credit to runners changes nothing.

Main caution: the win comes from team ball-in-play results carrying across halves, not from knowing which player owns them.

## Verdict table

| Idea | Status | One-line evidence |
| --- | --- | --- |
| Ours beats FanGraphs' design, raw target | inconclusive (direction supported) | −0.11 (−0.23, +0.01); negative in all 6 splits and all 4 calibration variants; report said −0.21 |
| Ours beats FanGraphs' design, park-neutral WAR and target | supported | −0.20 (−0.32, −0.08) |
| Ours beats Baseball-Reference's design | supported | −0.34 (−0.45, −0.24) raw; −0.30 (−0.40, −0.20) park-neutral |
| The two site designs are level (report: 9.20 vs 9.19) | refuted in my build | FanGraphs' design better by 0.22 (0.08, 0.37) raw; 0.10 (−0.05, +0.25) park-neutral |
| Size of the report's margins (−0.21, −0.19) | not replicated | mine −0.11 and −0.34 |
| "Ours" conserves runs exactly | supported | offence, defence and fielder-share drift all below 1e-13 runs |
| FanGraphs' design leaves ball-in-play runs unassigned | supported | SD 22.6 runs per team-season (report: 20.2) |
| Fielders must get some of the pot | supported | share 0: +0.08 (+0.03, +0.13); pitcher keeps every ball in play: +0.11 (+0.05, +0.16) |
| Exact pot split matters | refuted (as in report) | share 1.0 vs 0.465: −0.00 (−0.04, +0.04) |
| Baserunning credit helps team totals | refuted (as in report) | removing it: +0.03 (−0.02, +0.07) |
| Individual fielder ratings carry information in this test | refuted | fitted fielding ballast hits the top of my grid (16,000 balls in play) for ours |

## Details

### Definitions (each term once)

- **Run expectancy (RE):** average runs scored from a base-out state to the end of the half inning. 24 states, refitted each season. Half innings the home team bats in from the 9th on are left out of the fit, because they can end early.
- **dRE:** RE after − RE before + runs scored on the play.
- **Linear weight (lw):** season-average dRE of an event type, whatever the state.
- **Ballast:** phantom playing time at replacement level added to a player's half-season, so small samples are pulled toward replacement.
- **The pot:** what a ball in play was worth beyond the average for its batted-ball type.

### What I built (`stage1_credit.py`)

One pass per season, 5.3 million plays, about 12 seconds a season.

- **Event types.** Plate appearances: out in play (includes fielder's choice, sacrifice fly, double play), sacrifice bunt, reached on error, interference, strikeout, hit by pitch, walk, intentional walk, single, double, triple, home run. Other rows: steal, caught stealing, pickoff, wild pitch, passed ball, balk, defensive indifference, other advance.
- **Value of a play:** `V = lw(event) + r`, where `r = dRE − season mean dRE of that event in that base-out state`. `r` is what the runners and the arms did beyond the usual. It averages zero league-wide.
- **Batter:** `lw(event)`. Baseline is the mean per plate appearance for his type (pitchers batting are judged against pitchers).
- **Runners:** `r`, shared equally among runners on base (to the batter if the bases are empty), plus all of a steal, caught stealing or pickoff (to the runner named), and wild pitches, passed balls and balks (shared among runners).
- **Pitcher (ours):** `lw` on strikeouts, walks, hit batters, home runs; the batted-ball-type average on a ball in play; `(1 − 0.465)` of the pot on his balls in play; wild pitches, balks, pickoffs; half of steals. Baseline follows the mix of batter types he faced.
- **Catcher:** half of steals and caught stealing, all passed balls. Same in all three designs.
- **Fielders, raw rating (location-free plays made):** for positions 3 to 9, a play made is an out on a ball in play first handled by that position. Expected plays come from the league rate for that position by batted-ball type and batter hand. Plays above expected times the run gap between a non-out and an out on a ball in play (0.83 runs in 2019).
- **Fielders (ours):** raw rating plus an equal-per-opportunity team correction, so a team's fielders sum to exactly 0.465 of the team's pot. I read "scaled" as additive, because a multiplier blows up when a team's raw total is near zero.
- **FanGraphs' design replica:** same offence. Pitchers get `lw` on strikeouts, walks, hit batters and home runs, and every ball in play at the league-average value. Fielders get the raw rating.
- **Baseball-Reference's design replica:** same offence. Pitchers get league runs per out times their outs, minus runs charged to them (Retrosheet's responsible-pitcher fields), shifted for the batter types faced, minus their share of the team's raw fielding and catching (by balls in play and batters faced). Fielders get the raw rating. Conserving by construction.
- **Offence is identical across the three designs**, so every difference below is on the run-prevention side.

### The test (`stage2_split.py`, `stage3_score.py`)

- Each home team's games are shuffled and dealt alternately into halves A and B. Six seeded splits, both directions: 12 scored halves per team-season.
- Rates from A, playing time from B (plate appearances, batters faced, balls in play while fielding, batters caught), summed by the team the player was on in B.
- Replacement level: a .294 team, 57% of the gap to position players [memory: the sites' convention]. No positional adjustment and no starter/reliever split; neither moves a team total much.
- Runs to wins: one runs-per-win figure per season from PythagenPat at the league scoring rate.
- Target: BaseRuns [memory: Smyth's formula, advancement term rescaled each season so the league total matches real runs] for and against in half B, through PythagenPat (exponent 0.287), times 162.
- Fitted on 1998-2014 only (6,120 team-halves): three ballasts by grid (10 × 10 × 8 values) and an intercept plus slopes by least squares. My pre-declared primary reading of "two slopes" is offence and defence.
- Scored on 2015-2025 without 2020: 300 team-seasons, 3,600 team-halves. Intervals: 4,000 bootstrap draws of team-seasons, all 12 halves of a team-season kept together.
- Predicting every team at the training mean scores 13.16.

### Results, raw BaseRuns target (the must-have)

| Design | Test error | Train error | Ballast (PA / batters faced / fielding) | Slopes (offence, defence) |
| --- | --- | --- | --- | --- |
| Ours, sequencing-neutral | 9.07 | 8.42 | 300 / 100 / 16,000 | 1.17, 0.99 |
| FanGraphs' design | 9.18 | 8.51 | 450 / 150 / 8,000 | 1.43, 1.36 |
| Baseball-Reference's design | 9.41 | 8.56 | 450 / 100 / 2,000 | 1.47, 0.85 |

| Paired difference | Value (95% interval) | Report |
| --- | --- | --- |
| Ours − FanGraphs' design | −0.11 (−0.23, +0.01) | −0.21 (−0.35, −0.08) |
| Ours − Baseball-Reference's design | −0.34 (−0.45, −0.24) | −0.19 (−0.28, −0.10) |
| FanGraphs' − Baseball-Reference's design | −0.22 (−0.37, −0.08) | about +0.01 |

Split by split, ours − FanGraphs' design is −0.10, −0.12, −0.09, −0.16, −0.12, −0.10. Ours − Baseball-Reference's is −0.44, −0.29, −0.31, −0.40, −0.30, −0.29.

**Other readings of "one intercept and two slopes".**

| Calibration | Ours | FG design | B-R design | Ours − FG | Ours − B-R |
| --- | --- | --- | --- | --- | --- |
| Offence, defence (primary) | 9.07 | 9.18 | 9.41 | −0.11 (−0.23, +0.01) | −0.34 (−0.45, −0.24) |
| Position players, pitchers | 9.07 | 9.18 | 9.43 | −0.11 (−0.23, +0.01) | −0.36 (−0.47, −0.26) |
| One slope | 9.06 | 9.18 | 9.45 | −0.12 (−0.24, +0.00) | −0.39 (−0.51, −0.28) |
| Three slopes (bat, pitch, field) | 9.06 | 9.15 | 9.40 | −0.09 (−0.20, +0.02) | −0.33 (−0.43, −0.24) |

### Park-neutral target (my own simple factors)

- One run factor per game: runs per game at that site over runs per game in the home team's road games, corrected for the home park being absent from its road games, regressed to 1 with weight G/(G+100). The weight was chosen in advance and not tuned.
- Window: the seasons before and after, plus this season's half-A games only. The scored half's games never enter the factor.
- A batter is debited and a pitcher credited `(factor − 1) × league runs per PA` for each plate appearance in a game. The target's runs for and against are adjusted with the same numbers.

| Setup | Ours | FG design | B-R design | Ours − FG | Ours − B-R |
| --- | --- | --- | --- | --- | --- |
| Raw WAR, raw target | 9.07 | 9.18 | 9.41 | −0.11 (−0.23, +0.01) | −0.34 (−0.45, −0.24) |
| Raw WAR, park-neutral target | 9.06 | 9.18 | 9.40 | −0.11 (−0.23, +0.01) | −0.34 (−0.45, −0.24) |
| Park-adjusted WAR, park-neutral target | 9.11 | 9.30 | 9.40 | −0.20 (−0.32, −0.08) | −0.30 (−0.40, −0.20) |

Park-adjusting the players makes every design a little worse here, not better. The report saw about 0.1 of improvement from neutralising. A likely reason is that my factors leave out the scored half and are noisier; I did not test that.

### One change at a time (raw target, primary calibration)

| Change to ours | Difference in error | Report's matching row |
| --- | --- | --- |
| No baserunning credit | +0.03 (−0.02, +0.07) | −0.02 (−0.06, +0.03) |
| Fielders get full raw rating, no team constraint | +0.01 (−0.01, +0.02) | −0.00 (−0.02, +0.02) |
| Fielders' share of the pot = 1.0 | −0.00 (−0.04, +0.04) | +0.01 (−0.02, +0.03) |
| Fielders' share of the pot = 0 | +0.08 (+0.03, +0.13) | +0.06 (+0.04, +0.09) |
| Fielders get nothing; pitcher keeps every ball in play | +0.11 (+0.05, +0.16) | +0.05 (+0.03, +0.07) |
| FanGraphs' design with no fielders at all | +0.14 (+0.07, +0.20) vs FG | not in report |
| B-R design, pitchers on RE24 instead of runs charged | −0.03 (−0.05, −0.01) vs B-R | not in report |
| B-R design, team fielding not removed from pitchers | −0.02 (−0.07, +0.03) vs B-R | not in report |

These rows agree with the report in sign and rough size.

### Conservation (`conservation.json`, 840 team-seasons, full seasons)

| Identity | Largest drift (runs) |
| --- | --- |
| Batters + runners = team offensive value (sum of `V`) | 6e-14 |
| Pitchers + catchers + fielders = team defensive value | 6e-14 |
| Fielders = 0.465 × team pot, every team | 1e-14 |

Other ledger figures:

- Team run differential minus credited runs (the sequencing left out on purpose): SD 25.2 runs per team-season. Report: 28.2.
- FanGraphs' design, ball-in-play runs nobody receives (team pot minus summed raw fielding): SD 22.6. Report: 20.2.
- A team's pot and its summed raw fielding rating correlate 0.83.
- The team total is the sum of `V`, not of pure linear weights. The two differ by `r`, SD 13 runs per team-season on each side. See spec issue 3.

### Count of things tried

11 designs × 4 calibration readings × 3 target setups. One fielding rating, one ballast grid, one split seed, one park-factor rule. Nothing was changed after seeing held-out results except two additions: the RE24 pitcher for the Baseball-Reference replica, and the park-neutral runs. The intervals are not corrected for multiple comparisons.

### Comparison with the report, and my diagnosis

1. **Ordering: replicates.** Ours is best in all 12 setups.
2. **Ours vs FanGraphs' design: direction replicates, size is about half on the raw target** and matches (−0.20) once players are park-adjusted. The report scored park-adjusted WAR against all three targets, so the park-adjusted row is probably the closer comparison. On the raw target I cannot rule out zero.
3. **Baseball-Reference's design: does not replicate.** The report has it level with FanGraphs' design; mine is clearly worse. Candidate causes, none confirmed:
   - "All runs allowed" is ambiguous. I used runs charged, the report may have used something smoother. RE24 while pitching recovers only 0.03.
   - The baseline. I used league runs per out. A per-batter-faced baseline would be a different pitcher.
   - How team fielding is shared among pitchers, and whether the report's replica was really built from half A alone.
   - The slope. My fit gives this design a defence slope of 0.85 and a heavy offence ballast, which says its pitcher numbers are noisy across halves.
4. **Levels:** my "ours" is 0.08 worse than the report's (9.07 vs 8.99); FanGraphs' design matches (9.18 vs 9.20). The report's schedule adjustment, positional adjustments and different fielding rating are not in my build.
5. I did not open `poc/war/results/`. The comparison uses only the numbers printed in REPORT.md and the assignment.

### Spec ambiguities I hit, and my choice

1. Which "two slopes". Chose offence/defence; tested three other readings (table above).
2. Ballast: how many, in what units, shrinking what. Chose three (PA, batters faced, fielding chances), shrinking toward replacement for batters and pitchers and toward zero for fielders.
3. Whether the sequencing-neutral version includes the "beyond the usual for that event in that state" runner term. Section 3.2 gives it to runners; section 3.5 says "every event at average value". I included it on both sides so the ledger balances.
4. "Scaled so a team's fielders add up": additive or multiplicative. Chose additive.
5. How pitchers share their side of the pot. Chose each pitcher's own balls in play.
6. Batted-ball type. Retrosheet's type is blank on some hits (about 1,200 in 2019) and pop-ups are coded unevenly across seasons. Blank is its own type.
7. Which events are separate linear weights. I kept double plays inside "out" and sacrifice bunts separate.
8. How games are dealt (league-wide or within team). Chose within home team.
9. Playing time for pitchers in the runs-allowed design (outs or batters faced). Chose batters faced for all designs.
10. Replacement split, starter/reliever levels, positional adjustments: not stated. Used 57/43 and nothing else.
11. Whether the FanGraphs and Baseball-Reference replicas get the same baserunning credit as ours. I gave all three the same offence.
12. Whether WAR is park-adjusted when scored against the raw target. I show both.
13. Schedule adjustment: not replicated (the report found it moves nothing in this test).

### Things in the spec that look wrong or circular

- **The test rewards team-level persistence, not attribution to players.** In my "ours" fit the fielding ballast runs to the top of the grid, so individual fielder rates are almost fully shrunk away. The gain over FanGraphs' design comes from the pitchers' share of the team pot, which is the team's ball-in-play record in half A predicting the same team's in half B. A design that gave the whole pot to the batboy would score as well, provided he played both halves. The report says this in one line (4.3, "what is still shared"); it deserves more weight.
- **Free intercept and slopes hide scale errors.** The fitted intercept is about 60 wins, not the 47.6 of a .294 team, and slopes run from 0.85 to 1.47. So the test checks whether WAR ranks teams well after re-scaling, not whether WAR "adds up" as published. FanGraphs' design's dropped runs are partly bought back by its larger slope (1.36 to 1.43).
- **League tables use both halves.** Run expectancy, linear weights and baselines come from the full season, including half B. Same for all designs and tiny, but it is a leak the report does not list.
- **Park factors built from three full seasons include the scored half's games.** The report lists only the schedule leak. Mine leave the scored half out.
- **"Sequencing-neutral" is not purely event-average** if the runner term is included (issue 3): a double play or a run scoring from second is state-dependent.
- **The report's conclusion "counting balls in play beats FIP-only pitching is the main reason"** is consistent with my rows, but the same rows show the split between pitcher and fielders is undetermined. "Pitchers deserve ball-in-play credit" is not shown; "someone on the team must hold it" is.

## Threats

- **One implementer, no review.** The conservation checks catch dropped runs, not wrong assignments.
- **My replicas of the site designs are mine.** A weaker Baseball-Reference replica flatters ours. The two implementations disagree on that design by 0.2, which is as large as the headline effect.
- **Calibration choices move the margin** by a few hundredths (−0.09 to −0.12 vs FanGraphs' design on the raw target).
- **Grid edge.** The fielding ballast for ours sits at the largest grid value; a wider grid might shift results slightly.
- **Shared arithmetic.** Ours is close to BaseRuns in what it counts (events at average value), and the two halves share a team. Some of the win is the family resemblance between the metric and the target.
- **Many comparisons, uncorrected intervals.** The raw-target interval against FanGraphs' design already touches zero.
- **2020 is excluded** from scoring; errors there are about 17 wins per 162 for every design.
- **Park-neutral numbers rest on a simple run factor** (no handedness, no home-run factor).

## Next

- Diff the two Baseball-Reference replicas line by line (now that both exist) to find why they differ by 0.2. This is the largest unexplained gap.
- Score all designs with intercept fixed at replacement wins and slope fixed at 1, to test "adds up" directly.
- Add a test that can separate players on the same team: players who change teams mid-season or between seasons, with rates from the old team and playing time on the new one.
- Run the report's code and mine on the same six splits, so differences are implementation only.
- Widen the fielding ballast grid and try a location-aware rating (Retrosheet `loc`, or Statcast OAA) to see whether individual fielders ever carry signal here.

## Files

- `stage1_credit.py`: play values and credit per player-game (writes to `scratch/`).
- `stage2_split.py`: splits, pieces, park factors, conservation.
- `stage3_score.py`: calibration, scoring, bootstrap. Usage: `python3 poc/value-discovery/agents/replicate-core/stage3_score.py raw|park|parkadj`.
- `results_raw.json`, `results_park.json`, `results_parkadj.json`, `conservation.json`: all numbers quoted above.
