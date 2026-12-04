# R02 build adversary: the long sit

**Verdict: FIX-BEFORE-JUDGING.** Every fix is to the wording of `PREREG.md` and `DEV-RESULT.md`. `r02.py` and `judge.py` stay as they are, so the fingerprints stay valid.

I could not break the fact itself. After a long sit, the first pitch back, when it is a fastball, is slower. That held through every attack I tried. Here is what I tried:

- the 2026 column path;
- eleven ways the 2026 extract could differ from the rebuild;
- the confounds below.

Three parts of the pre-registration claim more than the test can show:

- **Mark 5.** It passes about one time in three even when the residue it is meant to rule out is real. So a PASS would publish "gone within ten pitches", and the development data contradict that.
- **Mark 4.** It cannot catch a confound of the size that would matter.
- **"Grows smoothly".** No mark tests that part of the claim.

Scope:

- Development seasons 2023 and 2024 only. No 2025 or 2026 file was opened.
- The 2026 extract was examined only through its writer's code (`poc/analytics/lib/fetch_statsapi_season.py`).
- One core, under 500 MB per run.
- Scripts: `verify/R02/attack/a1_sit_checks.py` to `a5_placebo_marks.py`. Outputs: `verify/R02/attack/scratch/*.out`.
- The perturbed extracts were deleted after use. `a2_perturb.py 2024` rebuilds them.

## 0. The frozen files and the dry runs

- **Fingerprints.** The sha256 prefixes of `r02.py`, `judge.py`, `emulate_statsapi.py` and `develop.py` match `PREREG.md`.
- **Dry runs.** `judge.py 2024` and `judge.py 2023` reproduce the recorded dry runs line for line (`diff` empty). 2024 is FAIL 4/5, missing mark 5; 2023 is PASS 5/5. Peak memory was 475 MB, in a few seconds.

## 1. Does the 2026 path count the sit correctly? Yes (`a1`)

- **An independent sit.** I ordered each game's half innings by their first `at_bat`, and took the half just before the pitcher's own half. No inning arithmetic is involved. It equals `r02`'s `sit_half` and `lookup_sit` on all 27,323 pitcher-innings in 2024 and all 27,371 in 2023.
- **Halves alternate.** No game has two halves by the same side in a row.
- **The counts match raw Savant.** Thrown pitches per half, counted straight from raw Savant (`release_speed` present), equal `half_sits` on every half: 43,198 in 2024 and 43,185 in 2023.
- **The pitches left out** are automatic balls and strikes (about 2,300 a season) plus about 240 tracking gaps. This matches the spec.
- **Joins.** Pitcher-innings are unique on the key. The fastball frame has exactly one row per thrown fastball. No pitcher appears in both halves of an inning.
- **No-pitch plate appearances** (an automatic intentional walk, a pickoff that ends an inning) have no Savant row. The 2026 extract writes them as `pitch_n = 0` rows. Their only role in R02 is in "faced the half's first batter" and in the RBI sum. Savant's numbering shows only 25–34 such gaps a season. Harmless.

## 2. Would the real 2026 extract read differently? Not enough to matter (`a2`)

I wrote eleven copies of the 2024 rebuild. Each changes it in one way the real Stats API extract might differ. I ran the frozen judge on each.

