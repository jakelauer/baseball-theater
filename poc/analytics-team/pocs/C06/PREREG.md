# C06 pre-registration: the first look at a pitch type tonight

Frozen 4 December 2026, before anyone opens 2026 data. Built on Statcast 2023, 2024 and 2025 only. No 2026 file was opened, and no 2026 file's metadata was read. No Retrosheet data is used.

The lead's pre-registration decisions (4 December 2026, 2026 still unopened) are applied here:

1. The whiff model stays as the screen required, and its power (about 0.52 with the neighbour terms at 0, 0.60 at their development values) is accepted.
2. The fixed-box swing read is promoted to a co-primary, with Holm at familywise α = 0.05.
3. The neighbour-placebo gate is "not the same sign with at least half the size", for each co-primary.
4. Lane and Riley are cited as related prior work.
5. The build adversary's fixes (`verify/C06/ATTACK.md`, verdict FIX-BEFORE-JUDGING) are applied without changing the estimator, cells, covariates, pass marks or Holm rule:
   - F1: the crash path now gives A's verdict, and any error exits 2;
   - F2: A is worded per swing, with per-pitch reads printed;
   - F3: power is reported with the neighbour terms at 0.

## Claim

When a hitter gets a pitch type this pitcher has not shown him in his earlier plate appearances tonight, rather than one he has seen three or more times:

- **(A) per swing:** the swings he does take at it miss more often (whiff per swing);
- **(B)** he swings less often at it when it is over the plate.

**What A does and does not say.** Whiffs per *pitch* do not rise. In development, whiff per pitch was flat (+0.5, −0.5 and +0.5 points) while swings per pitch fell about 6 points and contact per pitch about 6 to 7 points (`verify/C06/ATTACK.md` F2). So most of A comes from fewer swings, which is B: the swings a hitter gives up on a first look are mostly ones that would have made contact, and the same whiffs are divided by fewer swings. A and B are largely one swing-decision finding seen twice. "Both pass" is therefore not two independent confirmations.

Part of A goes beyond that arithmetic. Among swings inside the box, the in-zone proxy, a first look still misses more: +6.7 points [+1.8, +12.8] in 2025, and the adversary found +2.4 / +8.0 / +6.7 by the Savant zone. The judge prints whiff per pitch, contact per pitch, swing per pitch and in-box whiff per swing as pre-registered, non-gating reads.

Both hold beyond the count, the matchup side, the pitcher's mix and form tonight, and the hitter's own skill. These are facts about outcomes, not claims about the cause. The pitcher chooses when to show a pitch, and that choice cannot be fully removed (see the instrument read, S1).

## Metric

Code: `poc/analytics-team/pocs/C06/c06.py`. The judge runs it unchanged through `judge.py`.

- **Pitch type** (variant "fine", frozen): `FF`, `SI`, `FC`, `SL` (with `ST` and `SV`), `CU` (with `KC` and `CS`), `CH`, `FS`. Other codes are untyped. Function: `c06.add_type`.
- **Exposure (dose)**: the pitches of this type that this pitcher threw this hitter in his **earlier plate appearances** tonight. Pitches earlier in the current plate appearance do not count. Function: `c06.exposure`. Both co-primaries use it, and C07 should import it unchanged.
- **Base sample** (`c06.base_mask`):
  - the hitter's 2nd or 3rd plate appearance against this pitcher;
  - the first pitch of its type inside the current plate appearance;
  - a type the pitcher threw at least 15% of the time to this hitter's side on **earlier days**, faded with a 30-game half-life over this season plus last, on at least 100 faded pitches (`c06.pitcher_usage`).
- **Treated** = earlier dose 0. **Control** = earlier dose 3 or more. Doses 1 and 2 are left out.
- **Co-primary A, whiff per swing.**
  - Units: base-sample swings (`cls` is whiff, foul or in play), from `c06.primary_units`.
  - Outcome: `cls == "whiff"` (swinging strike, blocked swinging strike, foul tip, missed bunt).
- **Co-primary B, fixed-box swing rate.**
  - Units: base-sample pitches inside a fixed box: |x| < 0.83 ft and 1.6 < height < 3.4 ft (`c06.in_box`). The box uses no listed zone and no umpire.
  - Outcome: swing (1) or take (0).
  - One extra covariate: distance from the box middle (`edge`).
  - In development this read was called S3.
