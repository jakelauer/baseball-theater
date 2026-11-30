# Round 3, adversarial and contrarian lens: which axioms of WAR break, and how to find out

## Summary

I attacked eight axioms that WAR (ours and the sites') takes on faith: players add up (no interaction terms); events are worth the same on every team; the positional adjustment is a per-inning constant; a pitcher's approach is independent of his fielders; luck and scorer judgments are nobody's; plate appearances are independent; replacement level is one number; and context-neutrality removes all context (park, weather, role, umpire). That gave **16 ideas** (K1 to K16), none in `IDEAS.md` except as declared twists.

I ran **six tiny probes** (each under a minute, no fitting, no held-out seasons touched). Findings:
- **A batter-specific called zone is real** (K7). Umpires give some batters a friendlier zone than their location and height predict, after the catcher is removed: odd/even game reliability 0.31 to 0.47 (Savant 2025, 178 batters). It is tied to batter height (r −0.36). Size is small, about 1 run a season SD, and it currently sits inside the batter's "eye runs" (S6).
- **Pinch hitters face better pitchers** (K10): 0.011 runs per PA worse pitchers on average, the same sign every season 2010-2019 (−0.008 to −0.013). The team schedule adjustment cannot see it. At most about 1 run a season for the busiest pinch hitter.
- **Three nulls**: home scorers do not favour home batters on the same batted ball (K8); no error contagion on the next batter (K9); weather is real (0.03 runs per game per °F) but spreads only 0.26 runs SD over hitter-seasons (K14). Correction for the ledger: Retrosheet `gameinfo` *does* carry temperature, wind and the official scorer's id (scorer from 2005), so "weather untestable" in brain-beyond is wrong.

Top four to test, by testability-weighted value: **K2** defence-staff fit, **K1** empirical complementarity, **K5** workload-based positional adjustment, **K4** who owns run lumpiness. Protocols are below.

## Verdict table

| ID | Idea | Status | One-line evidence |
| --- | --- | --- | --- |
| K1 | Empirical complementarity: an on-base event is worth more ahead of a better lineup | proposed (twist on M14) | Not tested. M14 trusts BaseRuns' built-in interaction; K1 asks whether the data shows it at all |
| K2 | Defence-staff fit: ground-ball staff × good infield is worth more than the sum | proposed (top 4) | Not tested |
| K3 | Pitch-to-contact is a choice: pitchers change their approach to suit their fielders | proposed | Not tested; follows-the-player design given |
| K4 | Run lumpiness has owners | proposed (top 4); concession: zero to first order in a neutral context | Not tested; the team-level effect (W14, −0.035) is already measured |
| K5 | Positional adjustment by workload, not innings | proposed (top 4) | Not tested |
| K6 | Park-fit runs: one park factor leaves player-by-park fit on the player | proposed (twist on W17) | Not tested |
| K7 | Batter-specific called zone (umpire gift or body context) | **supported as real; small** | Odd/even r 0.47 (cells on normalised height), 0.31 (absolute height quartiles, catcher removed); ~2.9 pp true SD on ~235 shadow takes ⇒ ~0.9 runs SD |
| K8 | Scorer's thumb: home scorer calls hits for home batters | **refuted at probe level** (Savant); scorer-id test open | Home minus road error share on the same batted ball −0.11 pp (−1.42, +1.13), 11,045 balls |
| K9 | Error contagion: a fielder's error rattles his pitcher | **refuted at probe level** | Next PA after an error vs after a single in the same state: +0.001 runs (−0.010, +0.013), 14,889 vs 256,842 PAs |
| K10 | Role tax: pinch hitters (and specialists) face harder pitchers | **supported as real; small** | −0.011 runs per PA in pitcher quality faced, same sign in 10/10 seasons; ≤ ~1 run a season per player |
| K11 | Manager-owned events: intentional walks (and called bunts) are the manager's, not the batter's or pitcher's | proposed (twist on S13) | Size only: 2025 IBB mean +0.23 runs each; top batter 36 IBB ≈ 8 runs in a context (RE24) ledger |
| K12 | Contrast handoff: a reliever gains from the velocity gap to the pitcher before him | proposed (twist on N12) | Not tested |
| K13 | Talent compression clock: one win above replacement means different things in different seasons | proposed | Not tested |
| K14 | Weather as a context like park | **real but immaterial** | 0.030 runs/game/°F (0.024, 0.035) within park-season; hitter-season exposure SD 0.26 runs |
| K15 | Replacement level by calendar and roster rule | proposed (twist on M15) | Not tested |
| K16 | Slot dividend: the extra plate appearances of the top of the order are the manager's | proposed; probably near zero | Not tested |

Probes run: 6 (with one follow-up variant of K7). Statistics reported: about 14. Nothing here is a confirmatory test; every number is exploratory and unadjusted for multiple comparisons.

## Details

Data: Retrosheet play-by-play via the prior study's `events/<year>.parquet` (the 1998-2014 fit years and 2015-2019 for exposure only), Retrosheet `gameinfo.zip`, Savant pitch-level 2024-2025. Probe scripts are in this folder: `probe_scorer.py`, `probe_contagion.py`, `probe_roletax.py`, `probe_batterzone.py`, `probe_batterzone2.py`, `probe_weather.py`. All seeded; all run from the worktree root under `nice -n 19`.

Shared definitions. **Run value** of a play = change in run expectancy plus runs scored (`dre`). **Shadow** = called pitches where the location model gives a strike chance between 10% and 90%. **Reliability** = correlation between odd-numbered and even-numbered games for the same player.

---

### Axiom 1: players add up (no interaction terms)

#### K1. Empirical complementarity
- **(a)** "A walk in front of Judge is worth more than a walk in front of the No. 9 hitter. Does WAR know?"
- **(b)** For each team-season, build the team's own 24-state run-expectancy table from its own plays (shrunk to the league table with weight `n/(n+k)`, `k` fitted on 1998-2014 by minimising out-of-sample squared error on odd/even games). Price each event type (single, walk, double, ...) at its average change in the team's own run expectancy. Compare with league prices. Regress, across team-seasons, the on-base event premium (team price minus league price for walk and single) on the team's power (isolated power of the rest of the lineup, excluding the batter) and the power premium on the team's on-base rate. Data: Retrosheet 1998-2025.
- **(c)** Runs are made by chains. A man on base is worth what the next hitters can do with him. Linear weights price every event at the *league* lineup's follow-up. BaseRuns (the target) has a multiplicative interaction built in, so a team of on-base men plus power is credited more wins than the sum of linear weights says, and the lab's linear-weight WAR hands that interaction to nobody, or to whoever the arithmetic happens to favour.
- **(d)** Conserving: the team's total is unchanged; the interaction is split between the on-base players and the power players who made it (Shapley-style 50/50 as the default, or Aumann-Shapley prices as in M14). Context-neutrality question: a player's credit would then depend on his teammates. To keep players comparable, report the *neutral* value (league prices) as WAR and the interaction as a separate "fit" line that sums to the team's interaction exactly.
- **(e)** Cheapest test: the regression above, with the team's own plays split by game (odd/even games for pricing, the other half for the lineup measure, to avoid the same plays being on both sides). Refuted if the on-base premium's slope on teammates' power is within ±0.005 runs per event per 0.050 of isolated power (that is, smaller than the BaseRuns formula itself predicts). Supporting: if the data shows **less** interaction than BaseRuns implies, the target over-rewards balanced teams, which is a finding about the target (see "Threats").
- **(f) Against:** Team run-expectancy tables are noisy (about 6,000 PAs per team-season over 24 states). The interaction is classically small for real lineup spreads [memory: The Book's lineup chapters find batting-order effects of about 5-15 runs, and interactions smaller]. The brain-machinery probe T9 found the batter-pitcher interaction tiny. **Rebuttal:** T9 is batter × pitcher, not batter × teammate. And the test is decisive either way: if the data has no interaction, BaseRuns' interaction is a bias in the target that favours some teams; if it does, nobody owns it.
- **(g) Testability: high.** Retrosheet has everything; one script.

#### K2. Defence-staff fit
- **(a)** "A ground-ball staff with a great infield is better than either alone. Who gets the bonus?"
- **(b)** Per team-season, `GB` = staff ground-ball share of balls in play (Retrosheet `bbt`), `IF` = infield fielding runs per ground ball (our v2 fielder credit, or Statcast OAA for infielders 2016-2025), and the same for fly balls and outfielders. Fit team ball-in-play runs allowed (neutral park) on `GB`, `IF`, `GB × IF`, `FB × OF`, plus the pitchers' contact quality allowed (A2). The interaction coefficient is the fit. Play level: on each ground ball, the run value as a function of the fielders' rating and the pitcher's ground-ball tendency; an additive model vs one with a product term.
- **(c)** A great infield is worth what it gets to field. A fielder's credit is per chance, so the *volume* side is credited already. The interaction is in *quality*: if ground-ball pitchers induce the specific weakly hit grounders where range matters most, the infield's skill is worth more per chance on that staff, and the staff's grounders are worth more in front of it. An additive model gives that product to whichever player absorbs the residual (the lab's per-play rule gives ball-in-play residuals partly to pitchers).
- **(d)** Conserving: the product term is moved out of the pitchers' and fielders' current credit on those balls and split between them. For player comparability, report it as a fit line, as in K1. A front office would *want* it: it says what a ground-ball pitcher is worth to a specific team.
- **(e)** Play-level test (no stability assumption): on Savant 2023-2025 ground balls, model out probability on exit velocity, launch angle, spray, sprint speed of the batter, the fielder's OAA (from the *other* season) and the pitcher's ground-ball rate (from the other season), with and without the product term. Refuted if the product term adds under 0.5 runs per team-season SD. Supporting: roster test, a ground-ball pitcher who moves between infields of different quality.
- **(f) Against:** N9 (pitchers fill the zone more in front of better infielders) was a clean null, and OAA already conditions on difficulty, so the "same kind of grounder" is controlled. **Rebuttal:** N9 tested *behaviour*; K2 tests *outcomes* with behaviour held fixed. Concession: if OAA's difficulty model is good, the product term should be near zero, and that is my best guess (probably-wrong, would-matter-if-right).
- **(g) Testability: high** for the Statcast-era play-level test, medium for 1998-2014 (no locations).

#### K3. Pitch-to-contact elasticity
- **(a)** "Pitchers pitch differently in front of a bad defence. Then some of their strikeouts were bought by their fielders."
- **(b)** Follows-the-player: pitchers who changed teams between seasons, 1998-2025. Outcome: the change in strikeout and walk rate per batter faced (and in Statcast seasons, zone rate, chase-pitch share). Predictor: the change in the fielders' quality behind him (v2 team fielder credit per ball in play, measured *without* his innings). Controls: age curve (stayers' year-to-year change by age), park, league.
- **(c)** WAR credits strikeouts wholly to the pitcher (and his catcher). If pitchers in front of poor fielders deliberately trade balls in play for strikeouts and walks, their strikeout value is partly a response to their fielders, and a pitcher who moves to a good defence will "lose" strikeouts he does not need. Credit then fails to travel, and WAR misjudges what a team gains by acquiring him.
- **(d)** Conserving. If real, the strategic part of the strikeout/walk change is a cost the fielders imposed: move it from the pitcher's strikeout-and-walk ledger to the fielders' ledger in his games. Not a new run.
- **(e)** Refuted if the slope of strikeout rate on fielder quality change is within ±0.3 strikeouts per 100 batters per 10 runs of fielding (bootstrap over movers). **Stability assumption:** the test compares a pitcher's seasons; it assumes his true stuff did not change with the move. It biases toward finding nothing (true changes add noise), not toward a stable component.
- **(f) Against:** Pitchers do not choose strikeouts; they try for them always, and coaches do not tell pitchers on bad-defence teams to pitch differently. **Rebuttal:** pitch-to-contact philosophies exist [memory: e.g., organisational pitch-to-contact talk in the 2000s]. Concession: most likely zero.
- **(g) Testability: high** (Retrosheet; mover counts are in the thousands).

