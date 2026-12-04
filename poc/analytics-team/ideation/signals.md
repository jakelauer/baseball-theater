# Ideation: signal processing and time series (SIG)

The lens: every pitcher and hitter emits a stream of pitches. Treat that stream as a signal. A signal has a level, a drift, a noise colour, a rhythm, sudden breaks, and couplings to other signals. Public sites publish the level (season averages) and a little of the drift (rolling charts). Almost nobody publishes the rest.

Names used below: `$PITCH` is the Statcast pitch files (2023–2025), `$LAB` is the tidy unified files and `retro_pa_residuals.parquet`, `$WARDATA` is Retrosheet plays and processed events (1998–2025). All tests develop on 2025 and earlier. 2026 is the judge and was not opened for this note.

Data checks made for this note (2025 file, schema and a few columns only):

- `$PITCH` has no usable pitch clock time. `sv_id` and `umpire` are empty. So tempo in seconds is not available, and the umpire must come from Retrosheet by game.
- Release, spin and arm-angle columns are filled on about 99.5% of pitches. Bat-tracking columns are filled on about 46% (swings only).
- A pitcher-game has a median of 20 pitches and a mean of 34. A pitcher-season has a median of about 600. Any within-game detector for relievers is working with very little.

Terms, defined once:

- **Change point**: the moment a signal's level or spread shifts and stays shifted.
- **CUSUM**: a running total of deviations from normal; it trips an alarm when the total crosses a line.
- **Kalman filter**: a running best estimate of a hidden level that updates after each observation, and carries its own uncertainty.
- **Innovation**: the gap between what the filter expected and what happened, in units of its own uncertainty.
- **Autocorrelation**: how much a signal resembles itself a few steps later.
- **Half-life**: how long a deviation from normal takes to shrink by half.
- **False alarm rate**: how often a detector fires when nothing has changed.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

---

## SIG-01: The half-life table
- **Idea:** For every measurable thing (speed, spin, release height, whiff rate, chase rate, bat speed, exit velocity, strikeouts), estimate how long a deviation from a player's own normal lasts. Publish one table: "a velocity dip lasts weeks, a hit streak lasts nothing."
- **Why it might be true:** Physical traits change slowly and are measured precisely, so deviations persist. Outcomes are mostly luck, so deviations vanish. The first pass found exactly this split by accident (velocity today held; hot streaks did not). A half-life makes it one number per signal.
- **Compute:** From `$PITCH`, build per player-game means of `release_speed`, `release_spin_rate`, `release_pos_z`, `release_extension`, `arm_angle`, `bat_speed`, whiff per swing, chase rate (from `description`, `plate_x`, `plate_z`, `sz_top`, `sz_bot`), `launch_speed`. Subtract the player's pitch-type-specific season mean. Fit a first-order autoregression on the game-to-game deviations with a measurement-noise term (a local-level state-space model, solved by moments: lag-1 and lag-2 autocovariance). Half-life = ln(0.5)/ln(phi) in games. Pool players with a random-effect shrink.
- **Beats what:** Stabilisation points ("strikeout rate stabilises at 60 batters faced") from FanGraphs [memory]. Those say how much sample you need. They do not say how long a departure lasts.
- **Test:** Fit half-lives on 2023–2024. On 2025, forecast each player-game deviation from his last game's deviation times the fitted decay. Pass: lower squared error than both "last game carries fully" and "no carry", for at least 6 of 9 signals, intervals by bootstrap over players. 2026 is the frozen judge of the same table.
- **Kill if:** Fitted half-lives are not stable between 2023 and 2024 (rank correlation across signals below 0.7), or the decay forecast does not beat "no carry" on outcomes-type signals and "full carry" on physical ones.
- **Novelty (1–5):** 4. Stabilisation points exist; persistence of deviations as a published table does not, that I know of [memory].
- **Feasibility (1–5):** 5. Small tables, closed-form moments.
- **Callout?:** yes. "His fastball is down a mile and a half tonight. For pitchers, that kind of dip usually takes about three weeks to fade."

## SIG-02: Noise colour of the release point
- **Idea:** Split each pitcher's release-point wobble into three parts: fast jitter from pitch to pitch, slow wander within a game, and shifts between games. Only one of them should be "command".
- **Why it might be true:** Jitter is failure to repeat a delivery. Slow wander is fatigue or a mound adjustment. Between-game shifts are often the tracking system or the mound itself. Mixing them, as a plain standard deviation does, hides the part that matters.
- **Compute:** `$PITCH` `release_pos_x`, `release_pos_z`, `release_extension` by `pitcher`, `game_pk`, `pitch_type`, ordered by `at_bat_number`, `pitch_number`. Remove the pitch-type mean per game. Jitter = half the mean squared successive difference (this cancels slow wander). Wander = within-game variance minus jitter. Between-game = variance of game means minus the sampling share. Report each in inches.
- **Beats what:** Release-point consistency as a single standard deviation, which analysts have published as a command proxy [memory]; and Location+ [memory] for the outcome test.
- **Test:** Develop 2023–2024. On 2025: partial correlation of jitter with next-season walk rate and with mean miss distance from the zone edge target, controlling for prior walk rate. Pass: jitter adds (partial r at least 0.10, interval excluding zero by bootstrap over pitchers) and wander does not, or the reverse. Either answer is a finding. Split-half reliability of each part (odd and even games) must exceed 0.5.
- **Kill if:** The three parts all load on walks equally, or none is reliable. Then plain standard deviation was enough.
- **Novelty (1–5):** 4. The successive-difference trick is standard in instrument work, and I have not seen it used on release points [memory].
- **Feasibility (1–5):** 5.
- **Callout?:** no.

