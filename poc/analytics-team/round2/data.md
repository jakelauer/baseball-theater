# Round 2, lens: maximising data, and data quality as signal

Eight ideas that come from data we drop or do not use yet. Each has a claim, a probe and one call. Six are DEAD, one is MAYBE and one is PROMISING. Two of the dead ones are still useful: they tell us which readings we can trust.

**Development data used:** Statcast 2023 and 2024 only. No 2025 or 2026 data was opened. Three sample game feeds were fetched from the Stats API at the polite rate (one schedule request, three feeds): a 2024 dome game, a 2024 outdoor game and a 2024 Triple-A game. Raw feeds stay in the git-ignored scratch folder.

**Scripts:** `poc/analytics-team/round2/scratch/data/`. Each runs from the worktree root on one core in under 10 seconds and under 1 GB.

## What our 2026 extract throws away

`poc/analytics/lib/fetch_statsapi_season.py` keeps a compact set of fields per pitch. The three sample feeds show what it drops. Counts are per game.

| Dropped | In the feed | Why it matters |
|---|---|---|
| Pitch clock times (`startTime`, `endTime`) | every pitch and event | pace, and time across a pause |
| Batter timeouts | 11 to 18 | idea 3 |
| Mound visits, step-offs, pickoff throws, disengagement count | 5–6 visits, 1–2 step-offs, 2–11 throws | pitcher-side pauses, a placebo for idea 3 |
| Substitutions (pinch hitter, defensive change, pitching change) | 9 to 14 | idea 6 needs them on 2026 |
| Challenge detail (`isOverturned`, `challengeTeamId`, review type) | kept only as true or false | idea 4, and C11's "original call" |
| Classifier confidence (`typeConfidence`) | every pitch | idea 7 |
| The nine-number pitch path (`x0…z0`, `vX0…vZ0`, `aX…aZ`), `plateTime`, `endSpeed`, spin direction | every pitch | drag, mid-plate height (NOTES), approach angle |
| Hit coordinates, hardness, fielded location | every batted ball | spray, already flagged in NOTES |
| Runners array (who moved, who fielded, who threw) | every play | steals, wild pitches, errors |
| Umpires (`ump=None` in the extract), weather, roof, attendance, first pitch time, delay minutes | once per game | C11 needs the umpire; weather is the alternative for any "tonight" claim |

Two smaller finds:

- The feed's strike-zone top changes pitch to pitch inside a plate appearance (55 of 75 plate appearances in one game). Savant flattens it to one number per plate appearance. See idea 5.
- Triple-A feeds carry the same tracking fields as MLB, plus pitch-level challenge records (`absChallenges`, and a review on the challenged pitch).

A full re-fetch of one season costs about 2.4 hours at the polite rate. One re-fetch that keeps everything in the table would serve ideas 3 and 6 and three leads from the screen (mid-plate height, the umpire, spray).

---

## 1. The camera in tonight's zone

