# The plate umpire as a context to remove (like a park)
Ideas H14, I6, P15, M4. Code: `build.py`, `a1_fit.py` … `a5_heldout_slope.py` (run in that order from the worktree root). Output tables and logs: `out/`.

## Summary (max 250 words)
**The plate umpire's strike zone is a real, persistent trait. Its run cost is real but small, and as a "schedule" effect on any one player it is under one run a season.**

- **Persistent trait.** The umpire's effect on how often taken pitches are called strikes (the true spread among umpires is about 1.1 percentage points) is the same from year to year (r = 0.60) and predicts held-out seasons (slope 0.68 on 2015-25 from 1998-2014 alone). Zones have been tightening and converging since 1998: the true spread fell from 1.4 to 0.9 points.
- **Smaller effects.** Strikeouts and walks follow weakly (split-half r 0.17 and 0.21). Direct runs per game is unmeasurable per umpire (split-half r 0.02).
- **Run cost.** Modelled from call rate, the SD across umpires is 0.19 runs per game (2015-25); a direct check says the true size is about 0.6 of that.
- **Schedule.** SD of the umpire-schedule term: regular hitter 0.13 runs a season, starter 0.39. A team's runs scored and runs allowed each move about 1.2 runs, but its run differential only 0.19 (about 0.02 wins).
- **Adjustment.** A park-like term booked once on batter and pitcher is supported at pitch level (held-out slope 0.77). The full adjustment overcorrects by about a quarter; a calibrated one (λ 0.4 to 0.8) leaves no slope. The player-level fixed-effects test is too weak to say anything.
- **Fan stat.** The umpire fingerprint card is reliable (zone width split-half 0.63, 0.78 full season) and the Savant and Retrosheet views agree (r 0.80).

## Verdict table
| id | status | one-line evidence |
|---|---|---|
| H14/M4: umpire zone is a persistent trait (called-strike share) | **supported** | year-to-year r 0.60 [0.50,0.68]; train 1998-2014 to test 2015-25 slope 0.68 [0.47,0.85]; leave-one-season-out slope 0.92 |
| Umpire effect on K and unintentional BB | **supported, small** | split-half r 0.17 / 0.21; held-out slope 0.64 / 0.63; true SD about 0.5 K and 0.4 BB per 100 PA |
| Umpire effect on runs, measured directly | **inconclusive** | split-half r 0.02 [-0.02,0.06]; leave-one-season-out slope 0.35 [0.14,0.48]; too noisy per umpire |
| Run cost via call rate (route B) | **supported, with a haircut** | 0.19 runs/game SD (2015-25); direct slope is 0.61 of the modelled one |
| P15: umpire schedule matters for a team's expected wins | **refuted (negligible)** | team run-differential exposure SD 0.19 runs (about 0.02 wins) |
| Schedule effect on a player is under 1 run a season | **supported** | hitter SD 0.13, starter 0.39 runs (max 1.5 for a starter) |
| Conserving neutral adjustment (book once on batter and pitcher) | **supported in mechanism; magnitude needs calibration** | held-out pitch-level slope 0.77 [0.65,0.91]; λ=1 leaves -0.22 [-0.37,-0.03]; calibrated leaves 0.01 [-0.21,0.24] |
| Same adjustment shown at player level (player fixed effects) | **inconclusive** | CIs run -2 to +4; within-player exposure SD is about 0.1 pp of call rate |
| Fan-site umpire fingerprint card | **supported** | zone width split-half 0.63 [0.48,0.75]; Savant vs Retrosheet r 0.80 |

## Details

### Data and definitions
- Retrosheet regular season 1998-2025: 5,083,659 plate appearances (PAs), 66,486 games, 224 plate umpires (`umphome`). 1998 and 1999 are missing some pitch strings (94% and 98% present). The pitch-by-pitch strings are parsed, tracking the count.
- **Taken pitch** = ball (B) or called strike (C). Pitchouts, intentional balls and automatic balls are excluded. 10.26M taken pitches. **Called-strike share (cs)** = C / (B + C), count-adjusted.
- **Umpire effect** = ridge fit (one setting, no tuning) of the outcome on count-by-season (pitch level), batter-season, pitcher-season and park-season, plus an umpire-season term. It is centred inside each season, so era and league level drop out.
  - Outcomes: cs; strikeout (k) per PA; unintentional walk (ubb) per PA, HBP excluded; runs per PA per game (rpa), where the game-level fit uses true game runs, both teams' team-season terms and park-season.
