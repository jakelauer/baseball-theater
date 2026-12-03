# The callout truth test

Which kinds of facts tell you what happens next, and how much of each fact is real?

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

Pre-registration: `prereg/poc-callout-truth.md` (committed before any of this ran). Code: `part_a.py`, `part_b.py`, with `lib/harness.py` and `lib/pa_baseline.py`. Tables: `results/`.

## Summary

BT's callouts are to draw on batter-vs-pitcher history, hot and cold streaks, situational splits and pitch-type results. This test asked of each kind: after you know who is batting, who is pitching and which hands they use, does the fact say anything about the next plate appearance?

- **Part A** used 5.0 million plate appearances from Retrosheet. Rules were fitted on 1999-2014 and scored on 1.8 million unseen plate appearances from 2015-2025 (2020 left out).
- **Part B** used pitch data: fitted on 2024, checked on 2025, and confirmed on the 2026 season, which no BT study had used.

Two numbers per fact kind. The **carry rate** is how much of the fact's face value shows up afterwards (1 = all of it, 0 = none). The **gap** is the difference in what actually happened between the tenth of plate appearances where the fact was most favourable to the hitter and the tenth where it was least, in points of wOBA (a batting measure on the scale of on-base percentage; the league platoon advantage in this data is about 20 points for right-handed batters and 40 for left-handed).

| Fact kind | Carry rate | Gap, unseen data | Verdict |
| --------- | ---------- | ---------------- | ------- |
| Batter-vs-pitcher history (10+ meetings) | 0.02 (0.01, 0.04) | 5 points (0, 9) | **Describe only.** A hitter 137 points better than expected against a pitcher (a typical "owns him" line) should be expected to be about 3 points better |
| Batter's last 25 plate appearances | 0.01 (0.00, 0.02) | 3 points (−1, 6) | **Describe only.** A hot week carries 1% |
| Batter's last 100 plate appearances | −0.02 (−0.03, 0.00) | −2 points (−6, 3) | **Describe only** |
| Pitcher's last 50 batters | 0.02 (0.00, 0.03) | 3 points (−1, 7) | **Describe only** |
| Pitcher's last 150 batters | 0.05 (0.02, 0.07) | 7 points (3, 11) | Real but small, and gone against a tougher baseline (2 points) |
| Batter in high leverage ("clutch") | −0.01 (−0.08, 0.07) | 6 points (−2, 13) | **Describe only** |
| Batter with runners in scoring position | 0.06 as a true split (0.00, 0.12) | 12 points, then −2 against a tougher baseline | **Describe only** |
| Batter at home, or away | 0.06 as a true split | 15 to 19 points, then −4 to +3 against a tougher baseline | **Describe only** (what carried was the park and the player being better than his line) |
| Batter's own platoon split | 0.03 to 0.08 as a true split | 15 to 20 points, then −4 to +10 | Weak. Use the league's platoon effect, not his own split |
| **Pitcher's own platoon split** | **0.12 to 0.16** as a true split | **20 to 24 points; 15 to 20 against a tougher baseline** | **Expect.** Real, and survives |
| **Times through the order** (league) | n/a | **13 points on the 2nd look, 21 on the 3rd** (19, 24) | **Expect.** The strongest fact here |
| Starter's own third-time-through history | 0.02 to 0.06 | 3 points (−7, 13) | **Describe only.** The penalty is the league's, not his |
| Visiting batter's history at this park | 0.04 (0.02, 0.06) | 4 points (−1, 9) | **Describe only** |
PART_B_ROWS

Brackets are 95% intervals from a bootstrap over game days.

**What it means for callouts.** The facts fans are shown most often (history against this pitcher, hot streaks, clutch splits) carry between 0 and 5% of their face value. They are true as history and nearly empty as a reason to expect anything. The facts that do carry are less glamorous: the third time through the order, the pitcher's own platoon split, and (Part B) PART_B_SENTENCE That is the first version of the trust-label table proposed in `PLAN.md` section 9 and `proposals/P04`.

## Method

**Outcome.** wOBA of the plate appearance with fixed weights (walk 0.69, hit by pitch 0.72, single 0.89, double 1.27, triple 1.62, home run 2.10; outs 0). Intentional walks, sacrifice bunts and catcher's interference are dropped.