## SIG-03: The common-mode correction
- **Idea:** Before saying "his velocity is down today", subtract what every pitcher in that ballpark that day shares. Both teams' pitchers reading a foot of extra break at once is the weather, the ball, or the cameras.
- **Why it might be true:** An electrical engineer rejects noise common to two wires by taking their difference. Tracking calibration, air density and the batch of balls hit every pitcher in a game together. The first pass's "velocity today" finding (31 points on 2026) is diluted by this shared noise.
- **Compute:** `$PITCH`: per pitcher-game-pitch type, deviation of `release_speed`, `pfx_x`, `pfx_z`, `release_spin_rate`, `release_pos_z` from the pitcher's prior-games mean (use `poc/analytics/lib/harness.py` earlier-days-only features). Common mode for a pitcher = pitch-weighted mean deviation of all *other* pitchers in the same `game_pk`, both teams. Corrected deviation = own minus common mode times a fitted gain.
- **Beats what:** The lab's own T10 (fastball speed today against his norm), which is the strongest result we hold. Public comparison: raw game velocity on Baseball Savant.
- **Test:** On 2025 held out, rest-of-outing wOBA gap between top and bottom thirds of corrected velocity deviation versus raw deviation, same baseline as T10. Pass: corrected gap is larger, with a paired bootstrap interval over games excluding zero. Also report how much game-level variance the common mode holds, by park.
- **Kill if:** The common mode holds under 5% of the variance of game deviations, or the correction does not widen the gap. Note that this is a refinement of a hypothesis already judged on 2026, so it is not fully fresh there.
- **Novelty (1–5):** 3. Park corrections for movement exist in public work [memory]; a per-game leave-one-out correction for today-signals does not that I know.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "The radar is reading everyone a tick slow tonight. Against that, he is right at his usual speed."

## SIG-04: The many-channel "something changed today" alarm
- **Idea:** Watch speed, spin, two movement axes, release height, release side, extension and arm angle together. Raise one alarm when the combined departure from the pitcher's own normal is too large to be chance, at a stated false alarm rate.
- **Why it might be true:** An injury or a mechanical change moves several channels a little, each below its own threshold. A combined statistic sees it sooner than velocity alone. The first pass's five-part index failed, but it was a fitted results model; this is an unfitted distance from normal.
- **Compute:** `$PITCH`, fastballs first: per pitcher, a mean vector and covariance of [`release_speed`, `release_spin_rate`, `pfx_x`, `pfx_z`, `release_pos_x`, `release_pos_z`, `release_extension`, `arm_angle`] from earlier games only. Apply SIG-03's correction. In the game, run a multivariate CUSUM on the standardised vector, pitch by pitch. Set the threshold by simulation from his own past games so that it fires in 5% of ordinary games.
- **Beats what:** T10 velocity-only; and public Stuff+ game readings [memory], which respond to shape but are not built as a change detector.
- **Test:** 2025 held out. (a) Realised false alarm rate within 4–6% on shuffled-label games. (b) Rest-of-outing wOBA and next-start injured-list placement proxy (`pitcher_days_until_next_game` over 20) in alarm games against non-alarm games. Pass: alarm games show a gap at least as large as velocity-only alarms at the same alarm rate, and the alarm fires earlier in the outing on average. Pre-register one threshold for 2026.
- **Kill if:** At equal alarm rates, the multi-channel alarm is no better than velocity alone. That would repeat the lesson of T10c.
- **Novelty (1–5):** 3. Clubs surely do this privately [memory]; nothing public states its false alarm rate.
- **Feasibility (1–5):** 4. Covariances per pitcher are thin for relievers; shrink to a league covariance.
- **Callout?:** yes. "Our change detector just tripped on him. It trips by accident in one game in twenty. Tonight it is his release height and spin together."

## SIG-05: The alarm ledger and its false-alarm budget
- **Idea:** A meta measure. Every alarm the site ever raises is logged with the false alarm rate it claimed. At season's end each detector is scored on whether it kept its promise, and detectors that lied are retired.
- **Why it might be true:** With 30 pitchers a night and many channels, dozens of alarms a week are pure chance. An online false-discovery procedure (alpha investing: a detector earns budget when its alarms prove real and spends it when it fires) keeps the expected share of false alarms fixed over a whole season.
- **Compute:** For each detector (SIG-04, 06, 08, 14, 19, 21 below), a daily p-value per player from `$PITCH` earlier-days features. Feed them in date order to an online false-discovery rule with a target of 10%. "Real" is defined ahead of time per detector (for example, the deviation is still present, same sign, over the player's next three games).
- **Beats what:** Fixed thresholds ("down 1.5 mph") as used in broadcast graphics and in the lab's own harness (`harness.py` corrects for multiple comparisons within one study, not across a season of days).
- **Test:** Replay 2025 day by day with rules frozen on 2023–2024. Pass: realised false discovery share between 5% and 15%, and at least twice as many confirmed alarms as a fixed-threshold rule tuned to the same false share. 2026 judges the frozen rule.
- **Kill if:** The realised false share is above 20%, or the procedure is so cautious it raises fewer than one alarm a week.
- **Novelty (1–5):** 5 in baseball. The statistics are known; no public baseball site audits its own alarms [memory].
- **Feasibility (1–5):** 4.
- **Callout?:** yes, as a footer. "This season this alarm has fired 61 times. 54 held up."

## SIG-06: Forget the old him (season change points)
- **Idea:** Detect the game where a pitcher becomes a different pitcher (new pitch, new slot, new grip). From then on, forecast him from post-change data only.
- **Why it might be true:** Rolling averages and projection systems fade old data smoothly. A real break makes the old data wrong at once. A detector that resets memory at the break should forecast better after it, and equally well when there is no break.
- **Compute:** `$PITCH` per pitcher-game: pitch mix shares (`pitch_type`), and per pitch type the means of `release_speed`, `pfx_x`, `pfx_z`, `arm_angle`, `release_pos_x`, `release_pos_z`. Run Bayesian online change-point detection (a run-length posterior with a constant hazard; pure numpy) on the game vectors. After a change with posterior above 0.9, estimate whiff rate, chase rate and xwOBA allowed from post-change games, shrunk to the pre-change level by the remaining doubt.
- **Beats what:** A weighted rolling estimate with the best single decay (the Marcel-style approach [memory]); and FanGraphs rolling charts as the public tool.
- **Test:** 2023–2024 to set the hazard. On 2025, at each game, forecast the next five games' whiff rate and xwOBA allowed. Pass: at least 5% lower squared error than the best rolling window for pitchers with a detected change, and no worse than 1% for those without. Bootstrap over pitchers.
- **Kill if:** The reset estimate is noisier than it is right: error rises for changed pitchers. Then smooth fading already captures breaks well enough.
- **Novelty (1–5):** 3. Close to the lab's P05 and ledger K2; the difference is the memory reset rule and the per-game online posterior rather than a 31 May snapshot.
- **Feasibility (1–5):** 4.
- **Callout?:** yes. "Since the tenth of June he has been a different pitcher: the arm slot dropped four degrees. Judge him on the eleven starts since."

## SIG-07: Do bad days exist? (two states against a slow drift)
- **Idea:** Test whether a pitcher's form is a switch (he "has it" or he doesn't) or a dial (it wanders smoothly). Fans and broadcasters talk as if it is a switch.
- **Why it might be true:** If there are distinct mechanical states (in sync, out of sync), a two-state hidden Markov model fits pitch outcomes better than a smoothly drifting level, and the live probability of the bad state would be a sharper meter than "strikeouts short of usual".
- **Compute:** `$LAB` `unified_2023–2025`: per pitch a three-way outcome (whiff or called strike; ball; contact) with `xwoba` on contact, by `pitcher`, `game_pk`, in order. Fit (a) one fixed rate, (b) a local-level Kalman drift across games with no within-game state, (c) a two-state hidden Markov model with per-pitcher state rates and a switch chance per pitch and per game. Compare by held-out log likelihood.
- **Beats what:** The lab's T12 rule (strikeouts through 12 batters against his usual), which is the best live read we have.
- **Test:** Fit on 2023–2024. On 2025: held-out log likelihood per pitch of (c) against (b); and rest-of-outing wOBA split by state probability after 12 batters against T12's split. Pass: (c) beats (b) by an interval excluding zero over games, and its split beats T12's by 5 points of wOBA.
- **Kill if:** (b) fits as well. Then form is a dial, bad days are the tail of a bell curve, and the site should say so. That null is itself a callout-truth finding.
- **Novelty (1–5):** 4. Hidden Markov "hot hand" papers exist for hitters [memory]; a switch-against-dial test for pitchers within games, tied to a live meter, I have not seen.
- **Feasibility (1–5):** 3. Forward-backward in numpy over 2 million pitches is fine; per-pitcher fitting needs shrinkage.
- **Callout?:** yes if it passes. "Seventy percent chance he is in his bad state tonight."

