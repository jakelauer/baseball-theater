# Round-3 ideation, lens: social and strategic effects

## Summary (max 250 words; the lead reads this first)

Fourteen ideas about value a player creates, or is wrongly handed, because of what **other people choose to do**. None repeats the ledger. Eleven got a tiny probe (`probes.py`). Probes are looks, not tests.

What the probes showed:

- **Biggest misassignment found: the intentional walk.** The same hitter batting 8th in front of the pitcher instead of 7th gets +1.75 intentional walks per 100 PA (1.57 to 1.95) and no extra unintentional walks. That is up to about 3 runs a season of credit created by who bats behind him. The pitcher is debited for a walk his manager ordered.
- **Holding runners buys double plays.** Right-handers who allow the fewest steal attempts turn 37.6% of double-play grounders, those who allow the most 33.4%. About 1 run a season, five times the steal-deterrence value the lab found.
- **Pitchers throw harder to better hitters**: +0.19 and +0.20 mph per +.100 wOBA (2025, 2024), and "mph drawn" is a hitter trait (odd/even r 0.55, 0.59). A new revealed-respect stat; under 1 run.
- **Infield-in is a trade nobody books**: +3 points of hit rate on grounders, −0.17 runs scored per grounder. The runner on third is debited for the defence's choice.
- Small but real: a starter's hand hands his relievers +7 to 10 points of platoon edge; opponents rest 0.09 regulars against aces.
- **Nulls**: lineup protection (zone rate), retaliation plunkings, home-scorer bias, sign relay from second on batting results.

Untested and potentially largest: a **third-base coach line** (non-player value taken out of runners).

## Verdict table

Status is at **probe level only** unless it says "proposed".

| Idea | Status | One-line evidence |
| --- | --- | --- |
| SOC1 Whose walk is it? (intentional walks; the 8-hole gift) | supported at probe level | Same hitter 8th vs 7th before the pitcher: IBB +0.0175/PA (0.0157, 0.0195); unintentional walks +0.0007 (−0.0033, +0.0049); 269 batter-seasons |
| SOC2 The short lead (holding runners buys double plays) | supported at probe level, confounds open | DP per grounder 0.376 → 0.334 across attempt-rate quartiles (RHP, 162 pitcher-seasons); r −0.17 (RHP), −0.11 (LHP) |
| SOC3 Third-base coach line | proposed | Not probed (needs runner destinations) |
| SOC4 Reach-back: mph a hitter draws | supported as a stat at probe level; tiny as value | +0.189 mph per +.100 wOBA (0.163, 0.214) in 2025; +0.204 (0.179, 0.228) in 2024; hitter trait odd/even r 0.55, 0.59 |
| SOC5 Infield-in exchange | supported at probe level, small | Grounders, runner on third, under 2 outs: hit rate 0.287 close-and-late vs 0.260 in blowouts; no such gap without a runner on third; diff-in-diff +0.030 |
| SOC6 Tandem dividend (starter's hand sets the lineup his relievers face) | supported at probe level, small | Relievers of the opposite hand to their starter hold the platoon edge 7 points more often (10 in their first six batters) |
| SOC7 The ace tax (opponents rest regulars) | supported at probe level, small | 0.087 fewer regulars started against top-20% starters than bottom-20% (0.061, 0.115); about 0.6 runs a season |
| SOC8 The pitch the runner picked (steal blame by pitch thrown) | proposed | Not probed |
| SOC9 Pressing against a lockdown bullpen | proposed | Not probed |
| SOC10 The man on second (sign relay; PitchCom as the experiment) | refuted for batting at probe level; a small cross-up effect | Batting value with a runner on second vs first: no change at 2022; wild pitches + passed balls with a runner on second fell 0.0065 per event vs 0.0032 with a runner on first |
| SOC11 Lineup protection through pitch selection | refuted at probe level (one season) | Zone rate per +.050 wOBA on deck: +0.0007 (−0.0018, +0.0033); walks −0.0018 (−0.0048, +0.0010) |
| SOC12 Non-aggression in lopsided games | inconclusive (selection swamps it) | Team down 6+: walks 7.2% vs 8.5% in close games, but value residual has the wrong sign for the theory |
| SOC13 Retaliation tax | refuted at probe level | +0.39 hit batters per 1,000 PA after "our pitcher hit them first" (SE 0.13), about 9 a year league-wide, against +1.5 for plain wildness |
| SOC14 The scorer's hand (hit or error as a social choice) | refuted for home bias; weak park trait | Error share of reaches on grounders: home 0.0903, visitor 0.0902 (2016-25); park share year-to-year r 0.20 |

## Details

**How to read this.** Each idea has: (a) pitch, (b) definition, (c) mechanism, (d) conservation, (e) cheapest test and what refutes it, (f) the case against, (g) testability. Probes ran on the prior study's events tables and the 2024 and 2025 Savant pitch files. They used one specification each (the scorer probe's park threshold was changed once, from 3,000 to 1,500 grounders, because the first returned no rows). Eleven probes means eleven chances for a false positive; nothing here was tuned, and nothing here is a test to the lab's standard. "Value" in probes uses round linear weights (single 0.47, double 0.77, triple 1.04, homer 1.40, walk 0.31, hit batter 0.34, out −0.27) [memory]. Intervals are bootstrap over batter-seasons, hitters or pitchers where stated, otherwise over rows (too narrow; a look only).

