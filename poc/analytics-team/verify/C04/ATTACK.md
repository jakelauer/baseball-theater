# C04 build adversary: running from a pitch

**Verdict: FIX-BEFORE-JUDGING.** The retreat is not an artefact. The 2026 Stats API path reproduces the development definition. Truncation at a pitching change does not make the effect. There is no leakage, no off-by-one, no bad join and no wrong sign. But the 2026 no-spray primary has one weak joint: a handful of loud outs carry a large share of the control arm's weight. In 2024, dropping the 8 heaviest of 2,351 loud outs moves the estimate from -4.81 to -3.0, on the pass mark. That same weakness amplifies any small labelling difference between Savant and the Stats API. The fix is cheap and leaves the development centre where it is. Two smaller fixes concern the placebo rule and the judge's data checks. The exact text is at the end.

Data: Baseball Savant pitch-level Statcast, 2023 and 2024 regular seasons only. Nothing from 2025 or 2026 was opened, not even metadata. Every run used one core and peaked at about 1.1 GB. One disclosure: before reading COMMON.md rule 2, I sent a single request to the Stats API's 2024 schedule endpoint to see if it was reachable. I then stopped and downloaded nothing. Every 2026-path test below is an emulation from 2024 Savant.

Scripts (all in `poc/analytics-team/verify/C04/`, run from the worktree root):

- `probe_data.py <season>`: what 2024 Savant looks like where the emulation makes assumptions.
- `emulate2026.py <tag> [flags]`: rebuilds 2024 in the 2026 extract's layout, closer to the real fetcher than the builder's emulator, with optional label and precision perturbations. `runj.sh <tag>` runs the frozen `judge.py` on it.
- `diff_swap.py`: explains why a tiny relabel moved the estimate.
- `attack.py <season>`: weight concentration, trimmed cells, leave-heaviest-out traces, truncation, the window profile, P1 weighting and a pitcher-cluster bootstrap.
- `trim_noise.py`: frozen against trimmed cells under label noise.
- `spray_weights.py`: the same weight checks for the spray version (the 2025 judge).

Outputs are in `scratch/` (`attack_2023.txt`, `attack_2024.txt`, `judge_*.txt`, `trim_noise.txt`, `placebo_flag.txt`, `spray_weights.txt`, `probe_data_2024.txt`).

## 1. Does the 2026 judge path reproduce the development definition?

**Mostly yes.** I read the real fetcher (`poc/analytics/lib/fetch_statsapi_season.py`). It differs from the builder's emulator in four places. I emulated each one.

1. **Who threw the pitch.** The fetcher writes `matchup.pitcher` on every pitch of a play. That is the pitcher at the end of the plate appearance (PA). Savant credits each pitch to the pitcher who threw it. In 2024, only 58 of 182,869 PAs (0.03%) had a mid-PA pitching change.
2. **The count.** The fetcher counts balls and strikes from pitch events only. If pitch-clock automatic calls are not pitch events, the next pitch's count is stale. 2024 has 2,387 automatic calls, and 244 pitches' counts would change.
3. **Launch angle precision.** Savant's launch angle is always a whole number (100.0% of 124,207 in-play pitches). If the Stats API gives decimals, a trigger near a 3-degree cell edge, or near the 15 and 45 limits, lands in another cell.
4. **Outs and bases at PA start.** The builder's emulator writes each play's post-play outs and runners as the *next* PA's starting state. So the "99.999% reproduced" check in PREREG.md is true by construction. It proves the code is consistent, not that the real `outs_end` and `postOn*` fields give the same state. They differ only when a runner is put out or moves before the first pitch of a PA. Outs change within a PA in only 0.33% of 2024 PAs, an upper bound on that case. It is negligible for a 0-or-1-out filter.

I found no other mismatches. Savant 2024 has no duplicate pitch rows and no sign of imputed launch values: fill is 99.7%, and the most repeated speed-and-angle pair occurs 27 times. Event codes, side, venue and the home-run identification all follow the same rules in both branches.

**Table 1. Frozen judge on 2024 emulated in the 2026 layout (no spray, 1,000 draws)**