## SIG-08: Bursts of balls
- **Idea:** Loss of command comes in bursts, not evenly. Measure each pitcher's burstiness, and raise a live "he has lost the zone" flag that knows how often five balls in six pitches happens by luck.
- **Why it might be true:** A delivery falls out of sync for a stretch and comes back. If balls cluster more than coin flips would, then a cluster is information about the next pitches, and pitchers will differ in how bursty they are.
- **Compute:** `$WARDATA/retrosheet/<year>plays.zip` `pitches` strings, 1998–2025: map each pitch code to ball or strike (drop pickoffs and non-pitch codes; exclude intentional balls). Per pitcher-game, lag-1 to lag-5 autocorrelation of the ball indicator after removing the count effect (expected ball chance by count, from league tables). Burstiness = variance of balls in windows of 6 over the binomial variance. Live flag = posterior of an elevated-ball state from a two-state filter.
- **Beats what:** Balls per pitch so far today (the plain rate), and "walks so far". Ledger A3 proposes release consistency for the same job; this uses 28 seasons of pitch strings instead of tracking.
- **Test:** Develop 1998–2018, validate 2019–2025. (a) Is burstiness above 1 league-wide after count adjustment? (b) Split-half reliability by pitcher-season above 0.3? (c) After a flag, walk rate over the next 6 batters against matched non-flag spots with the same balls-per-pitch so far. Pass: at least 2 points of walk rate, interval excluding zero over games.
- **Kill if:** Ball sequences are indistinguishable from independent draws given the count. Then "he's lost it" is a story told about luck.
- **Novelty (1–5):** 4. Hot-hand tests on pitch strings exist in academia [memory]; a count-adjusted burst flag with a stated luck rate is new to me.
- **Feasibility (1–5):** 5. String parsing only.
- **Callout?:** yes. "Six balls in his last seven pitches. For him that happens by chance about once every four starts, so hold the panic."

