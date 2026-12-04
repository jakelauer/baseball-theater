# Ideation: the finance and markets lens (FIN)

Twenty-six ideas. Each treats a player as an asset, a lineup or bullpen as a portfolio, a manager's choice as a price, or the lab itself as a fund that must not fool itself.

Nothing here has been run. I read file schemas only (column names of `$PITCH/2025.parquet`, `$LAB/unified_2025.parquet`, `$LAB/retro_pa_residuals.parquet`, `$WARDATA/events/2025.parquet`, `$WARDATA/player_season.parquet`). No 2026 file was opened.

Words used throughout, defined once:

- **wOBA**: a batting value number on the on-base scale. "Points" means thousandths of wOBA.
- **xwOBA**: the wOBA a batted ball usually earns, given its speed and angle.
- **dre**: the change in expected runs on one pitch or play (`dre` in `$LAB` and `$WARDATA/events`, `delta_run_exp` in `$PITCH`).
- **Baseline**: the lab's fair expectation for a plate appearance from who is batting, who is pitching and their hands (`poc/analytics/lib/pa_baseline.py`; residuals `r_registered` and `r_tough` in `$LAB/retro_pa_residuals.parquet`).
- **Carry**: the share of a number's face value that shows up again on data it was not built on.
- **Split-half reliability**: split a player's sample in two at random, measure in both halves, correlate across players. It says whether the number is his or noise.
- **Factor**: a named kind of pitch a hitter can be exposed to, such as "fastball at 96 or faster, top of the zone".
- **Alpha**: what is left of a player's results after his exposures are paid at league prices.
- **Beta**: how much a player's results move when some wider thing moves (the league, the weather, his team).

Two notes on the 2026 judge. `$LAB/unified_2026.parquet` has the same 35 columns as 2025, so anything built from pitch type, speed, location, bat speed, wOBA and dre can be judged there. Ideas that need score, runners, lineup slot or arm angle would be judged from the locked game feed (`statsapi_1_2026/`) and say so. Ideas close to the first pass's judged tests (speed today, strikeouts today, the stuff index) say that they are not fully fresh on 2026.

---

## FIN-01: The pitch factor model and a hitter's alpha
- **Idea:** Price every pitch by its kind. A hitter's results then split into two parts: what the pitches he happened to see were worth at league prices, and his own skill beyond that, his alpha.
- **Why it might be true:** A fund's return is mostly the market it was in. A hitter's month is partly the pitchers he drew. Two hitters with the same line can differ a lot once you ask what each was fed. Alpha should be the steadier part.
- **Compute:** `$LAB/unified_2023..2025`. Build about 40 factors from `grp` (pitch group) × `speed` band (within group, terciles) × zone bucket from `px`, `pz`, `sz_top`, `sz_bot` (heart, edge, chase, waste) × same or opposite hand (`stand`, `p_throws`). The league price of a factor in a month is mean `dre` per pitch for all hitters, leaving the hitter out. Exposure return = sum over his pitches of that price. Alpha = his actual `dre` minus exposure return, per 100 pitches. Shrink alpha toward zero by pitch count. Also store his per-factor alphas (his own return on each factor minus the price) as an exposure sheet.
- **Beats what:** Baseball Savant's run value by pitch type and its swing/take run value `[memory]`, and xwOBA as the "true talent" line.
- **Test:** (a) Reliability: split-half of alpha against split-half of raw `dre` per 100 and of xwOBA, 2023 to 2025. (b) Carry: first-half alpha plus second-half exposure prices predicts second-half wOBA better than first-half xwOBA does, 2024 and 2025. (c) Judge: alpha frozen through 2025 plus the pitches he actually saw in 2026 explains 2026 wOBA by month with lower error than 2025 xwOBA alone. Pass: at least 3% lower error in (c), interval by bootstrap over players excluding zero.
- **Kill if:** Alpha is no more reliable than raw `dre` per 100, or exposure return explains under 2% of month-to-month variance (then schedule luck in pitch kinds is too small to matter).
- **Novelty (1–5):** 3. Pitch-type run values exist `[memory]`; the split into "price of what he was fed" and "his own" with leave-one-out monthly prices I have not seen published. T9 in the ledger (pitch-type matchup) was inconclusive; this is a different question: it explains a hitter's past, T9 predicted a matchup.
- **Feasibility (1–5):** 5. One pass over 2.1 million pitches with group-bys.
- **Callout?:** yes. "About a third of his cold June was the menu: he saw the hardest diet of high fastballs in the league. His own swing was worth what it always is."

## FIN-02: Beta to the run environment
- **Idea:** Measure how much each hitter's output moves when the whole league's scoring moves, day to day and month to month. A high-beta hitter rides the weather and the ball. A low-beta hitter produces the same in April cold and July heat.
- **Why it might be true:** A fly ball that dies at the track in cold air leaves in warm air. Hitters who live on balls hit just far enough should swing with the environment. Line-drive and walk hitters should not.
- **Compute:** `$WARDATA/events/<year>.parquet` 1998 to 2025: `batter`, `date`, `site`, `dre` and the outcome flags (`hr`, `double`, `single`, `walk`, `k`). The market return for a day is league mean wOBA that day with this hitter's games removed; also a park-day version from the other 17 hitters at the same `site` and `date`. Beta = slope of his daily wOBA on the market's, by season and pooled, shrunk toward 1. A Statcast version for 2023 to 2025 from `$PITCH`: the market is league mean of actual minus expected wOBA on air balls (`woba_value` minus `estimated_woba_using_speedangle`, `bb_type` fly ball) that week.
- **Beats what:** Park factors and the usual home/road adjustment; public projections apply one environment adjustment to every hitter `[memory]`.
- **Test:** Reliability: odd months against even months within a career, pass 0.3 or better. Out of sample: betas from seasons before a known shift predict who gained in it. Use 2019 (lively ball) and 2021 to 2022 (deadened ball) `[memory]` as natural experiments inside the development data: correlation of beta with the hitter's change against the league change, pass 0.2 or better. Judge: betas through 2025, then on 2026 by month, hitters in the top beta third swing more with the league month than the bottom third, gap interval excluding zero.
- **Kill if:** Reliability under 0.15, or beta is fully explained by fly-ball rate and average launch angle (then it is only a new name for those).
- **Novelty (1–5):** 5. I know of no public hitter-level beta to league scoring `[memory]`.
- **Feasibility (1–5):** 5. Retrosheet events are already processed.
- **Callout?:** yes. "Cold night, ball not carrying. That hurts him more than most: he is one of the ten hitters most tied to the conditions."

