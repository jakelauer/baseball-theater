# C06 blind rebuild: the first look at a pitch type tonight

**Verdict: AGREES.** I rebuilt C06 from the prose of `pocs/C06/PREREG.md` alone. Both co-primaries land on the builder's development numbers in both seasons I rebuilt.

- **Co-primary A (whiff per swing).** 2024 is +5.02, against the builder's +5.2, a gap of 0.18 points. 2025 is +6.45, against +6.3, a gap of 0.15 points. Both estimates sit well inside the builder's intervals.
- **Co-primary B (swing rate in the fixed box).** 2025 is −12.93 with a 97.5% interval of −18.05 to −8.40. The builder's dry run gave −12.97, with −18.06 to −8.49. The gap is 0.04 points.

No ambiguous reading moves either estimate by more than 0.2 points.

One borderline difference is worth knowing. On 2024, my 95% interval for A starts at −0.06, while the builder's starts at +0.2. So a 2024 dry run of the full rule would fail A on my build and pass it on his. The estimates are the same within 0.2 points. Only the interval's lower edge, which sits right at zero, differs. This does not touch the 2026 judge, which runs the builder's frozen code.

## What I read, and what I did not

- **Read:** `COMMON.md`, `screen/NOTES.md`, `pocs/C06/PREREG.md`, and the shared library `poc/analytics/lib/harness.py` and `pitches.py`, which COMMON.md and the prereg name.
- **Not read:** the builder's `pocs/C06/*.py`, `DEV-RESULT.md`, and anything in `pocs/C06/scratch/`.
- **Not opened:** no 2026 file, and no raw feed in `statsapi_raw_1_2026/`. The script refuses any target season but 2024 or 2025, and any history season outside 2023 to 2025.
- **Code:** `verify/C06/rebuild/rebuild.py`.
- **Outputs:** `verify/C06/rebuild/out/`, with one JSON file and one log per season and variant.
- **Cost:** each run took about 60 seconds on 1 core (`taskset -c 0`, BLAS at 1 thread), at a peak of 1.05 GB.

## Result against the builder

All numbers are points per 100: whiffs per 100 swings for A, and swings per 100 box pitches for B. The rebuild uses the frozen model. That means fixed effects for each pitcher-game × type × side × count, the seven covariates, and B's extra distance-from-middle term. The bootstrap resamples games 1,000 times with seed 6, through `harness.cluster_boot`, and the intervals are percentiles.

| Read | Builder | Rebuild | Inside the builder's interval? |
|---|---|---|---|
| A 2024 | +5.2 [+0.2, +10.7] | **+5.02 [−0.06, +9.99]**, se 2.54, 24,044 swings (10,509 treated, 13,535 control) | Yes. Gap 0.18 |
| A 2025 | +6.3 [+1.8, +11.0] | **+6.45 [+1.40, +11.39]**, se 2.51, 23,961 swings (10,778 treated, 13,183 control) | Yes. Gap 0.15 |
| A pooled | +5.7, se 1.4 (2023–25) | +5.74, se 1.79 (2024–25 only, inverse-variance) | Same centre. The builder's 2024–25 figures alone pool to +5.82, se 1.77 |
| B 2025, 97.5% | −12.97 [−18.06, −8.49] | **−12.93 [−18.05, −8.40]**, se 2.09, 26,090 box pitches | Yes. Gap 0.04 |
| B 2024 | not quoted | −9.05 [−12.91, −4.65] at 95%, se 2.19, 25,754 box pitches | Not comparable |
| B pooled | −10.8, se 1.2 (2023–25) | −11.08, se 1.51 (2024–25 only) | Consistent |

The intervals are 95% unless marked. The rebuild's season standard errors are about 2.5 for A and 2.1 for B. Three seasons of that size would pool to se 1.45 and 1.24, the builder's 1.4 and 1.2.

Other quantities the prereg quotes, reproduced:

