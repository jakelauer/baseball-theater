# R01 build adversary: the next-meeting retreat

**Verdict: FIX-BEFORE-JUDGING.** The primary result is not an artefact. I could not fake "him minus others" with the batters around him, batter quality, lineup slot, handedness, launch angle, timing, starters, or a worst case for survivorship. The whole-rematch dose gap (T1a) stays at or below -4.8 points under every attack, in both seasons.

Two code fixes are needed before 2026 is opened, and four prose corrections. Each is exact, below.

- **Fix 1.** The first-pitch verdict (T1b) at the frozen 300 bootstrap draws is partly decided by the random seed. Development 2024's "FAIL by 0.07" is a seed artefact.
- **Fix 2.** The judge checks C04's file but not the two lab files C04 imports.

Data: Statcast 2023 and 2024 regular seasons only, through R01's own unchanged functions (`rematch.py`, C04's `retreat.py`, sha256 `f93dbf85…daac`, which matches the freeze). Nothing from 2025 or 2026 was opened: no values, no metadata. Every run used one core (`taskset -c 0`), with a peak of 1.04 GB.

## 1. Can "him minus others" be faked by the batters around him?

"Others" means this pitcher's plate appearances two before to two after the rematch. Those are the batter's lineup neighbours, the same men around him at every meeting. I compared the two dose arms (air outs at 100+ mph against under 80 mph) at the rematch.

**Balance (2023 / 2024):**

| At the rematch | 100+ arm | Under-80 arm |
|---|---|---|
| Batter's season hard-hit rate (95+ mph on balls in play, this game left out) | .425 / .416 | .382 / .373 |
| Lineup slot | 4.17 / 4.32 | 4.66 / 4.62 |
| Batter has the platoon edge | .571 / .588 | .555 / .582 |
| Neighbours on the batter's side | .513 / .505 | .504 / .502 |
| Neighbours' hard-hit rate | .400 / .392 | .394 / .391 |
| Times facing this pitcher | 2.39 / 2.36 | 2.37 / 2.36 |
| Starter | .935 / .954 | .929 / .950 |

The 100+ hitters are better hitters and bat a little higher. Their neighbours are the same quality and the same handedness mix. The norm already conditions on batter side.

**Reweighting the under-80 arm to the 100+ arm's mix** (cells always include the trigger pitch group; points; whole rematch | first pitch):

| Cells | 2023 | 2024 |
|---|---|---|
| Group only (the frozen T1a / T1b) | -8.00 \| -5.77 | -6.75 \| -3.91 |
| Group × batter-quality fifth | -7.53 \| -5.33 | -7.07 \| -3.99 |
| Group × quality × platoon | -7.40 \| -5.17 | -7.06 \| -4.01 |
| Group × lineup-slot band | -7.85 \| -5.61 | -6.47 \| -3.42 |
| Group × quality × slot band × platoon | -7.64 \| -5.28 | -6.89 \| -4.25 |
| Group × neighbours' quality fifth | -8.24 \| -5.88 | -6.70 \| -4.05 |
| Group × 5-degree launch-angle bin | -8.15 \| -6.83 | -6.25 \| -3.34 |
| Within batter × group (fixed effects) | -7.88 \| -3.46 | -5.98 \| -2.65 |
| Within pitcher × group (fixed effects) | -8.59 \| -7.73 | -7.53 \| -4.05 |
| "Others" = the four nearest same-side batters within ±6 | -7.42 \| -5.14 | -6.74 \| -3.97 |

- None of these moves T1a by more than 0.8 points.
- The within-batter version is the hardest test. It uses only batters who appear in both arms, about 2,300 rows. It keeps T1a at -7.9 / -6.0. T1b shrinks to -3.5 / -2.7, with intervals that cover zero, but its standard error is about 2.7.
- The quality story runs the wrong way for a confound. In 2023 the gap is larger for the weaker hitters (-9.97) than for the stronger ones (-4.80). In 2024 it is about equal (-6.99 against -7.41).
- **Exit speed matters at a fixed angle.** Within 10–20, 20–30 and 30–45 degrees, the gap is -6.9, -8.3, -8.5 (2023) and -6.2, -7.1, -6.6 (2024). It is not "liners against pop-ups".

