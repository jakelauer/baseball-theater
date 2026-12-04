# Ideation: the information-theory lens (INF)

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## How to read this

Twenty-six ideas. All of them treat baseball as a flow of information: who knows what, when, and how much.

A few terms, defined once.

- **Bit.** The unit of information. One bit is the answer to one fair yes-or-no question.
- **Entropy.** How uncertain something is, in bits. A pitcher who throws two pitches half the time each has one bit of entropy per pitch.
- **Surprise** (or surprisal). How unexpected one event was: minus the base-two log of its probability. A 1-in-8 event is 3 bits of surprise.
- **Mutual information.** How many bits knowing one thing tells you about another. Zero means they are unrelated.
- **KL divergence.** How wrong one set of expectations is when the truth follows another, in bits.
- **Compression.** A sequence with patterns can be written shorter. How much shorter measures how much pattern there is.

Data names follow `COMMON.md`: `$WARDATA`, `$PITCH`, `$LAB`.

Things I checked on 2025 rows before writing recipes:

- `$PITCH` has `arm_angle` (99% filled), `bat_speed` (46% of pitches, which is nearly all swings), and the swing-timing columns `intercept_ball_minus_batter_pos_x_inches` and `..._y_inches`.
- `$PITCH` columns `umpire`, `sv_id` and the time-of-pitch columns are empty. So there is **no pitch clock or tempo data**, and umpire names must come from Retrosheet (`umphome` in `$WARDATA/retrosheet/<year>plays.zip`), joined to Statcast games by date, home team and game number.
- Retrosheet `pitches` strings carry pickoff throws and step-offs, 1998 to 2025.
- `$LAB/unified_<year>.parquet` has 35 columns: pitch type, location, speed, bat speed, swing length, but **not** release point, arm angle or swing timing. I have not opened the 2026 file. If it has the same 35 columns, ideas that need release point or swing timing cannot be judged on 2026 from it. Each such idea says so and names a fallback judge.

What the earlier studies already killed, and how these ideas differ:

- X5 in the value-discovery ledger: "unpredictable pitchers beat their stuff" was refuted. The trait repeats at 0.85 but predicts results at r 0.02. [read: /home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/IDEAS.md]
- X6: tunnelling, leaning refuted. [read: same file]
- So no idea below claims that season-long pitch-mix entropy is a pitcher skill. The sequencing ideas here ask different questions: what the batter's body shows (INF-25), which batters gain from guessing (INF-05), what changes inside one game (INF-09, INF-18), and what the lineup has been shown so far (INF-03, INF-23).

---

## INF-01: The truth meter (bits per stat line)
- **Idea:** For any stat line on screen, say how many bits it carries about the player's true level. "He is hitting .340 over 60 plate appearances" becomes "that line is 0.15 bits of signal; a full season is about 1.2".
- **Why it might be true:** Every stat is true talent plus luck. The share that is talent grows with sample size at a known rate that differs by stat. Mutual information between the observed line and the true level puts every stat and every sample size on one scale.
- **Compute:** `$LAB/retro_pa_residuals.parquet` (`batter`, `pitcher`, `date`, `woba`, `k`) and `$WARDATA/events/<year>.parquet` (`single`, `double`, `triple`, `hr`, `walk`, `k`, `bip`). For each stat and each sample size N (10, 25, 50, 100, 200, 400, 600 plate appearances): draw two non-overlapping samples of N from the same player-season, get the split-half correlation r, turn it into reliability R = 2r/(1+r), then bits = −0.5 × log2(1 − R). Repeat for pitch-level stats from `$LAB/unified_2023..25` (whiff per swing, chase rate, `bat_speed`, `ls` for exit velocity). Output a table: stat × N → bits, and an interval for the true level.
- **Beats what:** "Stabilisation points" as published by FanGraphs and Baseball Prospectus (one sample size per stat where reliability hits 0.5) [memory]. Those give one threshold; this gives a continuous meter in one unit across all stats.
- **Test:** Build on 1998–2025. On 2026, for every player-stat line at the end of May, form the 80% interval the meter implies for his June-to-September value. Pass: the interval covers the truth between 76% and 84% of the time for each of at least 8 of 10 stats, and beats intervals built from a stabilisation-point rule on interval score.
- **Kill if:** Coverage is outside 70–90% for most stats, or the meter's ranking of stats by bits is the same as the well-known stabilisation ordering with no better calibration (then it is a relabel).
- **Novelty (1–5):** 3. Reliability by sample size is old [memory]. A single bits scale shown live beside every stat line, calibrated on an unseen season, I have not seen [memory].
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He's hitting .340 this month. Truth meter: one tenth of a bit. That number tells you almost nothing yet. His bat speed over the same span: nine tenths of a bit. Believe that one."

## INF-02: Learn rate (decision information gained per pitch seen)
- **Idea:** Measure how fast each hitter's swing decisions improve as he sees more pitches from today's pitcher. A hitter's "learn rate" is the gain in decision quality, in bits, per ten pitches seen.
- **Why it might be true:** The third-time-through penalty is real (T7 in the ledger). The usual story is that hitters learn the pitcher. If so, the learning should show first in decisions (swing at strikes, take balls), it should scale with pitches seen rather than with trips to the plate, and some hitters should be better at it.
- **Compute:** `$LAB/unified_2023..25`: `batter`, `pitcher`, `game_pk`, `at_bat`, `pitch_n`, `px`, `pz`, `sz_top`, `sz_bot`, `last` (pitch result), `ptype`. For each pitch, the running count of pitches this batter has seen from this pitcher today. Decision = swing or take. Truth = in zone or not. Decision information = mutual information between decision and truth, computed within bins of pitches seen (0–3, 4–7, 8–11, 12+), per batter-season, with a shuffle correction for small samples. Learn rate = slope across bins. Also a league curve.
- **Beats what:** Times through the order as a step function (T7), the standard public treatment [memory]. And chase rate (Savant) as the measure of plate discipline.
- **Test:** (a) League: decision information rises with pitches seen after controlling for look number, count and pitcher fatigue (pitch count). Pass: slope above zero with a bootstrap-by-game interval excluding zero on 2025, built on 2023–24. (b) Player: split-half reliability of learn rate at least 0.3. (c) On 2026: hitters in the top third of learn rate (from 2023–25) have a larger third-look gain in wOBA residual than the bottom third, gap above zero.
- **Kill if:** Decision information is flat in pitches seen once look number is controlled (then the penalty is pitcher fatigue or something else), or the player trait has reliability under 0.15. Note T8 found no pitcher-specific third-time penalty; a null here on the batter side would close the lane.
- **Novelty (1–5):** 4. Studies of the penalty by pitches seen exist [memory]; a per-hitter learning rate in decision bits I have not seen.
- **Feasibility (1–5):** 4. Needs care with small bins; pooled seasons help.
- **Callout?:** Yes. "This is his ninth pitch from Skubal tonight. League hitters decide about eight percent better by now. He is one of the fastest learners in the game."