**The competitor (baseline).** Expected wOBA from: the batter's wOBA this season before today plus last season at weight 0.6, shrunk toward last season's league mean; the same for the pitcher; the four handedness cells; home or away. Shrinkage constants were chosen on fit seasons (Part A: 100 plate appearances for batters, 300 for pitchers). On unseen data the baseline cuts squared error from 0.27628 (league mean only) to 0.27515. That is small in absolute terms because one plate appearance is mostly chance; it is the honest scale every fact is measured on.

**Features.** Each fact is the player's earlier outcomes minus the baseline, summed over earlier days only (same-day rows never count), divided by (count + k), with k chosen on fit seasons. The raw version (no shrinkage, minimum sample) is used for the carry rate. "As a true split" means his result in that situation minus his result in the other situations, so that a player the baseline simply under-rates is not counted as having a split (added after pre-registration; see departures).

**The tougher baseline (the adversarial self-check).** After the first run, every "personal split" passed. A simpler explanation was available: the registered baseline remembers only two seasons and knows no parks, so any long-memory feature picks up players it under-rates. The check gives the baseline career memory for batter and pitcher and a park term, rebuilds every fact from the new residuals and re-scores. Runners-in-scoring-position, home and away, and most of the batter platoon split disappear. The pitcher's platoon split and times through the order survive. Both runs are in `results/part_a.csv`.

**Multiple comparisons.** Benjamini-Hochberg at 10% across the gap tests, within each baseline. Under the registered baseline 11 of 17 pass; under the tougher one, 6 (four of them the pitcher platoon and times-through-the-order rows).

## Part A details

- 5,019,958 plate appearances, 1998-2025; 1998 is history only. Fit 2,945,265; held out 1,823,138.
- Batter-vs-pitcher: 218,837 unseen plate appearances between pairs with at least 10 earlier meetings. Carry 0.021 (0.005, 0.039). With 20+ meetings 0.030 (−0.013, 0.069); with 30+, 0.059 (−0.016, 0.134). More history helps slowly; even at 30 meetings the fact is worth about 6% of face value, and the interval includes zero.
- Streaks: under the tougher baseline the last-100 feature turns slightly negative (carry −0.04; −0.06, −0.02). The baseline already counts his season to date, so a hot stretch is, if anything, over-counted. This is regression to the mean, not a cold-streak prediction.
- Times through the order: starters only; second look 13.0 points (10.7, 15.1), third or later 21.4 (18.7, 24.0) against the first look, after the baseline. A starter's own history of third-look results adds nothing.
- Pitcher platoon split: per unit of raw split, 0.15 against left-handed batters (0.11, 0.19) and 0.13 against right-handed (0.10, 0.15), as a true split.

PART_B_DETAILS

## Departures from the pre-registration

1. The strikeout outcome (secondary, exploratory) was not run.
2. The "true split" rows and the tougher baseline were added after the first run. They make the verdicts stricter, not looser.
3. The lift statistic was changed after the first run to compare against an intercept-only model, so that a level shift (for example, third-look plate appearances being worse on average) is not counted as the feature's lift.
4. Part B's carry rate for the pitch-type matchup is in converted units (runs per pitch to wOBA per plate appearance, using 3.9 pitches per plate appearance and 1.2 wOBA points per run point); treat it as approximate.

## Threats

- **The baseline is simple.** A better projection would shrink every row further. The tougher-baseline run shows the direction: most personal splits were the baseline's error, not the player's trait.
- **Selection.** Managers bench hitters with bad histories against a pitcher and pull pitchers before a third look when they can. The survivors are the ones their managers trusted, which pushes these effects toward zero. For a callout this is the right population: the fact is shown about players who are in the game.
- **One adversary.** The self-check here was written by the same agent that ran the test. An independent rebuild from raw data is still owed before any row is treated as grade A.
- **Era.** Part A's held-out window spans the shift limits, the pitch clock and the universal DH. The two surviving effects were not re-cut by era here.

## Next

- An independent adversary rebuilds the table from raw Retrosheet.
- Era cuts for the two `expect` rows (2023-2025 alone).
- Extend the kinds: count leverage, catcher, umpire zone, defensive alignment, day or night.
- Freeze the table in March 2027 and score it on the 2027 season.