### SOC1. Whose walk is it?

- **(a)** An intentional walk is the other manager's decision. The hitter did not draw it and the pitcher did not give it.
- **(b)** For each intentional walk (`iw`), compute three numbers in the base-out state: V_walk (run value of the walk), V_self (the hitter's own expected value per PA in that state, from his other PAs that season), V_league (league average PA). Split the event: the hitter keeps V_self − V_league (what he would have done); the remainder V_walk − V_self is the **opposing manager's** result, positive or negative. On the defence side the pitcher is charged V_self − V_league (the hitter he was spared or denied) and the manager line takes the rest. Retrosheet 1998-2025.
- **(c)** An intentional walk says two things: respect for this hitter and contempt for the next one. The second part is not his. Probe: the same hitter in the same season, batting 8th in front of the pitcher against batting 7th (pitcher-bats-ninth games, 2005-2021 without 2020, 60+ PA in each slot, 269 batter-seasons): intentional walks +0.0175 per PA (0.0157, 0.0195) from a base of 0.0047; unintentional walks +0.0007 (−0.0033, +0.0049); strikeouts −0.0065 (−0.0127, −0.0002); linear-weight value +0.013 runs per PA (0.006, 0.020). Over 500 PA that is about 9 extra intentional walks and up to about 3 runs of credit above his average PA, made entirely by the hitter behind him. For the other extreme, a great hitter's V_self is close to V_walk in the states where he is walked, so he keeps nearly all of it. The lab already found each intentional walk costs the defence 0.13 to 0.20 runs (S13); that cost currently lands on the pitcher.
- **(d)** Conserving. Batting side: hitter's credit falls by V_walk − V_self; that amount goes to a named non-player line (opposing manager's gift). It does **not** go to the next hitter: he is not rewarded for being weak. Defence side: the same amount moves from the pitcher to his manager. Team totals including the manager line are unchanged; team totals of players only change, and that difference is the manager value the owner asked about.
- **(e)** Play-level, same games: (1) V_self must predict what walked hitters do in the same state when pitched to (calibration slope near 1 on 1998-2014 fit, 2015-2025 test). (2) Portability: a hitter's intentional-walk credit should not change when only the man behind him changes. Test with the designated hitter arriving in the NL in 2022: former 8-hole hitters' old-rule credit should drop, new-rule credit should not. **Refuted if** the new split changes fewer than about 1 run for any hitter-season outside the 8-hole group, or if V_self is so noisy that the split moves credit at random (reliability of the moved amount below 0.3).
- **(f) Against.** "A walk is a walk; the runs happened." True, and they stay on the team. FanGraphs already drops intentional walks from wOBA [memory], so half of this is not new. And V_self needs the hitter's "true" level, which smuggles in a projection for a reflective stat. **Rebuttal:** dropping the event (the FanGraphs way) leaks the runs; this books them. V_self uses only his own same-season results, which is reflective. **Concession:** for stars the change is near zero; the idea matters for bottom-of-order NL hitters before 2022 and for pitchers on teams with walk-happy managers.
- **(g)** High. Retrosheet only, flag exists, 28 seasons, a rule change as a natural experiment.

### SOC2. The short lead

- **(a)** A pitcher who pins runners to first does not just stop steals. He gets the double play.
- **(b)** Pitcher hold trait H = steal attempts of second per PA with a runner on first and second open, relative to the runners' own attempt rates (fit on other seasons). Outcomes with a runner on first, by H: double plays per ground ball under two outs; first-to-third on singles; scoring from first on doubles; force outs at second. Retrosheet 1998-2025; Savant 2023-2025 adds grounder speed and direction, and the public lead-distance leaderboard as an independent measure.
- **(c)** The lab found steal deterrence is real as a trait and nearly worthless as value, because a steal attempt is close to break-even (A17). But a shorter lead and a later break also cost the runner half a step on every ball in play, and a runner moving on the pitch kills the double play. Probe (2010-2025 without 2020, pitcher-seasons with 120+ opportunities and 40+ double-play grounders): right-handers in the lowest attempt quartile (3.6% attempts) turned 37.6% of those grounders into double plays; highest quartile (13.6%) 33.4%; r −0.17 over 162 pitcher-seasons. Left-handers 39.4% vs 37.3%, r −0.11, 75 pitcher-seasons. At about 60 such grounders a season and roughly 0.4 runs per double play over a single out [memory], four points is about 1 run a season between the extremes. That is five to ten times the steal value.
- **(d)** Conserving. Today a double play is split among pitcher (contact), fielders (conversion) and the batter's speed (A9). The hold share comes out of the **fielders' conversion credit** on those plays (the pivot looked better because the runner was late) and out of the opposing runner's advancement debit. Nothing is added.
- **(e)** Play-level with independent measurement: on 2023-2025 grounders, model double-play probability from exit speed, direction, batter sprint speed, runner sprint speed and whether the runner was going. Then add the pitcher's H measured in *other* seasons. **Refuted if** the H coefficient's interval covers zero once "runner going" and ball quality are in, or if H only matters through the runner-going flag (then it is steal deterrence already counted). Second check: Savant lead distance against the pitcher should carry the effect.
- **(f) Against.** Pitchers who are run on are slow to the plate, and slow-to-the-plate pitchers may also be fly-ball or soft-grounder types; the probe has no ball-quality control. Teams also run more against pitchers with bad infields behind them? Unlikely but unchecked. And the lab refuted two nearby ideas: the hole maker (X7) and the double-play breaker (X8). **Rebuttal:** X8 asked whether the *runner* has a break-up skill (no); this asks whether the *pitcher* controls the runner's start, which the lab already showed he does (85 to 90% of attempts). X7 was about hits, not outs. **Concession:** half the probe gap could be confounding.
- **(g)** High. Retrosheet for 28 seasons, Savant for the physical check.

