# The count ledger: valuing every pitch from Retrosheet pitch strings (1998-2025)

## Summary (max 250 words; the lead reads this first)

I valued 19.2 million pitches. Each plate appearance's (PA's) run value splits exactly into **the count battle** (every pitch before the last) and **the last pitch**.

- **The battle is small but is the part that belongs to the player.** It is 2.4% of a PA's variance, yet repeats between half-seasons at r = 0.73 (hitters) and 0.68 (pitchers) in 2015-25. The last pitch repeats at 0.31 and 0.26.
- **The battle travels with the player; the last pitch does not.** For players who changed teams, battle value carries to the next year at r = 0.76 and 0.67, the same as for stayers. Last-pitch value drops from 0.48 to 0.30 (hitters) and 0.38 to 0.21 (pitchers) on a move.
- **Catchers have a real share of the battle.** Comparing the same pitcher with different catchers, a catcher's battle value repeats (split-half r 0.38-0.42) and follows him to a new team (r 0.37 and 0.54, 80 movers in all). Worth about ±6 to ±10 runs a season. One face-validity worry is flagged.
- **Pitch drain: the mechanism is real, the value is not established.** Each extra early pitch costs a starter 0.14-0.18 batters faced. But the replacing bullpen PA is *better* for the defence, so the swap alone costs the pitch-seer's teammates about 0.3 runs per 600 PA. Direct estimates of the total run −0.1 to +1.9. Bullpen hangover: null.
- First-pitch and two-strike-foul stats are repeatable styles worth under a run a season.

## Verdict table

| idea | status | one-line evidence |
| --- | --- | --- |
| M1 / P1 count-battle ledger | supported | Exact split (error < 1e-9). Battle split-half r 0.73 / 0.68 (hitters / pitchers, 2015-25) against 0.31 / 0.26 for the last pitch |
| M1 as a credit question: is the battle the portable part? | supported | Movers' year-to-year r: battle 0.76 / 0.67, last pitch 0.30 / 0.21; stayers 0.73 / 0.65 and 0.48 / 0.38 |
| M1: does splitting improve what carries over? | supported for hitters, inconclusive for pitchers | Next-year error falls 0.16 runs per 600 PA for hitters (0.05 to 0.29); pitchers 0.11 (−0.08 to 0.30); movers alone inconclusive |
| I20 "where value is made" profile | supported as a descriptive stat | Five pieces sum to the PA value; leaderboards below look sensible |
| P18 first-pitch value | refuted as a value stat, supported as a style | First-pitch swing rate split-half r 0.89, but first-pitch run value 0.12 (hitters) and 0.02 (pitchers) |
| P17 / H17 two-strike survival | supported as repeatable, tiny in runs | Foul rate per two-strike swing r 0.33; one standard deviation is about 0.6 runs a season |
| H5 / P16 pitch drain: starter leaves sooner | supported | −0.14 (1998-2014) and −0.18 (2015-25) batters faced per extra early pitch, tight intervals |
| H5 / P16 pitch drain: worth runs to teammates | inconclusive (small either way) | Swap channel −0.3 runs per 600 PA for a top-5% pitch-seer; four direct estimates run −0.1 to +1.9, two of four exclude zero |
| H6 bullpen hangover | refuted (null) | +0.0003 runs per bullpen PA per 10 pitches the day before (−0.0001 to +0.0007); 2015-25 the same |
| M3 catcher's share of the count | supported, with a flag | Same-pitcher comparison: split-half r 0.38-0.42; movers 0.37 (fit) and 0.54 (test); one well-known framer ranks last in 2025 |
| M3: does removing the catcher make pitchers more portable? | inconclusive | Change in movers' r: +0.01 to +0.02, intervals include zero; the move is about 0.6 runs per pitcher-season |

## Details

### 1. The ledger

