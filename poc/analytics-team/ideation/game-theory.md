# Ideation: game theory and strategy (GT)

Lens: baseball as a set of repeated games between opponents who watch each other. A pitcher chooses, a batter guesses, a runner threatens, a manager answers a manager. In a game like that, a good player mixes his choices so that the opponent cannot gain by guessing. Game theory gives one sharp test: **if a player really mixes between two options, both options must pay him the same.** Where they don't, someone is leaving runs on the table, and someone else could take them.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## What I checked before writing

- `$PITCH` 2025 has, on swings (46% of rows hold bat tracking), `bat_speed`, `swing_length`, `attack_angle` and `intercept_ball_minus_batter_pos_y_inches` (how far in front of his body the batter met or passed the ball). That last column is a readout of timing, so of what the batter was looking for.
- `$PITCH` has `if_fielding_alignment` (Standard 65%, Infield shade 26%, Strategic 9% in 2025), `fielder_2` (catcher), `n_thruorder_pitcher`, `on_1b/2b/3b`, `delta_run_exp`. `sv_id` and `umpire` are empty, so there is no pitch tempo and no umpire in Statcast. Pitchouts are nearly extinct (54 in 2025).
- Retrosheet `pitches` strings carry pickoff throws (`1`, `2`, `3`), runner going (`>`), blocked pitches (`*`), pitchouts (`P`) and the marker `.` for a play in mid plate appearance. In the first 60,000 rows of 2024 there were 3,589 throws to first. Step-offs without a throw are not coded `[memory]`, so the disengagement count is a lower bound.
- ABS challenges exist only in 2026, which is locked. Ideas that need them are marked.

## What the earlier work already settled (so I don't repeat it)

- "Unpredictable pitchers beat their stuff" was refuted as a season trait: the trait repeats at 0.85 but predicts results at r 0.02 `[read: poc/value-discovery/IDEAS.md X5]`. Tunnelling leaned refuted (X6). So none of my ideas is "entropy of pitch mix predicts ERA". Mine ask who exploits a pattern, when, how fast, and what the pattern is worth against a specific kind of hitter.
- Catcher pull on fastball share is a trait with no result effect (S18). Steal deterrence is a trait with almost no value (A17). Manager habits repeat but decision value is small (MG2, MG3). Intentional walks and pitch-arounds were priced (A21, X17). ABS challenge skill was measured on 2026 (ABS1–10).
- Batter versus pitcher history carries 2% (T1). That matters here: it means a pitcher who changes his plan because of what a batter did last time is probably over-reacting. Several ideas below use that.

Literature I lean on, all from memory: Kovash and Levitt (2009), "Professionals do not play minimax", found pitchers throw too many fastballs and switch pitches too often `[memory]`. Walker and Wooders did the same test on tennis serves, Chiappori, Levitt and Groseclose on penalty kicks `[memory]`. Those are league-level tests. As far as I know nobody publishes them per player, per count, within a game, or as a rate of learning `[memory]`.

---

## GT-01: The guess readout (seeing both sides of the guessing game)
- **Idea:** Use where the batter met the ball, front to back, to infer what he was timed for: fastball or something slower. Then build the real payoff table of "what he guessed" against "what was thrown", per count, and find who guesses well and who is guessed.
- **Why it might be true:** Pitch choice is a matching-pennies game. Until bat tracking, only the pitcher's half was visible. A swing timed for 95 that meets an 84 mile an hour changeup is far out in front; that is the guess, written in inches.
- **Compute:** `$PITCH` 2023 (second half) to 2025, rows with `bat_speed` not null. For each batter fit his own normal contact depth, `intercept_ball_minus_batter_pos_y_inches`, as a function of `release_speed`, `plate_x`, `plate_z`. The residual, scaled by speed, is his timing error; sign it as "sat fast" or "sat slow". Tabulate guess × pitch group (`pitch_type` mapped to fastball / breaking / offspeed) × count (`balls`, `strikes`) with mean `delta_run_exp`. From the table solve the two-by-two equilibrium mix per count. Player measures: batter "guess accuracy above the count's base rate", pitcher "guessed-against rate".
- **Beats what:** Chase rate and whiff rate (Baseball Savant) for the batter; pitch-mix entropy (dead, X5) for the pitcher.
- **Test:** Split-half reliability of guess accuracy by batter on 2024–2025 (pass: r ≥ 0.3). Then: does a batter's guess accuracy through June predict his July-on wOBA beyond his chase rate, whiff rate and xwOBA to date (pass: partial slope interval excludes zero on 2025). Freeze and judge on 2026.
- **Kill if:** Timing residual does not separate by pitch speed within batter (the readout is noise), or guess accuracy is just contact rate renamed (r > 0.9 with whiff rate).
- **Novelty (1–5):** 5. Public bat-tracking work covers speed, length, attack angle and "squared up" `[memory]`. I know of no published two-sided guess table `[memory]`.
- **Feasibility (1–5):** 3. Swings only, so takes are unseen; a take is also a guess. Needs care.
- **Callout?:** Yes. "He has been timed for the fastball on nine of ten swings tonight. This pitcher goes offspeed in this count more than half the time."

## GT-02: Guess hitters and react hitters (the surprise slope)
- **Idea:** For each batter, measure how steeply his results fall as the pitch becomes less expected. A steep slope marks a "guess hitter"; a flat slope marks a hitter who reacts. Predictability should only cost a pitcher against the first kind.
- **Why it might be true:** The earlier study found surprise does not pay on average. An average of a real effect on some hitters and none on others looks like nothing. Hitting coaches have always said some hitters sit on pitches `[memory]`.
- **Compute:** `$LAB` unified 2023–2025. Fit a pitch-group predictor per pitcher-season from earlier days only (`harness.py`): P(`grp` | `balls`, `strikes`, previous `grp` in the plate appearance, `stand`, runner on). Surprise = −log of the probability of the pitch thrown. Per batter regress `dre` on surprise with pitch group and count fixed effects; shrink the slope toward the league. Then the interaction: batter slope × pitcher's mean predictability.
- **Beats what:** The plain batter-and-pitcher baseline in `pa_baseline.py`; pitch-type matchup (T9, not established).
- **Test:** Slope split-half r ≥ 0.25 on 2024–2025. Interaction term improves held-out plate-appearance wOBA on 2025 after fitting on 2023–2024 (pass: gap between top and bottom fifth of the interaction ≥ 8 points of wOBA, interval excluding zero). 2026 judges.
- **Kill if:** Slopes don't repeat. That would say surprise is the same for everyone, and X5 already says that amount is zero.
- **Novelty (1–5):** 4. The trait-level version is dead; the batter-specific slope and the interaction are new to me `[memory]`.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He is one of the game's biggest guess hitters, and this pitcher is one of the easiest to guess in fastball counts."

