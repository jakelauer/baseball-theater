# C06 development result: the first look at a pitch type tonight

Statcast 2023, 2024 and 2025 only. No 2026 data was opened. No Retrosheet data is used.

## In plain words

- Late in a game, a hitter sometimes gets a pitch type this pitcher has not shown him in his earlier plate appearances tonight. He swings at it less, and the swings he does take miss more often.
- Across three seasons, a first look drew about **6 more whiffs per 100 swings** than a pitch type the hitter had already seen three or more times.
- **Per pitch, whiffs do not rise.** Whiff per pitch was flat (+0.5, −0.5, +0.5 points), while swings per pitch fell about 6 points and contact about 6–7 (build adversary, `verify/C06/ATTACK.md` F2). So most of the per-swing whiff effect comes from fewer swings, which is co-primary B. The swings given up are mostly ones that would have made contact. Inside the box, the swings taken still miss more (2025: +6.7 [+1.8, +12.8]). That compares like with like: the same pitcher, the same night, the same pitch type, the same count and the same batting side.
  - It held in each season: +5.4, +5.2 and +6.3 points.
  - 2025 was opened only after the model was frozen, and it replicated.
- Two things support the idea that this comes from the hitter's eyes:
  - it is specific to that pitch type, since looks at other pitch types do nothing;
  - the more looks he has had, the fewer whiffs.
- The pitcher's unveiled pitch is not faster and not located differently.
- What remains unproven is the cause. The pitcher picks the moment to show a new pitch. An instrument built only from his pre-game habits could not tell the hitter's ignorance apart from the pitcher's timing: it is positive on average but very noisy.
- A sister measure, suggested by the round-2 learning lens, is much bigger and steadier: hitters **swing about 11 points less at a first look inside a fixed box over the plate**. The lead promoted it to **co-primary B**, beside the whiff measure (co-primary A), with Holm across the two (see PREREG.md).
- **Related prior work.** Lane and Riley (Down on the Farm, 6 March 2025) say in the visible preview that batters do better the more looks they get at a pitch. Their method is paywalled.
- **C06's novelty is the design**: exposure counted per pitch type from earlier plate appearances; a first look compared with 3+ looks inside the same pitcher-game, type, side and count; the other-type placebo, a neighbour placebo and adaptivity controls; and a pre-registered judge.

## Sample and split

- **Seasons**: 2023 and 2024 chose the variant; 2025 was the untouched replication; 2026 is the judge.
- **Swings per season**: 9,203–10,809 treated (never shown this type in earlier PAs tonight) and 12,717–14,465 control (shown 3+ times). They come from 2,244–2,419 games.
- Intervals are 95% game-cluster bootstrap, 1,000 reps, seed 6. Pooled numbers are inverse-variance pooled across seasons.
- The definitions are in `PREREG.md`. The code is `c06.py` (module), `develop.py` (runs), `diagnostics.py` (descriptive splits), `judge.py` (frozen test) and `test_c06.py` (toy checks).

## The primary measure

Whiff points per 100 swings, first look minus 3+ looks, in the frozen model (fine pitch types).

| Season | Estimate [95% interval] | Raw rates (first look / 3+ looks) | Frozen rule |
|---|---|---|---|
| 2023 | +5.40 [+1.05, +10.06] | 0.291 / 0.230 | pass |
| 2024 | +5.24 [+0.22, +10.66] | 0.287 / 0.223 | pass |
| **2025 (replication)** | **+6.28 [+1.83, +11.03]** | 0.283 / 0.220 | pass |
| Pooled 2023–25 | +5.67 (se 1.40) | | |

- The 3-group variant ("grp") was not chosen. Its values were +2.55, +6.03 and +3.88 (2025 shown for disclosure only).
- With the screen's exact covariates (no adaptivity controls, no trip term), the estimate is +4.1, +4.4 and +5.3. The adaptivity controls do not shrink the effect.

## Placebos and negative controls

