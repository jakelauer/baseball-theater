# Round 2, lens: learning and information inside one game

Slug: `learning`. This lens extends C06. C06 found that a pitch type a hitter has not yet seen tonight gets about 6 more whiffs per 100 swings.

**How the probes were run**

- Data: Statcast 2023 and 2024 only (`$PITCH`), regular season. No 2025 or 2026 values were read. Retrosheet was not used.
- Each script ran on one core, in under 10 seconds, on 20 columns.
- Scripts are in `poc/analytics-team/round2/scratch/learning/` (`lib.py`, `p1` to `p8`).
- About 85 regression specifications were run in total across the eight ideas. The count per idea is given in each section.

**Terms, defined once**

- **Look**: one pitch of a given kind that this pitcher threw to this hitter in an *earlier* plate appearance tonight. Pitches earlier in the current plate appearance never count.
- **First look**: a pitch of a kind with zero looks.
- **Unit**: the first pitch of its type inside the current plate appearance, in the hitter's second or third trip against this pitcher.
- **Type**: seven labels. Four-seamer, sinker, cutter, slider (with sweeper and slurve), curve (with knuckle curve), changeup, splitter.
- **Cell**: pitcher-game by type by batter side by count. Every comparison is made inside a cell, so "this pitch is sharp tonight" cancels out.
- **Whiff points**: swings and misses per 100 swings.
- **Interval**: 95%, from resampling whole games 300 times, seed fixed.
- **Neighbour placebo**: the same measure built from the looks of the hitter one lineup spot earlier. It shares the pitcher's choices and the night, but not this hitter's eyes.

**The one-line picture from all eight probes.** Hitters learn a *label from this pitcher*. They do not learn a location, a speed, a shape, a sister pitch, or the same label from the next pitcher. And the first thing they do with a new pitch is watch it go by.

C06 replicated on both seasons with the finer types. Against a first look, one earlier look costs the pitch 3 whiff points, two cost 4 to 5, and five or more cost 7. The 2023 values are -3.1, -4.1, -4.3, -6.8. The 2024 values are -2.8, -4.7, -4.3, -7.1.

**A prior-art warning for C06 itself.** Down on the Farm published "How Variety and Repetition Impact…" by Maxfield Lane and Owen Riley on 6 March 2025. The visible part says batters improve with repeated looks at the same pitch within a game, and that novelty matters most for changeups and breaking balls. The rest is behind a paywall, so I could not see the method or the numbers `[read: https://downonthefarm.substack.com/p/how-variety-and-repetition-impact (search-result summary)]`. The lead should treat the whiff side of C06 as possibly published in part.

---

## 1. First look at a spot

**Claim.** A hitter who has not yet seen a pitch in this part of the zone tonight swings through it more often, beyond having seen the pitch type.

**Metric.** Looks in the same quadrant (up or down, inside or away, relative to the hitter). Outcome: whiff points. The location quadrant is added to the cell. A second variant uses three height bands.

**Best alternative.** C06's pitch-type looks, entered in the same model.

**Prior art.** I found no study of location exposure within a game. The search returned only work on the third-time penalty: Brill, Deshpande and Wyner, the SABR "Do Batters Learn During a Game?" pieces, and Baseball Prospectus on exertion `[read: https://arxiv.org/pdf/2210.06724v1, https://sabr.org/journal/article/do-batters-learn-during-a-game/, https://baseballprospectus.com/news/article/64243/the-fourth-time-through-and-exertion-levels (search-result summaries)]`.

**Probe.** About 68,600 swings per season, of which 21,300 were first looks at the quadrant. 16 specifications.

| Test | 2023 | 2024 |
|---|---|---|
| First look at quadrant against 3 or more looks | +2.0 [-4.2, +7.8] | +2.3 [-3.8, +8.2] |
| Whiff points per log unit of quadrant looks | +0.7 [-1.8, +3.5] | +1.9 [-0.2, +4.1] |
| Pitch-type looks, same model | -4.9 [-8.0, -2.1] | -5.9 [-8.7, -3.4] |
| Height bands instead of quadrants | +1.0 [-1.6, +3.3] | -1.5 [-4.0, +1.0] |