- **Split-half** = odd versus even games of the same umpire-season. **Shrunk** effect = raw × τ² / (τ² + s²/n). τ² is the true variance from the covariance of the halves, s² the noise variance.
- **Run value of a ball instead of a strike** = 0.1437 runs, from the average run-expectancy change of all PAs that pass through each count. It is weighted by where taken pitches happen. At 2.02 taken pitches per PA and 76.5 PAs per game, a 1-point change in cs is 0.22 runs per game (modelled).
- League cs by season: 30.3% in 1998, 33.2% in 2014, 31.3% in 2025, 31.5-31.7% in 2021-24. The 2026 challenge system is outside the data.

### (1) Reliability (all bootstrapped over umpires, 500 resamples)
| outcome | split-half r | year-to-year r (n pairs) | leave-one-season-out slope | train 1998-2014, test 2015-25 slope (n) | true SD of a season effect |
|---|---|---|---|---|---|
| cs | 0.58 [0.51,0.65] | 0.60 [0.50,0.68] (1871) | 0.92 [0.88,0.94] | 0.68 [0.47,0.85] (621) | 1.13 pp |
| K | 0.17 [0.12,0.23] | 0.25 [0.18,0.31] (1679) | 0.75 [0.64,0.81] | 0.64 [0.39,0.84] (481) | 0.54 per 100 PA |
| unintentional BB | 0.21 [0.16,0.26] | 0.32 [0.21,0.40] | 0.82 [0.72,0.87] | 0.63 [0.43,0.82] | 0.42 per 100 PA |
| runs per PA (direct) | 0.02 [-0.02,0.06] | 0.02 [-0.04,0.08] | 0.35 [0.14,0.48] | 0.28 [-0.11,0.65] (483) | 0.20 runs per 100 PA, but unreliable |

Ump-season rows need at least 500 pitches or PAs in each half; 2020 is excluded. Held-out predictions use the umpire's other seasons; the controls are season-specific, so the leakage is negligible.

**Trend, cs, true SD among umpires (split-half r):** 1998-2004 1.41 pp (0.69); 2005-2010 1.13 (0.59); 2011-2016 1.02 (0.48); 2017-2025 0.89 (0.44). Zones converge but stay a trait.

### (2) Run cost per game
- **Route B** (call-rate effect × count run value, shrunk): SD across ump-seasons 0.256 runs per game (1998-2004), 0.211 (2005-14), 0.187 (2015-25). Extremes in 2015-25 run from -0.70 to +0.54.
- **Route A** (direct game runs, shrunk): SD 0.033, which is mostly shrinkage to zero.
- **Cross-check.** Across umpire-seasons, runs per PA fall by 0.176 [0.144,0.206] per unit of cs. Route B predicts 0.290. The ratio of 0.61 is the calibration. It is probably biased low by noise in cs (about 0.75 reliability), so about 0.8 once corrected. Hitters also adjust to the zone.
- **Best single estimate for recent years:** the true SD is about 0.11 to 0.19 runs per game, mid-range 0.15.

### (3) Schedule effect (runs per season, SD across player or team seasons, 1998-2025 without 2020; calibrated = ×0.61)
| group | n | SD route B | calibrated | 2015-25 only | 5th-95th pct | max |
|---|---|---|---|---|---|---|
| regular hitter (≥500 PA) | 4033 | 0.126 | 0.077 | 0.117 | -0.22 to +0.20 | 0.48 |
| starter (≥500 BF, ≥22 BF per game) | 2751 | 0.393 | 0.238 | 0.319 | -0.59 to +0.68 | 1.48 |
| team runs scored | 810 | 1.17 | 0.71 | 1.08 | -1.98 to +1.82 | 3.7 |
| team runs allowed | 810 | 1.17 | 0.71 | 1.08 | -1.82 to +2.00 | 3.9 |
| team run differential | 810 | 0.19 | 0.11 | 0.17 | -0.30 to +0.30 | 0.7 |

**Plainly: for one hitter or starter it is under 1 run a season.** A team's offence and its pitching each move about 1.2 runs, but they cancel (both teams face the same umpire) and the differential moves 0.19 runs, about 0.02 wins. Among teammates the SD of exposure is 0.06 runs for hitters and 0.33 for starters, which is the size of the credit that would move between teammates. Using route A instead shrinks the hitter figure to 0.03.

