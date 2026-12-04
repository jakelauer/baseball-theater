# Ideation: the deliberately weird lens (WRD)

Thirty-three ideas. Each is strange on purpose, and each still has a mechanism and a test that can kill it.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

Shorthand used below:

- `$PITCH` is the Statcast pitch file (119 columns, 2023 to 2025).
- `$LAB` is the tidy pitch file and the plate-appearance residual file.
- `$RETRO` is `$WARDATA/retrosheet/<year>plays.zip`, and `$GAMEINFO` is `$WARDATA/retrosheet/gameinfo.zip`.
- "Residual" means the result of a plate appearance minus what the shared baseline (`poc/analytics/lib/pa_baseline.py`) expected from who was batting, who was pitching and their hands.
- wOBA is the usual all-in-one batting value per plate appearance. "Points" are thousandths of it.
- Every test develops on 2025 and earlier. 2026 is the judge and stays closed until the test is written down.

What I checked in the data before writing (2025 and earlier only): foul balls carry bat tracking 98% of the time; swinging strikes carry `miss_distance` 99% of the time; takes carry no bat tracking at all; the Retrosheet `pitches` string carries pickoff throws (`1`, `2`, `3`), runner going (`>`), blocked pitches (`*`), automatic balls (`V`) and automatic strikes (`A`); `$GAMEINFO` has `starttime`, `timeofgame`, `attendance`, `temp`, `precip`, `sky`, `windspeed`, `number` (doubleheader game number), `oscorer` (official scorer) and the umpires. The Statcast `umpire` column is empty, so umpires come from `$GAMEINFO` joined on date and home team.

Ideas marked "fan lore" are truth tests of something broadcasters say. A clean null on those is a usable result, as the first pass showed.

---

## WRD-01: Ball of the day
- **Idea:** Measure how much air resistance tonight's baseballs have from the first few innings of pitches alone, then say how far fly balls will carry for the rest of the game. No batted ball is needed to make the call.
- **Why it might be true:** Every pitch slows down between the hand and the plate. How much it slows depends on the air and on the ball's seams and surface. Balls vary by batch and by storage, and air varies by night. The same drag acts on a fly ball for much longer than on a pitch.
- **Compute:** `$PITCH` `vx0, vy0, vz0, ax, ay, az, release_spin_rate, pitch_type, game_pk, inning`. For each pitch, drag deceleration is the part of the acceleration vector (gravity removed from `az`) that points against the velocity vector, divided by speed squared. Take the game median over four-seam fastballs in innings 1 to 3, both teams, minus each pitcher's own season median so it is not a pitcher effect. That is the game's drag number. Then for fly balls in innings 4 and later, model `hit_distance_sc` from `launch_speed`, `launch_angle`, spray (`hc_x, hc_y`) and park, and ask whether the drag number explains what is left.
- **Beats what:** Temperature, park and wind from `$GAMEINFO` (`temp`, `winddir`, `windspeed`, `sky`), which is what public "carry" tools such as Savant's weather-applied park view rest on [memory].
- **Test:** On 2023 and 2024, fit distance residual on drag number. Pass if, on 2025 and then on 2026, adding the drag number lowers the error of fly-ball distance in innings 4 and later by a bootstrap-clear margin (interval over games excludes zero) beyond temperature, park and wind. Second mark: home runs per fly ball differ between top and bottom fifth of games by drag.
- **Kill if:** The drag number from innings 1 to 3 does not correlate with the drag number from innings 4 to 9 of the same game above 0.3, or it adds nothing once temperature is in.
- **Novelty (1–5):** 4. Season and month drag studies exist (Alan Nathan, Rob Arthur) [memory]. A per-game, mid-game forecast from pitches only is not published that I know of [memory].
- **Feasibility (1–5):** 4. Plain arithmetic on three seasons of pitches. The risk is that tracking calibration by park looks like drag; differencing each pitcher against himself at the same park helps.
- **Callout?:** Yes. "The ball is carrying tonight. Judging by how the pitches are holding their speed, a fly ball is going about six feet farther than usual here."

## WRD-02: Someone else's hole
- **Idea:** A reliever lands his front foot in a hole dug by the pitchers before him. If his stride is very different from theirs, he should lose command for his first few batters.
- **Why it might be true:** Pitchers complain about landing holes [memory]. A stride that ends on the lip of another man's hole changes the front-leg block, and so the release. The hole belongs to both teams, because they share one mound.
- **Compute:** `$PITCH` `release_extension, release_pos_x, p_throws, pitcher, game_pk, inning, at_bat_number, pitch_number, plate_x, plate_z, sz_top, sz_bot, description`. For each pitcher entering a game, compute the pitch-weighted mean extension of all earlier pitchers of the same throwing hand in that game (both teams). Mismatch is the absolute gap between that and the newcomer's own season extension. Outcome: ball rate and distance from his own usual target area on his first 15 pitches, against his own norm for first-15 pitches.
- **Beats what:** Nothing public measures this. The fair comparison is the reliever's own first-batter numbers plus the known "first batter of an appearance" effect [memory].
- **Test:** Develop on 2023 and 2024. Pass if on 2025 and on 2026 the top fifth of mismatch shows a higher first-15-pitch ball rate than the bottom fifth, within pitcher, with a game-bootstrap interval that excludes zero, and if the gap fades after pitch 15 (he has dug his own hole by then). Placebo: mismatch against earlier pitchers of the opposite hand, who land on the other side, should show less.
- **Kill if:** No gradient, or the placebo is as large as the real thing.
- **Novelty (1–5):** 5. I know of no public study [memory].
- **Feasibility (1–5):** 4. Extension is present on 99.6% of pitches. Effect is likely small.
- **Callout?:** Yes, if it holds. "He strides almost a foot shorter than the starter did. Pitchers stepping into a hole that different have thrown more balls to their first three hitters."

