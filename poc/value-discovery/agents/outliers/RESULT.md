# Biggest misses: outlier team case studies as a way to find uncredited value

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

I studied the 12 biggest misses each way of per-stint v2 WAR (plus replacement wins) against actual wins (Gap A) and neutral expected wins (Gap E). Every trait found was then tested on all 810 team-seasons: fit 1998-2014, scored 2015-2025.

- **Gap A outliers are luck, and the data backs the folklore.** Run-distribution luck (actual minus Pythagorean) is 74% of the over-performers' mean gap and sequencing another 25%. Next season: −0.3 (−2.5, +2.2), as luck predicts. The 2016 Rangers (36-11 in one-run games) and 2023 Padres (9-23) are textbook cases. Record-based traits explain 74% of Gap A held out, but none predicts the gap in other games (r 0.00-0.07).
- **Gap E is real and repeats:** odd/even-day r 0.31, year-to-year 0.30, and franchises carry 3× the spread chance gives. Held out, 76% of it is bookkeeping:
  - the target prices events with BaseRuns+, WAR with linear weights (41% alone);
  - WAR credits runners' extra bases, which BaseRuns+ cannot see;
  - WAR's schedule term takes out only about 60% of schedule strength;
  - **v2 gives the defence no mirror of the double-play leftover.**
- **New credit, supported:** the defensive double-play mirror. Against neutral expected wins it cuts the team miss by 0.06 (2015-25; −0.13, +0.01) and 0.11 (1998-2014; −0.16, −0.06). residual-team found it independently.
- **Refuted as value sources:** bullpen alignment, closer quality, platoon use, lineup order, bench, catcher continuity, travel, roster churn (selection: unlucky teams sell).
- **Left:** about 1.0 win SD that repeats (r 0.22), franchise-structured.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| O1 Gap A outliers are mostly run-distribution and sequencing luck | supported | Top 12: gap +12.4 = luck +9.2 + sequencing +3.0 + context −0.2 + Gap E +0.4; bottom 12 similar (88%). Next season: +12.4 → −0.3 (−2.5, +2.2); −11.5 → +0.3 (−1.6, +1.9) |
| O2 One-run / extra-inning record as a value source | refuted (mechanical) | Explains 45% (36-52%) of held-out Gap A beyond quality. Odd/even r 0.11, year-to-year 0.04; odd-day record → even-day gap r 0.02 |
| O3 Bullpen leverage and timing (bullpen WPA, wins from the leverage its runs came at) | refuted as a skill | Same-season share 33% (23-40%). Leverage term odd/even 0.01, predicts other games r 0.03 |
| O4 Bullpen alignment (best relievers in the big spots) | refuted as a gap explainer | Held-out r 0.28 with Gap A but share beyond quality 0.06 (−0.00, 0.11). My measure odd/even 0.09; other-games r 0.03. Partly reverse causation (relievers who do well get promoted) |
| O5 Offence timing / hitting with runners in scoring position | refuted (mechanical) | Offence leverage term: share 35%, odd/even 0.04, other-games r 0.01. RISP difference odd/even 0.12 |
| O6 Roster churn: WAR from players who also played elsewhere that season | refuted (selection) | Held-out r −0.20 (−0.30, −0.07) with Gap A. But it tracks the gap before 1 August (r −0.16; −0.22, −0.09), not after (−0.04; −0.11, +0.04): unlucky teams sell |
| O7 Platoon advantage share (stood out in the Gap E contrast, p < 0.001) | refuted | Population held-out r −0.01 (−0.13, +0.12). Regression to the mean in a 24-team contrast |
| O8 Lineup order, bench share, pinch-hitting value, catcher continuity, top-5 availability, travel, doubleheaders, park factor | refuted | Every held-out share beyond quality is within ±0.03 and every interval touches 0. The joint model of 26 team traits: held-out R² 0.08 (−0.06, 0.18) on Gap A, 0.10 (−0.00, 0.18) on Gap E |
| O9 Gap E is structured, not noise | supported | Odd/even r 0.31 (0.25, 0.37); year-to-year 0.30 (0.24, 0.36); franchise share 0.125 vs 0.039 shuffled (97.5% 0.059). Outliers persist at about 0.3-0.45 of their gap: +5.2 → +1.7 (0.7, 2.6); −5.4 → −2.4 (−3.8, −1.2) |
| O10 Gap E = BaseRuns+ vs linear-weight pricing of the same events | supported (target arithmetic) | Held-out R² 0.41 (0.32, 0.49) alone. With it, the over-spread slope falls from −0.053 to −0.019 per win of quality. Real runs side with linear weights: r(pricing, N0 − N2x) −0.29 |
| O11 Runner advancement leftover (credited by v2, invisible to BaseRuns+) | supported (target blind spot) | Coefficient −0.98 (expected −1). Adding it lifts held-out R² from 0.59 to 0.76 (0.71, 0.81) |
| O12 Defensive mirror of the double-play leftover (new credit) | supported | v2 + mirror vs N2x: −0.064 (−0.133, +0.006) test, −0.109 (−0.159, −0.057) fit; vs real wins −0.068 (−0.135, +0.003); vs N0 −0.041; worse vs N2 +0.066 (basic BaseRuns ignores double plays). Repeats year to year r 0.14 |
| O13 Defensive mirror of the advancement leftover | supported against real-runs targets only | Both leftover mirrors added: vs N0 −0.14 (−0.24, −0.04), vs real −0.09 (−0.19, +0.03); vs N2x +0.16 (BaseRuns+ cannot see advancement) |
| O14 Schedule term shrink (WAR removes 0.60-0.62 of schedule; the target removes all of it) | supported (accounting) | Coefficient 1.02 (expected 1); held-out R² +0.07 on top of quality and sequencing |
| O15 BaseRuns curve ("synergy": events worth more on high on-base teams) | refuted | SD 0.18 wins; held-out R² 0.003. residual-team agrees |
| O16 PythagenPat curve vs v2's straight runs-to-wins line | refuted as a Gap E source | SD 0.58 wins; corr with Gap E −0.03 |
| O17 Repeatable remainder of Gap E | inconclusive (open lead) | SD 1.0 win; year-to-year 0.22 (0.15, 0.29); franchise share 0.11. KCA −0.66, MIN −0.61, MIA −0.53, NYA −0.50, ATH −0.45; COL +0.54, HOU +0.51, PIT +0.49, SLN +0.43, BAL +0.42 |
| O18 Manager as a source | untested | No manager table on disk; Retrosheet gameinfo carries none; the one polite fetch of a public Lahman file failed (repository access blocked). "Same core" (70%+ of PA and BF kept) stands in |

