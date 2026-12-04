# Ideation: borrowing from other sports and games (lens `other-sports`, code OSP)

Twenty-six ideas. Each takes a method that works in another sport or game and turns it into a baseball measure that does not exist in public.

How to read this file:

- `$PITCH`, `$LAB` and `$WARDATA` are the data folders named in `poc/analytics-team/COMMON.md`.
- "Baseline" means the lab's registered plate-appearance baseline in `poc/analytics/lib/pa_baseline.py` (who is batting, who is pitching, their hands).
- "Points" means points of wOBA, a batting value on the scale of on-base percentage. One point is 0.001.
- "dre" is the change in expected runs on one pitch or play (`dre` in `$LAB`, `delta_run_exp` in `$PITCH`).
- Develop on 2025 and earlier. The 2026 season is the judge and stays locked.
- Claims about other sports and other sites are marked `[memory]`. I read no outside source for this file, so none is marked `[read:]` except the lab's own files.
- I checked column coverage on 2023 and 2025 only. Bat-tracking columns (`bat_speed`, `intercept_ball_minus_batter_pos_*`, `attack_direction`) cover 42% of swings in 2023 and 97% in 2025. `arm_angle` and `bat_win_exp` are near complete. No test was run; every number below is a pass mark, not a result.

Range check: ideas I think nobody does: OSP-03, 05, 08, 10, 15, 16, 18, 20, 26. Live callouts: OSP-02, 05, 06, 14, 15, 16, 17, 23, 26. Meta ideas: OSP-03, 18, 19.

---

## OSP-01: Pitch duel ratings (Glicko by pitch type)
- **Idea:** Treat every pitch as one game between two rated players: the batter's rating against that pitch group, and the pitcher's rating for that pitch. Update both after each pitch, as chess sites do, and carry an uncertainty with each rating.
- **Why it might be true:** Public run values by pitch type are plain averages. They ignore who was on the other side, they weight April the same as September, and they give no idea how sure we are. Rating systems fix all three at once. Glicko is the chess system that tracks a rating and how uncertain it is `[memory]`.
- **Compute:** `$LAB unified_2023/24/25`: for each pitch in date order, score = minus `dre` for the pitcher, clipped and mapped to 0–1. Entities: (`pitcher`, `grp`, batter `stand`) against (`batter`, `grp`, `p_throws`). Expected score from the rating gap; update size shrinks as the entity's game count grows. Carry ratings between seasons with widened uncertainty. Use only earlier days (`harness.py`).
- **Beats what:** Baseball Savant run value per 100 pitches by pitch type, and the lab's own T9 pitch-type matchup (`poc/analytics/LEDGER.md`).
- **Test:** For each 2025 plate appearance, predicted edge = sum over the pitcher's mix (earlier days) of the rating gaps. Does it add to the baseline? Pass: top-versus-bottom fifth gap of at least 8 points with a game-bootstrap interval above zero on 2025, then the same sign on 2026. Note: T9 was judged on 2026 and was inconclusive, so this is a near-copy for 2026 purposes. The fresh part is the uncertainty weighting.
- **Kill if:** The rating version does no better than T9's raw averages on 2025, or the edge changes sign between 2024 and 2025.
- **Novelty (1–5):** 3. Team Elo is common, and player-versus-player Elo by plate appearance has been tried by hobbyists `[memory]`. Per-pitch-type ratings with uncertainty I have not seen published `[memory]`.
- **Feasibility (1–5):** 5. One pass over 2.1 million pitches.
- **Callout?:** Yes. "His slider is rated 1,710, eleventh in baseball. This hitter is rated 1,380 against sliders. That is the biggest mismatch in tonight's lineup."

## OSP-02: Today's performance rating
- **Idea:** In chess a tournament performance rating says what rating a player performed at in one event, given who he played. Give a pitcher one for today: the rating at which his results so far, against these particular hitters, would be exactly expected.
- **Why it might be true:** The lab's best finding (T12) is that strikeouts so far today predict the rest of the outing. But six strikeouts against the bottom of a weak lineup are not six against the top of a strong one. Adjusting for the opposition should sharpen the same signal.
- **Compute:** `$WARDATA events/<year>.parquet` (`pitcher`, `batter`, `k`, `walk`, `pa`, `gid`) with batter strikeout ratings from earlier days. After each batter, solve for the rating that makes expected strikeouts equal actual strikeouts so far. Feature = that rating minus his own season rating. A pitch-level version uses `$LAB` `cls` (swinging strikes) per pitch.
- **Beats what:** The lab's T12 feature: strikeouts minus his usual, through about 12 batters, not adjusted for opposition.
- **Test:** Same design as T12 (rest-of-outing wOBA against baseline, close games, all controls). Pass: on 2021–2025 held out, the opposition-adjusted version shows a gap at least 20% larger than T12's 17 points, and wins a head-to-head regression with both in. Then freeze for 2027. T12 was judged on 2026, so 2026 is not fresh for this.
- **Kill if:** The two versions correlate above 0.95 and the adjusted one adds nothing. That would mean lineups are too alike for the adjustment to matter.
- **Novelty (1–5):** 3. Game Score and its variants exist `[memory]`; none is opposition-adjusted and live.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Through four innings he is pitching at a 1,650 level, 120 above his season rating. Starters who do that give up about 20 fewer points the rest of the way."

