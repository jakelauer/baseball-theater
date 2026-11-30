# Brainstorm D: pitch-level ideas

## Summary (max 250 words; the lead reads this first)

I propose 18 ideas built on single pitches, not whole plate appearances. Eight are things I believe are unpublished (marked **[novel]**). I ran two small checks (`explore1.py`, `explore2.py`) on Retrosheet 2015-2019 and looked at the first Savant files.

What I saw:

- **Two Savant fields are empty.** `sv_id` (the pitch timestamp) and `umpire` are blank in the export so far. A pitch-clock "tempo" stat from timestamps is therefore not possible, and umpire identity must come from Retrosheet (`umphome`, game level).
- **Savant has useful fields that WAR ignores.** Bat speed, swing length, attack angle, arm angle, fielder alignment (shift), times-through-order count and `delta_run_exp` are all present. Bat tracking is only about 45% filled on the day I looked.
- **First-pitch strike rate is a repeatable pitcher skill.** Odd/even-game split-half r = 0.45 (1,540 pitcher-seasons, 100+ PA per half, 2015-19).
- **Umpires move strikeouts-minus-walks, not runs.** Split-half r = 0.34 for K-BB rate, 0.08 for runs per PA (198 umpire-seasons, 15+ games per half). So an "umpire-neutral schedule" is worth testing, but runs per game are too noisy to show it.
- **Pickoff throws follow the runner.** There were 0.25 throws to first per PA with a runner on first. The 0.018 reported with first base empty is probably a coding artefact in my `br1_pre` test, not real.

Every idea below is "proposed", none is tested. Top picks by value of information per cost: (1) the pitch-by-pitch run ledger, (2) one conserving called-strike model (catcher, umpire, hitter and pitcher), (3) swing/take decision value, (4) bat-speed vs pitch-speed contact decomposition, (5) batted-ball gap ownership with an explicit luck bucket, (6) catcher blocking moved off the pitcher's wild-pitch line.

## Verdict table

| id | idea | status | one-line evidence |
|---|---|---|---|
| P1 | Pitch ledger: every pitch's count-state run swing split pitcher / batter / catcher / umpire | proposed | Exact telescoping sum by construction; needs a count-state run table |
| P2 | One conserving called-strike model (catcher, umpire, hitter reputation, pitcher reputation) **[novel as a single conserving model]** | proposed | Umpire effect is real for K-BB (r = 0.34) |
| P3 | Swing/take decision runs | proposed | Known idea, twist is the conservation split |
| P4 | Command: miss distance from an inferred target, split by catcher | proposed | Needs Savant only |
| P5 | Tunnelling (release and early-flight similarity of consecutive pitches) | proposed | Known idea [memory]; twist is out-of-sample whiff test |
| P6 | Predictability: out-of-sample pitch-type forecast and its payoff | proposed | Savant only |
| P7 | Catcher pitch-calling via within-pitcher mix shift when the catcher changes **[novel]** | proposed | Needs pitcher-catcher switchers |
| P8 | Manager-leave-in transfer: late-start runs above the pitcher's own fatigue curve go to a manager bucket **[novel]** | proposed | `n_thruorder_pitcher`, velocity decay |
| P9 | Pickoff-throw deterrence value | proposed | 0.25 throws/PA with runner on first (seen) |
| P10 | Runner-going pitch tax (`>` in the pitch string) **[novel]** | proposed | Retrosheet only |
| P11 | Contact physics split: bat speed vs pitch speed in exit velocity **[novel]** | proposed | Bat speed exists (2023+) |
| P12 | Batted-ball gap ownership: pitcher / fielder / park / luck, with a stated luck bucket **[novel in its conserving form]** | proposed | Uses `launch_speed`, `launch_angle`, `hc_x`, `hc_y`, alignment |
| P13 | Positioning above average (shift, depth) as a separate bucket from fielders **[novel as a conserved bucket]** | proposed | `if_fielding_alignment`, `of_fielding_alignment` |
| P14 | Blocking above average (moves credit pitcher to catcher) | proposed | Retrosheet `*` flag has 18,336 uses in 2019 |
| P15 | Umpire-neutral expected wins (umpire as part of the schedule) **[novel]** | proposed | K-BB r = 0.34, runs r = 0.08 |
| P16 | Pitches-seen tax: starter exits sooner when hitters make him throw more **[novel]** | proposed | Retrosheet pitch counts |
| P17 | Two-strike survival (foul-ball skill) | proposed | Retrosheet only |
| P18 | First-pitch strategy value | proposed | First-pitch strike rate r = 0.45 (pitcher side, seen) |

