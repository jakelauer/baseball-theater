# Pitch drain and bullpen fatigue: value that crosses plays and games, credited under conservation

## Summary (max 250 words; the lead reads this first)

**The mechanism is real and visible in the physical record. Its run value is tiny.**

- Each extra pitch a hitter sees (same result) costs the starter 0.125 batters faced (0.153 since 2015). Two thirds of it lands on the opposing bullpen.
- A tired bullpen is worse: the same reliever allows +0.004 to +0.005 runs per batter on no rest, and top relievers are held out (46% used when rested, 26-30% after pitching yesterday).
- Managers offset it: today's starter stays +0.08 outs longer per 10 bullpen pitches yesterday. Net effect on team runs allowed: **+0.0005 runs per bullpen pitch next day (interval −0.0004 to +0.0014)**, about 0.0009 over three days. Not distinguishable from zero.
- **Cross-game value of the best pitch-draining hitters: 0.2 to 0.3 runs a season** (under 1 run at the top of the interval).
- **Same-game value per extra pitch is zero within error** (−0.0003 runs, interval −0.0020 to +0.0013): no tired-starter slope, and the earlier swap to a fresh reliever slightly hurts the offence.
- The conserving ledger works exactly (team defence nets to 0; league sums to 0). The mirror, **bullpen pitches saved by starters who go deep**, is worth at most +0.9 runs a season (2025 leader Garrett Crochet: +0.5).
- What remains is a good **descriptive stat** (Pitches Drained: split-half reliability 0.82; r 0.77 after a change of club), not a WAR term.
- Open anomaly: a trait-based regression credits patient hitters with far more than pitch counts allow. Unexplained; not used.

## Verdict table

| idea | status | one-line evidence |
| --- | --- | --- |
| H12 / P16 link 1: pitches seen chase the starter | **supported** | −0.125 batters faced per extra pitch, same result (−0.129, −0.122), n = 2.10M starter PAs 1998-2014; −0.153 (−0.156, −0.149) in 2015-2025 |
| Link 2: extra pitches land on the bullpen | **supported** | lineup patience +1 pitch/PA (out of sample) → +41 pitches thrown, +30 by the bullpen (26, 33); with/without the top drainer: +4.2 bullpen pitches per game (3.5, 4.9) |
| H6 link 3a: a used reliever is less available and worse | **supported** | pitches today 46% rested / 30% after yesterday / 22% after two days (11% since 2015); same man +0.0042 runs per batter on no rest (0.0022, 0.0064), test era +0.0048 (0.0019, 0.0076) |
| H6 link 3b: yesterday's bullpen load raises today's bullpen runs | **supported, small** | +0.0005 runs per batter per 10 pitches (0.0002, 0.0009); test era +0.0004 (−0.0000, 0.0008); days 4-7 ago: 0.0000 (clean placebo) |
| H6 link 3c: ...and today's team runs allowed | **inconclusive, bounded small** | +0.0046 runs per game per 10 pitches (−0.0044, +0.0140); test era +0.0005 (−0.011, +0.012); win: no effect seen |
| H6: cost of a top reliever having pitched yesterday | **supported in fit era, not confirmed in test** | +0.039 runs per game per top-3 reliever (0.011, 0.068); test era +0.021 (−0.012, +0.060) |
| H5 / P16 same-game transfer (teammates benefit today) | **refuted as a per-pitch value** | later teammates' batter-adjusted runs per extra pitch: −0.0003 (−0.0020, +0.0013); test era +0.0017 (−0.0004, +0.0041) |
| Tired starter gets worse per extra pitch at the same batter number (part of P8) | **refuted** | instrumented slope −0.00045 runs per PA per pitch (−0.0009, +0.0001); test era +0.0002 (−0.0009, +0.0011) |
| Cross-game credit to hitters is worth runs | **refuted as material** | best hitter-season +0.31 runs per 600 PA; SD 0.09; at interval top max 0.94 |
| Mirror: deep starters save the bullpen | **mechanism supported, value small** | best starter-season 1,089 bullpen pitches saved = +0.86 runs; direct check −0.0031 runs per out next day (−0.0081, +0.0027) vs ledger's −0.0026 |
| Conserving ledger | **supported (exact)** | team defence net max 3×10⁻¹⁶ runs; league offence + context = 0; line 1 + line 2 = 0 |
| Pitches Drained as a descriptive stat | **supported** | split-half r 0.82 (n = 5,210 hitter-seasons); year to year 0.79; after changing clubs 0.77 (0.74, 0.80) vs stayed 0.78 |
| Team totals move | **no (by construction and by size)** | RMSE vs neutral BaseRuns wins 2.301 → 2.296; vs actual wins 4.651 → 4.647 (810 team-seasons) |

