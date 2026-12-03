# Pre-registration: "is he missing bats today?" on 2026

Written 2026-12-03 while the 2026 feeds were still downloading (about 690 of 2,429 games on disk, none yet read by any analysis). The finding it tests was found post hoc on Retrosheet 2015-2025 (`poc-live-stuff/replicate_components.py`): a pitcher's strikeouts so far today, against his own rate and the batters', predict the rest of his outing (17 points of wOBA between tenths; interval 11 to 24); his walks and hits allowed so far do not.

## Test

- Data: the unified pitch-season plate-appearance table (2023-2025 Savant export, 2026 Stats API feeds) and its baseline (`lib/pa_baseline.py`).
- Unit: a plate appearance against a pitcher who has faced at least 9 batters in this game.
- Expected strikeout chance for each earlier plate appearance today: the pitcher's strikeout rate over all earlier days (shrunk to last season's league rate with 200 batters) plus the batter's (same shrinkage) minus the league rate.
- Feature: sum over his earlier plate appearances today of (strikeout − expected), divided by (count + 10).
- Competitor (M0): batters faced so far, look number (1st, 2nd, 3rd+), starter or reliever, the pitcher's and the batter's prior strikeout rates. Fitted on 2024-2025.
- Outcome: wOBA minus baseline, after M0.

## Headline

On 2026: outcome in the tenth with the fewest strikeouts against expectation minus the tenth with the most, in points of wOBA, 95% interval by bootstrap over game days. 2025 and 2024 are reported as in-sample description.

## Pass and kill

- Pass: the 2026 interval excludes zero with hitters doing better when strikeouts are short.
- Kill: the interval includes zero. **Power, stated in advance:** one season gives roughly 85,000 eligible plate appearances and an interval of about plus or minus 14 points; a true effect of 17 points would pass about two times in three. A miss here is weak evidence against; a pass is fair evidence for.

## Also reported

The same gap for walks (expected: nothing) and for the other side's strikeouts today (placebo: expected nothing).