## FIN-03: Fundamentals lead price (post-change drift)
- **Idea:** Treat a hitter's physical signs as company fundamentals and his results as the share price. When fundamentals break and results have not moved yet, results drift toward them later. When results break and fundamentals have not, results snap back.
- **Why it might be true:** Markets under-react to earnings news and the price drifts for weeks `[memory]`. Results in baseball are noisy enough that a real swing change takes months to show in the line. The first pass found physical signs carry and outcome streaks do not.
- **Compute:** `$LAB/unified_2023..2025`, by batter and date: 15-game rolling `bat_speed` (90th percentile of his swings), `swing_len`, chase rate (swings on pitches outside `sz_top`/`sz_bot`/plate width), contact rate, air-ball rate from `la`. For pitchers: `speed` of primary fastball, pitch mix shares by `grp`, zone rate. Run a one-sided CUSUM (a running sum of standardised departures from his prior-season norm that alarms at a set threshold) on each series, using only earlier days (`lib/harness.py`). Four states at each alarm: fundamentals broke only, results broke only (rolling wOBA), both, neither. Outcome: baseline residual over the next 30 games.
- **Beats what:** Rolling xwOBA, and "what changed" snapshots. Differs from P05/K2 in the ledger: those take one snapshot on 31 May; this is a running detector with a set false-alarm budget and it measures how long the drift lasts.
- **Test:** Develop thresholds on 2023 to 2024, check on 2025. Judge on 2026: after "fundamentals only" alarms, next-30-game residual has the alarm's sign and beats the same hitter's rolling xwOBA as a predictor (lower error); after "results only" alarms the residual is within 5 points of zero. Pass: fundamentals-only gap of at least 10 points with interval excluding zero, alarms counted and corrected for the number of series watched.
- **Kill if:** Fundamentals-only alarms carry no more than results-only alarms.
- **Novelty (1–5):** 3. Change detection on bat speed is talked about `[memory]`; the two-ledger split and the drift clock are new to me.
- **Feasibility (1–5):** 4. Bat tracking only exists from mid 2023 `[memory]`, so hitter samples are thin; pitcher series are fine.
- **Callout?:** yes. "His bat speed stepped up two miles an hour three weeks ago and the hits have not followed yet. For hitters like that, they usually do."

## FIN-04: The term structure of persistence
- **Idea:** For every measurable trait, find the time scale at which it trends and the scale at which it snaps back, using the variance-ratio test from finance. The output is a table: for each stat, which window is worth quoting.
- **Why it might be true:** A random walk's variance grows in step with the horizon. If a series' variance over 20 games is more than 20 times its one-game variance, it trends at that scale; if less, it reverts. Outcome streaks are dead (ledger T2), but velocity, bat speed, chase rate and pitch mix may trend at scales nobody has mapped.
- **Compute:** `$LAB/unified_2023..2025` and `$LAB/retro_pa_residuals.parquet`. For each player and trait build the per-game series of departures from his season mean. Traits: `speed`, whiff rate, zone rate, chase rate, `bat_speed`, `swing_len`, air-ball rate, `xwoba`, `r_tough`. Variance ratio VR(k) = variance of k-game sums ÷ (k × one-game variance), for k = 2, 5, 10, 20, 40, pooled across players with sampling noise removed (subtract the binomial or measurement variance expected at each k from shuffled-within-season copies).
- **Beats what:** Stabilisation points (the sample at which a stat is half signal) `[memory]`. Those give one number per stat; they do not say at which horizon a trait moves.
- **Test:** The table is fitted on 2023 to 2024. It must predict, on 2025 and then 2026, which window of a trait best forecasts the next 10 games: the window the table names beats both "last 5 games" and "season to date" for at least 70% of traits. A null result per trait is still a product: it sets the window a callout may quote.
- **Kill if:** Every trait's variance ratio is within noise of 1 at every scale (then nothing trends and season-to-date is always right).
- **Novelty (1–5):** 5. I have not seen Lo and MacKinlay's variance ratio `[memory]` used on player traits.
- **Feasibility (1–5):** 5.
- **Callout?:** no directly. It decides the window every other callout uses.

## FIN-05: Slump types and recovery clocks
- **Idea:** Measure every slump as a drawdown: how deep, how long, how long to recover. Then sort slumps by what else moved (bat speed, chase rate, or nothing but luck) and ask whether the type predicts the recovery time.
- **Why it might be true:** Fund drawdowns from market falls recover; drawdowns from a broken strategy do not. A slump with normal bat speed and normal swing choices is bad luck on balls in play. A slump with a slower bat is something else.
- **Compute:** `$LAB/unified_2023..2025`. Per hitter, cumulative sum of plate-appearance `woba` minus his baseline expectation. Drawdown = current gap below the running peak. A slump is a drawdown deeper than 1.5 times what shuffled copies of his own season reach at the 90th percentile. At the slump's low, record: `bat_speed` against his norm, chase rate against norm, `xwoba` minus `woba` gap, strikeout rate against norm. Types: luck (xwOBA normal), eye (chase up), bat (bat speed down), mixed.
- **Beats what:** Rolling xwOBA minus wOBA ("he has been unlucky"), which is the public tool for this.
- **Test:** 2023 to 2024 to define, 2025 to check, 2026 to judge. Next-25-game baseline residual by type. Pass: bat-type slumps stay at least 12 points below luck-type slumps, interval excluding zero, and type adds to rolling xwOBA gap in a two-variable fit.
- **Kill if:** All types recover alike, which the dead hot-streak result (T2) makes the likely outcome for anything built on results alone.
- **Novelty (1–5):** 3. Drawdown language is new; "unlucky or broken" is an old question.
- **Feasibility (1–5):** 4. Slump counts per type may be small; needs pooled intervals.
- **Callout?:** yes. "This is a luck slump: bat speed and swing choices are his normal. The 40 hitters in that spot since 2023 hit at their usual level over the next month."