## WRD-03: The twilight strikeout map
- **Idea:** Build a map, for each park, of the clock times in each month when hitters strike out more than they should. Then call it live.
- **Why it might be true:** Late-afternoon shadows put the mound in sun and the plate in shade, or the reverse. Players say the ball is hard to pick up then [memory]. The shadow depends on the park's direction, the date and the clock, so it should repeat year after year at the same park and time.
- **Compute:** `$GAMEINFO` `starttime, timeofgame, daynight, sky, site, date`; `$RETRO` `nump, k, pa, gid, inning`. Estimate the clock time of each plate appearance by spreading the game's length over its running pitch count. Bin by park, half-month and 20-minute clock window. In each bin, take the mean strikeout residual from `$LAB` `retro_pa_residuals.parquet` (`k` against expected). Shrink each bin toward zero by its sample. Domes and `sky` = overcast are the placebo.
- **Beats what:** The day or night split, which is the only public number in this area.
- **Test:** Build the map on 1998 to 2023. Pass if map values predict strikeout residuals in the same bins on 2024 and 2025, and then 2026, with a slope above 0.3 and an interval over games that excludes zero. Overcast and dome games in the same bins must show a slope near zero.
- **Kill if:** The map does not carry to later seasons, or overcast games show the same bump (then it is not light).
- **Novelty (1–5):** 4. Shadows are discussed anecdotally and start-time splits exist [memory]. A park by date by clock map validated on a held-out season is not public that I know of.
- **Feasibility (1–5):** 4. Clock time is estimated, not measured, so the windows are blurry. Parks that were rebuilt or re-roofed need care.
- **Callout?:** Yes. "For the next half hour at this park in early September, hitters have struck out about eight percent more than normal. The shadow is between the mound and the plate."

## WRD-04: The flinch file
- **Idea:** Public bat-speed averages drop each hitter's slowest swings. Keep only those. A pitcher's rate of forcing slow, aborted swings is his "flinch rate".
- **Why it might be true:** A very slow swing is a hitter who decided late or tried to stop. That is deception in its purest visible form. It happens before the result, so it is less noisy than a whiff.
- **Compute:** `$PITCH` `bat_speed, batter, pitcher, pitch_type, description, balls, strikes` (bunts removed via `description`). A flinch is a swing with `bat_speed` below 75% of that batter's median competitive swing. Pitcher flinch rate is flinches per swing, adjusted for the batters he faced. Hitter flinch rate is the mirror.
- **Beats what:** Whiff rate and chase rate for pitchers. Savant's average bat speed, which discards the bottom tenth of swings [memory], for hitters.
- **Test:** Split-half reliability first (odd and even games, 2024). Then: does a pitcher's 2024 flinch rate add to predicting his 2025 strikeout rate and contact quality allowed, beyond 2024 whiff rate, chase rate and fastball speed? Pass at a partial correlation of 0.10 or more with the sign held in both season pairs (2023 to 2024, 2024 to 2025), then judge on 2025 to 2026.
- **Kill if:** Reliability under 0.3, or nothing left after whiff rate.
- **Novelty (1–5):** 4. The tournament tried 210 pitcher measures; none was built from discarded swings.
- **Feasibility (1–5):** 5. About 3.6% of swings are under 50 mph, so samples are fair for starters and thin for relievers.
- **Callout?:** Yes. "That's the ninth time tonight a hitter has tried to stop his swing. His usual is three."

## WRD-05: Fooled or just late: whiff quality
- **Idea:** Not all swinging strikes are equal. A miss by half an inch is nearly a foul. A miss by eight inches means the hitter was fooled. Grade whiffs by how far the bat missed.
- **Why it might be true:** Near misses should turn into contact with a little luck. Big misses reflect a pitch the hitter never read. Counting them the same throws information away.
- **Compute:** `$PITCH` `miss_distance` (present on 99% of swinging strikes), `pitcher, batter, pitch_type, game_date`. For each pitcher, the share of whiffs with a miss over 4 inches, and the mean miss, by pitch type. In game: today's mean miss against his own norm.
- **Beats what:** Whiff rate and swinging-strike rate. In game, the first pass's whiff-rate-today signal (ledger T10b).
- **Test:** Season: does mean miss distance add to next-season whiff rate beyond this season's whiff rate (two season pairs, then 2025 to 2026)? In game: among pitchers with the same number of whiffs through 12 batters, does bigger miss distance predict lower wOBA for the rest of the outing? Pass at 8 points between top and bottom third with an interval over games that excludes zero.
- **Kill if:** Miss distance is pure noise around whiff rate (reliability under 0.3) or adds nothing.
- **Novelty (1–5):** 4. The column is new in public data and I know of no validated use [memory]. The in-game half sits close to T10b, which was already judged on 2026, so only the "beyond whiff count" part is fresh.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has six swings and misses, but hitters are missing by under an inch. That usually turns into contact."

## WRD-06: The foul tells
- **Idea:** A foul ball shows whether the hitter was early or late. Measure whether pitchers act on that, and what it is worth.
- **Why it might be true:** A hitter late on a fastball is beaten by speed. Throwing a slower pitch next does him a favour. The foul is free scouting, and everyone discards fouls.
- **Compute:** `$PITCH` rows with `description` = foul: `intercept_ball_minus_batter_pos_y_inches` (how deep the contact point was), `attack_direction`, `bat_speed`, `pitch_type`, `release_speed`, plus the next pitch in the same `at_bat_number`. Lateness is contact depth against that batter's own norm for that pitch group. Label the next pitch "follows the tell" (hard again after a late foul, soft after an early one) or not. Outcome is `delta_run_exp` on the next pitch and the rest of the plate appearance.
- **Beats what:** The plain "repeat or change speed after a foul" split (ledger B3), which ignores the timing.
- **Test:** Develop on 2023 and 2024. Pass if on 2025, then 2026, pitches that follow the tell beat pitches that ignore it by a run-value margin with an interval over games that excludes zero, with count, pitch type and location quality held fixed. Then a pitcher trait: the share of times he follows the tell, split-half above 0.4.
- **Kill if:** No difference, or the difference is entirely the count.
- **Novelty (1–5):** 4. Bat-tracking timing on fouls is not used in any public number I know [memory].
- **Feasibility (1–5):** 4. 127,000 fouls a season. Bat tracking starts mid-2023.
- **Callout?:** Yes. "He was late on that 97. Throw it again."

## WRD-07: The league's fear index
- **Idea:** Treat pitchers as a betting market. How carefully the league pitches to a hitter is the market's price on him. See whether the price moves before the stats do.
- **Why it might be true:** Thirty clubs have private models and scouts. Their belief shows up in what they throw: fewer strikes, fewer fastballs when behind, more pitches off the plate. That belief may update faster than a public batting line.
- **Compute:** `$PITCH` `plate_x, plate_z, sz_top, sz_bot, pitch_type, balls, strikes, batter, game_date`. Fear index is the hitter's rolling zone rate and fastball rate in hitter's counts, minus what the same pitchers do to an average hitter in the same count and bases. Use `harness.py` earlier-days-only features.
- **Beats what:** xwOBA to date, the strongest public within-season predictor of a hitter's rest of season.
- **Test:** Through 31 May each season, does the change in fear index since April predict June-onward wOBA beyond wOBA and xwOBA to date? Develop on 2023 and 2024, check 2025, judge 2026. Pass at a partial correlation of 0.10 or more with the same sign each year. Mirror test: do pitchers the league stops swinging against decline?
- **Kill if:** The fear index only follows results and never leads.
- **Novelty (1–5):** 4. Zone rate as "respect" is common talk [memory]. Testing it as a leading price is not published that I know.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Pitchers have quietly stopped challenging him. He is seeing the fewest strikes of his career over the last three weeks."