## INF-03: Revealed arsenal (how much of himself the pitcher has shown this lineup)
- **Idea:** Track, pitch by pitch, what fraction of a pitcher's full repertoire the current batter has actually seen today. The remaining "unrevealed bits" should predict how well the pitcher does the next time through.
- **Why it might be true:** A hitter builds his picture of the pitcher from pitches seen. A pitcher who shows fastball-slider the first time and holds back the changeup still has a surprise in hand. The third-time penalty should be smaller when unrevealed information is larger.
- **Compute:** `$LAB/unified_2023..25`: `pitcher`, `batter`, `game_pk`, `at_bat`, `ptype`, `px`, `pz`, `stand`. Pitcher's season distribution over cells (pitch type × 3×3 location × batter hand), from earlier days only (`lib/harness.py` `prior_cum`). For each batter at the start of each plate appearance: the distribution of cells he has seen today. Unrevealed bits = KL divergence from the pitcher's full distribution to the seen distribution (smoothed). Team version: what the whole lineup has seen.
- **Beats what:** Look number (T7) and "number of pitches over 15% usage" (H4 in the ledger, proposed, untested). FanGraphs pitch mix tables [memory].
- **Test:** Outcome is the wOBA residual (`pa_baseline.py`) in looks 2 and 3. Pass: within a look number, plate appearances in the top third of unrevealed bits beat the bottom third by at least 8 points of wOBA for the pitcher on 2025 (built on 2023–24), interval excluding zero, and again on 2026.
- **Kill if:** Nothing beyond look number. Or the effect is explained by pitcher quality (good pitchers have more pitches), which a within-pitcher comparison would show.
- **Novelty (1–5):** 4. "Holding back a pitch" is folk wisdom [memory]; an exposure ledger per batter in bits is new to me.
- **Feasibility (1–5):** 4. Judged on 2026 from the unified file if its columns match 2025.
- **Callout?:** Yes. "Second time up, and he has not seen the changeup yet. Forty percent of this pitcher's arsenal is still hidden from him."

## INF-04: The release tell (bits leaked before the ball leaves the hand)
- **Idea:** For each pitcher, measure how well his pitch type can be guessed from release point alone. The leak, in bits, should cost him on off-speed pitches. A game-day version flags a pitcher whose slider is coming from a different slot tonight.
- **Why it might be true:** Hitters pick up the ball at release. If the curveball comes from two inches higher, that is information before the pitch moves. This differs from tunnelling (X6, about flight paths): it is about the hand.
- **Compute:** `$PITCH` 2023–25: `pitcher`, `game_pk`, `pitch_type`, `release_pos_x`, `release_pos_z`, `release_extension`, `arm_angle`. Per pitcher-season: fit a simple Gaussian classifier (mean and covariance per pitch type; write it in numpy) on odd games, score on even games. Leak = entropy of his pitch mix minus the cross-entropy of the classifier, in bits per pitch. Game-day leak: same, using only that game against his season model.
- **Beats what:** Savant's release point charts (visual only) and public "release consistency" measures, which score spread, not separability by pitch type [memory]. For outcomes: pitch-model grades such as Stuff+ (FanGraphs) [memory], approximated here by pitch type, speed and movement.
- **Test:** (a) Reliability: odd/even game r at least 0.6. (b) Within pitcher, his off-speed pitches in his high-leak games get fewer whiffs per swing and more `xwoba` on contact than in his low-leak games. Pass: gap interval excludes zero on 2025 after building on 2023–24. (c) Across pitchers, leak adds to whiff rate on breaking pitches beyond speed and movement, partial r at least 0.1.
- **Kill if:** Leak is reliable but unrelated to outcomes, like X5. That is the likely failure and would be reported as "hitters cannot use the tell".
- **Novelty (1–5):** 3. Release-point separation has been written about by analysts [memory]; a held-out bits measure with a within-pitcher game-day test is less common.
- **Feasibility (1–5):** 4 to build. **2026 judging is doubtful**: release columns are not in the unified file. Fallback judge: 2025 as the held-out season, which is weaker and must be labelled so.
- **Callout?:** Yes. "His curveball is leaving his hand three inches higher than his fastball tonight. That is twice his usual tell."

## INF-05: Guess hitters and react hitters (what a hitter gains from an expected pitch)
- **Idea:** Split every pitch by how expected it was, given the pitcher's habits in that count. A hitter's "guess gain" is how much better he does on expected pitches than on surprising ones. Some hitters should live on guessing; others should be immune.
- **Why it might be true:** X5 found that surprise does not help pitchers on average. An average of zero can hide two kinds of hitter. A guess hitter sits on a pitch and punishes it, and is helpless when wrong. A react hitter is the same either way. The pitcher's best plan differs against each.
- **Compute:** `$LAB/unified_2023..25`. Expected-pitch model: pitcher's own earlier-days frequency of `grp` (pitch group) given `balls`, `strikes`, `stand`, and previous pitch group, smoothed toward his overall mix. Surprisal per pitch = −log2 of that probability. Per batter-season: mean `dre` (run value) and swing/whiff outcomes on the least surprising third minus the most surprising third, with pitch quality controls (speed, location bin, pitch group). Guess gain = that gap.
- **Beats what:** X5's league-level null, and public batter splits by pitch type (Savant run value by pitch type) [memory].
- **Test:** (a) Is the spread of guess gain across hitters wider than chance? Compare the observed variance with a shuffle of surprisal within pitcher-count. (b) Split-half reliability at least 0.25. (c) On 2026: hitters labelled guess hitters from 2023–25 show a positive gap again; pass if the 2026 gap for the top quintile exceeds the bottom quintile with interval excluding zero.
- **Kill if:** Variance across hitters equals the shuffle variance. Then surprise is noise for everyone, and the lane is closed for good.
- **Novelty (1–5):** 4. "Guess hitter" is a scouting term [memory]; I know of no public measure of it.
- **Feasibility (1–5):** 4. One pass over 2.1 million pitches.
- **Callout?:** Yes. "He is the biggest guess hitter in the league. When he gets the pitch the count says is coming, he slugs like an MVP. When he doesn't, like a backup catcher."

