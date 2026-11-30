# Full-season team accounting: which WAR adds up to what the team did?

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

For 840 team-seasons (1998–2025) I added replacement-team wins to the WAR earned in that team's games (per stint) and compared it with full-season expected wins. Fit 1998–2014; scored 2015–2025 without 2020 (300 team-seasons; FanGraphs second-hand: 240).

- **Against neutral expected wins, ours misses by 2.3 wins per team-season; published Baseball-Reference by 3.5; second-hand FanGraphs by 3.3.** The gaps (+1.0 to +1.3, intervals exclude zero) hold on raw BaseRuns and third-order targets.
- **That ranking is mostly arithmetic, not skill.** It flips with the target: against PythagenPat on real runs, our RE24 version scores 1.3, Baseball-Reference's design 2.6, ours 2.9. Each system is closest to the target built from what it counts.
- **Against real wins pooled, nobody separates.** Single seasons: ours 5.0, Baseball-Reference 4.9, FanGraphs 5.3, the neutral target itself 5.0. Three- and five-year windows: differences inside the intervals.
- **Calibration is still our loss:** slope of real wins on our totals 0.89 (0.85, 0.93); Baseball-Reference 0.98; FanGraphs 0.96. A new, fixable cause: we hand out replacement wins by plate appearances, so good teams and DH leagues get more.
- **Leaks:** ours 0 runs; Baseball-Reference published 4 runs per team-season through 2012 but 17 since 2013; FanGraphs' design about 28 (replica; not measurable in the real numbers).
- **New finding:** Baseball-Reference sets replacement level by league. That alone moved AL teams +3.5 wins and NL teams −3 through 2012.

This test separates systems by what they count and leak, not by who deserves the credit.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| F1 Ours sums closest to neutral expected wins, full seasons | supported, but largely by construction | 2.31 vs B-R published 3.47 (+1.16; +0.82, +1.51) and FanGraphs second-hand 3.29 vs ours 2.29 on 240 (+1.01; +0.68, +1.36) |
| F2 The ranking reflects better accounting, not shared arithmetic | refuted | ranking flips with the target: vs PythagenPat on real runs RE24 1.30, B-R design 2.57, ours 2.95, B-R published 3.36, FanGraphs 4.03 |
| F3 Some system's totals match pooled real wins better | inconclusive (none does) | single season 4.85–5.30 for the three, target itself 4.96; 3- and 5-year differences all inside intervals |
| F4 Ours is over-spread (calibration) | supported | slope 0.891 (0.848, 0.932), top-tenth gap +3.8 wins; B-R 0.980, top gap +1.1 |
| F5 Replacement wins by plate appearances cause part of the over-spread | supported | flat replacement share: slope vs real 0.891 → 0.922, miss vs neutral 2.31 → 2.01; AL−NL replacement gap 1.1 wins through 2012 |
| F6 Ours conserves; FanGraphs' design leaks | supported | our defence credit minus team defence value: 0.0 runs; replica of FanGraphs' design: SD 28 runs |
| F7 B-R published does not conserve | supported, and dated | fielding in WAR minus defence removed from pitchers: SD 4.3 runs 1998–2012, SD 17.3 and mean −8.5 from 2013 |
| F8 B-R replacement level differs by league | supported (new) | league-season mean of its team replacement wins: AL +3.4 to +4.0, NL −2.9 to −3.4 through 2012; about ±2 for 2014–2018; near 0 from 2021 |
| F9 The schedule adjustment matters at team level | supported, by construction | ours without it: +0.25 (+0.16, +0.34) vs neutral, −0.04 (−0.12, +0.04) vs raw BaseRuns |
| F10 Second-hand FanGraphs: reconstruction changes the picture | refuted | reconstructed 3.29 vs the no-reconstruction variant 3.38 against neutral; same conclusions |
| F11 This test can judge who gets credit within a team | refuted (cannot) | every conserving split gives the same team total; nothing here bears on attribution |

## Details

### What was compared

