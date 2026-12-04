# R03 development result: the loud foul

## In plain words

With two strikes, a foul ball changes nothing on the scoreboard. The count, the batter and the runners all stay the same. Yet what the battery throws next depends on how hard that foul was hit.

- After a soft foul (75 mph or less), the next pitch is the same kind of pitch about 40% of the time.
- After a loud foul (95 mph or more), it is about 33 to 35%.

Holding fixed the pitcher, the batter, the at-bat so far, the count, the location of the fouled pitch and the pitcher's normal mix, the gap is about **6 points**:

- 2023: −6.4 points [−8.2, −4.5];
- 2024: −5.9 points [−7.7, −4.0].

Both development seasons pass every condition registered for the judge. The judge is 2025, and it has not been opened.

This is the C04 family's "running from a pitch", inside one at-bat. It contradicts the closest public work, which found that the quality of a foul "adds almost nothing" to what comes next (Niesen, November 2026).

## Terms

- **Class:** fastball, breaking ball or off-speed, the lab's shared pitch groups.
- **Repeat:** the next pitch is the same class as the fouled one.
- **Points:** percentage points of repeat rate.
- **Battery:** the pitcher and catcher, plus the dugout. Since PitchCom, whoever calls the pitch.
- **Norm:** the pitcher's usual share of that class at this count against this batter side, from earlier days only. It uses this season plus last, fading with about a 30-game half-life, shrunk to the league. It is C04's norm, reused.

## Data and method

- **Seasons:** Statcast 2023 and 2024, regular season, development only. No 2025 value and no 2026 file was read. For 2025, only column names were read.
- **Unit:** a two-strike `foul`, not a foul tip and not a bunt, with a next pitch in the same plate appearance. That gives 49,097 (2023) and 49,594 (2024) fouls.
- **Exit speed filled:** 88.6% and 88.5%.
- **Arm sizes:**

| Arm | 2023 | 2024 |
|---|---|---|
| Loud | 3,026 | 3,000 |
| Medium | 19,962 | 20,866 |
| Soft | 20,499 | 20,045 |
| No exit speed | 5,610 | 5,683 |

