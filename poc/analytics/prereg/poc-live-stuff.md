# Pre-registration: today's stuff (a live read on the pitcher)

Written 2026-12-03, after the callout truth test's Part B had been run on 2023-2025 and **before the 2026 season existed in this lab** (its feeds were still downloading). Features B2 (fastball speed today) and B3 (whiff rate today) had already been seen on 2025: 2025 is therefore not a clean test here. **2026 is the test.**

## Hypothesis

How a pitcher's pitches look today, against his own norm, tells you how the rest of his outing goes, beyond what a fan or broadcaster already uses: how good he is, how many pitches he has thrown, which time through the order it is, and how hitters have fared against him so far today.

## Unit, outcome

A plate appearance against a pitcher who has already thrown at least 15 pitches in this game. Outcome: wOBA of the plate appearance minus the baseline expectation from the callout truth test (batter skill, pitcher skill, hands, home), so the question is about today, not about who he is.

## Competitor (M0)

Linear model of the outcome on: pitches thrown so far today; which look this is for the batter (1st, 2nd, 3rd+); whether he started; and **results so far today** (sum of his earlier plate appearances' outcome today, divided by their count plus 10).

## Candidate (M1 = M0 plus the stuff features)

All measured on pitches earlier in this game, minus his norm from earlier days this season (at least 100 earlier pitches), each shrunk toward zero with a fixed constant:

1. fastball speed (four-seam and sinker), today minus norm; constant 5 fastballs;
2. whiffs per swing; constant 10 swings;
3. called strikes plus whiffs per pitch; constant 20 pitches;
4. balls per pitch; constant 20 pitches;
5. exit velocity allowed on batted balls; constant 3 batted balls.

The **stuff index** is M1's fitted value minus M0's fitted value, with every coefficient fitted on 2024 and frozen.

## Splits

Fit 2024 (2023 is history for norms and the baseline). Report 2025 (not clean, see above). **Confirm on 2026**, coefficients frozen.

## Headline numbers

1. On 2026: actual outcome in the top tenth of the stuff index minus the bottom tenth, in points of wOBA, 95% interval from a bootstrap over game days.
2. On 2026: mean squared error of M1 against M0 (and against "results so far" dropped from both, to show what the box score alone gives).

## Pass and kill

- Pass: the 2026 gap's interval excludes zero **and** M1 beats M0 on 2026 mean squared error.
- Strong pass (worth a live feature): gap of at least 15 points of wOBA.
- Kill: otherwise. If results-so-far does as well as the stuff features, say so: the box score already had it.

## Threats

- Selection: a pitcher with bad stuff is pulled, so the plate appearances that remain are the ones his manager allowed. This biases toward zero.
- The 2026 feed is a different source from 2023-2025 (MLB's game feed rather than Savant's export). Speeds and calls are the same underlying tracking, but norms for 2026 are built only from 2026 feed data, so early-season 2026 appearances drop out until a norm exists.
- Five features, one index, one test: no multiple-comparison correction needed for the headline; per-feature coefficients are reported as description only.