Reliability: the sign of the location term flips between seasons and between variants. The type term holds in both.

**Trap check.** Pitcher adaptivity would push the location term negative. It is not negative, so there is nothing for the trap to have faked. Swing rate does rise with quadrant looks (+2.2 and +1.6), but it rises just as much with looks at *other* quadrants (+1.9 and +1.1). That is general exposure, not the spot.

**Judge plan.** None. The 2026 columns exist, but the location scale differs by source.

**Rating: DEAD.** Hitters learn the pitch, not the spot.

---

## 2. Faster, or stranger, than anything he has seen tonight

**Claim.** A fastball harder than every pitch this hitter has seen from this pitcher tonight gets extra whiffs. More generally, a pitch far in speed and movement from every pitch he has seen gets extra whiffs, even when its label is not new.

**Metric.** Two measures.
- Speed gap: this fastball's speed minus the fastest pitch he saw in earlier trips.
- Novelty: straight-line distance, in miles per hour and inches of movement, to the nearest pitch he saw in earlier trips.

The pitch's own speed is controlled in both.

**Best alternative.** C06's label looks. Also Baseball Prospectus's Surprise Factor, which scores how unexpected a pitch's movement is given the pitcher's whole arsenal.

**Prior art.** Surprise Factor is published, but it is built from the pitcher's arsenal, not from what this hitter has seen tonight `[read: https://www.baseballprospectus.com/news/article/103983/the-realities-of-surprise-factor/ (search-result summary)]`. The Down on the Farm piece lists "how velocity's advantage fades within plate appearances", which is the within-at-bat version `[read: search-result summary]`. I found nothing on nearest-seen-pitch distance.

**Probe.** About 106,000 swings per season. 8 specifications.

| Test | 2023 | 2024 |
|---|---|---|
| Whiff points per mph above the fastest seen | +0.3 [-0.5, +1.1] | +0.2 [-0.5, +0.8] |
| New fastest by half a mph or more (22% of fastballs) | +0.5 [-1.7, +2.4] | +0.8 [-1.3, +3.0] |
| Whiff points per log unit of novelty | +0.6 [-0.6, +1.8] | +0.1 [-1.3, +1.3] |
| Same, neighbour placebo | +0.8 [-0.1, +1.6] | +0.0 [-1.0, +0.9] |
| Novelty among pitches whose label he has seen | -0.7 [-2.4, +1.0] | +1.0 [-0.7, +2.6] |

**Trap check.** The placebo is as big as the measure. Whatever small positive number there is belongs to the pitcher and the night, not to the hitter's memory.

**Judge plan.** None.

**Rating: DEAD.** Learning is by label. A harder or odder version of a pitch he has seen is not a new pitch to him.

---

## 3. The same opening

**Claim.** Pitchers avoid starting a hitter the same way twice. When they do repeat the first pitch of the last plate appearance, the hitter is ready for it.

**Metric.** First pitches of the second and third trips. "Same" means the type matches the first pitch of his previous plate appearance. Outcomes: swing rate, and whiff points. Total looks at the type are controlled, so this isolates the opener.

**Best alternative.** Type looks alone (C06), and the pitcher's first-pitch mix.

**Prior art.** Partly published. A Baseball Prospectus piece found pitchers repeat the earlier first-pitch type 36.4% of the time after a strike and 35.4% after a non-strike `[read: https://www.baseballprospectus.com/?p=28770 (search-result summary)]`. FanGraphs has "Which Pitchers Are Doubling Up to Start an At-Bat?", which is about pitches inside one plate appearance `[read: https://blogs.fangraphs.com/which-pitchers-are-doubling-up-to-start-an-at-bat (title only)]`. I did not find the hitter's response studied.

