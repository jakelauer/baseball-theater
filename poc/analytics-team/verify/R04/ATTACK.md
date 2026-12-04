# R04 build adversary

**Verdict: CLEAN.** I could not make the development result into an artefact. The weak spot the builder flagged, S1 (next minus previous trip, −1.85), comes from noise in a one-trip baseline. It is not a standing difference between the arms. The swing drop is not the pitch diet either: the home-run arm is thrown a slightly *more* swing-worthy diet and still swings less. There are three optional improvements, none of which changes the pass rule. They are listed at the end, so the lead can decide whether to re-freeze before judging.

**Scope.** Development seasons only: Statcast 2023 and 2024, regular season. No 2025 value was read: for 2025 I read the parquet schema (column names) and nothing else. No 2026 file was opened. The parser checks use only the three 2024 sample feeds in `round2/scratch/data/feeds/`. Everything ran on one core, with a 0.72 GB peak.

**Scripts** (in `poc/analytics-team/verify/R04/`, run from the worktree root):

- `attack.py`: the frozen primary is rebuilt through `r04.build_season`, unchanged, and every read below adds columns to the same matched events. Output is in `scratch/attack.txt` and `scratch/attack.json`.
- `attack2.py`: first-trip events and the placebo's power.

Intervals are 95% bootstraps over games, resampled within season, with 2,000 draws (`r04.game_bootstrap`), unless marked. Numbers are swing-rate points, home run minus out.

**Variant count.** These are about 45 describe-only reads by the adversary. None of them changes the frozen test.

## 1. Frozen files and reproduction

- The SHA-256 of `r04.py`, `raw_feed.py`, `judge.py` and `../C04/retreat.py` all match PREREG.md.
- `develop.py`'s numbers reproduce exactly: primary −4.02 (−6.04, −2.06); placebo −0.34 (−2.45, +1.69).
- `test_raw_feed.py` reproduces: ALL CHECKS AGREE.

## 2. Is it a change, or a level difference? (the S1 weak spot)

S1 compares the next trip with the *single* previous trip. That one trip is a noisy baseline, and on the events with both trips it happened to read −1.29. When the baseline uses every earlier trip that night, or the hitter's previous game, the standing gap is zero and the within-event drop is about −3 to −4.

| Read | Pooled | 2023 | 2024 |
|---|---|---|---|
| S1 as frozen: next minus previous trip (events with both) | −1.85 (−5.20, +1.45) | −1.81 | −1.91 |
| All earlier trips tonight, pooled pitches (events with earlier trips and a next trip) | **−0.01** (−1.90, +1.95) | −0.25 | +0.24 |
| Next trip on those same events | −3.09 (−5.60, −0.57) | −3.48 | −2.72 |
| **Next minus all earlier trips, same event** | **−3.09 (−6.19, −0.02)** | −3.24 | −2.96 |
| The hitter's previous game, whole game (placebo) | **+0.11** (−0.78, +0.98) | +0.68 | −0.43 |
| **Next trip minus previous game, same event** | **−3.83 (−6.01, −1.51)** | −4.07 | −3.60 |
| The event plate appearance, pitches before the event pitch (same-PA placebo) | −0.89 (−2.78, +0.92) | +0.13 | −1.86 |
| The hitter's next game, whole game | −0.59 (−1.47, +0.38) | −0.18 | −0.97 |
| Within-cell regression with batter fixed effects: next / previous | −3.97 / −0.99 | | |

What these say:

- **The arms do not differ beforehand,** on any baseline that pools more than one trip. The previous-game placebo is tight (SE 0.47) and flat. So the drop is not "home-run hitters are patient hitters".
- **The drop fades by the next game** (−0.59, interval covering zero). That fits a change tonight, not a trait.
- **Where the headline comes from.** Events in the hitter's first trip give −6.09 (−9.71, −2.35). Events in later trips give −3.09 (−5.48, −0.63). The gap between them is about 3.0 points with an SE of about 2.2, so it is not significant. First-trip events have no in-game placebo, but their previous-game placebo is flat at −0.19 (−2.17, +1.83). Measured against that, their next trip is −5.68 (−9.75, −1.62). So first-trip events are not a hidden level difference. Expect the effect to be partly concentrated there.

## 3. Is it the pitch diet? (pitchers retreat after hard contact, C04 and R01)

If pitchers fed the home-run hitter pitches people rarely swing at, the *expected* swing rate of his next trip would fall. It does not. It rises a little. His *raw* swing rate falls.

