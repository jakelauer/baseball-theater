# Round-3 ideation, lens: first principles (work backward from the win)

## Summary (max 250 words; the lead reads this first)

A win is one game won, 162 times, with 26 roster spots and a finite number of arms. Our WAR turns plays into runs and then divides by one league-wide "runs per win". Almost everything I found hides in that last division, or in the roster limit that WAR ignores.

Twelve new ideas, none in the ledger. Three tiny probes on 2010-2014 (fit seasons only, 32 seconds in total) sized six of them:

- **Game-shape wins (FP1).** A starter's wins depend on how his runs are spread over his starts, not only on the total. Unexplained by his season rate: SD 0.36 wins per starter-season (640 seasons), 0.94 wins per team. It tracks the real-minus-Pythagorean gap (r 0.21, slope 0.82). It does not repeat year to year (r −0.02) and does nothing against the BaseRuns target.
- **Events have different exchange rates (FP3).** At one common mix of game states, a home run buys a win for 9.99 runs and a walk for 10.54. Worth up to about 3 runs between hitter types.
- **Coasting (FP5).** Hitters do 0.017 runs per plate appearance worse than their names predict when 6 or more runs ahead: about 4 runs per team-season that cost no wins.
- **Small or dead on the probe:** lumpy hitters (0.11 wins per SD), run price for hitters (0.05 wins SD), and two ideas I dropped (mid-inning handoff tax: wrong sign; starter's handedness shadow: 0.4 runs).

The shape ideas are reflective, not repeatable, and depend on the target. The owner must rule on that.

## Verdict table

| Idea | Status | One-line evidence |
| --- | --- | --- |
| FP1 Game-shape wins for starters | proposed; probe supportive against actual wins, null against BaseRuns | SD 0.36 wins per starter-season; team sum r 0.21 with actual minus Pythagorean, r 0.03 with actual minus BaseRuns; year to year r −0.02 |
| FP2 Steady versus lumpy hitters | proposed; probe says small | Win curve bends −0.0063 per run²; 1 SD lumpier hitter loses about 0.11 wins per 150 games (computed, not measured on players) |
| FP3 Win-denominated event weights | proposed; probe supportive in size, not yet at team level | Runs per win: HR 9.99, double 10.22, single 10.30, walk 10.54; team premium SD 0.16 wins, r 0.09 with the Pythagorean gap (not significant, n 150) |
| FP4 The pitcher sets the price of a run | proposed; hitters' side refuted as material | Runs per win ranges 9.1 to 10.8 by starter; hitters' adjustment SD 0.05 wins; an ace's own gain about 0.4 wins (arithmetic) |
| FP5 Playing to the score (the coast) | proposed; probe found the opposite of the folk story | Up 6+: −0.017 runs per PA (SE 0.003) after batter and pitcher means; −0.020 in innings 7+; trailing 6+: +0.004 (not significant) |
| FP6 One innings market (starter and reliever baselines tied together) | proposed | no test yet |
| FP7 Roster-spot rent | proposed, bold, probably small | no test yet; needs daily rosters |
| FP8 Limbo days (on the roster, not available) | proposed; size probably small | 5.9 spells of 3 to 8 missed team games per team-season among regulars, 23 games in total |
| FP9 The threat on the bench | proposed, bold | no test yet; needs bench lists |
| FP10 Fresh-arm shuttle (front-office value) | proposed, non-player | no test yet; needs transactions |
| FP11 Challenge value net of the option burned (2026 rule) | proposed | no test yet; needs 2026 data |
| FP12 Variance appetite (risk fit) | proposed, probably wrong | no test yet |
| Dropped: dirty-handoff tax | refuted at probe | Relievers are 0.012 runs per PA *better* on the first batter when they enter mid-inning (SE 0.005) |
| Dropped: starter's handedness shadow | real, negligible | Right-handed relievers see 70% same-handed batters after a lefty starter, 62% after a righty; about 0.4 runs per lefty starter-season |

## Details

### Terms

- **Run value** of a play: the change in expected runs for the rest of the inning (`dre` in the events files).
- **Win value** of a play: the change in the batting team's chance to win the game (`dwe`).
- **Runs per win**: how many runs of credit make one win. Our WAR v2 uses one figure per league-season [read: agents/war-v2/RESULT.md line 64].
- **Win curve**: the chance of winning a game as a function of runs scored (or allowed) in it.
- **Shape**: how a player's production is spread over games, at a fixed season total.

### Working backward from the win: what is and is not in WAR

| Input to a win | In WAR? | Who is credited now | Idea |
| --- | --- | --- | --- |
| Runs, summed over the season | yes | players | none |
| Runs to wins, game by game (the win curve bends) | no; one flat rate | nobody: the bend is treated as luck | FP1, FP2, FP3, FP4 |
| How hard the other side is trying (score) | no | hitters and pitchers, at face value | FP5 |
| Innings that must be covered by someone | partly; two separate baselines | starters and relievers, by role | FP6 |
| Roster spots (26) | no; WAR prices playing time only | nobody | FP7, FP10 |
| Being available today | only through missed playing time | the substitute carries the cost | FP8 |
| Options never used (a bench bat, a challenge) | no | the player who benefited | FP9, FP11 |
| Risk: wanting variance when behind | no | nobody | FP12 |

### Probes run (what I saw)

Code: `probe.py`, `probe2.py`, `probe3.py` in this folder. Seasons 2010-2014 only (inside the fit period), 970,143 plays, one core, 10 + 18 + 3 seconds. Nothing was tuned; no held-out season was touched. These are sizing probes, not tests. About 14 numbers were looked at; six are quoted as leads.

1. **Starter game shape.** For each start I took the starter's runs allowed and innings while he pitched. A table from the same seasons gives the share of such starts that teams won. Summing the table over a starter's season gives his "game wins". I regressed game wins per start on his season runs per nine, innings per start, their squares and product. The leftover is shape. 640 starter-seasons with 20+ starts: SD 0.36 wins, 5th to 95th percentile −0.50 to +0.63. It correlates 0.61 with the spread of his runs per start. Year to year r −0.02 (343 pairs). Team sums: SD 0.94 wins; against actual minus Pythagorean wins r 0.21 (SE about 0.08), slope 0.82; against actual minus BaseRuns wins r 0.03. The win table comes from the same games, so the team correlations are in-sample.
2. **Event exchange rates.** Raw averages mislead, because each event happens in its own mix of situations (intentional walks came out at 19 runs per win). So I weighted every event to one common mix of inning, half, score margin and base-out level. Result, runs per win measured against a plain out: triple 9.75 (thin, 68% of states covered), HR 9.99, GDP 10.05, double 10.22, single 10.30, walk or hit-by-pitch 10.54. HR minus walk: −0.55 (block bootstrap over games, 90% interval −0.60 to −0.53; this interval is too narrow because the state weights were held fixed). A strikeout costs 0.0004 wins more than its run value says, under one run per 200 strikeouts. Team level: the premium from HR and walks alone has SD 0.16 wins per team-season, range −0.38 to +0.59; r 0.09 with the Pythagorean gap, not significant.
3. **Hitter lumpiness.** The win curve by runs scored (0.10, 0.25, 0.40, 0.56, 0.66, 0.76 for 1 to 6 runs) bends down on average: −0.0063 per run², weighted by how often each score occurs. Hitters with 120+ games have a per-game run-value variance of 0.97 on average, SD 0.23 across hitters. One SD lumpier at the same total is therefore worth −0.11 wins per 150 games. This is arithmetic, not a measurement on players.
4. **Score state.** I removed each batter's and each pitcher's season mean from every plate appearance. Batting team ahead by 6 or more: −0.0170 runs per PA (SE 0.0027, 35,338 PA); in innings 7+: −0.0204 (SE 0.0036). Ahead by 3 to 5 in innings 7+: −0.0076 (SE 0.0023). Behind by 6 or more: +0.004 (SE 0.002). So the folk story (stats are padded in blowouts) is not what the data show once the weak mop-up pitcher is accounted for. Hitters far ahead fall short of what the matchup predicts. Size: about 236 such PA per team-season, 4 runs.
5. **Run price by game.** Shrunk starter rates give runs per win from 9.09 (5th percentile game) to 10.82 (95th). Re-pricing each hitter's plate appearances against starters moves hitters by SD 0.05 wins (855 hitter-seasons). Dead for hitters. Alive for the pitcher himself.
6. **Limbo spells.** Regulars (350+ PA with the team) missed 3 to 8 straight team games 5.9 times per team-season, 23 games in all. In 2010-2014 the injured list ran 15 days [memory], so most of these were spent on the active roster.
7. **Mid-inning handoff (dropped).** Within reliever-seasons, the first batter after a mid-inning entry goes 0.0116 runs better for the pitcher than after a clean-inning entry (SE 0.0051, 974 pitcher-seasons); first three batters 0.0088 (SE 0.0028). The manager is picking the matchup. No tax exists to charge the departing pitcher.
8. **Starter's handedness shadow (dropped).** A lineup stacked against a lefty starter stays in for the relievers. Right-handed relievers face 70.0% same-handed batters after a lefty starter and 62.0% after a righty. With a platoon gap of 0.024 runs per PA and 11 reliever PA per start, that is 0.4 runs per lefty starter-season.

### The ideas

Each has: (a) pitch, (b) definition, (c) mechanism, (d) conservation, (e) test and refuting result, (f) the case against, (g) testability.

#### FP1. Game-shape wins: a starter is paid by the game, not by the run

- **(a)** Nine runs in one start lose one game. Three runs in each of three starts can lose three. Same runs, different wins.
- **(b)** Data: Retrosheet. For each start, record runs charged (use the ledger's run-expectancy handoff for runners left on) and outs. Build the win table T(runs, outs) on 1998-2014 with a league-average offence and bullpen behind him: T = share of games won, smoothed, by league-season run level. Game wins = Σ T over his starts. Rate wins = what the season-rate formula already pays him. Shape wins = game wins − rate wins.
- **(c)** The chance of winning is curved in runs allowed and floors at zero. A blow-up is capped at one loss. A manager's early hook also caps the runs and passes innings to the bullpen, which the outs axis prices. WAR's flat rate treats the ninth run like the first. Support-neutral win-loss records did a version of this for starters in the 1990s [memory]; neither site's WAR uses it [memory], and the ledger has no entry.
- **(d)** Not a move between teammates. It changes the runs-to-wins step player by player. The matching entry is the "pairing of runs scored and allowed" piece that W14 measured (−0.03) and nobody owns. In a blow-up, the mop-up relievers' and the hitters' runs in that game are also worth less; with average teammates those cancel. The league sum of shape wins is set to zero each season.
- **(e)** Fit T on 1998-2014. On 2015-2025, add each team's per-stint shape wins to its WAR total. Score against actual wins, Pythagorean-on-runs, and BaseRuns+. Refuted if the typical miss against actual wins does not fall (paired bootstrap over 300 team-seasons), or if the out-of-sample slope of the Pythagorean gap on shape is under 0.5. Play-level check: shape wins should match the summed win value (`dwe`) of his own plays better than rate wins do.
- **(f) Against.** It is game-level clutch. It does not repeat (r −0.02), exactly like wasted runs (X4), and the owner's primary target strips sequencing, so it adds only noise there (probe: r 0.03). Concession: all true. Rebuttal: the owner's rule is reflective, not predictive, and their Arrieta example asks credit to show a season as it happened. Unlike in-game clutch, shape uses no base, out or inning state: only his own line in each game. It belongs with whatever tier the owner grades on actual wins.
- **(g) High.** Retrosheet only, one afternoon.

#### FP2. Steady versus lumpy hitters

- **(a)** Does a hitter who chips in every night win more than one who erupts twice a week?
- **(b)** Per hitter-game, sum context-neutral run value r. With league-average teammates scoring R (the league's distribution of team runs minus one hitter's share), game wins = E[W(R + r) − W(R)], W the win curve. Shape = Σ over games minus the flat-rate credit.
- **(c)** The win curve bends down past four runs. A lumpy hitter puts more of his runs into games already won.
- **(d)** As FP1. League sum zero.
- **(e)** Same harness as FP1. Refuted as material if the player SD is under 0.1 wins (the probe arithmetic says 0.11) or the team sum does not track the Pythagorean gap.
- **(f) Against.** A hitter adds under one run a game; the curve is nearly straight over that range. Power hitters are lumpier but FP3 says their home runs buy wins cheaper, so the two may cancel. Concession: likely a 1-run effect. It is on the list because the assignment asks the question, and the answer is "small".
- **(g) High.** Runs inside the FP1 harness.

#### FP3. Win-denominated event weights: the exchange rate differs by event

- **(a)** A home run is runs in the bank. A walk is a promise of runs. Banks pay better.
- **(b)** For each event type, average `dwe` and `dre` over one fixed league mix of game states (inning, half, score margin, base-out), so that no event is favoured by when it tends to happen. Win weight = standardised `dwe` minus that of an out. Credit a player's events at win weights instead of run weights ÷ runs per win. Pitchers mirror hitters. Fit the weights on 1998-2014.
- **(c)** Run expectancy counts future runs one for one. Those future runs arrive in bunches (big innings), and bunched runs buy fewer wins. A home run's runs are certain and immediate. The flat rate is right on average and wrong by event: 5.5% between HR and walk on the probe.
- **(d)** Zero-sum across the league: the weights are scaled so the league total is unchanged. Sluggers and walk-averse pitchers gain; walkers and homer-prone pitchers lose. Team totals move by SD 0.16 wins.
- **(e)** Recompute per-stint team totals on 2015-2025 with win weights; score on all three targets. Refuted if the miss against actual wins and against Pythagorean-on-runs is not smaller, or if the weights fitted on 1998-2014 differ in order from weights fitted on 2015-2025. Play-level check: within a single base-out-inning-score cell there is nothing to explain (both values are exact), so the test is whether the standardised weights are stable across eras and across run environments.
- **(f) Against.** The win-expectancy table is itself a model; smoothing can manufacture small ratios. W14 found that lumpier, homer-heavy scoring after 2015 went with *fewer* wins per run, the opposite sign at season level. The share of runs from homers is said not to predict beating Pythagoras [memory]. The probe's team correlation (0.09) is not significant. Rebuttal: event-level certainty and game-level lumpiness are different things and can have opposite signs (FP2); only a build that does both tells which wins. If it fails, the lab learns that one runs-per-win figure is safe, which nobody has checked.
- **(g) High.** Events files only.

#### FP4. The pitcher sets the price of a run

- **(a)** In a deGrom start, three runs win. In a fifth starter's game, you need six. So a run saved or scored is worth more wins in the first game.
- **(b)** Runs per win for a game = k × (expected total runs in that game)^0.713 (the PythagenPat relation), with expected runs set by the pitcher's own context-neutral rate over the batters he faced. Credit the pitcher's own runs saved at his own price. Do not re-price his hitters or fielders (that would break context-neutrality: their value would depend on a teammate).
- **(c)** Runs to wins is steeper when runs are scarce. A pitcher makes his own scarcity. Both sites do a version of this for pitchers [memory]; our v2 uses one league figure [read: agents/war-v2/RESULT.md line 64].
- **(d)** Zero-sum among pitchers within a league-season after rescaling. Aces gain about 0.4 wins on 40 runs saved (40 ÷ 9.1 against 40 ÷ 10); bad starters lose less than the flat rate charges.
- **(e)** Full-season per-stint totals on the three targets. PythagenPat targets share this arithmetic, so report the margin on actual wins separately. Refuted if no target improves. The hitter side is already refuted as material (SD 0.05 wins).
- **(f) Against.** It is the sites' method, so not new; and it helps most on targets that share its formula. Concession on both. It is here because first principles demand it, v2 lacks it, and the genuinely open question is the next one: in an ace's games the fielders' plays are also worth more wins. Giving them that would make a shortstop's WAR depend on who is pitching. My recommendation: no, state it as a known gap.
- **(g) High.**

#### FP5. Playing to the score: the coast, the conceded run, the deep outfield

- **(a)** Teams far ahead stop squeezing. Whose stats pay for that?
- **(b)** Treat the score margin as a context, like a park. Three faces. (i) Hitters: baseline run value per PA by batting-team lead (bins: ≤−6, −5 to −3, −2 to −1, 0, 1 to 2, 3 to 5, ≥6) × inning group, after batter and pitcher identity. (ii) Pitchers and fielders ahead big: undefended advances (`di`), runs traded for outs. (iii) Late, small lead: outfielders play deep, so singles fall in front and doubles are cut off; measure hit-type mix on balls to the outfield (`loc`, `hittype`) by lead and inning, and with Savant alignment and catch-probability data for 2023-2025.
- **(c)** The first-principles point: a team maximises wins, not runs. When the two part ways, players are graded on runs they were not trying for. The probe found hitters 0.017 runs per PA short when 6+ ahead.
- **(d)** A context adjustment, zero-sum against the league baseline for each score bin. Hitters on good teams (often far ahead) get back a little; hitters on bad teams give it up. The runs involved cost almost no wins, so team wins should not move.
- **(e)** Fit the bin baselines on 1998-2014. On 2015-2025: (1) do the bin effects hold out of sample? (2) Within-hitter: the same hitter, same pitcher quality, different margin. (3) Team accounting: good teams' totals rise slightly; check the calibration slope (W11) does not worsen. Refuted if the held-out effect is under 0.005 runs per PA or disappears when regulars who were pulled are handled (compare only players who started the game).
- **(f) Against.** My two-way adjustment is additive, and a good hitter against a bad pitcher may simply produce less than the sum (T9 found an interaction of 0.005 to 0.010 runs per PA). That alone could make most of the −0.017. Also, coasting may be the hitter's own choice, hence his own value. And it raises good teams' totals when our totals already over-spread teams. Concession: the interaction must be modelled before any claim. Rebuttal: even then it is a finding, because the folk claim it would overturn (padding in blowouts) is widely believed [memory].
- **(g) High.** Retrosheet; Savant for face (iii).

#### FP6. One innings market

- **(a)** Every inning has to be thrown by somebody. The real stand-in for a starter's inning is often a reliever, and the stand-in for a reliever's inning is often the starter staying in.
- **(b)** Replace the two separate replacement levels (starter, reliever) with one schedule: the measured cost of the marginal inning by source. Sources, all from Retrosheet: starters' batters 19 to 27 (third time through), low-leverage relievers' innings, spot starters (pitchers with under 5 starts for the team), position players pitching. Fit on 1998-2014. A pitcher's baseline = the cost of the innings his team would have bought in his place, read from the league-average schedule, not from his own team.
- **(c)** Sites set starter and reliever baselines by convention [memory]. If the marginal starter inning costs less (or more) than the marginal reliever inning, credit is misplaced between the two groups, and a team that shifts innings between roles changes its WAR total without changing its runs.
- **(d)** The replacement pool is fixed. Credit moves between starters and relievers as groups.
- **(e)** Roster-change test with what each pitcher actually earned: when a team loses a starter for 30+ days, record who actually threw his innings and at what rate; compare the realised cost with what each baseline predicts. Assumption to state: the stand-ins pitch as they otherwise would. Refuted if the realised cost matches the current two-level convention within its interval.
- **(f) Against.** M15 (replacement from actual stand-ins) is a cousin, and W12 already moved replacement to a per-game share. Stand-in quality depends on the team's depth, which is front-office context. Rebuttal: M15 asks who stood in for a player; this asks whether two baselines are mutually consistent, which no test in the ledger covers. Using the league-average schedule keeps it context-neutral.
- **(g) High to medium.** Retrosheet; the injury spells must be inferred from gaps.

#### FP7. Roster-spot rent

- **(a)** There are 26 chairs. WAR charges for at-bats but not for the chair.
- **(b)** Data: MLB Stats API daily active rosters. For each player-stint count active-roster days. Estimate the win value of one roster-day from rule changes that moved the limit: 25 to 26 men (2020), September limits cut from 40 to 28 (2020), the 13-pitcher cap (2022), the 27th man in doubleheaders [memory for all four]. Rent = that value × days. A two-way player or a multi-inning reliever who lets the team carry one man fewer earns the rent back.
- **(c)** Replacement level says a stand-in is free. He is free in salary but not in roster space. A platoon pair worth 4 wins uses two chairs; a regular worth 4 uses one.
- **(d)** Rent is charged to everyone per roster-day and handed back as a per-game share, so it nets to zero by team-game. Low-usage roster-fillers lose; players who cover two jobs gain.
- **(e)** Event study around the four rule changes on league-wide outcomes that a spare man should change (pinch-hit platoon share, reliever rest days, runs allowed by the last reliever used). Refuted if the value of the marginal roster-day is under 0.001 wins (0.2 wins per spot-season).
- **(f) Against.** The 26th man is by definition replacement level, so the chair is worth about zero; and X3 found tired bullpens cost almost nothing, which removes the main channel. I think the skeptic is probably right on size. It stays because it is the cleanest missing constraint in WAR and Ohtani-type cases make fans ask.
- **(g) Medium to low.** Needs a roster download; rule changes are few and confounded by era.

#### FP8. Limbo days: on the roster, not available

- **(a)** "Day to day" for a week means the team plays a man short for a week.
- **(b)** A limbo day = a game for which the player is on the active roster (Stats API) but not available: no appearance for 3+ straight team games and no injured-list move. Proxy with Retrosheet alone: gaps of 3 to 8 team games for regulars. Cost per limbo game = the measured change in the team's substitution quality that day (pinch-hit platoon share, defensive substitutions not made, and for pitchers the spot start or bullpen game) priced at context-neutral run values. Skipped starts on short notice are the pitcher version.
- **(c)** WAR charges an absent player only his missed playing time at replacement level. But a replacement was not called up. The bench shrank.
- **(d)** The cost is already in the ledger as worse results for the men forced into bad matchups. Move that shortfall (their result minus their own norm in the roles they normally fill) from them to the absent player. Team total unchanged.
- **(e)** Within team-season, compare limbo games with other games, same opponent quality and home/away: bench decisions and their run value. Then per player. Refuted if the per-game cost is under 0.05 runs. Probe gives the volume: 23 such games per team-season from regulars.
- **(f) Against.** At a plausible 0.1 runs per game it is 2 to 3 runs per team and well under a run per player. It also charges a player for a medical staff's decision. Concession: small, and partly non-player value (name it: training staff and manager).
- **(g) Medium.** Retrosheet proxy now; exact with rosters.

#### FP9. The threat on the bench

- **(a)** A good lefty bat who never leaves the bench can still stop the other manager bringing in his right-hander.
- **(b)** Data: Stats API box scores (bench lists per game) with Retrosheet substitutions. For each late-inning relief decision, model the chance the opposing manager brings a same-handed reliever for the due batter, as a function of the best opposite-handed bat still on the bench. Threat value = change in that chance × the platoon value to the batter who stayed in.
- **(c)** An option has value even if unused. WAR sees only plate appearances taken.
- **(d)** Comes out of the batter who enjoyed the softer matchup. Team total unchanged.
- **(e)** Play-level: does reliever handedness respond to bench composition, holding the due batter and the bullpen fixed? Refuted if the response is under 2 percentage points.
- **(f) Against.** The three-batter minimum (2020) already removed most one-batter matchups [memory]; managers may ignore the bench; and the credit depends on an estimated decision model, not on a play. Likely under half a run. Bold and probably tiny; listed because nothing in the ledger prices an unused option.
- **(g) Low to medium.**

#### FP10. The fresh-arm shuttle (front-office value)

- **(a)** Some clubs run a 30-man bullpen through a 26-man door.
- **(b)** Data: Stats API transactions. Shuttle move = a pitcher optioned within 3 days of pitching, replaced by a recalled pitcher. Value = the recalled arm's results minus what the tired arm would have given (his own rate with the measured back-to-back penalty, 0.14 mph and its run value from X3).
- **(c)** The roster limit binds on days, and minor-league options loosen it. This is skill in roster management, not in any player.
- **(d)** Non-player value. If credited, it comes out of the recalled pitchers (they were fresher than a 26-man club's pitchers would be). Never added on top.
- **(e)** Team-level: shuttle count per season against the team's reliever results on zero days' rest and against the residual of the team's WAR total. Refuted if clubs with twice the shuttle rate show no difference.
- **(f) Against.** X3 says fatigue costs about 0.0008 runs per bullpen pitch, so freshness is worth little. Concession: by the lab's own evidence this is small; it is listed as the testable form of the owner's question about non-player choices, next to the manager.
- **(g) Medium.**

#### FP11. Challenge value, net of the option burned

- **(a)** In 2026 a batter, catcher or pitcher can challenge a ball-strike call, and a team has only a few misses to spend [memory: rule adopted for 2026]. Who is good at it?
- **(b)** Data: 2026 pitch-level data with challenge fields, if public [memory, not verified]. Credit = run value of each overturned call to the challenger. Charge = for each failed challenge, the expected value of the challenges the team could no longer make later in that game (from the league rate of overturnable calls per remaining pitch).
- **(c)** A scarce option spent by one player and lost to his teammates. It is the purest case of roster-level option value becoming a personal skill.
- **(d)** The overturned call's run value moves from the player who would have had it by the count ledger (S5) to the challenger. The option charge moves between teammates. Zero-sum against the opposing battery or batter.
- **(e)** Play-level: the challenged pitch's measured location against the zone is an independent physical record. Refuted as a skill if success rates do not differ beyond chance across players.
- **(f) Against.** One season; the dugout may steer challenges; small counts per player. All fair. It is cheap and it is exactly a fan-site stat.
- **(g) Medium.** Depends on a 2026 download the lead would have to approve.

#### FP12. Variance appetite

- **(a)** When you trail by three in the eighth you need a homer, not a walk. Does anyone actually change?
- **(b)** For each event type, win value by score margin (from the FP3 tables, not averaged over margin). Risk-fit = the win value of a player's outcome mix in the margins he actually batted in, minus the value of his season mix in those margins. For pitchers ahead: fewer walks, more contact.
- **(c)** A team wants variance when behind and certainty when ahead. A player who shifts his approach the right way creates wins without creating runs.
- **(d)** Zero-sum against the league by margin bin.
- **(e)** Within-player shift in walk, strikeout and homer rates by margin, against pitch-level swing data 2023-2025 (swing rate and bat speed by margin, an independent physical record). Refuted if the within-player shifts are noise (split-sample reliability near zero).
- **(f) Against.** Every clutch study in the ledger is null (X1). Hitters cannot hit homers on demand. The probe table shows league walk rate rising with the batting team's lead (6.6% when far behind to 8.5% when ahead), which is the pitcher throwing strikes with a lead, not hitters adapting. I expect a null. Listed because the lens asks for it and a null here closes the question.
- **(g) Medium testability, low prior.**

### Considered and dropped

- **Dirty-handoff tax** (a reliever entering mid-inning is worse, charge the man who left the mess): the probe has the wrong sign. Managers pick the matchup.
- **Starter's handedness shadow**: 0.4 runs per lefty starter-season.
- **Caddy cost** (a slugger who must be pinch-run for loses late plate appearances): an opportunity cost, not a ledger entry; about 1 run at the extreme.
- **Fielder misses lengthen innings and drain the starter**: S3 puts the whole pitch-drain chain at 0.2 to 0.3 runs.
- **Role baselines for pinch hitters and designated hitters**: already M17.
- **Insurance value of a utility man**: a sharper H18; not counted as new.
- **Replay-room value**: a correct overturn only restores what the player earned; the missed ones cannot be seen.

### Ranking by testability-weighted value

| Rank | Idea | Size if right | Testability | Prior it survives |
| --- | --- | --- | --- | --- |
| 1 | FP3 event exchange rates | up to 3 runs between hitter types | high | medium |
| 2 | FP1 starter game shape | SD 3.6 runs per starter-season | high | high as a fact; the owner decides if it is WAR |
| 3 | FP5 playing to the score | 4 runs per team; under 1 per hitter | high | medium (interaction risk) |
| 4 | FP4 pitcher's run price | about 4 runs for an ace | high | high |
| 5 | FP6 one innings market | unknown; could move 0.3 wins between roles | high to medium | medium |
| 6 | FP2 lumpy hitters | about 1 run | high | low as material |
| 7 | FP8 limbo days | under 1 run a player | medium | medium |
| 8 | FP11 challenge value | unknown | medium | medium |
| 9 | FP7 roster-spot rent | under 0.3 wins a spot | medium to low | low |
| 10 | FP10 fresh-arm shuttle | small | medium | low |
| 11 | FP12 variance appetite | small | medium | low |
| 12 | FP9 bench threat | under 0.5 runs | low to medium | low |

Top four to test first: FP3, FP1 (with FP2 in the same harness), FP5, FP4.

### Protocols for the top four

**Protocol FP3 (event exchange rates).**
1. Load `events/<year>.parquet` 1998-2014, rows with `pa == 1`, drop intentional walks. Columns: `dre`, `dwe`, event flags, `inning`, `top_bot`, `score_v`, `score_h`, `s_pre`, `outs_pre`.
2. Cells: inning (1 to 9, 9 = 9+) × half × batting-team lead clipped to ±4 × the 24 base-out states. Cell weights = share of all PA.
3. For each event (out, K, GDP, BB+HBP, 1B, 2B, 3B, HR, reach on error) take the mean `dwe` and `dre` per cell; where a cell has under 20 events, borrow the event's mean over margin within inning-half-base-out. Average with the common weights.
4. Win weight = standardised `dwe` minus the out's. Rescale all win weights by one constant so the league's total win credit equals the league's total run credit ÷ the v2 runs per win. Repeat by era (1998-2005, 2006-2014) to check the order holds.
5. Player credit on 2015-2025 (2020 flagged): replace each batting and pitching event's run value ÷ runs per win with its win weight, keeping every other v2 step. Per-stint team sums.
6. Score: typical miss against actual wins, Pythagorean-on-runs (N0) and BaseRuns+ (N2x); paired bootstrap over team-seasons, 2,000 draws, seed fixed. Report the calibration slope.
7. Refuted if: no target improves, or the HR-minus-walk gap in runs per win has an era-to-era interval that includes zero. State the count of variants tried (one cell design declared here; any change is a new variant).

**Protocol FP1 and FP2 (game shape).**
1. Starts: first pitcher per team per game. Runs charged = runs scored while he pitched plus the run expectancy of runners he left, minus that of runners he inherited (always zero for a starter). Outs recorded.
2. Win table on 1998-2014: share of starts the team won by (runs rounded 0 to 9+, innings completed 0 to 9), smoothed by a two-way additive logit fitted by iterative proportional fitting (numpy only). Scale by run level: fit separately for low, middle and high league-run seasons, or index runs by league runs per game.
3. Rate wins: the same table summed over a synthetic season in which each start has his season rate and his own innings (rounded stochastically, seed fixed, 200 draws). Shape = game wins − rate wins. Centre to zero by league-season.
4. Hitters (FP2): per hitter-game run value r; teammates' runs R drawn from the league distribution of team runs minus one lineup slot; game wins = mean of W(R + r) − W(R). Shape as above.
5. Add per-stint shape wins to v2 team totals on 2015-2025. Score on the three targets with paired bootstrap. Expectation stated in advance: helps on actual wins and N0, nothing on N2x.
6. Play-level check: correlation of shape wins with (Σ `dwe` − Σ `dre` ÷ runs per win) over the pitcher's own plays, per starter-season.
7. Report year-to-year r plainly as "does not repeat" and do not treat it as evidence either way on attribution. Refuted if the held-out slope of (actual − N0) on team shape is under 0.5 or its interval includes zero.

**Protocol FP5 (playing to the score).**
1. PA rows 1998-2014. Lead bins and inning groups as defined. Keep only batters who started the game (lineup columns) for the main run; all batters as a second run.
2. Model run value per PA as batter-season effect + pitcher-season effect + platoon + an interaction term (product of the two effects) + lead-bin × inning-group effects. Fit by alternating least squares (numpy), leave-own-game-out for the player effects to avoid the leak W18 and W19 found.
3. Report bin effects with a bootstrap over games. Repeat on 2015-2025 with the fit-period bins frozen.
4. Faces (ii) and (iii): rate of `di`, and share of outfield hits that are singles, by lead bin in innings 7+; Savant 2023-2025: outfielder start depth is not public, so use hit type against launch speed and angle (same batted ball, different margin).
5. Apply the frozen bin baseline as a context to v2; per-stint team totals on three targets; calibration slope. Largest hitter and pitcher moves listed (top and bottom 10 of our own stat).
6. Refuted if the held-out ≥6 effect is inside ±0.005 runs per PA after the interaction term, or flips sign.

**Protocol FP4 (pitcher's run price).**
1. For each pitcher-stint take v2's context-neutral runs saved per batter faced. Expected runs per game with him pitching = league runs per game − his runs saved per nine (starters: his innings share of the game; relievers: per appearance).
2. Runs per win for his innings = the league figure × (expected total runs ÷ league total runs)^0.713, keeping v2's half-inning term.
3. Rescale within league-season so pitchers' total wins are unchanged. Hitters and fielders untouched.
4. Per-stint team totals, three targets, paired bootstrap. Because N0 and N2x share the PythagenPat arithmetic, headline the change on actual wins and show the others beside it.
5. Refuted if the miss on actual wins does not fall and the calibration slope (0.91 in v2) does not move toward 1.

## Threats

- **Target dependence.** FP1, FP2 and FP3 change the runs-to-wins step. BaseRuns-type targets cannot see them and Pythagorean targets share arithmetic with FP4. Each must be read on all three targets.
- **Clutch by another name.** Shape does not repeat. If the owner's "luck-stripped" rule covers how production falls across games, FP1 and FP2 are out of WAR by rule and remain descriptive stats.
- **In-sample probes.** The win table in FP1 and the weights in FP3 were built and read on the same 2010-2014 games. The team correlations (0.21, 0.09) are optimistic.
- **Model artifacts.** `dwe` comes from the prior study's win-expectancy table; I did not audit it. The FP3 bootstrap interval is too narrow. The FP5 result may be a non-additive batter-pitcher effect.
- **Double counting.** FP1 with FP4 both re-price a starter's runs; use one harness. FP3 with FP2 pull in opposite directions for sluggers; never apply one without the other. FP8 must not also charge the substitute.
- **Multiple comparisons.** About 14 numbers were examined, six quoted. Nothing here is a test.
- **Coding risk.** Starter runs in the probe ignore runners left on base. Limbo spells are inferred from gaps, not rosters.
- **Memory claims.** Statements about the sites' methods, older research and rule dates are marked [memory] and were not checked.

## Next

- Build one "game-denominated" harness (FP1, FP2, FP4 together), since all three are the same question: what is this player's game line worth in wins with average teammates? One build answers three ideas and shows the owner exactly what a win-based tier would look like beside the run-based WAR.
- Run FP3 on the events files: cheap, and it checks an assumption (one runs-per-win figure for every event) that every WAR relies on.
- Run FP5 with the interaction term; either result is publishable on a fan site.
- Ask the owner one question: is the spread of a player's production across games part of what WAR should reflect (Arrieta as it happened), or part of the luck the target strips?
- Roster-limit ideas (FP7, FP8, FP10) need daily rosters and transactions from the MLB Stats API; worth one polite download only if the owner wants roster-level value on the site.
