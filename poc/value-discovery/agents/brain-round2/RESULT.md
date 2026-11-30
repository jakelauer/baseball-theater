# Brainstorm round 2: new ideas in light of what the lab has found

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

Sixteen ideas that are not in round 1 (N1 to N16). I ran nine small probes (about 22 statistics; Retrosheet 2010-2019 or 1998-2025, Savant 2025 only). They are exploratory, with no held-out test.

What the probes showed:

- **A second look across the season is real (N1).** A starter's 2nd-or-later start against the same club in a season costs him +0.16 runs per 25 batters (interval +0.11 to +0.20). Calendar is not yet ruled out.
- **Fatigue shows on the radar gun but is tiny (N8).** Relievers on back-to-back days lose 0.14 mph (0.11 to 0.18), and 0.17 mph per 10 pitches thrown the day before. Swing-and-miss rate does not move. This is a physical reason the bullpen-hangover null is a true null.
- **Position players pitching went from 32 batters a season (1998-2014) to 388 (2015-2025), 720 in 2025 (N4).** That is about 100 runs of hitter credit in 2025 against non-pitchers.
- **Game-margin shape did not change between eras** (one-run games 29.3% then 28.9%). So the win-per-run drift is not simply "more blowouts" (N5 offers a different cause).
- **Three clean nulls:** the "long sit" (N7), a pitcher filling the zone more in front of better infielders (N9), team-mates' pitches seen helping the next hitter on the first trip (N3, underpowered).

