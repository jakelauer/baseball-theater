# R02 development result: the long sit

Development seasons: Statcast 2023 and 2024, regular season, rebuilt into the 2026 Stats API extract's format (`emulate_statsapi.py`), so development and the judge run the same code. No 2025 or 2026 file was opened. The contract is `PREREG.md`.

## In plain language

When a pitcher's own team bats for a long time, his first fastball back comes out slower. To measure "slower", compare it with his own fastballs of the same kind, thrown later in his other innings that same night. After a long sit (28 or more pitches), that first fastball is about six tenths of a mile per hour slower than after a short sit (12 or fewer). The longer the sit, the bigger the drop, in a smooth line: about a quarter of a mile per hour for every ten pitches his team sees. Most of the drop is gone by his sixth pitch. A small part, about a tenth of a mile per hour, is still there for pitches 11 to 20.

Two checks from the same night come out clean:

- The sit *after* the inning shows nothing.
- The sit *before his previous inning* points the other way.

Managers do send back fewer pitchers after a long sit. But the ones they send back were not unusually fast before it, so that choice does not make the drop.

This is a fact to describe, not a forecast. It overturns Max Marchi's 2012 finding of "no correlation" (Baseball Prospectus, `?p=17140`), which gave no numbers. Here the effect has a measured size and a tight interval, from the pitch-clock era.

## Sample

| | 2023 | 2024 |
|---|---|---|
| Games (dropped for a tracking outage) | 2,429 (1) | 2,426 (3) |
| Pitcher-innings after his own previous inning, starting the half | 27,371 | 27,323 |
| Long sits (≥ 28 pitches) / short sits (≤ 12) | 1,833 / 8,110 | 1,713 / 8,386 |
| Pitch 1 is a fastball with a baseline: long / short | 1,094 / 3,927 | 1,062 / 4,053 |
| Long innings kept after full matching (primary) | 993 | 971 |
| Mean sit, thrown pitches per half inning | 16.6 | 16.4 |

Every interval is 95%, from a bootstrap over games with 300 draws and seed 7. Short sits are reweighted to the long sits' mix of four things: inning, his pitch count, his previous inning's length, and the lead.

## The five pre-registered marks, on development

| Mark (long minus short, mph) | Pass mark | 2023 | 2024 |
|---|---|---|---|
| 1. Pitch 1, in-game baseline | −0.80 to −0.30, upper end below −0.15 | **−0.67 [−0.79, −0.57]** met | **−0.57 [−0.65, −0.48]** met |
| 2. Dose slope, per 10 pitches of sitting | below 0, upper end below 0 | −0.262 [−0.292, −0.236] met | −0.252 [−0.279, −0.225] met |
| 3. Placebo: the sit after this inning | within ±0.10, interval covers 0 | −0.02 [−0.09, +0.05] met | −0.00 [−0.09, +0.08] met |
| 4. Placebo: the sit before his previous inning | not below −0.10 | +0.15 [+0.08, +0.25] met | +0.13 [+0.02, +0.24] met |
| 5. Pitches 11–20 | within ±0.10 | −0.10 [−0.18, −0.03] met (edge) | **−0.14 [−0.21, −0.06] not met** |
| **Judge verdict (dry run)** | all five | **PASS** | **FAIL (4/5)** |

## Secondary reads

| Read (long minus short, mph) | 2023 | 2024 |
|---|---|---|
| S1. First five pitches, in-game baseline | −0.47 [−0.54, −0.41] | −0.46 [−0.52, −0.40] |
| S2. Pitch 1, H7's previous-inning baseline | −0.61 [−0.70, −0.52] | −0.58 [−0.69, −0.50] |
| S3. Pitch 1, scoreless sits only (about 110 long) | −0.52 [−0.73, −0.32] | −0.42 [−0.62, −0.20] |

## The dose curve

The table below is pitch 1 against the in-game baseline, raw means. Every arm starts slow, because pitch 1 of any inning is slow; the claim is only about the extra drop.

| Sit (pitches) | ≤9 | 10–12 | 13–17 | 18–22 | 23–27 | 28–34 | 35+ |
|---|---|---|---|---|---|---|---|
| 2023 | −0.94 | −1.00 | −1.12 | −1.31 | −1.36 | −1.50 | −1.60 |
| 2023 n | 1,453 | 2,474 | 4,454 | 2,742 | 1,440 | 787 | 307 |
| 2024 | −0.98 | −1.04 | −1.10 | −1.24 | −1.43 | −1.47 | −1.77 |
| 2024 n | 1,491 | 2,562 | 4,500 | 2,798 | 1,401 | 767 | 295 |