- The share of located 2025 pitches inside the box is **0.466**, the prereg's 2025 value. In 2024 it is 0.458.
- **Raw rates on 2025.** First looks get whiffs on 28.3% of swings, against 22.0% after 3 or more looks. In the box, first looks get swings on 58.9% of pitches, against 64.2%.

### The full pass rule, as a dry run on development seasons

| Season | Holm order | A | B | P1 term | Neighbour, A | Neighbour, B |
|---|---|---|---|---|---|---|
| 2025 | B first (z 6.2), then A (z 2.6) | **PASS**: +6.45, 95% interval above zero | **PASS**: −12.93, 97.5% interval below zero | −1.26 [−4.99, +2.45], ok | −5.05, opposite sign, ok | +4.07, opposite sign, ok |
| 2024 | B first (z 4.1), then A (z 2.0) | FAIL: 95% interval [−0.06, +9.99] touches zero | **PASS**: −9.05 | +0.69 [−3.24, +4.54], ok | −4.83, opposite sign, ok | +0.58, opposite sign, ok |

On 2025, the rebuild reaches the same exit as the builder's dry run: both pass, in the same Holm order. The builder's pooled neighbour terms were −3.6 on A and +3.8 on B. Mine pool to about −4.9 and +2.3. Each has the same opposite sign as the builder's, so each gate passes.

Every shared data gate passes in both seasons:

- about 712,000 pitches;
- a typed share of 0.992;
- `cls` missing on 0.34%;
- a league whiff per swing of 0.253;
- more than 10,000 treated and 13,000 control swings.

B's own gates pass too: 99.6% of pitches are located, and the box shares above sit within 0.466 ± 0.05.

## Where the prose was ambiguous, and which reading I chose

None of these changes the verdict. The three I could test as variants moved the estimates by at most 0.2 points (table below).

1. **Whose games set the 30-game half-life.**
   - The prose says "faded with a 30-game half-life" and does not say whose games.
   - I used the pitcher's own appearances for usage, and the hitter's own games for his norms.
   - Each earlier game gets weight 0.5^((this game − that game) / 30).
   - Same-day games never count, doubleheaders included, through `harness.prior_cum`.
2. **The usage denominator.**
   - "At least 15% … on at least 100 faded pitches" does not say whether untyped pitches count.
   - I divided by every faded pitch he threw to that side, and required that denominator to be at least 100.
   - Variant `usage_typed`, which counts typed pitches only, moved A by −0.13 at most.
3. **Shrinkage targets.**
   - The prose gives each shrink's weight (200 swings, 50 PAs, 10 swings, 5 swings) but not what it shrinks toward.
   - I used last season's league rates only, so nothing peeks at the current season.
   - Those are the league whiff per swing for that type (the hitter's norm, and the pitcher's tonight), the league whiff per swing for all types (the hitter against this pitcher), and the league pitches per plate appearance.
4. **Pitches per plate appearance, faded or not.**
   - Only the whiff norm says "faded".
   - I faded both, following NOTES' default own-norm rule.
   - Variant `nofade_ppa` moved the estimates by 0.14 at most.
5. **"Donor swings that can never be units."**
   - I read this as every swing outside the base sample, whatever its dose.
   - So the dose-1 and dose-2 first looks, which are left out of the comparison, are not donors.
   - Variant `donor_units` adds them as donors. It moved A by +0.12 on 2024 and +0.17 on 2025, and B by 0.04 at most.
6. **"Tonight, before this pitch."** The prose says "before this pitch" for the type share only. I applied the same cut-off to the pitcher's whiff-so-far control. The hitter-against-pitcher control uses his earlier plate appearances, across all types.
7. **His pitch count before this pitch.** I read this as the pitcher's pitches in this game before this pitch, not within the plate appearance.
8. **A pitcher change mid-plate-appearance.**
   - I counted "the hitter's 2nd or 3rd plate appearance against this pitcher" from the plate appearances in which this pitcher threw him a pitch.
   - "The first pitch of its type inside the current plate appearance" is counted per pitcher.
   - This is very rare.