## GT-03: The indifference gap, per pitcher and count
- **Idea:** In each count, a pitcher who mixes well should get the same run value from his fastball as from his secondary pitch. The gap between them is runs he is leaving behind, and it says which way his mix should move.
- **Why it might be true:** That equality is the core equilibrium condition. League-wide it fails toward too many fastballs `[memory: Kovash and Levitt]`. It should fail by different amounts for different pitchers, and clubs with good analysts should close their gaps.
- **Compute:** `$PITCH` `delta_run_exp` by pitcher-season × count bucket (ahead, even, behind; first pitch separately) × pitch group, with opponent-batter adjustment from `pa_baseline.py`. Gap = usage-weighted difference between the best and the most-used group, shrunk by sample size. Sum over counts for a "runs available from re-mixing" figure.
- **Beats what:** Savant's run value by pitch type, which reports the values but never asks whether they are equal where they should be.
- **Test:** (a) Does the 2023 gap predict the direction of the 2024 mix change (pass: correlation ≥ 0.2)? (b) Do pitchers who moved toward their gap gain more than those who moved away (pass: difference in run value per 100 pitches, interval excluding zero, fit 2023→2024, checked 2024→2025)? 2026 judges both.
- **Kill if:** Gaps don't repeat within season (split-half r < 0.15), or moving toward the gap gains nothing. A pitch's value falls as it is used more, so a null in (b) with a pass in (a) would mean the gap is real but already at its limit.
- **Novelty (1–5):** 4 per pitcher and count with the prescriptive test; 2 at league level.
- **Feasibility (1–5):** 4. Run values are noisy; pool counts.
- **Callout?:** Yes, on a player page: "When he's behind in the count his slider has been worth far more than his fastball, and he still throws the fastball seven times in ten."

## GT-04: The over-switch tell
- **Idea:** People asked to be random switch too often. Measure, per pitcher, how much more often he changes pitch than his own count habits would produce by chance, and test whether hitters cash it in.
- **Why it might be true:** Negative serial correlation is the classic human failure at mixing `[memory]`. A batter who has just seen a slider can shade toward fastball against an over-switcher.
- **Compute:** `$PITCH`, ordered by `game_pk`, `at_bat_number`, `pitch_number`. For each pitcher-season: observed P(same group as the previous pitch in this plate appearance) minus the value expected if each pitch were drawn independently from his count-and-hand mix. Also the longer memory: mutual information between pitch t and pitches t−1, t−2 given count. Then `delta_run_exp` on "the expected switch" versus "the unexpected repeat", within pitcher.
- **Beats what:** Pitch-mix entropy (X5), which ignores order.
- **Test:** Trait repeat r ≥ 0.4. Within-pitcher payoff: repeats by over-switchers earn the pitcher at least 0.3 runs per 100 pitches more than their switches, on held-out 2025; and the effect is larger the third time through (batters have seen the habit).
- **Kill if:** The payoff gap is zero or backwards. X5 reported surprising pitches doing slightly worse, so this may well die; the order-aware version has not been tried.
- **Novelty (1–5):** 3. The league-level fact is published `[memory]`; the per-pitcher price and the times-through interaction are not, to my knowledge.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He almost never doubles up on the curveball. He just threw one."

## GT-05: Scared off (does the battery run from the pitch that got hit?)
- **Idea:** When a batter hits a pitch type hard, measure how much less of that pitch he sees next time up, the same night. Since batter-versus-pitcher history carries almost nothing, that retreat is probably an over-reaction, and it makes the next plate appearance easier to read.
- **Why it might be true:** One loud result is vivid. Catchers and pitchers are human. Avoiding your best pitch against a hitter because of one swing shrinks your mix exactly when he knows it shrank.
- **Compute:** `$PITCH`. Trigger: `launch_speed` ≥ 100 or `estimated_woba_using_speedangle` ≥ 0.6 on pitch group g in plate appearance k of a batter against a pitcher in a game. Outcome: share of group g to that batter in plate appearance k+1, compared with the same pitcher's share to the same-handed batters in the same look (`n_thruorder_pitcher`) with no trigger. Then the batter's `delta_run_exp` in k+1, split by whether the battery retreated. Per pitcher and per catcher (`fielder_2`): a "scared-off rate".
- **Beats what:** The times-through-the-order penalty (T7) as the explanation for later-look results.
- **Test:** League effect on 2023–2024, confirmed on 2025: retreat ≥ 3 points of usage, interval excluding zero. Then the price: batters gain in k+1 when the battery retreats versus when it holds (pass: ≥ 10 points of wOBA). Control: the same trigger for a weakly hit ball of the same pitch type.
- **Kill if:** No retreat, or retreat costs nothing. A retreat that helps the pitcher would be a finding too: it would say the batter did learn something.
- **Novelty (1–5):** 5. I know of no public measure `[memory]`.
- **Feasibility (1–5):** 4. About 20,000 triggers a season with a later meeting.
- **Callout?:** Yes. "He doubled off the slider in the second. Pitchers go away from that pitch the next time up. Watch for the fastball."