## Details

### Definitions

- **Credited** = .2942 × 162 + the v2 WAR earned in the team's games, per 162 games. Stint rows only, so nothing a traded player earned elsewhere counts (owner's traded-player rule).
- **Gap A** = actual wins − credited. **Gap E** = N2x − credited, where N2x is target-principles' primary target: neutral BaseRuns+ run totals through PythagenPat. Everything is per 162 games.
- **Exact split of Gap A** (target-principles' ladder, an identity):
  - luck = actual − Pythagorean on real runs;
  - sequencing = Pythagorean − BaseRuns+ Pythagorean;
  - park/schedule = BaseRuns+ − neutral;
  - plus Gap E.
- **Exact split of Gap E** (max error 5e-14):
  - conversion: PythagenPat's curve against v2's straight line;
  - offence runs: neutral BaseRuns+ runs scored minus credited offence;
  - defence runs: the same on run prevention;
  - positional adjustment.
- **Leftover**: a play's run value beyond the usual value of that event in that base-out state (war-v2 SPEC). Examples: a grounder that became a double play, a runner taking an extra base.
- **Timing ("clutch")**: win probability added − w × Σ(leverage × run-expectancy change), with w fitted per season (about 0.054). **Leverage term**: w × Σ((leverage − 1) × run value).

### Data, code, runs

All scripts run from the worktree root under `nice -n 19`, one core, each under 2 minutes and under 2 GB.

- `s1_teams.py` builds v2 with war-v2's library and the targets with target-principles' code (both imported, never edited) and writes the four lists (`results/lists.csv`).
- `s2_traits.py` builds 40 traits for 840 team-seasons from the prior study's events, target-principles' team-game table and war-v2's player-game rows. With the argument `odd` or `even` it recomputes the play-level traits on odd or even calendar days, a split declared before looking.
- `s3_analysis.py`: contrasts, population tests, reliability, persistence, case profiles (`results/cases.md`, 48 teams, 4 lines each).
- `s4_gapE.py` / `s5_nonlin.py` / `s6_defleft.py` / `s7_estimator.py`: what Gap E is made of.
- `s8_panel.py`: the panel and the deadline check.

Seed 20261130; 1,000-2,000 bootstrap draws over team-seasons. **Savant was not used.** No case needed pitch-level data to resolve it, and only 2024-25 exist.

### 1. The four lists (2020 excluded; shown in `s1` output: 2020 MIA +17.7 and 2020 ANA −13.2 are its extremes, on 60 games)

Gap A over 840 team-seasons: SD 4.76. Luck SD 4.08, sequencing 3.08, park/schedule 1.39, Gap E 2.09.

### 2. The biggest-misses panel (top 6 of each list; wins per 162)

| list | team | W-L | credited | actual | expected N2x | gap | one-run | leading explanation (status) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| A over | 2021 SEA | 90-72 | 72.5 | 90.0 | 73.6 | +17.5 | 33-19 | luck +14.4 (supported, did not repeat in the sense of skill; 2022 gap +4.7 is within noise) |
| A over | 2008 ANA | 100-62 | 86.1 | 100.0 | 83.7 | +13.9 | 31-21 | luck +11.9, sequencing +4.7; a heavily used closer (pen leverage z +2.0), but bullpen timing −0.4: the bullpen story is refuted |
| A over | 2016 TEX | 95-67 | 81.2 | 95.0 | 82.6 | +13.8 | 36-11 | luck +13.2 (folklore backed); next season −0.9 |
| A over | 2007 ARI | 90-72 | 76.6 | 90.0 | 78.7 | +13.4 | 32-20 | luck +11.1; bullpen leverage term +2.5 (same-games arithmetic, not repeatable) |
| A over | 2025 CLE | 88-74 | 75.5 | 88.0 | 76.8 | +12.5 | 26-20 | luck +7.7, sequencing +3.4; highest platoon-advantage share in the data (0.79, z +3.4), which does not predict the gap in the population (refuted) |
| A over | 2004 CIN | 76-86 | 63.9 | 76.0 | 64.9 | +12.1 | 25-20 | luck +9.8; 11-35 in blowouts (losing big, winning close: luck) |
| A under | 2017 NYA | 91-71 | 105.0 | 91.0 | 101.9 | −14.0 | 18-26 | luck −9.8; Gap E −3.2 is pricing (−3.5) |
| A under | 2001 COL | 73-89 | 86.6 | 73.0 | 87.1 | −13.6 | 18-28 | luck −9.5, park/schedule −2.6 |
| A under | 2018 LAN | 91-71 | 104.5 | 91.0 | 102.4 | −13.5 | 22-22 | luck −10.1 |
| A under | 2016 TBA | 68-94 | 79.9 | 68.0 | 83.7 | −11.9 | 13-27 | luck −8.6, sequencing −4.2 |
| A under | 2015 OAK | 68-94 | 79.0 | 68.0 | 81.6 | −11.0 | 19-35 | luck −9.3 |
| A under | 2023 SDN | 82-80 | 92.9 | 82.0 | 89.8 | −10.9 | 9-23 | luck −10.1 (the famous one-run collapse, backed) |
| E over | 2025 COL | 43-119 | 39.3 | 43.0 | 46.7 | +7.4 | 18-23 | mostly unexplained (+4.6): Coors and an extreme team; untested park-form theory |
| E over | 2001 SFN | 90-72 | 91.2 | 90.0 | 97.7 | +6.5 | 28-22 | sequencing −8.8 (WAR follows real runs partly), pricing +1.8, schedule +1.2 |
| E over | 2010 CLE | 69-93 | 67.9 | 69.0 | 74.2 | +6.3 | 23-21 | pricing +5.8 (supported) |
| E over | 2008 PIT | 67-95 | 58.5 | 67.0 | 64.3 | +5.9 | 22-21 | pricing +4.3; remainder +2.7 |
| E over | 2025 ANA | 72-90 | 60.4 | 72.0 | 66.2 | +5.8 | 28-21 | pricing +3.5, double-play mirror +1.5 (supported) |
| E over | 2005 PIT | 67-95 | 69.1 | 67.0 | 74.6 | +5.5 | 15-28 | pricing +3.5, double-play mirror +1.5 |
| E under | 2003 MIN | 90-72 | 89.3 | 90.0 | 81.8 | −7.5 | 22-20 | pricing −4.9 (defence side); remainder −2.8 |
| E under | 1998 CHN | 89-73 | 83.7 | 89.0 | 77.1 | −6.6 | 30-27 | pricing −4.9; double-play mirror −1.2 |
| E under | 2002 MIN | 94-67 | 88.1 | 94.6 | 82.3 | −5.8 | 29-16 | pricing −3.7; schedule shrink −1.2 (a weak division) |
| E under | 2014 KCA | 89-73 | 84.6 | 89.0 | 79.0 | −5.6 | 22-25 | the runners' extra bases credited by WAR (O_adv +1.9, contribution −1.9); remainder −2.5 |
| E under | 2008 CHN | 97-64 | 99.3 | 97.6 | 94.1 | −5.2 | 24-22 | pricing −3.2, schedule −1.0 |
| E under | 2024 MIN | 82-80 | 86.9 | 82.0 | 81.8 | −5.1 | 22-20 | pricing −4.4 |

Notes on the panel:

- Pieces are the raw terms (`results/panel.csv`). Their contribution to Gap E is coefficient × term: pricing 0.60, runner leftover −0.98, double-play mirror 0.44, schedule shrink 0.96 (fit 1998-2014).
- **For the Gap E lists, actual wins sit near the credited total:** the mean Gap A is +2.0 and +0.2. The neutral target is what is off: actual minus N2x is −3.5 and +5.6. So these teams are mostly target misses, not WAR misses.

Famous teams outside the top 6:

- 2012 BAL (29-9 in one-run games [memory]): gap +9.8 (16th), luck +11.3. Folklore backed.
- 2005 CHA (8th): luck +7.7 and sequencing +5.2.
- 2023 BAL (11th): luck +6.8, sequencing +5.3.

Records and teams are from the data; the folklore labels are [memory].

### 3. Contrasts between groups (`results/contrast.csv`)

There were 40 traits per gap, so about 2 false hits at p < .05 are expected per gap.

**Gap A (top 12 minus bottom 12):**
- one-run wins above .500: +9.7 (+7.4, +12.2);
- bullpen leverage term: +7.1 wins (+5.5, +8.9);
- offence leverage term: +8.0 (+5.6, +10.4);
- extra-inning wins: +2.2;
- blowout wins: −6.5 (over-performers lose the blowouts);
- bullpen alignment: +0.79 (+0.25, +1.33);
- bullpen mean leverage: +0.13;
- movers' WAR: −3.3 (−5.8, −1.3);
- quality: −10.4.

**Gap E:**
- quality: −23.4 wins (−33.3, −14.0);
- blowout wins: −9.8;
- bullpen runs saved: −39 (−65, −14);
- platoon share: −0.10 (−0.15, −0.05);
- fielding runs: −16;
- starters' timing: −2.8.

Almost all of these are either same-games record arithmetic or team quality. The two that look like team traits (platoon share; movers' WAR) failed the population tests below.

### 4. Guarding against regression to the mean (`results/population.csv`, `results/persistence.json`)

- **(a) Population.** Each trait is regressed on the gap with team quality as a control, fit on 1998-2014 and scored on 2015-2025. "Held-out share" is the drop in squared error beyond quality alone.
  - Record traits: one-run 0.45 (0.36, 0.52); offence leverage 0.35; bullpen WPA 0.33; bullpen leverage 0.33; extra innings 0.16; bullpen timing 0.07.
  - Team traits: best is bullpen alignment 0.06 (−0.00, 0.11), then movers' WAR 0.04 (0.006, 0.066).
  - Gap E: every single trait is at or below 0.01 beyond quality.
  - Joint models: 13 record traits explain Gap A at held-out R² 0.74 (0.67, 0.79); 26 team traits 0.08 (−0.06, 0.18).
- **(b) Repeatability.** Odd/even days and year to year:
  - One-run excess 0.11 / 0.04; bullpen leverage term 0.01 / 0.09; offence leverage term 0.04 / 0.11.
  - Bullpen alignment 0.09 / 0.15. game-ledger's better-built alignment measure repeats at 0.81 but links to the gap at only r 0.10-0.14 [read: agents/game-ledger/RESULT.md].
  - Usage traits repeat strongly but do not touch the gap: platoon share 0.97 / 0.65; bullpen share of batters faced 0.85 / 0.76.
  - No trait measured on odd days predicts the even-day Gap A above r 0.07.
- **(c) Persistence of the gap itself.**

  | gap | year-to-year r | odd/even r | top 12 next season | bottom 12 next season |
  | --- | --- | --- | --- | --- |
  | A | 0.18 (0.11, 0.24), carried by park/schedule (0.50) and Gap E; luck alone 0.08 | 0.06 (−0.01, 0.14) | −0.3 (−2.5, +2.2); same core (n 7) −0.3 | +0.3 (−1.6, +1.9); same core (n 7) +1.5 |
  | E | 0.30 | 0.31 | +1.7 (0.7, 2.6) | −2.4 (−3.8, −1.2) |

  - Gap A behaves as pure luck predicts (expected 0).
  - Gap E's outliers keep 0.3-0.45 of their gap, in line with r 0.30. It is a real, recurring miss.
  - Same-manager persistence: untested (no manager data).
- **(d) Share of each outlier's gap.**
  - Gap A over-performers: luck explains 74% and sequencing 25%. The one-run excess alone (slope 0.83 × excess wins) explains about 37% (5.5 × 0.83 / 12.4).
  - Gap E outliers: in-sample, the step-7 model leaves +1.9 of +5.4 and −1.5 of −5.4 unexplained (66-72% explained). The bookkeeping pieces are fitted on 1998-2014, so this is in-sample only for the 2015+ teams on the list.

### 5. What Gap E is made of (`results/gapE_sources.json`, `nonlin.json`, `defleft.json`, `estimator.json`)

The defence side carries Gap E as much as the offence side (corr 0.56 and 0.57). Nested models, fit 1998-2014, held-out R² on 2015-2025 (RMSE with nothing: 2.02):

| model | held-out R² | remainder year-to-year r | franchise share |
| --- | --- | --- | --- |
| quality only (over-spread) | 0.245 (0.178, 0.296) | 0.25 | 0.11 |
| + sequencing followed by WAR's leftovers, + schedule shrink, + park step | 0.386 (0.291, 0.465) | 0.24 | 0.115 |
| pricing (BaseRuns+ vs linear weights) alone | 0.413 (0.322, 0.494) | 0.31 | 0.117 |
| pricing + quality + sequencing + schedule + park | 0.582 (0.507, 0.645) | 0.30 | 0.128 |
| + defensive double-play mirror | 0.587 (0.499, 0.654) | 0.29 | 0.132 |
| + runners' advancement leftover | **0.762 (0.708, 0.807)** | **0.22 (0.15, 0.29)** | **0.11** |

- **Pricing.** Each team's own events are run through both formulas, raw, each above its season's average team. It correlates 0.76 with the defence part of Gap E.
- **Over-spread mostly comes from pricing.** v2's known over-spread against N2x (slope −0.053 per win of quality) falls to −0.019 once pricing is in.
- **Which pricing is right?** Real runs lean toward linear weights: where BaseRuns+ prices a team above linear weights, the real-runs target (N0) comes in below N2x (r −0.29). This is the target's arithmetic. It is not uncredited player value, and v2 should not be tuned to it.
- **The BaseRuns curve itself is negligible.** BaseRuns+ minus its own linearisation has SD 0.18 wins.

### 6. The defensive mirror (new credit)

What v2 books (war-v2 SPEC):
- **Offence:** every batted-ball play's leftover goes to the batter and runners: the double play, the extra base, the out on the bases.
- **Defence:** events allowed at linear weight, plus park, schedule and the running game (steals, wild pitches, passed balls). No mirror of the leftover.

So a defence that turns double plays, or holds runners to one base, is credited with nothing for it. This is not a double count. It is the other side of the same play, exactly as a pitcher gains what a batter loses on a strikeout. Re-centred per league-season, the mirror leaves league totals unchanged.

- **Double plays (D_dp):**
  - SD 0.59 wins (about 6 runs); year-to-year r 0.14 (0.07, 0.21).
  - Against N2x, N0 and actual wins in both periods it helps or is neutral, with no fitted constant. The table's O12 row has the numbers.
  - It hurts against N2 only: basic BaseRuns ignores double plays, so that loss is expected.
  - residual-team got a slope of 1.19 (0.88, 1.49) on the same piece against Gap E [read: agents/residual-team/results/theories.json].
- **Advancement mirror:**
  - Helps against real-runs targets: N0 −0.14 (−0.24, −0.04) and actual −0.09. residual-team found slope 0.95-1.03 against N0.
  - Hurts against N2x, because BaseRuns+ cannot see advancement. Here the target choice decides the verdict.
- **Who gets it under conservation.**
  - The double-play mirror belongs to the pitcher and the infielders who turned it; the pitcher/fielder split is untested.
  - The advancement mirror belongs to outfield arms and the infielders and pitchers who held runners.
  - Both are moves within the defence that change team totals only by restoring the per-play zero sum.
  - Player-level check, not run: Statcast arm strength and the infield double-play rate against fielder credit.

### 7. Ranked theories (for the lab's table)

Share explained is held out: fit on 1998-2014, scored on 2015-2025. Ranked by how much repeatable residual each one moves.

| theory | residual it targets | data used | share explained (interval) | status | who receives the credit under conservation |
| --- | --- | --- | --- | --- | --- |
| Pricing: BaseRuns+ vs linear weights | Gap E | Retrosheet team lines; prior study's linear weights | R² 0.41 (0.32, 0.49) alone | supported (target arithmetic) | nobody: a target choice |
| Runner advancement leftover, already credited by v2 but unseen by the target | Gap E | war-v2 rows (runner and batter leftovers) | +0.18 R² on top (0.59 → 0.76) | supported (target blind spot) | stays with runners and batters |
| Over-spread with team quality | Gap E | v2 totals | R² 0.245 (0.18, 0.30) alone; mostly absorbed by pricing | supported, explained | nobody |
| Schedule term shrink (0.6 vs 1) | Gap E | target opponent ratings; war-v2 schedule terms | about +0.07 R² | supported (accounting) | batters and pitchers, through the schedule term (a convention) |
| Defensive double-play mirror | Gap E; against N0 and actual too | war-v2 rows, games | Gap E miss −0.06 (−0.13, +0.01) test, −0.11 fit; joint model +0.005 R² beyond the above | supported (new credit) | pitcher and infielders who turn it (split untested) |
| Defensive advancement mirror | actual minus credited; N0 | war-v2 rows | N0 miss −0.14 (−0.24, −0.04) | supported for real-runs targets only | outfield arms; fielders and pitchers who hold runners |
| Sequencing followed by WAR's own leftovers | Gap E | target ladder | coefficient −0.27 to −0.17 | supported (by design) | already credited |
| One-run / extra-inning record | Gap A | games | 0.45 (0.36, 0.52) same-season; other games 0.02 | refuted as value (luck) | non-player: luck |
| Bullpen WPA, leverage and timing | Gap A | events (leverage, win expectancy) | 0.33 same-season; other games 0.03-0.06 | refuted as skill | non-player: timing luck |
| Bullpen alignment | Gap A | events | 0.06 (−0.00, 0.11) | refuted as a gap explainer | manager, if any |
| Roster churn (movers' WAR) | Gap A | v2 stints | 0.04 (0.006, 0.066), but before the deadline only | refuted (selection) | none |
| Closer quality, closer share of high leverage | Gap A | events | −0.003, 0.002 | refuted | none |
| Platoon use, bench / pinch-hit value, lineup order, lineup stability, catcher continuity, top-5 availability, travel, doubleheaders | Gap A and Gap E | events, rows, games | all within ±0.03, intervals touch 0 | refuted | none |
| BaseRuns curve ("synergy") | Gap E | team lines | 0.003 | refuted | none |
| Remainder: park form, league baselines, home field, manager / front office | Gap E remainder (SD 1.0, r 0.22) | needs a park-form rebuild; a manager table | untested | untested | park and league terms; non-player for manager / front office |

### Considered and rejected

The half-season test is not used. Odd/even-day splits appear only as reliability checks of a trait (does it measure something real), never as evidence that credit lands on the right player. Manager effects were not tested: there are no data.

## Threats

- **Selection on the gap.** The lists are luck by construction. Every trait was re-tested on all 810 team-seasons with a 1998-2014 fit and a 2015-2025 test. Contrasts alone (24 teams, 40 traits × 2 gaps) would have "found" platoon use and roster churn.
- **Mechanical traits.** One-run records, WPA and leverage terms are built from the same games' results. Their large shares are arithmetic, not discoveries; each is labelled "mech".
- **Reverse causation.** Bullpen alignment (good relievers get promoted) and roster churn (bad luck leads to selling) both point backwards. The deadline split supports this for churn; for alignment it is a reasoned guess.
- **Target dependence.** The Gap E findings are about the relation between WAR and N2x. Pricing and runner-advancement terms are the target's arithmetic and say nothing about attribution. The mirror's verdict depends on the target too (helps on N2x, N0 and real; hurts on N2).
- **Coding risks.**
  - Starters and lineup starters are inferred from the first pitcher or batter seen in each slot (fine for starters; subs include defensive replacements).
  - RISP uses runner ids on second or third.
  - Linear-weight pricing uses ball-in-play outs = AB − H − K − ROE, which leaves sacrifices out of the out count.
  - My alignment measure is noisier than game-ledger's.
  - "Top-5 games share" mixes injury, arrival and benching.
- **Multiple comparisons.** 40 traits × 2 gaps in the contrasts; 6 Gap E models (built in order, each one motivated by the last result). The advancement-leftover step was added after seeing that the double-play mirror helped. Its coefficient (−0.98) matches the value fixed in advance (−1), which limits the forking.
- **The mirror is a team-level result only.** No player-level validation was run, so it does not yet show who should get the credit.

## Next

1. **Build the double-play mirror into v2** (and the advancement mirror if the lab's primary target can see advancement). Validate at play level: double-play credit against infield double-play conversion and runner speed; advancement-prevented credit against Statcast outfield arm strength. Split the double-play mirror between pitcher (ground-ball rate) and fielders.
2. **Decide the pricing question at the target level.** BaseRuns+ and linear weights disagree by 2 wins SD per team, and real runs lean to linear weights. A target that prices events the way run expectancy does would remove about 40% of Gap E without touching any player's credit.
3. **Make the schedule term full strength,** or have the target use the same 0.6 shares. The owner's rule (neutral schedule) argues for full strength. Worth up to ±1.2 wins for weak-division teams (2002 MIN).
4. **The repeatable remainder** (1.0 win SD, r 0.22, franchise-structured: KCA, MIN, MIA, NYA low; COL, HOU, PIT high). Theories that are testable now:
   - park adjustment form (WAR's additive per-PA term with a three-season regressed factor, against the target's division by the same-season factor);
   - league-specific baselines;
   - home-field advantage left in.
   - A manager table, when one can be obtained, would test the front-office theory.
5. **Bullpen alignment with game-ledger's reliable measure, timed:** do pre-promotion stretches predict the post-promotion gap? That would separate deployment skill from reverse causation.