| Next trip, before two strikes | Pooled | 2023 | 2024 |
|---|---|---|---|
| Raw swing rate, no baseline | **−3.43 (−5.47, −1.47)** | −2.96 | −3.87 |
| Expected swing rate of the pitches thrown (frozen class × count × zone baseline) | +0.61 (−0.22, +1.46) | +0.94 | +0.30 |
| Expected swing rate, rich baseline (class × count × 0.25-ft location grid × same-hand × velocity tercile) | +0.37 (−0.58, +1.37) | +0.98 | −0.21 |
| Residual against the rich baseline | **−3.78 (−5.73, −1.93)** | −3.90 | −3.65 |
| Its previous-trip placebo | −0.17 (−2.16, +1.74) | −0.54 | +0.19 |
| In-zone share | +1.34 (−0.69, +3.33) | | |
| Fastball share | +2.12 (−0.17, +4.39) | | |
| Distance from the zone centre | −0.02 ft (−0.05, 0.00) | | |
| Release speed | −0.06 mph (−0.38, +0.25) | | |
| Same-hand share (platoon) | −0.31 (−3.77, +2.86) | | |
| Next trip against the same pitcher as the event | −3.80 (−6.79, −0.79) | −2.53 | −5.04 |
| Next trip against a new pitcher | −4.08 (−6.80, −1.13) | −4.95 | −3.28 |

What these say:

- The home-run arm sees slightly more strikes, more fastballs and pitches nearer the middle. That diet invites more swings, and he swings less. The frozen residual (−4.02) is the raw drop (−3.43) minus that small diet gain (+0.6). R01's retreat is a shift in the *mix of classes*. The class-adjusted baseline absorbs it, and the overall mix actually tilts toward fastballs.
- The drop is the same against the event's pitcher and against a new one, so it is not one pitcher's reaction.
- Platoon does not explain it either. The same-hand share does not differ, and the rich baseline includes the platoon side.

## 4. Selection into a next trip, game state, exit speed, park

| Read | Next trip | Previous trip |
|---|---|---|
| Events in innings 1–4 (has-next gap −0.00 (−0.52, +0.57), so no selection) | **−4.08 (−6.69, −1.47)** | +2.31 (−1.19, +5.72) |
| Events in innings 1–6 (has-next gap +0.97) | −4.75 (−6.89, −2.64) | −0.75 |
| Events in innings 7 and later (has-next gap +10.4; n = 473 with a next trip) | +2.18 (−4.00, +8.25) | +0.40 |
| Within-cell regression, cell fixed effects only | −3.82 (−5.63, −2.16), 200 draws | −0.43 |
| Plus exit speed | −3.68 (−5.66, −1.98) | −0.42 |
| Plus park fixed effects | −3.97 (−5.96, −2.06) | −0.19 |
| Plus park, batting at home and exit speed | −3.93 (−6.16, −2.07) | −0.18 |

What these say:

- **Selection.** All of the extra next trips the home-run arm gets come from late innings, and that late slice is small and noisy. Where both arms always bat again (innings 1–4), the effect is unchanged.
- **The 1.2 mph exit-speed imbalance does not matter.** Among outs, within cells, the next-trip residual moves −0.07 points per mph. So 1.2 mph is worth about −0.1 point, and adding exit speed to the regression changes the estimate by 0.1.
- **Park.** The lottery is mostly decided by fence distance, so the arms differ by park. Park fixed effects leave the estimate at −3.97.
- **Base state at the next trip.** Runners on, the runner-on-first steal-take situation and outs all differ by no more than 0.05, or 0.5 points.

## 5. The section-B checklist