- **Model (both)**: a linear probability model with fixed effects for each pitcher-game × type × batter side × count (`c06.CELL`). The covariates (`c06.PRIMARY_X`) are:
  - his pitch count before this pitch;
  - the hitter's earlier-days whiff per swing against this type, faded with a 30-game half-life and shrunk with 200 swings (`c06.batter_norms`);
  - the hitter's earlier-days pitches per plate appearance, shrunk with 50 PAs;
  - the pitcher's share of this type tonight, before this pitch;
  - **the whiff-so-far controls** (the adaptivity trap): the pitcher's whiff per swing on this type tonight, all hitters, shrunk with 10 swings, and the hitter's whiff per swing against this pitcher in earlier PAs, shrunk with 5 swings. Both count only donor swings that can never be units (`c06.tonight_controls`);
  - a trip-3 indicator.
- **Estimator**: `c06.fe_fit`: within-cell demeaning, then least squares. Game-cluster bootstrap (`harness.cluster_boot`), 1,000 reps, seed 6, percentile intervals.

## Data for the judge

- **Season**: 2026.
- **Pitches**: `$LAB/unified_2026.parquet` (built by `poc/analytics/lib/pitches.py` from `$LAB/statsapi_1_2026/`). Columns used: `season`, `date`, `game_pk`, `at_bat`, `pitch_n`, `batter`, `pitcher`, `stand`, `balls`, `strikes`, `ptype`, `grp`, `cls`, `speed`, `px`, `pz`, `sz_top`, `sz_bot`, `dre`.
- **History**: `$LAB/unified_2025.parquet`, for the faded earlier-days norms only.
- **Whiff and swing from `call`/`desc`**: `c06.apply_statsapi_cls` rebuilds `cls` from the raw `statsapi_1_2026/*.parquet` columns `call` (through `pitches.API_CLS`) and `desc` (fallback, `c06.cls_from_desc`), merged on `game_pk`, `at_bat` and `pitch_n`.
  - It was dry-run on a synthetic 2025 extract with 15% of `call` codes blanked. 0 of 710,084 rows differed.
- **Count**: the 2026 fetcher stores the count *before* each pitch (`fetch_statsapi_season.py` lines 48–61), the same as Savant.
- **Pitch codes**: the Stats API pitch-type codes are the same as Savant's.
- **Missing columns**:
  - `dre` is empty in 2026, so run value prints "n/a" (descriptive only).
  - A missing listed column stops the script with no verdict.
- **Location** (B only; lead decision, 4 December 2026): 2026 `px`/`pz` may sit at mid-plate rather than at the front of the plate, where Savant measured 2023–25.
  - **Rebuild.** When `$LAB/statsapi_raw_1_2026/` holds its `DONE` file, the judge reads every `<game_pk>.json.gz` feed and rebuilds each pitch's plate location at the development plane (`c06.use_raw_plate`, `c06.raw_feed_pitches`).
  - **Plane.** The front of the plate, y = 17/12 ft, the Savant `plate_x`/`plate_z` plane.
  - **Method.** The 9-number path (`x0`, `y0`, `z0`, `vX0`, `vY0`, `vZ0`, `aX`, `aY`, `aZ`): solve y(t) for the first crossing of that plane, then evaluate x and z (`c06.plate_crossing`).
  - **Keys.** Rows are merged on `game_pk`, `at_bat` (= `atBatIndex`, 0-based, as the 2026 extract stores it) and `pitch_n` (position among pitch events).
  - **Box.** B's box and distance-from-middle are recomputed from the rebuilt coordinates. A uses no location.
  - **Fallback.** Without the `DONE` file, B uses the extract's `px`/`pz`. Either way, B's gates below check the coordinates actually used, and the judge prints which source it used.
  - **Validation** (`test_raw_plate.py`, run only on the three 2024 sample feeds in `round2/scratch/data/feeds/`, never on a 2026 file):
    - Games 745083 and 746870 are in our Savant 2024 file. All 594 of their pitches matched Savant `plate_x`/`plate_z` to within 0.0000 ft (median, 99th percentile and maximum).
    - Game 752239 is not in our Savant 2024 file, so it could not be compared.
    - The 2024 feeds' own `pX`/`pZ` were also at the front of the plate (within 0.001 ft). Whether 2026 moved planes is unknown until the judge reads it; the rebuild makes that question moot.
  - **Plumbing run.** The judge was also run on 2024 with a scratch folder holding those 3 feeds plus `DONE`.
    - The rebuild, merge and gates ran, and B was correctly marked INVALID because only 3 games were present.
    - On Savant seasons `at_bat` is 1-based, so that run's keys were off by one by construction. In 2026 both sides use `atBatIndex`.