### SOC3. The third-base coach line

- **(a)** When a runner is thrown out at home, or held at third with the throw nowhere near, the man who decided was wearing a windbreaker.
- **(b)** Send decisions: runner on second and a single; runner on first and a double; runner on third and a fly ball. Outcomes: scored, held, out at home (Retrosheet runner destinations `br*_post`, `run*`, and out codes). For each team-season, send rate and out rate after removing the runner (his own rate across all his teams and seasons), outs, the fielder who fielded it (`firstf`, `loc`) and that fielder's arm (A16). Coach value = runs against the league's send-and-out mix for the same chances. Coach identities: MLB Stats API game feeds list coaches for recent seasons; before that, treat the team-season as the unit.
- **(c)** A send is a two-person decision with a public signal. The lab credits runner advancement to the runner at about 0.85 (A8). If the team effect on send rate, with the runner held fixed, is large, part of that 0.85 is a coach's. Break-even on a send with two outs is far below the success rate teams actually run at, so most coaches are too careful [memory: *The Book* and later public work; unverified size]. An aggressive, accurate coach could be worth a few runs a team-season, which would make him bigger than any single finding in the ledger's section 4.
- **(d)** Conserving. The coach's share comes **out of the runners** (and the 0.15 the batter keeps). It is named non-player value, like a manager's. Player totals fall or rise by the same amount.
- **(e)** Follows-the-player, with the stability assumption stated: runners who change teams between seasons. Does a runner's send rate move toward his new team's rate (coach) or stay with him (runner)? Use what he actually did in each full stint, no carried rates on the outcome side. The assumption: a runner's speed and judgment are the same before and after the move; ageing biases toward "coach" if movers are older, so compare with same-age stayers. **Refuted if** team-season effects on send rate, runner fixed, have year-to-year correlation under 0.2 when the coach stays, or do not drop when the coach changes. Play-level check on 2023-2025: with sprint speed and the outfielder's measured arm in the model, is there team variance left?
- **(f) Against.** The runner reads the ball before the coach can; on a single with a runner on second and two outs he runs on contact and the coach is decoration. Team effects could be park (deep alleys, turf) or the hitters' ball quality (the lab found runner credit correlates 0.21 with his hitters' contact, A7). **Rebuttal:** park and ball quality can be modelled; the coach-change contrast inside one park is clean. **Concession:** this may come out as park plus noise. Probably the highest variance idea on the list.
- **(g)** Medium-high. Retrosheet has every send; coach names need a small Stats API pull (allowed hosts, polite rate) or the team-season fallback.

### SOC4. Reach-back: the mph a hitter draws

