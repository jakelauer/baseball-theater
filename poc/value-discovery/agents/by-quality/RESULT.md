# Do the discrepancies differ between good and bad teams? Residuals by team quality and type

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

840 team-seasons, every system summed per stint. Fit 1998-2014 (510), confirm 2015-2025 without 2020 (300; FanGraphs 240).

- **Misses are about the same size for good and bad teams** (typical miss 4-5 wins in every tenth). **But they have a direction at the very top. Every system over-credits the best tenth of teams.** Ours v2 by 2.0 wins in 1998-2014 (interval 0.6 to 3.0) and 3.4 in 2015-2025 (1.6 to 5.2). Baseball-Reference by 2.5 and 1.1. FanGraphs by 1.4 and 1.4. So this is WAR in general, not one design. Below the top tenth, nothing is significant.
- **Where it lives:** in the top teams' blowout wins. A win counts once however big the margin, but run credit keeps adding up. Wins by 5+ runs hold about all of the top tenth's gap to middle teams in 1998-2014, and about 70% of it after 2015. The mirror case: bad teams' blowout losses over-charge them.
- **Known causes, held out (2015-2025):** runs scored or allowed after the game was decided explain 46% (22-70%) of v2's tilt. The post-2015 fall in wins per run explains 48% (38-58%). Pythagorean curvature explains 7%. Together they leave the top tenth at −1.1 wins (−2.4 to +0.6).
- **Binning by actual wins misleads:** chance alone makes winning teams beat their credit by about 6 wins, top tenth against bottom.
- **Other axes:** deadline contenders and buyers "beat" their credit by 2-4 wins, but almost all of that was luck through July. After 31 July it is about +0.9 and not significant. One new lead: **bullpen deployment** (better relievers in bigger spots). It explains 8-10% of the gap between v2 and actual wins in both eras, and no WAR credits it. Payroll was not tested: the source file is gone.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| Q1 Misses are bigger for bad (or good) teams | refuted (size) | Typical miss by tenth of predicted wins: v2 3.7-5.1 (1998-2014), 4.2-6.0 (2015-2025); no trend; B-R 4.1-6.2 |
| Q2 Systems over-credit the best teams (sign) | supported, top tenth only | Top tenth, actual − predicted: v2 −2.0 (−3.0, −0.6) / −3.4 (−5.2, −1.6); B-R −2.5 (−4.0, −1.1) / −1.1 (−3.0, +0.7); FanGraphs −1.4 (−2.5, −0.2) / −1.4 (−3.4, −0.0) |
| Q3 Bad teams are under-credited | weak / inconsistent | Bottom tenth: v2 +0.9 (−0.3, +2.2) / +1.3 (−0.6, +3.2); B-R +2.2 (+0.5, +3.4) / −0.4; FanGraphs +0.1 / −0.4 |
| Q4 Binning by actual wins shows "winners are under-credited" | refuted as evidence: built-in regression to the mean | v2 observed slope +0.14 / +0.05 per win; chance alone (permutation) gives +0.15 / +0.12; top-bottom built-in +6.5 / +6.2 wins vs observed +5.9 / +3.0 |
| Q5 It is WAR in general, not one design | supported | All three over-credit the top tenth in 1998-2014. Ours is worst after 2015 (no handling of the wins-per-run drift). B-R's 1998-2014 tilt (−0.059 per win) is mostly its AL/NL replacement tilt: +0.013 with league means removed |
| C1 Replacement per plate appearance (fixed in v2) causes part of the tilt | supported | Changing to replacement per team-game moves the slope by +0.046 (+0.041, +0.052) fit, +0.032 (+0.028, +0.037) held out |
| C2 Half-inning baseline | supported | v2 without it: slope −0.065 / −0.131; with it −0.009 / −0.088 |
| C3 Garbage time (runs while the game was decided) | supported, largest single cause | Held out, wins per run refitted ≤2014: slope −0.080 → −0.043; change +0.037 (+0.017, +0.056) = 46%; top tenth −3.2 → −2.1 |
| C4 Post-2015 fall in wins per run (results-free season shape factor) | supported | Change +0.039 (+0.031, +0.047) = 48%; top tenth −3.2 → −2.4 |
| C5 Position players pitching | small (inside C3) | +0.010 (+0.006, +0.014) = 12% |
| C6 Pythagorean curvature (straight-line runs-to-wins) | small | +0.006 (+0.002, +0.010) = 7% |
| C7 Team's own run environment | refuted | −0.001 (−0.009, +0.005) |
| C8 Schedule (actual wins are not schedule-neutral) | makes the tilt worse | −0.018 (−0.025, −0.011) |
| R All known causes together (C3+C6+C7+C4) | leaves a small remainder | Held out: slope +0.013 (−0.032, +0.056), top tenth −1.1 (−2.4, +0.6), bottom −1.9; fit era top −1.2 (−2.4, −0.2), bottom +1.6: the extremes stay a little over-spread |
| T1 One-win cap per game (win value concave in run margin) | supported (descriptive accounting) | Top tenth minus middle teams, games won by 5+: −2.0 / −2.6 wins per team-season, against a total top-tenth gap of −2.0 / −3.4. Bottom tenth in losses by 5+: +1.3 / +2.5 |
| T1a Excess-margin trait (signed runs beyond a 4-run margin) | supported, but leaks results | Fitted ≤2014 (coef −0.11), held out: slope change +0.037 (+0.035, +0.039), typical miss 4.90 → 4.77. The margin's sign is the game result, so this is not a luck-free fix |
| T1b Run dispersion (lumpy scoring), no results used | refuted | Odd/even reliability r 0.05; held-out slope change −0.002 (−0.010, +0.008) |
| T2a Late-season easing (clinched teams, September call-ups) | refuted | Top-tenth over-credit is spread over all months; September is not the worst month (2015-2025: −0.8 per 162 in September vs −6.0 in April) |
| T2b Deadline contenders and buyers beat their credit | refuted as value: it is selection | Quality removed, contender minus not: before 1 Aug +4.0 (+3.1, +4.8) / +3.8 (+2.7, +5.0); after +1.0 (−0.2, +2.2) / +0.8 (−1.1, +2.5). Buyers: +0.8 (−0.8, +2.3) / +1.1 (−1.1, +3.3) after |
| T3 Bullpen leverage deployment (manager's use of relievers) | supported as an uncredited team-level source; not a quality cause | Explains 10% (6-15%) / 8% (3-14%) of residual A. Worth 1.49 / 1.33 wins per credited win. Barely related to quality: corr with predicted wins 0.04 / −0.25. Year-to-year r 0.15 |
| A1 Other axes (age, run environment, home-run share, bullpen share, star concentration) for v2 | refuted | Top-minus-bottom third, quality removed, all inside ±1.0 wins with intervals covering 0 in at least one era |
| A2 Defence-heavy and pitching-heavy teams | ours: no pattern; FanGraphs and B-R: yes | FanGraphs under-credits pitching-heavy teams +2.4 / +3.3 and defence-heavy teams +1.2 / +2.7. v2: +0.5 / +1.0 and +0.1 / −0.5 (consistent with v2's conserving split) |
| A3 Payroll tier | not done | The Chadwick baseballdatabank Salaries.csv returns 404 at its public raw path (three paths tried, once each). No other source tried |

## Details

### Definitions

- **Predicted wins (per 162)** for a system = a replacement team (.2942 × 162) + the WAR its players earned **in that team's games** (stint rows only; nothing earned elsewhere), × 162 / games. This is the same construction as war-v2/grade.py and full-season. Each site is scored on its own published numbers, per stint: Baseball-Reference (B-R) published, and the second-hand FanGraphs file through 2023. Only aggregate metrics leave scratch.
- **Residual A** = actual wins − predicted wins. **Residual E** = neutral expected wins − predicted wins. N2x is neutral BaseRuns+ through PythagenPat; N0 is neutral PythagenPat on real runs (target-principles' code).
- **Quality** = tenths (deciles) of the system's own predicted wins (main), of N2x, or of actual wins. They are recomputed inside each era and inside each bootstrap draw.
- **Systems** (10): ours v1; v2; v2 with a1 (structural runs-to-wins) off; with a2 (replacement per team-game) off; with both off; with b0 (double plays once) off; without the schedule term; without the half-inning correction; B-R published; FanGraphs second-hand.
- **Intervals:** 1,000 bootstrap draws over team-seasons (500 for the axes), seed 20261130.

### 1. By team quality

The panel (`results/panel.md` has every version) shows residual A by tenth of each system's own prediction, with 95% intervals:

**2015-2025 (no 2020)**

| tenth | ours v1 | ours v2 | B-R published | FanGraphs 2nd-hand |
|---|---|---|---|---|
| 1 (worst) | +2.2 (−0.0, +3.9) | +1.3 (−0.6, +3.2) | −0.4 (−2.8, +1.7) | −0.4 (−3.0, +2.2) |
| 2 | +0.1 | +0.2 | +0.1 | +0.4 |
| 3 | +1.0 | +1.9 (+0.0, +3.5) | +1.0 | +0.9 |
| 4 | +2.2 | +0.9 | +0.1 | −1.4 |
| 5 | −1.2 | −0.3 | +0.3 | +1.6 |
| 6 | +1.8 | +1.2 | +0.3 | +0.8 |
| 7 | −0.0 | −0.3 | +0.7 | +0.4 |
| 8 | −0.6 | −0.4 | +0.6 | +0.5 |
| 9 | −2.0 (−3.7, −0.3) | −1.1 | −1.1 | −2.1 |
| 10 (best) | **−3.8 (−5.9, −2.0)** | **−3.4 (−5.2, −1.6)** | −1.1 (−3.0, +0.7) | **−1.4 (−3.4, −0.0)** |

**1998-2014**

| tenth | ours v1 | ours v2 | B-R published | FanGraphs 2nd-hand |
|---|---|---|---|---|
| 1 (worst) | +1.5 (+0.2, +2.9) | +0.9 (−0.3, +2.2) | +2.2 (+0.5, +3.4) | +0.1 |
| 2-9 | −0.9 to +1.8 | −0.8 to +1.8 | −1.4 to +0.8 | −1.6 to +1.0 |
| 10 (best) | **−2.7 (−3.8, −1.4)** | **−2.0 (−3.0, −0.6)** | **−2.5 (−4.0, −1.1)** | **−1.4 (−2.5, −0.2)** |

Reading: (1) every system credits the best tenth with more wins than they won. The size is 1-4 wins, and the intervals exclude zero in 7 of 8 system-era cells. (2) Below the top tenth there is no steady trend: tenths 2-9 scatter inside about ±2 wins. (3) After 2015 ours is the worst at the top. B-R and FanGraphs are flatter, and ours is the only one with a clearly negative overall slope (v2 −0.088 per predicted win, −0.13 to −0.05).

Slopes of residual A on the system's own prediction (per win; `results/quality_slopes.csv`):

| system | 1998-2014 | 2015-2025 |
|---|---|---|
| v1 | −0.042 (−0.078, −0.008) | −0.109 (−0.152, −0.065) |
| v2 | −0.009 (−0.044, +0.025) | −0.088 (−0.129, −0.045) |
| B-R published | −0.059 (−0.097, −0.020) | −0.020 (−0.069, +0.030) |
| FanGraphs second-hand | +0.001 (−0.041, +0.044) | −0.036 (−0.090, +0.014) |

**Size, not sign.** The typical miss (RMS) by tenth is flat. v2 runs 3.7-5.1 wins in 1998-2014 and 4.2-6.0 in 2015-2025, with only the top tenth after 2015 standing out (6.0). B-R runs 4.1-6.2. **So discrepancies are not more *common* for bad or for good teams. They lean one way at the top.**

**Against neutral expected wins (residual E).** Every system's E_N2x slope is negative. v2 is −0.053 / −0.081; v1 −0.079 / −0.101; B-R −0.117 / −0.042; FanGraphs −0.064 / −0.048. That is because the BaseRuns target compresses team differences by about 6% relative to real runs [read: agents/win-curve/RESULT.md], not because of the systems. Against N0 (Pythag on real runs), v2's slope is −0.018 (−0.043, +0.006) and −0.036 (−0.060, −0.013).

**By neutral expected wins (N2x tenths).** The residual A slope is v2 −0.015 / −0.090, B-R +0.005 / +0.018, FanGraphs +0.071 / +0.017. The same picture: ours tilts after 2015, the sites do not.

**By actual wins: regression to the mean is built in.** A team that won a lot was partly lucky, so its actual wins sit above any honest prediction by selection. With the residual unrelated to quality, the built-in slope is var(residual)/var(actual wins). I computed it analytically, by permuting each system's residuals across team-seasons, and with a pure game-luck binomial draw:

| system | era | observed slope | built-in (permutation) | built-in (analytic) | observed top−bottom tenth | built-in top−bottom |
|---|---|---|---|---|---|---|
| v2 | 1998-2014 | +0.139 | +0.145 | +0.147 | +5.9 | +6.5 |
| v2 | 2015-2025 | +0.053 | +0.123 | +0.145 | +3.0 | +6.2 |
| B-R | 1998-2014 | +0.141 | +0.177 | +0.195 | +6.4 | +8.2 |
| B-R | 2015-2025 | +0.124 | +0.137 | +0.142 | +5.8 | +6.6 |
| FanGraphs | 1998-2014 | +0.195 | +0.194 | +0.194 | +8.7 | +8.6 |
| FanGraphs | 2015-2025 | +0.131 | +0.153 | +0.164 | +5.6 | +7.5 |

Binned by actual wins, the winners seem to "beat their WAR" by 3-9 wins, top tenth against bottom. Chance alone makes 6-8 of that. The observed gap is at or below the built-in gap for every system, which is the over-credit of the top again, seen from the other side. The binomial game-luck draw gives an even larger built-in effect (v2 +0.25 / +0.18). It is the wrong null, because predicted wins already contain the luck in each team's own runs, so the leftover luck is smaller than pure win-loss chance.

2020 (30 teams, flagged): v2 slope −0.14 and B-R −0.24 on own prediction. Too few teams to read.

### 2. Other axes

Each axis is cut into thirds inside each era (binary for contender and league). Cells are top third minus bottom third of residual A, after removing each system's own quality tilt (residual regressed on its own prediction within the era). Raw numbers are in `results/axes.csv`. I ran 11 axes × 10 systems × 3 residuals × raw and quality-removed × 2 eras = 1,320 cells. About 32% have intervals excluding zero, many of them the same effect counted several times. I call an effect real only when it repeats in both eras.

| axis (top − bottom third) | v2 1998-2014 | v2 2015-2025 | B-R 1998-2014 | B-R 2015-2025 | FanGraphs 1998-2014 | FanGraphs 2015-2025 |
|---|---|---|---|---|---|---|
| contender on 31 July (yes − no) | +2.7 (+1.9, +3.4) | +2.4 (+1.4, +3.3) | +3.5 | +2.4 | +3.6 | +2.6 |
| buyer (net arrivals) | +1.9 (+1.0, +2.8) | +1.4 (+0.2, +2.8) | +2.6 | +1.1 (−0.1, +2.4) | +2.6 | +2.8 |
| roster age | +0.8 (−0.1, +1.8) | +0.6 (−0.6, +2.0) | +1.5 (+0.2, +2.5) | +0.0 | +0.9 | +1.4 (−0.3, +2.9) |
| league run environment | +0.0 | +0.0 | +0.0 | +0.1 | −0.0 | −0.2 |
| park factor | −1.1 (−2.0, −0.2) | −0.1 (−1.5, +1.3) | −2.0 (−3.0, −1.1) | −0.7 | −0.1 | +0.6 |
| pitching-heavy (pitching − offence runs) | +0.5 (−0.4, +1.5) | +1.0 (−0.3, +2.3) | −0.8 | +1.3 (−0.0, +2.7) | **+2.4 (+1.3, +3.4)** | **+3.3 (+1.6, +5.1)** |
| defence-heavy | +0.1 (−0.7, +1.0) | −0.5 (−1.7, +0.7) | +0.7 | +1.1 (−0.1, +2.3) | **+1.2 (+0.2, +2.3)** | **+2.7 (+1.1, +4.4)** |
| bullpen share of outs | −0.8 (−1.8, +0.1) | +0.0 | −0.6 | +0.4 | −1.3 (−2.4, −0.1) | +0.6 |
| home-run share of runs | +0.7 (−0.3, +1.6) | −0.1 | +1.2 (+0.0, +2.3) | −0.5 | −0.0 | −1.6 (−3.2, −0.0) |
| star concentration (top 3 share) | +0.2 | −0.2 | +0.0 | −0.5 | −0.9 (−1.8, +0.1) | **−2.0 (−3.6, −0.4)** |
| league (AL − NL) | −1.3 (−2.1, −0.5) | −0.3 (−1.4, +0.7) | **−5.1 (−5.9, −4.3)** | **−2.2 (−3.2, −1.1)** | +0.4 | +0.1 |

Axis definitions are in the `axes.py` header. In short: the contender line is the k-th best record in the league on 31 July, ignoring divisions (4 spots to 2011, 5 to 2021, 6 from 2022), and a contender is within 5 games of it. **Buyer** = v2 WAR earned with this team by mid-season arrivals, minus v2 WAR its mid-season departures earned elsewhere after leaving. That second part only sorts teams. It is never counted toward this team (owner's traded-player rule).

**Contenders and buyers: selection, not value.** Contender status on 31 July is set by wins through 31 July, which include luck: the same trap as binning by actual wins. So I split each season at 31 July, using v2 WAR per team-game (`games.py`; season sums match the team table to 3e-14). With quality removed inside each part, contender minus not was +4.0 (+3.1, +4.8) / +3.8 (+2.7, +5.0) **before** the deadline. **After** it, +1.0 (−0.2, +2.2) / +0.8 (−1.1, +2.5). Buyers after the deadline: +0.8 (−0.8, +2.3) / +1.1 (−1.1, +3.3). What is left (about 1 win per 162, so about 0.4 real wins over the last two months) is not significant. It is a weak lead for effort, or for new arrivals worth more than their stint credit, at most.

**Site-specific patterns, not general ones.** FanGraphs under-credits pitching-heavy and defence-heavy teams in both eras: real wins come in above FanGraphs' total for them. That fits FIP-based pitching plus a separate fielding number, which do not add up to the team's runs allowed [memory: FanGraphs pitching WAR is FIP-based]. full-season found FanGraphs' design leaks about 28 runs per team-season [read: agents/full-season/RESULT.md]. v2 shows no such pattern, as a conserving split should. B-R's league tilt (AL teams over-credited by 5 wins through 2014) is the per-league replacement level full-season found (F8) [read: agents/full-season/RESULT.md]. Ours shows a smaller AL−NL gap in 1998-2014 (−1.3, interval −2.1 to −0.5). Part of the AL's real interleague edge may be missing from our neutral terms [read: agents/adv-fullseason/RESULT.md, FS-F8b]. The park-factor tilt in 1998-2014 (hitters' parks win 1-2 fewer than credited, in B-R and ours) fades after 2015.

**Payroll: not done.** The assignment allowed one download of the Chadwick baseballdatabank Salaries.csv. Its public raw path (master/core, master/contrib, main/core, and one tagged path) returns 404, and the API listing is not open to this session. I stopped there, as the rule says.

### 3. Is the pattern WAR in general?

Yes for the top tenth. All three systems over-credit it in 1998-2014, by 1.4 to 2.5 wins. After 2015 the sites' top-tenth gap shrinks (−1.1, −1.4) and ours grows (−3.4). The overall slope is a different story. B-R's 1998-2014 slope (−0.059) mostly comes from its league tilt: subtracting league means gives +0.013, and its top tenth goes from −2.5 to −1.0. Ours after 2015 is the drift: our runs-to-wins step does not follow the post-2015 fall in wins per run [read: agents/r2-drift/RESULT.md, agents/adv-wincurve/RESULT.md]. So "compression of real wins relative to run value" is a shared feature of WAR at the very top, and an extra, era-specific feature of ours.

### 4. Known causes, one at a time, and what is left

**Part A, v1 → v2 ladder** (slope change per win, paired bootstrap):

| step | 1998-2014 slope | change | 2015-2025 slope | change |
|---|---|---|---|---|
| v1 | −0.042 | | −0.109 | |
| + double plays booked once | −0.031 | +0.011 (+0.007, +0.015) | −0.098 | +0.011 (+0.007, +0.015) |
| + replacement per team-game (the fix of replacement per plate appearance) | +0.016 | +0.046 (+0.041, +0.052) | −0.066 | +0.032 (+0.028, +0.037) |
| + structural runs-to-wins (replaces v1's fitted 0.93 scale with the counted half-inning term, about 0.953) | −0.009 | −0.024 | −0.088 | −0.022 |

The last step makes the slope worse, because it replaces a fitted 7% shrink with a counted 4.7% one. Measured on its own, the half-inning baseline helps a lot: v2 without it is −0.065 / −0.131, and with it −0.009 / −0.088. Good teams pitch more half innings than they bat (mostly the home ninth they skip), and a per-PA baseline over-credits them for it [read: agents/win-curve/RESULT.md].

**Part B, causes removed from v2 one at a time.** Each variant's wins per run is refitted on 1998-2014 real wins, one constant per variant. Removing runs changes what a win costs, so a cause must not be judged at the old price. Without the refit, removing garbage-time runs over-corrects (slope +0.16 held out). The refitted constant is 1.21 for every variant that drops decided-state runs, against 0.99 for v2 itself. Held-out numbers (2015-2025):

| cause removed | slope (v2 refitted: −0.080) | change [interval] | share of slope | top tenth (v2 refitted −3.16) |
|---|---|---|---|---|
| garbage time (runs while win expectancy ≥.95 or ≤.05; actual runs stand in for credited ones) | −0.043 | +0.037 (+0.017, +0.056) | 46% | −2.08 |
| position players pitching (subset of the above) | −0.070 | +0.010 (+0.006, +0.014) | 12% | −2.93 |
| Pythagorean curvature (straight line vs PythagenPat on v2's own runs) | −0.074 | +0.006 (+0.002, +0.010) | 7% | −2.92 |
| team's own run environment | −0.081 | −0.001 (−0.009, +0.005) | −2% | −3.38 |
| wins-per-run drift (r2-drift's results-free season shape factor) | −0.041 | +0.039 (+0.031, +0.047) | 48% | −2.39 |
| schedule term off | −0.098 | −0.018 (−0.025, −0.011) | −22% | −3.56 |
| **garbage time + curvature + run environment + drift** | **+0.013** | +0.093 (+0.067, +0.119) | 117% | **−1.09 (−2.42, +0.61)** |

The shares overlap (garbage time and the drift are partly the same thing: r2-drift found late big leads stopped shrinking after 2015 [read: agents/r2-drift/RESULT.md]), so they do not add. In the fit era (slope 0 by construction after the refit), the top tenth is −1.80 (−2.95, −0.32) for v2. After the four causes it is −1.18 (−2.36, −0.16), and the bottom tenth +1.6, so top minus bottom is −2.8 (−4.4, −0.8). **The remainder is a small over-spread at both extremes that the known causes do not remove: a candidate value source.**

The same causes move the sites too. Removing garbage time at the old price over-corrects B-R and FanGraphs as much as ours (slope change +0.20 to +0.27). Curvature moves them +0.010 to +0.019. Both act on any WAR that adds up run values.

**Theories for the remainder, ranked by how testable they are with data on hand:**

1. **One-win cap per game** (win value is concave in run margin; great teams pile their run differential into blowouts). Exact accounting with v2 WAR per team-game, residual A split by final margin (`results/margin_split.csv`), wins per team-season:

    | games | top tenth 1998-2014 | middle | bottom tenth | top tenth 2015-2025 | middle | bottom tenth |
    |---|---|---|---|---|---|---|
    | won by 5+ | −3.39 | −1.36 | −0.36 | −4.59 | −2.04 | −0.41 |
    | won by 1-4 | +17.51 | +18.14 | +17.29 | +17.10 | +18.00 | +15.49 |
    | lost by 1-4 | −16.18 | −17.53 | −18.11 | −16.16 | −17.19 | −17.74 |
    | lost by 5+ | +0.10 | +0.87 | +2.13 | +0.29 | +1.48 | +3.93 |

    The top tenth's gap to middle teams in blowout wins (−2.0 / −2.6) is about 97% / 71% of its total gap to middle teams (−2.1 / −3.6; middle tenths average +0.2 / +0.3). The bottom tenth's blowout losses mirror it (+1.3 / +2.5 relative to middle teams). Close games net about the same for every group. As a team trait, "excess margin" (signed runs beyond a 4-run margin, summed over games), fitted on 1998-2014, moves the held-out slope +0.037 (+0.035, +0.039) and cuts the typical miss from 4.90 to 4.77. But the margin's sign is the game's result, so this trait leaks wins and is not a luck-free fix. **Status: supported as a description of where the gap sits. What would fix it is a game-level (win-capped) conversion, which brings in results; that is the owner's call between reflective and luck-stripped.**
2. **Late-season easing** (clinched teams resting, September call-ups) and **deadline selling**. Residual by month (`results/month_split.csv`): the top tenth's over-credit is spread over every month (2015-2025 per 162: April −6.0, May −3.3, June −5.7, July −2.9, August −1.9, September −0.8). Bad teams are not over-credited after the deadline either: 2015-2025 bottom tenth, July +4.2, August +2.0, September +3.4. They win *more* than credited late, against the "sellers fade" story. **Refuted.**
3. **Lumpy scoring as a team trait** (results-free: variance over mean of runs scored and allowed per game, times quality). Odd/even reliability r 0.05, so it is chance. Held-out slope change −0.002. **Refuted.** The lumpiness that matters is league-wide and is already in the drift factor.
4. **Bullpen leverage deployment** (better relievers in bigger spots; a manager choice). For each plate appearance: (leverage index − 1) × the pitcher's season pitching credit per batter faced (v2, this stint), summed per team and centred on the league-season mean. SD 1.0 wins per 162. Correlation with residual A: 0.32 / 0.28 (quality removed 0.32 / 0.23). Variance share: 10% (6-15%) / 8% (3-14%). Coefficient 1.49 / 1.33 wins per credited win. The typical miss falls 4.46 → 4.25 and 4.90 → 4.71. It is nearly unrelated to quality (corr 0.04 / −0.25), so it does not explain the top-tenth pattern. But it is the largest *uncredited team-level* lead found here. It correlates less with B-R's and FanGraphs' residuals (0.21 / 0.10 and 0.23 / 0.09), as expected if their reliever leverage adjustments already capture part of it [memory: both sites scale reliever value by leverage]. Year-to-year r 0.15 (same franchise code). **Status: supported as a lead.** Under conservation, crediting it changes team totals, because it is win value that run totals do not count. Inside the team it would be split between the relievers (as leverage-weighted credit) and the manager (deployment), which needs a player-level test (does a reliever's leverage credit follow him to a new team, or stay with the manager?).
5. Not tested here: stars on great teams producing runs worth less (this is theory 1 at player level), depth beating stars (the star-concentration axis found nothing for v2), payroll (blocked).

### Panel for the report

| tenth of own predicted wins | ours v2 2015-25 | B-R 2015-25 | FanGraphs 2015-23 | ours v2 1998-2014 | B-R 1998-2014 | FanGraphs 1998-2014 |
|---|---|---|---|---|---|---|
| 1 (worst) | +1.3 | −0.4 | −0.4 | +0.9 | +2.2 | +0.1 |
| 2 | +0.2 | +0.1 | +0.4 | −0.7 | +0.8 | +0.3 |
| 3 | +1.9 | +1.0 | +0.9 | −0.1 | −1.4 | −1.6 |
| 4 | +0.9 | +0.1 | −1.4 | −0.8 | −0.3 | −0.0 |
| 5 | −0.3 | +0.3 | +1.6 | −0.8 | +0.8 | +0.4 |
| 6 | +1.2 | +0.3 | +0.8 | +0.6 | −0.2 | −0.1 |
| 7 | −0.3 | +0.7 | +0.4 | −0.0 | +0.7 | +0.5 |
| 8 | −0.4 | +0.6 | +0.5 | +1.8 | +0.1 | +1.0 |
| 9 | −1.1 | −1.1 | −2.1 | +1.0 | +0.3 | +0.5 |
| 10 (best) | **−3.4** | −1.1 | **−1.4** | **−2.0** | **−2.5** | **−1.4** |

Cells: mean actual minus predicted wins; bold where the 95% interval excludes zero.

Reading: misses are about the same size at every level of team quality, but every WAR credits the very best teams with 1-3 more wins than they won. Ours has been the worst after 2015 because it ignores the league-wide fall in wins per run. Most of the gap sits in the best teams' blowout wins: a win counts once, but run credit keeps piling up. Garbage-time runs and the wins-per-run drift remove most of it; a small over-spread of the extremes is left.

| theory | residual it targets | data used | share explained (interval) | status |
|---|---|---|---|---|
| garbage-time runs (credit for runs after the game was decided) | top-tenth over-credit, slope | Retrosheet play-by-play win expectancy | 46% of held-out slope (22-70%) | supported |
| wins-per-run drift (league-wide) | post-2015 slope | per-game run distributions (no results) | 48% (38-58%) | supported |
| Pythagorean curvature | slope | team runs | 7% (3-12%) | small |
| one-win cap per game | top and bottom tenths | v2 WAR per team-game, final margins | about 97% / 71% of the top tenth's gap to middle teams sits in blowout wins | supported (descriptive; any fix uses results) |
| late-season easing, deadline selling | top / bottom tenths by month | team-game WAR by date | 0 | refuted |
| deadline contenders / buyers | contender, buyer axes | standings on 31 July | pre-deadline +4 wins is selection; post +0.9 (−0.2, +2.2) | refuted as value |
| lumpy scoring as a team trait | slope | runs per game | 0 (odd/even r 0.05) | refuted |
| bullpen leverage deployment | residual A overall (not quality) | leverage index, v2 pitcher credit | 10% (6-15%) / 8% (3-14%) of residual A variance | supported as a lead |

### Considered and rejected

Half-season (other-half) tests: not used, per the owner's ruling. The odd/even game reliability numbers above only check whether a team trait is real at all. They are not evidence about who gets credit.

### Variants tried (multiple comparisons)

10 systems × 3 residuals × 3 binnings × 2 eras for the quality tables. 1,320 axis cells. 7 known-cause adjustments, each at the old price and refitted, plus one cumulative chain. 6 theory tests: margin split, excess-margin trait, dispersion, month split, deadline split, deployment. The first version of the deployment test was dropped as circular: it weighted each play's own run value by leverage, which is close to win probability added itself (correlation with residual A 0.75, year-to-year 0.12). It was replaced by the version that weights each pitcher's season rate, not the play's outcome. Payroll was blocked.

## Threats

- **Proxy runs.** Garbage-time removal uses actual runs in decided states as a stand-in for credited (linear-weight) runs. Decided states come from the win-expectancy model, which uses the score, not the final result, but they still lean on the game state, so they are not luck-free. The refitted price (1.21) is fitted on 1998-2014 real wins.
- **Refit by construction.** After the one-constant refit, fit-era slopes are zero by construction. Only held-out slopes and fit-era tenth shapes (top and bottom) are evidence.
- **Leakage in the margin trait.** The excess-margin trait carries the game result through the sign of the margin. Its held-out gain is an upper bound on what a luck-free fix could do.
- **Deployment circularity.** A reliever's season rate includes the high-leverage plate appearances being weighted, and managers move relievers who are pitching well into bigger spots during the season. Both inflate the correlation. The coefficient above 1 (1.3-1.5) points the same way. Year-to-year 0.15 is modest.
- **Contender line.** Ignoring divisions misclassifies some teams near the line. The selection conclusion does not depend on that.
- **Site numbers.** B-R and FanGraphs are scored on their own .294 scale from per-stint rows. The FanGraphs file is second-hand and ends in 2023. Neither is ever used as a yardstick here, only as competitors.
- **Multiple comparisons.** Many axis cells; only effects repeated in both eras are reported as real. The 32% of cells with intervals excluding zero are heavily overlapping.
- **Decile noise.** About 30-51 team-seasons per tenth. Single-tenth intervals are wide (±1.5-2 wins).

## Next

- **Test the one-win cap at player level.** Do stars on great teams get credit for runs scored in blowouts? Share each player's credit by game margin and check whether a per-game win cap moves credit between players (conserving inside the team) in a way that follows a player who changes teams.
- **Deployment as manager value.** Split the deployment term into the reliever part (does it follow him to a new team?) and the manager part (does it follow the manager across teams? `biodata.zip` holds managers0.csv). This is the "manager WAR" the owner asked about, and it must come out of the pitchers' leverage credit.
- **Remainder at the extremes** (−1.2 top, +1.6 bottom in 1998-2014 after known causes). Next candidates: opponent-quality mix inside the schedule term (great teams play weaker opponents, and bad teams stronger ones) and how they used position players in blowouts.
- **Payroll**: needs another public salary source. None was tried here.

Code (run from the worktree root, in order): `build.py`, `quality.py`, `axes.py`, `games.py`, `causes.py`, `panel.py`. Outputs: `results/`. Per-team sums of published WAR stay in `scratch/` and are never committed.
