# Brainstorm E: beyond WAR

## Summary (max 250 words; the lead reads this first)

I propose 20 ideas for stats that sit beside WAR or feed it. Most are descriptive stats a fan site could show. Eight are, I believe, unpublished (marked NEW). Five are context-neutralisers that would clean WAR's inputs: umpire zone, directional park factors, blowout "wasted runs", pressure-on-fielders, and runner lift.

Four small sanity checks (Retrosheet only, no tuning, all in-sample and descriptive):

- **Luck gap.** Actual wins minus BaseRuns wins has a standard deviation of 4.9 wins (717 team-seasons, 1998-2019, 2020-21 dropped). That is a lot of sequencing luck to show. Its year-to-year correlation is 0.18, so a small part is repeatable.
- **Umpire zone.** In 2019, an umpire's called-strike share (47 umpires with 30+ games) correlates 0.48 between odd and even games, so zone fingerprints are real and repeatable.
- **Wasted runs.** Runs scored beyond a 4-run margin in blowouts, as a share of runs scored, correlate -0.38 with actual wins minus Pythagorean wins (300 team-seasons, 2010-2019). That is a promising explanation of the Pythagorean gap, though it is not yet out-of-sample.
- **Reached on error.** A batter's reached-on-error rate per ball in play correlates only 0.09 year to year. So "pressure causes errors" will be hard to see at player level.

Top 6 by value of information per cost:

1. Wasted runs (I13)
2. Umpire zone neutraliser (I6)
3. Single-game credit ledger (I2)
4. Directional park factors (I7)
5. Manager ex-ante decision cost (I4)
6. Bullpen leverage alignment (I5)

## Verdict table