| Emulation | Test A | P1 | P2 | Result |
|---|---|---|---|---|
| Builder's layout, rebuilt by me | -4.81 [-6.78, -2.94] | -0.06 | +0.81 | PASS |
| + PA's final pitcher on every pitch | -4.82 [-6.80, -3.00] | -0.06 | +0.81 | PASS |
| + automatic calls dropped, stale counts | -4.82 [-6.80, -3.00] | -0.06 | +0.80 | PASS |
| + launch angle unrounded (±0.5°), speed ±0.05 | -4.82 [-6.80, -2.90] | -0.15 | +0.79 | PASS |
| + 25% of cutter throwers' cutters all labelled slider (systematic) | -4.04 [-6.23, -2.26] | +0.17 | +0.88 | PASS |
| All of the above, plus 2% untyped and 5% random swap (10% systematic) | -4.99 [-6.94, -3.07] | -0.22 | +0.36 | PASS |


**Pitch-type grouping.** Savant's `pitch_type` and the Stats API's `type.code` use the same codes and, as far as I know, come from the same MLB classification [memory; not checked, because checking needs a download]. Only a disagreement *across* groups matters. A sweeper called a slider changes nothing. The live boundary is cutter (fastball) against slider (breaking). Even an extreme systematic split, with a quarter of cutter throwers relabelled for the whole season while the norm's last season keeps Savant's label, only attenuates the estimate to -4.0, and it still passes.

**The surprise.** Random relabelling of just 2% of cutters and sliders (4,290 pitches, 0.6% of the season) moved test A from -4.82 to -5.43. `diff_swap.py` traced the whole shift to 23 triggers whose group flipped. Restoring only those 23 gives -4.85. That is section 2.

## 2. The weak joint: a few loud outs carry the control arm

Loud outs are reweighted to the home runs' cell mix. The frozen cells keep any cell whose pooled home-run rate is below 98%. So in a cell where 44 of 45 loud balls left the park, the one caught ball weighs as much as 44 home runs.

**Table 2. Weight concentration, no-spray primary**

| | 2023 | 2024 |
|---|---|---|
| Loud outs | 2,302 | 2,351 |
| Effective sample size of the out arm (Kish) | 359 | 331 |
| Share of out-arm weight on the 10 heaviest rows | 10% | 12% |
| Share on the 50 heaviest rows | 28% | 29% |
| Largest single cell weight | 29 | 44 |

**Leave-heaviest-out trace, 2024.** These are test A estimates as the k heaviest loud outs are dropped, k = 0 to 15:

-4.8 -4.9 -4.9 -4.9 -4.9 -4.3 -4.2 -4.4 **-3.0 -3.0 -2.8 -2.9** -4.7 -4.6 -4.2 -4.3

Dropping one row re-scales the weight of the other outs in its cell. So the estimate jumps up and back. The 2026 PASS/FAIL can turn on a few near-home-run catches. Any source difference on those rows (a label, a decimal on the launch angle, a missing exit speed) is magnified the same way. The 2023 trace is calmer (-4.2 to -5.3).

**Trimming the cells removes it, without moving the centre.** I kept only cells with a pooled 2023–2024 home-run rate between 10% and 90%. The cap is then 9 home runs per out, and the frozen cell file already carries `hr_rate`.

**Table 3. Frozen against trimmed cells (no spray, 300 draws)**

| | 2023 | 2024 |
|---|---|---|
| Frozen 2–98% | -4.29 [-5.93, -2.97], SD 0.75 | -4.81 [-6.72, -3.05], SD 0.93 |
| Trimmed 5–95% | -4.67 [-6.22, -3.25], SD 0.79 | -4.54 [-5.94, -3.02], SD 0.77 |
| **Trimmed 10–90%** | **-4.68 [-6.12, -2.99], SD 0.76** | **-4.70 [-6.23, -3.39], SD 0.72** |
| Trimmed 20–80% | -5.33 [-6.81, -3.93], SD 0.78 | -4.74 [-6.08, -3.43], SD 0.73 |
| 10–90%: out-arm effective sample | 517 of 1,741 | 715 of 1,865 |
| 10–90%: leave-k-heaviest-out range, k ≤ 40 | -4.6 to -5.4 | -4.4 to -5.0 |

Under label noise on the 2024 emulation, trimmed cells move less:

| | Frozen | Trimmed 10–90% |
|---|---|---|
| Clean emulation | -4.82 | -4.70 |
| 2% swap, 3 seeds | -5.43, -4.82, -4.70 | -4.96, -4.65, -4.61 |
| 5% untyped, 3 seeds | -5.61, -4.73, -5.04 | -5.53, -4.66, -4.99 |
| 25% systematic relabel | -4.04 | -4.32 |

**The spray version** (the 2025 judge) is even more concentrated: an effective sample of 188 and 245 loud outs. But no leave-k-heaviest-out run with k up to 30 moves it above -3.9, and trimming doesn't narrow it (SD 0.80 to 0.86 in 2023, 0.87 to 0.91 in 2024). So it can stay as frozen.

## 3. Reliever-change truncation of the 15-pitch window

The window does end at different points in the two arms. Against the reweighted loud outs, home-run windows are:

- 0.6 to 0.9 pitches longer;
- 18 to 23 points less likely to cross into the next inning, because a loud out brings the inning's end closer;
- 1 to 8 points more often a full 15 pitches.

None of that makes the retreat.

**Table 4. Window variants (no spray, 300 draws)**

| Variant | 2023 | 2024 |
|---|---|---|
| As frozen | -4.29 [-5.93, -2.97] | -4.81 [-6.72, -3.05] |
| Same half-inning only | -4.32 [-6.19, -2.72] | -4.62 [-6.74, -2.84] |
| First 5 pitches only | -5.41 [-7.66, -3.40] | -6.28 [-8.51, -4.13] |
| First 5, only if he threw at least 5 more | -5.30 [-7.48, -3.63] | -5.98 [-8.78, -3.61] |
| Per trigger, not per pitch | -4.46 [-6.23, -3.06] | -5.15 [-7.01, -3.17] |
| Starters only | -4.01 [-5.95, -2.12] | -4.79 [-6.66, -2.71] |
| Relievers only | -4.91 [-7.41, -2.43] | -4.61 [-7.90, -2.62] |
| 0 outs at PA start | -2.95 [-5.25, -1.22] | -5.06 [-8.34, -2.17] |
| 1 out at PA start | -5.97 [-8.24, -4.03] | -4.38 [-6.39, -2.07] |

By pitch position in the window, the gap is largest on the very next pitch: -9.4 (2023) and -10.0 (2024) points. It stays negative at almost every position after that. So the retreat sits at the front of the window, where truncation never reaches. Starters and relievers agree. The 0-out and 1-out splits swap order between seasons, which is noise. Dropping triggers with no later pitch (the pitcher was pulled) is a selection after the event, but it removes only about 3% of home-run triggers, and the first-5-pitches rows show the same answer.

## 4. Can the placebos fail?

Yes. They are live, so neither is "a placebo that can't fail". The real problem is the opposite one: P2 can fail by noise alone.