| Change to the 2024 rebuild | Pitch 1 | Future | Past | Pitches 11–20 | Marks |
|---|---|---|---|---|---|
| None (as recorded) | −0.570 | −0.001 | +0.133 | −0.136 | 4/5 |
| Automatic balls and strikes not carried as rows | −0.570 | −0.002 | +0.132 | −0.136 | 4/5 |
| `matchup.pitcher` is the plate appearance's first pitcher, not its last | −0.570 | +0.001 | +0.135 | −0.135 | 4/5 |
| Speed-dependent cutter/slider boundary (26,000 pitches relabelled) | −0.590 | −0.010 | +0.140 | −0.127 | 4/5 |
| 5% of four-seam/sinker labels swapped | −0.576 | −0.001 | +0.148 | −0.127 | 4/5 |
| 3% of fastballs coded FA (generic fastball, not counted) | −0.578 | +0.004 | +0.150 | −0.128 | 4/5 |
| Worst case: each pitcher-game's slowest fastballs coded FA (27,000) | **−0.349** | +0.022 | +0.061 | −0.118 | 4/5 |
| 5% of speeds missing at random | −0.608 | +0.002 | +0.146 | −0.118 | 4/5 |
| A tracking outage of 8% of pitches in 20% of games | −0.595 | +0.001 | +0.146 | −0.137 | 4/5 |
| Speed × 0.995 + 0.3 (measured at a different point) | −0.567 | −0.001 | +0.132 | −0.135 | 4/5 |
| RBI under-counts runs (7% of scoring plate appearances zeroed, some multi-run ones cut) | −0.557 | −0.006 | +0.130 | −0.143 | 4/5 |
| 1% of pitch rows duplicated (for example, a challenge logged twice) | −0.599 | +0.009 | +0.132 | −0.142 | 4/5 |

- **Pitch types.** The fastball definition is safe against label noise. Swaps between fastball types, a different cutter/slider line, and generic "FA" codes move pitch 1 by 0.02 mph at most.
- **What would hurt.** Only a classifier that pushes the slowest fastballs out of FF, SI and FC hurts. That cuts the slow first pitches, so it shrinks the effect, here to the band's edge (−0.35). It cannot create one.
- **What I could not check.** Whether the 2026 feed carries Savant's final pitch types or the live in-game ones would need a dev-season Stats API feed. None exists locally [memory: MLB corrects some pitch types after the game]. The table above bounds the damage.
- **A small error in the text.** `emulate_statsapi.py` and PREREG step 1 say that leaving out automatic balls and strikes "gives the same counts". The counts are the same. But the tracking-outage guard (90% speed fill) only works if untracked pitches are rows. Without them, 2024's three outage games are kept: one more long sit, and the interval moves from [−0.653, −0.485] to [−0.653, −0.461]. A pitch with no tracking is still an `isPitch` event in the feed, so the guard should work in 2026. Fix the sentence anyway (F4).
- **Columns.** The judge reads only columns the 2026 writer writes. The writer's `top`, `pitch_n = 0` rows and `None` speeds are handled by `load_extract`. The per-game split dry run in PREREG agrees.

## 3. Does something that comes with long sits lower speed anyway? No (`a3`, `a4`)

Each line is pitch 1, long minus short, with the frozen in-game baseline, in mph.

| Harder control | 2023 | 2024 |
|---|---|---|
| Frozen primary | −0.67 [−0.79, −0.57] | −0.57 [−0.65, −0.49] |
| + home or away in the cell | −0.69 [−0.80, −0.57] | −0.58 [−0.68, −0.49] |
| + starter or reliever in the cell | −0.67 [−0.78, −0.59] | −0.57 [−0.66, −0.48] |
| Exact inning × 5-pitch count bins × 4-pitch previous-inning bins (finer fatigue, no lead) | −0.57 [−0.65, −0.49] | −0.53 [−0.61, −0.46] |
| Pitcher-season fixed effect removed | −0.69 [−0.79, −0.59] | −0.59 [−0.67, −0.51] |
| + month (cold spring, September) in the cell | −0.70 [−0.81, −0.59] | −0.54 [−0.64, −0.44] |
| Earlier-innings-only baseline (no look-ahead) | −0.58 [−0.68, −0.47] | −0.58 [−0.68, −0.47] |
| First pitch is a four-seam only | −0.69 [−0.84, −0.54] | −0.64 [−0.75, −0.52] |
| First pitch is a sinker only | −0.53 [−0.69, −0.33] | −0.51 [−0.70, −0.31] |
| Roofed parks / open-air parks | −0.60 / −0.71 | −0.62 / −0.59 |
| Spring / summer / September | −0.71 / −0.66 / −0.79 | −0.51 / −0.52 / −0.68 |

