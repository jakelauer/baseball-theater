# Adversarial check of count-ledger and umpire
## Summary (max 250 words; the lead reads this first)

I re-wrote the parsers and tests from scratch (own pitch-string state machine, own run weights, own estimators) and re-ran the key numbers. Most headline numbers **replicate**. Three claims need a haircut.

- **Replicates:** the ledger identity (error 1e-16); battle vs last-pitch repeatability for movers and stayers (mine 0.77/0.30 hitters, 0.69/0.21 pitchers, theirs 0.76/0.30, 0.67/0.21); umpire year-to-year r (mine 0.55, theirs 0.60, intervals overlap); schedule SDs (hitter 0.137 vs 0.126, starter 0.391 vs 0.393, team differential 0.182 vs 0.19).
- **Weakened: "the battle travels, the last pitch does not" is not new.** Strikeout rate repeats for movers at 0.83, K minus BB at 0.78, as high as the battle (0.77). A regression of the battle on K, BB and first-pitch swing already explains 68% (hitters) and 72% (pitchers) of it. A *residual* battle still travels (movers 0.48 / 0.44), so something is left, but it is the smaller part.
- **Weakened: pitcher gain.** A plain model (run value + K rate + BB rate) beats battle+last for pitchers (14.60 vs 14.71 runs per 600 PA). The hitter gain holds (14.77 vs 14.92).
- **Weakened: catcher movers.** My independent same-pitcher estimator gives movers 0.12 (test era, 79 movers) to 0.43 (strict playing-time cut, 31 movers) against stayers 0.34 to 0.40. Their 0.54 holds only on the high-playing-time cut.
- **Flag resolved:** my code ranks the same two catchers first and last, so it is the design, not a bug. Against Savant 2025 framing, r = 0.29 across 48 catchers.

## Verdict table

| claim (target) | grade | evidence |
| --- | --- | --- |
| Count ledger telescopes exactly (count-ledger) | **confirmed** | 20,000 PAs of 2025, stepwise sum vs lw − V(0-0): max error 1.1e-16. Count values match theirs to 0.002 |
| Pitch-string parsing (count-ledger) | **confirmed** | Rebuilt count equals Retrosheet's count field in 99.99% of 2025 PAs |
| Battle repeats; last pitch does not (split and year-to-year) | **confirmed** | Movers: hitters battle 0.77 (0.71, 0.81), last 0.30 (0.15, 0.43); pitchers 0.69 (0.60, 0.77) and 0.21 (0.07, 0.38). Same as theirs to 0.02 |
| "The battle is the portable part" is a new finding | **weakened** | K rate movers 0.83, K−BB 0.78. Battle is 68–72% explained by K, BB, first-pitch swing. Residual battle still travels: movers 0.48 (0.37, 0.58) hitters, 0.44 (0.31, 0.56) pitchers, so about a third is extra |
| Splitting improves next-year error (hitters) | **confirmed** | 14.77 vs 14.92 (theirs −0.16; mine −0.15). Not matched by adding K and BB to the whole-PA value (14.94) |
| Splitting improves next-year error (pitchers) | **overturned for "better than a simple rival"** | whole + K + BB gives 14.60 (all) and 14.33 (movers); battle+last gives 14.71 and 14.74 |
| Catcher same-pitcher battle repeats (split-half 0.38–0.42) | **confirmed, weaker in test era** | Mine: fit 0.46, test 0.22. Placebo (shuffle catchers within pitcher-season): −0.03 and 0.05 |
| Catcher movers repeat as well as stayers | **weakened (threshold-dependent)** | Effective-weight cut 300/500/1000: movers fit 0.34/0.30/0.24, test 0.13/0.12/0.43; stayers 0.45/0.51/0.48 fit, 0.33/0.34/0.40 test. Only the strictest cut matches theirs |
| Flagged catcher result (top and bottom) | **resolved: design, not coding** | Mine ranks Contreras 1st and Kirk 48th of 48 (2025), with Savant framing ranks 22nd and 3rd |
| Pitch drain: swap makes teammates worse off (sign) | **confirmed, with a caveat** | First three PAs after a pull: −0.008, −0.003, −0.007 runs per PA (batter-adjusted, 2015-25). Pulled starters' 2nd and 3rd-last PAs: +0.090, +0.063. Selection makes the true gap larger, not smaller |
| Pitch drain step 1 (more pitches, earlier exit) and hangover null | **could not check** | Not re-run. See Next |
| Umpire called-strike trait: year-to-year r 0.60 | **confirmed (a little lower)** | Mine 0.546, umpire-clustered 95% (0.455, 0.641); 1,915 pairs, 176 umpires. Placebo −0.01 |
| True SD of umpire effect about 1.1 pp | **confirmed** | Mine 1.16 pp |
| Taken-pitch parsing | **confirmed** | 10.56M taken pitches, 224 umpires; league called-strike share 30.1 / 33.1 / 31.2% (1998/2014/2025) vs theirs 30.3 / 33.2 / 31.3 |
| Value of ball instead of strike 0.1437 runs | **confirmed** | Mine 0.132 (2015), 0.146 (2025) |
| Schedule SDs (0.13 hitter, 0.39 starter, 0.19 team differential) | **confirmed** | Mine 0.137, 0.391, 0.182 (route B, my own shrink) |
| Fixed-effects player test inconclusive | **could not check** | Not re-run |