**Static scouting can't do it either.** Scouting means pitchers always avoid a good hitter's favourite pitch. That would show in the previous plate appearance against the same pitcher, with the same neighbours, and it doesn't (placebo N1). The paired post-minus-pre dose gap is -5.26 / -7.19 with intervals below zero, so it holds within the same trigger.

## 2. The new-pitcher placebo: how much follows the batter, not the pitcher

This read is new; it is not in the frozen plan. I took the batter's next plate appearance in the same game when it came against a **different** pitcher (36% of triggers). I computed the same "him minus others" for that pitcher, around that plate appearance. If the retreat is the pitcher's own reaction, this should be near zero. If something about the batter drives it, it should be about as large.

| Next plate appearance against a new pitcher | 2023 | 2024 |
|---|---|---|
| Dose gap, whole | -1.86 [-3.85, +0.07] | -2.21 [-4.02, +0.32] |
| Dose gap, first pitch | -2.78 [-6.22, +0.75] | -1.80 [-5.34, +2.30] |
| Home run (loud) minus walk | **-7.42 [-8.89, -6.07]** | **-6.17 [-7.68, -4.78]** |
| Loud out minus walk | -1.10 [-2.83, +0.53] | -1.36 [-3.28, +0.45] |
| Single minus walk | -1.39 [-2.25, -0.52] | -1.45 [-2.35, -0.43] |

- **The dose test is mostly the pitcher's own.** Pooled over both seasons, about -2.0 points (z = -2.7) of the whole-rematch gap also shows against a new pitcher. That is roughly 30% of the effect. The batter-side part has a ceiling of about 2 points. It could also be staff knowledge: the catcher stays in the game.
  - T1a minus this part is still -6.1 / -4.5.
  - The loud out barely carries to a new pitcher (-1.1 / -1.4), against about -7.7 at the rematch. So contact the new pitcher didn't see mostly doesn't move him.
- **The home-run retreat mostly follows the batter.** Against a new pitcher it is -7.4 / -6.2, about 60% of the same-pitcher figure (-12.2 / -11.2). So test 2's home-run arm is not evidence about the pitcher who gave up the home run. A home run is public, and the whole staff knows about it. This fits DEV-RESULT's reading that the batter-targeted part follows contact quality, and it sharpens it.

## 3. The walk as the zero

The walk is the zero for test 2. Its own previous plate appearance against the same pitcher sits at the same level: +1.64 against +1.54 at the rematch in 2023, and +2.07 against +1.14 in 2024. So its positive level is structural. The pitch a plate appearance ends on reflects the plan against that batter. It is not a reaction. That is the right kind of zero.

**Test 2 against other zeros (whole rematch, group-standardised; 2023 / 2024; pass mark in brackets):**

| Zero | Single (≤ -4) | Loud out (≤ -5) | Home run (≤ -8) |
|---|---|---|---|
| Walk (frozen) | -5.74 / -5.34 | -8.12 / -7.35 | -12.22 / -11.15 |
| Zero itself (raw) | -4.43 / -4.44 | -6.77 / -6.33 | -10.96 / -10.34 |
| Called strikeout | -5.82 / -5.28 | -7.92 / -7.02 | -12.18 / -11.00 |
| Swinging strikeout | -6.36 / -6.07 | -8.50 / -7.71 | -12.70 / -11.77 |
| Weak out | -6.59 / -6.66 | -8.73 / -8.32 | -12.94 / -12.35 |
| Hit by pitch | -1.75 / -2.22 (fails) | -3.95 / -4.23 (fails) | -8.22 / -8.23 |

- Test 2 passes against every non-contact zero, and against no zero at all.
- It fails only against the hit by pitch. That is a reaction event in its own right: N2 shows the pitcher retreats after hitting a man.
- So the walk does not manufacture test 2.

## 4. Survivorship: only pitchers who last have rematches

About 94% of rematches are against starters, so the claim is in practice about starters. Relievers' dose gap is noise: -5.2 in 2023 and +4.9 in 2024, on 80–114 cases.

**Rematch rate by arm**, within starter × trigger times-through-the-order cells:

- In the big cells the arms differ by at most 2 points: for example, 0.968 against 0.946 and 0.555 against 0.534 in 2024.
- Small cells differ more: 0.056 against 0.122 for relievers on their second time through in 2024.
- DEV-RESULT's "no survivorship gap" comes from pooled rates, which hide these differences.