## OSP-03: The volatility atlas (meta)
- **Idea:** For every skill we can measure, fit the best update speed in a rating system: how much weight should the newest observation get? A skill whose best speed is fast changes day to day. A skill whose best speed is slow is a season trait. Map all skills on that one axis.
- **Why it might be true:** Glicko-2 carries a volatility number for exactly this reason: some players' true strength moves faster than others' `[memory]`. The first pass found by hand that speed today and strikeouts today matter while hits today do not. This finds such facts mechanically, for every skill, every year.
- **Compute:** For each of about 60 per-pitch or per-plate-appearance skills (whiff per swing, zone rate, chase, speed, `bat_speed`, exit speed `ls`, walk, strikeout, ground-ball rate, steal attempts …) from `$LAB unified_*` and `$WARDATA events`: fit an exponentially weighted average with half-life h on earlier observations, pick the h that best predicts the next observation, per player and pooled. Record the best h and how much it beats the season average.
- **Beats what:** The standard "stabilisation point" tables (how many plate appearances until a stat is half signal), which assume the skill is fixed within a season `[memory]`.
- **Test:** Fit half-lives on 2023–2024. On 2025, forecasts using each skill's own half-life must beat forecasts using the season-to-date average for at least 10 skills after correction for 60 comparisons, and the ranking of skills by half-life must repeat (rank correlation above 0.6 between 2023 and 2024 fits). The skills at the fast end are next year's in-game callout candidates.
- **Kill if:** Every best half-life is "the whole season", so nothing but speed moves within a season.
- **Novelty (1–5):** 5. I know of no public map of how fast each baseball skill really moves `[memory]`.
- **Feasibility (1–5):** 4. A grid of half-lives per skill; heavy only if done per player.
- **Callout?:** No. It decides which callouts deserve to exist.

## OSP-04: Second-serve rating
- **Idea:** In tennis, points won on the second serve, the one that must go in, separate the best players better than aces do `[memory]`. The baseball version: how a pitcher does on pitches that must be strikes (3–0, 3–1, 3–2, and 2–0), opposition-adjusted.
- **Why it might be true:** A pitcher's best stuff is often thrown out of the zone on purpose. When he has to come in, some pitchers still have a pitch that survives contact and some do not. That gap is hidden in overall numbers because must-strike pitches are only about one in eight.
- **Compute:** `$LAB unified_*`: pitches with `balls`=3, or 2–0. Per pitcher: zone rate (`px`, `pz`, `sz_top`, `sz_bot`), `dre` per pitch, `xwoba` on contact, minus the league value for the same count and batter rating. Shrink by sample.
- **Beats what:** Walk rate and FIP (the public pitching number built from strikeouts, walks and home runs) for predicting runs allowed; Location+ for command `[memory]`.
- **Test:** Split-half reliability within 2024 above 0.3. Then: does 2024 second-serve rating predict 2025 runs allowed per nine beyond 2024 strikeout rate, walk rate and expected wOBA? Pass: partial correlation above 0.10 with the interval above zero in both 2023→2024 and 2024→2025; then 2025→2026.
- **Kill if:** Reliability under 0.2, or it is walk rate again (correlation above 0.85 with walk rate).
- **Novelty (1–5):** 3. "Pitching behind" splits exist; an opposition-adjusted must-strike rating does not `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "At 3 and 1 he has to throw a strike, and on must-strike pitches he ranks in the bottom tenth. Hitters slug .640 on them."

## OSP-05: Bullpen resources (the Duckworth–Lewis lead)
- **Idea:** Cricket's Duckworth–Lewis method treats overs and wickets left as one pool of "resources" for scoring `[memory]`. Give each club a resource number for preventing runs: outs still to get, set against which relievers are actually fresh tonight. Then restate every late lead as a win chance that knows the bullpen.
- **Why it might be true:** Public win expectancy knows the score, inning, outs and runners. It does not know that the closer threw 30 pitches yesterday and the day before. Earlier work found bullpen hangover has no measurable team cost on average (X3 in the value-discovery ledger), but an average can hide the cases where the top two arms are both down.
- **Compute:** `$WARDATA retrosheet/<year>plays.zip`: pitches per reliever per game from the `pitches` string, giving each reliever's pitch counts over the last three days. `events/<year>.parquet`: reliever quality from earlier-days `dre` per batter, plus `we_pre_bat`. Resource = expected runs allowed over the remaining outs under a simple usage rule (best available arm in the highest leverage), where "available" comes from a fitted rule on days of rest and recent pitches. Fit on 1998–2020.
- **Beats what:** Standard win expectancy tables (the `we_pre_bat` column; FanGraphs and Baseball Savant win probability) `[memory]`.
- **Test:** Games tied or within two runs at the start of the seventh, 2021–2025 held out. Pass: adding the two clubs' resource gap lowers log-loss of the final result with a game-bootstrap interval that excludes zero, and the top-versus-bottom fifth of resource gap differ by at least 3 points of win chance at equal standard win expectancy.
- **Kill if:** The resource gap adds under 1 point of win chance. That would confirm X3: fatigue is real but managers already route around it.
- **Novelty (1–5):** 4. Team-strength-aware win models exist `[memory]`; one that knows tonight's reliever availability from recent pitch counts, public and live, I have not seen `[memory]`.
- **Feasibility (1–5):** 3. Needs the pitch-string parse for 28 seasons and a usage rule. An afternoon.
- **Callout?:** Yes. "They lead by one in the seventh. The standard number says 68%. Their two best relievers have pitched three days running, so we say 63."

## OSP-06: False-shot rate
- **Idea:** Cricket analysts count "false shots": every ball where the batter was beaten or mis-hit it, whether or not he got out. It is a bigger and steadier sample than wickets `[memory]`. Count the same for a pitcher today: swings that missed, plus swings that made contact well off the barrel.
- **Why it might be true:** The lab found whiff rate today carries (T10b) but with a wide interval, because a starter gets only 8 to 15 whiffs. Mis-hits are the same event with slightly better luck for the batter. Adding them could triple the count of informative swings.
- **Compute:** `$PITCH 2024/2025` (bat tracking): a swing is false if `description` is a swinging strike or foul tip, or if contact has exit speed far under what `bat_speed` and pitch speed allow (`launch_speed` below, say, 80% of the best possible), or a pop-up or topped ball (`launch_speed_angle` 1 or 2). Rate per swing today, minus the pitcher's earlier-days norm, adjusted for the batters' own false-shot rates. A 2023 version can use `launch_speed` and `launch_angle` only.
- **Beats what:** Whiff rate today (T10b) and CSW, called strikes plus whiffs per pitch `[memory]`.
- **Test:** T10b's design: rest-of-outing wOBA against baseline by false-shot-today, through 12 batters. Develop on 2024, check 2025. Pass: gap at least as large as whiff-today's 11 points with a narrower interval, and it wins when both are in the model. Then pre-register for 2026 as a variant of T10b (one of two variants, with idea OSP-07).
- **Kill if:** The mis-hit half adds noise: the combined measure predicts worse than whiffs alone.
- **Novelty (1–5):** 4. The parts are public (whiffs, squared-up rate). The combined, live, pitcher-today count against his own norm is not `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Only four strikeouts, but hitters have played 19 false shots in 31 swings. That is his best rate this year."

