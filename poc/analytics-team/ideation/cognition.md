# Ideation: cognition, perception and decision quality (COG)

Lens: every pitch is a string of judgments made in under half a second, by five people at once. The batter judges the pitch. The pitcher and catcher judge the batter. The umpire judges the location. The runner judges the pitcher. The manager judges all of them. This file asks where those judgments are sharp, where they are biased, and who learns fastest.

33 ideas. Nothing here was run; the only data touched was column names, null rates and a few rows of 2025 and earlier. 2026 was not opened.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Terms and data notes used throughout

- **Paths.** `$PITCH` is Statcast pitch level 2023 to 2025. `$LAB` is the tidy pitch files and `retro_pa_residuals.parquet`. `$WARDATA` is Retrosheet plays and processed events 1998 to 2025.
- **Called pitch truth.** A called pitch is "truly a strike" when any part of the ball crosses the zone: `abs(plate_x) <= 0.83 + 0.12` feet and `sz_bot - 0.12 <= plate_z <= sz_top + 0.12`. **Edge distance** is the signed distance in inches from the ball to the nearest zone edge, positive outside.
- **Swing.** `description` in foul, foul_tip, hit_into_play, swinging_strike, swinging_strike_blocked.
- **Sensitivity and criterion.** From signal detection theory. Sensitivity (written d-prime) is how well a judge tells two things apart. Criterion is how eager he is to say "yes". Chase rate mixes the two; these ideas keep them apart.
- **Contact depth.** `intercept_ball_minus_batter_pos_y_inches`: how far in front of his body the bat met (or passed) the ball. Mean 30 inches, standard deviation 12, in 2025. Deeper than his norm means late. Present on 97% of 2025 swings, 93% of 2024, and only from 14 July 2023.
- **Umpires.** `$PITCH umpire` is empty. The plate umpire comes from Retrosheet `umphome`, joined on date, home team and game number.
- **Not held.** Pitch timestamps (`tfs_zulu_deprecated` is empty) and ABS challenges exist only in the 2026 game feed, which is locked. Ideas that need them say so, and say they are not fresh on 2026 where the earlier ABS study already used that season.
- **Baseline.** "Residual" means against `lib/pa_baseline.py` (who is batting, who is pitching, hands), with features built from earlier days only through `lib/harness.py`.
- **Split.** Unless stated: develop on 2023 and 2024, validate on 2025, judge on 2026.

---