- **Shared data gates** (exit code 2, INVALID, no verdict for either):
  - at least 300,000 pitches;
  - typed share at least 0.95;
  - `cls` missing at most 2%;
  - league whiff per swing between 0.15 and 0.35;
  - at least 3,000 treated and 3,000 control swings for A.
- **B's own gates**, on the coordinates actually used (B is INVALID if one fails; A is then tested alone at 97.5%, see below):
  - at least 95% of pitches located;
  - the share of located pitches in the fixed box within 0.466 ± 0.05 (the 2025 value);
    This gate catches gross failures only. A mid-plate plane moves the 2025 share from 0.466 to just 0.450, but B itself barely moves at mid-plate (−14.2 against −13.0; adversary `plane_shift.py`). So the fallback to the extract's `px`/`pz` is harmless for B's verdict.
  - at least 3,000 treated and 3,000 control box pitches.

## Primary test: two co-primaries, Holm at familywise α = 0.05

- **Holm step-down** (`c06.verdict`):
  - the co-primary with the larger |estimate / bootstrap se| is tested first, on its **97.5%** interval;
  - only if that interval excludes zero is the other tested on its **95%** interval;
  - otherwise the other is not rejected.
- **A PASSES** if all of these hold:
  - the estimate is **at least +0.020 (+2.0 whiffs per 100 swings)**;
  - it is Holm-rejected, with the interval **above zero**;
  - **P1** is ok: the other-type dose term's interval includes zero, or its size is under half the same-type effect;
  - its **neighbour gate** is ok.
- **B PASSES** if all of these hold:
  - the estimate is **at most −0.040 (−4.0 swings per 100 pitches)**;
  - it is Holm-rejected, with the interval **below zero**;
  - its **neighbour gate** is ok.
- **Neighbour gate** (`c06.neighbour_ok`), for each co-primary:
  - The neighbour is the hitter faced just before this one (one lineup spot earlier). The term is "he had seen 0 of this type in his earlier trips", added to that co-primary's model (`c06.neighbour_dose`).
  - It **fails if the term has the same sign as the hitter's own effect in that model and is at least half its size**.
  - An opposite-sign result passes the gate.
- **If B is INVALID** (its location gates failed), B's numbers play no part in Holm. A is tested alone on its **97.5%** interval, the conservative level, and B gets no verdict.
- **Each co-primary gets its own PASS or FAIL.**
- **Exit codes**: 0 both pass, 3 exactly one passes, 1 neither, 2 INVALID or error. **Any exception exits 2, "error, no verdict", never 1.**

## Power

- Source: simulation from the 2025 game-bootstrap draws (`develop.py power`). Draws are re-centred on the assumed truths.
- It applies the full frozen rule: Holm with normal critical values 2.24 then 1.96, P1, and both neighbour gates.
- **Headline: the neighbour terms truly 0.** On development data the neighbour gate fails a true effect by chance about 1 time in 6: 7 of 42 lineup-offset placebo terms would have failed it (`verify/C06/ATTACK.md` F3).
- **Sensitivity:** the neighbour terms at their pooled development values (−3.6 on whiffs, +3.8 on box swings), which are opposite to the own effects, so the gate almost never bites. That was the table first registered here; it overstated A's power by about 9 points.
- It assumes 2026 is about the size of 2025.

| True A (whiff) | True B (box swing) | Neighbour 0: A | B | Both | At least one | Neighbour at dev values: A | B |
|---|---|---|---|---|---|---|---|
| +5.7 | −10.9 | **0.52** | **0.98** | 0.50 | 0.99 | 0.60 | 1.00 |
| +4.0 | −10.9 | 0.28 | 0.98 | 0.28 | 0.98 | 0.34 | 1.00 |
| +3.0 | −10.9 | 0.16 | 0.98 | 0.16 | 0.98 | 0.20 | 1.00 |
| +2.8 | −5.4 (both halved) | 0.13 | 0.54 | 0.08 | 0.59 | 0.16 | 0.64 |
| +5.7 | −6.0 | 0.50 | 0.67 | 0.36 | 0.81 | 0.58 | 0.77 |
| +5.7 | −5.0 | 0.48 | 0.50 | 0.27 | 0.71 | 0.57 | 0.60 |