## OSP-07: Beaten for pace (timing disruption induced)
- **Idea:** Measure how early or late each hitter meets the ball compared with his own normal, and credit the pitcher for the spread he causes. A pitcher who makes good hitters early on one pitch and late on the next is doing something whiffs only partly show.
- **Why it might be true:** A swing that is 4 inches late and fouled off, and one that is on time and lined out, both count as "contact". The first is a pitcher's win. Bat tracking now records where contact happened relative to the body.
- **Compute:** `$PITCH 2024/2025`: `intercept_ball_minus_batter_pos_y_inches` per swing, minus the batter's own median for that pitch group and height band. Pitcher measure: the standard deviation of those departures across the swings he induced, and the mean absolute departure. Also the swing-to-swing change within a plate appearance.
- **Beats what:** Whiff rate and the changeup-to-fastball speed gap as public stand-ins for deception; Savant publishes hitters' average contact point, not the departure a pitcher causes `[memory]`.
- **Test:** (a) Split-half reliability for pitchers within 2025 above 0.4. (b) Does 2024 induced spread predict 2025 expected wOBA on contact beyond 2024 expected wOBA on contact and whiff rate? Pass: partial correlation above 0.10, interval above zero. (c) In-game: spread through 12 batters against rest-of-outing wOBA, same pass mark style as OSP-06.
- **Kill if:** Induced spread is fully explained by pitch speed mix (a pitcher who throws 96 and 80 gets spread for free and nothing beyond it), or reliability is under 0.25.
- **Novelty (1–5):** 4. Bat tracking is new; I have seen hitter timing studies, not pitcher-induced timing spread as a rated skill `[memory]`.
- **Feasibility (1–5):** 4. Only two full seasons of the column, so the year-to-year test has one clean pair plus 2026.
- **Callout?:** Yes. "Hitters are meeting his fastball 5 inches deeper than they like tonight. That is late."

## OSP-08: The asking rate (how hitters chase a target)
- **Idea:** A cricket side batting second knows its required run rate and changes how it bats. Give every trailing baseball team an asking rate: runs needed divided by outs left. Then measure which hitters change their swing as the rate climbs, and whether changing pays.
- **Why it might be true:** Down three with six outs left, a single helps little and a home run a lot. A hitter who knows this should swing harder and lift more. Earlier work found leading teams barely coast (X22). Nobody has measured the trailing side with bat tracking.
- **Compute:** `$PITCH 2024/2025`: asking rate from `bat_score_diff`, `inning`, `outs_when_up`. Per swing: `bat_speed`, `swing_length`, `attack_angle`, and swing rate on in-zone pitches, each minus the batter's norm for that pitch group and count. League curve of each against asking rate; then a per-batter slope. Win value of the adjustment from `delta_home_win_exp`.
- **Beats what:** Leverage index and "late and close" splits, which ask whether results change, not whether the approach changes `[memory]`.
- **Test:** (a) League: bat speed rises with asking rate, interval above zero, on 2024 and again on 2025. (b) Trait: per-batter slope has split-half reliability above 0.3. (c) Value: hitters with steeper slopes add more win probability per plate appearance when trailing by two or more late than their baseline predicts; pass if the top-versus-bottom third gap excludes zero on 2025 after fitting on 2024.
- **Kill if:** No league slope (hitters swing the same down three as tied), or the slope is not a repeatable trait.
- **Novelty (1–5):** 5. I know of no baseball study of approach against a required rate `[memory]`.
- **Feasibility (1–5):** 4. Late, trailing swings are a small slice; per-batter slopes will be noisy.
- **Callout?:** Yes. "Down three in the eighth, he swings 2 miles an hour harder than usual. Most hitters don't change at all."

## OSP-09: Pitch plus-minus (on and off the floor)
- **Idea:** Basketball's plus-minus asks how the team does with a player on the floor against off it, with everyone else adjusted for. Ask the same of a pitch: how do his other pitches do in plate appearances where the changeup has already been shown, against where it has not?
- **Why it might be true:** A pitch can be worth more for what it does to the next pitch than for its own results. The earlier study's tunnelling test was inconclusive (X6) and its arsenal-interaction prior is discouraging (P08). Those looked at pitch shapes. This looks only at results with and without, the way basketball does when it cannot see the mechanism.
- **Compute:** `$LAB unified_*`: within each plate appearance mark, for each pitch, which of the pitcher's groups have already appeared. Ridge regression (written by hand) of per-pitch `dre` on count, batter, pitcher-pitch, and "group g already shown" indicators per pitcher. The shown-indicator coefficient is that pitch's plus-minus.
- **Beats what:** Run value per 100 by pitch type (Savant), which credits each pitch only with its own results.
- **Test:** Fit on 2023–2024. On 2025, a pitcher's total predicted from own-pitch values plus plus-minus terms must beat own-pitch values alone in error on runs per 100 pitches; pass if the improvement interval (pitcher bootstrap) excludes zero. Also year-to-year correlation of the plus-minus term above 0.2.
- **Kill if:** Plus-minus terms do not repeat (correlation under 0.1). Then pitches do not help each other in any way results can show, and P08 can be closed.
- **Novelty (1–5):** 3. The question is old; the regularised on/off method for pitches is, I believe, new `[memory]`.
- **Feasibility (1–5):** 3. A large sparse ridge; needs care to stay under 3 GB.
- **Callout?:** No, unless it passes.

