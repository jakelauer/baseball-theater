# Round 2, wild card lens: ideas reverse-engineered from the kills

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## How these were built

The 23 kills share four causes: already published, noise, selection, and too little power. So each idea below starts from an **instrument**, not from a measure. An instrument is something that changes what a player experiences but that the player did not cause. Three kinds were used:

- **A lottery.** Two events with the same cause and different results. A fly ball hit 385 feet is a home run in one park and an out in another. A two-strike foul leaves the count unchanged whether it was hit hard or soft.
- **Something fixed before the game.** The lineup's handedness. A rule change.
- **A before-and-after placebo.** Every probe runs the same test on the pitches or plate appearances *before* the event. If the "effect" is already there before the event, it is selection, and the idea dies.

Development data only: Statcast 2023 and 2024, Retrosheet 2005–2019. No 2025 or 2026 data was opened. Every interval is a 95% bootstrap over games (over pitchers for idea 6, over pitcher-seasons for idea 7). Scripts are in `poc/analytics-team/round2/scratch/wildcard/`. Each ran on one core in under three minutes, except `p5_fault.py`, which took a little longer because of its bootstrap.

Results in one table:

| # | Idea | Rating |
|---|---|---|
| 1 | The wall lottery: the satisfied hitter | PROMISING |
| 2 | The loud foul flinch | PROMISING |
| 3 | The coin-flip call: does anyone learn tonight's edge? | DEAD |
| 4 | The plunk retreat | MAYBE |
| 5 | Whose fault was it? Error against single | DEAD |
| 6 | The 18-second clock | DEAD |
| 7 | The lineup-forced diet | DEAD |
| 8 | The garbage-time bat | DEAD |

---

## 1. The wall lottery: the satisfied hitter

**Claim.** Take two fly balls hit equally far. One clears the wall and one is caught. The hitter did the same thing both times; the park and the wind chose the result. In his next plate appearance tonight, the hitter who got the home run swings about 4 points less often at that same kind of pitch. The hitter who was caught keeps swinging at it. Hitters react to the result, not to the swing.

**Metric.** Events: fly balls at 95 mph or more, launch angle 20 to 40 degrees, carrying 350 to 425 feet. Keep only distance-by-angle cells where between 15% and 85% of balls were home runs, and weight both arms to the overlap. Pitch class is fastball, breaking or offspeed. Outcome: the hitter's swing rate at the same pitch class in his next plate appearance tonight, minus the league swing rate for that class, count and zone cell. Placebos: the same number in his *previous* plate appearance, and his swing rate at the *other* pitch classes.

**Best alternative.** "Hitters do not change after a home run." The nearest public measure is Pitcher List's first-pitch swing rate after the previous hitter's result.

**Prior art.** No study found that compares a home run with an equally hit out. Pitcher List's "swing mirroring" looks at the *next hitter's* first-pitch swing after a teammate's result, not the same hitter, and has no contact match [read: https://pitcherlist.com/swing-mirroring-subconscious-cues-influence-batter-decisions/]. Baseball Prospectus found pitchers are slightly better than expected right after allowing a home run and guessed that hitters ease off [read: https://www.foxsports.com/stories/other/i-guess-you-just-throw-the-next-pitch]. C04 (a survivor) covers the pitcher's side of the same lottery. Round 1 had no hitter-side version.

**Probe (numbers).** About 7,000 lottery fly balls per season; about 3,500 to 3,900 with a same-class pitch in the next plate appearance.

| Swing rate at the same pitch class, home run minus out | 2023 | 2024 |
|---|---|---|
| Next plate appearance | −4.3 (−6.8, −1.7) | −4.0 (−6.7, −1.5) |
| Previous plate appearance (placebo) | +0.8 (−1.3, +3.0) | +1.2 (−1.4, +3.5) |
| Next, before two strikes | −5.0 (−7.8, −2.3) | −4.3 (−6.8, −1.3) |
| Next, with two strikes | −0.7 (−4.8, +3.2) | −2.8 (−6.6, +2.1) |
| Next, against a new pitcher | −5.5 (−8.4, −2.4) | −5.3 (−8.9, −2.3) |
| Next, against the same pitcher | −2.8 (−6.0, +0.6) | −2.6 (−6.6, +0.9) |