**Probe.** About 56,500 openers per season. 12 specifications.

- Pitchers repeat the opener 33.3% (2023) and 32.3% (2024) of the time.
- They match the *neighbour's* earlier opener 31.7% and 30.9% of the time.
- The gap is +1.7 points [+1.1, +2.2] and +1.4 points [+0.9, +1.9]. So pitchers repeat slightly *more* than their mix predicts. That is a per-hitter plan, not avoidance.
- Hitter's swing rate on a repeated opener: +0.7 [-0.5, +2.2] and -0.6 [-2.0, +0.7].
- Whiff points on a repeated opener: -1.6 [-4.1, +1.0] and -2.0 [-4.6, +1.1].

**Trap check.** One variant showed a large gap: hitters who swung at the last opener seemed to swing 11 points less at a repeat. It was an artefact. A hitter who put the first pitch in play has seen exactly one pitch, and the smooth exposure control fits that case badly. With cells built on the exact number of looks, the gap is +0.9 [-2.6, +4.2].

**Judge plan.** None.

**Rating: DEAD.** The pitcher side is published and tiny. The hitter side is null.

---

## 4. Swinging teaches, watching barely does

**Claim.** A look the hitter swung at takes more whiffs off the pitch later than a look he took. The lesson comes from timing the pitch, not from seeing it.

**Metric.** Split the looks at a type into swung-at looks and taken looks. Enter both, as logs, in the C06 whiff model. The test is the gap between the two slopes.

**Best alternative.** C06's single count of looks, which treats every look the same.

**Prior art.** None found. A search for swing-versus-take learning returned only first-pitch strategy pieces. One FanGraphs fantasy piece asserts hitters learn from pitches they take, with no measurement `[read: https://fantasy.fangraphs.com/first-pitch-swingers-and-takers (search-result summary)]`. The paywalled Down on the Farm piece may cover it; I could not check.

**Probe.** About 130,000 swings over two seasons. 9 specifications.

| Test | Result |
|---|---|
| Swung-at looks, whiff points per log unit, pooled | -4.2 [-5.4, -3.0] |
| Taken looks, pooled | -1.4 [-2.4, -0.2] |
| Half the gap between them, pooled | -1.4 [-2.3, -0.5] |
| Same, 2023 / 2024 | -1.1 [-2.3, -0.0] / -1.5 [-2.6, -0.2] |
| Same, odd games / even games | -0.9 [-2.1, +0.3] / -2.0 [-3.4, -0.7] |
| Exactly one earlier look: he swung at it against he took it (35,584 swings) | -4.9 [-9.1, -1.1] |
| Placebo: swung-at looks at *other* types | +0.2 [-1.1, +1.2] |
| Placebo: taken looks at other types | +0.9 [-0.1, +1.8] |

Reliability: the sign holds in both seasons and both halves. One half's interval touches zero.

**Trap check.** The likely fake is the hitter's night: a hitter seeing the ball well swings, makes contact, and keeps making contact. Three things argue against it.
- The other-type placebo shares that confound and is null.
- Earlier *whiffs* on the type do not predict more whiffs later: -0.7 [-3.6, +2.8] and -2.2 [-5.3, +0.8]. A good-night story predicts a positive number there.
- The hitter's season whiff rate against the type and his season swing rate are controlled.

Pitchers feeding a pitch to a hitter who missed it would push the swung-at slope *up*, against the finding. One trap is left open: the hitter chose to swing, so he may have recognised the pitch already.

**Judge plan.** 2026 has every column needed (`ptype`, `cls`, ids, counts). No zone, no bat tracking, no run value. The pass mark would be half-gap at or below -0.7 with the interval excluding zero. One season gives a half-width of about 1.2, so power is roughly 60% if the truth is -1.4. Say that in the pre-registration. The batter-skill control must come from earlier days only; the probe used other games in the same season.

