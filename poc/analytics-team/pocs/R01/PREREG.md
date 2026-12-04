# R01 pre-registration: the next-meeting retreat

Source idea: `round2/habits.md` H4. Screen: `round2/screen/R01.md` (verdict BUILD-WITH-CHANGES; its required changes are applied here). Sibling of C04 (`pocs/C04/`). Built on Statcast 2023 and 2024 only. No 2025 or 2026 value was opened.

Verification:

- The blind rebuild agrees (`verify/R01/REBUILD.md`).
- The build adversary (`verify/R01/ATTACK.md`) asked for two code fixes and four prose fixes. All are applied here:
  - 4,000 bootstrap draws;
  - a hash guard on the lab files;
  - corrected development verdict, placebo and survivorship wording;
  - the new-pitcher read.

## Claim

When a batter hits a ball hard in the air against a pitcher, the next time he faces that pitcher in the same game he sees less of the pitch group he hit than the batters around him do, and the drop grows with how hard he hit it, even when the ball was caught.

**Wording rule** for anything a fan reads: "the pitcher's retreat follows the hitter who squared it up, in step with how hard it was hit in the air".

- No claim of intent.
- No per-pitcher trait. Split-half across pitchers is -0.07 and -0.09 in development.
- **The home-run arm mostly follows the batter, not the pitcher.** About 60% of the home-run hitter's retreat also appears when he next faces a *different* pitcher. So describe it as "the staff shows him less", never as the reaction of the man who allowed the home run.
- The dose effect is about 70% specific to the same pitcher (or battery), so the dose wording above stands.

## Metric

All code is in `poc/analytics-team/pocs/R01/rematch.py`. `judge.py` calls it unchanged.

