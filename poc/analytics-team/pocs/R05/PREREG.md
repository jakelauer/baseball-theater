# R05 pre-registration: any swing at a pitch type teaches more than a take

Frozen 4 December 2026, before anyone opens 2026 data. Fitted on Statcast 2023 and 2024. 2025 was used only as a replication check, through the judge script unchanged. No 2026 file was opened, and no 2026 file's metadata was read. No Retrosheet data is used.

**Judge season: 2026 alone.** 2025 was used in C06's development, so it is not fresh for this family. One season gives this test low power (about 0.35 to 0.4 at the development estimate, see Power). The screen's preferred judge, 2025 plus 2026 pooled, is not available.

## Claim

Within a game, a look at a pitch type that the hitter swung at lowers his later whiff rate on that type more than a look he took. This holds at the same number of looks.

"The lesson comes from timing, not seeing" is an interpretation, not part of the claim. So is "watching barely teaches".

## Terms

- **Look.** One pitch of a given type that this pitcher threw this hitter in an *earlier* plate appearance tonight. Pitches earlier in the current plate appearance never count. This is C06's exposure definition (`c06.exposure`), used unchanged.
- **Swung look / taken look.** A look the hitter swung at, or took.
- **Whiff points.** Swings and misses per 100 swings.
- **Effective n.** The swings in cells where the regressor of interest still varies. Only these swings identify the estimate. It is printed beside every estimate. Total swings are never quoted as the sample.

## Metric

Code: `poc/analytics-team/pocs/R05/r05.py`. The judge runs it unchanged through `judge.py`. It imports `poc/analytics-team/pocs/C06/c06.py` as frozen by C06's pre-registration. A change to `c06.py` would change R05.

- **Swing and whiff (frozen first; screen change 7).** `r05.attach_act` gives each pitch an action before any outcome is computed.
  - **Whiffs:** swinging strike, and swinging strike (blocked). Nothing else.
  - **Swings that are not whiffs:** foul, foul tip, foul bunt, bunt foul tip, missed bunt, foul pitchout, swinging pitchout, and every "in play" result.
  - **Takes:** ball, ball in dirt or blocked ball, called strike, pitchout, hit by pitch, intentional ball.
  - **No action:** automatic balls and strikes (clock violations), and anything unknown.
  - **Sources.** 2023–2025: Savant `description` (`r05.SAV_ACT`). 2026: the Stats API `desc` text first (`r05.API_DESC_ACT`; any text starting "in play" is a swing, any starting "automatic" has no action), then the `call` code (`r05.API_CALL_ACT`), else no action.
  - **This differs from C06**, whose `cls` counts foul tips and missed bunts as whiffs.
  - **Test.** `test_r05.py` checks the two maps on the three 2024 sample raw feeds. All 594 pitches that match Savant get the same action, including with 30% of `desc` blanked so the `call` fallback runs.
- **Pitch type.** C06's seven fine types (`c06.add_type`, variant "fine"): four-seamer; sinker; cutter; slider (with sweeper and slurve); curve (with knuckle curve and slow curve); changeup; splitter. Unmapped codes are dropped.
- **Units** (`r05.base_units`, then `r05.dose_units`):
  - swings in the hitter's 2nd or 3rd plate appearance against this pitcher;
  - the first pitch of its type inside the current plate appearance;
  - at least one earlier look at the type (dose ≥ 1).
- **Regressor of interest: `shr`**, the share of earlier looks at this type that he swung at, from 0 to 1. Its coefficient is "every look swung at" minus "every look taken", at the same exact number of looks.
- **Exact-dose dummies:** 2, 3, 4 and 5 or more looks; one look is the reference.
- **Controls** (`r05.primary_x`):
  - **Other types** (`o_dif`, `o_sum`): `log1p` of swung and of taken looks at *other* types, entered as their difference and sum. The difference is placebo (a).
  - **Trip 3:** an indicator for the third plate appearance.
  - **Pitch count:** the pitcher's pitch count before this pitch (the pull-selection trap).
  - **`p_wsf`:** the pitcher's whiff per swing on this type tonight, from donor swings only, shrunk with 10 swings (`c06.tonight_controls`). This is the NOTES adaptivity trap. It is an addition to the screen's list. Without it the estimate is the same to 0.01 point.
  - **Current pitch's location:** the fixed-box flag (|x| < 0.83 ft, 1.6 < z < 3.4 ft) and its distance from the box middle (`c06.set_box`).
  - **Prior-season batter controls** (`r05.prior_season_controls`): his whiff per swing against this type in the *previous season only*, shrunk to that season's league rate for the type with 100 swings; and his previous-season swing rate, shrunk with 200 decisions. Nothing from the judged season is used.