## Details

All code is in this folder and runs from the worktree root: `ledger_check.py`, `build_pa.py`, `ledger_analysis.py`, `catcher_check.py`, `catcher_sens.py`, `catcher_vs_framing.py`, `framing_check.py`, `drain_sign.py`, `rv_ball_strike.py`, `ump_check.py`, `ump_analysis.py`, `ump_sched.py`. None of it uses the targets' code. I borrowed only the prior study's per-event run change (`dre`) from `events/*.parquet` and Retrosheet itself. My linear weights are my own class means (home run, triple, double, single, walk, hit by pitch, strikeout, reached on error, other out). The yardstick is never a WAR.

### A. Count ledger

**Identity.** Battle = V(count before last pitch) − V(0-0) and last = linear weight − V(count before last). The sum is the PA value minus V(0-0) *by definition*, so the exact identity is an algebra check, not a finding. I stepped through each pitch for 20,000 PAs (2025): max difference 1.1e-16. V by count agrees with theirs (my 0-1: −0.046, theirs −0.046; 3-0: +0.204 both).

**Reliability (my numbers; 95% interval bootstrapped over player pairs; ≥300 PA both years; mover = one team each year, different).**

| hitters | fit stay | fit mover | test stay | test mover |
| --- | --- | --- | --- | --- |
| battle | 0.77 | 0.70 | 0.73 | 0.77 (0.71, 0.81) |
| last pitch | 0.53 | 0.45 | 0.48 | 0.30 (0.15, 0.43) |
| whole PA | 0.60 | 0.51 | 0.53 | 0.37 (0.24, 0.50) |
| K rate | 0.86 | 0.85 | 0.83 | 0.83 (0.78, 0.88) |
| BB rate | 0.76 | 0.73 | 0.70 | 0.75 (0.68, 0.81) |
| first-pitch swing | 0.83 | 0.83 | 0.83 | 0.79 |
| K − BB | 0.79 | 0.75 | 0.77 | 0.78 |
| n pairs | 2160 | 450 | 1168 | 208 |

Pitchers (test): battle stay 0.64, mover 0.69 (0.60, 0.77); last pitch 0.38 and 0.21; K rate mover 0.68; K−BB 0.70; n 665 and 134. This matches their table, and their sample sizes (208, 134) match mine.

**Is anything new?** Not in the reading "portable part is the stable part". Strikeouts, walks and the first-pitch swing are the stable things, and the last pitch (balls in play) is the noisy part: the DIPS pattern [memory]. The battle is a lookup of the count reached before the last pitch, so it is mostly a strikeout and walk tendency. Regressing the player-season battle on K rate, BB rate and first-pitch-swing rate gives R² = 0.68 (hitters) and 0.72 (pitchers). What is left (the *residual battle*) still repeats: stayers 0.41 to 0.48, movers 0.48 (0.37, 0.58) hitters and 0.44 (0.31, 0.56) pitchers in the test era. So the count path carries a little information beyond K/BB/first-pitch swing. That is a fair "something new, but modest".

**Carry-over error** (runs per 600 PA, fit on pairs ending ≤2014 (my cut is ≤2013 to 2014, one year off theirs), test on pairs starting ≥2015; 1,619 hitter and 977 pitcher pairs):

| model | hitters all | hitters movers (208) | pitchers all | pitchers movers (134) |
| --- | --- | --- | --- | --- |
| whole PA value | 14.92 | 15.79 | 14.84 | 15.03 |
| whole + K + BB | 14.94 | 15.83 | **14.60** | **14.33** |
| battle + last | **14.77** | **15.55** | 14.71 | 14.74 |
| battle + last + K + BB | 14.80 | 15.63 | 14.75 | 14.46 |