- **Model** (the screen's binding version): a linear probability model of "repeat" with fixed effects for the strata, the pitcher and the batter, plus within-at-bat history dummies (looks at this class, run length, pitch number, earlier two-strike fouls). The strata are class × balls × zone cell × previous pitch same class × usage bin.
- **Errors:** clustered by game, CR1 with absorbed levels counted. Intervals are 95%.
- **Code:** `r03.py` holds the functions, `develop.py` this report's numbers, `judge.py` the frozen test, and `test_r03.py` checks the estimator against brute-force dummy regression.
- **Machine use:** one core, peak 1.2 GB, about 4 minutes a season from raw files.

## The registered tests on development data

| Test (pass rule) | 2023 | 2024 | Pooled |
|---|---|---|---|
| Gate 1: exit speed filled (≥ 0.80) | 0.886 | 0.885 | |
| Gate 2: no exit speed minus soft (within ±2) | −0.11 [−1.59, +1.37] | +0.14 [−1.26, +1.55] | +0.02 |
| **Primary: loud minus soft (≤ −4, interval below 0)** | **−6.37 [−8.21, −4.52]** | **−5.86 [−7.73, −3.98]** | **−6.12 [−7.43, −4.80]** |
| Placebo: two pitches before the foul same class (within ±2; primary ≥ 4 below it) | +1.08 [−0.95, +3.12] | +1.35 [−0.61, +3.30] | +1.22 [−0.19, +2.63] |
| Primary minus placebo (≤ −4) | −7.45 | −7.21 | |
| Placebo B2, added by amendment after the adversary's check: two back same class as one back (within ±2; primary ≥ 4 below it) | −0.73 [−2.76, +1.30] | +1.61 [−0.42, +3.64] | +0.44 [−1.00, +1.87] |
| Primary minus B2 (≤ −4) | −5.63 | −7.47 | |
| Dose: loud minus medium (interval below 0) | −3.95 [−5.77, −2.14] | −4.24 [−6.08, −2.39] | −4.09 |
| Dose: medium minus soft (≤ 0) | −2.09 [−3.05, −1.14] | −1.45 [−2.42, −0.48] | −1.78 |
| Verdict under the frozen rule | PASS | PASS | |

**Power for 2025.** With B2 added, the chance that all conditions pass is 0.68 to 0.69 at the pooled development estimates; it was 0.75 to 0.76 before the amendment. It is 0.80 if B's true value is 0, 0.53 if the true primary is −5, and 0.26 if it is −4. The primary condition alone passes 99% of the time at the development size.

B alone passes about 77% of the time and B2 about 90%. Each has a ±2 band on a point estimate with a standard error of about 1.0.

The adversary's tightest controls cost 0.2 to 1.3 points, so a truer size may be nearer −5 (`verify/R03/ATTACK.md`).

## It survives every control I could build

Loud minus soft, points:

| Model | 2023 | 2024 |
|---|---|---|
| A. Wildcard strata only | −6.13 [−7.92, −4.34] | −5.89 [−7.68, −4.09] |
| B. + within-at-bat history | −6.20 | −5.97 |
| C. + pitcher fixed effects | −6.33 | −6.12 |
| **D. + batter fixed effects (the primary)** | **−6.37** | **−5.86** |
| E. + fouled pitch's speed and movement against his earlier-days norm, and its distance from the heart of the zone | −6.33 | −5.76 |
| F. E + inning, time through the order, outs, bases, score, batter side | −6.35 | −5.82 |
| G. F with pitcher × class fixed effects | −6.58 | −6.05 |
| H. D + tonight's adaptivity: whiffs on this class tonight, hard-hit balls on it tonight, its use before this at-bat (NOTES trap) | −6.71 | −5.97 |
| I. D + game fixed effects: park, tracking calibration, weather (NOTES "the night") | −6.52 [−8.58, −4.45] | −5.85 [−7.95, −3.76] |
| J. D + pitcher-game fixed effects | −6.29 [−9.21, −3.37] | −6.02 [−8.99, −3.05] |
| D with the screen's narrower class list (FA, KN, EP dropped) | −6.27 | −5.84 |

**Balance within the strata.** Loud and soft fouls differ by:
- 0.02 to 0.05 in looks, run length, pitch number and prior fouls;
- 0.001 in the norm;
- under 0.07 mph in speed against his norm, and 0.06 inch in movement;
- 0.02 zone half-widths in location.

They differ visibly on two things only. Swings are 4.9 mph faster on loud fouls. And loud-foul batters' mean foul exit speed is 1.0 mph higher, which the batter fixed effects absorb.

## Placebos and negative controls

| Check | 2023 | 2024 | Reading |
|---|---|---|---|
| Two-back placebo (binding) | +1.08 | +1.35 | Clean by the rule, but it leans positive in both seasons, so it is the main power risk |
| H3's pre-foul placebo, one back, without the previous-pitch stratum (S3) | −2.28 [−4.27, −0.28] | −3.30 [−5.23, −1.38] | Loud fouls fall more often on a pitch that was itself a switch. That is selection on observed history, which the previous-pitch stratum absorbs. Expected, as the screen found |
| N1 night control: the fouled class's use against its norm over the pitcher's last 15 pitches before this at-bat | +1.05 [+0.31, +1.79] | +0.75 [+0.05, +1.45] | Small and positive. With game fixed effects: +1.05 and +0.38. A night where the battery already avoided this pitch would push this negative; it is positive. Controlling for it (row H) makes the primary slightly larger |
| No exit speed minus soft (gate 2) | −0.11 | +0.14 | Missing exit speeds behave like soft fouls, so dropping them is harmless |

## Secondary reads

| Read | 2023 | 2024 |
|---|---|---|
| S1. Same exact pitch type | −7.13 [−8.84, −5.43] | −7.31 [−9.01, −5.60] |
| S2. Fastball fouls | −7.29 [−10.32, −4.26] | −3.54 [−6.62, −0.47] |
| S2. Breaking-ball fouls | −5.08 [−8.21, −1.95] | −7.76 [−10.71, −4.80] |
| S2. Off-speed fouls | −6.02 [−11.30, −0.74] | −3.78 [−8.94, +1.38] |

Every class runs the same way. The sizes swap between seasons, so the site should not rank classes.

## Describe-only

**The dose.** Each exit-speed bin minus soft, ± the 95% half-width:

| mph | 75–80 | 80–85 | 85–90 | 90–95 | 95–100 | 100–105 | 105+ |
|---|---|---|---|---|---|---|---|
| 2023 | −2.3±1.2 | −3.6±1.4 | −0.4±1.7 | −0.6±2.0 | −5.7±2.4 | −4.4±3.1 | −9.8±3.9 |
| 2024 | −1.1±1.2 | −0.7±1.4 | −1.5±1.7 | −4.2±1.9 | −6.3±2.4 | −4.5±3.0 | −6.4±4.1 |

It is a ramp in 2024 and lumpy in 2023, as the screen found. The robust shape is "loud below medium, medium at or a little below soft". That is what is registered.

**Does switching pay?** The next pitch, repeat minus switch:

| | 2023 | 2024 |
|---|---|---|
| After loud fouls: strikeouts | +3.5 [−0.8, +7.8] | −0.1 [−4.4, +4.2] |
| After loud fouls: run value | −1.9 [−5.3, +1.4] | +2.3 [−0.9, +5.5] |
| After soft fouls: strikeouts | +2.7 [+1.4, +3.9] | +1.5 [+0.2, +2.8] |

After soft fouls, repeating goes with more strikeouts. That is not causal, because the battery repeats when the pitch is working. After loud fouls there is no edge either way. **R03 describes a habit. It does not say the habit is right or wrong.**

**Effort, not just contact.**
- Holding bat-speed quintile, loud minus soft is −5.23 [−8.26, −2.21] (2023, bat tracking from July only) and −5.03 [−7.06, −3.01] (2024).
- Within loud fouls, the fastest 40% of swings add −5.2 (very wide) and −8.5 [−13.6, −3.4].
- Within soft fouls, fast swings add −0.9 and −1.1, near zero.

The contact drives it, and a hard swing behind a hard foul may add a second dose.

**Where the ball met the bat** (the direct check of Niesen).
- The deepest-contact fifth (the hitter was late) *raises* the repeat rate by +2.50 [+0.51, +4.49] and +3.28 [+1.99, +4.57], holding exit-speed bin.
- Holding contact depth, loud minus the rest is −5.0 and −5.2.

So both the exit speed and the contact point move the next pitch. "Adds almost nothing" does not hold on 2023–2024.

**A personal trait?** The pitcher split-half was −0.00 and −0.50, but only 6 and 8 pitchers had 8 or more fouls in each arm and half. That is uninformative. Show no per-pitcher numbers.

## Against the screen's probe

My primary is 0.3 to 0.6 points smaller than the screen's model D (−7.01 and −6.19). Four changes the build was required or chose to make account for it:

1. The norm uses earlier days only, at the exact count and batter side, not a season norm that includes the game.
2. The pitch classes are the lab's shared ones.
3. Rows alone in a fixed-effect level are dropped.
4. The errors carry a CR1 correction.

The intervals widen by about 5%. None of this moves the conclusion.

## Threats that remain

1. **The two-back placebo leans positive** (+1.2 pooled, interval touching zero). If 2025 puts it past +2, the registered rule fails while the effect stands. That is a "Describe" outcome, not a refutation. The lead may want to know this in advance (see below).
2. **Information, not luck.** As in C04, a loud foul tells the battery the hitter is on that pitch. The switch may be the right call. R03 claims a habit, not an error.
3. **Who reacts.** The catcher or the dugout often calls the pitch [memory]. Mound visits and timeouts aren't in Statcast, and a visit would be a mediator anyway.
4. **One judge season, and the fill rate is unknown.** 2025's exit-speed fill on fouls is the judge's to read. Gate 1 stops the run below 80%, with no re-thresholding.
5. **The 2023 norm has no previous season** (no 2022 file), so it leans on the league early in 2023. The 2025 judge uses 2024 plus 2025.
6. **The zone cell is Savant's front-of-plate `zone`.** It is only a stratum, both arms share it, and the 2025 judge uses the same source. The 2026 zone change doesn't apply.
7. **Many looks at the same data.** There are about 55 contrasts across H3, the wildcard, the screen and this build, against one primary fixed before this build ran. The primary sits 6 to 7 standard errors from zero in each season, so multiplicity can't produce it.
8. **The best alternative** is the pitcher's count-by-count pitch mix (Savant and FanGraphs). Its earlier-days version is the norm here, and the 6 points come on top of it. The public null from Niesen (2025–2026 bat tracking, no exit-speed split) is the claim this contradicts.

## Prior art

- **Eric Niesen, "The Anatomy of a Foul Ball"** (The Mad Science of Pitching, 25 November 2026). It finds that controlling for "the pitch that was fouled and where the ball met the bat adds almost nothing to what comes next" [read via the screen's fetch summary: https://ericniesen.substack.com/p/the-anatomy-of-a-foul-ball]. This is the public null R03 contradicts.
- **Nate Rowan, "The Whiff Effect"** (UCSAS 2020 poster). After a whiff, pitchers repeat more [read via the screen: https://statds.org/events/ucsas2020/posters/ucsas-14-uconn_poster_presentation_final.pdf]. R03 is the mirror image after a loud foul.

## Reuse (one implementation each)

- `poc/analytics/lib/pitches.py:GROUP` provides the pitch classes.
- `poc/analytics-team/pocs/C04/retreat.py`:
  - `load_season` and `usage_norm` provide the earlier-days norm, through `poc/analytics/lib/harness.py:prior_cum`;
  - `_decayed_prior` provides the speed and movement norms for row E;
  - `season_day` and `WINDOW` are reused too.
- New code is in `r03.py`. It covers the sequence features, the sparse fixed-effects estimator with CR1 influence functions, the tests and the joint power.

## Callout sentence

"With two strikes, a foul changes nothing on the scoreboard. But when it's hit 95 mph or harder, the battery throws that kind of pitch again about 6 points less often on the very next pitch than after a soft foul: running from a pitch, inside one at-bat."

This is subject to the 2025 judge.

## Files

- `poc/analytics-team/pocs/R03/r03.py`
- `poc/analytics-team/pocs/R03/develop.py`
- `poc/analytics-team/pocs/R03/judge.py`
- `poc/analytics-team/pocs/R03/test_r03.py`
- `poc/analytics-team/pocs/R03/PREREG.md`
- `poc/analytics-team/pocs/R03/DEV-RESULT.md`
- Scratch, git-ignored: `scratch/units_<season>.parquet`, `scratch/dev.out`, `scratch/judge_dryrun_<season>.out`