- **Cells:** pitcher-game × type × batter side × count (`c06.CELL`). Every comparison is made inside a cell.
- **Estimator** (`r05.fit`, which wraps `c06.fe_fit`): a linear probability model with cell fixed effects. Game-cluster bootstrap, 1,000 replicates, seed 6, percentile intervals.

## Data for the judge

- **Season:** 2026. **History:** 2025, used only for the prior-season batter controls.
- **Pitches:** `$LAB/unified_2026.parquet`, read by `c06.load`. Columns: `season`, `date`, `game_pk`, `at_bat`, `pitch_n`, `batter`, `pitcher`, `stand`, `balls`, `strikes`, `ptype`, `grp`, `cls`, `speed`, `px`, `pz`, `sz_top`, `sz_bot`, `dre`.
  - R05 does not use `cls`, `dre` or `speed`. They are read only because `c06.load` reads them.
  - A missing listed file or column stops the script with no verdict.
- **Actions:** `$LAB/statsapi_1_2026/*.parquet`, columns `game_pk`, `at_bat`, `pitch_n`, `call` and `desc`. They are merged on those three keys, and the keys are the ones the unified table was built from.
  - A missing folder stops the script.
  - Unknown text falls back to `call`. A typed pitch with no action counts against a gate.
- **History actions:** Savant 2025 `description` (`$PITCH/2025.parquet`).
- **Count:** the 2026 fetcher stores the count *before* each pitch, as Savant does (C06 PREREG).
- **Pitch codes:** the same MLBAM codes as Savant. Unseen labels are dropped.
- **Location** (current-pitch controls, and S2):
  - When `$LAB/statsapi_raw_1_2026/DONE` exists, each pitch's location is rebuilt at the front of the plate, the 2023–25 Savant plane (`c06.use_raw_plate`, validated in C06).
  - Otherwise the extract's `px`/`pz` are used.
  - The judge prints which source it used.
- **No bat tracking, zone, xwOBA, spray or run value is needed.**
- **Data gates** (exit code 2, INVALID, no verdict; `judge.integrity`):
  - at least 300,000 pitches;
  - typed share at least 0.95;
  - typed pitches with no action at most 2%;
  - `desc` and `call` disagree on at most 1% of pitches;
  - league whiff per swing between 0.15 and 0.35 (development: 0.230 to 0.236);
  - at least 20,000 units (development: about 46,000 a season).
- **Location gates:**
  - at least 95% of pitches located;
  - the share in the fixed box within 0.466 ± 0.05.
  - **If either fails**, every model drops the current-pitch location terms. Without them the pooled 2023–24 estimate moves from −2.37 to −2.11. S2 is then INVALID, and the verdict still stands.

## Primary test

- **Outcome:** whiff (1) or not (0), per unit swing.
- **Estimate:** the `shr` coefficient in the model above.
- **PASS needs all of these** (`r05.verdict`):
  1. the `shr` coefficient is **at most −0.015 (−1.5 whiff points)**;
  2. its 95% bootstrap interval is **below zero** (it excludes zero);
  3. **S1**, the log half-gap, is negative: primary and secondary agree in sign (screen change 4);
  4. placebo **(a)** is not significantly negative;
  5. placebo **(b)** is not significantly negative;
  6. placebo **(c)** passes the neighbour rule (see Placebos).
- **Exit code:** 0 PASS, 1 FAIL, 2 INVALID.

## Power

- **Source:** `develop.py power`, a normal simulation (200,000 draws).
- **Standard errors (one season):** primary 1.26 points, S1 0.58, neighbour term 0.68. These are the 2024 and 2025 game-bootstrap values.
- **Assumptions:**
  - S1 is drawn at 0.60 × the primary truth, the pooled 2023–24 ratio, independently of the primary. That is conservative.
  - Placebos (a) and (b) pass.
  - The neighbour term's truth is 0.
  - 2026 is the size of 2025.

| True primary | P(PASS), frozen rule | Primary part alone |
|---|---|---|
| −2.37 (pooled 2023–24) | **0.39** | 0.47 |
| −2.25 (2023–25, weighted) | **0.35** | 0.43 |
| −2.00 | 0.28 | 0.36 |
| −1.50 | 0.15 | 0.22 |
| −1.00 (the screen's winner's-curse case) | 0.07 | 0.12 |
| 0 | 0.01 | 0.02 |