## OSP-10: The market's rating of a hitter (table image)
- **Idea:** A poker player's "table image" is how opponents treat him, and it carries information his results don't. Rate each hitter by how pitchers behave toward him: fewer strikes, more off-speed in fastball counts, harder fastballs, more intentional walks, compared with what the same pitchers do to everyone else. Then ask whether that implied rating knows something his stats don't.
- **Why it might be true:** Thirty clubs' private scouting and models decide how each hitter is pitched. That behaviour is a price set by people with more data than we have. The earlier study found pitchers throw harder to better hitters (S25, probe only). Nobody has asked whether the price leads the results.
- **Compute:** `$PITCH 2023–2025`: per pitch, zone indicator, `release_speed` minus the pitcher's mean for that pitch type, fastball indicator by count, each minus the pitcher's own average in that count and base state. Per batter, average the departures and combine into one index with weights fitted on 2023→2024.
- **Beats what:** Expected wOBA and the public projection inputs (strikeouts, walks, contact quality, age) for predicting next season.
- **Test:** Does the 2024 index predict 2025 wOBA beyond 2024 wOBA, expected wOBA, strikeout rate, walk rate and age? Pass: partial correlation above 0.10, interval above zero, same sign in 2023→2024; then 2025→2026. A second, sharper test: within a season, does a change in the index over a month lead a change in results the next month?
- **Kill if:** The index is a pure echo of last season's power numbers and adds nothing. Then the league prices hitters off the same public stats we have.
- **Novelty (1–5):** 5. Zone rate as a sign of respect is folk knowledge; a pitcher-adjusted implied rating tested as a leading indicator is new to me `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes, if it passes. "Pitchers are treating him like a top-twenty hitter. His numbers say fiftieth. Last year, hitters with that gap closed half of it."

## OSP-11: Blunders, not accuracy
- **Idea:** Chess engines show that club games are decided by blunders, not by average move quality `[memory]`. Hockey counts "high-danger chances" apart from all shots `[memory]`. Count a pitcher's blunders: pitches in the worst places in hitters' counts. Separately count how many he got away with.
- **Why it might be true:** Runs come from a few terrible pitches. Two pitchers with the same average pitch quality can differ a lot in blunder rate. And surviving a blunder (the hitter fouled it back or lined out) is mostly luck, so a pitcher who has survived many is due to give some back.
- **Compute:** `$LAB unified_*`: define a blunder from league data only: a (pitch group, location cell, count, batter side) cell whose league `dre` is in the worst 5% for pitchers. Per pitcher: blunders per 100 pitches, and survival = share of blunders with `dre` at or below zero. Luck debt = (actual damage on blunders) minus (league damage on the same cells).
- **Beats what:** Location+ and other pitch-quality averages for the rate; ERA minus expected ERA for the luck part `[memory]`.
- **Test:** (a) Blunder rate: year-to-year correlation above 0.35 and adds to next-season runs allowed beyond strikeouts, walks and expected wOBA (partial correlation above 0.10). (b) Luck debt: first-half debt predicts second-half change in runs allowed better than first-half ERA minus expected ERA; pass if it wins the head-to-head on 2025 after fitting on 2023–2024.
- **Kill if:** Blunder rate is just the mirror of average location quality (correlation above 0.9), and luck debt adds nothing to ERA minus expected ERA.
- **Novelty (1–5):** 3. "Meatball rate" is published `[memory]`. The count-aware definition and the survival debt as a forecast are, I think, not.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That is his seventh mistake pitch tonight. He has got away with six. The league gets away with about half."

## OSP-12: The indifference gap (leak finder)
- **Idea:** Game theory says that if a player mixes his choices well, each choice he uses should pay about the same at the margin. This was confirmed for tennis serve direction and soccer penalty kicks `[memory]`. For each pitcher and count group, compare the payoffs of his pitch types. A large gap is a leak: he throws too much of the worse one.
- **Why it might be true:** An academic study argued that pitchers as a group throw too many fastballs `[memory]`. That was league-wide. The useful version is per pitcher, per count, with shrinkage, and a check that pitchers who close a gap actually improve.
- **Compute:** `$LAB unified_*`: per pitcher, count group (ahead, even, behind, two strikes) and batter side: mean `dre` per pitch by `grp`, adjusted for batter rating and shrunk to the pitcher's overall mean. Gap = usage-weighted spread between groups. Leak direction = the group that is both worse and used more than a quarter of the time.
- **Beats what:** Pitch-mix entropy and the "unpredictability" measures the earlier study refuted (X5): those measure how mixed he is, not whether the mix is right.
- **Test:** Natural experiment: pitchers whose usage of the overused pitch in the leak count fell by 5 points or more from 2024 to 2025, against matched pitchers whose usage did not. Pass: the fixers' `dre` per 100 in that count improves by more, interval (pitcher bootstrap) above zero; fit the leak definition on 2023→2024 first. Then 2025→2026.
- **Kill if:** Fixing leaks does not help. Then the gaps were noise or the marginal pitch is worth less than the average one (see OSP-13).
- **Novelty (1–5):** 3. The league-level test exists `[memory]`; a per-pitcher leak finder judged by what happens when the leak is fixed is new.
- **Feasibility (1–5):** 4. Count-by-pitch cells are thin; heavy shrinkage needed.
- **Callout?:** Yes. "When he is behind, his slider has been his best pitch and he throws it one time in six."

## OSP-13: The usage and efficiency curve
- **Idea:** Basketball found that a scorer's efficiency falls as he takes a bigger share of the shots; each player has his own curve `[memory]`. Fit the same curve for each pitch: how its value changes as the pitcher throws it more, game to game.
- **Why it might be true:** A slider thrown 20% of the time is thrown where it is strongest. At 45% it must also be thrown in bad spots, and hitters sit on it. The slope of that decline is what decides the best mix, and average run values cannot show it.
- **Compute:** `$LAB unified_*`: per pitcher, pitch group and game: usage share and `dre` per pitch, opposition-adjusted. Within-pitcher regression of value on usage across games, pooled by pitch group with a partially pooled pitcher slope. Instrument for choice: usage forced by lineup handedness (share of opposite-hand batters in the opposing lineup), since pitchers also throw a pitch more on days it is working.
- **Beats what:** Run value per 100 by pitch type, read as if it would hold at any usage.
- **Test:** Using slopes fitted on 2023–2024, predict the 2025 value of pitches whose usage changed by 8 points or more. Pass: lower error than assuming last year's value carries unchanged, interval above zero. Then 2026.
- **Kill if:** Slopes are zero or positive everywhere after the handedness instrument: value does not fall with usage, and "throw your best pitch more" has no limit in the observed range.
- **Novelty (1–5):** 4. "Throw your best pitch more" is a known trend `[memory]`; a fitted per-pitch curve with an instrument is not public as far as I know.
- **Feasibility (1–5):** 3. The instrument is weak; the regression by hand is fine.
- **Callout?:** No.

## OSP-14: Tells (the tipping index)
- **Idea:** A poker tell is a physical habit that gives away the hand. Measure how well a pitcher's pitch type can be guessed from what is visible at release alone: release point, arm angle, extension. Track it game by game, and check whether hitters do better against him on the days it spikes.
- **Why it might be true:** Clubs hunt for tipped pitches and find them `[memory]`. If a slider leaves the hand 3 inches lower than the fastball, hitters can learn it within a game. Unlike tunnelling (X6), this uses nothing after release, so it measures what the hitter could know before the ball moves.
- **Compute:** `$PITCH 2023–2025`: per pitcher-game, a two-class separation score (fastball against everything else) from `release_pos_x`, `release_pos_z`, `release_extension`, `arm_angle`: the distance between class means over the pooled spread, which is closed-form. Season level and today-minus-norm.
- **Beats what:** Release-point consistency as usually reported (overall spread, ignoring pitch type), and whiff rate today (T10b).
- **Test:** (a) Trait: year-to-year correlation above 0.5. (b) Value: within pitcher, games in his top quarter of tipping against his bottom quarter: wOBA against baseline, and whiff rate on non-fastballs. Pass: gap of at least 10 points with the interval above zero on 2025, defined on 2023–2024. (c) Learning: the damage should grow by time through the order on high-tipping days; pass if the interaction has the right sign in both development seasons.
- **Kill if:** High-tipping days are no worse. Then hitters cannot use the difference at game speed, or pitchers separate release on purpose and it is harmless.
- **Novelty (1–5):** 3. Clubs do this privately; public work shows release plots, not a rated, tested index `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "His slider is coming out 3 inches lower than his fastball tonight. On nights like this hitters have hit .340 on it."