## WRD-08: The zip score
- **Idea:** Write a pitcher's season as a string of symbols (pitch type and zone). Compress it with an ordinary file compressor. How well it compresses is how patterned he is.
- **Why it might be true:** Simple unpredictability (how even his pitch mix is) was tested before and did not pay. But habits live in sequences: "slider always follows a fastball away". A compressor finds those and a mix table cannot.
- **Compute:** `$LAB` `unified_<year>` `pitcher, game_pk, at_bat, pitch_n, grp, px, pz, balls, strikes`. Encode each pitch as pitch group plus one of five zones. Zip score is the compressed size with `zlib` divided by the size expected from his symbol frequencies alone (shuffle his string 50 times, seeded, and compress those). A score under 1 means sequence habits.
- **Beats what:** Pitch-mix entropy, the measure the earlier study and ledger B4 used.
- **Test:** Does the 2024 zip score predict 2025 results the second and third time a batter sees him in a game, beyond his first-time results? Pass if pitchers in the most-patterned third lose at least 6 more points on later looks than the least-patterned third, interval over pitchers excluding zero; then 2026.
- **Kill if:** The zip score is unreliable split-half, or patterned pitchers do no worse on later looks.
- **Novelty (1–5):** 4. Entropy has been done many times [memory]. Compression against a shuffled self is not something I have seen.
- **Feasibility (1–5):** 5. Seconds of compute.
- **Callout?:** No. Better as a player-page line: "One of the five most patterned starters in the league."

## WRD-09: The tipping alarm
- **Idea:** If a whole lineup suddenly stops chasing one pitcher's breaking balls and stops taking his fastballs, they may know what is coming. Raise an alarm in the game.
- **Why it might be true:** Pitch tipping is real and teams hunt for it [memory]. Its fingerprint is not hard contact. It is decisions that are too good, across many hitters at once, on one pitch type.
- **Compute:** `$PITCH` `description, pitch_type, plate_x, plate_z, sz_top, sz_bot, batter, pitcher, game_pk, inning`. For each pitch, a simple expected swing chance from location, count and pitch group (logistic fit written by hand). Alarm score through three innings is the sum, across hitters, of swings-not-taken at balls out of the zone plus swings taken at strikes, against expectation, split by pitch group. Flag the top 2% of pitcher-games.
- **Beats what:** The first pass's "short of his usual strikeouts through 12 batters" signal (T12), which is the best current in-game sign.
- **Test:** Flag on innings 1 to 3. Outcome is wOBA in innings 4 and later of the same outing. Pass if flagged outings give up at least 25 points more than unflagged, after T12's strikeout signal and velocity are controlled, on 2025 and then 2026. Extra check: flagged pitchers should recover next start more than T12-flagged ones do, since tipping can be fixed.
- **Kill if:** The alarm is the strikeout signal under another name (nothing left after T12).
- **Novelty (1–5):** 4. Clubs do this privately [memory]. No public live measure exists that I know.
- **Feasibility (1–5):** 3. Rare events, so the test has modest power.
- **Callout?:** Yes, worded with care. "Hitters have laid off eleven of his twelve sliders out of the zone. That is rare, and it has gone badly for pitchers before."

## WRD-10: The second-base spy
- **Idea:** Before 2022 a runner on second could read the catcher's signs. Electronic pitch calling ended that. Use the change to measure how much sign reading was worth, and which runners were good at it.
- **Why it might be true:** The runner on second is the only offensive player who faced the catcher. If relaying worked, hitters with a man on second (and nobody blocking the view) should have struck out less before 2022, and that edge should vanish after.
- **Compute:** `$RETRO` 1998 to 2025: `br1_pre, br2_pre, br3_pre, k, walk, hr, batter, pitcher`. Compare strikeout and wOBA residuals with a runner on second only against a runner on first only or third only, by season. Difference before and after 2022. Runner trait: the mean residual of batters while that runner stood on second, 1998 to 2021, split-half.
- **Beats what:** The plain "runner on second" split, and the earlier study's "runner as magnet" (batters strike out less behind a threat to steal), which this must be separated from by using slow runners.
- **Test:** Pre-registered difference in differences. Pass if the second-base edge in strikeouts shrinks after 2022 with an interval over seasons that excludes zero. The 2026 prediction is a null: no edge. Trait pass: runner split-half above 0.15.
- **Kill if:** No edge before 2022 either, or no change after.
- **Novelty (1–5):** 4. Sign stealing was studied for one club [memory]. A league-wide natural experiment on legal sign reading is new to me.
- **Feasibility (1–5):** 4. The 2022 change coincides with other changes, so the comparison group (runner on third only) carries the weight.
- **Callout?:** No. It is a history piece.

## WRD-11: Has he shown it yet?
- **Idea:** The third-time-through penalty counts plate appearances. Count instead which of the pitcher's pitch types this hitter has actually seen today. A pitch the hitter has not seen tonight should play better.
- **Why it might be true:** Familiarity is with a pitch, not with a pitcher. A starter who has thrown this hitter only fastballs and sliders still has a fresh changeup, even the third time around.
- **Compute:** `$LAB` `unified_<year>` `game_pk, batter, pitcher, at_bat, pitch_n, grp, dre`. For every pitch, count how many of that pitch group this batter has seen from this pitcher today. Compare run value on "first sight today" pitches with later sights, within pitcher, pitch type and count.
- **Beats what:** Times through the order (ledger T7), the one context fact that survived.
- **Test:** Does replacing "time through" with "pitches of this type seen" lower error for rest-of-game pitch run value? Pass if the first-sight premium is at least 0.3 runs per 100 pitches on 2025 held out and again on 2026, and if it explains at least a third of the third-time penalty.
- **Kill if:** First-sight pitches do no better once count and pitch quality are held fixed.
- **Novelty (1–5):** 3. Holding a pitch back is old pitching wisdom and there is some public work on pitch mix by time through [memory]. A per-hitter "seen tonight" ledger used live is not public that I know. Ledger H4 asks a cousin question at the pitcher level.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has not shown him the splitter tonight. Third time up, that pitch is still new."

