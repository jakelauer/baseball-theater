# Ideation: ecology and evolution (ECO)

The lens: treat the league as an ecosystem. Pitches and arsenals are species. Hitters are the environment that selects them, and the other way round. A thing that is common gets learned and loses its edge; a thing that is rare keeps it. Players adapt, or shrink into a smaller role, or disappear.

Nothing here has been run. Schemas were read, and a few 2025 rows; 2026 was not opened. Every callout sentence is an example of the form only: the names and numbers in them are made up. Claims marked `[memory]` are from recall and are not checked.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Terms used below

- **$PITCH, $LAB, $WARDATA**: the three data folders named in `COMMON.md`.
- **Shape cluster**: a group of similar pitches, made by clustering every pitch on speed, sideways movement (`pfx_x`, flipped for left-handers), vertical movement (`pfx_z`), and `arm_angle`. About 30 clusters, fitted on 2023–2024 and frozen. This is used instead of the pitch-type label, because labels are assigned per pitcher and two "sliders" can be different animals.
- **Diet**: the pitches a batter has actually seen over some earlier window, as shares by shape cluster. A pitcher's diet is the kinds of batters he has faced.
- **Fair baseline**: the expected result of a plate appearance given who is batting, who is pitching, hands, park and times through the order. Use `r_tough` in `$LAB/retro_pa_residuals.parquet`, or `poc/analytics/lib/pa_baseline.py`. Every test below asks whether the new number explains what is left over after this baseline.
- **Earlier-days-only**: every feature for a game uses only games before that date (`poc/analytics/lib/harness.py`).
- **wOBA**: a batting value per plate appearance, on a scale where .320 is about average. A "point" is .001.
- **Pass marks**: unless stated, "passes" means the top fifth and bottom fifth of the new number differ in leftover wOBA by the stated amount on 2026, with a 95% interval (bootstrap over games) that excludes zero, after being frozen on 2025 and earlier.

---

## ECO-01: The rarity dividend
- **Idea:** A pitch is worth more to the pitcher when this batter has rarely seen that shape lately. Score every pitch by how common its shape cluster is in the batter's own last 30 days of pitches.
- **Why it might be true:** In nature a form that is rare is fitter, because predators learn the common form. Hitters tune timing and eye to what they see most. The earlier study found that a pitcher being unpredictable in his own mix does not pay (X5). This is different: it is about the batter's exposure across all pitchers, not the pitcher's own variety.
- **Compute:** $PITCH `release_speed, pfx_x, pfx_z, arm_angle, p_throws` → shape cluster. For each pitch, the batter's diet = cluster shares over his previous 30 days of pitches seen (`batter, game_date`), earlier-days-only, same pitcher hand. Rarity = minus log of the share for this pitch's cluster. Outcome = `delta_run_exp`, and whiff per swing from `description`.
- **Beats what:** Stuff+ style models (FanGraphs Stuff+, shape only, the same for every batter) `[memory]`. Our stand-in: a regression of run value on cluster, location (`plate_x, plate_z`), count and batter season whiff rate.
- **Test:** Fit on 2023–2024, check 2025, freeze, judge 2026. Pass: rarest fifth versus commonest fifth differ by at least 0.15 runs per 100 pitches beyond the stand-in, interval excluding zero, same sign in all three develop seasons.
- **Kill if:** the gap is under 0.05 runs per 100, or flips sign between seasons, or vanishes once the batter's season results against that cluster are added (then it is just "he is bad at sliders").
- **Novelty (1–5):** 4. Pitch-level familiarity inside one game is studied `[memory]`; a rolling cross-pitcher diet per batter is not something I know to be public.
- **Feasibility (1–5):** 4. One pass over 2.1 million pitches with a rolling count; under 10 minutes.
- **Callout?:** yes. "Only 2 percent of the pitches he has seen this month move like this sweeper. Pitches that rare to a hitter earn about X more whiffs."