**Rating: MAYBE**, leaning promising. New, mechanistic, with a built-in placebo. Power is the weak point.

---

## 5. Does the lesson transfer?

**Claim.** Having seen the slider makes the curve less new. Having seen the starter's slider makes the reliever's slider less new.

**Metric.** Two transfer tests in the C06 model.
- Sister looks: looks at the other types in the same family (fastballs, breaking, offspeed).
- Earlier-pitcher looks: in a hitter's first trip against a later pitcher, pitches of the same label he saw from earlier pitchers tonight.

**Best alternative.** C06 with the three coarse families, which assumes full transfer inside a family.

**Prior art.** None found for either test. The Down on the Farm piece notes that two different breaking balls let a pitcher show each one less often, which assumes no transfer but does not test it in the visible part `[read: search-result summary]`.

**Probe.** 8 specifications.

| Test | 2023 | 2024 |
|---|---|---|
| Own-type looks, whiff points per log unit | -3.3 [-4.8, -1.7] | -3.6 [-5.1, -1.9] |
| Sister-type looks | -0.6 [-3.0, +1.7] | +0.3 [-1.6, +2.1] |
| Same label from earlier pitchers (about 53,000 swings) | -1.0 [-3.7, +2.0] | -1.5 [-4.2, +1.2] |
| Never saw this label tonight, against saw it | -3.3 [-7.9, +1.1] | +3.2 [-0.8, +7.2] |

**Trap check.** The sister test sits inside the same cells as the own-type test, so adaptivity hits both alike. Only own-type moves. The earlier-pitcher test is weak: every hitter faced the same starter, so there is little variation, and the interval is nearly 3 points wide each way.

**Judge plan.** Not worth a judge slot. The practical result goes into C06's build: use fine types, not families.

**Rating: DEAD as a measure.** Useful as a design note. Transfer to a sister pitch is nil. Transfer across pitchers cannot be told from zero.

---

## 6. Fast learners

**Claim.** Some hitters lose the first-look handicap quicker than others, and that is a stable skill.

**Metric.** Per hitter: whiff rate on first looks minus whiff rate after two or more looks, each measured against his own usual rate versus that type. A second trait does the same for swings at pitches in the zone (idea 8).

**Best alternative.** The hitter's plain whiff rate and swing rate.

**Prior art.** None found for a per-hitter in-game learning rate. The first pass already showed most per-hitter split stats do not carry forward `[read: poc/analytics-team/COMMON.md]`.

**Probe.** Two seasons pooled, games split odd and even. 6 specifications.

| Trait | Hitters | Split-half r |
|---|---|---|
| Whiff learning, 20 or more swings per arm per half | 332 | +0.07 [-0.07, +0.17] |
| Whiff learning, 40 or more | 155 | +0.07 [-0.08, +0.21] |
| Whiff learning, 2023 against 2024 | 129 | +0.12 |
| First-look take, 20 or more | 341 | +0.01 [-0.11, +0.13] |
| First-look take, 40 or more | 162 | -0.00 [-0.19, +0.17] |
| First-look take, 2023 against 2024 | 134 | -0.05 |

The spread across hitters is 7 to 10 points. Sampling noise alone at 40 swings is about 9 points.

**Trap check.** This is the "measure is noise" trap, and it applies in full. A season gives a regular about 100 first-look swings. That is too few to see a trait of a few points.

**Judge plan.** None.

**Rating: DEAD.** The first-look effect is real for the league and invisible for one hitter. Never print a "fast learner" leaderboard.

---

## 7. The reserve: what a starter still has not shown

**Claim.** Starters differ in how much of their arsenal a hitter has still not seen when he comes up again. Starters who hold more back lose fewer whiffs later in the game.

**Metric.** Reserve: the share of a starter's second- and third-trip pitches that are first looks for that hitter. To dodge the adaptivity trap, the reserve is measured in odd-numbered games and the outcome in even-numbered games. Outcome: his whiff rate in trips two and three minus trip one.

