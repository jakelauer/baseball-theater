# C06 pre-registration: the first look at a pitch type tonight

Frozen 4 December 2026, before anyone opens 2026 data. Built on Statcast 2023, 2024 and 2025 only. No 2026 file was opened, and no 2026 file's metadata was read. No Retrosheet data is used.

## Claim

A pitch type a hitter has not seen in his earlier plate appearances against this pitcher tonight gets more swings and misses than one he has seen three or more times. This holds beyond the count, the matchup side, the pitcher's mix and form tonight, and the hitter's own contact skill.

The claim is a fact about outcomes ("misses more bats"). It is not a claim about the cause. The pitcher chooses when to show a pitch, and that choice cannot be fully removed (see the instrument read, S1).

## Metric

Code: `poc/analytics-team/pocs/C06/c06.py`. The judge runs it unchanged through `judge.py`.

- **Pitch type** (variant "fine", frozen): `FF`, `SI`, `FC`, `SL` (with `ST` and `SV`), `CU` (with `KC` and `CS`), `CH`, `FS`. Other codes are untyped. Function: `c06.add_type`.
- **Exposure (dose)**: the pitches of this type that this pitcher threw this hitter in his **earlier plate appearances** tonight. Pitches earlier in the current plate appearance do not count. Function: `c06.exposure` (C07 should import it unchanged).
- **Units**: swings (`cls` is whiff, foul or in play) that meet all of these conditions (`c06.base_mask`, `c06.primary_units`):
  - in the hitter's 2nd or 3rd plate appearance against this pitcher (`trip`);
  - the first pitch of its type inside the current plate appearance;
  - of a type the pitcher threw at least 15% of the time to this hitter's side on **earlier days**, faded with a 30-game half-life over this season plus last, on at least 100 faded pitches (`c06.pitcher_usage`).
- **Treated** = earlier dose 0. **Control** = earlier dose 3 or more. Doses 1 and 2 are left out of the primary test.
- **Outcome**: whiff per swing. Whiff = `cls == "whiff"`. That covers swinging strikes, blocked swinging strikes, foul tips and missed bunts.
- **Model**: a linear probability model with fixed effects for each pitcher-game × type × batter side × count (balls, strikes). The covariates (`c06.PRIMARY_X`) are:
  - his pitch count before this pitch;
  - the hitter's earlier-days whiff per swing against this type, faded with a 30-game half-life and shrunk with 200 swings of league prior (`c06.batter_norms`);
  - the hitter's earlier-days pitches per plate appearance, shrunk with 50 PAs;
  - the pitcher's share of this type tonight, before this pitch, to all hitters;
  - **the whiff-so-far control** (the adaptivity trap): the pitcher's whiff per swing on this type tonight, all hitters, before this pitch, shrunk with 10 swings;
  - the hitter's whiff per swing against this pitcher in earlier plate appearances, shrunk with 5 swings;
  - a trip-3 indicator.

  The two whiff-so-far controls count only "donor" swings: swings that can never be units. Built from the units' own outcomes, they are mechanically biased under cell fixed effects (`c06.tonight_controls`).
- **Estimator**: `c06.fe_fit`: within-cell demeaning, then least squares. Intervals: game-cluster bootstrap (`harness.cluster_boot`), 1,000 reps, seed 6, percentile 95%.

## Data for the judge

- **Season**: 2026.
- **Pitches**: `$LAB/unified_2026.parquet` (built by `poc/analytics/lib/pitches.py` from `$LAB/statsapi_1_2026/`). Columns used: `season`, `date`, `game_pk`, `at_bat`, `pitch_n`, `batter`, `pitcher`, `stand`, `balls`, `strikes`, `ptype`, `grp`, `cls`, `speed`, `px`, `pz`, `sz_top`, `sz_bot`, `dre`.
- **History**: `$LAB/unified_2025.parquet`, for the faded earlier-days norms. History is never judged.
- **Whiff from `call`/`desc`**: `c06.apply_statsapi_cls` rebuilds `cls` from the raw `statsapi_1_2026/*.parquet` columns `call` (through `pitches.API_CLS`) and `desc` (fallback, `c06.cls_from_desc`), merged on `game_pk`, `at_bat` and `pitch_n`.
  - It was dry-run on a synthetic 2025 extract with 15% of `call` codes blanked. 0 of 710,084 rows differed from the cached classes.