**Worst case.** I trimmed the arm with the extra survivors, in each cell, by the rate gap, always from the tail that helps R01 most. This is Lee-style trimming:

| | 2023 | 2024 |
|---|---|---|
| T1a | -6.65 [-8.66, -4.86] | **-4.84 [-6.89, -2.60]**: still passes the -4 mark |
| T1b | -3.75 [-7.05, +0.08] | -0.81 [-4.47, +2.84] |

So survivorship cannot produce T1a. T1b is not robust to the worst case. That bound assumes selection perfectly on the outcome, which is extreme.

The gap is also stable inside these strata: the rematch on the second or third-plus time through; a trigger pitch count under or over 40; the pitcher staying for two or more plate appearances after the rematch, or leaving within two. The whole-rematch gap ranges from -4.9 to -8.8 in every stratum with more than 250 per arm.

## 5. The 2026 judge path

**Columns.** `lib/fetch_statsapi_season.py` writes every column C04's `_statsapi` reads, under the same names. `pitch_n` counts pitches only (`isPitch`), so "first pitch" means the same thing as in Savant. `batter` is present, and the judge fails loudly if it is missing.

One semantic difference: the fetcher takes `pitcher`, `batter` and `stand` from each play's `matchup`. So every pitch of a plate appearance is credited to the final pitcher. Savant, and C04's emulator, credit each pitch to the man who threw it.

- On 2024 Savant, 58 of 182,869 plate appearances span two pitchers, and 14 span two batters.
- `emulate_matchup.py` rewrites the builder's emulated 2024 extract with matchup semantics. `judge.py 2024 --statsapi-dir` on it gives the same verdicts:
  - T1a -6.71 [-8.81, -4.74];
  - T1b -3.89 [-7.51, +0.26];
  - test 2 PASS, placebos clean.
- The builder's emulation gave T1b's upper end as +0.07. Mine gives +0.26. That shift, from a few dozen changed rows, led to section 6.

**Automatic balls and strikes.** Savant has them as numbered rows with no pitch type (2,249 and 138 in 2024). They are dropped by the group filter. In the Stats API, if they are not `isPitch`, the next pitch's count lags by one. That touches about 0.3% of pitches, and only the norm's count. Negligible.

**Launch-speed fill.** Savant may impute speeds that the Stats API leaves empty. The judge already prints the fill rate. That is a power issue, not a bias.

**Minor.** DEV-RESULT's sample table quotes the emulated Stats API trigger count for 2024 (182,210). The Savant path has 182,106. The 104 extra are plate appearances that never finished, such as inning-ending caught stealings. The emulator marks their last pitch as `last`. No arm uses them.

## 6. The verdict on the first pitch rides on the bootstrap seed (Fix 1)

T1b's rule is "upper end below zero" from a 300-draw percentile interval. With 300 draws, the 97.5th percentile rests on about 7 tail draws. I re-ran T1b with seeds 1–40 at B = 300:

| | Frozen seed 7 | Seeds 1–40 | Share passing | B = 4000, seed 7 |
|---|---|---|---|---|
| 2023 upper end | -2.11 | -2.71 to -1.65 (SD 0.25) | 1.00 | -2.25 |
| 2024 upper end | **+0.07 (FAIL)** | -0.82 to +0.17 (SD 0.21) | **0.93** | **-0.22 (PASS)** |

So the development "2024 fails test 1 on T1b alone" is the seed. 93% of seeds pass it, and an accurate interval passes it. On 2026, any T1b whose upper end lands within about ±0.4 of zero would be decided partly by Monte Carlo noise.

Full frozen tests at B = 4000 (`b4000.py`, from cache):

- 2023: test 1 PASS, test 2 PASS, placebos clean.
- 2024: test 1 PASS (T1a -6.75 [-8.88, -4.63]; T1b -3.91 [-7.45, -0.22]), test 2 PASS, placebos clean.
- Cost: about 35 s more and under 0.4 GB.

**Fix 1 (code).** In `pocs/R01/rematch.py`, change

```python
B_DRAWS, SEED = 300, 7                   # game bootstrap
```

to

