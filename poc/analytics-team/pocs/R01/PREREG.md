# R01 pre-registration: the next-meeting retreat

Source idea: `round2/habits.md` H4. Screen: `round2/screen/R01.md` (verdict BUILD-WITH-CHANGES; its required changes are applied here). Sibling of C04 (`pocs/C04/`). Built on Statcast 2023 and 2024 only. No 2025 or 2026 value was opened.

## Claim

When a batter hits a ball hard in the air against a pitcher, the next time he faces that pitcher in the same game he sees less of the pitch group he hit than the batters around him do, and the drop grows with how hard he hit it, even when the ball was caught.

Wording rule for anything a fan reads: "the pitcher's retreat follows the hitter who squared it up, in step with how hard it was hit in the air". No claim of intent. No per-pitcher trait (split-half across pitchers is -0.07 and -0.09 in development).

## Metric

All code is in `poc/analytics-team/pocs/R01/rematch.py`. `judge.py` calls it unchanged.

- **Pitch groups:** fastball (four-seam, sinker, cutter), breaking, off-speed. These come from the lab's `pitches.GROUP` through C04's `load_season`, and are shared with C04.
- **Norm** (`residuals`, which calls C04's `usage_norm` unchanged). This is the expected share of each group for a pitch, from strictly earlier days:
  - the pitcher's own share for that count and batter side, over this season and last;
  - each day fades with a 32-day half-life (the C23 30-game rule);
  - shrunk to the league share with 50 pitches;
  - plus C04's small league shift by outs and bases.
  
  The game itself never counts. On 2026, "last season" is the 2025 Savant export (pitch types, counts and sides only).
- **Residual of a pitch for group g:** [pitch is in g] minus the norm for g.
- **Trigger:** the last pitch of a plate appearance. Its group is the trigger group.
- **Rematch** (`rematch`): the same batter's next plate appearance against the same pitcher in the same game.
- **"Him minus others", whole rematch** (`d`): the mean residual of the trigger group over the rematch's pitches, minus the pitch-weighted mean residual of the trigger group over this pitcher's plate appearances two before to two after the rematch.
- **First pitch** (`d1`): the same, using only the first pitch of the rematch, minus the mean first-pitch residual of the batters around it.
- **Points:** usage share times 100.
- **Group-standardised contrast** (`contrast`, the default for every A-minus-B number): arm A's mean minus the sum over groups of A's share of triggers in group g times B's mean in group g. So every contrast is made within pitch group.
- **Interval:** 95% percentile interval from a game-cluster bootstrap. Games are resampled jointly for both arms, 300 draws, seed 7.

Arms (`arm_masks`). `OUTS` is C04's batted-ball out set: field_out, sac_fly, double_play, sac_fly_double_play, triple_play, force_out, grounded_into_double_play.

| Arm | Definition |
|---|---|
| Air out by dose bin | Event in OUTS, launch angle at least 10 and under 45 degrees. Exit speed bins: under 80, 80–90, 90–100, 100+ mph |
| Single | `single` |
| Loud out | Event in OUTS, exit speed 100+ mph, launch angle 15–45 degrees inclusive |
| Home run (loud) | `home_run`, exit speed 100+ mph, launch angle 15–45 degrees inclusive |
| Walk (calibrated zero) | `walk` |
| Hit by pitch (negative control) | `hit_by_pitch` |
| Swinging or called strikeout, weak out (descriptive) | `strikeout` with a whiff or called last pitch; an out under 85 mph |

## Data for the judge

**Tests 1 and 2, the placebos and the paired reads: season 2026.**

- Source: `$LAB/statsapi_1_2026/*.parquet`, read through C04's `_statsapi` branch, plus `batter`.
- Columns used: `game_pk`, `game_date`, `venue`, `at_bat`, `inning`, `top`, `batter`, `pitcher`, `stand`, `event`, `rbi`, `on1`–`on3`, `outs_end`, `pitch_n`, `last`, `balls`, `strikes`, `pitch_type`, `call`, `ls`, `la`.
- How each exists in 2026:
  - `event` is the Stats API eventType, which uses the same codes as Savant `events`.
  - `call` maps to the lab's result classes: S, W, T, M, Q are a whiff; C and A are called.
  - `ls` and `la` come from hitData and are filled on batted balls (17.4% of rows, per NOTES).
  - `batter` comes from matchup.
- The norm reads `$PITCH/2025.parquet` (pitch types, counts and sides) for "last season".
- The tests use no location, zone, spray, run value or bat tracking. So the 2026 zone change, the mid-plate plane and the missing columns don't touch them.
- The dry run through the Stats API branch matched the Savant branch on 2024: T1a -6.74 against -6.75, T1b -3.91 against -3.91.
- **What happens if data is missing or thin:**
  - If `batter` is missing, the run fails loudly.
  - The judge prints these checks: launch speed and angle fill on in-play endings, result class on strikeouts, the rematch rate, and the first-pitch fill. Development values: 0.997–0.998, 1.000, 0.37 and 0.997–0.999.
  - **VOID** (neither PASS nor FAIL) if either dose arm has fewer than 1,000 rematches. Development had 1,613–1,748.
  - **VOID** if `pocs/C04/retreat.py` no longer has sha256 `f93dbf85…daac`. R01 imports C04's loader and norm, so a changed C04 file changes R01. The lead must then re-run R01's development before judging.

**The descriptive home-run read: 2026 hit coordinates, or the 2025 fallback.**

- **2026 path:** used only if `$LAB/statsapi_raw_1_2026/DONE` exists.
  - Coordinates come from `liveData.plays.allPlays[].playEvents[].hitData.coordinates.coordX/coordY`, keyed by `about.atBatIndex`. These are the numbers Savant publishes as `hc_x`/`hc_y` [memory].
  - The parser (`raw_hit_coords`) was dry-run on a 2024 rebuild in that shape (`emulate_raw_feed.py`). Coordinates were found for all 2,364 games it needed, and spray was known for 99.0% of home runs.
- **Fallback:** if `DONE` is absent, the read runs on 2025 Savant (`hc_x`, `hc_y`) with `--hr-only`. That path prints nothing but the home-run read.
- 2026's score margin is rebuilt from RBI, so it misses unearned and non-RBI runs. Margin enters only this descriptive read.

## Primary test (test 1): the exit-speed dose among air outs

- **Outcome:** "him minus others" in the rematch.
- **Estimator:** the gap between the 100+ mph and the under-80 mph air-out arms, group-standardised (the under-80 arm is reweighted to the 100+ arm's mix of trigger groups).
  - **T1a:** the whole-rematch gap (`d`).
  - **T1b:** the first-pitch gap (`d1`).
- **Intervals:** game bootstrap, 300 draws, seed 7, 95% percentile.
- **Pass mark:** test 1 passes only if both parts pass.
  - **T1a:** at or below **-4.0** points, and its interval excludes zero (upper end below 0).
  - **T1b:** its interval excludes zero (upper end below 0).
- **Why T1b has no -4 mark:**
  - The screen asked for -4 on both gaps but told the builder to check the first-pitch gap first. Development gave -5.77 and -3.91.
  - One season's standard error is 1.8–1.9 points, about 1.7 times T1a's.
  - With a -4 mark, test 1 would pass only 64–67% of the time if the truth equals the development estimate. With "upper end below zero" it passes 71–76% of the time.
  - This is the one threshold set after seeing development data. It is counted as a variant below.
- All four bins are reported. The expected shape is a decline from about +0.2 to +1.2 (under 80) to about -6.8 (100+).

## Power

- **Method:** `power.py`. Each development season's bootstrap draws are re-centred on the pooled 2023–2024 estimate, and the frozen rule is applied to each draw. T1a and T1b share game resamples, so their joint pass rate comes from the same draws.
- **Results** (2023 draws / 2024 draws):
  - T1a alone (pooled -7.37, SE 1.0–1.1): 1.00 / 1.00.
  - T1b alone (pooled -4.84, SE 1.8–1.9): 0.76 / 0.71.
  - **Test 1: 0.76 / 0.71, about 0.73.** If T1b also had to reach -4: 0.67 / 0.64.
  - Test 2: 1.00 / 0.997.
  - Descriptive home-run read: the interval excludes zero 0.35 / 0.56 of the time with fine cells, and 0.36 / 0.24 with coarse cells.
- **Assumption:** a 2026 season with about as many rematches as a development season. If launch-speed fill is lower, power falls.
- **Development result under the frozen rule:**
  - 2023 passes test 1.
  - **2024 fails test 1 on T1b alone:** -3.91 [-7.39, +0.07], an upper end 0.07 above zero.
  - So a FAIL on 2026 is a realistic outcome even if R01 is true.

## Second judged test (test 2): the gradient against the walk

- **Estimate:** each arm's whole-rematch "him minus others" minus the walk arm's, group-standardised. The walk is the calibrated zero: it ends on a group but has no contact.
- **Passes if all three hold, each with its interval excluding zero:**

| Arm | Pass mark |
|---|---|
| Single | at or below -4.0 |
| Loud out | at or below -5.0 |
| Home run (loud) | at or below -8.0 |

- Reported per group (fastball, breaking, off-speed), with no per-group pass mark.
- There is no "strikeout above zero" test. Swinging strikeouts are reported per group, descriptively only. Development showed about -1.5 on fastballs.

## Secondary reads (not judged, 3)

1. **Home run minus loud out, descriptive only.**
   - Whole rematch and first pitch.
   - Loud outs are reweighted to the home runs' cells. Fine cells: 2 mph exit speed × 5 degrees launch angle × spray (pull above 15 degrees, opposite below -15, else centre, via `C04.spray_bin`) × the pitcher's lead at the rematch (≤-3, -2..-1, 0, 1..2, ≥3).
   - Coarse cells: 3 mph × 10 degrees × spray × lead.
   - **Pre-stated:** one season has about 35% power (24–56% in the simulation), so a null is not evidence against R01.
2. **Paired post-minus-pre** for every arm, and for the dose gap. Uses triggers whose batter also faced this pitcher before the trigger.
3. **Per-group gradient and the descriptive arms:** swinging strikeout, called strikeout and weak out, each minus the walk.

## Placebos and negative controls

| Check | What it must show | Development (2023 / 2024) |
|---|---|---|
| N1. The previous PA (before the trigger), each gradient arm minus the walk's previous PA, and the dose gap in the previous PA | Not significantly below zero: each interval's upper end at or above 0 (so the avoidance doesn't predate the trigger) | single +0.77 / -0.06; loud out -0.68 / +1.01; home run +1.37 / +1.26; dose gap -0.70 / +0.77; all intervals cover 0 |
| N2p. Hit by pitch minus walk, paired post-minus-pre | Interval covers 0 | +0.34 [-5.79, +5.64] / +0.12 [-5.76, +6.22] |
| N2. Hit by pitch minus walk, unpaired (reported, not judged) | None set. In development it is negative: after a hit batter, he sees less of that group | -3.23 [-5.96, -0.66] / -2.54 [-5.02, -0.30] |
| N3. The walk arm alone (reported) | Positive or near zero. This is why every arm is judged against it | +1.54 / +1.14 |

Placebos are **clean** if all N1 checks pass and N2p covers zero. Development was clean in both seasons.

## Variants tried in development (count: 10)

1. Frozen group-standardised gaps T1a and T1b (both seasons).
2. Unstandardised (pooled-group) gaps, the probe's form: whole -8.04 / -6.93, first -5.93 / -3.96.
3. The norm without C04's base-out shift: T1a -8.00 / -6.76, T1b -5.57 / -3.89.
4. "Others" = only the batter just before and just after: T1a -7.68 / -6.42, T1b -5.29 / -3.45.
5. Per-group dose gaps (fastball, breaking, off-speed) for both parts.
6. Home-run read with fine cells.
7. Home-run read with coarse cells.
8. The first-pitch threshold, chosen after the development check: interval-only instead of -4.
9. Unpaired hit by pitch as the negative control, replaced by the paired form for the verdict. The unpaired form is still reported.
10. Gradient arms per group (reported, no mark).

Before building, the screen ran about 5 attack cuts (`round2/screen/scratch/R01/`), and the author ran about 30 cuts across eight habits ideas. None of the variants moved any test across its mark except the known T1b 2024 miss.

## What each outcome would mean

- **Test 1 PASS, test 2 PASS, placebos clean:** confirmed on an unseen season.
  - When a hitter squares a ball up in the air, the pitcher throws him less of that pitch group at their next meeting. The drop grows with exit speed even when the ball is caught, and it is aimed at him, not at the batters around him.
  - It is a behaviour fact about pitchers, not a forecast of runs. Whether the retreat helps the pitcher was not tested.
  - Callout allowed, with the wording rule above.
- **T1a passes, T1b fails (test 1 FAIL):** "Describe".
  - The whole-rematch dose replicates, but the first-pitch version, which is the pitcher's choice alone, did not clear zero. About 27% of seasons do that even when the effect is real.
  - Report it as true in development and in the whole rematch, not confirmed pitch by pitch. No callout.
- **Test 1 FAIL on T1a:** the dose does not carry to a new season. R01 fails. Report it plainly.
- **Test 2 PASS, test 1 FAIL:** the ordering by result replicates, but contact quality is not shown as the driver with the result held fixed. Describe the gradient only.
- **Either test PASS with placebos NOT CLEAN:** the shift may be scouting, not reaction. Report "Describe, possibly confounded", with no callout.
- **VOID:** data too thin (fewer than 1,000 rematches in a dose arm) or C04's file changed. Fix and re-run. It is neither a pass nor a fail.
- **The descriptive home-run read** never changes a verdict. A negative interval would say a home run adds a retreat beyond an equally loud, equally pulled out. A null says nothing, given about 35% power.

## Judge command

```bash
cd /home/user/baseball-theater/.claude/worktrees/poc-analytics-team
python3 poc/analytics-team/pocs/R01/judge.py 2026
# only if that run reports "Descriptive home-run read deferred" (no DONE file in the raw 2026 feed):
python3 poc/analytics-team/pocs/R01/judge.py 2025 --hr-only
```

- The first command prints the data checks, every frozen number, and the final lines `RESULT TEST 1 (primary) PASS|FAIL …`, `RESULT TEST 2 PASS|FAIL …` and `PLACEBOS clean|NOT CLEAN …`, or `VOID: <reason>`.
- One core, under 1.5 GB, under two minutes. The home-run read on raw feeds adds about two minutes.

**Dry runs** (development seasons only; outputs in `scratch/`):

| Command | Result |
|---|---|
| `judge.py 2024 --statsapi-dir poc/analytics-team/pocs/C04/scratch/statsapi_emul_2024 --raw-dir poc/analytics-team/pocs/R01/scratch/raw_emul_2024` (the full 2026 path) | Test 1 FAIL (T1b upper +0.07), test 2 PASS, placebos clean, home-run read -3.65 [-8.21, +0.18] |
| `judge.py 2024` (Savant) | The same verdicts |
| `judge.py 2023` | Test 1 PASS, test 2 PASS, placebos clean |
| `judge.py 2023 --hr-only` (the fallback path) | Home-run read -5.95 [-11.91, -0.74] |
