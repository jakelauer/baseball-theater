# Lens: the discovery machine itself (MAC)

Twenty-six ideas. Twelve are about how the machine keeps inventing and checking measures every season (MAC-01 to MAC-12). Fourteen are concrete measures I would expect such a machine to find first (MAC-13 to MAC-26).

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

Terms used once and then assumed:

- **Baseline residual**: what a plate appearance produced, minus what the shared baseline expected from who was batting, who was pitching and their hands (`r_registered` and `r_tough` in `$LAB/retro_pa_residuals.parquet`).
- **wOBA**: one number for a hitter's result per plate appearance, on a scale where .320 is about average. A "point" is .001.
- **Rest of outing**: every plate appearance the same pitcher faces later in the same game.
- **Own norm**: the player's average on earlier days only, built with `harness.prior_cum` or `harness.window_before_day` so nothing peeks at the future.
- **Frozen season**: 2026 now, 2027 later. Nothing is tuned on it.

Data checks I made (schemas and null rates only, 2025 and earlier): `$PITCH` has `miss_distance` filled on swinging strikes; bat tracking (`bat_speed`, `attack_angle`, `intercept_ball_minus_batter_pos_y_inches`) covers about 20% of 2023 pitches and 46% of 2025 pitches; `arm_angle` is 99% filled; the `umpire` column is empty, so the home-plate umpire must come from Retrosheet `umphome` joined by game. The Retrosheet plays files carry the pitch string `pitches` for every plate appearance.

A warning on freshness. The first pass already judged "today against own norm" for strikeouts, fastball speed and whiff rate on 2026. Ideas below that are children of that template are marked **not fresh on 2026**; their honest judge is 2027.

---