- **Count**: the 2026 fetcher stores the count *before* each pitch (`fetch_statsapi_season.py` lines 48–61), the same as Savant.
- **Pitch codes**: the Stats API pitch-type codes are the same codes as Savant's.
- **Missing columns**:
  - `dre` is 0% filled in 2026, so the run-value read prints "n/a". It is descriptive only.
  - Spin, release, bat tracking and xwOBA are not used.
  - If any listed column is absent, the script stops with an error and there is no verdict.
- **Location** (`px`, `pz`): used only by S3 and one negative control, never by the primary test. In 2026 the plate plane may be mid-plate rather than front-of-plate. The judge prints the location quantiles and the share of pitches in the fixed box (2025: 0.466). A gap over 0.05 means S3 needs the lead's scrutiny.
- **Data gates** (exit code 2, INVALID, no verdict):
  - at least 300,000 pitches;
  - typed share at least 0.95;
  - `cls` missing at most 2%;
  - league whiff per swing between 0.15 and 0.35;
  - at least 3,000 treated and 3,000 control swings.

## Primary test

The `treat` coefficient (treated minus control whiff per swing) in the model above, on 2026.

**PASS** requires all three:

1. the estimate is **at least +0.020 (+2.0 whiff points per 100 swings)**;
2. **its 95% game-bootstrap interval excludes zero** (lower bound above 0);
3. **placebo P1 is ok**: the other-type dose term has an interval that includes zero, or its size is under half the same-type effect in that model.

Anything else is FAIL. The function is `c06.verdict`.

## Power

- Source: simulation from the 2025 game-bootstrap draws (paired across the primary and P1 fits), re-centred on each assumed true effect (`develop.py power`).
- It assumes 2026 is a full season about the size of 2025: about 10,800 treated and 13,200 control swings, standard error 2.3 points.

| True effect | Chance of PASS |
|---|---|
| +5.7 (the pooled 2023–25 estimate) | **0.62** |
| +4.0 | 0.36 |
| +3.0 | 0.22 |
| +2.8 (half the estimate) | 0.21 |
| +2.0 | 0.12 |

The binding pass mark is the reason: the interval must exclude zero, and one season's standard error is about 2.3 points. A true effect near the development estimate passes about 3 times in 5. A FAIL is therefore weak evidence against the claim unless the estimate lands near or below zero.

## Secondary reads (labelled; they do not affect PASS or FAIL)

- **S1. Plan instrument** (a design set before the pitch is chosen).
  - The instrument is the probability, from the pitcher's pre-game usage in each count (earlier days only), that the counts this hitter passed through in his earlier plate appearances would have shown him none of this type (`c06.plan_instrument`).
  - 2SLS of whiff on "never shown it" (all earlier doses, swings). Controls: the primary covariates plus log pitches seen earlier and his earlier share of 2-strike and 3-ball pitches.
  - Expectation: positive; development is imprecise.
- **S2. Continuous dose.** The slope of whiff per swing on log(1 + earlier same-type dose), all doses, with log other-type dose beside it. Expectation: a negative same-type slope and a null other-type slope.
- **S3. Fixed-box swing rate** (suggested by the round-2 learning lens; same exposure definition).
  - Units: primary units without the swing restriction, inside a fixed box (|x| < 0.83 ft, 1.6 < height < 3.4 ft). The box uses no listed zone and no umpire.
  - Outcome: swing or not. Model: the primary covariates plus distance from the box middle.
  - Its mark (reported, not gating): **at most −4.0 swing points, with the interval below zero**.
  - Power at the development estimate (−10.8): about 0.99. At half of it: about 0.7.

## Placebos and negative controls

| Name | What | Must show |
|---|---|---|
| **P1 (gating)** | log(1 + other-type earlier dose) added to the primary model | interval includes 0, or size under half the same-type effect |
| P2 | Control units only. "Some other qualifying type never shown" against "every other qualifying type shown 3+ times" | interval includes 0 |
| P3 | Neighbour placebo: the hitter faced just before this one (one lineup spot earlier) had seen 0 of this type in his earlier trips. Added to the primary model | not positive with an interval above zero. Development gave negative values (−3.6 pooled), so a positive one would be new |
| P3b | The same neighbour term in the S3 model | not negative with an interval below zero. Development gave positive values (+3.8 pooled) |
| NC speed | Pitch speed minus his mean for that exact pitch type tonight | within ±0.1 mph |
| NC box | Share of treated against control pitches in the fixed box | interval includes 0 |

