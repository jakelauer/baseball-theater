# Ideation: physics and biomechanics lens (PHY)

Lens: the ball and the body as physical systems. 27 ideas. Nothing here has been run; every number below is a pass mark, not a result.

## Notes that apply to every idea

- **Files.** `$PITCH` is the Statcast pitch file (2023 to 2025). `$LAB` is the tidy unified file. `$WARDATA` is Retrosheet and the Savant leaderboards. Paths are in `COMMON.md`.
- **Trajectory.** Statcast gives each pitch as a constant-acceleration path: position `release_pos_x`, `release_pos_y`, `release_pos_z`; velocity `vx0`, `vy0`, `vz0` and acceleration `ax`, `ay`, `az`, quoted at 50 feet from the plate. "Rebuild the path" below means: solve that path for position and velocity at any distance from the plate. The front of the plate is at 17 inches (1.417 feet).
- **Coverage, checked on the schema and null rates.** Bat-path columns (`bat_speed`, `swing_length`, `attack_angle`, `attack_direction`, `swing_path_tilt`, `intercept_ball_minus_batter_pos_x_inches`, `intercept_ball_minus_batter_pos_y_inches`) are filled on 20% of 2023 pitches (second half only) and 46% of 2025 pitches (all swings). `miss_distance` is filled only on swinging strikes (11% of pitches in 2025). `arm_angle`, `spin_axis`, `release_extension` are 99% filled. There are **no pitch timestamps and no umpire ids** in `$PITCH` (both columns are empty), and no fielder or runner tracking.
- **The 2026 judge.** `$LAB/unified_2026.parquet` has 35 tidy columns and, by its schema twin for 2025, lacks spin, release, acceleration and bat-path fields. I did not open any 2026 file. Ideas that need those fields can be judged on 2026 only if the locked `statsapi_1_2026/` feed carries them (the lead should check under the lock), or after a lawful 2026 pitch pull. Each idea says what it needs.
- **Default split.** Develop on 2023 and 2024, check on 2025, freeze, then judge on 2026. "wOBA" is the usual all-in-one batting value per plate appearance. "xwOBA" is the same thing estimated from exit speed and launch angle. "Whiff" is a swing and miss.
- **Claims about other sites** are marked `[memory]` unless I read the source in this session.

---

## PHY-01: Tonight's air, measured by the pitches

- **Idea:** Every pitch slows down on its way to the plate, and how much depends on the air. Use all the pitches in a game as a few hundred small air-density probes, and say how far fly balls will carry tonight.
- **Why it might be true:** Drag force is proportional to air density times speed squared. Thin, warm, humid air slows a pitch less and carries a fly ball farther. The same air acts on both.
- **Compute:** `$PITCH`: per pitch, drag index = `-ay` divided by speed squared (speed from `vx0`, `vy0`, `vz0`). Remove each pitcher-and-pitch-type's own season mean (seam orientation changes drag). Average the residual by `game_pk`, and also by inning to catch a cooling night. Then the fly-ball check: `hit_distance_sc` minus distance expected from `launch_speed`, `launch_angle`, spray (`hc_x`, `hc_y`) and park (`home_team`).
- **Beats what:** Park factors, which are one number per park per season, and Savant's xwOBA, which ignores the air. Savant has shown a season-level drag chart for the ball itself `[memory]`; this is the game-level air.
- **Test:** Fit on 2023 and 2024. On 2025, game air index from innings 1 to 3 must predict the carry residual of fly balls in innings 4 to 9 of the same game, beyond the park's mean. Pass: 1 SD of air index moves carry by at least 3 feet, with a 95% interval clear of zero, bootstrapped over games. 2026 judging needs `ay` or start and end speed.
- **Kill if:** The game index has split-half reliability under 0.5 across odd and even pitches, or carry does not follow it once park and month are in.
- **Novelty (1–5):** 3. Physicists have estimated drag from Statcast `[memory]`; a live "how is it carrying tonight" derived from the pitches themselves is not published anywhere I know.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "The air is thin tonight. A fly ball hit the same way is carrying about seven feet farther than usual in this park."

## PHY-02: The decision clock, set for each hitter

- **Idea:** "Late break" should be measured against the moment this particular hitter has to commit, not a fixed point for everyone. A hitter with a quick, short swing can wait longer, so the same pitch breaks "late" for one man and "early" for another.
- **Why it might be true:** Swing time is roughly swing length divided by average bat speed during the swing. Add a fixed reaction delay. Whatever the ball does after that deadline cannot be answered by the swing.
- **Compute:** `$PITCH`: per hitter-season, swing time proxy = median `swing_length` / (0.5 × median `bat_speed`) on competitive swings. Deadline = that plus 100 milliseconds before contact. Per pitch, rebuild the path; unseen break = distance between where the ball crosses the plate and where it would cross if it lost all spin-driven movement after the deadline (keep gravity and drag, drop the `ax` and the non-gravity part of `az` from then on).
- **Beats what:** Fixed-point "tunnel" measures (Baseball Prospectus, 2017 `[memory]`) and raw break in inches.
- **Test:** Whiff per swing and called-strike-on-take rate on 2025, in a logistic model already holding pitch type, speed, location and raw movement. Pass: unseen break adds at least 0.002 to held-out log-likelihood per pitch and beats the same quantity computed with one deadline for all hitters. 2026 needs acceleration and bat-path fields.
- **Kill if:** The per-hitter deadline does no better than a league-wide one, which would mean hitters do not differ in how long they can wait.
- **Novelty (1–5):** 4. Tunnels exist; a hitter-specific deadline built from his own swing does not, as far as I know `[memory]`.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "That slider moved eight inches after the point where he had to decide. For a quicker swing it would have been five."