**Best alternative.** Fastball share, from Lichtman's 2013 finding that fastball-heavy starters lose most the third time through `[read: https://sabr.org/latest/lichtman-pitch-types-and-the-times-through-the-order-penalty/, cited in screen/C06.md]`. Also the count of pitch types thrown at least 10% of the time.

**Prior art.** Lichtman covers the repertoire angle. Baseball Prospectus's arsenal metrics rest on the idea that more pitches means less familiarity `[read: https://www.baseballprospectus.com/news/article/102684/brass-tacks-new-understandings-with-arsenal-scores (search-result summary)]`. A per-hitter count of what is still unseen looks new.

**Probe.** 168 starter-seasons with 300 or more late pitches in each half. 5 specifications.

| Quantity | Value |
|---|---|
| Reserve, mean and spread | 0.29, standard deviation 0.05 |
| Split-half reliability of reserve | +0.85 [+0.81, +0.89] |
| Split-half reliability of the late whiff drop | +0.04 [-0.12, +0.19] |
| Reserve in one half against whiff drop in the other | -0.04 [-0.19, +0.13] |
| Fastball share against whiff drop | +0.13 [-0.02, +0.26] |
| Number of types against whiff drop | 0.00 [-0.15, +0.14] |

Reserve correlates +0.63 with the number of types.

**Trap check.** The trap here is power. The outcome, a starter's own late whiff drop, has no reliability at half a season. Nothing can predict it, the published alternative included.

**Judge plan.** None as a predictor.

**Rating: DEAD as an explanation, alive as a description.** The reserve is a stable habit of a starter and can be shown ("he has shown this hitter two of his five pitches"). The value of hiding a pitch has to be measured inside games, pitch by pitch, as C06 and idea 8 do.

---

## 8. The free strike: hitters watch a new pitch go by

**Claim.** The first time a hitter sees a pitch type from this pitcher tonight, he is far more likely to take it, even over the middle. Each look after that raises his appetite for it. So a pitch held back is worth a strike without contact.

**Metric.** Swing rate on pitches inside a fixed box: within 0.83 feet of the centre line and between 1.6 and 3.4 feet high. The box does not use the listed zone or the umpire. First look against already seen, inside the cell. Controls:
- other pitches seen tonight;
- trip;
- distance from the middle;
- the hitter's season swing rate;
- pitch count.

A second outcome, **strike without contact**, is a whiff or a take inside the box, per pitch.

**Best alternative.** Times through the order. A FanGraphs community post reports that swing rates rise each time a hitter faces the same pitcher, most at 0-0 `[read: https://community.fangraphs.com/attacking-the-first-pitch-strike/ (search-result summary)]`. A FanGraphs fantasy piece puts the first-pitch rise at about 1 point from the first to the second at-bat `[read: https://fantasy.fangraphs.com/first-pitch-swingers-and-takers (search-result summary)]`. Those are the published, generic versions. The test is whether looks at *this type* add to them.

**Prior art.** The generic rise in swing rate with trips is published, as above. I found no study that splits it by pitch type seen. The paywalled Down on the Farm piece is the main risk.

**Probe.** 136,946 in-box pitches over two seasons, of which 38,001 were first looks. Raw swing rates: 60.0% on first looks, 63.7% otherwise. 22 specifications, all with the same sign.

| Test | Swing points, first look minus seen |
|---|---|
| Pooled | -7.8 [-9.4, -6.5] |
| 2023 / 2024 | -7.8 [-9.8, -5.8] / -7.8 [-9.9, -5.9] |
| Odd games / even games | -7.5 [-9.9, -5.3] / -8.1 [-10.1, -6.2] |
| Middle of the zone only | -8.7 [-11.1, -6.4] |
| First pitch of the plate appearance / later counts | -8.5 [-10.2, -7.0] / -5.0 [-7.5, -2.7] |
| Fastballs / secondary pitches | -8.3 [-10.6, -6.0] / -7.2 [-9.0, -5.4] |
| Adding his season swing rate at this type | -7.7 [-9.4, -6.5] |
| **Neighbour placebo** | +1.1 [-0.2, +2.6] |
| Longer hidden (third trip against second) | +0.2 [-2.7, +3.4] |