## GT-06: The swing reader (pitching to the last swing's timing)
- **Idea:** A late foul on a fastball says the batter is behind. A pitcher who reads swings should throw another fastball; one who follows a script will not. Measure how much each pitcher's and catcher's next pitch depends on the timing of the previous swing, and what it earns.
- **Why it might be true:** "He was late on that, go back to it" is the oldest game-calling rule `[memory]`. Bat tracking makes the cue measurable for the first time.
- **Compute:** `$PITCH` swings with `intercept_ball_minus_batter_pos_y_inches`. Timing error as in GT-01 (early, on time, late). Next pitch in the same plate appearance: group and speed. Per battery: the lift in P(fastball) after a late swing on a fastball, and in P(slower pitch) after an early swing. Payoff: `delta_run_exp` of the next pitch when the battery "read" versus didn't, within pitcher and count.
- **Beats what:** Catcher framing runs and S18's fastball-pull trait as the only public descriptions of what a catcher adds; for pitchers, putaway rate.
- **Test:** League: does reading pay (pass: ≥ 0.4 runs per 100 next pitches, held out on 2025)? Player: reader rate split-half r ≥ 0.3 for pitchers; for catchers, does it follow the catcher across pitchers (with/without within pitcher-season)? 2026 judges.
- **Kill if:** Next-pitch choice is independent of swing timing once count and previous pitch type are fixed.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. Needs fouls and whiffs with tracking; whiff rows hold a contact-depth estimate only sometimes. Check the null rate on whiffs first.
- **Callout?:** Yes. "He was late on 97. This catcher goes right back to it more than almost anyone."

## GT-07: The batter's counter-move inside the plate appearance
- **Idea:** After a late swing, does the batter start earlier on the next one? Measure each batter's correction size, and whether big correctors get beaten by the slower pitch that follows.
- **Why it might be true:** Adjusting is a move in the game. A batter who over-corrects is predictable; one who never corrects stays late.
- **Compute:** As GT-06, but the outcome is the batter's timing error on his next swing given the same pitch group, and his whiff rate when the next pitch is slower by 8 miles an hour or more. Batter measure: correction = regression of timing error at swing t on timing error at swing t−1, same plate appearance.
- **Beats what:** Whiff rate and chase rate by pitch type (Savant).
- **Test:** Correction coefficient split-half r ≥ 0.25. Big correctors have a higher whiff rate on "slow after late-on-fast" than small correctors, controlling their overall whiff rate, on held-out 2025.
- **Kill if:** The coefficient is the same for everyone or doesn't repeat.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. Needs two tracked swings in one plate appearance.
- **Callout?:** Yes. "He cheats after he's late. The changeup is the pitch here."

## GT-08: The first-pitch game and who moves first
- **Idea:** First pitch is a two-by-two game: the pitcher chooses zone or not, the batter chooses swing or take. Estimate each side's reaction to the other inside a game: after a batter ambushes a first pitch, how do first pitches to him and to the next hitters change, and how fast?
- **Why it might be true:** An auto-taker gives away strike one; an ambusher forces the pitcher off the plate. Each side should respond to the other's last move. The speed of that response is a skill nobody lists.
- **Compute:** `$PITCH` rows with `balls`=0, `strikes`=0. Zone from `plate_x`, `plate_z`, `sz_top`, `sz_bot`. Per game, cross-lagged: the pitcher's first-pitch zone rate and fastball rate to the next five hitters after a first-pitch swing with hard contact, versus after a take; the batter's first-pitch swing rate in plate appearance 2 after a called first strike in plate appearance 1. Value each cell with `delta_run_exp` through the end of the plate appearance (sum by `at_bat_number`).
- **Beats what:** First-pitch strike rate and first-pitch swing rate (FanGraphs), which are season totals with no opponent in them. Ledger idea B2 values the first pitch by batter type; this adds the reaction.
- **Test:** Reaction exists at league level on 2023–2024 and 2025 (same sign, interval excluding zero). Then: batters facing a pitcher "pushed off the plate" by an ambush earlier in the inning walk more (pass: ≥ 1 point of walk rate). Team-level ambush plans: do lineups that swing early in the first inning see fewer first-pitch strikes in innings 2 and 3?
- **Kill if:** First-pitch choices after an ambush are the same as after a take.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Three first-pitch swings this inning. Pitchers respond by leaving the zone, and the first-pitch take is now the smart play."

## GT-09: The second-base peek premium, and its disappearance
- **Idea:** Before electronic pitch calling arrived in 2022, a runner on second could see the catcher's signs. Measure how much better batters did with a runner on second (and only there) than their baseline says, by season, and whether it vanished in 2022.
- **Why it might be true:** Sign relay from second was legal and universal `[memory]`. PitchCom removed the signs `[memory: introduced 2022]`. That is a clean before-and-after for the value of knowing what's coming, which is the price of predictability itself.
- **Compute:** `$WARDATA/events/<year>.parquet` joined to `retro_pa_residuals.parquet` on `gid`, batter, pitcher, order. Compare the tough-baseline residual `r_tough` in states with `br2_pre` occupied against states with a runner on first only or third only, same `outs_pre`, by season 1998–2025. Split home and away. Strikeout rate (`k`) and extra-base hits are the cleanest signs of knowing the pitch. The 2017 Houston home games are a known positive control for stolen signs `[memory]`.
- **Beats what:** Runners-in-scoring-position splits, which the first pass found empty as a personal trait (T4). This is a league-level, rule-dated effect.
- **Test:** Pre-registered on Retrosheet: premium for runner-on-second minus runner-on-third, 2012–2021, against 2022–2025. Pass: a drop of at least 4 points of wOBA with a bootstrap interval over games excluding zero, and a drop in the strikeout gap. Team-seasons with the biggest premium before 2022 named only as a top ten.
- **Kill if:** The premium was already zero before 2022, or did not change. Pitchers work differently from the stretch with a base open, so the runner-on-third comparison has to carry the test.
- **Novelty (1–5):** 5. I have not seen it measured this way `[memory]`.
- **Feasibility (1–5):** 5. All Retrosheet, 28 seasons.
- **Callout?:** No for live use; a strong feature story. It is settled history, so 2026 is only a consistency check.