## OSP-15: Tilt
- **Idea:** Poker players "tilt" after a bad beat: they play worse because of bad luck, not bad play. Find each pitcher's bad beats, the moments he did his job and lost anyway, and measure what he does in the next five pitches.
- **Why it might be true:** A bloop single, a good pitch called a ball, an error behind him: these are luck by construction. If his next pitches get harder, wilder or more fastball-heavy, that is a reaction, and it may be a personal trait. Because the trigger is luck, the comparison is close to a fair experiment.
- **Compute:** `$PITCH 2023–2025`: bad beat = a hit with `estimated_woba_using_speedangle` under 0.150, or a called ball inside the zone by 2 inches or more (`plate_x`, `plate_z`, `sz_top`, `sz_bot`), or reached on error (`events`). Control = the same contact or location that went his way. Outcome over the next five pitches: `release_speed` against his norm, zone rate, fastball share, `delta_run_exp`. Per-pitcher difference, shrunk.
- **Beats what:** Nothing public measures this. The nearest are "pitching with runners on" splits and the stretch penalty (H3 in the lab ledger), which mix luck and skill.
- **Test:** (a) League: any of the four outcomes differs after bad beats against controls, interval above zero, 2023–2024, repeated on 2025. (b) Trait: per-pitcher tilt in `delta_run_exp` has split-half reliability above 0.2. (c) If both hold, pre-register the league effect for 2026. Three trigger types and four outcomes are 12 comparisons; correct for them.
- **Kill if:** No league effect and no reliable trait. The earlier study's error-contagion probe was a clean null for fielders (X25), so a null here would close the family.
- **Novelty (1–5):** 5. Using expected-versus-actual luck as a clean trigger for a behaviour change is new to me `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes, if it passes. "That was a 62 mile an hour bloop. After bad luck like that, his next few pitches run a mile an hour hot and miss the zone more."

## OSP-16: Reaching back (the effort budget)
- **Idea:** Endurance athletes pace themselves and spend their reserve at the decisive moment. Tennis defines the importance of every point `[memory]`. Define the importance of every pitch, then measure how much extra speed a pitcher finds on the important ones, and how big his reserve is.
- **Why it might be true:** Starters do not throw every pitch at full effort. Some keep 2 miles an hour in hand and spend it with runners on. A pitcher with a large, well-spent reserve may fade less late, and a pitcher who is already at his ceiling in the second inning may have nothing left.
- **Compute:** `$PITCH 2023–2025`: pitch importance = spread of win-expectancy outcomes for that count and state, estimated from the league spread of `delta_home_win_exp` by (count, base-out, inning, `bat_score_diff`). Per pitcher: slope of fastball `release_speed` (minus his game mean) on importance; reserve = his 95th percentile fastball speed minus his median; today's spend = share of pitches above his 90th percentile so far.
- **Beats what:** Average and maximum fastball speed, and the lab's speed-today finding (T10), which treats all of today's pitches alike.
- **Test:** (a) Trait: slope year-to-year correlation above 0.4. (b) Value: at equal average speed, pitchers with steeper slopes allow less wOBA in high-importance spots than baseline; pass on 2025 after fitting on 2023–2024. (c) In-game: spending the reserve early (top-10% pitches in innings 1–2 with low importance) predicts a larger later speed drop and worse rest-of-outing wOBA; pass if the gap is at least 10 points with the interval above zero.
- **Kill if:** The slope is flat for nearly everyone (modern pitchers throw at full effort always), or reserve adds nothing beyond average speed.
- **Novelty (1–5):** 4. "He reached back for 99" is announcer talk; a measured budget and its payoff is not published `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That was 98. He has thrown four pitches that hard tonight, all with a runner in scoring position."