Dose curve, swing points against a first look: one look +5.1 [+3.7, +6.7], two looks +9.3 [+7.9, +11.0], three or more +13.5 [+11.6, +15.5].

Strike without contact, per pitch: +2.5 points [+1.7, +3.3] pooled. By season: +1.7 [+0.7, +2.7] and +2.9 [+1.9, +3.9]. Its neighbour placebo is -0.2 [-0.9, +0.6]. Its other-pitch term is -0.2 [-0.7, +0.5].

**Trap check.** The trap is pitcher adaptivity at the hitter level. A pitcher goes back to a pitch against the hitter who swung at it, so the "seen" group could be full of hitters who like that pitch. I bracketed it.
- First look against seen but never swung at tonight: -6.9 [-8.7, -4.6].
- First look against seen and swung at tonight: -8.2 [-10.1, -6.4].

Both bounds hold. The neighbour placebo, which carries the pitcher's timing and the night, is null.

One thing is not clean. Looks at *other* pitches also raise swing rate, by +5.3 points per log unit [+4.2, +6.5]. That is the published generic effect. The type-specific effect sits on top of it. The claim must say "beyond the general rise".

**Judge plan.** 2026 has the columns: `ptype`, `cls` (which separates called, ball, whiff, foul and in play), `px`, `pz`, ids and counts. It needs no bat tracking, no run value and no umpire.
- Use the fixed box, not `sz_top` and `sz_bot`, because the 2026 zone listing changed.
- Report the middle-of-zone version beside it. A plane shift between front-of-plate and mid-plate cannot move a pitch out of the middle.
- The challenge system could change take behaviour on the edges. The middle is immune.
- Pass mark: -4 swing points or lower, interval excluding zero, and the neighbour placebo interval inside ±3.
- One season's half-width is about 2 points, so power is high.

**Rating: PROMISING.**

---

## Top 2

**1. The free strike (idea 8).** It has the survivors' shape: inside a game, about what a hitter does, with a built-in placebo, and big.
- The effect is 8 swing points, four times its one-season interval.
- It is identical in both seasons and in both halves of the games.
- It has a clean dose curve: 5, 9, then 13 points.
- The placebo that shares the pitcher's choices and the night is null.
- Bracketing the adaptivity trap from both sides leaves 7 to 8 points.
- It needs only swing-or-take and a fixed box, so the 2026 zone change and the missing 2026 columns do not touch it.
- Its weak spot is prior art. The general rise in swing rate with trips is published, so the claim must be the type-specific part, and the lead should try to read the paywalled Down on the Farm piece.

**2. Swinging teaches, watching barely does (idea 4).** It turns C06 from a count into a mechanism.
- Swung-at looks cut later whiffs by 4.2 points per log unit, taken looks by 1.4.
- The single-look contrast is 4.9 points.
- The placebo with the same night confound, swung-at looks at other types, is null.
- The adaptivity trap pushes against the finding, not with it.
- It is judgeable on 2026 with labels and swing results alone.
- Its weak spots are power, about 60% in one season, and the hitter's own choice to swing.

**For the lead: what the dead ideas say together.** Ideas 1, 2 and 5 are a horse race over what a hitter learns, and the pitch label from this pitcher wins alone. That should set C06's build: fine types, per pitcher, no location or speed terms. Ideas 6 and 7 say the effect belongs on the pitch, not on a leaderboard. Neither a hitter's learning rate nor a starter's late whiff drop is measurable in a season.