| Check | 2023 | 2024 | 2025 | Reading |
|---|---|---|---|---|
| P1: other-type dose (per log unit), gating | −2.8 [−6.9, +0.8] | +0.8 [−3.0, +4.7] | −1.2 [−4.8, +2.7] | null; ok each season |
| P2: some other type never shown (control units) | −8.3 [−22.5, +5.3] | +1.7 [−13.4, +15.6] | +1.5 [−12.4, +13.6] | uninformative: too wide to fail, not evidence |
| P3: neighbour (one lineup spot earlier) never shown it | −0.3 [−5.5, +4.9] | −4.3 [−9.5, +0.7] | −5.9 [−11.2, −0.8] | within the lineup-offset spread (−7 to +7); pooled −3.6 (se 1.5) |
| Hitter's own effect with P3 in the model | +7.5 | +3.6 | +6.9 | survives |
| NC: speed minus his own tonight, mph | −0.00 | +0.01 | +0.02 | null: unveiled pitches are not sharper |
| NC: share in the fixed box, points | −1.6 [−3.8, +0.7] | +1.0 [−1.4, +3.3] | −1.1 [−3.5, +1.2] | null: not located differently |

The neighbour placebo is not cleanly null, so it gets its own entry below.

## Secondary reads

| Read | 2023 | 2024 | 2025 | Pooled |
|---|---|---|---|---|
| S1 plan instrument, 2SLS (first-stage t) | +2.1 [−7.7, +11.3] (26.8) | +9.0 [−1.7, +19.4] (25.8) | −0.0 [−9.8, +10.5] (28.6) | +3.4 (se 3.1) |
| S1 same sample, plain least squares | +4.0 | +4.3 | +0.5 | |
| S2 slope per log unit of same-type dose | −4.2 [−5.9, −2.4] | −4.6 [−6.3, −2.4] | −2.2 [−4.0, −0.5] | −3.7 (se 0.6) |
| S2 other-type slope | +0.3 | +1.4 | −0.5 | null |
| **S3 = co-primary B: fixed-box swing rate, first look minus 3+** | −10.4 [−14.7, −6.0] | −9.0 [−13.2, −4.8] | **−13.0 [−17.3, −8.9]** | −10.8 (se 1.2) |
| B's neighbour placebo (gating: not the same sign with ≥ half the size) | +6.5 [+1.7, +11.6] | +0.8 [−3.6, +5.9] | +4.1 [−0.4, +8.7] | +3.8 (se 1.4) |
| Run value, milliruns per pitch (description only) | +0.3 [−9.5, +9.8] | −0.3 [−8.2, +7.8] | −3.7 [−12.5, +5.3] | cannot resolve |

## Dose-response (descriptive)

Whiff points against a first look, by the number of earlier-PA looks at that type (all doses, swings).

| Looks | 1 | 2 | 3 | 4–5 | 6+ |
|---|---|---|---|---|---|
| 2023 | −3.7 | −5.7 | −5.7 | −6.3 | −10.4 |
| 2024 | −3.3 | −6.0 | −5.7 | −7.0 | −10.5 |
| 2025 | −0.7 | −0.5 | −3.8 | −3.6 | −4.7 |

- This is a graded decline, not a one-step switch, so the 0-against-3+ contrast is the right primary.
- It matches the learning lens's independent probe: about −3 at one look and −7 at five or more, on 2023–24.
- In 2025 the first two looks barely mattered. That is why "never seen against any look" was only +0.5 there.
- Pitcher adaptivity, as NOTES.md describes it, would push the gradient the other way: a pitch that keeps getting whiffs from a hitter gets thrown to him more.

By family (primary contrast):
- fastballs: +4.8, +9.2 and +6.5;
- breaking balls: +6.5, −1.6 and +9.4;
- offspeed: +2.8, +6.7 and −0.4.

Every family is noisy. Only the pooled estimate is meant to be read.

## Threats

1. **The pitcher chooses the moment (the selection caveat).**
   - The whiff-so-far controls, the speed and location negative controls and the null P1 all fail to show selection. P2 is too wide to count (about ±13 points).
   - The adversary also checked whether pitchers show new pitches to hitters weak against them: his later-days whiff rate against the type differs by under half a point. B's other-type term (+3.2 to +4.5 per log unit) shows B is mostly, not purely, type-specific. It is now printed beside B.
   - But the one design set before the pitch is chosen, the plan instrument, is too noisy to confirm the effect (+3.4 ± 6.0 pooled) and cannot rule out zero.
   - So the claim stays a fact about outcomes, never a cause.
