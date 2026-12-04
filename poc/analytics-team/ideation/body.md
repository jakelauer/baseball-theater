# Ideation: medicine, fatigue and the body (lens code BOD)

Thirty-three ideas (30 measures and 3 meta methods). All use public game data only. No medical records, no injury reports.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Ground rules for this lens

- **Names of files.** `$PITCH` is the Statcast pitch file (2023 to 2025). `$LAB` is the tidy pitch file and the plate-appearance residuals. `$WARDATA` is Retrosheet plays and events (1998 to 2025).
- **"Own norm"** always means the player's own average from earlier days only, built with `poc/analytics/lib/harness.py`, so nothing peeks at the future.
- **"Residual"** means the result of a plate appearance minus what the shared baseline expected (`r_tough` in `$LAB/retro_pa_residuals.parquet`), in points of wOBA. wOBA is a batting value on the on-base scale; 20 points is 0.020.
- **"Absence"** is a public stand-in for time missed: a pitcher whose next game is 15 or more days away, in mid-season (`pitcher_days_until_next_game` in `$PITCH`, or a gap in Retrosheet appearances). It mixes injuries with demotions and rest. It is used only in aggregate. Following the owner question on P07, nothing here should become an injury forecast about a named player. Every callout below describes what the body is doing today as fact.
- **What I checked in the data.** In `$PITCH` 2025: `arm_angle`, `release_extension`, `spin_axis` and `release_pos_y` are filled on over 99% of pitches. `pitcher_days_since_prev_game` is filled on 95%. `bat_speed` is filled on 46% (swings only). `sv_id`, the time stamps and `umpire` are empty. So there is no pitch clock or tempo data in 2023 to 2025, and no day or night flag. Ideas that need those are marked.
- **Freshness on 2026.** The first pass already judged "fastball speed today against his norm" (T10) and "strikeouts today" (T12) on 2026. Ideas that lean on those are marked as not fully fresh.

Tags in the idea names: **[huh]** means a sabermetrician would say nobody does that. **[live]** means it could be an in-game callout. **[meta]** means it is a way to keep inventing measures.

---

## BOD-01: High-effort pitches as the unit of workload [huh]
- **Idea:** Count a pitcher's load in high-effort pitches, not pitches. A high-effort pitch is one thrown at or above his own 90th-percentile speed for that pitch type. Two outings of 95 pitches can differ by 30 high-effort pitches.
- **Why it might be true:** Stress on the arm rises steeply near maximum effort `[memory]`. A pitcher cruising at 93 and one reaching back for 97 all night are doing different work that a pitch count treats as equal.
- **Compute:** `$PITCH` `release_speed`, `pitch_type`, `pitcher`, `game_pk`, `game_date`. For each pitcher and pitch type, the 90th percentile of speed from his earlier outings that season (at least 150 pitches of that type). Flag each pitch at or above it. Sum per outing, and per trailing 7, 15 and 30 days.
- **Beats what:** Pitch count and days of rest, the standard public workload numbers. Also Pitch Smart style count thresholds `[memory]`.
- **Test:** Next outing's fastball speed against own norm, and next outing's residual per batter. Fit 2023 and 2024, check 2025, judge 2026. Pass: high-effort count adds to pitch count plus rest, with a bootstrap interval over pitchers that excludes zero, and the added effect is at least 0.15 mph or 5 points of wOBA between top and bottom fifths.
- **Kill if:** Once pitch count is held fixed, high-effort count has no relation to the next outing in 2025.
- **Novelty (1–5):** 4. Teams count "high-stress" throws with wearable sensors `[memory]`; I know of no public site that counts them from Statcast speed against the pitcher's own ceiling.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That is his 31st pitch tonight at 97 or better. His usual for a whole start is 22."

## BOD-02: The stress inning, with a dose curve [live]
- **Idea:** A single inning of 28 or more pitches costs more than the same pitches spread across innings. Measure the cost in the next inning and in the next start, as a curve by pitches in the inning.
- **Why it might be true:** Long innings give no rest between efforts. Fatigue builds within an inning and recovers on the bench.
- **Compute:** `$WARDATA/retrosheet/<year>plays.zip` `nump`, `pitches`, `pitcher`, `inning`, `gid`: pitches per pitcher per half inning, 1998 to 2025. Outcome from `$LAB/retro_pa_residuals.parquet` `r_tough` for his next inning. Control for his total pitches so far, times through the order (`look`), and runs allowed in the long inning. For 2023 to 2025 add `$PITCH` `release_speed` and `release_extension` in the next inning.
- **Beats what:** Total pitch count so far, and times through the order.
- **Test:** Next-inning residual for innings of 28 or more pitches against matched innings (same total pitches so far, same look, same results so far). Develop 1998 to 2022, check 2023 to 2025, judge 2026. Pass: at least 8 points of wOBA, interval over games excluding zero.
- **Kill if:** The effect disappears once results in the long inning are controlled. That would mean it is "he is having a bad day", which T12 already covers.
- **Novelty (1–5):** 2. "Stress innings" are talked about `[memory]`. A dose curve on 28 seasons, cleaned of the bad-day effect, is not published as far as I know.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That was a 34-pitch inning. Since 1998, pitchers coming back out after one that long have given up about X points more than usual."