## WRD-12: Herd immunity
- **Idea:** A hitter's trouble with a pitch type depends on how many of that type he has seen in his life. Count exposures like vaccine doses and fit the curve.
- **Why it might be true:** New pitch shapes (the sweeper, the splinker) dominate, then fade as the league sees more of them [memory]. If that is exposure, it should show at the level of one hitter and his own count.
- **Compute:** `$PITCH` 2023 to 2025: `pitch_type, batter, description, game_date, pfx_x, pfx_z, release_speed`. For each batter and pitch type, the running count of pitches seen before today (earlier days only). Whiff per swing and run value against log exposure, within batter-season and with pitch shape held fixed.
- **Beats what:** The hitter's season whiff rate on that pitch type, the public number.
- **Test:** Fit the curve on 2023 and 2024. Pass if on 2025, then 2026, hitters in the lowest fifth of exposure to a type whiff more than their overall whiff rate predicts, by a margin with a batter-bootstrap interval that excludes zero. League test: pitch types whose usage rose most should lose the most whiff, as the curve predicts.
- **Kill if:** Exposure adds nothing beyond the hitter's general whiff rate and age.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Only three seasons, so lifetime counts are cut off at 2023. Rookies debuting in 2023 or later give clean counts.
- **Callout?:** Yes. "He has seen 14 splitters in the majors. Hitters that new to the pitch miss it about a third more often."

## WRD-13: The unwritten-rules audit
- **Idea:** Baseball has habits nobody writes down. Measure how often each is obeyed and what it costs. Start with the courtesy take: the hitter who takes the first pitch because the man before him made a one-pitch out.
- **Why it might be true:** If hitters take by rule, pitchers get a free strike, and the smart ones should throw one down the middle. Other habits: taking after a four-pitch walk, the wasted pitch at no balls and two strikes, taking at three balls and no strikes with a big lead.
- **Compute:** `$RETRO` `pitches` (first character after the leading tokens gives the first-pitch result), `nump`, previous event in the half-inning; `$PITCH` `plate_x, plate_z, description, balls, strikes, bat_score_diff` for whether pitchers groove it. For each habit: the obey rate against a matched baseline, and the run value of obeying against breaking it.
- **Beats what:** League first-pitch swing rate and count run values, which treat all first pitches alike.
- **Test:** For each of four named habits, pre-register one comparison. Pass a habit if the obey rate differs from baseline and the run cost has an interval over games that excludes zero on 2025 and then 2026. Correct for four comparisons. Then a trait: hitters who break the rule (ambush after a one-pitch out), split-half.
- **Kill if:** Hitters do not actually take more in those spots, or it costs nothing.
- **Novelty (1–5):** 3. Each habit has been written about singly [memory]. A standing audit with costs is new.
- **Feasibility (1–5):** 5. Retrosheet gives 28 seasons.
- **Callout?:** Yes. "One-pitch out. The next hitter takes the first pitch 80 percent of the time here, and this pitcher knows it."

## WRD-14: The plunk hangover
- **Idea:** After a pitcher hits a batter, measure how long he stays away from the inside part of the plate, and what hitters do with that.
- **Why it might be true:** Hitting a man is frightening and can bring a warning from the umpire. A pitcher who gives up the inside edge gives hitters half a plate.
- **Compute:** `$PITCH` `description` = hit_by_pitch, then the pitcher's next 30 pitches: `plate_x` signed by `stand` (inside is toward the hitter), `delta_run_exp`. Compare the inside rate with his own rate in the same counts before the plunk.
- **Beats what:** Nothing public tracks this. The comparison is his own pre-plunk self in the same game.
- **Test:** Develop on 2023 and 2024. Pass if the inside rate drops for at least 10 pitches and hitters gain run value over that stretch, intervals over games excluding zero, on 2025 and then 2026. Placebo: the 30 pitches after a non-plunk ball that was equally far inside.
- **Kill if:** The inside rate does not move, or the placebo moves as much.
- **Novelty (1–5):** 4. Retaliation has been studied [memory]. Avoidance by the pitcher who did the hitting has not, to my knowledge.
- **Feasibility (1–5):** 4. About 1,900 plunks a season.
- **Callout?:** Yes. "Since he hit Alvarez, two of his last twenty-five pitches have been inside."

## WRD-15: The angry fastball
- **Idea:** Look only at the first pitch after a home run. Some pitchers throw it harder, some throw it softer, some groove it. See whether that one pitch says anything about the rest of the night.
- **Why it might be true:** A home run is the cleanest emotional jolt in the game. A harder next pitch means there was more in the tank. A softer, careful one may mean he has lost trust in his fastball.
- **Compute:** `$PITCH` `events` = home_run, then the first pitch of the next `at_bat_number` by the same pitcher: `release_speed` against his game average to that point, `pitch_type`, zone or not. Outcome is wOBA for the rest of the outing.
- **Beats what:** His fastball speed today against his norm (ledger T10), the first pass's best velocity signal.
- **Test:** Among home runs allowed by starters, does the speed jump on the next fastball predict rest-of-outing wOBA beyond T10's signal up to that point? Pass at 15 points between top and bottom third, interval over games excluding zero, 2025 then 2026. Also a trait: is the post-homer jump a personal habit (split-half above 0.3)?
- **Kill if:** One pitch is too noisy to mean anything (no gap).
- **Novelty (1–5):** 4. Back-to-back home run lore is old [memory]. Using the next pitch's speed as a reserve gauge is new to me. It leans on T10, which was judged on 2026 already, so only the "beyond T10" part is fresh.
- **Feasibility (1–5):** 4. About 5,500 home runs a season, fewer off starters with a next batter.
- **Callout?:** Yes. "He answered that homer with 98, his hardest pitch tonight. There is more in the tank."

## WRD-16: Surprise in bits
- **Idea:** Score a pitcher's night by how surprising each result was, given the hitter. Walking the ninth hitter is a bigger warning than walking the cleanup man. Add up the surprise, in bits, as information theory does.
- **Why it might be true:** The first pass found that being short of strikeouts tells you more than hits allowed. Strikeouts and walks say more about the pitcher when the hitter made them unlikely.
- **Compute:** `$RETRO` or `$LAB` `retro_pa_residuals.parquet` (`batter, pitcher, k, woba, look`) plus the baseline's chance of a strikeout and of a walk for each matchup. For each plate appearance so far today, surprise is minus log base 2 of the chance of what happened, signed good or bad for the pitcher. Sum through 12 batters.
- **Beats what:** The first pass's strikeouts-against-usual count (T12), which is the standing champion.
- **Test:** Same design as T12: surprise through 12 batters predicting wOBA for the rest of the outing. Pass only if the surprise score beats the T12 count in a head-to-head on held-out 2025 (lower error, interval over games), then 2026. This is a near copy of T12, which has been judged on 2026, so 2026 is not a fresh judge for it. The 2027 season would be.
- **Kill if:** Weighting by the hitter adds nothing to the plain count.
- **Novelty (1–5):** 3. An upgrade to our own finding, in an odd unit.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He just walked a man who walks once a week. That is the most surprising thing he has done tonight."