## SIG-09: The rhythm in his sequencing
- **Idea:** Measure the repeating beat in a pitcher's pitch choices: does fastball follow off-speed more often than his mix alone implies, at lag one, two, three? Then ask whether hitters hear it.
- **Why it might be true:** The earlier study found that overall unpredictability (entropy) does not pay. Entropy ignores order. A pitcher can have a perfectly mixed 50/50 arsenal and still alternate like a metronome. The beat, not the mix, is what a hitter could sit on.
- **Compute:** `$PITCH` `pitch_type` grouped to fastball, breaking, off-speed, by `pitcher`, within plate appearance and across plate appearances within `game_pk`. For each lag 1–4, the excess probability of repeating the class beyond what count and batter hand predict (a multinomial fit on `balls`, `strikes`, `stand`, hand-coded softmax). Beat strength = sum of squared excess over lags. Hitter side: `description` swing-and-miss and chase rate on pitches that follow the beat against pitches that break it.
- **Beats what:** Pitch-mix entropy (dead in the earlier study) and public "pitch sequencing" transition tables [memory].
- **Test:** 2023–2024 develop; 2025 held out. (a) Beat strength reliable by pitcher across seasons (r at least 0.4). (b) Within pitcher, `delta_run_exp` on beat-following pitches against beat-breaking ones, controlling pitch type, count and location bin. Pass: beat-following pitches cost at least 0.2 runs per 100, interval over pitchers excluding zero. (c) The cost is larger the third time through.
- **Kill if:** No difference in run value between on-beat and off-beat pitches. Then hitters do not exploit order, and sequencing folklore loses another leg.
- **Novelty (1–5):** 4. Differs from ledger B4 (entropy in hitter's counts) by using order at specific lags.
- **Feasibility (1–5):** 4. The count-conditional model is the careful part.
- **Callout?:** yes. "He has gone hard-soft-hard-soft all night. On-beat pitches get hit a little harder against him."

## SIG-10: The catcher's fingerprint in the sequence
- **Idea:** Find the part of pitch-ordering habits that travels with the catcher rather than the pitcher. A catcher who always doubles up on breaking balls should show that with every pitcher he catches.
- **Why it might be true:** The earlier study found a catcher effect on the count battle, with 72% of it unexplained by framing. Calling patterns are a candidate. If a catcher's transition habits persist across pitchers, they are his, and they can be tied to outcomes.
- **Compute:** `$PITCH` `fielder_2`, `pitcher`, pitch class sequence. For each pitcher-catcher pair, the transition matrix (3 by 3 by count group). Subtract the pitcher's own all-catcher matrix. The catcher's fingerprint = mean of his residual matrices across pitchers, weighted by pitches. Persistence: correlate fingerprints from two disjoint sets of his pitchers.
- **Beats what:** Catcher framing runs (Baseball Savant, Baseball Prospectus) as the only widely published catcher-on-pitcher measure; and ledger D3, which looks at outcomes with two strikes, not at the calling pattern itself.
- **Test:** 2023–2024 develop, 2025 held out. Pass (real): split-pitcher fingerprint correlation at least 0.3 for catchers with 3,000 or more pitches. Pass (matters): pitchers' whiff rate with a catcher, beyond framing and the pitcher's own level, lines up with fingerprint features (pre-chosen: double-up rate on breaking balls with two strikes), interval excluding zero over pairs.
- **Kill if:** Fingerprints do not persist across pitchers. Then the pitcher or the dugout owns the sequence. PitchCom means we cannot see who calls; say so.
- **Novelty (1–5):** 5. I know of no public catcher measure built from sequence residuals [memory].
- **Feasibility (1–5):** 3. Pair samples are thin; needs shrinkage and care with who pitches to whom.
- **Callout?:** yes. "With this catcher, pitchers throw back-to-back breaking balls a third more often than with anyone else."

## SIG-11: The hitter's memory kernel
- **Idea:** Estimate, for each hitter, how much the previous one, two and three pitches change his swing decision on this pitch. Some hitters reset every pitch. Some carry the last pitch into the next.
- **Why it might be true:** An engineer describes a system by its impulse response: poke it, and watch how long it rings. A slider away is the poke; the swing decision on the next pitch is the ring. Hitters with long, strong kernels can be set up. Hitters with flat kernels cannot.
- **Compute:** `$PITCH`: swing indicator from `description`. Baseline swing chance from `plate_x`, `plate_z`, `sz_top`, `sz_bot`, `balls`, `strikes`, pitch class (league logistic fit, hand-coded). Per hitter, regress the residual on lagged features of the previous 1–3 pitches in the plate appearance: height change, side change, speed change (`release_speed` difference), same class or not. Kernel strength = norm of the hitter's coefficients, shrunk.
- **Beats what:** Chase rate and Savant's swing/take run values [memory], which treat each pitch as standing alone.
- **Test:** 2023–2024 develop; 2025 held out. (a) Reliability of kernel strength year to year, at least 0.4. (b) Hitters with strong kernels do worse (`delta_run_exp` per pitch) against pitchers who vary more from pitch to pitch (pre-defined as mean absolute speed change), as an interaction beyond both main effects. Pass: interaction interval excludes zero over hitter-pitcher pairs clustered by hitter.
- **Kill if:** Kernels are not reliable, or the interaction is zero. T9 (pitch-type matchup) was weak, so the prior for the interaction is modest.
- **Novelty (1–5):** 5. "Sequencing effects" are studied league-wide [memory]; a per-hitter response kernel as a trait is new to me.
- **Feasibility (1–5):** 4.
- **Callout?:** yes. "He is one of the easiest hitters in the league to set up: show him one up, and he chases the next one down far more than most."

## SIG-12: Measured timing error
- **Idea:** Use bat tracking to measure how early or late each swing was, as a signal. Then credit pitchers for the timing error they cause by changing speeds, measured directly rather than guessed from results.
- **Why it might be true:** "Disrupting timing" is the oldest claim in pitching. Where the bat meets the ball's path, front to back, is a direct read of early or late. A change in speed from the previous pitch should push the contact point, and pitchers should differ in how much push they get per mile an hour.
- **Compute:** `$PITCH` (bat-tracking seasons; check 2023 coverage first): `intercept_ball_minus_batter_pos_y_inches` and `attack_direction` on swings. Timing error = contact depth minus the hitter's own median depth for that pitch class and location bin. Regress timing error on the speed change from the previous pitch (`release_speed` now minus previous) by pitcher. A pitcher's "timing gain" = inches of displacement per mile an hour of change.
- **Beats what:** Velocity differential between fastball and changeup, and public "tunneling" measures from Baseball Prospectus [memory], which infer deception from trajectories, not from the bat.
- **Test:** 2024 develop, 2025 held out. Pass: timing gain is reliable (split-half at least 0.4, pitchers with 300 swings), and absolute timing error predicts `launch_speed` and whiffs within hitter (it should, mechanically), and a pitcher's timing gain adds to next-season whiff rate beyond his prior whiff rate and Stuff-type inputs (speed, movement), partial r at least 0.1.
- **Kill if:** Timing error does not respond to speed change at all (slope interval includes zero league-wide), or pitcher gains are noise.
- **Novelty (1–5):** 5. The columns are a year or two old; I know of no public pitcher measure built on induced contact-point displacement [memory].
- **Feasibility (1–5):** 3. Swings only, and whiffs may lack an intercept; check missingness by outcome before trusting it.
- **Callout?:** yes. "He has had hitters out in front all night: contact four inches further forward than they normally make it."

## SIG-13: Spin that falls away from speed
- **Idea:** Track the part of a pitcher's spin that his velocity does not explain, pitch by pitch. When spin drops while speed holds, something about the grip has changed.
- **Why it might be true:** Spin rises with speed for a given pitcher and pitch. The leftover is grip: fingers, sweat, the ball's surface, a blister. Grip changes should hit movement and whiffs before speed shows anything.
- **Compute:** `$PITCH` `release_spin_rate`, `release_speed`, `pitch_type`, `spin_axis` by pitcher. Per pitcher and pitch type, fit spin on speed from earlier games. Residual spin today, smoothed with a Kalman filter within the game. Flag when the smoothed residual is beyond 2 of his own standard deviations.
- **Beats what:** Raw spin rate and "Bauer units" (spin over speed) [memory], which are published as levels, and T10 velocity today.
- **Test:** 2023–2024 develop; 2025 held out. Rest-of-outing whiff rate and wOBA after a flag, against no flag, with velocity deviation already in the baseline. Pass: 10 points of wOBA beyond velocity, interval over games excluding zero. Also check SIG-03's common mode first, since spin readings share tracking error.
- **Kill if:** Residual spin adds nothing once velocity today is known. T10c's failure is a warning here.
- **Novelty (1–5):** 3. Spin-to-speed ratios are public; a live decoupling flag is not, that I know.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "His speed is fine, but the spin on his slider has dropped 150 revolutions since the third inning."

## SIG-14: The sit-down tax
- **Idea:** Measure what a long wait in the dugout does to a pitcher. With no clock in the data, use the number of pitches his own team's hitters saw in the half inning before as the wait.
- **Why it might be true:** A pitcher cools down while his team bats. Folklore says a long rally hurts your own starter. The effect should show first as lower speed and more balls on his first few pitches of the next inning, and each pitcher should have his own cooling rate.
- **Compute:** `$PITCH` by `game_pk`, `inning`, `inning_topbot`: count pitches in the half inning before each of a pitcher's innings (his team batting). Outcomes: `release_speed` deviation on the first 5 pitches of the inning, ball rate on those pitches, and inning `delta_run_exp`. Control for his own pitch count so far, the inning number and times through the order. Same build on Retrosheet `pitches` strings for 1998–2025 outcomes only.
- **Beats what:** Pitch count and times through the order, which is all a public win-probability or fatigue model uses [memory].
- **Test:** Develop on Retrosheet 1998–2022 and Statcast 2023–2024; validate on 2025. Pass: innings after a wait of 30 or more pitches show at least 0.3 mph lower early speed and at least 8 points more wOBA in the inning than innings after a wait under 12, with controls, intervals over games. Secondary: his own previous inning's length (a 30-pitch inning of his own) as a separate tax.
- **Kill if:** No effect on speed and none on results. Then the folklore is false and that goes on the callout-truth list as "describe, don't expect".
- **Novelty (1–5):** 3. The folklore is old and has been studied a little [memory]; pitch-count-as-clock with tracking outcomes and a per-pitcher rate is the new part.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "His team just batted for 34 pitches. After waits that long, starters come back out about half a mile an hour slower."

## SIG-15: The fatigue time constant
- **Idea:** Fit each starter's velocity through an outing as a simple charge-and-drain curve: a drain rate per pitch within an inning, and a recovery between innings. Two numbers per pitcher instead of one fade.
- **Why it might be true:** Speed often sawtooths: down within a long inning, back up after the break. A straight-line fade across the game misses that. A pitcher whose recovery stops keeping up with the drain is nearing the end, before his average speed shows it.
- **Compute:** `$PITCH` fastballs: `release_speed` by pitcher, `game_pk`, `inning`, pitch order. Model: speed = base − drain × (pitches this inning) − carry × (fatigue state), where fatigue state decays by a recovery factor at each inning break. Fit by least squares per pitcher on earlier games, shrunk to league values. Live statistic: today's fitted fatigue state against his usual at this pitch count.
- **Beats what:** Total pitch count, and a straight-line velocity trend (ledger F1 uses fade across a start to predict the next start; this is within the game and separates drain from recovery).
- **Test:** 2023–2024 develop; 2025 held out. Pass: the two-rate model beats a straight line in held-out speed error by 3% or more; and the live fatigue state, at the start of an inning, predicts that inning's wOBA beyond pitch count, times through the order, and velocity deviation so far (10 points, top against bottom third).
- **Kill if:** A straight line fits as well, or the state adds nothing beyond velocity-so-far.
- **Novelty (1–5):** 4. Borrowed from battery and muscle models; not public in baseball that I know [memory].
- **Feasibility (1–5):** 4.
- **Callout?:** yes. "He usually gets his speed back between innings. Tonight he is not getting it back."

## SIG-16: The bat-speed ceiling and its slow leak
- **Idea:** Track each hitter's top-end bat speed with a peak-hold filter: it jumps up to any new high and leaks down slowly. A ceiling that keeps leaking with no new highs signals a hitter who is hurt or tired, before his results show it.
- **Why it might be true:** A hitter chooses how hard to swing, so the average mixes ability with intent. The top end is ability. Averages can hide a lost top end for weeks. The first pass found bat speed and top-end exit velocity were the only season measures that added anything, so the ceiling is the right thing to watch.
- **Compute:** `$PITCH` `bat_speed` on swings by `batter`, date order (bat-tracking seasons). Ceiling = running 90th percentile with exponential forgetting (half-life from SIG-01). Run a one-sided CUSUM on ceiling minus his prior-season ceiling. Same construction on `launch_speed` for a longer history.
- **Beats what:** Rolling average bat speed and 90th-percentile exit velocity as published on Baseball Savant; T14 (last 25 batted balls' exit velocity) was dead for the next plate appearance, so the target here is different: the next 30 days.
- **Test:** 2024 develop; 2025 held out. After a ceiling alarm, the hitter's next-30-day xwOBA on contact against his baseline, compared with hitters whose *results* slumped equally but with no ceiling alarm. Pass: alarm hitters stay down at least 15 points more, interval over hitters; false alarm rate stated from shuffled seasons.
- **Kill if:** Ceiling alarms recover as fast as plain slumps.
- **Novelty (1–5):** 3. The peak-hold filter and the slump-matched comparison are the new part.
- **Feasibility (1–5):** 4. Only two develop seasons of bat tracking.
- **Callout?:** yes. "He has not reached his usual top bat speed in three weeks. Slumps that come with that tend to last."

## SIG-17: Which signal leads which
- **Idea:** Across all pitchers, measure the lead and lag between physical signals and results. Does spin move first, then whiffs, then runs? By how many starts?
- **Why it might be true:** If a mechanical change causes a results change, the physical series should lead the results series in the cross-correlation. A league-wide ladder of leads tells the site which signals are early warnings and which are just restating the box score.
- **Compute:** `$PITCH` per pitcher-game series of deviations (as in SIG-01) for speed, spin, movement, release height, extension, arm angle, zone rate, whiff rate, chase rate, xwOBA allowed. For every ordered pair, the pooled cross-correlation at lags −5 to +5 games, within pitcher (demeaned), with a shuffle null that permutes game order within pitcher.
- **Beats what:** Nothing direct. The nearest public tools are rolling charts where a reader eyeballs it. The lab's P05 assumes physical changes lead; this tests the assumption.
- **Test:** 2023–2024 to find lead pairs; 2025 to confirm the same pairs and signs. Pass: at least three pairs where the physical signal leads results at lag 1 or more with a confirmed sign and a size above the shuffle null's 99th percentile in both periods. Count all 90 pairs by 11 lags tried, and correct.
- **Kill if:** All cross-correlation sits at lag zero. Then physical signals only describe today and give no early warning beyond their own persistence.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** no. It feeds the others.

## SIG-18: Kalman true talent with an audited surprise meter
- **Idea:** Keep a running estimate of each player's true strikeout, walk and contact-quality levels that updates every pitch, with honest uncertainty. Then show the game as "surprise": how far tonight sits from what the filter expected. Audit the surprise so that a "two sigma night" really happens one night in twenty.
- **Why it might be true:** Season-to-date averages ignore that talent drifts; fixed rolling windows ignore that different skills drift at different rates. A filter with a drift rate fitted per skill is the best linear estimate if the model is right. The audit (are the innovations bell-shaped with spread one?) tells us if it is.
- **Compute:** `$LAB` unified files: per pitch outcomes by `batter` and `pitcher` (`event`, `is_pa`, `xwoba`, whiff from `event`/`cls`). For each skill a local-level model on the logit scale: level(t) = level(t−1) + drift noise; observation = level of batter + level of pitcher + context. Drift variances fitted by maximising one-step-ahead likelihood on 2023–2024. Extended Kalman update per pitch. Surprise for a game = sum of innovations over root count.
- **Beats what:** Season-to-date rate with standard shrinkage, and a Marcel-style three-year weighted average [memory]; state-space talent models exist in academic work [memory] but none is published as a live number.
- **Test:** 2025 held out. (a) One-plate-appearance-ahead log loss for strikeout and walk against shrunk season-to-date and against the harness baseline in `pa_baseline.py`. Pass: lower log loss with a paired interval over days excluding zero. (b) Calibration: game surprise scores have standard deviation between 0.95 and 1.05 and tail rates within a quarter of nominal.
- **Kill if:** It does not beat shrunk season-to-date, which is likely for hitters' contact. Keep the audit result even then: it says whether the lab's baseline is over- or under-confident.
- **Novelty (1–5):** 2 for the filter, 4 for the audited surprise meter.
- **Feasibility (1–5):** 3. Two million sequential updates in plain numpy is a few minutes if vectorised by day.
- **Callout?:** yes. "By our running estimate that was the most surprising start of his season, a one in forty night."

## SIG-19: The umpire's wandering zone
- **Idea:** Track the size and position of each umpire's called zone as it moves through a game. Report the drift (does he widen late, lower in blowouts, shift after a loud argument) and whether hitters adjust.
- **Why it might be true:** Calling 150 borderline pitches is a perceptual task done under fatigue. A zone that is a random walk around the umpire's norm, with a drift, is what tired perception looks like. The earlier study found an umpire's season zone repeats at 0.60; this asks about within-game movement.
- **Compute:** `$PITCH` called pitches (`description` called_strike or ball), `plate_x`, `plate_z`, `sz_top`, `sz_bot`, `stand`, `balls`, `strikes`, `inning`, score columns. Home-plate umpire by game from `$WARDATA/retrosheet` (join on date and teams; `umpire` in Statcast is empty). League called-strike surface by count and hand. Per game, a Kalman-tracked offset in zone size (one number: extra called-strike chance on edge pitches) through the game.
- **Beats what:** Umpire season scorecards (the public "Umpire Scorecards" site [memory]) and the count effect on the zone (known: wider at 3-0, tighter at 0-2 [memory]).
- **Test:** 2023–2024 develop; 2025 held out. Pass: (a) the within-game offset has lag-one persistence across innings above a shuffle null (so an early tight zone predicts a late tight zone, beyond the umpire's season norm); (b) a league drift by inning or score margin of at least 1 point of edge-strike chance. Note the 2026 challenge system changes incentives, so 2026 judges with that stated.
- **Kill if:** The game offset has no persistence beyond the umpire's season norm. Then "the zone tonight" is noise and the site should not talk about it.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. The umpire join is the only friction.
- **Callout?:** yes. "The zone has been tight tonight, and that tends to last: expect about two fewer called strikes on the edges the rest of the way."

## SIG-20: How fast a hitter relearns the zone
- **Idea:** Measure each hitter's adaptation to the zone he is being given. After a strike is called on a pitch off the plate, how much does his swing zone grow, and for how long?
- **Why it might be true:** A hitter is an adaptive filter: he updates his picture of the zone from each call. Some over-correct (one bad call and they chase all night), some never correct. The gain of that update is a trait, and an over-correcting hitter is hurt more by a wide umpire than an average one.
- **Compute:** `$PITCH`: for each `batter` within `game_pk`, mark called strikes on pitches with league called-strike chance under 25%. Outcome: his swing rate on out-of-zone pitches on the same side for the rest of the game, against his own baseline for that location and count (model from SIG-11). Adaptation gain = shift per surprise call; decay fitted over later pitches.
- **Beats what:** Chase rate; and the umpire-times-pitcher idea in ledger J1 (who gains from which umpire), from the hitter's side.
- **Test:** 2023–2024 develop, 2025 held out. Pass: league-wide shift above zero (interval over hitters), reliability of the per-hitter gain at least 0.3, and high-gain hitters lose more run value in games with a wide zone (interaction, pre-specified).
- **Kill if:** No shift league-wide. Hitters would then be ignoring the umpire, which is its own surprising finding.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** yes. "He got rung up on one off the plate in the second. Since then he has swung at everything out there."

## SIG-21: The tell (release point that gives the pitch away)
- **Idea:** Per pitcher-game, measure how well pitch type can be guessed from release alone: height, side, extension, arm angle. When tonight's figure is well above his norm, he may be tipping.
- **Why it might be true:** Hitters see release before they see anything else. If the slider comes out three inches lower tonight than usual, a hitter can sort pitches early, chase less and whiff less. Tipping is talked about constantly and measured almost never.
- **Compute:** `$PITCH` `release_pos_x`, `release_pos_z`, `release_extension`, `arm_angle`, `pitch_type` by `pitcher`, `game_pk`. Separation = the Mahalanobis distance between the fastball and each secondary pitch's release cloud, using his pooled within-type covariance from earlier games. Tonight's separation against his earlier-games distribution gives a tell score. Apply SIG-03's correction (calibration shifts move every pitch type together, so they cancel here, which is a strength).
- **Beats what:** Public release-point "tunneling" and release consistency measures (Baseball Prospectus tunnels [memory]) as season traits; nothing public is a per-game tell detector with a false alarm rate.
- **Test:** 2023–2024 develop; 2025 held out. Within pitcher: chase rate and whiff rate on the secondary pitch in high-tell games against low-tell games, baseline-adjusted. Pass: chase rate at least 2 points lower in the top fifth of tell games, interval over pitchers excluding zero.
- **Kill if:** No difference. Then hitters cannot use differences of this size, and the tipping talk is mostly story.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "His changeup is leaving his hand four inches from where his fastball does, twice his usual gap. Hitters have stopped chasing it."

## SIG-22: The up-and-down wave in location
- **Idea:** Treat pitch height and side as a signal within each plate appearance and outing. Measure how much the pitcher changes the hitter's eye level from pitch to pitch (a negative lag-one autocorrelation), and what that is worth.
- **Why it might be true:** "Change the eye level" is standard coaching. If it works, pitchers who alternate up and down more than their location spread alone implies should get more whiffs and weaker contact on the pitch after a big move.
- **Compute:** `$PITCH` `plate_z`, `plate_x` scaled to the zone (`sz_top`, `sz_bot`), ordered within `at_bat_number`. Per pitcher: lag-one autocorrelation of height and of side, within plate appearance, after removing the count's mean location. Pitch level: the size of the jump from the previous pitch, as a feature for whiff and `delta_run_exp`, controlling the pitch's own location, type and count.
- **Beats what:** Location+ and command measures [memory], which grade each pitch's location alone.
- **Test:** 2023–2024 develop, 2025 held out. Pass: a jump of one zone-height from the previous pitch adds at least 1 point of whiff chance per swing at fixed location and type (interval over pitchers), and pitcher lag-one autocorrelation is reliable (0.4).
- **Kill if:** The jump adds nothing at fixed location. Then each pitch stands alone and "eye level" is coaching lore. Pair the result with SIG-11: if hitters have no memory kernel, this must also be null.
- **Novelty (1–5):** 3. Sequencing-by-location studies exist [memory]; the autocorrelation trait and its link to SIG-11 are the new part.
- **Feasibility (1–5):** 5.
- **Callout?:** no.

## SIG-23: The manager as a detector
- **Idea:** Model each manager's hook as a detector with a threshold and a delay. Which signals trip him (pitch count, hits, speed drop, missing strikeouts), and how many batters pass between the signal and the pull?
- **Why it might be true:** The first pass found strikeouts-so-far predict the rest of an outing and hits do not. If managers react to hits and pitch counts, their detector is tuned to the wrong channel. A per-manager delay after the true signal trips is a clean, fair decision measure.
- **Compute:** `$WARDATA/events/<year>.parquet` and Retrosheet plays: for each starter and batter faced, a hazard of removal (pitching change before the next batter) as a logistic function of pitch count, times through, hits and runs so far, strikeouts against his usual (T12), score, inning; 2023–2025 add `$PITCH` speed deviation. Managers from Retrosheet game info or team-season mapping. Per manager: coefficients (shrunk) and mean batters between T12's signal crossing and removal. Cost: runs allowed in that gap against league bullpen expectation.
- **Beats what:** Ledger G2 (hooks on signs against hooks on count) asks the league-wide question. Public alternatives are crude: quick-hook and slow-hook counts on Baseball-Reference [memory]. This gives each manager's signal weights and latency.
- **Test:** Develop 2010–2022; validate 2023–2025. Pass: manager weights on "hits so far" against "strikeouts short" are reliable across split seasons (0.3), and the latency cost is above zero league-wide with an interval over team-seasons excluding zero.
- **Kill if:** Managers already react to strikeouts as much as the evidence warrants, or weights do not persist by manager.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 3. Needs a manager lookup that may not be in the files held; team-season is the fallback.
- **Callout?:** yes. "This manager usually waits about five batters after a starter stops missing bats. That is the slowest hook in the league."

## SIG-24: The steal as a waiting-time process
- **Idea:** Model steal attempts as a hazard that rises and falls pitch by pitch, driven by pickoff throws, the count, and since 2023 the number of disengagements used. Then name runners and pitchers who beat the hazard.
- **Why it might be true:** After two disengagements the pitcher cannot throw over freely, so the runner's risk drops at a known moment. Runners who go at the right moment, and pitchers who hold their throws until they matter, are showing a timing skill that success rate hides.
- **Compute:** `$WARDATA/retrosheet` `pitches` strings (pickoff throw codes 1, 2, 3 and pitch codes in order), with runner state and `sb2`, `cs2` from `events`. Per pitch with a runner on first and second open: hazard of an attempt as a function of count, outs, score, pickoff throws so far in the plate appearance, pitcher hand. Runner timing value = sum over attempts of (expected success at the chosen moment minus expected success at his average moment).
- **Beats what:** Stolen-base success rate and Savant's baserunning run value [memory]; the earlier study's finding that steals pay +0.040 runs per attempt since 2023 (this asks when, not whether).
- **Test:** Develop 2023–2024, validate 2025. Pass: success chance rises by at least 4 points after the second pickoff throw (interval over games); runner timing value is reliable (0.3); pre-register the same for 2026.
- **Kill if:** Success does not depend on throws used, or Retrosheet's pickoff coding since 2023 is too patchy to count disengagements (check first; step-offs without a throw may be missing).
- **Novelty (1–5):** 3. The rule effect is discussed [memory]; a per-pitch hazard and timing skill is less so.
- **Feasibility (1–5):** 3. Depends on coding quality.
- **Callout?:** yes. "He has thrown over twice. From here, runners in this spot are safe 88% of the time."

## SIG-25: The whiteness test for every model the lab owns
- **Idea:** A meta tool. For any baseline, take its leftovers (actual minus expected) and test whether they are white noise along every ordering and grouping we can think of: by batter in time, by pitcher in time, by catcher, umpire, park, team, day of week, inning. Wherever they are not white, there is a measure waiting to be invented.
- **Why it might be true:** A perfect model leaves leftovers with no pattern at any lag. Any autocorrelation is, by definition, something predictable the model missed. This turns "have an idea" into "read the map of where the leftovers are not white".
- **Compute:** `$LAB/retro_pa_residuals.parquet` columns `r_registered`, `r_tough` with `batter`, `pitcher`, `date`, `gid`, `home`, `look`, `outs_pre`; plus catcher and umpire joined from `$WARDATA/events` (`f2`) and Retrosheet. For each key and ordering: the autocorrelation at lags 1–20 and a portmanteau statistic, against a null built by shuffling order within key. Output: a ranked table of key, lag, excess autocorrelation, and its size in wOBA points.
- **Beats what:** The lab's P12 residual atlas (which maps leftovers by category, in cross-section). This is the same idea in the time domain, and it becomes a standing acceptance test: no new measure is called finished until its leftovers are white along its own key.
- **Test:** Develop on 1998–2018 leftovers, confirm on 2019–2025. Pass: at least two non-white patterns that appear in both periods with the same sign, each of which then becomes a pre-registered card. Report the count of key-by-lag cells tested (several hundred) with correction.
- **Kill if:** Everything is white beyond what is already known (times through the order, pitcher's day). That would be strong evidence that the plate-appearance level is mined out and effort belongs at the pitch level.
- **Novelty (1–5):** 4 as a standing gate in a baseball lab.
- **Feasibility (1–5):** 5. One pass over 5 million rows per key.
- **Callout?:** no.

## SIG-26: The filter bank (a generator of dynamics, not averages)
- **Idea:** A second meta tool. The failed tournament generated 420 season averages. Generate dynamics instead: for every raw pitch column and every player, compute a fixed bank of shape features of the time series, and run the same tournament on those.
- **Why it might be true:** The first pass concluded that levels are crowded and dynamics are open. The generator should therefore produce dynamics by construction. Each filter asks a different question of the same column, and next season can be the judge every year without anyone having to think of the feature by hand.
- **Compute:** `$PITCH`: columns = every numeric physical column (about 30). Filters = within-game slope; within-game jitter (SIG-02); game-to-game drift variance; lag-one autocorrelation across games; half-life (SIG-01); number of change points per season (SIG-06); peak-hold ceiling minus mean (SIG-16); first-inning minus last-inning; early-season minus late-season; coupling to a second column (residual spread after regressing on speed). About 30 × 10 = 300 features per pitcher-season and the same for hitters on swing columns. Feed to the existing tournament code with the harness's multiple-comparison correction.
- **Beats what:** The public set used in T15 and T16 (wOBA, xwOBA, strikeout and walk rates, age, fastball speed), and the first tournament's result of nothing new.
- **Test:** Features from 2023 predict 2024; from 2024 predict 2025; survivors frozen for 2025 to 2026. Pass: more survivors after correction than chance allows in both develop pairs, with the same sign. State the count of all features tried.
- **Kill if:** Survivors match chance again. Then dynamics do not carry at season level either, and they belong only to in-game and in-month uses.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. A few minutes per season if computed by grouped numpy passes.
- **Callout?:** no.

## SIG-27: Scoring the signal chain (how much of an outcome is skill)
- **Idea:** For any event type, compute how much of its game-to-game variation is lasting signal, and express each box-score line as a signal share. A strikeout is mostly pitcher signal; a single is mostly noise. Then rebuild a pitcher's line weighting each event by its signal share for the question asked.
- **Why it might be true:** The first pass found "strikeouts, not hits" by trial. That is a special case of a general rule: weight each observation by how much it tells you about the hidden level. A weighting derived from the persistence of each event type, rather than from run values, should be the best in-game read.
- **Compute:** `$WARDATA/events` 1998–2025: per pitcher-game counts of `k`, `walk`, `hbp`, `hr`, `single`, `double`, `triple`, ground and fly outs (`bbt`), swinging strikes and called strikes from `pitches` strings. For each, within-game split (first 12 batters against the rest) covariance with rest-of-outing wOBA from `retro_pa_residuals`. Solve the least-squares weights (a Wiener filter: signal covariance times inverse of total covariance) in numpy. Output one "read so far" number.
- **Beats what:** T12's single-channel rule (strikeouts short of usual), game score, and fielding-independent pitching used in-game [memory].
- **Test:** Fit 1998–2018; validate 2019–2025 on Retrosheet. Pass: rest-of-outing gap (top against bottom third) at least 5 wOBA points wider than T12's on the same games, paired interval over games. Not fully fresh on 2026, since T12 was judged there; say so and treat 2027 as the clean judge.
- **Kill if:** The optimal weights put nearly everything on strikeouts and the gain over T12 is under 2 points. That would confirm T12 is already close to the best linear read.
- **Novelty (1–5):** 3. Linear weights by run value are everywhere; weights by in-game information are not, that I know.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "By the signs that actually carry, this is a much better start than the four hits suggest."

## SIG-28: Does the battery share a pulse?
- **Idea:** Look for shared day-to-day movement between a catcher and the pitchers he catches that neither shows alone: on days the catcher's own hitting and blocking are off, do his pitchers' pitch choices and zone rates move too?
- **Why it might be true:** A worn-down catcher (fourth day in a row, a day game after a night game) may call a simpler game and set a worse target. If so, the catcher's own form signal and his pitchers' command signal will be coupled at lag zero, and the catcher's consecutive-days count will lead both.
- **Compute:** `$PITCH` `fielder_2` by date gives consecutive days caught. Pitcher signals per game: zone rate, edge rate, pitch-class entropy, wild pitches and passed balls (`$WARDATA/events` `wp`, `pb`), called-strike rate above expected on edge pitches. Catcher signals: his own `bat_speed` ceiling and chase rate as a hitter that day. Cross-correlation within catcher across games; and all signals against consecutive days caught, within catcher-pitcher pair.
- **Beats what:** Framing runs as a season level, and the plain "catchers need days off" rule of thumb [memory].
- **Test:** 2023–2024 develop, 2025 held out. Pass: called-strike rate above expected falls by at least half a point from day one to day four of a streak, within catcher (interval over catchers); and pitcher zone-rate deviation correlates with the catcher's own bat-speed deviation above a shuffle null.
- **Kill if:** No streak effect and no coupling. Selection is the danger: managers rest catchers who look tired. Use within-catcher comparisons and say the residual bias out loud.
- **Novelty (1–5):** 5. Odd enough that I doubt anyone has looked [memory].
- **Feasibility (1–5):** 3. Effects will be small; power is doubtful with three seasons.
- **Callout?:** yes. "Fourth straight day behind the plate. Catchers on day four get about one fewer borderline call a game."

---

## My top 5

1. **SIG-01, the half-life table.** It is cheap, it generalises the first pass's biggest lesson into one number per signal, and every other detector here needs it to know how long an alarm should stay lit.
2. **SIG-03, the common-mode correction.** It should sharpen the strongest result the lab already holds (velocity today), it takes an afternoon, and it removes a source of false alarms from every tracking-based callout.
3. **SIG-08, bursts of balls.** Twenty-eight seasons of pitch strings give huge power, the question (is "he's lost it" real?) is one fans ask every night, and either answer is publishable.
4. **SIG-05 with SIG-04, the alarm and its ledger.** A "something changed today" detector is only worth having if it states and keeps its false alarm rate; building the audit first makes every later detector honest by default.
5. **SIG-12, measured timing error.** It is the newest data and the oldest claim in pitching, measured directly from the bat for the first time; it has the best chance of being a pitcher measure nobody else publishes.

Close behind: SIG-11 (the hitter's memory kernel) and SIG-25 (the whiteness test), which together would say whether sequencing matters at all and where the lab's models are still leaving signal.