- **Cold or late games.**
  - Month and park do not move it.
  - Long sits are equally common in every part of the season (6.2–7.1% of pitcher-innings).
  - Inning is matched.
  - The baseline is the same pitcher in the same game, which removes the night's temperature.
- **The night, the team's offense and the opponent.** I shuffled the sit among the same team's pitcher-innings in the same game, and dropped any inning that drew its own sit. The shuffled sit reads +0.07 (2023) and +0.03 (2024), SD 0.04–0.05 over 40 shuffles. Nothing at the level of the game pushes in the claim's direction. Without dropping the self-draws the shuffle reads −0.04 to −0.07. That is only the true effect leaking through the innings that drew their own sit.
- **Fatigue already built up.** The arms differ by about one pitch in pitch count before the inning (38.6–38.8 against 39.9–40.2). Finer matching leaves the effect at −0.53 to −0.57.
- **Starters and relievers.** Starters are 80–81% of the long arm and 78–79% of the short arm. Putting starter or reliever in the cell changes nothing.
- **A new pitcher entering.** He cannot be in the sample: a row needs the pitcher to have pitched the previous inning and faced the half's first batter.
- **Who stays in.** A long sit does not change how many later innings he pitches (−0.03 and −0.05 innings, intervals cover zero), so the leave-one-inning-out baseline is not tilted that way.
- **The lead.** Long sits come with bigger leads: 26% of long-sit innings start with a lead of 5 or more, against 11% of short ones.
  - A big lead does not itself slow pitch 1. Among short sits it is −0.98 with a lead of 5 or more, against −0.96 with a lead of 0 to 2 (2024).
  - **But the effect is smaller in close games.** With the lead within ±2 it is −0.52 and −0.40. In tied games it is −0.46 and −0.28. In scoreless sits (S3) it is −0.52 and −0.42.
  - Uncapping the lead in the cell moves 2024 from −0.57 to −0.51.
  - So about 0.1–0.15 mph of the headline comes with sits in which runs scored, or with lopsided games.
  - The descriptive claim, "after a long half inning", still holds. Every subset is still inside or near the band. But the copy should not say that *sitting* alone causes the whole half mile per hour.

## 4. Placebos and pass marks: what can and cannot fail (`a5`)

- **Mark 1** (a two-sided band, interval below −0.15) can fail. Under no effect it fails for certain.
- **Re-estimating the weights.** The frozen bootstrap keeps the control weights from the full sample. Re-estimating them in each draw changes the intervals by 0.03 mph or less (mark 1 in 2023: [−0.79, −0.54] against [−0.79, −0.57]). It does not matter.
- **Mark 2** (a negative dose slope) is not independent of mark 1. It would pass even if the drop were a step at 28 pitches. **The claim's word "smoothly" is not tested by any mark** (F2).
- **Mark 3 (future-sit placebo)** can fail, but it is tilted up by about +0.04.
  - A long sit after inning *i* slows the next inning's pitches 6–10 (by −0.26 to −0.27) and 11–20.
  - Those pitches feed inning *i*'s in-game baseline. That lowers the baseline and pushes the placebo up.
  - With a baseline that also leaves out the neighbouring innings, the future placebo reads −0.04 [−0.14, +0.07] and −0.05 [−0.15, +0.05], against the frozen −0.02 and −0.00.
  - It still meets the mark in both seasons. But a negative night confound would need to be 0.04 mph larger before mark 3 caught it.
  - The primary with that baseline is −0.71 and −0.62, so the tilt does not flatter the claim.
- **Mark 4 (past-sit placebo) can barely fail.** It reads +0.13 to +0.15.
  - That is not the same baseline tilt: leaving out the neighbouring innings, it stays +0.18 and +0.12. So it is the earlier return decision, as the builder says.
  - Adding a confound in the claim's direction to the development reading, mark 4 still passes with these probabilities:

    | Added confound | 2023 | 2024 |
    |---|---|---|
    | −0.10 | 1.00 | 0.99 |
    | −0.20 | 0.89 | 0.71 |
    | −0.25 | 0.58 | 0.41 |

  - A confound of a third of the claim (−0.20) passes 71–89% of the time. So mark 4 is a selection read, not a night control. PREREG calls it one of the two controls that share the night (F3).
  - The night is actually covered by mark 3 and the within-game shuffle above.
