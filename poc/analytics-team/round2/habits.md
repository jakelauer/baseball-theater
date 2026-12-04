# Round 2, lens `habits`: what pitchers do right after something happens

Eight ideas about how a pitcher (and his catcher) react to an event inside a game. Each is framed like C04: a fact to describe, not an edge to sell.

## How the probes were run

- **Data:** Statcast 2023 and 2024 regular seasons only (`$PITCH`). No 2025 or 2026 file was opened for values. I read only the column names of one 2026 extract file to check what a judge would have.
- **Scripts:** `poc/analytics-team/round2/scratch/habits/` (`prep.py`, `lib.py`, `p1_walk.py` to `p8_steal.py`, `p3b_foul.py`, `p4b_grudge.py`, `extras.py`). Each runs on one core in under a minute, well under 1 GB.
- **"Norm":** the pitcher's own season rate for that batter side and count. It includes the game itself. Both arms of every comparison share it, so the contrast is fair, but a builder must use earlier days only.
- **Intervals:** 95%, from 300 bootstrap draws over games, seed 7.
- **Two reliability numbers per idea.** "Replicates" means the league effect in 2023 against 2024. "Split-half" means the correlation, across pitchers, between two random halves of each pitcher's own reactions. Split-half near zero means the reaction is a league habit, not a personal trait.
- **Pitch groups:** fastball (four-seam, sinker, cutter), breaking, off-speed, as in C04.
- **Variants tried:** about 30 cuts across the eight ideas. Every one is reported below; none was dropped.
- **Not probed, no dev data:** reactions to a mound visit (no visit events in Statcast; also FanGraphs already has "First Pitch After a Mound Visit" [read: https://blogs.fangraphs.com/first-pitch-after-a-mound-visit]) and to a lost challenge (2026 only, so there is nothing to develop on).

Summary table:

| # | Idea | Signal (2023 / 2024) | Rating |
|---|---|---|---|
| H1 | Strike after a walk | +1.6 / +2.1 zone points on the next first pitch | MAYBE |
| H2 | Off the inside after hitting a man | -1.8 / -2.5 points against walks, but zero against his own norm | DEAD |
| H3 | The loud foul | -6.4 / -6.3 points on repeating that pitch next | PROMISING |
| H4 | The grudge | -5.1 / -3.5 points aimed at the man who homered, on top of C04 | PROMISING |
| H5 | The one that got away | +0.4 / +0.8, wrong sign for a retreat | DEAD |
| H6 | After a teammate's error | speed 0.0 mph, zone and mix null | DEAD |
| H7 | The long sit | -0.41 / -0.43 mph on the first five pitches back | PROMISING |
| H8 | Burned once by a steal | +0.5 / -0.4 fastball points, null | DEAD |

---

## H1. Strike after a walk

**Claim.** Right after a walk, the first pitch to the next batter is more often in the zone than the pitcher's normal first pitch. He has just given away a base and wants a strike.

**Metric.** In-zone rate of the first pitch to the next batter, minus the pitcher's own first-pitch zone rate against that batter side. Trigger: an unintentional walk with the bases empty. Control: a single with the bases empty. Both leave a man on first with the same number of outs.

**Best alternative.** First-pitch strike rate (FanGraphs F-Strike%), which is a season number and knows nothing about what just happened.

**Prior art.** Nothing found on the first pitch after a walk. Nearest: FanGraphs on walking the first batter and the walk rate for the rest of the outing (a tiny 0.2 points) [read: https://blogs.fangraphs.com/first-batter-walks-the-sequel/]; a Pitcher List piece on first-pitch strikes after hits [search result only: https://pitcherlist.com/swing-mirroring-subconscious-cues-influence-batter-decisions/].

**Probe.** About 8,000 walks against 13,800 singles per season.

| Cut | 2023 | 2024 |
|---|---|---|
| Zone rate against norm, walk minus single | +1.63 [+0.28, +2.97] | +2.09 [+0.56, +3.39] |
| Fastball share against norm | -0.62 [-1.74, +0.45] | +0.90 [-0.28, +2.20] |
| Full-count walks only | +1.49 [-0.28, +3.12] | +2.45 [+0.70, +4.07] |
| Four-pitch walks only | +1.69 [-1.08, +4.92] | +1.38 [-1.90, +4.42] |
| First pitch to the batter after that (does it last?) | +0.52 [-0.87, +2.17] | +0.18 [-1.34, +1.99] |
| Placebo: his 10 pitches before the walk began | +0.39 [-0.19, +0.89] | +0.08 [-0.42, +0.59] |

Absolute levels against norm: after a walk +1.3 and +1.8; after a single -0.3 and -0.3; after a strikeout +0.5 and +0.5. Split-half across pitchers: -0.07 and +0.02, so there is no personal trait.

**Trap check.** The likeliest fake is "the night": a pitcher who walks people is wild tonight. That pushes the other way (fewer strikes), so the result is conservative. The pre-walk placebo is null. The second trap is the control: the single arm has its own small reaction, so about a fifth of the gap comes from the single side.

**Judge plan.** 2026 has the event, the count and the zone. But the 2026 zone changed (NOTES), so use a geometric zone built the same way in both years, or judge on 2025. Pass mark: walk minus single above zero with a 95% interval, expected +1.8, one-season half-width about 1.4. That is thin power.

**Rating: MAYBE.** Real, repeatable and gone one batter later. But 2 points is small, and it is the least surprising thing on this page.

---

## H2. Off the inside after hitting a man

**Claim.** After hitting a batter, the pitcher stops pitching inside for a while.

**Metric.** Share of his next five pitches on the inner third or further in (more than 0.28 feet toward the batter from the middle), minus his norm. Trigger: hit by pitch. Control: a walk, which pushes the runners the same way.

**Best alternative.** None published for this. Season inside-pitch rates exist on Savant's zone charts [memory].

**Prior art.** No direct study found. Nearest: Baseball Prospectus on why batters are hit [read: https://www.baseballprospectus.com/news/article/14807/spinning-yarn-why-are-batters-hit-by-pitches/] and a thesis on retaliation pitches [search result only: https://core.ac.uk/download/268632066.pdf].

**Probe.** About 1,900 hit batters against 13,000 walks per season.

| Cut | 2023 | 2024 |
|---|---|---|
| Next 1–5 pitches, hit batter minus walk | -1.79 [-2.71, -0.68] | -2.54 [-3.64, -1.56] |
| Next 6–15 | -0.14 [-0.99, +0.78] | -0.61 [-1.42, +0.18] |
| Placebo: 10 pitches before | +0.59 [-0.22, +1.45] | +1.11 [+0.25, +2.01] |
| Absolute level against norm, hit-batter arm | +0.10 | -0.64 |
| Absolute level against norm, walk arm | +1.89 | +1.91 |
| Off the plate inside, hit batter minus walk | -0.90 [-1.63, -0.18] | -0.75 [-1.52, -0.10] |

Split-half across pitchers: -0.10 and -0.05.

**Trap check.** The trap is the comparison group, the same family as C04's "unequal comparison groups". The whole gap comes from the walk arm sitting 1.9 points above norm, which is H1's reaction (more strikes means more inner-third pitches). Against his own norm, the pitcher who just hit a man is at zero. He was a little more inside than usual before it (+0.6 and +1.1) and simply returns to normal.

**Judge plan.** None.

**Rating: DEAD.** The honest sentence is "pitchers do not shy away from the inside after hitting someone", and the intervals are too wide to sell even that as a myth-buster.

---

## H3. The loud foul

**Claim.** When a hitter smashes a pitch foul, the pitcher does not throw that pitch type again on the next pitch. It is C04 inside one plate appearance, with nothing on the scoreboard changed.

**Metric.** Whether the next pitch to the same batter is the same pitch type as the foul, minus the pitcher's normal share of that type in the new count against that side. Trigger: a foul with exit speed of 95 mph or more and a launch angle from 0 to 50 degrees. Control: a foul under 80 mph in the same angle band. Control fouls are reweighted to match the trigger's pitch group, count and in-zone flag.

**Best alternative.** The pitcher's count-by-count pitch mix (Savant, FanGraphs), which says what he usually throws at 1–2 but not what he throws at 1–2 after being barreled foul.

**Prior art.** Not found. Nearest: FanGraphs on "foul barrels", which asked whether pitchers then pitch around the hitter and called it hard to say; it looked at results, not the next pitch type [read: https://blogs.fangraphs.com/is-all-fair-in-love-and-war-the-importance-of-hard-hit-foul-balls]. A FanGraphs community post covers how repeating a pitch works out, not when pitchers do it [search result only: https://community.fangraphs.com/the-effects-of-repeating-pitches-on-pitcher-success-rate].

**Probe.** 88% of fouls carry an exit speed. About 5,400 loud fouls and 36,500 soft fouls in the same angle band per season.

| Cut (loud minus soft, points of repeat rate against norm) | 2023 | 2024 |
|---|---|---|
| Next pitch | -6.42 [-7.54, -5.31] | -6.30 [-7.40, -5.13] |
| Two pitches later (does it last?) | -6.76 [-8.12, -5.30] | -5.19 [-6.48, -3.72] |
| Placebo: the pitch before the foul | -1.49 [-2.71, +0.02] | -0.91 [-2.34, +0.55] |
| Two-strike fouls only (count does not change) | -4.76 [-6.67, -2.94] | -5.23 [-7.10, -3.46] |
| Fouls with fewer than two strikes | -7.35 [-8.70, -5.83] | -6.91 [-8.46, -5.55] |
| Control fouls at any angle | -8.45 [-9.50, -7.44] | -7.94 [-8.97, -6.83] |

Absolute levels against norm, next pitch: soft -4.8 and -4.9; medium (80 to 95 mph) -5.6 and -5.5; loud -11.6 and -12.0. Inside the loud group it climbs with exit speed: 95–100 is -10.3 and -10.4; 100–105 is -11.8 and -12.1; 105 and up is -13.4 and -14.3. It holds in every pitch group. An earlier raw version, without the pitcher's norm, gave -11 and showed a -4 pre-foul placebo; the norm removed most of that. Split-half across pitchers: 0.22 and 0.09 (about 108 pitchers with 15 or more loud fouls), so a weak personal trait at best.

**Trap check.** The likeliest fake is NOTES' pitcher adaptivity, run backwards. A soft foul often means the hitter was late, and pitchers throw more of what is working, so part of the gap could be the control arm doubling up. Two things answer it. The medium fouls sit with the soft ones (-5.6 against -4.8), so the loud group is the one that moves. And the dose climbs inside the loud group. The pre-foul placebo is small but not clean zero (-0.9 to -1.5), so call the net effect about 5 points. A loud foul is information, not luck, the same caveat as C04: this is a described habit, not proof the pitcher is wrong.

**Judge plan.** The 2026 extract has launch speed only on balls in play (17.4% filled), so fouls have none. Judge on 2025, as C15 does. Pre-register: loud minus soft (same band, matched cells, norm from earlier days only) is below -3 points with a 95% interval below zero; the medium-foul arm is within 2 points of soft; the pre-foul placebo is within 2 points of zero.

**Rating: PROMISING.** Large, replicated to the decimal, with a dose response and a middle placebo. Its weakness is the 2025-only judge and the "information" reading.

---

## H4. The grudge

**Claim.** C04 found that a pitcher retreats from a pitch that was just hit for a home run. This asks who the retreat is aimed at. The answer: mostly at the man who hit it. When that batter comes up again against the same pitcher, he sees far less of that pitch group, while the batters around him see nearly the normal mix. And the pitcher's memory is graded: he goes back to what struck a batter out, and away from what was hit hard, in step with how hard.

**Metric.** In the rematch (the same batter's next plate appearance against the same pitcher that game), the share of the trigger pitch group thrown to him, minus the pitcher's norm for that side and count. From that, subtract the same number for the other batters in the two plate appearances before and after the rematch. Call the result "him minus others". Trigger: home run. Control: an out with the same exit speed and angle (100 mph or more, 15 to 45 degrees), reweighted to the home runs' speed-and-angle cells. Extra arms: singles, weak outs, strikeouts.

**Best alternative.** C04 itself (the next 15 pitches to anyone), and times-through-the-order mix changes, which say the mix shifts for everyone on the second look.

**Prior art.** Not found. A Baseball Prospectus piece on what pitchers do the next time they face a batter after a first-pitch strike concluded that pitchers are not swayed by what happened last time [search result only: https://www.baseballprospectus.com/?p=28770]; the gradient below says otherwise once the last result is contact. Carleton 2014 looked at outcomes after a home run, not pitch choice [read, via C04: https://baseballprospectus.com/?p=24549]. A FanGraphs piece on Stanton's at-bat after a homer is an anecdote [search result only: https://blogs.fangraphs.com/giancarlo-stanton-and-the-at-bat-after].

**Probe.** About 1,800 home-run rematches and 1,600 loud-out rematches per season.

| Home run minus loud out, matched (points) | 2023 | 2024 |
|---|---|---|
| To him | -6.45 [-10.14, -1.90] | -4.60 [-7.29, -1.66] |
| To the others around him | -1.36 [-3.18, +0.09] | -1.07 [-2.53, +0.61] |
| Him minus others | -5.10 [-9.46, -0.49] | -3.53 [-6.33, -0.22] |
| First pitch of the rematch only | -3.41 [-10.47, +3.22] | -5.26 [-11.48, +0.97] |

The gradient, "him minus others" by what he did last time on that pitch group:

| Last time | 2023 | 2024 | Placebo: his previous plate appearance (2023 / 2024) |
|---|---|---|---|
| Strikeout | +1.67 [+1.13, +2.11] | +1.31 [+0.76, +1.76] | -0.05 / -0.09 |
| Weak out (under 85 mph) | +1.36 [+0.85, +1.91] | +1.53 [+1.00, +2.04] | +1.35 / +1.18 |
| Single | -5.23 [-5.93, -4.65] | -5.19 [-5.82, -4.50] | +1.84 / +1.48 |
| Loud out | -7.09 [-8.58, -5.62] | -6.56 [-7.84, -4.93] | +0.59 / +2.53 |
| Home run | -11.06 [-12.13, -9.80] | -10.45 [-11.62, -9.19] | +2.73 / +3.02 |

It does not fade within the game: in a second rematch the home-run hitter still sees that group 11.3 and 12.9 points under norm (about 600 cases per season), against 4.5 and 4.0 for loud outs. Split-half across pitchers: 0.04 and 0.11, so it is a league habit, not a personal trait.

**Trap check.**
- **Managers pulling pitchers.** The rematch happens for 37.6% and 38.0% of home runs against 38.2% and 38.0% of loud outs. No survivorship gap.
- **Scouting, not memory.** If the batter simply crushes that pitch, he would get less of it in every plate appearance. The plate appearance before the trigger shows the opposite sign (+0.6 to +3.0), so the avoidance starts after the event.
- **The clock.** Mix shifts for everyone later in a game. The "others" arm takes that out.
- **Not yet handled:** spray matching (C04 showed home runs are pulled far more than loud outs) and the score margin. C04's retreat grew under spray matching, so I expect this to hold, but it is untested here.

**Judge plan.** 2026 has everything needed: events, pitch type, and launch speed and angle on balls in play. Pre-register three tests. (1) Him minus others, home run minus loud out, matched on speed, angle and spray, below zero with a 95% interval; expected -4, one-season half-width about 3.5, so it passes only if the effect is at least as big as in development. (2) The gradient: strikeout above zero, single below -3, home run below -8, each with its interval; these have ten times the sample and are the stronger test. (3) The previous-plate-appearance placebo is not negative.

**Rating: PROMISING.** It answers a question C04 left open, the ordering from strikeout to home run is a built-in dose response, and the three obvious traps are already checked. Risk: the home-run-against-loud-out contrast has thin power in one season; the gradient is what carries it.

---

## H5. The one that got away

**Claim.** After a bounced breaking ball gets past the catcher and a runner moves up, the pitcher stops burying pitches for a while.

**Metric.** Share of his next ten pitches that are buried (non-fastball, below 1.2 feet), minus his count norm. Trigger: a called ball or blocked ball below 0.8 feet with a runner on, after which a runner has advanced before the next pitch. Control: the same bounce with nobody moving. Matched on count and whether a man was on third.

**Best alternative.** The runner-on-third pitch mix splits already published.

**Prior art.** The state effect is well covered: FanGraphs on pitches in the dirt with a man on third [read: https://blogs.fangraphs.com/forget-some-of-what-you-know-about-runners-on-third] and on catcher trust [read: https://blogs.fangraphs.com/catchers-and-trust-with-a-runner-on-third]; a SABR game-theory paper [read: https://sabr.org/journal/article/breaking-balls-with-a-runner-on-third-a-game-theoretical-analysis-of-optimal-behavior/]. None tests the reaction to one actually getting away.

**Probe.** About 1,150 that got away against 12,000 blocked per season.

| Cut | 2023 | 2024 |
|---|---|---|
| Next 1–10, got away minus blocked | +0.39 [-0.27, +1.15] | +0.79 [-0.03, +1.66] |
| Next pitch with two strikes | +1.75 [-1.18, +4.86] | +3.90 [+0.90, +7.51] |
| When a run scored on it (about 140) | -2.71 [-4.69, -0.60] | -0.06 [-2.58, +3.41] |
| Placebo: 10 pitches before | -0.35 [-0.95, +0.31] | +0.46 [-0.17, +1.11] |

Split-half: 0.14 and -0.11.

**Trap check.** The mechanical state change (a runner now on third) should make a retreat look bigger than it is. Even with that help there is none. My trigger also mixes in steals taken on a ball in the dirt, since Statcast has no wild-pitch flag per pitch.

**Judge plan.** None. The 2026 extract has no wild pitches or passed balls (NOTES).

**Rating: DEAD.** Pitchers go right back to the dirt. A nice sentence, but the sign is unstable and it cannot be judged.

---

## H6. After a teammate's error

**Claim.** After a fielder boots one behind him, the pitcher either reaches back for more speed or loses the zone.

**Metric.** Over his next five pitches: fastball speed minus his own game average for that fastball type; zone rate and fastball share minus norm. Trigger: reached on error with the bases empty. Control: a ground-ball single with the bases empty.

**Best alternative.** Results-based "after an error" splits.

**Prior art.** Outcome studies exist: a 2018 piece found a .273 average for the rest of the inning after an error against .255 overall [read: https://calltothepen.com/2018/08/23/baseball-statistics-impact-errors-pitching], and a Retrosheet research paper splits pitchers' results before and after errors [search result only: https://www.retrosheet.org/Research/ComlyC/UnOPS.pdf]. Neither looks at what the pitcher throws.

**Probe.** About 700 errors against 7,100 ground singles per season.

| Cut (next 1–5 pitches) | 2023 | 2024 |
|---|---|---|
| Fastball speed, mph | -0.02 [-0.08, +0.04] | -0.01 [-0.06, +0.04] |
| Zone rate, points | -0.91 [-2.86, +1.03] | +0.73 [-0.80, +2.56] |
| Fastball share, points | -0.09 [-1.69, +1.41] | +1.34 [-0.19, +3.11] |

Pre-event placebos are all null. Split-half of the speed change: 0.07 and 0.01.

**Trap check.** The likely fake would be the comparison group (errors happen on harder-hit grounders). There is nothing to fake: the speed result is a tight zero, within 0.08 mph.

**Judge plan.** None.

**Rating: DEAD.** A clean null. Pitchers do not throw harder, or wilder, after an error. Worth one line in a "popular facts" list, no more.

---

## H7. The long sit

**Claim.** When his own team bats for a long time, the pitcher comes back out throwing slower, and it takes him about ten pitches to get back. The trigger is set by his teammates and the other pitcher, not by him.

**Metric.** Fastball speed on the first five pitches of his inning, minus his average for that fastball type in his previous inning. Trigger: his team saw 28 or more pitches in the half inning in between. Control: 12 or fewer. Matched on inning and his pitch count so far.

**Best alternative.** "Fastball speed today against his own normal", which the first pass confirmed on 2026. That measure reads a slow first few pitches as a bad sign about the pitcher. This says part of it is the bench.

**Prior art.** Tested once and found null: a Baseball Prospectus study on PITCHf/x data reported no link between speed and time on the bench [search result only: https://www.baseballprospectus.com/?p=7702]. A companion piece on 40-pitch innings found speed lost after the pitcher's own long inning, a different trigger [search result only: https://baseballprospectus.com/?p=7641]. Another found fewer fastballs after a pitcher bats [search result only: https://www.baseballprospectus.com/?p=17505]. So the question is old, the published answer is "no", and the probe below says "yes" with about twenty times the data. An adversary should read those pieces in full; I could only see search summaries.

**Probe.** About 27,300 pitcher-innings per season that follow an inning by the same pitcher; about 1,750 long sits and 8,200 short ones.

| Cut (long minus short, mph) | 2023 | 2024 |
|---|---|---|
| First five pitches, matched | -0.41 [-0.45, -0.36] | -0.43 [-0.47, -0.39] |
| Scoreless sits only (about 240 long) | -0.39 [-0.49, -0.26] | -0.33 [-0.42, -0.23] |
| Placebo: the sit that comes after this inning | +0.04 [-0.01, +0.10] | +0.00 [-0.05, +0.06] |
| Pitch 1 | -0.52 [-0.59, -0.46] | -0.53 [-0.60, -0.47] |
| Pitches 2–3 | -0.42 [-0.49, -0.36] | -0.44 [-0.50, -0.38] |
| Pitches 4–5 | -0.31 [-0.37, -0.24] | -0.30 [-0.36, -0.23] |
| Pitches 6–10 | -0.17 [-0.22, -0.12] | -0.21 [-0.26, -0.16] |
| Pitches 11–20 | +0.01 [-0.06, +0.06] | -0.04 [-0.09, +0.02] |

Across all sits the slope is -0.19 and -0.20 mph per ten pitches of sitting. Every pitcher starts an inning a little slow (the short-sit arm is -0.76 mph on pitch 1); the long sit adds half a mph to that. Fastball share after a long sit is up 2.2 and 3.5 points, but that vanishes in scoreless sits (0.0 and +0.6), so it is the bigger lead, not the sit. Zone rate does not move. Split-half across pitchers: 0.15 and 0.27 (about 150 pitchers), the highest on this page: some pitchers may cool faster than others.

**Trap check.**
- **The night** (park, heat, tracking calibration). A hot, high-scoring night has long sits and its own speed readings. The future-sit placebo uses the same game and is zero, so the night does not explain it.
- **The score.** Long sits usually mean runs, and a lead changes how a man pitches. Scoreless long sits show the same drop.
- **Managers pulling pitchers.** Matching on inning and pitch count covers depth. A pitcher lifted before the next inning never enters either arm.
- **Not yet handled:** pitches are a stand-in for minutes. Pitching changes, reviews and injuries stretch a sit without adding pitches, which would blur the effect, not create it.

**Judge plan.** 2026 has pitch speed, pitch type, inning and half. Check that 2026 speeds are on the same scale as Savant's first (NOTES). Pre-register: long minus short on the first five pitches, matched, below -0.25 mph with a 95% interval below zero; the future-sit placebo within 0.10 mph of zero; pitches 11–20 within 0.10 of zero. A second, harder test for value: does subtracting the expected sit effect make "speed today against his own normal" a better forecast of the rest of the outing? I expect that gain to be small and would not make it the pass mark.

**Rating: PROMISING.** The tightest intervals here, a trigger the pitcher does not choose, a clean same-game placebo, and a decay curve. The risks are prior art I could not read in full and the fact that half a mph for ten pitches is a physical fact more than a behaviour.

---

## H8. Burned once by a steal

**Claim.** After a runner steals second on him, the pitcher throws more fastballs the next time a man stands on first with second base open.

**Metric.** Fastball share minus norm on later pitches with a runner on first and second open. Trigger: pitcher-games with a steal of second (a mid-plate-appearance move from first to second on a pitch not in the dirt). Control: pitcher-games without one, split at his first plate appearance with a man on first.

**Best alternative.** The published steal-threat effect: about 2 points more fastballs with a threat on first.

**Prior art.** The state effect is well known: a Yale study on 2016 data (about 2.5 points fewer breaking balls in steal situations) [read: https://sports.sites.yale.edu/node/391] and Bill James in 2007 (61.0% to 62.8% fastballs) [search result only: https://www.billjamesonline.com/stats72/]. Nothing on whether an actual steal changes the next episode.

**Probe.** About 1,250 pitcher-games after a steal against 7,800 controls per season.

| Cut | 2023 | 2024 |
|---|---|---|
| After, steal minus control | +0.52 [-0.64, +2.04] | -0.40 [-1.78, +0.84] |
| Before (placebo) | +0.80 [-0.80, +2.26] | -0.26 [-1.75, +1.33] |
| After minus before | -0.28 [-1.98, +1.88] | -0.14 [-2.24, +1.71] |

Split-half: -0.07 and 0.09.

**Trap check.** Selection: runners steal on pitchers who are slow to the plate, so the arms differ before the event. The before-and-after difference handles that, and it is zero.

**Judge plan.** None. The 2026 extract has no steals (NOTES).

**Rating: DEAD.** No reaction in pitch type. The reaction may live in pickoff throws and time to the plate, which this data does not carry.

---

## Top 2

1. **H4, the grudge.** The pitcher's retreat from a pitch is aimed at the man who hit it and scales with how hard he hit it: +1.5 points after a strikeout, -5 after a single, -7 after a loud out, -11 after a home run, and still -11 in a second rematch. It survives an adversary because the three killers from round 1 are already checked: no survivorship (rematch rates are equal at 38%), no scouting story (his previous plate appearance has the opposite sign), and the clock is removed by the batters around him. It is not published as far as I can find, it replicates across two seasons, and 2026 has every column it needs.
2. **H7, the long sit.** A long half inning on the bench costs about 0.4 mph on the first five pitches, fading to nothing by pitch 11. It survives because the trigger is not the pitcher's choice, the same-game future-sit placebo is a tight zero, scoreless sits show the same drop, and the intervals are a tenth the size of the effect. Its one soft spot is prior art: an old study asked this and found nothing, which an adversary should read in full.

Close third: **H3, the loud foul** (about -6 points on repeating a pitch that was just smashed foul). It is the biggest behavioural effect here, but it can only be judged on 2025, because the 2026 extract has no exit speed on fouls.