## Details

### Data and split

- Retrosheet play-by-play 1998-2025, regular season: 5.32M events, 5.08M plate appearances (PA), 132,972 team-games, 528,021 pitcher-games. `[read: $WARDATA/retrosheet, $WARDATA/events]`
- Pitch count of a PA = pitch characters in Retrosheet's `pitches` string (same grammar as `agents/count-ledger/build.py`). Missing strings: 6.3% of PAs in 1998, 1.6% in 1999, none after; filled with the season mean for that PA result.
- **Fit era 1998-2014, test era 2015-2025 without 2020.** Every specification was written before looking at the test era. Both eras are printed side by side. The credit ledger uses fit-era coefficients only.
- Intervals are 95% bootstraps over team-seasons (team regressions), pitcher-seasons (reliever and starter regressions) or hitters.
- **Multiple comparisons:** about 31 team/reliever specifications and 26 starter/hitter specifications per era. Treat any single interval that just misses zero as weak.
- "Runs above average" for pitchers and hitters uses linear weights: the season-average change in run expectancy of each PA result. RE24 versions are reported where they differ.
- Out-of-sample traits: a hitter's quality and pitch-seeing are measured in his **other games** that season (leave the game out), shrunk toward zero.

### Step 1. The bullpen fatigue state (`fatigue.py`, `results/fatigue.log`)

Per reliever appearance: his pitches on each of the previous 1, 2, 3 days, and days pitched in a row. Per team-game: bullpen pitches on each of the previous 3 days and days 4-7; how many of the club's **top-3 relievers** pitched yesterday (U1) and both of the last two days (U2); pitches by the top-3 in the last 3 days; the starter's previous outing. "Top-3" = the three relievers the manager trusts most, ranked by average leverage when brought in (other games of that team-season, shrunk), among relievers active within 12 days.

| | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| bullpen pitches the day before (mean, SD) | 50.5, 30.0 | 60.5, 30.2 |
| starter outs per game | 17.7 | 16.0 |
| games with 0 / 1 / 2 / 3 of the top-3 used yesterday | 28 / 34 / 28 / 10 % | 32 / 31 / 26 / 11 % |
| a top-3 reliever pitches today: rested / pitched yesterday / two days running | 46 / 30 / 22 % | 46 / 26 / 11 % |
| reliever appearances on 0 / 1 / 2 / 3 straight prior days | 180,147 / 41,483 / 7,068 / 889 | 130,461 / 26,604 / 2,150 / 81 |

This is the physical record that the state exists and binds: a reliever used yesterday is used far less today, for fewer batters (−0.34 batters; test −0.42) and only in bigger spots (+0.25 leverage).

### Step 2. Effect on the next game (team-season fixed effects)

Controls: home, the opponent lineup's out-of-sample quality and patience, park run index (leave the game out), today's starter's out-of-sample quality, extra innings / doubleheader / run margin / blowout yesterday, second game of a doubleheader. Sample: team-games with a game the day before (72,117 fit, 41,520 test).