### (4) Conserving neutral adjustment
**Definition.** For a PA worked by umpire u in season s, the run effect is ρ(u,s) = -(shrunk cs effect) × taken pitches per PA × 0.1437, in runs per PA. Book it once: batter credit -ρ, pitcher credit +ρ. This is the park rule applied to the zone. Nothing goes to fielders, who play after the pitch is settled. Catcher framing (M3) shares the same called pitches, so fit it jointly if both are ever used.

**Conservation.** Zero-sum inside each PA (what the batter loses the pitcher gains). The effects are centred by season, so the league total is unchanged. A team's offence and pitching terms move in opposite directions in the same game, so a team's total moves by 0.19 runs SD.

**Held-out test.** Reference effects come from 1998-2014 only and are applied to 1,163,734 test PAs (2015-25, no 2020) worked by umpires with at least 5,000 reference pitches or PAs. That is 72% of PAs; the rest are excluded, not set to zero. Controls are batter-season, pitcher-season, park-season (and count). The slope is how much of the reference shows up; the umpire is the bootstrap unit.

| outcome | slope, 2015-25 | λ fitted 2015-19 | 2021-25 slope before | after calibrated adj. | after full (λ=1) adj. |
|---|---|---|---|---|---|
| called-strike share | 0.77 [0.65,0.91] | 0.77 [0.61,0.92] | 0.78 [0.63,0.97] | 0.01 [-0.21,0.24] | -0.22 [-0.37,-0.03] |
| K minus unintentional BB per PA | 0.72 [0.51,0.89] | 0.67 [0.46,0.90] | 0.78 [0.49,0.99] | 0.11 [-0.21,0.43] | -0.22 [-0.51,-0.01] |
| run value per PA | 0.53 [0.19,0.94] | 0.36 [-0.02,0.91] | 0.79 [0.35,1.25] | 0.43 [-0.18,1.05] | -0.21 [-0.65,0.25] |

Reading: the umpire's old record still shows in later seasons, so the term is real. Adjusting by the old record at full size (λ=1) overshoots (slope goes negative) on cs and K-BB; a calibrated λ of 0.4 to 0.8 leaves nothing. The run-value result is directionally the same but the intervals are wide.