Top five by value per cost: N13 (double-count audit between the count ledger and the contact rule), N10 (what the catcher's count share is made of), N5 (stratified expected wins), N8 (physical bound on cross-game chains), N2 (look-neutral pitching).

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| N1 Second look across the season | proposed; probe supports | 2nd+ start vs same club: +0.0063 runs per batter (0.0044, 0.0081); 48,588 starts, 2010-2019; calendar confound open |
| N2 Look-neutral pitching (first look as a context, like a park) | proposed | 2025 starters: adjusted wOBA −.005 / +.002 / +.007 on trips 1 / 2 / 3; whiffs per swing fall 1.0 and 0.6 points |
| N3 Who made the third time through? (information from team-mates' PAs) | proposed; probe inconclusive | First trip, same spot in the trip: +.008 wOBA per 10 extra pitches already thrown (−.006, +.020); per extra pitch type shown −.002 (−.007, +.002) |
| N4 Mop-up discount (position players pitching, conceded innings) | proposed; size measured | 32 → 388 batters faced a season; +0.12 runs per PA against them; 45 runs a season league-wide 2015-25, 100 in 2025 |
| N5 Stratified expected wins (a team's games are not alike) | proposed | Margin shape is flat across eras (5+ run games 27.6% vs 28.1%; one-run 29.3% vs 28.9%), so blowout share alone does not explain the drift |
| N6 Lineup tax (the hitters a starter actually faced) | proposed; probe says small | SD 1.1 runs per 800 batters; left-handers −0.7, right-handers +0.3; best tenth of starters −0.25, worst tenth +0.26; year-to-year r 0.36 |
| N7 The long sit | refuted (probe null) | +0.0013 runs in his next half-inning per extra team-mate PA (−0.0015, +0.0044); 230,066 half-innings |
| N8 Fatigue you can measure (velocity and bat speed as the meter for cross-game chains) | proposed; probe supports the meter | Back-to-back relievers −0.14 mph (−0.18, −0.11); −0.17 mph per 10 pitches the day before; whiff rate −0.3 points (−0.9, +0.3); hitters −0.015 mph of bat speed per consecutive day (−0.022, −0.009) |
| N9 Defender's shadow on pitch selection | refuted so far (probe null) | Zone rate +0.03 points per +10 infield Outs Above Average (−0.11, +0.18); ground-ball pitch share −0.26 (wrong sign) |
| N10 Anatomy of the catcher's count share (framing, buried pitches, calling) | proposed; one piece probed | Two-strike buried-pitch rate above his pitchers' norm: odd/even-game r 0.30 over 46 catchers, SD 0.8 points; no change with a runner on third |
| N11 Partnerships (who sets the table for whom) | proposed | Not probed; descriptive, moves no credit |
| N12 Timing disruption (where the bat meets the ball) | proposed | Not probed; columns exist in the 2025 file |
| N13 Double-count audit: count ledger × contact rule | proposed | Not probed; arithmetic risk created by two of the lab's own recommendations |
| N14 Attempt-neutral steal errors | proposed | Rests on adv-xbases: error chance per attempt does not rise with speed (−0.01; −0.33, +0.31) |
| N15 Platoon neighbours and the three-batter minimum | proposed | Not probed |
| N16 Portable and situational credit, shown side by side | proposed | Rests on count-ledger and roster-change results; display only |

## Details

Terms, defined once. **PA**: plate appearance. **Run value**: the change in expected runs a play caused. **wOBA**: a hitting rate that weights each event by its run value. **Conservation**: every run is credited to exactly one player once; a share moved to one player comes out of another. **First look / trip**: the first time a hitter faces a pitcher in a game. **Interval**: 95% bootstrap, resampling pitchers (or hitters), 300 draws, seed fixed.

Evidence types, in the lab's order: (i) full-season team accounting against neutral expected wins and actual wins; (ii) play-level validation against independent physical measurements; (iii) roster-change and follows-the-player tests, with the stability assumption stated. No half-season test of attribution is proposed anywhere below.

### Probes run (code: `probe_retro.py`, `probe_savant.py`; 30 s and 10 s)

About 22 statistics were looked at. Four intervals exclude zero: three in the direction I guessed (N1, N8 velocity, N8 bat speed), one against (N9 ground-ball pitch share). With 22 looks, one or two false alarms are expected, so only N1 and N8 (both far from zero) should be taken as likely real.

### N1. Second look across the season: "the book on him"

- **Fan pitch.** Does a starter get worse each time the same club sees him in a season? A "seen him before" split for every starter.
- **Definition.** For each start, `k` = that starter's k-th start against the same `batteam` in the season (Retrosheet `gid`, `pitcher`, `batteam`, `date`). Outcome: run value per batter faced (`dre`), minus his season rate and the opposing club's season rate.
- **Probe (2010-2019).** Runs per 25 batters: 1st start −0.05, 2nd +0.08, 3rd +0.08, 4th or later +0.07. Second-or-later against first: +0.0063 runs per batter (0.0044, 0.0081). About 39% of starts are repeat looks, so an average starter carries about 2 runs a season of it. What differs between pitchers is the share of repeat looks, likely about half a run.
- **Why it matters.** It is a schedule context the current adjustment misses: it depends on who you face how often, not how good they are. The 2023 balanced schedule cut repeat looks, a natural experiment.
- **Conservation.** A context term like park, booked once on the pitcher and once (opposite sign) on the hitters. Zero-sum across the league; no team-mate gives anything up.
- **Cheapest decisive test.** Add month-of-season effects and a within-pitcher "starts since season began" term. If the step from 1st to 2nd look survives, compare seasons before and after 2023 for division rivals. Evidence type (i) for the team effect (expect about nothing), then a within-pitcher comparison for the player effect.
- **Confounders.** Repeat looks come later in the year (warm weather, tired arms). Division rivals share parks.
- **Data.** Retrosheet only.

### N2. Look-neutral pitching: the first look as a context, like a park

- **Fan pitch.** A reliever only ever shows a hitter his stuff once. A starter has to do it three times. Put them on the same scale.
- **Definition.** A league table of run value by trip number (Savant `n_thruorder_pitcher`; in Retrosheet, count the batter's earlier PAs against this pitcher in the game), at fixed pitch count. Each PA's credit is measured against the table entry for its trip, for pitcher and hitter alike.
- **Probe (2025, starters, hitter- and pitcher-adjusted).** wOBA −.005, +.002, +.007 on trips 1, 2, 3; whiffs per swing fall 1.0 then 0.6 points.
- **Why it matters.** The owner wants any two players directly comparable. Today the role gap is handled by separate replacement levels for starters and relievers, which is a patch. This replaces part of the patch with a measured context. Size: about 1 to 2 runs a season for a full-time reliever or a deep starter.
- **Conservation.** Zero-sum between pitchers and hitters at league level. Hitters who are pinch hitters (always a first look) move the other way.
- **Cheapest decisive test.** Evidence type (iii), within player: pitchers who changed role (about 30 a season). A correct context term should make a pitcher's credited rate change less across the role change. State the assumption: it presumes he pitched equally well in both roles, which favours stable components; report the result on strikeouts and walks separately from ball-in-play results. Evidence type (ii): whiff rate by trip at matched velocity and spin, to show the trip effect is not just a tiring arm.
- **Confounders.** Only good starters get a third trip (selection); pitch count and trip are tied together.
- **Data.** Retrosheet for the table over 1998-2025; Savant for the physical check.

### N3. Who made the third time through? Information from team-mates' plate appearances

- **Fan pitch.** When a hitter grinds out nine pitches, do the next hitters benefit because they saw the pitcher's whole arsenal?
- **Definition.** For a PA on the first trip, `prior` = pitches this pitcher has already thrown in the game, and `types_before` = distinct `pitch_type` values already shown. Compare hitters at the same position in the trip (2nd batter with 2nd batter, and so on), so the only thing that varies is how long the earlier team-mates' PAs lasted.
- **Probe (2025, 38,268 PAs).** +.008 wOBA per 10 extra pitches (−.006, +.020). Per extra pitch type shown, holding pitches fixed: −.002 (−.007, +.002). Nothing detected. The whole trip-to-trip rise is about .007 per 35 pitches, so an effect of the plausible size (.002 per 10) is below what one season can see.
- **Why it matters.** It is the owner's cross-play chain in its purest form, and separate from fatigue (which the count-ledger agent measured through the starter's exit).
- **Conservation.** Any uplift is already in the later hitters' credit. A share moved to the pitch-seer comes out of them.
- **Cheapest decisive test.** The same regression on Retrosheet 1998-2025 (19 million pitches; `pitches` strings give pitch counts but not types), about 25 times the sample. If the slope is under .002 per 10 pitches, a 4.3-pitch hitter adds under 0.2 runs a season to team-mates and the idea is closed.
- **Confounders.** Long PAs by team-mates also mean a pitcher who is off that day. Compare against his other starts and control his velocity in that game.
- **Data.** Retrosheet; Savant for pitch types.

### N4. The mop-up discount: runs against a pitcher who is not a pitcher

- **Fan pitch.** How many of his hits came off a utility infielder lobbing 55 mph in a 12-1 game?
- **Definition.** A "position player pitching" is a pitcher-season with under 60 batters faced and at least 30 PAs as a hitter at a non-pitching position (`bat_f` ≠ 1). More generally, a PA-level opponent-quality term: the opposing pitcher's own season rate, applied to each PA, not a team average.
- **Probe.** Batters faced by position players: 32 a season in 1998-2014, 388 in 2015-2025, 720 in 2025. Hitters gain +0.12 runs per PA against them. League total: 45 runs a season since 2015, 100 in 2025.
- **Why it matters.** Small in total (3 runs a team in 2025) but it lands on a few hitters and it is credit that never bought a win. It is one concrete, datable piece of the post-2015 drift in wins per run. It cannot be most of it (N5).
- **Conservation.** A schedule-type adjustment at PA level: hitters lose it; the position player's "pitching" debit shrinks by the same amount. If the current schedule term is team-level, check that the two are not both applied.
- **Cheapest decisive test.** Evidence type (i): strip these PAs' excess from team totals and from the target and re-score against actual wins, 2015-2025. Expected gain: a few hundredths of a win. Then list the top ten hitters by runs earned off position players (our own stat, fine to publish).
- **Confounders.** These PAs are also low-effort for hitters; that is the same context and needs no separate handling.
- **Data.** Retrosheet only.

### N5. Stratified expected wins: a team's games are not alike

- **Fan pitch.** A team is five different teams: one for each starter, plus the bullpen-game team. Expected wins should be worked out for each and added up.
- **Definition.** Split each team's games into strata by its own starting pitcher (or by tiers of starter quality, and of opponent quality). Compute PythagenPat (the usual runs-to-wins formula) inside each stratum from that stratum's runs, and sum. The gap between this and the whole-season formula is the "heterogeneity tax": it is always a loss for teams whose strength varies a lot from game to game.
- **Why now.** The lab found real wins per formula win fell from 1.00 to 0.93 as a steady drift, and "lumpier scoring" was weakened as the cause. My probe adds that the shape of final margins did not change (one-run games 29.3% then 28.9%; five-plus-run games 27.6% then 28.1%). So the change is not in how single games are decided. A remaining candidate is that run differential is now spread more unevenly across a team's games: openers and bullpen days, load management, and wider gaps between contending and rebuilding clubs. Whole-season formulas assume every game is the same team.
- **Conservation.** None needed: this changes the target and the runs-to-wins step, not who owns a run. It must be offered as one more target and scored beside the others, not picked because it flatters a system.
- **Cheapest decisive test.** Evidence type (i). Slope of actual wins on stratified expected wins, 1998-2014 and 2015-2025. If the second is back near 1.00 with nothing fitted, the drift is explained and no fitted scale is needed. One script on game logs, minutes to run.
- **Confounders.** Small strata are noisy and a convex formula on noisy inputs is biased; use tiers with at least 20 games and check with simulated homogeneous teams that the method returns a tax of zero.
- **Data.** Retrosheet only.

### N6. The lineup tax: the hitters a starter actually faced

- **Fan pitch.** Clubs rest regulars and stack opposite-handed bats against some pitchers. Who faced the toughest nine?
- **Definition.** For each batter faced by a starter: that hitter's season run value per PA minus his club's PA-weighted average. Mean over the starter's season, per 800 batters. A sharper version uses the hitter's rate against that pitcher hand.
- **Probe (2010-2019, 1,370 starter-seasons).** SD 1.1 runs per 800 batters. Left-handers face lineups 0.7 runs weaker overall, right-handers 0.3 stronger. The best tenth of starters face lineups 0.25 runs weaker, the worst tenth 0.26 stronger. Year-to-year r 0.36, mostly handedness.
- **Reading.** "An ace forces the opponent's lineup" exists and is about half a run. Not worth a credit rule on its own. The left/right gap (1 run) is the only part big enough to keep, and it needs the hand-specific version before anyone believes its sign.
- **Conservation.** A schedule term at PA level, zero-sum with hitters. It replaces the team-level opponent term for pitchers; it must not be added on top.
- **Cheapest decisive test.** Rebuild with hand-specific hitter rates. If the SD stays near 1 run, fold it into the schedule adjustment and stop.
- **Data.** Retrosheet only.

### N7. The long sit (tested, null)

- **Idea.** A big rally keeps your own pitcher on the bench for 25 minutes; he comes out cold. If true, hitters cost their own pitcher runs, and that share should come off him.
- **Definition.** Starters, innings 2-6, same pitcher as the previous defensive half-inning. Predictor: PAs his own team sent up in the half-inning between. Outcome: run value he allowed in the next half-inning. Compared within pitcher-season, controlling the game's scoring level (his team's PAs per inning in its other innings) and the length of his own previous inning.
- **Probe (2010-2019, 230,066 half-innings).** +0.0013 runs per extra PA of sitting (−0.0015, +0.0044). An 8-batter rally instead of a 3-batter inning costs at most 0.02 runs. **Dead.**
- **Caveat.** PAs stand in for minutes; no timestamps exist in either source.

### N8. Fatigue you can measure: velocity and bat speed as the meter for cross-game chains

- **Fan pitch.** A "freshness" reading for every reliever and hitter, in miles per hour, not opinions.
- **Definition.** Reliever: mean four-seam or sinker `release_speed` in an appearance minus his season mean for that pitch, by `pitcher_days_since_prev_game` and by pitches thrown in the previous appearance. Hitter: mean `bat_speed` in a game (his slowest tenth of swings dropped) minus his season mean, by consecutive calendar days played. Catcher: the same by consecutive days caught (`fielder_2`).
- **Probe (2025).** Relievers: −0.09 mph on back-to-back days, +0.13 mph on five or more days' rest; back-to-back against the rest −0.14 mph (−0.18, −0.11); −0.17 mph per 10 pitches thrown the day before (−0.21, −0.12). Whiffs per swing: −0.3 points (−0.9, +0.3). Hitters: +0.18 mph on the first day after a day off; −0.015 mph per extra consecutive day (−0.022, −0.009). Catchers on a third straight day caught: −0.26 mph (376 games; noisy).
- **Why it matters.** The owner's chain (pitch drain → bullpen use → later games) needs a tired arm to be a worse arm. The count-ledger agent found no run effect. This gives the physical reason and a ceiling: a tenth of a mile per hour is worth roughly 0.03 to 0.05 runs per nine innings [memory: public velocity-to-runs rules of thumb, about 0.3 runs per nine per mph]. So even a heavy drain moves later-game runs by hundredths.
- **Conservation.** If any value is ever assigned through this chain, it comes out of the tired reliever's debit (he is charged less) and out of the hitters who faced him (they are credited less), and goes to whoever caused the workload. The ceiling says the amounts are under a tenth of a run per player-season.
- **Cheapest decisive test.** Evidence type (ii), as a two-step bound: (a) each pitcher's own run value per mph, from his game-to-game velocity changes; (b) mph lost per pitch of workload the day before. The product is an upper bound on the hangover in runs that needs no run-level power. Use every Savant season on hand.
- **Confounders.** Managers pick who pitches back-to-back (the durable ones) and when (close games, adrenaline). The within-pitcher comparison handles the first, not the second.
- **Data.** Savant pitch file; `bat_speed` exists from mid-2023 [memory].

### N9. The defender's shadow on pitch selection (tested, null so far)

- **Idea (the owner's example).** With a great infield behind him a pitcher throws more strikes and more ground-ball pitches. If so, some walk and strikeout credit belongs to fielders.
- **Definition.** Per pitch, the sum of season Outs Above Average of the second baseman, third baseman and shortstop on the field (`fielder_4/5/6` joined to the Savant leaderboard). Outcome: in-zone rate (`zone` 1-9) and share of sinkers, changeups and splitters. Compared within pitcher, so only changes in who stands behind him count.
- **Probe (2025, 709,851 pitches; within-pitcher SD of infield quality 7 outs).** Zone rate +0.03 points per +10 outs (−0.11, +0.18). Ground-ball pitch share −0.26 points (−0.51, −0.04), the wrong direction.
- **Reading.** No sign of it. The ceiling from the zone interval is about 0.2 points of zone rate, which is well under a run a season. Close it unless a second season reverses the sign.
- **Caveat.** Season-long ratings are a blunt measure of who is behind him on a given night; outfielders and fly-ball pitches were not tried.

### N10. Anatomy of the catcher's count share

- **Fan pitch.** A catcher earns strikes three ways: stealing calls on the edge, letting his pitcher bury a two-strike pitch in the dirt, and calling the right pitch. How much of each?
- **Why now.** The count-ledger agent found a catcher share of the count battle worth ±6 to ±10 runs that follows the catcher to a new team, but flagged that one well-known framer ranks last. Until the share is cut into physical pieces nobody can tell signal from artefact.
- **Definition.** For the same pitcher with different catchers, split the catcher's count-battle value into: (a) called strikes on taken pitches above the chance from location (`plate_x`, `plate_z`, `sz_top`, `sz_bot`); (b) "bury" value: rate and result of off-speed pitches thrown 6+ inches under the zone with two strikes, above the pitcher's norm; (c) everything on swings and pitch mix (calling). The three sum to the catcher share by construction.
- **Probe on (b), 2025.** Buried two-strike pitch rate 14.0%. A catcher's rate above his pitchers' norm repeats between odd and even games at r 0.30 (46 catchers; SD 0.8 points). It does not change with a runner on third (−0.01 points; −0.58, +0.49), so "pitchers stop burying it when a wild pitch scores a run" is not visible.
- **Conservation.** Inside the count battle already credited to pitcher, catcher and hitter. Piece (a) also has an umpire term (the zone-model agent's work). No new runs.
- **Cheapest decisive test.** Evidence type (ii): piece (a) against Statcast's public framing runs, piece (b)'s wild-pitch cost against Statcast blocking, per catcher-season in the same games. Pass mark: slope near 1 and the flagged catcher's (a) piece positive. If piece (c) holds most of the ±6 to ±10 runs, treat the share as unproven.
- **Confounders.** Catchers are matched to pitchers by choice (personal catchers).
- **Data.** Savant pitch file; two public leaderboards (catcher framing, blocking) would need one download each, which this assignment did not authorise.

### N11. Partnerships: who sets the table for whom

- **Fan pitch.** Cricket counts partnerships. Baseball can too: of the runs a team scored, how many did this pair make together?
- **Definition.** For each run scored, walk back through the half-inning. Each play that moved the eventual scorer (or kept the inning alive) has a run value and an owner. The run is then a list of (creator, amount) entries. Sum over a season into a team matrix: rows create, columns cash in. A player's "set-up share" is the part of his credit that became runs only because of later team-mates.
- **Why it matters.** The owner said it matters a lot who gets credit for what because it tells you the impact of gaining or losing a player. This shows the dependency directly, and it is the natural home for every "state creator" idea without touching WAR.
- **Conservation.** A view of existing credit. Nothing moves.
- **Cheapest decisive test.** Build for 2025; check row and column sums equal each hitter's and runner's existing credit to rounding; report odd/even-game reliability of set-up share (reliability only, never evidence about attribution).
- **Confounders.** None for a descriptive stat; lineup slot drives most of it and should be shown beside it.
- **Data.** The prior study's events table.

### N12. Timing disruption: where the bat meets the ball

- **Fan pitch.** Which pitchers get hitters out in front, or late?
- **Definition.** Savant gives the contact point relative to the hitter (`intercept_ball_minus_batter_pos_y_inches`), with `attack_angle` and `swing_length`. For each swing, the deviation from that hitter's usual contact point for that pitch type and location. A pitcher's "timing disruption" is the spread of those deviations he induces; a hitter's "timing" is how small his own are.
- **Why now.** The lab found pitcher ball-in-play credit barely travels (r about 0.13) but the sliver that repeats goes with the pitcher. This is a physical candidate for that sliver, independent of exit velocity.
- **Conservation.** A validation instrument first. If used for credit, it splits "contact quality" between pitcher and hitter inside the existing contact piece.
- **Cheapest decisive test.** Evidence type (ii): on the same balls, does the timing deviation explain the pitcher's share of expected value on contact (from exit velocity and launch angle)? Then odd/even reliability of the pitcher measure.
- **Confounders.** Pitch location drives contact point; it must be held fixed. Bat tracking is missing on some swings.
- **Data.** Savant 2025 (bat tracking from mid-2023 [memory]).

### N13. Double-count audit: count ledger × contact rule

- **The risk.** Two lab recommendations overlap. The count ledger pays pitcher, hitter and catcher for reaching a count, and a count's value already contains the better or worse contact expected from it (hitters hit harder ahead in the count). The ball-in-play rule then pays the pitcher "expected value from exit velocity and launch angle". If that expectation is measured against an all-counts average, the count's effect on contact is paid twice: once in the battle, once at contact. That breaks the owner's no-double-dipping rule inside our own design.
- **Definition.** Contact credit = expected value of the ball (exit velocity, launch angle) minus the expected value of contact **given the count it was hit in**. Check the identity: battle + (contact given count) + fielder play + placement and hit detail = the PA's run value, per play.
- **Hypothesis worth a look.** The small part of pitcher ball-in-play credit that travels may be entirely the count-at-contact part. If so, "contact given count" is close to pure luck for pitchers and the pitcher's lasting skill sits wholly in the battle.
- **Conservation.** This is the conservation check. The mis-booked amount moves between the battle and the contact lines of the same pitcher and hitter, and between pitcher and catcher (the catcher has a battle share but no contact share).
- **Cheapest decisive test.** Evidence type (i) at play level: sum the two ledgers on 2025 and compare with total run value per pitcher; size the overlap in runs. Then evidence type (iii): year-to-year r of "contact given count" for pitchers who moved against those who stayed (assumption stated: equal performance across years, which favours stable pieces).
- **Data.** The count-ledger agent's count values and the ball-in-play agent's pieces; no new data.

### N14. Attempt-neutral steal errors

- **Idea.** The adversarial check found 60% of the "defences crack with a fast runner" effect is simply more steal attempts, and that the chance of a throwing error per attempt does not depend on the runner's speed. So a throwing error on a steal is a lottery ticket that comes with every attempt.
- **Rule.** Value a steal attempt at its full expected result, including the league chance of a throwing error. The runner owns that expectation because he chose to go. The catcher (and pitcher, at the existing split) is charged only for errors above the league rate per attempt. The single actual error is no longer a windfall for the runner and a full debit for the catcher.
- **Why it matters.** It removes luck from runners' and catchers' lines without creating or losing runs, and it turns the owner's PCA idea into a rule the data supports.
- **Conservation.** Per attempt, the gap between the actual error and its expectation moves from the runner to the battery, with opposite signs. League sum zero.
- **Cheapest decisive test.** Evidence type (ii): catcher's excess error rate per attempt against Statcast arm accuracy or exchange time, same plays; runner's attempt value against sprint speed and jump. Compare with the current booking on the play-validate-run agent's misattribution measure.
- **Confounders.** Scorer habits for errors on steals vary by season (that agent already limits itself to consistently coded seasons).
- **Data.** Retrosheet plus the Savant leaderboards already used.

### N15. Platoon neighbours and the three-batter minimum

- **Fan pitch.** A left-handed bat between two right-handers made it costly to bring in a left-handed specialist. Since 2020 the rule does it for everyone.
- **Definition.** For each PA against a reliever: did the hitter have the platoon advantage (`bathand` against `pithand`)? Model the rate from the hitter's own hand and the hands of the hitters either side (`l1..l9`). The "neighbour effect" is how much his chance of a favourable match-up depends on them.
- **Why it matters.** If handedness mix is removed as a context (the context agent has a platoon script in progress), the part caused by neighbours must go with it, or a hitter's neutral credit still depends on his team-mates. This is an invariance requirement, not a new credit.
- **Conservation.** Context removal, zero-sum with pitchers. No credit goes to the neighbours: lineup order is the manager's choice, and the lab has no manager line.
- **Cheapest decisive test.** Evidence type (iii), invariance: the same hitter in lineups with different neighbours, before and after 2020. A neutral credit should not move. The rule change is the natural experiment: the neighbour effect should shrink after it.
- **Data.** Retrosheet only.

### N16. Portable and situational credit, shown side by side

- **Fan pitch.** "How much of his season would you expect to see again somewhere else?" Two bars per player.
- **Definition.** Split each player's credit into the pieces the lab has shown travel with a player (count battle; strikeouts, walks, home runs for pitchers; own running and steals; a fielder's plays against difficulty) and the pieces that did not (last-pitch result beyond the count, pitcher ball-in-play results, bad-defence bases while on base). Both bars sum to his total.
- **Why it matters.** It answers the owner's "impact of gaining or losing a player" without making WAR predictive: WAR stays exactly what happened; the display says what kind of value it was.
- **Conservation.** Display only.
- **Risk to state on the page.** "Travels" was measured with tests that assume equal performance across the move, which favours stable pieces. The split describes the kind of credit; it is not a forecast and not a judgement that situational credit was undeserved.
- **Cheapest decisive test.** None needed beyond the sums; build it from existing tables.

### Top five by value of information per cost

1. **N13 double-count audit.** An afternoon with existing tables. It protects the one rule the owner stated most sharply, and it may show where a pitcher's lasting ball-in-play skill sits.
2. **N10 catcher anatomy.** ±6 to ±10 runs per catcher are at stake and a face-validity flag is open. Needs two small public leaderboards.
3. **N5 stratified expected wins.** One script; could explain the 1.00 → 0.93 drift with nothing fitted, or rule out another cause.
4. **N8 fatigue meter.** A physical ceiling on every cross-game chain. Cheap, and it settles whether the pitch-drain line deserves more effort.
5. **N2 look-neutral pitching.** One to two runs for relievers and deep starters, and it puts roles on one scale. The role-change test is cheap.

N1 and N4 are cheap follow-ups with small pay-offs. N11 and N16 are fan displays with no research risk.

### Round-1 ideas I now think are dead

- **H6 bullpen hangover, and any credit chain that runs through a tired bullpen.** Null in runs (count-ledger); my velocity probe shows why: a tenth of a mile per hour.
- **H5 / P16 pitch drain as runs for team-mates.** The mechanism is real but the swap to the bullpen helps the defence and the later-game channel is closed by the line above. Alive only as a descriptive stat (unless the pitch-drain agent finds otherwise).
- **The owner's literal PCA stat as a player stat (H9, I15), H8 throw rusher, H10 double-play breaker.** Team-mates' bad-defence bases do not repeat; forced errors are worth 0.4 runs; the runner's share of double plays avoided is 0.4%. The league-level effect is real and N14 is what is left of it.
- **I13 wasted runs, I11 comeback excess, I16 streaks, one-run-game skill.** All match luck.
- **M7 / M19 "with or without you" ridge estimates for hitters and fielders; C12 designated-hitter-day fielding; fielder on/off.** Reliability 0.01 to 0.04.
- **M5 and any single pitcher/fielder share (φ).** Replaced by the per-play rule (pitcher gets contact, fielders get plays against difficulty).
- **M12 per-inning win curve as specified, M13 noise budget.** A fitted scale and a non-explanation.
- **P15 umpire-neutral expected wins.** 0.02 wins per team. The umpire card survives as a fan stat.
- **P18 first-pitch value, P17 / H17 two-strike survival as value.** Styles worth under a run.
- **M8 Shapley duel credit.** Interaction too small.
- **M16 estimated steal split.** The loss curve is flat between 0.5 and 0.75.
- **C5, C17, P1 half-season designs.** Removed by the owner.
- **From this round: N7 (long sit) and probably N9 (defender's shadow).**

## Threats

- **Exploratory probes, no hold-out.** Retrosheet probes used 2010-2019 (N1, N6, N7) or all seasons (N4, N5); Savant probes used 2025 only. Nothing was fitted on 1998-2014 and tested later. Every "supported" above means "worth a proper test".
- **Multiple looks.** About 22 statistics. The ground-ball result in N9 and the catcher third-day result in N8 are the kind of thing chance produces.
- **N1 calendar confound.** Repeat looks come later in the season. Not controlled in the probe.
- **N4 definition.** My position-player flag (under 60 batters faced, 30+ PAs at a non-pitching position) misses two-way players and may catch a few converted pitchers. Garbage time used a win-probability cut of 3% / 97% from the prior study's table.
- **N5 is a hypothesis.** The flat margin shape rules one thing out; it does not show that game-to-game unevenness is the cause. Stratifying can also manufacture a tax from noise.
- **N6 uses overall hitter rates,** not rates by pitcher hand, so the left/right sign could flip.
- **N3 and N9 nulls are one season.** N3 in particular could not have seen an effect of the plausible size.
- **N8 conversion from mph to runs is from memory,** not measured here; the proposed test measures it.
- **Novelty.** I checked the five round-1 lists and their "considered and rejected" notes. N2 touches P8 (which used trips only to grade managers), N13 touches M2 (stage ledger), N10 touches P7 and P14, N6 and N4 touch H12. I count them new because the question asked is different, but the lead may merge them.
- **Coding risk.** Two short scripts, read by nobody else. Half-inning ordering and "same pitcher continues" logic in N7 are the most error-prone parts.

## Next

- Run N13 first; it could change how the count ledger and the contact rule are put together before either is shipped.
- N5 and N8's two-step bound are each one script and settle two open chapters (the drift; cross-game chains).
- N10 needs permission for two leaderboard downloads (catcher framing and blocking).
- N1 with month controls and the 2023 schedule change; N2 with the role-change test; N3 on Retrosheet's full pitch strings.
- N11 and N16 can go straight to a design conversation as fan displays; they move no credit.