## MAC-01: The template grammar (actor × signal × norm × horizon)
- **Idea:** Replace the first tournament's grammar ("rate of this event in that context, by season") with one built from the shape of the only things that passed: *an actor's signal so far today, compared with his own norm, predicting a short horizon*. The generator fills four typed slots and emits every legal combination.
- **Why it might be true:** The 420-candidate tournament searched season-level ground and found nothing. Three of four survivors of the first pass share one shape. A grammar that only emits that shape searches where the room is.
- **Compute:** Slots. Actor: pitcher, batter, catcher (`fielder_2`), lineup, bullpen, umpire (`umphome`). Signal: any typed primitive from `$LAB/unified_*.parquet` (`speed`, `px`, `pz`, `last`, `ls`, `la`, `bat_speed`, `dre`) or `$PITCH` (release, spin, `arm_angle`, `miss_distance`) through a typed reducer (mean, spread, slope over pitch number, share). Norm: own prior 30 days, own career, league by role. Horizon: next pitch, rest of plate appearance, rest of inning, rest of outing, next game. A type checker rejects nonsense (a rate of a rate, feet minus miles per hour). Expect roughly 6 × 40 × 3 × 5 = 3,600 legal candidates before pruning.
- **Beats what:** The first pass's own tournament (`poc/analytics/poc-metric-tournament/tournament.py`), and the public standard for "who is he today", which is pitch count plus the box-score line.
- **Test:** Develop on 2023–2025. Count how many candidates pass a Benjamini-Hochberg cut (a standard correction for many tests) at 10% on 2023–2024 and keep sign and at least half their size on 2025. Pass mark: at least 5 survivors that are not near-copies of strikeouts, speed or whiffs today (correlation with each below 0.5), and at least 2 of them pass a pre-registered 2027 test.
- **Kill if:** Survivors are all near-copies of the three known signals, or the survivor count is within chance (compare with MAC-03's decoys).
- **Novelty (1–5):** 4. Automated feature grammars exist in finance and machine learning [memory]. I know of no public baseball tournament whose grammar is typed around within-game horizons [memory].
- **Feasibility (1–5):** 4. One pass over 2.1M pitches per candidate is cheap if features are built in one grouped sweep; cap at one core by batching 200 candidates per run.
- **Callout?:** No (it is the engine). Its children are callouts.

## MAC-02: A yearly false-discovery budget that winners refill
- **Idea:** Give the machine one error budget per season instead of a fresh 5% per study. Every test spends some. A confirmed discovery earns some back. Families are tested before their members.
- **Why it might be true:** The tournament showed 9 pitcher "hits" where chance gives 8. A fixed batch correction punishes the machine for being curious. A sequential budget (known as alpha-investing or online false discovery control [memory]) lets a machine that tests all year stay honest without knowing in advance how many tests it will run.
- **Compute:** A ledger file with one row per test: family, parent, p-value from `harness.cluster_boot` or `harness.slope_boot`, wealth before and after. Rule: start wealth 0.10; each test bids a fraction; a rejection pays back a fixed reward. Hierarchy: first test the family's pooled statistic (for example "any release-point signal"); only if it passes may its members be tested. Replay the 420 tournament candidates and the 19 ledger rows T1–T17 through the ledger in their real order to see what it would have kept.
- **Beats what:** Benjamini-Hochberg applied once per batch (`harness.bh`), which is what the first pass used.
- **Test:** On replay (2023→2024 explore, 2025 as judge): the budget method must keep bat speed and top exit velocity, keep strikeouts-today, and admit no candidate that fails on 2025. Then on synthetic data with planted effects (MAC-03): realised false discovery share at or under 10% with more true finds than the batch method at equal error.
- **Kill if:** It finds fewer true planted effects than batch correction at the same realised error, or the order of testing changes the survivors so much that two shuffles agree on under half.
- **Novelty (1–5):** 3. The statistics are published [memory]; applying a standing budget to a sports metric lab is, as far as I know, new.
- **Feasibility (1–5):** 5. It is bookkeeping.
- **Callout?:** No.

## MAC-03: Decoys and planted truths in every tournament
- **Idea:** Every batch of candidates carries two kinds of spies: decoys (real features with the link to outcome deliberately broken) and plants (fake effects of known size injected into a copy of the data). The share of decoys that "pass" is the measured false-alarm rate. The share of plants found is the measured power.
- **Why it might be true:** The first pass could say "chance gives 8" only by theory. With decoys the machine measures it, including the part theory misses: correlated candidates, leaky features and optimistic intervals. Plants answer the question nobody could answer after the tournament: was there nothing to find, or could we not have seen it?
- **Compute:** Decoy for each candidate: the same feature computed for the *same pitcher in a different game* (shuffle `game_pk` within pitcher-season in `$LAB/unified_*.parquet`), or for the opposing starter of the same game. Plant: add `k` points of wOBA to `woba` in rows where a chosen candidate is in its top fifth, for k in 3, 6, 12, 25. Run the full pipeline blind to which is which.
- **Beats what:** Nominal p-values with Benjamini-Hochberg, and the "knockoff" idea from the statistics literature [memory] which this adapts with baseball-shaped decoys.
- **Test:** On 2023–2025: decoy pass rate must match the stated error rate within its interval; report the smallest plant found 80% of the time. Pass mark: the machine can detect a 12-point rest-of-outing effect at 80% power. If not, say so in every null it reports.
- **Kill if:** Decoys pass at more than twice the stated rate (the pipeline leaks), or the detection floor is above 25 points (the in-game tournament is underpowered and nulls mean nothing).
- **Novelty (1–5):** 4. The earlier study listed "rule changes as planted truth" (R3A-5) and did not run it; this differs by planting synthetic effects of chosen size and by using same-player-other-game decoys. I know of no public sabermetric work that reports its measured detection floor [memory].
- **Feasibility (1–5):** 5.
- **Callout?:** No.

## MAC-04: The placebo twin
- **Idea:** No measure is tested alone. The generator must emit, with each candidate, a twin that keeps the arithmetic and breaks the mechanism. A candidate passes only by beating its twin on the frozen season.
- **Why it might be true:** The strikeouts-today finding was misread four times in one afternoon. What settled it was a placebo (hits allowed, at −4 points). Making the twin mandatory turns that rescue into routine.
- **Compute:** Twin rules by slot of MAC-01. Actor twin: the *other* team's pitcher today, or a teammate. Time twin: the signal from the pitcher's *previous* game placed in today's slot. Outcome twin: predict the half-inning *before* the signal was measured. All from `$LAB/unified_*.parquet` keys `game_pk`, `pitcher`, `at_bat`, `inning`.
- **Beats what:** Single-arm significance tests; ad hoc robustness checks.
- **Test:** Re-run T1–T17 from `poc/analytics/LEDGER.md` with automatic twins on 2025 and earlier. Pass mark: every X-graded row is rejected by the twin rule alone, and T6, T7, T10, T12 survive it.
- **Kill if:** The twin rule rejects a finding that later replicates on 2027, more than once in ten.
- **Novelty (1–5):** 3. Negative controls are standard in epidemiology [memory]; auto-generating them from a typed grammar is the new part.
- **Feasibility (1–5):** 5.
- **Callout?:** No.

## MAC-05: The novelty meter
- **Idea:** Before any outcome test, score each candidate on how much of it the public library already explains. Novelty is one minus the share of its variance explained by every public-style stat we can rebuild. Low-novelty candidates are dropped or renamed as "already known".
- **Why it might be true:** The tournament's only survivors were bat speed and top exit velocity, which Savant publishes. A machine that cannot tell new from known wastes its error budget and embarrasses itself.
- **Compute:** Build a public-stat library from our own files, one function per stat, at the grain the candidate uses (player-season, player-game, pitch): strikeout, walk, chase, whiff, zone, first-pitch-strike, barrel and hard-hit rates, average and 90th-percentile `ls`, `xwoba`, ground-ball rate, fastball `speed`, `pfx_x`, `pfx_z`, `release_extension`, `arm_angle`, sprint speed and outs above average from `$WARDATA/savant/`. Regress the candidate on the library (use `harness.ols`, plus squares); novelty = 1 − R² out of sample by player.
- **Beats what:** A human saying "I think FanGraphs has that".
- **Test:** Sanity on 2023–2025: bat speed in ten contexts must score under 0.2 against a library containing bat speed; strikeouts-today-minus-norm must score above 0.5 against season stats. Pass mark for the tool: among MAC-01 survivors, the low-novelty half adds less out-of-sample explanation over the public set than the high-novelty half.
- **Kill if:** Novelty score has no relation to added explanation (then it is decoration).
- **Novelty (1–5):** 4. I know of no public "is this stat new" checker [memory].
- **Feasibility (1–5):** 4. The library is a week of careful work; a second, text-side check (an agent searching glossaries) would need the network and is out of scope here.
- **Callout?:** No.

## MAC-06: One currency for every measure: bits per plate appearance
- **Idea:** Score every measure, old or new, by how many bits it saves when predicting the next plate appearance's outcome (out, strikeout, walk, single, extra bases, home run). The machine's library then has one total, and each new measure has one price.
- **Why it might be true:** The first pass compared measures by "points of wOBA between top and bottom tenths", which cannot be added across measures and rewards extreme tails. Log loss (the average surprise of a forecast, in bits) adds up, punishes overconfidence, and lets a strikeout-only signal be worth something even when wOBA barely moves.
- **Compute:** From `$WARDATA/events/<year>.parquet` flags `k`, `walk`, `hbp`, `single`, `double`, `triple`, `hr`, build a six-class outcome. Base forecast: a multinomial version of `pa_baseline.pa_with_baseline` (batter, pitcher, hands, park `site`). A measure's price = base log loss minus log loss with the measure added, on later seasons, per 1,000 plate appearances, with a bootstrap over games.
- **Beats what:** Decile gaps in wOBA (`harness.decile_gap`); R² on season wOBA.
- **Test:** 1998–2022 fit, 2023–2025 score. Pass mark: the ranking of T1–T13 by bits matches their ledger grades (dead ones at zero within interval), and the method prices strikeouts-today above hits-today.
- **Kill if:** Bits and decile gaps rank every candidate the same (then it adds nothing), or prices are not additive within 20% when two unrelated measures are combined.
- **Novelty (1–5):** 3. Log loss is common in forecasting [memory]; a public ledger of stats priced in bits is not something I have seen [memory].
- **Feasibility (1–5):** 4. A multinomial fit on 5M rows needs hand-written iteration; do it by residual boosting on class indicators.
- **Callout?:** No. But it gives each callout's trust label a number.

## MAC-07: Forecast the machine: every idea carries a stated chance of passing
- **Idea:** Each agent that proposes an idea must write a probability that it passes its pre-registered test, and a predicted effect size. After judging, the machine scores the proposers. Budget next season flows to lenses, agents and templates whose forecasts were both right and bold.
- **Why it might be true:** This is the direct answer to "is the machine itself improving". Hit rate alone can be gamed by proposing safe copies. Calibration (did 30% ideas pass 30% of the time) with a novelty weight (MAC-05) cannot.
- **Compute:** Add three columns to the ledger: `p_pass`, `predicted_effect`, `novelty`. Season scorecard: Brier score (mean squared gap between stated chance and pass/fail) per proposer; novelty-weighted yield = sum of (passed × novelty × bits from MAC-06) per 100 dollars; share of last year's supported measures that still pass this year (survival); detection floor from MAC-03. A simple bandit splits next year's budget in proportion to yield with a floor for exploration.
- **Beats what:** Counting discoveries; the first pass's letter grades alone.
- **Test:** Backfill honestly impossible for the first pass, so start now: every idea in this ideation round gets a `p_pass` before any is run. Pass mark after the 2027 judging: proposers' Brier score beats a constant "15% of ideas pass" forecast, and the top-yield lens of 2026 is in the top half in 2027.
- **Kill if:** Stated chances carry no information (Brier no better than the constant) for two seasons running.
- **Novelty (1–5):** 4. Forecasting tournaments score human forecasters [memory]; scoring a metric-inventing machine's own proposers is new to me.
- **Feasibility (1–5):** 5.
- **Callout?:** No.

## MAC-08: Residual factor mining (find the axes, then name them)
- **Idea:** Instead of listing players the baseline misses (the residual atlas, P12), factor the misses. Build a batter-by-context table of mean residuals and a pitcher-by-context table, take their main axes, and treat each stable axis as an unnamed skill for an agent to name and test.
- **Why it might be true:** One player's residuals are noise. But if many players' residuals move together across the same contexts, that shared direction is a trait the baseline lacks. Factoring pools strength across players, which a per-player list cannot.
- **Compute:** `$LAB/retro_pa_residuals.parquet`: mean `r_tough` by `batter` × cell, where cells cross `look` (time through the order), `outs_pre`, `any_on`, `risp`, score state `lead`, plus pitcher-cluster cells from Statcast seasons (pitcher clusters from `arm_angle`, fastball `speed`, movement). Shrink each cell by its count. Singular value decomposition written with numpy on odd seasons; project even seasons. An axis is "stable" if a player's score on it correlates above 0.3 between odd and even seasons.
- **Beats what:** P12's per-player clustering; public platoon and times-through-order splits, which are one hand-picked axis each.
- **Test:** Axes found on 1998–2014 must show odd/even stability above 0.3 on 2015–2025 for *other* players, and adding the top three axis scores must cut baseline error on 2025. Pass mark: at least one stable axis that is not handedness or times through the order.
- **Kill if:** The only stable axes are the two known ones (pitcher platoon, times through the order), or stability falls under 0.15 out of era.
- **Novelty (1–5):** 4. Matrix factoring of batter–pitcher matchups has been tried in public work [memory]; factoring *baseline residuals by context* to discover unnamed traits is, I believe, new.
- **Feasibility (1–5):** 4. 5M rows, small matrices.
- **Callout?:** No (idea source). An axis that survives becomes one.

## MAC-09: Three-era replication instead of one p-value
- **Idea:** For anything computable from Retrosheet, do not trust a single explore/confirm split. Split 1998–2025 into three eras, run discovery separately in each with separate random seeds, and keep only measures found independently in all three with the same sign and similar size.
- **Why it might be true:** Twenty-eight seasons of pitch strings and play-by-play is the machine's biggest unused asset: about 5M plate appearances. A chance finding rarely repeats three times. An effect that exists only in one era is a fact about that era (and may itself be a story: see MAC-10).
- **Compute:** Eras 1998–2006, 2007–2015, 2016–2025 from `$WARDATA/retrosheet/<year>plays.zip` (`pitches`, `count`, `balls`, `strikes`) and `$WARDATA/events/<year>.parquet`. Each era runs the MAC-01 grammar restricted to pitch-string primitives (called strike C, swinging S, foul F, ball B, in play X, pickoff throws 1/2/3). Keep candidates significant at 5% in each era with sign agreement; joint chance under the null is about 0.05³ × ¼.
- **Beats what:** One-shot correction across a batch (the first tournament's design).
- **Test:** Pass mark: at least 3 triple-replicated candidates that are not near-copies of strikeouts-today, each then pre-registered for 2026 (these are fresh on 2026 if their template was not judged there).
- **Kill if:** Decoys (MAC-03) triple-replicate at more than 1 in 1,000, or nothing but known effects replicates.
- **Novelty (1–5):** 3. Replication across eras is good practice, rarely automated [memory].
- **Feasibility (1–5):** 4. Parsing 28 pitch-string seasons is the cost: about 100 MB of CSV each, read in chunks with only needed columns.
- **Callout?:** No.

## MAC-10: The half-life registry (how fast does a fact go stale, and is the league eating it?)
- **Idea:** Every measure in the registry gets two measured decay times. In-game: how many batters until today's signal stops predicting. Across years: how fast the league-wide effect is shrinking. A shrinking effect is a sign teams have found it.
- **Why it might be true:** The third-time penalty fell from about 21 points to 13 after 2023. That is the league adapting. A machine that tracks decay can retire measures before they mislead, and can report "teams have stopped paying for this" as a finding in itself.
- **Compute:** In-game: for strikeouts-today and speed-today, regress the residual of batter n+j on the signal through batter n, for j = 1…12 (`$LAB/retro_pa_residuals.parquet`, `$LAB/unified_*.parquet`); fit an exponential. Across years: the yearly effect size 1998–2025 with a bootstrap, and a slope. Flag any registry measure whose yearly slope interval excludes zero.
- **Beats what:** Static stats with no expiry; the public habit of quoting an effect measured a decade ago.
- **Test:** Fit the yearly slope on 1998–2022 for times-through-order, pitcher platoon and strikeouts-today; predict the 2023–2025 size. Pass mark: slope forecast beats "same as the long-run average" on squared error for at least two of three.
- **Kill if:** Yearly effects are indistinguishable from flat plus noise for every measure.
- **Novelty (1–5):** 4. Decay of market anomalies after publication is studied in finance [memory]; a decay registry for baseball facts is new to me.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "The third-time-through penalty is about a third smaller than it was five years ago, so this is less of an emergency than the old numbers say."

## MAC-11: The swap simulator as a referee
- **Idea:** Build a plain season replayer (a base-out Markov chain that draws each plate appearance from player rates) and use it to *grade measures*: a measure is real to the extent that adding it makes the simulator better at predicting what actually happened when a team was forced to swap one player for another.
- **Why it might be true:** Injuries and trades are natural experiments. If a new measure truly captures value, then a simulator told about it should predict the team's runs after the swap better than one that only knows the public numbers. It ties measures to observed team outcomes, which is what the owner asked for.
- **Compute:** `$WARDATA/events/<year>.parquet` gives lineups by game (`batter`, `bat_f`, `lp`), states (`outs_pre`, `br1_pre`…), runs. Find swap events: a regular (top 9 in plate appearances) absent for 15+ straight team games, replaced by one main substitute. Simulate the team's runs per game in the absence window using prior-season rates, with and without the candidate measure adjusting those rates. Score against real runs from `$WARDATA/team_season.parquet` and game totals.
- **Beats what:** Sum of public wins above replacement for the two players (competitor only, never quoted per player); the earlier study's roster-change checks, which graded a fixed value model rather than using swaps to *rank candidate measures*.
- **Test:** Swaps 1998–2019 to build, 2021–2025 to score. Pass mark for the referee: it ranks the public set above a batting-average-only set by a clear margin (a sanity check), and separates at least one registry measure from its placebo twin.
- **Kill if:** Swap windows are too noisy to rank even batting average below the public set (the detection floor is too high to referee anything).
- **Novelty (1–5):** 3. Lineup simulators are old [memory]; using forced swaps as the scoring rule for a metric tournament is new to me.
- **Feasibility (1–5):** 3. Power is the worry: a 15-game window is about 60 plate appearances for the swapped slot. Pool hundreds of swaps.
- **Callout?:** No.

## MAC-12: Surprise clustering: the strangest outings become the hypotheses
- **Idea:** Score every pitcher outing and every batter game by how surprising it was under the full current library, then cluster the most surprising thousand by what was physically different that day. Each cluster is handed to an agent as a question, and the answer must be tested on outings not in the cluster.
- **Why it might be true:** The registry explains the ordinary. What it cannot explain is concentrated in days where something unmeasured happened (a new grip, a hidden injury, an umpire, the weather, a tipped pitch). Those days are where the next measure is hiding. Anomaly first, then hypothesis, then a fair test elsewhere.
- **Compute:** Surprise per outing = sum of squared standardised `r_tough` over its plate appearances, signed by direction (`$LAB/retro_pa_residuals.parquet` joined to `$LAB/unified_*.parquet` by game and pitcher). For the top and bottom 2% of 2023–2024 outings, compute day-minus-norm for every primitive: `speed`, `pfx` by pitch group, release point, `arm_angle`, spin, pitch mix, zone rate, first-pitch strikes, `umphome`. K-means written in numpy on those deltas. Label clusters by their largest deltas.
- **Beats what:** P12 (per-player persistent misses). This is per-day, and physical.
- **Test:** A cluster's defining delta, used as a feature on all 2025 outings, must predict the outing's residual. Pass mark: at least 2 cluster-derived features with a decile gap whose interval excludes zero on 2025 and that are not speed or strikeouts.
- **Kill if:** Clusters are explained by speed and whiffs alone, or cluster features have no gap on the full 2025 population (the earlier study's lesson: traits found among outliers fail on everyone).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** No (idea source).

---

The rest are concrete measures. For each I say which machine part would surface it.

## MAC-13: Miss distance today (is he missing by a lot or a little?)
- **Idea:** Among a pitcher's swinging strikes today, how far did the bat miss the ball, against his own norm? Big misses mean batters are fooled. Small misses mean they are close, and the whiffs may dry up.
- **Why it might be true:** A whiff is a yes/no reading of a continuous thing. Two pitchers with the same whiff count can be in very different shape. The continuous version should carry more information from fewer pitches, which matters early in a game. Found by: MAC-01 (signal = `miss_distance`, reducer = mean, norm = own).
- **Compute:** `$PITCH/2024.parquet`, `2025.parquet`: `miss_distance` where `description` is `swinging_strike` or `swinging_strike_blocked`, by `pitcher`, `game_pk`, through the first 12 batters (`at_bat_number`). Norm: his mean miss distance on earlier days by `pitch_type`. Feature: today's mean minus norm, weighted by pitch-type mix. Target: `r_tough`-style residual of wOBA and of strikeouts for the rest of the outing. Mirror for batters: his own miss distance today against his norm, predicting his later plate appearances.
- **Beats what:** Whiff rate today (T10b) and strikeouts today (T12), which are the first pass's own best; publicly, Savant's whiff rate.
- **Test:** Build on 2024, check on 2025, then pre-register for 2026. Pass mark: adds a decile gap of at least 8 points of rest-of-outing wOBA *after* controlling for whiff count and strikeouts so far, interval excluding zero. **Not fresh on 2026** as a template (today-versus-norm was judged there), though the column itself was never used; treat 2027 as the clean judge.
- **Kill if:** No gap after whiff count is controlled, or split-half reliability of a pitcher's season mean miss distance is under 0.3.
- **Novelty (1–5):** 4. Miss distance is a recent Savant field [read: `$PITCH` schema]; I know of no public in-game use of it [memory].
- **Feasibility (1–5):** 4. About 77,000 whiffs a season; 5 to 10 per starter through 12 batters, so it is noisy per game.
- **Callout?:** Yes. "He has eight swings and misses, but hitters are missing by under three inches. They are close. His usual miss is five."

## MAC-14: The spoil meter (two-strike fouls today)
- **Idea:** Count how often batters foul off a pitcher's two-strike pitches today, against his norm. A pitcher who cannot finish, and keeps getting spoiled, is about to pay in pitch count and in results.
- **Why it might be true:** The first pass found strikeouts carry and hits do not. A two-strike foul is the nearest miss to a strikeout that did not happen. It sits between whiff and contact, and nobody counts it. Found by: MAC-09, since pitch strings give 28 seasons.
- **Compute:** `$WARDATA/retrosheet/<year>plays.zip` column `pitches`: walk the string, track the count, count F (and foul variants) when strikes = 2, divide by two-strike pitches, by `pitcher` and `gid`, through 12 batters. Norm from earlier days. Target: rest-of-outing residual from `$LAB/retro_pa_residuals.parquet` (join on `gid`, `pitcher`).
- **Beats what:** Strikeouts today (T12); pitch count.
- **Test:** Discover in each of three eras (MAC-09), then 2026. Pass mark: 6 points of rest-of-outing wOBA between top and bottom fifths after controlling for strikeouts so far and pitch count, same sign in all three eras.
- **Kill if:** The effect vanishes once strikeouts so far are in the model (then it is the same signal).
- **Novelty (1–5):** 4. Two-strike foul rate as a season hitter skill is discussed [memory]; as a live pitcher signal against his own norm, I have not seen it.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Hitters have fouled off nine of his two-strike pitches. On a normal night that is four. He is not putting anyone away."

## MAC-15: Path to the count (is 1–2 always 1–2?)
- **Idea:** Test whether the route to a count matters beyond the count. Then give each hitter and pitcher a path-dependence score: how much more than the league his results depend on how the count was reached.
- **Why it might be true:** All public count stats treat the count as a full summary. But 1–2 reached by two fouls on fastballs is a hitter who is on time; 1–2 reached by a take and a wild swing is not. If path matters, every count-based number is leaving information out. Found by: MAC-09 n-gram mining.
- **Compute:** Retrosheet `pitches` 1998–2025: for each plate appearance and each pitch, the count and the ordered string so far. Outcome: final `woba` from the residuals file. Model 1: count only. Model 2: count plus features of the path (last result; number of fouls; any swinging strike; took a called strike). Player score: his own interaction between path features and outcome, shrunk.
- **Beats what:** Count-based run values (the standard table of run value by count, published widely [memory]).
- **Test:** League effect: three-era replication. Player trait: odd/even season reliability above 0.3, then 2026. Pass mark: path features cut out-of-sample log loss (MAC-06) and at least one path feature moves expected wOBA by 10 points at a fixed count.
- **Kill if:** Path adds under 2 points at every count once batter and pitcher are controlled.
- **Novelty (1–5):** 3. League-level looks at count path exist [memory]; a per-player path-dependence trait, I believe, does not.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Both strikes on him were foul balls straight back. Hitters who get to 1–2 that way do about fifteen points better than hitters who got here swinging through one."

## MAC-16: The tell meter (release-point gap between pitch types, today)
- **Idea:** Measure how far apart a pitcher's fastball and breaking-ball release points are today, against his norm. When the gap widens, batters should chase less and take better swings, because they can tell what is coming.
- **Why it might be true:** Tipping is real folklore and occasionally proven after the fact. A widening release gap is its simplest physical trace. The ledger's A3 uses release *consistency* to predict walks; this uses *separation between pitch types* to predict batter decisions. Found by: MAC-12 clusters, then MAC-01.
- **Compute:** `$PITCH`: `release_pos_x`, `release_pos_z`, `release_extension`, `arm_angle` by `pitcher`, `game_pk`, `pitch_type` group. Feature: distance between fastball centroid and breaking-ball centroid today, in units of his usual within-type spread, minus his norm. Targets, rest of outing: chase rate (swings at `plate_x`, `plate_z` outside `sz_bot`/`sz_top`), whiff rate on breaking balls, `delta_run_exp`.
- **Beats what:** Chase rate so far today; publicly, release-point consistency charts on Savant and "tunnelling" measures, which the earlier study found dead as season value.
- **Test:** 2023–2024 build, 2025 check, 2026 judge (fresh: no release feature was judged on 2026). Pass mark: top-fifth gap days show at least 1.5 percentage points lower chase on breaking balls for the rest of the outing, controlling for chase so far.
- **Kill if:** No change in batter decisions; or the gap is fully explained by fatigue (falls out when pitch number and speed drop are controlled).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes, carefully worded. "His curveball is coming out four inches lower than his fastball tonight, twice his usual gap, and hitters have stopped chasing it."

## MAC-17: Tonight's zone, measured by the third inning
- **Idea:** Estimate tonight's strike zone from the first three innings of called pitches, against the same umpire's norm and the league's, and use it to forecast walks and strikeouts for the rest of the game.
- **Why it might be true:** The earlier study found an umpire's zone repeats at 0.60 across games. A zone that is generous by the third inning should stay generous. Umpire report cards come out after the game; nobody tells the fan in the fourth inning what tonight's zone has been worth. Found by: MAC-01 with actor = umpire.
- **Compute:** `$PITCH` called pitches (`description` in `called_strike`, `ball`): expected strike chance from a league model on `plate_x`, `plate_z`, `sz_top`, `sz_bot`, `stand`. Feature: sum of (called − expected) through inning 3 by `game_pk`. Umpire prior from `umphome` in Retrosheet plays joined on date and teams. Target: walks and strikeouts per plate appearance, innings 4+, both teams, against baseline.
- **Beats what:** The umpire's career tendency alone (public umpire scorecards [memory]).
- **Test:** 2023–2024 build, 2025 check, 2026 judge (fresh). Pass mark: tonight's early zone predicts later called-strike surplus with slope above 0.3 *after* the umpire's career tendency, and moves later strikeout-minus-walk rate by 1 percentage point between top and bottom fifths.
- **Kill if:** Early-game zone adds nothing to the umpire's career number. Also weaker under the 2026 challenge system; say so.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. The Retrosheet join for the umpire is the fiddly part.
- **Callout?:** Yes. "The low strike has been called six times tonight where an average night gives two. Expect more strikeouts than usual from here."

## MAC-18: Timing adjustability (where he meets the ball as speed changes)
- **Idea:** For each hitter, measure how his contact point moves forward or back as pitch speed changes. A hitter whose contact point barely moves across a 15-mile-per-hour range is an adjuster. One whose contact point slides is guessing.
- **Why it might be true:** Being early on slow pitches and late on fast ones is the basic way hitters fail. The new bat-tracking fields give the contact point directly. The slope of contact depth on pitch speed is a clean, physical, one-number trait that a symbolic search over primitives would find as a ratio of covariances. Found by: symbolic regression over bat-tracking primitives.
- **Compute:** `$PITCH/2024.parquet`, `2025.parquet`: `intercept_ball_minus_batter_pos_y_inches` on swings, regressed within `batter` on `release_speed` (and `pitch_type` group). Trait = slope and residual spread. Also the same slope inside one game for the live version.
- **Beats what:** Savant's squared-up rate and bat speed; whiff rate by pitch type.
- **Test:** Trait from 2024, outcome 2025; then 2025 → 2026. Pass mark: partial correlation of at least 0.12 with next-season wOBA after wOBA, xwOBA, strikeout and walk rates, age and bat speed, and split-half reliability above 0.5. **Partly not fresh on 2026**: the tournament already ran a season-level 2025 → 2026 test for hitters, so count this as one more variant in that family.
- **Kill if:** Reliability under 0.4, or no added value over bat speed plus whiff rate.
- **Novelty (1–5):** 4. The intercept fields are new [read: `$PITCH` schema]; I have not seen a per-hitter speed slope published [memory].
- **Feasibility (1–5):** 4. Two seasons only.
- **Callout?:** Yes. "He meets the fastball and the changeup in almost the same spot. Only a handful of hitters do that."

## MAC-19: Residual twins (comparables by how the model misses them)
- **Idea:** Find each player's nearest neighbours not by their stats but by the pattern of how the baseline misses them across contexts. Then forecast his future miss from what happened next to his twins.
- **Why it might be true:** Comparable-player systems match on stats, age and body [memory]. But two hitters with the same line can be missed by the model in opposite ways. Players missed the same way probably share an unmeasured trait, and that trait's future is visible in the twins who are older. Found by: MAC-08 axes.
- **Compute:** From MAC-08, each player-season's vector of shrunk residuals by context. Distance = cosine. For player-season t, take the 20 nearest twins from seasons before t and average their residual in season t+1.
- **Beats what:** Marcel-style projection (weighted three-year average with ageing, a public standard [memory]) and stat-based comparables.
- **Test:** Twins from 1998–2018; score on 2019–2025. Pass mark: twin forecast correlates with next-season baseline residual at 0.10 or more, interval excluding zero, beating the player's own prior residual.
- **Kill if:** Twin forecast is no better than own prior residual.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** No.

## MAC-20: Reserve (how much harder can he throw when he needs to?)
- **Idea:** For each pitcher and game, measure the gap between his cruising fastball and his top few. A pitcher with reserve left can reach back with men on. One whose top and cruising speeds have met has nothing left.
- **Why it might be true:** Speed against own norm passed on 2026. But average speed hides effort. The shrinking gap between a pitcher's 95th-percentile and median fastball inside a game is a fatigue gauge that does not need his season norm, so it works on debut day. Found by: MAC-01 with reducer = spread.
- **Compute:** `$LAB/unified_*.parquet`: fastball `speed` by `pitcher`, `game_pk`; rolling last-15-fastballs 95th percentile minus median; also speed with runners in scoring position minus speed with bases empty (base state from `$PITCH` `on_2b`, `on_3b`). Target: rest-of-outing residual and next-inning `dre`.
- **Beats what:** Fastball speed against own norm (T10); pitch count.
- **Test:** 2023–2024 build, 2025 check. **Not fresh on 2026** (child of T10); pre-register for 2027. Pass mark: 8 points of wOBA between fifths after controlling for speed-versus-norm and pitch count.
- **Kill if:** Reserve is fully explained by average speed today.
- **Novelty (1–5):** 3. Velocity by leverage has been written about [memory]; a live reserve gauge has not, to my knowledge.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "Early on he had two miles an hour in his pocket for big spots. In this inning his hardest pitch and his average pitch are the same."

## MAC-21: Exposure, not times through the order
- **Idea:** Replace "third time through" with a count of how many of *each pitch type* this batter has seen from this pitcher today. Test whether the penalty is per pitch type seen, and give each pitch a familiarity curve.
- **Why it might be true:** The times-through-order effect is real but crude. If it is familiarity, it should build per pitch seen, faster for pitches with unusual movement, and a pitcher who hid his changeup the first time should not pay for it the second. The ledger's H4 asks whether pitchers with more pitches lose less; this replaces the clock itself. Found by: MAC-06, because exposure counts should save more bits than the look number.
- **Compute:** `$LAB/unified_*.parquet`: for each pitch, cumulative count of the same `grp` thrown to this `batter` by this `pitcher` in this `game_pk`, and total pitches seen. Outcome per pitch: `dre`, whiff (`last`/`event`), `xwoba` on contact. Model: outcome on same-type exposures and other-type exposures, with the look number as the rival.
- **Beats what:** Times through the order (T7; the standard public framing). Published work has argued the penalty is a steady decline rather than a step [memory].
- **Test:** 2023–2024 build, 2025 check, 2026 judge (fresh as a per-pitch-type test). Pass mark: exposure model beats look-number model on held-out pitch-level error, and same-type exposure costs at least twice what other-type exposure costs.
- **Kill if:** Same-type and other-type exposure cost the same (then it is fatigue or plain batter count, not familiarity).
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "This is his third at-bat but he has seen only one slider all night. The slider is still a fresh pitch to him."

## MAC-22: The lineup's plan (collective first-pitch behaviour today)
- **Idea:** Detect when a whole lineup has changed its approach against tonight's starter: swinging at first pitches far more, or far less, than those nine hitters' own norms. Then test whether that plan pays the second time through.
- **Why it might be true:** Teams game-plan. A plan shows up as nine hitters deviating the same way at once, which no player-level stat can see. The ledger's L2 asks whether a lineup's *results* carry over; this asks whether its *decisions* reveal a plan. Found by: MAC-01 with actor = lineup.
- **Compute:** `$LAB/unified_*.parquet`: first-pitch swing (pitch with `balls`=0, `strikes`=0) by `batter`; own norm from earlier days; lineup deviation = mean over the first nine plate appearances of (swung − own norm). Target: lineup's residual wOBA in plate appearances 10–27 against the same pitcher. Same recipe for chase rate and for swing rate at fastballs.
- **Beats what:** The teammate placebo from the first pass (6 points, unresolved); nothing public measures a lineup's approach in-game [memory].
- **Test:** 2023–2024 build, 2025 check, 2026 judge (fresh). Pass mark: lineup deviation is over-dispersed against a shuffled-lineup decoy (plans exist), and extreme-plan games show a 10-point second-look gap with an interval excluding zero.
- **Kill if:** Lineup deviations are no more spread than random groupings of nine hitters.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4. Nine plate appearances is a thin sample per game; power comes from 7,000 starts.
- **Callout?:** Yes. "Seven of the first nine hitters swung at the first pitch. As a group they do that about a third of the time. They came in with a plan."

## MAC-23: The pitch after the throw over
- **Idea:** Measure what a pitcher's next pitch looks like right after a pickoff throw, against his normal pitch in the same count, and find which pitchers are disturbed by holding runners and which are not.
- **Why it might be true:** A throw to first breaks rhythm and, since 2023, spends a limited resource. The ledger's H3 asks who loses from the stretch; this isolates the single pitch after the interruption, which is a sharper within-pitcher contrast. Found by: MAC-09, since pickoff throws are in the pitch strings back to 1998.
- **Compute:** Retrosheet `pitches`: characters 1, 2, 3 are pickoff throws; take the next real pitch and its result (ball, called strike, swing, in play). Compare ball rate and in-play damage with the same pitcher's pitches in the same count with a runner on and no throw. For 2023–2025, also the 2-disengagement state.
- **Beats what:** League stretch penalty; stolen-base-against rates.
- **Test:** Three-era replication for the league effect; pitcher trait by odd/even reliability; 2026 as judge. Pass mark: league ball rate after a throw differs by at least 1.5 percentage points in all three eras, and the pitcher trait has reliability above 0.25.
- **Kill if:** No league effect, or the trait is pure noise.
- **Novelty (1–5):** 3. Something like it has probably been looked at league-wide [memory]; not as a pitcher trait.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He has thrown over twice. The pitch after a throw over is a ball forty-four percent of the time for him, against thirty-six normally."

## MAC-24: Estimator disagreement as a trait
- **Idea:** For each player, track where two respectable estimates of the same thing disagree, year after year, and treat the persistent disagreement as its own measure. Then ask which estimate wins for which kind of player.
- **Why it might be true:** Expected wOBA from launch data and actual wOBA disagree for fast runners and pull hitters, which is known. The machine can generalise this: any pair of estimators in the library, any persistent gap. Each persistent gap marks a variable one estimator lacks. Found by: MAC-05's library, run pairwise.
- **Compute:** Pairs built from our own data: `woba` vs `xwoba` (`$LAB/unified_*.parquet`); strikeout rate vs whiff-and-called-strike-based expected strikeout rate; walk rate vs zone-and-chase-based expected walk rate; results vs `dre`. Per player-season gap; odd/even and year-to-year persistence; then regress the gap on primitives (sprint speed from `$WARDATA/savant/sprint_*.csv`, spray from `hc_x`, `hc_y`).
- **Beats what:** Each estimator alone; the public habit of calling the gap "luck".
- **Test:** 2023 → 2024 build, 2024 → 2025 check. Pass mark: at least one pair beyond wOBA/xwOBA has a year-to-year gap correlation above 0.3, and a rule "trust A for players like this" cuts next-season error against the best single estimator.
- **Kill if:** Every gap except the known one is noise (year-to-year under 0.15).
- **Novelty (1–5):** 3. The wOBA/xwOBA gap is well studied [memory]; a systematic pairwise sweep is not.
- **Feasibility (1–5):** 4.
- **Callout?:** No.

## MAC-25: Synthetic twin for "what changed" claims
- **Idea:** When a player changes something measurable (a new pitch, a new arm slot, a new team, a slower swing), build a weighted blend of other players who matched him before the change and did not change. The gap after the change, against that blend, is the effect. The machine runs this for every detected change, every season.
- **Why it might be true:** "He added a sweeper and broke out" is the most common analytic story and the least tested, because players who change were often about to change anyway. A synthetic comparison (a method from economics [memory]) answers it per player with an honest interval from placebo players. It also produces a league table: which kinds of change actually work.
- **Compute:** Detect changes in `$PITCH`: a `pitch_type` going from under 3% to over 10% usage between seasons or mid-season; a shift in mean `arm_angle` over 5 degrees. Donor pool: pitchers with no detected change. Fit non-negative weights (projected gradient in numpy) to match the pre-period path of monthly `delta_run_exp` per 100 pitches and strikeout rate. Effect = post-period gap; interval from running the same on each donor.
- **Beats what:** Before/after comparisons; the ledger's A4 (matched comparison of new-pitch seasons), which this sharpens to a per-player answer with placebo intervals.
- **Test:** Changes detected in 2024; effects measured on 2025; the league table of change types then predicts 2026 effects of 2025 changes (fresh). Pass mark: placebo coverage correct (95% intervals cover zero for 95% of donors), and at least one change type has a pooled effect excluding zero.
- **Kill if:** Pre-period fit is poor for most players (monthly samples too small), or no change type has a pooled effect.
- **Novelty (1–5):** 3 for the method, 4 for running it as a standing league-wide service.
- **Feasibility (1–5):** 3. Monthly pitcher samples are thin; may need half-seasons.
- **Callout?:** Yes. "Since he added the cutter in June, he has been about a run a start better than pitchers who looked just like him before June and changed nothing."

## MAC-26: Evolved formulas with a complexity price
- **Idea:** Let a small evolutionary search write formulas from typed primitives, where each extra term costs bits. Aim it at one sharp target: rest-of-outing strikeouts and wOBA from the first 12 batters. Keep the short formulas that beat strikeouts-today on held-out seasons.
- **Why it might be true:** The first pass's hand-built five-part stuff index failed. A fitted blend failed too. A search that pays for complexity may find a two-term formula a person would not write, such as an interaction: short on strikeouts matters most when speed is *also* down, or only when the miss distance is small. My guess at its first find: (strikeout deficit) × (speed deficit), and (two-strike fouls) ÷ (two-strike pitches).
- **Compute:** Primitives per pitcher-game through 12 batters, all as today-minus-norm: strikeouts, whiffs, called strikes, two-strike fouls, fastball `speed`, spread of `px`/`pz`, zone rate, first-pitch strikes, `ls` allowed (`$LAB/unified_*.parquet`), `miss_distance` (`$PITCH`). Operators: +, −, ×, protected ÷, min, max, threshold. Population 200, 30 generations, fitness = held-out squared error plus a penalty per node. Fit on 2023, select on 2024, report on 2025. All formulas tried are counted in the ledger (MAC-02).
- **Beats what:** Strikeouts today (T12) alone; the failed five-part index (T10c).
- **Test:** Pass mark on 2025: the best formula with five or fewer nodes cuts rest-of-outing error by at least 3% against strikeouts-today alone, interval excluding zero, and beats its decoys (MAC-03). **Not fresh on 2026**; the retry of a stuff blend is already listed as L6 for 2027, and this would be its rival.
- **Kill if:** No formula under five nodes beats strikeouts-today on 2025; or winners change completely between random seeds.
- **Novelty (1–5):** 3. Symbolic regression is established [memory]; I know of no public baseball use aimed at in-game horizons.
- **Feasibility (1–5):** 4. About 14,000 starter outings across three seasons; each fitness evaluation is a few vector operations.
- **Callout?:** Yes, through whatever it finds. For the guessed interaction: "He is short on strikeouts *and* down a mile an hour. Either one alone is a yellow light. Together they are the worst sign we track."

---

## My top 5

1. **MAC-03 (decoys and planted truths).** Until the machine can state its own detection floor, no null it reports means anything, including the 420-candidate one; this is the cheapest, most general fix.
2. **MAC-01 (the template grammar).** It moves the generator from crowded season ground to the within-game shape that produced every survivor so far, and most of the concrete measures here fall out of it.
3. **MAC-14 (the spoil meter).** It has 28 seasons of data, a clear mechanism next to the one confirmed finding, three-era replication built in, and it is a fresh, plain callout.
4. **MAC-13 (miss distance today).** It turns the confirmed whiff signal from a yes/no into a measurement using a column nobody has mined, so it should say more from fewer pitches.
5. **MAC-07 (forecast the machine).** Stated chances of passing, scored every November, are the only direct measure of whether the machine is getting better at inventing, and they cost nothing to start now.

Close sixth: **MAC-22 (the lineup's plan)**, the strangest idea here that is still fully testable, and fresh on 2026.