## Details

### Shared tools (used by many ideas)

- **Count-state run value, `RV(count, base-out state)`.** The average runs left in the inning after a pitch that leaves a given count and base-out state. Build it from Retrosheet plays: for each PA, the run value of its final event, averaged over every PA that passed through each count. The count path comes from the `pitches` string. Fit on 1998-2014.
- **Retrosheet `pitches` codes** [read: the string counts in `explore1.py`'s run, codes by memory of the Retrosheet spec, mark [memory]]: B ball, C called strike, S swinging strike, F foul, X in play, T/L/M/V/H/P/O other strike or foul types, `1`/`2`/`3` pickoff throw to that base, `+` catcher pickoff, `*` the next pitch was blocked, `>` runner going, `.` marks a play not involving the batter, `N` no pitch. 2019 counts: B 270,618; F 132,128; X 125,812; C 122,863; S 83,320; `.` 35,707; `*` 18,336; `1` 17,202.
- **Holdout.** Retrosheet ideas: fit 1998-2014, test 2015-2025 (flag 2020). Savant ideas (2021-2025 only): fit 2021-2023, test 2024-2025; if fewer seasons exist, fit odd game-days and test even game-days.
- **Savant fields confirmed present** in the first raw files: `pitch_type, release_speed, release_pos_x/y/z, release_extension, pfx_x/z, vx0..az, plate_x/z, sz_top/bot, zone, description, events, launch_speed, launch_angle, hc_x, hc_y, delta_run_exp, delta_pitcher_run_exp, fielder_2..9, if_fielding_alignment, of_fielding_alignment, bat_speed, swing_length, attack_angle, swing_path_tilt, arm_angle, n_thruorder_pitcher, miss_distance`. **Empty so far:** `sv_id`, `umpire`.

### P1. The pitch ledger: "who won this pitch?"
- (a) Fan pitch: every pitch moves the count, and the count has a run price. Show who moved it, the pitcher, the hitter, the catcher or the umpire.
- (b) Definition: for each pitch, `dRV = RV(count_after) - RV(count_before)` using the count-state table. Savant already ships `delta_run_exp` per pitch, which is a version of this (known, [memory]). Split `dRV` into parts by a location model: P(called strike | location, count, umpire, catcher, batter, pitcher, park). Pitcher gets the expected part from location and pitch type. Catcher gets the framing part. Umpire gets the part due to his zone. Hitter gets the swing/take part (P3). The parts are residual-linked so they sum to `dRV` exactly.
- (c) WAR credits a PA's end, not its steps. Steps show who earned the state before the final event, which currently goes to whoever ended the PA.
- (d) Conservation: the sum of the per-pitch parts over a PA equals the PA's total run change (telescoping), so it re-slices the existing pool rather than adding. Credit moves from "whoever ended the PA" to the earlier pitch winners.
- (e) Test: do per-pitch pitcher parts on odd games predict even-game parts (split-half) and, summed, reconstruct other-half team runs allowed better than the PA-end version? Refuted if the pitcher part's split-half r is below the PA-end version's.
- (f) Confounders: count-state value is itself an average over hitters; a hitter ahead in the count is partly selected.
- (g) Data: Retrosheet for the ledger; Savant for the location split.

### P2. One conserving called-strike model **[novel as a single zero-sum model]**
- (a) Fan pitch: a called strike is a gift from four people. Split it fairly.
- (b) Definition: on taken pitches in Savant (`description` in called_strike / ball), fit P(strike) with a smooth function of `plate_x`, `plate_z` scaled by `sz_top`, `sz_bot`, plus random effects for catcher (`fielder_2`), pitcher, batter and (via Retrosheet `umphome` joined on date and team) umpire. Run value of a flip is `RV(count+strike) - RV(count+ball)`. Each effect's credit = sum of its estimated shift in P(strike) times that run value over its pitches. Constrain the effects to sum to zero over the league-season so nothing is created.
- (c) Framing is known [memory: Baseball Prospectus catcher framing]; so are umpire zones. Nobody I know puts both, plus batter and pitcher reputation, in one model whose parts add up to the called-strike pot. Without it a catcher is credited for a pitcher's reputation, or the reverse.
- (d) Conservation: today's pitcher credit (runs allowed on walks/strikeouts) loses the framing part to the catcher; the umpire part moves to a no-player "luck" bucket. Moves credit pitcher to catcher, and some to no one.
- (e) Test: catcher effect split-half by odd/even game-days, and catcher effect when the catcher changes team (does it travel?). Refuted if the pitcher-reputation effect absorbs the catcher effect to under about 20% of its size, or if the catcher effect does not travel.
- (f) Confounders: pitch location target (a catcher setting up off the edge), count, and the umpire join (Retrosheet has `umphome` per game, not per pitch, so ball/strike calls by a different umpire after an injury are rare noise).
- (g) Savant pitch-level (catcher, plate location) + Retrosheet `gameinfo` for umpires. The Savant `umpire` column is empty in the export so far.

### P3. Swing/take decision runs
- (a) Fan pitch: did the hitter swing at the right pitches?
- (b) Definition: from Savant, model the run value of a swing (`E[delta_run_exp | swing, location, count, pitch type]`) and of a take (strike or ball odds times the count price) at each location and count. A hitter's decision runs = sum of `max(swing, take) - actual choice` regret, or signed version above the league's average decision.
- (c) The known Savant swing/take idea [memory] values the pitch; the twist is that the pitcher keeps the credit for placing the pitch, and the hitter only gets what he chose given where it was.
- (d) Conservation: moves credit from the hitter's final-event wOBA to the decision, and it nets out because both are inside `dRV` of P1.
- (e) Test: per-hitter decision value split-half r; refuted if below ~0.3 over 600 pitches per half.
- (f) Confounders: hitters know the pitcher's tendencies; the zone model must be pitcher-aware.
- (g) Savant pitch-level.

### P4. Command: miss distance from an inferred target
- (a) How often does a pitcher miss his spot? Famous idea (Command+/Location+, [memory]); the twist is to split the miss between pitcher and catcher.
- (b) Definition: per pitcher, pitch type and batter hand, fit a mixture of 2-3 target clusters on (`plate_x`, `plate_z`) (call each cluster's centre a target). Miss = distance from the nearest cluster centre. Catcher effect = change in miss when the same pitcher throws to a different catcher (within-pitcher). Run cost of a miss = run value of the location.
- (c) A pitcher who has no command pays in walks and hard contact; one who has command is credited only for outcomes today.
- (d) Conservation: descriptive, or shifts credit from fielders (hard contact) to the pitcher; no net change.
- (e) Test: miss split-half r, and whether miss predicts next-half walk rate beyond the pitcher's own earlier walk rate. Refuted if the added predictive r is below 0.05.
- (f) Confounders: pitch type mix shapes targets; intentional waste pitches.
- (g) Savant pitch-level.

### P5. Tunnelling
- (a) Fan pitch: two pitches that look identical until the last moment.
- (b) Definition: from `vx0, vy0, vz0, ax, ay, az, release_pos_*`, compute each pitch's position at 20 ft and 23 ft before the plate, and the distance between consecutive pitches in a PA at those marks versus at the plate. Tunnel ratio = distance at 23 ft over distance at the plate.
- (c) Known [memory: Baseball Prospectus "tunneling", 2015]; I add the out-of-sample whiff-rate lift after a high-ratio pair.
- (d) Descriptive, outside WAR.
- (e) Test: odd/even-game split-half of a pitcher's average ratio; whiff rate after high-ratio pairs on held-out seasons. Refuted if r < 0.2 or the whiff lift's interval includes zero.
- (f) Confounders: pitch types that are inherently similar early (fastball/cutter).
- (g) Savant pitch-level.

### P6. Predictability: how guessable is a pitcher?
- (a) If the hitter can guess it, he hits it.
- (b) Definition: train a simple model (multinomial logistic on count, previous pitch, runners, batter hand, TTO) on 2021-23 to predict `pitch_type`; for a pitcher, predictability = mean model probability of the pitch thrown, on held-out 2024-25. Payoff: wOBA allowed in the top vs bottom third of predictability, within pitcher.
- (c) The pitcher whose league-typical choice is wrong more often is better than his stuff alone says.
- (d) Descriptive, or a credit shift pitcher to catcher if P7 shows the catcher calls it.
- (e) Test: a pitcher's predictability split-half r; refuted if the payoff within pitcher is flat (interval around zero).
- (f) Confounders: arsenal size, and a pitcher with one great pitch is predictable but fine.
- (g) Savant pitch-level.

### P7. Catcher pitch-calling **[novel]**
- (a) Which catchers change what their pitchers throw, and does it work?
- (b) Definition: for pitchers with 300+ pitches to each of two catchers (`fielder_2`), compute the mix shift (chi-square distance or Jensen-Shannon divergence on pitch type by count) and the run-value difference (`delta_pitcher_run_exp`) between catchers, within pitcher. Catcher call effect = average over his pitchers.
- (c) Today a pitcher gets all credit for his pitch choice. If the catcher chooses, some belongs to him.
- (d) Moves credit pitcher to catcher only on the part that travels with the catcher.
- (e) Test: catcher call effect split-half across pitchers (odd vs even pitchers). Refuted if r near zero, which I think is likely; report it either way.
- (f) Confounders: managers assign catchers to certain starters; fatigue and day/night; the pitch-calling is often from the dugout (pitch-com devices since 2022, [memory]).
- (g) Savant pitch-level.

### P8. Manager leave-in transfer **[novel]**
- (a) Was the pitcher bad, or did the manager leave him in too long?
- (b) Definition: per pitcher, fit a within-start fatigue curve: run value allowed per PA vs pitch count and `n_thruorder_pitcher`, plus release-speed drop from his own first-inning level. PAs after the point where his own curve crosses the average reliever's are "leave-in" PAs. Runs above the reliever baseline in those PAs go to a manager bucket instead of the pitcher.
- (c) The third-time-through penalty is known [memory: Tom Tango, The Book]. Pitchers get blamed for decisions they did not make.
- (d) Moves credit from pitcher to a non-player bucket, so team totals still match (expected wins use all runs).
- (e) Test: does the pitcher's own early-start rate predict his late-start rate on held-out starts better than his whole-start rate does? Refuted if not.
- (f) Confounders: managers know more than we do (a pitcher on a pitch limit, a short bullpen).
- (g) Savant pitch-level (`n_thruorder_pitcher`, velocity) or Retrosheet pitch counts.

### P9. Pickoff-throw deterrence value
- (a) Do throws to first buy anything?
- (b) Definition: Retrosheet, runner on first with first-base open ahead only. Count `1` throws before each PA's pitch and compare steal attempt rate, success rate, and the pitcher's run value in the PA, between PAs with 0, 1, 2+ throws, within pitcher-runner pairs. Value = runs saved by the change in attempts times the run swing of an attempt.
- (c) A pitcher who holds runners well is invisible in WAR except in `sb`/`cs` lines.
- (d) Moves credit between pitcher and catcher on steals (the prior study splits them half-half, `poc/war/REPORT.md`, line 88).
- (e) Test: per-pitcher throws-effect split-half r; refuted if r < 0.15.
- (f) Confounders: runner speed (select with `savant/` sprint speed), score, pitch-clock rules from 2023 [memory: limits on disengagements].
- (g) Retrosheet only (plus sprint speed leaderboards for confounders).

### P10. Runner-going pitch tax **[novel]**
- (a) What does a runner on the move cost the pitcher, and the batter?
- (b) Definition: Retrosheet `>` marks a pitch with the runner going. Compare the batter's outcome (K, BB, contact, GDP) on `>` pitches against the same hitter-pitcher-count without it. The tax = run value difference, shared between the runner who started and the batter who adapted, on a rule fixed ahead (50/50 or fit on the first half).
- (c) The owner's "extra bases created above average" idea needs this: the runner's effect on the PA, not just the steal.
- (d) Moves credit from the pitcher to the runner (and the batter), and is only paid in a game's own runs.
- (e) Test: runner effect split-half r. Refuted if less than 0.15.
- (f) Confounders: hit-and-run is the manager's call; game state.
- (g) Retrosheet only.

### P11. Contact physics split: bat speed vs pitch speed **[novel]**
- (a) Did the hitter hit it hard, or did the pitcher throw it hard?
- (b) Definition: for balls in play with `bat_speed` (2023+ only), fit `launch_speed ~ a*release_speed + b*bat_speed + c*squared-up` (the squared-up term is the residual); the pitch-speed part is "borrowed" energy. Credit the batter only the bat-speed and square-up parts and the pitcher the pitch-speed part of the batted-ball expected run value.
- (c) The hard-hit rate rewards hitters facing fast pitchers and penalizes soft-tossers.
- (d) Moves credit between pitcher (contact suppression) and batter.
- (e) Test: batter's bat-speed-based value split-half r, and whether it predicts next-half xwOBA better than raw exit velocity. Refuted if no better.
- (f) Confounders: bat tracking only on part of swings (about 45% filled on the one day I looked), swing selection.
- (g) Savant pitch-level, 2023-2025.

### P12. Batted-ball gap ownership with a luck bucket **[novel in conserving form]**
- (a) Fan pitch: the same ball, hit hard, is a hit or an out. Who owns the difference?
- (b) Definition: expected value of a ball in play from `launch_speed`, `launch_angle`, `hc_x`, `hc_y` (spray) = xRV. Actual `delta_run_exp` on balls in play minus xRV is the gap. Regress the gap on fielder identity and alignment (`fielder_*`, alignment), park, pitcher; the unexplained remainder is the **luck bucket**.
- (c) The prior study gives fielders a fixed 46.5% of the "pot" (`poc/war/REPORT.md`, line 86); this estimates ownership from data instead.
- (d) Moves credit among fielders, pitchers and park; the luck bucket is real runs that no player owns.
- (e) Test: pitcher/fielder shares split-half; refuted if the luck bucket is under 70% of the gap (i.e. if gap is mostly owned and repeatable). Tension to flag: BaseRuns-based expected wins include luck on balls in play, so a luck bucket must be reported separately from team expected wins, and the lead must decide where it sits.
- (f) Confounders: hit tracking error, shift effect (P13).
- (g) Savant pitch-level.

### P13. Positioning above average **[novel as a conserved bucket]**
- (a) Credit the coaches' alignment, not the fielder, when the shift made the play.
- (b) Definition: from `if_fielding_alignment`, `of_fielding_alignment`, compare a ball's out probability under standard vs shifted alignment, given spray and `launch_*`. Positioning runs = (actual alignment's out probability minus standard alignment's) times run value. Subtract from fielder credit.
- (c) A shortstop playing where he was told gets OAA credit; the alignment was a front-office choice.
- (d) Moves credit from fielders to a non-player bucket.
- (e) Test: for the same fielder, does his run saved per ball change with alignment? Refuted if not.
- (f) Confounders: alignment is chosen when the ball is predictable (selection).
- (g) Savant pitch-level; Savant OAA leaderboards (2016-25) as a competitor check.

### P14. Blocking above average
- (a) Who gets credit when a ball in the dirt stays in front of the catcher?
- (b) Definition: Retrosheet `*` marks a pitch that was blocked. Count blocked pitches per catcher with runners on; for Savant, pitches with `plate_z` below about 1 ft. Blocking runs = (expected wild pitches + passed balls on those pitches minus actual) times the runner-advance run value. Today the prior study gives WP to the pitcher and PB to the catcher (`poc/war/REPORT.md`, line 88).
- (c) The line between WP and PB is an official scorer's call.
- (d) Moves credit from pitcher to catcher.
- (e) Test: catcher's blocking split-half r; refuted if below 0.2.
- (f) Confounders: pitch type (curveballs), pitcher's wildness.
- (g) Retrosheet (`*`, `wp`, `pb`) and Savant (location).

### P15. Umpire-neutral expected wins **[novel]**
- (a) Your team's schedule includes who called the games.
- (b) Definition: Retrosheet `umphome` per game. Fit a per-umpire effect on K-BB per PA (and on runs) from the training seasons; for each team-season, expected wins adjust by the sum of effects over its home and away games.
- (c) The owner wants a neutral schedule; the umpire is a hidden part of it.
- (d) Outside player WAR (it adjusts the team target and the reference, not individuals) or part of the P2 "umpire" bucket.
- (e) Test: umpire split-half. K-BB r = 0.34 (198 umpire-seasons, 15+ games per half, `explore2.py`); runs per PA r = 0.08, i.e. too noisy. Refuted for runs on current evidence. Also check whether the effect persists across seasons (1998-2014 fit predicts 2015+).
- (f) Confounders: the same umpire works different parks and teams; crews rotate.
- (g) Retrosheet only.

### P16. Pitches-seen tax **[novel]**
- (a) Making a starter throw more pitches pushes him toward a worse reliever.
- (b) Definition: for each hitter, pitches seen above average per PA (from `pitches`). Value per extra pitch = change in expected starter exit time times the runs difference between his next-inning runs allowed and the bullpen's, estimated on 1998-2014. Credit to the hitter; take the same amount from the reliever's line.
- (c) Taking pitches is argued to help; nobody I know has priced it.
- (d) Moves credit from relievers to hitters; a small amount.
- (e) Test: marginal effect of pitches on exit inning, then hitter's pitches-seen split-half r. Refuted if the per-pitch value is under 0.001 runs, which I expect: it may be real and tiny.
- (f) Confounders: starters leave for many reasons (platoon, pitch limits).
- (g) Retrosheet only.

### P17. Two-strike survival
- (a) Who stays alive with two strikes?
- (b) Definition: P(PA continues past a two-strike pitch) from the `pitches` string (F = foul). Foul-survival above the league rate, by pitch location when Savant is added.
- (c) Known as foul-ball skill/two-strike approach [memory]; my twist is that survival has a run price only through what happens after.
- (d) Descriptive.
- (e) Test: split-half r. Refuted if under 0.2.
- (f) Confounders: pitch type, count.
- (g) Retrosheet.

### P18. First-pitch strategy value
- (a) Should hitters swing at the first pitch?
- (b) Definition: first-pitch outcome from `pitches[0]` (C, S, F, X, B). Value of swing vs take on 0-0 by hitter, vs league. Pitcher side: first-pitch strike rate.
- (c) 0-0 swings at a first-pitch strike versus a take are a strategy choice credited to nobody.
- (d) Part of P3.
- (e) Test: pitcher first-pitch strike rate split-half r = 0.445 (1,540 pitcher-seasons, 2015-19, seen). Hitter-side not yet run.
- (f) Confounders: count leverage and who is pitching.
- (g) Retrosheet.

## My ranking of the top 6 (value of information per cost)

1. **P1 pitch ledger.** Cheap (Retrosheet), conserving by construction, and everything else slots into it.
2. **P2 one conserving called-strike model.** Medium cost, high payoff: moves real credit between four parties and tests framing.
3. **P3 swing/take decision runs** (with P18 as a Retrosheet-only start).
4. **P12 batted-ball gap ownership.** Replaces the arbitrary 46.5% fielder share with data, and is the most direct hit on the owner's no-double-dipping rule.
5. **P11 bat speed vs pitch speed.** Few seasons but it is new and clean physics.
6. **P14 blocking.** Cheap, and it fixes the weakest line in the prior study (WP to the pitcher, PB to the catcher).

Cheap, quick wins outside the top six: P15 (umpire), P9 and P10 (runner effects, the owner's own examples).

## Considered and rejected

- **Pitch-clock tempo from timestamps.** The `sv_id` column is empty in the Savant export, so there is no pitch-to-pitch time. Rejected until the export carries a timestamp.
- **Pitcher "stuff" models (Stuff+).** Well known and requires a large model with only 4 cores shared; adds little to attribution.
- **Velocity decay alone.** Folded into P8 because alone it predicts but does not attribute.
- **Pitch-by-pitch win probability.** Violates the owner's context-neutral rule (WAR must be comparable across players).
- **Hot hand and pitch-to-pitch streaks.** Weak evidence in the literature [memory] and would overfit.

## Threats

- **Unverified join:** umpire identity (Retrosheet) to Savant pitches needs date and team matching, not yet tested.
- **Savant export is incomplete and partly empty:** bat tracking about 45% filled; `sv_id` and `umpire` empty. Every Savant idea inherits that.
- **Pickoff coding:** my `br1_pre` non-empty test gave 0.018 throws per PA with first base empty, which should be zero; I did not chase it. Treat the 0.25 as indicative.
- **Small samples:** my checks are 5 seasons of Retrosheet and a few Savant days; no intervals computed. The reliabilities (0.445, 0.34, 0.08) are point estimates, one split each.
- **Multiple comparisons:** 18 ideas, none tested beyond two numbers; any later study must count them.
- **Double counting:** P1 to P3 slice the same pitch run swing; implement P1 first and make P2 and P3 residuals of it.
- **Circularity:** P12's luck bucket and BaseRuns-based targets disagree about luck, which the lead must resolve.

## Next

- Build the count-state run table (Retrosheet 1998-2014) and the P1 ledger, then test pitcher splits.
- When Savant 2025 is complete, run P2 and P3 on 2025 odd/even game-days.
- Check Savant `sv_id`/`umpire` after the download finishes; if filled, reopen tempo.
- Quick Retrosheet-only tests: P9, P10, P14, P15, P17, P18.
- Code: `explore1.py` and `explore2.py` in this folder.