## INF-06: Shock value (the night's most improbable performances, in bits)
- **Idea:** Score every player-game by total surprise: the sum, over his plate appearances, of how unexpected each result was for that matchup. A describing stat, labelled as such, that finds the truly rare nights.
- **Why it might be true:** It is true by construction if the baseline probabilities are honest. The work is proving they are. Three hits for a .330 hitter against a bad pitcher is less news than three hits for a .200 hitter against an ace.
- **Compute:** `$WARDATA/events/<year>.parquet` outcomes (`single`, `double`, `triple`, `hr`, `walk`, `k`, `hbp`, other out) with a multinomial baseline per plate appearance from batter and pitcher prior rates, hand and park (extend `lib/pa_baseline.py`, which gives wOBA, to outcome probabilities using earlier days only). Surprise = −log2 p(outcome). Shock value = sum over the game minus the expected sum (the entropy), so an ordinary night scores zero.
- **Beats what:** Game Score (Bill James) and single-game win probability added [memory]. Those measure how good; this measures how unlikely for him.
- **Test:** Calibration, not prediction. On 2025 (model built on 1998–2024) and then 2026: mean surprise per plate appearance must equal the model's entropy within 1%, and the share of player-games above the modelled 99th percentile must be between 0.8% and 1.2%. Also confirm next-game carry is zero (it should be: this is a Describe fact, in the trust-label sense of P04).
- **Kill if:** Calibration fails (the "1-in-500 night" happens 1 in 150), or the leaderboard is just the home run leaderboard.
- **Novelty (1–5):** 3. Surprise-based "unlikeliest games" pieces exist [memory]; a calibrated, matchup-aware version is uncommon.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That is a nine-bit night for him: about one game in five hundred. The least likely performance in the majors this week."

## INF-07: Umpire channel capacity
- **Idea:** Treat the home plate umpire as a noisy channel. The true pitch location goes in, a call comes out. Score each umpire by how many bits of the truth get through, per called pitch.
- **Why it might be true:** Accuracy percentage depends on how many easy pitches an umpire happens to see. Mutual information between truth and call, computed against a fixed standard mix of pitch locations, does not. It also separates two kinds of bad: random (noisy) and consistent-but-shifted (a different zone, which pitchers can learn).
- **Compute:** `$PITCH` 2023–25 called pitches (`description` in ball, called_strike): `plate_x`, `plate_z`, `sz_top`, `sz_bot`, `game_pk`, `stand`, `balls`, `strikes`. Umpire from Retrosheet `umphome` joined on date, home team, game number. Per umpire: fit his own strike probability surface (a smooth grid by batter hand). Capacity = mutual information between rulebook zone truth and his call, reweighted to the league mix of locations. Consistency = one minus the entropy of his call given location (how predictable he is, right or wrong).
- **Beats what:** Umpire accuracy percentage and "consistency" as published by Umpire Scorecards [memory].
- **Test:** (a) Year-to-year r of capacity versus accuracy percentage, 2023→2024→2025; pass if capacity is at least 0.05 higher in both pairs. The earlier study found umpire zones repeat at 0.60 [read: poc/analytics/LEDGER.md J1]. (b) Games with high-consistency, shifted-zone umpires show pitchers adapting: called-strike rate on his "extra" zone rises through the game. Pass: positive trend, interval excluding zero.
- **Kill if:** Capacity ranks umpires the same as accuracy (rank correlation above 0.95) and repeats no better.
- **Novelty (1–5):** 4. I know of no public umpire measure in bits [memory].
- **Feasibility (1–5):** 3. The game join must be built and checked. 2026 has the ABS challenge system, which changes behaviour; judging on 2026 needs umpire names from the locked statsapi folder, not checked.
- **Callout?:** Yes. "Tonight's plate umpire passes more of the true zone through than all but three others. His misses are consistent: the low strike, all night."

## INF-08: The umpire's side channel (what a call tells you that it shouldn't)
- **Idea:** Given exactly where the pitch was, a call should carry no information about the count, the score, the batter's side, the home team, the catcher's reputation or the previous call. Measure how many bits it does carry, per umpire.
- **Why it might be true:** Known league-wide biases: the zone shrinks at 0–2 and grows at 3–0, and calls lean against repeating [memory]. Summing all such leaks into one number per umpire gives a single fairness measure, and shows which leak is his.
- **Compute:** Same data and join as INF-07, plus `home_score`, `away_score`, `inning_topbot`, `fielder_2`, and the previous call in the plate appearance. Per umpire: conditional mutual information between call and each context variable given location bin, estimated as the gain in log-likelihood (bits per call) when the variable is added to a location-only logistic model (write the Newton steps in numpy), scored on held-out games.
- **Beats what:** Umpire Scorecards' "favor" (runs toward one team per game) [memory].
- **Test:** (a) Split-half reliability of total leaked bits per umpire at least 0.4. (b) Year to year, the largest leak for an umpire in 2023–24 is still above league average for him in 2025. Pass: at least 60% of umpires keep the sign.
- **Kill if:** Leaks are league-wide only, with no reliable umpire-level differences. That is still a publishable league fact, but not a player-style measure.
- **Novelty (1–5):** 4. The individual biases are documented [memory]; one conditional-information total per umpire is new to me.
- **Feasibility (1–5):** 3. Same join as INF-07; held-out log-likelihood needs enough called pitches per umpire (about 4,000 a season, fine).
- **Callout?:** No, not live. It fits an umpire card, worded with care: it describes calls, not intent.