- **Pitch groups:** fastball (FF, SI, FC, FA), breaking (SL, ST, SV, CU, KC, CS), off-speed (CH, FS, FO, SC, KN, EP). These come from `poc/analytics/lib/pitches.GROUP` through C04's `load_season`. Pitches with no group (pitchouts, unknown types) are dropped before anything is computed. The PA's last remaining pitch is its ending pitch only if that pitch is grouped; PAs whose last pitch has no group give no trigger.
- **Norm** (`residuals`, calling C04's `usage_norm` unchanged; C04's `retreat.py` sha256 `f93dbf85…daac`). For each pitch, the expected share of group g is P + S, from strictly earlier days (`harness.prior_cum` and C04's `_decayed_prior` exclude the same day, doubleheaders included):
  - **P, the pitcher part:** (his decayed count of g + 50 × L) / (his decayed pitches + 50).
    - His counts are in the cell pitcher × balls × strikes × batter side, over this season and last.
    - Each earlier day is weighted 2^(-days ago / 32). Last season's final day sits one day before this season's first.
    - The 50 is in the same decayed-pitch units.
  - **L, the league share:** league share of g in the cell balls × strikes × batter side, over all earlier days of this season and last, not decayed.
    - On the very first day of the data, with no earlier day, it falls back to that cell's whole-data share (this touches only the first day of the earliest loaded season).
  - **S, the base-out shift:** (league count of g + 200 × Lc) / (league pitches + 200) − Lc.
    - The counts are in the cell balls × strikes × outs at PA start × bases at PA start, over all earlier days, not decayed.
    - Lc is the league share of g in balls × strikes, earlier days, not decayed.
    - It is shrunk to zero with 200 pitches. It is not clipped.
  - **Which seasons:** in 2023 there is no prior season (no 2022 file), so the norm starts cold. In 2024 last season is 2023. On 2026, last season is the 2025 Savant export (pitch types, counts, sides, outs and bases are what the norm uses).
  - **Robustness:** dropping S moves T1a by under 0.02 points (variant 3).
- **Residual of a pitch for group g:** [pitch is in g] minus its norm for g.
- **Trigger:** the last pitch of a plate appearance. Its group is the trigger group.
- **PA order:** within each (game, pitcher), plate appearances are numbered k = 0, 1, 2, … in at-bat order (`pa_table`).
- **Rematch** (`rematch`): the same batter's next plate appearance against the same pitcher in the same game: the smallest at-bat number above the trigger's.
- **"Others"** (`_around`): this pitcher's plate appearances at positions k−2, k−1, k+1, k+2, where k is the rematch's position. Positions that don't exist (start or end of his outing) are skipped.
  - No batter is excluded by rule. The trigger plate appearance can fall inside only if the rematch comes within two of this pitcher's plate appearances of it.
  - That happened in 177 of 67,604 rematches (2023) and 242 of 67,105 (2024). The median distance is 9 plate appearances.
- **"Him minus others", whole rematch** (`d`): the mean residual of the trigger group over the rematch's grouped pitches, minus the pitch-weighted mean residual of the trigger group over all grouped pitches of the "others".
- **First pitch** (`d1`): the residual of the trigger group on the rematch's pitch number 1 (missing if that pitch is not grouped), minus the mean, over "others" whose pitch 1 is grouped, of their first-pitch residual.
- **Points:** usage share times 100.
- **Group-standardised contrast** (`contrast`, the default for every A-minus-B number):
  - It is arm A's mean minus Σ_g (A's share of triggers in g) × (B's mean in g), so every contrast is made within pitch group.
  - A single-arm read is the arm's plain mean.
  - Rows with a missing value are left out.
- **Interval: the exact resampling call** (`contrast`).
  - The games are G = `np.unique` of the game ids in arm A and arm B together (sorted, so the order of arms doesn't matter).
  - The generator is `rng = np.random.default_rng(7)`, created afresh for every contrast.
  - For each of 4,000 draws, the game weights are `np.bincount(rng.integers(0, len(G), len(G)), minlength=len(G))`.
  - Per-game, per-group sums and counts are multiplied by those weights, and the contrast is recomputed.
  - The 95% interval is the 2.5th and 97.5th `np.nanpercentile` of the 4,000 draws.
  - The descriptive home-run read (`cell_matched`) uses the same call, with fixed cell weights.

**Arms** (`arm_masks`). `OUTS` is C04's batted-ball out set: field_out, sac_fly, double_play, sac_fly_double_play, triple_play, force_out, grounded_into_double_play. Arms may overlap (a loud out is also a 100+ air out).

| Arm | Definition |
|---|---|
| Air out by dose bin | Event in OUTS, launch angle at least 10 and under 45 degrees, exit speed known. Bins: under 80, 80–90, 90–100, 100+ mph |
| Single | `single` |
| Loud out | Event in OUTS, exit speed 100+ mph, launch angle 15–45 degrees inclusive |
| Home run (loud) | `home_run`, exit speed 100+ mph, launch angle 15–45 degrees inclusive |
| Walk (calibrated zero) | `walk` |
| Hit by pitch (negative control) | `hit_by_pitch` |
| Swinging or called strikeout, weak out (descriptive) | `strikeout` with a whiff or called last pitch; an out under 85 mph |

## Data for the judge

**Tests 1 and 2, the placebos, the paired reads and the new-pitcher read: season 2026.**

- **Source:** `$LAB/statsapi_1_2026/*.parquet`, read through C04's `_statsapi` branch, plus `batter`.
- **Columns used:** `game_pk`, `game_date`, `venue`, `at_bat`, `inning`, `top`, `batter`, `pitcher`, `stand`, `event`, `rbi`, `on1`–`on3`, `outs_end`, `pitch_n`, `last`, `balls`, `strikes`, `pitch_type`, `call`, `ls`, `la`.
- **How each exists in 2026:**
  - `event` is the Stats API eventType, which uses the same codes as Savant `events`.
  - `call` maps to the lab's result classes: S, W, T, M, Q are a whiff; C and A are called.
  - `ls` and `la` come from hitData and are filled on batted balls (17.4% of rows, per NOTES).
  - `batter`, `pitcher` and `stand` come from each play's matchup. So a pitch thrown before a mid-PA pitching change is credited to the final pitcher. In Savant 2024 this affects 58 of 182,869 plate appearances. The adversary's matchup emulation gave the same verdicts.
  - `pitch_n` counts pitches only, so "first pitch" means what it means in Savant.
- **The norm** reads `$PITCH/2025.parquet` for "last season".
- **Not used by these tests:** location, zone, spray, run value, bat tracking. So the 2026 zone change, the mid-plate plane and the missing columns don't touch them.
- **Branch check:** the dry run through the Stats API branch matched the Savant branch on 2024 (T1a -6.74 against -6.75; T1b -3.91 against -3.91).
- **The judge prints checks** before reading any outcome:
  - launch speed and angle fill on in-play endings (development 0.997–0.998);
  - result class on strikeouts (1.000);
  - the rematch rate (0.37);
  - the first-pitch fill (0.997–0.999);
  - rematch counts per arm.
- **VOID** (neither PASS nor FAIL) if:
  - either dose arm has fewer than 1,000 rematches (development: 1,613–1,748);
  - `pocs/C04/retreat.py` no longer has sha256 `f93dbf85…daac`;
  - `poc/analytics/lib/pitches.py` no longer has sha256 `acfaccb8…bd0c`, or `poc/analytics/lib/harness.py` no longer has sha256 `3ad620c4…1a6a`. C04, and so R01, reads pitch groups, result classes and earlier-day sums from them.

  After a hash VOID, the lead must re-run R01's development before judging.

**The descriptive home-run read: 2026 hit coordinates, or the 2025 fallback.**

- **2026 path:** only if `$LAB/statsapi_raw_1_2026/DONE` exists.
  - Coordinates come from `liveData.plays.allPlays[].playEvents[].hitData.coordinates.coordX/coordY`, keyed by `about.atBatIndex`. These are the numbers Savant publishes as `hc_x`/`hc_y` [memory].
  - The parser (`raw_hit_coords`) was dry-run on a 2024 rebuild in that shape (`emulate_raw_feed.py`). Coordinates were found for all 2,364 games needed, and spray was known for 99.0% of home runs.
- **Fallback:** if `DONE` is absent, the read runs on 2025 Savant (`hc_x`, `hc_y`) with `--hr-only`, which prints nothing but the home-run read.
- **Margin:** 2026's score margin is rebuilt from RBI, so it misses unearned and non-RBI runs. Margin enters only this descriptive read.

## Primary test (test 1): the exit-speed dose among air outs

- **Outcome:** "him minus others" in the rematch.
- **Estimator:** the gap between the 100+ mph and the under-80 mph air-out arms, group-standardised (the under-80 arm is reweighted to the 100+ arm's trigger-group mix).
  - **T1a:** the whole-rematch gap (`d`).
  - **T1b:** the first-pitch gap (`d1`).
- **Intervals:** game bootstrap, 4,000 draws, seed 7, 95% percentile, exactly as above.
- **Pass mark:** test 1 passes only if both parts pass.
  - **T1a:** at or below **-4.0** points, and its interval excludes zero (upper end below 0).
  - **T1b:** its interval excludes zero (upper end below 0).
- **Why T1b has no -4 mark.** The screen asked for -4 on both gaps but told the builder to check the first-pitch gap first.
  - Development gave -5.77 and -3.91, with a standard error of 1.8 points, about 1.7 times T1a's.
  - With a -4 mark, test 1 would pass 68–69% of the time if the truth equals the development estimate. With "upper end below zero" it passes 75–78% of the time.
  - This threshold was set after seeing development data. It is counted as a variant.
- **Why 4,000 draws.** The first freeze used 300.
  - At 300 draws, the 97.5th percentile rests on about 7 draws, and its Monte Carlo SD is about 0.23 points. Development 2024's T1b upper end was +0.07 at seed 7, but passed at 37 of 40 other seeds (verify/R01/ATTACK.md section 6).
  - At 4,000 draws that SD is about 0.06. The change can't move an estimate, only bring the interval closer to its exact value. The adversary asked for it, and the lead approved.
  - Even so, a 2026 T1b upper end within about ±0.15 of zero should be reported as borderline.
- **Reporting:** all four bins are reported. The expected shape is a decline from about +0.2 to +1.2 (under 80) to about -6.8 (100+).

## Power

- **Method** (`power.py`): each development season's 4,000 bootstrap draws are re-centred on the pooled 2023–2024 estimate, and the frozen rule is applied to each draw. T1a and T1b share game resamples, so their joint pass rate comes from the same draws.
- **Results** (2023 draws / 2024 draws):
  - T1a alone (pooled -7.37, SE 1.07): 0.999 / 1.000.
  - T1b alone (pooled -4.84, SE 1.79–1.83): 0.775 / 0.754.
  - **Test 1: 0.775 / 0.754, about 0.76.** If T1b also had to reach -4: 0.685 / 0.676.
  - Test 2: 0.997 / 0.999.
  - Descriptive home-run read: the interval excludes zero 0.35 / 0.53 of the time with fine cells, 0.40 / 0.24 with coarse cells.
- **Assumption:** a 2026 season with about as many rematches as a development season. Lower launch-speed fill would lower power.
- **Development result under the frozen rule: both seasons pass test 1.**
  - 2023: T1a -8.00 [-10.03, -5.81], T1b -5.77 [-9.23, -2.25].
  - 2024: T1a -6.75 [-8.88, -4.63], T1b -3.91 [-7.45, -0.22].
  - About a quarter of seasons would still fail on T1b even if R01 is exactly as true as in development.

## Second judged test (test 2): the gradient against the walk

Each arm's whole-rematch "him minus others" minus the walk arm's, group-standardised. The walk is the calibrated zero: it ends on a group but has no contact, and its positive level is the same in the PA before the trigger (structural, not a reaction).

**Passes if all three hold, each with its interval excluding zero:**

- single at or below -4.0;
- loud out at or below -5.0;
- home run (loud) at or below -8.0.

Reported per group (fastball, breaking, off-speed), with no per-group mark. There is no "strikeout above zero" test. Swinging strikeouts are reported per group, descriptively. Development shows about -1.5 on fastballs.

The home-run arm is a statement about the batter (see the claim): it passes test 2 largely because the whole staff shows a home-run hitter less of that group.

## Secondary reads (not judged, 3)

1. **Home run minus loud out, descriptive only.**
   - Whole rematch and first pitch.
   - Loud outs are reweighted to the home runs' cells (`hr_cells`). Fine cells: 2 mph exit speed × 5 degrees launch angle × spray (pull above 15 degrees, opposite below -15, else centre, via `C04.spray_bin`) × the pitcher's lead at the rematch (≤-3, -2..-1, 0, 1..2, ≥3). Coarse cells: 3 mph × 10 degrees × spray × lead.
   - **Pre-stated:** one season has about 35% power (24–53% in the simulation), so a null is not evidence against R01.
2. **Paired post-minus-pre** for every arm and for the dose gap. Uses triggers whose batter also faced this pitcher before the trigger.
3. **Per-group gradient and the descriptive arms:** swinging strikeout, called strikeout and weak out, each minus the walk.

## Placebos and negative controls

| Check | What it must show | Development (2023 / 2024), 4,000 draws |
|---|---|---|
| N1. The previous PA (before the trigger), each gradient arm minus the walk's previous PA, and the dose gap in the previous PA | Not significantly below zero: each interval's upper end at or above 0, so the avoidance doesn't predate the trigger | single +0.77 / -0.06; loud out -0.68 / +1.01; home run +1.37 / +1.26; dose gap -0.70 / +0.77; all intervals cover 0 |
| N2p. Hit by pitch minus walk, paired post-minus-pre | Interval covers 0 | +0.34 [-5.54, +6.05] / +0.12 [-5.76, +6.16] |
| N2. Hit by pitch minus walk, unpaired (reported, not judged) | None set. Development shows a real retreat after a hit batter | -3.23 [-5.75, -0.59] / -2.54 [-4.92, -0.10] |
| N3. The walk arm alone (reported) | Positive or near zero. This is why every arm is judged against it | +1.54 / +1.14 |

"Placebos **clean**" means all N1 checks pass and N2p covers zero.

**But N2p cannot fail in practice.** Its standard error is about 3 points, so the smallest shift it would catch 80% of the time is about 8 points, larger than the whole dose effect. "Placebos clean" therefore rests on N1, which would catch a scouting shift of 1.4–2.9 points (verify/R01/ATTACK.md section 7). The placebo verdict changes only the wording of a result, never test 1 or test 2.

**Reported, not gating: the new-pitcher read** (`next_new_pitcher`, judge prints it as `NP …`).

- **Definition:** the batter's very next plate appearance in the game, kept when it is against a different pitcher, scored with the same "him minus others" (that pitcher's batters around it). It covers about 36% of triggers.
- **Development (2023 / 2024):**
  - dose gap, whole: -1.86 [-3.87, +0.26] / -2.21 [-4.44, +0.02];
  - dose gap, first pitch: -2.78 / -1.80;
  - home run minus walk: -7.42 [-8.85, -6.02] / -6.17 [-7.79, -4.61];
  - loud out minus walk: -1.10 / -1.36;
  - single minus walk: -1.39 / -1.45.
- **What it means:**
  - About 2 of the dose gap's 7 points, and about 60% of the home-run arm's retreat, also show against a new pitcher.
  - On 2026 it is reported next to the tests. It decides nothing.
  - It is read only for the claim's wording: if its dose gap reaches the size of T1a, the dose result is about the batter, not the pitcher, and the dose callout must not say "his pitcher".

## Variants tried in development (count: 12)

1. Frozen group-standardised gaps T1a and T1b (both seasons).
2. Unstandardised (pooled-group) gaps, the probe's form.
3. The norm without C04's base-out shift: T1a -8.00 / -6.76, T1b -5.57 / -3.89.
4. "Others" = only the batter just before and just after: T1a -7.68 / -6.42, T1b -5.29 / -3.45.
5. Per-group dose gaps (fastball, breaking, off-speed) for both parts.
6. Home-run read with fine cells.
7. Home-run read with coarse cells.
8. The first-pitch threshold set after the development check: interval-only instead of -4.
9. Unpaired hit by pitch as the negative control, replaced by the paired form for the verdict. Both are reported.
10. Gradient arms per group (reported, no mark).
11. Bootstrap draws changed from 300 to 4,000 after verification. The direction is neutral; it flips development 2024's T1b from +0.07 to -0.22.
12. The new-pitcher read added after verification (reported, not gating).

**Also run:**

- The screen ran about 5 attack cuts before building (`round2/screen/scratch/R01/`). The author ran about 30 cuts across eight habits ideas.
- The build adversary ran about 230 diagnostic cuts of the frozen test (`verify/R01/`). Under every one, T1a stays at or below -4.8, including worst-case survivorship trimming.
- The frozen metric, arms and marks were not changed by any of them.

## What each outcome would mean

- **Test 1 PASS, test 2 PASS, placebos clean:** confirmed on an unseen season.
  - When a hitter squares a ball up in the air, the pitcher throws him less of that pitch group at their next meeting. The drop grows with exit speed even when the ball is caught.
  - It is mostly specific to that pitcher; about 30% also shows with a new pitcher.
  - A home run's extra retreat is mostly staff-wide.
  - It is a behaviour fact about pitchers, not a forecast of runs. Whether the retreat helps the pitcher was not tested.
  - Callout allowed, with the wording rule above.
- **T1a passes, T1b fails (test 1 FAIL):** "Describe".
  - The whole-rematch dose replicates. The first-pitch version, the pitcher's choice alone, did not clear zero; about 24% of seasons do that even when the effect is real.
  - T1b is also the part that is not robust to worst-case survivorship: -3.75 / -0.81 trimmed.
  - Report it as true in development and in the whole rematch, not confirmed pitch by pitch. No callout.
- **Test 1 FAIL on T1a:** the dose does not carry to a new season. R01 fails. Report it plainly.
- **Test 2 PASS, test 1 FAIL:** the ordering by result replicates, but contact quality is not shown as the driver with the result held fixed. Describe the gradient only, as a staff-wide pattern for home runs.
- **Either test PASS with placebos NOT CLEAN** (an N1 contrast significantly negative): the shift may be scouting, not reaction. Report "Describe, possibly confounded", with no callout.
- **VOID:** data too thin, or a pinned file changed. Fix and re-run. It is neither a pass nor a fail.
- **The descriptive home-run read** never changes a verdict.
  - A negative interval would say a home run adds a retreat beyond an equally loud, equally pulled out.
  - A null says nothing, given about 35% power.

## Judge command

```bash
cd /home/user/baseball-theater/.claude/worktrees/poc-analytics-team
python3 poc/analytics-team/pocs/R01/judge.py 2026
# only if that run reports "Descriptive home-run read deferred" (no DONE file in the raw 2026 feed):
python3 poc/analytics-team/pocs/R01/judge.py 2025 --hr-only
```

- The first command prints the hash checks, the data checks, every frozen number and the new-pitcher read.
- It ends with `RESULT TEST 1 (primary) PASS|FAIL …`, `RESULT TEST 2 PASS|FAIL …` and `PLACEBOS clean|NOT CLEAN …`, or `VOID: <reason>`.
- One core, under 1.5 GB (development peak 1.04 GB), 1–1.5 minutes. The home-run read on raw feeds adds about two minutes.

**Dry runs** (development seasons only, 4,000 draws; outputs in `scratch/`):

| Command | Result |
|---|---|
| `judge.py 2024 --statsapi-dir poc/analytics-team/pocs/C04/scratch/statsapi_emul_2024 --raw-dir poc/analytics-team/pocs/R01/scratch/raw_emul_2024` (the full 2026 path) | Test 1 PASS (T1a -6.74 [-8.87, -4.61], T1b -3.91 [-7.45, -0.22]), test 2 PASS, placebos clean, home-run read -3.65 [-8.36, +0.96] |
| `judge.py 2024` (Savant) | The same verdicts: T1a -6.75 [-8.88, -4.63], T1b -3.91 [-7.45, -0.22] |
| `judge.py 2023` | Test 1 PASS (T1a -8.00 [-10.03, -5.81], T1b -5.77 [-9.23, -2.25]), test 2 PASS, placebos clean |
| `judge.py 2023 --hr-only` (the fallback path) | Home-run read -5.95 [-12.11, -0.14] |