## WRD-17: The winded battery
- **Idea:** A catcher who just ran from first to home has to squat again two minutes later. See whether he blocks and receives worse in the next half-inning. Do the same for pitchers who ran the bases, in the years they batted.
- **Why it might be true:** Broadcasters say a pitcher is winded after running the bases [memory]. Catching is leg work. Short, hard sprints followed at once by fine motor work is a real fatigue setup.
- **Compute:** `$RETRO` 1998 to 2025: `br1_pre..br3_post, run1..run3, batter, f2, pitcher, wp, pb, walk, k`. For each half-inning, whether the catcher (or pitcher) batted and how many bases he ran in the half before. Outcome: wild pitches plus passed balls per pitch with men on, and walk rate, in the next half-inning, against the same catcher's innings when he did not run. For 2023 to 2025 add `$PITCH` called-strike rate on edge pitches and `release_speed`.
- **Beats what:** Catcher blocking and framing season numbers, which assume he is the same every inning.
- **Test:** Pitcher version on 1998 to 2021 (large sample): walk rate in the inning after running two or more bases against the same pitcher after an out at the plate. Catcher version: pass if wild pitches plus passed balls rise after a long run, interval over games excluding zero, on 2025 and then 2026. The earlier study refuted "the long sit"; this is the opposite condition, exertion not rest.
- **Kill if:** No difference within the same player.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Pitchers no longer bat, so only the catcher half can be judged on 2026.
- **Callout?:** Yes. "He scored from first on that double. Catchers have let a few more balls get by in the half-inning right after a run like that."

## WRD-18: Wasted sprints
- **Idea:** With two outs and a full count, the runner takes off on every pitch. Each foul ball sends him back. Count those wasted sprints and see whether the runner slows down.
- **Why it might be true:** Four or five full-speed starts in two minutes is tiring. The runner still has to score from first on a double afterward.
- **Compute:** `$RETRO` `pitches`: count `>` tokens followed by `F` (runner going, ball fouled) per runner per plate appearance and per inning. Outcome: whether he takes the extra base on the next hit, from `br*_pre`, `br*_post` and the hit type, against his own rate with no wasted sprints. Add `$WARDATA/savant/sprint_<year>.csv` to control for speed.
- **Beats what:** The earlier study's extra-base measure with a fixed runner share, which treats the runner as equally fresh on every play.
- **Test:** Pass if the extra-base rate falls with each wasted sprint, within runner, slope interval over games excluding zero, 1998 to 2024 for development, 2025 held out, then 2026.
- **Kill if:** Flat. The likely result, and it would retire a nice-sounding line honestly.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4. The `>` token is present in recent seasons; check how far back it is coded reliably.
- **Callout?:** Yes. "That is his fourth ninety-foot sprint of this at-bat."

## WRD-19: Bat-speed stamina, from doubleheaders
- **Idea:** Doubleheaders and long extra-inning games are natural fatigue experiments. Measure how much each hitter's bat speed drops by his sixth, seventh or eighth trip of the day.
- **Why it might be true:** Bat speed is the one hitting number that is physical effort, measured directly. If it sags within a long day, the size of the sag is a stamina trait, and it may forecast late-season fade.
- **Compute:** `$GAMEINFO` `number, date` to find doubleheaders; `$PITCH` `bat_speed, batter, game_date, game_pk, at_bat_number, n_priorpa_thisgame_player_at_bat, batter_days_since_prev_game`. For each hitter, bat speed on competitive swings against the count of his plate appearances that day (across both games). Stamina is his slope.
- **Beats what:** Savant's season average bat speed, and the general age curve for forecasting decline.
- **Test:** League slope first: is there any drop by the sixth plate appearance of a day (interval over hitter-days)? Then the trait: split-half above 0.3. Then: does a steeper slope in the first half predict a bigger drop in September bat speed and wOBA, beyond age? Develop on 2024, check 2025, judge 2026.
- **Kill if:** No league slope at all, or the slope is not personal.
- **Novelty (1–5):** 4. Ledger F2 covers ageing of components; nothing uses within-day fatigue.
- **Feasibility (1–5):** 3. Doubleheaders are few (roughly 30 to 50 a season), so the personal trait needs all long days, not only doubleheaders.
- **Callout?:** Yes. "Sixth trip to the plate today. His swing has lost about a mile and a half an hour since this afternoon."

## WRD-20: The wet-ball index
- **Idea:** Some pitchers lose their spin when the ball is damp or cold. Give each pitcher a number for how much his spin and command depend on a dry ball.
- **Why it might be true:** Grip makes spin. Since the 2021 crackdown on sticky substances [memory], pitchers have less help in bad conditions. Pitch types that need fingertip pressure should suffer most.
- **Compute:** `$GAMEINFO` `precip, sky, temp, fieldcond` joined to `$PITCH` `release_spin_rate, release_speed, pitch_type, pitcher, plate_x, plate_z` by date and home team. For each pitcher and pitch type, spin per mile an hour in wet or cold (under 50 degrees) games minus his dry-game norm. Then ball rate in those games.
- **Beats what:** Nothing public at player level. The earlier study found weather immaterial for hitters; this is about the pitcher's grip, which that test did not reach.
- **Test:** League effect on 2023 and 2024. Trait: does a pitcher's 2023 to 2024 wet-game spin loss predict his 2025 wet-game spin loss and walk rise (correlation above 0.2)? Then 2026.
- **Kill if:** No league spin drop in wet games, or it is not personal.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Few wet games per pitcher, and `precip` is the scorer's note at first pitch, not a rain gauge.
- **Callout?:** Yes. "It is drizzling, and his curveball has lost 150 revolutions a minute. It has done that before in the rain."