## ECO-02: Niche overlap at the handoff
- **Idea:** A reliever does worse when his arsenal overlaps the pitcher he replaces, and better when it does not. Measure the overlap for every pitching change.
- **Why it might be true:** Two species that eat the same food compete; the second one finds the food gone. Here the batters have already been tuned by the starter. Clubs talk about "different looks" `[memory]`; the ledger's I2 asks it for a whole bullpen season. This asks it batter by batter at the moment of the change, which has far more samples and a cleaner comparison.
- **Compute:** $PITCH. Each pitcher's arsenal = cluster shares over his previous 60 days, split by batter hand. Pianka overlap between incoming and outgoing pitcher = sum(p·q) / sqrt(sum p² · sum q²). Weight by what each batter actually saw from the outgoing pitcher today (`game_pk, batter, pitcher, at_bat_number`). Outcome: leftover wOBA (`woba_value` minus fair baseline) for the reliever's first six batters who had already batted today.
- **Beats what:** the platoon advantage and the times-through-the-order reset, which are what managers and public win-probability models use `[memory]`.
- **Test:** Develop 2023–2025 (about 25,000 mid-game changes a year). Pass on 2026: top versus bottom fifth of overlap differ by 8 points of wOBA or more, interval excluding zero.
- **Kill if:** under 3 points, or the effect is the same for batters who did not face the outgoing pitcher (then it is the reliever's type, not the handoff).
- **Novelty (1–5):** 3. The belief is old; a fair-baseline, per-batter measurement is not published that I know of.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "This is a very different look: almost none of what he throws overlaps with the starter. Relievers in that spot do about X points better."

## ECO-03: Series succession
- **Idea:** A starter in game three of a series is hurt if the lineup just spent two days against pitchers like him. Score each start by overlap with the pitches that lineup saw in the previous three days.
- **Why it might be true:** Same mechanism as ECO-01, one level up: the lineup arrives pre-adapted. It gives a pre-game number, known before first pitch.
- **Compute:** $PITCH. For each start: lineup diet = cluster shares of all pitches seen by tonight's nine batters over the previous 3 days, weighted by batter. Overlap with the starter's 60-day arsenal (Pianka, as ECO-02). Outcome: starter's leftover wOBA allowed, first time through the order only (to keep it apart from in-game familiarity).
- **Beats what:** pre-game projections that use only pitcher and lineup quality and hands (the kind behind FanGraphs game odds) `[memory]`.
- **Test:** about 4,800 starts a season. Pass on 2026: 6 points between top and bottom fifth, interval excluding zero.
- **Kill if:** interval covers zero on 2025 when fitted on 2023–2024. Then do not spend 2026 on it.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "The Cubs saw two sinker-and-slider right-handers in the last two nights. Tonight makes three."

## ECO-04: Immune memory
- **Idea:** Each hitter has a learning rate: how fast his whiff rate against a shape falls as he sees more of it over his career. Measure the rate per hitter and treat it as a trait.
- **Why it might be true:** An immune system gets better at what it has met. Some hitters plainly adjust faster than others; scouts call it "aptitude" `[memory]`. If it is a stable trait it should predict second-year and third-year improvement, where projections lean only on age.
- **Compute:** $PITCH 2023–2025. For batter × cluster, cumulative count of pitches seen so far (earlier-days-only). Fit, per batter, whiff-per-swing against log(cumulative count), with cluster fixed effects and shrinkage toward the league slope. The batter's slope is his learning rate. Split-half by odd and even clusters for reliability.
- **Beats what:** age-based improvement in public projections such as Marcel `[memory]`, rebuilt by us from `$WARDATA/player_season.parquet`.
- **Test:** Learning rate from a batter's first 1,500 career pitches (debuts 2023–2024) predicts change in strikeout rate the next season beyond age and first-year rate. Pass: partial correlation 0.15 or more on debuts judged in 2026.
- **Kill if:** split-half reliability under 0.2. Then it is noise, whatever it predicts.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Only three seasons, so careers are short and the debut sample is a few hundred hitters.
- **Callout?:** yes. "He whiffed on 45 percent of the first hundred sweepers he saw. Since then, 28."

## ECO-05: The found hole (the Red Queen, one hitter at a time)
- **Idea:** Detect the day the league finds a hitter's weak spot, by watching what he is thrown change. Then measure two traits: how fast pitchers pile in, and how fast he closes the hole.
- **Why it might be true:** Predator and prey chase each other; neither gets ahead for long. A breakout hitter is fed a new diet within weeks. Who survives that is the real question about a hot rookie, and season totals blur the before and after together.
- **Compute:** $PITCH. Cells = shape group (`grp` in $LAB: fastball, breaking, offspeed) × 3×3 location (`plate_x, plate_z` scaled by `sz_top, sz_bot`) plus chase band. For each batter, rolling 300-pitch share of pitches by cell, compared with what the same pitchers throw to other batters of that hand. A "found hole" = a cell where the excess share rises by 6 percentage points or more and stays for 300 pitches, and his run value in that cell was bottom quarter. Hole closure = change in his run value per 100 in that cell over the next 600 pitches.
- **Beats what:** season zone charts on Baseball Savant (static), and xwOBA as a predictor of next-half results.
- **Test:** (a) Does a found hole predict his next 150 plate appearances below the fair baseline? Pass: 10 points worse. (b) Is closure a trait? Pass: hitters with two holes show correlated closure, r 0.2 or more. Judge both on 2026.
- **Kill if:** found holes are followed by no drop, which would mean pitchers chase noise.
- **Novelty (1–5):** 5. "The league adjusted" is said daily and, as far as I know, never dated or measured per hitter.
- **Feasibility (1–5):** 4. The change-point rule needs care to avoid picking up schedule quirks; comparing with the same pitchers' usual habits handles most of it.
- **Callout?:** yes. "The league found something in June. Breaking balls down and away went from 14 percent of what he sees to 27, and he has not answered yet."

## ECO-06: The first-pitch arms race, 1998 to 2025
- **Idea:** Pitchers throw more first-pitch strikes to hitters who take, and hitters who notice start swinging. Measure each hitter's response to how he is being pitched, over 28 seasons of pitch strings.
- **Why it might be true:** It is a two-species chase with a lag. A hitter whose behaviour tracks his treatment is adapting; one whose behaviour never moves is a fixed target.
- **Compute:** `$WARDATA/retrosheet/<year>plays.zip` column `pitches`, first real pitch character (C called strike, S swinging, F foul, X in play, B ball; skip pickoff and step-off marks). Per batter, rolling 150-plate-appearance rates: taken-strike share (what pitchers do to him) and swing share (what he does). Responsiveness = lagged regression slope of his swing share on the taken-strike share 150 plate appearances earlier, shrunk to the league slope.
- **Beats what:** first-pitch swing rate and plate-discipline rates on FanGraphs (levels, not responses).
- **Test:** Responsiveness measured through season t predicts the season t+1 fair-baseline residual, beyond the season t residual and age. Fit 1998–2018, check 2019–2025, judge 2026. Pass: partial correlation 0.08 or more with interval excluding zero (n about 250 regulars a year).
- **Kill if:** responsiveness has year-to-year reliability under 0.15.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Parsing 28 zip files is slow but simple; do one year at a time.
- **Callout?:** yes. "Pitchers have started pouring in first-pitch strikes to him, and for the last month he has been swinging at them."

## ECO-07: League predator and prey, forecast one year ahead
- **Idea:** League-wide habits chase each other with a lag: pitchers add strikeout stuff, hitters trade contact for power, pitchers move up in the zone, and so on. Fit a small coupled model and forecast next season's league rates.
- **Why it might be true:** Classic predator-prey cycles come from each side's growth depending on the other's level. League trends are usually drawn as straight lines; turning points (the 2019 home run peak, the 2023 steal jump) are where a coupled model could beat a line.
- **Compute:** `$WARDATA/events/<year>.parquet` by season and by month: strikeout, walk, home run rates (`k, walk, hr`), ground-ball share (`bbt`), steal attempts (`sb2, cs2`), first-pitch swing share and swinging-strike share from Retrosheet `pitches`. Fit a two- or three-variable linear lag model (vector autoregression, hand-coded least squares) on 30 team-level panels, so n is 840 team-seasons, not 28.
- **Beats what:** persistence ("next year equals this year") and a three-year linear trend.
- **Test:** Rolling one-year-ahead forecasts 2010–2025; then 2026 league and team rates. Pass: lower error than both rivals on at least 4 of 6 rates in 2026, and on the 2010–2025 average.
- **Kill if:** it loses to persistence on the rolling test. Rule changes (2023 clock, bases, shift limits) will break it; that is a known risk, not an excuse.
- **Novelty (1–5):** 3. Era trend writing is everywhere; a tested coupled forecast is not, that I know of.
- **Feasibility (1–5):** 5.
- **Callout?:** no.

## ECO-08: Rare prey
- **Idea:** A pitcher does worse against a kind of hitter he has rarely faced. Build each hitter's style, and each pitcher's history of styles faced, and score every matchup by how unusual this hitter is for this pitcher.
- **Why it might be true:** Frequency-dependent selection again, pointed the other way. The left-handed advantage in fighting sports is the textbook case `[memory]`. A pitcher's plan is built for the hitters he mostly sees.
- **Compute:** Retrosheet 1998–2025. Hitter style vector per trailing 400 plate appearances: strikeout rate, walk rate, ground-ball share (`ground, fly, line`), pull share from `loc` by hand, first-pitch swing share, pitches per plate appearance (`nump`). Standardise within season. Pitcher's diet = mean and spread of style vectors he faced in his previous 600 batters. Rarity = Mahalanobis distance of tonight's hitter from that diet, same batter hand. Outcome: `r_tough`.
- **Beats what:** the fair baseline itself, plus the pitcher's platoon split (T6, the one matchup fact that survived).
- **Test:** Fit 1998–2022, check 2023–2025, judge 2026. Pass: top versus bottom fifth of rarity differ by 5 points, interval excluding zero.
- **Kill if:** the gap is explained by league (National League pitchers facing designated hitters before 2022) or by hitter quality leaking through; test within league and within hitter-quality bands.
- **Novelty (1–5):** 4. The ledger's T9 tried pitch-type matchups and was inconclusive; this uses hitter style and the pitcher's own experience, and has ten times the data.
- **Feasibility (1–5):** 4.
- **Callout?:** yes. "He almost never faces a hitter like this: low strikeouts, everything on the ground the other way."

## ECO-09: Left-handedness as a balance of rarity
- **Idea:** A left-handed hitter's weakness against left-handed pitchers depends on how many he has seen lately. Replace the fixed platoon split with one that moves with recent exposure.
- **Why it might be true:** Left-handers persist at a low share in many species because the advantage shrinks as they become common `[memory]`. Left-handed hitters see left-handed pitching far less often than right-handed hitters see right-handed pitching, and exposure varies a lot by division and by role.
- **Compute:** `$LAB/retro_pa_residuals.parquet` joined to `$WARDATA/events` for `bathand, pithand`. For each same-hand plate appearance: the batter's count of same-hand plate appearances in his previous 30 days and previous 365 days. Regress `r_registered` on log exposure within batter. Also by season: league share of left-handed pitching against the size of the league platoon gap.
- **Beats what:** the regressed platoon split of The Book `[memory]`, and proposal P13's platoon card, which shrink toward a fixed league split.
- **Test:** Fit 1998–2022, check 2023–2025, judge 2026. Pass: among left-on-left plate appearances, top versus bottom third of 30-day exposure differ by 8 points, within batter, interval excluding zero.
- **Kill if:** the gap disappears within batter (then it is only that good hitters are allowed to face lefties).
- **Novelty (1–5):** 3. The selection problem is well known; an exposure-moving split is not published that I know of.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "He has faced one left-hander in three weeks. Hitters that out of practice lose about X extra points."

## ECO-10: Arsenal species and the endangered list
- **Idea:** Cluster whole arsenals, not pitches, into species of pitcher. Track each species' share of the league and its results. Flag pitchers who belong to a species that is shrinking and losing.
- **Why it might be true:** Selection acts on the whole animal. A sinker-slider right-hander is a body plan; the league as a whole learns to hit a body plan. Pitchers in a failing plan must mutate or leave.
- **Compute:** $PITCH. Per pitcher-season (200 pitches or more): vector of cluster shares by batter hand, plus mean speed and arm angle. Cluster into about 12 species (k-means, seeded, fitted 2023–2024). Per species and season: share of league pitches, mean `delta_run_exp` per 100 against a quality-of-hitter baseline. Endangered = share falling and results below average for two seasons.
- **Beats what:** a pitcher's own projection from his own results (Marcel-style, rebuilt by us).
- **Test:** Species status in 2025 predicts, in 2026: (a) a pitch-mix change larger than 10 percentage points, (b) innings lost, beyond the pitcher's own 2025 results and age. Pass: odds ratio 1.3 or more for (a), interval excluding 1.
- **Kill if:** species results do not persist year to year (2023→2024→2025 rank correlation under 0.3 across species).
- **Novelty (1–5):** 4. Pitcher "archetypes" appear in articles `[memory]`; tracking them as populations with fitness is new to me.
- **Feasibility (1–5):** 3. Only 12 species and three seasons: thin for the persistence check.
- **Callout?:** yes. "There were 41 pitchers built like him two years ago. There are 23 now."

## ECO-11: The invasion curve and overshoot
- **Idea:** A new pitch shape spreads like an invasive species: fast, then past what the league can support, then back. Fit the growth curve for each shape cluster and find the ones already past their ceiling.
- **Why it might be true:** Each added user makes the shape more familiar to hitters (ECO-01), so its value falls as its share rises. Adoption lags results by a season, so usage overshoots. The sweeper's run 2021–2024 looks like this `[memory]`.
- **Compute:** $PITCH monthly, 2023–2025: per cluster, share of all pitches and run value per 100 with pitcher fixed effects (so the mix of who throws it does not drive the result). Slope of run value on share across months = the strength of frequency dependence. Ceiling = share at which value hits league average.
- **Beats what:** pitch-type run value leaderboards (Savant), which report level and not direction.
- **Test:** Clusters above their fitted ceiling at the end of 2025 lose share in 2026, and those below gain. Pass: rank correlation 0.4 or more across the 30 clusters between (ceiling minus share) and 2026 share change.
- **Kill if:** within-pitcher value does not fall as league share rises (slope not negative on 2023–2025).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Eighteen months of data and 30 clusters. Triple-A tracking, if the owner approves it, would double the sample.
- **Callout?:** no.

## ECO-12: Niche breadth of a hitter
- **Idea:** Count how many different kinds of pitch a hitter can do damage on: his niche breadth. Generalists and specialists with the same season line are different players.
- **Why it might be true:** A specialist thrives until the environment shifts; a generalist is safer. A hitter who lives on one kind of pitch can be starved of it (ECO-05). Breadth should predict stability and ageing, not level.
- **Compute:** $PITCH. Cells as in ECO-05 (shape group × location). Per batter-season, run value per 100 in each cell above league for that cell, shrunk by cell sample. Levins breadth B = 1 / sum(p²), where p is each cell's share of his positive value. Pair with a diet-neutral version reweighted to league cell frequencies.
- **Beats what:** xwOBA and its year-to-year persistence; Savant's swing-take run value by zone (which is location only).
- **Test:** Among hitters matched on season t xwOBA and age, breadth predicts (a) smaller absolute change in wOBA in t+1 and (b) smaller decline. Pass on 2025→2026: partial correlation with absolute change of −0.12 or stronger.
- **Kill if:** split-half reliability of B is under 0.3, or it is only a relabel of strikeout rate (correlation above 0.8).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "He does damage in two of fifteen pitch zones. Feed him anything else and he is a below-average hitter."

## ECO-13: Diet luck
- **Idea:** Some of a hitter's season is what he happened to be fed. Recompute his line as if he had seen a league-average diet, and call the difference diet luck.
- **Why it might be true:** A fastball hunter who faced a run of fastball-heavy staffs looks better than he is. Opponent-quality adjustments correct for how good the pitchers were, never for what kind they were.
- **Compute:** From ECO-12, the batter's value per cell (shrunk). Diet-neutral wOBA = sum over cells of league cell share × his cell value. Diet luck = actual minus diet-neutral.
- **Beats what:** xwOBA minus wOBA as the public "luck" gap; opponent-adjusted lines such as Baseball Prospectus DRC+ `[memory]`.
- **Test:** Diet luck in season t predicts regression in t+1: hitters with positive diet luck fall. Pass on 2025→2026: adds to xwOBA, strikeouts, walks and age in predicting next-season wOBA with a partial correlation of −0.10 or stronger; n about 300.
- **Kill if:** diet luck has a year-to-year correlation above 0.3 (then it is a trait of his division or role, not luck) or adds nothing.
- **Novelty (1–5):** 4. The ledger's T9 was a per-plate-appearance matchup test and inconclusive; a season-level regression use may still work because errors average out. That is a hope, not a finding.
- **Feasibility (1–5):** 5.
- **Callout?:** no.

## ECO-14: Carrying capacity of a pitch tonight
- **Idea:** Each pitch has a nightly limit: after a batter has seen it a certain number of times in the game, it stops working. Estimate that limit per pitcher and pitch.
- **Why it might be true:** A food source gets depleted. The third-time-through penalty is real (T7), and the first pass found no pitcher has his own penalty (T8). A per-pitch depletion curve may be where the personal part hides: a starter with three pitches spreads the load.
- **Compute:** $PITCH. For every pitch: number of earlier pitches of the same cluster this batter saw from this pitcher today (`game_pk, batter, pitcher, pitch_number, at_bat_number`). Whiff per swing and `delta_run_exp` against that count, controlling for total pitches seen today and times through (`n_thruorder_pitcher`). League curve by cluster first; then per-pitcher slope, shrunk.
- **Beats what:** times through the order as a flat penalty; the ledger's H4 (number of pitches over 15% usage) as the nearest proposal.
- **Test:** Does same-shape exposure add to the times-through count? Pass on 2026: run value falls at least 0.10 per 100 pitches for each earlier look at the same shape, with times-through in the model, interval excluding zero. Per-pitcher slopes need split-half reliability 0.2 or more to be shown per player.
- **Kill if:** the same-shape count adds nothing once total pitches seen is in.
- **Novelty (1–5):** 3. Pitch-type familiarity inside the game has academic work `[memory]`; the per-pitcher limit and live use are less covered.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "That was the seventh slider Soto has seen from him tonight. After five, a slider like his loses about a third of its whiffs."

## ECO-15: Equal pay for every pitch (the ideal free distribution)
- **Idea:** If a pitcher's mix is right, the last fastball he throws is worth the same as the last slider. Measure how far each pitcher is from that balance, with depletion counted.
- **Why it might be true:** Animals spread across feeding patches until no one gains by moving. A pitcher overusing a pitch has pushed it past the point where it pays. The gap says which pitch to throw more.
- **Compute:** $PITCH. Per pitcher-season and count group (ahead, even, behind): value per 100 of each pitch at the margin, estimated from games where he used it more than usual against games where he used it less (within pitcher, opponent-adjusted), plus the ECO-14 depletion slope. Imbalance = spread of marginal values across his pitches.
- **Beats what:** average run value per pitch type on Savant, which is an average and says nothing about the margin; game-theory mix studies `[memory]`.
- **Test:** Pitchers with high imbalance in 2025 who move their mix toward balance in 2026 improve more than those who do not. Pass: difference in run value per 100 of 0.2 or more, interval excluding zero.
- **Kill if:** marginal values cannot be told apart from average values (the within-pitcher usage swings are too small to estimate from).
- **Novelty (1–5):** 2. The game-theory version exists; the depletion-adjusted, per-count version is a refinement.
- **Feasibility (1–5):** 2. Marginal value is hard to pin down; usage changes are chosen, not random.
- **Callout?:** no.

## ECO-16: Keystone hitters
- **Idea:** A keystone species changes the lives of others far beyond its numbers. Find hitters whose presence in the lineup changes what their neighbours are fed.
- **Why it might be true:** "Protection" has been tested on results and mostly found empty `[memory]`. But the diet may still move (more strikes, more fastballs) even when the results do not, and for a few extreme hitters it might be large. Days off and injuries are a natural experiment.
- **Compute:** Retrosheet 1998–2025: lineup slot `lp`, and `pitches` for ball and called-strike shares; `iw` and `walk`. For each hitter, compare the batter one slot ahead on days the hitter starts with days he does not, within the same season and same neighbour. Statcast 2023–2025 adds zone rate (`plate_x, plate_z`) and fastball share (`grp`). Keystone index = shift in the neighbour's first-pitch strike share and walk rate.
- **Beats what:** the standard null on lineup protection (The Book) `[memory]`.
- **Test:** Is the index repeatable across seasons for the same hitter (reliability 0.3 or more), and does it carry to 2026? Pass: top-decile keystone hitters on 2025 and earlier shift neighbours' walk rate by 1 percentage point or more in 2026, interval excluding zero.
- **Kill if:** reliability near zero: then protection is dead on diet as well as on results, which is itself a clean callout-truth finding.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4.
- **Callout?:** yes. "With Judge on deck, the man in front of him sees 6 percent more strikes. With Judge out tonight, expect them to pitch around him."

## ECO-17: Naive prey and novelty decay
- **Idea:** Every pitcher gets a bonus the first time a hitter sees him, and it wears off. Measure each pitcher's dependence on being new, and predict who falls apart once the league has seen him.
- **Why it might be true:** An invader thrives where nothing has evolved a defence against it. Unusual deliveries should lean most on novelty. The earlier study found a second-look effect for the same club in a season (W23); this makes it a per-pitcher trait across a career and asks what kind of pitcher depends on it.
- **Compute:** `$LAB/retro_pa_residuals.parquet`. For each batter-pitcher pair, career meeting number (earlier-days-only). League curve of `r_tough` by meeting number 1 to 10. Per pitcher: slope from first meetings to third-and-later, shrunk. With $PITCH: relate slope to how unusual his `arm_angle`, `release_pos_x`, `release_extension` and movement are.
- **Beats what:** projections that regress a rookie pitcher on results alone (Marcel-style, rebuilt by us); FIP as the year-two predictor.
- **Test:** For pitchers debuting 1998–2022, novelty dependence in year one predicts the year-two residual beyond year-one FIP. Check on debuts 2023–2024, judge on 2025 debuts in 2026. Pass: partial correlation 0.12 or more.
- **Kill if:** the league curve is flat after the fair baseline (under 3 points from first to third meeting).
- **Novelty (1–5):** 3 for the league curve, 4 for the per-pitcher trait and its link to release oddity.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "Seven of tonight's nine have never faced him. For a pitcher with his odd arm slot, that has been worth about X points."

## ECO-18: Range contraction before extinction
- **Idea:** A species shrinks its range before it dies out. A player shrinks his role before he loses his job: fewer starts against same-handed pitchers, a lower lineup slot, fewer positions. Build a range index and predict playing time.
- **Why it might be true:** Managers know things the batting line does not show yet: a slower bat, a sore knee. How they use a player leaks that knowledge months ahead.
- **Compute:** `$WARDATA/events/<year>.parquet`, 1998–2025: per player and half-season, share of plate appearances against same-hand pitchers (`bathand, pithand`), mean lineup slot `lp`, number of fielding positions and share at designated hitter (`bat_f`), share of plate appearances as a substitute, mean leverage `li`. Range index = first principal component (hand-coded). Contraction = change in the index between halves.
- **Beats what:** Marcel playing-time projection (weighted past plate appearances and age) `[memory]`, rebuilt by us.
- **Test:** Contraction in season t predicts plate appearances and wOBA in t+1 beyond the rebuilt Marcel inputs. Fit 1998–2018, check 2019–2024, judge 2025→2026. Pass: reduces plate-appearance forecast error by 3% or more, and the bottom fifth by contraction underperform their wOBA projection by 8 points.
- **Kill if:** it predicts playing time but not performance, and the playing-time gain is under 1%. Then it is only restating the manager.
- **Novelty (1–5):** 4. Usage as a hidden-information signal is used informally; I do not know a public index.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "He has started against just two of the last nine right-handers. That kind of shrinking role has usually come before a real decline."

## ECO-19: Early warning of collapse
- **Idea:** Systems near a tipping point recover more slowly from small knocks: their day-to-day values become more alike and more variable. Look for that in a pitcher's start-to-start speed and release point, before a collapse or a long absence.
- **Why it might be true:** In lakes and fisheries, rising autocorrelation and variance come before sudden shifts `[memory]`. A pitcher losing the ability to bounce back between starts may show the same pattern before the injured list.
- **Compute:** $PITCH. Per pitcher-game: mean fastball `release_speed`, `release_pos_x`, `release_pos_z`, `release_extension`, `release_spin_rate`. Rolling 8-game lag-one autocorrelation and variance for each, standardised by the pitcher's own history. Target: an absence of 30 days or more starting within the next 30 days (gap in `game_date`; `pitcher_days_until_next_game` helps), April to August only so the season's end is not counted.
- **Beats what:** a plain speed drop against his norm (T10's feature), which is the best public warning sign.
- **Test:** Fit 2023–2024, check 2025, judge 2026. Pass: adding the warning score to speed drop raises the hit rate in the top decile of risk by a quarter, interval excluding zero.
- **Kill if:** no lift over speed drop on 2025.
- **Novelty (1–5):** 5. I know of no baseball use of this method.
- **Feasibility (1–5):** 4. Absences are a rough stand-in for injury (demotions look the same); we have no injured-list file, so say so in any wording. Health wording needs the owner's say (see P07).
- **Callout?:** no. Too close to a health claim.

## ECO-20: Reserve and reproductive effort
- **Idea:** Measure how close to his own top speed a pitcher is throwing, pitch by pitch. A pitcher at 99 percent of his maximum in the first inning has no reserve; one at 95 percent is pacing.
- **Why it might be true:** Animals trade effort now against survival later. T10 showed speed today against his norm matters. Effort ratio is a different quantity: the same 96 miles an hour is cruising for one pitcher and the red line for another, and for the same pitcher on different nights.
- **Compute:** $PITCH. Per pitcher: his 98th percentile fastball `release_speed` over the previous 60 days (earlier-days-only) = his ceiling. Effort = today's fastball speed / ceiling, by inning. Also his "reach-back": speed with two strikes or runners in scoring position (`on_2b, on_3b, strikes`) minus his speed otherwise.
- **Beats what:** fastball speed today against his season average (T10); pitch count as the fade predictor.
- **Test:** First-two-innings effort predicts (a) speed lost by inning five and (b) leftover wOBA allowed from the 19th batter on, beyond T10's feature and pitch count. Pass on 2026: 8 points between top and bottom fifth of early effort, interval excluding zero.
- **Kill if:** it adds nothing to T10's feature; they may be the same number in practice. Not fully fresh on 2026, because T10 was judged there: this must be tested as an addition to T10, not alone.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "He is sitting at 99 percent of his top speed in the first inning. He usually starts at 96. Pitchers who open that hot fade about X sooner."

## ECO-21: Handling time: the cost of a long inning
- **Idea:** A predator can only process prey so fast. Score each plate appearance by how many pitches the pitcher has already thrown in this inning, and each lineup by how much handling time it forces.
- **Why it might be true:** Fatigue inside an inning is separate from fatigue across a game: there is no rest between batters. "Make him work" is old advice; whether the next hitter really gains, against a fair baseline, has the same shape as the facts the first pass tested and often found empty.
- **Compute:** Retrosheet `pitches` and `nump`, 1998–2025: cumulative pitches by this pitcher in this half-inning before each plate appearance. Outcome: `r_tough`, controlling for outs, runners (`outs_pre`, `any_on`) and game pitch count, since long innings happen when the pitcher is already bad that day. Lineup trait: pitches per plate appearance forced, and foul share with two strikes.
- **Beats what:** game pitch count and times through the order.
- **Test:** Fit 1998–2022, check 2023–2025, judge 2026. Pass: batters arriving after 25 or more pitches in the inning gain 8 points over those arriving after fewer than 10, with all controls, interval excluding zero. To limit the "he is bad today" leak, also test using only the foul balls of earlier batters, which add pitches without adding baserunners.
- **Kill if:** the foul-ball version shows nothing. Then long innings mark a bad day and cause nothing.
- **Novelty (1–5):** 3. The claim is common; the foul-ball natural experiment is, I think, new.
- **Feasibility (1–5):** 5.
- **Callout?:** yes. "That is 27 pitches this inning. The next hitter in that spot gains about X points."

## ECO-22: Habitat fit: pitcher and plate umpire
- **Idea:** Each plate umpire's zone is a habitat with its own shape. Score tonight's fit between where this pitcher gets his called strikes and where this umpire gives them.
- **Why it might be true:** Umpires differ at particular edges, not only in overall size `[memory]`. A pitcher who lives at the knees gains from a low-zone umpire and gets nothing from a wide one.
- **Compute:** Umpire from Retrosheet `umphome` (in `plays.zip`), joined to $PITCH by date, home team and game number. Per umpire, earlier-days-only: called-strike rate in 12 edge segments around the zone (`plate_x, plate_z, sz_top, sz_bot`, taken pitches only) minus league. Per pitcher: share of his taken pitches in each segment. Fit = dot product.
- **Beats what:** umpire overall strike rate or runs-per-game favour figures of the kind on umpire scorecard sites `[memory]`.
- **Test:** Fit predicts the pitcher's called-strike rate above expected and strikeout-minus-walk rate today, beyond the umpire's overall rate. Pass on 2025: 1 percentage point of called strikes between top and bottom fifth. 2026 has the challenge system, which changes the habitat; judge it there only as a separate, flagged question.
- **Kill if:** umpire edge profiles are not repeatable (split-half under 0.3).
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 3. The join needs care with doubleheaders. The $PITCH `umpire` column is empty (checked on 2025 rows).
- **Callout?:** yes. "Tonight's plate umpire gives the low strike more than almost anyone, and a third of this pitcher's takes are at the knees."

## ECO-23: Horizontal transfer: pitch contagion inside a club
- **Idea:** Pitches spread between teammates like genes between bacteria. Measure, per club, how often a shape that one pitcher throws shows up in a teammate the next season, and whether pitches caught this way work.
- **Why it might be true:** Grips are taught in the bullpen and by coaches. Some clubs are sources and some are sinks. A traded pitcher moves into a new gene pool.
- **Compute:** $PITCH. New pitch = a cluster with under 2% of a pitcher's pitches in season t and over 8% in t+1. Exposure = share of his club's pitches in that cluster in season t (`home_team, away_team, inning_topbot` give the club). Model adoption on exposure, with league-wide growth of the cluster removed. Club source score = adoptions per pitcher above expectation, and the run value of adopted pitches.
- **Beats what:** nothing public measures this that I know of; the nearest is counting new pitches per club in articles `[memory]`. The ledger's A4 asks whether a new pitch helps the old ones, a different question.
- **Test:** Club source scores from 2023→2024 predict 2024→2025 (correlation 0.3 or more across 30 clubs), then 2025→2026. Second: pitchers moving to a top-third source club gain more than those moving elsewhere.
- **Kill if:** adoption does not depend on teammates' use once league growth is removed.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. Two transitions and 30 clubs is thin; an honest result may be "cannot tell yet".
- **Callout?:** yes. "That splitter is new this year. Four of his teammates throw it."

## ECO-24: The Price equation: where a league trend comes from
- **Idea:** Split any change in a league rate into three parts: players changing, playing time moving toward certain players, and players arriving and leaving. Do it for every trend, every year, by club.
- **Why it might be true:** Evolution's bookkeeping identity does exactly this for any trait. "Strikeouts are up" hides whether hitters changed or were replaced. By club, it separates development (players change) from acquisition (players swapped).
- **Compute:** `$WARDATA/events/<year>.parquet` or `player_season.parquet`, 1998–2025. For trait z (strikeout rate, walk rate, ground-ball share, steal attempt rate; with $PITCH: fastball speed, cluster shares) and weight w (plate appearances or batters faced): change in the weighted mean = covariance(w change, z) / mean w (selection) + weighted mean of within-player change (transmission) + entry and exit terms. It is an identity, so the parts add up exactly.
- **Beats what:** league trend charts on FanGraphs and Baseball Reference, which show the total only.
- **Test:** Is a club's within-player part a repeatable trait? Pass: year-to-year correlation 0.3 or more across clubs for at least two traits, and pitchers moving to top-third "transmission" clubs through 2025 change more in 2026 than those moving elsewhere.
- **Kill if:** club parts are not repeatable; then keep it only as description of league history.
- **Novelty (1–5):** 5 as a method here. Ageing-curve "delta" methods are related `[memory]`, but I have not seen the full three-way split by club.
- **Feasibility (1–5):** 5.
- **Callout?:** no. It is a reading for an article: "Two thirds of the rise in strikeouts since 2008 came from who got to play, not from players changing." The number in that sentence is invented to show the form.

## ECO-25: Selection gradients: what clubs reward against what wins (meta)
- **Idea:** Each season, measure which traits get a player more playing time the next year, and separately which traits predict winning value. The gap is the list of traits the league is under-rewarding. Let the machine produce that list every winter.
- **Why it might be true:** Biologists measure selection by regressing survival on traits. Clubs select on what they can see. A trait that predicts value but not playing time is a market gap; if the gap later closes, that confirms it was real.
- **Compute:** Traits per player-season, standardised: everything the tournament (P03) already generates, plus the traits in this file. Fitness = next-season plate appearances or batters faced, from `player_season.parquet` (`pa`, `bf`). Value = next-season fair-baseline residual per plate appearance. Two hand-coded multiple regressions per season, age controlled; mismatch = value gradient minus selection gradient, with bootstrap over players.
- **Beats what:** nothing public does this each year; the nearest is one-off "market inefficiency" essays `[memory]`.
- **Test:** Mismatches found through season t should show (a) selection rising on that trait by t+2 and (b) high-trait players beating their playing-time-weighted projection in t+1. Run on rolling windows 2000–2025; freeze the 2025 list; judge on 2026. Pass: rolling hit rate for (b) above 60% across at least 20 flagged traits, against 50% by chance.
- **Kill if:** the rolling hit rate is near half. Count every trait tried and correct for it.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 4. Retrosheet-only traits give 28 years; Statcast traits only three.
- **Callout?:** no.

## ECO-26: The vacant-niche scanner and the model zoo (meta)
- **Idea:** Two standing jobs. First, each winter, map where in trait space nobody is, right beside where the best results are: the empty niches. Second, keep a small library of ecological models and fit each one to every pair of league quantities, keeping whichever forecasts next season best.
- **Why it might be true:** Invasions start in empty niches beside rich ones (the sweeper sat between the slider and the curve `[memory]`). And the first pass showed machine-generated season stats are crowded ground; machine-generated dynamics are not.
- **Compute:** Scanner: $PITCH arsenal vectors (ECO-10) and hitter style vectors (ECO-08); kernel density of players; smoothed run value surface; vacancy score = value gradient × low density. Zoo: logistic growth, predator-prey with lag, frequency-dependent value, the Price split; each fitted by least squares to every ordered pair of about 20 league and club series (ECO-07's inputs), scored on rolling one-year-ahead error against persistence, with the count of fits recorded.
- **Beats what:** persistence and linear trend for the zoo; for the scanner, Stuff+ leaderboards, which rate what exists and cannot point at what does not.
- **Test:** Scanner: pitches newly added in 2026 fall in top-quartile vacancy regions more often than chance (pass: 1.5 times the base rate). Zoo: pairs that beat persistence on 2010–2022 still beat it on 2023–2025 at a rate above the multiple-comparison expectation; survivors are frozen and judged on 2026.
- **Kill if:** new pitches land at random with respect to vacancy; no model family survives its own holdout.
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. The scanner has three seasons; the zoo is cheap, but the multiple-comparison count will be large.
- **Callout?:** no.

---

## My top 5

1. **ECO-01, the rarity dividend.** It is the purest test of the lens, it is pitch-level so the sample is huge, and it differs cleanly from the unpredictability idea that already failed.
2. **ECO-05, the found hole.** "The league adjusted to him" is said every day and never dated or measured, and it gives both a callout and two player traits.
3. **ECO-18, range contraction.** It needs only Retrosheet, runs on 28 seasons, has a clear public rival to beat, and turns managers' private knowledge into a number.
4. **ECO-21, handling time.** It fits the callout-truth pattern that has worked so far, and the foul-ball check gives a rare chance to separate cause from a bad day.
5. **ECO-24 with ECO-25, the Price split and selection gradients.** One is exact bookkeeping that cannot fail to compute, the other is the standing engine the owner asked for, and they share the same tables.