## GT-10: Establishing and withholding (the reveal schedule)
- **Idea:** Test two old beliefs as strategy. One: "establish the fastball" early so the offspeed plays later. Two: hold a pitch back the first time through so the lineup hasn't seen it. For each pitcher measure how much of his arsenal he shows early, and whether hiding pays after the cost of a thinner first-time mix.
- **Why it might be true:** A pitch nobody in the lineup has seen carries no information for them yet. But hiding it means throwing worse pitches early. Only the net matters.
- **Compute:** `$PITCH`. Per start: share of each pitch group in the first look (`n_thruorder_pitcher`=1) against the pitcher's season share; "withheld" = a group at least 10% of his season mix thrown under a third of that rate first time through. Outcomes: `delta_run_exp` per pitch in look 1 and in looks 2–3, within pitcher across starts. For "establish": first-look fastball share above his norm → whiff rate on offspeed in looks 2–3 against his norm.
- **Beats what:** The league third-time penalty (T7) and ledger idea H4 (penalty by size of arsenal).
- **Test:** Within pitcher, withheld starts versus not: net run value over the whole start, 2023–2024 fit, 2025 check. Pass: either direction with interval excluding zero and the same sign in both. Then a pitcher-level "reveal style" and whether it repeats.
- **Kill if:** Net is zero in both. Then both beliefs are labelled "Describe", not "Expect".
- **Novelty (1–5):** 3. Familiarity by pitch type has been written about `[memory]`; the net price of a reveal plan per start has not, to my knowledge.
- **Feasibility (1–5):** 4. The pitcher may withhold because the pitch isn't working today; use bullpen-independent cues such as his first three uses to check.
- **Callout?:** Yes. "He hasn't shown the changeup yet. When he saves it like this, hitters miss it far more the second time through." Only if true.

## GT-11: Does the dugout share? (witness count versus own look)
- **Idea:** Split the times-through-the-order penalty into what a batter learned from his own earlier plate appearances and what he could have learned by watching teammates. If the dugout shares, the ninth hitter's first look should already carry part of the penalty.
- **Why it might be true:** Hitters watch from the dugout and talk. If information spreads, the penalty should track pitches the whole lineup has seen. If it is personal timing, only his own count matters.
- **Compute:** `$PITCH` per pitch: `own_seen_g` = pitches of group g this batter has seen from this pitcher tonight; `team_seen_g` = pitches of group g the pitcher has thrown to anyone tonight before this plate appearance. Regress `delta_run_exp` on both with pitcher-game and batter fixed effects (within-transform by hand; no statsmodels) and pitch count as a fatigue control. Add a long-plate-appearance externality: does an 8-pitch battle by one hitter help the next three?
- **Beats what:** Times through the order as published (order-based), and pitch count.
- **Test:** On 2023–2024, checked 2025: own-seen coefficient versus team-seen coefficient, each with intervals. Pass for "sharing": team-seen coefficient at least a third of the own-seen one. Natural check: a pinch hitter late in the game has high team-seen and zero own-seen.
- **Kill if:** Team-seen is zero. That is still a clean answer: the penalty is personal.
- **Novelty (1–5):** 4. The fatigue-versus-familiarity question is old `[memory]`; splitting familiarity into own and witnessed by pitch type is new to me.
- **Feasibility (1–5):** 4. Team-seen and pitch count are highly correlated; pitch-group variation is what separates them.
- **Callout?:** Yes. "The lineup has now seen 14 sliders. The first six hitters saw none."

## GT-12: The league's book on a new hitter
- **Idea:** When a hitter arrives, pitchers try things, then settle on a plan. Measure how many plate appearances it takes for the mix and locations thrown to a rookie to stop changing, and what happens to his results while the book is being written and after he answers it.
- **Why it might be true:** This is a search game. The league finds the hole; the hitter closes it or doesn't. "The league adjusted to him" is said constantly and never measured.
- **Compute:** `$PITCH` 2023–2025 batters with first-ever plate appearances in the window (first appearance in Retrosheet via the `register/` crosswalk). In rolling blocks of 50 plate appearances: vector of (pitch-group shares × zone thirds from `plate_x`, `plate_z` relative to `sz_top`, `sz_bot`). Distance between each block and his final-100 block; fit a decay time. Second phase: after the mix settles, his chase and whiff rates on the most-increased cell over the next 150 plate appearances = his counter-adjustment.
- **Beats what:** Rookie projections from minor-league lines; ledger idea K3 (second-year chase rate).
- **Test:** Does "book time" exist (distance falls faster than for veterans in a placebo window)? Does a rookie's counter-adjustment in his first 300 plate appearances predict his next-season wOBA beyond his first-season wOBA and xwOBA (fit on 2023 debuts → 2024, check 2024 debuts → 2025; pass: partial slope same sign both times, pooled interval excluding zero)? 2026 judges 2025 debuts.
- **Kill if:** The mix thrown to rookies is as stable from the first block as for veterans.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. About 150 debuts with enough plate appearances per season; small.
- **Callout?:** Yes. "In his first month he saw fastballs 58% of the time. It's 44% now. The league has written its book, and this is the test."

## GT-13: The series book (does a staff solve a hitter by Sunday?)
- **Idea:** Inside one series, the same advance plan is used against a hitter for three or four days. Measure whether the plan sharpens, and whether some hitters are "solved" later in a series while others solve the staff.
- **Why it might be true:** A series is a short repeated game with the same coaches watching. If adaptation happens anywhere faster than season scale, it is here.
- **Compute:** `retro_pa_residuals.parquet` 1998–2025: series = consecutive `gid`s with the same two teams at the same site. Residual `r_tough` by game number in series, for batters and separately for bullpens (relievers seen in game 1 and seen again in game 3: `pitcher` repeated against the same `batter`). With `$PITCH`: change in the location-and-mix vector thrown to a hitter from game 1 to game 3.
- **Beats what:** The plain baseline; and the folk belief in "seeing a reliever twice in a series". The earlier study's "pitchers faced per series" (section 11) was about bullpen drain, not learning.
- **Test:** League effect of game number on the residual (5M plate appearances gives tight intervals). Reliever second look within a series versus first look, same batter-pitcher pair types. Pass: ≥ 5 points of wOBA, interval excluding zero, on a held-out half of seasons; then 2026.
- **Kill if:** Flat by game number and by reliever re-look. Then "he's seen him twice this series" gets a "Describe" label.
- **Novelty (1–5):** 3. Reliever familiarity within a series has been studied for the postseason `[memory]`; I don't know a regular-season, 28-year version.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Third time he's seen this reliever since Friday. That second and third look is worth about so many points to the hitter." Only with the measured size.

