# C15 build adversary: the bat speed tape

**Verdict: FIX-BEFORE-JUDGING, prose only.** The frozen PASS/FAIL test is clean. I found no leakage, no off-by-one, no bad join and no outcome-dependent filter. One rule in PREREG.md is not operational: the rule that decides the per-hitter callout. It must be fixed in words before 2025 is opened. The fix changes no code and no fingerprint. The exact text is at the end.

Data: Baseball Savant pitch-level Statcast through the shared `$LAB/unified_*` files. Development seasons only: 2024, and 2023 August to September. Nothing from 2025 or 2026 was opened, not even metadata. Every probe ran single-threaded. The largest step peaked at 0.88 GB.

## The warning sign: why the effect sits in short readings

The builder's flag: the effect is +7.5 wOBA points per SD in readings with 3 or fewer swings, and +0.6 in readings with 4 or more. A physical "live bat tonight" signal should do the opposite. A reading built from more swings is more reliable, so it should predict better.

I reproduced both numbers exactly from the builder's own functions (2024: +7.53 and +0.63; 2023 August to September: +3.94 and −2.81).

### What short readings are

A short reading means his first two trips were short. Batter-games on 2024, with a primary reading:

| | 3 or fewer swings | 4 or more swings |
|---|---|---|
| Batter-games | 27,193 | 15,723 |
| Pitches seen in trips 1 and 2 | 6.5 | 9.4 |
| Share of swings that put the ball in play | 58% | 27% |
| Share of swings with two strikes | 23% | 44% |
| Walks and strikeouts in trips 1 and 2 | 0.19 and 0.35 | 0.11 and 0.59 |
| Trip-1/2 xwOBA | .335 | .274 |

2023 is almost identical.

### Mechanisms tested, and what each did to the short-reading effect (2024, points per SD)

Each row adds the named control to the frozen model (results so far, 30-day form, the night), or changes the named piece.

| Candidate mechanism | 3 or fewer | 4 or more | Explains it? |
|---|---|---|---|
| Frozen model (reproduced) | +7.5 (+3.1, +12.5) | +0.6 (−7.2, +8.5) | — |
| Contact quality: trip-1/2 xwOBA, teammate-relative | +7.4 | +0.7 | No |
| Plus in-play exit velocity | +7.4 | +0.2 | No |
| Swing mix: in-play swings run 0.5 mph faster after adjustment than fouls and non-strikeout whiffs (+0.35 vs −0.15). A reading built only from non-PA-ending swings | +8.7 (+1.6, +15.4) | +2.1 | No |
| Count mix: reading from two-strike swings only / from earlier counts only | +8.5 / +5.4 | +0.5 / −0.3 | No |
| Quick at-bats and approach: pitches seen, walks, strikeouts, balls in play in trips 1–2 | +7.6 | +0.5 | No |
| Lineup slot and platoon against the starter | +7.1 | +0.5 | No |
| Who keeps batting: no-trip-3 share by fifth of the reading, inside each group | flat (13–16%) | flat (6.6–7.9%) | No |
| Number of late plate appearances (correlation with the reading) | r = 0.014 | | No |
| Clustering by batter instead of game day | same estimate, interval (+2.6, +12.3) | (−6.0, +7.4) | No |

Contact quality was the leading suspect. Short readings are mostly in-play swings, and bat speed on contact tracks exit velocity. But controlling for it moves nothing. The effect is just as strong in fouls and non-strikeout whiffs alone. The teammate-relative design cancels any common night factor exactly: the reading and the outcome both subtract leave-one-out team means.

### What the pattern actually is: mostly noise, with a mild lean against "physical"

1. **The two groups do not differ significantly.** A reading-by-group interaction in one model gives +4.5 per SD on 2024, with a 95% interval of −5.7 to +14.2. Per mph, pooled over both seasons, the 4-or-more slope minus the 3-or-fewer slope is −2.5 ± 1.7, p = 0.14.
2. **There is no trend with swing count.** It is not a step at 3. On 2024, per SD by exact swing count:

   | Swings | 1 | 2 | 3 | 4 | 5 | 6+ |
   |---|---|---|---|---|---|---|
   | 2024 | +4.6 | +9.2 | +7.4 | −1.3 | +1.3 | +4.7 |
   | 2023 Aug–Sep | −20.1 | +3.9 | +17.3 | +0.8 | −17.7 | +4.3 |

   A slope that changes linearly with swing count gives −0.29 ± 0.63 points per mph per swing on 2024, and −0.18 ± 0.51 pooled. That is null. The cut at 3 splits a jagged curve where 4 and 5 happen to be low.
3. **Against the physical prediction, the shortfall is borderline.** The builder's reliability table (shrink 0.09 at 1 swing up to 0.45 at 8) implies the per-mph slope at 4+ swings should be about 1.73 times the slope at 3 or fewer. Observed per-mph slopes:
   - 2024: +2.58 (SE 0.87) and +0.79 (SE 1.81);
   - 2023: +1.82 and −2.42.

   The shortfall from 1.73× is −4.2 ± 2.0 per mph pooled, z = −2.05, p = 0.04. The linear version of the same idea gives z ≈ −1.2. On 2024 the raw reading also fits slightly better than the reliability-shrunk reading: it lowers the sum of squared errors by 2.13 against 1.55. On 2023 the shrunk reading fits slightly better: 0.11 against 0.07.