It falls at every step, in both seasons. A cut-point artefact would not do that.

## The decay curve

Long minus short, mph, by pitch of the inning:

| Pitch of the inning | 1 | 2–3 | 4–5 | 6–10 | 11–20 |
|---|---|---|---|---|---|
| 2023 | −0.67 | −0.47 | −0.35 | −0.27 | −0.10 |
| 2024 | −0.57 | −0.47 | −0.31 | −0.26 | −0.14 |

About 80% of the pitch-1 drop is gone by pitches 11–20, but not all of it.

## Why mark 5 is on the edge (diagnostics, `diag_late.py`)

| Pitches 11–20, long minus short | 2023 | 2024 |
|---|---|---|
| In-game baseline, full cell (mark 5) | −0.10 [−0.18, −0.03] | −0.14 [−0.21, −0.06] |
| In-game baseline, H7's inning × pitch-count cell | −0.06 [−0.11, −0.00] | −0.09 [−0.14, −0.04] |
| Previous-inning baseline, full cell | −0.08 [−0.16, +0.00] | −0.14 [−0.23, −0.06] |
| Previous-inning baseline, H7's cell | −0.02 [−0.07, +0.04] | −0.07 [−0.12, −0.01] |
| Earlier-innings-only baseline, full cell | −0.00 [−0.09, +0.09] | −0.12 [−0.21, −0.03] |
| Gap between the two baselines on these pitches | +0.01 [−0.07, +0.09] | −0.04 [−0.11, +0.02] |
| Share of innings reaching pitch 11 (points) | −0.3 [−2.7, +2.2] | +2.0 [−0.6, +5.0] |

- **It is not the baseline.** Both baselines agree within about 0.04 mph.
- **It is not a different set of innings reaching pitch 11.** That share does not move.
- **It is the matching.** The screen's full cell, which adds the previous inning's length and the lead, moves every read 0.03 to 0.10 mph further from zero. H7's own table (+0.01 and −0.04) used the simpler cell and the previous-inning baseline. That is why H7 saw "gone by pitch 11" and this build sees a residue of about 0.1 mph.

The cell is binding, so mark 5 stays as the screen wrote it. Picking the cell that passes would be fishing.

## Selection

| Read | 2023 | 2024 |
|---|---|---|
| Return rate after the sit, long minus short (points) | −4.9 [−6.9, −3.0] | −3.8 [−6.0, −1.7] |
| Returners' previous-inning speed anomaly, long minus short (mph) | −0.02 [−0.06, +0.02] | +0.02 [−0.02, +0.06] |
| Pitch-1 fastball share, long minus short (points; `diag_mix.py`) | +8.2 [+4.8, +11.6] | +10.2 [+7.1, +13.4] |
| The same share in scoreless sits (points) | −1.9 [−7.5, +5.0] | −3.8 [−10.6, +2.6] |

- **The return-rate gap.** Managers pull about 4 to 5 more pitchers in every hundred after a long sit. The ones they keep were no faster than usual in the inning before. So that choice cannot fake a drop against either baseline.
- **The fastball mix moves too.** After a long sit, more pitchers open the inning with a fastball. But that shift disappears in scoreless sits, while the speed drop stays (S3: −0.52 and −0.42). So the change in who throws a fastball first is the runs, not the sit, and it does not make the drop.

## Every variant tried (development only, not pre-registered)