## WRD-21: The official scorer's fingerprint
- **Idea:** One person in the press box decides hit or error. Measure each scorer's leanings, and how much they move batting averages and earned-run averages.
- **Why it might be true:** Scorers work for the league but live in the home city. Hit or error is a judgement call. A generous scorer inflates home hitters' averages and pitchers' earned runs at once.
- **Compute:** `$GAMEINFO` `oscorer, hometeam`; `$RETRO` `roe, e1..e9, single, bip, hittype, loc, batteam`; for 2023 to 2025 add `$PITCH` `estimated_ba_using_speedangle, launch_speed, hc_x, hc_y`. For each scorer, the error-call rate on balls in play given hit chance, split by home and visiting batter and by whether a no-hitter was alive.
- **Beats what:** Earned-run average against runs allowed per nine, and park factors, which silently absorb the scorer.
- **Test:** Split-half reliability of scorer error rate (odd and even games) above 0.4. Home-lean: do scorers call more hits for home batters on the same kind of ball, interval over games? Then predict on 2026: a scorer's 2024 to 2025 rate predicts his 2026 rate.
- **Kill if:** Scorers are interchangeable once park and fielders are held fixed.
- **Novelty (1–5):** 4. Academic work on scorer bias exists [memory]. No fan site carries a per-scorer number that I know.
- **Feasibility (1–5):** 4. Scorer and park are tangled, since scorers mostly work one park. Scorers who cover two parks, and parks with several scorers, untangle it.
- **Callout?:** Yes. "Tonight's scorer calls an error on that kind of play about one time in three. Most call it half the time."

## WRD-22: The getaway-day zone
- **Idea:** Test whether the strike zone grows when everyone wants to leave: blowouts, the last game of a series, extra innings, extreme heat, a game running long.
- **Why it might be true:** A bigger zone ends games faster. Umpires are people standing in the heat for three hours with a flight to catch.
- **Compute:** `$PITCH` `description` (called_strike, ball), `plate_x, plate_z, sz_top, sz_bot, stand, balls, strikes, inning, bat_score_diff, game_pk`; `$GAMEINFO` `temp, daynight, starttime`, the plate umpire, and series position from the schedule. Fit one called-strike chance by location, count and hand. Take the residual on borderline pitches by "wants to go home" conditions.
- **Beats what:** Umpire season zone size, the public number, which is fixed across the game.
- **Test:** Four pre-registered conditions (margin of 6 or more after the sixth, last game of series before travel, extra innings, 90 degrees or more). Pass each if the zone grows by half a percentage point of called strikes on borderline pitches, interval over games excluding zero, 2025 held out, with correction for four. On 2026 the challenge system changes behaviour, so say so and treat 2026 as a separate question.
- **Kill if:** The zone is flat across all four.
- **Novelty (1–5):** 3. Count and blowout effects on the zone are known [memory]. Getaway day and heat are folk claims.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Ten to two in the eighth. In games like this the zone has run about an inch wider."

## WRD-23: The umpire's opening bid
- **Idea:** Learn tonight's zone from the umpire's first twenty borderline calls, and forecast his calls for the rest of the game. An umpire has a zone of the day, not only a zone of the year.
- **Why it might be true:** Where he sets up behind tonight's catchers, the light, and his own day all move the zone a little. Catchers and pitchers say they "find the zone early" [memory].
- **Compute:** `$PITCH` as in WRD-22. For each game, the umpire's residual on calls in innings 1 to 3 in four edge regions (up, down, inside, outside by batter hand), shrunk by count. Use it to predict called-strike chance in innings 4 and later.
- **Beats what:** The umpire's season zone (the basis of public umpire scorecards [memory]).
- **Test:** Pass if adding the early-game residual lowers log loss on called pitches in innings 4 and later against the season-zone model, interval over games excluding zero, on 2025 and then 2026 (human-called pitches only).
- **Kill if:** Early calls carry no more than the season zone already says.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Tonight's zone is running two inches off the outside edge to left-handers. Wider than his usual."

## WRD-24: The makeup call, by umpire
- **Idea:** After an umpire misses a call badly, see whether the next close one goes the other way. Give each umpire a makeup number.
- **Why it might be true:** People dislike making the same close decision twice in a row, and they know when they missed one. Research has found umpires avoid repeating a call [memory: Chen, Moskowitz and Shue, 2016].
- **Compute:** `$PITCH` called pitches in order within `game_pk` and half-inning. A miss is a call with model chance under 15%. Then the next borderline call (chance 30 to 70%) for or against the team that was wronged. Per-umpire rate from `$GAMEINFO` `umphome`.
- **Beats what:** The umpire accuracy percentage on public scorecards, which treats each call as independent.
- **Test:** League effect: pass if the wronged team gets the next borderline call more than half the time by at least two points, interval over games. Trait: per-umpire split-half above 0.2. Then 2026, where a new version appears: does the zone shift after an overturned challenge?
- **Kill if:** Calls are independent of the previous miss.
- **Novelty (1–5):** 2 for the league effect, which is published. 4 for the per-umpire trait and the live use.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He missed that one off the plate. The next close pitch has gone the hitter's way 56 percent of the time."

## WRD-25: The win-rule tax
- **Idea:** A starter needs five innings to be credited with a win. Managers leave struggling starters in to get it. Measure what that scoring rule costs, and do the same for the round number of 100 pitches.
- **Why it might be true:** The rule is arbitrary, and players care about wins and contracts. If the hook is slower at four and two-thirds innings with a lead than in the same trouble without one, the gap is the rule at work.
- **Compute:** `$RETRO` `pitcher, inning, outs_pre, score_v, score_h, nump, runs` and pitcher changes (change in `pitcher` within a half-inning). Hook chance as a function of batters faced, results today (the T12 strikeout signal), score and inning. Compare starters with a lead and fewer than five innings against the same state tied or behind. Same design for pitch counts 97 to 103 from summed `nump`.
- **Beats what:** Ledger G2 asks whether hooks follow pitch count or today's signs. This asks whether two arbitrary numbers bend the hook, and prices it.
- **Test:** Pass if the hook chance shows a jump at five full innings with a lead (interval over games), and if runs allowed by the batters faced "for the win" exceed what a league-average reliever allows there. Per-manager trait across seasons. Develop to 2024, hold out 2025, then 2026.
- **Kill if:** No jump at five innings, or the starters left in do fine.
- **Novelty (1–5):** 3. Save-rule effects on closer use are well known [memory]. The win rule's cost per manager is not.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He is one out from qualifying for the win. Managers wait about a batter longer here than they otherwise would."