## OSP-17: The heat check
- **Idea:** Basketball players who make a few shots start taking harder ones, which hides any real hot hand `[memory]`. Test the baseball version: after a home run or two hard-hit balls, does the hitter swing at worse pitches, and do pitchers throw him fewer strikes?
- **Why it might be true:** The lab found hot streaks carry 1% of face value (T2). One reason may be that both sides react: the pitcher avoids the zone and the hitter expands. If so, there is a real, describable behaviour inside a dead forecast.
- **Compute:** `$PITCH 2023–2025`: for each plate appearance, the batter's earlier results that game (home run, or two balls at 100 miles an hour or more by `launch_speed`). Outcomes in the next plate appearance: zone rate seen, chase rate (swings outside the zone), `bat_speed`, each minus his norm against that pitcher type and count. Control: plate appearances after a hard-hit out against after a soft hit, to separate feeling hot from being pitched differently.
- **Beats what:** Streak callouts ("he is 5 for his last 8"), which the lab graded as describe-only.
- **Test:** League effect on zone rate and chase rate, interval above zero on 2023–2024 and again on 2025. Per-batter heat-check size: split-half reliability above 0.2. Pass for a callout: the league effect holds on 2026 at the pre-registered sign and at least half the size.
- **Kill if:** Neither side changes behaviour. Then streaks are dead for a simpler reason: there was never anything there.
- **Novelty (1–5):** 4. The basketball finding is well known; I have not seen it tested pitch by pitch in baseball with bat speed `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He homered last time up. Pitchers answer that with fewer strikes, and hitters chase more anyway."

## OSP-18: The meta tracker (patch notes for baseball) (meta)
- **Idea:** Esports analysts track every strategy's pick rate and win rate after each game update, and flag the ones that win a lot but are picked little `[memory]`. Do this for baseball tactics every season: every (pitch group, location zone, count, batter side) choice gets a pick rate and a run value. Under-picked winners are next year's trends.
- **Why it might be true:** The league does move toward what works: sweepers, high fastballs and fewer sinkers all spread over a few seasons `[memory]`. If the movement is predictable from last year's table, the machine can name the next trend before it has a name, and can score which clubs and pitchers move first.
- **Compute:** `$LAB unified_2023/24/25`: for about 400 cells, league usage share within the count and mean `dre`, opposition-adjusted. Flag cells in the top fifth of value and bottom half of usage. Per pitcher and per club: an "ahead of the meta" score = share of his pitches in flagged cells. Rerun each November; the table is its own idea generator, since each flagged cell is a testable claim.
- **Beats what:** Year-end "trends" articles, which describe after the fact; league-wide pitch-mix tables on Savant.
- **Test:** Cells flagged on 2023 must gain usage in 2024 and lose value, compared with unflagged cells; same for 2024→2025. Pass: usage change gap and value change gap both exclude zero (cell bootstrap) in both pairs. Then: pitchers high on the 2024 ahead-of-meta score beat their 2025 baseline forecast. 2025→2026 is the frozen judge.
- **Kill if:** Flagged cells show only regression to the mean (value falls, usage does not rise). Then the league does not chase these edges and the flags are noise.
- **Novelty (1–5):** 4. Borrowed whole from esports; I know of no standing public tracker that predicts next year's tactical shifts `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** No. It feeds season previews and player pages.

## OSP-19: The translation grammar (meta)
- **Idea:** Every idea in this file is one cell of a table: a method family from another sport, times a baseball unit, times who is rated. Write the table down and let the machine fill every cell, each year, and add new method families as other sports invent them.
- **Why it might be true:** The first pass's tournament generated 420 season statistics from baseball's own grammar and found nothing new. The method families here (ratings, on/off, expected-versus-actual, strokes gained, resources, importance, exploitability, volatility) are a different grammar, and they point at in-game units, where the first pass found room.
- **Compute:** Templates as small functions in the lab's `lib/`: `rating(entity_a, entity_b, score)`, `on_off(unit, presence)`, `gained(state_value, action)`, `resources(remaining, quality)`, `importance(outcome_spread)`. Units: pitch, swing, plate appearance, inning, outing, series. Entities: pitcher, batter, catcher, pitch type, pair, club, umpire. Sources: `$LAB unified_*`, `$WARDATA events`. Each filled cell goes through `harness.py` with its named competitor.
- **Beats what:** The lab's own P03 metric tournament as an idea source.
- **Test:** Generate at least 150 cells on 2023–2024, judge on 2025 with multiple-comparison correction. Pass: the share that survive is at least twice the chance rate, and at least three survivors are not within 0.8 correlation of any public statistic. Count and report every cell tried.
- **Kill if:** Survivors arrive at the chance rate, as in the first tournament. Then the grammar is no better than the old one and the hand-picked ideas are where the value is.
- **Novelty (1–5):** 4. A standing cross-sport analogy engine is new; each single template is not.
- **Feasibility (1–5):** 3. A week to build properly; each cell is cheap.
- **Callout?:** No.

## OSP-20: Exploitability against familiarity
- **Idea:** In poker a strategy's "exploitability" is how much the best possible counter-strategy would win against it. Compute it for each pitcher: how much would a hitter gain if he knew the pitcher's habits by count and previous pitch, and sat on the likeliest pitch? Then test whether exploitable pitchers are hurt most by hitters who know them best.
- **Why it might be true:** Being predictable costs nothing against a hitter who has not studied you, and the earlier study found predictability does not hurt overall (X5). The poker view says the cost should appear only when the opponent has the information: later times through the order, division rivals, the second start against a club in two weeks.
- **Compute:** `$LAB unified_*`: (1) league value of guessing right: `dre` on a pitch when it was the pitcher's most likely group for that count and previous pitch, against when it was not, by pitch group. (2) Per pitcher: his pitch-choice table by (count, previous group, batter side); exploitability = sum over situations of (probability of the likeliest pitch) × (league gain from sitting on it) minus the cost when wrong. (3) Familiarity = plate appearances that batter has had against him in the last 30 days and today.
- **Beats what:** Pitch-mix entropy (refuted as a results predictor, X5) and the flat league third-time-through penalty (T7).
- **Test:** Interaction: wOBA against baseline regressed on exploitability × familiarity. Pass: the most exploitable third of starters show a third-time penalty at least 8 points larger than the least exploitable third, interval above zero, fitted on 2023–2024 and checked on 2025. The lab found no personal third-time penalty (T8), so the prior is against; say so in the pre-registration.
- **Kill if:** No interaction. Then hitters do not use sequence habits at all, and the times-through-order penalty is about seeing the ball, not knowing the plan.
- **Novelty (1–5):** 5. Value-weighted exploitability, as opposed to entropy, crossed with opponent information, is new to me `[memory]`.
- **Feasibility (1–5):** 4.
- **Callout?:** Possibly. "Third time up. He throws a first-pitch fastball to left-handers 81% of the time, and this lineup has seen it."