## GT-14: The fear gap (how hitters are pitched versus how they should be)
- **Idea:** For each hitter compare the share of pitches he sees in the zone with the share that would be best against him given what he does with strikes and with balls. Over-feared hitters get walks they haven't earned; under-feared hitters get strikes to hit. The gap should close, and that predicts his walks.
- **Why it might be true:** Zone rate is the league's revealed belief about a hitter. Beliefs lag. A hitter whose power has gone still gets pitched around for a while; a hitter who has just found power still gets challenged.
- **Compute:** `$PITCH`. Per batter-season: zone rate seen by count bucket; his run value per pitch in zone and out of zone (`delta_run_exp`, shrunk). The league's reaction curve: zone rate as a function of a batter's in-zone damage and chase rate, fit across batters. Fear gap = zone rate seen minus the curve's value for his current-season skills (earlier-days-only, `harness.py`).
- **Beats what:** Walk rate projections based on past walk rate and chase rate; Savant's zone% is published but not compared with a best response.
- **Test:** The gap in the first half predicts the change in zone rate seen in the second half (pass: r ≥ 0.25), and the change in walk rate beyond chase rate (pass: partial slope interval excluding zero), fit on 2023–2024, checked on 2025. 2026 judges.
- **Kill if:** Zone rate seen is already explained by current skills with no lag.
- **Novelty (1–5):** 4. X17 priced semi-intentional walks by on-deck hitter; this is the standing belief about the hitter himself.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Pitchers are still treating him like last year's slugger: only 41% strikes. His bat says they can come after him."

## GT-15: Reputation lag for pitchers (free strikes and free balls)
- **Idea:** The mirror of GT-14. Batters take more against pitchers known to be wild and swing more against strike-throwers. Measure the swing rate batters offer each pitcher on pitches in the zone against what his current control deserves, and how long an out-of-date reputation lasts.
- **Why it might be true:** Batters prepare from scouting reports built on last month and last year. A pitcher who has just found the zone should collect free called strikes until the reports catch up.
- **Compute:** `$PITCH`. Per pitcher, rolling 30-day zone rate and first-pitch strike rate (earlier days only). Outcome: opponents' take rate on in-zone pitches in hitter's counts (2-0, 3-1, 3-0, 2-1) against the league curve of take rate versus pitcher's long-run zone rate. Lag = how much better last season's zone rate predicts takes than the last 30 days do.
- **Beats what:** Called-strike-plus-whiff rate (CSW, public) as an early sign of a pitcher's change.
- **Test:** For pitchers whose zone rate moved ≥ 4 points between seasons (2023→2024, 2024→2025), do opponents' takes track the old rate or the new, and for how many weeks? Pass: a measurable lag of at least three weeks with interval excluding zero. Then: does "unclaimed reputation" predict a pitcher's next-month called strikes better than CSW alone?
- **Kill if:** Batters' takes follow the last 30 days as closely as the long run.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Hitters are still taking against him like he's wild. He isn't any more. That's a free strike nearly every at-bat."

## GT-16: The bluff externality (what a wrong-count pitch buys later)
- **Idea:** An offspeed pitch in a fastball count may lose on its own. Its job could be to make later fastballs in that count safer. Measure the value of fastballs in hitter's counts before and after the pitcher first shows he will go offspeed there, in the same game.
- **Why it might be true:** A bluff in poker pays on other hands. The earlier work, and ledger idea B4, score the pitch itself; a threat is scored on what it protects.
- **Compute:** `$PITCH`. Hitter's counts = 2-0, 2-1, 3-1, 3-0. Per pitcher-game find the first non-fastball in such a count. Compare `delta_run_exp` and swing-and-damage (`estimated_woba_using_speedangle`) on hitter's-count fastballs after that moment with those before, within pitcher, controlling the look and pitch count; batters who were in the lineup at the time versus later substitutes. Placebo: a fake "first show" time drawn at random from the same pitcher's other games.
- **Beats what:** Run value by pitch type and count (Savant), which gives the bluff pitch only its own result.
- **Test:** Fit 2023–2024, check 2025: fastball run value in hitter's counts improves after the show by at least 0.5 runs per 100, interval excluding zero, placebo at zero. 2026 judges.
- **Kill if:** No change, or the placebo moves equally (then it is just game drift).
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. Hitter's-count fastballs after a show are a small slice per game; pooled it is tens of thousands.
- **Callout?:** Yes. "That 3-1 changeup missed. But he has shown it now, and his fastball in those counts gets hit less for the rest of the night."

## GT-17: The two-throw game (pickoffs as a spent resource)
- **Idea:** Since 2023 a pitcher gets two free disengagements per batter. Each throw to first spends one. Measure how runners' leads, shown by steal attempts and success, change with throws already used, and which pitchers spend their throws badly.
- **Why it might be true:** After two throws the runner knows a third failed throw is a balk. The threat is a resource; an unused threat has option value. Before 2023 the same throw was free, so the same pitchers can be compared across the rule.
- **Compute:** Retrosheet `pitches` 2023–2025 with `br1_pre` occupied and second base empty. Parse the string in order: count of `1` so far in the plate appearance, pitch index, `>` marks. Outcomes `sb2`, `cs2`, `pko1` on that pitch or the event row (rows with `pa`=0 that end in `SB2`/`CS2`/`PO1`). Attempt rate and success by throws used (0, 1, 2), runner (sprint speed from `savant/`), pitcher hand, count. Pitcher measure: steal runs conceded above expected given his throw pattern. Compare 2015–2022 for the same pitchers.
- **Beats what:** Stolen-base runs and Savant's pitcher/catcher steal metrics, which don't condition on throws used `[memory]`. A17 found deterrence worth little; this asks about the spending of a limited threat, a different thing.
- **Test:** League: attempt rate after two throws versus after none, same runner class and count (pass: ≥ 30% relative rise, interval excluding zero, each of 2023, 2024, 2025). Pitcher trait: "throw discipline" split-half r ≥ 0.3. 2026 judges with the statsapi feed, which also has step-offs.
- **Kill if:** Attempts don't depend on throws used. Step-offs being uncoded will blur it; say so.
- **Novelty (1–5):** 4. The rule's league effect is public; the per-state table and pitcher discipline are not, to my knowledge.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "That was his second throw over. From here runners go almost twice as often, and they make it."