## WRD-26: Who leads off next inning
- **Idea:** The value of a plate appearance includes where the batting order stops. A two-out walk by the ninth hitter is worth more than its base, because it decides whether the best hitters bat now or lead off cold next inning.
- **Why it might be true:** Innings that start at the top of the order score more [memory]. Standard run values end at the third out and ignore what the inning hands to the next one.
- **Compute:** `$WARDATA/events/<year>.parquet` `gid, inning, top_bot, lp` (lineup position), `outs_pre, br1_pre..br3_pre, runs, re_pre`. Build run expectancy for the rest of the game keyed by base-out state plus the lineup position at bat (24 states times 9). Pointer value of a play is the change in that, minus the change in ordinary run expectancy.
- **Beats what:** RE24, the public run-expectancy measure, and the leverage-based values built on it.
- **Test:** Does the pointer-aware table predict runs in the following inning better than RE24 (error on held-out 2025, then 2026, interval over games)? Then per player: is seasonal pointer value more than half a run for anyone, and does it repeat?
- **Kill if:** The gain in fit is negligible, or player totals are all within a quarter of a run.
- **Novelty (1–5):** 4. Lineup simulations exist [memory]. Per-play credit for moving the lineup pointer is not published that I know.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "This at-bat matters twice. If he reaches, Judge hits this inning with a man on. If not, Judge leads off the next one with nobody on."

