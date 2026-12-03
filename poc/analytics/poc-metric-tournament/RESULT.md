# The metric tournament

A mechanical idea generator and an honest harness, run end to end: generate hundreds of measurements, test all of them, count how many chance would pass, and let a season nobody looked at decide.

Pre-registration: `prereg/poc-metric-tournament.md`. Code: `tournament.py`. Tables: `results/` (the generator's lists, every candidate's scores at each stage, `summary.json`).

## Summary

- The generator wrote **210 candidate measurements** for hitters and 210 for pitchers from pitch data by a fixed grammar ("rate of this event among pitches in that context"), before any outcome was joined.
- Each was asked: does it say anything about **next season's** wOBA (hitters) or wOBA allowed (pitchers) beyond the best public numbers: this season's wOBA, expected wOBA, strikeout rate, walk rate, age and playing time (and fastball speed for pitchers)?
- **Pitchers: nothing.** Of 158 candidates with enough data, 9 looked significant at the usual 5% level. Chance alone gives 8. None survived the correction for how many were tried.
- **Hitters: one family.** 32 looked significant where chance gives 8; 20 passed the correction; 14 were also reliable enough to be selected. Eleven kept the same sign in all three season pairs, and all eleven are two things: **bat speed** (in ten contexts) and **90th-percentile exit velocity**. Four have a pooled interval on the later two seasons that excludes zero (partial correlation about 0.10 to 0.12).
- **On the confirmation season (2025 → 2026) adding those four cut squared error by 1.6%, and the interval includes zero** (−0.046 to +0.021 in standardised units). So: a real-looking, small signal that this run cannot show beats the public set.
- Neither survivor is new. Bat speed and top-end exit velocity are published by Baseball Savant. What the tournament shows is that the machine works: from 420 blind candidates it found the two measures analysts already believe carry extra information, and nothing spurious got through.

## The stages

| Stage | Hitters | Pitchers |
| ----- | ------- | -------- |
| Generated | 210 | 210 |
| Scored (enough players with data) | 161 | 158 |
| p < 0.05 on explore (2023 → 2024); chance alone | 32; 8.1 | 9; 7.9 |
| Pass Benjamini-Hochberg at 10% | 20 | 0 |
| Also reliable (split-half ≥ 0.4): selected | 14 | 0 |
| Same sign on validate (2024 → 2025) and confirm (2025 → 2026) | 11 | n/a |
| Pooled validate + confirm interval excludes zero | 4 | n/a |
| Players per pair (250+ plate appearances or batters faced both seasons) | 240 / 225 / 228 | 164 / 160 / 170 |

How much the public set already explains of next season: 34%, 32% and 26% of the variance for hitters in the three pairs; 22%, 22% and 24% for pitchers.

## The hitter survivors

Partial correlation with next-season wOBA after the competitor set.

| Candidate | Reliability | 2023 → 2024 | 2024 → 2025 | 2025 → 2026 | Pooled later two (95% interval) |
| --------- | ----------- | ----------- | ----------- | ----------- | ------------------------------- |
| Exit velocity, 90th percentile | 0.88 | 0.19 | 0.10 | 0.14 | 0.12 (0.02, 0.22) |
| Bat speed on fastballs 95+ | 0.82 | 0.20 | 0.10 | 0.12 | 0.11 (0.02, 0.21) |
| Bat speed on fastballs | 0.90 | 0.17 | 0.08 | 0.14 | 0.11 (0.02, 0.21) |
| Bat speed on pitches in the heart of the zone | 0.91 | 0.20 | 0.08 | 0.12 | 0.10 (0.00, 0.19) |
| Bat speed, all swings | 0.93 | 0.21 | 0.07 | 0.11 | 0.09 (−0.01, 0.19) |

The other six are bat speed in other contexts with pooled intervals just including zero. The explore-season values are inflated by selection, as expected: the later seasons are about half the size.

**Final check, as pre-registered.** Competitor set alone against competitor set plus the four survivors, coefficients fitted on the first two pairs, error measured on 2025 → 2026 (228 hitters): root-mean-square error 0.902 against 0.895 in standardised units; difference in squared error −0.013 (−0.046, +0.021).

## What did not survive, and why that matters

- **Sweet-spot rate** had the three strongest explore results (partial correlation −0.24 to −0.25) and was thrown out by the reliability rule (0.2 to 0.3). It is noisy, and what it showed was regression to the mean that expected wOBA had not fully removed. Without the reliability rule it would have been the headline, and wrong.
- **Two-strike contact** (whiffs with two strikes against other counts), the earlier study's finding that was never adversarially checked: partial correlation −0.06 (p 0.38) for hitters, reliability 0.31. At season level it adds nothing beyond strikeout rate and expected wOBA. That does not contradict the earlier claim that making contact with two strikes is worth runs; it says the public numbers already carry the information.
- **Called strikes taken when ahead** and **swing rate when ahead** were selected on explore and flipped sign later. They are what a false discovery looks like after a 10% correction: two of fourteen.

## A lead, clearly labelled post hoc

For pitchers, **exit velocity allowed on fastballs** had the same sign in all three pairs (0.12, 0.17, 0.19) and reliability 0.51. It was not selected (it did not pass the correction on explore), so it is not a finding. It is an idea card for the 2027 freeze: harder contact on fastballs than expected wOBA implies may mean a fastball that is about to get hit.

## Departures from the pre-registration

1. The generator produced 210 candidates per population, inside the expected 150 to 300.
2. "Barrel-like" used a simplified speed-and-angle rule, not Savant's exact barrel definition.
3. Reliability is the raw correlation between odd and even game days, not stepped up to full-season reliability, so the 0.4 floor is strict.
4. Bat speed exists only from mid-2023 `[memory]`, so the 2023 values rest on about half a season.

## Threats

- **Survivor bias.** Players who lost their jobs are not in the sample.
- **Small samples.** About 230 hitters and 165 pitchers per pair. A partial correlation of 0.10 needs about 800 players to be confirmed by itself at the usual level; pooling seasons is the only route.
- **One outcome.** Next-season wOBA rewards measures of power. A different outcome (strikeouts, walks, playing time, defence) would rank candidates differently, and each outcome is its own tournament with its own count of things tried.
- **The grammar is narrow.** It has no sequences, no pairs of pitches, no trends within a season. Those are where a wider generator should go next.

## Next

- Freeze the hitter survivors and the pitcher lead now; score them on 2026 → 2027.
- Add outcomes (strikeout rate, walk rate, isolated power) and trend-form candidates (second half minus first half).
- Run the same tournament from MLB's game feed alone (no Savant columns), so it can live in the public repository.
