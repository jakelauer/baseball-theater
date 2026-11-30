# Round 3 ideation, lens: the pitch-level, physical and biomechanical record

## Summary (max 250 words)

Twelve new ideas, all built from Savant's pitch export (2023-2025; I looked at 2024: 711,899 pitches). None repeats `IDEAS.md`. Where an idea twists a refuted or proposed one, it says why the old result does not apply.

An honest warning first. A reflective WAR already credits the result of each play, so a new physical stat can add value in only three ways: **(a)** move credit between teammates or to a non-player (catcher/pitcher, pitcher/manager, batter/pitcher); **(b)** strip a context out (air density); **(c)** explain a residual we have no theory for. Pure "this pitcher has nasty spin" stats add nothing to attribution. I ranked on (a)-(c).

Four I would test first:
1. **Steal Clock**: split each steal between pitcher and catcher from the pitch's own flight time and location. It targets A11, the one split three agents could not settle.
2. **Stay-Too-Long**: the cost of leaving a pitcher in after his velocity, release point and arm angle fade, moved from pitcher to manager.
3. **Pitcher as Ninth Fielder**: comebackers and bunts, scored against hit difficulty.
4. **Carry-Neutral**: remove game-day air density (and Coors' thin air within a day) from fly-ball outcomes.

Two cheap probes killed ideas on the spot (crouch zone: a 0.15-inch shift; sv_id timestamps: empty, so tempo is not derivable). Three more probes: derived steal attempts work (3,818 SB and 492 CS in 2024), a pitcher's flight time repeats at r 0.96, and fly-ball carry rises about 6 ft from April to July.

## Verdict table

All ideas are `proposed`; the right-hand column is only what the tiny probes showed.

| Idea | Status | One-line evidence |
| --- | --- | --- |
| R1 Steal Clock | proposed (high testability) | Attempts derivable: 3,818 SB / 492 CS in 2024; flight time is a stable pitcher trait (r 0.96, SD 11 ms) |
| R2 Stay-Too-Long (fatigue signature → manager) | proposed (medium-high) | 305 pitcher-games in 2024 were followed by a 30+ day gap (injury/option proxy) |
| R3 Pitcher as Ninth Fielder | proposed (high) | 4,426 balls in play to the pitcher in 2024 (3,038 outs, 660 singles, 71 errors) |
| R4 Carry-Neutral (air density) | proposed (medium) | Hard 25-35° flies: non-Coors 380 ft April → 386 July; Coors +12 to +26 ft more |
| R5 Arm-Slot Tell | proposed (medium-high) | arm_angle present on 99.2% of pitches |
| R6 Two-Strike Gear (swing-length adjustability) | proposed (medium) | bat speed / swing length on 44.5% of pitches (swings only, 2024) |
| R7 Plane Match (VAA vs attack angle) | proposed, probably small | Inherits T9's tiny interaction (0.005-0.010 runs/PA) unless plane is special |
| R8 Wake Movement (movement the spin cannot explain) | proposed (medium) | spin_axis and pfx present; needs a spin-efficiency model |
| R9 Availability Precursors | proposed (low-medium) | Gaps are in the export (96.5% non-null); real injuries are not |
| R10 Cushion Zone (called-strike physics at the border) | proposed (medium) | Uses plate x/z plus sz_top/sz_bot |
| R11 Contact-Point Timing Slack | proposed (medium) | intercept columns exist; check coverage |
| R12 Dirt-ball Dividend (pitch-height share of wild pitches/steal outs) | proposed (medium) | Pairs with R1's attempt list |
| (killed) Crouch Zone | refuted by probe | Zone top moves only 0.012 ft (0.15 in) from 0 to 2 strikes; within-PA SD 0.053 ft |
| (killed) Pitch Tempo | blocked | `sv_id` is 0% filled, so no pitch timestamps (confirms I9) |

## Details

### How I probed

Scripts are `probe1.py` and `probe2.py` in this folder (one core, `nice -n 19`, only the columns needed, 2024 only). I looked at 2024 and never fit anything, so there is no train/test split to report and no multiple-comparison count beyond the five probes above. For all ideas below the lab's rule applies: fit on early seasons and test on held-out ones. Pitch data exist only for 2023-2025 (2024 and 2025 are on disk now), so the pre-declared rule is **fit 2023 and 2024 odd game-days, test even game-days and 2025**, with player-level bootstrap intervals. Local leaderboards are only OAA, sprint speed and xStats. **There are no pop-time, arm-strength or outfield-jump files locally**; ideas needing them say so.

### R1. Steal Clock: who really made the steal

- **Fan pitch.** A steal is a race. We time the pitcher's half and compare.
- **Definition.** Find every steal attempt from the pitch export: a pitch where a runner is on 1B and 2B is empty, and the next pitch of the same plate appearance has that runner on 2B (steal) or the outs went up with the bases clear (caught). In 2024 this gives 3,818 successes and 492 caught (it also catches some wild-pitch advances; flag by the pitch's description and the lab's Retrosheet steal flags). For the pitch thrown, compute flight time from `release_pos_y`, `vy0`, `ay` (solving for y = 17/12 ft), plus `plate_x`, `plate_z`, pitch type, `release_speed`. Model P(success) = f(runner sprint speed, lead proxy, pitcher's flight time, pitch location, catcher pop time/arm where available). The pitcher's physical share is the part of the log-odds explained by flight time and location; the catcher's is the residual that follows the catcher across pitchers.
- **Mechanism.** The unsettled A11 split (catcher share 0.35 to 0.75 depending on test) comes from using only outcomes. The pitch itself is a physical clock that the catcher does not control (about 11 ms SD of flight time between pitchers; a 90 ft run lasts about 3.3 s, so 11 ms is roughly a third of a foot). Pitch location controls the catcher's transfer time.
- **Conservation.** Steal runs are already split pitcher/catcher by a rule; this replaces the rule per play. Credit moves pitcher ⇄ catcher inside the same team; the runner's share is unchanged.
- **Cheapest decisive test.** Play-level validation: predicted catcher credit vs pop time and arm (leaderboard; needs a download the lead may approve) and a follows-the-player check (catcher residual traveling with movers, a pitcher's flight-time effect traveling with him; r 0.96 shows the trait is stable, so state the stability bias). Refuted if flight time and location add under 2% to the pseudo-R² of steal success over runner speed alone, or if the catcher residual does not repeat (year-to-year r under 0.2).
- **Strongest case against.** Steal success is mostly the runner's jump and lead, which the export does not contain; 4,310 attempts a year and an 11 ms SD may leave only a tiny signal; the earlier test may already have approximated this. Rebuttal: we do not need a large pitcher effect, only a better-founded split than a coin flip; concession: the lead is unmeasured, so the share will carry wide intervals.
- **Testability: high.** Data on disk; only pop time is missing and the test works without it.

### R2. Stay-Too-Long: what a tired pitcher costs and who decided

- **Fan pitch.** The manager left him in one batter too long, and we can see the arm give out on the radar.
- **Definition.** For each pitcher-outing, build a fatigue signature per batter faced from rolling changes in `release_speed` (fastball, pitch-type-adjusted), `release_extension`, `release_pos_x/z`, `arm_angle`, and spin. Fit, on early seasons, how the signature predicts the next batter's run value (`delta_run_exp`) holding stuff and batter quality fixed. Then for each PA where the signature predicts more than 0.02 runs of extra damage and the manager leaves the pitcher in, take that excess out of the pitcher's runs allowed and book it as a decision cost to the manager.
- **Mechanism.** N8 (velocity as a fatigue meter) is proposed but untested; X11 refuted a per-pitch tire effect at a fixed batter number; X3 found no bullpen hangover. This twist is different: it tests a multi-signal signature (not velocity or pitch count alone), and it exists to move **credit**, not to predict. The pitcher is charged for results he was set up to fail; the manager is a non-player.
- **Conservation.** Excess runs leave the pitcher and go to the manager line (non-player). The same plays' fielders and batters are not touched.
- **Cheapest decisive test.** Full-season: does moving the credit shrink the within-team spread of pitcher credit that does not repeat from outing to outing? Player-level: pitchers with the same stuff but different managers should show the signature-damage link regardless; manager credit should travel with the manager (needs the manager link from the MLB game feeds). Refuted if the signature's marginal prediction of next-batter damage is zero (CI contains 0) after velocity alone.
- **Strongest case against.** X11 and X3 are nulls and managers use pitch counts and bullpen readiness, so a skeptic says the outing-level fade is small and any real effect is already pitcher skill. Rebuttal: those nulls tested one variable at a fixed batter number; a signature may still fail, and a null is itself a publishable result.
- **Testability: medium-high.** The pitch data are there; the manager link is not (game-feed download).

### R3. Pitcher as Ninth Fielder

- **Fan pitch.** He is on the field for every ball hit back at him; nobody grades him as a fielder.
- **Definition.** Take balls in play with `hit_location == 1` (4,426 in 2024). Estimate difficulty from `launch_speed`, `launch_angle`, `hc_x/hc_y`, bunt flag. The pitcher's fielding runs = actual outcome minus expected outcome given difficulty, valued with the run-expectancy table. Cross-check with Retrosheet putouts/assists and errors at position 1 (`po1`, `a1`, `e1`) for 1998-2025, which also gives a 28-season test of repeatability that Savant cannot.
- **Mechanism.** OAA excludes pitchers. Pitchers' fielding is now either in "team defence" or spread through the pitcher's runs allowed. It is a real spread (a comebacker is turned into an out or a single).
- **Conservation.** Credit moves from the pitcher's batted-ball bucket (and the team average that A1 found) onto his fielding line: pitcher runs allowed go down by the same amount; no new runs.
- **Test.** Repeatability (odd/even, year to year) with Retrosheet's 28 seasons; play-level: his credit vs hit difficulty (the physical measurement). Refuted if year-to-year r is under 0.1 and his sum is under 1 run a season SD.
- **Strongest case against.** About 4,400 balls over about 1,400 pitchers is about 3 per pitcher, and even a skilled glove gets few chances; the value may be a fraction of a run. Rebuttal: the idea is a completeness fix (nobody owns the play); honest outcome probably "small, but not nobody's".
- **Testability: high.**

### R4. Carry-Neutral: the same swing flies farther on a hot day

- **Fan pitch.** A 95 mph, 30° fly ball goes 380 feet in April and 386 in July; in Denver, 400 to 412. WAR treats those as the same.
- **Definition.** Model fly-ball distance and home-run probability from `launch_speed`, `launch_angle`, `hc_x/hc_y` (spray), park, **game date temperature and air density** (MLB game feed weather: temperature, wind, roof; elevation from the park). Reweight each ball's expected outcome to a neutral air density; the run adjustment is applied day by day, not a season-long park factor.
- **Mechanism.** W17 refuted component park factors but used season-average factors. The within-park, within-season variation (the 6 ft April→July rise in my probe) is context that the park average does not carry and a hot-weather hitter or cold-weather pitcher benefits from. Probe: non-Coors hard 25-35° flies average 380.3 ft (April, n 1,225) to 386.3 (July, n 1,181); Coors 392 to 412.
- **Conservation.** A context removal: it changes the team total (it is a neutralisation, like park), and moves credit between batter and pitcher in the same games.
- **Test.** Full-season: does the correction reduce the unexplained-by-park team-run variance and the SD of the player-level miss? Play-level: expected distance vs observed distance residual by temperature. Refuted if the added explained variance over a good park factor is under 1 per mille, as W17 found.
- **Strongest case against.** W17's result (+2 to +4 per mille) suggests it is tiny; home runs are a small share of plays. Rebuttal: the day-level weather term is new, but I expect about 0.1 runs per team-season SD and would report it that way.
- **Testability: medium.** Needs game-feed weather (a download) or a month proxy.

### R5. Arm-Slot Tell

- **Fan pitch.** Does a hitter learn the pitch from the pitcher's arm?
- **Definition.** For each pitcher-season, classify pitch type from release point and arm angle alone (a simple nearest-centroid classifier on `release_pos_x`, `release_pos_z`, `arm_angle`). Tell score = how often the release alone predicts type above chance. Test: do hitters chase and swing-and-miss less against high-tell pitchers (using the lab's per-pitch eye-run ledger S6)?
- **Mechanism.** X6 refuted tunnelling by trajectory similarity; the release's separation is the earlier, simpler cue and was not tested. If real, a pitcher's whiff and chase residuals split into "stuff" and "tell"; a hitter's eye runs get a pitcher-controlled context.
- **Conservation.** Moves credit between pitcher and hitter in the same plate appearances.
- **Test.** Within-pitcher: pitches thrown from an unusually separable slot (days with tell) vs not, controlling pitch type and location. Refuted if the tell score's partial correlation with the batter's chase rate against that pitcher is within ±0.05.
- **Against.** Hitters cannot see arm angle at 90 mph to a few degrees; tunnelling null suggests recognition is not the bottleneck; "unpredictability" null too. Rebuttal: those were pitch-sequence and trajectory tests; a null here would complete the picture.
- **Testability: medium-high.**

### R6. Two-Strike Gear (adjustability)

- **Fan pitch.** Good hitters shorten up with two strikes. How much, and what does it cost?
- **Definition.** Per hitter-season, mean `swing_length` and `bat_speed` by strikes (0, 1, 2) and the exit-velocity and whiff outcomes by swing. Gear = (two-strike shortening) × (whiffs avoided − power lost) valued in runs with `delta_run_exp`. The credit is not new value: it is a **decomposition** of the batter's own runs into "swung the same" and "adjusted".
- **Mechanism.** WAR counts the result; this says whether the two-strike line is skill or luck, informing the "repeat" test. Mostly descriptive.
- **Conservation.** Within the batter (no teammate moves), so it cannot change team totals or attribution; it can only change what we say about the skill. Marked as a leaderboard idea, not WAR.
- **Test.** Reliability (odd/even); whether Gear predicts the batter's two-strike run value out of sample (but that is prediction, so reflective use is limited).
- **Against.** Bat tracking exists for only 44.5% of pitches (swings) from 2023; contact selection means we see only swings. Concession: low WAR value; included for the owner's request for new stats.
- **Testability: medium.**

### R7. Plane Match

- **Fan pitch.** The pitch comes down at an angle; the bat goes up through it at another. Matching the planes is contact.
- **Definition.** Vertical approach angle at the plate from `vy0`, `vz0`, `ay`, `az` and plate location; compare with `attack_angle`; match = |VAA − attack angle|. Regress exit-velocity/launch outcome on match.
- **Mechanism.** It shifts credit on contact between batter and pitcher beyond the single contact-quality model (A2).
- **Test.** Added explained variance in xwOBA-on-contact over speed, bat speed, and location. Refuted if under 0.5% of variance.
- **Against.** T9 found the whole batter×pitcher interaction is 0.005 to 0.010 runs per PA, so a plane-match term is probably within that. Rebuttal: T9 used identities, not geometry; still expect small. **Probably small.**
- **Testability: medium.**

### R8. Wake Movement

- **Fan pitch.** Some pitches break more than their spin explains: the seam is doing it.
- **Definition.** Expected break from spin rate, spin axis, speed, and release (a Magnus model, or simply pitch-type × spin-axis cells); wake = observed `pfx_x/pfx_z` minus expected.
- **Mechanism.** A pitcher-owned trait the Savant spin leaderboards do not show; a lead for pitcher outcomes unexplained by contact (the pitcher-side leftover once A2 splits contact).
- **Conservation.** None needed (no credit moves); it explains a residual.
- **Test.** Reliability; partial effect on whiff rate after location and velocity. Refuted if r with whiff residual is under 0.05.
- **Against.** "Stuff" models already include movement; wake is only a re-labelling. Concession: a fan stat more than a WAR lever.
- **Testability: medium.**

### R9. Availability Precursors

- **Fan pitch.** The signs show before the injury list does.
- **Definition.** Flag pitcher-outings followed by a gap of 30+ days (305 in 2024, from `pitcher_days_until_next_game`, 96.5% non-null; includes optioned players and rest-of-season gaps). Compare the preceding outings' velocity, arm angle, extension, release-point drift against matched controls.
- **Mechanism.** Value of availability (H18 proposed). WAR gives injured players zero; the team replaces them with replacement-level. A precursor would show that some below-par games were played hurt, which belongs to "player played hurt" not "player was bad".
- **Conservation.** Moves credit between the pitcher and the team's medical/usage decision (non-player).
- **Test.** Hold out 2025; refuted if the AUC is under 0.55.
- **Against.** The gap proxy mixes injury, demotion and rest; the sample is tiny (305 gaps); real IL data need a download. Concession: low confidence.
- **Testability: low-medium.**

### R10. Cushion Zone

- **Fan pitch.** Pitches that clip the edge are strikes to some catchers and umpires and balls to others; the physics (movement late and at the edge) may explain who gets them.
- **Definition.** Strike probability vs distance to the border from `plate_x`, `plate_z`, `sz_top`, `sz_bot`, with the pitch's late break (`api_break_*`, `ax/az`) and its height at the border; catcher and pitcher residuals after the umpire fingerprint (S9).
- **Mechanism.** Splits framing (A14) into an arrival-physics component the pitcher owns and a receiving component the catcher owns. A14 took the pitcher out only through his average, not the pitch's arrival geometry.
- **Conservation.** Pitcher ⇄ catcher.
- **Test.** Catcher framing credit's reliability and follow-the-player slope with and without the physics term; the A14 numbers (r 0.64; movers 0.65 to 0.68) are the bar.
- **Against.** Zone-model already controls location; the gain may be tiny (a catcher's share was already 3 to 20% pitcher). **Testability: medium.**

### R11. Contact-Point Timing Slack

- **Fan pitch.** Contact point in front of or behind the plate tells you who was early or late.
- **Definition.** From `intercept_ball_minus_batter_pos_y_inches` (and x) with pitch speed: slack = intercept depth − expected for that pitch speed and location. Link to outcome (pulled air vs weak opposite-field).
- **Mechanism.** Adds the batter's timing as the explanation for the ball-in-play share the pitcher vs batter model gives each; it targets the same seam as A2.
- **Conservation.** Batter ⇄ pitcher (contact quality). **Test.** Added variance explained over bat speed and location; refuted below 0.5%.
- **Against.** Measuring timing as a "who did it" is circular (late contact is the outcome). **Testability: medium** (needs coverage check).

### R12. Dirt-Ball Dividend

- **Fan pitch.** Wild pitches are sometimes the pitcher's miss and sometimes the catcher's miss; the pitch's height and break say which.
- **Definition.** Using R1's attempt list plus wild pitches / passed balls from Retrosheet: model P(ball gets away) from plate z, plate x, break, speed; the part explained by the pitch is the pitcher's, the rest the catcher's.
- **Mechanism.** Extends A13 (catcher blocking vs scorer) with a physical pitch-difficulty term.
- **Conservation.** Pitcher ⇄ catcher. **Test.** Catcher credit vs Savant blocking leaderboard (A13's r 0.60 is the bar). Refuted if no gain.
- **Against.** A13 already moved r 0.32 → 0.60; the residual may be noise. **Testability: medium-high.**

### Killed by the probes

- **Crouch Zone.** Idea: a hitter's per-pitch measured zone changes with his stance, so his called-strike zone shifts with the count. Probe: zone top varies by 0.012 ft (0.15 in) between 0 and 2 strikes; within-PA SD is 0.053 ft (0.6 in). Not worth a test.
- **Pitch Tempo.** `sv_id` timestamp is empty in 2024 (0% filled), so tempo and "quick-pitch holds runners" cannot be derived from public pitch data. Confirms I9's note. A holding/tempo idea would need the MLB feed's event times.
- **Delivery time to the plate** cannot be derived either: flight time is from release; the delivery time before release is not in the export.

### Ranking (testability-weighted value)

| Rank | Idea | Value if right | Testability | Reason |
| --- | --- | --- | --- | --- |
| 1 | R1 Steal Clock | medium (A11 stalled) | high | Data on disk, direct play-level test |
| 2 | R3 Ninth Fielder | small-medium (completeness) | high | 28 seasons of Retrosheet |
| 3 | R2 Stay-Too-Long | medium-large (manager line) | medium-high | Could be big for the manager directive |
| 4 | R4 Carry-Neutral | small | medium | Day-level weather is new |
| 5 | R12 Dirt-Ball Dividend | small-medium | medium-high | Rides on R1 |
| 6 | R5 Arm-Slot Tell | medium | medium-high | Tests the one deception cue left |
| 7 | R10 Cushion Zone | small | medium | |
| 8 | R8 Wake Movement | small (descriptive) | medium | |
| 9 | R11 Timing Slack | small | medium | |
| 10 | R6 Two-Strike Gear | none for WAR | medium | Fan stat |
| 11 | R9 Availability | unknown | low-medium | Data gap |
| 12 | R7 Plane Match | small | medium | T9 says small |

### Protocols for the top four

**P1. Steal Clock (R1).** Data: `data/savant_pitch/{2023,2024,2025}.parquet` (columns `game_pk, at_bat_number, pitch_number, on_1b, on_2b, on_3b, outs_when_up, release_pos_y, vy0, ay, plate_x, plate_z, release_speed, pitch_type, pitcher, fielder_2, events/description`), `savant/sprint_*.csv`, Chadwick register for ids.
1. Sort by `game_pk, at_bat_number, pitch_number`. Mark an attempt on a pitch with a runner on 1B and none on 2B where the same PA's next pitch has the same runner id on 2B (success) or outs rise with 1B and 2B empty (caught). Drop attempts on the last pitch of a PA by using Retrosheet `sb2/cs2` flags as the cross-check; report the match rate.
2. Flight time t: solve 0.5·ay·t² + vy0·t + (release_pos_y − 1.4167) = 0 (smaller root).
3. Fit logistic P(success) on runner sprint speed (season), t (pitcher-season mean and the pitch's own), plate_z, |plate_x|, pitch-in-dirt flag, count. Odd game-days of 2023-24 fit; even game-days and 2025 test.
4. Decompose the success log-odds into pitcher part (t, location terms), runner part (sprint), catcher part (catcher fixed effect, shrunken). Convert to run credit using the +0.2/−0.4-type RE values of the lab's steal credit (use the existing run-values from the war-v2 steal step; do not invent new ones).
5. Report: catcher share by season with bootstrap CI (resample catcher-seasons), year-to-year r of the catcher effect, mover slope, correlation with Savant pop time/arm if the lead downloads it. Refute per (e) above.

**P2. Stay-Too-Long (R2).** Data: same pitch parquet plus MLB game feed manager and pitching-change logs (a lead-approved download, one request per 3.5 s).
1. For each pitcher-outing and batter faced, compute the rolling mean of fastball velocity (minus pitcher's first-inning mean), extension, release x/z, arm angle over the last 15 pitches.
2. Fit `delta_run_exp` of the next PA on signature + stuff + batter hand and quality (odd days 2023-24). Hold out even days and 2025.
3. For each held-out PA, excess = predicted damage − baseline; if the pitcher was not replaced, charge excess to the manager, remove it from the pitcher. Check conservation (sum zero).
4. Report: SD of manager credit, its year-to-year r, mover slope (managers who change teams), and whether the pitcher's credit gets more repeatable after the move (odd/even). Refute: marginal signature effect has CI containing zero beyond velocity alone.

**P3. Ninth Fielder (R3).** Data: Retrosheet `plays.zip` 1998-2025 (`po1`, `a1`, `e1`, `loc`, `hittype`), Savant pitch file for difficulty.
1. Select balls with first fielder = pitcher (Retrosheet `firstf == 1`; Savant `hit_location == 1`, 4,426 in 2024).
2. Difficulty = expected out probability from launch speed, angle, spray, bunt flag (fit 1998-2014 in Retrosheet by `hittype`/`loc`; fit Savant 2023-24 for physical).
3. Pitcher runs = Σ (expected − actual outs) × RE value of the out. 4. Odd/even and year-to-year r over 28 seasons; compare with the team's pitching-staff total. 5. Credit moves: subtract from the pitcher's batted-ball bucket; verify team sums unchanged to 1e-9. Refute if r < 0.1.

**P4. Carry-Neutral (R4).** Data: Savant pitch parquet (`launch_speed, launch_angle, hc_x, hc_y, hit_distance_sc, home_team, game_date`) plus game-feed weather (temperature, wind, roof) and park elevation.
1. Fit distance and HR probability on launch speed, angle, spray, park, air density (from temperature, pressure by elevation); even days 2023-24 train, odd days and 2025 test.
2. For each ball, replace the air density by the league-neutral (sea-level 70°F) value, get the change in expected run value. 3. Aggregate by batter, pitcher, team-season; compare the team-level run residual against an ordinary park factor (W17 bar: +2 to +4 per mille). Refute if the gain is below 1 per mille.

## Threats

- **2023-2025 only.** Pitch data cover three seasons; any physical idea has a short history and little repeatability evidence across eras, and the held-out rule (odd/even game-days) is weaker than a season hold-out because a player's days are correlated.
- **Derived attempts.** R1's steal list comes from state changes; wild-pitch and pickoff advances, ejections, and substitution of runners can fake attempts. Cross-check against Retrosheet before using.
- **Probe size.** The probes use one season and no models; they show the data exist, not that effects do. The carry numbers are raw means (month and park confounded with batters).
- **Circularity.** R2's "excess damage" is defined from a model fit on the same outcome stream; R11's timing is partly the outcome.
- **Double counting.** Anything that moves credit to a non-player (R2) must come out of the pitcher; R1/R10/R12 all touch the pitcher-catcher seam and must not be stacked without one combined split (otherwise a pitch's difficulty is credited twice).
- **Stability bias.** Any follows-the-player check favours stable traits (flight time r 0.96); say so.
- **Unlisted data.** Pop time, arm strength, outfield jump and lead distance are not local, and the export has no steal events or pitcher delivery time.

## Next

Run P1 first (cheapest, highest stall value), then P3 (Retrosheet only), then P2 and P4 once the lead approves a game-feed download. Ask the lead whether Savant's catcher pop-time/arm and OF jump leaderboards can be downloaded: they unlock the play-level validation for R1, R12 and an OF-jump idea I could not specify without the data.