## BOD-03: The long sit [huh] [live]
- **Idea:** A pitcher cools down while his own team bats. The longer his team's half inning, the worse his first batters back. Measure the sit in pitches thrown to his teammates.
- **Why it might be true:** Muscles cool and stiffen over fifteen or twenty minutes on the bench. Broadcasters say it; nobody has sized it.
- **Compute:** Retrosheet plays: for each pitcher's inning, the sum of `nump` over the half inning his team just batted (same `gid`, previous half). Also runs scored and pitching changes in it (each change adds a real-time delay). Outcome: residual (`r_tough`) on his first two batters back, against his batters three onward that inning. For 2023 to 2025, his first three fastballs back from `$PITCH` `release_speed`, `release_extension`, and miss distance from the zone centre (`plate_x`, `plate_z`).
- **Beats what:** Nothing public measures it. The fair alternative is pitch count and times through the order.
- **Test:** Sits of 30 or more opponent pitches against sits of 12 or fewer, within pitcher. Develop to 2022, check 2023 to 2025, judge 2026. Pass: at least 6 points of wOBA on the first two batters, or 0.3 mph on the first three fastballs, interval excluding zero.
- **Kill if:** No difference, or the difference is the same for batters three onward (then it is not about cooling).
- **Novelty (1–5):** 4. Folk wisdom, not a published number that I know of `[memory]`.
- **Feasibility (1–5):** 5. One weakness: pitches are a stand-in for minutes. The Stats API feed has real time stamps for seasons we hold in that form.
- **Callout?:** Yes. "He has been sitting through a 38-pitch inning. Pitchers after a sit that long lose about X on their first fastballs back."

## BOD-04: Arm slot sag [live]
- **Idea:** A tiring pitcher's arm angle drops and his release point falls, before his speed does. Track arm angle today against his own norm, pitch by pitch.
- **Why it might be true:** The shoulder tires before the big muscles of the legs and trunk. A lower slot changes the movement of every pitch.
- **Compute:** `$PITCH` `arm_angle`, `release_pos_z`, `release_pos_x`, by `pitcher`, `pitch_type`, `game_pk`, with pitch order from `at_bat_number` and `pitch_number`. Deviation of a rolling 10-pitch mean from his first-20-pitches mean today, and from his season norm for that pitch type.
- **Beats what:** Speed today against his norm (T10), the best in-game sign the first pass found.
- **Test:** Rest-of-outing residual, with speed deviation, pitch count and strikeouts so far already in the model. Fit 2023 and 2024, check 2025, judge 2026. Pass: sag adds at least 6 points between top and bottom fifths, beyond speed.
- **Kill if:** It adds nothing once speed is known, or its split-half reliability within an outing is below 0.3 (too noisy to read).
- **Novelty (1–5):** 3. Savant publishes season arm angle. Drift within a game as a fatigue sign is discussed for individual pitchers, not published as a measure `[memory]`. The first pass listed release consistency against walks (A3); this is direction of drift, not scatter.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "His arm slot has dropped two degrees since the third inning."

## BOD-05: Every pitcher has his own tell [huh] [live]
- **Idea:** Pitchers do not all tire the same way. For each pitcher, find which sign moves first as his outings go on: speed, extension, arm angle, spin, or location height. That is his tell, and it should be the same next year.
- **Why it might be true:** Bodies and deliveries differ. A tall over-the-top pitcher may lose extension first. A slider pitcher may lose spin first.
- **Compute:** `$PITCH`, per pitcher-season with at least 12 starts. For each of five signs (`release_speed`, `release_extension`, `arm_angle`, `release_spin_rate` over `release_speed`, mean `plate_z` of fastballs), fit a within-outing slope per pitch, pooled over outings with outing fixed effects. Standardise each slope by the league spread. His tell is the sign with the largest standardised slope.
- **Beats what:** A single league-wide fatigue sign (speed loss), which is what every broadcast uses.
- **Test:** Two steps. First, does the tell repeat: correlation of each standardised slope between 2023, 2024 and 2025 for the same pitcher (pass: at least 0.4 for at least three signs). Second, does watching his own tell predict rest-of-outing residual better than watching speed for everyone (pass: lower error on 2025, then 2026).
- **Kill if:** Slopes do not repeat year to year. Then fatigue has no personal signature at this resolution.
- **Novelty (1–5):** 5. I know of nothing public that assigns each pitcher a personal fatigue sign.
- **Feasibility (1–5):** 4. Needs care with small samples; shrink toward the league.
- **Callout?:** Yes. "With him, watch the extension, not the radar gun. It goes first."

## BOD-06: The legs go first: extension loss
- **Idea:** Release extension (how far in front of the rubber he lets go) measures the stride and the legs. Loss of extension within a game is leg fatigue, and it should show before speed loss in power pitchers.
- **Why it might be true:** Speed comes from the ground up `[memory]`. A shorter stride is the first economy a tired body makes.
- **Compute:** `$PITCH` `release_extension`, `release_pos_y`, `release_speed`, fastballs only, by pitcher and pitch order within `game_pk`. Lead-lag: correlate extension change in pitches 40 to 60 with speed change in pitches 60 to 80, within pitcher.
- **Beats what:** Speed today against his norm (T10).
- **Test:** Extension loss by pitch 60 predicts speed loss after pitch 60, and rest-of-outing residual, beyond speed loss by pitch 60. Fit 2023 and 2024, check 2025, judge 2026. Pass: partial correlation at least 0.1, interval over pitchers excluding zero.
- **Kill if:** Extension and speed move together with no lead, or extension change is measurement noise (changes by park: check the same pitcher across parks first).
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. Park calibration of extension is a known worry `[memory]`; add park fixed effects.
- **Callout?:** Yes. "He is releasing the ball four inches closer to the rubber than in the first."

## BOD-07: Fingers before arm: movement per spin
- **Idea:** How much movement a pitcher gets per unit of spin falls when his fingers and forearm tire, even if raw spin holds. Track movement per spin, and spin per mph, across an outing and across weeks.
- **Why it might be true:** Grip pressure and wrist position make spin useful. Tired fingers produce spin that is less aligned, so the ball moves less.
- **Compute:** `$PITCH` `pfx_x`, `pfx_z`, `release_spin_rate`, `release_speed`, `spin_axis`. Ratio one: total movement (root of `pfx_x` squared plus `pfx_z` squared) over `release_spin_rate`, per pitch type. Ratio two: `release_spin_rate` over `release_speed`. Deviation from own norm within outing and as a trailing three-outing mean.
- **Beats what:** Raw spin rate and raw movement, as Savant shows them.
- **Test:** (a) Within outing: does the ratio's fall predict whiff rate on that pitch for the rest of the outing, beyond speed. (b) Across weeks: does a three-outing fall precede an absence more often than chance, each pitcher as his own control. Fit 2023 and 2024, check 2025, judge 2026. Pass (a): 2 points of whiff rate between top and bottom fifths.
- **Kill if:** The ratio tracks air density and park only (it will partly: control for park and month).
- **Novelty (1–5):** 4. Spin efficiency is known; using its drift as a fatigue sign is not public that I know of `[memory]`.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Same spin as the first inning, but two inches less movement."