P2, P3, P3b and the negative controls are reported beside the verdict. A failure of any of them is a threat the write-up must state, but it does not flip the verdict. P1 alone is gating, as the screen required.

## Variants tried in development (total 14 primary-type specifications)

1. **The screen's own probe: about 7 specifications on 2024**, grp groups, season-wide usage (look-ahead). They are disclosed as already used.
2. **Selection run 1, 2023–24, grp and fine**: whiff-so-far controls built from the units' own outcomes. Discarded as mechanically biased (coefficient near −4.5): 2 specifications.
3. **Selection run 2, 2023–24, grp and fine**: the frozen model: 2 specifications.
   - Pre-stated rule: the larger inverse-variance pooled z wins, and grp wins within 0.25.
   - Fine z = 3.05 against grp 2.41, so **fine was frozen**.
   - Both runs picked fine.
4. **Covariate sensitivity on 2024 grp**: 3 extra covariate sets (the treatment estimate ranged from +5.1 to +5.9).
5. **Opened only after the variant was frozen**:
   - **2025**, as a replication;
   - descriptive dose-response, family and trip splits;
   - P3, P3b, S3 and NC box, added on the lead's advice after 2025 had been run for the primary. Their 2025 values were seen before freezing their expectations above.

## What each outcome would mean

- **PASS.** A fourth season, never touched, shows first looks missing more bats.
  - The callout may run in the "fact" wording below.
  - The selection caveat stays: the plan instrument has not separated the hitter's ignorance from the pitcher's timing.
- **FAIL with a positive estimate whose interval includes zero.** This is the most likely FAIL, given power near 0.6. It is the **"Describe" outcome**: across 2023–25 the pattern is real and repeatable in description, but it is not a pre-registered forecast. The site may describe it ("over three seasons, first looks drew about 6 more whiffs per 100 swings") but not present it as a tested prediction.
- **FAIL with an estimate at or below zero.** The development effect was noise or selection. Drop the whiff claim.
- **FAIL on P1.** The effect is generic exposure ("seen more of him"), not the pitch type. The claim fails as stated.
- **PASS, but S1 near zero again.** The fact stands, but the pitcher's timing remains a live explanation. The cause wording is barred.
- **S3 meets its mark while the primary fails.** The take side of first looks (hitters let new pitches go by) is the sturdier signal. The lead may rebuild it as its own pre-registered claim on a later season. It cannot be promoted after 2026 is opened.

## Callout (fact wording only)

"He has not shown this hitter the slider tonight. First looks at a pitch type this late in a game draw more swings and misses than pitches the hitter has already seen."

Never "plays like it is the first inning".

## Judge command

```bash
cd /home/user/baseball-theater/.claude/worktrees/poc-analytics-team && python3 poc/analytics-team/pocs/C06/judge.py 2026
```

- It prints the data gates, PASS or FAIL with the estimate and interval, P1, the other placebos and the secondary reads.
- Exit codes: 0 PASS, 1 FAIL, 2 INVALID.
- Dry run on 2025: `python3 poc/analytics-team/pocs/C06/judge.py 2025`. It printed PASS, +6.28 [+1.83, +11.03], in 20 seconds, peak memory under 1 GB, on 1 thread (`scratch/dryrun_2025.log`).

## Prior art that limits novelty

- Lane and Riley, *Down on the Farm*, "How Variety and Repetition Impact Pitching and Hitting Performance", 6 March 2025 (Statcast 2021–24, starters only).
  - The visible preview says batters do better against a pitch the more they see it, even after controlling for time through the order.
  - It also says novelty matters most for changeups and breaking balls.
  - The method, outcome and numbers are paywalled. `[read: https://downonthefarm.substack.com/p/how-variety-and-repetition-impact (preview only)]`
  - So the general idea is published. C06's added parts are the exact earlier-plate-appearance dose per pitch type, whiff per swing as the outcome, the adaptivity controls, the plan instrument and placebos, and a pre-registered out-of-sample judge.
- The screen's other prior art stands (`screen/C06.md`).