## FIN-06: Starter volatility and team fit
- **Idea:** Two starters with the same average can have different spreads of outings. Spread is worth wins to a weak-hitting team and costs wins to a strong one. Compute each starter's value for the offence actually behind him.
- **Why it might be true:** Win chance is a curve in runs allowed, not a line. A team that scores three a game needs gems and gains little from steady four-run outings. A team that scores six wins the steady ones anyway. This is Jensen's inequality, the same reason an option is worth more when the price swings more.
- **Compute:** `$WARDATA/events` 1998 to 2025: per start, runs charged while the starter was in (`runs` by `pitcher`, first pitcher of the game per `gid` and `pitteam`) and outs recorded. Fit each starter's outing distribution (runs and outs jointly, empirical with shrinkage to a league shape scaled by his mean). Fold with his team's runs-scored distribution (`$WARDATA/team_season.parquet` plus per-game runs from events) and an average bullpen to get expected win share. Fit value = win share with his real spread minus win share with a league-normal spread at the same mean.
- **Beats what:** Bill Petti's VOL consistency measure at FanGraphs `[memory]`, and the standing view that consistency is worth almost nothing `[memory]`. The claim here is narrower: worth nothing on average, worth something by team.
- **Test:** Is spread a trait: year-to-year correlation of the starter's spread after removing what his mean implies, pass 0.2. Then team wins in his starts beyond what his runs allowed and run support predict, regressed on fit value, on seasons not used to fit. Pass: slope between 0.5 and 1.5, interval excluding zero. Judge on 2026 from the game feed.
- **Kill if:** Spread beyond the mean has no year-to-year carry. Then there is nothing to fit.
- **Novelty (1–5):** 2. The convexity argument is known; the per-team fit number is not published as far as I know `[memory]`.
- **Feasibility (1–5):** 4.
- **Callout?:** yes. "A boom-or-bust starter suits this club: with their thin offence his good nights are worth about half a win a season more than a steady pitcher with the same earned run average."

## FIN-07: The lineup as a portfolio
- **Idea:** Give each hitter an exposure sheet (FIN-01). A lineup whose hitters share the same weak factor is a concentrated portfolio: one kind of pitcher shuts all of them down on the same night. Measure each lineup's concentration, and each hitter's contribution to it.
- **Why it might be true:** Wins bend downward in runs per game: scoring 9 then 1 wins fewer games than 5 and 5. So a lineup whose bad nights come together loses more than its season totals say. A hitter whose good nights come when his team-mates struggle is a diversifier and is worth more than his line.
- **Compute:** Per-factor alphas from FIN-01 for each hitter (`$LAB`). Lineup from `$WARDATA/events` (`batteam`, `gid`, `lp`, `batter`). Concentration = the plate-appearance-weighted variance, across opposing starter types, of the lineup's summed expected alpha, where a starter type is his pitch-mix vector by factor. Marginal contribution = how much concentration falls when the hitter is swapped for a league-average bat. Direct check without the factor model: correlation across games between a hitter's `r_tough` total and the rest of the lineup's, from `$LAB/retro_pa_residuals.parquet`.
- **Beats what:** Sum-of-hitters run estimators (BaseRuns, weighted runs created) `[memory]` and handedness balance, which is the only diversification teams' critics count. Ledger I3 covers alternating hands; this covers every factor.
- **Test:** Team-seasons 2023 to 2025 for the factor version; 1998 to 2025 for the direct version. Game-to-game variance of team runs, and team wins beyond the runs-scored-and-allowed expectation (`$WARDATA/team_targets.parquet`), regressed on concentration. Pass: concentrated lineups show higher run variance (correlation 0.25 or more across team-seasons) and the worst-matched starter type does hold them at least 15 points under their norm on held-out games. Judge on 2026: lineup exposures frozen through 2025, predicted worst starter type per team, measured there.
- **Kill if:** Hitters' game outcomes are uncorrelated across a lineup after the opposing pitcher is accounted for, and predicted worst matchups carry nothing (T9 says matchup carry is weak, so this is a real risk).
- **Novelty (1–5):** 4. Portfolio papers on rosters exist in academic journals `[memory]`; exposure-based concentration with a held-out matchup test I have not seen.
- **Feasibility (1–5):** 3. Depends on FIN-01 being reliable per factor; three seasons is thin.
- **Callout?:** yes. "Six of tonight's nine struggle with sliders from left-handers. This is the starter their lineup is least hedged against."

