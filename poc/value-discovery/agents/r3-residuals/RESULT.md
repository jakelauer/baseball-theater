# Round-3 ideation, lens: data-mining the biggest misses

## Summary (max 250 words; the lead reads this first)

I started from the team-level miss. I used `agents/outliers/scratch/teams.parquet`, because the outliers, residual-team and residual-player agents had not yet written a RESULT.md when I looked. The miss is **neutral expected wins minus our credited wins** (call it `gapE`). Four small queries showed:

- **It is not noise.** `gapE` has an SD of 2.06 wins over 807 team-seasons (2020 excluded). It repeats year to year within a franchise (r = 0.30, n = 747). It still repeats after run differential is removed (r = 0.24).
- **It is persistent by franchise.** Early (1998-2011) versus late (2012-2025) franchise means correlate 0.29 (29 franchises). MIN, MON, KCA, CHN and NYA are over-credited by 1 to 1.6 wins a year. BAL, PIT, SEA, SFN and PHI are under-credited by 0.7 to 0.95.
- **Park and team cannot be separated yet.** The leave-one-out park mean predicts the miss at r = 0.25 and the leave-one-out team mean at r = 0.22. Park moves are mixed (the old park's miss is larger in 11 of 17 moved franchises, which is a coin flip).

I propose **11 ideas**, none repeating `IDEAS.md`:

- park, weather and home-field neutralisation errors (R1 to R3)
- the official scorer's call (R4)
- an organisation or coaching effect (R5, R6)
- protection and pitch-around (R7)
- the third-base coach and manager decisions (R8, R9)
- a style-pricing audit (R10)
- the debut novelty premium (R11)

**Test first:** the home-field fingerprint (R3), weather as a moving park (R2), the organisation arrival lift (R5, with the coaching event study R6 inside it) and ball-in-every-park (R1). Each protocol is below. The cheapest decisive step is to split the franchise miss into park, team and coach using park moves and `coaches0.csv`, which are already on disk.

## Verdict table

All ideas are untested proposals. "Status" is what I saw in the tiny exploration.

| id | idea | status | one-line evidence |
| --- | --- | --- | --- |
| R0 | The team-level miss repeats by franchise | supported (exploratory, see Details 1) | gapE yoy r 0.30 (0.24 net of run difference), franchise early-late r 0.29 (n=29) |
| R1 | Ball in every park (player-specific park neutralisation) | proposed | no test yet |
| R2 | Weather as a moving park | proposed | gameinfo has temp and wind for 99.99% of games |
| R3 | Home-field fingerprint | proposed | no test yet |
| R4 | The scorer's thumb (hit-vs-error call by official scorer) | proposed | oscorer present in 100% of games from about 2008 (220 scorers overall) |
| R5 | Arrival lift: organisation effect on movers | proposed | no test yet |
| R6 | Pitching-coach and base-coach change event study | proposed | `coaches0.csv` lists 6,006 coach-seasons since 1998 with roles |
| R7 | Protection and pitch-around | proposed | no test yet |
| R8 | Send-or-hold ledger (third-base coach) | proposed | no test yet |
| R9 | Substitution gain (manager moves, conserved) | proposed, likely small | no test yet |
| R10 | Style-pricing audit (contact-over-power) | proposed, likely a target artifact | team run total vs gapE r = 0.02, so scoring level alone does nothing |
| R11 | Debut novelty premium | proposed, bold | no test yet |

## Details

### 1. What I looked at (exploratory only, one core, `nice -n 19`, each under 1 minute)

**Source.** `agents/outliers/scratch/teams.parquet`: 840 team-seasons, 807 once 2020 is dropped. Columns used: `pred` (our credited wins), `N2x` (neutral expected wins), `gapE = N2x - pred`, `rs`, `ra`, and the team component sums `t_off`, `t_pit`, `t_fld`, `pen_saved`. The outliers agent's own result file did not exist yet, so these numbers are my own reading of its scratch table and may move when it finishes.

**Extremes (from `outliers/results/lists.csv`).**
- Over-credited (credited WAR above neutral expected wins), top four: 2003 MIN −7.5, 1998 CHN −6.6, 2002 MIN −5.8, 2014 KCA −5.6.
- Under-credited (credited below expected), top four: 2025 COL +7.4, 2001 SFN +6.5, 2010 CLE +6.3, 2008 PIT +5.9.
- Against actual wins the biggest misses (2021 SEA +17.5, 2017 NYA −14.0) are mostly luck (`L_luck` 14.4 and −9.8).

**Findings.**
1. SD of `gapE` is 2.06 wins and flat across four eras (2.09, 2.10, 2.04, 2.02). So it is not one era's problem.
2. Year-to-year correlation within a franchise: gapE 0.30 (n = 747 adjacent pairs). Against actual wins (`gapA`) it is 0.18, i.e. mostly luck.
3. gapE correlates with run differential at −0.34 (slope −0.0060 wins per run). This is the known over-spread (W11, our totals are too spread out), so I removed it and call the remainder `res`. `res` repeats year to year at 0.24.
4. Franchise mean of `res`, worst to best: MIN −1.64, MON −1.24, KCA −1.07, CHN −1.02, NYA −0.96 · · · SFN +0.74, PHI +0.73, OAK +0.72, SEA +0.79, PIT +0.90, BAL +0.95 (27 seasons each for most).
5. Park or team? Using Retrosheet's modal home site per team-season: the leave-one-out mean `res` of the same park predicts it at r = 0.25 (41 parks with four or more seasons). The leave-one-out mean of the same team predicts it at r = 0.22. Same size, so they are confounded.
6. Park-move cases: MIN Metrodome −3.4 to Target Field −0.2; SEA Safeco-era +2.3 to +0.7; MIL +1.8 to −0.4; WAS −1.6 to +0.3; but PIT, TBA, TEX, SLN do not shrink. Eleven of 17 shrink in magnitude, which a sign test cannot tell from chance (p about 0.33).
7. The part left after run differential sits more in the pitching and fielding component sums (residual-of-component year to year r 0.40 and 0.34) than in offence (0.25). Treat this as a pointer only.
8. Not the cause: total run environment (`res` vs rs+ra, r −0.002) and games played (0.06).

**Reading.** A repeatable ±1 win per franchise-year of credit that the neutral expected-wins target does not see is a sizeable lead. It could be (a) the target's park or schedule neutralisation being wrong for some parks, (b) value our credit pays that the team does not turn into runs, or (c) a real organisational effect. The ideas below attack each.

**Data discovered along the way (useful for later agents):** Retrosheet `gameinfo.csv` carries `oscorer` (official scorer), `temp`, `windspeed`, `winddir`, `sky`, `precip`, `daynight`, `attendance`. Scorer is nearly empty before 2008 and complete after. `biodata.zip` has `coaches0.csv` (id, year, team, role) and `managers0.csv` (id, tenure only, with no team), which is enough for coach-change studies and only partly for managers.

### 2. The ideas

Each one: (a) name and pitch; (b) definition and data; (c) mechanism; (d) conservation; (e) cheapest decisive test and refuter; (f) strongest case against and my reply; (g) testability.

#### R1. Ball in every park

(a) *Every ball put in play, replayed in all 30 parks.* A pull-hitting lefty is not helped by Fenway the same way a spray hitter is. Give each batter the park he would have faced on average given where and how hard he hits.

(b) For each batted ball with Savant `launch_speed`, `launch_angle`, `hc_x`, `hc_y` (2021-2025 files under `data/savant_pitch/`), estimate for each park the expected run value of that ball (a smooth league-wide fit of outcome on speed, angle and spray, with a park-by-spray term). Player park factor = his average over parks of his balls' values divided by the value in the park he actually hit it. The credit change is `actual run value minus park-neutral run value` per ball. The same for pitchers (balls allowed) and fielders (balls hit to them).

(c) The league park factor is an average over all hitters. A team built for its park (lefty pull power at a short porch, fly-ball pitchers at a deep park) gets more of the park's boost than the average. Today's neutralisation under-removes it for them and over-removes it for others. This would show up as exactly a franchise-persistent miss that shrinks when the park changes (finding 6).

(d) Pure re-basing. Run value stays inside each team's total; the neutralisation moves between a team's players (and between its hitters and its pitchers). Refit factors from the other 29 parks so a team's own games do not set its factor (as W18 required).

(e) Test A (team-level, needs only the existing table): does the franchise `res` shrink after a park move (move date from `ballparks0.csv`)? Test B (play-level): player-specific neutralisation reduces the correlation between a team's `res` and its leave-one-out park mean (0.25) toward 0, and the reduction is larger than a placebo that uses a random spray profile. **Refuted if** the correlation stays at 0.25 and the placebo does as well.

(f) *Against:* W17 found directional and component park factors add only +2 to +4 per mille over a good run factor, and park effects are small for most players. *Reply:* W17 split by handedness and component on league averages. Ball-level physics on the player's own spray distribution is a different, per-ball model. Still, concede that the whole effect may be tiny; I do not count it as new unless Test B beats the placebo. Only 2021-25 data (about 2,200 team-seasons not needed; about 150 team-seasons).

(g) **Medium.** Savant has only 2021-2025 in hand, so the team-level test has 150 team-seasons, and park changes in that window are few (TEX 2020, ATL 2017 are outside it).

#### R2. Weather as a moving park

(a) *The temperature and the wind are part of the park.* Coors in July and Wrigley with the wind out are different parks on different days.

(b) For every game 1998-2025 take `temp`, `windspeed`, `winddir`, `sky`, `daynight` and roof (from `precip`, `sky` and the park). Fit game total runs on park, month, temperature bands, wind component (out, in, cross), and day or night, with the park fixed effect. Per player, the neutralisation is the sum over his plate appearances of fitted weather effect (relative to his own park's average that day). Pitchers and fielders get the same from balls allowed or fielded.

(c) Park factors are season averages, but the games a team plays are scheduled, and teams in cold or hot cities (and in domes) differ. The schedule-neutral 30-team average does not cancel weather because home games are 50% of a team's games and are not randomly drawn. A team's April home games are colder.

(d) Context re-basing; each team's total moves between its players by the weather their plate appearances had. Team totals shift only by the net, which is the schedule effect we want.

(e) Fit on 1998-2014, test on 2015-2025 per the lab rule. Decisive: after weather neutralisation, does the franchise `res` shrink (franchise early-late r from 0.29 toward 0), and does the held-out run-prediction error per game fall? **Refuted if** held-out R² gain over park-plus-month alone is under 0.5% of game-run variance or `res` persistence is unchanged.

(f) *Against:* Weather effects on runs are real (temperature) but small after park (a few %), and W20 found travel and rest vanish under home-field control. *Reply:* W20 did not touch weather; the sizes are stated by literature `[memory]` at roughly 1% of runs per 10 °F (not checked here, so test it). It is cheap, so test it.

(g) **High.** Everything is in files on disk, one pass.

#### R3. Home-field fingerprint

(a) *Some teams are better at home than their park explains, and it repeats.* Fans, noise, last-at-bat, bullpen familiarity, a home-built lineup.

(b) For each team-season: home run margin minus road run margin in park-neutral terms (park-corrected with the other-teams-only factor, per W18). Persistence: franchise early-late and year-to-year correlations of the home-minus-road margin, with the park fixed effect removed. Components: home batting split and home pitching split.

(c) The home advantage is treated as a constant in credit. If some teams have a persistent extra edge, it is either a context (should be removed from each player's credit like a park) or a skill to a specific player set (a roster built for its park, R1). Either way our credit has the wrong split.

(d) If context: removed from the home-game credit of all the team's players, so team credited wins fall by that amount (this *does* change the team total; the target is the neutral team, so that is correct). If it is skill, no change.

(e) Cheapest: regress team `res` on the home-minus-road run margin (park fixed out). **Refuted if** the home split has no franchise persistence (early-late r under 0.1) or does not correlate with `res`.

(f) *Against:* Home-away splits are noisy (81 games each) and park-confounded. *Reply:* With 27 seasons and the park fixed effect the persistence test is not noisy; if persistence is zero the idea dies fast.

(g) **High.** Retrosheet only.

#### R4. The scorer's thumb

(a) *Did the official scorer give the hit or the error?* Borderline hit-or-error calls are made by one scorer per park, who may lean home.

(b) 2008-2025 (`oscorer` complete). For ground balls and soft line drives, the share called errors (the `roe` flag and fielder `e1..e9`) per scorer, with batter side, hit location code `loc` and, from 2021 on, Savant exit speed and angle controlled. Compare home-team versus visiting-team fielders within the same scorer; persistence of the scorer effect across years.

(c) The hit-versus-error line decides whether the pitcher or the batter, or the fielder, is credited. Our credit uses the scorer's label for some paths (`c_lw_roe`, `c_br_err` in `player_season.parquet`). A scorer who rules errors more often changes a park's apparent defence and the batter's result.

(d) A relabel, so it moves credit between batter, fielder and pitcher on the same play; team total is unchanged except where error plays carry different run values.

(e) Decisive: the scorer fixed effect on error rate, with the batted-ball covariates, has between-scorer variance above sampling noise (random-effects variance, permutation null by shuffling scorers within park-year), and persists year to year. **Refuted if** the between-scorer SD is within the permutation null.

(f) *Against:* Official scorers rarely change the batter's total in a way that matters, and errors are about 1.5% of balls in play. *Reply:* the cost is tiny per player; I list it because it is the one idea where the seam itself is a human judgement. Expect a small null.

(g) **High**, 2008+ only; the Savant controls are 2021+.

#### R5. Arrival lift

(a) *Some organisations make the players who join them better (or worse).* Pitchers who arrive in Tampa and change their pitch mix; hitters who move to a team with a different hitting plan.

(b) For every mover (traded or signed, stint boundary known from Retrosheet game-level teams, with at least 400 PA or 150 batters faced before and after), define `delta = (credited runs per opportunity after) - (credited runs per opportunity expected from his prior 3 seasons, aged by the league mean aging curve)`. Org lift for team `T` in season `s` = the leave-one-out mean of `delta` over movers into `T` in other seasons, shrunk toward 0 by the usual empirical Bayes weight. Prediction check: does the lift of `T` (built from other years) predict the `delta` of next year's movers into `T`, and `T`'s `res`?

(c) Credit currently treats a player's improvement as his own. If a franchise reliably improves arrivals (a pitching coach who adds spin, a hitting plan), the improvement belongs partly to the organisation. Non-player value, as the owner's manager question anticipated.

(d) **Out of the movers.** The org's share is removed from the arrivals' credit (the part of `delta` the org explains). It is named "organisation" and held separately, never added on top. The team total of credited wins, then, stays the same; the org credit sits beside it. The player-level consequence the owner cares about: a mover's credited value is not fully portable, and we would say by how much.

(e) Decisive: out-of-sample mover prediction (fit on movers 1998-2014, test on movers 2015-2025), with the control for regression to the mean being the prior-3-season rate, and a placebo that assigns each mover to a random team of the same season. **Refuted if** the lift's coefficient on next-year movers is within 0.05 of 0 (interval over teams) or equals the placebo.

(f) *Against:* Selection. Teams buy undervalued types, aging has team-specific drift, and park change pollutes `delta`. Famous organisational "fix" stories are visible survivors `[memory]`. *Reply:* use park-neutral credit, require the old and new rosters' parks to be handled, and demand that the lift generalise out of sample. If the effect is real it will be a few tenths of a win per team; if it is only selection it will vanish at held-out.

(g) **Medium.** Movers are plentiful (thousands), but the effect is small against noise: expect an underpowered null unless the true org effect exceeds about 0.5 runs per 600 PA.

#### R6. Coaching-staff change event study

(a) *Does the team's miss, or its pitchers' credited runs, jump when the pitching coach changes?*

(b) `coaches0.csv` gives (team, year, role, coach id). Define events: a new Pitching coach, a new 3B coach, a new Hitting coach, new Bullpen coach, in a given team-season. Outcome 1: change in the team's `res` and in its pitching component sum from year `s-1` to `s`. Outcome 2 (player level): the change in each *staying* pitcher's credited runs per batter faced, against his own prior trend. Use coach id across teams to follow a coach who moves (movers' coaches: "follows the coach" is the player-follows-value analog).

(c) A coach is a non-player contributor. If a pitching coach really improves pitchers' command, some of what we credit to the pitchers is the coach.

(d) Taken **out of the pitchers** (their staying-pitcher deltas), named as coach credit, never added.

(e) Decisive: the 'follows the coach' test. When a pitching coach moves from team A to team B, do B's returning pitchers move in the same direction that A's pitchers did when he arrived, relative to a random same-year coach change? **Refuted if** the coach-specific effect has no correlation across his two teams (r under 0.1, n of coach moves about 60 to 100 over 1998-2025).

(f) *Against:* Coach moves follow results and manager firings, so effects reverse by regression to the mean; and coaches' identities are entangled with the manager. *Reply:* the two-team coach-follows test uses the effect on team A to predict team B and is not tied to B's prior results; the regression to the mean is controlled with the staying players' own trend.

(g) **Medium-low.** About 60 to 100 coach moves. Likely underpowered; worth running because `coaches0` is already on disk and the owner asked about managers and staff.

#### R7. Protection and pitch-around

(a) *Hitters in front of a slugger get better pitches, and the slugger is the reason.* The reverse: with first base open, a pitcher works around a dangerous hitter and hands out walks that are not the batter's eye.

(b) From Retrosheet pitch strings (`pitches`) and lineup slots (`l1..l9`, `lp`): for each plate appearance, the quality of the next batter in the order (his prior-season wOBA from another year's data), and for the pitcher's choice, whether first base is open. Outcome: share of pitches in the strike zone proxies (strike calls plus swings in the first three pitches), walk rate and the intentional or non-intentional split. Fixed effects for batter and pitcher. 2023-25 Savant locations give the real zone share.

(c) The pitcher's incentive depends on who is next. Walks that come from pitching around are in the batter's credit as skill (eye); the protector's contribution is invisible.

(d) The walk value moves **from the batter walked to the batter behind him** (the protector), taking the excess walk run value out of the walked batter. Conserving, because the walk is one run-value event.

(e) Decisive: within pitcher-batter pairs, the walk rate with a strong next hitter (top tercile) against a weak next hitter, with base-state matched, and a placebo using the *previous* batter. **Refuted if** the effect is under 0.5 percentage points in walk rate (interval excluding 1 pp) or the placebo matches.

(f) *Against:* Published protection studies find a small or zero effect `[memory]`; the lab's N3 probe was underpowered. *Reply:* conceded as likely small; I include the pitch-around half (first base open) because it is a choice with a clear physical signature. Not a repeat of N3: that tested information leaking from teammates' PAs, this tests the pitcher's strategic response.

(g) **High**, all in Retrosheet. Probably small.

#### R8. Send-or-hold ledger (third-base coach)

(a) *Who decided the runner should go home?* Waving a runner is a coach's gamble, and the run (or the out at the plate) is booked to the runner.

(b) Retrosheet plays with a runner on second (or first on a double) and a hit to the outfield, with the runner's destination (home, third, out at home). For each event, the run-expectancy value of sending versus the alternative (hold at third with the same outs), estimated by the league rate of scoring for runners sent in the same situation (outs, hit type `hittype`, location `loc`, outfielder from `f7 f8 f9`). Coach value = sum of gains of sends minus holds that would have scored, grouped by 3B coach from `coaches0` (role `3B`).

(c) The send decision combines runner speed, outfielder arm, and coach risk-taking. Our runner credit (A7, A8) credits the whole advancement beyond expected to the runner at share 0.85. Some of it is the coach's decision.

(d) Coach credit is taken **out of the runner's** advancement credit. The play total is unchanged.

(e) Decisive: coach-level year-to-year reliability of "send rate above expected" and "outs at home per send above expected", with runner speed (sprint speed, or stolen-base proxies) and outfielder identity held fixed; does a coach's rate follow him to a new team (r over 0.3)? **Refuted if** the coach-level rate has reliability under 0.2 or does not follow the coach.

(f) *Against:* Runner credit already follows the runner (A7, A8), so most of the send rate is roster; coach identity data is year-level, not game-level, and a staff may have multiple coaches. *Reply:* this is why the test conditions on runner and outfielder and demands the coach-moves-team check; if it fails, the share is zero.

(g) **Medium.** Needs the 3B coach by team-season (only one coach holds that role per year in `coaches0`); ok.

#### R9. Substitution gain (manager moves)

(a) *Manager WAR from in-game substitutions:* pinch hitters, pinch runners, defensive replacements, pitching changes, against what the original player would have produced in that spot.

(b) For each substitution (Retrosheet lineup change flags `l1..l9`, fielding changes `f2..f9`, pitcher change within game), gain = the replacement's expected value in that plate-appearance (his season-neutral rate against that pitcher's hand) minus the replaced player's expected value (same), with expected values from other seasons (avoid own-game leakage). Manager's selection gain = sum. The realised result is luck and stays with the player.

(c) The player gets credit for the platoon edge or the matchup his manager chose for him. That choice is the manager's.

(d) Only the **selection part of the replacement's value** (the expected-minus-expected difference) is moved from the replacement to a manager line; the realised outcome stays with the player. Total unchanged.

(e) Decisive: reliability of a manager's selection gain per 100 substitutions, year to year and across teams (managers are linked to teams by tenure in `managers0.csv` plus `gameinfo` team-seasons; for manager changes use the team-season where the coach file or season boundary fits, mark the ones I cannot resolve), and whether the gain follows the manager (needs manager-team identification: **a gap**, see Threats). **Refuted if** reliability is under 0.2 or the gain does not follow a moved manager.

(f) *Against:* The ledger (S13) found that per-decision grades "mostly measure the roster". *Reply:* here the grade is an expected-minus-expected selection, so the roster enters only through bench quality; control it with the same-year bench quality. Probably small.

(g) **Low-medium**: Retrosheet has no manager-per-game field in what is on disk. Needs the MLB Stats API game feeds, which this lab has not downloaded.

#### R10. Style-pricing audit

(a) *Do contact-heavy and power-heavy teams get priced the same?* The "contact over power" philosophy.

(b) Team style vectors: K%, BB%, HR/PA, GB%, SB attempt rate, ISO, from Retrosheet by team-season. Regress `res` on style with the leave-one-out franchise mean to guard against persistence. Also compute each team's own-team linear weights (an event's run value is higher on a team with more baserunners, which the stacking in BaseRuns captures and a fixed league weight does not).

(c) If events are priced at league-average weights but a team's real worth of a single depends on its teammates, the credited total and the BaseRuns target will diverge in a way that tracks style. That is mostly a **target-versus-credit arithmetic artifact**; it points to value being team-contextual rather than missing.

(d) No credit moves among players unless a Shapley-style split of the team-specific surplus is made; T9 found player interaction small (0.005 to 0.010 runs per PA).

(e) Decisive: R² of `res` on style, held out 2015-25; **refuted if** held-out R² under 3% (bootstrap over team-seasons) or only the HR/PA term appears.

(f) *Against:* T9 and N13 already found interactions tiny; this is likely nothing but arithmetic. *Reply:* conceded; I rank it low but it is a ten-minute regression and rules out the lazy explanation for the miss.

(g) **High**, trivial, low expected value.

#### R11. Debut novelty premium (bold; probably small)

(a) *A new face is harder to hit.* Hitters and pitchers show up in the majors and nobody has a book on them for a few weeks.

(b) For every player's first 100 PA (or 300 pitches thrown) in the majors, 1998-2025 (debut date from `allplayers`/`biodata`), rate relative to his own next 400 PA or 1,200 pitches, controlling for age and for having been called up after a hot stretch (use the prior-two-month minor league-neutral rate unavailable here, so use only the debuts of players who played under 20 MLB games the year before). Report the premium in runs per 600 PA.

(c) If hitters or pitchers who are new to the league beat their true level because nobody has scouted them, WAR credits it as skill; a "neutral" WAR would treat the novelty as a context like a first look at a new park.

(d) The premium is **taken out of the debutant's credit** and given back to nobody: it is a context. Strictly this breaks "credit moves" (conservation) unless paired with the teams that faced the debutant (their hitters did worse against the unscouted pitcher, so their credit rises by the same amount). I pair the two so conservation holds.

(e) Decisive: first-100 PA wOBA minus the next 400 PA wOBA (own-career next stretch) averaged over about 2,000 debuts, compared against the same measure for midseason *returns from injury* (no novelty), a placebo. **Refuted if** the premium is under 1 point of wOBA with the placebo equal.

(f) *Against:* Debutants are selected on being hot (survivorship), and the right control is hard. *Reply:* using the next 400 PA of the *same* player removes ability but not selection; the injured-return placebo only partly does. Mark inconclusive if the premium matches the placebo.

(g) **Medium.** Easy to compute, hard to interpret.

### 3. Ranking by testability-weighted value

Scored 1 to 5: value if true (V), probability true (P), testability now (T); score = V × P × T.

| rank | id | V | P | T | score | note |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | R3 home-field fingerprint | 3 | 3 | 5 | 45 | one Retrosheet pass, also splits park from team |
| 2 | R2 weather as a moving park | 3 | 3 | 5 | 45 | all columns on disk |
| 3 | R5 arrival lift (with R6 inside) | 5 | 2 | 3 | 30 | biggest if true (portability, org and coach credit) |
| 4 | R1 ball in every park | 4 | 2 | 3 | 24 | 2021-25 only |
| 5 | R7 protection and pitch-around | 2 | 2 | 5 | 20 | cheap, probably small |
| 6 | R8 send-or-hold ledger | 3 | 2 | 3 | 18 | coach identity is the weak link |
| 7 | R4 scorer's thumb | 1 | 3 | 5 | 15 | measurement seam; small |
| 8 | R11 debut novelty | 2 | 2 | 3 | 12 | selection hard to control |
| 9 | R10 style audit | 1 | 2 | 5 | 10 | likely artifact; do as a 10-minute rule-out |
| 10 | R6 coach event study alone | 3 | 1 | 2 | 6 | underpowered unless folded into R5 |
| 11 | R9 substitution gain | 3 | 1 | 1 | 3 | no per-game manager id on disk |

**Test first:** R3, R2, R5 (with R6 as its coach arm), R1.

### 4. Protocols for the top four

All runs: one core, `nice -n 19`, under 3 GB, seeds fixed, fit 1998-2014 and test 2015-2025 (2020 flagged) unless noted. Team-level target for every test: `res` (the gapE residual after the run-difference slope), computed from `agents/outliers/scratch/teams.parquet` or rebuilt from `agents/war-v2/` once the outliers agent finishes. Bootstrap intervals are over team-seasons (2,000 draws, seed 7).

**Protocol 1: home-field fingerprint (R3).**
1. For each team-season build park-neutral home and road run margins: home runs scored and allowed per game, road runs scored and allowed per game, each divided by the factor of the park computed from the other 29 teams' games only (W18).
2. `hfa = home margin − road margin` per team-season.
3. Persistence: year-to-year r of `hfa`, and franchise early (1998-2011) versus late (2012-2025). Also by park: does `hfa` follow the *park* or the *team* when a team moves parks (17 moved franchises)? Compare the leave-one-out park mean and the leave-one-out team mean as predictors, with both in one regression.
4. Link to the miss: regress `res` on `hfa`; report the slope in wins per run with the bootstrap interval; report the share of the franchise-persistent part of `res` that `hfa` explains (compare the early-late correlation of `res` before and after subtracting the fitted part).
5. Placebo: shuffle `hfa` across teams within season 1,000 times.
6. Writes `results/hfa_teams.csv`, `results/hfa_summary.json`. **Verdict rules:** supported if `hfa` has year-to-year r over 0.15 after park fixed effect AND explains over 15% of the franchise-persistent `res` variance; refuted if either fails.

**Protocol 2: weather as a moving park (R2).**
1. Load `gameinfo.csv` (regular season, 1998-2025): `gid, season, hometeam, site, temp, windspeed, winddir, sky, precip, daynight`, and total runs (`vruns + hruns`). Treat `temp` of 0 as missing. Roof state is unknown; mark domed parks (a list written in the script) as weather-free.
2. Fit on 1998-2014: log total runs on site, month, temperature bands (5 °F), wind out/in/cross × speed bands, day/night. Use plain least squares with site fixed effects (numpy `lstsq` on sparse design; sort sites).
3. Test on 2015-2025: R² gain over site+month alone, and the calibration of the predicted weather shift by decile.
4. Team level: for each team-season compute the average predicted weather shift of its home games *minus* the same for its road games. Recompute `res` after crediting players' batting and pitching by the weather shift of their own plate appearances (use the player-season exposure; the sign: remove it from credit). Report the change in franchise early-late r of `res` and in the SD of `res`.
5. **Verdict rules:** supported if the held-out R² gain exceeds 0.5% of game-run variance AND the SD of `res` falls with an interval excluding 0; refuted otherwise. Outputs: `results/weather_fit.json`, `results/res_after_weather.csv`.

**Protocol 3: arrival lift (R5) with the coach arm (R6).**
1. Build mover table from Retrosheet game-level teams: every player with stints on two teams in consecutive seasons (or trades within a season), with at least 400 PA (or 150 batters faced) before and after. Use only credit earned *with each team* (owner rule on traded players).
2. Outcome `delta` = credited runs per 600 PA (batters) or per 150 BF (pitchers) in the new stint, minus the prediction from his prior three seasons (regressed toward the league mean by that player type's year-to-year reliability, with the league aging curve from the same data). State the stability assumption: this treats the prior rate as the new team's baseline and so rewards stable components.
3. Org lift `L_T,s` = shrunk mean of `delta` over movers into team `T` in *other* seasons. Fit on movers 1998-2014, test on movers 2015-2025: slope of `delta` on `L`; placebo with movers randomly reassigned to teams of the same season (1,000 draws).
4. Coach arm: using `coaches0.csv`, for each coach who held the Pitching role on two different teams, compute the staying pitchers' `delta` after he arrived at each; correlate the two teams' values (n of coach moves is the ceiling; report it). Same for the 3B and Hitting roles.
5. Link: correlate `L_T` with the franchise `res`.
6. **Verdict rules:** supported if the held-out slope's bootstrap interval excludes 0 and exceeds the placebo's 97.5th percentile; coach arm supported if the two-team correlation is over 0.3 with n over 40; otherwise inconclusive or refuted. Write the share of mover `delta` variance explained. Outputs: `results/movers.csv`, `results/arrival_lift.json`.

**Protocol 4: ball in every park (R1).**
1. Load `data/savant_pitch/2021.parquet` to `2025.parquet` (those that exist): batted balls with `launch_speed`, `launch_angle`, `hc_x`, `hc_y`, `events`, `delta_run_exp`, `home_team`, `batter`, `pitcher`. Convert spray to an angle from `hc_x, hc_y`.
2. Fit, by park, a smooth outcome model: run value as a function of speed, angle and spray (cell means on a 3-D grid with smoothing, leave one season out; no sklearn). Park `p`'s value of a ball `b` = `V_p(b)`.
3. For each batter-season: park-neutral value of his balls = mean over parks of `V_p(b)`; actual-park value = `V_{park(b)}(b)`; his player-specific park effect = difference. Same for pitchers and for team totals.
4. Team level: the team's sum of player-specific park effects versus the league-factor effect it already receives; correlate with `res` (150 team-seasons, flag the small n); placebo: replace each batter's spray with a shuffled spray from the same team.
5. Play level: do player-specific effects repeat year to year (r over 0.3 required) and follow a mover (a batter who moves keeps the same spray, so the effect should change by park only).
6. **Verdict rules:** supported if the repeatability is over 0.3 AND the team-level correlation with `res` beats the placebo; refuted otherwise; inconclusive if the interval on the team-level correlation covers both. Outputs: `results/ball_park_values.parquet` (scratch), `results/ballpark_summary.json`.

## Threats

- **The team table is another agent's scratch.** The `gapE` figures come from `outliers/scratch/teams.parquet` while that agent is still working. I did not rebuild the credit or check its definition of `pred` and `N2x` beyond the column names (`gapE = N2x − pred`, confirmed on the top rows). Re-run on its final table.
- **Park and team are confounded.** One home park per franchise per season in my site assignment; I used the modal site. Mid-season park changes and neutral-site games (London, Mexico City, Tokyo) would be mislabelled.
- **Regression to the mean.** Persistence r 0.30 could hide stable, unmodelled team traits that are real (good), or a stable error in the target or in our park factors (not value). The tests above are built to tell those two apart, but I have not run them.
- **The `res` residual is relative to a fitted slope on run differential** which absorbs part of the over-spread (W11). If the over-spread is itself the target's fault, `res` is partly a fitted artifact.
- **Multiple comparisons.** I ran four exploratory queries and quote their numbers as leads only, not as tests; no variant was tuned. Every idea above is a hypothesis; testing 11 of them needs a correction (Holm over the family).
- **Coaches and managers.** `coaches0.csv` has team-year role rows and `managers0.csv` has tenure dates only. Without per-game manager data the manager ideas (R9) cannot be tested from what is on disk. Coaches are listed by year, so within-year changes are not visible.
- **No literature was checked.** Every statement about published findings is `[memory]` (protection studies, weather effects, scorer bias).
- **Savant coverage.** R1 needs 2021-2025 balls in play with spray coordinates; only 150 team-seasons.

## Next

1. Run Protocols 1 and 2 (an hour of work each); they decide whether the franchise-persistent miss is park, weather or home-edge neutralisation. If R3 or R2 explains the miss, the next question is where the neutralised credit lands per player.
2. Run Protocol 3 for the first out-of-sample answer on organisation and coaching credit, which is the biggest lever if true.
3. Run the 10-minute style regression (R10) to rule out the arithmetic explanation.
4. Get a per-game manager id (MLB Stats API game feeds, one request per 3.5 seconds with the required header, a decision for the lead) if the owner wants manager credit tested; nothing in R9 is testable without it.
5. Re-run Section 1 on the final outliers and residual-team tables and on war-v2's per-team accounting once they exist, and add the residual-player view to see whether the franchise-persistent residual sits on a few players or is spread out.