Predicted wins per 162 = `.2942 × 162` + (WAR earned in that team's games, summed over stint rows) `× 162 / games`. Both sites use a .294 replacement team [read: `poc/war/REPORT.md` §2], and so does ours.

Systems:

- **Ours, sequencing-neutral, park+schedule.** The carried-forward version. `war_seq` rebuilt with the prior study's schedule terms switched on (`adjust.toggle`).
- **Ours, sequencing-neutral, park only.** The stored `war_seq`.
- **Ours, RE24.** `war_ctx`, schedule-adjusted.
- **Replicas of the two designs.** `war_fip` and `war_ra`, schedule-adjusted, on their own scale.
- **Baseball-Reference, published.** `war_daily_bat.txt` + `war_daily_pitch.txt`, per stint.
- **FanGraphs, second-hand.** JEFFBAGWELL file, per stint, through 2023. Pitching WAR is in the file directly. Position-player WAR is the prior analyst's reconstruction (`2 × two-site average − today's B-R`), which the fact-check could not verify. So I also show a variant with no reconstruction: FanGraphs pitching plus the file's two-site average for position players.

A correction to the brief: **`war_neutral` in `player_season.parquet` is not "ours plus park and schedule".** In `poc/war/assemble.py:320` it is the FanGraphs-design replica on our win scale. It is scored in the CSVs under its true name and not used as "ours".

Targets, all per 162 games:

- **Neutral:** BaseRuns runs from the batting line and the batting line allowed, minus the park terms, plus the schedule terms, through PythagenPat. Same factors as the players' WAR. It matches `adjust.neutral_targets` to within 0.05 wins (the difference is tied games in the games count).
- **Raw BaseRuns**, **PythagenPat on real runs**, **third-order style** (`team_targets.parquet`).
- **Real wins**, pooled only.

Stints: everything is per stint, as `agents/stint-audit` verified. The 16 tiebreaker team-seasons use `games + 1` for the two sites.

### The table a fan can read

Typical miss (root mean square error) in wins per team-season, 2015–2025 without 2020, 300 team-seasons. "Published" is each system on its own scale. "Fitted" adds one intercept and slope fitted on 1998–2014.

| System | Neutral: published / fitted | Raw BaseRuns | PythagenPat, real runs | Third-order | Leak, runs per team-season (SD) | Slope, real wins on predicted (pooled) |
| --- | --- | --- | --- | --- | --- | --- |
| Ours, sequencing-neutral, park+schedule | **2.31** / 1.80 | 2.36 / 1.97 | 2.95 / 2.90 | 2.43 / 1.91 | 0.0 | 0.89 (0.85, 0.93) |
| Ours, sequencing-neutral, park only | 2.56 / 2.00 | 2.31 / 1.81 | 2.89 / 2.81 | 2.77 / 2.20 | 0.0 | 0.88 (0.84, 0.93) |
| Ours, RE24 | 3.43 / 2.97 | 3.52 / 3.17 | **1.30** / 1.27 | 3.53 / 3.03 | 0.0 | 0.90 (0.87, 0.94) |
| Replica of FanGraphs' design | 3.66 / 3.08 | 3.66 / 3.16 | 3.98 / 3.82 | 3.69 / 3.08 | 28 | 0.86 (0.81, 0.90) |
| Replica of Baseball-Reference's design | 3.69 / 2.54 | 3.73 / 2.72 | 2.57 / 2.06 | 3.81 / 2.62 | 0.0 | 0.83 (0.80, 0.87) |
| **Baseball-Reference, published** | 3.47 / 3.67 | 3.52 / 3.82 | 3.36 / 3.61 | 3.55 / 3.68 | 12.6 (4.3 through 2012; 17.3 from 2013) | **0.98** (0.93, 1.03) |
| **FanGraphs, second-hand** (2015–2023, 240) | 3.29 / 3.31 | 3.02 / 3.11 | 4.03 / 4.07 | 3.48 / 3.47 | not measurable | 0.96 (0.91, 1.02) |
| FanGraphs pitching + two-site average, no reconstruction (240) | 3.38 / 3.37 | 3.18 / 3.24 | 3.96 / 3.97 | 3.49 / 3.46 | not measurable | 0.97 (0.92, 1.03) |

On the same 240 team-seasons as FanGraphs: ours 2.29 / 1.83 against neutral, Baseball-Reference 3.61 / 3.82.

Paired differences against ours (published scale, neutral target, 2,000-draw bootstrap over team-seasons):

- Baseball-Reference published: +1.16 (+0.82, +1.51).
- FanGraphs second-hand: +1.01 (+0.68, +1.36). No-reconstruction variant: +1.09 (+0.73, +1.45).
- Replica of FanGraphs' design: +1.35 (+1.07, +1.62). Replica of Baseball-Reference's design: +1.38 (+1.16, +1.59).

Other seasons:

- **1998–2014 (fit seasons, 510):** ours 2.32, Baseball-Reference 4.03, FanGraphs 3.59 against neutral.
- **2020 alone (30 teams, 60 games, scaled to 162):** ours 3.60, FanGraphs 5.18, Baseball-Reference 9.07. Flagged, not pooled. The regional schedule cannot be neutralised.

Why "fitted" makes Baseball-Reference worse: its fitted slope (0.84) comes from 1998–2014, when its league replacement gap was large. That gap has since closed, so the old slope no longer fits.

### 1. Arithmetic overlap, quantified

**The ranking follows the target.** The same systems against four targets:

| Closest system against… | 1st | 2nd | 3rd |
| --- | --- | --- | --- |
| Neutral / raw BaseRuns / third-order | ours, sequencing-neutral (2.3–2.4) | FanGraphs second-hand (3.0–3.5) | B-R published (3.5) |
| PythagenPat on real runs | ours, RE24 (1.30) | replica of B-R's design (2.57) | ours, sequencing-neutral (2.95) |

BaseRuns ignores the order events came in, and so does our sequencing-neutral WAR. RE24 sums to real runs, and so does that target. Neither result is evidence about attribution.

**What each system counts, measured the same way for all of them** (`results/t3_what_each_system_counts.csv`). I regressed each system's error against the neutral target, in runs, on team quantities the target leaves out or contains. 810 team-seasons (750 for FanGraphs). A slope of +1 means "the system counts this and the target does not". A slope of −1 means "the target counts this and the system does not".

| Team quantity (SD in runs per team-season) | Ours seq-neutral | Ours RE24 | Replica FanGraphs | Replica B-R | B-R published | FanGraphs second-hand |
| --- | --- | --- | --- | --- | --- | --- |
| Offensive sequencing (22) | +0.12 | +1.00 | +0.01 | +0.12 | +0.32 (+0.21, +0.43) | −0.10 (−0.22, +0.02) |
| Defensive sequencing (24) | +0.10 | +0.92 | +0.06 | +0.91 | +0.78 (+0.68, +0.88) | +0.40 (+0.30, +0.50) |
| Ball-in-play results beyond batted-ball type (39) | +0.03 | +0.03 | −0.74 | +0.01 | +0.13 (+0.02, +0.24) | −0.16 (−0.27, −0.05) |
| Schedule term, net (9) | +0.01 | +0.11 | −0.19 | +0.17 | +0.15 (−0.06, +0.37) | −1.19 (−1.42, −0.98) |
| Extra innings batted vs fielded (6) | −1.20 | −0.92 | −1.41 | −2.23 | +0.18 (−0.27, +0.64) | −0.02 (−0.45, +0.45) |
| Our team baserunning credit (14) | +0.96 | +0.01 | +1.12 | +1.02 | +0.32 (+0.13, +0.51) | +0.50 (+0.33, +0.68) |
| Unexplained (SD, runs) | 11.9 | 8.2 | 19.7 | 11.1 | 30.6 | 28.7 |

Reading it:

- **Baseball-Reference keeps about three quarters of defensive sequencing** (its pitchers start from runs allowed) and a third of offensive sequencing. That is its design.
- **FanGraphs second-hand** shows no schedule adjustment by our measure (−1.19) and misses little of the ball-in-play result at team level (−0.16). The second number rests on the reconstructed position-player values and should be trusted less.
- **Our baserunning credit is not in BaseRuns** (+0.96). The target is blind to it. See below.
- **The two sites leave 29 to 31 runs unexplained** against 12 for ours. Those are their own inputs (fielding metrics, park and league factors) that our event data cannot reproduce. That is neither good nor bad on this test.

**Where each total's error comes from** (`results/t2_error_decomposition.csv`). A chain of predictions where one thing changes at a time. The steps add up exactly to "system wins minus neutral expected wins". Test seasons, wins per 162. "If zero" is the system's miss with that one step removed. One ordering of the steps; another ordering would shift sizes a little.

Ours, sequencing-neutral (total miss 2.31):

| Step | Size (SD) | Miss if this step were zero |
| --- | --- | --- |
| (a) Counting: our baserunning credit, which BaseRuns does not have | 1.42 | 1.56 |
| (a) Counting: the rest (event values vs BaseRuns; errors, double plays, steals allowed) | 1.22 | 1.70 |
| (b) Leak | 0.00 | 2.31 |
| (c) Runs to wins (our fitted linear rate vs PythagenPat) | 0.87 | 2.77 (it is offsetting other terms) |
| (d) Replacement wins shared out by plate appearances and outs, not evenly by team | 0.72 | 2.01 |
| (d) Innings baseline (a home team that leads does not bat in the ninth) | 0.63 | 2.03 |
| (e) Park, (f) schedule | 0 | same terms on both sides by construction |

Baseball-Reference, published (total miss 3.47 in 2015–2025; 3.83 over 1998–2025):

| Step | Size (SD) 2015–2025 | Size 1998–2025 | Miss if zero, 2015–2025 |
| --- | --- | --- | --- |
| (a) Counting: defensive sequencing kept | 2.25 | 2.43 | 2.81 |
| (b) Leak: fielding credited minus defence removed from pitchers | 1.86, mean −1.09 | 1.35 | 3.42 |
| (c) Runs to wins (player-level conversions vs team PythagenPat) | 1.26, mean +0.74 | 1.24 | 3.44 |
| (d) Replacement level set by league | 1.43 | **2.74** | 3.32 |
| (d) Replacement shares within a league | 0.33 | 0.32 | 3.49 |
| (d) League constant added to pitchers (`WAA_adj`) | 0.50, mean −1.03 | 0.51 | 3.57 |
| (d) Positional adjustment not summing to zero in a team | 0.65 | 0.77 | 3.70 |
| (a, e, f) Everything else: its batting runs vs BaseRuns, its park and opponent factors vs ours, innings | 1.66, mean +1.26 | 1.67 | 3.38 |

Replicas (test seasons):

- FanGraphs' design: leak 2.75 wins (45% of its error variance). With the leak removed it would miss by 2.99.
- Baseball-Reference's design: defensive sequencing 2.22 wins (34%). With it removed, 3.03.
- Ours RE24: sequencing on both sides 3.16 wins (88%). With it removed, 0.98.

**Park and schedule sizes.**

- The park term is 32 runs SD on each side but only 1.7 net for a team, because a hitters' park hurts the pitchers as much as it helps the hitters. Park handling can barely move a team total unless a system books it unevenly.
- The schedule term is 9 runs net. It is worth 0.25 wins of miss against the neutral target, and nothing against raw BaseRuns. This is by construction: the target has the same term.
- Baseball-Reference's pitcher park runs track ours almost exactly (correlation 0.96, slope 1.01). Its within-league opponent adjustment for pitchers correlates 0.66 with our schedule term.

### 2. Leaks in runs

"Leak" = credited defence runs that do not sum to any team run total.

| System | Mean | SD (runs per team-season) |
| --- | --- | --- |
| Ours (both versions) and the replica of B-R's design | 0.0 | 0.0 (to 4e-14) |
| Replica of FanGraphs' design: FIP + fielding rating vs the team's defensive event value | 0.0 | 28.2 |
| B-R published, all fielding columns, 1998–2012 | −1.0 | 4.3 |
| B-R published, all fielding columns, 2013–2025 | −8.5 | 17.3 |
| B-R published, `runs_field` column alone, 2003–2025 | about −5 | 20.3 |
| FanGraphs published | — | not measurable (the file has no FanGraphs run sub-totals) |

Two corrections to earlier reports:

- **The right fielding number is `runs_defense`, not `runs_field`.** The fielding that is actually inside Baseball-Reference's WAR equals `runs_field + runs_infield + runs_outfield + runs_catcher + runs_good_plays` (regression coefficients 1.00 each, residual 0.02 runs). That sum is the `runs_defense` column. `audit-war` B1 said `runs_defense` contains the positional adjustment. It does not.
- **The gap is recent.** Through 2012 Baseball-Reference is close to conserving (4 runs, about what rounding to whole runs gives). From 2013 the gap opens (mean −8.5 runs per team). In the later seasons I sampled (2016, 2019, 2022, 2025) the defence removed from pitchers totals 250 to 550 runs a league-season more than the fielding credited. The cause is still not visible in the files.

Offence was not re-checked here. `audit-war` K1 found our offence credit within 1.9 runs of the team's value.

### 3. Target-neutral check: real wins, pooled

**Binned calibration** (ten bins by predicted wins; 2015–2025 without 2020; `results/t4_real_wins_pooled_calibration.csv`):

| Predictor | Slope real on predicted | Error of bin means | Top-bin gap | Pooled miss vs real wins |
| --- | --- | --- | --- | --- |
| Ours, sequencing-neutral, park+schedule | 0.89 (0.85, 0.93) | 1.85 | +3.8 | 5.02 |
| Ours, RE24 | 0.90 (0.87, 0.94) | 1.49 | +3.1 | 4.33 |
| Replica of FanGraphs' design | 0.86 (0.81, 0.90) | 2.20 | +4.1 | 5.67 |
| Replica of B-R's design | 0.83 (0.80, 0.87) | 2.44 | +5.1 | 5.02 |
| Baseball-Reference, published | 0.98 (0.93, 1.03) | 0.67 | +1.1 | 4.85 |
| FanGraphs, second-hand (240) | 0.96 (0.91, 1.02) | 1.15 | +1.4 | 5.30 |
| The neutral target itself | 0.98 (0.93, 1.03) | 0.77 | +1.7 | 4.96 |
| PythagenPat on real runs itself | 0.93 (0.89, 0.97) | 1.11 | +2.5 | 4.25 |

**Multi-year franchise windows** (non-overlapping, 2020 skipped; `results/t5_real_wins_windows.csv`). Miss in wins per 162, published scale, with the difference from ours in brackets.

| Predictor | 1 year (300) | 3 years (90 windows) | 5 years (60 windows) |
| --- | --- | --- | --- |
| Noise floor: coin-flip games around a known team strength | 6.28 | 3.64 | 2.83 |
| The neutral target itself | 4.96 | 3.42 | 2.53 |
| PythagenPat on real runs itself | 4.25 | 2.64 | 1.91 |
| Ours, sequencing-neutral | 5.02 | 3.38 | 2.58 |
| Ours, RE24 | 4.33 [−0.68; −1.00, −0.40] | 2.86 [−0.52; −0.89, −0.19] | 2.11 [−0.47; −0.86, −0.08] |
| Baseball-Reference, published | 4.85 [−0.17; −0.55, +0.22] | 3.18 [−0.21; −0.68, +0.33] | 2.60 [+0.02; −0.38, +0.43] |
| FanGraphs, second-hand | 5.30 on 240 [+0.17; −0.26, +0.62] | 3.84 on 60 [+0.14; −0.67, +0.94] | 2.70 on 30 [−0.03; −0.98, +0.91] |

With one fitted line from 1998–2014 windows, ours improves to 4.88 / 3.23 / 2.30. The sites do not move.

Reading it:

- **The noise floor.** If you knew a team's true strength exactly, real wins would still stray by 6.3 a season, 3.6 over three years and 2.8 over five. Every measure here is under that floor because it is built from the same games and shares some of their luck. So the fair benchmark is the target itself: a perfect copy of neutral expected wins would miss real wins by 5.0, 3.4 and 2.5.
- **Ours, Baseball-Reference and FanGraphs all sit on that benchmark.** No difference among the three has an interval that excludes zero at any window length.
- **Only counting sequencing gets closer to real wins** (RE24, PythagenPat). That is the luck the owner asked to strip, not better accounting.
- **Luck does not average out as fast as hoped.** Even at five years the gap between a sequencing-neutral measure and real wins (2.5) is nearly the coin-flip floor (2.8).

### 4. Why our totals are over-spread (new)

Slope of the target on our team totals as pieces are swapped (`results/t6_spread_of_our_totals.json`, 2015–2025):

| Our total, changed one step at a time | SD of predicted | Slope of neutral target on it | Slope of real wins on it | Miss vs neutral |
| --- | --- | --- | --- | --- |
| As built | 13.4 | 0.89 | 0.89 | 2.31 |
| Same replacement share for every team | 13.0 | 0.92 | 0.92 | 2.01 |
| …and PythagenPat instead of our fitted linear rate | 13.7 | 0.88 | 0.87 | 2.40 |
| …and league-average runs for the innings really batted and fielded | 13.1 | 0.92 | 0.91 | 2.06 |
| …and no baserunning credit | 12.7 | 0.95 | 0.94 | 1.22 |
| (The neutral target: 12.1. Real wins: 12.9.) | | | | |

- **Replacement by plate appearances.** We give position-player replacement wins in proportion to non-pitcher plate appearances. Good offences bat more, so good teams get more: within a league our team replacement wins correlate 0.65 with real wins. A DH team has nine hitters, so before 2022 AL teams got 1.1 wins more than NL teams. A replacement team wins .294 in either league, so this is an accounting bias, not value. In 1998–2014 a flat share moves the slope against real wins from 0.96 to 1.00.
- **Innings baseline.** A good home team bats fewer innings, so "runs above average per plate appearance" overstates its edge. This was already known (REPORT 4.5).
- **These do not explain everything.** With all four swaps the slope is still 0.94 to 0.95 in recent seasons.

### 5. Baseball-Reference's league replacement level (new)

Its team replacement wins, beyond a flat share, averaged by league-season: AL +3.4 to +4.0 and NL −2.9 to −3.4 for 1998–2012; about ±2.1 for 2014–2016, ±1.7 in 2018; ±0.2 from 2021 (`results/t7_league_gap.csv` has the error gaps).

- AL teams' summed WAR pointed to 5.9 more wins than NL teams', relative to their real records, in 1998–2012. Real AL teams won only 1.0 more per 162.
- Within a league the shares are even (SD 0.33 wins, against 0.55 to 0.67 for ours).
- This is a deliberate league-quality adjustment [memory: Baseball-Reference states the AL was the stronger league in those years; REPORT §2 notes its historical league-specific replacement levels]. A same-season team target cannot say whether it is right, because almost all games are inside one league. It only shows the adjustment is large.
- A diagnostic with that league difference removed (our edit, not a published number) scores 3.32 against neutral (from 3.47), has slope 0.99 and bin error 1.06 against real wins, and 3.00 / 2.25 over three and five years. Still no significant difference from ours.
- By the same measure FanGraphs second-hand shows no AL tilt (−0.4 wins against real records, 1998–2012). Ours shows +2.3: 1.1 from the DH replacement share above, 0.75 from the schedule adjustment, the rest from MLB-wide baselines.

### 6. What this test can and cannot show

- **Any conserving WAR sums to the same team total whatever the split between teammates.** This test cannot tell two conserving splits apart. It separates systems by what they count and what they leak, not by who gets credit.
- It cannot test replacement level or positional adjustments in general. It can and did detect them when they fail to sum evenly across teams.
- "Ours is closest to neutral expected wins" is true and nearly a tautology. The decomposition, the leaks and the calibration are the informative parts.

### What was tried

10 systems (8 in the tables, plus the mislabelled `war_neutral` column and the Baseball-Reference diagnostic) × 4 expected-wins targets × 2 scales × 4 season sets; 3 window lengths; one decomposition ordering per system; one regression specification, widened once to add a second park regressor. Nothing was tuned on held-out seasons. Intervals are not corrected for the number of comparisons. Dropped: a first decomposition that swapped offence and defence one side at a time, because pitchers batting put about 25 runs of opposite-signed baseline on each side in NL seasons; and a one-sided park and opponent swap for Baseball-Reference, because its batting-side factors are not in the files.

## Threats

- **Circularity.** Our WAR and the BaseRuns targets come from the same events. The headline ranking against those targets must not be quoted as "ours is more accurate".
- **The neutral target is blind to things ours counts.** BaseRuns has no baserunning, errors or double plays. About half of our own 2.3-win miss is our baserunning credit (SD 14 runs per team), which is large. If part of that is really the batter's hit quality booked to runners, it is a within-team split question this test cannot see.
- **Our constants are fitted on 1998–2014 real wins** (the 0.93 scale) and the fielders' share on the same seasons. In fit seasons that favours ours against real wins. The headline tables use 2015–2025.
- **FanGraphs is second-hand.** A 2023 snapshot; position players reconstructed. The no-reconstruction variant mixes in Baseball-Reference by design. Neither is FanGraphs' real per-stint ledger, and it ends in 2023.
- **Baseball-Reference's file is today's**, with revised history. Its sub-totals are rounded; WAR differs from its own parts by up to 0.09 wins per team.
- **Decomposition order.** Step sizes depend on the order. "Share of variance" can be negative when a step offsets another. The catch-all step for Baseball-Reference mixes four things I could not separate.
- **The regression is descriptive.** Its regressors correlate (sequencing with ball-in-play results), so single slopes carry more uncertainty than the bootstrap intervals show.
- **Windows are few.** 90 three-year and 60 five-year windows; 60 and 30 for FanGraphs. Franchise windows inside one era are not independent.
- **Coding risk.** One implementation, no review. Checks that passed: steps sum to the total (1e-8); our defence identities (4e-14); the neutral target matches the prior study's function (0.05 wins); every WAR sums to about 1,000 a season. Team totals reuse `poc/war` code, so a shared bug there would not show.
- **Tiebreaker games** (16 team-seasons) are handled only by scaling.
- **2020** is excluded everywhere except its own flagged row.

## Next

1. **Fix the replacement share.** Hand out replacement wins so every team gets the same total per game, in both leagues. Then re-run this test and the roster-change tests. Expected: slope against real wins up by about 0.03, miss against neutral down by about 0.3.
2. **Decide on the innings baseline and the runs-to-wins step together.** Use innings really batted and a PythagenPat-style conversion in place of the fitted 0.93 scale, then re-check calibration by season.
3. **Check our baserunning credit at player level.** 14 runs SD per team is large. A follows-the-player test should say how much travels with the runner and how much with the hitters behind him.
4. **League quality is an open design question for the owner.** Baseball-Reference adjusts by up to ±3.5 wins per team; ours gets a partial version through the schedule term. Interleague records could test the size; a same-season team target cannot.
5. **Get FanGraphs' real per-stint run components** (by permission or licence). Its leak and its league handling cannot be measured from the second-hand file.
6. **Find the cause of Baseball-Reference's post-2013 gap** by reading its pitcher-defence page again [to read: baseball-reference.com/about/war_explained_pitch.shtml].

Files: `build.py` (about 2 minutes, under 3 GB, writes `scratch/team.parquet`, git-ignored because it holds per-team sums of published WAR), `analyze.py` (seconds, seed 20261130), `results/t1`–`t7` and `summary.json` (aggregate error metrics only). Run from the worktree root with `python3 -I poc/value-discovery/agents/full-season/<script>`.