2. **The neighbour placebo is not null, and it runs opposite to the own effect.**
   - When the previous hitter had not seen the type, this hitter whiffs slightly *less* (−3.6 pooled) and swings in the box slightly *more* (+3.8).
   - A pitcher-or-night confound would push the neighbour term the same way as the hitter's own term. It goes the other way, and the hitter's own effect survives it, so it cannot fake the result.
   - The frozen gate (the lead's decision) fails a co-primary only if its neighbour term has the same sign and at least half the size. The ±3 gate the learning lens proposed is dropped.
   - The adversary's reading, adopted here:
     - It lies within the spread of other lineup offsets (2–4 places earlier, 1–4 later: about −7 to +7 points).
     - It is one small swing increase seen twice through the per-swing arithmetic.
     - It is located in control units and in trip 2.
     - No mechanism was found among side, usage, on-deck recency, the neighbour's PA length, dose or location.
     - Its sign carries no information either way.
   - The learning lens's version of this placebo was null; theirs counts a neighbour who saw the type only in an earlier trip as zero.
   - There is also no sign of the dugout sharing information, which is C07's idea.
3. **Power** (frozen Holm rule; the lead accepted A's power):
   - **With the neighbour terms truly 0 (the headline):** A passes with chance 0.52 at +5.7 and 0.28 at +4.0. B passes with chance 0.98 at −10.9 and 0.54 at half of it.
   - With the neighbour terms at their development values: A 0.60 and B 1.00. That figure was first registered and overstated A's power by about 9 points.
   - The neighbour gate fails a true effect by chance about 1 time in 6.
   - A FAIL on A with a positive estimate is likely even if the effect is real.
4. **Related prior work.**
   - Lane and Riley (Down on the Farm, 6 March 2025, Statcast 2021–24, starters) say batters do better against a pitch the more they see it, beyond times through the order. Their method and numbers are paywalled. `[read: https://downonthefarm.substack.com/p/how-variety-and-repetition-impact (preview only)]`
   - So C06's novelty is the per-pitch-type, first-look, other-type-placebo design and its pre-registered test, not the idea that repeated looks help hitters.
5. **Variant budget.** 14 primary-type specifications in all (listed in PREREG.md). The 2025 replication was run on the frozen one only.
6. **A mechanical bias that was caught.**
   - The first version of the whiff-so-far control was built from the analysis swings' own outcomes. Under cell fixed effects that makes it anti-correlated with the outcome (coefficient about −4.5).
   - It now uses only swings that can never be units.
   - The treatment estimate moved little: 2024 grp went from +5.1 to +6.0.
7. **Cold start in 2023.** There is no Statcast 2022 here, so the earlier-days norms start empty, and early-2023 starts are excluded until a pitcher has 100 earlier pitches to a side.
8. **2026 data.**
   - Location may be at mid-plate. This touches co-primary B only, which has its own location gates (box share within 0.466 ± 0.05); if they fail, B gets no verdict.
   - `dre` is empty, so run value is skipped.
   - Whiff is rebuilt from `call`/`desc`. This was dry-run on a synthetic extract, and 0 rows differed.
   - The count is stored before the pitch, the same as Savant (checked in the fetcher code).
   - A pitching change in the middle of a plate appearance may be credited differently by the Stats API. That is a minor effect.
9. **Run value** cannot be resolved in one season (interval half-width about 9 milliruns per pitch), as the screen said.

## Callout sentence

"He has not shown this hitter the slider tonight. When hitters do swing at a pitch type they haven't seen yet tonight, they miss more often." (per swing; never claim more misses per pitch)

Co-primary B: "Hitters tend to watch a new pitch go by, even over the plate."

## Files

- `poc/analytics-team/pocs/C06/c06.py`, `develop.py`, `diagnostics.py`, `judge.py`, `test_c06.py`, `PREREG.md`, `DEV-RESULT.md`.
- Logs (git-ignored) in `poc/analytics-team/pocs/C06/scratch/`:
  - `select_v0.log` (discarded run);
  - `select.log`;
  - `replicate_v1.log`, `replicate_v2.log`, `replicate_v3.log` and `replicate.log` (the latest, with power at both neighbour assumptions);
  - `judge_nomatch_2025.log` (crash-path test);
  - `diagnostics.log`;
  - `dryrun_2025.log`;
  - `choice.json` and `replicate.json`.