## WRD-27: The lob lab
- **Idea:** When a position player pitches, the ball comes in at 50 miles an hour and timing is trivial. Use those swings to see each hitter's full, unhurried swing, and how much bat speed he normally gives up to stay on time.
- **Why it might be true:** Against real pitching a hitter trades swing effort for timing. Against a lob there is nothing to trade. The gap between his lob swing and his normal swing is his "restraint".
- **Compute:** Find position players pitching from `$RETRO` (`pitcher` whose usual fielding position is not pitcher, via `allplayers.zip`) or `$PITCH` (`release_speed` under 75 with a pitcher who has many plate appearances as a batter). Then `bat_speed, swing_length, launch_speed` on those swings against the hitter's norm.
- **Beats what:** Savant's average and fast-swing bat speed, which mix effort and timing.
- **Test:** League level: is bat speed against lobs higher or lower than normal (interval over hitters)? Then: do hitters with a large restraint gap have lower strikeout rates than their bat speed alone predicts? Develop on 2023 to 2025; judge the league effect on 2026.
- **Kill if:** Hitters swing the same, or slower (they ease off in a blowout, which the earlier study's "coasting" result hints at).
- **Novelty (1–5):** 5. The earlier study priced these plate appearances as a context; nobody has used them as a laboratory.
- **Feasibility (1–5):** 2. Perhaps a thousand such plate appearances a season, a handful of swings per hitter. Only the league-level answer is realistic.
- **Callout?:** Yes. "With an infielder lobbing it in at 48, watch the swing. This is as hard as he can swing when timing is free."

## WRD-28: Spooked by the wild pitch
- **Idea:** After a ball gets past the catcher with a runner on third, see whether the pitcher stops throwing his breaking ball in the dirt, and what that costs him in strikeouts.
- **Why it might be true:** The best two-strike pitch is often a breaking ball below the zone. It needs trust in the catcher. One wild pitch can break that trust for the night.
- **Compute:** `$PITCH` `description` (blocked_ball, swinging_strike_blocked), `plate_z, sz_bot, pitch_type, strikes, on_3b, fielder_2, pitcher`; wild pitches and passed balls from `$RETRO` `wp, pb`. Rate of breaking balls below the zone with two strikes and a runner on third, before and after a wild pitch in the same game, within pitcher. Then by catcher: which catchers' pitchers keep burying it.
- **Beats what:** Catcher blocking numbers, which count balls stopped but not the pitches never thrown.
- **Test:** Pass if the buried-pitch rate drops after a wild pitch (interval over games) and two-strike strikeout rate falls with it, on 2025 held out, then 2026. Catcher trait: split-half above 0.3 on the "trust" rate.
- **Kill if:** Pitchers throw the same pitches after as before.
- **Novelty (1–5):** 4. The earlier study found a catcher's pull on fastball share with no effect on results; this isolates one situation with a clear mechanism.
- **Feasibility (1–5):** 3. Runner on third with two strikes after a wild pitch is a small cell.
- **Callout?:** Yes. "Since that one got away, he has not bounced a single slider with the runner on third."

## WRD-29: The stall tell
- **Idea:** Since 2023 a pitcher gets only two free step-offs or pickoff throws per batter. Each one now costs something. So a throw to first may say more about the pitcher than about the runner. See whether it predicts the pitch that follows. Add clock violations as the same kind of tell.
- **Why it might be true:** A pitcher who spends a scarce step-off is buying time: to breathe, to change the sign, to slow a bad inning. The earlier study found throw-overs do not deter runners. That makes it more likely they are about the pitcher.
- **Compute:** `$RETRO` `pitches` tokens `1`, `2`, `3` (throws) and `V`, `A` (automatic ball or strike), 2023 to 2025, with `br1_pre`, runner identity and the plate-appearance residual from `$LAB`. Compare plate appearances with a throw-over against matched ones (same pitcher, same runner speed band, same base state) without. Pre-2023 seasons are a placebo era, when throws were free.
- **Beats what:** The league's men-on penalty, and T12's strikeout signal as the standing in-game sign.
- **Test:** Pass if plate appearances that include a disengagement end worse for the pitcher by at least 10 points, within pitcher, after runner speed is controlled, interval over games excluding zero, on 2025 and then 2026, and if the pre-2023 placebo is smaller.
- **Kill if:** No gap, or the gap is the same before 2023 (then it is the runner, not the stall).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Throws are coded in the pitch string; step-offs without a throw are not, so only part of the behaviour is seen. Automatic balls are about 2,300 a season in `$PITCH`, which is thin.
- **Callout?:** Yes. "That is his second throw over. He has none left without risk, and pitchers who burn both tend to be in trouble."

## WRD-30: The cliché mill (meta)
- **Idea:** A standing machine that collects things broadcasters and fans say, turns each into one exact test, and runs them all every season with one honest correction for how many were tried.
- **Why it might be true:** The first pass's most useful result was a truth test of popular facts. Folk sayings are an endless, free supply of hypotheses with a built-in audience. Most will be false, and "false" is a publishable trust label.
- **Compute:** A list file of sayings, each with a recipe. A starter set, all computable now: the man who makes a great catch leads off the next inning and hits (`$PITCH` outs with `estimated_ba_using_speedangle` over 0.6, fielder from `$RETRO` `po*`, then his next plate appearance); the ball finds the new fielder (`$RETRO` first ball in play after a defensive change, `f2..f9`); the shutdown inning after your team scores; the leadoff walk always scores; revenge games against a former team (team history from `$RETRO`); birthday games and hometown games (`biodata.zip`); the fast-working pitcher keeps fielders sharp (tempo from `$GAMEINFO` `timeofgame` regressed on who pitched, 1998 to 2022, then errors and hits on balls in play behind him); the first game back in a player's old park. Each is scored as a carry rate, the way the first pass scored hot streaks.
- **Beats what:** The broadcaster's memory. For each saying, the shared baseline is the competitor.
- **Test:** Each saying is pre-registered as one comparison. Develop on seasons through 2025; judge on 2026 with false-discovery correction across the whole batch using `harness.py`. The machine passes if its false-alarm rate matches the stated rate on planted fake sayings (shuffled labels).
- **Kill if:** The correction lets through as many shuffled sayings as real ones.
- **Novelty (1–5):** 4. One-off myth tests are common [memory]. A standing, counted mill with trust labels is not.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Announcers say the man who makes the great catch always leads off the next inning. He does about one time in nine, like everyone else."

## WRD-31: The discard audit (meta)
- **Idea:** Each season, list every field and token in the data that no published number uses, and test each one against what the baseline could not explain. Let the leftovers generate the ideas.
- **Why it might be true:** Several ideas in this file came from fields that are normally dropped: the slowest swings, miss distance, the `>` token, the official scorer, release extension of the previous pitcher. Discards are where nobody has looked, by definition.
- **Compute:** Enumerate columns of `$PITCH` (119), `$RETRO` plays (about 170), `$GAMEINFO` (43) and every distinct character in `pitches`. Mark each as "used by a known public measure" or not (a hand-kept list). For each unused field, compute the mean plate-appearance or pitch residual by its values (deciles for numbers, levels for categories), with a split-half check and correction for the number of fields. Output the ten strongest as leads for a human or an agent to turn into a mechanism.
- **Beats what:** The first pass's metric tournament, which generated season statistics from fields already in use and found nothing.
- **Test:** Run on 2023 and 2024, confirm leads on 2025, judge on 2026. The audit passes if at least one lead it surfaces survives 2026 against a named competitor; and if, on shuffled data, it surfaces none.
- **Kill if:** Two yearly runs produce no surviving lead. Then the discards really are empty.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. The "used or not" list is judgement and must be written down.
- **Callout?:** No.

## WRD-32: The assumption inverter (meta)
- **Idea:** For each standard statistic, write down the assumptions hidden inside it, flip one at a time, and test the flipped version. Do this mechanically every year.
- **Why it might be true:** Every measure freezes a choice someone made decades ago. Examples: an inning ends at the third out (flipped: WRD-26). All swings count (flipped: WRD-04). A whiff is a whiff (flipped: WRD-05). The pitcher is the same man all game (flipped: the first pass's in-game findings). The unit is the plate appearance (flipped: WRD-11, which counts pitches of a type seen). A game's baseballs are all alike (flipped: WRD-01).
- **Compute:** A table with one row per public measure and one column per assumption: unit of counting, what is excluded, what is treated as equal, what is treated as constant, where the clock stops. An agent proposes the flipped measure for each cell with a recipe from `$PITCH`, `$LAB` or `$RETRO`; the harness runs reliability first, then added value against the unflipped original.
- **Beats what:** In every case, the original measure. That makes the competitor automatic and never a strawman.
- **Test:** The flipped measure must beat its parent on a held-out season by a pre-registered margin. The inverter itself passes if its hit rate over a season beats the generator in the first pass's tournament (which was zero new survivors from 420).
- **Kill if:** A full season of inversions yields no survivor on the next season.
- **Novelty (1–5):** 4 as a process.
- **Feasibility (1–5):** 4.
- **Callout?:** No.

## WRD-33: The natural-experiment almanac (meta)
- **Idea:** Keep a dated list of every rule change, equipment change and scheduling oddity, and let the machine run a before-and-after comparison on any measure against each one.
- **Why it might be true:** Baseball keeps running experiments on itself and nobody books them in one place. The pitch clock, the pickoff limit, bigger bases, the shift limit, electronic pitch calling, the automatic runner in extra innings, the universal designated hitter, the three-batter minimum, the balanced schedule, the challenge system, the season with no crowds, seven-inning doubleheaders. Each one switches a mechanism on or off, which is how WRD-10 and WRD-29 get their placebo eras.
- **Compute:** A small table: change, date, which plays it touches, and a comparison group it does not touch. For any measure built on `$RETRO` 1998 to 2025, the machine produces the difference in differences around each change, with intervals over seasons and games. A measure whose mechanism says it should move at a change, and does not, is flagged.
- **Beats what:** Single-era validation, which is what the first pass and most public work use.
- **Test:** Every claimed mechanism must name, in advance, one change that should switch it and one that should not. Pass if the measure moves at the first and not at the second. Each new season's rule changes become fresh, pre-registered tests.
- **Kill if:** Measures we already trust fail their own switch tests as often as chance, which would mean the method cannot tell.
- **Novelty (1–5):** 3. Each rule change has been studied alone [memory]. Using them as a standing truth serum for every new measure is the new part.
- **Feasibility (1–5):** 4.
- **Callout?:** No.

---

## Range check against the assignment

- "Huh, nobody does that" (at least 5): WRD-01, 02, 04, 08, 10, 17, 18, 21, 27.
- Live callouts (at least 3): WRD-01, 03, 05, 06, 09, 11, 14, 16, 23, 26 and others marked yes.
- Meta (at least 2): WRD-30, 31, 32, 33.
- Not fresh on 2026, and said so in place: WRD-05 (in-game half), WRD-15, WRD-16, because they sit on first-pass findings already judged there. WRD-22, 23 and 24 meet a changed game in 2026 because of the challenge system.

## My top 5

1. **WRD-01 Ball of the day.** It has a physical mechanism, needs nothing but pitches already in hand, and gives a live line no broadcast has.
2. **WRD-11 Has he shown it yet?** It could explain the one context fact that survived the first pass, and it is cheap, large-sample and an easy callout.
3. **WRD-04 and WRD-05 together, the flinch file and whiff quality.** Both use data everyone else discards or has not touched, both run in minutes, and both have a clear competitor in whiff rate.
4. **WRD-30 The cliché mill.** It turns the first pass's best result into a standing product, and every null it produces is still something fans want to hear.
5. **WRD-02 Someone else's hole.** It is the strangest idea here with a real mechanism, its placebo is built in, and a pass would be something truly nobody has.