## GT-18: The legs tax on pitch selection
- **Idea:** With a steal threat on first, catchers want fastballs. Measure how much the hitter at the plate gains from the changed pitch mix, runner by runner, and which batteries refuse to pay the tax.
- **Why it might be true:** A breaking ball in the dirt is a free base. So the runner changes the game between pitcher and batter without moving. The earlier study measured fielding "gifts" behind a fast runner (S2); this is the pitch-selection channel.
- **Compute:** `$PITCH`. Rows with `on_1b` not null and `on_2b` null. Runner sprint speed from `$WARDATA/savant/`. Fastball share and share of pitches below the zone, against the same pitcher's share to same-handed batters with bases empty in the same count. Value: the batter's `delta_run_exp` per pitch attributable to the mix change (re-weight his own by-group run values by the changed mix). Battery measure: mix distortion per unit of runner threat.
- **Beats what:** Baserunning runs (BsR, FanGraphs), which give the runner nothing for this; lineup-protection lore.
- **Test:** Dose-response of fastball share on sprint speed, 2023–2024, checked 2025 (pass: slope interval excluding zero). The batter gain ≥ 3 points of wOBA behind a top-fifth runner versus a bottom-fifth one. Runner-level credit split-half r ≥ 0.3.
- **Kill if:** Mix doesn't move with runner speed, or moves and costs nothing.
- **Novelty (1–5):** 3. "Fastballs with a base-stealer on" has been studied at league level `[memory]`; runner-level credit and battery-level refusal are new to me.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "With him on first, this hitter sees six more fastballs in a hundred. That's the runner helping without running."

## GT-19: The bunt threat (a bluff that moves the third baseman)
- **Idea:** A hitter who sometimes bunts for a hit forces the corners in. Measure whether hitters gain on ordinary ground balls in the seasons they show the bunt more, compared with their own other seasons.
- **Why it might be true:** A threat changes the defence even when it isn't used. The value shows up on other plays, so no bunt statistic can see it.
- **Compute:** Retrosheet `bunt`, `sh`, `loc`, `hittype`, `single` 1998–2025: bunt-for-hit attempts with bases empty or two out (not sacrifices) per batter-season. Outcome: his hit rate on ground balls with `loc` on the left side (5, 56, 6) in non-bunt plate appearances, within batter across seasons, with a sprint-speed or age control. From 2023, `$PITCH` `if_fielding_alignment` and `hc_x`, `hc_y` for the same thing with alignment labels.
- **Beats what:** Bunt-hit average and the run value of bunts (public), which count only the bunts.
- **Test:** Within-batter panel over 28 seasons: seasons in his top third for bunt attempts versus his bottom third; pass: ≥ 10 points of ground-ball hit rate on that side, bootstrap over batters. Held out: fit 1998–2015, confirm 2016–2025.
- **Kill if:** No within-batter difference. Speed decline with age can fake it, so the age control must hold.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. `loc` coverage is uneven by era `[memory]`; check before running.
- **Callout?:** Yes. "He's bunted for a hit nine times this year. The third baseman is two steps in, and that's worth hits on balls he swings at."

## GT-20: Shade-proof hitters, and how fast a hitter answers the shade
- **Idea:** Under the 2023 limits teams still shade infielders. Treat it as a game: the defence picks shade or standard, the hitter picks where to hit it. Find hitters whose results don't depend on the shade, hitters who are hurt, and hitters who change their spray once shaded more.
- **Why it might be true:** A defence's alignment is a bet on the hitter's habits. A hitter who can go the other way makes the bet lose. The defence should stop shading him; whether it does, and how quickly, is measurable.
- **Compute:** `$PITCH` balls in play with `if_fielding_alignment`, `hc_x`, `hc_y` (spray angle), `bb_type`, `estimated_ba_using_speedangle`. Per batter: hits minus expected hits on ground balls, shaded versus standard. Indifference check: the defence's outcome should be equal under both alignments for a hitter it mixes on. Reaction: change in his pulled-ground-ball share in the 100 plate appearances after his shade rate rises.
- **Beats what:** Outs Above Average (Savant) by team for positioning; ledger D1 handles credit, not the game.
- **Test:** Batter "shade cost" split-half r ≥ 0.3 on 2023–2025 pooled. Teams' shade rate against a hitter next season moves toward his measured cost (pass: r ≥ 0.2, 2023→2024 and 2024→2025). 2026 judges.
- **Kill if:** Shade cost doesn't repeat. Alignment labels are coarse; that may be why.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Teams shade him four times in ten and it has not cost him a hit all year."

## GT-21: Platoon moves priced with the splits that are real
- **Idea:** The first pass found a pitcher's own platoon split is real and a batter's mostly is not. Re-price every late-inning pinch-hit and relief move with that knowledge, and score managers on whether they chase the real edge or the fake one.
- **Why it might be true:** Managers play a move-and-counter-move game for the platoon edge. If the edge they chase is the batter's (mostly noise), they pay the pinch-hit penalty for nothing. If they target pitchers with big true splits, they gain.
- **Compute:** `$WARDATA/events` 2010–2025: substitutions from changes in `batter` for a lineup slot `lp` and in `pitcher` mid-game, inning 7 on, `li` ≥ 1.5. Pitcher true split from P13's method (shrunk split from `retro_pa_residuals.parquet`, earlier days only). Value of each move = expected wOBA change using the pitcher's true split and the league split for batters, minus a pinch-hit penalty estimated in-sample. Manager and team measure: edge gained per high-leverage plate appearance, and who made the last move.
- **Beats what:** Raw "platoon advantage percentage" (Baseball Reference team pages) and the earlier study's habit rates (MG2), which count moves without pricing them correctly. G4 asks whether pinch-hitting gains at all; this says which ones should.
- **Test:** Moves with high priced value produce better residual outcomes than moves with low priced value (pass: top third minus bottom third ≥ 10 points of wOBA, fit 2010–2019, checked 2021–2025). Team measure repeat year to year; honest note that MG3 found decision value small, so expect a team-season SD well under one win.
- **Kill if:** Priced value doesn't order realised outcomes better than "has the platoon edge, yes or no".
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. Bench availability is unknown from this data; score only moves made.
- **Callout?:** Yes. "He's sending up a left-handed bat. Against this reliever that matters; his split is one of the real ones."

