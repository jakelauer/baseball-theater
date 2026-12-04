# Ideation: space and geometry (lens code SPA)

Thirty ideas that treat the field, the strike zone and the swing as shapes. Nothing here has been run. Every "pass mark" is a proposal for a pre-registration, not a result.

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Notes that apply to every idea

**File names.** `$PITCH`, `$LAB` and `$WARDATA` are as defined in `poc/analytics-team/COMMON.md`.

**What I checked (schemas and one 2025 slice only; 2026 was not opened).**

- `$LAB/unified_<year>.parquet` has `px`, `pz`, `sz_top`, `sz_bot`, `cls` (ball, called, whiff, foul, inplay, hbp), `grp` (FB, BR, OS), `ptype`, `speed`, `hc_x`, `hc_y`, `ls`, `la`, `xwoba`, `dre`, `bat_speed`, `swing_len`. Location is filled on 99.6% of pitches. Hit coordinates are filled on 17.5% of pitches, which is every ball in play.
- `$PITCH` adds the columns the tidy file lacks. Fill rates on 2025: `arm_angle` 99.5%, `if_fielding_alignment` and `of_fielding_alignment` 99.5%, trajectory (`vx0`, `ax` and the rest) 99.6%, `attack_direction`, `swing_path_tilt` and the two `intercept_ball_minus_batter_pos_*` columns 46% (every swing), `miss_distance` 10.8% (every whiff), `fielder_2` to `fielder_9` 100%.
- `$PITCH umpire` is empty. The plate umpire comes from Retrosheet `umphome` in `$WARDATA/retrosheet/<year>plays.zip`, joined by date, home team and game number. That join is a small risk in every umpire idea.
- Retrosheet `loc` (the scorer's hit-location code, such as `78D`) is filled on over 97% of batted balls in 2005, 2015 and 2025 samples. It gives coarse spray back to 1998.
- There are no fielder coordinates and no runner coordinates in any file. Ideas that need them use stated proxies and are marked down for feasibility.

**Which season can judge.** Ideas that need only the tidy columns can be judged on 2026 through `$LAB/unified_2026.parquet`. Ideas that need `$PITCH`-only columns are marked "judge: 2025". They develop on 2023 and 2024 and are judged on 2025, unless the lead confirms those columns exist for 2026. A 2025 judgement is weaker, because 2025 has been looked at by earlier studies.

**The 2026 rule change.** The ledger says ball-strike challenges (ABS) arrived in 2026. Any called-strike idea is partly a 2025-to-2026 transfer test under a changed zone. I say so in each one.

**Shared geometry.**

- Spray angle: `atan2(hc_x − 125.42, 198.27 − hc_y)` in degrees, negative toward left field [memory]. Flip the sign for left-handed hitters to get "pull side positive".
- Zone coordinates: `u = px / 0.83` (plate half-width plus a ball radius, in feet) and `v = (pz − (sz_top + sz_bot)/2) / ((sz_top − sz_bot)/2)`. The rulebook zone is then the square from −1 to 1. Polar form: radius `r = max(|u|, |v|)`, angle `θ = atan2(v, u)`.
- "Baseline" means the registered plate-appearance baseline in `poc/analytics/lib/pa_baseline.py`, and "harness" means `poc/analytics/lib/harness.py`, which only lets a feature see earlier days.

**Cite marks.** `[memory]` marks what I recall about other sites and have not re-read. `[read: file]` marks what I read here.

---

## SPA-01: Aim-point regret
- **Idea:** Every pitcher has a scatter cloud around where he aims. Given his own scatter, there is a best place to aim each pitch. Measure how far his real aim sits from that best place, in runs.
- **Why it might be true:** The run value of a location has cliffs: the edge of the zone is worth a lot, but two inches inside it is a hittable strike and two inches outside is a ball. A pitcher with a wide scatter who aims at the edge pays for both. He should aim further in or further out than a pitcher with tight scatter. Some pitchers copy the aim of better-commanded pitchers.
- **Compute:** From `$LAB unified_2023–25`: build a league run-value surface `dre` over (`u`, `v`) by `grp`, batter side and count class (ahead, even, behind), smoothed on a 2-inch grid. For each pitcher, pitch group and batter side, take his aim as the centroid of (`u`, `v`) and his scatter as the covariance of locations around that centroid. Slide his whole cloud over the surface. The shift that gives the lowest expected runs is his best aim. Regret is expected runs at the real aim minus expected runs at the best aim, per 100 pitches. Also keep the direction and length of the shift.
- **Beats what:** Location+ (FanGraphs) [memory] and walk rate, as measures of command. Neither says where he should aim instead.
- **Test:** Two parts. First, split-half reliability of regret within a season; pass at 0.5 or better. Second, among pitchers with 800 or more pitches in back-to-back seasons 2023 to 2025, those whose aim moved toward their best aim should improve their `dre` per 100 on that pitch more than those who moved away. Pass: correlation of "movement toward best aim" with improvement at least 0.15, with a bootstrap interval over pitchers that excludes zero. Then freeze the 2025 best aims and judge on 2026.
- **Kill if:** Regret is under 0.1 runs per 100 for nearly everyone (pitchers already aim well), or moving toward the best aim does not go with improvement.
- **Novelty (1–5):** 4. Command models exist; a per-pitcher "best aim given your own scatter" with a regret in runs I have not seen published [memory].
- **Feasibility (1–5):** 4. A grid convolution per pitcher and pitch; minutes.
- **Callout?:** Yes. "His slider is aimed at the corner, but with his scatter the numbers say aim four inches lower. He has given up the third most runs in baseball to that choice."

## SPA-02: The miss ellipse, live
- **Idea:** Track the size of a pitcher's location scatter today against his own usual size. When the ellipse swells, trouble follows.
- **Why it might be true:** The first pass found that today's strikeouts and today's fastball speed predict the rest of the outing [read: poc/analytics/SUMMARY.md]. Command is the third leg. Scatter grows with fatigue before results show it, because a few bad misses can still be fouled off or taken.
- **Compute:** From `$LAB unified`: for each pitcher, pitch group and batter side, his season-to-date centroid and covariance of (`u`, `v`), using earlier days only (harness). In a game, for his first 40 pitches, compute each pitch's squared distance from the matching centroid, scaled by his own covariance (a Mahalanobis distance). Today's score is the mean of those against the expected value of 2. Outcome: baseline wOBA residual and walk rate for batters after pitch 40.
- **Beats what:** Balls per pitch so far today, and the first pass's strikeouts-so-far signal (T12 in the ledger).
- **Test:** Develop on 2023 to 2025. Top third against bottom third of today's score: gap in rest-of-outing wOBA residual. Pass on 2026: gap of at least 10 points of wOBA, interval excluding zero by bootstrap over games, and still at least 6 points after controlling for strikeouts so far, speed against norm and balls per pitch.
- **Kill if:** The gap vanishes once balls per pitch so far is in the model. Then it is only a walk counter.
- **Novelty (1–5):** 3. Ledger idea A3 is the release-point version; this is the plate-side version scaled to his own shape. Public sites do not show in-game command against own norm [memory].
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "His misses tonight are spread half again as wide as usual. Pitchers in that spot give up about fifteen more points the rest of the way."

## SPA-03: Tonight's drift arrow
- **Idea:** Not how wide the misses are, but which way the whole cloud has moved today. An arrow from his usual centroid to tonight's.
- **Why it might be true:** A tired or mistimed delivery releases early or late, which moves pitches along one line: up and to the arm side, or down and to the glove side [memory]. The direction should tell fatigue from a deliberate game plan. A plan moves one pitch; fatigue moves them all the same way.
- **Compute:** As SPA-02, but keep the mean displacement vector (Δu, Δv) of the first 40 pitches by pitch group. Rotate into his arm-slot frame using `$PITCH arm_angle` (season mean): one axis along the arm-slot line, one across it. Features: displacement along the line, and whether all pitch groups moved the same way (mean pairwise cosine).
- **Beats what:** Fastball speed against his norm today (T10, the best in-game signal so far).
- **Test:** Develop 2023 to 2025. Hypothesis: "all pitches drifted up and arm-side" predicts worse rest-of-outing than "one pitch moved". Pass on 2026: 8 points of wOBA between the top and bottom thirds of common drift along the arm line, after speed and strikeouts so far. The arm-angle mean is a season constant per pitcher, so 2026 needs only one 2025 number per pitcher.
- **Kill if:** Direction adds nothing to the size of the drift, or drift is fully explained by who is batting (location plans by batter side).
- **Novelty (1–5):** 4. The arm-slot frame and the "all pitches together" test are, I believe, new [memory].
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "Everything he throws is sailing three inches up and in to righties tonight. That pattern usually means the tank is emptying."

## SPA-04: The league's fear map
- **Idea:** Thirty teams' scouting on a hitter is visible in where they throw to him. Map where pitchers go against him compared with where the same pitchers go against similar hitters. Changes in that map are news before his results change.
- **Why it might be true:** Teams hold private data on a hitter's weaknesses and health. Their pitch locations reveal it. If the league starts pounding him inside, someone has seen a slower bat. The map pools thirty opinions.
- **Compute:** From `$LAB unified`: for each pitch, an expected location density given pitcher, pitch group, batter side and count, taken from that pitcher's pitches to all other hitters. For each hitter and month, the difference between the observed and expected density on a 5 by 5 grid of (`u`, `v`). Features: how far the map has moved from his own previous three months (sum of absolute differences), the share moved toward the zone's heart (challenge) and the share moved inside.
- **Beats what:** Zone rate and fastball rate against, which Savant and FanGraphs publish as single numbers [memory], and his own recent results.
- **Test:** Develop 2023 to 2025. Does the change in the map this month predict his baseline wOBA residual over the next 30 days, beyond his own last-30-days xwOBA and bat speed? Pass on 2026: hitters whose "challenge share" rose most (top fifth) underperform the bottom fifth by at least 12 points of wOBA over the next 30 days, interval excluding zero by bootstrap over hitters.
- **Kill if:** The map only follows results (lags them) and never leads. Check with a lead-lag correlation; kill if the lag side is larger and the lead side is zero.
- **Novelty (1–5):** 5. Using the league's revealed locations as a leading indicator, with a pitcher-specific expectation, is not public anywhere I know [memory].
- **Feasibility (1–5):** 4. Needs care with small monthly samples; shrink toward zero.
- **Callout?:** Yes. "Over the last three weeks the league has stopped nibbling and started throwing him strikes over the plate. Pitchers have noticed something."

## SPA-05: Map-overlap matchup
- **Idea:** Lay the pitcher's location map over the hitter's damage map and add up the overlap. That is a matchup number built from where, not from what pitch.
- **Why it might be true:** The pitch-type matchup (T9) was inconclusive [read: poc/analytics/LEDGER.md]. Location may carry more: a hitter who destroys low-in pitches facing a sinker pitcher who lives low-in to that side is a specific collision that pitch-type labels blur.
- **Compute:** From `$LAB unified`, earlier days only: the hitter's `dre` per pitch on a 5 by 5 (`u`, `v`) grid by pitcher hand and pitch group, shrunk toward the league surface for his side. The pitcher's location density on the same grid by batter side and pitch group, times his pitch mix. Overlap = sum over cells and groups of density times hitter value, minus the same sum with the league-average hitter and with the league-average pitcher (so only the interaction is left).
- **Beats what:** The registered baseline (who is batting, who is pitching, hands), and the T9 pitch-type matchup.
- **Test:** Develop 2023 to 2025 with the harness. Pass on 2026: top fifth against bottom fifth of overlap differ by at least 8 points of baseline wOBA residual, interval excluding zero by bootstrap over games, and "carry" (slope of the residual on the prediction) of at least 0.25.
- **Kill if:** Carry under 0.1, or the sign flips between 2025 and 2026 as T9's did.
- **Novelty (1–5):** 3. Heat-map matchups are a broadcast staple, but I know of no public, held-out-tested interaction number [memory].
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "This pitcher lives exactly where this hitter does his damage. The overlap is the highest of anyone in tonight's lineup."

## SPA-06: Holes, counted and found
- **Idea:** Describe a hitter's whiff map by its topology: how many separate holes he has, how big they are, and what share of the pitches he sees land in them. Then watch the league find a hole.
- **Why it might be true:** A hitter with one large hole can be attacked by anyone who can reach it. Two small holes on opposite corners are harder to exploit. And once the league finds a hole, the share of pitches thrown there climbs for weeks before his line falls.
- **Compute:** From `$LAB unified`: per hitter and pitcher hand, whiffs per swing and swings per pitch on a 7 by 7 (`u`, `v`) grid out to 1.5 zone units, shrunk to the league. A "hole" is a connected set of cells where expected strikes gained per pitch (swing rate times whiff rate, plus the called-strike rate on takes) beats the league by a set margin. Count holes (connected components), total hole area, and "exploited share": the share of pitches he sees that land in his holes, against the share the same pitchers throw there to others.
- **Beats what:** Strikeout rate and whiff rate; Savant's zone charts, which show the map but give no number for it [memory].
- **Test:** Reliability of hole count and area, odd against even games; pass at 0.4. Then the dynamic: a rise in exploited share over 30 days predicts a rise in strikeout rate over the next 30 days beyond his recent strikeout rate. Pass on 2026: top fifth of rise against bottom fifth differ by 1.5 points of strikeout rate, interval excluding zero.
- **Kill if:** Hole count is not repeatable, or exploited share never leads strikeouts.
- **Novelty (1–5):** 4. Counting holes as connected regions and tracking their exploitation is new to me [memory].
- **Feasibility (1–5):** 4. Connected components on a 49-cell grid is trivial; the risk is noisy maps.
- **Callout?:** Yes. "He has one hole, up and away, and this month 31 percent of pitches to him have gone there, up from 19."

## SPA-07: Damage-zone migration
- **Idea:** A hitter's best contact zone has a centre. Measure how far and which way that centre moves with two strikes, and against breaking balls. Some hitters carry their hot zone with them; some lose it.
- **Why it might be true:** With two strikes many hitters shorten up and let the ball travel. That should move the damage zone away and down, and shrink it. Hitters whose zone holds its place and size are the true two-strike hitters. The ledger's two-strike contact idea (T17) failed at season level; this asks where, not how often.
- **Compute:** From `$LAB unified`: per hitter, the `xwoba`-weighted centroid of (`u`, `v`) on balls in play, and the area of the region holding half his total `xwoba` on contact, separately for under two strikes and two strikes, and by `grp`. Migration = the vector between the centroids. Shrink = the area ratio. `bat_speed` and `swing_len` by count give the mechanism check.
- **Beats what:** Two-strike batting average and two-strike whiff rate.
- **Test:** Reliability across seasons 2023 to 2025; pass at 0.4 for migration length. Then: does the two-strike area ratio from earlier days predict his two-strike wOBA residual later, beyond his overall residual? Pass on 2026: 10 points between top and bottom thirds.
- **Kill if:** Migration is the same for everyone (a league constant with noise), as the personal third-time penalty turned out to be (T8).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Two-strike balls in play are about 150 a season per regular; pooling seasons is needed.
- **Callout?:** Yes. "With two strikes his hot zone barely moves. He is one of five hitters who keep their whole damage area."

## SPA-08: Decision-boundary mismatch
- **Idea:** Draw the line around where a hitter swings. Draw the line around where his swings pay. The area where the two regions disagree is his wasted territory.
- **Why it might be true:** Chase rate judges swings against the rulebook zone. But a hitter should swing where he personally does damage. A low-ball hitter who swings below the zone may be right, and one who takes strikes up may be right too.
- **Compute:** From `$LAB unified`: per hitter and pitcher hand, on a 9 by 9 (`u`, `v`) grid out to 1.6 units: swing rate (cells over 50% form his swing region), and the value of a swing against a take in that cell, from `dre` on his swings there (shrunk to the league) minus the league take value by count (cells where swinging is better form his pay region). Mismatch = area swung but not paying, plus area paying but not swung, each weighted by how often pitches land there.
- **Beats what:** Chase rate, Savant swing/take run value, and the SEAGER swing-decision measure [memory].
- **Test:** Does mismatch from season N predict walk rate, strikeout rate and wOBA in season N+1 beyond chase rate and zone-swing rate? Pass on 2026 from 2025: partial correlation at least 0.15 with next-season wOBA, interval excluding zero by bootstrap over hitters.
- **Kill if:** It is chase rate in disguise (correlation with chase rate above 0.9) or adds under 0.05 partial correlation. The first pass's tournament warns that season-level ground is crowded.
- **Novelty (1–5):** 3. Personalised swing value exists in pieces; an area of disagreement between two personal regions does not, to my knowledge [memory].
- **Feasibility (1–5):** 4.
- **Callout?:** No. Better as a player-page picture.

## SPA-09: Three-dimensional strikes
- **Idea:** The strike zone is a volume over the plate, but tracking data reports where the ball crosses the front. A pitch moving sideways can miss the front edge and still clip the back corner. Find who throws those, and whether umpires call them.
- **Why it might be true:** Home plate is 17 inches deep at its longest. A sweeper or a sidearm fastball can travel well over an inch sideways across that depth. Human umpires judge the whole flight. The 2026 challenge system judges the ball at one plane [memory], so pitchers who earned back-corner strikes should lose them on challenge, and pitchers who clip the front and exit should gain.
- **Compute:** From `$PITCH`: rebuild each trajectory from `vx0`, `vy0`, `vz0`, `ax`, `ay`, `az`, `release_pos_*` (constant acceleration). Find its position at the front of the plate, the middle and the back point, and test whether it passes through the plate's five-sided column between `sz_bot` and `sz_top` at any depth. Label each taken pitch: in at front only, in at back only, in throughout, never in. Per pitcher: share of takes that are "back only" or "front only", and the called-strike rate on each against a 2D model.
- **Beats what:** Any called-strike or framing model built on `plate_x`, `plate_z` alone, which is the standard [memory].
- **Test:** On 2023 and 2024, fit called-strike probability on 2D location; add the 3D label. Pass on 2025: the label improves log loss on takes within 2 inches of the edge, and "back only" pitches are called strikes at least 5 percentage points more than 2D-matched pitches. Second stage, needing 2026 trajectories: back-only specialists lose called strikes in 2026 relative to others.
- **Kill if:** The 3D label adds nothing once 2D location and movement are in the model.
- **Novelty (1–5):** 4. The idea of a 3D zone is discussed [memory]; a per-pitcher count of plane-only strikes tied to the challenge rule is not, as far as I know.
- **Feasibility (1–5):** 4. Judge: 2025 for stage one.
- **Callout?:** Yes. "That pitch missed the front of the plate by an inch and caught the back corner. He gets more of those than anyone."

## SPA-10: The umpire's corner radius
- **Idea:** Fit each umpire's called zone as a rounded rectangle with five numbers: width, height, centre shift (two numbers) and one number for how square the corners are. The corner number is the new one.
- **Why it might be true:** Called zones are known to be rounder than the rulebook's [memory]. If roundness differs by umpire and repeats, it decides the fate of exactly the pitches aimed at corners, and it interacts with which pitchers live there.
- **Compute:** From `$LAB unified` takes (`cls` ball or called) joined to Retrosheet `umphome`. Model: probability of a strike is a logistic function of `1 − (|(u−u0)/a|^n + |(v−v0)/b|^n)^(1/n)`, fitted per umpire-season by plain gradient descent, by batter side. `n` = 2 is an ellipse; a large `n` is a square. Then per pitcher: share of his takes within 3 inches of a rulebook corner.
- **Beats what:** Umpire zone size or accuracy as published on umpire scorecard sites [memory], and the earlier study's umpire fingerprint (zone width, reliability 0.63) [read: poc-value-discovery IDEAS.md S9].
- **Test:** Year-to-year correlation of `n` by umpire, 2023 to 2025; pass at 0.4. Then predict: in games with a square-zone umpire, corner-heavy pitchers gain called strikes over their norm. Pass on 2026: the interaction term is positive with an interval excluding zero by bootstrap over games. Note that 2026 challenges may square every zone; a shrinking spread in `n` in 2026 is itself a finding.
- **Kill if:** `n` does not repeat by umpire once width and height are fitted.
- **Novelty (1–5):** 4. Shape fits exist in the research literature [memory]; a per-umpire squareness number crossed with pitcher corner use I have not seen.
- **Feasibility (1–5):** 3. About 90 umpires, 4,000 or more takes each, a hand-written fit, and the game join.
- **Callout?:** Yes. "Tonight's plate umpire has one of the roundest zones in the game. The low-away corner is a ball with him six times in ten."

## SPA-11: Catcher bulges and battery fit
- **Idea:** Describe each catcher's framing as a shape: going around the zone's border by angle, where does he push the called-strike line outward? Then match the catcher's bulges to where each pitcher works the border.
- **Why it might be true:** Framing is a set of separate skills: the low pitch, the glove-side pitch, the high pitch. Savant splits framing into eight border zones [memory]. A pitcher who lives on the low arm-side border gains from a catcher whose bulge is there and gains nothing from one whose bulge is high. Team totals hide that fit.
- **Compute:** From `$LAB unified` takes with `r` between 0.75 and 1.25, plus `$PITCH fielder_2` for the catcher and Retrosheet `umphome`. Fit league called-strike probability on (`r`, `θ`, batter side, count). Per catcher, the residual as a function of `θ`, summarised by its first three Fourier terms (overall push, a top-bottom term, a side-to-side term, a four-corner term). Per pitcher, the density of his border takes over `θ`. Fit = the integral of catcher residual times pitcher border density.
- **Beats what:** Savant catcher framing runs applied as one number to every pitcher [memory], and the earlier study's framing estimate [read: poc-value-discovery IDEAS.md A14].
- **Test:** Fit catcher shapes and pitcher densities on earlier seasons. For pitcher-catcher pairs that are new in the test season, predict the pair's extra called strikes. Pass: on new pairs, the fit term predicts better than catcher total framing times pitch count, by at least 5% lower squared error, interval excluding zero by bootstrap over pairs. Judge on 2026 if `fielder_2` can be had from the 2026 feed; else 2025.
- **Kill if:** Catcher shape beyond the constant term does not repeat year to year (correlation under 0.3 for the second and third terms).
- **Novelty (1–5):** 4. Directional framing exists; a battery-fit prediction for new pairs is new to me.
- **Feasibility (1–5):** 3. Three joins, and 2026's challenge system weakens the judge.
- **Callout?:** Yes. "This catcher steals the low strike better than anyone, and tonight's starter throws more low border pitches than anyone. It is the best fit on the staff."

## SPA-12: The breathing zone
- **Idea:** Measure tonight's called zone as an area in square inches, updated as the game goes, against this umpire's own normal.
- **Why it might be true:** Zones are known to grow in three-ball counts and shrink with two strikes, and to grow in lopsided games [memory]. Whether a given umpire's zone on a given night is running large, and whether that carries to the late innings, is the live question.
- **Compute:** From `$LAB unified` takes and Retrosheet `umphome`. League model of called-strike probability on (`u`, `v`, count, batter side). Tonight's zone area through inning 5 = rulebook area times (1 + the mean residual on border takes, scaled by border width). Compare with the umpire's season norm from earlier days.
- **Beats what:** The umpire's season average zone size, which is what scorecard sites give [memory].
- **Test:** Does the residual through inning 5 predict the residual in innings 6 to 9 of the same game, beyond the umpire's season norm? Pass on 2026: within-game carry slope at least 0.3 with an interval excluding zero, bootstrap over games. Also test whether a large zone tonight predicts strikeouts over baseline late.
- **Kill if:** The carry is fully explained by which catchers and pitchers are in the game.
- **Novelty (1–5):** 3. Count and score effects are known; a live per-game area against the umpire's own norm, with a tested carry, is not published that I know of.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "The zone tonight is running about nine percent bigger than this umpire's usual. Both starters have gained four strikes from it."

## SPA-13: Tailoring to the hitter's height
- **Idea:** Each hitter's zone has its own top and bottom. Measure whether a pitcher moves his vertical target with the hitter's zone, or throws to the same absolute height for everyone.
- **Why it might be true:** A fastball at the letters of a tall hitter is belt-high to a short one. Pitchers and catchers who re-aim for each hitter keep their pitches on the edges. Those who do not give short hitters balls and tall hitters meatballs.
- **Compute:** From `$LAB unified`: per pitcher and pitch group, regress `pz` on the hitter's zone midpoint `(sz_top + sz_bot)/2` and half-height, with count as a control. A slope of 1 means full tailoring; 0 means none. Also the same per catcher (`$PITCH fielder_2`), pooling his pitchers.
- **Beats what:** Location+ and zone rate, which score each pitch against the zone but do not isolate this habit [memory].
- **Test:** Reliability of the slope odd against even games; pass at 0.4. Then: against hitters in the tallest and shortest fifths, low-slope pitchers should do worse than their baseline. Pass on 2026: interaction of slope with "extreme-height hitter" worth at least 8 points of baseline wOBA residual, interval excluding zero.
- **Kill if:** All pitchers have about the same slope, or the slope does not relate to results against extreme-height hitters.
- **Novelty (1–5):** 5. I know of no public measure of this.
- **Feasibility (1–5):** 5. One regression per pitcher.
- **Callout?:** Yes. "He throws his high fastball to the same spot whoever is up. Against a hitter this short, that spot is a ball."

## SPA-14: The displacement surface
- **Idea:** Value a pitch by the arrow from the previous pitch's location to this one, beyond where this one lands. Build the league map of which arrows work, and which pitchers and hitters depart from it.
- **Why it might be true:** "Change the eye level" is old advice [memory]. If true, a pitch a long way above the last one should beat the same pitch after a neighbour. The earlier study found tunnelling and unpredictability dead as overall pitcher traits [read: poc/analytics/LEDGER.md]. This asks a narrower question, about the pitch, and then about hitters: who is hurt by vertical jumps, who by horizontal.
- **Compute:** From `$LAB unified`, within a plate appearance: (Δu, Δv) from the previous pitch, plus the speed change. Residual of `dre` (and of whiff on swings) after a model on the pitch's own location, group, count and hands. Smooth the residual over (Δu, Δv). Per hitter: his residual split into vertical-jump and horizontal-jump terms.
- **Beats what:** A location-and-type pitch value model with no memory, such as the public location and stuff models [memory].
- **Test:** Fit the surface on 2023 and 2024; pass on 2025 and then 2026 if it lowers squared error of `dre` on pitches after the first of a plate appearance, with an interval excluding zero by bootstrap over games. Hitter traits: year-to-year correlation at least 0.3.
- **Kill if:** The surface is flat (under 0.05 runs per 100 between best and worst arrows).
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "That is the fourth pitch in a row within a baseball's width of the last one. Hitters gain when a pitcher stops moving the target."

## SPA-15: The steering matrix
- **Idea:** For each hitter, measure how the direction he hits the ball depends on where the pitch is and how fast. Then predict his spray against today's pitcher by feeding that pitcher's locations through it.
- **Why it might be true:** Away pitches go the other way and inside pitches get pulled, but hitters differ in how strongly. A hitter with a steep slope sprays to match the pitcher. A hitter with a flat slope pulls everything. So his spray chart tonight depends on the pitcher, and a season spray chart is the wrong picture to position against.
- **Compute:** From `$LAB unified` balls in play: per hitter, regress pull-side spray angle on `u`, `v`, `speed` and `grp`, separately for grounders (`la` under 10) and air balls, shrunk to the league slopes. Per pitcher: his location and speed distribution by batter side. Predicted spray for a matchup = the hitter's regression applied to the pitcher's distribution.
- **Beats what:** The hitter's season spray chart and pull rate, which is what Savant positioning and broadcasts use [memory].
- **Test:** For each ball in play in the test season, predict pull-side or not from earlier days. Pass on 2026: the matchup prediction beats the hitter's own pull rate in log loss, with an interval excluding zero, bootstrap over games. Second: slope reliability year to year at least 0.4.
- **Kill if:** The pitcher's locations add nothing to the hitter's own pull rate.
- **Novelty (1–5):** 3. The physics is known; the tested per-matchup prediction is, I think, not public.
- **Feasibility (1–5):** 5.
- **Callout?:** Yes. "He pulls 46 percent of his grounders, but against a pitcher who lives away like this one, expect closer to 33."

## SPA-16: Is the shade right?
- **Idea:** Grade each infield shade decision against the hitter's matchup spray. Count, by team, how often the defence shades a hitter who does not warrant it, or stands straight against one who does.
- **Why it might be true:** Since the 2023 limits, infielders can still shade toward the bag. Teams differ in how well their positioning model follows the hitter and the pitcher. The earlier study named fielder credit after the shift limits as its most important gap [read: poc-value-discovery IDEAS.md E15].
- **Compute:** From `$PITCH`: `if_fielding_alignment` (Standard, Infield shade, Strategic) on each pitch, with grounder spray from `hc_x`, `hc_y`. Fit league out probability on grounders over (spray angle, `launch_speed`, batter side, alignment). For each hitter, the expected gain from shading given his grounder spray density (SPA-15 version preferred). Team score = mean gain realised minus gain available. Also the plain version: batting average on grounders by alignment for each hitter's pull-concentration band.
- **Beats what:** Savant's shade rates, which count shades but do not value them [memory]; team defensive efficiency.
- **Test:** Develop 2023 and 2024; judge 2025. Reliability of the team score between halves at least 0.4. Pass: team score in the first half predicts team grounder out rate over expected in the second half, correlation at least 0.3 (30 teams, so the interval will be wide; pool three seasons).
- **Kill if:** The three-way alignment label is too coarse: out probability does not differ by label once spray and speed are known.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. The label is coarse and there are no fielder coordinates. Judge: 2025.
- **Callout?:** Yes. "They are shading him to pull, but against this pitcher he goes the other way more than half the time. That hole at short is real."

## SPA-17: Open acreage
- **Idea:** With no fielder tracking, rebuild each fielder's territory from where he actually makes outs. The union of nine territories, laid over where balls land, leaves gaps. Measure the gaps for each team and each lineup card.
- **Why it might be true:** Outs Above Average grades each fielder on his own chances. It does not see the seams between two fielders, or two neighbours whose ranges overlap and waste coverage. A team can have nine fair fielders and a hole in right-centre.
- **Compute:** From `$PITCH` balls in play: for outs, `hit_location` gives the fielder's position number and `hc_x`, `hc_y` the spot. Per fielder-season (via `fielder_3` to `fielder_9`), take the region holding 90% of his outs on a polar grid of spray angle and distance, split by air and ground. For a defensive nine, overlay the regions. Open acreage = the share of league hit-probability-weighted landing density that falls outside all nine regions. Overlap waste = density covered twice.
- **Beats what:** Team Outs Above Average summed over players (`$WARDATA savant/oaa_*.csv`), and team defensive efficiency.
- **Test:** Develop 2023 and 2024. Regions from the first half; predict second-half team batting average on balls in play. Pass on 2025: open acreage adds to summed OAA, partial correlation at least 0.25 pooled over three seasons of 30 teams, interval by bootstrap over team-seasons.
- **Kill if:** Open acreage is just summed OAA again (correlation above 0.9), or regions are set by who pitches and not by who fields.
- **Novelty (1–5):** 5. Territory unions and seams from out locations alone I have not seen [memory].
- **Feasibility (1–5):** 3. Out locations are a biased picture of range (they show where balls went). Needs a correction by chance density. Judge: 2025.
- **Callout?:** Yes. "With tonight's outfield, the gap in right-centre is the widest this team has put out all year."

## SPA-18: The throw-distance frontier
- **Idea:** For each infielder, find the longest throw from which he still gets an average runner. That is a frontier line across the infield, and it is his arm measured in outs, not in miles per hour.
- **Why it might be true:** Arm strength leaderboards give speed [memory]. What matters is the combination of release time, accuracy and speed, and that shows only in whether the runner is out from deep in the hole. Two shortstops with the same arm speed can have frontiers ten feet apart.
- **Compute:** From `$PITCH` grounders with `hit_location` 4, 5 or 6: the fielding spot from `hc_x`, `hc_y`, its distance to first base (in feet, using the standard scale of about 2.5 feet per unit [memory]), `launch_speed`, and the batter's sprint speed from `$WARDATA savant/sprint_<year>.csv`. Outcome: out at first or not (events). Fit league out probability on (throw distance, exit speed, sprint speed). Per fielder, the throw distance where his fitted out probability against an average runner crosses 50%.
- **Beats what:** Savant arm strength in miles per hour, and OAA's lateral breakdown [memory].
- **Test:** Year-to-year correlation of the frontier 2023 to 2025; pass at 0.4. Then: the frontier predicts next-season out rate on long-throw chances better than arm strength does. Judge 2025.
- **Kill if:** The coordinates of non-outs are where the ball was picked up by someone else (an outfielder), so the infielder's failures are missing. Check first: if under half of infield singles carry an infielder's `hit_location`, kill.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 3. The missing-failures problem above is real.
- **Callout?:** Yes. "From that deep in the hole, most shortstops lose that runner. His line is eight feet deeper than average."

## SPA-19: The hold radius
- **Idea:** For each outfielder, find the throw distance inside which runners stop trying to take the extra base. That circle is his deterrence, in feet.
- **Why it might be true:** The earlier study found outfield arms real but noisy, and the ledger lists deterrence beyond kills as open (D4) [read: poc/analytics/LEDGER.md]. Throw distance is the missing covariate. An arm's reputation shows as runners holding from spots where they would run on someone else.
- **Compute:** From `$PITCH`: singles and doubles to the outfield with a runner on first or second (`on_1b`, `on_2b`), the fielding spot from `hc_x`, `hc_y`, and the outfielder from `fielder_7` to `fielder_9` by `hit_location`. Throw distance = fielding spot to the target base (third or home). Whether the runner advanced comes from the next pitch's base state in the same half inning, or from Retrosheet `br*_post` columns. Fit league attempt probability on (throw distance, outs, runner sprint speed, exit speed). Per outfielder: the throw distance at which the fitted attempt rate against him is 50%, against the league's.
- **Beats what:** Outfield assists, and Savant arm strength and arm value [memory].
- **Test:** Year-to-year correlation at least 0.35 on 2023 to 2025; movers keep it. Pass: the hold radius predicts next-season attempt rate against him better than his assists or arm speed (lower squared error, interval excluding zero by bootstrap over fielders). Judge 2025.
- **Kill if:** The radius is set by park and position only, with no fielder signal.
- **Novelty (1–5):** 4. Different from D4 by using throw geometry and reporting a distance.
- **Feasibility (1–5):** 3. Advancement has to be rebuilt from base states.
- **Callout?:** Yes. "Runners stop testing him from 240 feet. Against the average right fielder they run until 215."

## SPA-20: The funnel index
- **Idea:** Each pitcher sends batted balls toward certain parts of the field. Measure how much of that flow goes toward his own team's best fielders.
- **Why it might be true:** The ledger lists defence-staff fit as bounded but not excluded, in the general form "ground-ball pitchers gain from good infields" (I1) [read: poc/analytics/LEDGER.md]. The directional form is sharper. A sinker pitcher who gets righties to pull grounders is feeding the shortstop and third baseman by name. If they are the weak link, he is unlucky in a way that follows him only while he stays.
- **Compute:** From `$PITCH`: per pitcher-season, the share of his balls in play fielded or landing in each position's sector (spray-angle and depth sectors, by air and ground). Per team-season, each position's OAA per chance from `$WARDATA savant/oaa_<year>.csv`, weighted by who played behind him (`fielder_*`). Funnel index = sum over sectors of his share times that fielder's quality, minus the team average quality.
- **Beats what:** The pitcher's batting average on balls in play against his xwOBA-based expectation, and team-level defence adjustments in fielding-independent measures.
- **Test:** Does the funnel index explain his same-season gap between actual and expected results on balls in play, beyond team defence as one number? Pass on 2025 (develop 2023 and 2024): partial correlation at least 0.15, interval excluding zero by bootstrap over pitchers. Then movers: the gap changes as predicted when the pitcher changes teams.
- **Kill if:** The effect is under 1 run a season at the 90th percentile, the bound the earlier study used.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Judge: 2025.
- **Callout?:** Yes. "Four in ten balls hit off him go to the left side, where this team has its two best gloves. No starter is better matched to his own infield."

## SPA-21: Wall-profile fit for movers
- **Idea:** Trace each park's fence as a distance for every direction, from the data. Lay a hitter's deep fly balls over each park's trace. Use it to forecast what happens when he changes teams.
- **Why it might be true:** A hitter whose fly balls cluster at 370 feet to the pull side gains in a park that is 330 down the line and loses in one that is 355. The earlier study found directional park factors add almost nothing as a correction for everyone [read: poc/analytics/LEDGER.md, dead list]. This is different: it is an interaction between one hitter's shape and one park, used only for a forecast. Savant publishes expected home runs by park [memory], so the home-run part alone is not new. The new parts are doubles off the wall, the outfield floor area, and a held-out test on movers.
- **Compute:** From `$PITCH`: per `home_team` and 5-degree spray bin, the wall distance = the 5th percentile of `hit_distance_sc` on home runs. Outfield floor area = the area between a 200-foot arc and the wall trace. Per hitter: the density of air balls over (spray angle, `hit_distance_sc`, `launch_angle`). Predicted home runs and wall doubles in a park = his density laid over that park's trace, with a league catch-probability model for the floor. Check Retrosheet `loc` codes for 1998 to 2022 as a coarse long-run version.
- **Beats what:** A single park run factor applied to the hitter, and Savant expected home runs by park [memory].
- **Test:** Hitters who changed home parks between 2023 and 2025: predict the change in home runs per fly ball and in extra-base hits per air ball at home. Pass on 2025 movers: lower squared error than the single park factor, interval excluding zero by bootstrap over hitters. Then freeze and judge on 2026 movers (needs only tidy columns plus the park, if the park is in the 2026 file).
- **Kill if:** No gain over the single factor, which the dead list suggests is possible.
- **Novelty (1–5):** 2. Mostly a careful test of something public.
- **Feasibility (1–5):** 4. Movers are few (perhaps 60 regulars a year), so intervals will be wide.
- **Callout?:** Yes. "Nine of his fly-ball outs last year would have cleared this park's left-field wall."

## SPA-22: One swing or two
- **Idea:** Look at a hitter's batted balls as a cloud in launch angle and spray angle. Count the clumps. Some hitters have one cloud; some have two separate ones, which means two different swings.
- **Why it might be true:** A hitter with pulled fly balls and opposite-field grounders in two clumps has an "A" swing and a defensive swing. Averages such as mean launch angle describe neither. Two-clump hitters should show bigger gaps by count and be harder to describe with one expected number.
- **Compute:** From `$LAB unified` balls in play: per hitter-season, points (`la`, pull-side spray angle, `ls`). Fit one and two Gaussian clumps by a hand-written expectation-maximisation loop, and take the gain in fit per ball. Also the dip in the launch-angle histogram between its two modes. Label each ball with its clump, then the share of "B" clump balls by count and by pitch group.
- **Beats what:** Savant's launch-angle sweet-spot rate and its pulled-air rate [memory], and average launch angle.
- **Test:** Year-to-year correlation of the two-clump gain; pass at 0.4. Then: for two-clump hitters, does the share of B-swing balls by count from earlier days predict their two-strike xwOBA on contact better than their overall xwOBA on contact does? Pass on 2026: lower squared error, interval excluding zero.
- **Kill if:** Every hitter is two-clump for the trivial reason that grounders and flies always separate. Guard: measure against the league's own two-clump shape, and kill if no hitter departs from it reliably.
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4.
- **Callout?:** Yes. "He really has two swings. With two strikes he switches to the second one eight times in ten, and it has never produced a home run."

## SPA-23: Near misses
- **Idea:** Not all swings and misses are equal. Measure how far the bat missed the ball. A hitter who misses by an inch is closer to contact than one who misses by six.
- **Why it might be true:** A whiff rate treats a foul tip's cousin and a wild flail the same. Miss distance should stabilise faster than whiff rate, because every whiff gives a continuous reading. It may also flag a hitter about to cut his strikeouts, or a pitcher whose whiffs are fragile.
- **Compute:** From `$PITCH`: `miss_distance` on whiffs (10.8% of pitches in 2025), by batter, with `plate_x`, `plate_z`, `pitch_type` and `release_speed`. Residual against a league model of miss distance on location, pitch type and speed. Batter measure: mean residual, and the share of whiffs under a set distance. The same for pitchers (misses induced). Add direction where it can be had: over or under the ball, from `swing_path_tilt` and `plate_z`.
- **Beats what:** Whiff rate and contact rate.
- **Test:** Develop on 2023 and 2024 if the column is filled in those seasons (check first), judge on 2025. Split-half reliability against whiff rate's at equal sample. Pass: first-half miss-distance residual predicts second-half whiff rate beyond first-half whiff rate, partial correlation at least 0.15, interval excluding zero by bootstrap over hitters.
- **Kill if:** It adds nothing beyond whiff rate, or the column is missing before 2025 so that there is no season to judge on.
- **Novelty (1–5):** 4. The column is recent and I know of no public leaderboard or test of it [memory].
- **Feasibility (1–5):** 3. Depends on coverage in earlier seasons. Judge: 2025.
- **Callout?:** Yes. "He has swung through three sliders tonight, but by less than an inch each time. He is closer than it looks."

## SPA-24: The timing plane
- **Idea:** For each hitter, measure how far his contact point moves, front to back, for each extra mile per hour of pitch speed. A hitter with a steep slope is at the mercy of speed changes.
- **Why it might be true:** Meeting a faster pitch deeper is normal. But some hitters adjust the start of the swing to hold the contact point steady, and some do not. The second kind should be hurt by pitchers with big speed gaps between pitches, and helped by pitchers who throw one speed.
- **Compute:** From `$PITCH` swings: `intercept_ball_minus_batter_pos_y_inches` (contact depth relative to the hitter) regressed per hitter on `release_speed` and `plate_x`, shrunk to the league slope. Per pitcher: the spread of his speeds, weighted by usage. Matchup term = hitter slope times pitcher speed spread.
- **Beats what:** The hitter's results by pitch group (fastball, breaking, offspeed run values on Savant) [memory], and the T9 pitch-type matchup.
- **Test:** Slope reliability between halves at least 0.4. Pass on 2025 (develop 2023 and 2024 if the column exists there): the matchup term explains baseline wOBA residual, 8 points between top and bottom fifths, interval excluding zero by bootstrap over games.
- **Kill if:** Every hitter has the same slope within noise.
- **Novelty (1–5):** 5. Intercept points are published as averages [memory]; the slope against speed as a trait, and as a matchup term, is new to me.
- **Feasibility (1–5):** 3. Column coverage by season must be checked. Judge: 2025.
- **Callout?:** Yes. "His contact point moves more with pitch speed than almost anyone's. Tonight's starter has a 14 mile an hour gap between his fastball and his curve."

## SPA-25: Late tonight
- **Idea:** Use the direction of the bat at contact on every swing, fouls included, to say whether a hitter is early or late on a pitcher tonight, and whether he catches up the next time he sees him.
- **Why it might be true:** The third-time-through penalty is real [read: poc/analytics/SUMMARY.md]. The mechanism is assumed to be timing. Bat direction on each swing is a direct reading of timing, available on fouls and misses too, so it gives a signal after three swings where results need thirty.
- **Compute:** From `$PITCH` swings: `attack_direction` (the bat's horizontal direction at contact), residual against the hitter's own norm for that pitch group and plate location (earlier days only). In a game: the mean residual on his swings against this pitcher's fastball in his first plate appearance, and its change by the second and third. Outcome: his baseline wOBA residual in later plate appearances that game.
- **Beats what:** Times through the order as a count, and the hitter's results so far tonight (which the first pass found worthless: T2, T14).
- **Test:** Develop 2023 and 2024 where the column exists, judge on 2025. Pass: hitters who were late in the first look and closed the gap in the second do better in the third look than those who stayed late, by 15 points of wOBA, interval excluding zero by bootstrap over games. Also: team-level average lateness against a starter through two innings predicts his rest-of-outing results beyond strikeouts so far.
- **Kill if:** Lateness does not carry from one plate appearance to the next in the same game (within-game correlation under 0.05).
- **Novelty (1–5):** 5.
- **Feasibility (1–5):** 3. Judge: 2025. A live version needs bat tracking in the game feed.
- **Callout?:** Yes. "The whole lineup is behind his fastball tonight, by more than any team has been against him this year."

## SPA-26: Plane match
- **Idea:** The ball comes in on a downward line. The bat travels on an upward line. Measure the angle between the two for each swing, and predict a matchup from this hitter's swing plane and this pitcher's approach angles.
- **Why it might be true:** When the two lines agree, the bat is in the ball's path for longer, so timing errors cost less. A flat high fastball against a steep uppercut leaves a very short window. Savant publishes attack angle and an "ideal attack angle" rate per hitter [memory], but not the match against a named pitcher.
- **Compute:** From `$PITCH`: the pitch's vertical and horizontal approach angles at the plate from `vy0`, `vz0`, `vx0`, `ay`, `az`, `ax`. On swings, the bat's `attack_angle`, `attack_direction` and `swing_path_tilt`. Mismatch = the angle between the two lines. League model: whiff and `estimated_woba_using_speedangle` as a function of mismatch. Matchup forecast: the hitter's swing plane by pitch height (he adjusts) against the pitcher's approach-angle distribution by pitch type.
- **Beats what:** Vertical approach angle alone as a pitch trait, the hitter's attack angle alone, and the baseline.
- **Test:** Develop 2023 and 2024 where columns exist, judge on 2025. Pass: the matchup forecast explains whiff per swing in new pitcher-hitter meetings beyond each side's own whiff rate, with a carry slope of at least 0.25 and an interval excluding zero by bootstrap over games.
- **Kill if:** Mismatch is explained by pitch height alone.
- **Novelty (1–5):** 3. The parts are public; the tested matchup number is not, to my knowledge.
- **Feasibility (1–5):** 3. Judge: 2025.
- **Callout?:** Yes. "His swing is the steepest in the lineup and this fastball comes in flatter than any he has seen this month. Those two lines barely cross."

## SPA-27: The revealed lead
- **Idea:** With no tracking of leads, read a runner's lead from how pitchers react to it: how often they throw over, step off, or rush. Combine that with what the runner then does.
- **Why it might be true:** Pitchers throw over to big leads. Since 2023 they have only two free disengagements per batter [memory], so each one is costly and is spent on real threats. The ledger says lead and jump are the skill and sprint speed the tool, but lists that as needing tracking data (E1). The pickoff record is a proxy that goes back to 1998. The earlier study found that throwing over does not deter [read: poc/analytics/LEDGER.md, dead list]. This asks something else: whether throws drawn measure the runner.
- **Compute:** From `$WARDATA retrosheet/<year>plays.zip`: the `pitches` string marks pickoff throws to each base with the base's number [memory]; `br1_pre` names the runner. Per runner-season: pickoff throws drawn per pitch while on first with second open, against expectation from the pitcher's own throw rate, count, outs, score and the runner's sprint speed (`savant/sprint_<year>.csv`, 2016 on). Revealed lead = the residual. Add picked-off rate and steals attempted per chance from `$WARDATA events` (`sb2`, `cs2`, `pko1`).
- **Beats what:** Sprint speed, and stolen-base attempt rate.
- **Test:** Year-to-year correlation at least 0.4. Pass: revealed lead from earlier days predicts steal success and first-to-third rate beyond sprint speed, partial correlation at least 0.15, developed on 2016 to 2024 and judged on 2025. Then 2026 if the feed's pickoff events were kept.
- **Kill if:** Throws drawn track only sprint speed and attempt rate, with nothing left over.
- **Novelty (1–5):** 3.
- **Feasibility (1–5):** 4. The plays file is large (about 100 MB a season unzipped); read two columns in a stream.
- **Callout?:** Yes. "Pitchers throw over to him three times as often as his speed alone would explain. They know what his lead looks like."

## SPA-28 (meta): The shape factory
- **Idea:** A generator that keeps inventing spatial measures. Pick any outcome, lay it as a surface over any pair of coordinates, and read off a fixed list of shape descriptors. Every combination is a candidate measure, tested the same way each season.
- **Why it might be true:** The first pass's tournament built 420 season statistics from rates and found nothing [read: poc/analytics/SUMMARY.md]. Rates throw away the shape. Shape descriptors are a different family of numbers from the same data, and most of the ideas above are single draws from it.
- **Compute:** Coordinate pairs: plate (`u`, `v`); release (`release_pos_x`, `release_pos_z`); movement (`pfx_x`, `pfx_z`); spray and launch angle; spray and distance; exit speed and launch angle; pitch-to-pitch displacement. Outcomes: `dre`, whiff, swing, called strike, `xwoba`, bat speed, density itself. Conditions: count class, pitch group, hand, times through, inning. Descriptors: centroid, spread along each axis, orientation of the main axis, area above a level, number of separate regions above a level, number of enclosed holes, mean gradient size, the offset between two surfaces' centroids, and the overlap between two surfaces. Each candidate goes through reliability first (odd against even games at 0.4), then added value against the public set, with the tournament's multiple-comparison correction from `harness.py`.
- **Beats what:** The first pass's rate-based metric tournament (P03).
- **Test:** The machine passes if, after correction, at least 3 candidates survive on a held-out season where chance predicts fewer than 1, and at least 1 survives on 2026. Pre-register the full grid size before running.
- **Kill if:** Survivors are no more than chance, as with the 420.
- **Novelty (1–5):** 4. A grammar of shape descriptors over outcome surfaces is, I believe, new as a standing generator.
- **Feasibility (1–5):** 3. Perhaps 5,000 candidates; needs batching under the time limit.
- **Callout?:** No, but its survivors would be.

## SPA-29 (meta): The spatial residual scan
- **Idea:** Take the best public model for a job. For each player, park, umpire and catcher, search space for the one region where that model is most wrong for him. Register each season's biggest anomalies and check them the next season.
- **Why it might be true:** A model can be right on average for a player and wrong in a corner: xwOBA wrong on his opposite-field fly balls, the called-strike model wrong low and away for one catcher, the out model wrong in one park's left-centre. A proposal for a residual atlas exists (P12) [read: poc/analytics/proposals/README.md]. This is the spatial search for it, with a proper correction for having looked everywhere.
- **Compute:** Residuals: `woba − xwoba` on balls in play over (spray angle, `la`); called minus expected strike over (`u`, `v`); out minus expected out over (spray angle, distance) by park. For each entity, scan circles of several sizes over the grid and compute a likelihood ratio for "residual inside differs from outside" (a scan statistic). Get significance by shuffling entity labels 200 times, seeded. Keep the top region per entity.
- **Beats what:** The public model itself (xwOBA, a framing model, OAA's catch probability), one entity at a time.
- **Test:** Regions found on seasons up to 2024 are frozen. Pass: on 2025, residuals inside the frozen regions keep at least 30% of their size on average, with an interval excluding zero; then the 2025 regions are frozen and judged on 2026 the same way.
- **Kill if:** Carry is under 10%, which is where batter-against-pitcher history landed.
- **Novelty (1–5):** 4. Scan statistics come from disease mapping [memory]; I have not seen them used to find where a baseball model fails per player.
- **Feasibility (1–5):** 3. The shuffles are the cost; keep the grids coarse.
- **Callout?:** Yes, from its output. "Expected numbers under-rate him on one thing only: line drives to the opposite field, where he has beaten them three years running."

## SPA-30 (meta): Transport distance, for comps and for change
- **Idea:** Measure the distance between any two shapes as the work needed to move one pile of points onto the other. Use it two ways: to find each player's nearest shape-twins, and to detect the week a player's own shape moved.
- **Why it might be true:** Two hitters can have the same pull rate with very different spray shapes. A transport distance sees the whole shape with no bins to choose. And a player's distance from his own past self is a general change detector that needs no idea in advance of what will change, which fits the "what changed for him" proposal (P05) [read: poc/analytics/proposals/README.md].
- **Compute:** From `$LAB unified`: for a chosen cloud (pitch locations by group, spray by launch angle, release points), a sliced transport distance: project both clouds onto 50 seeded random directions, sort, and average the absolute differences. Self-distance: last 15 days against the prior 60, scaled by the same player's usual self-distance. Twin-distance: every pair of players within a season.
- **Beats what:** For change: changes in single numbers such as pull rate, zone rate and pitch mix (the P05 list). For comps: similarity scores built from rate statistics.
- **Test:** Change: a large scaled self-distance in a hitter's seen-locations or spray cloud predicts a larger absolute change in his next-30-day baseline residual than a large change in pull rate does. Pass on 2026: correlation with the size of the coming change at least 0.15, interval excluding zero. Comps: a player's next-season residual is predicted by his five shape-twins' next-season residuals from the previous year, beyond his own line; pass at partial correlation 0.1.
- **Kill if:** Self-distance spikes are just small-sample noise (they do not exceed what shuffled dates give).
- **Novelty (1–5):** 4.
- **Feasibility (1–5):** 4. Sorting 50 projections is cheap; all pairs for 400 hitters is fine.
- **Callout?:** Yes. "His spray chart over the last two weeks looks less like his own than at any time in three years."

---

## Range check against the assignment

- **"Huh, nobody does that" (I count eleven):** SPA-01, 04, 06, 09, 13, 17, 22, 24, 25, and the meta pair 28 and 29.
- **Live callouts (I count ten or more that work during a game):** SPA-02, 03, 05, 12, 14, 15, 16, 23, 25, 26.
- **Meta, the machine keeps inventing:** SPA-28, 29, 30.

## Weak spots I know about

- Eleven ideas (SPA-09, 11, 16 to 20, 23 to 26) need `$PITCH`-only columns and can only be judged on 2025 unless 2026 has them. SPA-21 needs the park and hit distance, which I did not confirm are in the 2026 file. Three of those (23, 24, 25) also need a check that the bat-tracking columns are filled in 2023 and 2024; I only checked 2025.
- SPA-17 and SPA-18 rest on out locations standing in for fielder positions. That is the largest leap in the file.
- Five ideas (SPA-08, 20, 21, 22 and the comps half of 30) are season-level, where the first pass found the ground crowded.
- The called-zone ideas (SPA-09 to 12) meet a changed zone in 2026. A failure there may be the rule, not the idea.

## My top 5

1. **SPA-04, the league's fear map.** It turns thirty teams' private scouting into a public leading indicator, it needs only tidy columns, and 2026 can judge it cleanly.
2. **SPA-02 with SPA-03, the miss ellipse and the drift arrow.** They extend the one thing the first pass proved (today's signs predict the rest of the outing) to command, the leg it has not tested, and they are cheap and live.
3. **SPA-01, aim-point regret.** It is the only idea here that tells a pitcher what to do differently, in runs, and its test (did those who moved toward the best aim improve?) is hard to fool.
4. **SPA-13, tailoring to the hitter's height.** One regression per pitcher, nothing like it published that I know of, and a clear matchup callout if it holds.
5. **SPA-25, late tonight.** It tests the assumed mechanism behind the third-time-through penalty directly, and would give a callout after three swings; the cost is that only 2025 can judge it for now.