- **Leakage.** None. The outcome comes from pitches after the event plate appearance. The baseline is the league rate for the season, the same for both arms, and it uses no information about the arm.
- **Off-by-one in "earlier" or "next".** Checked on both seasons. The next and previous plate appearances always belong to the same batter, the next always lies after the event and the previous before it. Savant `balls`/`strikes` are pre-pitch counts: every first pitch is 0-0. The raw parser rebuilds the pre-pitch count, which the test confirmed on 594 pitches.
- **Joins.** There are no duplicate pitch rows and no plate appearance with two event rows. The number of events going into `attach_trip` equals the number coming out.
- **Outcome-dependent filters.** The event list drops balls off the wall that fell for hits, errors and doubled-off double plays. That is a three-way lottery reduced to two ways, and it is small. Matching uses only how the ball was hit, never the hitter's later swings. The gate looks only at fill rates and the event count, never at swings.
- **Signs.** For a right-handed batter, `spray_bin` counts pull as an angle below −15 (left field, where `hc_x` is small), which is correct. The spray cells give a pull-share gap of 0.0, against +63 to +65 without spray. The residual is swing minus league rate, and the estimate is home run minus out, so negative means fewer swings.
- **Placebo that can't fail.** The previous-trip placebo can fail: 4.5% of the within-cell permutations land at −2.0 or below. But it is a weak guard. With the judge's SE of about 1.04, the rule "the interval covers zero" catches a true standing gap of −1.3 only 24% of the time, and a gap of −2.0 49%. In practice, the protection against a level effect comes from the development evidence in section 2, not from rule 4. This is a weakness, not an error.
- **Can noise pass the pass mark?** No. The permutation null shuffles home runs within cells, 400 times. Its SD is 1.04, against a bootstrap SE of 1.02, so the intervals are calibrated. Only 2.2% of shuffles reach −2.0 or below, and the observed −4.02 is beyond all 400. This matches power.py's null pass rate of 0.02.
- **The judge reading different columns.** The 2025 Savant schema has every column in `SAV_COLS`. Seasons are sorted, so 2025 runs first and is G4's reference. The fetcher's output folder (`lib/fetch_raw_feeds.py`, `OUT`) is exactly `r04.RAW`.
- **Pooled logic.** Each season's overlap weights sum to the same total in both arms, so pooling the weighted means across seasons does not mix in season levels. The pooled −4.02 lies between the season estimates, −3.86 and −4.17. The fallback correctly drops "each season negative" and keeps the other three parts.
- **NOTES traps.**
  - Unified files have no zone: R04 reads `$PITCH`.
  - The 2026 zone change: the residual is built within season, from the zone number only.
  - Front-of-plate locations: not used in the judge.
  - Pitcher adaptivity: the diet runs the other way (section 3).
  - The night: the teammates' placebos are +0.29 and +0.79, both pointing the other way.
  - Platoon selection: no difference in same-hand share.
  - Managers pulling pitchers: the drop is the same against the same pitcher and against a new one.
  - Negative controls that share the confounding: the previous trip, all earlier trips, the previous game and the event plate appearance's own earlier pitches all share the hitter, the park and the night, and all are flat.
  - Memory: under 0.75 GB.
  - Development code never opens 2026: `develop.py` and `emulate_raw_feed.py` only accept 2023 and 2024, and the judge refuses to run without DONE.

## 6. The raw-feed parser and the 2026 gate (2024 sample feeds only)

- **Agreement.** On games 745083 and 746870 (594 pitches), these agree exactly with Savant: keys, batter, pitcher, side, pitch type, count, swing class, event, exit speed, angle, both hit coordinates and `plate_x`. The known differences reproduce: home-run distance is exact; outs read +1.1 to +1.4 ft longer; zone agreement is 0.909 and 0.912.
- **Branches the three samples never exercise.** No feed has a pitch-clock automatic ball or strike, a challenge, an incomplete play, a plate appearance without a pitch, or a pitch missing its number, type or zone. Calls seen: B, \*B, C, S, W, T, F, L, X, D, E, H, all in `API_CLS`. Savant does have about 2,400 `automatic_ball` and `automatic_strike` rows a season. Their swing is unknown, so they drop out in both sources. Two risks follow:
  - If a 2026 pitch event lacks `pitchNumber` or `inning`, `frame_from_rows` casts to int16 and crashes. That fails loudly, not silently.
  - If 2026 challenge overturns carry call codes outside `API_CLS` on more than 1% of pitches, G3 drops 2026 and the judge falls back to 2025 alone. That is the safe direction, but power at −3 falls from 0.78 to 0.48.
- **MLB only.** `gameData.game.type == "R"` alone does not separate the majors from the minors: the Triple-A sample is also "R". The 2026 fetcher, though, asks the schedule for `sportId=1` and finished games only, so this does not arise.
- **DONE is written even when some games failed.** The fetcher prints FAILED and carries on. The judge does not compare the number of game files with the count on DONE's line. Random network losses don't bias the estimate, and G4 catches a large loss.
- **The dry run tests the plumbing, not the data.** The emulator writes Savant's values into feed-shaped JSON, so an exact match is expected by construction. How faithful the real 2026 feeds are rests on the two-game test.
- **The gate cannot leak.** G1 to G4 use fill rates and the event count only. G3 checks zone and swing fill but not pitch-class fill: unknown 2026 type codes would silently drop pitches from both arms alike.

## 7. Optional improvements (none changes the pass rule; each changes `judge.py`'s hash, so re-freeze if adopted)

1. **Replace or supplement S1** with "next minus all earlier trips tonight" and "the hitter's previous game" as describe-only reads. The frozen S1 will read as a weakness on the judge even if nothing is wrong, because a single previous trip is a noisy baseline. Development numbers for both are in section 2.
2. **In the gate printout,** show the number of game files against the count on DONE's line, and the pitch-class fill (describe, or a G3 threshold of 95%).
3. **Update DEV-RESULT.md's threat 1** with the section 2 numbers. Its "perhaps 1 point of standing difference" is not supported: the all-earlier-trips baseline gives −0.01, and the previous game +0.11.