- Other pitch classes, not adjusted for count: −0.4 (−2.4, +1.4) in 2023 and −1.2 (−3.7, +1.4) in 2024.
- Which arm moves: before the event both arms swing 4 to 6 points above the league at this pitch class. After it, the home run arm falls to about league average (2023: +4.4 to +0.4; 2024: +6.4 to −1.3). The out arm stays up (+3.5 to +4.7; +5.2 to +2.8).
- Reliability: the two seasons agree (−4.3 and −4.0). Odd and even games: −2.3 and −6.3 in 2023, −4.4 and −3.7 in 2024.
- Nulls: bat speed in the next plate appearance (2024) −0.2 mph (−0.8, +0.2). The pitcher's zone rate to him is unchanged (−0.6 and −0.4 points, intervals cross zero). The pitcher's next fastballs to the following batter are no faster: −0.02 and −0.01 mph.
- Variants tried: 4 designs. The first two (matching on exit speed and angle only) were thrown out because the placebo failed: home run hitters were better hitters before the event.

**Trap check.** The likely fake is pitcher adaptivity: C04 shows the pitcher runs from the homered pitch, so the hitter might just be seeing it in different counts and places. Three checks say it is the hitter. The outcome is adjusted for count and zone cell. The zone rate did not move. And the effect is at least as large against a *new* pitcher who was not the one burned. The remaining risk: matching on distance leaves the home run arm about 2 mph harder hit. The previous-plate-appearance placebo covers that, and it is flat.

**Judge plan.** Statcast 2025, which this idea has not touched. Pre-register: same-class swing residual, next plate appearance, home run minus out, before two strikes. Pass: at most −2.0 points with the interval below zero, *and* the previous-plate-appearance placebo interval covering zero. One season gives a standard error of about 1.3 points, so a true −4 passes about 9 times in 10. The 2026 extract has launch speed and angle on batted balls but no spray, and distance is unconfirmed, so 2026 is a second look only.

**Rating: PROMISING.**

---

## 2. The loud foul flinch

**Claim.** With two strikes, a foul ball changes nothing: same count, same batter, same runners. But if the foul was hit hard, the pitcher repeats that pitch about 6 to 7 points less often on the very next pitch than after a soft foul. It is "running from a pitch" inside one at-bat, with the cleanest placebo in baseball.

**Metric.** Two-strike fouls with a measured exit speed. Loud is 95 mph or more; soft is 75 or less. Outcome: the next pitch is the same class (fastball, breaking, offspeed). Strata: pitch class, balls, the zone cell of the fouled pitch, whether the pitch *before* the foul was the same class, and how much this pitcher uses that class with two strikes.

