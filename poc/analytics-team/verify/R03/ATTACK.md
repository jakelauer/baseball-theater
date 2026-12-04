# R03 build adversary: the loud foul

**Verdict: FIX-BEFORE-JUDGING.** The fix adds one binding placebo, plus matching wording in `PREREG.md`. Everything else is clean.

I could not break the development result. After a loud two-strike foul, the next pitch repeats the class less often than after a soft one. That held through every confound I could build. Each held the estimate within about 1.3 points of the primary (−6.37 and −5.86), and none came near zero:

- who the batter is, and the plan against him;
- the catcher and the battery;
- the fouled pitch's quality and exact location;
- the count path;
- the results earlier in the at-bat;
- a "mixing" plate appearance.

The problem is the registered placebo, not the effect.

**The two-back placebo (condition B) cannot see the main confound it stands guard against.** That confound is a plate appearance where the battery is mixing more and loud fouls also happen to fall.

- In a simulated world with no reaction at all, such a plate appearance makes a primary of −6 while the two-back placebo shows only about −1. So condition B passes.
- With the development covariance, the frozen rule passes **65%** of the time in that world.
- A placebo that tracks the confound one-for-one exists, the transition placebo, and it is clean on both development seasons.

Scope:

- Development seasons 2023 and 2024 only.
- For 2025, I read only the parquet schema and the footer: names, types, the row count, and the null counts of seven columns over all rows. No values and no min or max statistics were read. No 2026 file was opened.
- One core, peak 1.21 GB (the judge itself).
- Scripts: `verify/R03/attack/a1_data.py` to `a6_count_path.py`. Outputs: `verify/R03/attack/scratch/*.out`.

## 0. The frozen files and the dry run

- `PREREG.md` is committed (`711863a8`).
- `judge.py 2024`, rerun now from raw files with the committed code, reproduces `scratch/judge_dryrun_2024.out` line for line (`diff` empty apart from my memory line). It needed a peak of 1.21 GB resident memory and 98 seconds.
- The builder's cached unit tables give the same frozen tests: PASS, −6.37 and −5.86. They give the same joint power too: 0.748 and 0.761 against PREREG's "0.75 to 0.76" (`a5`).
- **Operational note.** Under a 3 GB *virtual*-memory cap (`ulimit -v`), the judge crashes with an allocation error inside pandas' merge. Its resident memory is only 1.2 GB. Whoever runs the judge should cap resident memory, not address space.

## 1. Leakage, off-by-one, joins and filters: clean (`a1`, `a5`)

- **Keys.** There are no duplicate (game, at-bat, pitch) keys in either season. `attach_norm`'s `validate="one_to_one"` would have raised.
- **"The next pitch" really is the next pitch.**
  - The pitch number goes up by exactly 1 on every unit, so there are no tracking gaps.
  - The next pitch is by a different pitcher on at most 0.018% of fouls, and by a different catcher on at most 0.018%.
- **Outcome-dependent filters.**
  - A two-strike foul with no next pitch: 0 to 0.03% in the loud, medium and soft arms.
  - A next pitch with no class (pitchouts, unknown types): 0.07 to 0.20%.
  - Both are negligible and similar across arms.
- **Unit counts.** An independent rebuild from raw Savant gives 49,097 and 49,594 units, equal to the cache.
- **History features.** These checks found no violations in either season:
  - one back the same class always means a run of 2 or more;
  - a switch always means a run of 1;
  - one and two back the same class means a run of 3 or more;
  - looks are at least the run minus 1, and never more than the pitch number;
  - earlier two-strike fouls never outnumber the pitch number;
  - the 0-based pitch number plus 1 equals Savant's `pitch_number`;
  - every unit has two strikes.
- **Leakage.** Nothing after the foul enters except the outcome. The usage norm is C04's earlier-days norm, through `harness.prior_cum`.
- **Sign.** Raw repeat rates are loud 34.8 against soft 40.7 (2023), and 32.9 against 39.2 (2024). The estimate's negative sign is the raw sign.
- **Medium minus soft flips sign under adjustment.** Raw it is +0.6 and +2.0. With the class alone held it is −2.6 and −1.9.
  - The reason is the mix: 69 to 71% of medium fouls are fastballs, against 47 to 48% of soft ones. Fastballs repeat more.
  - The registered dose condition ("medium at or below soft") is therefore a within-class statement. It is legitimate, and the strata carry it.

## 2. Who the batter is, the catcher, and the plan (`a2`, `a2b`)

Loud minus soft, points, with the primary's estimator and game-clustered errors:

| Added to the primary | 2023 | 2024 |
|---|---|---|
| (primary) | −6.37 [−8.21, −4.52] | −5.86 [−7.73, −3.98] |
| Batter × fouled class fixed effects (he crushes this class, so it's avoided anyway) | −6.43 | −5.60 |
| Batter × class × balls | −6.56 | −5.22 |
| Pitcher × batter (the matchup's plan) | −3.89 [−8.81, +1.02] | −6.95 [−12.04, −1.85] |
| Batter × game (his form tonight) | −4.63 [−9.25, +0.00] | −6.38 [−11.19, −1.56] |
| Plate-appearance fixed effects (loud and soft fouls inside one at-bat) | −2.91 [−9.29, +3.47] | −5.67 [−12.34, +0.99] |
| Catcher | −6.24 | −5.94 |
| Pitcher × catcher (the battery) | −6.50 | −6.25 |
| Catcher × game (the catcher's plan tonight) | −5.65 | −5.82 |
| Errors clustered by pitcher, or by batter, instead of game | −6.37, half-width 2.0 or 1.8 | −5.86, half-width 2.0 or 2.1 |

"A hitter who fouls hard is a better hitter, so pitchers mix anyway" does not explain it. The batter fixed effects already hold who he is. Holding what he does to *this class* changes little.

The tight cells (matchup, batter-game, plate appearance) leave a third to half of the sample. So I re-ran the primary on exactly the rows each one keeps (`a2b`). Pooled over the two seasons:

| Specification | Tight | Primary on the same rows |
|---|---|---|
| Plate-appearance fixed effects | −4.23 [−8.84, +0.38] | −5.55 [−7.98, −3.11] |
| Batter × game | −5.47 [−8.80, −2.13] | −6.06 [−7.95, −4.17] |
| Pitcher × batter | −5.36 [−8.90, −1.83] | −5.59 [−7.65, −3.53] |
| Stratum with a 0.25 ft × 0.2 zone-height location grid instead of `zone` | −5.29 [−6.86, −3.71] | −5.63 [−7.03, −4.22] |
| History fully interacted with the stratum | −5.09 [−6.59, −3.59] | −5.85 [−7.23, −4.46] |

- Every tighter control costs 0.2 to 1.3 points, and never more.
- The plate-appearance fixed effect is the one test that holds any at-bat-level mixing propensity fixed. It keeps about three-quarters of the effect, but its interval is wide.
- **Reading:** a truer size may be nearer −5 than −6. PREREG's power table already gives 0.62 at −5. It is a power risk the lead should know about, not an artefact.

## 3. The fouled pitch: quality, location, type boundary (`a2`)

| | 2023 | 2024 |
|---|---|---|
| Speed, spin and movement against his season mean for the type (deciles) | −6.41 | −5.86 |
| Pitcher × exact pitch type fixed effects | −6.80 | −6.41 |
| Only pitchers who don't throw both a cutter and a slider or sweeper (no cutter/slider mislabel possible) | −6.92 | −6.01 |
| Fouled pitch not FC, SL or ST | −7.15 | −3.29 [−5.69, −0.88] |

- A "flat pitch that is then abandoned" doesn't explain it.
- Neither does a mislabel across the fastball/breaking line.
- The 2024 drop on non-FC/SL/ST fouls does not repeat in 2023. It matches S2's season-to-season swaps. The site should not rank classes, as PREREG already says.

## 4. Two-strike count paths (`a2`, `a6`)

- **By balls** (2023, then 2024):

  | Balls | 2023 | 2024 |
  |---|---|---|
  | 0 | −4.5 | −6.4 |
  | 1 | −2.7 | −5.8 |
  | 2 | −5.4 | −4.8 |
  | 3 (full count) | −11.1 | −7.9 |

  - Every cell is negative. The full count is the strongest in both seasons.
  - A 2025 reader should not mistake the pooled number for a constant across counts.
- **Earlier two-strike fouls.** First two-strike foul of the at-bat: −6.6 and −5.0. After an earlier one: −4.9 and −6.5.
- **The fouled pitch was a repeat or a switch:** −6.5 / −6.8 (2023) and −6.1 / −5.4 (2024).
- **Results earlier in the at-bat** (Rowan's whiff effect: a whiff makes the battery repeat and makes a loud foul less likely).
  - Adding earlier whiffs, called strikes, balls and fouls *on the fouled class* in this at-bat gives −6.36 and −5.86.
  - Adding the previous pitch's result and how strike two came (whiff, called or foul, and whether on this class) gives −6.39 and −5.76.
  - With the full path × stratum as one fixed effect: −6.41 and −5.32.
  - The arms are balanced on these to within 0.02 to 0.06 per at-bat.
- **Class-switch history.** Adding the switch count and switch rate earlier in the at-bat gives −6.30 and −5.84.

## 5. The placebo that can't fail (`a2`, `a3`, `a5`). This is the fix

**The confound B guards against.** PREREG's B is the pitch two before the foul being the same class, inside strata that already fix whether the pitch one before was the same class. PREREG reads a placebo-only failure as "selection on the plate appearance's history can't be ruled out." The obvious such selection is a plate appearance where the battery mixes more than its norm, for any reason (the plan against this hitter tonight, the catcher, the hitter's approach), and where loud fouls also fall more often. That world needs no reaction to the foul to produce a negative primary.

**Why B is nearly blind to it.**

- Inside the strata, the two-back outcome moves in opposite directions in the two previous-pitch strata:
  - when the fouled pitch was a repeat, more mixing makes "two back the same" less likely;
  - when it was a switch, more mixing makes "two back was this class again" more likely.
- Pooled, the two nearly cancel.
- The simulation (`a3`) has three classes, a latent stickiness per plate appearance, loud fouls more likely when stickiness is low, and **no reaction**:

| Fake primary | Registered placebo B | B when the foul was a repeat / a switch | Transition placebo | Switch-rate placebo |
|---|---|---|---|---|
| −3.97 | −0.48 | −3.50 / +2.76 | −3.93 | +3.52 |
| −5.54 | −1.57 | −6.11 / +3.06 | −5.74 | +5.66 |
| −7.32 | −1.05 | −6.71 / +4.32 | −7.25 | +7.13 |
| −9.42 | −2.32 | −10.52 / +5.11 | −9.56 | +11.31 |

- B picks up 12 to 28% of the fake effect, so it stays inside ±2. At −7.3, B's 4-point gap passes too.
- With the development covariance (`a5`), a world with a fake primary of −6 and B at −1.2 **passes the frozen rule 65% of the time** (0.648 and 0.646). Noise alone does not pass the primary, but this confound would pass the whole rule. So a 2025 PASS would not rule it out.

**What the data say about that confound.** Not much of it is present. The effect itself is clean on development data.

| Check (loud minus soft, same strata, fixed effects and pitch-number and prior-foul dummies as B) | 2023 | 2024 |
|---|---|---|
| **Transition placebo:** the pitch two back the same class as the pitch one back | −0.73 [−2.76, +1.30] | +1.61 [−0.42, +3.64] |
| Switch-rate placebo: share of the at-bat's earlier transitions (up to the previous pitch) that switched class | +1.23 [−0.07, +2.53] | −0.20 [−1.49, +1.10] |
| Registered B, foul was a repeat / a switch | +0.57 / +0.66 | +5.35 / −0.65 |

- Under the confound, the transition placebo tracks the primary one-for-one. Pooled it is +0.44, against a primary of −6.12.
- The plate-appearance fixed effect (section 2) points the same way.
- B's split by stratum is not stable across seasons (+5.35 in 2024 against +0.57 in 2023). So B's positive lean is noise, not a structure I can name.

**The exact fix** (needs an amended, committed PREREG before `judge.py 2025` runs):

1. **In `r03.py`, add `m_placebo_trans(f)`.** It is identical to `m_placebo2` except that the outcome is `(L.pv1 == L.pv2).astype(float)`. It uses the same rows (`pre2` not missing), strata `st`, fixed effects for pitcher and batter, pitch-number and prior-foul dummies, and game clusters.
2. **In `frozen_tests`, store it** as `o["trans"]`, with its influence `o["psi_trans"]`.
3. **In `judge_conditions`, extend `c_placebo`** with `and abs(tr[0]) <= PLACEBO_BAND and p[0] <= tr[0] - PLACEBO_GAP`. B's two rules are kept unchanged.
4. **In `joint_power`, add the new statistic** to the joint normal.
5. **In `judge.py`, print the new row** beside B.
6. **In PREREG's table, add a step "B2. Transition placebo"** with the same band and gap. Record the development values: −0.73 and +1.61; gaps −5.64 and −7.47.
7. **In PREREG's "What each outcome would mean", change the placebo-only line.** "B fails" means the history lean cannot be ruled out. "B2 fails" means the at-bat's mixing explains the switch.
8. **In PREREG, state the change and its reason.** B is structurally blind to plate-appearance mixing (`a3`). The new condition was chosen for that reason. Its development values were seen before it was registered.

**Cost.** Joint power at the pooled development estimates falls from 0.75–0.76 to 0.68–0.69. In the confound-only world, the pass rate falls from 0.65 to 0.000.

**Not recommended: replacing B with B2.** That raises power to 0.88. But it would swap a committed placebo for one whose development value is better, so it is a forking-path move. Adding B2 costs 7 points of power and keeps the committed test intact. The choice is the lead's.

## 6. The other marks: can each one fail?

- **Primary (≤ −4, interval below 0).** It can fail.
  - Under a true value of 0, it passes with negligible chance, since its standard error is about 0.95.
  - Under the tight-control size of about −5, PREREG's own table gives 0.85 for this condition.
- **Gate 2 (no exit speed minus soft, within ±2).** It can fail, and it is powered.
  - The 2025 footer shows exit speed null on 0.669 of all rows, against 0.671 and 0.666 in development. So the no-exit-speed arm should be about the same size, around 5,600 fouls, with a standard error of about 0.75.
- **Dose.**
  - Loud minus medium has its interval below zero. This correlates +0.82 with the primary, so it is largely implied by the primary but not redundant.
  - Medium minus soft at or below 0 passes about half the time under a null. It is a weak mark, but it is registered as a sign check, and PREREG doesn't oversell it.
- **N1** is reported, not in the verdict. Its window logic is unit-tested (`test_r03.py`), and I didn't find a defect.

## 7. The 2025 judge's columns and gate 1 (`a4`)

- All 41 columns the judge reads exist in `2025.parquet`, with the **same Arrow types as 2023 and 2024**. The file has 119 columns and 712,528 rows in one row group.
- **Footer null shares over all rows.** No values were read: these are only the footer's null counts, not restricted to fouls or to the regular season.

  | Column | 2023 | 2024 | 2025 |
  |---|---|---|---|
  | `launch_speed` | 0.671 | 0.666 | 0.669 |
  | `zone` | 0.004 | 0.004 | 0.004 |
  | `pitch_type` | 0.004 | 0.004 | 0.004 |
  | `description` | 0 | 0 | 0 |
  | `bat_speed` | 0.799 | 0.555 | 0.536 |
  | `intercept_ball_minus_batter_pos_y_inches` | 0.799 | 0.555 | 0.537 |
  | `game_type` | 0 | 0 | 0 |

- **Gate 1** (exit speed on at least 80% of unit fouls) is therefore very likely to pass at about 0.88. The two describe-only bat-tracking reads will print, since their fill is about 46%, above the 20% threshold.
- Gate 1 is a data gate, not evidence. Reading it this way gives no information about the primary.
- **What I could not check without values:**
  - whether 2025 Savant uses a `description` or `pitch_type` code that the frozen maps don't know. A new pitch code would fall out as an unclassed pitch and drop its units; it would not flip a sign;
  - whether `game_type` uses the same "R" code.

  The judge prints the unit count and arm sizes first. If the 2025 unit count is far from about 49,000, that is the place to look.

## 8. NOTES traps

| Trap | Status |
|---|---|
| The night is a confound | Game, pitcher-game and catcher-game fixed effects keep the effect (rows I and J in DEV-RESULT; −5.65 and −5.82 here) |
| Pitcher adaptivity | Row H and `a6`: earlier whiffs on the class tonight and in this at-bat change nothing |
| Pulled pitchers / pitch count | A new pitcher between the foul and the next pitch: at most 0.018% |
| Platoon selection | Side is in the norm; batter fixed effects |
| `sz_top` drift, front-of-plate location | `zone` is only a stratum. The finer location grid costs 0.3 points. It is the same source in 2025 |
| Negative controls must share the confounding | N1 does. The transition placebo added in §5 does, by construction |
| Freeze the comparator | Soft (≤ 75 mph) is fixed in `r03.py` |
| Don't burn the judge | 2025 values untouched by the builder (by code) and by me (footer null counts only, disclosed in §7) |
| 2026 limits | `judge.py 2026` prints VOID before reading data |

## Files

- `poc/analytics-team/verify/R03/attack/a1_data.py`: raw-data checks (keys, gaps, the next pitch's pitcher and catcher, filters by arm, raw signs).
- `poc/analytics-team/verify/R03/attack/a2_confounds.py`: batter, catcher, matchup, plate-appearance, location, type-boundary, count-path and placebo rows.
- `poc/analytics-team/verify/R03/attack/a2b_same_sample.py`: tight fixed effects against the primary on the same rows, pooled.
- `poc/analytics-team/verify/R03/attack/a3_placebo_sim.py`: a synthetic world with mixing plate appearances and no reaction.
- `poc/analytics-team/verify/R03/attack/a4_schema.py`: the 2023–2025 schema and footer null counts.
- `poc/analytics-team/verify/R03/attack/a5_marks.py`: history consistency, the transition placebo, and the joint power of the three placebo rules.
- `poc/analytics-team/verify/R03/attack/a6_count_path.py`: earlier results on the class, and the strike-two path.
- Outputs: `poc/analytics-team/verify/R03/attack/scratch/*.out`. The judge rerun is `judge_2024_rerun.out`. `extra_<season>.parquet` is small and git-ignored scratch.
