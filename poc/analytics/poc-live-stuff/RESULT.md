# Today's stuff: a live read on the pitcher

Does how a pitcher looks today, and how he has done today, say how the rest of his outing goes?

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

Pre-registrations: `prereg/poc-live-stuff.md` (the stuff index, confirmed on 2026) and `prereg/poc-live-stuff-replication.md` (results so far today, replicated on Retrosheet). Code: `live_stuff.py`, `replicate_retrosheet.py`, `replicate_adversarial.py`. Tables: `results/`.

## Summary

Two questions, two answers.

**1. Results so far today (the box score).** Supported, on a large independent sample, and smaller than it first looks.

- Pre-registered replication, 690,287 unseen plate appearances (2015-2025) against pitchers who had already faced nine or more batters: the tenth of pitchers hit hardest so far that day went on to allow **36 points of wOBA more** than the tenth hit least (30, 41), beyond his season quality, batters faced, time through the order and role. The pre-registered placebo (the other team's pitchers in the same game, who share the park, weather and umpire) showed 5 points (−1, 11). It held under the tougher baseline (36). **It passed its pre-registration.**
- Then it was attacked (post hoc, each attack labelled as such):
  - Base state, outs and score explain about a third: with them the gap is **25 points** (19, 31). A pitcher who has been hit is more often pitching with men on.
  - His **previous outing** predicts nothing: 5 points (−2, 11). So it is about today, not about him lately.
  - "Oracle" controls (each pitcher's and batter's full-season level, leaving this game out) change nothing: 25 points. So it is not the baseline mis-rating players.
  - A **teammate placebo** (do the earlier pitchers on his own team predict a reliever's results against the same lineup?) at first looked almost as large (17 points), which would have meant "it is the lineup's day, not the pitcher's". That placebo was itself inflated by blowouts, when position players and mop-up arms pitch. In close games (within three runs) with established pitchers and every control: **his own results so far, 21 points (14, 29); teammates' results, 6 points (−2, 14).**
- Best reading: of a 21-point gap in clean conditions, about 6 is shared by everyone facing that lineup that day, and about **15 is the pitcher's own day**. The carry rate is about 0.04: a pitcher who has been 250 points of wOBA worse than expected through his first dozen batters should be expected to be about 10 points worse than his norm from here on.
- **It is the strikeouts, not the hits** (post hoc, `replicate_components.py`). Splitting his day into strikeouts, walks and damage on contact, in the clean cut: strikeouts so far today, measured against his own strikeout rate and each batter's, separate the top and bottom tenth by **17 points (11, 24)**; walks by 4 (−2, 10); damage on contact by 6 (−1, 13). The other side's strikeouts today (the umpire and weather placebo) show 3 (−4, 10). A pitcher who has given up five hits tells you almost nothing about the next batter. A pitcher who is not missing bats today tells you something.
- It is stable across eras (38 points in 2015-2019, 31 in 2021-2022, 33 in 2023-2025, before the state controls).

**2. Today's stuff (speed, whiffs, strikes, contact allowed, against his own norm).** Mixed, and the pre-registered headline **failed**.

- The pre-registered test was a five-part "stuff index" with weights fitted on 2024. On 2026 the gap between its top and bottom tenths was 7 points (−7, 24), and adding it did not reliably cut error (−65 parts per million; −255, +115). **Killed, as registered.** The 2024 fit put its weight on exit velocity allowed and whiffs and almost none on speed; on 2026 it was speed that carried. Five weights from one season was too many.
- The simple, single measures, pre-registered separately in the callout truth test, did hold on 2026: fastball speed today, 31 points between tenths (12, 47); whiff rate today, 23 points (6, 39).
- **Strikeouts so far today**, pre-registered for 2026 after being found on Retrosheet: **passed.** 24 points between tenths (6, 40), p 0.009; walks 13 (−4, 30); the other side's strikeouts (placebo) −4 (−23, 15). The same test gives 23 on 2024 and 25 on 2025.
- Results so far today (the box-score version) showed again on 2026: 18 points (4, 31), with the other side's placebo at −4 (−19, 12). That is its third data set.

**For the product.** A callout of the form "he has been hit hard today, and pitchers in that spot keep getting hit a little" is an `expect` fact with a small, honest size (about 10 points of wOBA at the extremes, in close games). "He got shelled last time out" is a `describe` fact. "His fastball is down a mile and a half from his norm" and "he has two strikeouts through twelve batters against a usual four" are `expect` facts on this evidence; a blended stuff score is not ready.

## 1. Results so far today

### Design (as pre-registered)

- Data: the callout truth test's Retrosheet table and baseline. Fit 1999-2014 (1,293,734 plate appearances with nine or more batters already faced), held out 2015-2025 without 2020 (690,287).
- Feature: the sum of (wOBA minus expectation) over his earlier plate appearances today, divided by (count + 10).
- Competitor: batters faced so far today, the look number for this batter, starter or reliever.
- Headline: top-tenth minus bottom-tenth outcome on held-out data, after the competitor.

### Result

| Check | Gap, points of wOBA (95% interval) | Carry rate |
| ----- | ---------------------------------- | ---------- |
| **Pre-registered headline**, registered baseline | **36.0 (30.3, 41.4)** | 0.068 (0.059, 0.077) |
| Pre-registered: tougher baseline (career memory, park) | 35.6 (29.7, 41.6) | 0.065 (0.056, 0.075) |
| Pre-registered placebo: the other side's results today | 4.9 (−1.2, 11.2) |  |
| Described: 9-13 batters faced so far / 14-18 / 19 or more | 31 / 33 / 48 |  |
| Described: first time through predicts later looks | 23.3 (16.9, 28.8) |  |
| Described: starters / relievers | 36.1 (30.3, 42.1) / 31.5 (0.1, 57.3) |  |
| *Post hoc:* plus base state, outs and score | 25.4 (19.4, 31.4) | 0.045 (0.035, 0.054) |
| *Post hoc:* bases empty only | 24.6 (17.3, 31.7) |  |
| *Post hoc:* feature from earlier same-side batters only / other-side only | 31.6 (25.0, 37.0) / 17.8 (11.1, 24.7) | 0.046 / 0.028 |
| *Post hoc:* his previous outing instead of today | 4.5 (−1.8, 10.5) | 0.009 (−0.002, 0.020) |
| *Post hoc:* oracle season levels for pitcher and batter, plus state | 25.3 (19.3, 31.3) | 0.045 (0.035, 0.054) |
| *Post hoc:* teammate placebo (earlier pitchers on his team, reliever's plate appearances), with state | 17.3 (11.0, 22.7) | 0.040 (0.028, 0.050) |
| *Post hoc:* **close games, established pitchers, all controls: own results** | **21.4 (14.0, 28.7)** | 0.040 (0.028, 0.052) |
| *Post hoc:* close games, established relievers, all controls: teammate placebo | 6.0 (−1.5, 14.0) | 0.025 (0.008, 0.044) |

**Which part of his day carries** (post hoc; close games, established pitchers, state and oracle controls; 528,050 unseen plate appearances):

| Part of his day so far | Effect per standard deviation, points of wOBA | Gap between tenths (95% interval) |
| ---------------------- | --------------------------------------------- | --------------------------------- |
| Strikeouts, against his own and the batters' rates | −6.0 | 17.4 (11.4, 24.1) |
| Walks and hit batters | +0.7 | 4.0 (−1.8, 10.4) |
| Damage on contact | +1.1 | 5.8 (−0.6, 12.6) |
| Placebo: the other side's strikeouts today |  | 3.2 (−3.7, 10.2) |

(The walks and contact gaps are from the version measured against league rates; the per-deviation effects are from the joint model with own norms.) The tenths differ by about 13 points of strikeout rate below expectation and 17 above.

In the top and bottom tenths the pitchers had been, on average, 258 points worse and 224 points better than expected so far that day.

### A model-free rebuild, and a trap

To check the harness had not manufactured the effect, the finding was rebuilt three times with separate code and no model at all: starters only, everything measured against the pitcher's own season average in his other starts (`plain_check.py`, `plain_check2.py`, `plain_check3.py`).

| Rebuild | Carry rate | Gap between tenths |
| ------- | ---------- | ------------------ |
| 1. First nine batters against batters 10-18, **only starts that lasted 18 batters** | 0.016 (0.007, 0.026) | n/a |
| 2. Every later batter as he comes; feature from all earlier batters today | 0.080 (0.069, 0.089) | 38.6 (32.1, 44.8) |
| 2. Same, feature from earlier innings only, first batter of an inning only | 0.089 (0.063, 0.110) | 39.5 (22.5, 51.0) |
| 3. **First nine → batters 10-18, any length of start, split-sample levels** | **0.030 (0.018, 0.042)** | **20.2 (10.3, 30.7)** |
| 3. Same, only starts that reached 18 batters | −0.005 (−0.017, 0.006) | 0.0 (−9.1, 8.7) |
| 3. First nine → batters 19 and later | 0.032 (0.019, 0.047) | 23.9 (13.3, 34.3) |
| 3. First nine's strikeouts short of his rate → batters 10-18, any length | 0.030 (0.017, 0.043) | 13.9 (6.4, 22.8) |

- Rebuild 1 nearly killed the finding. Its rule (the start must reach 18 batters) throws away the 8% of starts where the pitcher was pulled between batters 10 and 17, which are exactly the starts where a bad first nine was followed by more damage. Rebuild 3 shows it directly: the same data gives 0.030 with every start and −0.005 with only the long ones. **Conditioning on how long he lasted erases the effect.**
- Rebuild 2 is too high for a different reason: it subtracts the same noisy season level from both the feature and the outcome, which by itself creates a slope of about 0.02. It does show the effect is not a rally continuing within an inning (it is as large for the first batter of a later inning).
- Rebuild 3 fixes both (the feature and the outcome use different halves of his other starts) and is the cleanest number here: **a carry of about 3%, 20 points between tenths, from the first nine batters alone.** The harness, which uses everything so far today rather than only the first nine, gives 21 to 25 in comparable conditions. The two agree.

### What nearly went wrong

Four times in one afternoon. The first reading ("a pitcher's form today carries") was right in direction and too big by about 40%. The second reading, after the teammate placebo ("it is really the lineup's day") was wrong: that placebo had a blowout problem of its own. It took a third cut to separate them. Then a model-free rebuild said the effect was barely there, and that was a survivorship trap in the rebuild. This is the argument for the plan's adversary role in one example: each reading would have been written up as a finding by an analyst who stopped there.

### Why this may differ from what is published

From memory, published studies of pitchers "cruising" or "getting hit" through the early innings found little carry-over `[memory]`. This result does not contradict a small effect: a carry rate of 0.04 to 0.07 means 93 to 96% of what has happened so far today is noise. With 690,000 plate appearances a small effect is measurable; with a few thousand it is not. And a study that selects outings by how long they lasted will find nothing, as rebuild 1 did. Whether that explains any published result is a guess; nobody's study was re-read here.

## 2. Today's stuff

### The stuff index (pre-registered; failed)

- Plate appearances against a pitcher who has thrown at least 15 pitches today and has a norm from earlier days: 86,700 in 2024 (fit), 86,512 in 2025, 86,776 in 2026.
- Fitted effects per standard deviation of each feature, 2024, in points of wOBA: fastball speed −0.3, whiffs per swing −3.9, called strikes plus whiffs −1.5, balls +2.2, exit velocity allowed +4.4.

| Season | Stuff index, top minus bottom tenth | M1 against M0 error | Results so far today | Other side's results (placebo) | Fastball speed alone |
| ------ | ----------------------------------- | ------------------- | -------------------- | ------------------------------ | -------------------- |
| 2025 (not clean) | 14.8 (−0.3, 28.4) | −133 ppm (−293, +32) | 24.9 (9.9, 37.7) | −1.5 (−15.9, 17.9) | 10.3 (−4.2, 27.3) |
| **2026 (the test)** | **7.4 (−6.5, 23.7)** | **−65 ppm (−255, +115)** | 17.8 (3.7, 31.2) | −3.9 (−18.7, 11.9) | 25.0 (7.7, 39.8) |

Gaps are in points of wOBA, signed so that positive means hitters did better where the measure said the pitcher looked worse. Pass needed the 2026 index interval to exclude zero and M1 to beat M0. Neither happened.

**Why it failed, as far as this run can tell.** The index is a weighted sum whose weights came from one season. The single features are noisy within a game (a dozen swings, three or four balls in play), their fitted weights were unstable, and the one with the largest 2024 weight (exit velocity allowed, on about three batted balls) is mostly chance. The lesson for the machine is the pre-registration's own: one season is too little to fit five weights, and a simpler rule fixed in advance (speed alone, or strikeouts alone) would have passed.

### Strikeouts so far today (pre-registered for 2026; passed)

`prereg/poc-live-strikeouts.md`, `live_strikeouts.py`. Unit: plate appearances against a pitcher who has faced nine or more batters today. Feature: strikeouts so far minus what his own rate and each batter's rate predict, divided by (batters + 10). Competitor: batters faced, look, role, and both players' prior strikeout rates.

| Season | Strikeouts short of expectation | Walks above expectation | Placebo: other side's strikeouts short |
| ------ | ------------------------------- | ----------------------- | -------------------------------------- |
| 2024 (in sample) | 23.2 (8.7, 37.6) | 14.3 (−1.8, 33.4) | −12.7 (−29.9, 4.5) |
| 2025 (in sample) | 25.1 (8.1, 41.7) | 30.1 (12.9, 48.3) | 6.4 (−12.7, 27.1) |
| **2026 (the test)** | **23.6 (5.9, 39.9)**, p 0.009 | 12.8 (−4.4, 30.0) | −3.9 (−22.8, 14.8) |

The pre-registration said a true 17-point effect would pass about two times in three. It passed. Walks were significant in 2025 and not in 2024, 2026 or on Retrosheet; treat walks as unsettled rather than null.

## Departures from the pre-registrations

1. Stuff index: the two control models (the other side's results today; pitcher memory) were added after the 2025 run. They are reported beside M0 and M1 and do not change the pre-registered headline.
2. Replication: everything marked *post hoc* in the table was added after the pre-registered result was seen.

## Threats

- **Selection.** A pitcher who looks bad is pulled; the plate appearances that remain are the ones his manager allowed. This biases every number here toward zero.
- **The teammate placebo is not a clean control.** It compares starters (mostly) with relievers, and relievers are chosen by game state. The close-game cut reduces that; it does not remove it.
- **Post-hoc cuts.** Nine attacks were run. The pre-registered result did not need them to pass; they change its size and its reading, and they should be re-run by someone else.
- **Stuff features depend on the opposing lineup.** A lineup that swings and misses a lot raises today's whiff rate for any pitcher. The baseline knows each batter's overall quality but not his contact rate.

## Next

- An independent adversary rebuilds the replication from raw Retrosheet.
- Freeze "strikeouts so far today" and "fastball speed today" as they stand and score them on 2027.
- A stuff index with weights fitted on three seasons (2024-2026), frozen, for 2027: the fair second attempt.
- Freeze both features in March 2027 and score them on the 2027 season.
- The manager question (proposal P10): do managers already act on this, and does pulling a pitcher on these signs beat pulling him on pitch count?