## INF-09: Pattern lock (a pitcher's sequence getting more compressible during a game)
- **Idea:** Watch how compressible a pitcher's pitch sequence is as the game goes on, compared with his own norm. A pitcher who falls into a loop (fastball, slider, fastball, slider) may be losing feel for a pitch, and hitters may catch on.
- **Why it might be true:** A pitcher drops pitches he cannot command today. The remaining sequence has less entropy. X5 says low entropy does not hurt as a season trait. But a drop within a game is a sign about today, and today's signs are what held up on 2026 (T10, T12).
- **Compute:** `$LAB/unified_2023..25` (`pitcher`, `game_pk`, `at_bat`, `pitch_n`, `grp`, `balls`, `strikes`); 1998–2025 backup from the Retrosheet `pitches` string has no pitch types, so Statcast only. Per start: entropy rate of the pitch-group sequence over a sliding window of 25 pitches, conditional on count class, minus the same from his earlier starts. Also "dropped pitch": a pitch group over 12% of his season mix thrown zero times in the last 25.
- **Beats what:** Pitch count and times through the order as the public signs of a fading starter [memory]; and the lab's own strikeouts-so-far signal (T12).
- **Test:** Outcome is rest-of-outing wOBA residual. Pass: after controlling for batters faced, look number and strikeouts-versus-norm so far (T12), the top-versus-bottom-third gap on pattern lock is at least 8 points on 2025 (built on 2023–24), then again on 2026.
- **Kill if:** No gap beyond T12. Or the gap reverses (pitchers narrow to what is working, and it works).
- **Novelty (1–5):** 4. In-game entropy drift as a fatigue or feel sign is new to me [memory].
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He has not thrown a changeup since the second inning. When he drops a pitch like this, the rest of his outing runs fifteen points worse."

## INF-10: The compressible hitter (how rule-bound his swing decisions are)
- **Idea:** How well can you predict whether a hitter swings, knowing only the count and where the pitch is? Low leftover entropy means he follows a strict plan. Measure whether pitchers exploit the predictable ones.
- **Why it might be true:** A hitter who never swings at the first pitch is giving away a strike. A hitter who always chases low at two strikes is giving away an out. Chase rate captures one slice; the full predictability of his decisions captures all of them, including being too passive.
- **Compute:** `$LAB/unified_2023..25`: swing or take from `last`; `px`, `pz` scaled to his zone (`sz_top`, `sz_bot`); `balls`, `strikes`. Per batter-season: conditional entropy of swing given a 5×5 location grid × count class, shuffle-corrected, built on odd games and scored on even. Then the pitcher side: for each batter, how far pitchers' location choices against him depart from their own norm, in the direction that his rules make cheap (for example first-pitch zone rate against first-pitch takers).
- **Beats what:** Chase rate and zone-swing rate (Savant), and decision-value measures such as SEAGER (Robert Orr, Baseball Prospectus) [memory].
- **Test:** (a) Reliability at least 0.5. (b) Year to year: a hitter whose entropy changes from season A to B sees his walk and strikeout rates change beyond what chase-rate change explains; partial r at least 0.1 across 2023→24 and 2024→25, then 2025→26. (c) Pitchers attack predictable hitters: first-pitch zone rate rises with first-pitch take predictability, slope interval above zero.
- **Kill if:** Entropy is just chase rate and swing rate recombined (R² above 0.9 from those two).
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has taken the first pitch ninety-four percent of the time. Pitchers know: he sees more first-pitch strikes than anyone."

## INF-11: Who is calling this game? (bits the catcher adds to the pitch call)
- **Idea:** Given the pitcher, count and batter side, how much does knowing the catcher tell you about the next pitch? That is the catcher's influence on the call, in bits. Then ask whether more influence, or a particular style, changes strikeouts.
- **Why it might be true:** The same pitcher throws a different mix to different catchers. With PitchCom some pitchers call their own games, so influence will vary a lot. The ledger's D3 suspects game-calling: 71% of a mover gap on the last pitch was unexplained.
- **Compute:** `$PITCH` 2023–25: `pitcher`, `fielder_2`, `pitch_type`, `balls`, `strikes`, `stand`, `game_pk`. For each pitcher with two or more catchers of 300+ pitches each: mutual information between catcher and pitch type given count class and batter side, minus the same with catcher labels shuffled across that pitcher's games (games, not pitches, to respect opponent effects). Catcher influence = pitch-weighted mean over his pitchers. Style = direction: more two-strike breaking balls, more first-pitch fastballs.
- **Beats what:** Catcher framing runs (Savant, Baseball Prospectus), the only widely published catcher-receiving measure; and Baseball Prospectus's past game-calling work [memory].
- **Test:** (a) Excess information above shuffle is positive for the league and reliable by catcher (split-half at least 0.4). (b) Movers: a pitcher's two-strike strikeout rate changes in the direction the new catcher's style predicts. Pass: slope above zero on catcher changes inside 2025 and into 2026.
- **Kill if:** Excess over the game-shuffled baseline is zero, meaning pitchers throw their own game whoever catches.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Needs `fielder_2`, which the unified file lacks; 2026 judging depends on the locked feed having the catcher.
- **Callout?:** Yes. "With this catcher behind the plate, he throws his curveball twice as often with two strikes. No other battery in the league changes that much."

## INF-12: Effective arsenal size (perplexity instead of counting pitches)
- **Idea:** Replace "he has four pitches" with the effective number of distinct things a hitter must be ready for: two to the power of the entropy of his joint distribution over pitch type and location, by count. A pitcher with four pitches that each go to one spot may be effectively a two-and-a-half pitch pitcher.
- **Why it might be true:** A slider that is always low and away adds less uncertainty than one thrown to three spots. What wears out over a game is the hitter's uncertainty, so effective size should predict who survives a third look and which relievers can start.
- **Compute:** `$LAB/unified_2023..25`: `pitcher`, `ptype`, `px`, `pz`, `stand`, `balls`, `strikes`. Per pitcher-season and batter side: entropy of (pitch type × 3×3 zone-relative location) averaged over count classes, bias-corrected (Miller–Madow). Effective size = 2^entropy. Also the conditional version: entropy of location given type.
- **Beats what:** Count of pitches above a usage threshold (ledger H4), and pitch-mix entropy alone, which is what X5 tested.
- **Test:** Not overall results (X5 says no). The claim is narrow: the third-look penalty. Pass: on 2025, pitchers in the top third of effective size (from earlier days) have a third-look wOBA residual at least 8 points better than the bottom third, within-pitcher-quality controls, interval excluding zero; repeat on 2026. Second test: relievers moved to starting, 2023–26: effective size predicts their starter results beyond their relief results.
- **Kill if:** No difference in third-look penalty. T8 found no pitcher-specific penalty at all, so the prior is discouraging; say so.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He lists five pitches, but hitters only have to cover about two and a half things. That is why the third time through has hurt him."