**Definitions.**
- *Linear weight*: the average change in expected runs for an event type (single, walk, strikeout…) in that season. I used the prior study's event classes and run-expectancy changes [read: poc/war/events.py].
- *Count value* `V(balls, strikes)`: the season's mean linear weight of every PA that passed through that count.
- *Run swing of a pitch*: `V(count after) − V(count before)`. For the last pitch it is `linear weight − V(count before)`.
- *Count battle*: the sum of swings of all pitches before the last. *Last pitch*: the final swing. They sum to `linear weight − V(0-0)` exactly. The check in `build.py` passes to 1e-9.

**Conservation.** Every swing is credited once: plus to the hitter, minus to the pitcher. No team total moves. The ledger only says *when* in the PA the value was made.

**Pitch-string grammar** (Retrosheet's codes [memory], checked against the characters that occur in the files):
- Skipped, not pitches: `1 2 3` (pickoff throws), `+` (catcher pickoff follows), `*` (blocked ball), `.` (play not involving the batter), `>` (runner going), `N` (no pitch).
- Ball: `B`, `I` (intentional), `P` (pitchout), `V` (automatic ball, including pitch-clock violations from 2023).
- Strike: `C` called, `S` swinging, `M` missed bunt, `Q` swing on pitchout, `T` foul tip, `K` unknown strike, `A` automatic strike (pitch clock), `L` foul bunt, `O` foul-tip bunt.
- Foul (adds a strike below two): `F`, `R`.
- Ends the PA: `X`, `Y` (in play), `H` (hit batter). `U` (unknown) makes the PA unusable.

A PA is usable when the string is present, has no unknown pitch, and the count I rebuild before the last pitch equals Retrosheet's own balls and strikes fields. Intentional walks are left out (the manager's choice).

| seasons | usable PAs | why not |
| --- | --- | --- |
| 1998 | 93.1% | 6.3% missing strings |
| 1999 | 97.9% | 1.6% missing |
| 2000-2025 | 99.2% to 99.7% | almost all are intentional walks (0.3-0.8%); count mismatches ≤ 0.02% |