## COG-01: The eye and the trigger, measured apart
- **Idea:** Give every hitter two numbers instead of one chase rate: sensitivity (can he tell a pitch worth swinging at from one worth taking) and criterion (how eager he is to swing). Add a third, **criterion agility**: how far his criterion moves with the count compared with how far it should move.
- **Why it might be true:** Two hitters with a 25% chase rate can be opposites. One sees perfectly and swings a lot. The other sees badly and swings little. They should age, slump and match up differently.
- **Compute:** `$PITCH` 2023 to 2025. Build a league table of expected `delta_run_exp` for swing and for take, by 2-inch `plate_x` by `plate_z` cell (height scaled by `sz_top`, `sz_bot`), count, and pitch class. Label each pitch "should swing" if swing value beats take value. Per batter-season: hit rate = swings on should-swing pitches, false-alarm rate = swings on should-take pitches. Sensitivity = z(hit) − z(false alarm); criterion = −(z(hit) + z(false alarm)) / 2. Agility = slope of his criterion by count on the league-optimal criterion by count.
- **Beats what:** Chase rate and zone-swing rate (Baseball Savant), SEAGER `[memory]`, and the earlier study's "runs from the eye" (S6), which correlates −0.85 with chase.
- **Test:** Next-season walk rate, strikeout rate and wOBA, adding sensitivity and agility to chase, zone-swing, xwOBA and age. 2023→2024 develop, 2024→2025 validate, 2025→2026 judge. Pass: partial correlation of sensitivity at least 0.10 with the same sign in all three pairs, and split-half reliability at least 0.6.
- **Kill if:** Sensitivity correlates above 0.9 with eye runs, or adds under 1% to error reduction.
- **Novelty (1–5):** 3. Signal detection on swing decisions exists in academic sport science `[memory]`; no public site splits each hitter into the two parts, and criterion agility is new as far as I know `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He chases as much as anyone, but his eye grades in the top tenth. He isn't fooled. He's aggressive."

## COG-02: The time-to-decide curve
- **Idea:** For each hitter, draw decision accuracy against the time the pitch gave him. The slope is how much he needs time. The point where his accuracy falls to league average is his **decision speed limit**, in miles per hour.
- **Why it might be true:** A hitter must commit about 150 to 175 milliseconds before the ball arrives `[memory]`. Faster pitches and longer extension shrink the looking time. Processing speed should differ between hitters and should fade with age before bat speed does.
- **Compute:** `$PITCH`. Flight time from `release_pos_y`, `vy0`, `ay` (solve for the front of the plate). Per batter: logistic model of "correct decision" (COG-01 label) on flight time, absolute edge distance, pitch class and count. Keep his flight-time coefficient, shrunk toward the league.
- **Beats what:** Savant's batter results against 95-plus mph pitches; chase rate.
- **Test:** (a) Reliability: odd/even games. (b) Next-season change in strikeout rate for hitters 31 and older, beyond age and bat speed. (c) Matchup: does the slope times the pitcher's average flight time improve the plate-appearance baseline on 2025? Pass: reliability 0.5, and (c) at least 5 points of wOBA between top and bottom fifth of predicted matchup effect.
- **Kill if:** The slope is not reliable (under 0.3) or is just a restatement of bat speed (correlation above 0.8).
- **Novelty (1–5):** 4. Velocity splits are public; a per-hitter psychometric curve against time is not `[memory]`.
- **Feasibility (1–5):** 4. Per-hitter slopes are noisy; needs shrinkage.
- **Callout?:** Yes. "His decisions start to slip at 97. This pitcher lives at 98."

## COG-03: Who reads spin
- **Idea:** Measure whether a hitter's swing decision follows where the pitch looked like it was going at the moment he had to commit, or where it actually ended up. A hitter who tracks the true end point is reading spin.
- **Why it might be true:** At commit time the ball's remaining break has not happened. Most hitters must decide on the early flight. A few pick up spin and adjust. That is a perceptual skill, separate from discipline.
- **Compute:** `$PITCH` `vx0, vy0, vz0, ax, ay, az, release_pos_*`. Find the ball's position and velocity 167 ms before the plate. Project to the plate with gravity only (no spin force): the **apparent location**. Per batter, fit swing on two predictors: apparent-location swing value and true-location swing value (both from the COG-01 table). **Spin-read share** = weight on true ÷ (weight on true + weight on apparent). Do the same per pitcher for the gap he creates (apparent minus true) as a deception number.
- **Beats what:** Chase rate against breaking balls (Savant); pitcher "tunnelling" measures (dead as an overall trait in the earlier study).
- **Test:** Reliability, then next-season whiff rate and chase rate against breaking and off-speed pitches beyond the same rates this season. Pass: reliability 0.5 and a partial correlation of 0.10 on 2024→2025.
- **Kill if:** The two predictors are too collinear to separate (variance inflation above 10 within batter), or the share has no reliability.
- **Novelty (1–5):** 4. Tunnel work projects pitches from the pitcher's side; scoring the hitter by which location he obeys is not published `[memory]`.
- **Feasibility (1–5):** 4. Physics is simple; the collinearity risk is real.
- **Callout?:** Yes. "That slider looked like a strike for 50 feet. He is one of the few who lays off those."

## COG-04: Learning by dose, not by trip
- **Idea:** Replace "times through the order" with the number of each pitch type this hitter has personally seen from this pitcher today, and how he saw it (watched, missed, fouled, hit). Ask which kind of exposure teaches.
- **Why it might be true:** The third-time penalty is real (first pass, T7) but is counted in trips. If it is learning, it should rise with pitches of that type seen, not with trips, and a pitch held back should stay fresh.
- **Compute:** `$LAB unified_*` or `$PITCH`. For each pitch: prior count today of same `pitch_type` from this pitcher to this batter, split by outcome kind; total pitches seen; trip number; pitcher's pitch count. Outcomes: whiff per swing, COG-01 correct decision, `xwoba` on contact. Regress on dose with trip number, pitch count, and batter and pitcher effects.
- **Beats what:** Times through the order (Tango, Lichtman, Dolphin, The Book `[memory]`); ledger L3, which only asks about a pitch he whiffed on.
- **Test:** On 2025: does dose add to trip number, and does trip number shrink once dose is in? Pass: dose term significant at 1% with bootstrap over games, and at least one third of the trip effect absorbed. Judge on 2026 with the frozen model.
- **Kill if:** Dose adds nothing once trip and pitch count are in. Then the penalty is not type-specific learning.
- **Novelty (1–5):** 3. The familiarity-versus-fatigue debate is old `[memory]`; a dose-response by pitch type and exposure kind is not public.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has seen six sliders tonight and swung through four. He has still not seen the changeup."

## COG-05: Dugout learning
- **Idea:** Test whether hitters learn from watching teammates. Against a pitcher the team has never faced, hitters lower in the order should do better in their first look than their slot predicts, because they watched more of him first.
- **Why it might be true:** The dugout sees every pitch and talks. If the information is worth anything, it should show most against an unfamiliar pitcher and not at all against a familiar one.
- **Compute:** `$LAB retro_pa_residuals.parquet` (1998 to 2025). First trip through the order only. Familiarity = plate appearances by this team's current hitters against this pitcher before today (earlier days only). Exposure = pitches the pitcher has thrown today before this plate appearance (from `$WARDATA` plays `nump` summed). Model the baseline residual on exposure × unfamiliar, with lineup slot and inning fixed.
- **Beats what:** The first-pass baseline, and the standard account that the times-through effect belongs to the individual hitter.
- **Test:** Difference in differences: slope of residual on prior pitches for unfamiliar pitchers minus the same slope for familiar ones. Develop 1998 to 2015, validate 2016 to 2025. Pass: positive, interval excludes zero in both periods. Size expected small (a few points of wOBA across the order).
- **Kill if:** The slopes match. Then watching is worth nothing and the penalty is private learning or fatigue.
- **Novelty (1–5):** 5. I know of no public estimate of vicarious learning inside a game `[memory]`.
- **Feasibility (1–5):** 4. First-inning pitcher warm-up effects are a confound; the familiar-pitcher control handles it.
- **Callout?:** Yes, if true. "Nobody on this team has faced him. Hitters seven through nine usually get the benefit of watching."

## COG-06: Learning the tell
- **Idea:** If hitters learn within a game, they should learn fastest against pitchers whose pitch types look different at release. Measure each pitcher's **tell size** and test whether the hitter's improvement per look grows with it.
- **Why it might be true:** A consistent difference in release height, side, extension or arm angle between fastball and off-speed is information. It takes a few looks to pick up. This would explain why the earlier study found no value in "tunnelling" overall: the value may only appear late in the game.
- **Compute:** `$PITCH`. Per pitcher-game: distance between his fastball and his main secondary pitch in `release_pos_x`, `release_pos_z`, `release_extension`, `arm_angle`, in units of his own within-type spread (a Mahalanobis distance). Then per pitch: COG-01 correct decision and whiff, modelled on trip number × tell size, with pitcher and batter effects.
- **Beats what:** Times through the order as a flat league penalty; the first pass found no pitcher has his own penalty (T8). This says the penalty has a cause you can measure.
- **Test:** Interaction of trip × tell on 2023 to 2024, confirm on 2025, judge on 2026. Pass: the third-trip penalty for the top third in tell size is at least 8 points of wOBA larger than for the bottom third, interval excluding zero.
- **Kill if:** No interaction. Then T8's null stands and tells do not matter at this level.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "His slider comes out three inches lower than his fastball. Pitchers like that get hit harder the third time through."

## COG-07: The timing anchor and the eye-level anchor
- **Idea:** Measure how much each hitter's swing is pulled toward the previous pitch. After a slow pitch, is he late on the fastball? After a high pitch, does he swing over the low one? Each hitter gets two anchor weights.
- **Why it might be true:** Perception is biased toward what was just seen; vision science calls it serial dependence `[memory]`. Pitchers have long believed in "changing speeds" and "changing eye level". Nobody has measured which hitters are vulnerable.
- **Compute:** `$PITCH` swings with bat tracking (2024, 2025). Timing error = contact depth minus his own expected depth for that pitch class, speed and location (from a per-batter table). Regress timing error on (previous pitch speed − this pitch speed), same plate appearance. Height error = `launch_angle` on contact minus expected for that pitch height and type; regress on (previous `plate_z` − this `plate_z`). Per-batter slopes, shrunk.
- **Beats what:** Effective velocity (Perry Husband `[memory]`) and league sequencing run values; no per-hitter version exists.
- **Test:** Reliability odd/even; then on 2025, does a pitcher's sequence (big speed change) cost high-anchor hitters more whiffs than low-anchor hitters? Pass: reliability 0.4 and an interaction with interval excluding zero.
- **Kill if:** Slopes are zero at league level, or unreliable per hitter. A league effect with no hitter trait is still a callout, labelled as league-wide.
- **Novelty (1–5):** 5 for the per-hitter weights from contact depth.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He is one of the most speed-anchored hitters in the league. Changeup, then fastball, is how you beat him."

## COG-08: Guessers and reactors
- **Idea:** Infer from the swing itself what pitch the hitter was looking for, then classify hitters as guessers (commit to a pitch before release) or reactors (adjust to what they see).
- **Why it might be true:** A guesser's timing errors come in two clumps: right, or very wrong. A reactor's come in one. A guesser should crush predictable pitchers and be helpless against unpredictable ones. That would revive the pitch-entropy idea the earlier study killed as an overall trait, but only for the hitters it applies to.
- **Compute:** `$PITCH` swings 2024 to 2025: contact depth, `bat_speed`, `swing_length`, `attack_angle`. Per batter, fit his "on-time fastball swing" and "on-time off-speed swing" templates from well-hit balls. Score every swing by which template it matches: that is the pitch he was sitting on. **Guess index** = bimodality of his timing-error distribution (Ashman's D or the dip statistic). **Guess accuracy** = share of swings where the sat-on class matches the pitch. Pitcher predictability = entropy of pitch class given count from earlier games.
- **Beats what:** Overall pitch-mix entropy (dead in the earlier study); pitch-type run values (Savant).
- **Test:** Matchup interaction on 2025: guess index × pitcher predictability on the baseline residual. Pass: guessers gain at least 10 points of wOBA more than reactors against the most predictable third of pitchers. Judge 2026.
- **Kill if:** Guess index is unreliable (under 0.4), or the interaction is nil.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. The template step needs care; without sklearn it is hand-built.
- **Callout?:** Yes. "He was sitting fastball and got the curve: look how far out in front he was. He guesses right 58% of the time, eighth best in the league."

## COG-09: Is he seeing it today?
- **Idea:** The hitter's version of the first pass's best finding. A pitcher's strikeouts today predict the rest of his outing while his hits do not. Test whether a hitter's decisions in his first two plate appearances predict his later ones, when his results do not.
- **Why it might be true:** Hot streaks on results carry about 1% (T2) and recent exit velocity carries nothing (T14). But results are noisy. Decision quality is measured on every pitch, so a real daily state (sleep, vision, a mechanical flaw, a pitcher he reads well) would show there first.
- **Compute:** `$PITCH`. Per batter-game: decision runs in plate appearances 1 and 2 = sum over pitches of (value of his choice − value of the other choice) from the COG-01 table, minus his own season norm from earlier days. Target: baseline residual wOBA, strikeout and walk in plate appearances 3 onward. Placebo: the same feature from a teammate two slots away.
- **Beats what:** "He's 2 for 2 today" and the hot-hand callout; the first-pass baseline.
- **Test:** Top versus bottom third on 2025; judge 2026. Pass: at least 8 points of wOBA, interval excluding zero, and at least twice the placebo. Split by same pitcher still in versus a reliever, to separate "seeing the ball" from "reading this pitcher".
- **Kill if:** Under 3 points or equal to the placebo. Then the hitter has no within-day state we can see, which is itself a trust label.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He is hitless, but he has made the right call on 11 of 12 pitches. Hitters seeing it that well do better later than his line suggests."

## COG-10: A noise audit for hitters
- **Idea:** Measure how much a hitter's swing criterion wobbles from game to game, beyond chance. Call it **occasion noise**. Some hitters bring the same zone every night; others bring a different one each day.
- **Why it might be true:** Kahneman's work on judgment splits error into bias and noise `[memory]`. Baseball measures the bias (chase rate) and ignores the noise. A hitter with a stable plan is harder to pitch to and should hold his walk rate through slumps.
- **Compute:** `$PITCH`. Per batter, fit swing probability on location, count and pitch class over the season. Per game, the mean residual on borderline pitches (edge distance within 4 inches). Occasion noise = standard deviation of game means minus the binomial sampling part. Also **pattern noise**: residual deviance of his decisions from his own fitted policy.
- **Beats what:** Chase rate, and its year-to-year stability.
- **Test:** Reliability (first half versus second half, and year to year). Then: does low noise predict a smaller gap between best and worst months, and next-season walk rate beyond this season's? Pass: year-to-year correlation 0.4, and a partial correlation of 0.10 with next-season walk rate.
- **Kill if:** The above-chance variance is indistinguishable from zero for most hitters.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4. About 15 borderline pitches a game per hitter; the variance estimate needs full seasons.
- **Callout?:** No for live use. A player-page line: "The steadiest strike zone in the league."

## COG-11: The oh-fer press
- **Idea:** Test whether a hitter who is hitless late in a game swings at worse pitches, and whether some hitters press more than others.
- **Why it might be true:** People treat zero as a reference point and take risks to avoid it. Golfers putt differently for par than for birdie `[memory: Pope and Schweitzer 2011]`. A fourth at-bat at 0 for 3 is baseball's par putt.
- **Compute:** `$PITCH`. Per pitch in a batter's third or later plate appearance: his line so far today (hits, and expected hits from `estimated_ba_using_speedangle`). Compare criterion and sensitivity (COG-01) when hitless against when he has a hit, within batter, controlling count, score margin, pitcher, trip. The clean contrast: hitless with hard-hit outs (unlucky) against hitless with weak contact. A pressing story predicts both press; a "he is just bad today" story predicts only the second chase.
- **Beats what:** The streak and "due" callouts the first pass found worthless.
- **Test:** League effect on 2023 to 2024, confirm 2025, judge 2026. Pass: chase rate up at least 1 point when hitless, interval excluding zero, including in the unlucky group. Trait: odd/even reliability at least 0.3.
- **Kill if:** No shift in the unlucky-hitless group.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Zero for three with two lineouts. Hitters in that spot expand the zone by two points. He historically does not."

## COG-12: Path twins at the count
- **Idea:** A 1-2 count reached by two whiffs is not the same as 1-2 reached by two fouls or by a take and a foul. Measure how much the path changes what happens next, and whether hitters and pitchers act as if it does.
- **Why it might be true:** The path carries information (he is timing the pitch, or he cannot see it) and it carries emotion (he just took a hittable strike and regrets it). Both should move the next decision.
- **Compute:** `$WARDATA` Retrosheet `pitches` strings 1998 to 2025 for volume (C called, S swinging, F foul, B ball); `$PITCH` for the pitch details. For each count, group by the ordered path. Outcome: baseline residual for the rest of the plate appearance, next-pitch swing rate, next-pitch zone rate. Control for batter and pitcher through the residual and for pitch quality in the Statcast years.
- **Beats what:** Count-based run values (public everywhere), which treat all paths as one.
- **Test:** Develop 1998 to 2019, validate 2020 to 2025, judge 2026. Pass: at 1-2 and 2-2, the best and worst paths differ by at least 15 points of wOBA after the baseline, in both periods.
- **Kill if:** Path differences vanish once batter and pitcher identity are removed. Then it was only who gets into those paths.
- **Novelty (1–5):** 3. Pieces exist in blog posts `[memory]`; a held-out, baseline-adjusted table does not.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Two strikes on two fouls. That is a much better spot for a hitter than two strikes on two swings and misses: 30 points better."

## COG-13: Learning the umpire
- **Idea:** Measure how fast each hitter adjusts to tonight's strike zone. After a pitch off the plate is called a strike on him, does he start swinging at that spot? Does he also adjust when it happens to a teammate?
- **Why it might be true:** The zone differs by umpire (the earlier study found the fingerprint repeats at 0.6 to 0.8). A good hitter updates within a game. Updating on your own called strike is personal learning; updating on a teammate's is attention.
- **Compute:** `$PITCH`. For each pitch within 4 inches of an edge: count of earlier pitches today within 3 inches of the same location, same batter side, called strike while truly a ball; split into "on him" and "on teammates". Swing probability residual (from his own season policy, COG-10) on those counts. Per-batter slope = **zone learning rate**.
- **Beats what:** Umpire-adjusted chase rate; nothing public measures adaptation.
- **Test:** League slope on 2023 to 2024, confirm 2025. Trait reliability odd/even. Pass: league slope positive with interval excluding zero; trait reliability 0.3. Then check whether fast learners lose fewer called third strikes with wide umpires.
- **Kill if:** No league slope. Then hitters do not adapt in-game and "he's establishing the outside corner" is a myth worth labelling.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4. Sparse events per batter; the trait may be unmeasurable even if the league effect is real.
- **Callout?:** Yes. "That is the third strike called there tonight. Hitters start offering at it about now."

## COG-14: Does the battery take what the umpire gives?
- **Idea:** After a pitcher gets a strike on a pitch off the plate, measure whether he and his catcher go back to that spot, and whether going back pays.
- **Why it might be true:** A generous call is free information about tonight's zone. Using it is a decision skill for the catcher. It is the other half of COG-13: a race between the battery exploiting and the hitter adjusting.
- **Compute:** `$PITCH`. Per pitch: count of earlier "gift" strikes today within 3 inches of this location (same batter side), for this battery (`pitcher`, `fielder_2`). **Exploit rate** = lift in the share of pitches thrown to a gift region after the gift, against the pitcher's own location pattern for that count and batter side. Value = `delta_run_exp` on those pitches against his usual pitch in that count.
- **Beats what:** Catcher framing (Savant, and the earlier study's S8), which credits getting the call but not using it.
- **Test:** Reliability by catcher (odd/even, and following catchers who change teams 2023 to 2025). Value per 100 exploit pitches on 2025. Pass: catcher reliability 0.4 and positive value with interval excluding zero.
- **Kill if:** Batteries do not return to the spot more than chance, or returning has no value because hitters adjust as fast (COG-13).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Pitchers miss their target, so intent is blurred; rates will be diluted.
- **Callout?:** Yes. "He got that call an inch off the plate in the first. They have gone back there nine times since."

## COG-15: Win-stay, lose-shift on the mound
- **Idea:** Measure how strongly a battery abandons a pitch type because the last one got hit, and whether that reaction costs runs. Then split the habit between pitcher and catcher.
- **Why it might be true:** One hard-hit ball says almost nothing about the pitch. Reacting to it is outcome bias. Game-theory studies found pitchers switch too often after any pitch `[memory: Kovash and Levitt 2009]`; this asks about switching because of the result.
- **Compute:** `$PITCH`. For each pitch type's use: was the previous use of that type (same game) a whiff, a take, weak contact, or hard contact (`launch_speed` ≥ 95)? **Lose-shift index** = usage of that type in the next 10 pitches after hard contact minus after a whiff, relative to his count-adjusted norm. The sharp contrast is hard-hit out against hard-hit hit: same contact, different result. Attribution: a crossed model with pitcher and catcher effects, using catcher changes.
- **Beats what:** Pitch-mix and entropy measures (dead in the earlier study as overall traits); catcher game-calling, for which there is no accepted public number.
- **Test:** (a) Is the hit-versus-out contrast non-zero at league level? (b) Does the pitcher's run value drop on the pitches he shifts to, on 2025? (c) Reliability of the index by pitcher and by catcher. Pass: (a) interval excludes zero; (c) 0.4 for one of the two roles.
- **Kill if:** Usage after a hard-hit hit equals usage after a hard-hit out.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That is the second double off the changeup. This catcher drops a pitch after that more than any other in the league."

## COG-16: Does he know what is working?
- **Idea:** Within a game, a pitcher can change his pitch mix for a good reason (the slider has less break than usual today) or a bad one (the slider gave up a bloop single). Score each pitcher by which one he responds to.
- **Why it might be true:** The first pass showed today's physical signs carry forward and today's hits do not. A pitcher who adjusts to the signs is reading himself correctly. One who adjusts to results is chasing noise.
- **Compute:** `$PITCH`. Per pitcher-game and pitch type, through the first 40 pitches: shape deviation (speed, `pfx_x`, `pfx_z`, spin against his 30-day norm, earlier days only) and luck (`woba_value` − `estimated_woba_using_speedangle` on that type). Target: change in that type's usage share after pitch 40 against his norm for the counts faced. Per pitcher: weight on shape and weight on luck. **Self-read score** = shape weight − luck weight.
- **Beats what:** Nothing public measures in-game adjustment quality. The closest is "pitch mix change" reporting, which is descriptive.
- **Test:** Do high self-read pitchers have a smaller fade after pitch 40 (baseline residual), on 2025 and then 2026? Pass: top third beats bottom third by 8 points of wOBA after pitch 40, interval excluding zero; reliability 0.3.
- **Kill if:** League weights on both are zero (pitchers do not adjust mix in-game at all), or the score has no reliability.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "His curveball is two inches short of its usual drop and he has stopped throwing it. Good read."

## COG-17: Going back to the out pitch
- **Idea:** Measure how often a battery, in the next meeting the same night, returns to the pitch that finished the hitter last time, and whether the hitter is waiting for it.
- **Why it might be true:** The last result against this hitter is vivid and available. Hitters know that. If the return is predictable, hitters should do better against it than against the same pitch thrown cold.
- **Compute:** `$PITCH`. For batter-pitcher pairs with two or more plate appearances in a game: pitch type and zone of the final pitch in the previous one, and its result. In the next: share of two-strike pitches (and first pitches) of that same type, against the pitcher's norm for that count and batter side. Outcome on those pitches: whiff, COG-01 decision, `delta_run_exp`, against the same pitch type when it was not the previous finisher.
- **Beats what:** Batter-versus-pitcher history (carries 2%, T1). This is a within-game, pitch-level version with a mechanism.
- **Test:** Return rate above norm on 2023 to 2024, confirm 2025. Then run value of the returned pitch against control. Pass: return rate at least 3 points above norm; a cost of at least 0.5 runs per 100 such pitches would make it a finding about predictability.
- **Kill if:** No excess return rate.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He struck him out on the splitter in the second. This pair goes back to it with two strikes 60% of the time."

## COG-18: The fear tax
- **Idea:** After a hitter homers, measure how much less the pitcher (or the next reliever) challenges him in his next plate appearance, compared with a hitter who hit a ball just as hard for an out.
- **Why it might be true:** The home run is what is remembered; the 105 mph lineout is not. Both say the same about the hitter. Nibbling after only one of them is outcome bias, and it should cost walks.
- **Compute:** `$PITCH`. Pairs of consecutive plate appearances by a batter in a game. Treatment: previous ended in a home run. Control: previous ended in an out with `estimated_woba_using_speedangle` ≥ 0.9, matched on batter season, count and base-out state. Outcomes in the next: zone rate, fastball rate, first-pitch strike rate, walk, baseline residual wOBA. Per-pitcher version = his own shift.
- **Beats what:** The "respect" probe in the earlier study (S25: pitchers throw harder to better hitters), which is about the hitter's quality, not the last result.
- **Test:** League contrast on 2023 to 2024, confirm 2025, judge 2026. Pass: zone rate at least 1.5 points lower after the homer than after the matched out, interval excluding zero.
- **Kill if:** Zone rates match. Then pitchers are not outcome-biased here, and that is worth saying on air.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5. About 5,000 homers a season and a similar number of loud outs.
- **Callout?:** Yes. "He homered last time up. Pitchers throw him 3% fewer strikes now. When he lined out just as hard, they did not change a thing."

## COG-19: Tilt after a missed call
- **Idea:** Measure what a wrong call does to the next pitch. Does a pitcher who was squeezed lose location or speed? Does a hitter rung up on a ball chase more next time?
- **Why it might be true:** Anger narrows attention. The clean test exists: the same count reached by a correct call and by a wrong one.
- **Compute:** `$PITCH`. Wrong calls = called pitches more than 1.5 inches the wrong side of the edge. For pitchers: next pitch after a true strike called a ball, against the next pitch in the same count reached after a true ball. Outcomes: distance from his usual location for that type and count, `release_speed` against his game norm, `delta_run_exp`. For hitters: next plate appearance after a called third strike on a true ball, against after a called third strike on a true strike; outcome chase rate and COG-01 decision runs.
- **Beats what:** Umpire Scorecards' "favor" totals `[memory]`, which count the call's direct cost and nothing after.
- **Test:** League effect on 2023 to 2024, confirm 2025. Trait: odd/even reliability per pitcher. Pass: next-pitch run value worse by at least 0.3 runs per 100, interval excluding zero.
- **Kill if:** No difference between the twin counts.
- **Novelty (1–5):** 3. The after-effect has been looked at in articles `[memory]`; the twin-count design and a per-player trait have not, as far as I know.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He just lost a strike on a pitch in the zone. The league gives a little back on the next pitch. He never has."

## COG-20: The umpire's sequence fingerprint
- **Idea:** Give each umpire three bias numbers: how much his call depends on his own previous call (gambler's fallacy), how much it depends on where the previous pitch was (contrast), and how much his zone shrinks at 0-2 and grows at 3-0 (reluctance to decide the at-bat).
- **Why it might be true:** The first is documented at league level `[memory: Chen, Moskowitz and Shue 2016]`. The third is in Scorecasting `[memory]`. Per-umpire sizes, and whether they persist, are not published as a card.
- **Compute:** `$PITCH` called pitches joined to Retrosheet `umphome`. Per umpire: logistic of called strike on location (smooth of edge distance by edge), plus previous call in the plate appearance, plus previous pitch's edge distance, plus count indicators. Keep the three coefficients, shrunk.
- **Beats what:** Umpire Scorecards accuracy and consistency `[memory]`; the earlier study's zone-width fingerprint (S9).
- **Test:** Reliability across halves and seasons 2023 to 2025. Then on 2026, does each bias shrink under the challenge system, and by how much per umpire? (That 2026 step is new on 2026: the earlier ABS study did not test sequence effects.) Pass: season-to-season correlation of 0.4 for at least one bias.
- **Kill if:** All three are league constants with no umpire variation.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. The umpire join is the only work.
- **Callout?:** Yes. "This umpire rarely calls two strikes in a row on the edge. That last one was a strike, so this one has to be clear."

## COG-21: Umpire vigilance
- **Idea:** Measure attention, not judgment: how often an umpire misses an easy call (three or more inches from the edge), and whether that rises with elapsed pitches, long innings, blowouts or the pitch after an argument.
- **Why it might be true:** Sustained attention fades over a three-hour watch; this is a standard finding in vigilance research `[memory]`. Borderline misses are perception. Easy misses are lapses.
- **Compute:** `$PITCH` called pitches with absolute edge distance ≥ 3 inches, joined to `umphome`. Lapse = wrong call. Model on the umpire's pitch number in the game, pitches in the current half inning, absolute score margin, and whether the previous pitch was a wrong call.
- **Beats what:** Umpire Scorecards overall accuracy `[memory]`.
- **Test:** League fatigue curve on 2023 to 2024, confirm 2025. Per-umpire lapse rate reliability. Pass: lapse rate rises at least 20% from the first third of the game to the last, interval excluding zero; or the null is reported.
- **Kill if:** Flat curve and no umpire trait.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. Easy misses are rare (well under 1%), so per-umpire numbers need three seasons.
- **Callout?:** No. Too rare and too pointed for a live line. A postgame note at most.

## COG-22: Do umpires learn from being overturned?
- **Idea:** The challenge system gives an umpire instant feedback for the first time. Measure whether his zone moves, in that region, for the rest of the game after an overturn, and whether the correction lasts into his next game.
- **Why it might be true:** People learn perceptual boundaries from feedback. Before 2026 an umpire got none during the game. Some will correct at once; some will overcorrect; some will not move.
- **Compute:** 2026 game feed (`reviewDetails` on the pitch, per the earlier ABS study) joined to called pitches. For each overturn: the umpire's called-strike rate on pitches within 3 inches of that location and edge, before and after in the same game, against his own season norm; the same in his next plate assignment. Per-umpire **learning rate** and **overshoot**.
- **Beats what:** The earlier study's season-level finding that umpires call fewer strikes just off the zone under challenges (ABS7). This is the within-game mechanism.
- **Test:** Not fresh on 2026 in the strict sense: the earlier ABS study has read 2026 challenge data, though not this question. Fair plan: pre-register now, develop on the first half of 2026 only when the lead unlocks it, confirm on the second half, and judge on 2027. Pass: a same-game shift of at least 3 points in called-strike rate in the overturned region, interval excluding zero.
- **Kill if:** No shift after an overturn.
- **Novelty (1–5):** 5. The data did not exist before 2026.
- **Feasibility (1–5):** 2 today (locked data); 4 once unlocked.
- **Callout?:** Yes. "He was overturned on the low strike in the third. Since then he has not called one there."

## COG-23: The challenge as an eye test
- **Idea:** Score each hitter's and catcher's zone perception from every wrong call against them, not only the ones they challenged. A wrong call is a signal; a challenge is a "yes". That gives sensitivity and criterion (COG-01's two numbers) for challenging. Then ask three things: is it the same eye as the swing eye, which vantage sees which edge better, and did 2025 predict it?
- **Why it might be true:** The earlier study found accuracy is a skill for catchers but "not detectable" for hitters, using the overturn rate, which only counts challenges made. Using all wrong calls gives several times the sample. It also found no link to chase rate, but chase rate mixes eye and eagerness; sensitivity does not.
- **Compute:** 2026 feed challenges plus all 2026 called pitches. Per player: hit rate = challenged ÷ wrong calls against him; false-alarm rate = challenged ÷ correct calls against him within 3 inches of the edge; weight by the count's run value. Split by edge (top, bottom, inside, outside). Predictor frozen from `$PITCH` 2025: COG-01 sensitivity, and **two-strike take accuracy** = share of his two-strike takes within 3 inches of the edge that were truly balls.
- **Beats what:** Overturn rate and challenge runs (Savant leaderboard, and the earlier study's ABS4, ABS5, ABS10).
- **Test:** The 2025 features can be frozen now, before anyone on this team sees 2026 challenge data, so the cross-year test is honest: 2025 sensitivity → 2026 challenge sensitivity. Pass: correlation at least 0.25 among hitters with 150 or more borderline called pitches, interval excluding zero. The split-half and vantage parts are not fresh on 2026; confirm on 2027.
- **Kill if:** Correlation under 0.1. Then the challenge eye and the swing eye are different skills, and ABS6's null stands in a stronger form.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. Needs the lead to unlock 2026 for judging.
- **Callout?:** Yes. "Catchers see the top of the zone better than hitters do. Hitters win at the knees. This one is at the knees."

## COG-24: The manager's hook fingerprint
- **Idea:** Model when each manager pulls a starter, and report what he reacts to: round pitch counts, the last hitter's result, bad luck, the five-inning win rule, or the signs that actually predict trouble (strikeouts short of normal, fastball speed down).
- **Why it might be true:** The first pass showed which signs carry forward. A hook that follows a bloop single is outcome bias. A spike at exactly 100 pitches is a round-number habit. Staying in at four and two-thirds with a lead is the win rule.
- **Compute:** `$WARDATA` events 1998 to 2025 for volume (starter exit point, `nump` for pitch counts, score, inning, outs); `$PITCH` 2023 to 2025 for luck (`woba_value` − expected) and speed. A hazard model: probability the starter is removed before the next batter, on pitch count (with indicators at 90, 100, 110), last batter's result, luck in the last three batters, strikeout deficit through 12 batters (the first-pass feature), speed against norm, win eligibility, platoon of the next hitter. Per manager-season coefficients, shrunk. Manager from team-season (Retrosheet game logs name managers; `[memory]` that the plays file does not, so team-season is the unit unless the lead adds a manager table).
- **Beats what:** The earlier study's manager habit rates (S13) and ledger G2. Those ask how often and whether sign-based hooks win. This asks what each manager is responding to.
- **Test:** Reliability of each weight year to year for the same manager, and when a manager changes teams. Then: do managers with a high weight on true signs and low on luck allow fewer runs from the decision point to the end of the inning, on 2025 and 2026? Pass: year-to-year 0.4 on at least two weights.
- **Kill if:** Weights do not repeat for the same manager, or follow the front office (team) rather than the manager when he moves.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Hand-written logistic regression on about 4,800 starts a season is fine; the manager table is the gap.
- **Callout?:** Yes. "No manager is quicker to pull a starter after a hit. That one was a broken-bat single at 78 miles an hour."

## COG-25: The lineup card as a belief
- **Idea:** Read each manager's belief in the hot hand from his lineup cards: how much a part-time player's chance to start, and his batting slot, moves with his last week of results.
- **Why it might be true:** Hot streaks carry about 1% (first pass). A manager who benches a cold hitter or moves a hot one up is acting on a belief the data does not support. The size of that reaction is a measurable trait, and it costs platoon advantage.
- **Compute:** `$WARDATA` events 1998 to 2025: starters and slots from the first plate appearance of each lineup position (`lp`). For players with 30% to 70% start share: probability of starting on last-7-day baseline residual wOBA (from `$LAB retro_pa_residuals.parquet`), controlling opposing starter's hand, days since last start, and season quality. Team-season slope = **hot-hand belief**. Cost: platoon advantage given up on the days the slope overrode the platoon.
- **Beats what:** The earlier study's "lineup order" and "platooning" as team traits (both dead as value). This is a belief measure, not a value claim.
- **Test:** Reliability across seasons within manager; trend 1998 to 2025 (has the belief faded as analysts arrived?). Pass: year-to-year 0.3 and a visible downward league trend, or the null reported.
- **Kill if:** The slope is zero league-wide once rest and platoon are controlled.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** No for live use. A pregame note: "He is in the lineup on a 6-for-12 week. That week predicts almost nothing."

## COG-26: Runners who pick the pitch
- **Idea:** Measure whether a base stealer goes on off-speed pitches more often than the pitcher throws them, and whether that is a repeatable skill separate from speed. Add a second number: how he uses the limit on pickoff throws.
- **Why it might be true:** A slower pitch gives the catcher about a tenth of a second less. Reading the pitcher or the count to pick that pitch is a judgment. Since 2023 a pitcher has two free throws to first per batter; after the second, the runner knows a third is risky for the pitcher.
- **Compute:** `$PITCH`: infer steal attempts within a plate appearance from `on_1b` at pitch n moving to `on_2b` at pitch n+1 without a batted ball, plus `events` caught stealing. For each attempt: pitch class and `release_speed`. **Pick rate** = share of attempts on non-fastballs minus the pitcher's non-fastball rate in that count with a runner on first. Retrosheet `pitches` strings 2023 to 2025: count pickoff throws (the digit codes) before each attempt; attempt rate and success by throws used. Sprint speed from `$WARDATA savant/sprint_*.csv` as the control.
- **Beats what:** Sprint speed and stolen-base runs (Savant); the earlier study's proposed "Steal Clock", which splits credit by pitch flight time after the fact. This asks whether choosing the pitch is a skill.
- **Test:** Reliability of pick rate odd/even and year to year, beyond attempt count. Does pick rate predict next-season success rate beyond sprint speed? Pass: reliability 0.4, partial correlation 0.15.
- **Kill if:** Pick rate is zero on average (runners go on the count, not the pitch) and unreliable.
- **Novelty (1–5):** 4 for pick rate; 2 for the throw-limit part, which MLB has reported `[memory]`.
- **Feasibility (1–5):** 4. Foul balls on steal attempts are invisible, which biases toward takes.
- **Callout?:** Yes. "He goes on a breaking ball 60% of the time. The pitcher throws one here 35% of the time. He is reading something."

## COG-27: What was a runner on second worth as a spy?
- **Idea:** Before 2022 a runner on second could see the catcher's signs. PitchCom, the electronic signal system, ended that. Use the change as an experiment to price the information.
- **Why it might be true:** Teams changed signs with a man on second for a century because relay worked. If it did, hitters with a runner on second (and first base empty) should have whiffed less before 2022 than after, compared with a runner on first only.
- **Compute:** `$WARDATA` Retrosheet plays 1998 to 2025: per pitch from the `pitches` string, swinging strikes ÷ swings (S ÷ (S + F + X)), and the plate-appearance baseline residual from `$LAB`. States: runner on second only against runner on first only, same outs. Difference in differences, 2015 to 2021 against 2023 to 2025 (2022 was the adoption year `[memory]`). Check a known case first: Houston home games in 2017 should stand out in whiff rate against Houston road games `[memory: the commissioner's 2020 report]`.
- **Beats what:** No public number prices sign relay from second base that I know of `[memory]`.
- **Test:** The difference in differences, bootstrap over team-seasons. Pass: whiff rate with a runner on second rises at least 0.5 points relative to the control state after PitchCom, interval excluding zero. Then a team-level table of who gained most before 2022.
- **Kill if:** No change. Then relay from second was folklore, which is a good callout on its own.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4. The 2023 rule changes (clock, bigger bases) hit the same years; the runner-on-first control is there to absorb them.
- **Callout?:** No for live use. A feature story: "The spy on second base, and what he was worth."

## COG-28: Choice, aim and stuff
- **Idea:** Split a pitcher's run value on every pitch into four parts: what he owns (stuff), what he chose (pitch type and target for this hitter and count), how well he hit it (execution), and what happened after (luck). The **choice** part is the decision skill, and it may belong partly to the catcher.
- **Why it might be true:** Public models grade stuff and location. None grade whether it was the right pitch to throw to this hitter. Two pitchers with the same arsenal can differ in how they use it.
- **Compute:** `$PITCH`. Binned expected run value by pitch class, speed and movement bucket, location cell, count, batter side (league table; no tree models needed). Per pitcher, his own location distribution for each type and count. Choice value = expected value of the type he chose, averaged over his own location spread, against this batter's weakness cluster, minus the same for his usage-weighted average type. Execution = value at the actual location minus the average over his spread. Luck = `delta_run_exp` minus expected.
- **Beats what:** Stuff+, Location+ and Pitching+ (FanGraphs) `[memory]`; none isolates choice.
- **Test:** Reliability of choice value by pitcher, and whether it follows the catcher (catcher changes 2023 to 2025). Then next-season runs allowed beyond strikeouts, walks, xwOBA and fastball speed. Pass: reliability 0.4 and partial correlation 0.10 in two season pairs. Warning: the first-pass tournament found the pitcher season level crowded; expect this to be hard.
- **Kill if:** Choice value has reliability under 0.2. Then pitch selection, as far as we can see it, is noise.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Many bins; needs shrinkage and care with memory.
- **Callout?:** Yes. "Right pitch, wrong spot. His choices grade well tonight. His aim does not."

## COG-29: The visual diet
- **Idea:** A hitter's eye adapts to what it has just seen. Measure how different this pitcher's look (arm angle, release height, fastball speed) is from what the hitter has faced earlier today and in the last three days, and test whether a bigger contrast means worse decisions.
- **Why it might be true:** Perception recalibrates to recent input. A 94 mph fastball after six innings of 99 looks slow; a sidearm reliever after an over-the-top starter looks strange. Managers act on this; nobody has priced it per matchup.
- **Compute:** `$PITCH`. Per plate appearance: exposure-weighted mean of `arm_angle`, `release_pos_z` and fastball `release_speed` over pitches the batter saw earlier today (weight 1) and in the previous 3 days (weight 0.3). Contrast = this pitcher minus that mean, per dimension. Outcome on the reliever's first time facing him: whiff, COG-01 decision, contact-depth timing error, baseline residual.
- **Beats what:** Ledger I2 (bullpens with varied looks, at team level) and the standard "first look at a reliever" advantage.
- **Test:** Dose-response on 2023 to 2024, confirm 2025, judge 2026. Pass: top third of contrast against bottom third differs by 8 points of wOBA or 1.5 points of whiff rate on the first plate appearance, interval excluding zero; and the sign of the speed contrast fits adaptation (slower than his diet = hit harder).
- **Kill if:** No dose-response.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "This reliever's arm slot is 30 degrees lower than anything this lineup has seen tonight."

## COG-30: Thinking time on the mound
- **Idea:** Under the pitch clock, the seconds a pitcher takes before a pitch are a readout of deliberation. Measure whether pitches thrown after an unusually long pause for him are better or worse, and whether hitters decide worse when the pitcher works fast.
- **Why it might be true:** A long pause can mean a shake-off (disagreement), doubt, or a deliberate plan. Fast tempo denies the hitter time to reset. Both are testable only since timestamps and the clock.
- **Compute:** Needs per-pitch start and end times from the MLB game feed. `$PITCH` has none (`tfs_zulu_deprecated` is empty). The only held feed is 2026, locked. With the feed: gap = this pitch start − previous pitch end, same plate appearance, minus the pitcher's norm for bases empty or occupied; then `delta_run_exp`, location error against his norm and hitter decision quality on the gap.
- **Beats what:** Pitch tempo leaderboard (Savant) `[memory]`, which reports pace as a description with no link to pitch quality.
- **Test:** If the lead approves fetching the 2023 to 2025 feed: develop there, judge on 2026. Pass: a monotonic link between pause deviation and run value with interval excluding zero.
- **Kill if:** Flat.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 1 with the data held today; 4 with past seasons of the game feed.
- **Callout?:** Yes. "He took 14 seconds, long for him. Pitches after a pause like that are hit harder."

## COG-31 (meta): The bias grammar
- **Idea:** A generator that writes cognitive-bias tests by itself. It crosses a list of actors (batter, pitcher, catcher, runner, manager, umpire) with a list of biases (recency, anchoring, gambler's fallacy, outcome bias, reference points, sunk cost, contrast, omission) with a list of decisions each actor makes and a list of prior events. Each combination becomes a pre-written test with its own placebo.
- **Why it might be true:** COG-11, 15, 17, 18, 19 and 20 are all the same sentence with different words: "after event E, does actor A change decision D, compared with the same state reached without E?" A machine can write hundreds of those. The first-pass tournament failed on season statistics; this aims the same engine at decisions, where the ground is open.
- **Compute:** A table per actor of decisions (swing, pitch type, zone or not, steal attempt, hook, call) from `$PITCH` and `$WARDATA`. A table of events (hard contact, wrong call, whiff, homer, error behind him, overturn). A matcher that finds the same state with and without the event. Each test emits: league effect, per-player reliability, and a placebo (the same event happening to the opponent, or after the decision instead of before). Benjamini-Hochberg correction over the whole batch through `lib/harness.py`.
- **Beats what:** The first-pass metric tournament (P03), which generated season rates; and hand-picked bias studies.
- **Test:** Run the batch on 2023 to 2024. Count survivors against the number chance would give. Freeze survivors and judge on 2026. Pass: survivors on 2023 to 2024 exceed the chance count by at least 3 times, and at least half keep their sign on 2025.
- **Kill if:** Survivors match chance, as in the season tournament.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. The matcher is the work; each test is cheap.
- **Callout?:** Each survivor is a callout template with a trust label attached.

## COG-32 (meta): The path-twin engine
- **Idea:** A standing search for pairs of moments that are identical by every number the public uses (count, outs, bases, score, batter, pitcher) but were reached by different histories. Wherever the histories lead to different futures, the public state is missing something, and that gap is a new measure.
- **Why it might be true:** Run expectancy and count values assume the state is all that matters. COG-12 is one instance. The engine tries every history feature: path to the count, pitches seen, last pitch type, last call right or wrong, how the runner got on, how the pitcher's last inning ended.
- **Compute:** `$WARDATA` events 1998 to 2025 (`s_pre` state ids, `re_pre`, `dre`) and `$PITCH`. Enumerate history features from a short grammar (last k events, counts of event kinds, time since). For each: variance of the baseline residual explained within state, with a permutation null that shuffles histories among twins.
- **Beats what:** The base-out and count run-expectancy tables everyone uses; ledger P12 (the residual atlas), which mines outcome residuals by context, not by history.
- **Test:** Discover on 1998 to 2019, confirm on 2020 to 2025, judge on 2026. Pass: at least three history features confirmed, each worth 5 or more points of wOBA between twins.
- **Kill if:** Nothing beyond times through the order and the known pitch-count fade survives.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Feeds callouts of the form "same count, different story".

## COG-33 (meta): The ideal-observer gap miner
- **Idea:** For each decision in the game, build the best choice an informed observer would make with what the actor could know. Then, every season, let the machine search for the situations where real people stray from it the most and the most consistently. Each large, stable gap is next year's hypothesis. Use the challenge system as the yearly answer key for anything about perceiving the zone.
- **Why it might be true:** A bias is a systematic gap between a decision and the best available one. We have value tables for swing or take, steal or stay, challenge or not, pull or leave. The gaps are computable; nobody mines them. And since 2026 every overturned call is a labelled truth about who saw the pitch correctly.
- **Compute:** Value tables from COG-01 (swing), the earlier study's challenge price and steal break-even (reuse, do not rebuild), and the first-pass rest-of-outing model (hook). Per decision: gap = value of the best choice − value of the choice made. Then a tree-free search: for each context variable in a fixed list, the spread of mean gap across its levels, per actor and league-wide, with split-half reliability. Rank by reliability × size. Yearly: score every perception measure in the registry against that season's challenge outcomes.
- **Beats what:** Hand-picked decision studies; ledger P10 (the decision ledger), which records decisions but does not hunt for where they go wrong.
- **Test:** Run on 2023 to 2024; the top 10 context gaps must keep rank order on 2025 (rank correlation at least 0.5) before any goes to 2026.
- **Kill if:** Gaps do not keep their rank across seasons. Then deviations are noise around a good policy, and players are better calibrated than this lens assumes.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. It depends on the value tables being right; a wrong table produces fake biases, so each table needs its own check first.
- **Callout?:** Indirect. It produces the next list of ideas.

---

## My top 5

1. **COG-09, Is he seeing it today?** It is the direct hitter-side twin of the one finding that already passed on 2026, it is cheap, and a pass or a fail both give the callout engine a trust label.
2. **COG-07, The timing anchor and the eye-level anchor.** It uses contact depth, a column almost nobody has mined, to put a per-hitter number on the oldest belief in pitching.
3. **COG-18, The fear tax** (with COG-15 beside it). The hit-versus-equally-hard-out contrast is a clean natural experiment on outcome bias, with thousands of cases a season and a ready-made callout.
4. **COG-06, Learning the tell.** It could explain the third-time penalty with a measurable cause, and it would turn the first pass's "no pitcher has his own penalty" null into something sharper.
5. **COG-23, The challenge as an eye test.** The 2025 features can be frozen today, so it is one of the few ABS questions that can still get an honest verdict from 2026.

Close behind: COG-27 (the spy on second) for sheer strangeness and a 28-season sample, and COG-31 (the bias grammar) as the way to keep producing ideas like 11, 15, 17, 18 and 19 without a person writing each one.