| per 10 bullpen pitches yesterday | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| bullpen runs per batter (linear weights) | +0.0005 (+0.0002, +0.0009) | +0.0004 (−0.0000, +0.0008) |
| bullpen runs per batter (RE24) | +0.0007 (+0.0002, +0.0011) | +0.0006 (+0.0000, +0.0011) |
| quality of the relievers actually used (their other-game runs per batter, leverage-weighted) | +0.0001 (+0.0001, +0.0002) | +0.0001 (+0.0001, +0.0002) |
| today's starter: outs | +0.088 (+0.074, +0.100) | +0.078 (+0.060, +0.097) |
| today's starter: pitches | +0.43 (+0.38, +0.48) | +0.43 (+0.36, +0.52) |
| today's bullpen pitches | −0.47 (−0.56, −0.38) | −0.44 (−0.55, −0.33) |
| **team runs allowed, game** | **+0.0046 (−0.0044, +0.0140)** | **+0.0005 (−0.0110, +0.0121)** |
| team runs allowed per 10 pitches 2-3 days ago (each day) | +0.0021 (−0.0028, +0.0068) | +0.0051 (−0.0018, +0.0126) |
| team runs allowed per 10 pitches 4-7 days ago (placebo) | +0.0007 (−0.0027, +0.0040) | +0.0013 (−0.0026, +0.0053) |
| win | −0.0004 (−0.0020, +0.0010) | +0.0006 (−0.0011, +0.0024) |

| per top-3 reliever who pitched yesterday (U1), bullpen pitches held fixed | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| team runs allowed | +0.039 (+0.011, +0.068) | +0.021 (−0.012, +0.060) |
| bullpen runs per batter | +0.0018 (+0.0007, +0.0030) | +0.0012 (+0.0001, +0.0026) |
| quality of relievers used (runs per batter) | +0.0006 (+0.0005, +0.0008) | +0.0006 (+0.0004, +0.0008) |
| same, per top-3 reliever used two days running | +0.0012 (+0.0010, +0.0015) | +0.0019 (+0.0016, +0.0023) |
| win | −0.0030 (−0.0080, +0.0021) | −0.0012 (−0.0072, +0.0036) |

The same reliever, rested versus not (pitcher-season fixed effects; about 229,000 and 159,000 appearances): pitched yesterday +0.0042 runs per batter (0.0022, 0.0064), test era +0.0048 (0.0019, 0.0076). Per 10 of his own pitches yesterday +0.0025 (0.0012, 0.0037), test +0.0028 (0.0009, 0.0044).

**Dose-response** (bins of yesterday's bullpen pitches against 40-59): bullpen runs per batter rise with load, 80-99 pitches +0.0046 (0.0011, 0.0081), test +0.0031 (−0.0003, 0.0066); 100+ is no worse than 80-99. Team runs allowed by bin is flat within noise (every bin's interval is ±0.06 to ±0.15 runs). Table in `results/fatigue_regressions.csv`.

**Reading.** Three things are established and replicate: tired relievers are held out, the ones who pitch are worse, and the manager compensates by riding today's starter. The compensation and the small size mean the whole-game effect cannot be told from zero. Point value used below: **0.00048 runs per bullpen pitch the next day, 0.00021 for each of days 2 and 3, total 0.0009** (sum of interval ends: −0.0010 to +0.0028). Test-era total: 0.0011 (−0.0014, +0.0038).