Full table: `results/parse_quality.csv`. Count values by season: `results/count_values.csv`. Example, 2025 (runs, hitter's side):

| balls \ strikes | 0 | 1 | 2 |
| --- | --- | --- | --- |
| 0 | −0.005 | −0.046 | −0.103 |
| 1 | +0.029 | −0.021 | −0.086 |
| 2 | +0.093 | +0.030 | −0.047 |
| 3 | +0.204 | +0.139 | +0.049 |

### 2. Player stats

Split: fit era 1998-2014, test era 2015-2025 without 2020. Nothing here was tuned, so both eras are shown as two readings. *Split-half* = a player's odd games against his even games, at least 150 PA in each half. *Year-to-year* = at least 300 PA in both years. *Mover* = one team in each season, and a different one. Intervals are 95%, bootstrapped over players.

**Reliability (correlation r), test era** (fit era in `results/reliability.csv`; it agrees):

| stat (per PA) | hitters split-half | hitters, movers next year | pitchers split-half | pitchers, movers next year |
| --- | --- | --- | --- | --- |
| whole PA | 0.36 (0.31, 0.41) | 0.37 (0.22, 0.49) | 0.33 (0.28, 0.38) | 0.26 (0.13, 0.39) |
| count battle | 0.73 (0.70, 0.75) | 0.76 (0.71, 0.81) | 0.68 (0.64, 0.71) | 0.67 (0.58, 0.75) |
| last pitch | 0.31 (0.26, 0.35) | 0.30 (0.16, 0.43) | 0.26 (0.21, 0.31) | 0.21 (0.09, 0.34) |
| taken pitches | 0.65 | 0.72 | 0.61 | 0.65 |
| swung-at pitches | 0.26 | 0.26 | 0.29 | 0.26 |
| pitches per PA | 0.77 | 0.79 | 0.61 | 0.49 |

Sample sizes: 2,705 hitter-seasons and 1,790 pitcher-seasons for split-half; 239 hitter movers, 155 pitcher movers.

**Player-level test (the owner's correction).** A correctly assigned credit should not change when only the teammates change. The battle passes: movers carry it as well as stayers do (hitters 0.76 against 0.73; pitchers 0.67 against 0.65). The last pitch fails for both sides: stayers 0.48 and 0.38, movers 0.30 and 0.21. So part of what is booked to a player on the last pitch belongs to his surroundings (park, fielders, catcher, and luck that a team context keeps repeating). The fit era shows the same pattern (battle 0.72 / 0.65 for movers; last pitch 0.43 / 0.19).

**Does splitting improve what carries over?** I predicted next year's whole-PA value per PA from this year's. Models were fitted on pairs ending by 2014 and scored on pairs starting 2015 or later (1,619 hitter pairs, 977 pitcher pairs).

| model | hitters: error, runs per 600 PA | change vs whole | pitchers: error | change vs whole |
| --- | --- | --- | --- | --- |
| whole PA value | 15.22 | — | 15.84 | — |
| battle + last | 15.06 | −0.16 (−0.29, −0.05) | 15.73 | −0.11 (−0.30, +0.08) |
| taken + swung | 15.10 | −0.12 (−0.28, +0.03) | 15.81 | −0.03 (−0.08, +0.02) |
| first pitch + rest of battle + last | 15.06 | −0.16 (−0.29, −0.04) | 15.71 | −0.13 (−0.30, +0.06) |

The fitted weights say a run of battle predicts about 1.1 runs next year for hitters and 0.96 for pitchers. A run of last pitch predicts 0.54 and 0.36. The gain is real for hitters but small (1%), because the battle is only 2.4% of the variance. For movers alone (208 and 134 pairs) the gain has the same sign and is not significant.

**First pitch (P18).**
- 2015-25: 61% of first pitches are strikes. The PA is worth −0.024 runs after a first-pitch strike and +0.037 after a ball.
- Pitchers: first-pitch strike rate split-half r 0.53; it travels with movers (0.54).
- Hitters: first-pitch swing rate is the most stable thing measured (r 0.89) but is a style. PAs that begin with a swing average −0.005 runs, with a take +0.002. First-pitch run value barely repeats (0.12 hitters, 0.02 pitchers).

**Two-strike survival (P17 / H17).**
- 53% of PAs reach two strikes (48% before 2015). There are 0.27 two-strike fouls per PA.
- A two-strike foul has a swing of exactly zero in the ledger: the count does not move. Its value is what it avoided. A two-strike swing that ends the PA averages −0.044 runs, so a foul saves about 0.04.
- Fouls per two-strike swing: mean 0.384, standard deviation 0.035 among 400-PA hitters; split-half r 0.33 (0.28, 0.37); movers 0.42. One standard deviation is about 13 fouls, or 0.6 runs a season.
- It correlates 0.24 with two-strike run value and 0.09 with whole-PA value. Real, small, already inside the hitter's own line.

**Profile ("where a player's value is made", I20).** Pieces that sum to the PA value: first pitch, rest of the battle, last pitch before two strikes, last pitch with two strikes. A second cut: taken pitches against swung-at pitches. Pieces other than the whole do not average zero across the league, so leaderboards are measured against the league-average PA.

2025 leaders, count-battle runs (our stat; ≥ 400 PA; Retrosheet ids; files `results/leaders_2025_*.csv`):

| hitters, top | runs | hitters, bottom | runs | pitchers, top | runs | pitchers, bottom | runs |
| --- | --- | --- | --- | --- | --- | --- | --- |
| sotoj001 | +12.7 | harrm004 | −8.5 | skubt001 | +14.0 | palla001 | −8.1 |
| torrg001 | +11.1 | rafac001 | −8.3 | gausk001 | +8.0 | senza001 | −8.0 |
| tuckk001 | +10.9 | sosal001 | −8.2 | salec001 | +7.5 | quinj001 | −6.5 |
| schwk001 | +10.0 | baezj001 | −8.2 | crocg001 | +6.8 | sorij002 | −5.9 |
| guerv002 | +9.5 | stort001 | −7.9 | freek001 | +6.5 | sengk001 | −5.4 |
| olsom001 | +8.5 | chouj001 | −7.2 | woo-b001 | +6.3 | marqg001 | −5.4 |
| tatif002 | +8.1 | marta008 | −7.0 | gilbl002 | +5.8 | kochj001 | −5.0 |
| seagc001 | +8.1 | ortij005 | −6.5 | webbl001 | +5.5 | warrw001 | −5.0 |
| friet001 | +7.6 | mangj001 | −6.5 | boydm001 | +5.3 | bellb002 | −5.0 |
| troum001 | +7.5 | crowp001 | −5.6 | greeh001 | +5.3 | fedde001 | −4.8 |

The profile shows types. One 2025 hitter was +11 in the battle and +1 on the last pitch; the top last-pitch hitter was +7 and +72. One Colorado starter was +6.5 in the battle and −26 on the last pitch.

### 3. Pitch drain (H5 / P16) and bullpen hangover (H6)

**Design.** One row per start: 79,113 starts in the fit era, 45,578 in the test era. "Early" means the starter's first nine batters, a fixed window. Every regression compares a starter with his own other starts that season. Intervals are bootstrapped over pitcher-seasons. "Outcome-neutral" extra pitches are pitches beyond what that PA's result usually takes (a walk takes more than a first-pitch out), with early results, strikeouts and walks also held fixed. A second design uses the lineup's pitch-seeing in its other games as the push on pitch count, which does not depend on the starter's day.

**Step 1: more pitches, earlier exit. Supported.**

| | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| batters faced per extra early pitch (outcome-neutral) | −0.143 (−0.149, −0.138) | −0.176 (−0.182, −0.170) |
| same, lineup-trait design | −0.340 (−0.383, −0.303) | −0.375 (−0.435, −0.315) |

About seven extra pitches cost the starter one batter (under six in recent years). The lineup-trait number is larger because a patient lineup keeps seeing pitches all game; it is not a per-pitch effect.

**Step 2: is the bullpen PA better for the offence than the starter PA it replaces? No, it is worse.** Runs per PA for the offence, after removing each batter's own usual level (per 1,000 PA):

| who is pitching | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| starter, first time through the order | −8.3 | −8.0 |
| starter, second time | +1.0 | +1.8 |
| starter, third time | +8.0 | +7.3 |
| relievers | −9.5 | −5.7 |

For the swap itself I took the first three PAs after each starter's exit. I compared the relievers who pitched them with the starter (his rate in other games plus the league's times-through-the-order penalty at that point). The offence does **worse** by 0.015 runs per PA in the fit era (0.0146, 0.0151) and 0.011 in the test era. Every season from 1998 to 2025 has the same sign.

**Step 3: the size for a hitter.** Among 400-PA hitters, pitches per PA against starters has a standard deviation of 0.25; the top 5% are +0.4. Such a hitter moves about 23-25 PAs a season from the starter to the bullpen. Through the swap alone that **costs** his teammates about 0.3 runs per 600 PA (0.4 to 0.6 at the extreme).

**Step 4: direct estimates of the whole effect on later teammates** (PAs 10 to 36 of the game, batter-adjusted), turned into runs per 600 PA for a top-5% pitch-seer:

| design | 1998-2014 | 2015-2025 |
| --- | --- | --- |
| outcome-neutral early pitches | −0.1 (−1.0, +0.8) | +1.3 (+0.5, +2.2) |
| lineup-trait design | +1.9 (+0.3, +3.2) | +1.4 (−0.6, +3.4) |

Two of four exclude zero, all on the positive side. The effect is as large in PAs 10-18, when the starter is nearly always still pitching, as in PAs 19-36. So if it is real, it is a starter who is tired or having an off day, not the bullpen swap. Both designs lean positive for reasons that are not drain. Extra pitches partly signal a starter without his command that day. Patient lineups differ from others in ways my quality control may miss.

**Reading.** A starter does leave sooner. The run value to teammates is somewhere between −0.4 and about +2 runs per 600 PA for the most extreme hitters, and near zero for most. It would be a transfer inside the offence: credit to the pitch-seer, debit from the later hitters who faced the weakened pitcher. Nothing moves on defence. It is not new unattributed value: those runs are already in the later hitters' lines. On this evidence I would not move the credit.

**Hangover (H6).** For 72,156 team-games played the day after another game (fit era), I regressed today's bullpen results on yesterday's bullpen pitches within team-season. Result: +0.0003 runs per bullpen PA per 10 pitches yesterday (−0.0001, +0.0007); test era +0.0002 (−0.0003, +0.0006), 41,584 games. A heavy day (+30 pitches) is at most about 0.02 runs the next day. Null.

### 4. Catcher's share of the count (M3)

**Method.** Per season, one row per PA, runs saved from the defence's side. Outcome = pitcher + batter + catcher + plate umpire + home/away, all fitted together by ridge regression (each effect is pulled toward zero by a fixed number of "prior PAs"). Penalties were set before seeing results: pitcher 150, batter 150, umpire 600, catcher 600. Three outcomes:
- *strike-call runs*: swings of taken pitches, each measured against the average taken pitch at that count;
- *battle*: all pitches before the last;
- *whole PA*.

Two variants:
- **joint**: the penalties above;
- **same-pitcher**: pitcher penalty of 1 PA, so a catcher is judged only by how the same pitcher did with him against his team's other catchers that season. This is the assignment's design.

Tests use catchers with 1,500 PA per half (split-half) or 2,500 PA in both years.

| test (r) | joint, fit | joint, test | same-pitcher, fit | same-pitcher, test |
| --- | --- | --- | --- | --- |
| battle, split-half | 0.70 (0.64, 0.74) | 0.75 (0.67, 0.80) | 0.42 (0.33, 0.49) | 0.38 (0.25, 0.51) |
| battle, next year, stayers | 0.67 | 0.67 | 0.45 (0.32, 0.56) | 0.41 (0.26, 0.53) |
| battle, next year, **movers** | 0.37 (0.11, 0.60) | 0.50 (0.23, 0.71) | 0.37 (0.07, 0.56) | 0.54 (0.27, 0.74) |
| strike-call, split-half | 0.68 | 0.64 | 0.38 (0.28, 0.49) | 0.27 (0.11, 0.41) |
| strike-call, next year, movers | 0.27 (−0.01, 0.50) | 0.34 (0.05, 0.60) | 0.22 (−0.10, 0.50) | 0.39 (−0.01, 0.67) |
| whole PA, next year, movers | −0.22 (−0.57, 0.11) | 0.11 (−0.16, 0.39) | — | — |

Movers: 46 catcher pairs in the fit era, 34 in the test era.

**Reading.**
- The joint model's high numbers are partly the team. A catcher's joint value correlates 0.18 (fit) and 0.41 (test) with how his pitchers do *without* him, and stayers repeat far better than movers. With one main catcher per team, a single season cannot fully separate him from his staff.
- The same-pitcher variant removes that. Movers then repeat as well as stayers (0.37 and 0.54 against 0.45 and 0.41). That is the mark of a credit that belongs to the player.
- Size (same-pitcher, shrunk): standard deviation of 6 to 7 battle runs per regular catcher-season, 5th to 95th percentile about −10 to +10. Strike-call runs: standard deviation 8 to 9.
- The whole-PA catcher effect does not follow the catcher. No support for a catcher credit beyond the count.
- Catcher penalty 150 or 2,400 in place of 600 (fit era only): next-year r for battle is 0.63 / 0.65 joint and 0.38 / 0.50 same-pitcher. Heavier shrinkage helps the same-pitcher variant.

**Conservation.** The catcher's credit is his effect times the PAs he caught. Each pitcher he caught is debited the same amount, PA by PA. The battery total and the team total are unchanged.

**Pitcher side.** The typical pitcher-season (300+ batters) moves by 0.55 runs per 700 batters (same-pitcher) or 0.86 (joint); 95th percentile 1.5 to 2.3. For pitchers who change teams, removing the catcher changes the year-to-year r of battle value by +0.011 (−0.006, +0.027) in the fit era and +0.018 (−0.005, +0.038) in the test era. Right sign, not significant. The move is too small per pitcher to show.

2025 catchers, battle runs credited (same-pitcher variant; ≥ 1,500 PA caught): top contw002 +12.4, bailp001 +12.3, kellc002 +7.9, higak001 +5.6, hedga001 +5.3, heint001 +4.8, jeffr002 +4.8, realj001 +4.7, darnt001 +3.8, narvc002 +3.7. Bottom kirka001 −11.7, ohopl001 −9.5, smitw003 −9.2, diaze005 −8.5, trevj001 −7.0, herrj003 −7.0, heimj001 −5.4, murps001 −5.0, peres002 −4.8, langs001 −4.2.

**Flag.** Two of the top three are catchers with strong public framing reputations, and the bottom-ranked one is too [memory]. That catcher's backup rates well, so the same-pitcher contrast is driving it. It could be noise (one season is about half noise), which pitchers each catcher is paired with, or the stat measuring something other than framing (pitch selection; how often hitters swing). I could not compare with Statcast framing: no framing file is in the data folder and I was not to download one.

### Variants tried (multiple comparisons)

- Ledger: one definition.
- Player stats: 16 stats × 2 roles × 2 eras × 4 reliability cuts. Four carry-over models per role.
- Drain: 12 regression specs per era, 2 gap definitions, 2 hangover outcomes. The first run had 8 specs; I added the four PAs 10-18 / 19-36 splits after seeing that the reduced forms and the swap estimate disagreed.
- Catcher: 4 outcomes × 2 pitcher penalties × 3 catcher penalties. "Strike-call runs" and the same-pitcher variant were added after the first joint run looked contaminated by staff quality.

Scripts, run in order from the worktree root: `build.py`, `players.py`, `drain.py`, `catcher.py`, `catcher.py within`. Logs and tables are in `results/`.

## Threats

- **Selection in count values.** Better hitters reach better counts, so `V(count)` mixes the count with who gets there. A hitter's battle value partly reflects that he is the kind of hitter who gets to 3-1. This affects meaning, not the exact sum.
- **Battle and last pitch are not independent.** The overlap term is 1.7% of variance. A hitter who swings early has a battle near zero by construction.
- **The mover tests are small.** 239 hitter, 155 pitcher and 34 catcher movers in the test era. Movers are not a random sample of players.
- **The carry-over test is predictive.** The owner's WAR is reflective. I use prediction only as evidence of which part of the record is the player's own.
- **Drain.** "Outcome-neutral pitches" still carry the starter's form that day. The lineup-trait design assumes patience affects later results only through pitch counts. The swap gap uses pitchers' rates from other games, shrunk; the manager's choice of which reliever comes in is taken as it happened. The per-pitch exit effect was estimated on early pitches and applied to all pitches against starters.
- **Catcher.** One season cannot separate a full-time catcher from his team; the same-pitcher variant measures him against his own backups, so a team with two good catchers shows two zeros. Personal catchers are not separable. The umpire effect is in the model but untested here. The face-validity flag above is unresolved.
- **Double counting.** If catcher battle runs are credited, they must come out of the pitcher's line PA by PA, as done here. Strike-call runs are a subset of battle runs plus called last pitches; crediting both would count twice.
- **Coding risk.** `T` (foul tip) is treated as a strike at any count; a two-strike foul tip that is dropped would be mis-stepped, and such PAs fail the count check and are dropped. Automatic strikes and balls (2023 on) are booked to pitcher and batter like any other pitch. 1998 has 6.9% unusable PAs, not at random across parks.

## Next

- **Use the battle as the fixed part of a pitcher's and hitter's line** in any credit split with fielders: it is settled before contact and travels with the player. Test it in the roster-change test on stints.
- **Multi-season catcher model**: pitcher effects tied across seasons would let traded pitchers and moved catchers separate catcher from staff. Then check against Statcast framing (needs the leaderboard file) and resolve the flagged catcher.
- **Savant pitch data**: split the taken-pitch swing into location (pitcher), call given location (catcher and umpire) and the take decision (batter). That is the proper form of M3 and M4.
- **Drain**: the swap is settled as slightly negative. A clean test of the fatigue channel needs pitch-level velocity (Savant) to see whether extra early pitches lower later stuff.
- **Last-pitch portability**: find what movers lose (park, fielders, catcher) by adding those terms one at a time to the last-pitch value.
