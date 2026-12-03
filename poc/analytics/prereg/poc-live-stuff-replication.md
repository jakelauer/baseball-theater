# Pre-registration: "results so far today", replicated on Retrosheet

Written 2026-12-03, after the today's-stuff POC had been run on 2024 (fit) and 2025, and before this replication's code existed. 2026 was still downloading.

## Why

On 2025 pitch data, how hitters had fared against a pitcher earlier in the same game predicted the rest of his outing: the top and bottom tenth differed by about 25 points of wOBA (interval 10 to 38), a same-game placebo (the other side's results) showed nothing, and a pitcher-memory control did not absorb it. That is one season, it was not the pre-registered headline, and from memory it disagrees with published work that found little carry-over from a pitcher's early innings. So it gets its own test on independent data.

## Design

- Data: Retrosheet plate appearances 1998-2025, the callout truth test's Part A table and its registered baseline (residual = wOBA minus the expectation from batter skill, pitcher skill, hands, home).
- Unit: a plate appearance against a pitcher who has already faced at least 9 batters in this game.
- Feature: the sum of the outcome residual over his earlier plate appearances today, divided by (their count plus 10).
- Competitor (M0): batters faced so far today, look number for this batter (1st, 2nd, 3rd+), starter or reliever. M1 adds the feature.
- Controls reported beside it: (a) the same quantity for the other side's pitchers earlier in this game (placebo for park, weather, umpire); (b) the pitcher's residual over all earlier days, shrunk with constant 300 (is the baseline simply wrong about him?); (c) the tougher baseline from Part A (career memory plus park).
- Fit 1999-2014; **held out 2015-2025 without 2020**.

## Headline

Held-out top-tenth minus bottom-tenth outcome residual, in points of wOBA, 95% interval by bootstrap over game days; and the held-out carry rate (slope on the raw mean residual today).

## Pass and kill

- Replicates: held-out interval excludes zero with the 2025 sign (pitchers hit hard so far keep getting hit), under the registered baseline **and** under control (c), with the placebo's interval including zero.
- Worth a live callout: gap of at least 15 points.
- Kill: interval includes zero, or the placebo shows the same size (then it is the day's conditions, not the pitcher).

## Also reported (description, not tests)

The gap by how many batters he has faced so far (9-13, 14-18, 19+); the gap when the feature uses only his first time through the order and the outcome is the second time or later (so no batter's earlier plate appearance today predicts his own later one within the same look).

## Threats

Selection: managers pull pitchers who are being hit, so those still pitching after a bad start are the ones trusted to continue; this biases toward zero. The outcome residual depends on the baseline; hence controls (b) and (c).