## FIN-08: The bullpen's unhedged risk
- **Idea:** Score a bullpen not by its average arm but by its worst uncovered matchup: the kind of hitter for which its best rested reliever is still poor.
- **Why it might be true:** A book of options is judged by the scenario that loses most. Late in a close game the other manager picks the pinch hitter. He attacks the hole. Two bullpens with the same average quality differ in how big their hole is.
- **Compute:** Reliever exposure sheets: per pitcher, `dre` per 100 pitches against hitter types (hand from `stand`; hitter clusters from FIN-01 exposure sheets, about six types), shrunk. Rested relievers per game from `$LAB` dates (`pitcher`, `date`, pitches in the prior three days). Hole = the maximum over hitter types of the minimum over rested relievers of expected `dre`. Team-season hole = mean over games.
- **Beats what:** Bullpen average quality (earned run average, FIP), and ledger idea I2 "varied looks". I2 counts variety of shapes; this counts coverage of hitter types, which is what a pinch hitter exploits.
- **Test:** Innings 7 to 9, score within two runs. Runs allowed beyond the sum of the relievers' own baselines, by tercile of hole, 2023 to 2025 with one season held out; then 2026. Pass: top-tercile holes allow at least 0.02 runs per plate appearance more than expected, interval excluding zero, and opposing pinch hitters match the hole type more often than chance.
- **Kill if:** Reliever exposure sheets beyond the platoon split have no reliability (the first pass found the pitcher's platoon split real; finer types may not be).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Needs rested-reliever logic and enough sample per reliever per type.
- **Callout?:** yes. "With their two left-handers used last night, this bullpen has no good answer tonight for a left-handed power bat."

## FIN-09: Tail risk, the blow-up inning
- **Idea:** For each pitcher, compare his worst innings with the worst innings his own rates would produce if every batter were an independent draw. The excess is his contagion: trouble that feeds on itself.
- **Why it might be true:** Finance measures expected shortfall, the average of the worst 5% of days, because averages hide it. Some pitchers may be worse from the stretch, lose command after a walk, or keep throwing strikes to hitters who have adjusted. Their damage would cluster.
- **Compute:** `$WARDATA/events` 1998 to 2025. Per pitcher-season: actual distribution of runs per inning (`runs` by `gid`, `inning`, `pitcher`). Simulate innings with a Markov chain from his own outcome rates (`single`, `double`, `triple`, `hr`, `walk`, `hbp`, `k`, other outs) drawn independently, league-average runner advancement, 20,000 innings, seeded. Excess shortfall = actual mean of the worst 5% of innings minus simulated. Also the within-inning autocorrelation of baseline residuals (`r_tough` ordered by plate appearance within inning).
- **Beats what:** Earned run average minus FIP and left-on-base rate, the public "sequencing luck" numbers `[memory]`; and ledger H3 (worse from the stretch), which is one mechanism of several this would catch.
- **Test:** Split-half reliability within season (odd and even starts), pass 0.2. Next-season runs allowed beyond FIP predicted by this season's excess shortfall after controlling for this season's ERA minus FIP, pass: partial correlation 0.1 with interval excluding zero on 2015 to 2025 pairs. Judge on 2026 from the game feed.
- **Kill if:** Reliability is zero. That would be a clean confirmation that big innings are luck on top of rates, worth stating to fans.
- **Novelty (1–5):** 3. Sequencing luck is well studied; the tail-only measure against a personal simulation is not standard.
- **Feasibility (1–5):** 4. Simulation is cheap if vectorised.
- **Callout?:** yes. "When it goes wrong for him it goes very wrong: his bad innings are a run worse than his own numbers say they should be, three years running."

## FIN-10: A hitter's option value by game state
- **Idea:** Two hitters with the same wOBA are worth different amounts in a given spot, because one makes contact and the other walks and homers. Price each hitter's outcome mix in the exact base, out, inning and score state, and show where each is worth the most.
- **Why it might be true:** It is arithmetic once two things hold: a hitter's outcome mix (strikeouts, walks, home runs, ground balls) is a stable trait, which it is `[memory]`, and the win value of each outcome changes by state, which it does. Down one with the bases empty in the ninth, a home run is everything. Tied with a runner on third and one out, a strikeout is the worst out.
- **Compute:** `$WARDATA/events` 1998 to 2025 gives the win-expectancy change (`dwe`) by state (`s_pre`, `inning`, score from `score_v`, `score_h`) and outcome type (`single`, `double`, `triple`, `hr`, `walk`, `k`, `bbt` for ground or air outs, `gdp`). Build a table of mean `dwe` per outcome per state bucket. Hitter mix: shrunk rates of each outcome from his last 600 plate appearances. State value = mix × table. Report the ratio to what his wOBA alone would be worth in that state.
- **Beats what:** State-specific linear weights in "The Book" `[memory]` are league-level and not published per player or live. Public leverage index says the spot is big; it does not say for whom.
- **Test:** This is an accounting identity, so the test is whether the mix-based value predicts actual `dwe` in that state better than wOBA × leverage does. Fit table on 1998 to 2019, test on 2020 to 2025 plate appearances: lower squared error in high-leverage spots (`li` above 2), pass 1% or better with interval excluding zero. Second test, on managers: pinch hitters chosen in those spots have higher state value than the bench alternatives more often than chance. Judge on 2026 from the feed.
- **Kill if:** Mix-based value does no better than wOBA × leverage on held-out plate appearances.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "Runner on third, one out, tie game: this is his spot. His contact makes him worth about a fifth more here than his batting line says."

## FIN-11: Each hitter's fair spread to expected wOBA
- **Idea:** Some hitters beat their xwOBA every year and some trail it. Estimate each hitter's own normal gap and how fast departures from it close. Then "he's been unlucky" is judged against his gap, not zero.
- **Why it might be true:** In pairs trading two prices have a normal spread and departures close at a measurable speed. xwOBA ignores foot speed and the direction of the ball `[memory]`. Fast runners and hitters who pull the ball in the air should have a standing positive gap.
- **Compute:** `$LAB/unified_2023..2025`: per hitter, `woba` minus `xwoba` on balls in play by month. Personal gap = shrunk career mean, with sprint speed (`$WARDATA/savant/sprint_<year>.csv`) and pulled-air-ball share (from `hc_x`, `hc_y`, `la`, `stand`) as the prior. Half-life = fit of this month's departure from the personal gap on last month's (a mean-reverting process with one rate, pooled, then by speed group).
- **Beats what:** Raw xwOBA minus wOBA as the luck gauge, which Savant shows on every player page `[memory]`.
- **Test:** Next-100-plate-appearance wOBA predicted by (xwOBA + personal gap) against xwOBA alone, built on 2023 to 2024, checked on 2025, judged on 2026. Pass: 2% lower squared error, interval excluding zero.
- **Kill if:** Personal gaps have year-to-year correlation under 0.2 after sprint speed is accounted for.
- **Novelty (1–5):** 2. Known in pieces `[memory]`; the personal-gap-plus-half-life packaging is modest.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "He is 30 points under his expected number, but he always runs 15 under. Only half of that gap is luck."

## FIN-12: Running from a pitch (the disposition effect)
- **Idea:** After a pitch gets hit for a home run or loud extra bases, pitchers throw that pitch less for a while, even though one swing says almost nothing. Measure the retreat, and whether hitters profit from it.
- **Why it might be true:** Investors sell after a vivid loss and hold after quiet ones `[memory]`. A home run is the most vivid loss in the game. If the pitcher's best mix was right before the home run, a changed mix is worse, and hitters who know he has shelved the slider can sit on the fastball.
- **Compute:** `$LAB/unified_2023..2025`. For each pitcher-game, find events where `event` is a home run (or `ls` of 105 or more with extra bases) and note the pitch `grp`. Usage of that group over his next 15 pitches in the same counts and against the same hand, minus his season usage in those cells. Controls: a matched placebo, the same pitch group after a loud out (same `ls` and `la` band, caught), which is the same pitch quality with a quiet result. Then outcome: `dre` per pitch over those 15 pitches against his own norm, as a function of the size of the retreat.
- **Beats what:** Nothing public measures this. The nearest are pitch-mix by times through the order and "pitch usage after" notes in broadcast research `[memory]`.
- **Test:** 2023 to 2024 to set the window (try 10, 15, 25 pitches: three variants, counted). 2025 to check; 2026 to judge. Pass: usage falls after home runs by at least 3 percentage points more than after matched loud outs, and pitchers in the top third of retreat allow at least 0.5 runs per 100 pitches more than their norm afterwards, both intervals excluding zero. Then a pitcher-level trait: is retreat size reliable by pitcher (split-half 0.2)?
- **Kill if:** Usage after home runs equals usage after matched loud outs.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "Since the home run came on the slider he has thrown one in fourteen pitches. He normally throws it a third of the time. Hitters do better against him when he hides it."

## FIN-13: Command volatility clusters
- **Idea:** Wildness comes in clumps, as market volatility does. Track a decaying average of how far each pitch lands from where that pitcher usually puts that pitch in that count, and use it as a live command meter.
- **Why it might be true:** Big market moves follow big moves. A pitcher whose release has drifted misses for a run of pitches until he finds it. Balls and strikes are a coarse record of this; the miss distance in inches is finer.
- **Compute:** `$LAB/unified_2023..2025`. For each pitcher, pitch type (`ptype`), count group and batter hand, his usual location is the season-to-date mean of (`px`, `pz` scaled by `sz_top`, `sz_bot`), earlier days only. Miss = distance of this pitch from that mean. Squared miss, standardised by his own spread, feeds an exponentially weighted average with a half-life of about 8 pitches. Check the clumping first: correlation of squared standardised miss between pitch n and n+1 to n+10, against shuffled-within-game copies.
- **Beats what:** Ball rate so far today, and ledger A3 (release-point consistency). Also Location+ style models `[memory]`, which grade locations but are not published as a live within-game state.
- **Test:** Rest-of-outing walk rate and baseline wOBA residual, by tercile of the meter at batter 12, controlling for balls so far, strikeouts so far (T12) and speed today (T10). 2023 to 2024 fit, 2025 check, 2026 judge. Pass: adds at least 6 points of wOBA spread between terciles beyond those controls, interval excluding zero. This is in the same family as T10 to T12, so it is only partly fresh on 2026: the 2026 outcome rows were already used to judge neighbours.
- **Kill if:** Squared misses show no clumping beyond shuffled copies, or the meter adds nothing beyond ball rate.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "His last ten pitches have missed his usual spots by twice his normal margin. That is the widest he has been all year."

## FIN-14: The lineup slot as a price
- **Idea:** The manager sets a price on every hitter each day: where he bats, or whether he plays. Treat changes in that price as inside information and ask whether they predict the hitter's results beyond his own numbers.
- **Why it might be true:** A club sees things the public does not: health, batting practice, swing work, private tracking. Insiders' trades predict returns `[memory]`. If a hitter drifts up the order while his line is flat, someone inside believes something.
- **Compute:** `$WARDATA/events` 1998 to 2025: starting slot per game from `lp` at each batter's first plate appearance per `gid`, `batteam`. Price = a slot value (expected plate appearances × leverage of the slot; 1 to 9 mapped to league mean plate appearances per game) and a played-or-sat flag. Signal = change in 15-game mean price against the previous 30 games, after removing what his own rolling results explain (regress slot change on rolling `r_tough`, keep the residual) and removing roster shocks (a team-mate's absence shifts everyone: subtract the mean slot change of the other regulars).
- **Beats what:** Rest-of-season projections from the hitter's own record (the Marcel method `[memory]`, or simply his baseline), and public "playing time" projections.
- **Test:** Next-30-game baseline residual on the signal, 1998 to 2019 to fit, 2020 to 2025 to check. Judge on 2026 from the feed's lineups. Pass: top against bottom fifth of signal differ by at least 8 points of wOBA, interval excluding zero, bootstrap over hitters.
- **Kill if:** The residual slot change predicts nothing: managers move hitters on results alone, and results do not carry.
- **Novelty (1–5):** 5. Lineup slot is used as an input to plate-appearance forecasts `[memory]`; I have not seen it tested as a leading signal of skill.
- **Feasibility (1–5):** 4. The roster-shock cleaning needs care.
- **Callout?:** yes. "He has moved from seventh to third in three weeks without the numbers to explain it. When managers do that, the hitter usually out-hits his line afterwards."

