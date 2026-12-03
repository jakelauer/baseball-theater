# Pre-registration: the callout truth test

Written 2026-12-03, before any code for this POC was run.

## Question

BT's in-game callouts will draw on several kinds of facts (owner, 2026-12-03: pitch-type results, hot and cold streaks, batter-vs-pitcher history, situational splits). Which kinds actually tell you something about what happens next, and how much of each fact's apparent edge is real?

## Unit and outcome

One plate appearance. Outcome: its wOBA value (walk, hit-by-pitch, single, double, triple, home run weighted; outs 0; intentional walks, sacrifice bunts and catcher's interference dropped). Secondary outcome: strikeout (0/1).

## Competitor (what a fact must add to)

A baseline expectation for the plate appearance that uses only information from before that game day:

- the batter's skill: wOBA this season to date plus last season at weight 0.6, shrunk toward the league mean with a constant fitted on fit seasons only;
- the pitcher's skill, the same way (wOBA allowed);
- the four handedness cells (league platoon effect), home or away, and season.

This is the "smart fan" baseline: who is batting, who is pitching, which hands. A fact kind earns its place only by what it adds on top.

## Fact kinds and their features (all built from earlier days only)

Part A, Retrosheet 1998-2025 (fit 1999-2014, held out 2015-2025 without 2020):

| # | Kind | Feature |
| - | ---- | ------- |
| A1 | Batter-vs-pitcher history | sum over their earlier meetings of (wOBA − baseline), divided by (meetings + k) |
| A2 | Batter hot or cold streak | batter's wOBA minus baseline over his last 25 PA, and last 100 PA |
| A3 | Pitcher hot or cold streak | the same for the pitcher's last 50 and 150 batters faced |
| A4 | Personal platoon split | batter's own earlier residual against this pitcher hand, shrunk; likewise pitcher against this batter side |
| A5 | Runners-in-scoring-position split | batter's own earlier residual with runners in scoring position, used only in such PAs |
| A6 | High-leverage ("clutch") split | batter's own earlier residual in leverage ≥ 1.5, used only in such PAs |
| A7 | Home/away personal split | batter's own earlier residual at home or away, as applicable |
| A8 | Times through the order | league effect of the 1st/2nd/3rd+ look, and the pitcher's own earlier residual on 3rd+ looks |
| A9 | Batter vs this ballpark | batter's own earlier residual at this park (visiting players only) |

Part B, pitch data 2023-2025 (fit 2024 with 2023 as history, validate 2025), then **confirm on 2026** (MLB Stats API game feeds, fetched for this POC; no earlier BT study used 2026 plate appearances for this):

| # | Kind | Feature |
| - | ---- | ------- |
| B1 | Pitch-type matchup | batter's earlier run value per pitch against each pitch group (fastball, breaking, offspeed), weighted by this pitcher's earlier mix of those groups, minus the batter's overall |
| B2 | Pitcher's velocity today | his average fastball speed earlier in this game minus his season norm before today (PAs after his first 15 pitches only) |
| B3 | Pitcher whiff form today | whiffs per swing earlier in this game minus his norm |
| B4 | Batter contact quality lately | average exit velocity over his last 25 batted balls minus his norm (the "he's seeing it well" claim, measured on contact rather than results) |

Shrinkage constants (k) are chosen from the grid {10, 25, 50, 100, 200, 400} on fit seasons only.

## Headline numbers, per fact kind

1. **Carry rate**: the held-out slope of (actual wOBA − baseline) on the raw, unshrunk fact (for A1: the pair's earlier wOBA minus baseline, pairs with ≥ 10 earlier meetings). 1.0 would mean the fact is worth face value; 0 means it tells you nothing.
2. **Top-vs-bottom gap**: held-out difference in actual wOBA minus baseline between the top and bottom tenth of the shrunk feature, in points of wOBA, with a 95% interval from a bootstrap over game days.
3. **Lift**: change in held-out mean squared error when the feature is added to the baseline (fitted on fit seasons).

## Pass and kill lines

- "Tells you something": the top-vs-bottom gap's 95% interval excludes zero on held-out data **after** Benjamini-Hochberg control at 10% across all 13 kinds, and, for Part B, the sign and interval hold again on 2026.
- "Worth a callout as a predictive fact": gap of at least 15 points of wOBA (about the size of the league platoon effect's half).
- Anything else is labelled **descriptive only**: fine to show as colour, never worded as a reason to expect something.

## Known threats, stated up front

- Residuals inherit baseline error: a batter the baseline under-rates looks "hot" and "good against this pitcher" at once. The baseline uses the same earlier data, so this is the honest comparison a callout faces, but A1-A9 are not independent of each other.
- Selection: managers sit batters with bad histories; survivors are not random.
- 13 kinds, 2 outcomes, 6 shrinkage values: the correction counts 13 tests on the primary outcome; the secondary outcome is reported as exploratory.