## INF-13: Spray entropy (how predictable a hitter is to the fielders)
- **Idea:** Measure how concentrated each hitter's batted balls are in direction and launch angle together. Low entropy means fielders can stand where the ball will be. That should cost him hits that expected-stat models, which ignore direction, still credit.
- **Why it might be true:** Savant's expected batting average uses exit velocity and launch angle (and sprint speed), not direction [memory]. Positioning uses direction. So a hitter's hits minus expected hits should lean negative for predictable hitters, less so after the 2023 shift limits.
- **Compute:** `$PITCH` 2023–25 balls in play: `batter`, `hc_x`, `hc_y` (spray angle from these), `launch_angle`, `launch_speed`, `estimated_ba_using_speedangle`, `events`, `if_fielding_alignment`. Per batter-season: entropy of the joint distribution of spray angle (10 bins) × launch-angle class (ground, line, fly), ground balls and air balls separately. Older seasons: Retrosheet `loc` for a coarser version back to 1998 where filled.
- **Beats what:** Pull percentage (FanGraphs) and Savant expected batting average [memory].
- **Test:** Next-season (hits minus expected hits) per ball in play. Pass: spray entropy from season A predicts the season B gap with partial r at least 0.1 beyond pull rate and sprint speed, on 2023→24, 2024→25 and then 2025→26.
- **Kill if:** Pull rate alone does as well, or the sign flips between pairs.
- **Novelty (1–5):** 2 to 3. Spray-aware expected stats have been built by analysts [memory]. The entropy framing and the post-shift test are the new parts.
- **Feasibility (1–5):** 4 (2026 needs `hc_x`, `hc_y`, which the unified file has).
- **Callout?:** No. Player card: "The defence knows where he hits it better than for any other regular."

## INF-14: Every callout in one unit (millibits per plate appearance)
- **Idea:** Meta. Put every fact the site could say on one scale: how much does knowing this fact improve the forecast of the next plate appearance, in thousandths of a bit? The trust label follows from the number.
- **Why it might be true:** P01 measured "carry" for a handful of fact kinds, each with its own test. Information gain is the common currency: it is the drop in log loss when the fact is added to the baseline. It lets a platoon split be compared with a velocity dip, a third look, or the umpire.
- **Compute:** `$LAB/retro_pa_residuals.parquet` plus the multinomial baseline from INF-06. For each fact kind (batter-versus-pitcher history, streaks, platoon, look number, velocity today, strikeouts today, umpire, park, and every surviving idea in this file): fit one small logistic adjustment on earlier seasons, score the log-loss change on the held-out season, in bits per plate appearance, with a bootstrap over games. Rank them. Charge each fact for how often it applies (bits per plate appearance where shown, and bits per game overall).
- **Beats what:** P01's carry rate (the lab's own) and, outside, nothing I know of: public sites do not score their own facts [memory].
- **Test:** The ranking built on 1998–2025 must hold on 2026: rank correlation of fact kinds at least 0.7, and every fact labelled "Expect" has a positive gain with interval above zero. Several fact kinds were already judged on 2026 in P01, so for those this is a restatement, not a fresh test; fresh for any new fact kinds only.
- **Kill if:** The log-loss differences are too small to rank (all intervals overlap). Then carry rate stays.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** Indirectly: it decides which callouts air. "Of everything we could tell you about this at-bat, the one fact that matters is his velocity: down two miles an hour."

## INF-15: The compression tournament (a stat is real if it shortens the season)
- **Idea:** Meta. Each season, let the machine propose measures, and keep one only if it makes the record of what actually happened shorter to write down, after paying for the cost of describing the measure itself.
- **Why it might be true:** This is the minimum description length rule: the best explanation is the one that gives the shortest total message, model plus data. It builds the multiple-comparison penalty in. A measure picked from 10,000 candidates costs about 13 bits just to name; one with three tuned thresholds costs more. P03's tournament tested 420 measures with p-values and found nothing; this scores in-game measures against pitch-by-pitch outcomes, where there is far more data per measure.
- **Compute:** Baseline code: the per-pitch and per-plate-appearance outcome model (INF-06) on `$LAB/unified_2023..25` and `retro_pa_residuals`. Candidate generator: grammar over columns (windowed means, own-norm deviations, entropies, KL divergences between "today" and "norm") × context (count, look, hand). Score: bits saved on a held-out half-season minus log2(number of candidates) minus bits for each tuned constant. Keep the top few with positive net saving; pre-register them for the unseen season.
- **Beats what:** P03's p-value tournament with Benjamini–Hochberg correction (the lab's own best alternative); outside, nothing public is comparable [memory].
- **Test:** Run it blind on 2023–24 with 2025 held out. Pass: it rediscovers the known true facts (third look, velocity today, strikeouts today) with positive net bits, gives negative net bits to the known dead ones (streaks, batter-versus-pitcher), and at least one measure it invents keeps positive bits on 2026.
- **Kill if:** It cannot tell the known live facts from the known dead ones.
- **Novelty (1–5):** 4. Description length is standard in statistics [memory]; using it as the standing gate for a baseball stat factory is new to me.
- **Feasibility (1–5):** 3. The generator and scorer are simple; keeping each run under 15 minutes on one core limits the grammar to a few thousand candidates a pass.
- **Callout?:** No. It feeds the callouts.

## INF-16: The excess-surprise atlas (where the game keeps shocking the model)
- **Idea:** Meta. Every week, map where real outcomes are more surprising than the baseline says they should be. Each hot spot is a place where some information exists that no current measure holds. Those are the assignments for next week's idea agents.
- **Why it might be true:** A calibrated model's average surprise equals its entropy. Where it is higher for a player, a team, a park, a count, an inning or a pairing, the model is missing something. Unlike a map of average error (P12, the residual atlas), this also catches cells where the average is right but the spread is wrong: boom-or-bust players, streaky contexts.
- **Compute:** From INF-06: per plate appearance, surprise minus entropy. Aggregate over cells (player, player × pitch group, catcher, umpire, park × hand, inning × role, score state), from `$WARDATA/events` and `$LAB/unified`. Rank cells by excess, with a permutation null and the false discovery correction in `lib/harness.py` (`bh`). Check each hot cell's persistence in the next half-season.
- **Beats what:** P12 (mean-residual atlas, proposed, not run).
- **Test:** Pass: of the top 50 cells by excess surprise in 2023–24, at least 30% are still above zero excess in 2025 (chance is about half that after correction), and at least one leads to a measure that passes its own pre-registered test on 2026.
- **Kill if:** Hot cells do not persist. Then excess surprise is noise and P12's simpler map is enough.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** No.