## GT-22: The two-strike trade (how much swing to give up)
- **Idea:** With two strikes, hitters shorten up: less bat speed for more contact. Each hitter has his own exchange rate between the two. Compare the trade he makes with the trade his own exchange rate says is best.
- **Why it might be true:** It is a decision against the pitcher's putaway pitch. Some hitters give up power and gain little contact; others never shorten and strike out. The best policy differs by hitter and by pitcher.
- **Compute:** `$PITCH` swings with `bat_speed`, `swing_length`, by `strikes` < 2 versus 2. Per batter: change in mean bat speed and swing length with two strikes; his own within-batter slope of contact probability and of `estimated_woba_using_speedangle` on bat speed (from swing-to-swing variation at the same pitch speed and location bucket). Optimal shortening from those slopes and the count's run values; deviation = actual minus optimal.
- **Beats what:** Two-strike strikeout rate and contact rate; the earlier C1 and T17 (two-strike contact adds nothing at season level).
- **Test:** Shortening amount is a trait (split-half r ≥ 0.5, likely). The deviation predicts two-strike run value per pitch on held-out months beyond strikeout rate and xwOBA (pass: partial slope interval excluding zero on 2025). 2026 judges. T17's null is a warning.
- **Kill if:** Within-batter bat-speed variation doesn't predict contact (then there is no exchange rate to price).
- **Novelty (1–5):** 4. Bat speed by count has been written about `[memory]`; a per-hitter best-response test has not, to my knowledge.
- **Feasibility (1–5):** 3. Swing-to-swing bat speed also reflects pitch location and being fooled; needs the timing control from GT-01.
- **Callout?:** Yes. "With two strikes he gives up four miles an hour of bat speed, more than almost anyone, and it buys him very little contact."

## GT-23: The 0-2 waste audit
- **Idea:** At 0-2, score each pitcher's choice between attacking and wasting a pitch against the particular hitter's chase habit, as a best response. Some pitchers waste against hitters who never chase; some attack hitters who would have chased.
- **Why it might be true:** The waste pitch is a habit handed down, not a calculation `[memory]`. Its value depends wholly on the opponent, which makes it a clean best-response test.
- **Compute:** `$PITCH` rows `balls`=0, `strikes`=2. Location class from `plate_x`, `plate_z`, `sz_top`, `sz_bot`: in zone, edge-chase (within 6 inches), waste (beyond). Batter's two-strike chase rate from earlier days. Expected run value of each class against chase-rate thirds, from the rest of the league. Pitcher measure: runs lost against the best class for the hitter in front of him, per 100 0-2 pitches. Catcher version with `fielder_2`.
- **Beats what:** Putaway rate (Savant) and 0-2 results.
- **Test:** Pitcher measure split-half r ≥ 0.3; predicts his held-out 0-2 run value and his strikeout-minus-expected on plate appearances that reach 0-2 (fit 2023–2024, check 2025). 2026 judges.
- **Kill if:** Value doesn't vary by batter chase type, so there is no best response to miss.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "This hitter chases less than anyone with two strikes. A waste pitch here is just a ball."

## GT-24: Challenge reserve effects (2026 only; marked)
- **Idea:** Under the challenge system, each side's remaining challenges are a visible resource. Test whether hitters and catchers behave differently on borderline pitches when the other side has none left, and whether the called zone itself drifts.
- **Why it might be true:** A catcher's framing only matters on pitches that won't be overturned. When the batting side is out of challenges, framing is back at full value and the edge of the zone is "live" again. That is a game state nobody shows.
- **Compute:** Needs the 2026 game feed (`statsapi_1_2026/`, review details per pitch). Called-strike rate on pitches within 2 inches outside the zone by batting side's challenges left (0 versus ≥ 1), within umpire and count; catcher framing runs by the same split.
- **Beats what:** Framing runs (Savant) and the earlier study's ABS7, which gives one season-wide discount.
- **Test:** Cannot be developed: there is no pre-2026 data on this machine. It could only be pre-registered blind and judged once on 2026, or developed on 2026 and judged on 2027. Pass mark if pre-registered: called-strike rate just off the zone at least 3 points higher with zero challenges left, interval excluding zero.
- **Kill if:** No difference by challenges left.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 1 now, 4 once 2026 is allowed. Not fresh on 2026 if the ABS study's tables are consulted first.
- **Callout?:** Yes. "They're out of challenges. The edges of the zone belong to the catcher again."

## GT-25: Meta: the indifference auditor
- **Idea:** A standing machine that lists every choice in baseball where a player or manager mixes between two options, and each season tests the one condition equilibrium demands: the two options pay the same. Every persistent inequality becomes a named inefficiency, and each player's distance from the balance point becomes a candidate measure.
- **Why it might be true:** The test is the same everywhere: swing or take by zone and count, fastball or not by count, go or hold by throws used, shade or not, pinch-hit or not, challenge or not. GT-03, 08, 17, 20 and 23 are single cases. A generator can produce hundreds, and unlike the failed 420-stat tournament each one comes with a mechanism and a prediction about direction.
- **Compute:** A table of decision nodes, each defined by (data source, state columns, the two actions, the payoff column, the unit that decides). For each node and season: payoff difference with a bootstrap interval; per-decider deviation, shrunk; next-season movement of the mix. Run over `$PITCH` and Retrosheet with the multiple-comparison correction in `harness.py`.
- **Beats what:** The metric tournament (P03), which searched season statistics with no theory and found nothing.
- **Test:** Of the nodes with a significant gap in 2023–2024, what share keep their sign in 2025 (pass: ≥ 70%, where chance is 50%)? Do league mixes move toward the better-paying action over time (pass: more than half do)? Freeze the node list, judge on 2026.
- **Kill if:** Sign persistence is near 50%.
- **Novelty (1–5):** 5 as a machine.
- **Feasibility (1–5):** 4. The engine is simple; defining nodes well is the work.
- **Callout?:** Indirect. It feeds callouts such as "the league still takes too many 3-0 fastballs".