**Confounding checks.**
- Days 4-7 placebo is zero in both eras for bullpen results, so a "the staff has been bad lately" story does not drive link 3b.
- Instrument-like chain. Yesterday's opposing lineup patience (their hitters' pitch-seeing in other games; SD 0.087 pitches/PA): per +1 pitch/PA, pitches per batter +0.81 (0.77, 0.85), pitches thrown +41 (38, 44), starter batters faced −2.8 (−3.2, −2.2), bullpen pitches +30 (26, 33). Test era: +0.72, +35, −2.7, +27. The first links are strong. The last link is too weak to measure: next-day runs allowed +0.12 (−0.24, +0.47), test −0.27 (−0.79, +0.25); instrumented, per 10 bullpen pitches +0.04 (−0.08, +0.17), test −0.10 (−0.31, +0.09).
- One odd result, flagged: the next-day **win** reduced form is −0.064 per +1 pitch/PA (−0.12, −0.009), test −0.065 (−0.15, +0.016). Taken as causal it would imply about 0.02 runs per bullpen pitch, 20 times the direct estimate. Yesterday's opponent is usually today's opponent, and patient lineups belong to good clubs (including good pitching, which my controls do not cover), so I read this as leftover opponent quality, not fatigue. Unresolved.

### Step 3. Tracing it to hitters (`hitters.py`, `results/hitters_*.log`)

**Starter exit versus pitch count** (`results/exit_hazard.csv`). Chance a batter is the starter's last, by pitch count after that batter: 70-79 pitches 3.0% (test 4.9%); 90-99 15.5% (28.3%); 100-109 29.2% (49.1%); 110-119 43.7% (66.3%).

**One more pitch in a PA, same result** (starter PAs; starter-season fixed effects; centred on season × batter number):

| | 1998-2014 (2.10M PAs) | 2015-2025 (1.10M PAs) |
| --- | --- | --- |
| batters the starter still faces | −0.125 (−0.129, −0.122) | −0.153 (−0.156, −0.149) |
| ...pitch seen by batters 1-9 / 10-18 / 19-27 / 28+ | −0.129 / −0.130 / −0.118 / −0.072 | −0.160 / −0.158 / −0.129 / −0.067 |
| later lineup PAs against the bullpen | +0.117 (+0.112, +0.122) | +0.148 (+0.143, +0.155) |
| later teammates' batter-adjusted runs, all | −0.0003 (−0.0020, +0.0013) | +0.0017 (−0.0004, +0.0041) |
| ...the part against the starter | +0.0012 (+0.0001, +0.0023) | +0.0015 (+0.0000, +0.0029) |
| ...the part against the bullpen | −0.0015 (−0.0028, −0.0003) | +0.0002 (−0.0013, +0.0020) |
| tired-starter slope: runs per PA per pitch so far, same results so far | +0.00003 (−0.0001, +0.0002) | +0.00014 (−0.0000, +0.0003) |
| same, instrumented by the earlier hitters' patience | −0.00045 (−0.0009, +0.0001) | +0.0002 (−0.0009, +0.0011) |

So one extra pitch costs the starter about half a pitch of work he would otherwise have done (0.125 batters × 3.8 pitches); the bullpen picks it up. Against a reliever the whole pitch is bullpen load. Averaged over all PAs, **0.67 bullpen pitches per extra pitch seen**. The with/without test below suggests this is conservative (0.83 to 1.02).

**Same-game value is zero within error.** Two forces offset: more PAs against the bullpen instead of a third-time-through starter (which `agents/count-ledger/results/drain.log` already priced at −0.011 to −0.015 runs per swapped PA for the offence `[read: agents/count-ledger/results/drain_gap.csv]`), and a tiny, unproven tired-starter gain. The plain per-pitch estimate is biased **upward** if anything (a starter having a bad day throws more pitches), and it is still zero.

**A result I do not trust (reported, not used).** Regressing later teammates' batter-adjusted runs on the hitter's out-of-sample *patience trait* gives +0.031 runs per PA per +1 pitch/PA (0.022, 0.039), test +0.018 (0.005, 0.029); +0.039 with batting-team fixed effects. That is 20 times what the per-pitch and tired-starter estimates allow, so it cannot be flowing through pitch counts. The same regression gives an implausible −1.3 on the hitter's own quality, a sign the batter adjustment leaves structure behind (a PA's run value moves only 0.90, test 0.82, per unit of the batter's out-of-sample quality inside a starter-season). `count-ledger`'s instrumented figure (+0.03 per early pitch) uses the same kind of trait instrument and I would treat it with the same caution. A regression with starter-season × batting-team effects (nearly per-game) gave +0.003 per pitch; I dropped it because with cumulative outcomes inside one game it is mechanically biased.