**Player-level fixed-effects test (the owner's kind of test).** Does a player's own value depend on his umpire exposure, with player fixed effects? In `out/adjust_test.csv` and `out/adjust_calibrated.csv`, the hitter run-value slope is 5.3 [-0.6,11.5] and the pitcher one 1.6 [-1.3,4.2]. Slopes for call rate and K-BB are inside ±2. These intervals contain both 0 and 1, so it is **inconclusive**: the within-player exposure SD is only about 0.06 pp of call rate (0.0002 runs per PA), far below the noise in a player's season. The pitch-level test above is the one with power. The adjustment barely moves any player (0.13 runs for a hitter, 0.39 for a starter), so it is the right thing to book once but the worst place to look for a player-level signal.

### (5) Fan stat: umpire fingerprint card (`out/umpire_cards_2025.csv`, 84 umpires)
Savant taken pitches (ball, blocked ball, called strike) from 2025 (360k pitches) and the 2024 raw days available (97k, partial). They are joined to Retrosheet by date and home team. Doubleheader dates are dropped. 3,009 games, 96 umpires, 457k pitches. Umpire ids are Retrosheet's; no names file was used.

| metric | split-half r (84 umpires) | full-season (Spearman-Brown) | 2024 partial to 2025 r (46) |
|---|---|---|---|
| zone half-width at belt height | 0.63 [0.48,0.75] | 0.78 | 0.39 |
| left half-width | 0.74 | 0.85 | 0.41 |
| right half-width | 0.65 | 0.79 | 0.45 |
| top edge | 0.48 | 0.65 | 0.21 |
| bottom edge | 0.42 | 0.59 | 0.35 |
| called strikes above the league zone model, in pp | 0.59 | 0.74 | 0.50 |

- Edges come from a logistic fit with a common league slope (half-width 10.4 inches in 2025, ball included). The 2024-to-2025 correlations are lower partly because 2024 is a partial sample. The top and bottom edges are noisy, so use them with a caution.
- The location-based zone effect agrees with the Retrosheet-only effect: r 0.80 (2025, n=84) and 0.69 (2024 partial, n=49).
- **Card fields:** games; taken pitches; called-strike effect (shrunk, pp); K and BB effects per 100 PA; modelled runs per game from his zone (uncalibrated, so multiply by about 0.6); half-width, top and bottom edge offsets in inches; called strikes above the league zone model.
- **Example (marqa901, 2025, 31 games):** call rate -1.3 pp vs league (raw -1.7), K -0.03 and BB -0.01 per 100 PA, zone about +0.29 runs per game before calibration, half-width 10.4 in (left 10.1, right 10.8), called strikes above the league zone -2.7 pp.

**Leaderboard, 2025, shrunk call-rate effect (pp, 10 tightest / 10 widest of 84; zone runs per game uncalibrated):**
| tightest | games | pp | runs/g | | widest | games | pp | runs/g |
|---|---|---|---|---|---|---|---|---|
| barrs901 | 28 | -1.97 | +0.44 | | segac901 | 28 | +1.62 | -0.36 |
| jeanj901 | 23 | -1.73 | +0.38 | | rippm901 | 32 | +1.60 | -0.35 |
| lentn901 | 31 | -1.55 | +0.34 | | cuzzp901 | 31 | +1.24 | -0.28 |
| metzj901 | 19 | -1.53 | +0.34 | | kulpr901 | 24 | +1.20 | -0.27 |
| trayw901 | 15 | -1.51 | +0.34 | | muchm901 | 30 | +1.19 | -0.26 |
| barkl901 | 32 | -1.43 | +0.32 | | cejan901 | 29 | +1.05 | -0.23 |
| wegnm901 | 29 | -1.34 | +0.30 | | diazl901 | 31 | +1.05 | -0.23 |
| marqa901 | 31 | -1.31 | +0.29 | | may-b901 | 30 | +0.90 | -0.20 |
| valej901 | 22 | -1.21 | +0.27 | | reybd901 | 30 | +0.87 | -0.19 |
| wolcq901 | 32 | -1.13 | +0.25 | | sches901 | 30 | +0.82 | -0.18 |

Career 2015-25 (at least 150 games): tightest mosce901 -1.59 pp, marqa901 -1.47, wegnm901 -1.46; widest eddid901 +2.57, millb901 +2.28, cuzzp901 +1.80 (79 umpires).

### Variants tried
- One ridge setting per model, no tuning. Two run-cost routes. Four outcomes, each fitted for full season and halves.
- Held-out tests: 3 outcomes at pitch or PA level, plus 6 outcome-by-side player fixed-effects tests, each with a before, a fully adjusted and a calibrated line. 6 zone metrics on the card.
- Dropped: none silently. A first draft of the schedule table mixed up team codes and gave a wrong team run-differential SD of 1.6; fixed by one shared code list, and all figures here are from the fixed run.

## Threats
- **Run value of a called strike.** The count-value method ignores that batters swing more at a wide zone and that pitchers aim differently. The direct check suggests about 0.6 to 0.8 of the modelled value. Calibrated and uncalibrated numbers are both shown.
- **Direct runs per umpire are noise.** Route A cannot rank umpires on runs; only the call-rate route can.
- **The shrinkage constants** (τ², s²) come from the same data as the shrunk values. The held-out checks do not reuse them.
- **Holdout coverage.** 28% of test PAs have no umpire reference and are excluded; that favours long-serving umpires.
- **Controls.** Batter, pitcher and park terms are ridge-fitted jointly with the umpire term and may take a little of it. Pitcher adaptation to a known zone is included in the measured effect, which is what a "context" should be.
- **Only the starting plate umpire** is known; mid-game swaps are not modelled. Pitch clock automatic strikes (2023+) and pitchouts are excluded from taken pitches, not modelled.
- **Savant side.** 2024 is partial; doubleheaders are dropped (about 3% of pitches); the 2025-based league zone model includes the umpire's own pitches (about 1% of data each). Edge fits assume a logistic edge.
- **Player-level test has low power**; do not read it as "no effect".
- **Code was written once** without independent review. Pitch-string parsing ignores rare codes. Runs per PA ignores innings played.

## Next
- Replace "uncalibrated" with a calibrated run value, fitted on pitch-level Statcast: run value of a called strike as a function of location, not count only.
- Fit the umpire term jointly with catcher framing (M3) so the same called pitch is not credited twice.
- Book the term in the WAR build as a single, season-centred, shrunk (λ about 0.7) ρ(u,s) on batter and pitcher, and run a roster-change check that includes pitchers who move between umpire crews.
- When Savant 2021-23 finish, repeat the fingerprint split-halves with full seasons, and add a 2026 view when the challenge system data exist.