4. **A second 2024-only concentration.** On 2024 the effect sits in trip 3 (+8.8; trip 4 and later +2.5) and against the same pitcher he faced early (+11.2; a new pitcher +3.3). That looks like timing one pitcher rather than a quick bat. It does not replicate: on 2023, trip 3 gives −2.2 and the same pitcher −0.5.

**Answer to the lead.** None of the named artefacts produces the short-reading pattern:
- the teammate-relative normalisation;
- swing selection (the competitive floor, swing type, count);
- which plate appearances produce few swings;
- leakage through who keeps batting.

The pattern is best read as sampling noise in a small effect, cut at a coarse point. It cannot be told apart from a uniform effect (p = 0.14). It sits about two standard errors below what a pure physical signal predicts, so the data lean mildly against "a live bat tonight". They lean toward something specific to the first two trips, such as effort or intent in early counts, or timing the starter. Neither has a test that survives here. 2025 cannot settle this: the 4-or-more group's SE is about 4 points per SD, so it has little power. That is why the callout gate below must be written down now.

## Checklist (VERIFY.md section B)

| Check | Finding |
|---|---|
| Leakage | None. The floor and the norm use earlier days only (`dstart`, so doubleheaders are excluded). 30-day form covers `[day−30, day)`. The side-arm norm uses previous days only. The reading uses trips 1–2 and the outcome trips 3 and later. One small exception: a teammate who enters mid-game has his trips 1–2 late in the game, so the night can include a few swings after this hitter's trip 3. The night's coefficient is +0.3, so this is harmless. |
| Off-by-one in "earlier" | None. The previous and next game placebos use `merge_asof` with exact matches excluded. |
| Joins | No duplicates: 0 duplicate late plate appearances, 0 duplicate readings, 0 doubled `is_pa` rows per at-bat (both seasons). About 0.8% of at-bats (1,495 of 182,883 on 2024) have pitches but no completed plate appearance, mostly inning-ending caught stealings. Each still counts as a trip, so a later "trip 3" can be the hitter's second completed plate appearance. Negligible. |
| Outcome-dependent filters | Needing a trip 3 is survivorship. The no-trip-3 share is flat by fifth inside each group. It is 31.5% at 1 swing (substitutes), against 6–12% otherwise. The frozen check passes it within 4 points. Splitting by swing count is conditioning on how trips 1–2 went, so secondary read 2 is descriptive only. That is correct as written. |
| Wrong signs | The inside sign is right: −px for right-handed hitters is toward the batter. The pass mark needs a positive estimate, and "below half the primary" is read with its sign, as pre-registered. |
| A placebo that can't fail | "Whiff and foul swings only, same sign" shares roughly half its swings with the primary (42% of swings in short readings, 73% in long ones). It nearly always agrees when the primary is strong, so it adds almost no evidence (2024: +6.6). Not blocking. It should not be counted as independent support in the write-up. |
| Judge reading different columns on 2025 | The same `PITCH_COLS`, the same builder and the same Savant fields. Not checked against the 2025 file, because the lock forbids opening it. The judge's fill-rate gate (80%) catches a missing `bat_speed`. |
| A pass mark noise could pass | No. With SE about 2.0, the rule (at least +3.0, interval above 0, BH over 2) gives a false pass rate of about 1%. |
| NOTES.md traps | Night confound: handled by both teammate-relative sides plus a night term. Split-half reliability: reported (r = 0.127). Pitcher pulled as a selection variable: lineup slot as a control and the same-pitcher split change nothing that replicates. Zone and 2026 traps: not used. Negative-control outcome: shares the multi-day confounding, as NOTES.md requires. |

## The fix (prose only, before judging)

PREREG.md says: "If the effect again lives only in readings with 3 or fewer swings, the screen's callout rule … must not speak." "Lives only in" is not defined. Decided after seeing 2025, it would be a judgment call on the season that is meant to be fresh. Replace that sentence with:

> The per-hitter callout may speak only if the verdict is PASS with all six checks, and secondary read 2's coefficient for readings with 4 or more swings is at least +3.0 wOBA points per SD with its 95% game-day interval above zero. Otherwise there is no per-hitter callout, whatever the coefficient for 3 or fewer swings. As a descriptive read, not part of the verdict, report the physical-shape gap from the judge output: D = slope(4 or more) − 1.73 × slope(3 or fewer), where each slope per mph is `est / x_sd` and its SE is `se / x_sd`, the two groups treated as independent. D below −1.96 SE means the 2025 pattern contradicts a physical bat-speed signal.

This touches only PREREG.md, so the fingerprints of `c15.py`, `judge.py` and `frozen.json` are unchanged.

## How many cuts, and the files

- **Cuts.** About 70 descriptive cuts per development season (about 140 in all). All are diagnostics of a test already frozen. None changes it, and none touches 2025.
- **Rebuild check.** Every number comes from the builder's unchanged `c15.py` functions. My rebuilt outcome rows (needed for trip and pitcher labels) are checked to match the builder's table row for row.
- **Scripts** (run from the worktree root):
  - `build_cache.py --season 2024|2023` builds and caches each season;
  - `probe.py` runs contact quality, swing mix and the interaction;
  - `probe2.py` runs dose-response, context, survivorship, trip and pitcher splits, and the pooled heterogeneity;
  - `probe3.py` runs batter clustering, the shrunk reading, the quick-at-bat controls and the join checks;
  - `probe4.py` runs the physical-shape test.
- **Outputs.** `scratch/probe*.out`.
