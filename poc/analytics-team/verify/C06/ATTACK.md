# C06 build adversary (verify section B)

**Verdict: FIX-BEFORE-JUDGING.** The development result is not an artefact of leakage, an off-by-one, a bad join, the count, the inning, times through the order, game state, or hitter skill. But three things must change before 2026 is opened:

1. the judge can crash in a way that reads as a verdict;
2. co-primary A's callout and its "what it would mean" text say something the data contradict;
3. the power table and the neighbour-placebo text rest on an assumption that does not hold.

None of the fixes changes the estimator, the cells, the covariates, the pass marks or the Holm rule.

Scope: Statcast 2023, 2024 and 2025 only. No 2026 file, folder or metadata was opened. Raw-feed code was tested only on the three 2024 sample feeds in `round2/scratch/data/feeds/`. Every run used one core (`taskset -c 0`, one BLAS thread) under a 4 GB virtual-memory cap, about 1 GB resident. Bootstrap: 200 game-cluster reps, seed 6, for the probes; 1,000 for the power and plane checks. Scripts are in this folder, and logs are in `scratch/`.

## Must fix before judging

### F1. The judge crashes, with exit code 1, when no pitch can be located

- **What happens.** Suppose `statsapi_raw_1_2026/DONE` exists but the raw feeds' keys match no extract rows: a key change, a schema change, or a wrong folder.
  - `use_raw_plate` then sets every `px`/`pz` to NaN.
  - `integrity()` correctly marks B INVALID.
  - But `c06.analyze` still fits `nc_box`, `s3_box_swing` and `p3b_box_nb` on an empty frame. `fe_fit` raises `ValueError: zero-size array` at `g.max()`.
- **How I showed it.** `C06_RAW_DIR=verify/C06/scratch/raw_nomatch` (one 2024 feed plus `DONE`), then `judge.py 2025`. Log: `scratch/judge_nomatch_2025.log`. All four B gates printed FAILED, then the traceback.
- **Why it matters.**
  - PREREG says that if B is INVALID, "A is tested alone on its 97.5% interval". Instead, A gets no verdict.
  - Python's traceback exit code is **1**, which the judge defines as "neither passes". A crash would be read as a FAIL.
- **Exact fix.** Any equivalent change is fine.
  - `c06.analyze(d, ..., box_valid=True)`: compute `nc_box`, `box_n`, `s3_box_swing` and `p3b_box_nb` only when `box_valid`.
  - `judge.main`: call `c06.analyze(d, B=B, seed=SEED, full=True, box_valid=box_ok)`.
  - `c06.verdict`: when `not box_valid`, test A alone at 97.5% and set `out["B_box"] = {"pass": None, "level": None, "order": 2, ...}` without reading `R["s3_box_swing"]`. Also guard the B print lines in `judge.main`.
  - Wrap `main` so any exception exits **2** (INVALID), never 1:
    ```python
    try: sys.exit(main(int(sys.argv[1])))
    except Exception as e: print(f"C06: INVALID (crash: {e!r})"); sys.exit(2)
    ```
  - Re-run the no-match test. It should print A's verdict at 97.5% and "B INVALID".