```python
B_DRAWS, SEED = 4000, 7                  # game bootstrap (4000: the 97.5th percentile's Monte Carlo SD is ~0.06 point, not ~0.23)
```

- Then re-run `dev.py` for both seasons, `power.py`, and the judge dry runs, and update the quoted numbers.
- Power hardly moves: `power.py` builds intervals from the standard error, not from percentiles.
- **Honesty note for the lead.** I found this because it flips development 2024 to a pass. The change is neutral in direction: more draws only bring the interval closer to the one the plan describes. If you would rather not change a frozen constant after seeing that, keep 300 and add to PREREG: "a T1b upper end within ±0.5 of zero is seed-sensitive; report the verdict as borderline." Don't keep the current prose, which treats +0.07 as a real miss.

## 7. Placebos that can't fail

**N2p cannot fail in practice.** This is the paired hit by pitch minus walk, with a standard error of 2.9–3.1. A shift it would catch 80% of the time is 8.0–8.6 points, larger than the whole dose effect.

It replaced the unpaired N2 after N2 came out negative in development (variant 9). So "placebos clean" in practice rests on N1 alone. N2p is not evidence. It is harmless, though: "placebos clean" changes only the wording, never test 1 or test 2.

**N1 can fail.** These are the previous-plate-appearance contrasts. The scouting shift each would catch 80% of the time is 1.4–1.6 points for the single, 2.1–2.3 for the loud out and home run, and 2.9 for the dose gap. So "no scouting" is shown to within about 3 points of a 7-point effect. Combined with the paired post-minus-pre results and the reweighting in section 1, that is adequate.

## Checklist (VERIFY.md section B)

| Check | Finding |
|---|---|
| Leakage | None. The norm uses strictly earlier days (`_decayed_prior` and `prior_cum` exclude the same day, doubleheaders included). The trigger is the last pitch of a finished plate appearance. "Others" and the rematch both come after it. The only whole-data value is `usage_norm`'s fallback league share, used only on the first day of the data. |
| Off-by-one in "earlier" / "next" | None. The rematch uses `at_bat > ab0` and the previous plate appearance uses `at_bat < ab0`, both strict. "Others" are offsets ±1 and ±2 of the rematch's index `k` within the pitcher's game, and the trigger sits at about k-9, outside them. `pc0` excludes the plate appearance itself. |
| Joins | No duplicates: 0 duplicate trigger ids in the rematch frames in either season. The batter join is one per (game, at_bat). My generic re-implementation reproduces `d` exactly (`np.allclose`, True). One quirk outside R01's path: a batter on both teams in a resumed game duplicates 5 rows of *my* lineup-slot join. I removed them. |
| Outcome-dependent filters | Needing a rematch is survivorship. I bounded it in section 4: T1a survives the worst case, T1b doesn't. The air-out arms need an exit speed; fill is 0.997–0.998 and equal across arms. |
| Wrong signs | Correct. Residual = [in group] minus norm. d = him minus others. Gap = 100+ minus under 80, so negative means retreat. N1 fails only when significantly negative, which is the scouting direction. |
| A placebo that can't fail | N2p, section 7. N1 can fail. |
| Judge reading different columns on 2026 | Same column names. The matchup crediting of pitchers changes nothing (section 5). Not checked against the 2026 file, because the lock forbids opening it. |
| A pass mark noise could pass | No. T1a ≤ -4 with a standard error of about 1.0 has essentially zero false-pass rate under the null. T1b alone passes noise 2.5% of the time. But T1b's verdict near zero is seed-dependent (Fix 1). |
| NOTES: night confound | Handled. "Others" are the same pitcher, night and stretch of game. |
| NOTES: pitch count or depth as a selection variable | Pitch count at the rematch is balanced (59.7 against 60.5, and 58.6 against 60.3). Strata and the worst-case bound are in section 4. |
| NOTES: pitcher adaptivity (more of what got whiffs) | Both dose arms end in contact. The 100+ arm is -8.4 / -7.8 against the walk on its own, while the under-80 arm sits near the walk. So the gap is not made by a "return after whiffs" in the under-80 arm. |
| NOTES: platoon as hidden selection | Platoon share is balanced, the norm keys on side, and reweighting on platoon changes nothing. Relievers, who are chosen for the platoon edge, are 5–6% of rematches. |
| NOTES: split-half reliability | Reported by the builder (-0.07 / -0.09), with no per-pitcher claim. Correct. |
| NOTES: zone change, mid-plate plane, bat tracking, spray | Not used by tests 1–2. Spray is only in the descriptive home-run read. |
| Shared code | C04's hash matches (`f93dbf85…daac`). **But C04 imports `poc/analytics/lib/pitches.py` (pitch groups, result classes) and `harness.py` (`prior_cum`), and the judge does not hash those** (Fix 2). |