9. **The trip-3 indicator.** I read it as the hitter's 3rd plate appearance against this pitcher.
10. **B's outcome and box.**
    - A swing is a whiff, foul or ball in play, matching A.
    - A hit-by-pitch counts as a take.
    - Pitches with missing `cls` or missing location are dropped.
    - "Distance from the box middle" is the straight-line distance in feet from (0, 2.5). The box spans 1.6 to 3.4 ft, so its middle height is 2.5.
11. **The neighbour.**
    - **Who he is.** "The hitter faced just before this one (one lineup spot earlier)". `unified_*` has no lineup column, so I used the batter of this pitcher's previous plate appearance in the game.
    - **What his earlier trips cover.** "He had seen 0 of this type in his earlier trips" does not say whether his plate appearance just before ours counts. I chose his trips *before* that plate appearance, the same "earlier" cut as the hitter's own dose.
    - **The other reading** counts that plate appearance too (`*_nb_incl` in the outputs). It gives A terms of −3.39 (2024) and −1.25 (2025), and B terms of +1.35 and +1.81.
    - Both readings have the opposite sign to the own effect, so both gates pass in both seasons. They do differ in size, and the builder's pooled +3.8 on B falls between my two readings. This is the one sentence I would tighten (below), though it cannot change a development verdict.
12. **P1's units.**
    - The rule says "size under half the same-type effect". It compares a slope per log(1 + pitches) with a 0-or-1 contrast, which are not the same unit.
    - I compared the absolute coefficients, using the same-type effect from the model that holds the P1 term.
    - "Other-type dose" counts every earlier pitch from him to this hitter that was not this type, untyped pitches included.
    - It did not matter: P1's interval covers zero in both seasons.
13. **Which model gives A's estimate.** I took A's estimate and interval from the main model, without the P1 or neighbour terms. The prereg describes those terms as added for their gates. Adding P1 moves A by 0.06 at most.

### Sensitivity variants (95% intervals)

| Variant | A 2024 | A 2025 | B 2024 | B 2025 |
|---|---|---|---|---|
| main | +5.02 [−0.06, +9.99] | +6.45 [+1.40, +11.39] | −9.05 | −12.93 |
| `donor_units` | +5.14 [+0.07, +10.07] | +6.62 [+1.62, +11.67] | −9.02 | −12.89 |
| `nofade_ppa` | +5.05 [−0.07, +9.98] | +6.47 [+1.38, +11.43] | −9.07 | −12.79 |
| `usage_typed` | +5.02 [−0.06, +9.99] | +6.32 [+1.31, +11.24] | −9.07 | −12.81 |

The 2024 lower edge of A crosses zero between readings (−0.07 to +0.07). That is why the 2024 dry-run verdict on A is a coin flip across builds, while the estimate itself is stable.

## Sentences worth tightening (not blocking)

The judge runs the builder's frozen code unchanged, so these affect only how well the prose documents that code.

- "The term is 'he had seen 0 of this type in his earlier trips'": say whether the neighbour's plate appearance just before this hitter's counts.
- "Faded with a 30-game half-life": say whose games, and what each shrink pulls toward. For example: "the pitcher's own games; shrunk toward last season's league rate for the type".
- "Donor swings that can never be units": say whether the dose-1 and dose-2 first looks, which are dropped from the comparison, count as donors.
- P1's "size under half the same-type effect": say which coefficient is compared, given the different units.

## Bottom line

The prose is precise enough to rebuild C06. A blind build reproduces A to within 0.2 points in both seasons, and B on 2025 to within 0.04 points. The full rule's 2025 dry run gives the same verdict as the builder's (both pass, B tested first). Nothing in the rebuild suggests the development numbers depend on a hidden choice. One reading is fragile: whether A's 2024 interval clears zero. It is not part of the 2026 judge.