| id | idea | status | one-line evidence |
|---|---|---|---|
| I1 | Record ladder + luck decomposition | proposed | actual-BaseRuns SD 4.9 wins; y/y r 0.18 |
| I2 | Single-game credit ledger | proposed | conservation is an identity; needs build |
| I3 | Pivotal pitch | proposed | median game max one-event dWE 0.19, p90 0.38 |
| I4 | Manager decision ledger (ex-ante) | proposed | untested |
| I5 | Bullpen leverage alignment | proposed | untested |
| I6 | Umpire zone fingerprint + run cost | proposed | odd/even r 0.48 on called-strike share |
| I7 | Directional park factors | proposed | untested |
| I8 | Shift-ban tax | proposed | untested |
| I9 | Pitch-clock footprint | proposed | untested |
| I10 | Run-chain length / fragility | proposed | untested |
| I11 | Comeback "excess" (honest null likely) | proposed | untested |
| I12 | Rest and travel neutraliser | proposed | untested |
| I13 | Wasted runs | proposed | r -0.38 vs actual-Pyth residual (300 team-seasons, in-sample) |
| I14 | Runner lift / extra bases created | proposed | untested; BsR is the known cousin |
| I15 | Pressure-on-fielders (PCA) | proposed | batter ROE/BIP y/y r 0.09: weak |
| I16 | Honest streak meter | proposed | untested |
| I17 | Player signature | proposed | untested |
| I18 | Clip explainer ("why this play") | proposed | untested |
| I19 | Game drama / shape index | proposed | untested |
| I20 | Count ledger (where a player's value is made) | proposed | untested |

## Details

Conventions. Columns are Retrosheet play columns unless marked SAV (Savant pitch level) or LB (leaderboards). "dWE" is `dwe` in the prior study's `events/*.parquet`; "RE" is `re_pre`/`dre`. "Pythag" is `w_pyth`, "BaseRuns" is `w_bsr` in `team_targets.parquet`. Every claim about published work is `[memory]` unless a source is given. I read no external pages. Fit/test split for any real study: fit on 1998-2014, test on 2015-2025 (2020 flagged). Savant ideas: fit on odd game-days, test on even, or fit on earlier seasons and test on 2025.

Fan-site shapes are one sentence each. Each idea says whether it is outside WAR (descriptive) or moves credit inside WAR.

---

### I1. The record ladder: "What should the record be?" (known, with a twist)

- **(a) Pitch.** Every team page shows a five-rung ladder: actual, Pythagorean, BaseRuns, neutral park and schedule, and "luck-free". It also shows how many wins each rung cost or gave, updated live.
- **(b) Definition.** Rungs come from `team_targets.parquet` (`w`, `w_pyth`, `w_bsr`) plus the neutralised version. The twist is to split the actual-BaseRuns gap into named parts:
  - one-run-game record versus expected, from final score margin per `gid`;
  - bullpen leverage use (I5);
  - wasted runs (I13);
  - clustering, i.e. runs per inning distribution versus a Poisson-style null (I10).
  Compute it live from `score_v`, `score_h` through the game.
- **(c) Why.** The owner judges against expected wins, so the fan should see how much of a record is luck. The ladder is the yardstick made visible. [Pythagorean and BaseRuns ladders are standard, memory.] The decomposition is new.
- **(d) Conservation.** Descriptive. It defines the target WAR must sum to.
- **(e) Test.** Check that the parts sum to the gap exactly (identity). Then check that the explained part predicts the other-half gap. Refuted if the named parts explain under 20% of gap variance out of sample.
- **(f) Confounders.** Skill in the bullpen and in clutch hitting shows up as a repeatable gap. I saw y/y r = 0.18 on actual-BaseRuns (717 team-seasons, 1998-2019 excluding 2020-21). Part of it is real.
- **(g) Data.** Retrosheet only.
- **Fan site.** A team-page ladder chart with a luck bar.

### I2. The game ledger: win shares of a single game (known pieces, new conservation)

- **(a) Pitch.** After any game, a readable table shows who won it and who lost it, with credits that sum exactly to the final result.
- **(b) Definition.** Per event, take `dwe` (WE change for the batting team, from the prior study). Split each event's `dwe` among batter, pitcher, fielders on the ball (`f2..f9`, `firstf`, `loc`, `hittype`), runners (`br1_pre..br3_pre`), catcher and umpire, using the same run-credit shares the WAR engine uses. Sum over events and players: each team's total equals (win=1, loss=0) minus 0.5 exactly. A "pre-game 50%" baseline is shown, with an option to use the pre-game favourite's probability.
- **(c) Why.** WPA boxes exist [memory: FanGraphs WPA] but credit batter and pitcher only, so fielders and runners are lost or double-counted. The ledger forces every unit of win to one person.
- **(d) Conservation.** Descriptive but tied to WAR: it is the single-game view of the same split. It exposes any double dipping, since credits would not sum.
- **(e) Test.** Identity check on all games, sum-to-result within rounding. A falsification check: a game ledger summed over the season should correlate strongly with a context-neutral season credit. Refuted if the splits cannot be made to conserve (they should).
- **(f) Confounders.** The WE model's own error. The choice of how to split a single event is a rule, not a fact.
- **(g) Data.** Retrosheet only, plus `events` parquet.
- **Fan site.** A game-page ledger with a conserving bar.

### I3. The pivotal pitch (known idea; twist is the pitch level)

- **(a) Pitch.** "The pitch that decided the game": one clip and one number.
- **(b) Definition.** For each pitch, WE(after) minus WE(before), where WE is looked up from (score diff, inning, outs, bases, **count**) rather than just PA state. Pitch order comes from `pitches` (Retrosheet) or `game_pk, at_bat_number, pitch_number` (SAV). Count-state WE needs fitting from `events` by walking the `pitches` string. Pivotal pitch = max |pitch dWE| in the game. SAV's `delta_run_exp` gives a run-based version for free.
- **(c) Why.** Plate-appearance WPA hides that a 3-2 ball four or a 0-2 foul matters. Few sites show it. Per-pitch WPA exists [memory: some sites show it] but "pivotal pitch of the game" with a video link is not common.
- **(d) Conservation.** Outside WAR. It is a per-pitch refinement of the same dWE.
- **(e) Test.** Sum of pitch dWEs in a PA must equal the PA's dWE (identity). Refuted if it fails.
- **(f) Confounders.** Count-state WE needs a smoothed fit to be stable for rare states.
- **(g) Data.** Retrosheet pitches string (pitch order, not location) or SAV for location.
- **Base rate I saw (2019).** The median game has a single-event max |dWE| of 0.19, and the 90th percentile is 0.38. The pivotal pitch is usually clear-cut.
- **Fan site.** A game-page card with the pitch and a link to its clip.

### I4. The manager ledger, graded ex ante (known idea; twist is ex-ante grading)

- **(a) Pitch.** A manager's bunts, steals sent, intentional walks, pitching changes, pinch hits and lineup choices, each graded on what the decision was worth before the result, not after.
- **(b) Definition.** For each decision event (bunt `sh`, steal attempts `sb2..`/`cs2..`, `iw`, new `pitcher` mid-inning, pinch hitter where `lp` slot's `batter` differs from the lineup `l1..l9` starter, taken from `bat_f` = PH code), compute the expected change in RE (or WE) of the actual action versus the league's best alternative, given the actual batter, pitcher, state and `li`. Use the player's own season rates, so a good hitter's bunt is graded against his hitting alternative. Grade the decision, never the result: Expected(action) minus Expected(alternative).
- **(c) Why.** Result-based grades confuse luck with judgement. Ex-ante grading separates a manager's tendencies from outcomes. [The Book style bunt/steal breakevens are well known, memory.] Per-manager ex-ante cost on actual personnel is the twist.
- **(d) Conservation.** Outside WAR as a manager credit. Never taken from players, since the player's result stays the player's. It prevents manager choices from being silently charged to players: a bad bunt call's run cost is not the batter's.
- **(e) Test.** Odd/even split-half reliability of each manager's per-season ex-ante cost. Also: does cost persist when a manager changes teams? Refuted if reliability is under about 0.2 with 150+ decisions per half.
- **(f) Confounders.** Counterfactual quality: the alternative's value is modelled, not observed. Front-office instructions. Roster constraints (who was available).
- **(g) Data.** Retrosheet only (managers need `gameinfo`, which holds manager ids).
- **Fan site.** A manager card with decision cost per 100 chances and the worst three decisions of the season.

### I5. Bullpen leverage alignment (known pieces; NEW counterfactual shuffle)

- **(a) Pitch.** Did the best relievers pitch in the biggest moments? One number says how many wins the manager's bullpen ordering earned or cost.
- **(b) Definition.** For each reliever-appearance, take average `li` at entry (`li` from `events`). Rate reliever quality from prior-season rates only (K-BB%, or the project's own pitcher run value, to avoid leakage). Alignment = Σ over appearances (li_entry − 1) × (quality − team-average quality) × innings, in runs, then converted to wins. A counterfactual version reshuffles quality among the team's actual leverage slots 1,000 times (seeded) and reports where the actual falls.
- **(c) Why.** Current WAR charges pitchers only for what they did, and leverage-weighted versions (gmLI) are known [memory]. The point is the manager's allocation skill, which WAR cannot see and which could explain part of the I1 gap.
- **(d) Conservation.** Outside WAR as a manager credit. It also supplies a candidate "leverage allocation" term to the actual-vs-expected gap without touching any player's credit.
- **(e) Test.** Does alignment (split-half odd/even games) predict the actual-BaseRuns gap of the other half? Refuted if the correlation is under 0.1 across 700+ team-seasons.
- **(f) Confounders.** Closer-role conventions give high leverage to a fixed arm regardless of skill. Quality is measured with noise, which biases alignment toward zero.
- **(g) Data.** Retrosheet only.
- **Fan site.** A team-page bullpen chart: dots by quality and leverage, with a shuffle band.

### I6. The umpire's zone fingerprint and its run cost (known idea; twist is making it a neutraliser)

- **(a) Pitch.** Each home-plate umpire gets a zone map and a "runs per game" number, and each player's strikeout and walk numbers are shown umpire-neutral.
- **(b) Definition.** From Retrosheet `umphome` and `pitches` (letters: C = called strike, B = ball), compute the called-strike share per umpire-season. For location use SAV `plate_x`, `plate_z`, `sz_top`, `sz_bot`, `description` (called_strike, ball): a 2D zone map per umpire from a smoothed called-strike probability. Run cost per game = (umpire called-strike prob − league prob at each location) × run value of ball-to-strike swing in that count (SAV `delta_run_exp` aggregates). Attribute the cost to no player. For player metrics, neutralise: adjust each pitch's count value by the umpire's departure.
- **(c) Why.** WAR never removes the umpire. A hitter in a tight-zone game gains walks the umpire gave. The owner wants WAR context-neutral and directly comparable, so the umpire is context.
- **(d) Conservation.** Moves credit from batter/pitcher/catcher-framing to an "umpire context" bucket. The bucket is zero-sum across umpires, so the league total is unchanged.
- **(e) Test.** I saw odd/even-game correlation of 0.48 on called-strike share for 47 umpires with at least 30 games in 2019 (between-umpire SD about 0.0096 on a 0.313 mean; includes sampling noise). Real test: next-season correlation, and whether removing umpire effects reduces K% and BB% year-to-year noise for pitchers. Refuted if next-season r is under 0.2 or if neutralising does not improve player stability.
- **(f) Confounders.** Catcher framing (the catcher and the umpire move the same pitches). Pitch mix. Home team's staff and which pitchers a particular umpire sees.
- **(g) Data.** Retrosheet for rates; SAV for location maps.
- **Fan site.** An umpire card with a heat map and "runs added per game".

### I7. Directional park factors (known as dimensions; NEW as spray-conditioned neutralisation)

- **(a) Pitch.** Each park gets a map of how it treats balls hit to left, centre and right, and each hitter gets a "neutral-park" line built from his own spray pattern.
- **(b) Definition.** For batted balls, use `loc` (Retrosheet hit location) and `hittype`, or SAV `hc_x`, `hc_y`, `launch_speed`, `launch_angle`. For each park, estimate run value per ball in bin (direction × launch bin) relative to the league, from home vs away data for the same players (player fixed effect via differences). A hitter's park adjustment = Σ his batted balls in each bin × park's bin factor. Scalar park factors become bin factors.
- **(c) Why.** A pull hitter in a park with a short porch is helped, and the scalar park factor treats him like a spray hitter. Scalar factors misattribute value to one side of the plate. [Handedness-split park factors exist, memory; full spray-bin factors fed into WAR are not seen.]
- **(d) Conservation.** Moves credit between a park's hitters and its pitchers, and between teams. League-wide it nets to zero.
- **(e) Test.** Leave-out test: players who switch parks. Does the bin-factor prediction of their next-park run value beat the scalar factor? Refuted if the gain over scalar factors is under about 5% of the scalar adjustment's variance.
- **(f) Confounders.** Weather and wind (season, day/night). Fence changes. Few batted balls per bin per park-season, so pool years.
- **(g) Data.** Retrosheet `loc` for 1998-2025; SAV for 2021-25.
- **Fan site.** A park page with a spray-chart overlay (green for hitter-friendly directions).

### I8. The shift-ban tax (known topic; NEW as a difference-in-differences leaderboard)

- **(a) Pitch.** Who gained or lost when the 2023 shift limits arrived? A leaderboard of hitters and infields.
- **(b) Definition.** For ground balls (SAV `bb_type` = ground_ball, `events`, `stand`, `hc_x`), compute BABIP by batter hand and direction, 2022 versus 2023-25. The difference of differences (left-handed pull-side grounders minus right-handed) isolates the rule. Per-player: his own change versus the group's expected change. Per-team infield: change in outs on grounders by `f4,f5,f6` when pitcher/batter mix is held fixed.
- **(c) Why.** WAR across 2022-23 treats the same hitter's identical swing as different value. The owner wants eras removed.
- **(d) Conservation.** Moves credit between batters and infield defenders across the rule change. Both stay league-zero-sum.
- **(e) Test.** Placebo: apply the same differencing to 2021 vs 2022, which should show about zero. Refuted if the placebo shows an effect as large as 2023's.
- **(f) Confounders.** Ball changes, aging, and defenders' skill, which changed along with positioning rules.
- **(g) Data.** SAV 2021-25.
- **Fan site.** A "shift tax" leaderboard and a before/after spray chart.

### I9. The pitch-clock footprint (known topic; descriptive)

- **(a) Pitch.** What the 2023 pitch clock did to pace, steals, and late-game fatigue.
- **(b) Definition.** `gameinfo` has time of game and game length. SAV has pitches per game and `pitch_number`. Compute pitches per minute, steal attempt rate (`sb2..`, `cs2..`) by year, and pitcher fatigue (velocity `release_speed` by pitch count) before and after. Steal attempt rates by catcher and pitcher can show disengagement-limit effects.
- **(c) Why.** An era-neutral stat needs to know which rule regime a number came from.
- **(d) Conservation.** Outside WAR, and a context flag for era adjustment.
- **(e) Test.** Compare 2022 versus 2023 against the 2021-22 trend. Refuted if the 2023 change is within the normal year-to-year range.
- **(f) Confounders.** Bigger bases and the shift ban arrived in the same year, so the effects overlap.
- **(g) Data.** Retrosheet `gameinfo` plus SAV.
- **Fan site.** A league page line chart with the rule-change markers.

### I10. Run-chain length and fragility (NEW)

- **(a) Pitch.** How many things had to go right for a team's runs? Solo-homer teams score in short chains. Station-to-station teams score in long, fragile ones.
- **(b) Definition.** For each half-inning with runs, count the positive offensive events that preceded the last run (reaching base events plus advancement events, from `single, double, triple, hr, walk, hbp, roe, sb2..`), using `runs` and `outs_pre`. Chain length = number of such events in the inning up to the final run. Team style = distribution of chain lengths of its runs (share from 1-event chains, 2, 3, 4+). Fragility = share of runs in chains of 3 or more. Same for runs allowed.
- **(c) Why.** BaseRuns models runs from the A/B/C/D parts in aggregate and assumes league-average clustering. A team that scores in long chains has the same BaseRuns total as a homer-heavy team but a different spread across games and different clustering. That may explain part of the actual-BaseRuns gap and the Pythagorean exponent.
- **(d) Conservation.** Outside WAR, a team style descriptor. It could feed a credit rule for the last event in a chain (see I14).
- **(e) Test.** Does fragility (computed on odd games) predict the actual-BaseRuns gap in even games, 1998-2014 fit, 2015-2025 test? Refuted if the test-set correlation is under 0.1.
- **(f) Confounders.** Home-run share mixes with park and era. Fragility correlates with team quality in the middle of the run distribution.
- **(g) Data.** Retrosheet only.
- **Fan site.** A team style fingerprint: a stacked bar of chain lengths.

### I11. Comeback DNA and "stolen wins" (known as counts; twist is honest excess)

- **(a) Pitch.** Count comeback wins and blown leads, but say how many a team should have had by luck.
- **(b) Definition.** Stolen win = a win in which the team's WE (from `we_pre_bat`, flipped for the fielding side) fell below 10% at some point. Blown win = loss after reaching 90%. The twist is the expected count: simulate each game's WE path as the actual-state martingale, so a team's expected number of comebacks given the number of times it trailed is computed. Excess = actual minus expected.
- **(c) Why.** Raw comeback counts are mostly luck and bullpen quality. The excess gives the fan an honest figure and often a null.
- **(d) Conservation.** Outside WAR.
- **(e) Test.** Odd/even reliability of excess comeback rate across team-seasons. I expect near zero. Report it plainly if so (refuted as a skill, kept as a descriptive count).
- **(f) Confounders.** Bullpen quality, the home/away split (the home team bats last), and the WE model's calibration at extremes.
- **(g) Data.** Retrosheet plus `events`.
- **Fan site.** A team page counter with a "luck band".

### I12. Rest and travel neutraliser (known effects; context-neutral hook)

- **(a) Pitch.** How many runs a team lost or gained from where its schedule put it.
- **(b) Definition.** From `gameinfo` and the schedule (date, `site`, home/away, day/night), compute days of rest, travel legs between `site` pairs (needs a park coordinate table, which is public knowledge, supplied separately), and day-game-after-night-game flags. Regress per-game run margin on rest, travel and day-after-night, with team and opponent fixed effects (numpy normal equations). The coefficient × the team's actual exposure is its schedule credit.
- **(c) Why.** The owner wants a neutral schedule, and rest and travel are the part of schedule that is not opponent strength. [Travel effects in the literature are small, memory.]
- **(d) Conservation.** Moves credit between all players of a team and an "environment" bucket, zero-sum over the league.
- **(e) Test.** Fit 1998-2014, test on 2015-2025: does the term improve game-margin prediction out of sample? Refuted if not, or if the coefficient's interval includes zero. The number of tested covariates will be declared in advance, to limit multiple-comparison problems.
- **(f) Confounders.** Starting pitcher rotation and bullpen rest correlate with team rest.
- **(g) Data.** Retrosheet `gameinfo`.
- **Fan site.** A team schedule strip with rest/travel icons and a small net-runs number.

### I13. Wasted runs (NEW as a WAR-target correction)

- **(a) Pitch.** Runs scored after a game was already decided did not win anything. How many runs did each team waste?
- **(b) Definition.** Per team-game, margin m = RS − RA from the final `score_v`, `score_h` per `gid`. Wasted runs scored = max(m − 4, 0) when m ≥ 5, wasted runs allowed likewise on losses (the threshold of 4 was my pre-declared choice, not tuned; a leverage-based version would count runs scored while `li` < 0.3). Wasted share = wasted runs / runs scored.
- **(c) Why.** Pythagorean and BaseRuns turn runs into wins on the average. A team that piles runs into blowouts converts them worse. The owner's target is expected wins from performance, so if the best conversion is event-weighted, WAR should credit a run by how much win it bought (a leverage correction).
- **(d) Conservation.** Moves credit among all players, weighting each run by its win value instead of treating all runs equally. Totals match team expected wins by construction if the weights are normalised per team.
- **(e) Test.** I saw (300 team-seasons, 2010-2019, in-sample, the only threshold I tried is 4) wasted-run share correlating -0.38 with actual wins minus Pythagorean wins. Real test: fit weights on 1998-2014 and test the predicted gap on 2015-2025. Refuted if out-of-sample r is under about 0.15, or if the effect vanishes after controlling for team strength (good teams have big margins and more blowouts, so I must control for that).
- **(f) Confounders.** Team strength, bullpen usage in blowouts, and mechanical conversion (Pythagorean's exponent already absorbs average blowout rate).
- **(g) Data.** Retrosheet only.
- **Fan site.** A team page "runs that mattered" bar next to total runs.

### I14. Runner lift: extra bases created (owner's example; BsR is the known cousin)

- **(a) Pitch.** How many extra bases did the team create while this runner was on base, given which bases were open?
- **(b) Definition.** For each runner-on-base state (`br1_pre`, `br2_pre`, `br3_pre`, `outs_pre`), compare the team's actual extra-base advancement against the league mean for the same state, batted-ball type (`hittype`, `loc`), and batter. Extra bases = bases taken beyond the average for that event (1st-to-3rd on a single, scoring from 2nd, tagging up on `sf`, taking an extra base on a fielding miss, avoiding `gdp`). Credit depends on open bases: a runner on 1st with 2nd open advances freely and gets more of the credit, while a runner forced by a runner behind him gets less. Include a "presence" effect: the rate of `wp`, `pb`, `bk`, pickoff errors and fielding errors (`e1..e9`) while he is on, versus the average for the state. Runner credit = Σ above-average run value of those events, split into running, forcing, and pressure parts.
- **(c) Why.** The prior study credits advancement through run expectancy shared by the batter and runner. The owner's idea says the runner's presence changes what pitchers and fielders do. Which bases are open changes whose credit it is.
- **(d) Conservation.** Moves credit from batters (who now carry the average advancement as part of their hit value) to runners, by exactly the above-average amount. Remains zero-sum across the team.
- **(e) Test.** Odd/even reliability of runner lift per opportunity. Also: does it correlate with sprint speed (LB `sprint_speed`)? Does reconstructing team runs with the runner term in half B improve over the version without it, using half A's coefficients? Refuted if split-half r is under 0.3 and team reconstruction does not improve.
- **(f) Confounders.** Which hitters come up behind a runner, the third-base coach, and defensive alignment.
- **(g) Data.** Retrosheet, sprint speed from LB.
- **Fan site.** A runner card with "bases created" and a chart by base-state.

### I15. Pressure-on-fielders (the owner's "PCA causing errors", testing it honestly)

- **(a) Pitch.** Do fast runners cause fielding errors, and who should get the run cost: the fielder, or the runner and batter who forced the error?
- **(b) Definition.** For ground balls and bunts (`hittype`, `bip`, `roe`, `e1..e9`), model error probability from fielder, `loc`, and out-type. Add batter and runner sprint speed (LB). Split each error's run cost between fielder and the pressure-causing player in proportion to the speed coefficient.
- **(c) Why.** Errors are charged fully to fielders. If speed produces errors, part of the cost is the hitter's skill. WAR never gives it to him.
- **(d) Conservation.** Moves credit from fielders (or the error-adjusted defensive total) to batters and runners, zero-sum.
- **(e) Test.** I checked only the weakest version: the batter's reached-on-error rate per ball in play has a year-to-year correlation of 0.09 (batters with 200+ BIP, 2010-2019, about 270 per season). That is near zero, so a player-level "forcing errors" skill, if it exists, is small. A direct test needs the gradient of error probability on speed within matched batted balls. Refuted if the speed coefficient's interval includes zero.
- **(f) Confounders.** Hit quality (hard ground balls make errors more likely), official-scorer discretion, and park.
- **(g) Data.** Retrosheet plus LB sprint speed.
- **Fan site.** A "pressure" column on the runner card, shown only if reliable.

### I16. The honest streak meter (known statistics; NEW as a fan display)

- **(a) Pitch.** Every streak on the site shows how often a streak that long happens by luck.
- **(b) Definition.** For any team win/loss streak, hitting streak or scoreless-inning run, compute the probability that the longest such streak in the same-length season would be at least as long, by simulating from the team's own per-game win probability (or a player's per-game hit probability from his PA count) with a seeded RNG. Display it as "this happens in X% of seasons."
- **(c) Why.** Streaks are mostly chance [memory: hot-hand literature]. A site that says so, with the number, is distinctive.
- **(d) Conservation.** Outside WAR.
- **(e) Test.** Compare observed distribution of longest streaks over 1998-2025 against the simulation. Refuted (as skill) if observed matches simulated. Real streakiness would show as an excess of long streaks.
- **(f) Confounders.** Opponent and rotation order, which create real short-run structure.
- **(g) Data.** Retrosheet.
- **Fan site.** A badge on streak items: "1-in-5 seasons."

### I17. Player signature (NEW as a reliability-filtered display)

- **(a) Pitch.** The single most distinctive thing about each player compared with the league.
- **(b) Definition.** Build a menu of about 60 features per player-season (first-pitch swing rate from `pitches`, share of PAs reaching 3-2, opposite-field share from `loc`, steal attempt rate, bunt rate, pitches per PA from `nump`, SAV pitch-type shares, zone-swing rates, launch-angle spread, extra-base-taken rate). Standardise each against the league (z score), shrink toward the mean with an empirical-Bayes weight set by the feature's reliability, and show the feature with the largest shrunken |z|. Only features with split-half r above 0.5 are eligible.
- **(c) Why.** A fan card needs a hook. WAR has none. Filtering by reliability avoids showing noise.
- **(d) Conservation.** Outside WAR.
- **(e) Test.** Does a player's top signature feature in odd games remain in his top 3 in even games, and in next year's data? Refuted if persistence is no better than a random-feature baseline. The number of features tried (60) is declared, and the shrinkage handles multiple comparisons.
- **(f) Confounders.** Park and role (a closer's features differ by design), small samples for part-timers.
- **(g) Data.** Retrosheet for most; SAV for pitch-level ones.
- **Fan site.** A line at the top of every player page: "Most unusual: swings at 38% of first pitches (league 27%)."

### I18. The clip explainer: "why this play matters" (NEW as an auto-annotation)

- **(a) Pitch.** Next to each play clip, one line says why it was special, with numbers.
- **(b) Definition.** For each play, compute:
  - its dWE rank in the season (`dwe`);
  - the rarity of the outcome given the batted ball: -log p(outcome | `launch_speed`, `launch_angle`, `hc_x`, `hc_y`, `events`) from a binned model, so a 45% hit-probability ball that fell is "unlikely";
  - the rarity of the pitch (location percentile, `release_speed`, `pfx_x`, `pfx_z`);
  - the rarity of the game state (outs, bases, score).
  Pick the largest and word it from a template.
- **(c) Why.** The site's clips need context that is cheap, factual and different per play.
- **(d) Conservation.** Outside WAR.
- **(e) Test.** A blind panel ranking of 50 clips by "most worth watching" versus our surprise score, with a rank correlation. Refuted if it does not beat dWE alone.
- **(f) Confounders.** Rarity is not the same as interest.
- **(g) Data.** SAV plus `events`.
- **Fan site.** A caption line under each clip.

### I19. Game drama / shape index (known as "excitement index" [memory]; twist is standardisation)

- **(a) Pitch.** Which games were worth watching? Classify each game's story: wire-to-wire, rollercoaster, late rally, walk-off.
- **(b) Definition.** Per game, total variation of home WE across events (Σ |`dwe`|), the number of lead changes (from `score_v`, `score_h`), and the minimum and maximum WE. Standardise total variation against the expected value for the game's final margin so a 10-9 game is compared with other 10-9 games. Label by shape rules from the WE path.
- **(c) Why.** Fans want a spoiler-safe "worth a rewatch" list. The standardisation gives a label that is not just "high-scoring".
- **(d) Conservation.** Outside WAR.
- **(e) Test.** Season-to-season reliability of team "drama" rates (probably low, report it); and agreement of the label with a simple human sort of 30 games. Refuted if drama is no better than a final-margin lookup.
- **(f) Confounders.** WE model smoothness, extra innings.
- **(g) Data.** Retrosheet plus `events`.
- **Fan site.** A schedule badge per game and a sparkline of the WE path.

### I20. The count ledger: where a player's value is made (NEW as a descriptive split)

- **(a) Pitch.** How much of a hitter's value came on the first pitch, when ahead, when behind, and in two-strike counts? A pitcher's value by count too.
- **(b) Definition.** Walk the `pitches` string to get the count before each pitch, then credit each PA's run value (`dre`) to the count in which the PA ended. Also keep a per-count "advantage" series: the change in RE expectation from count to count using the league mean RE by count. Sum per player: value made when ahead, even, behind, at 2 strikes. For pitchers the mirror.
- **(c) Why.** Two hitters with equal WAR may get there differently, and the split shows plate approach. Count-based run values are known [memory: Tango count tables]; a per-player ledger that sums exactly to his total is the twist.
- **(d) Conservation.** Outside WAR: it re-slices the same credit by count, so the parts sum to the whole.
- **(e) Test.** Split-half reliability of each slice's per-PA value. Refuted if "behind in the count" value has reliability under 0.2 for 600 PA seasons (probably noise), and the display then shows only reliable slices.
- **(f) Confounders.** Selection: good hitters get ahead more.
- **(g) Data.** Retrosheet `pitches`, `count`, `balls`, `strikes`.
- **Fan site.** A player card with a four-bar "where he wins" chart.

---

## Threats

- **All numbers above are in-sample sanity checks**, run once each with one pre-declared setting. No held-out evaluation was done. The wasted-run correlation (-0.38) in particular could be partly team strength: good teams have bigger margins and more blowouts, and their Pythagorean residuals have a different mean. A control for team quality is the first thing to add.
- **Circularity.** I1, I5, I10, I13 all try to explain the actual-BaseRuns gap. If the yardstick is BaseRuns itself, an idea that "explains" the gap may only be fitting BaseRuns's own error. Judge them on the other half or a held-out season.
- **Double counting.** I2, I14, I15 and I6 move credit among players and buckets. Each must be implemented as a move (a minus on one side, an equal plus on the other) and checked to sum to the team's total. The most likely bug is a credit that is both left with the fielder and given to the runner.
- **Multiple comparisons.** I17 (60 features) and I12 (several covariates) invite finding noise. Declare the menu in advance and report all of it.
- **Model dependence.** Anything built on `dwe`/`li` inherits the WE model's calibration; count-state WE (I3) is thin for rare states.
- **Data limits.** Retrosheet has no pitch location and no sprint speed. Savant's pitch data begins in 2015 and is being downloaded for 2021-25 only, so any idea that needs both location and long history cannot fit and test in the prescribed 1998-2014 / 2015-2025 split.
- **Coding risk.** My ROE check used the `bip` and `roe` flags from the prior study's processed events without re-deriving them. The umpire check removes non-pitch characters from the `pitches` string with a regular expression I did not validate against Retrosheet's full legend.

## Next

Ranked by expected value of information per cost:

1. **I13 wasted runs.** One-day job, Retrosheet only, directly aimed at the target (the Pythagorean gap). Do it with a team-quality control and the 1998-2014/2015-2025 split. Highest value because it could change what the credit rule weights.
2. **I6 umpire zone neutraliser.** Reliability is already visible (r 0.48); the open question is whether neutralising helps player stability. Two days with Savant.
3. **I2 game ledger.** Mostly an engineering and conservation check; it also catches double counting in everything else.
4. **I7 directional park factors.** Player-switcher test is cheap and decisive for the owner's context-neutral rule.
5. **I4 manager ex-ante ledger.** Reliability test needs only Retrosheet; produces a new fan-facing card.
6. **I5 bullpen leverage alignment.** Cheap, and a counterfactual shuffle is a clean null.

Then I1 (assemble the ladder from I5, I10, I13 once each has a result), I14 (the owner's example; start with the reliability test only), and I11/I16 (honest-null displays, near-free).

### Considered and rejected

- **Win Shares clone.** Existing method [memory: James], duplicates attribution work already under way and adds no new fan stat.
- **Clutch score per player.** Known to be low in reliability [memory]. I11 and I16 cover the honest version.
- **Rivalry effects on performance.** Needs a rivalry definition the data does not give, and any definition I chose would be a free parameter to tune.
- **Weather and wind adjustments.** No weather data in COMMON.md (gameinfo has only coarse fields), so untestable here.
- **Predictive "next-season" versions of anything.** The owner says WAR is reflective, and prediction would break the yardstick.
- **Fielder-positioning stats from Retrosheet alone.** No tracking coordinates, so only SAV outcome data can show it (kept in reduced form as I8).