The hitter gain matches theirs (−0.15 vs −0.16). The pitcher gain does not survive a rival that is as cheap as the ledger. I did not bootstrap these differences, and an interval would certainly include zero for pitchers; the point is that the ledger is not the best simple model.

**Selection inside the count values (their threat, confirmed in principle).** A hitter who swings at the first pitch has a battle of exactly zero. First-pitch swing alone explains much of the hitter battle. I did not separate the count's selection by hitter quality.

### B. Catcher share

**My estimator (independent, simpler):** the defence's battle value of a PA (minus the battle) minus the batter-season mean, and the catcher's effect is his PAs' residual minus what the *same pitcher* got in his PAs with the team's other catchers that season. Pitcher-catcher cells need ≥30 PAs on each side. Weighted by the harmonic weight (n_c·n_other/(n_c+n_other)). No ridge shrinkage (which does not change r, only scale).

| test | fit | test |
| --- | --- | --- |
| split-half r, real (odd/even games) | 0.46 (694 catcher-seasons) | 0.22 (486) |
| split-half r, catchers shuffled within pitcher-season (placebo) | −0.03 | 0.05 |

The placebo shows the estimator gives no spurious repeatability. The test-era figure is lower than their 0.38 (fit 0.42), though thresholds differ (mine ≥300 effective weight per half, theirs 1,500 PA per half) and no bootstrap is done on mine.

**Movers vs stayers (year to year), by minimum effective weight (a stand-in for PA count):**

| min weight | fit stayers | fit movers | test stayers | test movers |
| --- | --- | --- | --- | --- |
| 300 | 0.45 (n 552) | 0.34 (163) | 0.33 (296) | 0.13 (93) |
| 500 | 0.51 (493) | 0.30 (139) | 0.34 (270) | 0.12 (79) |
| 1000 | 0.48 (190) | 0.24 (59) | 0.40 (130) | **0.43 (0.16, 0.68; 31)** |

Their reported movers (0.37 fit, 0.54 test, 80 in all) sit at the far end of this range. Movers who keep a near-full-time job are a selected group: a catcher who changes teams *and* still gets 2,500 PA in both years is probably a good, rated one. With looser cuts movers repeat clearly worse than stayers, which is what a team component would produce. **Grade: weakened.** The claim "movers repeat as well as stayers" is not stable across a reasonable choice. Taking all three cuts together, mover r runs −0.08 to 0.68 and the evidence for a portable catcher effect on the battle is thin. (The lead should not read 0.54 as the estimate.)

**The flag, resolved.** For 2025 (catchers with ≥300 effective weight; 48 matched to Savant): my estimator puts Contreras 1st and Kirk 48th, like theirs. Savant 2025 borderline called-strike rate (own league model on location, 10×10-cm bins by height-normalised height and side; caught pitches within 10-90% league call probability; split-half r of the framing rate 0.76, 48 catchers): Kirk +0.067 extra called strikes per borderline pitch (3rd of 48), Contreras +0.000 (22nd), Bailey +0.082 (2nd). So the battle stat, same-pitcher design, is not simply a framing measure. Across all 48 catchers, r = 0.29 (about 0.0 to 0.52 by Fisher interval); against earlier seasons' battle estimates 0.29 (2024, 41), 0.38 (2023, 36), 0.29 (2022, 30). Framing is a persistent trait (r 0.76), so a clean measure of it would correlate with the battle estimate at about 0.5 or more given the battle's own split-half of ~0.4. It reaches roughly half of that. I read it as: the battle contains framing plus something else (pitch selection or which pitchers he catches). On the 20 catchers in their leaderboard file (only the top and bottom 10, so range-restricted on one side): r = 0.32 between their battle runs and my framing rate. **Grade on "catcher's share of the count is real": weakened; the one "share = framing" reading: not supported.**

### C. Pitch drain

Using 2015-25 Retrosheet (own code; batter-season mean removed from each PA's linear weight; starter = first pitcher of the team's game):

| position | offence runs per PA, starter before pull | reliever after pull |
| --- | --- | --- |
| last PA before pull | +0.015 | — |
| 2nd last / 3rd last | +0.090 / +0.063 | — |
| 1st / 2nd / 3rd PA after | — | −0.008 / −0.003 / −0.007 |

n ≈ 48,000 pulls. Starters are pulled after PAs that went badly for them. Averages for that starter earlier in the same games: −0.003. So: the sign of "reliever PA is better for the defence" holds. Selection (struggling starters) would make the real gap *bigger* than the one built from the starter's average, but the marginal starter that a pitch-seer pushes out is more likely a healthy one, for whom their smaller gap (0.011 to 0.015) is the right size. I could not check the hangover null or the regression numbers for step 1 within budget.