#### K4. Who owns run lumpiness
- **(a)** "Two hitters with the same runs created can be worth different wins. One spreads his runs over many games; one stacks them in blowouts."
- **(b)** Team game runs `R_g` = sum over players of credited runs in game `g` (the RE24-type ledger, which sums to actual runs). Var(R) = Σ_i Cov(c_i, R). Player i's lumpiness share = Cov(c_i, R)/Var(R) minus his share of the mean. Win value of the team's lumpiness: from the record ladder (S10) and the W14 decomposition, the wins lost to lumpier scoring. Allot that to players by excess covariance share. Same on defence for pitchers (runs allowed).
- **(c)** Wins are a curve of runs per game. A team's actual wins depend on how runs are spread, not just how many. The −0.035 wins per Pythagorean win from lumpier scoring (W14) is a team fact that no player owns.
- **(d)** Conserving; it moves *actual-wins* credit only (the actual-wins target, which the owner also grades against). **Concession:** against an average opponent, a player's run variance has close to zero first-order win value (win probability is close to linear around a tie), so in a strictly neutral context K4 is second-order and **should not enter WAR**; it belongs on a context line beside it, like the single-game ledger (S11).
- **(e)** Test 1: does a player's excess covariance share repeat (odd/even games of the same season; year to year)? Refuted as a player trait if r < 0.1 (as X4, wasted runs in blowouts, was team-level luck). Test 2: does a lineup's sum of players' prior-season lumpiness predict the team's actual-minus-Pythagorean wins on held-out seasons (2015-2025)? Stated assumption: carried rate.
- **(f) Against:** X4 found blowout waste is luck. Home-run hitters vs singles hitters differ in run clustering only weakly [memory]. **Rebuttal:** X4 is a team trait; K4 asks whether some players reliably add more covariance than others (home-run hitters plausibly do). Concession: probably small.
- **(g) Testability: medium.** Easy to compute; the decisive part (predicting the luck gap) is low powered.