## INF-17: The evidence meter (when is it enough to say he's off tonight?)
- **Idea:** Turn the lab's confirmed in-game signs (velocity against his norm, whiffs, strikeouts) into one running tally of evidence, in bits, for "bad night" against "good night". Announce only when the tally crosses a line. Also ask whether managers pull the pitcher before or after the evidence is in.
- **Why it might be true:** Each sign is weak alone. A running sum of log-likelihood ratios is the standard way to combine weak, sequential evidence and to know when to stop collecting it [memory: Wald's sequential test]. The failed five-part index (T10c) was a fitted weighted score at one checkpoint; this is a pitch-by-pitch accumulator with a stopping rule.
- **Compute:** `$LAB/unified_2023..25`: `speed` on fastballs, whiff from `last`, strikeouts from `event`, each against the pitcher's earlier-days norm. Define good and bad nights by rest-of-outing wOBA residual terciles on training seasons. Per pitch, the log-likelihood ratio of each sign under bad versus good; sum them. Calibrate: when the meter reads 3 to 1, bad nights must follow about 75% of the time.
- **Beats what:** Pitch count as the hook rule (public convention) and the lab's own T12 single sign.
- **Test:** **Not fresh on 2026**: T10, T10b, T12 were judged there and this combines them. So the fair judge is 2027, frozen. On 2025 (built on 2023–24), pass if calibration holds within 5 points at the 2-to-1 and 3-to-1 lines and the meter beats strikeouts-alone in log loss with interval excluding zero.
- **Kill if:** The combined meter does not beat strikeouts alone, as T10c did not.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "The evidence meter just crossed three to one that this is an off night for him. Managers, on average, wait eleven more pitches."

## INF-18: Command today, in bits (how scattered his locations are against his own norm)
- **Idea:** For each pitch type and count class, a pitcher has a usual cloud of locations. Measure how much wider or more shifted today's cloud is, as a KL divergence from his norm. That is his command today, without needing the catcher's target.
- **Why it might be true:** Public command measures need the intended target, which is not public. But a pitcher's own typical pattern stands in for intent. A cloud that has spread or drifted is lost command. The ledger's A3 (release-point consistency predicts walks) is the release-side cousin; this is the result side.
- **Compute:** `$LAB/unified_2023..25`: `pitcher`, `game_pk`, `ptype`, `px`, `pz`, `stand`, `balls`, `strikes`. Norm: mean and covariance of (px, pz) per pitcher × pitch type × batter side × count class (ahead, even, behind), earlier days only. Today: after each 15 pitches, the Gaussian KL divergence of today's sample from the norm, summed over pitch types with a small-sample correction. Split into "spread" (covariance term) and "drift" (mean term).
- **Beats what:** Walks and balls-per-pitch so far today; public season-level Location+ (FanGraphs) and Command+ [memory], which are not offered in-game.
- **Test:** Rest-of-outing walk rate and wOBA residual. Pass: beyond balls-per-pitch so far, batters faced and T12's strikeout sign, the top-versus-bottom-third gap on the spread term is at least 8 points of wOBA or 1.5 points of walk rate on 2025 (built on 2023–24), then on 2026.
- **Kill if:** Balls-per-pitch so far carries all of it.
- **Novelty (1–5):** 4. A target-free, own-norm, in-game command measure I have not seen [memory].
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "His fastball is landing in a patch twice as wide as usual tonight. That has meant trouble by the fifth."

## INF-19: Recognition bits (does his swing know what pitch it is?)
- **Idea:** At the same location and count, does a hitter swing differently at a fastball than at a slider? The mutual information between his swing decision and the pitch type, given location, is his pitch recognition, measured from behaviour.
- **Why it might be true:** A slider that ends in the zone and a fastball in the same spot call for the same decision if you only see where it ends. But good hitters decide early from spin and shape. For pitches that end just off the plate, a hitter who recognises type takes the slider and swings at the fastball that started there.
- **Compute:** `$LAB/unified_2023..25`: swing from `last`, `grp` (pitch group), `px`, `pz`, `sz_top`, `sz_bot`, `balls`, `strikes`. Restrict to the edge band (within about 4 inches of the zone border) where the decision is hard. Per batter-season: conditional mutual information between swing and (pitch group, ball-or-strike truth) given location bin and count class, minus the information from truth alone. Shuffle-corrected.
- **Beats what:** Chase rate by pitch type (Savant) and SEAGER [memory].
- **Test:** (a) Reliability at least 0.4. (b) Predicts next-season strikeout rate and walk rate beyond chase rate and whiff rate, partial r at least 0.1, 2023→24, 2024→25, then 2025→26. (c) Ageing: recognition holds or rises with age while bat speed falls (ledger F2 says skills age at different rates).
- **Kill if:** Adds nothing beyond chase rate by pitch type. The tournament (T15) found only bat speed and top exit velocity among 210 hitter measures, so the prior is discouraging at season level.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Edge-band samples per hitter are about 600 a season; enough for a coarse estimate.
- **Callout?:** Yes. "On borderline pitches he can tell a slider from a fastball better than anyone. He swings at the ones that stay strikes."

## INF-20: The decisive pitch (which pitch settled the at-bat)
- **Idea:** Each pitch changes the spread of likely results of the plate appearance. Measure how many bits of the final answer each pitch resolved. Then score hitters and pitchers by how often they win the most informative pitches.
- **Why it might be true:** Not all strikes are equal. The 1–1 pitch splits the plate appearance into two very different worlds [memory]. A pitcher who wins the high-information pitches is doing something different from one who piles up strikes at 0–2. The earlier study found a "count battle" trait repeats at 0.73 for hitters; this re-weights it by information.
- **Compute:** `$LAB/unified_2023..25` (or Retrosheet `pitches` strings 1998–2025 for depth): table of the outcome distribution (out in play, hit, extra-base hit, walk, strikeout) from each count. Information at stake on a pitch = the expected KL divergence between the next-count outcome distribution and the current one. Per player: share of at-stake bits won (the count moved his way), compared with plain strike rate or first-pitch strike rate.
- **Beats what:** First-pitch strike rate, count run values (Savant "run value" by count) [memory], and the earlier study's count-battle measure.
- **Test:** Pass: the information-weighted share predicts next-season strikeout-minus-walk rate better than unweighted strike share, by at least 0.03 in r, across 2023→24 and 2024→25, then 2025→26.
- **Kill if:** Weighting by information changes nothing (r difference under 0.01). Likely, since count run values are already a weighting; said plainly.
- **Novelty (1–5):** 2 to 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That one-one pitch was the at-bat. It settled more of the outcome than the next three pitches will."

## INF-21: Burned looks (what the runner learns when the pitcher uses up his throws)
- **Idea:** Since 2023 a pitcher gets two free disengagements per batter. Each one he uses tells the runner something: fewer threats remain. Measure the information in bits and which pitchers give it away cheaply.
- **Why it might be true:** After two throws, a third failed pickoff is a balk. The runner's uncertainty about a pickoff nearly vanishes. X14 found throw-overs do not deter runners in general; this is the opposite question: what the throw costs the pitcher under the limit.
- **Compute:** Retrosheet `pitches` strings 2023–2025 from `$WARDATA/retrosheet/<year>plays.zip` (pickoff throw codes `1`, `2`, `3` and step-offs where recorded), with `br1_pre`, `br2_pre`, `sb2`, `sb3`, `cs2`, `cs3`, `pko1`. State = disengagements used so far in this plate appearance (0, 1, 2). Steal attempt rate and success rate by state, by runner speed (`$WARDATA/savant` sprint speed). Information = mutual information between state and (attempt, success). Per pitcher: runs lost in states 1 and 2 against his state-0 rate.
- **Beats what:** Stolen bases allowed and caught-stealing rate by pitcher; Savant's pitcher running game leaderboard, which includes pickoff attempt counts [memory].
- **Test:** Built on 2023–24, held out 2025, judged on 2026 (needs disengagements in the 2026 feed; not checked). Pass: attempt rate in state 2 at least 1.5 times state 0 for runners of matched speed, interval excluding 1; pitcher-level cost reliable at 0.3 or more.
- **Kill if:** Retrosheet does not record step-offs well enough to count disengagements (check on a sample first), or attempt rates do not move with state.
- **Novelty (1–5):** 2 to 3. League-level effects of the limit have been reported [memory]; a per-pitcher cost is less common.
- **Feasibility (1–5):** 3. Depends on the coding of step-offs.
- **Callout?:** Yes. "That was his second throw over. He has none left. Runners this fast go on the next pitch twice as often now."

## INF-22: The manager's script (how compressible his bullpen choices are)
- **Idea:** How well can you predict which reliever a manager brings in, knowing only the inning and the score? A manager whose choices are fully predictable from inning and lead is running a script. Measure the entropy, and test whether scripted managers leave leverage on the table.
- **Why it might be true:** Roles by inning ignore who is due up. A manager who reacts to matchups and leverage will look less predictable from inning and score alone, but more predictable once the matchup is added. The gap between those two is his "matchup awareness" in bits.
- **Compute:** `$WARDATA/events/<year>.parquet` 1998–2025: `gid`, `pitteam`, `pitcher`, `inning`, `score_v`, `score_h`, `li`, `pithand`, upcoming `bathand`. Reliever entries = pitcher changes. Per team-season: entropy of which reliever enters given (inning, lead bucket); then given (inning, lead, hands of next three batters, leverage). Awareness = the drop. Outcome: leverage-weighted reliever results against the same relievers' season rates (leave-this-play-out, to avoid the circularity that sank X28).
- **Beats what:** Team bullpen leverage usage tables such as average leverage on entry, gmLI (FanGraphs) [memory].
- **Test:** Pass: awareness in bits repeats by manager year to year at 0.4 or more and predicts bullpen win-probability residual in the next season with interval above zero.
- **Kill if:** The outcome link is nil. The prior is poor: the earlier study found bullpen deployment explains only 1 to 2% of the actual-wins gap (X28).
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. Manager names are not in these files; team-season stands in, which blurs mid-season changes.
- **Callout?:** No. Manager card only, and only if it passes.

## INF-23: Dugout information (what a hitter learns from his teammates' at-bats)
- **Idea:** Before his first plate appearance, the number-eight hitter has watched thirty pitches to seven teammates. Test whether hitters decide better against a pitch type the more of it the pitcher has already thrown to others today.
- **Why it might be true:** Hitters watch from the dugout and the on-deck circle, and teams relay what the ball is doing. If information spreads, the "first look" is not equally blind for every lineup slot. X11 found a starter does not tire per extra pitch at the same batter number; that was about results and fatigue. This is about decisions against a specific pitch type, with own-exposure held fixed.
- **Compute:** `$LAB/unified_2023..25`: for each pitch, (a) own exposure: this batter's count of today's pitches of this `grp` from this pitcher; (b) team exposure: teammates' count of the same. Outcome: correct decision (swing at zone, take off zone), whiff given swing. Regress on team exposure holding own exposure, look number, pitch count and count fixed, within pitcher-game.
- **Beats what:** Times through the order (T7), which assumes all learning is first-hand.
- **Test:** Pass: positive slope of decision quality on team exposure on 2025 after building on 2023–24, interval excluding zero, and same sign on 2026. Then a team trait: do some clubs gain more (reliability at least 0.3)?
- **Kill if:** Slope is zero with a tight interval. Then learning is first-hand only, which is itself worth knowing.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Team exposure and pitcher pitch count are tightly linked; within-game variation in pitch-type mix is what separates them.
- **Callout?:** Yes. "He has not batted yet, but his team has already seen fourteen sliders. Hitters in that spot chase it less."

## INF-24: Secrecy dependence (pitchers who are only good while unknown)
- **Idea:** For each pitcher, measure how his results change with how many of his pitches the batter has seen in their careers. Some pitchers hold up when known (pure stuff). Others fade (they rely on being unfamiliar). Call the slope secrecy dependence.
- **Why it might be true:** Batter-versus-pitcher results are dead as a predictor (T1, 2% carry). But that tested outcomes in past meetings. Exposure, the count of pitches seen, is information the batter has whether or not he got hits. "The league adjusts" to rookies and relievers is folk wisdom [memory]; a pitcher-level slope would say who is at risk.
- **Compute:** `$WARDATA/retrosheet/<year>plays.zip` 1998–2025 (`batter`, `pitcher`, `nump` for pitches in the plate appearance, `date`) for career exposure per pair before each plate appearance; `$LAB/retro_pa_residuals.parquet` `r_tough` as the outcome. Per pitcher: slope of residual on log(1 + prior pitches seen by this batter), shrunk toward the league slope. Features to explain it from `$PITCH`: arm angle rarity, effective arsenal size (INF-12).
- **Beats what:** Batter-versus-pitcher history (dead), times through the order (within a game only), and for rookies, plain regression to the mean in year two.
- **Test:** (a) League slope positive for the batter (the earlier study has not tested exposure). (b) Pitcher slope: split-half reliability at least 0.2 (expected low). (c) The useful claim: among pitchers in their first full season through 2024, secrecy dependence predicts the year-two change in results beyond regression to the mean; repeat for the 2025 class on 2026. Pass: partial r at least 0.15.
- **Kill if:** League slope is zero, or pitcher slopes are pure noise.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Pair exposure over 5 million plate appearances is one sorted cumulative sum.
- **Callout?:** Yes. "These two have seen each other for a hundred and forty pitches. Against hitters who know him that well, he gives up thirty more points."

## INF-25: The fooled meter (surprise read from the swing itself)
- **Idea:** Stop guessing what surprised the hitter; measure it. When a hitter is fooled, his swing shows it: slower bat, different length, contact point too far out front or too deep. Score each pitch by how far the swing departs from that hitter's normal swing for that location. Pitchers get credit for swings they spoil; hitters for staying intact.
- **Why it might be true:** X5 defined surprise from the pitcher's frequencies and found it does not pay. But the hitter's real expectations are unknown. Bat tracking is a direct readout of his state. A pitcher's deception may live in swing damage that whiff rate only partly captures, because many fooled swings still make weak contact or a foul.
- **Compute:** `$PITCH` 2023 (second half), 2024, 2025 swings: `batter`, `pitcher`, `bat_speed`, `swing_length`, `intercept_ball_minus_batter_pos_y_inches` (contact depth), `attack_angle`, `plate_x`, `plate_z`, `pitch_type`, `balls`, `strikes`, `description`. Per batter: his normal (bat speed, swing length, contact depth) as a function of location and two-strike flag, earlier days only. Fooled score = squared standardised distance of this swing from that norm (a Gaussian surprise, convertible to bits). Pitcher's fooled rate = mean score induced, by pitch type and by previous pitch. Hitter's composure = low mean score on off-speed.
- **Beats what:** Whiff rate and chase rate (Savant) as the public measures of deception; Stuff+ for pitch quality [memory]; and X5/X6 as the lab's dead attempts.
- **Test:** (a) Pitcher fooled rate: split-half reliability at least 0.5. (b) It predicts next-season `xwoba` on contact and called-plus-swinging strike rate beyond whiff rate, speed and movement: partial r at least 0.1 for 2024→25, then 2025→26. (c) Sequencing, finally testable: does the fooled score rise after a large speed change from the previous pitch? Pass: positive slope, interval excluding zero.
- **Kill if:** Fooled score is just whiff rate again (r above 0.9), or adds nothing next season.
- **Novelty (1–5):** 5. Bat tracking is public since 2024 [memory]; I know of no measure that uses swing deformation as the definition of being fooled.
- **Feasibility (1–5):** 4 to build. Bat speed and swing length are in the unified file, so a two-part version can be judged on 2026; contact depth and attack angle are not, so the full version may need 2025 as the held-out season.
- **Callout?:** Yes. "He made contact, but that swing was six miles an hour slow and way out front. He was fooled. That is the fourth swing this pitcher has spoiled tonight."

## INF-26: Contrast (how wrong the last pitcher makes you about the next one)
- **Idea:** When a reliever enters, each hitter's eyes are tuned to the pitcher he just faced. Measure the KL divergence between the two pitchers' pitch distributions (speed, movement, release height, location) and test whether a bigger contrast helps the reliever against the first hitters he faces.
- **Why it might be true:** Hitters time what they have been seeing. A side-arm lefty after an over-the-top right-hander is a new problem. The ledger's I2 asks whether bullpens with varied looks beat their parts at team level; this is the per-plate-appearance mechanism, specific to what each batter saw today.
- **Compute:** `$PITCH` 2023–25: per pitcher-season, a Gaussian mixture by pitch type over (`release_speed`, `pfx_x`, `pfx_z`, `release_pos_z`, `arm_angle`), weights from usage. For each plate appearance against a reliever: contrast = KL divergence (Monte Carlo, seeded, 500 draws) from the distribution of pitches this batter saw earlier today to the reliever's. Outcome: wOBA residual from `pa_baseline.py`, first plate appearance against the reliever.
- **Beats what:** Handedness platoon advantage as the public reason to change pitchers; and the reliever's own season rate.
- **Test:** Pass: top-versus-bottom third of contrast gives the reliever at least 8 points of wOBA on 2025 after building on 2023–24, within-reliever, interval excluding zero; same sign on 2026.
- **Kill if:** No gap within reliever. Then "different look" is a story, not an effect.
- **Novelty (1–5):** 3 to 4. The folk idea is old, and analysts have looked at arm-slot contrast [memory]; a per-batter exposure-based divergence is new to me.
- **Feasibility (1–5):** 3. Release and movement columns are not in the unified file; 2026 judging needs a reduced version on speed, pitch group and location only.
- **Callout?:** Yes. "Biggest change of look in this bullpen: from a ninety-one sinker out of a low slot to ninety-nine from over the top. First hitters after a switch like that lose twelve points."

---

## My top 5

1. **INF-25, the fooled meter.** It is the only idea here that measures surprise from the hitter's body instead of assuming it, it uses data almost nobody has mined yet, and it reopens the sequencing question the earlier study had to close.
2. **INF-01 with INF-14, the truth meter and callouts in millibits.** Cheap, certain to produce something usable, and it serves the owner's "interesting and true" directly: one honest unit for how much any number on screen is worth.
3. **INF-18, command today in bits.** A target-free, in-game command reading sits squarely in the open ground the first pass found (today's signs), and the data and method are simple enough to test in a day.
4. **INF-03 with INF-23, revealed arsenal and dugout information.** Together they test what the third-time penalty actually is: first-hand learning, shared learning, or neither. Any of the three answers is new.
5. **INF-24, secrecy dependence.** It turns the dead batter-versus-pitcher lane into a different question (exposure, not results) with 28 seasons of data behind it, and a pass would give a real forecast for second-year pitchers.

Honest note on priors. The earlier studies say information-flavoured pitcher traits tend to be repeatable but useless (X5: repeats at 0.85, predicts at 0.02). I expect INF-04, INF-12, INF-20 and INF-22 to fail that way. The ideas most likely to survive are the ones tied to what happens inside one game (INF-09, INF-17, INF-18) and the ones that are measurements rather than claims (INF-01, INF-06, INF-07, INF-14).