## BOD-08: Reserve: the gap between his cruising speed and his ceiling [huh]
- **Idea:** Some pitchers throw near their maximum all night. Others cruise and reach back when needed. Reserve is the gap between a pitcher's median fastball and his own top 5%. Low-reserve pitchers should fade faster in a game and wear down more over a season.
- **Why it might be true:** Work near the ceiling costs much more than work below it. A pitcher with reserve can also answer fatigue by adding effort; one without cannot.
- **Compute:** `$PITCH` `release_speed`, primary fastball per pitcher-season. Reserve = 95th percentile minus median, in mph. Also "reach-back": mean fastball speed with two strikes or runners in scoring position (`strikes`, `on_2b`, `on_3b`) minus the rest.
- **Beats what:** Average fastball speed and its spread; innings per start as a durability number.
- **Test:** Reserve in the first half of a season predicts (a) within-outing speed slope in the second half, (b) change in residual from first half to second half, (c) absence rate, beyond age, speed and workload. Fit 2023 and 2024, check 2025, judge 2026. Pass: any one of the three with interval over pitchers excluding zero, after correcting for three tries.
- **Kill if:** Reserve is not a stable trait (year-to-year correlation under 0.4), or predicts none of the three.
- **Novelty (1–5):** 4. Reaching back is described for a few aces. As a general trait tied to durability it is new to me `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has been within one mile an hour of his top speed on 60% of his fastballs. He has nothing held back."

## BOD-09: The travel ledger, read through bat speed [huh]
- **Idea:** Keep a running ledger for each team: miles flown, time zones crossed, direction, and days since. Then read its effect on bat speed, which is a direct physical output, not on wins.
- **Why it might be true:** Body clocks adjust about one time zone a day, and eastward travel is harder `[memory: a 2017 study in PNAS reported jet-lag effects in MLB results]`. Results are noisy; bat speed is measured on every swing and should show a smaller effect sooner.
- **Compute:** Game order and park from Retrosheet (`gid`, `site`, `date`) or `$PITCH` (`home_team`, `game_date`). A hand-typed table of 30 parks with latitude, longitude and time zone (facts, our own file). Per team-game: zones crossed in the last one, two and three days, direction, miles, and whether there was an off day. Outcome: `$PITCH` `bat_speed` on competitive swings against each batter's own norm; and fastball `release_speed` for pitchers.
- **Beats what:** The published jet-lag findings on team results; home-field advantage as a lump.
- **Test:** Bat speed against own norm on the first two days after crossing two or more zones eastward, against the same players at home after three settled days. Fit 2023 and 2024, check 2025, judge 2026. Pass: at least 0.2 mph, interval over team-trips excluding zero.
- **Kill if:** Under 0.1 mph with a tight interval. That would be a useful "travel does not show in the swing" result for the trust labels.
- **Novelty (1–5):** 4. Travel and results has been studied. Travel and bat speed has not, that I know of.
- **Feasibility (1–5):** 4. No game start times in the files, so "arrived at 4 a.m." is not measurable.
- **Callout?:** Yes, if real. "Third time zone in four days. This lineup's swings were half a mile an hour slow last night."

## BOD-10: Day game after night game
- **Idea:** The short night between a night game and a day game slows swings and fastballs the next day, most for catchers and older players.
- **Why it might be true:** Less sleep, less recovery. Teams already rest catchers in these games, which says they believe it.
- **Compute:** Needs each game's start time. Not in `$PITCH` 2023 to 2025 or the Retrosheet plays file. Retrosheet's game-information file has a day or night field `[memory]`; it is not in `$WARDATA`. With it: flag day-after-night, then `bat_speed` and `release_speed` against own norm, split by age (`age_bat`) and by whether he played the night game.
- **Beats what:** The plain day/night split, which the first pass expects to be dead (H2).
- **Test:** Bat speed in day-after-night games against other day games, same players. Pass: 0.2 mph, interval excluding zero; larger for players over 32.
- **Kill if:** No difference for players who played both games.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 2 today (missing field). 4 once the game-information file is added.
- **Callout?:** Yes. "First pitch 14 hours after last night's final out, and he caught all nine."

## BOD-11: Hitters' freshness: bat speed by days in a row [live]
- **Idea:** A hitter's bat speed against his own norm, as a curve by consecutive days played, days since his last day off, and innings in the field over the last week. That curve is his freshness.
- **Why it might be true:** Bat speed is a maximal-effort movement, and those are the first to show tiredness. Managers give days off on feel; this is the measured version.
- **Compute:** `$PITCH` `bat_speed`, `swing_length`, `batter`, `game_date`, `batter_days_since_prev_game`. Competitive swings only (top 90% of his swings by speed, as Savant defines them `[memory]`). Build consecutive-days-played from the game log. Trailing 7-day innings in the field from which `fielder_2` to `fielder_9` columns hold his id.
- **Beats what:** Savant's season average bat speed; the "hot streak" numbers that the first pass showed carry 1%.
- **Test:** (a) Does bat speed fall with consecutive days, within player (pass: 0.15 mph by day 10 against day 1 to 3). (b) Does today's first-two-swings bat speed against his norm predict the rest of his game's residual (fit 2024, check 2025, judge 2026; pass: 5 points between top and bottom fifths).
- **Kill if:** The curve is flat. Note the first pass found last-25-batted-balls exit velocity carries nothing (T14); bat speed is upstream of contact and may still fail.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5. Bat speed starts mid-2023.
- **Callout?:** Yes. "Fourteenth game in fourteen days, and his swing is a mile an hour off his usual."

## BOD-12: The squat tax [huh]
- **Idea:** A catcher's bat slows with every pitch he catches. Measure his bat speed and results as a function of pitches caught today, and over the last three and seven days.
- **Why it might be true:** A catcher squats 140 times a game and takes foul tips. No other hitter does that work between at-bats.
- **Compute:** `$PITCH`: pitches caught = rows where `fielder_2` is him, counted before each of his plate appearances (same `game_pk`, earlier `at_bat_number`), plus trailing 3 and 7 days. Outcome: his `bat_speed` against own norm, and his residual. Control: the same catcher on days he is the designated hitter (he bats but `fielder_2` is someone else). Retrosheet `f2` extends the results side to 1998.
- **Beats what:** "Catchers hit worse" as a positional adjustment, and the times-through-the-order effect he faces as a batter.
- **Test:** Within catcher, bat speed in plate appearances after 100 or more pitches caught against after fewer than 40, with the batting-order look controlled; and catching days against designated-hitter days. Fit 2023 and 2024, check 2025, judge 2026. Pass: 0.3 mph or 8 points of wOBA, interval over catchers excluding zero.
- **Kill if:** No dose response within a game and no gap to his designated-hitter days.
- **Novelty (1–5):** 4. Catcher wear over a season is studied `[memory]`. A within-game dose curve read from bat speed is new to me.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has caught 131 pitches tonight. His swing is usually about X slower by now."

## BOD-13: Catchers' hands late: receiving fade
- **Idea:** Framing (getting borderline pitches called strikes) and blocking decline as the catcher's pitch count rises, and on a third straight day behind the plate.
- **Why it might be true:** Quiet receiving needs strong legs and a still glove. Both tire.
- **Compute:** `$PITCH` taken pitches (`description` called_strike or ball) within 3 inches of the zone edge (`plate_x`, `plate_z`, `sz_top`, `sz_bot`). Called-strike rate against a simple location model, by pitches caught so far and consecutive days caught. Blocking: Retrosheet `wp`, `pb`, `f2` per pitch in the dirt is not available before Statcast, so use `$PITCH` `plate_z` under 1.0 with a runner on and `des` naming a wild pitch or passed ball.
- **Beats what:** Savant's season catcher framing, which is one number per year.
- **Test:** Called-strike rate above expected in pitches 120 onward against pitches 1 to 60, within catcher, with umpire (join Retrosheet `umphome` by date and home team) and pitcher fatigue controlled. Fit 2023 and 2024, check 2025. 2026 has the ABS challenge system, which changes framing, so 2026 is a weaker judge here. Pass: 1 point of called-strike rate.
- **Kill if:** The fade is fully explained by the pitcher missing his target late (pitcher fatigue, not catcher).
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 3. Separating catcher from pitcher and umpire late in games is hard.
- **Callout?:** No. Too small and too tangled for a live line.

## BOD-14: The extra-innings bill, paid player by player
- **Idea:** Do not ask whether teams are worse the day after extra innings. Ask it per player, by how much each one actually did: innings in the field, plate appearances, pitches caught, pitches thrown.
- **Why it might be true:** Team-level hangover studies find little `[memory]`, but the load is very uneven. The catcher who caught 15 innings and the bench player who pinch-hit once are averaged together.
- **Compute:** Retrosheet plays: per player-game, defensive innings (`f2` to `f9` by half inning), plate appearances, `extra` flag from `$WARDATA/events`. Next day: residual per plate appearance (1998 to 2025), and `bat_speed` (2023 to 2025). Since 2020 the automatic runner shortens extras, so split eras.
- **Beats what:** The team-level "extra-inning hangover" split.
- **Test:** Next-day residual by yesterday's defensive innings (9, 10 to 11, 12 or more), within player, same opponent quality by baseline. Develop to 2022, check 2023 to 2025, judge 2026. Pass: dose response with interval over player-games excluding zero at 12 or more innings.
- **Kill if:** Flat at every dose. Then "they played 14 last night" is a describe-only fact.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He played all 13 innings at shortstop last night. Players with that load hit about X points lower the next day." Or the honest version: "…and history says it makes no difference."

## BOD-15: Time on feet, with the designated hitter as the control [huh]
- **Idea:** For every position player, count pitches spent standing in the field over the last seven days. Compare the same player's bat on days he fields with days he is the designated hitter, and by position.
- **Why it might be true:** A shortstop is on his feet and in a ready stance for 150 pitches a game. The designated hitter sits. If standing costs anything, the same player should swing faster as a designated hitter. There is a known "designated-hitter penalty" in results `[memory]`; bat speed can say whether the body agrees.
- **Compute:** `$PITCH`: for each `game_pk`, pitches where his id is in `fielder_2` to `fielder_9`. Trailing 7-day sum. Outcome: `bat_speed` against own norm and residual. Split by position and by designated-hitter days (he bats, no fielder column holds him).
- **Beats what:** The positional adjustment, which treats position as a fixed cost, and the pinch-hit and designated-hitter penalties as published.
- **Test:** Within player, bat speed on field days against designated-hitter days; and dose response on trailing field pitches. Fit 2023 and 2024, check 2025, judge 2026. Pass: 0.15 mph or a clean dose response.
- **Kill if:** Players swing no faster, or slower, as designated hitters. (Slower would itself be a finding: staying warm matters more than resting.)
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has been in the field for 1,050 pitches this week, most on the team."

## BOD-16: Sprint debt
- **Idea:** A hitter who just ran hard (a triple, first to home, a stolen base and a slide) carries it into the next half inning in the field and his next plate appearance.
- **Why it might be true:** A 12-second all-out sprint raises heart rate for minutes. The effect should be short and should be larger for catchers and older players.
- **Compute:** `$WARDATA/events` and Retrosheet plays: bases run on a play from `br1_pre` to `br3_post`, `run1` to `run3`, `triple`, `sb2`, `sb3`. Sprint load = bases covered at speed in his last trip. Outcome: his next plate appearance's residual, and `bat_speed` on its first swing (2023 to 2025). For catchers: called-strike rate and passed balls in the next half inning.
- **Beats what:** Nothing published. The fair alternative is the batting-order look and the baseline.
- **Test:** Next plate appearance after covering three or more bases at speed, against his other plate appearances in the same game slot. Develop to 2022, check 2023 to 2025, judge 2026. Pass: 6 points of wOBA or 0.3 mph.
- **Kill if:** Nothing. Likely; the next plate appearance is usually 30 minutes later.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** No, unless it passes. Then: "He scored from first two minutes ago and now has to catch."

## BOD-17: The pitcher who ran the bases: a 24-season natural experiment [huh]
- **Idea:** Before 2022, National League pitchers batted. When a pitcher reached base and ran, did he pitch worse in the next half inning? Use the dose: bases run, and pitches spent standing on base.
- **Why it might be true:** It is one of baseball's oldest claims, and the reason given for pitchers not running hard. The universal designated hitter ended the experiment, so the data are complete and closed.
- **Compute:** Retrosheet plays 1998 to 2021: plate appearances where `batter` is the same id as that team's current pitcher (`bat_f` equal to 1). Did he reach; bases run; pitches thrown while he was on base (sum of `nump` until the half inning ends); did he slide or score. Outcome: residual on his first three batters of the next half inning, against his innings after he batted and made an out. Also sacrifice bunts (`sh`) as a low-effort comparison.
- **Beats what:** The folk claim itself. No public number.
- **Test:** Reached and ran against made an out, within pitcher-season. This is history, so the split is odd and even seasons for develop and check; there is no 2026 judge. Pass: 8 points of wOBA on the next three batters, interval over games excluding zero, with a dose response.
- **Kill if:** Zero with a tight interval. A clean "this was never true" result is worth publishing too.
- **Novelty (1–5):** 4. I recall small studies `[memory]`; none with a dose and the baseline used here.
- **Feasibility (1–5):** 5.
- **Callout?:** No for live games. A fine "was it ever true?" feature.

## BOD-18: The recovery curve: how many days a pitch costs [huh]
- **Idea:** Do not assume "one day of rest per so many pitches". Learn the recovery curve from the data: how much of yesterday's pitch, and the pitch from five days ago, is still in his arm today. Then ask whether pitchers differ.
- **Why it might be true:** Recovery is roughly exponential in most physical work `[memory]`. The half-life is a number nobody has published for pitchers from outcomes.
- **Compute:** `$PITCH` per pitcher-day pitch counts (and high-effort counts from BOD-01). Model today's fastball speed against own norm as a weighted sum of pitches on each of the previous 1 to 10 days. Fit the ten weights by least squares with a smoothness penalty (plain numpy). Then fit one half-life per pitcher with shrinkage. Retrosheet `nump` gives 1998 to 2025 for the results version.
- **Beats what:** Days of rest and "pitched yesterday" flags; the back-to-back numbers every broadcast shows. The first pass listed whiffs on zero rest (F3); this estimates the whole curve.
- **Test:** A "remaining load" number from the fitted curve predicts today's speed deviation and residual better than days of rest plus yesterday's pitch count. Fit 2023 and 2024, check 2025, judge 2026. Pass: lower held-out error, bootstrap over pitchers. Second test: personal half-lives repeat between seasons at 0.3 or better.
- **Kill if:** The curve is flat after day one, so "pitched yesterday" is all there is.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "By our recovery curve he is carrying the equivalent of 22 pitches from the last three days into tonight."

## BOD-19: Sit down, get back up
- **Idea:** A reliever who finishes one inning, sits, and comes back for a second is worse than his pitch count says. Compare with relievers who get the same number of outs inside one inning.
- **Why it might be true:** Relievers warm up once for one burst. Cooling and restarting is not what their routine trains.
- **Compute:** Retrosheet plays: relief appearances (not the first pitcher for his team in the `gid`), flag batters faced after his first sit. Residual per batter, against relievers at the same pitch count without a sit. Add BOD-03's sit length. For 2023 to 2025, `release_speed` on the first three pitches back.
- **Beats what:** Reliever pitch count, and the public multi-inning reliever splits.
- **Test:** Develop to 2022, check 2023 to 2025, judge 2026. Pass: 6 points of wOBA, interval excluding zero, after matching on batter quality and look.
- **Kill if:** Selection explains it: managers send back only relievers who look good. Check with the first inning's strikeouts held fixed.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He is back out for a second inning after a 20-minute sit."

## BOD-20: Stamina ages before stuff [huh]
- **Idea:** As pitchers age, the first thing to go is not peak speed. It is how well they hold it: the within-game fade gets steeper and recovery between outings gets slower, a year or two before the first-inning fastball drops.
- **Why it might be true:** Peak power and endurance age on different clocks. A pitcher can still reach 96 at 34; he cannot still do it at pitch 95.
- **Compute:** `$PITCH` per pitcher-season: (a) first-25-pitches fastball speed, (b) within-outing slope of speed, extension and arm angle per 10 pitches, (c) BOD-18's recovery half-life. Year-over-year changes in each for the same pitcher, by `age_pit`, using the paired-seasons method. Only three seasons, so two year-pairs.
- **Beats what:** The single ageing curve for fastball speed that FanGraphs and others publish `[memory]`. The first pass proposed component curves across skills (F2); this is about fade and recovery specifically.
- **Test:** Among pitchers 30 and over, a steeper fade in year one predicts a peak-speed drop in year two, beyond age and year-one speed. Fit on 2023 to 2024, check 2024 to 2025, judge 2025 to 2026. Pass: partial correlation 0.15, interval over pitchers excluding zero.
- **Kill if:** Fade slope does not repeat year to year, or does not lead.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. Three seasons is thin for ageing.
- **Callout?:** Yes. "At 35 his first-inning fastball is the same as at 33. What has changed is the sixth."

## BOD-21: The ageing swing starts early
- **Idea:** Ageing hitters keep their results for a while by starting the swing sooner. Measure where each hitter meets the ball, and how that point moves forward with age as bat speed falls. The cost shows up on slow pitches.
- **Why it might be true:** A slower bat must leave earlier to reach a fastball. An earlier commitment means more chases and weak contact on off-speed pitches.
- **Compute:** `$PITCH` `intercept_ball_minus_batter_pos_y_inches` (contact point depth), `bat_speed`, `swing_length`, `attack_angle`, by `batter`, `age_bat` and pitch class. "Cheat" = contact depth on fastballs against own earlier norm. Outcome: whiff and chase rate on off-speed pitches (`description`, `plate_x`, `plate_z`), and residual by pitch class.
- **Beats what:** Bat speed alone, and the age curve for wOBA.
- **Test:** Hitters whose bat speed fell from one year to the next: those who moved contact forward keep fastball results but lose more on off-speed pitches. Then: forward shift in year one predicts next-year decline beyond age and bat speed. Fit on 2024, check 2025, judge 2026. Pass: interaction sign as stated, interval over hitters excluding zero.
- **Kill if:** Contact depth is mostly stance and park calibration, with year-to-year correlation over 0.9 and no relation to bat speed change.
- **Novelty (1–5):** 4. The contact-point columns are new (2024 onward mostly); I know of no ageing work on them `[memory]`.
- **Feasibility (1–5):** 3. Columns are filled on under half of pitches and only from mid-2023.
- **Callout?:** Yes. "He is meeting the fastball three inches further out front than two years ago."

## BOD-22: What drifts before a pitcher goes missing
- **Idea:** Take every mid-season absence (next game 15 or more days away). Compare the pitcher's last three outings before it with his own outings six to ten back. Which signs had moved?
- **Why it might be true:** Bodies change before they break, and before clubs admit anything. Each pitcher is his own control, so talent and style cancel.
- **Compute:** `$PITCH` `pitcher_days_until_next_game` at or above 15 with `game_date` before September. Signs: fastball speed, `arm_angle`, `release_extension`, release point (`release_pos_x`, `release_pos_z`), spin per mph, movement per spin, within-outing fade slopes, pitch mix. Paired difference, last three against six to ten back. Control group: the same differences at random non-absence dates for matched pitchers.
- **Beats what:** Age, innings, pitch counts and prior absences, which is P07's competitor. This differs from P07 by using each pitcher as his own control, by using a public absence stand-in, and by ranking the signs.
- **Test:** Rank signs by standardised paired difference on 2023 and 2024; confirm the top three keep sign and size on 2025; judge 2026. Pass: at least one sign with a difference of 0.3 standard deviations, interval over absences excluding zero, after correcting for about 12 signs.
- **Kill if:** No sign moves more than at random dates. Expect small effects.
- **Novelty (1–5):** 3. Velocity drops before injury are documented `[memory]`. The ranked, self-controlled comparison across newer signs is the new part.
- **Feasibility (1–5):** 4. The stand-in mixes injuries with demotions; rookies and option-eligible pitchers should be dropped or split.
- **Callout?:** No forecast. Descriptive only: "His arm slot is the lowest of his season over his last three starts."

## BOD-23: The body votes with pitch selection [huh]
- **Idea:** A pitcher who quietly stops throwing one of his pitches, or takes speed off it only, is often protecting something. A sudden drop in a pitch's share, with no change in opponent mix, is a sign.
- **Why it might be true:** Sliders load the elbow, splitters the forearm `[memory]`. A pitcher feels it before anyone sees it, and the catcher stops calling the pitch.
- **Compute:** `$PITCH` `pitch_type` shares per outing by batter hand (`stand`). Expected share from his earlier outings and the handedness mix he faced. Flag an outing where a pitch with a 15% or higher usual share falls by half. Also flag speed loss on one pitch type at least 1 mph larger than his fastball's loss.
- **Beats what:** Fastball speed drop, the standard public warning sign.
- **Test:** (a) Do flags cluster before absences (BOD-22's design). (b) Do results on the remaining pitches get worse that day. Fit 2023 and 2024, check 2025, judge 2026. Pass (a): flag rate in the three outings before an absence at least 1.5 times the base rate, interval excluding 1.
- **Kill if:** Flags are game plans: they follow the opponent's weakness, not the calendar.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes, as description. "He has thrown two sliders tonight. He usually has thrown fourteen by now."

## BOD-24: The road back: rust curves
- **Idea:** After an absence, a pitcher's signs do not all return together. Map how many outings each takes: speed, command, whiffs, stamina.
- **Why it might be true:** Strength returns in rehab. Timing and feel need game pitches. Command should lag speed.
- **Compute:** `$PITCH`: outings 1 to 6 after `pitcher_days_since_prev_game` at or above 15 (note this column is empty for a season's first game; skip those). Signs against his norm from before the absence: fastball speed, zone rate and distance from the zone centre on non-waste pitches (`plate_x`, `plate_z`), whiff rate, pitches per outing, within-outing fade.
- **Beats what:** The blanket "first start back" split.
- **Test:** Fit curves on 2023 and 2024; predict 2025 outings two to four from outing one plus the average curve, against "back to his norm at once" and "stays as outing one". Judge 2026. Pass: lowest error of the three, bootstrap over returns.
- **Kill if:** Outing one is already at norm on every sign.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. Rehab outings in the minors are unseen, which blurs outing one.
- **Callout?:** Yes. "Third start back. Speed returned in his first; command usually takes until the fourth."

## BOD-25: Season mileage in the right units
- **Idea:** The old "big innings jump" rule for young pitchers failed when tested `[memory]`. Try again with better units: this season's high-effort pitches against last season's, and against his own total at this date.
- **Why it might be true:** Innings are a crude unit. A pitcher can add 30 innings while cruising, or add none while throwing far more maximum-effort pitches.
- **Compute:** BOD-01's high-effort counts, cumulative by date, per pitcher-season, `$PITCH` 2023 to 2025. Mileage ratio = this year's cumulative count at date over last year's full total. Outcome: second-half speed and residual against first half; absence rate; next-April speed.
- **Beats what:** Innings totals and the year-over-year innings jump.
- **Test:** Pitchers past 100% of last year's high-effort total by 1 August against those below 70%, matched on age and role. Fit 2023 to 2024, check 2024 to 2025, judge 2025 to 2026. Pass: 0.3 mph or 8 points, interval over pitchers excluding zero.
- **Kill if:** High-effort units do no better than innings.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 3. Only two year-pairs, and no minor-league pitches.
- **Callout?:** Yes. "He passed last year's total of maximum-effort pitches on the 20th of July."

## BOD-26: Body age of the outing: "62 pitches, looks like 95" [live]
- **Idea:** Turn today's signs into one number on a scale fans already know: pitches. Learn from each pitcher's history what his body looks like at each pitch count. Then read today's signs backwards to get his "body pitch count". The gap between that and the real count is his freshness.
- **Why it might be true:** The first pass's five-part stuff index failed when it was fitted to results (T10c). This one is fitted to something much less noisy, the pitch count itself, and only then tested on results.
- **Compute:** `$PITCH`, starters. Features in rolling 10-pitch windows against his start-of-game values: fastball speed, extension, arm angle, release height, spin per mph, mean fastball height, share of high-effort pitches. Per pitcher (shrunk to the league), linear fit of pitch number on features using earlier outings. Body pitch count today = the fit applied to the current window. Gap = body count minus real count.
- **Beats what:** Pitch count, and speed today against his norm (T10).
- **Test:** The gap at pitch 50 predicts rest-of-outing residual and pitches remaining before the manager's hook, beyond real count, speed deviation and strikeouts so far. Fit 2023 and 2024, check 2025, judge 2026. Not fully fresh on 2026: it contains T10's speed sign. Pass: 8 points between top and bottom fifths beyond those controls.
- **Kill if:** The fit cannot recover pitch count at all (correlation under 0.3 held out). Then the body does not show its mileage at this resolution.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He has thrown 62 pitches. His delivery looks like he has thrown 95."

## BOD-27: The long at-bat tax: who pays?
- **Idea:** After a 10-pitch plate appearance, who is more worn: the pitcher or the batter? And does the next batter gain?
- **Why it might be true:** Each side makes a maximal effort on every pitch. The folk claim is that long at-bats wear pitchers down and help the next hitter.
- **Compute:** `$PITCH` `pitch_number` within `at_bat_number`: `release_speed` and `bat_speed` by pitch number, against each player's norm, for pitches 1 to 3 against 8 onward. Retrosheet `nump` 1998 to 2025: residual of the next batter after plate appearances of 9 or more pitches, against after 3 to 5 pitches, same pitcher, same pitch count band.
- **Beats what:** Pitches per plate appearance as a team "grind" number.
- **Test:** Next-batter residual. Develop to 2022, check 2023 to 2025, judge 2026. Pass: 6 points, interval excluding zero, with total pitch count controlled.
- **Kill if:** Zero once total pitch count is held fixed. Then long at-bats matter only through the count.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That was an 11-pitch at-bat. His bat speed fell on each of the last four swings; the pitcher's fastball did not."

## BOD-28: The umpire's legs
- **Idea:** The plate umpire also crouches for 300 pitches. His accuracy on borderline pitches should fall late in long games, in extra innings and in the second game of a doubleheader.
- **Why it might be true:** Attention and posture both tire. The umpire sees every pitch of both teams.
- **Compute:** `$PITCH` taken pitches near the edge (as BOD-13), with game pitch number (order by `at_bat_number`, `pitch_number`). Plate umpire from Retrosheet `umphome`, joined by date and home team (the `umpire` column in `$PITCH` is empty). Correct-call rate against the rule-book zone by game pitch number, with pitcher and catcher fixed effects.
- **Beats what:** Season umpire accuracy scorecards `[memory]`.
- **Test:** Accuracy on pitches 250 onward against pitches 1 to 100, within umpire. Fit 2023 and 2024, check 2025. 2026 has ABS challenges, so the judge is weaker. Pass: 1 point of accuracy, interval over games excluding zero.
- **Kill if:** Flat, or explained by score (umpires widen the zone in blowouts `[memory]`); control for score gap.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4.
- **Callout?:** No. Awkward to say about a named umpire in a live game.

## BOD-29: Tempo as a fatigue sign (needs time stamps)
- **Idea:** A tiring pitcher slows down. Time between pitches, against his own pace and the pitch clock, should lengthen before speed falls. Tired hitters step out and use their timeout earlier.
- **Why it might be true:** Slowing down is how a body buys recovery. The pitch clock caps it, so use of the last seconds becomes the sign.
- **Compute:** Not possible from `$PITCH` 2023 to 2025: `sv_id` and the time-stamp columns are empty. The Stats API game feed carries a start and end time for each pitch `[memory]`; `$LAB/statsapi_1_2026/` holds that feed for 2026 only, which is locked. Recipe once earlier seasons are held in that form: seconds between consecutive pitches to the same batter, minus his own norm with bases empty or occupied.
- **Beats what:** Savant's season pitch tempo leaderboard.
- **Test:** Tempo drift by pitch 50 predicts rest-of-outing residual beyond speed and count. Would need 2025 or earlier feeds fetched for development; 2026 judges.
- **Kill if:** Under the clock, tempo has no room left to vary.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 1 today. 4 with earlier seasons' feeds.
- **Callout?:** Yes. "He is using three more seconds of the clock per pitch than in the second inning."

## BOD-30: How much of the third time through is the body?
- **Idea:** The third-time-through penalty is real (T7). Split it into the part that is the pitcher's body and the part that is the hitters learning him, using the body signs from this lens as the measuring stick.
- **Why it might be true:** The two explanations predict different things. If it is the body, the penalty should shrink to nothing for pitchers whose signs have not moved. If it is learning, it should stay.
- **Compute:** `$PITCH` `n_thruorder_pitcher`, residual per plate appearance, and the body gap from BOD-26 (or simply speed, extension and arm angle deviations). Compare the third-time penalty in outings where the body gap is in its lowest third with its highest third. Second design: bulk relievers who face a lineup for the second time with few pitches thrown, against starters at the same look.
- **Beats what:** The flat league penalty; the published view that it is mostly familiarity `[memory]`.
- **Test:** Fit 2023 and 2024, check 2025, judge 2026. Pass: a stated share with an interval, for example "the body explains between 20% and 50%". This is an explanation test, so the pass mark is an interval narrower than 40 percentage points.
- **Kill if:** The interval covers 0% to 100%. Then the data cannot separate them.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Third time through, but his delivery has not changed. For pitchers like that tonight, the penalty is about X."

---

## Meta ideas: ways to keep inventing

## BOD-31: The dose-response factory [meta]
- **Idea:** Every idea above has the same shape: a load, a window, a body sign, and a personal baseline. Write that shape as a grammar and let the machine fill it in every season.
- **Why it might be true:** The first pass's tournament of season stats found nothing because season stats are crowded. This grammar generates within-player, within-game and across-days measures, which is the open ground.
- **Compute:** Four lists. Loads: pitches, high-effort pitches, pitches caught, field pitches, bases run, innings, miles, time zones. Windows: this inning, this game, 1, 3, 7, 15, 30 days, season to date. Signs: every tracked numeric column (speed, extension, arm angle, spin ratios, bat speed, swing length, contact depth, location). Baselines: own season norm, own first 20 pitches today, own last year. The factory fits sign on load within player for each combination, with the shared harness, and keeps only combinations with a dose response that repeats in split halves.
- **Beats what:** Hand-picked fatigue studies, one at a time.
- **Test:** Count everything tried. Chance alone gives 5% at p under 0.05; the factory passes only if the share surviving on the check season is well above that after false-discovery correction. Survivors are frozen in March and judged on the unplayed season.
- **Kill if:** Survivors match chance, as the season-stat tournament did.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. About 8 × 8 × 15 × 3 combinations; each is a cheap regression.
- **Callout?:** No. It feeds the others.

## BOD-32: The shock finder: let the schedule run the experiments [meta]
- **Idea:** The schedule keeps creating accidental experiments on bodies: extra innings, rain-delay doubleheaders, cross-country flights with no off day, 20 games in 20 days, a bullpen emptied by a blowout. Have the machine find every such shock each season and automatically compare the players who took the load with their own normal.
- **Why it might be true:** These shocks are close to random with respect to how good a player is. That makes the comparison fair without a model.
- **Compute:** From Retrosheet `gid`, `date`, `site`, `extra` and game sequence: a table of shocks with a dose per player (innings, pitches, miles). For each shock type and each body sign, a before-and-after comparison against unshocked players on the same dates.
- **Beats what:** One-off studies of single shocks.
- **Test:** Each season, the list of shock-by-sign effects is pre-registered from earlier seasons and scored on the new one. Pass for the method: at least one effect that survives two straight seasons.
- **Kill if:** Nothing survives two seasons. Then bodies at this level absorb schedule shocks, which is also a publishable trust label.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** No. It feeds BOD-09, 14 and 18.

## BOD-33: Day-one curves for every new tracked column [meta]
- **Idea:** MLB adds new tracked measurements every year or two (bat speed in 2023, contact point and attack angle after). On the day a new column appears, automatically fit three curves for it: its within-game fade, its across-days recovery, and its ageing by paired seasons.
- **Why it might be true:** The first study of any new measurement is always about level (who is best). Fatigue and ageing of the new measurement go unstudied for years. A machine can be first every time.
- **Compute:** A schema check on each season's pitch file against last season's (`pyarrow` schema names). For each new numeric column with at least 30% coverage: the BOD-31 grammar restricted to that column, plus a paired-season age curve.
- **Beats what:** Waiting for someone to write the article.
- **Test:** Run it now as a dry run on `bat_speed`, `swing_length`, `arm_angle`, `attack_angle` and the contact-point columns as if new. Pass: it reproduces at least one effect later confirmed by hand (for example BOD-11 or BOD-12).
- **Kill if:** New columns are too noisy in their first season to fit anything within player.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** No.

---

## Not possible with this data (noted so nobody re-proposes them blind)

- Heat and humidity stress: no weather in the files.
- Real minutes of rest, and day-after-night: no start times or pitch time stamps before 2026 (see BOD-10, BOD-29).
- Sprint speed per play: only season leaderboards are held.
- Warm-ups without entering the game ("dry humps"): never recorded publicly.

## My top 5

1. **BOD-26, body age of the outing.** It turns every sign in this lens into one number on a scale fans already understand, and it avoids the trap that sank the first stuff index by fitting to pitch count, not to noisy results.
2. **BOD-03, the long sit.** Everyone says it, nobody has sized it, it needs only Retrosheet, and 28 seasons give it real power either way.
3. **BOD-12, the squat tax.** A clean within-game dose, a built-in control (the same catcher as designated hitter), and a line no broadcast can currently say truthfully.
4. **BOD-01 with BOD-18, high-effort pitches and the learned recovery curve.** Together they replace pitch count and days of rest, the two weakest numbers still in everyday use, and they feed BOD-25 and BOD-26.
5. **BOD-05, every pitcher's own tell.** If personal fatigue signatures repeat year to year, it is the most "nobody does that" result here and makes every live callout specific to the man on the mound.