| Variant (long minus short, mph) | 2023 | 2024 |
|---|---|---|
| V1 Pitch 1, in-game baseline, H7's cell | −0.57 [−0.66, −0.50] | −0.54 [−0.61, −0.47] |
| V2 First five, in-game baseline, H7's cell | −0.44 [−0.49, −0.40] | −0.43 [−0.48, −0.38] |
| V3 Pitch 1, previous-inning baseline, H7's cell | −0.52 [−0.59, −0.46] | −0.52 [−0.59, −0.46] |
| V4 First five, previous-inning baseline, H7's cell (H7's headline) | −0.41 [−0.46, −0.36] | −0.43 [−0.47, −0.38] |
| V5 Pitch 1, earlier-innings-only baseline (no look-ahead) | −0.58 [−0.68, −0.47] | −0.58 [−0.68, −0.47] |
| V6 Decay: pitches 2–3 / 4–5 / 6–10 | −0.47 / −0.35 / −0.27 | −0.47 / −0.31 / −0.26 |
| V7 Pitch 1, starters only | −0.68 [−0.79, −0.57] | −0.59 [−0.67, −0.50] |
| V7 Pitch 1, relievers only (50–70 long after matching) | −0.58 [−0.96, −0.27] | −0.26 [−0.65, +0.11] |
| V8 Past-sit placebo, current sit held at 13–22 | +0.14 [+0.01, +0.29] | +0.04 [−0.11, +0.19] |
| V9 Dose slope, H7's cell | −0.249 [−0.281, −0.223] | −0.241 [−0.263, −0.215] |
| V10 Primary, 10% of scoring plate appearances' RBI zeroed | −0.66 [−0.77, −0.56] | −0.59 [−0.68, −0.51] |
| V11 Primary, sit counted over all pitch rows (as the screen did) | −0.67 [−0.77, −0.56] | −0.57 [−0.66, −0.48] |

Sit lengths barely correlate from one inning to the next: r = 0.013 with the past sit and 0.015 with the next one in 2023, 0.011 and 0.011 in 2024.

The count is 37 numbers per season in this build, all shown here. The R02 screen tried about 25 before it, and H7 about 30 across its lens. The pitch-1 size is about 12 standard errors from zero in each season on its own, so the multiple comparisons do not matter for the fact.

## Power for the 2026 judge

| True effect in 2026 | All five marks | Marks 1–4 | Mark 5 alone |
|---|---|---|---|
| As in development | 0.31 | 0.94 | 0.33 |
| 80% of development | 0.31 | 0.94 | 0.33 |
| 60% of development | 0.28 | 0.85 | 0.33 |

These come from simulation (`develop.py`), with each read drawn from a normal distribution with the development mean and SE. The pitch-1 SD per pitcher-inning is about 1.1 mph, which gives an SE of about 0.04 to 0.05 mph after matching.

## Threats

1. **Pitches stand in for minutes.** Pitching changes, injuries and, in 2026, ABS challenges stretch a sit without adding pitches. That blurs the effect; it cannot make one.
2. **Matching drops some long innings.** About 9% of long innings fall in cells with no short innings, and the cell is sparse. Under H7's simpler cell nothing is dropped and the effect is −0.57 and −0.54, so the size does not hang on the dropped innings.
3. **The past-sit placebo is positive and real** (+0.15 and +0.13). The likeliest reading is that the earlier return decision selects durable pitchers. In 2024 it halves when the current sit is held at 13–22 (V8). It points against the claim, so it cannot fake it, but it shows that selection is at work around these innings.
4. **RBI stands in for runs** in the lead and in "scoreless". The primary moves at most 0.02 mph when RBI is degraded (V10).
5. **Relievers are thin.** About 60 long sits a season. Their 2024 estimate is −0.26 with an interval that covers zero. The fact is mostly a starters' fact by count.
6. **Statcast and the Stats API.** 2026 speed is `startSpeed`. Every value is a difference within one pitcher in one game, so a constant offset between sources cancels. A drift inside a game would not cancel, but nothing suggests one.
7. **The 2026 extract hands a whole plate appearance to the final pitcher** after a mid-PA change. The development rebuild copies that, at about 150 rows per season.

## No value claim

The screen showed that a sit correction to "fastball speed today against his own normal" cannot pay off: about 0.04 mph averaged over a start's first 50 pitches, in the starts that have a long sit. It is not run. This is a described fact.

## Callout

Size by game state (from the build adversary, `verify/R02/ATTACK.md` §3): the effect is about −0.4 to −0.5 mph in close games (lead within ±2: −0.52 and −0.40) and in scoreless sits (−0.52 and −0.42), and −0.6 to −0.7 mph overall. Part of the headline comes with sits in which runs scored, or with lopsided games. So the callout describes what follows a long half inning. It does not credit the whole half mile per hour to sitting alone.

If the judge passes:

> "His team just batted for 30 pitches. Expect his first fastball back about half a mile per hour slower than his usual mid-inning heat, most of it gone within ten pitches."

If mark 5 alone fails, as is more likely:

> "His team just batted for 30 pitches. Expect his first fastball back about half a mile per hour slower than his usual mid-inning heat; most of it comes back within ten pitches."