- **Mark 5 can pass on noise.** It is an equivalence claim ("within ±0.10") tested on a point estimate with an SD of about 0.04.
  - With the development residue as the truth (−0.118, the 2023/2024 average), it passes **34%** of the time. At −0.15 it passes 12%.
  - Both development seasons put pitches 11–20 below zero: −0.10 [−0.18, −0.03] and −0.14 [−0.21, −0.06].
  - So a 2026 PASS would most likely be the noise falling the lucky way, not proof that the drop is "gone within ten pitches".
  - Yet the PASS branch of PREREG publishes exactly that callout (F1).
- **Power (minor).** The power table draws the five reads independently. In a joint game bootstrap, pitch 1 and pitches 11–20 correlate at 0.17–0.28, and the rest at 0.14 or less. This barely moves the "all five" figure. It needs no fix.

## 5. The checklist

| Check | Finding |
|---|---|
| Leakage | The baseline uses later innings of the game. That is declared, and acceptable for a description. The no-look-ahead baseline gives −0.58 and −0.58. |
| Off-by-one in "earlier" | None. `sit`, `sit_next` and `sit_past` were checked by game order. `k = 0` is his first thrown pitch of the inning. |
| Joins | One-to-one throughout (a1). |
| Filters that depend on the outcome | None found. "Faced the first batter" and "pitched the previous inning" come before pitch 1. The baseline's 5-pitch need does not differ by arm (later innings −0.03 to −0.05). |
| Signs | Correct. Long minus short. The lead is the fielding side's runs before the half, including the sit's runs. |
| A placebo that can't fail | Mark 4, for any confound under about 0.25 mph (F3). |
| Different columns on the judge season | No. All nine columns come from `rows_from_feed`. Untested: live against final pitch types (bounded in §2). |
| A pass mark noise alone could pass | Mark 5: 34% under the development truth (F1). |
| NOTES traps | The night: mark 3 and the shuffle. Pull selection: the report, plus mark 4's sign. Adaptivity and mid-plate height do not apply. 2026 source: §2. The norm rule: the in-game baseline. |

## Fixes before judging (text only; code and fingerprints unchanged)

- **F1. The decay clause.**
  - In PREREG, under "What each outcome would mean" (PASS) and under "Claim" (the callout), replace "gone within ten pitches" with "most of it gone within ten pitches". Do the same in DEV-RESULT's PASS callout.
  - Add to the PASS bullet: "Mark 5 passing does not show the drop is fully gone. In development, pitches 11–20 read −0.10 and −0.14 with intervals below zero, and with that residue mark 5 still passes about one time in three."
  - The mark itself stays, as the screen bound it.
- **F2. "Smoothly".** In the Claim, replace "The drop grows smoothly with the length of the sit" with "The drop grows with the length of the sit (a negative dose slope; the bin means are printed, not judged)."
- **F3. Mark 4's label.** In "Placebos and negative controls", replace "It also shares the night" with "It is mainly a selection read. Its development reading sits at +0.14 because of the earlier return decision. So it would catch only a confound of about −0.25 mph or more in the claim's direction. The night control is mark 3." Apply the same correction to the NOTES-trap line "The night: the future and past sits share it".
- **F4. Automatic balls and strikes.** In PREREG step 1 and the `emulate_statsapi.py` docstring, the claim that leaving them out gives the same counts needs one addition: "The tracking-outage guard counts untracked pitch rows. If the extract left them out, outage games would be kept. In 2024 that adds one long sit and leaves the primary at −0.570." The docstring change alters `emulate_statsapi.py`'s fingerprint. It is not a judge file, so updating the listed fingerprint is enough.
- **Optional, for the write-up and not the judge.** Say that the effect is about −0.4 to −0.5 mph in close games and scoreless sits, and −0.6 to −0.7 mph overall. Then the callout does not credit all of it to sitting alone.
