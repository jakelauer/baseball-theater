# R04 pre-registration: the wall lottery (the satisfied hitter)

Frozen on 2026-12-04, before anyone opens a 2025 value or any 2026 file. Built on Statcast 2023 and 2024 only. The judge is Statcast 2025 and the 2026 season, pooled. The binding changes come from the screen, `round2/screen/R04.md`, "If built: required changes to the spec". This contract follows all of them.

**Design source.** The natural experiment is borrowed. Yashiki (2025) compares home runs with fly outs that landed near the wall. That paper is Tohoku University discussion paper TUPD-2025-002. It shows that managers reward the home-run hitter with playing time and a higher lineup spot [read: https://www2.econ.tohoku.ac.jp/~PDesign/dp/TUPD-2025-002.pdf, as summarised in the R04 screen]. What R04 adds is the outcome: the same hitter's own swing decisions later in the same game.

## Claim

After a home run, a hitter swings less often in his next plate appearance tonight than after a fly out struck as hard, as high, as far and in the same direction.

## Metric

All code is in `poc/analytics-team/pocs/R04/`. The judge runs it unchanged.

1. **Swing.** A pitch is a swing if its result class is a whiff, a foul or a ball in play. The classes come from the lab's `SAV_CLS` and `API_CLS` in `poc/analytics/lib/pitches.py`, so bunt attempts count as swings. Functions: `r04.swing_from_description` for Savant, `r04.swing_from_call` for the Stats API.
2. **Pitch class.** Fastball, breaking ball or offspeed, from the lab's `GROUP` map.
3. **Swing residual** (`r04.league_swing_residual`). The residual is the swing (1 or 0) minus the league swing rate for the same pitch class, balls, strikes and Statcast zone. The league rate is computed within that season only. A pitch with no class or no zone has no residual.
4. **Events** (`r04.candidate_events`). An event is a plate appearance that ends on a fly ball meeting all of these:
   - exit speed of 95 mph or more;
   - launch angle of 20 to 40 degrees;
   - distance of 350 to 425 feet;
   - a result of `home_run`, `field_out` or `sac_fly`.

   Balls off the wall that fell for hits are excluded.
5. **Spray** (`r04.spray`, which reuses C04's `spray_bin`). The spray angle is atan2(hc_x − 125.42, 198.27 − hc_y), in degrees:
   - pull: more than 15 degrees to the batter's pull side;
   - opposite field: more than 15 degrees the other way;
   - centre: anything in between.

   Events without hit coordinates are dropped.
6. **Cells** (`r04.cell_id`). Each cell is a season, by distance in 8-foot steps, by angle in 7-degree steps, by spray direction. Cells are built within each season.
7. **Overlap weights** (`r04.overlap_weights`). Keep a cell only if home runs are 15 to 85% of its balls and it holds at least 20 balls. Let p be the cell's home-run share. Each home run gets weight 1 − p and each out gets weight p.
8. **Trip outcome** (`r04.pa_table`, `r04.trip_means`, `r04.attach_trip`). This is the mean swing residual over every pitch thrown before two strikes in the hitter's next plate appearance in the same game. Any pitch class counts. The placebo is the same number for his previous plate appearance.
9. **Estimate** (`r04.estimate`). The weighted mean of the home runs minus the weighted mean of the outs, over events that have the outcome. It is in swing-rate points: −2.0 means 2 fewer swings per 100 pitches.

Here are the frozen constants as `r04.py` holds them:

| Constant | Value |
|---|---|
| `EV_MIN` | 95.0 |
| `LA_LO`, `LA_HI` | 20, 40 |
| `D_LO`, `D_HI` | 350, 425 |
| `EVENTS` | home_run, field_out, sac_fly |
| `D_STEP`, `LA_STEP` | 8, 7 |
| `SHARE_LO`, `SHARE_HI`, `MIN_CELL` | 0.15, 0.85, 20 |
| `B_DRAWS`, `SEED` | 2000, 404 |
| `PASS_EST` | −2.0 |

## Data for the judge

| Need | 2025 (Savant export, `$PITCH/2025.parquet`) | 2026 (raw Stats API live feeds, `$LAB/statsapi_raw_1_2026/<game_pk>.json.gz` plus a `DONE` file) |
|---|---|---|
| Regular season only | `game_type == "R"` | `gameData.game.type == "R"` |
| Game, plate appearance, pitch order | `game_pk`, `at_bat_number`, `pitch_number` | `gamePk`, `about.atBatIndex + 1`, `pitchNumber` |
| Batter, side, half-inning | `batter`, `stand`, `inning_topbot` | `matchup.batter.id`, `matchup.batSide.code`, `about.isTopInning` |
| Swing | `description` → `SAV_CLS` | `details.call.code` → `API_CLS` |
| Pitch class | `pitch_type` → `GROUP` | `details.type.code` → `GROUP` |
| Count | `balls`, `strikes` | the `count` of the previous play event (counts are recorded after each pitch) |
| Zone | `zone` | `pitchData.zone` |
| Event | `events` | `result.eventType`, on the last pitch |
| Exit speed, angle | `launch_speed`, `launch_angle` | `hitData.launchSpeed`, `launchAngle` |
| Distance | `hit_distance_sc` | `hitData.totalDistance` |
| Spray | `hc_x`, `hc_y` | `hitData.coordinates.coordX`, `coordY` |

**How the 2026 parser was checked.** `raw_feed.py` was tested only on the three 2024 sample feeds in `round2/scratch/data/feeds/`, with `test_raw_feed.py`. One of the three, game 752239, is a Triple-A game, so only two games could be compared with Savant. On those 594 pitches the parser agrees exactly on:

- the plate-appearance and pitch keys;
- batter, pitcher and side;
- pitch type and count;
- the swing class and the event;
- on balls in play: exit speed, angle and both hit coordinates.

Two fields differ, and both are measured:

- **Distance.** The feed's `totalDistance` matches Savant exactly on all 6 home runs. On other balls it reads 0 to 4 feet longer, and on fly outs it reads about 1.1 to 1.4 feet longer on average. In development, adding 1.5 feet to every out's distance moved the estimate from −4.02 to −4.13 (variant V9). No correction is applied.
- **Zone.** The feed's zone agrees with Savant's on 91% of pitches. The rest fall in a neighbouring cell, so it is a different calculation. Because the residual is built within each season from that season's own zones, this blurs the 2026 baseline a little. It does not separate the arms.

**Other 2026 notes** (from NOTES.md):

- The zone itself changed in 2026, with a shorter top and new edge calls. The within-season residual absorbs this for both arms alike.
- 2026 locations may be measured at mid-plate. R04 uses only the zone number, not locations.
- The old 2026 extract has no hit coordinates, which is why R04 reads the raw feeds.

**Usability gate for 2026.** `judge.py` checks the raw 2026 season before using it:

- **G1:** the DONE file exists. Without it the judge stops with NOT READY and does not fall back.
- **G2:** distance and both hit coordinates are filled on at least 90% of the window fly balls (exit speed 95 or more, angle 20 to 40). This must hold for home runs and for outs separately.
- **G3:** zone is filled on at least 95% of pitches, and the swing class is known on at least 99%.
- **G4:** the count of matched events is within 20% of 2025's.

If any of G2 to G4 fails, 2026 is dropped. The judge then prints FALLBACK and judges 2025 alone under the single-season rule below.

## Primary test

- **Outcome:** the estimate above, for the next trip.
- **Estimator:** weighted home run minus out, pooled over 2025 and 2026. Each season keeps its own cells and weights.
- **Intervals:** a 95% percentile bootstrap over games, with 2,000 draws and seed 404. Games are resampled within each season, and the pooled and per-season numbers come from the same draws (`r04.game_bootstrap`).
- **Pass** (`r04.verdict`). All four must hold:
  1. the pooled estimate is at or below −2.0 points;
  2. the pooled 95% interval excludes zero, lying wholly below it;
  3. each season's estimate is negative;
  4. the pooled previous-trip placebo's 95% interval covers zero.
- **Single-season fallback.** This is 2025 alone, used only if 2026 fails the gate or its fetch is abandoned. The estimate must be at or below −2.0, its interval must lie below zero, and the placebo interval must cover zero.

## Power

From `power.py`, which simulates from the development standard errors. Those are 1.53 and 1.39 for single seasons, and 1.02 pooled, which matches the bootstrap.

| True effect (points) | Pass, 2025 + 2026 pooled | Pass, 2025 alone (fallback) |
|---|---|---|
| −4.0 (the development estimate) | 0.92 | 0.71 |
| −3.5 | 0.88 | 0.60 |
| −3.0 (sized for winner's curse, as the screen asks) | 0.78 | 0.48 |
| −2.5 | 0.64 | 0.35 |
| −2.0 | 0.46 | 0.25 |
| 0 (no effect) | 0.02 | 0.02 |

## Secondary reads (labelled; no pass mark)

1. **S1: next trip minus previous trip, within the same event.** This uses events that have both trips. Development gave −1.85 (−5.20, +1.45).
2. **S2: same class minus other classes.** This is the swing residual on the homered or caught pitch's class, minus the other classes, in the next trip. It is describe-only, because the screen killed the class-specific claim. Development gave −1.52 (−6.57, +3.61).
3. **S3: the author's original cells, without spray.** Development gave −3.47 (−4.80, −2.08). This read is confounded by pull direction: the home-run arm was pulled about 63 to 65 points more often.
4. **S4: next trip minus all earlier trips tonight, within the same event** (`r04.earlier_trips_mean`). The baseline pools the pitches of every earlier trip that night, so it is steadier than S1's single previous trip. Development gave −3.09 (−6.19, −0.02); all earlier trips alone gave −0.01 (−1.90, +1.95).
5. **S5: the previous-game placebo** (`r04.previous_game_mean`). This is the hitter's swing residual over his whole previous game this season, with games ordered by date. Development gave +0.11 (−0.78, +0.98). The judge also prints next trip minus previous game, which was −3.83 (−6.01, −1.51).

**Amendment, 2026-12-04.** S4 and S5, and the gate's describe-only lines (game files against DONE's count, and the share of pitches with a known pitch type and class), were added after a CLEAN build adversary review (`verify/R04/ATTACK.md`, its improvements 1 and 2) and before any judge run. No 2025 value or 2026 file was opened. They are describe-only. The pass rule, the gate's pass logic and the primary metric are unchanged, and the dry run reproduces the frozen primary and placebo exactly. To support S5, `r04.py` now keeps each game's date; nothing in the primary uses it. The hashes below are the amended files'.

## Placebos and negative controls

- **The previous-trip placebo is in the pass rule.** The same outcome in the hitter's previous plate appearance must show nothing, so its pooled interval must cover zero. In development it was −0.34 (−2.45, +1.69).
- **Development only, not in the judge.** Each of these must show no effect in the home-run direction:
  - teammates over the whole game, the night placebo: +0.29 (−0.01, +0.60);
  - teammates between the event and the next trip: +0.79 (+0.16, +1.41). This points the opposite way, so the night cannot fake the drop.
- **Dropped.** The "new pitcher rules out the pitcher's retreat" argument is gone. The screen found that new pitchers also throw the homered class 4 to 5 points less. The retreat is handled instead by three things:
  - the residual is adjusted for pitch class, count and zone;
  - a fine-location residual (V4) gave −3.93;
  - an expectedness-adjusted residual (V6) gave −4.25.

## Variants tried in development

- **Round 2 author:** 4 designs and about 14 cuts.
- **Screen:** about 40 more cuts.
- **This build:** the primary test was fixed by the screen before any code ran, and it was run once, unchanged. Besides it, 27 describe-only reads were run (V1 to V12 in DEV-RESULT.md). Three data-path checks were run: the raw-feed test, the dry run and the fallback run.
- **Choices made before the first run, as differences from the screen's probe:**
  - the lab's pitch classes, which also place rare types (FA, CS, FO, SC, KN, EP);
  - bunt attempts counted as swings;
  - no requirement that the event pitch's own class be known.

  The screen's pooled spray-matched number was −4.0 (−5.8, −2.3). This build gets −4.02 (−6.04, −2.06).

## What each outcome would mean

- **PASS.** On two seasons the build never touched, hitters swing less early in the count in the trip after a home run than after an equally struck caught fly. The ball's fate changed the hitter, not just the contact. That is a description of behaviour, and it is repeatable. It is not yet a forecast of runs, because R04 never tests whether the swing drop helps or hurts the hitter.
- **FAIL with a negative pooled estimate above −2.0, or an interval reaching zero.** The effect is smaller than development showed, which is the expected winner's curse. At most it is "Describe": true on 2023 and 2024, too small to promise.
- **FAIL because one season is positive.** The effect is not stable across seasons, so make no claim.
- **FAIL because the placebo interval excludes zero.** The two arms already differed before the event. The design is broken by selection, so make no claim, whatever the next-trip number says.
- **FALLBACK.** The same reading applies, on 2025 alone, with the lower power shown above.

## Judge command

The lead runs this once, after `$LAB/statsapi_raw_1_2026/DONE` exists and after this file is committed:

```bash
python3 poc/analytics-team/pocs/R04/judge.py 2025 2026
```

It prints the gate, the primary and the placebo per season and pooled, then the five secondary reads, then a `RESULT ... PASS` or `FAIL` line. If the 2026 fetch is abandoned, the pre-registered fallback is `python3 poc/analytics-team/pocs/R04/judge.py 2025`.

**Dry run, on development seasons only.** Rerun after the amendment, it ran end to end in 30 seconds, with a 0.67 GB peak:

```bash
python3 poc/analytics-team/pocs/R04/emulate_raw_feed.py 2024
python3 poc/analytics-team/pocs/R04/judge.py 2023 2024 --raw 2024=poc/analytics-team/pocs/R04/scratch/raw_emul_2024
```

It reads 2023 through the Savant path and 2024 through the raw-feed path. The raw path reproduced the Savant path's 2024 numbers exactly. It printed `RESULT PASS: estimate -4.02 [-6.04, -2.06]`, with each season negative and the placebo covering zero. S4 and S5 printed −3.09 (−6.19, −0.02) and +0.11 (−0.78, +0.98), the adversary's numbers exactly. The gate's new line printed 2,429 game files against DONE's count of 2,429, and a pitch type known on 0.996 of pitches. (The real fetcher writes `<N> games` into DONE; the emulator's DONE was given that line for this run.) A gate failure was also tested: the three sample feeds stood in as "2024", and the judge dropped them and printed `RESULT FALLBACK (season 2023 alone ...)`.

**Frozen files, by SHA-256** (the judge also checks C04's `retreat.py` itself):

| File | SHA-256 |
|---|---|
| `r04.py` | 9b49aa853152f92cf879a0fcd9eb503d2016af3cd115649db666008b040c42be |
| `raw_feed.py` | ecf102feeb62ac3192ad0e05b2d986d916a99ff2f9574baacb59a2557caef9f2 |
| `judge.py` | b4a08e81f6834d0685d79cd63b0f7ec3fa41ed2b9b54766bd7add4b3b4ec7bf1 |
| `../C04/retreat.py` (reused `spray_bin`) | f93dbf85e394d6ee0055dbf9dfaa05ec083065d452c2564018ff969d0afedaac |