## OSP-21: Pitch-call loss (the engine's verdict)
- **Idea:** Chess sites grade every move by how much worse it was than the engine's best move, and average it into an accuracy score `[memory]`. Grade every pitch call the same way: the expected value of the pitch chosen, against the best pitch this pitcher could have thrown to this hitter in this count.
- **Why it might be true:** Catcher game-calling is an acknowledged hole in public numbers, and the earlier study left an unexplained catcher gap on the last pitch of at-bats. An engine-style loss credits the call separately from the execution.
- **Compute:** `$LAB unified_*` and `$PITCH fielder_2`: build the value engine from OSP-01 ratings: expected `dre` of (pitcher's pitch group g) against (this batter's rating against g) in this count, with a usage penalty from OSP-13 so the engine does not say "always the best pitch". Loss per pitch = best available minus chosen. Average by pitcher, by catcher (`fielder_2`), and by pair, with pitcher and catcher separated by a hand-written ridge.
- **Beats what:** Catcher framing runs as the only public catcher-receiving value; catcher ERA as the naive game-calling number `[memory]`.
- **Test:** (a) Catcher loss follows catchers who change teams (correlation above 0.3 across the move, 2023–2025 movers). (b) Pitcher-seasons with lower loss beat their baseline; pass if the 2025 partial correlation with runs allowed, beyond strikeouts, walks and expected wOBA, excludes zero after fitting the engine on 2023–2024.
- **Kill if:** Loss does not follow catchers and does not predict runs. Then the engine is wrong more often than the catchers are, which is the likely outcome and worth knowing.
- **Novelty (1–5):** 4. Clubs have such engines `[memory]`; there is no public accuracy score for pitch calls.
- **Feasibility (1–5):** 2. Depends on OSP-01 and OSP-13 both working, and since 2026 many calls come from the dugout or the pitcher.
- **Callout?:** No.