- **Claim.** Part of "tonight's zone" (C11) is the tracking system, not the umpire. If the cameras read a quarter inch high tonight, both teams' pitchers will seem to release a little higher than their norm, and the called zone will seem to sit higher.
- **Metric.** The game's release-height offset: each pitcher's release height against his own norm from other games, averaged over the game. Then the game's zone shift: called-strike surplus at the top edge minus the bottom edge.
- **Best alternative.** C11 as it stands: early innings forecast late calls, credited to the umpire and the park.
- **Prior art.** Per-home-stand location bias up to three inches was documented for the radar era, 2015 to 2017 [read: https://tht.fangraphs.com/the-lurking-error-in-statcast-pitch-data/]. I found nothing public on game-level offsets for the camera era (2020 on).
- **Probe (2024, 2,423 games).**
  - Park level: release-height offsets differ by park (spread 0.059 feet, about 0.7 inch; home and away pitchers agree, r = 0.58). Mounds differ, so this is not proof of camera error.
  - Game level, within park: home and away pitchers agree only weakly, r = 0.16 (0.12 to 0.20). The shared swing is 0.021 feet, a quarter inch.
  - Zone shift against release offset, within park, 1,189 games: −0.20 per foot (−0.37 to −0.02). That is the wrong sign, and at a quarter inch it moves the call rate by under 0.5 points.
  - Early-to-late repeat of the zone shift within park: r = 0.202. After removing the release offset: 0.201.
- **Trap check.** The night (NOTES): the two placebos behave. Zone size against release height: +0.09 (−0.09 to +0.28). Zone shift against sideways release offset: −0.01 (−0.11 to +0.07).
- **Judge plan.** None. The 2026 extract has no release point anyway.
- **Rating: DEAD.** Useful negative: C11's tonight's-zone signal is not a camera artefact. Variants tried: 4.

## 2. His number or the room's number

- **Claim.** A pitcher's reading tonight against his own norm (speed, ride, spin) is partly shared with the other team's pitchers. If the shared part is camera drift, only his own part should predict his whiffs. Subtracting the other dugout would then sharpen "velocity tonight", a measure the first pass confirmed. This is the calibration lead from C13.
- **Metric.** For four-seam fastballs: his game mean minus his other-game norm, split into "shared" (the other team's pitchers' same number tonight) and "own" (his minus theirs).
- **Best alternative.** The raw reading against his own norm, as used today.
- **Prior art.** Game-to-game drag swings in a dome, cause unknown, calibration named as a suspect [read: https://blogs.fangraphs.com/exploring-the-variation-in-the-drag-coefficient-of-the-baseball]. Bat speed rises about 0.2 mph per 10 °F [read: https://blogs.fangraphs.com/a-lukewarm-take-on-ice-cold-bats]. I found no public split of a pitcher's nightly reading into shared and own parts.
- **Probe (2024: 2,546 pitcher-games; 2023: 2,569).** Whiff points per 100 swings, per unit, game bootstrap:

| Reading | Shared share of variance, 2024 / 2023 | Own part, 2024 | Shared part, 2024 | Own, 2023 | Shared, 2023 |
|---|---|---|---|---|---|
| Speed (per mph) | 5% / 7% | +1.56 (1.01 to 2.10) | +1.14 (0.37 to 2.12) | +2.34 | +1.33 (0.56 to 2.18) |
| Ride (per inch) | 17% / 18% | +0.84 (0.40 to 1.26) | +0.54 (0.06 to 1.06) | +0.74 | +0.42 (−0.09 to 0.92) |
| Spin (per 100 rpm) | 9% / 11% | +2.5 (1.6 to 3.4) | +1.4 (0.1 to 2.6) | +2.0 | +0.9 (−0.1 to 1.9) |
| Drag | 25% / 28% | no effect | no effect | no effect | no effect |

  - The shared part predicts whiffs at about 60% of the own part's rate. The shared number is measured with more noise, which alone pulls its slope down. So the shared part looks like real speed and real movement (air, heat), not camera error.
  - Carry-forward to his next outing: raw reading r = 0.067, own part 0.056. The correction makes it worse.
  - Shared drag is strongly repeatable (home against away, r = 0.68 within park) but is unrelated to shared speed (r = −0.02) and predicts no whiffs.
  - In the one full-time dome the evidence that drag is shared is mixed: r = 0.43 on team means (74 games), about 0 at pitcher level (52 to 64 pitcher-games).
- **Trap check.** The night (NOTES): this probe is the night placebo. It says the night's part is real and small.
- **Judge plan.** None needed.
- **Rating: DEAD** as a new measure. It leaves a rule: do not subtract the room. Ride is the reading with the largest shared share (about a sixth). Drag stays an internal monitor only, as C13 said. Variants tried: 5 readings, 2 seasons.

## 3. The batter's one timeout

- **Claim.** A batter gets one timeout per plate appearance. He spends it when he is in trouble, and the pause helps him: the two-strike pitch after his timeout gets fewer whiffs than the same batter's other two-strike pitches.
- **Metric.** Whiffs per swing and strikeouts per plate appearance on the pitch after a batter timeout, against the same batter's two-strike pitches at the same count with no timeout.
- **Best alternative.** Count, pitcher and batter alone (the standard count-based expectation).
- **Prior art.** Retrosheet's work on time between pitches covers intervals, not timeouts [read: https://www.retrosheet.org/Research/SmithD/Time%20Between%20Pitches.pdf]. A FanGraphs piece argues the timeout matters but measures nothing [read: https://blogs.fangraphs.com/hitters-are-losing-more-long-plate-appearances]. I found no outcome study.
- **Probe (3 sample feeds only; Statcast has no timeout events).**
  - 45 timeouts in 3 games. 38 of them (84%) came with two strikes.
  - The pitch before the timeout was a strike or foul 39 times of 44.
  - Two-strike pitch after a timeout (38): whiff 11%, ball 47%. Other two-strike pitches (247): whiff 18%, ball 35%. The direction fits the claim. At this size it is not evidence.
  - Seconds between pitches: 17.7 normally, 24.7 across a timeout.
  - No split-half number is possible from three games.
- **Trap check.** Selection (NOTES: pulls and adaptivity). Batters call time when rushed or beaten, so a naive comparison mixes the pause with the trouble. The design needs the pitcher's own pauses (step-off, mound visit) at the same count as the placebo, and a same-batter comparison.
- **Judge plan.** Power is fine: about 15 timeouts a game is about 36,000 a season, enough to see a 1-point whiff gap. But both development and judging need a re-fetch that keeps non-pitch events. Develop on 2023 and 2024 feeds, judge on 2026.
- **Rating: MAYBE.** New data, a person's choice, a built-in placebo. Unprobed at scale, and the selection trap is serious.

## 4. The umpire after he is overturned

- **Claim.** After a challenge overturns his call, the umpire shifts his zone for the rest of the game. After an upheld challenge he does not. Triple-A challenge games from 2023 to 2025 would be development data for the 2026 MLB season.
- **Metric.** Called-strike rate on edge takes after an overturned challenge, against after an upheld one, using challenged pitches that just missed or just caught the edge.
- **Best alternative.** The umpire's career zone plus tonight's early innings (C11).
- **Prior art.** Published, on the judge season itself. A September 2026 preprint used 8,447 MLB challenges from 2026 and found that umpires "temporarily adjusted subsequent decisions near the corrected boundary", and that players "left many overturnable calls unchallenged" [read: https://arxiv.org/abs/2609.25525]. Savant publishes challenge rate, overturn rate and expected overturn rate per player [read: https://baseballsavant.mlb.com/leaderboard/abs-challenges] [read: https://www.mlb.com/news/abs-challenge-system-statistical-breakdown-2025].
- **Probe (1 Triple-A feed).** The fields exist: three challenges, each with the challenging team and the result, and full tracking on all 284 pitches. The challenging player is not named; the batting or fielding side can be inferred.
- **Trap check.** Already published (ROUND2's first cause of death).
- **Judge plan.** None. The 2026 result is already public.
- **Rating: DEAD.** Kept from the probe: Triple-A feeds are a lawful, same-format source of tracking and challenge data that we do not use.

## 5. The two-strike crouch

- **Claim.** Hitters get lower with two strikes. The feed's per-pitch strike-zone top would show it, and a hitter who crouches more than his norm tonight would make more contact.
- **Metric.** Zone top with two strikes minus zone top earlier in the same plate appearance.
- **Best alternative.** Savant's two-strike bat speed and swing length change [read: https://www.mlb.com/amp/news/mlb-hitters-have-a-two-strike-approach-at-the-plate.html].
- **Prior art.** Bat-side two-strike changes are published, above. I found nothing on stance height by count.
- **Probe (2 MLB feeds, 131 plate appearances).**
  - Within a plate appearance the zone top wobbles by 0.4 inch. Top and bottom move together (r = 0.51), so it is a real per-pitch reading, not a typed-in constant.
  - With two strikes the top moves +0.2 inch (standard error 0.1), upward, and the bottom does not move.
  - The signal is half the size of the wobble, and has the opposite sign to the claim.
- **Trap check.** Noise at in-game sample sizes.
- **Judge plan.** None. From 2026 the zone is set from the hitter's measured height, so the field no longer reads his stance. Savant 2023 to 2025 has one value per plate appearance.
- **Rating: DEAD.**

## 6. Fast and blind: the pinch hitter's first trip

- **Claim.** A hitter who comes straight off the bench does not have a slow bat. He swings as fast as usual, or faster, and longer. He misses more. He does not chase more. A substitute who has already played the field shows none of this.
- **Metric.** Whiffs per 100 swings in the pinch hitter's first plate appearance, against his own norm in games he started (same pitcher hand, with the league effect of strikes, pitch class and in-zone removed), minus the same number for starters seeing that same pitcher for the first time that night.
- **Best alternative.** The published pinch-hitting penalty, a flat discount in overall results for anyone who pinch hits [memory: Tango, Lichtman and Dolphin, "The Book"]. It does not say where the loss comes from, and it does not separate bench-cold hitters from substitutes already in the game.
- **Prior art.** The penalty itself is old [memory]. A search for pinch hitters and bat speed found no measurement. A search for bat speed by trip through the game found only day-to-day fatigue work [read: https://blogs.fangraphs.com/dear-hitters-its-okay-to-take-a-break].
- **Probe.** A substitute is a batter whose first trip comes after his team's first nine. Intervals are game bootstraps.

| Measure, sub's first trip minus starters' first look at that pitcher | 2024 | 2023 |
|---|---|---|
| Whiffs per 100 swings | +3.0 (1.6 to 4.4), n = 2,988 | +2.5 (1.2 to 3.9), n = 3,069 |
| Chases per 100 pitches out of the zone | +0.1 (−1.2 to +1.4) | −0.9 (−2.0 to +0.3) |
| Bat speed, mph | +0.23 (0.07 to 0.42) | +0.55 (0.26 to 0.84), second half only |
| Swing length, feet | +0.05 (0.02 to 0.07) | +0.10 (0.06 to 0.14) |
| Exit speed on contact, mph | 0.0 (−1.5 to +1.5) | +0.1 (−1.4 to +1.6) |

  - Reliability: the whiff gap by half-season is +2.8, +3.2 (2024) and +1.8, +3.2 (2023). Four of four positive.
  - Dose test, whiffs per 100 swings:

| Who | 2024 | 2023 |
|---|---|---|
| Pinch hitter, first seen as a batter | +3.9 (2.3 to 5.4), n = 2,203 | +3.75 (2.3 to 5.1), n = 2,243 |
| Substitute who fielded first | +0.85 (−1.3 to +3.5), n = 785 | −0.7 (−2.8 to +1.5), n = 826 |
| Negative control: a starter's late first look at a reliever | +0.02 | +0.03 |

  - As a player trait it is noise: the bat speed gap has a player-level split-half r of 0.11 (43 players, 2024). This is a fact about the situation, not a skill.
  - The first table removes the league effect of strikes and pitch class. The dose table also removes in-zone against out-of-zone, and the result does not move.
- **Trap check.** Two were checked.
  - The first look (C06): a pinch hitter is seeing the pitcher for the first time. The control is restricted to starters also on their first look at that pitcher that night. The gap stays.
  - Selection of who pinch hits and against whom: each hitter is measured against his own norm against that pitcher hand, and the control faces the same pitcher in the same game.
  - Not yet checked: pitchers may locate differently to a pinch hitter within the zone (the dose test controls only in-zone against out-of-zone).
- **Judge plan.** The whiff and chase parts are judged on 2026: the extract has batter, pitcher, call and count, and the substitute rule needs only batting order. The dose split needs fielders or substitution events, which the 2026 extract lacks, so it needs the re-fetch. Bat speed and swing length are judged on 2025, because 2026 has no bat tracking. Pass marks: pinch hitter whiff gap at least +2 per 100 swings with the interval above zero; fielded-first gap below the pinch hitter gap; chase gap inside ±1.5.
- **Rating: PROMISING.** Variants tried: 3 control definitions, 6 outcomes, 2 seasons.

## 7. The tweener

- **Claim.** A pitch that sits between two of a pitcher's own pitch types fools hitters more than a crisp one. The feed's classifier confidence, which we drop, marks those pitches.
- **Metric.** Whiffs per 100 swings on tweeners against crisp pitches, inside the same pitcher, pitch type, zone and two-strike state. A tweener is a pitch whose labelled type has under 80% probability under the pitcher's own shapes (speed and two movement axes). This stands in for the dropped field and can be computed on 2026.
- **Best alternative.** Pitch-level stuff models, and Baseball Prospectus's pitch type probability [read: search summary of baseballprospectus.com pitch-classification work].
- **Prior art.** Arsenal overlap and pitch sub-types are published at pitcher level [read: https://sabr.org/journal/article/using-clustering-to-find-pitch-subtypes-and-effective-pairings/]. Within-pitcher tweeners against equally odd pitches: not found.
- **Probe (2024: 580,951 pitches, 460 pitchers; 2023: 597,824, 482).**
  - Tweeners are 2% of pitches. Most are sinker against four-seam, then cutter against slider.
  - Tweener minus crisp: +0.1 (−1.2 to +1.6) in 2024, +0.4 (−1.1 to +1.9) in 2023.
  - Against equally odd but clear pitches: −0.8 (−2.4 to +0.9) and −0.8 (−2.8 to +1.3).
  - Run value per 100 pitches: −0.19 (−0.87 to +0.45) and +0.36 (−0.35 to +1.09).
  - A pitcher's tweener share is very stable (split-half r = 0.98), but it is a trait of his arsenal, already covered by overlap measures.
- **Trap check.** Unequal comparison groups (NOTES): a tweener is also an odd pitch. The placebo, odd but clear against typical, gets +1.05 (0.68 to 1.44) and +0.54 (0.19 to 0.90) more whiffs. Oddness has a small effect. Ambiguity adds nothing.
- **Judge plan.** None.
- **Rating: DEAD.** A clean null in two seasons. Variants tried: 4.

## 8. The rushed reliever

- **Claim.** A reliever called in mid-inning has had less time to get loose. His first three fastballs are slower against his own norm than when he starts an inning, and the gap fades by his tenth pitch.
- **Metric.** First three fastballs against his own norm from other games, mid-inning entry minus clean entry, inside the same pitcher.
- **Best alternative.** Leverage. Pitchers throw harder with men on [read: search summary of Baseball Prospectus base-out velocity work].
- **Prior art.** Relievers are not wilder on their first batter [read: https://blogs.fangraphs.com/are-relievers-wilder-upon-entry]. The warm-up idea appears there only as a reader's guess. No direct test found.
- **Probe (15,275 reliever outings in 2024; 15,203 in 2023; 30% mid-inning).**
  - First three fastballs, mid minus clean: −0.06 mph (−0.10 to −0.02) and −0.08 (−0.12 to −0.04).
  - Fastballs 4 to 12: −0.07 and −0.09. The gap does not fade.
  - Every reliever gains about 0.3 mph from his first three fastballs to his next nine. That ramp is the same for both kinds of entry (difference −0.01, −0.04 to +0.02).
- **Trap check.** Leverage placebo, clean entries only, close game minus not: +0.02 (2024) and +0.07 (2023). Leverage adds a little speed, which could hide a warm-up loss. But in close games only, mid minus clean is still just −0.03 and −0.07.
- **Judge plan.** None.
- **Rating: DEAD.** The effect is under a tenth of a mph and is not shaped like a warm-up. The feed's clock times could measure true warm-up time, but there is nothing here to explain. Variants tried: 5.

---

## Top 2

1. **Idea 6, the pinch hitter is fast and blind.** It lives inside a game and is about what a person can do cold. It has a built-in placebo that already worked twice: substitutes who fielded first show nothing, and starters' late first looks show nothing. It dodges the first-look trap by matching on it, and the selection trap by using each hitter's own norm and the same pitcher. The effect, about 3 to 4 whiffs per 100 swings, held in four of four half-seasons, so one season can see it. The adversary's best attack is "the penalty is published". The answer is that the published number is a flat discount, and this says where it comes from (misses, not chases, not a slow bat) and who is exempt.
2. **Idea 3, the batter's one timeout.** It is the only idea here built on data nobody has studied, about 36,000 events a season that our extract discards. It is a choice a person makes under pressure, it clusters at two strikes, and the pitcher's own pauses give a placebo with the same confounding. It is unprobed at scale, and it could die to selection. It is worth the one re-fetch, because that same re-fetch also brings substitutions for idea 6, the umpire for C11, the pitch path for mid-plate height, and hit coordinates.