**Best alternative.** "Pitchers do not change pitch type on results." Baseball Prospectus reported exactly that across at-bats: they change location, not type [read: https://www.baseballprospectus.com/?p=28770, via search summary].

**Prior art.** FanGraphs studied hard-hit fouls as a sign of hitter quality and noted a lower strike rate after barreled fouls, without settling why and without looking at pitch type [read: https://blogs.fangraphs.com/is-all-fair-in-love-and-war-the-importance-of-hard-hit-foul-balls]. A SABR article covers how fouls pile up and hit probability, not pitch choice [read: https://sabr.org/journal/article/hit-probability-as-a-function-of-foul-ball-accumulation/]. No pitch-type test after a loud foul was found. It is a relative of C04, so it is new as a within-at-bat fact, not as a mechanism.

**Probe (numbers).** About 49,000 two-strike fouls per season; 89% have an exit speed; about 3,000 loud and 20,000 soft.

| Next pitch repeats the class, loud minus soft | 2023 | 2024 |
|---|---|---|
| All classes, full strata | −6.7 (−8.1, −4.7) | −6.7 (−8.3, −4.7) |
| Same exact pitch type | −7.7 (−9.4, −6.0) | −8.6 (−10.3, −7.1) |
| Fastballs | −6.4 (−9.5, −3.7) | −3.7 (−6.6, −0.9) |
| Breaking balls | −5.2 (−7.3, −2.8) | −10.0 (−12.7, −7.4) |
| Offspeed | −8.6 (−12.9, −4.8) | −8.2 (−12.0, −4.2) |

- Dose: the repeat rate is flat at 39 to 42% for fouls under 95 mph, then drops to 33 to 35% at 95 and above. It is a step, not a slope.
- Reliability: odd and even games give −6.9 and −6.9 in 2023, −5.2 and −7.5 in 2024.
- Balance: within strata, the pitcher's normal use of that class differs by 0.2 points or less between arms.
- Does the flinch pay? After a loud foul, the next pitch is a strikeout 20.5% (2023) and 18.5% (2024) of the time when he repeats, against 18.1% and 19.1% when he switches. No sign that switching helps. This comparison is not causal.
- Variants tried: 3 (raw, then with previous-pitch and usage strata, then with fine zone strata). The first version's placebo failed (−2.9 and −4.8 on the pitch before the foul), which is why the previous pitch is now a stratum.

**Trap check.** The likely fake is that loud fouls happen on different pitches: mistakes over the middle, or a pitch that broke a pattern. Fine zone strata and the previous-pitch stratum removed that and the gap did not shrink. The other trap, adaptivity, is not a confound here: the pitcher's reaction is the thing being measured.

**Judge plan.** Statcast 2025. The 2026 extract has launch speed only on balls in play, so fouls have no exit speed there. Pre-register the full-strata repeat gap. Pass: at most −4.0 points with the interval below zero, and the step at 95 mph present. Power is not in doubt: one season's standard error is under 1 point. Second question, registered as describe-only: does repeating or switching give the better next-pitch result?

**Rating: PROMISING.**

---

## 3. The coin-flip call: does anyone learn tonight's edge?

**Claim.** A taken pitch on the edge is called a strike about 64% of the time. The call is close to a coin flip. A hitter who gets the strike call should swing more at that edge later tonight. A pitcher who gets it should go back there.

**Metric.** Takes 0.70 to 0.98 feet from the centre of the plate, at mid height. Strata: distance, strikes, inside or outside. Hitter outcome: swing rate at same-side edge pitches in his later plate appearances. Pitcher outcome: share of his next 15 pitches to other batters of that hand that land on the same edge. Placebos: the opposite edge, and the same window *before* the call.

**Best alternative.** C11's "tonight's zone", which says the zone tonight is knowable, without saying anyone uses it.

**Prior art.** The pitcher half is done: a Carnegie Mellon student report finds pitchers repeat a location after a missed strike call [read: https://www.stat.cmu.edu/capstoneresearch/460files_s25/team10.pdf, via search summary]. No within-game hitter study was found. Round 1's COG-19 ("tilt after a missed call") is a cousin.

**Probe (numbers).** About 26,500 band takes per season.

- Hitter, same side, later: +2.2 (0.0, +4.2) in 2023 and +1.1 (−0.9, +3.0) in 2024. But earlier, before the call: +2.2 and +1.3. The difference is zero.
- Pitcher, same edge, later: +0.8 and +0.7 points, intervals clear of zero. Earlier: +0.7 and +1.0. Again nothing is left.
- Variants tried: 1.

**Trap check.** The placebo found the trap: selection on who gets the call. Pitchers who live on that edge both get the call and keep throwing there. Hitters who get rung up there were already swinging differently.

**Judge plan.** None.

**Rating: DEAD.** Hitters show no within-game learning from their own edge calls. The pitcher effect in the student report is likely the same selection.

---

## 4. The plunk retreat

**Claim.** After hitting a batter, a pitcher stays away from the inside part of the plate, compared with after a pitch just as far inside that missed.

**Metric.** Hit-by-pitch against balls at least as far inside as the 10th percentile of hit-by-pitches (about 1.35 feet), matched on location. Outcome: share of his next 15 pitches to *other* batters of that hand that are on the inner part, minus the same share over the previous 15.

**Best alternative.** No change.

**Prior art.** None found in search. Round 1's WRD-14 ("plunk hangover") is this idea with no control arm and was never screened.

**Probe (numbers).** About 1,000 hit-by-pitches per season with both windows, against about 9,000 near misses.

- Inside share, hit minus near miss: −2.4 (−4.3, +0.1) in 2023 and −1.3 (−3.0, +0.8) in 2024.
- Before the event: −0.7 and −1.2, intervals crossing zero.
- Zone rate: unchanged.
- Variants tried: 2. A first-event-only version gave −4.0 in 2023 and +0.2 in 2024, so it is fragile.

**Trap check.** Pulls. Many pitchers leave after a hit batter, so only half the events have an "after". Both arms carry the same condition, but the sample halves.

**Judge plan.** Would need 2025 and 2026 pooled to see a 2-point effect at about two and a half standard errors. The 2026 extract does carry hit-by-pitch.

**Rating: MAYBE.** Right sign both years, too weak for one season.

---

## 5. Whose fault was it? Error against single

**Claim.** A ground ball puts the batter on first. If a teammate's error did it, the pitcher behaves differently against the next batter than if it was a clean infield single. The base and out state is identical; only the blame differs.

**Metric.** Retrosheet 2005–2019, ground balls with no run scoring, stratified on the resulting base-out state. Outcome: strikeout, walk plus hit-by-pitch, and home run rates for the same pitcher's next batter. These three do not depend on the defence.

**Best alternative.** The raw "after an error" split, which is the popular version.

**Prior art.** Published, with mixed raw results. A 2017 raw split shows worse results after errors [read: https://calltothepen.com/2018/08/23/baseball-statistics-impact-errors-pitching]. A Retrosheet career study finds no average change [read: https://www.retrosheet.org/Research/ComlyC/UnOPS.pdf, via search summary]. The same-state design is new, the question is not.

**Probe (numbers).** 14,843 teammate errors against 43,932 infield singles.

- Strikeouts: −0.4 points (−1.2, +0.2). Walks and hit batters: −0.2 (−0.8, +0.3). Home runs: +0.1 (−0.2, +0.4).
- Odd and even seasons agree: −0.3 and −0.5 on strikeouts.
- The pitcher's own error (1,463 events) against a teammate's: strikeouts +1.2 (−1.0, +3.2). Nothing.
- Variants tried: 4 contrasts, all reported in the script output.

**Trap check.** Bad defence behind him would fake a result on balls in play. That is why only defence-free outcomes are used.

**Judge plan.** None needed.

**Rating: DEAD.** A tight null on 15 seasons. It is a usable myth-buster line ("pitchers do not unravel after an error"), not a new measure.

---

## 6. The 18-second clock

**Claim.** In 2024 the pitch timer with runners on dropped from 20 to 18 seconds. With the bases empty it stayed at 15. If two seconds of rest matter, fastballs with runners on should have slowed in 2024 relative to the same pitcher's bases-empty fastballs.

**Metric.** Per pitcher: fastball speed with runners on minus bases empty. Then 2024 minus 2023.

**Best alternative.** The 2022-to-2023 comparisons already published, which have no control arm.

**Prior art.** Pitcher List measured 2023 against 2022: −0.3 mph bases empty, −0.2 with runners on [read: https://pitcherlist.com/its-time-how-did-the-pitch-clock-affect-pitchers-in-2023/]. No 2024 difference-in-differences was found.

**Probe (numbers).** 343 pitchers with 80 or more fastballs in each cell.

- Speed: +0.009 mph (−0.020, +0.040). Spin: −2.0 rpm (−4.3, +0.4). Whiffs per swing: +0.1 points (−0.5, +0.7). Zone rate: −0.2 points (−0.6, +0.3).
- Placebo, second half against first half within one season: −0.001 mph in 2023 and +0.037 in 2024, so the tool's noise floor is about 0.04 mph.
- Variants tried: 4 cuts of the same test.

**Trap check.** Runners-on pitches come later in an inning. Restricting to pitches 5 to 25 of the inning gives +0.018 mph. Same answer.

**Judge plan.** None. A one-off rule change has no later season to judge on.

**Rating: DEAD.** Two seconds less rest did nothing we can measure, to within a twentieth of a mile per hour.

---

## 7. The lineup-forced diet

**Claim.** A lineup stacked with same-handed hitters, fixed before the game, pushes a starter to throw more breaking balls early. On those nights his breaking ball should fade more late. That would be fatigue specific to one pitch.

**Metric.** Starters with 75 or more pitches. Instrument: share of same-handed batters in the first nine. Outcome: breaking-ball speed and spin after pitch 60 minus the first 30, to same-handed batters only. Slopes within pitcher-season. Placebo: fastball speed.

**Best alternative.** Plain pitch count.

**Prior art.** Nothing found that isolates one pitch type's fatigue within a game. General in-game velocity loss is well studied [read: https://community.fangraphs.com/can-pitchfx-data-be-used-to-identify-muscle-fatigue].

**Probe (numbers).** 7,297 starts, 356 pitcher-seasons, 2023 and 2024.

- First step: a lineup going from no same-handed batters to all of them adds 4.1 breaking balls in the first 60 pitches (3.2, 4.9). A normal night-to-night swing in the lineup is 0.13 of that, so about half a pitch.
- Late breaking-ball speed: −0.20 mph (−0.57, +0.20). Spin: +10 rpm (−16, +34). Fastball placebo: +0.02 mph.
- Variants tried: 1.

**Trap check.** Pulls: stacked lineups also change how long he stays (+2.1 pitches after pitch 60), so the late sample is selected.

**Judge plan.** None.

**Rating: DEAD.** The instrument is real but far too weak: it moves the diet by half a pitch.

---

## 8. The garbage-time bat

**Claim.** When the game is decided, hitters stop swinging hard. Bat speed in blowouts, against the same hitter's own norm, would be an effort meter.

**Metric.** 2024 bat tracking, swings of 55 mph or more against pitches of 72 mph or more. Within-hitter regression with controls for two strikes, fastball, pitch speed and zone. Blowout: six or more runs apart, seventh inning or later. Comparison: late and close (within one run).

**Best alternative.** The hitter's season average bat speed.

**Prior art.** None found for score. MLB has written up the two-strike slowdown of 1 to 3 mph [read: https://www.mlb.com/news/mlb-hitters-have-a-two-strike-approach-at-the-plate]. Round 1's WRD-27 ("lob lab") touches coasting in passing.

**Probe (numbers).** 302,481 swings; 15,897 in blowouts.

- Leading big: −0.17 mph (−0.32, −0.07). Trailing big: −0.33 (−0.44, −0.24). Late and close: −0.23 (−0.29, −0.18).
- So blowouts are no different from any late inning. Bat speed is simply about 0.2 mph lower late.
- Per-hitter "coast score", odd against even games, 160 hitters: r = −0.02.
- Variants tried: 1.

**Trap check.** The night and the opposing arm: pitch speed faced is the same in blowouts (89.4 against 89.5 mph), and lob pitchers were removed.

**Judge plan.** None.

**Rating: DEAD.** No coasting, and no reliable player trait. Side note for the lead: the late-inning bat speed drop of about 0.2 mph within hitter may be worth one line somewhere.

---

## Top 2, and why they would survive an adversary

**1. The wall lottery (idea 1).** After a home run, a hitter swings about 4 points less at that pitch class in his next trip than after an equally long fly out.

- *Published?* Nothing found on the same hitter with a contact match. The nearest work is about the next hitter, or about pitchers.
- *Noise?* It is a league-wide effect, not a per-player score, and it came out at −4.3 and −4.0 in two separate seasons.
- *Selection?* The park picks the arm, not the player. The previous-plate-appearance placebo is flat. The effect holds against a new pitcher, which rules out the pitcher's own retreat (C04). Count and location are removed from the outcome.
- *Power?* About 3 standard errors in one season.
- *Weak point to attack:* the arms differ by about 2 mph of exit speed, and the "other pitch class" placebo should be redone with the count adjustment before pre-registering.

**2. The loud foul flinch (idea 2).** After a two-strike foul hit 95 mph or harder, the pitcher repeats that pitch 6 to 7 points less than after a soft one.

- *Published?* The nearest study looked at zone rate after barreled fouls, and Baseball Prospectus reported that pitchers do not change type on results. This contradicts that at the pitch level.
- *Noise?* −6.7 in both seasons; odd and even games agree.
- *Selection?* The count cannot differ, because a two-strike foul leaves it alone. The pitch before the foul, the zone cell and the pitcher's usage are held fixed.
- *Power?* More than 6 standard errors in one season.
- *Weak point to attack:* it is a cousin of C04, so it should ship as part of that family. And exit speed on fouls is missing in the 2026 extract, so the judge is 2025.

Both fit the survivor shape: inside a game, about how a person reacts, with a built-in placebo, and large enough to see in one season.
