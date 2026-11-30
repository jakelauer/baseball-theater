# Adversarial check of: series-pitchers

## Summary (max 250 words; the lead reads this first)

I rebuilt the key numbers from raw Retrosheet with my own code (own pitch counter, own series definition, own fixed-effect sweep, own clustering). I did not use adv-drain's event table that series-pitchers reused.

- **Raw answer: confirmed exactly.** Series level, opposing pitcher appearances per game against series win%: r = +0.048; distinct pitchers per game +0.140; season level +0.203. Same values by era to the third decimal.
- **The sign flip: confirmed.** Game level r = +0.058. Holding the game's own runs fixed, it becomes −0.20 (theirs −0.19).
- **Cross-game null: confirmed, and it is not over-controlled.** Per 10 extra opposing bullpen pitches yesterday, in the same series, the change in win probability is −0.02 points (−0.18, +0.15) with their kind of controls. It is −0.08 with fixed effects only. With no fixed effects and team quality taken only from games outside the series, it is +0.05 (−0.08, +0.19). Runs: −0.008 (−0.017, +0.002).
- **Cleaner sources of variation agree.** A starter who left early without being shelled (about a quarter of the main design's power): −0.17 points per 10 pitches, se 0.24. Extra innings yesterday: runs −0.010 per 10 pitches, se 0.014.
- **Power: confirmed.** Smallest detectable effect at 80% is 0.19 to 0.24 points per 10 pitches.
- **Manager rides the starter: confirmed** (+0.114 batters per 10). But in my rebuild the runs it costs off the starter (+0.004) are not distinguishable from zero.
- **Late-inning lead: survives my check, still a lead.** It holds in 2015-2025, and innings 1-6 show nothing.
- **Hitter conversion: confirmed** (about 0.2 to 0.3 runs detectable). One wording flaw: the hypothetical credit must not be "added back" to the opposing relievers.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| P1 raw series correlation (+0.05 appearances, +0.14 distinct, season +0.20) | **confirmed** | mine +0.048 (0.038, 0.059), +0.140 (0.131, 0.151), season +0.203 (0.139, 0.267); era values match to 3 decimals |
| P2 sign flips once the game's own runs are held fixed (r −0.19) | **confirmed** | mine −0.204 with own runs as categories, −0.157 with a linear control; negative in every era (2023-25 −0.239) |
| P3a cross-game win effect, −0.07 points per 10 pitches (−0.24, +0.10) | **confirmed** | mine −0.02 (−0.18, +0.15) with earlier-game controls, −0.08 (−0.22, +0.05) fixed effects only |
| P3a is not an over-control artefact | **confirmed** | no fixed effects, quality from games outside the series: +0.05 (−0.08, +0.19); adding margins: 0.00 (−0.16, +0.16). Only raw team quality gives a positive (+0.36), which is confounding |
| P3a "test era excludes zero on the wrong side" | **weakened** | mine, test era, yesterday: −0.08 (−0.33, +0.18); not robust to specification |
| P3b runs, −0.006 per 10 (−0.014, +0.003) | **confirmed** | mine −0.008 (−0.017, +0.002) |
| Cleaner variation: early, non-blowout starter exit yesterday | **new, agrees with null** | 918 rows, +68 bullpen pitches; win −0.17 points per 10 pitches (se 0.24); low power |
| P3j extra innings shock, +0.011 runs per 10 (−0.017, +0.043) | **confirmed as null** | mine −0.010 per 10 (se 0.014); opposite sign, both span zero |
| Power: 0.2 points per 10 pitches detectable | **confirmed** | mine 0.19 to 0.24 points (MDE80 = 2.8 × se) |
| P3h manager rides the starter, +0.117 batters per 10 | **confirmed** | mine +0.114 (0.100, 0.129); fit +0.113, test +0.114, 2023-25 +0.092 (0.047, 0.136) |
| P3i runs off the starter +0.009 (0.003, 0.015); off the pen −0.012; a wash | **weakened (the starter part)** | mine starter +0.004 (−0.002, +0.010); pen −0.011 (−0.018, −0.005); net is still a wash |
| P3e late-inning lead, +0.011 runs in innings 7+ per earlier relief appearance | **survives as a lead** | mine +0.013 (0.003, 0.023); test era +0.020 (0.004, 0.036); innings 1-6 placebo −0.003 (−0.018, +0.013); total runs +0.010 to +0.016 depending on controls; wins 0 |
| P4 conversion: 0.3 runs detectable for the most patient hitter | **confirmed** | most extra pitches by a qualified hitter: 306 to 475 a season (2005-2025); mine gives 0.23 runs detectable |
| P4 conservation wording ("added back to the opposing relievers") | **weakened (wording only)** | the defense's runs-allowed debit must stay with the defense; no number depends on it |

## Details

### What I rebuilt, and how it differs from theirs

- `build.py`: reads raw `retrosheet/<year>plays.zip`, regular season only. It counts pitches as the letters in the pitch string that are real pitches (B C F H I K L M O P Q R S T U V X Y), on plate-appearance-ending rows. Missing strings (about 6% of 1998 PAs) get that season's mean. The starter is the first pitcher in the game for each team. My total is 132,972 team-games, the same as theirs.
- **Series**: the team's own schedule ordered by date and game number. A new series starts when the opponent or the park changes, or after more than 3 days (theirs: 4). I also got 43,184 series. The gap rule never binds between 3 and 4 days.
- **Cross-game model** (`check.py`): rows are games 2+ of a series whose previous game was yesterday or earlier the same day (87,384 rows, 66.6% of team-games). The regressor is the opponent's bullpen pitches in the previous game against this team (mean 53.5, sd 29.6). My controls are deliberately fewer and different: home; game number; my own bullpen pitches yesterday; a doubleheader flag. The "margin" spec adds yesterday's margin, total runs and extra innings. Fixed effects are team-season and opponent-season, swept by alternating projections. Standard errors are analytic and cluster-robust by matchup-season (all games between the two clubs that season, both rows). A home-team-season clustering gives the same se.
- Not rebuilt: their lineup-patience ladder (4c), the next-opponent test (P3g), the close/blowout split, and the cumulative-lag weighting.

### 1. Raw correlations (mine next to theirs)

| measure | era | mine | theirs |
| --- | --- | --- | --- |
| appearances per game vs series win% | all (no 2020) | +0.048 (0.038, 0.059) | +0.048 (0.039, 0.057) |
| | 1998-2014 / 2015-25 / 2023-25 | +0.066 / +0.025 / −0.013 | +0.066 / +0.025 / −0.013 |
| distinct per game | all | +0.140 (0.131, 0.151) | +0.140 (0.130, 0.151) |
| | 1998-2014 / 2015-25 / 2023-25 | +0.162 / +0.132 / +0.111 | +0.162 / +0.132 / +0.111 |
| season level, league-season mean removed | all / fit / test / 2023-25 | +0.203 / +0.159 / +0.290 / +0.395 | +0.203 / +0.159 / +0.291 / +0.395 |
| game level r(appearances, win) | all | +0.058 | +0.058 |
| same, own runs held fixed | all / fit / test / 2023-25 | −0.204 / −0.205 / −0.203 / −0.239 (categories); −0.157 (linear) | −0.188 |

The sign flip does not depend on how runs are held fixed. The exact match also shows that their reuse of adv-drain's table did not distort pitcher counts.

### 2. Cross-game estimate: attacking the null

Win probability per 10 opposing bullpen pitches yesterday, same series (×100 = points):

| spec | all (no 2020) | 1998-2014 | 2015-2025 | 2023-25 |
| --- | --- | --- | --- | --- |
| fixed effects only | −0.0008 (−0.0022, +0.0005) | −0.0006 | −0.0013 | −0.0008 |
| + yesterday's margin, total, extras | −0.0002 (−0.0018, +0.0015) | +0.0002 | −0.0008 (−0.0033, +0.0018) | +0.0006 |
| + opposing starter's batters faced yesterday | +0.0012 (−0.0011, +0.0035) | +0.0010 | +0.0016 | +0.0055 (−0.0017, +0.0127) |
| no fixed effects, quality from games outside the series | +0.0005 (−0.0008, +0.0019) | +0.0009 | −0.0000 | +0.0007 |
| no fixed effects, no quality control | +0.0036 (+0.0023, +0.0049) | +0.0036 | +0.0035 | +0.0046 |
| theirs (M1, in-series yesterday) | −0.0007 (−0.0024, +0.0010) | | | |

**Over-control? No.** The positive raw slope (+0.36 points) is team quality: good lineups drain pens and win. It disappears whether quality comes from fixed effects or from leave-the-series-out season rates, and with or without the earlier-game margins. The margin controls move the estimate by under 0.1 point. The fixed effects contain game k's own result (one game in about 162), which is negligible here, and the leave-out version agrees.

**Endogeneity toward zero?** The worry is that drained pens follow blowouts, in which the best relievers rested. Holding the starter's length yesterday fixed separates "pen worked because the starter got knocked out" from "pen worked anyway". It nudges the estimate up to +0.12 points (−0.11, +0.35), still null. Next, a cleaner shock: the opposing starter faced 9 or fewer batters and no more than one run scored while he pitched (injury, ejection or rain-like exits, not knockouts). There are 918 such rows, adding +68 bullpen pitches. Reduced form on win: −1.2 points (−4.3, +2.0). That implies −0.17 points per 10 pitches (se 0.24). Runs: −0.10 per 10 (se 0.15). This design has a quarter of the power of the main one, but it carries no blowout selection, and it does not point positive either.

**Extra innings** (both pens drained, +30 opposing bullpen pitches, 7,378 rows, close-game control): runs today −0.029 (−0.108, +0.050), so −0.010 runs per 10 pitches (se 0.014). Theirs was +0.011 (−0.017, +0.043). Both are null, with opposite point signs.

**Runs** per 10 pitches yesterday: −0.0075 (−0.0171, +0.0022), against their −0.006 (−0.014, +0.003). Innings 7+ +0.004 (−0.001, +0.009). An oddity: innings 1-6 −0.012 (−0.020, −0.003) in the margin spec, which fits the starter staying in longer (below).

**Power**: MDE80 for win per 10 yesterday is 0.0019 to 0.0024 (their 0.0023), and for runs 0.011 to 0.014 (their 0.013). Confirmed.

**Wrong-side significance**: their test-era weighted-lag win interval excluded zero on the negative side. My yesterday-only test-era estimates span zero in both specs. Read it as noise, not as evidence that draining hurts.

### 3. Manager offset and the late-inning lead

- Opposing starter's batters faced today per 10 bullpen pitches yesterday: **+0.114 (0.100, 0.129)**, against their +0.117. Steady by era: fit +0.113, test +0.114, 2023-25 +0.092 (0.047, 0.136), slightly smaller under the pitch clock. Confirmed.
- Runs while that starter pitched: +0.004 (−0.002, +0.010), against their +0.009 (0.003, 0.015). Runs while the pen pitched: −0.011 (−0.018, −0.005), against their −0.012. The "wash" stands. Their claim that the extra batters cost runs off the starter does not reach significance in my rebuild. I count runs scored on plays while each pitcher was in, which differs from charged runs at the handoff. This is a definitional difference: I did not chase it.
- Late-inning lead. Per opposing relief appearance in earlier games of the series, controlling the cumulative margin:

| outcome | all, pitches held | all, pitches not held | 2015-25 held | 2023-25 not held |
| --- | --- | --- | --- | --- |
| runs, innings 7+ | +0.013 (0.003, 0.023) | +0.015 (0.008, 0.022) | +0.020 (0.004, 0.036) | +0.032 (0.007, 0.057) |
| runs, innings 1-6 (placebo) | −0.003 (−0.018, +0.013) | +0.001 (−0.010, +0.012) | −0.003 | +0.015 |
| total runs | +0.010 (−0.009, +0.028) | +0.016 (0.003, 0.029) | +0.017 | +0.047 (0.003, 0.090) |
| win | −0.0004 | −0.0010 | +0.0001 | −0.0005 |

  So the lead is not just one lucky look among about 20. It replicates in held-out seasons with independent code, and the early-innings placebo is flat, which argues against a run-environment artefact. It remains a lead and not a finding, for three reasons. (a) Their selection was post hoc. (b) A bullpen that is bad at the moment (injuries, call-ups) both uses more arms and gives up more late runs the next day, so form carry-over is not excluded. (c) Wins do not move. Their summary line "total runs do not move" depends on the controls: without their earlier-total-runs control, my total runs are positive when pitches are not held.

### 4. Conversion to a hitter

- Most extra pitches seen by a qualified hitter (≥ 502 PA) above league P/PA: 475 (2005), 376 (2015), 466 (2019), 306 (2023), 358 (2024), 357 (2025) (`hitter.py`). Their "+350" is right for today.
- About 32-42% of a top hitter's PAs come against relievers. So only about 110-150 of his extra pitches land directly on the bullpen. Their "about 250 on the bullpen" uses the lineup-level ratio (+3.0 seen → +2.3 bullpen), which includes the earlier hook of the starter. That is a reasonable upper figure, not a measured one for single hitters.
- Detectable at 80%, through yesterday's lag only: 250 × 0.666 × 0.00138 runs per pitch = **0.23 runs a season** (using 140 direct pitches: 0.13). Their "0.3 runs" is confirmed in size. The 95% upper bound of my point estimate is +0.0002 runs per pitch, which is under 0.04 runs a season.
- **Conservation.** Their text says a share of the runs would be "taken out of the teammates who drove those runs in and added back to the opposing relievers". The first half is right, because the offensive side stays conserved. The second half is wrong in a two-sided ledger. The opposing team still allowed those runs, so the defensive debit must stay on that team's pitchers and fielders. It can be re-split among them (for example toward the arms whose earlier work caused the fatigue), but it cannot be lifted off them. No number depends on this, because the measured transfer is zero.

## Threats

- **Shared raw source.** My rebuild uses the same Retrosheet files. A Retrosheet-level error (a wrong pitch string) would hit both of us. My parsing, series, models and clustering are independent.
- **I re-ran only part of it.** I did not rebuild the next-opponent test, the lineup-patience ladder, or the close/blowout split. They are graded "could not check" by omission.
- **Specification forking on my side too.** I ran about 60 term-outcome-era cells. My one "significant" cross-game cell (innings 1-6 runs falling, margin spec) should be read with that in mind.
- **Rank-deficient era fits.** A few era subsets raised a numerical warning (a near-constant control within the fixed effects). The coefficient of interest and its se were finite and match neighbours. I did not drop the column.
- **Stability assumption** (owner rule): the cross-game design applies what a bullpen actually threw yesterday to today's game. It assumes the clubs are otherwise the same club today after controls. It carries no player rate across games.
- **The shock designs are low power.** The early-exit shock rules out only effects above about +0.3 points per 10 pitches (upper end of its 95% interval).

## Next

1. Tell the owner the cross-game answer plainly. Making the other team use more pitchers or throw more bullpen pitches earlier in a series does not measurably raise your chance of winning later games. The bound is about 0.2 points of win probability per 10 bullpen pitches, under 0.1 wins a team-season, and under a third of a run for the most patient hitter. The raw positive correlation is real, but it comes from scoring and team quality.
2. Test the late-inning lead with Statcast reliever velocity on back-to-back days (2021-2025). That needs no run outcome, so it sidesteps form carry-over.
3. Reconcile the runs-off-the-starter split (charged runs against runs while in) if anyone wants to quote it.
4. Fix the conservation sentence in their RESULT.md before it reaches the final report.