## GT-26: Meta: the reaction-function miner
- **Idea:** For every pair of "something one side just did" and "something the other side does next", measure automatically whether the second depends on the first, at what delay (next pitch, next plate appearance, next game, next series), and what the response is worth. The output is a ranked map of who adapts to whom, and how fast.
- **Why it might be true:** Adaptation is the open ground the first pass pointed at, and it has a natural shape: cross-lagged dependence. GT-05, 06, 07, 08, 12 and 13 are hand-picked cases. A miner finds the ones nobody thought of.
- **Compute:** Event streams from `$PITCH` (per pitch: group, zone cell, swing or take, timing error, result) and Retrosheet (per plate appearance and per game). For each ordered pair of signals and each delay: conditional mutual information given count and identity, with a shuffled-time placebo; then run value of the responder's move. Keep pairs that pass in two seasons; emit a player-level "reaction strength" for each.
- **Beats what:** Hand-written hypotheses; and the season-level tournament.
- **Test:** Pairs found on 2023–2024 are re-tested on 2025; pass: at least a third replicate against a placebo replication rate under 10%. Survivors are pre-registered for 2026.
- **Kill if:** Replication is no better than the placebo's.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. The pair space is large; cap it at a few hundred pairs to stay inside one core and 15 minutes a run.
- **Callout?:** Indirect.

## GT-27: Meta: adaptation speed after a rule change
- **Idea:** Every rule change resets a game: the 2020 three-batter minimum, the 2023 clock, bigger bases, pickoff limit and shift limits, the 2026 challenge system. Measure how quickly each team and player moved to the new best play after each one, and test whether fast adapters at one change are fast at the next.
- **Why it might be true:** A rule change is the only time everyone starts out of equilibrium on the same day. Speed of re-learning is a real organisational skill, and next year's rule changes make it forecastable.
- **Compute:** Retrosheet 2019–2025 and `$PITCH`. For each change define the behaviour and its new best level: steal attempt rate by runner speed (2023), throws to first per runner (2023), alternating-hand lineup share late (2020), shade rate (2023). Per team: weeks until its rate reaches 80% of its eventual season-two level. Per player for steals. Correlate speeds across changes.
- **Beats what:** Nothing public measures this `[memory]`. The earlier study proposed rule changes as a truth test for attribution (R3A-5), a different use.
- **Test:** Cross-change correlation of team adaptation speed (2020 change versus 2023 changes; pass: r ≥ 0.3 across 30 teams, which is a weak sample, so report the interval). The real judge: speed on the 2023 changes predicts speed of ABS challenge uptake in 2026.
- **Kill if:** Speeds are uncorrelated across changes.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. Thirty teams and a handful of changes; low power, said plainly.
- **Callout?:** No. A feature piece each time a rule changes.

## GT-28: Blowout honesty (who keeps playing the real game)
- **Idea:** With a big lead, pitchers "challenge" hitters with strikes. That changes the game the hitter is in. Measure how much each side's choices shift by score margin, who exploits it, and how much of some hitters' season lines comes from games already decided.
- **Why it might be true:** When the run matters little, the pitcher's best play is strikes. A hitter who notices should swing early. Some will, some won't, and the gains are real statistics earned against an opponent who has stopped mixing.
- **Compute:** `$PITCH` `bat_score_diff`, `inning`, `bat_win_exp`: zone rate and fastball rate by margin (|diff| ≥ 5 from the sixth on), within pitcher. Batter swing rate at first-pitch strikes in those states against his norm. Batter measure: share of his season run value above average that came at win expectancy under 5% or over 95%.
- **Beats what:** Leverage-adjusted lines such as WPA/LI (FanGraphs), which reweight but don't show the change in how he was pitched.
- **Test:** Pitcher shift exists (pass: zone rate up ≥ 2 points, each season). Batter "garbage-time lift" split-half r ≥ 0.2. Does removing decided-game plate appearances improve prediction of his next-season wOBA (pass: lower error on 2024→2025 than using all plate appearances)?
- **Kill if:** Removing them doesn't help prediction, which the dead clutch result (T3) suggests is likely. Then it is a "Describe" fact.
- **Novelty (1–5):** 2.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Up seven, pitchers fill the zone. He swings at the first strike more than anyone in these spots."

---

## Counts against the brief

- "Huh, nobody does that": GT-01, 05, 06, 07, 09, 16, 19, 27.
- Live callouts: GT-01, 04, 05, 06, 08, 10, 11, 13, 17, 18, 23 and others marked yes.
- Meta: GT-25, 26, 27.
- Honest weak spots: GT-04 and GT-28 lean on ground the earlier work found barren. GT-24 cannot be developed without opening 2026. GT-01, 06, 07 and 22 rest on one column of bat tracking that I have checked exists but have not checked for noise.

## My top 5

1. **GT-09, the second-base peek premium.** It is the cleanest measurement anyone could make of what knowing the pitch is worth, it runs on 28 seasons of data we already hold, and the answer is a story either way.
2. **GT-05, scared off.** It is cheap, it turns the dead batter-versus-pitcher fact into a live read on the next plate appearance, and it gives a callout a fan can check with his own eyes one pitch later.
3. **GT-01, the guess readout.** It is the only idea here that shows both halves of the guessing game, and GT-02, 06, 07 and 22 all get easier once its timing measure exists.
4. **GT-17, the two-throw game.** The rule created a countable resource in 2023, the Retrosheet strings already hold it, and the callout is immediate and true the moment the second throw happens.
5. **GT-25, the indifference auditor.** It replaces the failed blind tournament with a generator in which every candidate has a mechanism and a predicted direction, so the machine keeps producing testable measures each season.