## OSP-22: Hold after a break (the shutdown inning, truth-tested)
- **Idea:** In tennis, holding serve right after breaking is called consolidating, and commentators treat it as a sign of character. Baseball's version is the shutdown inning: a scoreless half-inning right after your own team scored. Test whether it is a pitcher trait at all.
- **Why it might be true:** It probably is not. The lab found clutch splits carry nothing (T3). But broadcasters cite shutdown innings constantly, so a measured verdict is a product: a describe-only label, with the number.
- **Compute:** `$WARDATA events/<year>.parquet` 1998–2025: half-innings that follow a half-inning in which the pitcher's team scored (`runs`, `batteam`, `pitteam`, `inning`, `top_bot`). Per pitcher-season: runs allowed in those innings minus his rate in all other innings, adjusted for the batters due by baseline.
- **Beats what:** The raw shutdown-inning percentage quoted on broadcasts `[memory]`.
- **Test:** Carry rate, as in the lab's P01: how much of a pitcher's past shutdown gap shows up in later seasons. Verdict "real" needs a carry above 10% with the interval above zero on 2016–2025 held out. I expect about 0.
- **Kill if:** Not applicable in the usual sense: a carry near zero is the expected, useful result. The idea fails only if the sample is too small to tell 0% from 10%.
- **Novelty (1–5):** 2. Momentum nulls are well trodden; this particular broadcast stat has, as far as I know, no public carry number `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes, as history only. "He has thrown a scoreless inning after his team scored 14 times in 17 tries. That is a nice record and it predicts nothing."

## OSP-23: Pitches gained (strokes gained for a start)
- **Idea:** Golf's strokes gained compares every shot with what the field needs from the same spot, then adds up by shot type `[memory]`. For a starter, the scarce thing is pitches. Compare each pitch with how many pitches the league needs to finish the plate appearance from that count against that kind of hitter, and add up by job: the first pitch, the middle, and the finish with two strikes.
- **Why it might be true:** Cricket separates a bowler's economy from his wicket-taking, and they are different skills `[memory]`. Baseball mostly folds them together. A pitcher can gain strikeouts and lose pitches doing it. Where in the at-bat he loses pitches says what to fix. The earlier study found a deep start saves little run value (S4), so the value here is explanation and depth of outing, not runs.
- **Compute:** `$LAB unified_*`: league table of expected pitches remaining in the plate appearance by (count, batter contact-rate band). Pitches gained on a pitch = expected remaining before, minus one, minus expected remaining after (zero after if the plate appearance ended). Sum by job: 0–0 pitch, non-two-strike counts, two-strike counts. A parallel table in outs gives economy.
- **Beats what:** Pitches per plate appearance and pitches per inning, which give the total and not where it came from; the lab's B1 (getting to two strikes against finishing), which is in outcomes, not pitches.
- **Test:** (a) The three parts are separate traits: each has year-to-year correlation above 0.4 and pairwise correlations under 0.5. (b) They predict next-season batters faced per start better than last season's pitches per plate appearance; pass if the error drops with the interval above zero on 2024→2025.
- **Kill if:** The three parts collapse into strikeout rate and walk rate (above 0.85 explained), as the count battle mostly did (S5).
- **Novelty (1–5):** 3. Close cousins exist (S3 pitches drained, B1). The strokes-gained bookkeeping by job, in pitches, is new.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has gained nine pitches on the league through five innings, all of them on the first pitch."

## OSP-24: Course fit (park fit from the shape of his contact)
- **Idea:** Golf forecasters found that a player's skill profile fits some courses better than others, beyond his overall level `[memory]`. Compute each hitter's fit to each park from where and how he hits the ball, not from his split there, and test it on players who change teams.
- **Why it might be true:** The lab found personal home and away splits vanish (T4), because a split is a tiny noisy sample. But a pulled-fly-ball hitter and a short porch is physics. Laying a hitter's whole batted-ball record over a park's league outcome map uses thousands of balls, not 250 plate appearances.
- **Compute:** `$PITCH 2023–2025`: per park (`home_team`), league outcome map: mean `woba_value` by (spray angle from `hc_x`, `hc_y`; `launch_speed` band; `launch_angle` band; batter side), smoothed. Per hitter: his ball distribution from games in other parks, run through each park's map. Fit = his expected wOBA on contact in park P minus in the average park, minus the plain park factor.
- **Beats what:** Single-number park factors (FanGraphs, Savant) and Savant's expected home runs by park, which covers home runs only `[memory]`.
- **Test:** Hitters who changed home park between seasons, 2023→2024 and 2024→2025: does predicted fit explain the change in home wOBA on contact beyond the park factor? Pass: slope above 0.5 with a player-bootstrap interval above zero, pooled. Then 2025→2026 movers.
- **Kill if:** Slope near zero: beyond the generic park factor, fit is too small to see in one home season.
- **Novelty (1–5):** 2. Expected home runs by park exists; all-contact fit judged on movers is a modest extension.
- **Feasibility (1–5):** 4. Few movers per year, so power is limited.
- **Callout?:** Yes. "His fly balls go to right-centre. This park takes away four home runs a year from that swing."

## OSP-25: The luck meter (hockey's PDO, calibrated)
- **Idea:** Hockey adds a team's shooting percentage and save percentage into one number, PDO, which drifts back to 100 and so works as a luck meter `[memory]`. Build one for pitchers and one for hitters from the layers of expected-versus-actual, and calibrate it against what actually came back in the past.
- **Why it might be true:** Luck has several layers: balls in play that fell, fly balls that left, runners stranded, sequencing. Public numbers handle them one at a time. A single meter fitted to predict the size of the give-back, not just its direction, is a forecast a fan can hear.
- **Compute:** `$LAB unified_*` and `$WARDATA events`: for a pitcher to date: (wOBA minus expected wOBA on contact) from `woba`, `xwoba`; strand luck = runs allowed minus runs implied by his events in neutral order (`dre`, `re_pre`); blunder survival from OSP-11. Weights fitted on first half → second half, 2023–2024. Scale to 100.
- **Beats what:** ERA minus FIP and ERA minus expected ERA as the public regression flags `[memory]`.
- **Test:** First-half meter against second-half change in runs allowed per nine, 2025, after fitting on 2023–2024 (and Retrosheet-only layers on 2010–2022). Pass: lower error than ERA minus expected ERA in a head-to-head, interval above zero. Then 2026 halves.
- **Kill if:** It cannot beat ERA minus expected ERA. Likely, since that already holds most of the signal; then keep the public number and drop this.
- **Novelty (1–5):** 2. A repackaging with one new layer (blunder survival) and honest calibration.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "His luck meter reads 106. Pitchers at 106 in June have given back about half a run per nine by September."

## OSP-26: Pressing (does pitching inside actually move him?)
- **Idea:** Soccer measures pressing by what it forces the other side to do, not by how hard players run `[memory]`. Baseball's press is the inside pitch. With bat tracking we can measure whether it works on the body: after a pitch in on the hands, does the hitter's contact point on the next pitch shift away from the plate or deeper, and by how much for each hitter?
- **Why it might be true:** "Pitch him in to get him out away" is as old as the game and has only been tested through outcomes. Bat tracking records where the bat met the ball relative to the hitter's body. If hitters give ground, it will show there first, and some hitters will give more than others.
- **Compute:** `$PITCH 2024/2025`: press = previous pitch in the same plate appearance with `plate_x` inside the batter-side edge by 3 inches or more and above the belt. Outcome on the next swing: `intercept_ball_minus_batter_pos_x_inches` and `_y_inches`, `bat_speed`, each minus the batter's norm for that pitch group and location cell; plus whiff and `delta_run_exp` on outer-third pitches. Control: next pitch after a non-inside ball in the same count.
- **Beats what:** Sequencing run values from outcomes alone; "inside pitch percentage" as a pitcher stat.
- **Test:** (a) League: contact point shifts after a press, interval above zero on 2024 and again on 2025. (b) Hitter trait: per-batter shift has split-half reliability above 0.25. (c) Value: outer-third pitches after a press have lower `delta_run_exp` for the batter than after the control, and more so against hitters with large shifts; pass if the interaction excludes zero on 2025 after defining groups on 2024.
- **Kill if:** No shift in the contact point. Then major-league hitters do not give ground, and the old advice works, if it works, some other way.
- **Novelty (1–5):** 5. The question is ancient; measuring the hitter's physical response pitch to pitch was not possible before bat tracking, and I have not seen it done `[memory]`.
- **Feasibility (1–5):** 4. Two full seasons; inside-then-outside pairs with a swing are perhaps 15,000 a year.
- **Callout?:** Yes. "That one was in on his hands. After a pitch there he meets the next one 2 inches deeper, and pitchers know it."

---

## My top 5

1. **OSP-03, the volatility atlas.** It turns the first pass's hand-found lesson (today matters for some skills and not others) into a map of every skill, and it tells the machine where to look each year.
2. **OSP-15, tilt.** Luck gives a clean trigger, the test is cheap, and either answer is a callout a fan has never heard with a number attached.
3. **OSP-06, false-shot rate.** It is the most direct upgrade to the lab's one confirmed live signal, by tripling the sample behind "is he missing bats today".
4. **OSP-10, the market's rating of a hitter.** If pitchers' behaviour leads a hitter's results, we get a forecast from information no public stat uses; if not, we learn the league prices hitters off public numbers.
5. **OSP-05, bullpen resources.** It changes the one number every fan already watches, the win chance, using data we hold for 28 seasons, and it has a hard, public competitor to beat.

Next in line: OSP-26 (pressing) and OSP-16 (reaching back), both new, both cheap, both live callouts if they hold.