## FIN-15: The fear index
- **Idea:** Pitchers set a price on a hitter with every pitch: how often they challenge him in the zone, and with what. Track that price against what the same pitchers do to everyone else. A change in how the league pitches him may lead his results.
- **Why it might be true:** Advance scouts act before the box score does. If the league starts throwing a hitter more fastballs in the zone, it has decided he cannot punish them. Options prices move before the share price when informed money acts `[memory]`.
- **Compute:** `$LAB/unified_2023..2025`. For each pitch, the expected zone flag and expected fastball flag from pitcher × count group × batter hand (the pitcher's own habits, earlier days only). Fear = expected zone rate minus actual zone rate against this hitter, and expected fastball rate minus actual, over a 15-game window. Signal = change in fear against his prior 40 games.
- **Beats what:** Raw zone rate and fastball rate seen, which FanGraphs publishes `[memory]` but without adjusting for which pitchers he faced; and rolling xwOBA as the forecast.
- **Test:** Next-20-game baseline residual on the signal, controlling for rolling xwOBA, bat speed and chase rate. 2023 to 2024 fit, 2025 check, 2026 judge. Pass: 8 points between top and bottom fifths, interval excluding zero. Also report the reverse: does his recent xwOBA predict the change in fear (pitchers reacting to results)? Both directions are worth knowing.
- **Kill if:** Fear only follows results and leads nothing.
- **Novelty (1–5):** 4. "They're pitching him differently" is a broadcast staple; a pitcher-adjusted index tested as a leading signal is not public as far as I know `[memory]`.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "Pitchers have started coming right at him: nine percent more strikes than those same pitchers throw to anyone else. The league has stopped being afraid."

## FIN-16: The arbitrage clock (meta)
- **Idea:** Every known edge in baseball gets used up as clubs learn it. Measure each known effect's size year by year, fit its decay, and forecast next season's size. Effects that are not decaying are either unknown to clubs or impossible to act on.
- **Why it might be true:** Published market anomalies shrink after publication `[memory]`. The first pass already saw one: the third-time-through penalty fell from 21 points to 13. Platoon gaps, the steal break-even, first-pitch swinging and the stretch penalty should each have their own clock.
- **Compute:** `$LAB/retro_pa_residuals.parquet` (1998 to 2025: `look`, `risp`, `any_on`, `home`, `lead`, `outs_pre`, `r_tough`) and `$WARDATA/events`. A registry of about 30 effects, each defined once as a contrast in baseline residual (third look minus first, opposite hand minus same hand by pitcher hand, reliever's first batter minus later, zero days' rest minus one, steal attempt run value, sacrifice bunt run value, intentional walk run value). Size by season with intervals. Fit a level and a slope with exponential forgetting. Forecast next season.
- **Beats what:** The assumption of a constant effect, which is what every public "third time through" or platoon number assumes when it quotes a multi-year average.
- **Test:** Rolling origin: forecast each season 2010 to 2025 from prior seasons, compare the squared error of the decay forecast with the all-years average and with the last-three-years average, across all effects. Judge: 2026 sizes forecast from data through 2025. Pass: decay forecast has the lowest error on at least 60% of effects and lower total error.
- **Kill if:** A flat multi-year average forecasts as well. Then effect sizes are stable and the lab can stop re-measuring every year.
- **Novelty (1–5):** 4. Single effects have been tracked over time `[memory]`; a standing registry with decay forecasts, used to choose what to study, is new.
- **Feasibility (1–5):** 5.
- **Callout?:** no. It feeds the trust labels (P04): each fact carries this year's size, not a ten-year-old one.

## FIN-17: Statistical factors from the residual matrix (meta)
- **Idea:** Don't name the factors first. Each season, take the table of every hitter against every pitcher cluster, filled with baseline residuals, and let a low-rank fit find the hidden axes along which hitters and pitchers interact. Then name each axis by what it correlates with. Axes that come back every season become new measures.
- **Why it might be true:** Risk models in finance come in two kinds: named factors (value, size) and statistical ones found by principal components `[memory]`. The named kind only finds what you thought of. Baseball's named matchup factors are hand, pitch type and velocity. There may be an axis nobody named, such as arm slot against swing tilt.
- **Compute:** `$LAB/unified_2023..2025` plus `$PITCH` for extra traits. Cluster pitchers into about 60 groups by arsenal (k-means on mix by `grp`, mean `speed`, `pfx_x`, `pfx_z`, `arm_angle`, `release_extension`; written by hand with numpy, seeded). Matrix: hitters (300 or more plate appearances) × clusters, cell = mean `r_tough`-style residual, weighted by count. Weighted low-rank fit by alternating least squares with ridge, rank 1 to 6. Stability: fit on odd and even games separately, match axes, keep those whose hitter loadings correlate 0.4 or better. Naming: correlate hitter loadings with `attack_angle`, `swing_path_tilt`, `bat_speed`, `swing_length`, chase rate, and pitcher-cluster loadings with their centroids.
- **Beats what:** Hand-only platoon adjustment, the strongest public matchup tool; and ledger T9, which used named pitch groups and was inconclusive. Differs from P12 (the residual atlas), which maps where residuals are large; this fits their interaction structure.
- **Test:** Held-out plate appearances in 2025, then 2026 (using clusters and loadings frozen through 2025; 2026 pitchers assigned to clusters from columns `unified_2026` has: mix and speed only). Pass: at least one axis beyond handedness with split-half stability 0.4 and a held-out gain of 5 points between predicted-good and predicted-bad matchup fifths, interval excluding zero.
- **Kill if:** The first stable axis is just handedness and nothing else is stable. Given T1 and T9 this is the most likely result, and it would close the matchup lane with evidence.
- **Novelty (1–5):** 4. Matrix factorisation for matchups appears in academic work `[memory]`; a yearly discovery loop with automatic naming and a stability gate is the new part.
- **Feasibility (1–5):** 3. The linear algebra is small but hand-written; about a day.
- **Callout?:** no, unless an axis survives.

## FIN-18: The lab as a fund: stakes, deflated scores and stop-losses (meta)
- **Idea:** Run the idea engine like a fund of strategies. Each agent stakes points on its pre-registered ideas. Each surviving measure is tracked by its out-of-sample gain each month, as a return series. Measures are scored by a Sharpe ratio (mean gain over its spread) that is marked down for how many variants were tried, held in a portfolio that rewards being uncorrelated with the others, and retired by a stop-loss.
- **Why it might be true:** Finance has the same disease the lab fears: test enough strategies and one looks great by chance. Its remedies are the deflated Sharpe ratio, which discounts for the number of trials, and position limits `[memory]`. Staking shows whose confidence is worth anything, which tells the lead which lenses to fund next year.
- **Compute:** For each measure in the registry: monthly held-out gain = error of the best public alternative minus error with the measure added, on that month's plate appearances (`lib/harness.py` earlier-days-only features). Sharpe = mean ÷ standard deviation of monthly gains. Deflation: subtract the expected maximum Sharpe among N unrelated trials, with N from the ledger's count of variants. Portfolio weight by inverse correlation of gain series. Stop-loss: retire when the trailing 12-month gain's interval sits below zero. Stakes: each agent splits 100 points across its ideas before judging; payout by a proper scoring rule (the Brier score, which rewards honest probabilities) on pass or fail.
- **Beats what:** The first pass's correction for multiple comparisons applied one batch at a time, and yearly re-testing. This tracks decay monthly and scores the idea sources themselves.
- **Test:** Back-test on what already exists: the ledger's T1 to T17 with their 2025 and 2026 results. Would deflated scores from 2025 data alone have ranked the 2026 passes (T10, T12) above the 2026 failures (T10c, T9)? Pass: yes for at least 3 of the 4. Going forward: agents' staked probabilities are calibrated on this round's ideas (stated 70% ideas pass about 70% of the time) once 2026 judges them.
- **Kill if:** Deflated 2025 scores rank the known 2026 failures above the known passes.
- **Novelty (1–5):** 4 for sports analytics.
- **Feasibility (1–5):** 4. Small code; the stakes part needs the lead to adopt it.
- **Callout?:** no.

## FIN-19: Risk-shifting when behind
- **Idea:** Fund managers who trail their rivals at mid-year take on more risk `[memory]`. Do hitters swing harder when their team trails, and pitchers nibble less when ahead? Measure each player's change in bat speed, swing length and zone rate with the score, and whether the change helps.
- **Why it might be true:** Down three in the eighth, a single is worth little and a home run a lot. A rational hitter trades contact for power. Some will do it and some will not, and it may not even work.
- **Compute:** `$PITCH/2023..2025`: `bat_speed`, `swing_length`, `bat_score_diff`, `inning`, `balls`, `strikes`, `batter`, `pitcher`, `zone`, `description`, `delta_run_exp`, `delta_home_win_exp`. Within batter, count and pitch-speed band: mean bat speed and swing length when trailing by 2 or more after the sixth, minus tied or one-run games. For pitchers: zone rate and fastball rate when leading by 4 or more against close games. Outcome: whiff rate, `estimated_woba_using_speedangle` on contact, and win expectancy change per plate appearance in those states against the hitter's own baseline.
- **Beats what:** Nothing public. Savant publishes average bat speed; nobody publishes its response to the score `[memory]`.
- **Test:** League effect on 2023 to 2024, check on 2025. Trait test: split-half reliability of each hitter's shift, pass 0.2. Value test: hitters who shift more gain more win expectancy per plate appearance when trailing than their baseline says, interval excluding zero. Judge on 2026: `unified_2026` has bat speed; the score comes from the feed.
- **Kill if:** No league shift beyond 0.2 miles an hour and no reliable personal shift.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4. Bat tracking covers about two and a half seasons.
- **Callout?:** yes. "Down three, he is swinging two miles an hour harder than he does in a tie game. He is one of the few who changes his swing for the score."

## FIN-20: Game-plan alpha (active share)
- **Idea:** Measure how far a pitcher's mix today departs from his usual mix, and whether the departure points at tonight's lineup's weak factors. A departure that points the right way is a game plan. Credit it to the pitcher, the catcher or the club.
- **Why it might be true:** Fund research separates managers who hug the index from those who depart from it, and asks whether the departures pay `[memory]`. A pitcher who throws his season mix to everyone is an index fund. One who tailors is active. Tailoring should pay only if it is aimed well.
- **Compute:** Needs FIN-01's exposure sheets. `$LAB/unified_2023..2025`: pitcher's mix vector by factor today (first 40 pitches) minus his prior-30-day mix against the same hands = the active vector. Lineup weakness vector = plate-appearance-weighted per-factor alphas of the nine starters. Alignment = the dot product of the active vector with the negative of the weakness vector, scaled. Group by `fielder_2` (catcher, from `$PITCH`) and by team.
- **Beats what:** Catcher framing as the public measure of a catcher's hidden value `[memory]`; ledger D3 (catcher game-calling via two-strike results). The earlier study found unpredictability does not pay overall; this asks about aim, not randomness.
- **Test:** Today's baseline residual for the lineup against this pitcher, on alignment, 2023 to 2024 fit, 2025 check, 2026 judge (catcher from the feed). Pass: top against bottom fifth of alignment differ by 8 points, interval excluding zero. Then catcher-level and team-level reliability of mean alignment (split-half 0.3) and whether it follows a catcher who changes teams.
- **Kill if:** Aligned departures do no better than unaligned ones. That would say hitter weakness sheets are too noisy to plan against, which bears on FIN-01 and FIN-07 too.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. Two-stage; noise compounds.
- **Callout?:** yes. "He has doubled his changeup use tonight, and this lineup is the worst in the league against changeups. That is a plan."

## FIN-21: The bat speed tape
- **Idea:** The first pass found a pitcher's fastball speed today, against his own normal, predicts the rest of his outing. Do the same for hitters: his hardest swings in his first two plate appearances, against his normal, as a read on him today and this week.
- **Why it might be true:** Bat speed is a physical reading taken before the result, as velocity is. A sore wrist, a tired body or a day game after a night game should show in the swing before the box score. Recent exit velocity failed (T14), but exit velocity depends on contact; bat speed does not.
- **Compute:** `$LAB/unified_2024..2025`: `bat_speed` on competitive swings (keep his top 90% by speed to drop checked swings), adjusted for count and pitch `speed` band within hitter. Today's reading = mean of adjusted bat speed over his swings in the first two plate appearances minus his prior-60-day mean. Outcome: baseline residual in his later plate appearances today, and in his next five games.
- **Beats what:** Rolling xwOBA and rolling exit velocity ("hard-hit rate over his last 15 games"), which Savant and broadcasts quote `[memory]`.
- **Test:** 2024 fit, 2025 check, 2026 judge. Pass: top against bottom fifth of the reading differ by at least 10 points in later plate appearances that day, interval excluding zero. One variant only (first two plate appearances; the five-game window is a second, stated outcome). 2026 bat speed has not been used by any earlier judged test, so this is fresh.
- **Kill if:** The gap is under 5 points with an interval covering zero.
- **Novelty (1–5):** 3. Bat speed trends are discussed `[memory]`; a same-day tape with a held-out test is the natural twin of T10 and has not been run.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "His swings tonight are two miles an hour under his usual. On nights like that, hitters lose about ten points."

## FIN-22: Who gets the leverage
- **Idea:** A manager has a fixed supply of high-pressure moments and a set of relievers. Score each manager by how well he puts his best rested arms into the biggest moments, compared with the best he could have done that night.
- **Why it might be true:** Capital should go where the return is highest. Teams that beat their run differential often do it in the bullpen `[memory]`. That gap is usually called luck. Some of it may be allocation.
- **Compute:** `$WARDATA/events` 1998 to 2025: reliever appearances with entry leverage (`li` at first batter by `pitcher`, `gid`), rest days, and each reliever's quality (prior-365-day baseline residual allowed, shrunk). Actual score = sum of leverage × quality over relief plate appearances. Best feasible score = assign rested relievers to that game's relief plate appearances in descending leverage with full hindsight, one stint each. Efficiency = actual ÷ feasible, by team-season and manager. Also a no-hindsight target: the assignment a simple rule (best arm when leverage first passes 1.5) would give.
- **Beats what:** FanGraphs' shutdowns and meltdowns and average leverage by reliever (`gmLI`) `[memory]`; and the save rule as the implicit allocation.
- **Test:** Team wins beyond the runs-scored-and-allowed expectation (`$WARDATA/team_targets.parquet`) on efficiency, controlling for bullpen quality, team-seasons 1998 to 2025 with leave-one-season-out. Manager trait: year-to-year correlation for managers who stay, pass 0.25, and it follows managers who change teams. Judge on 2026 from the feed. Pass: one standard deviation of efficiency is worth at least 0.5 wins, interval excluding zero.
- **Kill if:** Efficiency has no year-to-year carry by manager and explains none of the win gap.
- **Novelty (1–5):** 3. Bullpen-use grading exists in pieces `[memory]`; scoring against a feasible best with rest limits is less common.
- **Feasibility (1–5):** 4.
- **Callout?:** yes. "This is the highest-pressure moment of the night and their best reliever is rested and sitting. This manager finds his best arm for the big spot less often than any other."

## FIN-23: A personal forgetting rate
- **Idea:** Projection systems weight a player's recent seasons with the same fixed weights for everyone. Give each player his own rate of forgetting: fast for those whose skills are moving, slow for the settled.
- **Why it might be true:** Volatility is not constant across assets or over time, and good filters adapt to it. A 23-year-old who rebuilt his swing is a different asset from a 31-year-old who has been the same for six years. Old data on the first misleads; on the second it helps.
- **Compute:** `$WARDATA/events` 1998 to 2025 by batter and month: strikeout rate, walk rate, home runs per contact, wOBA. A Kalman filter (a running estimate that balances the last estimate against new data) per player and stat, where the size of the allowed month-to-month drift is a function of age, change in his plate-appearance share, team change, and (2023 on) FIN-03 alarms from `$LAB`. Fit the drift function by maximum likelihood on 1998 to 2019, hand-written with numpy.
- **Beats what:** Marcel, the public fixed-weight projection (weights 5, 4, 3 on the last three seasons, with regression and an age nudge) `[memory]`.
- **Test:** Rest-of-season and next-season wOBA error against Marcel, built on 1998 to 2019, checked on 2020 to 2025, judged on 2026. Pass: 1.5% lower squared error overall and at least 4% lower for players under 26 or flagged by an alarm, intervals excluding zero.
- **Kill if:** No gain over Marcel overall. Marcel is famously hard to beat `[memory]`, and the first pass's tournament warns that season-level ground is crowded.
- **Novelty (1–5):** 2. Commercial systems likely do versions of this `[memory]`; the test of whether physical-change alarms should speed forgetting is the fresh part.
- **Feasibility (1–5):** 3. Hand-written filter and likelihood fit; inside the time budget if monthly.
- **Callout?:** no.

## FIN-24: The hook as an option to exercise
- **Idea:** Leaving a starter in is holding an option; pulling him is exercising it. From today's signs, compute the point at which the expected cost of the next batter with him exceeds the cost with the bullpen. Then measure each manager's habit of exercising early or late against that line.
- **Why it might be true:** The first pass showed strikeouts so far and speed today predict the rest of an outing. Managers mostly pull on pitch count and on runs just allowed `[memory]`. If so, the line they use and the line the signs give will differ in a steady, measurable way.
- **Compute:** `$LAB/unified_2023..2025` and `$WARDATA/events`. Expected rest-of-outing wOBA for the starter from batters faced, look (times through), strikeout shortfall (T12), speed against norm (T10), and FIN-13's command meter. Bullpen alternative: the baseline for the reliever who actually came in next, or the team's rested average. Gap = starter expectation minus bullpen. For each hook, the gap at the moment of the hook and at each of the prior six batters. Manager number = mean gap at the hook (positive means he waits too long) and the runs given up between the line and the hook.
- **Beats what:** Pitch count as the public guide; ledger G2 proposes the comparison. This adds the stopping line, the per-manager lateness, and the reference effects below.
- **Test:** Fit expectations on 2023 to 2024, check 2025. Do batters faced after the line was crossed produce the predicted excess (within half of predicted, interval excluding zero)? Is manager lateness reliable year to year (0.3)? Behavioural check from the lens: are hooks later than the line when the starter needs one more out for a win (two outs in the fifth with a lead), by at least 5 points of gap? Judge on 2026 from the feed. This leans on T10 and T12, which 2026 already judged, so it is only partly fresh.
- **Kill if:** Batters faced after the line do no worse than the bullpen alternative. Then managers know something the signs do not.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4.
- **Callout?:** yes. "By tonight's signs he was past the line two batters ago: short on strikeouts, a mile and a half down. This manager waits longer than most."

## FIN-25: Short velocity
- **Idea:** League fastball speed rises a little every year `[memory]`. A hitter whose results fall off steeply against the fastest pitches is exposed to that trend, as a bond is to rising rates. His exposure, times the trend, forecasts how he ages.
- **Why it might be true:** Bat speed falls with age and reaction time does not improve. A hitter who already loses the most against 97 will see more of it each year and handle it worse each year. Standard ageing curves give everyone the same slope.
- **Compute:** `$LAB/unified_2023..2025`. Per hitter-season: slope of `dre` per pitch (and whiff per swing) on `speed` for four-seam and sinker groups, within hand match-up and zone bucket, shrunk. That slope is his velocity beta. League trend: change in the share of fastballs at 96 or more that he faced, year on year. Forecast term = beta × change in exposure, plus beta × age.
- **Beats what:** A single ageing curve by age, and Savant's run value against fastballs by speed band, which is descriptive `[memory]`.
- **Test:** Next-season wOBA change on the forecast term, controlling for age, this season's wOBA, xwOBA and bat speed: 2023 to 2024 and 2024 to 2025 pairs to develop, 2025 to 2026 to judge. Pass: partial correlation 0.1 with interval excluding zero, same sign in all three pairs. Only three pairs exist, so state the low power.
- **Kill if:** Velocity beta is not reliable (split-half under 0.3), or it adds nothing once bat speed is known.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "He is the hitter in this lineup most hurt by pure speed, and this reliever averages 99."

## FIN-26: The threat premium
- **Idea:** A fast runner on first is an option the defence has to pay for even if he never runs: more fastballs, quicker deliveries, a first baseman held on the bag. Measure what the batter collects from that, and credit it to the runner.
- **Why it might be true:** The holder of an option is paid by the other side's fear of its use. With the 2023 limits on pick-off throws and the bigger bases `[memory]`, the threat got more real. If the batter sees more fastballs and a hole on the right side, his numbers rise, and the standard books give the runner nothing for it.
- **Compute:** `$PITCH/2023..2025`: pitches with `on_1b` filled and `on_2b` empty. Runner's threat = his sprint speed (`$WARDATA/savant/sprint_<year>.csv`) and his steal attempt rate per chance (from `$WARDATA/events` `sb2`, `cs2`). Within pitcher × batter hand × count group: fastball rate (`pitch_type`), `release_speed`, zone rate, and `estimated_woba_using_speedangle` and `delta_run_exp` to the batter, on the runner's threat. Compare with the same pitchers with a slow runner on first.
- **Beats what:** Base-running runs (steals plus advances), which is all a runner is credited with on any public site `[memory]`. "The Book" found the batter is, if anything, slightly hurt by a base-stealing threat under the old rules `[memory]`; this re-asks it under the new rules with pitch data. The earlier value-discovery study covered base-running credit on plays that happened; this is credit for plays that did not.
- **Test:** 2023 to 2024 to develop, 2025 to check. Judge on 2026 from the feed (runners) and `unified_2026` (pitches). Pass: top against bottom threat third shifts fastball rate by 2 percentage points and batter `dre` by at least 0.3 runs per 100 pitches, intervals excluding zero, bootstrap over games.
- **Kill if:** Fastball rate moves but batter value does not, or moves the wrong way, as the older finding says.
- **Novelty (1–5):** 3. An old question, new rules and new data.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "He has not moved, but he is working: with him on first this pitcher has thrown eight fastballs in nine pitches."

---

## My top 5

1. **FIN-12 Running from a pitch.** It is cheap, has a clean placebo (the loud out), is new, and is a callout a fan can check with their own eyes during the game.
2. **FIN-14 The lineup slot as a price.** It uses 28 seasons that are already processed, asks something nobody has asked, and a pass would mean the manager's pencil knows more than the stat line.
3. **FIN-21 The bat speed tape.** It is the hitter twin of the one family of findings that has survived 2026, it needs one variant, and 2026 bat speed is untouched by earlier tests.
4. **FIN-16 The arbitrage clock.** It turns the lab's known facts into sizes that are right for this year, feeds the trust labels directly, and its failure would still save work.
5. **FIN-01 The pitch factor model.** FIN-07, FIN-08, FIN-20 and FIN-25 all stand on it, so its reliability check decides a fifth of this list in one run.

Runner-up: **FIN-02 Beta to the run environment**, the most novel idea here, with natural experiments in 2019 and 2021 already sitting inside the development data.