- **Power is low, and this is said up front.** A FAIL with an estimate below −1.5 is weak evidence against the claim, not a refutation.
- **The neighbour gate costs about 0.08 of power.** It fails with probability about 0.15 when the neighbour truth is zero, because the own half-gap's size sets its bar.
- **S1 alone** would pass with probability about 0.69 at its 2023–25 value (−1.43).

## Secondary reads (labelled; only S1's sign gates)

- **S1. Log half-gap** (screen change 4).
  - Units: every unit swing, dose 0 included.
  - Regressors: `log1p(swung looks)` and `log1p(taken looks)`, as difference `l_dif` and sum `l_sum`, plus the primary controls.
  - The `l_dif` coefficient is half the gap between the swung and taken slopes.
  - **Secondary pass:** at most −0.7 points with the interval below zero. It is reported. Only its sign gates the primary.
- **S2. Middle of the box** (screen change 7; the challenge system moves edge takes).
  - Only earlier looks inside |x| < 0.55 ft, 1.9 < z < 3.1 ft count.
  - The share swung among them is the regressor, with exact-dose dummies on that count and `log1p` of the other looks at the type.
  - Expect the same sign. Its effective n is about 2,000 a season, so it is noise-limited.
- **S3. Swung-to-taken ratio** (screen change 9; product framing).
  - The S1 model's swung slope over its taken slope, with bootstrap percentiles.
  - It is printed with the share of draws in which the taken slope is not negative, where the ratio has no meaning.
  - Description only.

## Placebos and negative controls (gating)

| Name | What | Fails only if | Development (2023 / 2024 / 2025) |
|---|---|---|---|
| (a) Other types | swung-minus-taken half-gap of looks at *other* types, in the primary model | interval below zero | +0.05 / +0.13 / +0.24, all intervals include 0 |
| (b) Future diet | trip-2 units: swung-minus-taken half-gap of looks at this type in *later* plate appearances tonight, added to the S1 model | interval below zero | +1.49 / +2.22 / −0.61; pooled 2023–24 +1.82 [+0.11, +3.46] |
| (c) Neighbour | swung-minus-taken half-gap of the previous hitter's looks at this type (his trips before the current trip number), added to the S1 model | same sign as the hitter's own half-gap in that model **and** at least half its size (`c06.neighbour_ok`) | +1.38 / −0.04 / −0.81 (own −1.58: **fails in 2025**) |

- **(b) The future-diet placebo has a reported opposite sign.**
  - A positive future term is what development showed on 2023–24.
  - It is the opposite of what a "he is reading the slider tonight" state would produce. The likely source is pitcher adaptivity after a whiff.
  - It is **reported, not failed**. NOTES asks for a null future placebo; the lead must accept that an opposite-signed one clears the trap.
  - The sign that **fails** the claim is **negative with an interval excluding zero**. That would mean his *later* swing/take mix predicts whiffs as well as his earlier one, so the "lesson" is a state he was already in.
- **(c) Deviation from the screen.**
  - The screen asked for the neighbour interval to sit inside ±1.0. One season's neighbour standard error is about 0.68, so its interval is about ±1.33 wide.
  - That band fails with probability near 1 even when the true neighbour term is zero: simulated power falls to 0.00 at every true value.
  - The gating rule is therefore the lead's C06 rule (4 December 2026), which C06 uses on the same exposure definition. This was decided before the 2025 replication was run.
  - The judge still prints whether the interval sits inside ±1.0, labelled "reported, not gating". **The lead must confirm this choice** before committing.

## Variants tried in development

- **Earlier work, disclosed:** the author's probe (9 specifications, round-2 learning lens) and the screen's probe (about 15 specifications) used Statcast 2023–24.
- **This build: 9 primary-type specifications, all on 2023–24:**
  - the frozen model, run on 2023, on 2024 and pooled (1 specification);
  - v1: the screen's exact controls, without `p_wsf`;
  - v2: plus his whiff per swing against this pitcher earlier tonight;
  - v3: no current-pitch location;
  - v4: trip 2 only, and trip 3 only (2 fits);
  - v5: current swing in the box, and out of it (2 fits);
  - v6: exactly one earlier look.
  - All 9 are negative (−1.12 to −5.25).