## PHY-03: Command in milliseconds, and which way he misses

- **Idea:** A pitcher's location misses come from two different errors. One is letting go a few milliseconds early or late along the arm's arc. The other is the body being out of position. Split them, and you can say which way his next miss will go.
- **Why it might be true:** The hand travels on an arc set by the arm slot. A timing error moves the release point along that arc, so an over-the-top pitcher misses up and down, and a sidearm pitcher misses side to side. A posture error moves the whole arc.
- **Compute:** `$PITCH`: per pitcher-game and pitch type, take the 3D release point (`release_pos_x`, `release_pos_z`, `release_extension`). The along-arc direction is set by `arm_angle`. Project each release onto that direction (timing part) and onto the plane across it (posture part). Convert the timing part to milliseconds using hand speed (about pitch speed). Also take the main axis of the `plate_x`, `plate_z` scatter and its angle to the arm-slot plane.
- **Beats what:** Location+ and Command+ (FanGraphs, PitchingBot `[memory]`), which grade where the ball went but not why. The ledger's A3 asks only whether release scatter predicts walks; this splits the scatter by cause and predicts direction.
- **Test:** (a) Geometry: across pitchers, the main axis of plate scatter must line up with the arm-slot plane, correlation at least 0.4. (b) In-game: timing spread over a pitcher's first 30 pitches predicts his ball rate on the rest of the outing beyond his ball rate so far. Pass: interval clear of zero on 2025. 2026 needs release fields.
- **Kill if:** Plate scatter direction has nothing to do with arm slot, or timing spread adds nothing to balls so far.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Release positions are measured to about an inch, so noise is the risk.
- **Callout?:** Yes. "His release is running about two milliseconds late tonight. For his arm slot that means misses up and to the arm side."

## PHY-04: Mechanics drift, before the speed goes