The adversary's independent run gave the same headline: A 0.52, B 0.98. With a small same-sign neighbour term (+2.0 / −3.0) it gave A 0.38 and B 0.80.

The +5.7 and −10.9 rows are the pooled 2023–25 estimates. A's power is limited by the screen's binding model (one season's se is about 2.3 points) and by the neighbour gate, and the lead accepted that. A FAIL on A with a positive estimate is weak evidence against it.

## Secondary reads (labelled; they do not affect PASS or FAIL)

- **S1. Plan instrument** (a design set before the pitch is chosen).
  - The instrument is the probability, from the pitcher's pre-game count-by-count usage, that the counts this hitter passed through in earlier PAs would have shown him none of this type (`c06.plan_instrument`).
  - 2SLS of whiff on "never shown it", all doses, swings. Controls: the primary covariates plus log pitches seen earlier and his earlier share of 2-strike and 3-ball pitches.
  - Expectation: positive; development is imprecise.
- **S2. Continuous dose.** The slope of whiff per swing on log(1 + earlier same-type dose), with log other-type dose beside it. Expectation: a negative same-type slope and a null other-type slope.

## Placebos and negative controls

| Name | What | Must show | Gating |
|---|---|---|---|
| P1 | log(1 + other-type earlier dose) in A's model | interval includes 0, or size under half the same-type effect | yes, for A |
| Neighbour, A | neighbour never shown it, in A's model | not the same sign with ≥ half the size (development: −3.6 against +5.7) | yes, for A |
| Neighbour, B | neighbour never shown it, in B's model | not the same sign with ≥ half the size (development: +3.8 against −10.9) | yes, for B |
| B other-type term | log(1 + other-type earlier dose) in B's model | reported beside B; development +4.5, +3.2, +3.8 per log unit (each interval above 0), about 40% of B's exposure slope, under half B's binary effect | reported |
| A per pitch | whiff, contact and swing per pitch, and whiff per swing inside the box, on A's units | development: whiff per pitch flat, contact and swings down about 6–7 points | reported |
| P2 | control units only: some other qualifying type never shown, against every other type shown 3+ | **uninformative**: about ±13 points wide every season, so it could not have failed; not cited as evidence | reported |
| NC speed | pitch speed minus his mean for that exact type tonight | within ±0.1 mph | reported |
| NC box | share of treated against control pitches inside the box | interval includes 0 | reported |

**What the neighbour placebo shows.** In development, when the previous hitter had not seen the type, this hitter whiffed per swing slightly less and swung in the box slightly more. That is opposite to his own first-look effect.
- **It lies within the spread of lineup-offset placebos.** The same term built from the hitter 2–4 places earlier or 1–4 places later scatters from about −7 to +7 points in both directions (`verify/C06/ATTACK.md`).
- **It is one small swing increase, seen twice** through the per-swing arithmetic. Per pitch it is about 0 on whiffs and +1 to +3.5 on swings.
- **It is located in control units and in trip 2.** Matching exactly on trip roughly halves it in 2025.
- **No mechanism was found** among the neighbour's side, side-specific usage, on-deck recency, the neighbour's PA length, dose or pitch location.
- Its sign therefore carries no information either way. The gate stays as registered, and the judge prints the term with this description.

## Variants tried in development (total 14 primary-type specifications for A)

1. **The screen's probe**: about 7 specifications on 2024 (grp groups, season-wide usage). Disclosed as already used.
2. **Selection run 1, 2023–24, grp and fine**: whiff-so-far controls built from the units' own outcomes. Discarded as mechanically biased: 2 specifications.
3. **Selection run 2, 2023–24, grp and fine**: the frozen model: 2 specifications.
   - Pre-stated rule: the larger pooled z wins, and grp wins within 0.25.
   - Fine z = 3.05 against grp 2.41, so **fine** was frozen.
4. **Covariate sensitivity on 2024 grp**: 3 extra covariate sets.
5. **Co-primary B**:
   - It was developed by the round-2 learning lens on 2023–24 with 22 specifications of its own (`round2/learning.md` §8).
   - Here it was rebuilt on C06's exposure definition and run once per season. 2025 was its first untouched season.
   - It was added, and promoted to co-primary, after 2025 had been seen. Its 2025 value (−13.0) was known when the lead promoted it.
6. **Opened after the variant was frozen**: 2025, plus the descriptive dose-response, family and trip splits.

## What each outcome would mean

- **Both PASS.** A fresh season shows that first looks are taken more. When they are swung at, they are missed more often. Misses per pitch are unchanged. This is largely one swing-decision finding confirmed through two statistics, not two independent facts. The callouts may run in the fact wording below. The cause wording stays barred unless S1 is clearly positive.
- **B PASSES, A FAILS with a positive estimate.** This is the most likely mixed result (A's power is about 0.6). The take-side fact is confirmed. The whiff side is the **"Describe" outcome**: a repeatable 2023–25 pattern, not a confirmed forecast.
- **A PASSES, B FAILS.** The per-swing whiff fact is confirmed (misses per pitch still need the printed per-pitch read). The box result is noise, a location-plane problem, or the 2026 zone and challenge change shifting take behaviour.
- **Both FAIL with estimates in the development direction.** Describe both, forecast neither.
- **Either estimate on the wrong side of zero.** That part was noise or selection in development. Drop it.
- **A gate fails** (P1 or a neighbour gate). The effect belongs to general exposure (P1) or to the pitcher and the night (neighbour), not to the hitter's own looks. That co-primary fails as stated.
- **B is INVALID** (location gates). The coordinates used, rebuilt or from the extract, do not look like the development plane, or too few pitches are located. B gets no verdict, and A is judged alone at 97.5%.

## Callouts (fact wording only)

- A (per swing): "He has not shown this hitter the slider tonight. When hitters do swing at a pitch type they haven't seen yet tonight, they miss more often."
- Never say first looks draw more swings and misses per pitch: they don't.
- B: "Hitters tend to watch a new pitch go by, even over the plate."

Never "plays like it is the first inning".

## Judge command

```bash
cd /home/user/baseball-theater/.claude/worktrees/poc-analytics-team && python3 poc/analytics-team/pocs/C06/judge.py 2026
```

- Run it after `$LAB/statsapi_raw_1_2026/DONE` exists, so B uses the rebuilt front-of-plate locations.
- It prints B's location source, the gates, the Holm order and levels, each co-primary's PASS or FAIL with its estimate and interval, the gating placebos, the reported checks and the secondary reads.
- Exit codes: 0 both pass, 3 one passes, 1 neither, 2 INVALID or error (any exception).
- **Crash-path test (adversary F1).** `C06_RAW_DIR=poc/analytics-team/verify/C06/scratch/raw_nomatch python3 poc/analytics-team/pocs/C06/judge.py 2025`: one 2024 feed plus `DONE`, so 0 pitches match.
  - All four B gates failed. No location fit was run.
  - A was judged alone at 97.5%: +6.28 [+1.07, +11.92], PASS.
  - B INVALID, exit code 3 (log `scratch/judge_nomatch_2025.log`).
  - A missing input (`judge.py 2019`) prints "INVALID (error, no verdict)" and exits 2.
- Dry run on 2025 (`python3 poc/analytics-team/pocs/C06/judge.py 2025`, log in `scratch/dryrun_2025.log`):
  - B first: −12.97 [−18.06, −8.49] at 97.5%. PASS.
  - Then A: +6.28 [+1.83, +11.03] at 95%. PASS.
  - Both neighbour gates ok.
  - Per pitch: whiff +0.51 [−0.81, +1.87], contact −7.15, swing −6.64; in-box whiff per swing +6.73 [+1.84, +12.78].
  - B's other-type term +3.82 [+0.73, +7.34].
  - Exit code 0, about 19 seconds, 1 thread, under 1 GB.

## Related prior work and what is new

- **Lane and Riley**, *Down on the Farm*, "How Variety and Repetition Impact Pitching and Hitting Performance", 6 March 2025 (Statcast 2021–24, starters only).
  - The visible preview says batters do better against a pitch the more they see it, even after controlling for time through the order.
  - It also says novelty matters most for changeups and breaking balls.
  - The method, outcome and numbers are paywalled. `[read: https://downonthefarm.substack.com/p/how-variety-and-repetition-impact (preview only)]`
- **C06's novelty is the design**:
  - the exposure is counted per pitch type, from earlier plate appearances only;
  - the units are the first pitch of each type inside a plate appearance, comparing a first look tonight with 3+ looks within the same pitcher-game, type, side and count;
  - the other-type placebo, plus a neighbour placebo and the adaptivity controls;
  - a pre-registered out-of-sample judge on both the whiff and the take side.
  - The general idea that repeated looks help hitters is not new.
- The screen's other prior art stands (`screen/C06.md`).