### D. Umpire

**Parsing.** My state machine advances the count on every pitch (ball B, intentional I, pitchout P, automatic V; strike C S M Q T K A L O; foul F R below two strikes), skips `1 2 3 + * . > N`, stops at X Y H, and records only B and C as taken. 10.56M taken pitches (theirs 10.26M; they may require a clean count), 224 umpires, 66,348 games. The remaining difference (0.1 to 0.2 points of league call rate) is within noise of the choice of what to drop. Pitchouts, intentional balls and automatic balls and strikes are excluded as taken pitches but advance the count, so the counting is correct.

**Year-to-year r of the call-rate effect.** Mine: count-adjusted called-strike share, umpire-season with ≥500 taken pitches in each half (2,236 umpire-seasons, 200 umpires), centred within season. Split-half 0.526 (0.49, 0.56); year-to-year raw 0.546, shrunk 0.56 (bootstrapped over umpires, 400 draws: 0.455 to 0.641; n 1,915 pairs, 176 umpires). Theirs 0.60 [0.50, 0.68]. Taking out the home park's call rate does not change it (0.54). Shuffling umpires within a season: −0.013. They control for batter and pitcher as well, which can only tighten it, so a gap of 0.05 is expected. **Confirmed.** Train 1998-2014 to test 2015-25 slope, simple version: 0.64 (theirs 0.68 [0.47, 0.85]). Their intervals were bootstrapped over umpires, as they should be; my first-pass interval (over pairs) was narrower (0.51 to 0.58) and I replaced it by the umpire-clustered one.

**Schedule SDs.** Hitters (≥500 PA, 3,657 seasons) 0.137 runs a season, starters-or-all pitchers (≥500 BF, 3,035) 0.391, team offence 1.28, team defence 1.28, differential 0.182 (750 team-seasons). Theirs: 0.126, 0.393, 1.17, 1.17, 0.19. I used 0.14 runs for a ball instead of a strike and 2.07 taken pitches per PA. Per-game total umpire effect SD 0.22 runs (theirs 0.19-0.26). My values sit within 10% of theirs. **Confirmed.** These are *route B* numbers, i.e. from the call-rate effect, unshrunk by their 0.61 calibration; calibration is theirs alone, and I could not independently re-derive it.

### Variants tried

Ledger and catcher: 2 eras × 4 mover/stayer cells × 6 stats; 8 predictive models × 2 roles; catcher thresholds 300/500/1000/1500 (1500 had no cases, so effective-weight 1,000 is the top cut). Framing: one league model, no variants. Umpire: 4 checks, one model each. No tuning on the test era: nothing is fitted but the OLS weights on ≤2013 pairs.

## Threats

- **My models are simpler than theirs.** No ridge, no joint fit, no umpire or home/away terms in the catcher estimator. Differences of 0.05 in r may come from that. The sign of the catcher mover problem is robust to every cut; the size is not.
- **The framing check uses one season (2025) and 48 catchers.** r = 0.29 has a wide interval. My framing model is a simple location lookup with no umpire, pitcher or count terms. It may mis-rank, but its split-half is 0.76 and it ranks the known framers (Bailey, Kirk) high, so I trust it more than the battle stat on those two.
- **Temporal mismatch.** The 2025 framing is compared with 2021-24 battle estimates as persistence; that assumes catchers stay catchers of the same skill.
- **Not re-run:** pitch-drain step 1, the lineup-trait design, the hangover regression, ridge-based pitcher/catcher portability, the umpire player-level fixed-effects test, and the 0.61 calibration of the run cost.
- **Selection in linear weights.** Class means of `dre` carry sequencing; I use the same kind of weights as the target, so the circularity is shared.
- **The first-pass interval for the umpire r was over pairs; fixed.** One catcher run (`catcher_sens.py`, cut 1500) returned empty. Reported as such.
- **No rWAR or fWAR figure is used anywhere.**

## Next

1. Ask the count-ledger author to add K, BB and first-pitch swing as controls in the portability test and to report the residual battle's mover r (mine: 0.48 / 0.44).
2. Report the catcher mover test at several playing-time cuts and with a bootstrap over catchers; replace 0.54 with the range.
3. Use Savant framing (pitch-level location) as the independent play-level measure for any catcher credit: it ranks Kirk and Contreras opposite to the battle estimate.
4. Re-run the pitch-drain step 1 and the hangover with the starter's pull in the model (starters pulled after bad PAs; I found +0.09 and +0.06 in the two PAs before a pull).
5. Re-derive the 0.61 run-cost calibration with Savant location run values.