- **One rule change**, made before 2025 was seen: the neighbour gate, above.
- **2025:** opened once, after the rule was frozen, through `judge.py 2025` unchanged.

## What each outcome would mean

- **PASS.** On a fresh season, at the same number of looks, swung looks are followed by fewer whiffs on that type than taken looks, and no placebo explains it. It may be used as a refinement of C06's look count: swung looks weigh more. The ratio is estimated, not assumed, and is about 3 to 4 in development with a very wide interval. It is still a fact about outcomes. The timing story remains an interpretation.
- **FAIL with the primary at or below −1.5, interval touching zero, gates ok.** This is the likeliest failure; development's 2024 and 2025 each looked like this. It is the **"Describe" outcome**: true in four seasons of description, not a confirmed forecast. Say "in 2023–25", never "this predicts".
- **FAIL because S1 is not negative, or the primary is above zero.** The swung-versus-taken gap was noise or selection in 2023–25. Drop it. C06's single look count stands.
- **FAIL on (a).** Swinging at *anything* predicts fewer later whiffs. That is a hitter's-night or approach state, not learning the type.
- **FAIL on (b).** His later swing/take mix predicts as well as his earlier one. Recognition was already there, and the swing only revealed it.
- **FAIL on (c).** The previous hitter's swings predict this hitter's whiffs as strongly as his own. The effect belongs to the pitcher and the night.
- **INVALID.** A data gate failed. There is no verdict, and the judge must not be re-run with changed code.

## Product framing and callout

- This refines C06 and is not a hitter trait. It must never become a per-hitter leaderboard: round-2 idea 6 showed per-hitter learning rates are noise.
- **Callout, if PASS, fact wording only:** "He has swung at the slider twice tonight. Hitters who have already swung at a pitch type tend to miss it less than hitters who only watched it."
- On a "Describe" outcome, the callout is held, or carries "in 2023–25".

## Judge command

```bash
cd /home/user/baseball-theater/.claude/worktrees/poc-analytics-team && python3 poc/analytics-team/pocs/R05/judge.py 2026
```

- Run it after `$LAB/statsapi_raw_1_2026/DONE` exists, so locations are rebuilt at the development plane. If it does not exist, the extract's `px`/`pz` are used and the location gates decide.
- It prints:
  - the action counts and gates;
  - the location source;
  - the primary with its effective n;
  - S1, S2 and S3;
  - the three placebos, plus the screen's literal neighbour band;
  - the four-category table and the no-batter-control read;
  - a final line, `R05 2026: PASS` or `FAIL`, with the numbers.
- Exit codes: 0 PASS, 1 FAIL, 2 INVALID.
- **Dry runs on development seasons** (logs in `scratch/`):
  - 2025: FAIL. Primary −1.93 [−4.23, +0.38], effective n 10,522; neighbour gate failed. 16 s, exit code 1.
  - 2024: FAIL. Primary −2.05 [−4.83, +0.43]. 21 s, peak memory 711 MB.

## Prior art

The screen's prior-art section stands (`round2/screen/R05.md`).
- No published swing-versus-take split of within-game exposure was found.
- Lane and Riley, *Down on the Farm* (2025), show hitters improve with repeated looks; the visible part does not split by swing or take `[read: https://downonthefarm.substack.com/p/how-variety-and-repetition-impact (preview, via the screen)]`.
- Gray (2002) shows lab timing calibration from recent swings `[read: via the screen's search summary]`.

The measurement in MLB data looks new. The mechanism is a published lab idea.

## Lead decisions (2026-12-04, before 2026 is opened)

1. **Neighbour gate.** C06's rule is confirmed: fail only if the gate has the same sign as the effect and is at least half its size. The screen's "within ±1.0" had no power on one season. This change was frozen before the 2025 replication ran.
2. **Future-diet placebo.** A result with the opposite sign clears it. Only a negative result with its interval below zero fails.
3. **Slot.** R05 keeps its own judging slot on 2026 and is not folded into C06, whose files are already frozen. Its power is low (about 0.35–0.39), and its frozen rule already narrowly failed the 2025 replication. Expect a Describe or FAIL result, and report either plainly.
4. **Verification is lighter than the other POCs.** R05 gets a build adversary but no blind rebuild. Its expected value is low and its exposure code is C06's, which has already been rebuilt.

5. **Build adversary fixes, applied by the lead before 2026 is opened** (verify/R05). Any crash exits 2 (INVALID). A non-finite primary or placebo estimate or interval exits 2. The statistics and gates are unchanged.