**Per-hitter definitions** (per PA):
- *Pitches drained (direct)* = pitches seen − league-season mean per PA. Intentional walks count 0.
- *Within-result* = pitches seen − league-season mean for that PA result.
- *On-base channel* = (league outs per PA − outs he made) × league pitches per out (5.5). A hitter who does not make an out makes the defence throw to one more batter. Reported separately and **not credited**: it is perfectly tied to on-base value the hitter already owns, and its reliability is poor.

Hitter-seasons with 400+ PA, per 600 PA:

| | 1998-2014 (n = 3,625) | 2015-2025 (n = 2,078) |
| --- | --- | --- |
| pitches drained: SD / 5th-95th / max | 150 / −246 to +249 / +474 | 137 / −224 to +219 / +435 |
| on-base channel pitches: SD | 122 | 112 |
| correlation direct vs on-base; direct vs batting runs | 0.40; 0.29 | 0.32; 0.25 |
| opposing bullpen pitches caused: SD / max | 97 / +340 | 95 / +292 |
| **next-days value, runs: SD / min / max** | **0.087 / −0.33 / +0.31** | **0.085 / −0.28 / +0.26** |
| same at the top of the coefficient's interval: SD / max | 0.27 / 0.94 | 0.26 / 0.81 |
| same-game value at the point estimates, runs: SD / max | 0.13 / 0.58 (sign favours the *impatient*) | 0.12 / 0.42 |

- **Reliability** (odd vs even games, 200+ PA each half, n = 5,210): direct 0.815, within-result 0.715, on-base channel 0.448. Year to year (400+ PA both years, n = 3,731): 0.791.
- **Team level** (810 team-seasons): SD of pitches drained 469 a season; of opposing bullpen pitches caused 312; next-days value SD 0.28 runs, largest 0.93 runs.

**Honest size.** The cross-game effect is under a run a season for the best hitters: about a quarter of a run at the point estimate, under one run at the top of the interval. The same-game part, which was the hope, is zero within about ±0.5 runs a season for an extreme hitter. Nothing of WAR size remains. What remains is a reliable trait with a visible physical consequence.

### Step 4. The conserving credit rule (`credit.py`, `results/credit.log`)