- **Idea:** A tiring pitcher changes shape before he loses speed. Track how far tonight's delivery has drifted from his own first 15 pitches, across every release measure at once.
- **Why it might be true:** The body protects speed by borrowing from elsewhere: the stride shortens, the arm slot drops, the spin-to-speed ratio falls. Speed is the last thing to go.
- **Compute:** `$PITCH`: per fastball, the vector (`arm_angle`, `release_extension`, `release_pos_z`, `release_pos_x`, `release_spin_rate`/`release_speed`, `spin_axis`). Per pitcher, the season's within-game covariance. Drift = Mahalanobis distance (distance in units of his own normal spread) of a rolling 10-pitch mean from tonight's first-15 mean.
- **Beats what:** Speed today against his norm (confirmed on 2026 in the first pass, T10) and strikeouts today (T12). Drift must add to both, not replace them.
- **Test:** Rest-of-outing wOBA allowed after batter 12, with speed drop and strikeout shortfall already in the model. Pass: top versus bottom third of drift differ by at least 8 points of wOBA on 2025, interval clear of zero, bootstrapped over games. This is close kin to T10, so it is not fully fresh on 2026; say so in the pre-registration.
- **Kill if:** Drift carries nothing once speed drop is in. Then speed really is the whole story.
- **Novelty (1–5):** 3. Teams surely do this; no public site shows it live `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "His speed is holding, but his stride is three inches shorter and his arm slot has dropped two degrees since the first inning."

## PHY-05: Does it matter how the movement was made?

- **Idea:** Two pitches can move the same amount, one from pure spin and one partly from the seams catching air. Hitters read spin. Test whether the seam-made movement is harder to hit at equal movement, speed and location.
- **Why it might be true:** A hitter predicts movement from the spin he sees out of the hand. Seam-driven force (called seam-shifted wake) is movement the spin does not advertise.
- **Compute:** `$PITCH`: spin-implied movement direction from `spin_axis`; actual direction from `pfx_x`, `pfx_z`. Gap angle = the difference. Also a magnitude gap: actual movement minus the most that `release_spin_rate` and speed could produce. Take both per pitch, and their within-pitcher spread.
- **Beats what:** Savant's spin-based versus observed movement leaderboard `[memory]`, which shows the gap but never ties it to outcomes at matched movement; and Stuff+ models, which use final movement only.
- **Test:** Matched pairs on 2023 to 2025: same pitch type, hand matchup, speed within 1 mph, movement within 1 inch, location within 3 inches, gap angle differing by 20 degrees or more. Compare whiff per swing and xwOBA on contact. Pass: at least 1.5 points of whiff rate, interval clear of zero, same sign in each season.
- **Kill if:** No difference at matched movement. Then only the final shape matters and the seam story is a how, not a what.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4.
- **Callout?:** No.

## PHY-06: Signed miss: under it or over it, on every swing

- **Idea:** Rebuild how far above or below the ball's centre the bat was, on every swing, not only on whiffs. Then each hitter has a full picture of his vertical aim: where it is centred and how wide it is, by pitch shape.
- **Why it might be true:** A bat-ball collision is a glancing blow when off centre. The launch angle leaves the swing's own upward angle by an amount set by the offset, and exit speed falls. So launch angle, exit speed and bat speed together give the offset back.
- **Compute:** `$PITCH`, swings with bat tracking. On contact: offset index from (`launch_angle` − `attack_angle`) and from exit-speed shortfall (`launch_speed` against the most that `bat_speed` and pitch plate speed allow), calibrated so the two agree. On whiffs: `miss_distance`, signed using pitch height against the hitter's usual contact height for that swing tilt. Fouls: sign from the same rule, size from the index. Per hitter and pitch family: mean (bias) and spread.
- **Beats what:** Savant's squared-up rate and whiff rate `[memory]`, which are unsigned. Neither says he is under the fastball.
- **Test:** (a) Reliability of bias and spread, split-half, at least 0.5. (b) Matchup: a hitter's under-bias on four-seam fastballs times the pitcher's fastball rise predicts pop-ups and whiffs on 2025 beyond both players' rates. Pass: interval clear of zero and better log-likelihood than whiff rates alone. 2026 needs bat-path fields.
- **Kill if:** The contact-side index and whiff-side distance do not join into one smooth distribution, or the sign cannot be recovered better than chance on a check set of obvious cases (pop-ups are under, choppers are over).
- **Novelty (1–5):** 5. I know of no public signed bat-ball offset for every swing `[memory]`.
- **Feasibility (1–5):** 3. The calibration is the hard part.
- **Callout?:** Yes. "He's been under all four fastballs tonight, by about an inch each time."

## PHY-07: Timing error in milliseconds

- **Idea:** Say how early or late each swing was, in milliseconds, and credit the pitcher for the error he caused.
- **Why it might be true:** Where the bat meets the ball, front to back, shows timing. Out in front means early. A few inches at 130 feet per second is a few milliseconds.
- **Compute:** `$PITCH`: `intercept_ball_minus_batter_pos_y_inches` minus the hitter's own median for that pitch location band, divided by the pitch's plate speed (from the rebuilt path). Cross-check with `attack_direction` (pulled-around bat means early). Pitcher measure: mean absolute timing error induced, beyond what his speed gap from the previous pitch predicts.
- **Beats what:** Savant's average intercept point per hitter `[memory]`, and speed differential as the usual stand-in for "keeping hitters off balance".
- **Test:** Timing error must explain xwOBA on contact on 2025 beyond location and bat speed. Then the pitcher measure must be reliable (split-half at least 0.4) and predict his next-season xwOBA on contact beyond his own prior xwOBA on contact. Pass: partial correlation at least 0.15. This is hard ground: contact quality allowed is notoriously unstable.
- **Kill if:** Pitcher-induced timing error is not repeatable. Then timing is the hitter's alone.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He was eleven milliseconds early on that changeup. That is the gap between a line drive and a rollover."

## PHY-08: Flight time in the hitter's frame

- **Idea:** The time a hitter truly has is from this pitcher's release point to this hitter's contact point. Long-striding pitchers shorten it; hitters who let the ball travel lengthen it. Compute it per matchup.
- **Why it might be true:** Perceived speed already corrects for the pitcher's stride. It ignores the other end: a hitter who makes contact a foot deeper gains about seven milliseconds against 95 mph.
- **Compute:** `$PITCH`: hitter's typical contact depth from `intercept_ball_minus_batter_pos_y_inches` (and its spread). Flight time from release (`release_extension`) to that depth on the rebuilt path. Matchup time = pitcher's median by pitch type to this hitter's depth.
- **Beats what:** `effective_speed` (Savant's perceived velocity `[memory]`), which is pitcher-only.
- **Test:** Does matchup flight time explain whiff per swing and timing error (PHY-07) on 2025 better than `effective_speed`, at equal degrees of freedom? Pass: better held-out log-likelihood in each of 2024 and 2025. Second test: do deep-contact hitters lose less against high speed than their overall line predicts?
- **Kill if:** `effective_speed` does as well. The intercept column is relative to the hitter's body, not the plate, so the hitter's position in the box is not in it; if that hides the effect, the idea fails here.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 3.
- **Callout?:** No.

## PHY-09: Plane match: how long the bat and ball share a path

- **Idea:** For each pitch and swing, measure the angle between the ball's incoming path and the bat's path, in 3D. A small angle means a long window where a mistimed swing still hits it. Build it per matchup before the pitch is thrown.
- **Why it might be true:** If the bat travels along the ball's line, being early or late still finds the ball. If the paths cross steeply, only one instant works.
- **Compute:** `$PITCH`: ball direction at the plate from the rebuilt path (vertical and horizontal approach angles). Bat direction from `attack_angle` and `attack_direction`; barrel lean from `swing_path_tilt`. Mismatch = angle between them. Matchup forecast = hitter's typical bat direction at that height against the pitcher's typical approach angles by pitch type.
- **Beats what:** Savant's attack angle and "ideal attack angle" rate `[memory]`, which grade the swing alone against a fixed band; and vertical approach angle as a pitcher-only stat.
- **Test:** Forecast mismatch, built from earlier games only (use `lib/harness.py`), predicts whiff per swing and xwOBA on contact in 2025 plate appearances beyond both players' rates. Pass: at least 0.001 log-likelihood per swing, and a top-versus-bottom-fifth whiff gap of 2 points or more.
- **Kill if:** Mismatch explains the swing after the fact but the forecast version carries nothing. That would make it description only, like the dead facts in the first pass.
- **Novelty (1–5):** 3. The concept is discussed by training companies `[memory]`; a per-matchup forecast tested on held-out games is not public.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "His swing climbs at twelve degrees. This sinker comes down at eight. Their paths cross steeply, and matchups like this miss more often."

## PHY-10: The strike zone as a box, not a window

- **Idea:** The zone is a five-sided prism 17 inches deep. Measure how long each pitch's path stays inside it, and where it enters and leaves, instead of one point on the front edge.
- **Why it might be true:** A curve can miss the front edge and drop through the back. A flat fastball can nick the front and rise out. Umpires see the whole flight and the catch. The automated system judges at one plane in the middle of the plate `[memory]`, so the two will disagree on exactly these pitches.
- **Compute:** `$PITCH`: rebuild the path from the front edge to the back point of the plate; clip to the plate outline and `sz_top`, `sz_bot`. Chord = path length inside. Also flags: front-only, back-only, middle-plane in or out.
- **Beats what:** Called-strike models on `plate_x`, `plate_z` alone, including the earlier study's zone model and public framing numbers.
- **Test:** On called pitches 2023 to 2025, chord length adds to a called-strike model that already has front-edge location, count, hand and pitch type. Pass: at least 0.001 log-likelihood per called pitch held out. Then the 2026 question, pre-registered: pitches that are strikes on the front edge but balls at the middle plane lose called strikes in 2026 against 2025, by more than other edge pitches. That is fresh on 2026 and needs only location plus acceleration.
- **Kill if:** Front-edge location carries everything; chord adds nothing.
- **Novelty (1–5):** 3. People have talked about the 3D zone for years `[memory]`; chord length as a tested term, and a named list of shapes that the challenge system punishes, is not on any public page I know.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That curveball was in the zone for only two inches of its flight. The old way, that is often a strike. Under a challenge it is a ball."

## PHY-11: Where does each umpire "see" the pitch?

- **Idea:** Fit, for each umpire, the depth at which his calls make the most sense. Some call the pitch where it crosses the front; some call it where the catcher receives it.
- **Why it might be true:** The umpire stands behind the catcher and judges a moving ball. The depth at which a breaking ball looks like a strike is a matter of where the eye settles, which should be a personal habit.
- **Compute:** `$PITCH` called pitches, with the home-plate umpire joined from `$WARDATA/retrosheet` by date and teams (the earlier study made this join). For each umpire, rebuild each path and find the depth d, from 2 feet in front of the plate to 3 feet behind, at which a standard zone model has the best likelihood. Do the same per catcher, as a framing mechanism: the catcher changes the apparent depth.
- **Beats what:** The umpire fingerprint card from the earlier study (zone width, reliability 0.63 to 0.78) and public umpire scorecards `[memory]`, which describe size and shift but not depth.
- **Test:** Depth must repeat (split-half at least 0.4 over umpires with 3,000 called pitches). Then the interaction: big-drop pitches gain called strikes with deep umpires, on held-out 2025. Pass: interval clear of zero. This gives the ledger's J1 a mechanism.
- **Kill if:** All umpires fit the same depth within noise.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. The join and the per-umpire fit are fiddly but small.
- **Callout?:** Yes. "Tonight's umpire calls the ball deep, where the catcher gets it. That favours his curveball."

## PHY-12: The straight-line guess and how wrong it is

- **Idea:** Model a simple hitter who watches the first 150 milliseconds of flight and assumes the ball will then behave like the pitch he expected. Deception is how far the real pitch lands from that guess.
- **Why it might be true:** Hitters cannot track the ball all the way; they extrapolate from early flight and a prior. A pitch fools them when its early flight matches the prior and its late flight does not.
- **Compute:** `$PITCH`: rebuild position and velocity at 150 ms after release. Three priors for the rest of the flight: (a) this pitcher's fastball acceleration, (b) the previous pitch's acceleration in this at-bat, (c) the pitcher's mix-weighted mean for the count. Guess error = distance from each predicted crossing to the real `plate_x`, `plate_z`. Keep vertical and horizontal parts apart.
- **Beats what:** Stuff+ (FanGraphs `[memory]`), which grades a pitch alone, and pitch-pair tunnel distance, which compares positions but not the velocity the hitter extrapolates from.
- **Test:** Which prior explains whiffs and frozen takes best is itself a finding about how hitters think. Pass: best prior adds 0.002 log-likelihood per pitch on 2025 over type, speed, location and movement. Note the first pass's five-part stuff index failed on 2026; this is a different quantity but the same crowded job, so set the bar high and pre-register one prior, not three.
- **Kill if:** No prior beats raw movement. Or prior (b) beats (a) in development and reverses on the check season.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** No.

## PHY-13: The slide-step tax, in physical units

- **Idea:** With a runner on first and second base open, pitchers quicken the delivery. Measure what that costs each pitcher in speed, stride and release point, and whether it buys anything.
- **Why it might be true:** A shorter leg lift stores less energy. Some pitchers lose a mile an hour and half a foot of stride; some lose nothing.
- **Compute:** `$PITCH`: per pitcher and pitch type, mean `release_speed`, `release_extension`, `release_pos_z`, `arm_angle`, spin, and location scatter with `on_1b` filled and `on_2b` empty, minus the same with bases empty, same game where possible. Steal outcomes from `$WARDATA/events`.
- **Beats what:** The men-on split in wOBA (ledger H3, the earlier study's untested "stretch tax"), which is an outcome with no mechanism and needs years to settle.
- **Test:** The physical tax is reliable (split-half at least 0.6, since it is measured on every pitch). It predicts the pitcher's men-on wOBA penalty in the next season better than his own prior men-on penalty does. Pass: higher correlation on 2024 to 2025, and the same on 2026 (speed alone is in the tidy 2026 file).
- **Kill if:** Pitchers with a big physical tax show no larger outcome penalty and no fewer steals. Then the tax is free.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "From the stretch with a runner on first, he gives up a mile and a half an hour. Most pitchers give up almost nothing."

## PHY-14: Joules thrown

- **Idea:** Count a pitcher's work in energy, not pitches. Each pitch's energy is the ball's motion energy plus its spin energy. Sum it per inning, per outing, and over a rolling week.
- **Why it might be true:** A 99 mph fastball carries about 20% more energy than a 90 mph one, and the arm's load rises faster than that. Forty hard pitches in two innings is not the same work as forty across four.
- **Compute:** `$PITCH`: per pitch, ½·m·v² + ½·I·ω² with `release_speed` and `release_spin_rate` (ball mass 0.145 kg, standard moment of inertia). Also a load index using v³ as a harsher scaling. Sums by inning, by outing, by trailing 7 and 28 days (`pitcher_days_since_prev_game` and `game_date`). Peak inning load.
- **Beats what:** Pitch count and days of rest; innings totals.
- **Test:** (a) In-game: energy thrown so far predicts speed fade over the rest of the outing better than pitch count, on 2025. (b) Next outing: trailing-week energy predicts next-outing fastball speed against his norm better than trailing pitch count. Pass: lower held-out error in both seasons checked. Speed and pitch counts exist in the tidy 2026 file, so the v² part can be judged there.
- **Kill if:** Energy and pitch count correlate so highly (above 0.97 within pitcher) that neither can beat the other.
- **Novelty (1–5):** 3. Fun and physical; possibly just pitch count in a costume.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has thrown more energy in these three innings than in any full start this year."

## PHY-15: The catcher's legs, read from his bat

- **Idea:** Bat speed is a clean, per-swing measure of what a body has left. Track each hitter's bat speed against his own norm by inning, by day of a streak, and by workload. Catchers are the sharp case: count the pitches they have caught tonight and this week.
- **Why it might be true:** Bat speed comes from the legs and trunk. A catcher squats for 150 pitches a night. If fatigue is real anywhere in the lineup, it is there, and it should show within a game.
- **Compute:** `$PITCH`: per swing, `bat_speed` minus the hitter's season mean for that count and pitch location band (hitters slow down on purpose with two strikes). Catcher workload: pitches where the hitter's id equals `fielder_2` earlier in the same game, and over the trailing 3 and 7 days. Others: consecutive days played from `batter_days_since_prev_game`, day game after night game from dates.
- **Beats what:** Rest-day folklore and the season bat speed number on Savant `[memory]`.
- **Test:** Within-catcher regression on 2024, checked on 2025: bat speed against norm falls with pitches caught tonight. Pass: at least 0.3 mph per 100 pitches caught, interval clear of zero, bootstrapped over catchers. Then does the loss show up in xwOBA? Bat speed is in the tidy 2026 file, so this can be judged on 2026.
- **Kill if:** No slope. Then catchers do not tire in a way the bat shows, which is itself a tidy fact for a callout engine.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has caught 140 pitches tonight. His swings in the ninth inning are usually a mile an hour slower than in the second."

## PHY-16: How many swings does he own?

- **Idea:** Some hitters have one swing. Others have several and choose among them. Count the distinct swings in each hitter's data, and measure how well he picks the right one.
- **Why it might be true:** A swing is a point in a space of speed, length, tilt, attack angle and contact depth. One-swing hitters should be easy to pitch around; many-swing hitters should cover more of the zone and more pitch shapes.
- **Compute:** `$PITCH`: per hitter-season, the cloud of (`bat_speed`, `swing_length`, `swing_path_tilt`, `attack_angle`, `attack_direction`, intercept depth) on full swings. Two numbers: the effective dimension of the cloud (how many independent ways it varies, from the spread of its eigenvalues), and the share of that variation explained by pitch location, speed and count (chosen variety) against leftover (noise). Write the small linear algebra by hand; no clustering package is needed.
- **Beats what:** Savant's per-hitter bat tracking averages `[memory]`, and contact rate as the stand-in for "adjustable".
- **Test:** Chosen variety is reliable (split-half at least 0.6). It predicts a smaller drop against a pitcher's off-speed pitches and a smaller two-strike penalty in the next season, beyond contact rate and chase rate. Pass: partial correlation at least 0.15 on 2024 to 2025.
- **Kill if:** Chosen variety is just contact rate again (correlation above 0.85), or predicts nothing.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** No. A good player-page fact, though: "one of the five most adjustable swings in the game."

## PHY-17: The hole map, predicted from swing geometry

- **Idea:** To reach a low pitch the barrel must tilt down more. Each hitter has his own rule for how tilt and attack angle change with pitch height and width. Where his rule departs from what geometry requires, predict a hole.
- **Why it might be true:** A flat swing cannot stay on the line of a low pitch for long; a steep swing has trouble at the top. Geometry gives the hole without needing hundreds of swings in every cell.
- **Compute:** `$PITCH`: per hitter, regress `swing_path_tilt`, `attack_angle` and intercept depth on `plate_z` and `plate_x` (about six numbers a hitter). Combine with PHY-09's mismatch against the typical pitch arriving at each location to forecast whiff and weak-contact rates across a grid.
- **Beats what:** The hitter's own prior-season zone heat map (what Savant shows `[memory]`), which is noisy in the corners.
- **Test:** Forecast the 2025 whiff rate in each of 13 zones per hitter from 2024 data. Compare three forecasts: last year's raw zone rate, raw rate shrunk toward league, and the geometric model. Pass: the geometric model has lower held-out log-loss than the shrunk raw map for hitters with fewer than 600 swings.
- **Kill if:** The shrunk raw map wins at every sample size.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "His barrel does not tilt enough for pitches at the knees. Expect them to go there with two strikes."

## PHY-18: The infield race: seconds, not ranges

- **Idea:** Every ground ball is a race between the runner and the ball. Fit each infielder's hidden time, from glove to first baseman's mitt, as the number that best explains which close races he wins.
- **Why it might be true:** We know the runner's speed and the ball's speed off the bat. What we do not see is how long the fielder holds the ball and how hard he throws. But the out or safe result on thousands of close plays pins it down.
- **Compute:** `$PITCH` ground balls: `launch_speed`, spray angle and depth from `hc_x`, `hc_y`, fielder id from `hit_location` and `fielder_3` to `fielder_6`. Runner time to first from `$WARDATA/savant/sprint_<year>.csv` by batter. Ball travel time to the fielding spot from exit speed with a standard ground-ball slowing rule. Logistic race model: out if runner time exceeds ball time plus fielder time; fielder time is the fitted per-player number, with a term for throw distance.
- **Beats what:** Outs Above Average for infielders and Savant arm strength `[memory]`, which use tracking we do not have. The claim is not that this beats them overall, only that it isolates the exchange-and-throw part from range.
- **Test:** Fielder time repeats year to year (at least 0.4 for 150-plus chances). Among infielders with similar OAA, it predicts infield-hit rate allowed against fast runners in 2025. Pass: interval clear of zero.
- **Kill if:** Fitted times are not repeatable, or just reproduce OAA (correlation above 0.8).
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 3. Hit coordinates are where the ball was fielded, roughly; that is noisy.
- **Callout?:** Yes. "Against a runner this fast, he has about four tenths of a second less than usual to make this play."

## PHY-19: Advancement margin in feet

- **Idea:** On a single with a runner on first, compute how many feet of spare the runner had or lacked if he tried for third, from the ball's flight and the runner's speed. Grade the decision by the margin, not by the result.
- **Why it might be true:** The time the ball takes to reach the outfielder is physics. The runner's time is his speed. Runners who go on thin margins and make it are reading the ball early; runners who stop on fat margins are leaving bases.
- **Compute:** `$PITCH` hits to the outfield (`hc_x`, `hc_y`, `launch_speed`, `launch_angle`, `hit_distance_sc`); hang or roll time from a standard flight model; runner identity from `on_1b`, speed from the sprint file; advancement from `$WARDATA/events`. Margin = runner's time advantage times his speed.
- **Beats what:** The earlier study's XBC+ (extra bases created) and Savant's baserunning run value `[memory]`. XBC+ counts bases; this prices the chance by physics, so a runner on a slow team with few easy chances is not punished. It also splits the batter's share (ledger E3) cleanly.
- **Test:** Go-rate at matched margin is a runner trait (year to year at least 0.4) beyond sprint speed. It should be less tied to sprint speed than XBC+ is (XBC+ r 0.47).
- **Kill if:** At matched margin, runners do not differ: speed is all there is.
- **Novelty (1–5):** 2. Savant does this with real tracking. Ours is a public-data rebuild with a clearer "decision versus tool" split.
- **Feasibility (1–5):** 3.
- **Callout?:** Yes. "He had eleven feet to spare going to third and stopped."

## PHY-20: Is there such a thing as a heavy ball?

- **Idea:** Players swear some pitchers throw a "heavy" ball that comes off the bat dead. Test it as physics: at equal bat speed and equal squareness of contact, does exit speed depend on the pitch's spin or the pitcher?
- **Why it might be true:** In a glancing collision, incoming spin changes how the ball grips the bat. Topspin-heavy sinkers and high-spin fastballs should leave differently at the same offset. The earlier study found pitch speed explains about 0% of exit speed; spin was not tried.
- **Compute:** `$PITCH` balls in play with bat tracking: residual of `launch_speed` after `bat_speed`, plate speed, and a squareness index (from PHY-06). Regress the residual on `release_spin_rate`, spin direction relative to the bat path, and pitcher identity.
- **Beats what:** The popular belief itself, and "exit velocity allowed" as a pitcher stat on Savant `[memory]`.
- **Test:** Pitcher residual split-half reliability. Pass for "heavy ball is real": at least 0.3 for pitchers with 300 tracked balls in play, and a spin term with the sign physics predicts. This is a truth test in the spirit of the first pass's callout study: a null is a useful result.
- **Kill if:** Reliability under 0.1. Then "heavy ball" joins hot streaks: true as a feeling, worth nothing.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes, either way. "Announcers call his sinker heavy. At equal swings, it comes off the bat no slower than anyone's."

## PHY-21: Where he stands, at-bat by at-bat

- **Idea:** Recover the hitter's distance from the plate on every swing, and watch him move during a game or against one pitcher.
- **Why it might be true:** Hitters crowd the plate to take away the outside pitch and back off after being jammed. It is a visible adjustment that no public number tracks game by game.
- **Compute:** `$PITCH`: the ball's side position at contact is close to `plate_x` (correct to the contact depth with the rebuilt path). `intercept_ball_minus_batter_pos_x_inches` is the ball's side distance from the hitter's body. Their difference is where his body is. Median per plate appearance; change from his season norm and from his previous plate appearance tonight.
- **Beats what:** Savant's batting stance page (distance off the plate, depth, by season or month `[memory]`).
- **Test:** (a) The per-game estimate is stable enough: within-game spread smaller than between-hitter spread. (b) Pitchers respond: inside-pitch share rises after a hitter moves in. (c) The move pays or does not: results on outer-third pitches after moving closer, within hitter, on 2025. Pass: (a) and at least one of (b) or (c) with an interval clear of zero.
- **Kill if:** The estimate's noise per plate appearance is larger than any real move (a few inches).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Only swings carry the columns, so some plate appearances have one data point or none.
- **Callout?:** Yes. "He has moved about two inches closer to the plate since his first at-bat."

## PHY-22: A platoon split from geometry, for a pitcher with no history

- **Idea:** Predict each pitcher's left-right split from how his pitches approach hitters on each side, before he has faced enough of them to measure it.
- **Why it might be true:** The first pass found a pitcher's own platoon split is real. It should be, because it is geometry: a low arm slot makes the ball come from behind a same-side hitter and into the view of an opposite-side one. Movement toward or away from the barrel does the rest.
- **Compute:** `$PITCH`: per pitcher, by pitch type, `arm_angle`, `release_pos_x`, horizontal approach angle at the plate (rebuilt path), `api_break_x_batter_in`, vertical movement, and usage by hitter side. Fit observed split in wOBA (2023 and 2024, pitchers with enough of both sides) on those features, by hand-written ridge regression.
- **Beats what:** The standard method: shrink his observed split toward the league's by sample size `[memory]`; the first pass's proposal P13.
- **Test:** For 2025 pitchers with under 150 career batters faced on the short side, forecast the split three ways: league average, shrunk observed, geometry. Pass: geometry has the lowest error, and geometry plus shrunk observed beats shrunk observed alone for everyone. Hard part: splits are noisy targets, so score on plate-appearance log-loss, not split error.
- **Kill if:** Geometry does no better than league average for new pitchers.
- **Novelty (1–5):** 3. Arm slot and platoon is old lore; a tested forecast for debut-day pitchers is not public `[memory]`.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He has faced nine left-handed hitters in the majors. From his arm slot and his slider, expect them to hit him about thirty points better than righties."

## PHY-23: What the lineup learns the third time through

- **Idea:** The third-time-through penalty is real. Find out what it is made of: are hitters' swings closer in timing, closer in height, or are they simply choosing better pitches?
- **Why it might be true:** Seeing a pitcher is calibration. The hitter's internal model of his release and movement improves, so his errors should shrink in measurable units. Which error shrinks says what is being learned.
- **Compute:** `$PITCH`: by `n_thruorder_pitcher` (1, 2, 3), within pitcher-game and pitch type: mean absolute timing error (PHY-07), vertical miss (PHY-06 or raw `miss_distance` on whiffs), swing rate at pitches in and out of the zone, and bat speed. Then by pitcher trait: unusual release point, number of pitch types, speed drift (PHY-04).
- **Beats what:** The plain league penalty in wOBA, and the usual two rival stories (familiarity against fatigue) that have never been separated with swing data. Ledger H4 asks only about pitch mix.
- **Test:** On 2024, estimate each part's change per time through; check on 2025. Pass: at least one part changes with an interval clear of zero in both seasons, and the parts together reproduce at least half the wOBA penalty. Follow-on: pitchers with odd releases are learned more slowly.
- **Kill if:** No swing-error measure changes while the wOBA penalty remains. Then the penalty is pitcher fatigue or pitch selection, not hitter learning. That would also be worth knowing.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Whiff-only `miss_distance` works even if PHY-06 does not.
- **Callout?:** Yes. "Second time around, hitters' swings at his slider are missing by half as much."

## PHY-24: Closing in: the at-bat as a search

- **Idea:** Within one at-bat, track how each swing's error compares with the one before. A hitter whose misses are shrinking is about to hit it, if he sees that pitch again.
- **Why it might be true:** Each swing gives the hitter feedback on timing and height. Fouls are near misses with information. The pitcher who repeats the pitch is betting the hitter has not corrected.
- **Compute:** `$PITCH`: within `game_pk`, `at_bat_number`, ordered by `pitch_number`: for each swing, error size from `miss_distance` (whiffs) or the offset and timing indexes (fouls, PHY-06 and PHY-07). Trend = change from the previous swing at the same pitch family. Then the next pitch: same family or not, and its result.
- **Beats what:** Two-strike foul counts and the lore that "he's on it". Ledger B3 asks whether changing speed after a two-strike foul pays; this adds the measured closeness.
- **Test:** On 2025, when the next pitch is the same family, the previous swing's error and trend predict contact and xwOBA beyond the players' rates and count. Pass: top versus bottom third of "closing in" differ by 3 points of contact rate, interval clear of zero. Watch for selection: pitchers repeat pitches that are working.
- **Kill if:** A just-missed foul predicts the next swing no better than a wild whiff does.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Depends on PHY-06 for fouls; whiff-to-whiff alone is thin.
- **Callout?:** Yes. "He missed the first slider by nine inches and fouled the second straight back. If he sees a third, he is close."

## PHY-25: Speed kept: the pitch that does not slow down

- **Idea:** Pitches lose 8 to 10% of their speed in flight, but not all equally. Measure each pitcher's speed kept at the plate against what his release speed and pitch type predict.
- **Why it might be true:** Drag depends on how the seams meet the air. A low-drag fastball arrives faster than its radar reading suggests, and the radar reading is what the hitter has been told to expect.
- **Compute:** `$PITCH`: plate speed from the rebuilt path, divided by `release_speed`; remove game air (PHY-01) and the pitch-type mean. Per pitcher and pitch type: mean and reliability.
- **Beats what:** `release_speed` and `effective_speed` (which adjusts for stride only `[memory]`).
- **Test:** Speed kept is a pitcher trait (split-half at least 0.6 after removing air). It adds to whiff per swing on fastballs at equal release speed, movement and location, on 2025. Pass: interval clear of zero, same sign in 2023, 2024 and 2025.
- **Kill if:** The trait is reliable but hitters do not care: no outcome link.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Both fastballs left the hand at 95. His reached the plate a mile an hour faster."

## PHY-26: Meta: the conservation chain

- **Idea:** Build a chain of plain physical forecasts, each stage predicting the next: release to plate crossing, swing to collision, collision to launch, launch to landing, landing to out or hit. Every season, the machine lists the players whose results at each joint depart from physics in a repeatable way. Each repeatable departure is a new measure waiting for a name.
- **Why it might be true:** Physics gives a strong baseline with almost no fitted numbers, so what is left over is either measurement error (not repeatable) or skill that no column captures (repeatable). PHY-01, 05, 20 and 25 are all single joints of this chain found by hand; the machine should find the rest.
- **Compute:** `$PITCH`, five joints: (1) movement given spin and speed; (2) plate speed given release speed; (3) exit speed given bat speed, pitch speed and offset; (4) distance given exit speed, angle and spray; (5) out or hit given distance, hang time and spray. At each joint, per player and role (pitcher, hitter, catcher, fielder, park, umpire), compute the mean residual, split-half reliability and year-to-year correlation. Rank by reliability times spread. Use `lib/harness.py` for the multiple-comparison correction.
- **Beats what:** The first pass's metric tournament (420 generated season stats, nothing new) and proposal P12's residual atlas, which uses an outcome baseline. This uses conservation laws, so residuals mean something physical.
- **Test:** Machine-level, not measure-level. Plant known effects first (shift a pitcher's exit speeds by 1 mph in a copy) and confirm the chain finds them. Pass: recovers 9 of 10 planted effects, and yields at least 3 real residual traits with year-to-year 0.4 or better that are not within 0.8 correlation of any Savant leaderboard column in `$WARDATA/savant`.
- **Kill if:** Every reliable residual is a known stat or a park.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** No. It feeds callouts.

## PHY-27: Meta: a generator that knows its units

- **Idea:** The first tournament generated stats by combining columns blindly, and found nothing. Give the generator the units of every column and let it build only quantities that make physical sense: ratios with no units, times, angles between two directions, energies.
- **Why it might be true:** Physics has a rule (dimensional analysis) that the behaviour of a system depends only on unit-free combinations of its variables. The useful baseball numbers people found by hand are of this kind: spin over speed, swing time over flight time, bat speed over pitch speed, stride over release height.
- **Compute:** Tag each `$PITCH` column with units (length, time, angle, speed, spin). Enumerate products of powers that cancel to no units, up to four columns, plus differences of angles and of times. Evaluate at pitch level and matchup level (not season level, which the first pass showed is crowded). Score each against whiff, called strike and xwOBA on contact, holding the raw columns it was built from. Count every candidate for the correction.
- **Beats what:** The first pass's generator (P03).
- **Test:** Develop on 2023 and 2024. Pass: the survivors after correction on 2025 number more than chance by a clear margin (the first run had 9 where chance gives 8), and at least one survivor is not a known stat. Also compare hit rates: unit-aware candidates should survive at a higher rate than the same number of blind ones.
- **Kill if:** Unit-aware candidates survive no more often than blind ones.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. A day to tag columns and write the enumerator.
- **Callout?:** No.

---

## My top 5

1. **PHY-15, the catcher's legs.** It is cheap, uses a column that is in the tidy 2026 file, nobody publishes it, and either answer makes a true callout.
2. **PHY-10, the zone as a box.** Pure geometry from data we hold, with a fresh, pre-registrable 2026 question about which pitch shapes the challenge system punishes.
3. **PHY-23, what the lineup learns.** It takes one of the two facts the first pass proved real and opens it up; even whiff miss distance alone can separate learning from fatigue.
4. **PHY-06, signed miss.** The riskiest build and the biggest prize: a continuous measure of every swing that PHY-20, PHY-23 and PHY-24 all lean on.
5. **PHY-26, the conservation chain.** It turns this whole list into a standing process, and its planted-effect check tells us quickly whether the machine can see anything.