- **(a)** Pitchers find something extra for the hitters they fear. We can read the fear off the radar gun.
- **(b)** For every four-seam fastball: release speed, minus the league effect of count and of a runner in scoring position, minus the pitcher's own mean in that same game and inning. A hitter's Reach-back = the mean of that over the four-seamers he saw. Savant pitch files.
- **(c)** Effort is a choice. Probe: +0.189 mph per +.100 of hitter wOBA (0.163, 0.214; bootstrap over pitchers) in 2025 and +0.204 (0.179, 0.228) in 2024. Strong hitters draw +0.03 to +0.045 mph against the pitcher's own inning; weak ones −0.02. As a hitter trait it repeats: odd/even-game r 0.55 (2025, 276 hitters), 0.59 (2024, 284); SD across hitters 0.065 mph. In runs it is tiny: at roughly 0.007 runs per PA per mph [memory, rough], the top hitters face about 0.5 runs a season of extra velocity. Its use is as a **revealed-respect stat** and as a context term: every good hitter faces a slightly better version of every pitcher than the schedule adjustment assumes.
- **(d)** If used in WAR at all: zero-sum context between hitter and pitcher. The hitter gets back what the extra effort cost him; the pitcher's "average" is recentred. Nothing added. If the extra effort has a cost in later innings or games, the lab's nulls on fatigue (X3, X11) say it is not measurable.
- **(e)** Play-level, same games: add spin and extension (effort shows in all three) and pitch choice; check the hitter trait against things pitchers could know beforehand (last season's slugging), not this season's results, to rule out reverse causation ("hitters who happen to see slow fastballs hit better", which would give the same slope). **Refuted as respect if** the slope disappears when hitter quality is measured from the prior season, or if it is fully explained by batter side and height (release measurement artefacts).
- **(f) Against.** Reverse causation is a serious rival: within an inning, hitters who get the slower fastballs do better, and season wOBA includes those PAs. Also 0.03 mph is nothing. **Rebuttal:** each hitter sees about 900 four-seamers; removing one inning's results barely moves his season wOBA, and a trait reliability of 0.55 is hard to get from that channel. The prior-season check settles it. **Concession:** this is a stat for the fan page, not a WAR term.
- **(g)** High. Two complete Savant seasons in hand, more arriving.

### SOC5. The infield-in exchange

- **(a)** With the winning run on third the infield creeps in. The batter gets a cheap single more often and the runner gets nailed to the bag. Neither earned it.
- **(b)** Flag "infield-in likely" states: runner on third, under two outs, late and close (later: Savant's `if_fielding_alignment` = Strategic where present, as the measured flag). On grounders in those states compare hit rate and runner-scores rate against the same base-out state when the run does not matter. The exchange rate is the defence's trade: hits given per run prevented.
- **(c)** Probe (2010-2025 grounders, under two outs): with a runner on third, hit rate 0.287 in the 7th or later within one run (5,140 grounders) against 0.260 at a margin of four or more (9,725); without a runner on third the same contrast is 0.2405 vs 0.237. Difference in differences +0.030 (the runner-on-third leg alone +0.018 to +0.048). Runs scored on the play per grounder: 0.60 close-and-late vs 0.77 in blowouts. So the defence buys about 0.17 runs per grounder at a price of 3 points of batting average. The lab's runner credit debits the man on third for "advancing less than usual"; the batter is credited with a single the alignment gave him.
- **(d)** Conserving, inside the play: the batter's hit bonus and the runner's hold debit are netted against a state-and-alignment baseline. What is left is the defence's choice, which belongs to the fielding side's manager line (non-player), not to the third baseman who happened to be standing in.
- **(e)** Play-level with the measured flag (Savant 2023-2025 alignment): runner credit on third should not correlate with the share of his chances that came with the infield in; today it should (negatively). **Refuted if** that correlation is already zero under the lab's 0.85 rule, or if total credit moved is under 0.3 runs for every player-season.
- **(f) Against.** Tiny: about 340 such grounders a year in the whole league. A regular sees three. **Concession:** as a WAR term it is negligible. It is listed because it is a clean, signed bias in the runner credit the owner cares about, and because the same logic (credit a defensive choice to nobody on the field) recurs in SOC1 and SOC3.
- **(g)** High for the Retrosheet proxy, medium for the measured alignment (three seasons; "Strategic" is a coarse flag).

### SOC6. The tandem dividend

- **(a)** A left-handed starter makes the other manager stack right-handed bats. Then a right-handed reliever walks in and eats.
- **(b)** For each reliever PA, platoon edge = batter and pitcher same hand (switch hitters never give it). Compare relievers of the opposite hand to their starter with relievers of the same hand, within reliever. Retrosheet.
- **(c)** Probe: opposite-hand relievers hold the edge 7 points more often (2010-19: right-handers 0.617 vs 0.547, left-handers 0.436 vs 0.369; 2020-25: 0.625 vs 0.549 and 0.397 vs 0.327). In the reliever's first six batters the gap is 8 to 10 points. At roughly 0.02 runs per PA for the platoon edge [memory], and about 400 reliever PAs behind a full-time starter, that is about 0.6 runs a season, created by the starter's hand and credited to his relievers. Raw run values were also better (−0.0001 to −0.006 per PA) but are not adjusted for reliever quality.
- **(d)** Conserving: moves from the relievers to the starter, or, more honestly, to the manager who paired them. It is a lineup-forcing effect, the mirror of N15 (which treats neighbours as context for hitters). No overlap: N15 is about hitters' neighbours; this is about pitchers' predecessors.
- **(e)** Follows-the-player inside a season: the same reliever, results after opposite-hand starters against after same-hand starters, using what he actually did in each set of games (no carried rates). Openers (2018 on) are the designed experiment: the "bulk" pitcher after an opposite-hand opener. **Refuted if** the within-reliever run difference is under 0.001 runs per PA, or under the platoon arithmetic's prediction by half.
- **(f) Against.** Handedness is the pitcher's own value (the lab ruled this for hitters, W21); the starter did nothing but be left-handed. And managers already know this, so it is manager value. **Concession on both.** It belongs on a manager or roster-construction line, at well under a run a pitcher.
- **(g)** High.

### SOC7. The ace tax

- **(a)** Managers pick the day their regulars rest. They pick the day the ace is throwing.
- **(b)** For each game, count how many of the batting team's nine most-used hitters started, and the lineup's mean season value per PA, relative to that team's usual against starters of that hand. Compare by the opposing starter's season quality. Retrosheet lineups.
- **(c)** Probe (2010-2025 without 2020; starters with 300+ batters faced): against the best fifth of starters teams start 0.087 fewer regulars than against the worst fifth (0.061, 0.115), and lineup quality is lower by 0.0005 runs per PA (0.0003, 0.0007). The effect is larger against left-handed aces (−0.09 vs +0.05). That is about 0.02 runs a start, 0.6 runs a season, of the ace's line earned against a softer lineup. It agrees with the lab's finding that opponent adjustments are under a run (W19), and explains part of why they are not zero. The cross-game piece is the interesting one: the rested regular plays tomorrow at full strength against the ace's team-mate.
- **(d)** Conserving: a context correction between the ace and the hitters he faced (already available through opponent adjustment). The rest-day benefit, if any, would come out of the regular's next-game credit and go nowhere on the ace's team, so it is a pure context term.
- **(e)** Play-level: none needed; it is a lineup fact. Cross-game: do rested regulars hit better the next day than expected? The lab's rest nulls (W20) predict no. **Refuted as value if** the next-day effect is null, leaving only the 0.6-run context already covered by an opponent adjustment.
- **(f) Against.** Already counted wherever opponent quality is adjusted; too small to matter. **Concession.** Kept as a fan stat ("who do managers duck?") and as an honest measure of respect that needs no results: lineup cards.
- **(g)** High.

### SOC8. The pitch the runner picked

- **(a)** A catcher cannot throw out a runner who ran on a curveball in the dirt. The runner chose that pitch, or the pitcher did.
- **(b)** In Savant pitch data, find steals inside a PA (a runner id leaves `on_1b` and appears in `on_2b` between consecutive pitches, or leaves on a caught stealing). Tag the pitch: type, speed, location, time to plate proxy (release speed and extension). Runner's "read" = share of his attempts on slow or low pitches, beyond what that pitcher throws in that count. Catcher's steal credit = result against expectation given the pitch he was handed.
- **(c)** The pitcher-catcher split of steals is the ledger's most unsettled seam (A11: catcher share 0.35 to 0.75 depending on the method). A third party is missing from the split: pitch selection. Runners guess breaking-ball counts; pitchers answer with fastballs (the lab measured that, S17). A catcher who works with breaking-ball pitchers is debited for throws nobody could make.
- **(d)** Conserving: moves steal credit among runner, pitcher and catcher only. The pitcher takes the debit for pitch type and time to plate; the catcher keeps exchange and arm.
- **(e)** Play-level against independent measurement: catcher steal credit against Savant pop time and arm strength, before and after conditioning on the pitch. **Refuted if** the correlation does not rise (the lab's current figure for catcher credit against measured blocking is 0.60; the steal equivalent is the target to beat), or if steal success differs by under 3 points between fastballs and breaking balls.
- **(f) Against.** Three seasons, about 3,500 attempts a year; per catcher too few to move credit reliably. Savant already publishes a catcher throwing metric that conditions on some of this [memory]. **Rebuttal:** the lab cannot quote that metric as truth, but can use pop time as the independent yardstick. **Concession:** per-player sizes will be under a run.
- **(g)** Medium. Detecting mid-PA steals from runner-id changes needs care.

### SOC9. Pressing against a lockdown bullpen

- **(a)** Against a team with a great bullpen the game is six innings long, and the other manager knows it.
- **(b)** For each team-season, bullpen quality from *other* games. When trailing by one or two runs in innings 4 to 6, measure the opponent's rate of steal attempts, sacrifice bunts, early pinch hitters and early hooks of its own starter, against the same score and inning facing ordinary bullpens. Then the run value of those choices. Retrosheet.
- **(c)** If opponents take worse gambles early because of who is waiting later, the relievers create runs in innings they never pitch. Those runs are booked today to the starter and fielders on the field when the caught stealing or the wasted bunt happens.
- **(d)** Conserving: comes out of the starter and fielders on those plays, goes to the bullpen (shared by expected late-inning usage). Probably wrong but would matter if right: it would be the first measured value of a reliever outside his own innings.
- **(e)** Team-level regression with team-season fixed effects for the batting side, fit 1998-2014, test 2015-2025. **Refuted if** tactic rates do not move with opposing bullpen quality (interval inside ±5% of the base rate), or move but with run value under 1 run per bullpen-season.
- **(f) Against.** Managers barely change tactics by opponent; steals and bunts are near break-even anyway (the lab's own steal finding), so even a real behavioural change carries almost no runs. **I expect this to be refuted on value.** It is listed because the behavioural half is a cheap, interesting stat.
- **(g)** High (Retrosheet only), low expected value.

### SOC10. The man on second

- **(a)** Before 2022 a runner on second could see the catcher's fingers. Did some runners feed their hitters?
- **(b)** Hitter results with a runner on second only against a runner on first only, before and after PitchCom (2022) [memory: introduced for 2022]. Then by runner: a "relay" trait. Also wild pitches and passed balls, since pitchers used complicated signs with a man on second and crossed up their catchers.
- **(c)** Probe (2015-2025 without 2020): the value gap between the two states did not move (−0.0033 before, −0.0034 after, relative to first-only). The strikeout gap narrowed from +2.8 points in 2015 to about +1 by 2017 and stayed there, so whatever changed, changed before PitchCom. Wild pitches plus passed balls per event with a runner on second fell from 0.0279 to 0.0214; with a runner on first from 0.0239 to 0.0207. The extra drop of 0.003 per event is about 100 to 120 fewer free bases a year league-wide, roughly 1 run a team.
- **(d)** If a runner relay trait existed it would move credit from hitter to runner. The cross-up effect is a context term for catchers' passed-ball credit before 2022 (the lab's A13 seam).
- **(e)** Refuted for batting at league level by the probe. A runner-level trait is not excluded but the league effect bounds it near zero.
- **(f) Against.** Everything. The 2023 rule changes are tangled with the PitchCom years. **Concession:** dead as value; the cross-up number is a footnote for the catcher blocking ledger.
- **(g)** High; done at probe level.

### SOC11. Lineup protection through pitch selection

- **(a)** Does a hitter see better pitches when a monster is on deck?
- **(b)** Per pitch, zone rate and fastball rate against the on-deck hitter's season wOBA, within hitter. Savant 2025.
- **(c)** Probe: zone rate +0.0007 per +.050 wOBA on deck (−0.0018, +0.0033); with first base open and a runner in scoring position +0.0052 (−0.0031, +0.0129); unintentional walks −0.0018 (−0.0048, +0.0010); wOBA +0.0003 (−0.0049, +0.0057). Bootstrap over hitters, 691,464 pitches. SOC1's probe agrees from the other side: batting in front of a *pitcher* adds no unintentional walks at all.
- **(d)** Would have been a zero-sum context among team-mates.
- **(e)** Refuted at probe level: pitchers do not visibly pitch around hitters by location; they use the intentional walk (SOC1) or nothing. This matches the old result that protection moves walks slightly and nothing else [memory: *The Book*].
- **(f)** One season; the first-base-open cell is wide enough to hide a 1-point effect. **Concession:** not worth more.
- **(g)** High; done.

### SOC12. Non-aggression in lopsided games

- **(a)** Up eight, a pitcher throws strikes and takes his outs. Nobody is really competing.
- **(b)** Per PA, value against expectation (hitter's and pitcher's own shrunken rates from close-game PAs), by score margin. Retrosheet 2015-2025.
- **(c)** Probe: hitters on a team down 6+ walk 7.2% against 8.5% in close games (the strategy's fingerprint) but their value is 0.005 runs per PA *below* expectation; hitters on a team up 6+ are 0.011 *above*. That asymmetry is selection: the pitcher still in the game with a big lead is having a good day, and the team that is up big is facing bad pitching and defence today. The strategic effect cannot be separated in this design.
- **(d)** Would be zero-sum context between hitter and pitcher.
- **(e)** A clean version needs same-day controls: compare only PAs against relievers who entered *after* the margin was set, with reliever fixed effects. **Refuted if** the residual is inside ±0.002 runs per PA.
- **(f) Against.** The owner wants context-neutral, reflective credit: a home run up eight is a home run. Position players pitching are already on the ledger (W24). **Concession:** inconclusive and low priority.
- **(g)** Medium.

### SOC13. The retaliation tax

- **(a)** When a pitcher plunks someone, his own team-mate pays for it next inning.
- **(b)** Hit-batter rate for a team's hitters after its own pitcher has hit an opponent in that game, against the rate at the same point of games with no hit batter yet. Retrosheet 1998-2025.
- **(c)** Probe: +0.39 per 1,000 PA (SE 0.13) in the retaliation window, against +1.5 when only the team's own hitters have been hit (the opposing pitchers are simply wild today). At 621,161 window PAs over 27 seasons that is about 240 hit batters in total, 9 a year, some of which is weather and umpire. About 3 runs a year for the whole league.
- **(d)** Would have moved the debit from the retaliating pitcher's victim-side ledger to the first pitcher.
- **(e)** Refuted at probe level on size.
- **(f)** Nothing to rebut. A fan curiosity only (the rate has not grown: the hit-batter boom of 2020-25 is in every row).
- **(g)** High; done.

### SOC14. The scorer's hand

- **(a)** "Hit" or "error" is one person's opinion, and he works for the home club.
- **(b)** Share of batter-reaches on grounders scored as an error, by home or visiting batter and by park. Retrosheet.
- **(c)** Probe: no home bias (2016-25: home 0.0903, visitors 0.0902; 1998-2007: 0.1127 vs 0.1135). Park-seasons differ a little beyond chance (SD 0.020 observed, 0.014 by chance; year-to-year r 0.20 over 448 park-seasons), which is as likely the home infielders as the scorer. One real fact: the error share fell from 11.3% to 9.0% of reaches over the period, so any credit keyed to the word "error" (forced errors, A10) drifts with scorer fashion, and should be keyed to "batter reached on a ball that is usually an out" instead.
- **(d)** Conserving relabel between hit credit and forced-error credit, both the batter-runner's under A10. So no player's total moves in our WAR; it matters for systems that pay by earned runs.
- **(e)** Refuted for home bias.
- **(f)** Concession: no value for our WAR.
- **(g)** High; done.

### Considered and dropped without a write-up

- **Umpires giving great hitters a smaller zone**: already refuted by the zone agent (a zone-height measurement artefact).
- **Bunt threat pulling the third baseman in**: no fielder start positions in public data (same block as P13).
- **Forcing a specialist to be burned**: the value would be opposing bullpen depletion, which the lab measured as nil (X3).
- **Catcher's arm freeing the breaking ball**: pitch mix shifts with fast runners but the batter does not gain (S17), so nothing to free.
- **Ex-team-mate scouting leaks after a trade**: no way to separate from the trade's roster effect at available sample sizes.

### Ranking (testability-weighted value) and the four to test first

| Rank | Idea | Expected size per player-season | Testability | Why here |
| --- | --- | --- | --- | --- |
| 1 | SOC1 Whose walk is it? | up to ~3 runs (8-hole hitters), 1 to 3 on pitchers | high | Largest measured, cleanest data, gives the owner a first manager line |
| 2 | SOC2 The short lead | ~1 run between extremes | high | Turns a "worthless" trait into value; physical check exists |
| 3 | SOC3 Third-base coach line | unknown; possibly several runs a team | medium-high | Highest ceiling; tests the 0.85 runner share from a new side |
| 4 | SOC4 Reach-back | under 1 run; a stat | high | Replicated in two seasons; new fan stat; one check away from settled |
| 5 | SOC5 Infield-in exchange | under 0.5 runs | high | Signed bias in runner credit |
| 6 | SOC6 Tandem dividend | ~0.6 runs | high | Manager-line material |
| 7 | SOC8 The pitch the runner picked | under 1 run | medium | Helps the unsettled steal seam |
| 8 | SOC7 The ace tax | ~0.6 runs, context | high | Mostly covered by opponent adjustment |
| 9 | SOC9 Pressing against a bullpen | probably ~0 | high | Cheap; bold |
| 10 | SOC12 Non-aggression | unknown | medium | Needs a better design |
| 11-14 | SOC10, 11, 13, 14 | ~0 | done | Probe-level nulls |

### Protocol 1: SOC1, whose walk is it?

1. Data: Retrosheet events 1998-2025 (prior study's `events/<year>.parquet` has `iw`, base-out state `s_pre`, `re_pre`, lineup slot `lp`, `bat_f`).
2. For every PA compute the state-specific run value of the event as the lab's WAR v2 does. For each hitter-season compute V_self(state group) = his mean run value above league in non-intentional PAs, pooled over all states (state-specific is too thin), then expressed in the state via the league state mean. No shrinkage in the headline (reflective); a shrunken version as a sensitivity check.
3. For each intentional walk: hitter keeps V_self; "gift" = V_walk(state) − V_league(state) − V_self. Sum gifts per hitter-stint, per pitcher-stint, per fielding team (manager line) and batting team.
4. Checks. (i) Conservation: hitter credit + gift equals old credit to rounding, per team-stint. (ii) Calibration on fit seasons 1998-2014, tested 2015-2025: among PAs in "intentional-walk-like" states (first base open, runner in scoring position) where the hitter was pitched to, regress actual value on V_self; slope should be near 1. (iii) Portability: hitters with 150+ PA batting 8th in pitcher-bats-ninth games in 2019 or 2021 and 150+ PA in 2022 or 2023 (designated hitter everywhere). Old-rule intentional-walk credit should fall; new-rule credit should not. Stability assumption: none needed for (i) and (ii); (iii) assumes the hitter is the same hitter across the rule change, which biases toward finding "no change" for stable components, so report the old-rule drop as the main evidence, not the new-rule flatness. (iv) Team accounting: per-stint player totals plus manager line against neutral expected wins and actual wins, old against new; report both, expecting no team-level difference (it is a redistribution) except through the manager line.
5. Report: SD and top/bottom 10 of gift per hitter-season and per pitcher-season; manager line per team-season with year-to-year correlation for managers who stay.
6. Refuted if: reliability of a hitter's gift is under 0.3 **and** the 8-hole group shows no drop; or the largest pitcher-season move is under 1 run.

### Protocol 2: SOC2, the short lead

1. Data: Retrosheet 1998-2025 for the trait and outcomes; Savant 2023-2025 for ball quality (`launch_speed`, `hc_x`, `hc_y`), sprint-speed leaderboard for batter and runner, lead-distance leaderboard if present in `$WARDATA/savant/` (do not download).
2. Trait H per pitcher-season: steal attempts of second (`sb2 + cs2`, plus pickoffs-caught-stealing) per PA with first occupied and second open, minus the expectation from the runners' own attempt rates in other pitchers' games. Use the pitcher's H from his **other** seasons as the predictor, so the same plays never sit on both sides.
3. Outcomes on plays with a runner on first: (a) double play on a ground ball under two outs; (b) runner reaches third on a single; (c) runner scores on a double; (d) force at second on a grounder. Parse the pitch string for "runner going" (`>`), and split every result by it.
4. Model each outcome with a logistic regression written in numpy: outs, batter hand, pitcher hand, batter speed proxy (or sprint speed 2023+), runner speed proxy, ball quality (2023+), runner-going flag, and H. Fit 1998-2014, report the H coefficient on 2015-2025 with a bootstrap over pitchers.
5. Convert to runs with the lab's state values; report runs per pitcher-season, the SD, top and bottom 10.
6. Conservation: on each affected play move the H-explained part from the fielders' conversion credit (double plays, forces) and from the runner's advancement credit (extra bases) to the pitcher. Check zero drift per team-stint.
7. Player-level check: among pitchers who change teams, does the double-play-per-grounder residual (ball quality removed) travel with the pitcher or stay with the infield? Use what happened in each stint. Stated assumption: the pitcher's hold skill is the same in both stints; this favours stable traits, and H is very stable, so treat as supporting only.
8. Refuted if: the H coefficient on held-out seasons covers zero once runner-going and ball quality are in; or the SD of the run value is under 0.3 runs per 180 innings.

### Protocol 3: SOC3, the third-base coach line

1. Data: raw Retrosheet plays (`$WARDATA/retrosheet/<year>plays.zip`): `br1_pre..br3_post`, `run1..run3`, `single`, `double`, `sf`, `firstf`, `loc`, `outs_pre`, plus runner-out information from the event string. Chances: (A) runner on second, single; (B) runner on first, double; (C) runner on third, fly out to the outfield under two outs.
2. Outcome per chance: scored / held / out at home (or at third on the trail play; ignore). Covariates: outs, fielder (`firstf`), hit location, runner (fixed effect across all his teams and seasons; sprint speed 2015+ as a check), outfielder arm (the lab's A16 rating from other seasons), park.
3. Fit a two-part model on 1998-2014: P(send) and P(out | send), with runner fixed effects and a team-season random effect (ridge, penalty chosen by fit-period cross-validation). Carry the penalty to 2015-2025.
4. Coach unit: team-season; attach coach identity where the Stats API lists it (allowed host, one request per 3.5 seconds, required User-Agent; ask the lead first whether this download is approved). Without names, use "team effect persists while the manager stays" as a proxy and say so.
5. Tests. (i) Year-to-year correlation of the team-season send effect, split by same coach against changed coach. (ii) Movers: runners with 15+ chances on each of two teams in adjacent seasons; regress the change in his send rate on the difference between his two teams' effects estimated **without him**. Slope 1 = all coach, 0 = all runner. Assumption stated: the runner's own tendency is unchanged across the move. (iii) Value: runs per team-season against league decisions for the same chances, using state run values; compare with the break-even send rate.
6. Conservation: coach runs come out of the runners' advancement credit (and the batter's 0.15), chance by chance. Report the largest runner-season change.
7. Refuted if: same-coach year-to-year r under 0.2, or the mover slope's interval covers 0, or the team-season SD of value is under 1 run.

### Protocol 4: SOC4, Reach-back

1. Data: Savant pitch files, every complete season. Four-seamers first; then sinkers and cutters separately.
2. Per pitch: release speed minus league mean for (count × runner in scoring position), minus the pitcher's mean of that in the same game and inning (as `probes.py reachback`). Repeat for spin rate and extension.
3. Hitter quality three ways: this season (as probed), **prior season** (the decisive version: pitchers could know it), and this season leaving the current game out. Report mph per +.100 wOBA for each, bootstrap over pitchers.
4. Controls to add one at a time: batter side by pitcher hand; batter height (`sz_top`); lineup slot; pitch number within the PA; leverage (`bat_win_exp`). The claim survives only if the prior-season slope stays above half the probe's +0.19.
5. Hitter trait: mean mph drawn per hitter-season with 300+ PA; odd/even-game reliability; year-to-year correlation; and for hitters who change teams, whether it follows them (it should fully: it is the opponents' behaviour).
6. Pitcher trait: each pitcher's own slope ("who reaches back most"); reliability; and whether high-slope pitchers do better against strong hitters than their average predicts (play-level value check with expected wOBA on contact and whiff rate).
7. Value: run value per mph from the lab's own pitch-level models if another agent has one; otherwise state the [memory] figure and mark it.
8. Refuted as "respect" if the prior-season slope's interval covers zero. Refuted as a stat if year-to-year correlation of mph drawn is under 0.3.

## Threats

- **Every positive finding here is a probe.** One specification each, row-level bootstraps in places, no held-out discipline except where a rule change supplied it. Eleven probes were run; at the usual 5% level that is roughly a 40% chance of at least one false positive.
- **SOC1.** The value interval uses walk-against-out linear weights, which overstates the gift; the "about 3 runs" uses the average walk weight, not the state-specific one, and intentional walks happen where a walk is worth less. Batters who bat both 7th and 8th are a selected group. V_self brings a rate estimate into a reflective stat.
- **SOC2.** No ball-quality or runner-going control in the probe. Pitcher-seasons are not independent (same pitchers repeat). Runs per double play is from memory. Risk of double counting with A9 (the batter's speed) if both are applied to the same residual.
- **SOC4.** Reverse causation (slow fastballs make good hitter stats) and release-measurement artefacts by batter side could produce both the slope and the trait reliability.
- **SOC5.** "Close and late" is a proxy for infield-in; the diff-in-diff could also reflect better relievers inducing weaker grounders (which would push the other way) or hitters shortening up.
- **SOC6 and SOC7.** Reliever and lineup quality are measured on the same seasons; platoon run value is from memory.
- **Conservation with non-player lines.** SOC1, SOC3, SOC5 and SOC6 move credit to managers or coaches. That keeps team totals but changes the sum of *player* WAR per team. Whether the full-season accounting test should include the non-player line is the owner's call; I assumed yes.
- **Coding risk.** `bathand == 'B'` is treated as never giving the pitcher the edge. The starter is taken as the first pitcher seen for a team in a game. "Regulars" are the top nine by PA for the team-season.

## Next

- Run protocols 1 and 2: both are Retrosheet-only and decisive within a day each. SOC1 also yields the first concrete rows of a manager line.
- Run protocol 4's prior-season check (minutes): it settles whether Reach-back is respect or an artefact.
- Decide whether a coach-name download is approved for protocol 3; without it the team-season fallback still tests the idea.
- Fold SOC5's alignment netting and SOC14's "key forced errors to the play, not the scorer's word" into the runner-credit rule when it is next touched.
- If the owner wants a manager line, SOC1 (ordered walks), SOC5 (infield-in), SOC6 (pairing starters and relievers) and SOC3 (sends) are four conserving, event-level entries for it.