## The fixes, exactly

**Fix 1 (code, verdict precision):** `B_DRAWS = 4000` in `rematch.py` (section 6). Re-run development, power and the dry runs, and requote the numbers.

**Fix 2 (code, VOID guard):** in `pocs/R01/judge.py`, after the C04 check, add:

```python
LAB_SHA256 = {"poc/analytics/lib/pitches.py": "acfaccb84ead2aa352eed1ebff56adc4893fbfb394782ed84b46c77663eabd0c",
              "poc/analytics/lib/harness.py": "3ad620c4eae2c8b91b04e28dde825edeba08a3251488bba9b8731a9d9a8d1a6a"}
root = os.path.abspath(os.path.join(R.C04_DIR, "..", "..", "..", ".."))
for p, h in LAB_SHA256.items():
    if R.file_sha256(os.path.join(root, p)) != h:
        sys.exit(f"VOID: {p} changed since R01 was frozen; C04 (and so R01) reads pitch groups / earlier-day sums from it")
```

Then add one line to PREREG's VOID list naming these two files.

**Prose corrections (PREREG.md and DEV-RESULT.md):**

1. Replace "2024 fails test 1 on T1b alone: -3.91 [-7.39, +0.07]" with the B = 4000 figures: -3.91 [-7.45, -0.22], test 1 passes. Or, if Fix 1 is declined, call it "borderline, seed-sensitive".
2. In the placebo section, add: "N2p's minimum detectable shift is about 8 points, so it cannot fail in practice. 'Placebos clean' rests on N1, which detects a scouting shift of 1.4–2.9 points."
3. Replace "No survivorship gap" with: "Rematch rates differ by up to 2 points between dose arms within starter × times-through cells. Under worst-case trimming T1a stays at -6.65 / -4.84 (passes), and T1b falls to -3.75 / -0.81."
4. Add the new-pitcher read as a reported line, not gating (section 2, `attack.py` part E):
   - about 2 of the dose gap's 7 points, and about 60% of the home-run arm's retreat, also appear when the batter next faces a **different** pitcher;
   - so describe the home-run arm as "the staff shows him less", not as the reaction of the pitcher who allowed it;
   - the dose callout's wording ("his pitcher shows him less … the next time they meet") stays accurate, because the dose effect is about 70% specific to the pitcher, or to the battery.

None of these changes the metric, the arms, the marks or the outcome rules.

## How many cuts, and the files

**Cuts:** about 115 per development season (about 230 in all), plus one judge dry run on the matchup emulation. All are diagnostics of a frozen test. None touches 2025 or 2026.

**Scripts** (run from the worktree root, one core):

- `poc/analytics-team/verify/R01/build_cache.py 2023|2024`: R01's own functions plus attack covariates. Writes the cache to `scratch/`.
- `poc/analytics-team/verify/R01/attack.py 2023|2024`, sections A–H:
  - balance;
  - reweighting and fixed effects;
  - same-side others;
  - the new-pitcher placebo;
  - survivorship strata and rates;
  - test 2 against other zeros;
  - placebo detectable shifts.
- `poc/analytics-team/verify/R01/attack2.py 2023|2024`: the worst-case survivorship trim, the dose within launch-angle bands, the seed noise on T1b, and the lab hashes.
- `poc/analytics-team/verify/R01/attack3.py 2023|2024`: the neighbours' quality.
- `poc/analytics-team/verify/R01/b4000.py 2023|2024`: the frozen tests at B = 300 and B = 4000.
- `poc/analytics-team/verify/R01/emulate_matchup.py`: the builder's 2024 Stats API emulation with matchup crediting of pitchers. The judge is then run on it.

**Outputs:** `poc/analytics-team/verify/R01/scratch/*.txt`. The caches and the emulated extract in `scratch/` are about 41 MB and can be deleted.