- **Related.** With only a handful of located pitches (the builder's 2024 plumbing run: 10 against 31 box units), `fe_fit` does run. The rule then behaves as written.

### F2. Co-primary A is co-primary B counted again: whiffs per *pitch* do not change

A is whiff per **swing**. B shows that first looks are swung at less. So I decomposed every base-sample pitch (dose 0 or 3+) into outcomes per pitch, in the frozen model (`attack.py`, `attack4.py`):

| Per pitch, first look minus 3+ looks (points) | 2023 | 2024 | 2025 |
|---|---|---|---|
| whiff | +0.46 [−0.84, +1.85] | −0.46 [−1.79, +0.85] | +0.51 [−0.83, +1.73] |
| swing | −5.3 | −6.3 | −6.6 |
| contact (foul + in play) | −5.8 | −5.8 | −7.2 |
| swing at in-zone pitches (Savant zone 1–9) | −9.7 | −10.4 | −13.5 |
| swing at out-of-zone pitches | +0.8 | −2.8 | −2.0 |

- **What this means.**
  - A first look draws **the same number of whiffs per pitch**. The hitter swings less, mostly by taking strikes, and the swings he gives up are ones that would have made contact.
  - Whiffs per swing rise because the same whiffs are divided by fewer swings.
  - So A and B are **one swing-decision finding seen twice**, not two independent facts. Holm across them is still a valid error control, but "both pass" is not two confirmations.
- **What is wrong in PREREG as written.**
  - Callout A says first looks "draw more swings and misses than pitches the hitter has already seen". Read per pitch, as a fan would, the dev data contradict it in all three seasons.
  - "Both PASS: a fresh season shows that first looks are both taken more and missed more" is also wrong. They are taken more. Misses per pitch are flat.
- **Exact fix (text plus one descriptive print).**
  - Reword callout A per swing, e.g. "When hitters do swing at a pitch type they haven't seen tonight, they miss more often." Or drop A's callout and let B's carry the fact.
  - Rewrite the "Both PASS" line: "first looks are taken more; when swung at they are missed more often; misses per pitch are unchanged".
  - Add a **pre-registered descriptive read**, not gating, that the judge prints: whiff per pitch and contact per pitch on `primary_units(d, swings=False)` with the frozen model.
- **Is part of A beyond composition?** Partly. Inside the zone, the swings taken still miss more (+2.4, +8.0, +6.7). Adding the swung pitch's location (`edge`, `box`, `in_zone`) leaves A at +4.8, +5.5, +4.3. Hitters who do swing at a first look in the zone miss more, and they swing less often. Per-pitch whiff stays flat.

### F3. The power table assumes the neighbour gate almost never bites; on dev data it fails about 1 time in 6

- **What the frozen table does.** `develop.power` centres the neighbour terms on their pooled development values: −3.6 for whiffs and +3.8 for box swings. Those are opposite to the own effects, so the gate almost always passes.
- **The empirical null.** I built the same placebo from the hitter **2, 3 or 4 places earlier, or 1 to 4 places later**, in the same order of first appearance (`attack4.py`). All of those PAs are also before the unit, and they share the pitcher and the night.
  - Their terms scatter in **both directions, up to about ±7 points** (table below).
  - **7 of 42** such terms (3 seasons × 7 offsets × 2 co-primaries) would have **failed** the frozen gate: same sign and at least half the size.
- **Power with the neighbour terms truly 0** (`power_nb0.py`; `develop.power` unchanged, 2025 draws, 1,000 reps):

| True A, B | Frozen assumption (nb −3.6 / +3.8) | Neighbour truly 0 | Small same-sign neighbour (+2.0 / −3.0) |
|---|---|---|---|
| +5.7, −10.9 | A 0.61, B 1.00 | **A 0.52, B 0.98** | A 0.38, B 0.80 |
| +4.0, −10.9 | A 0.34, B 1.00 | A 0.28, B 0.98 | A 0.19, B 0.80 |
| +5.7, −6.0 | A 0.58, B 0.77 | A 0.50, B 0.67 | A 0.37, B 0.40 |

- **Exact fix.** Replace the Power table with the "truly 0" column, keeping the old one as a sensitivity row. State that the neighbour gate costs A about 9 points of power and fails a true effect by chance about one time in six.

## The neighbour placebo's opposite sign: what it is

The task was to find its mechanism. I found **no specific mechanism**. The evidence says it is mostly noise in a family of lineup placebos, recorded twice through the F2 arithmetic.

**Hypotheses I tested and rejected** (2025, frozen model plus the term; `attack2.py`, `attack3.py`):

| Hypothesis | Test | Result |
|---|---|---|
| The neighbour bats from the other side, where the type isn't thrown | split by the neighbour's side | same-side −10.0, opposite −3.7 on 2025; 2024 −5.6 / −6.7. Not side |
| `share_today` pools both sides | add side-specific share, plus "not yet thrown to this side" | nb_first unchanged (−5.9) |
| On-deck recency: the pitcher just threw the type to the neighbour | add the type count in the PA just before, and in the pitcher's last 15 pitches | nb_first −5.9 / −5.8; those terms near 0 |
| The neighbour's earlier PAs were short | add log pitches the neighbour saw | nb_first −6.8 |
| Dose inside the 3+ bin | controls only, plus `l_dose` | −7.6 → −7.9 |
| The neighbour-unshown pitch is located or thrown differently | nb_first on box, edge, pz, speed | box +0.9, edge −1.0, pz +0.2, speed +0.01 mph. Only in-zone share +2.8 [+0.2, +5.2] |
| Hitter skill | nb_first on the hitter's later-days whiff against the type | +0.26 [−0.14, +0.71] |

**What the evidence does show:**

- **It is one swing-decision deviation, counted twice.**
  - On whiffs per pitch the neighbour term is about 0: 0.00, −1.26, −0.47.
  - On swings per pitch it is slightly positive: +3.5, +1.2, +2.4.
  - So "less whiff per swing" (A) and "more swing in box" (B) are the same small swing increase, through the F2 arithmetic. The two opposite signs are not two independent anomalies.
- **It is concentrated in control units and in trip 2.**
  - nb_first is strongly tied to trip 2: −11 points of trip-3 share.
  - The own effect is larger in trip 3 (2025: treat × trip3 +9.1).
  - Matching exactly on trip (`CELL + ["trip"]`) cuts A's 2025 neighbour term from −5.9 to −3.1 [−9.5, +5.0]. It does not do so in 2024 (−5.9) or 2023 (+1.7).
- **It is within the lineup-offset null.**

| A whiff/swing term by offset | +4 | +3 | +2 | **+1 (frozen)** | −1 | −2 | −3 | −4 |
|---|---|---|---|---|---|---|---|---|
| 2023 | −4.1 | +6.4 | +0.2 | **−0.3** | −0.9 | −1.6 | −0.9 | −0.1 |
| 2024 | −4.1 | +1.2 | +3.6 | **−4.3** | +1.1 | +1.6 | +5.9 | −1.3 |
| 2025 | +6.5 | −4.9 | −2.2 | **−5.9** | +2.3 | −0.1 | +7.3 | +1.1 |

  Box-swing terms behave the same way: −6.7 to +6.5, with same-sign failures at offset 3 and −3 in 2025 and at −3 in 2023. Several offsets reach |z| ≈ 2 in each direction, so the bootstrap se understates the spread of this kind of placebo.

**Conclusion.** The builder's argument is right that a pitcher-or-night confound would push the same way as the own effect, so the opposite sign cannot fake the result. But "opposite sign" carries no information either. PREREG should stop calling it "unexplained" as if it were a signal. Say instead: "within the spread of lineup-offset placebos (−7 to +7 points); same small swing-rate deviation seen on both co-primaries; no mechanism found among side, usage, on-deck recency, neighbour PA length, dose or pitch location".

## Attacks that did not break it

**First look against count, inning, times through the order, game state.** Count is in the cell. I added more on top (`attack.py`):

| A, whiff per swing | 2023 | 2024 | 2025 |
|---|---|---|---|
| frozen | +5.40 | +5.24 | +6.28 |
| + inning, outs, runners, RISP, score difference | +5.60 | +5.17 | +6.06 |
| cell + trip (exact times-through match) | +8.48 | +8.12 | +8.26 |
| + log pitches seen earlier, pitch number in PA, earlier 2-strike and 3-ball shares | +2.36 [−3.2, +9.4] | +4.85 | +5.89 |

| B, box swing | 2023 | 2024 | 2025 |
|---|---|---|---|
| frozen | −10.44 | −9.03 | −12.97 |
| + game state | −10.09 | −8.62 | −12.99 |
| cell + trip | −9.35 | −7.68 | −13.38 |
| + other-type dose (P1-style) | −10.71 | −9.23 | −13.25 |
| + log total pitches seen earlier | −4.07 | −3.56 | −8.27 |

- Treated units are mostly trip 2: their trip-3 share is 0.17 against 0.57 for controls. Exact trip matching makes both effects **larger**, not smaller.
- The big drop with "log total pitches seen earlier" is **over-control**. That count includes the same-type dose, which is the treatment itself. The right check is other-type dose, and B does not move with it.

**B's other-type exposure (B has no P1 gate).**

- The other-type dose term in B's model is positive in every season: +4.5 [+0.9, +7.6], +3.2 [+0.1, +6.9], +3.8 [+0.8, +7.5] per log unit.
- Continuous slopes: same-type +7.7, +6.7, +8.9 against other-type +4.6, +3.3, +4.0. About 40% of B's exposure slope is general familiarity with the pitcher.
- It would pass A's P1 rule by size: under half the binary effect. So B is mostly, not purely, type-specific. **Recommended** (not required): report B's other-type term as a non-gating check.

**Selective unveiling (does the pitcher show new pitches to hitters who are weak against them?).** I used outcomes the hitter's eyes tonight cannot move. A pitcher who selects on true weakness would show up here.

- The hitter's whiff per swing against that type on **later days** of the season: −0.09, +0.23, +0.41 points (2025: [−0.02, +0.73]).
- His earlier-days norm: +0.03 to +0.07.
- Adding his season-except-tonight whiff rate as a covariate leaves A and B unchanged.
- Any skill selection is under half a point, against an effect of +6.

**Pitcher adaptivity.**

- The donor-only whiff-so-far controls are built correctly: units never feed their own controls, and I read `tonight_controls`.
- Adaptivity would put hitters who whiffed earlier into the **control** group. That biases A toward zero, not away from it.
- The unveiled pitch is the same pitch:
  - speed rel. his own tonight: +0.0 mph;
  - spin rel.: −0.4 to +2.7 rpm (null);
  - pz: null;
  - in-zone share: null;
  - edge: +2.2 [−0.1, +4.7] in 2025, null otherwise;
  - vertical break: −0.13 in in 2024, null otherwise.

**Leakage and off-by-one.**

- `exposure` subtracts the PA's exclusive running sum from the batter-pitcher-game's, so only earlier PAs count. The toy tests pass.
- Rows are sorted by date, game, at-bat, pitch. Pitch count `pc` is a dense 0..n−1 per pitcher-game (asserted in `attack3.py`).
- Earlier-days norms exclude the same day.
- `share_today`, `p_wsf` and `b_wsf` use only earlier pitches.
- `speed_rel` uses tonight's full mean, but it is a negative-control outcome only.

**Joins.**

- The Savant game-state merge kept the row count (asserted).
- `apply_statsapi_cls` and `use_raw_plate` drop duplicate keys before a left merge.

**2026 columns and keys (fetcher code only, plus the 2024 sample feeds).**

- `fetch_statsapi_season.py` stores the count before each pitch, `at_bat = atBatIndex`, and `pitch_n` = position among `isPitch` events.
- `raw_feed_pitches` builds the same keys.
- In the three 2024 feeds, `pitchNumber` equalled that position for all 878 pitches, and no non-pitch event changed the count (pickoffs, step-offs, timeouts, mound visits, steals, wild pitches all checked).
- The dates are both `int` YYYYMMDD and `game_pk` is `int` on both sides, so 2025 history and 2026 concatenate and sort correctly (from `pitches.py`).
- A and B depend on swing or take only, so challenge-system call flips do not touch their outcomes.

**Plane handling.**

- `plate_crossing` picks the right root: the first crossing, and the only positive one when `ay < 0`.
- The front-of-plate rebuild matched Savant `plate_x`/`plate_z` exactly on all 594 comparable pitches.
- Rebuilt at mid-plate it would miss by a median of 0.08 ft in height, and at the tip by 0.15 ft. So the method can tell planes apart (`plane.py`).
- **But B's box-share gate cannot.** A mid-plate plane moves the 2025 box share only from 0.466 to 0.450, well inside ±0.05.
- B itself barely moves at mid-plate: −14.20 [−18.7, −10.4] against −12.97 (`plane_shift.py`). So the no-`DONE` fallback is harmless for B's verdict, though the gate gives no real protection against a plane change.

**Holm and INVALID logic against PREREG.**

- `c06.verdict` matches the text:
  - order by |estimate / bootstrap se|;
  - first at 97.5%, the second at 95% only if the first excludes zero, else not rejected;
  - pass marks +0.020 and −0.040 with direction checks;
  - P1 and the neighbour gates as written;
  - B invalid forces A alone at 97.5%.
- The shared and B gates in `judge.integrity` match the PREREG list. Exit codes match, except for the crash path (F1).
- Small notes, no fix needed:
  - (a) A first co-primary rejected on the **wrong** side still opens the 95% level for the other. That is standard two-sided Holm, and the pass rule's direction checks stop a wrong-side pass.
  - (b) With B INVALID, the exit code is 3 or 1 depending on A alone. The printed line is what says INVALID.

**Placebos that cannot fail.**

- P2 (other type never shown) has a ±13-point interval every season. DEV-RESULT cites it as failing to show selection, but it could not have shown it. Report it as uninformative.
- The B-side analogue I ran is just as wide: −2.4, −6.4, −8.4, each ± about 13.

## Files

- `poc/analytics-team/verify/C06/attack.py`: confounders, swing composition, future-diet selection, location and shape negative controls, neighbour probes.
- `attack2.py`: neighbour side, side-specific usage, B's other-type exposure.
- `attack3.py`: on-deck recency, recent usage, neighbour PA length.
- `attack4.py`: lineup-offset placebo null, per-pitch decomposition, trip heterogeneity.
- `power_nb0.py`: frozen power rule with neighbour truths 0.
- `plane_shift.py`: B at mid-plate.
- `scratch/feed_events.py` and `scratch/plane.py`: 2024 sample-feed checks.
- Logs (git-ignored): `scratch/attack_{2023,2024,2025}.log`, `attack2_*`, `attack3_2025.log`, `attack4_*`, `power_nb0.log`, `plane_shift.log`, `judge_nomatch_2025.log`.