**Who should pay on the defence side? Options considered.**
1. *The pitcher who made the load* (the starter who left outs to the bullpen; the reliever who needed extra pitches per out). **Chosen.** It mirrors every other ledger line (hitter +, pitcher −), it needs no judgment about intent, and it produces the deep-starter credit automatically with the opposite sign.
2. *The manager.* Right for planned short starts (openers, pitch limits) and for leaving a reliever in. Not separable from the play-by-play alone. A manager bucket for games with a designated opener is the sensible refinement (ties to P8).
3. *The earlier relievers only.* Wrong: most of the load is made by how many outs the starter leaves (SD of player-made load 28.5 pitches a day; hitters' part 9.0).
4. *Nobody (schedule context).* Used only for the piece no player made: game length (extra innings).

**The rule.** For pitching team B on a day, the player-made bullpen load, in pitches above average: starter = (league mean starter outs − his outs) × league pitches per reliever out (5.45 to 5.57); reliever = his pitches − his outs × the same rate. For each later game, the fatigue shift **D = 0.00048 × load(yesterday) + 0.00021 × (load(2 days ago) + load(3 days ago))** runs. Four lines:

1. B's pitchers in the later game are **excused +D** (split by batters faced). They are judged against the tired baseline.
2. The batters facing them (team C) **give back −D** (split by PA). Part of what they did was a gift.
3. B's pitchers who made the load are **charged −D** in total, each by his share. A starter who went deep has negative load, so line 3 **pays him**: the mirror credit comes out of tomorrow's relievers' excusal.
4. The hitters who drained the pitches (team A, the earlier opponent) get **+ coefficient × bullpen pitches their PAs caused**. The rest of line 2 (load B's own pitchers made) goes to a **context line**: C met a weakened opponent, a schedule effect, nobody's credit. That fits the owner's neutral-schedule rule.

**Conservation, shown numerically** (132,972 team-games):
- Lines 1 + 3, every team-season: largest absolute net **3.1×10⁻¹⁶ runs**. Defence credit only moves between teammates.
- Lines 1 + 2, league: −1.8×10⁻¹⁵. They are the same runs seen from both sides.
- Lines 2 + 4 + context, league: give-back +14.47, drain credit +42.31, context −56.79, **sum 0.0**. (The non-zero pieces are a few dozen runs over 28 seasons; they come from off days and from hitters facing relievers slightly more often when patient.)
- Sum over games of D = sum over team-days of (value multiplier × load) = −14.471910 both ways.
- 52% of the value lands in a game against the same opponent (same series), where lines 2 and 4 sit inside one club. The other 48% is a genuine **cross-team move**: A's hitters drained, a third club C benefited. Option: credit A only for the same-series part and send the rest to context (team SD falls from 0.25 to 0.13 runs). I recommend that option, because WAR must add up to the player's *own* team; I report the full version as well.

**Sizes** (2020 left out):
- D per game: SD 0.015 runs; 1st to 99th percentile −0.031 to +0.043.
- Team-season: excused/charged SD 0.61 runs (cancels inside the team). Offence net SD 0.30, largest 1.03 runs.
- Starters, 150+ innings (n = 2,126): bullpen pitches saved SD 226, range −431 to +1,089; mirror credit SD 0.18 runs, best +0.86, worst −0.40.
- Relievers, 50+ innings (n = 3,271): mirror SD 0.06; excused SD 0.03 runs.
- Hitters, 400+ PA (n = 5,405): drain credit SD 0.07, range −0.27 to +0.26; give-back SD 0.03.
- All run figures scale with the coefficient: ×3.1 at the top of its interval, and they change sign at the bottom.

### Step 5. Evidence in the lab's three types

**(a) Full-season team totals, per stint.** Prior study's `war_seq` summed per team stint, one constant per season, 810 team-seasons. Adding the ledger's offence net ÷ 10:

| target | RMSE before | after |
| --- | --- | --- |
| neutral BaseRuns wins | 2.3013 | 2.2960 |
| PythagenPat on runs | 2.9461 | 2.9437 |
| third-order wins | 2.5973 | 2.5906 |
| actual wins | 4.6508 | 4.6472 |

Changes of 0.002 to 0.007 wins: nothing, as intended. Defence is untouched by construction. **This table cannot judge the within-team moves** (owner correction); it only shows the transfer does no harm and the cross-team part is negligible. No interval was computed; the differences are far below any plausible one.

**(b) Independent physical record, same games.** Pitch counts and exit times (hazard table; −0.125 batters per pitch); reliever usage logs (availability 46% → 30% → 22%; shorter outings; higher leverage); manager response (starter +0.08 outs per 10 bullpen pitches yesterday). Each link of the credited mechanism is seen directly up to "bullpen pitches". The final link to runs is the weak one.

**(c) Roster and portability** (`evidence.py`, `results/evidence.log`).
- *Portability.* Year-to-year correlation of pitches drained per PA (300+ PA, one club each year): stayed 0.781 (0.768, 0.793), n = 3,627; **changed clubs 0.771 (0.741, 0.799), n = 725**. The stat belongs to the hitter, not his teammates or park. The on-base channel does not travel as well (0.57 vs 0.43). *Assumption stated:* a year-to-year comparison assumes the same player both years and rewards stable traits; it shows whose stat it is, not that the credit is the right size.
- *With or without the club's top drainer*, inside one team-season, using what the lineup **actually drained** in each set of games (no carried-over rate). 810 team-seasons; he sat 16% of games. With him: opponent throws +4.1 pitches (3.5, 4.6), test +3.3; opposing bullpen +4.2 pitches (3.5, 4.9), test +2.8 (1.9, 3.6); opposing starter −0.20 batters (−0.31, −0.09), test −0.00 (−0.14, +0.13). Bullpen pitches per extra pitch thrown: 1.02 (0.92, 1.12), test 0.83 (0.68, 0.99). Only about 1 of the 4 extra pitches is his direct drain; the rest is the on-base channel (he is also a better hitter than his stand-in). So the test confirms the direction and the bullpen share, and cannot isolate the direct channel.
- Opponent's runs allowed next day, restricted to a **different club** next day (otherwise he himself is batting again): +0.058 (−0.081, +0.200), test −0.046 (−0.230, +0.135). Null; the ledger predicts about +0.002.

### Step 6. Is it real, how big, who leads

Real as a trait and as a physical mechanism; negligible in runs.

**Fan-facing definition.** *Pitches Drained: how many more pitches a hitter made opposing pitchers throw than an average hitter would have in the same number of trips to the plate. About two of every three land on the other team's bullpen.*

*Bullpen Pitches Saved (starters): the outs a starter recorded beyond the average start, turned into the pitches his bullpen did not have to throw.*

2025 hitters, 400+ PA (full top and bottom 10 in `results/leaders_2025_*.csv`):

| leaders | pitches/PA | drained | trailers | pitches/PA | drained |
| --- | --- | --- | --- | --- | --- |
| Matt Olson | 4.38 | +357 | Ernie Clement | 3.18 | −416 |
| Marcell Ozuna | 4.46 | +341 | Yainer Diaz | 3.30 | −334 |
| Mike Trout | 4.50 | +340 | Jeremy Pena | 3.29 | −328 |
| Bryson Stott | 4.40 | +285 | Josh Naylor | 3.36 | −317 |
| Kyle Schwarber | 4.25 | +263 | Michael Harris | 3.39 | −317 |

Next-days value of those totals: +0.20 runs for Olson, −0.27 for Clement.

Careers 1998-2025: Bobby Abreu +5,169 (about +3 runs in 17 seasons), Adam Dunn +4,054, Jayson Werth +3,749, Jim Thome +3,200, Curtis Granderson +3,169. Trailers: Vladimir Guerrero −4,557, A.J. Pierzynski −3,699, Robinson Cano −3,521, Jose Altuve −3,433, Nomar Garciaparra −2,892. (`results/leaders_career_*.csv`)

### Step 7. Starter length → bullpen saving (the mirror)

Built into line 3 above. 2025 leaders in bullpen pitches saved: Garrett Crochet 657 (+0.51 runs), Cristopher Sanchez 601, Tarik Skubal 577, Framber Valdez 521, Bryan Woo 518. Most left to the bullpen among 15+ starts: Cal Quantrill −287, Charlie Morton −240. Careers: Justin Verlander 7,307 pitches (+5.7 runs in 21 seasons), Roy Halladay 6,569, Mark Buehrle 5,674, Curt Schilling 5,605, CC Sabathia 5,446.

Direct check without the pitch coefficient: a team's runs allowed tomorrow per extra out by today's starter, −0.0031 (−0.0081, +0.0027), test −0.0015 (−0.0083, +0.0053). Same sign and size as the ledger's −0.0026, and not distinguishable from zero.

Not done: catcher game-calling carry-over; a fielder's range changing the ball-in-play mix.

### Tried and dropped

- Starter-season × batting-team fixed effects for the same-game value (mechanical bias inside a game).
- The trait-based same-game estimate (inconsistent with the per-pitch evidence; see above).
- Crediting the on-base channel (already owned by on-base value in every other respect; reliability 0.45).
- Pitches by the top-3 in the last 3 days as the state variable: +0.011 runs per 10 pitches (0.0004, 0.021), test +0.006 (−0.007, +0.021). Kept in the log, not used; the count of top relievers used yesterday is easier to read.

## Threats

- **The value coefficient is not significantly different from zero.** Every run figure here is the mechanism priced at a point estimate of 0.0009 runs per bullpen pitch. The interval includes zero and negative values. Sizes are upper-bounded, not established.
- **Managers hide the effect.** They rest tired relievers and ride the starter. The cost may be paid in ways total runs do not show in three days: injuries, roster shuttles, lost leverage. Win probability showed nothing either, but with wide intervals (±0.2 percentage points per 10 pitches).
- **Residual confounding in step 2.** Heavy bullpen use follows blowouts, extra innings and bad starts. I control for those and use team-season effects; the days 4-7 placebo is clean for bullpen results. The unexplained next-day *win* reduced form (−0.064) says some opponent-quality leakage remains in the chain test.
- **Top-3 reliever "unavailable" is measured as "pitched yesterday".** Top relievers pitch after close games, so U1 also marks "yesterday was a tight game". The test-era estimate does not confirm the fit-era one.
- **Same-day form.** A starter with poor command throws more pitches and is also worse later. This biases the per-pitch same-game estimate upward; it is zero anyway. The instrumented version avoids it and is also zero.
- **The unexplained trait result.** If the +0.03 were real through a channel other than pitch count (teammates learning the pitcher's stuff, for instance), a patient hitter would be worth several runs a season to teammates. The per-pitch test rejects that for pitches actually seen, but I could not explain the trait coefficient or the −1.3 beside it. This is the main open question.
- **Openers and planned short starts** are charged to the starter in line 3. That is the manager's plan, not the pitcher's failure. It matters from 2018 on.
- **Double counting.** The ledger adds no runs: every line is offset. The on-base channel is deliberately not credited. A hook caused by runs allowed is charged twice in different currencies (runs for the runs, load for the outs left); that is intended, since both costs are real, but a lead who disagrees can net out the results-driven part.
- **Doubleheaders:** the regressions count the earlier game of the day as "yesterday"; the ledger ignores same-day carry-over. 1998-99 pitch counts are partly imputed.
- **One fixed coefficient for 28 seasons.** Bullpens are used differently now (more pitches, shorter outings). The test-era total (0.0011) is close to the fit-era one (0.0009), both with wide intervals.
- **Coding risk.** One analyst, no independent replication. The conservation identities are checked in code on every run. Scratch tables were deleted to save space; `build.py` → `common.py` → `fatigue.py` → `hitters.py prep|reg|hit|reg2` → `credit.py` → `evidence.py` rebuilds everything in about 10 minutes.

## Next

1. **Resolve the trait anomaly** (a day): find why later teammates' adjusted results load −1.3 on the hitter's quality. Candidates: sacrifice bunts and fielder's choices after he reaches, leverage-driven reliever choice, lineup-slot structure. Until then, do not publish any same-game "teammates benefit" number.
2. **Savant pitch data (2021-2025)**: test the tired-reliever link physically. Velocity and spin on zero rest versus rested, same pitcher; and whether a starter's velocity at pitch 90 depends on how hard the first 60 came. That would price fatigue without relying on runs.
3. **Longer horizons**: reliever injured-list stints and roster moves after heavy weeks. If bullpen load has a real cost, it is probably there, not in the next three box scores.
4. **A manager bucket** for openers and planned short starts, so line 3 does not charge a pitcher for a plan.
5. **Ship the descriptive stats** (Pitches Drained, Bullpen Pitches Saved) as fan-facing counts with the honest note that they are worth well under a run a season. They are reliable, portable and easy to explain.