### Axiom 2: the positional adjustment is a per-inning constant

#### K5. Workload-based positional adjustment
- **(a)** "A centre fielder behind a fly-ball staff has a harder job than one behind a ground-ball staff. Same innings, same positional bonus. Why?"
- **(b)** For each fielder-season (Savant 2016-2025, Retrosheet `bbt` before), compute his **difficulty load**: the sum over balls hit to his zone of (1 − league catch/out probability given the ball's type, location and, in Statcast, its catch probability). The positional adjustment today is runs per inning by position. K5 replaces it with runs per unit of difficulty load, fitted so the league's positional adjustments still sum to zero. Compare each fielder's adjustment under the two rules.
- **(c)** The positional adjustment pays a player for the hardness of what he is asked to do (the spectrum). Hardness is the balls, not the innings. Teams with fly-ball staffs, or extreme parks, give their centre fielder more hard chances; his range credit counts what he did with them, but his *positional* credit ignores that he was put in the harder seat.
- **(d)** Conserving: the league sum of positional adjustment is fixed at zero; it moves between fielders of the same position.
- **(e)** Play-level validation: under the current rule, does a fielder's total (range + positional) correlate with his staff's fly-ball rate *after* removing his OAA? If the per-inning rule is right, there is no link. Refuted if the workload rule moves no fielder-season by more than 1 run (SD of the change under 0.5 runs).
- **(f) Against:** The positional adjustment is not "pay for hardness"; it is the offensive bar to play that position (what an average hitter at the position hits), and it is set per inning because a team must fill nine positions every inning. **Rebuttal:** half conceded. The offensive-bar reading is the better justification for the *level*. But then the spectrum's *fielding-difficulty* half is still a per-inning constant applied to unequal work. Even the offensive-bar reading says a centre fielder behind a fly-ball staff is harder to replace.
- **(g) Testability: high** in the Statcast era (catch probability is public on Savant leaderboards); medium before.

### Axiom 3: luck and judgment calls are nobody's

#### K7. Batter-specific called zone (probed)
- **(a)** "Some batters get a smaller strike zone. Is that their eye, their height, or the umpire?"
- **(b)** Called pitches (called strike, ball, blocked ball), Savant 2025 regular season. Expected call = mean call in a cell of (batter side, count group: two strikes / three balls / other, plate_x in 0.1 ft, height). Variant A: height as fraction of the batter's zone (`(plate_z − sz_bot)/(sz_top − sz_bot)`, 0.05 steps). Variant B: absolute plate_z in 0.1 ft, crossed with quartiles of the batter's zone height, and each catcher's mean residual subtracted (his framing). Batter residual = actual minus expected called-strike rate on shadow pitches.
- **Probe results.** 368,845 called pitches; ~75-80k in the shadow. Variant A: 195 batters with ≥80 shadow takes in both halves; odd/even r 0.471; batters' mean residual SD 4.9 percentage points; correlation with zone height −0.46. Variant B: 178 batters; r 0.308; SD 4.2 pp; correlation with zone height −0.36. Catchers in the same model (benchmark): r 0.82. Median 235 shadow takes per qualifying batter-season. Converting (true SD ≈ 4.2 pp × √0.47 ≈ 2.9 pp; a call swap worth roughly 0.12-0.13 runs [memory, typical framing value]): **about 0.9 runs a season SD**. Taller batters get fewer called strikes than the model expects; the model's normalisation does not fully capture it, so part of the signal may be Statcast's estimated zone edges for each batter (measurement) rather than umpires.
- **(c)** Swing decisions (S6, "eye runs") credit the batter for every take. If umpires systematically give a batter calls, part of his eye runs are a gift (reputation, stance, height) rather than judgment.
- **(d)** Conserving: the umpire's gift to a batter moves from the batter's eye runs to "umpire context" (removed like park, so no player gets it), or, if it is his body, it stays his (being short is his, like being fast). Which it is decides the credit, so the next test must separate them.
- **(e)** Next test: does the residual travel across umpires (same batter, different plate umpires; if it is the batter's body, it holds for every umpire), and does it rise with service time or star status (reputation)? Refuted as umpire gift if it is flat across umpires and unrelated to reputation; then it is a body trait the batter owns.
- **(f) Against:** Small (about 1 run), possibly a Statcast zone-edge artefact, and catchers' framing and pitchers' command (P4, the miss from target) are not fully removed. **Concession:** at 1 run it does not change WAR. It is a fan stat ("zone he gets") and a check on S6.
- **(g) Testability: high** (2023-2025 pitch data present).

#### K8. Scorer's thumb (probed)
- **(a)** "The official scorer is paid by the home team. Does he turn home batters' errors into hits?"
- **(b)** Savant 2024-2025, regular season, balls fielded by infielders (hit_location 1-6) that ended as a single or a fielding error. Cell = exit velocity band × launch angle band × fielder position × batted-ball type. Stratified difference in error share, home batter minus road batter.
- **Probe result.** 11,045 balls; raw error share 17.95% home vs 17.90% road; stratified difference **−0.11 pp (95% −1.42, +1.13)**, 200 bootstrap draws. No sign of favouritism. Upper bound: about 1 pp of 18% on ~200 such balls per team-season, i.e. about 2 calls a year, well under a run.
- **Open twist.** Retrosheet `gameinfo` carries the official scorer's id from 2005 (all games) and partly 1998-2004 (23-100%; I checked). Scorers differ from each other even if not by home/road. A scorer-id error-rate trait, with home-park fielders held fixed by scorer changes within a park, is a context to remove (like an umpire), affecting fielder error counts, the batter's hit-or-error credit and pitchers' earned runs.
- **(c)-(d)** If scorers differ, a fielder playing in front of a strict scorer loses fielding credit for an identical play; moving it is conserving (batter ↔ fielder on the same play).
- **(e)** Refuted if scorer-id error rate per ball in play, within park, has year-to-year reliability under 0.2.
- **(f) Against:** Our play credit is mostly label-free (it uses outs and bases, not the scorer's word) so error labels hardly matter except for reached-on-error credit and Baseball-Reference's earned-run base. Concession: probably immaterial for our WAR, material only for sites that use earned runs.
- **(g) Testability: high** (data present, scorer id unused so far).

#### K9. Error contagion (probed)
- **(a)** "After his shortstop boots one, does the pitcher fall apart? Then the next batter's damage is partly the shortstop's."
- **(b)** Retrosheet 2010-2019, plate appearances where the previous plate appearance in the same half inning, against the same pitcher, ended reached on error (group E) or a single (group S). Compare the run value of the next plate appearance, stratified by its base-out state.
- **Probe result.** 14,889 E vs 256,842 S. Difference **+0.0011 runs (−0.010, +0.013)**. With ~1,500 such errors a league-season, even the upper bound is about 20 runs a league, under one run a team. **Refuted at probe level** for the next batter. Not tested: the rest of the inning, or the pitcher's next inning.
- **(f)** The probe does not control batter quality (the next batter after an error is a random draw from the same lineup in both groups, so the bias should be small).

### Axiom 4: context-neutrality removes all context

#### K6. Park-fit runs
- **(a)** "A left-handed pull hitter in Yankee Stadium keeps his short-porch homers in our WAR. One park factor cannot take them off."
- **(b)** For each hitter-season with ≥ 200 home and 200 road PA, his home minus road run value per PA, minus his park's average home-road gap (the run factor), is his **fit residual**. Compute it for his batted-ball profile class (handedness × pull share × fly-ball share) and test if the class predicts the residual (Statcast-era also: spray-angle distribution vs fence distance). Fit runs = fit residual × home PA.
- **(c)** W17 refuted component park factors *as a better explanation of runs*. That is a team-level question. K6 is a player-level one: is there a player × park interaction that one run factor leaves on the player, so his neutral WAR is not neutral? If so, two players with the same WAR are not comparable, and the team that acquires him from a fit park loses value his WAR promised.
- **(d)** Conserving: fit runs move from the player to "park context" (nobody). Or, since the team chose the fit, to "front office" (non-player, named).
- **(e)** Follows-the-player: hitters who changed home park. Does the fit residual predicted by profile vanish after the move? Stability assumption stated: the hitter's profile is assumed unchanged. Refuted if the profile class explains under 10% of the fit residual's variance on held-out seasons 2015-2025, or fit runs have SD under 1 run.
- **(f) Against:** W17 found all directional and component detail adds only 2-4 per mille. **Rebuttal:** an effect concentrated in a few players and parks can vanish in a team average yet be 5+ runs for those players. Concession: likely few players.
- **(g) Testability: high** (Retrosheet has the hit location field; Savant has spray angles).

#### K10. Role tax (probed)
- **(a)** "Pinch hitters walk into the other side's best relievers. WAR treats those PAs as average."
- **(b)** Retrosheet 2010-2019, pitcher quality = his season mean run value allowed per PA, leaving out the PA itself (pitchers with ≥ 50 PA). Compare the mean quality faced in pinch-hit PAs (`bat_f == 11`) and all other PAs.
- **Probe result.** 52,929 pinch-hit PAs vs 1,762,242. Pinch hitters faced pitchers **0.011 runs per PA better** (−0.0157 vs −0.0045), **every season negative** (−0.008 to −0.013). The busiest pinch hitter has 80-90 pinch PAs (2005-2019), 38-50 (2023-2025, the universal DH): **about 1 run a season at most**. Real, structural, small.
- **(c)-(d)** The schedule adjustment works by opponent team, so it cannot see who *within* the opponent's staff a role faces. Correction: credit each PA with the quality of the pitcher actually faced (W19, but only by role, where it does not average out). W19 refuted pitcher-by-pitcher schedule as a general improvement because it leaked same-game information; K10 uses the leave-season-out quality and is concentrated on roles. Conserving across the league (the opponent's quality figure sums to zero).
- **(e)** Extend to relievers (does a set-up man face the middle of the order?) and to platoon role players (N15). Refuted if no role group exceeds 1 run a season.
- **(f) Against:** 1 run is noise-level. **Concession:** yes, for WAR; worth a line for bench players and specialists, whose WAR is small and where 1 run is a third of their value.
- **(g) Testability: high.**

#### K14. Weather (probed)
- **(a)** "A hitter who played his 300 PA in July got a hot-weather boost the park factor never removed."
- **(b)** Retrosheet `gameinfo` 2010-2019: runs per game on game temperature within park-season; then each hitter-season's PA-weighted mean temperature minus his park-seasons' mean.
- **Probe result.** 24,294 games; **0.030 runs per game per °F (0.024, 0.035)** (in line with the usual finding [memory]). Hitter-season exposure SD 2.5 °F, 3.8 °F for 100-250 PA stints; weather runs SD **0.26** runs, 99th percentile 0.76. **Real, immaterial for WAR.** (Domes report a nominal temperature; including them dilutes the slope slightly.)
- **Correction for the ledger:** `gameinfo` has temperature, wind direction and speed for essentially every game 1998-2025, and the official scorer from 2005 (I checked coverage: temperature and wind 100%, scorer 3% in 1998-99, 23% in 2000-04, 100% from 2005). Brain-beyond's "untestable here" is wrong.

#### K12. Contrast handoff
- **(a)** "The opener's 87 mph makes the closer's 99 look like 102. Some of the closer's strikeouts are the opener's."
- **(b)** Savant 2023-2025: for each reliever's first batter faced, the gap between his fastball velocity and the previous pitcher's last 15 fastballs, with controls for the reliever's own season rates (computed from his other appearances), batter quality and count. Outcome: whiff rate and run value on that batter and the first 3 batters. Twist on N12 (timing disruption, untested): N12 is about the batter's rhythm in general; K12 is the specific handoff between two pitchers of the same team and its credit split.
- **(c)** Batters adjust their timing to the pitcher they have been seeing. A big velocity jump costs them for a few pitches. That value is created by the *pair*, and WAR gives it all to the reliever.
- **(d)** Conserving: the contrast premium is moved from the reliever to the pitcher he replaced (or split 50/50 as a pair). A manager who sequences pitchers for contrast is non-player value, named as such.
- **(e)** Refuted if the run value on the first batter changes by under 0.005 runs per mph of gap (interval excluding a material size).
- **(f) Against:** Relievers warm up, batters see the warm-ups, and the third-time-through effect dwarfs any contrast; also the pitcher change itself is a selection (managers bring in relievers when the starter is failing). **Concession:** it is a few batters a game; at most a few runs a season.
- **(g) Testability: high** (2023-2025 data present).

### Axiom 5: one replacement level, one scale

#### K13. Talent compression clock
- **(a)** "Is 5 WAR in 1998 the same feat as 5 WAR in 2025? Only if the spread of talent was the same."
- **(b)** Per season, the true-talent spread of player run values = observed variance of per-PA rates minus noise variance (from the split-game reliability of each player's rate, as a standard true-score estimate). Compare across seasons 1998-2025 (expansion 1998, steroid era, pitch clock 2023). Equivalently the gap between average and actual replacement-level stand-ins by season (ties to M15).
- **(c)** Season-by-season refitting makes WAR comparable *within* a season. Across seasons, a run above average means more in a compressed league (Gould's argument [memory: Stephen Jay Gould, *Full House*]). The owner wants WAR "directly comparable between any two players", which across eras it is not, if the spread moves.
- **(d)** No credit moves; it is a scale (z-score-like) for cross-era comparison, reported beside WAR, never added.
- **(e)** Refuted if the true-talent SD varies by under 5% across seasons once sampling error is accounted for (bootstrap over players).
- **(f) Against:** WAR is meant to measure value to the team that season, not feats; a win is a win. **Rebuttal:** for that use, yes, and WAR stays as is. The compression line answers the comparability promise, which a win-per-season scale cannot.
- **(g) Testability: high** (uses `player_season.parquet` and split-game rates).

#### K15. Replacement level by calendar and roster rule
- **(a)** "In September (before 2020) every team had 40 men. Is 'replacement' the same man in April and September?"
- **(b)** Per calendar month and roster regime, the actual performance per PA of players newly added to an active roster (Retrosheet first appearances with a team, flagged by Chadwick register debut dates and stint starts), shrunk; compare with the per-PA replacement constant used today. Twist on M15 (replacement from actual stand-ins per team): M15 varies replacement by team; K15 asks whether it varies by *calendar and roster rules*, which is the same for every team in a given month, so comparability between players survives.
- **(c)** Players who play mostly in September (call-ups) or mostly in seasons with expanded rosters face a different replacement pool. A per-PA constant credits them against the wrong bar.
- **(d)** Conserving if the league's total replacement wins stay fixed per season (the calendar only redistributes).
- **(e)** Refuted if the stand-ins' performance does not differ by month by more than 0.005 runs per PA.
- **(f) Against:** Replacement level is a convention, not a measurement. **Rebuttal:** then the convention should at least not change with the month a player happened to play. Concession: material only for partial-season players.
- **(g) Testability: medium** (stint starts need care: injured-list returns vs real additions).

### Axiom 6: what a manager decides belongs to players

#### K11. Manager-owned events
- **(a)** "An intentional walk is the other manager's decision. Why does it count as the batter's plate appearance and the pitcher's failure?"
- **(b)** Retrosheet `iw` flag (1998-2025). In a context (RE24) ledger, an intentional walk's run value (+0.16 to +0.23 runs on average by season; I checked 2005, 2015, 2019, 2023, 2025) currently goes to the batter (+) and the pitcher (−). K11 books the pitcher's side to the opposing manager's line (non-player, named), and keeps the batter's side only to the extent it reflects "fear" (the batter's own value is that the manager judged him dangerous). Same audit for sacrifice bunts (called by the batter's manager: the batter is charged for an out he was told to make).
- **(c)** WAR is player value. Decisions the player did not make are not his. In a sequencing-neutral ledger a walk is a walk, so the batter keeps a walk's value; in the context ledger he gets the state-specific value of a decision made against him. The top batter took 36 intentional walks in 2025, about 8 runs of context credit.
- **(d)** Conserving: credit moves from players to the managers' line (S13's decision grades become entries in the ledger, not an add-on). Team totals unchanged.
- **(e)** Test: does a pitcher's intentional-walk debit follow him to a new team (follows-the-player)? If it is the manager's, it should follow the *manager*, not the pitcher: regress the pitcher's IBB rate on his new manager's prior IBB rate vs his own prior rate. Stability assumption: rates carried over. Refuted (pitcher's own) if his prior rate dominates.
- **(f) Against:** The sequencing-neutral version (our headline) already prices an intentional walk like a walk, and pitchers do earn some IBBs by being bad against a given hitter. **Concession:** small in the neutral ledger (the context premium vanishes there). Its real use is the manager-WAR directive: it is a clean, unambiguous set of manager-owned events.
- **(g) Testability: high.**

#### K16. Slot dividend
- **(a)** "A leadoff man gets about 100 more plate appearances than a No. 9 hitter in a season [memory]. His manager gave him those."
- **(b)** For each player-season, PA above what his per-game appearances would give in the average slot (league PA per game by lineup slot, Retrosheet `lp`). Dividend = extra PA × (his rate − replacement rate).
- **(c)** Counting WAR rewards opportunity, and lineup slot is the manager's choice. A good hitter batted leadoff earns more WAR than the same hitter batted sixth.
- **(d)** Conserving if moved from player to manager line. **Strongest case against, which I mostly accept:** WAR is reflective; he really did take those PAs and produce in them, and the manager's *choice* is only valuable relative to an alternative order, whose value is what S13-style grading measures (batting order optimisation is worth only a few runs [memory: The Book]). Labelled probably-wrong; listed because the manager directive asks where manager value hides, and this is where the counting-stat part of it sits.
- **(e)** Test: per-team batting-order value = runs of the actual order vs the same nine in an optimised order (Markov chain simulation with each player's rates). Refuted as material if under 3 runs a team-season.
- **(g) Testability: medium.**

## Ranking by testability-weighted value

Value = how much WAR would change for the players affected if the idea is right × chance it is right (my judgement); testability from (g).

| Rank | ID | Value if right | Chance | Testability | Note |
| --- | --- | --- | --- | --- | --- |
| 1 | K2 Defence-staff fit | high (team-specific value of pitchers and infielders) | low-medium | high | play-level, Statcast era |
| 2 | K1 Empirical complementarity | high (also audits the target) | medium | high | either result is useful |
| 3 | K5 Workload positional adjustment | medium (fielders, several runs) | medium | high | |
| 4 | K4 Lumpiness ownership | medium (actual-wins line only) | low-medium | medium | concession: not WAR in neutral context |
| 5 | K3 Pitch-to-contact elasticity | medium | low | high | |
| 6 | K6 Park-fit runs | medium for a few players | medium | high | |
| 7 | K13 Talent compression | medium (cross-era only) | medium | high | scale, not credit |
| 8 | K11 Manager-owned events | low in WAR, high for manager WAR | high (definitional) | high | |
| 9 | K12 Contrast handoff | low | low-medium | high | |
| 10 | K7 Batter-specific zone | low (~1 run) | shown real | high | fan stat |
| 11 | K10 Role tax | low (~1 run) | shown real | high | bench line |
| 12 | K15 Calendar replacement | low-medium | low-medium | medium | |
| 13 | K8 Scorer id | low | low | high | home bias refuted |
| 14 | K16 Slot dividend | low | low | medium | mostly conceded |
| 15 | K9 Error contagion | ~0 | refuted at probe | done | |
| 16 | K14 Weather | ~0 | real, immaterial | done | |

## Top four: protocols

### Protocol 1: K2, defence-staff fit (play-level)
1. **Data.** Savant pitch files 2023-2025 (`poc/value-discovery/data/savant_pitch/`, use the seasons present), rows with `type == "X"` and `bb_type == "ground_ball"`. Savant OAA leaderboards (`$WARDATA/savant/`) for infielders 2016-2025, by player-season. Columns: `launch_speed`, `launch_angle`, `hc_x`, `hc_y` (spray = atan2(hc_x − 125.42, 198.27 − hc_y)), `stand`, `batter`, `pitcher`, `fielder_3..6`, `events`, `game_pk`, `delta_run_exp`.
2. **Ratings from other seasons only.** For a ball in season Y: infield rating `IF` = mean of the four infielders' OAA per opportunity in seasons ≠ Y (nearest available); pitcher ground-ball tendency `GBp` = his ground-ball share of balls in play in seasons ≠ Y. Drop balls with missing ratings. This avoids the same ball defining both.
3. **Models.** Outcome `y` = out (1/0) and, separately, `delta_run_exp` (sign flipped to the defence). Base model: logistic / linear in 10 × 10 × 8 cells of exit velocity × launch angle × spray (cell means as an offset), plus batter sprint speed (Savant sprint leaderboard), plus `IF`, plus `GBp`. Fit model: base + `IF × GBp` (both standardised). Write logistic regression with numpy (Newton steps).
4. **Split.** Fit on odd `game_pk`, evaluate the log-likelihood gain on even, and swap. Bootstrap by game (500 draws, seed 1) for the interaction coefficient.
5. **Size.** Convert the coefficient to runs per team-season: for each team-season, Σ over its ground balls of (fit-model minus base-model expected run value). Report its SD across team-seasons with an interval.
6. **Decision.** Supported if the interaction's interval excludes 0 *and* the team-season SD is ≥ 0.5 runs; refuted if the interval is inside ±0.5 runs SD. Also run on fly balls with outfielders as a replication (pre-declared, not tuned).
7. **Conservation.** If supported, the per-ball interaction runs are moved half to the pitcher and half to the fielders of that ball, out of their existing ball-in-play credit; show the team-level sum unchanged to 1e-9.
8. **Report** the number of models tried (2 outcomes × 2 ball types = 4).

### Protocol 2: K1, empirical complementarity (team-season)
1. **Data.** `$WARDATA/events/<year>.parquet`, 1998-2025, columns `gid`, `batteam`, `batter`, `s_pre`, `dre`, `runs`, event flags (`single`, `double`, `triple`, `hr`, `walk`, `hbp`), `season`. Fit seasons 1998-2014; held-out 2015-2025 (2020 flagged).
2. **Team prices.** For each team-season, split its games by a hash of `gid` (odd/even). In half A, compute the team's own run-expectancy table: for each of 24 states, mean runs from that state to the end of the half inning, shrunk to the league table with `n/(n+k)`; choose `k` on 1998-2014 by out-of-sample squared error on half B. Price each event as the mean, over its occurrences in half A, of (team RE after − team RE before + runs).
3. **Lineup measure** from half B (no overlap with the prices): for each event's batter, the rest-of-lineup isolated power and on-base rate = team totals minus his own, in half B.
4. **Regression.** Across team-seasons (and batters within), regress (team price − league price) for walks and singles on rest-of-lineup isolated power; for home runs and doubles, on rest-of-lineup on-base rate. Fit on 1998-2014; report the slope and its bootstrap interval (resample team-seasons, 1,000 draws, seed 2); confirm sign and size on 2015-2025 without refitting.
5. **Compare with the target.** Compute the same slopes implied by BaseRuns (perturb each team's event totals by one event and difference the formula). If the data slope ≪ BaseRuns' slope, the target over-rewards complementary teams (report it to the target-principles owners). If the data slope ≈ BaseRuns' and ≠ 0, nobody in WAR owns the interaction: build the fit line (Shapley 50/50 between the on-base and power contributors) and show conservation.
6. **Refuted** if the held-out slope's interval is inside ±0.005 runs per event per 0.050 of isolated power.

### Protocol 3: K5, workload-based positional adjustment
1. **Data.** Savant 2016-2025 outfield catch probability and OAA leaderboards (`$WARDATA/savant/`), per fielder-season: opportunities by catch-probability bucket (5-star to 1-star) and innings; for the infield, OAA opportunities. Retrosheet `bbt` and fielders (`f7`, `f8`, `f9`, etc.) for 1998-2015 as a coarse version (fly balls and line drives per inning in his games).
2. **Difficulty load** per fielder-season = Σ opportunities × (1 − bucket's average catch probability). Load per inning, by position.
3. **Diagnostic (play-level, current rule).** Regress each fielder's total fielding value (range + positional, from `$WARDATA/credit/fld.parquet` and the v2 rule) per inning on (a) his OAA per opportunity and (b) his load per inning. Under a correct per-inning rule, (b)'s coefficient is 0 once (a) is in. Bootstrap by player (seed 3).
4. **Workload rule.** Positional runs = c_pos × load (instead of c_pos' × innings), with c_pos chosen so each position's league total equals today's. Report the SD and the top/bottom 10 of the change per fielder-season (our own stat only).
5. **Follows-the-player check** (supporting; stability assumption stated: his range unchanged): centre fielders who changed teams; does the change in his staff's fly-ball rate predict the change in his current positional + range total?
6. **Refuted** if the diagnostic coefficient's interval includes 0 and the rule change moves under 0.5 runs SD.

### Protocol 4: K4, who owns run lumpiness
1. **Data.** `$WARDATA/events/<year>.parquet`, per game: each batter's credited runs `c_ig` in the RE24 ledger (sum of `dre` over his PAs plus runner credit; or batter-only as a first cut, noting the runner share), and the team's game runs `R_g`. Same for pitchers on runs allowed.
2. **Share.** Per player-season with ≥ 300 PA (≥ 300 batters faced for pitchers): `L_i = Cov_g(c_ig, R_g)/Var_g(R_g) − mean(c_i)/mean(R)`, over games he played (team-season games without him contribute 0 for him, which is correct for a covariance share).
3. **Repeatability.** Odd/even games r; year-to-year r for players with both seasons (1998-2014). Refuted as a trait if both r < 0.1. Compare with home-run share as an explainer.
4. **Win value.** On 1998-2014, regress each team-season's actual wins minus Pythagorean wins on its excess run variance (Var(R) − Poisson-like variance for its mean, from the record ladder S10) on offence and defence. Coefficient = wins per unit of variance. Player line = `L_i` × team excess variance × coefficient, which sums to the team's lumpiness wins exactly.
5. **Held-out check** (supporting, carried rate): sum of players' prior-season `L_i` (weighted by current PA) predicts the 2015-2025 actual-minus-Pythagorean gap? Report r with a bootstrap interval over team-seasons (seed 4).
6. **Placement.** Even if supported, it goes on a **context line next to WAR**, not into WAR (my concession in K4(d)): in a neutral context the variance term is second-order.

## Threats

- **Multiple comparisons.** Six probes and ~14 statistics; at p ≈ 0.05 one false positive is expected. K10's sign held in 10 of 10 seasons, which is not chance. K7 held in two model variants with different normalisations, but both used one season (2025).
- **K7 measurement artefact.** Statcast's `sz_top`/`sz_bot` are estimates per pitch. A batter-specific error in them looks exactly like a batter-specific zone. The variant with absolute height cells reduces but does not remove this. Pitcher command and pitch mix per batter are not controlled.
- **K10 quality measure** includes park and defence behind the pitcher, and late-inning relievers are both higher-quality and face pinch hitters (that is the mechanism, not a confound, but it means "role" and "inning" are not separated).
- **K8** is underpowered for tiny biases (interval ±1.3 points on an 18% base) and assumes Savant's `field_error` matches the official scorer's ruling (it should; the events come from the official feed [memory]).
- **K9** only checks the next PA, does not control the next batter's quality exactly, and uses all reached-on-error events (including pitchers' own errors).
- **K14** uses game start temperature; domes report a nominal value; the slope is a within-park-season one, which also absorbs April/September run-environment change that is not weather.
- **Double counting traps** in the untested ideas: K1 and K4 overlap (both are about the shape of team run scoring); K2 and K5 overlap (fly-ball staffs affect both the interaction and the outfielders' load); K7 overlaps catcher framing (A14) and eye runs (S6). Any build must subtract, not add.
- **The neutrality conflict.** K1, K2, K6 and K4 all describe real *team-specific* value. Putting it into WAR breaks comparability between players (the owner's rule). My answer throughout: keep WAR neutral, show the fit as a separate conserving line that sums to the team's interaction. If the owner prefers it inside WAR, that is a decision, not something the data settles.
- **Memory claims** (The Book's lineup sizes, Gould, framing call values, the temperature effect) are marked `[memory]` and unchecked.

## Next

- Run Protocols 1-4 in that order; K2 and K1 each fit in one agent-day, and either result changes something (K1 can expose a bias in the BaseRuns target itself).
- K7 follow-up (cheap): does the batter zone hold across plate umpires and grow with service time? That decides whether it is the umpire's gift (remove it) or the batter's body (keep it). Add 2023-2024 when ready.
- K8 with the official scorer id (2005-2025): a scorer context like an umpire's, using scorer changes within a park as the natural experiment.
- K11 as the first concrete entry of a manager ledger (intentional walks, called bunts, and pitching changes), each moved out of the players' lines under conservation.
- Update the ledger: weather and scorer fields exist in `gameinfo` (brain-beyond's "untestable" note).