**P1, the pre-trend.** The frozen P1 is pitch-weighted, and it sits near zero (-0.28 and -0.06). Weighted per trigger, it is -1.37 and -1.11 per season, and -1.32 [-2.53, -0.08] pooled (dev.py's balance row). So the pre-trend lives in triggers with short pre-windows, early in an outing. The primary adjusts for it as a covariate, and the per-trigger primary is still -4.46 and -5.15, so this does not threaten the result. But PREREG.md does not say how P1 is weighted, and the verdict on P1 depends on that choice.

**P2, the other team's pitchers.** Its development value is +0.97 pooled, with a one-season SD of about 0.83. The frozen rule fails a placebo when |estimate| > 2.0 or its interval excludes zero.

**Table 5. Chance one season flags a placebo by noise alone**

| Placebo | Truth = development value | Truth = 0 |
|---|---|---|
| P1, no spray | 5% | 5% |
| P2, no spray | **21%** | 5% |
| P1, spray | 11% | 6% |
| P2, spray | 5% | 5% |

A one-in-four chance (P1 or P2) of labelling a clean 2026 PASS "confounded" is a lot. The direction that would actually fake a retreat is negative in both placebos:

- in P1, a pitcher already throwing g less before the home run;
- in P2, a shift away from g across the whole game.

A positive P2 (the other side throws *more* of g) cannot explain a negative retreat.

**Coverage.** Both placebos share real confounders, as NOTES.md asks: P1 shares the pitcher and the game, and P2 the park, night and score change. Neither shares the one big no-spray confound, that a home run is the better-struck ball (pulled 50 points more often). The 2025 spray judge is the guard for that, and spray matching made the retreat larger in development.

## 5. Other checks from VERIFY.md and NOTES.md

- **Leakage:** none.
  - The norm reads earlier days only (`prior_cum`, and `_decayed_prior` excludes the same day).
  - The first-day fill reads the whole frame, but only for last season's first day, never the judged season.
  - The pitch count and margin describe the trigger play. The window starts at the next pitch.
- **Off-by-one:** none. The pre-window ends before the trigger's PA (`pa_first`). The post-window starts at the next pitch. The other team's window starts after the trigger's PA index.
- **Joins:** no duplicate pitch rows. `_statsapi` merges the deduplicated plays onto pitches on (game, PA), one to one.
- **Signs:** the coefficient is home run minus loud out. The deviation is in-group minus norm. The margin is from the pitching side in both branches (Savant: `post_fld_score - post_bat_score`; Stats API: home minus away when the top half is batting).
- **Noise passing the mark:** the chance is under 0.1% (−3.0 against an SD of 0.93).
- **Clustering:** a pitcher-cluster bootstrap is 10% wider in 2024 (SD 1.03 against 0.93) and the same in 2023 (0.74 against 0.75). Power at the development estimate falls from about 0.97 to about 0.94.
- **Judge reading other columns:** the 2026 branch reads only fields the fetcher writes. The one blind spot is pitch-type completeness. The judge checks launch-speed fill but not pitch-type fill. An unknown new 2026 code, or a fetch with missing types, would silently thin both the triggers and the windows. In 2024, 0.38% of Savant rows were untyped, mostly the 2,387 automatic calls.
- **NOTES traps:**
  - Zone changes, location scale and bat speed don't apply: none are used.
  - The pitch count is a covariate.
  - The night is covered by P2.
  - The pitch-events-only extract does not affect the outs-and-bases chain, which uses play-level fields.
  - Whiff-led adaptivity is balanced (builder's Table 4).
  - Platoon is handled: the norm is by batter side.

## Exact fixes before judging

1. **Trim the matching cells for the no-spray primary (2026).**
   - In `judge.py`, after reading `cells_nospray.csv`, keep only rows with `hr_rate > 0.10` and `hr_rate < 0.90`. That is 2 lines.
   - Keep the frozen 2–98% version as a reported robustness row.
   - In PREREG.md, change "In each, the pooled 2023–2024 home-run rate is strictly between 2% and 98%" to "For the no-spray primary, only cells whose pooled 2023–2024 home-run rate is strictly between 10% and 90% (at most 9 loud-out weight per home run); the 2–98% set is reported as robustness."
   - Restate the development numbers (2023 -4.68, 2024 -4.70) and the SD (about 0.74), and add this change to the variants count.
   - The pass mark and interval rule are unchanged.
   - If the lead prefers to keep the frozen primary, the minimum is this: the judge prints the out-arm effective sample, the trimmed row and the leave-10-heaviest-out row. PREREG.md then says a PASS that the trimmed row does not repeat is reported as fragile.
2. **Make the placebo rule one-sided, toward the direction that would fake a retreat.** Replace "Each must show |estimate| ≤ 2.0 usage points with an interval covering 0" with "A placebo is not clean if its estimate is -2.0 or lower, or its interval lies entirely below 0." In `judge.py`, `pl_ok = all(p[0] > -PLACEBO_MAX and p[2] >= 0 for p in (p1, p2))`. Also say in PREREG.md that P1 and P2 are pitch-weighted (weight = cell weight × pitches in that window), as the code does.
3. **Add a pitch-type check to the judge's data checks.**
   - Print the share of rows whose `call` is not an automatic call (`V`, `A`) and whose `pitch_type` is not in `GROUP`, with the five commonest such codes.
   - Make the run VOID above 2%. Development: under 0.1% of thrown pitches.
4. **Correct the prose in PREREG.md.** "Reproduced outs and bases at PA start for 99.999%" is true by construction of the emulator. Say so, and note that real post-play fields differ only on pre-first-pitch runner outs (at most 0.33% of PAs).

With fix 1, test A's development value is about -4.7 in both seasons. Its power at that value rises to about 0.99. No 2026 label or precision difference I could emulate moved it by more than 0.83 points. That worst case was more negative; the largest move toward the pass mark was 0.38 points.
