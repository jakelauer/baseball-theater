# Round-3 ideation through one lens: machinery borrowed from other sports and fields

## Summary (max 250 words; the lead reads this first)

I propose 13 ideas (R3A-1 to R3A-13). Each takes a tool that works somewhere else (hockey's on-ice shot residuals, chess engines grading moves, golf's strokes-gained, finance's portfolio risk, causal-inference natural experiments, epidemiology's dose-response, network centrality, game theory's minimax) and maps it onto Retrosheet and Savant data. None repeats an IDEAS.md row. Where one twists a refuted idea, I say why the refutation does not apply. I ran 8 tiny probes. They are exploratory, with no held-out seasons, and about 15 statistics were looked at, so multiple comparisons apply.

What the probes showed:
- **The run-expectancy table is blind to who bats next.** In non-DH games (2016-19), the state a batter leaves with a pitcher on deck yields 0.133 fewer runs than the table says (interval 0.121 to 0.147; 16,725 PAs). With any other hitter on deck the gap is +0.003. Slot 8 drew +1.2 intentional walks per 100 PA more than slot 7 without the DH, about 0 with it, and the gap vanished in 2022. **Credit that the defence's choice created sits on the NL 8-hitter.** This is the cheapest decisive test on the list.
- **Ordinary lineup "protection" is null.** The on-deck hitter's quality does not change the zone rate a batter sees (2025: +0.0005 per +0.100 wOBA, interval −0.004 to +0.005).
- **The 100-pitch hook is a smooth ramp, not a cliff**, and the bullpen-fatigue instrument is weak (−1.2 points of pull rate per 30 pitches thrown the day before). Grading a manager's hook by a causal design is underpowered.
- **Weather exposure is real but small**: 0.5 runs per 600 PA for a 1 SD hitter, 0.9 at the 95th percentile.

Top four to test: R3A-1 (fielder conversion plus-minus), R3A-6 (on-deck debt), R3A-5 (rule changes as planted truth), R3A-12 (support-neutral start value).

## Verdict table

All ideas are **proposed**. "Probe" is a sub-minute exploratory look, not a test.

| idea id | status | one-line evidence |
| --- | --- | --- |
| R3A-1 Fielder conversion plus-minus (hockey on-ice) | proposed | not probed; data on hand (Savant 2024-25 has fielder_2..9 on every pitch) |
| R3A-2 Personal-oracle swing grading (chess centipawn) | proposed | not probed |
| R3A-3 Strokes-gained day conditions (golf; temperature and wind) | proposed, probe says small | 0.030 runs per game per °F inside park-season; hitter exposure SD 2.1 °F → ~0.5 runs / 600 PA |
| R3A-4 Portfolio beta: platoon complementarity (finance) | proposed, likely ~0 | not probed; X4's team-level null is a warning |
| R3A-5 Rule changes as planted truth (difference-in-differences) | proposed | not probed; Savant 2022-23 still downloading; Retrosheet route needs nothing new |
| R3A-6 The on-deck debt (universal-DH natural experiment) | proposed, probe strongly positive on mechanism | −0.133 runs (−0.147, −0.121) state gap with a pitcher on deck; slot-8 IBB +1.2/100 PA only without DH |
| R3A-7 Send/hold oracle for runners and coaches (football 4th-down models) | proposed | not probed |
| R3A-8 Manager's hook by instrument (econometrics IV) | proposed, probe says underpowered | pull rate is a smooth ramp; instrument moves it 1.2 points per 30 pitches |
| R3A-9 Relay-chain Shapley (network centrality) | proposed, probe says small | 232 of 638 outs on hits in 2019 had a 3+ fielder chain (~8 per team-season) |
| R3A-10 Catcher workload dose-response (epidemiology) | proposed | not probed |
| R3A-11 Minimax gap in pitch mix (game theory) | proposed | not probed |
| R3A-12 Support-neutral start value (finance risk / win convexity) | proposed | not probed; ties to W14's "lumpier scoring" drift |
| R3A-13 Steal-pitch selection (runner picks his moment) | proposed | not probed |

Also probed: fielder's choices with no out and no error, which a "throw-decision centipawn" would grade. There were only 87 in 2019, so I dropped that idea for size.

## Details

Notation used throughout:
- **RE24 credit**: the change in run expectancy over a play, plus any runs that scored on it.
- **Residual**: what happened minus what an independent physical model expected.
- **Conservation**: credit moves between people and is never created.

Data paths are those in COMMON.md. The probe code is `agents/r3-analogies/probes.py`. Each probe is one function, run as `nice -n 19 python3 poc/value-discovery/agents/r3-analogies/probes.py <name>`.

### R3A-1 Fielder conversion plus-minus (hockey's on-ice residual; a better RAPM)

**(a)** A fan's pitch: "The shortstop whose teammates turn more hard-hit balls into outs when he's on the field, even on balls he never touches."

**(b) Definition.**
- Data: Savant pitch-level 2023-25, rows with a ball in play excluding home runs.
- **Expected value.** For each ball, the expected run value is the mean `delta_run_exp` in its bin. Bin by launch speed (2 mph), launch angle (3°), spray angle (`atan((hc_x−125.42)/(198.27−hc_y))`, 4°), batter stand, and batter sprint-speed tercile (`savant/sprint_<yr>.csv`, via the register). Cross-fit it: fit on odd `game_pk`, apply to even, and the reverse.
- **Residual.** r = `delta_run_exp` − expected, minus a cross-fitted venue mean (`home_team`). This is the park step that A2 says must come first.
- **Model A ("responsible only").** Regress r on an indicator for the fielder at `hit_location`.
- **Model B ("on-ice").** Regress r on 9 indicators per ball: every `fielder_2..9` id plus the pitcher. Use sparse ridge (`scipy.sparse.linalg.lsqr` with `damp`). Choose λ by 5-fold cross-validation grouped by game.
- **Help value.** A fielder's help value = Model B coefficient × balls with him on the field − Model A's share for the balls he was responsible for.

**(c) Mechanism.**
- OAA-style credit lands on one fielder per ball. Some outs are partly made by a teammate who never touches the ball: positioning calls, the first baseman's scoops on throws (the out is credited to the thrower's range), communication on pop-ups, the catcher's fielding of bunts and pop-ups.
- Basketball RAPM failed here (T5: split-half r 0.01 to 0.04) because it used **game-level team runs** as the outcome. That outcome has an SD of about 3 runs per game, and the same nine starters appear in almost every game.
- This design changes three things. The outcome is a **per-ball physics residual**, far less noisy. There are about 120,000 balls a season. Defensive substitutions, rest days and catcher rotation give the variation in who is on the field.

**(d) Conservation.** The residual is already the fielders' pot under A2. Model B only redistributes it among the eight fielders and the pitcher who were on the field. No run is added.

**(e) Cheapest decisive test.**
- Measure the out-of-sample R² gain of B over A, folds grouped by game, 2024-25.
- Measure the odd-versus-even-game reliability of the help value. That shows whether help is a real trait. It is not evidence about attribution.
- Independent check: a first baseman's help value vs his `scoop`-type plays on throws in the dirt (Savant OAA for 1B is a different measure). Team-level sum of B vs team OAA.
- **Refuted if** the held-out ΔR² is ≤ 0, or the help value's reliability is < 0.1.

**(f) Strongest case against.**
- The eight fielders are almost collinear. Ridge will just smear the team's residual over the regulars. That is the same failure as T5, one level down.
- OAA already bakes positioning into the catch probability, so "positioning help" is counted twice.

Rebuttal: the smear is checkable. A planted-truth version, using the synthetic-league tool (T10), shows whether ridge recovers a planted 1B scoop effect at this sample size. And positioning is in OAA's *expected* catch rate only through the fielder's starting spot. This model never uses the start spot. Concession: if the planted test fails, drop it.

**(g) Testability: high.** All data is on disk. One run takes a few minutes with sparse ridge.

### R3A-2 Personal-oracle swing grading (chess engine "centipawn loss")

**(a)** "Not 'did he chase?', but 'given *his* bat, was swinging the right move?'"

**(b) Definition.**
- For each pitch (Savant 2023-25), compute **EV_take** and **EV_swing**.
- **EV_take** = P(called strike | location, count, umpire) × value of the count transition to a strike + the rest × value to a ball. Reuse the zone model's strike probability (A14, S8).
- **EV_swing** = this batter's own expected run value of swinging at this location, pitch class and count. It is a smoothed surface fitted **leaving out the current game** (kernel over plate_x, plate_z, shrunk to his handedness-group surface).
- **Decision loss** = max(EV) − EV(chosen action), summed over a season. It is split into a **discrimination** part (d′: how well he separates good from bad pitches *for him*) and a **policy** part (criterion: how much he swings overall, against the best rate for each count). This is signal-detection theory.

**(c) Mechanism.** S6 ("eye runs") grades decisions against *league-average* swing outcomes. A weak hitter who correctly lays off pitches he cannot hit, but a star could, is scored as a bad decision-maker there. Nothing in WAR separates "chose well" from "executed well".

**(d) Conservation.** This is a relabelling *inside* the batter's own credit. It moves nothing between players, so it is a beyond-WAR stat. A share could later move to a hitting coach (non-player) if decision quality follows coaches. That is a test, not an assumption.

**(e) Test.**
- Is it real? Odd-even game reliability.
- Independent physical check: in-season bat-speed drops (`bat_speed`, injuries) should raise his swing *execution* loss while leaving decision loss flat.
- Follows-the-coach: within-player change in decision loss when the team's hitting coach changes. Coach names come from MLB Stats API team coaches. Stability assumption stated.
- **Refuted if** decision loss is just chase rate (r > 0.9 with S6's eye runs) or does not repeat.

**(f) Against.** The oracle is built from his own outcomes, so it is partly circular. Leaving out the game mitigates that but does not remove it. It may collapse onto S6 (S6 already correlates −0.85 with chase). Concession: likely 70%+ overlap with S6. The new part is the policy-by-count split.

**(g) Testability: high** (Savant on disk). Moderate coding effort.

### R3A-3 Strokes-gained day conditions (golf adjusts every round for that day's course)

**(a)** "A hitter called up in July shouldn't look better than an April regular just because the ball carries in the heat."

**(b) Definition.**
- Per game, take `temp`, `windspeed` and `winddir` from Retrosheet `gameinfo.csv`, and roof status (domes are fixed).
- Fit a run factor per °F and per wind component (out/in, relative to the park's orientation) inside park-season.
- Use physics as the cross-check: Statcast carry, i.e. `hit_distance_sc` residual given EV and LA, against temperature.
- Neutralise each PA's credit the way a park factor does: hitters −, pitchers +.

**(c) Mechanism.**
- Park factors remove the park's *average* weather. A player's own games deviate from that average through call-up timing, injuries, and day/night splits.
- Probe (`temp`, 2010-19, 24,294 games): +0.030 runs per game per °F inside park-season, which is about 0.3 runs per 10 °F [memory: Alan Nathan's carry estimates, roughly 3-4 ft per 10 °F, are consistent].
- A hitter's mean deviation from his parks' means has SD 2.1 °F (2019, 360 hitters with 200+ PA; p5 −2.8, p95 +3.6).
- So about 0.5 runs per 600 PA at 1 SD and 0.9 at the 95th percentile, before wind.

**(d) Conservation.** It moves credit from hitters to pitchers of the same game, like a park factor. No run is created.

**(e) Test.**
- Play-level independent check: carry residual vs temperature and wind.
- Player-level check: does a hitter's weather-adjusted rate depend less on the month he played in? Compare call-ups against regulars.
- Team totals cannot see it, because both teams share the weather (W1 logic).
- **Refuted if** the carry residual has no within-park temperature slope.

**(f) Against.** Small, and the per-game run slope is confounded with the calendar (September call-ups face expanded rosters). W17 showed that extra park detail barely helped. Concession: probably a 1-run correction for a minority of players. It is worth having because it is cheap and context-neutral by construction.

**(g) Testability: high** (gameinfo on disk).

### R3A-4 Portfolio beta: platoon complementarity (finance: diversified assets beat correlated ones)

**(a)** "A lefty-masher on a team that can't hit lefties wins more games per run than the same bat on a team that already crushes them."

**(b) Definition.**
- Per team-game, take a player's credited runs r_ig and his teammates' credited runs R_−ig.
- A game's win value W(runs for, runs against) comes from a neutral game-level run distribution (Pythagorean-per-game, or an empirical table).
- Marginal win value = Σ_g [W(R_g) − W(R_g − r_ig)], against its linear counterpart. The gap is his "diversification" term.
- Report it split by the opposing starter's hand, the structural channel.

**(c) Mechanism.** Wins are concave in runs. Runs that arrive when teammates are cold are worth more.

**(d) Conservation.** Game wins are fixed. Allocate them by Aumann–Shapley inside each game (M14's machinery) so the terms sum to the game's win. This depends on teammates, so it is **not** context-neutral WAR. It is a **team-fit stat** (beyond WAR) for roster decisions.

**(e) Test.**
- Repeatability for players who stay on the same team.
- Does it vanish for movers? It should, if it is fit and not skill.
- **Refuted if** the stayers' year-to-year r < 0.1, or the hand split shows nothing.

**(f) Against.** X4 showed team-level blowout waste is luck, and S15 shows streaks match a coin flip. The covariance of a player with his teammates is mostly noise. Concession: I expect the overall term to be ~0. Only the platoon channel has a structural reason to exist. **Labelled: probably wrong, but it matters for trades if right.**

**(g) Testability: medium.** Credit tables per play exist (`credit/bat.parquet`). The game-level allocation is new code.

### R3A-5 Rule changes as planted truth (causal difference-in-differences)

**(a)** "When the league changed one rule, the credit should have moved only for the players that rule touched."

**(b) Definition.** A rule change moves one physical channel and leaves the others alone. A correct split must put the shock on the player who owns that channel. Three shocks:
1. **2023 pickoff limit and bigger bases** (steals).
   - Exposure: each pitcher's 2022 throw-over rate. Count Retrosheet pitch-string codes `1`/`2`/`3` (pickoff throws [memory: Retrosheet pitch codes]) per pitch with a runner on first.
   - Change: his steal-credit change 2022→2023 per opportunity.
   - Prediction for a correct split: pitchers' Δ falls with exposure. A **catcher's** Δ shows **zero slope** on the exposure of the pitchers he caught, once his pop time is held fixed (`savant` poptime, where available).
   - A slope on catchers means the system leaves pitcher-owned value on catchers (or the reverse). That is a direct check on A11's unsettled 0.35-0.40.
2. **2023 shift ban** (positioning).
   - Exposure: the pitcher's 2022 share of pulled grounders allowed into a shifted infield (`if_fielding_alignment`).
   - A system that leaves positioning on pitchers shows a pitcher Δ that tracks exposure. A2's physics rule should show none.
3. **2022 universal DH**: see R3A-6.

**(c) Mechanism.** These are the only experiments in the data where the "truth" of which channel changed is known from outside. That makes them planted truth, like T10, but real.

**(d) Conservation.** A test, not a credit.

**(e) Test.**
- Within-player first differences across the rule year, regressed on pre-rule exposure.
- Placebo: the same regression on the 2021→2022 and 2023→2024 transitions.
- **The stability assumption is stated.** The player is assumed to perform the same in both years apart from the rule. That bias is the same for both splits under comparison, because only the *contrast* between pitcher and catcher slopes is read.
- **Refuted (as a test) if** the placebo slopes are as large as the rule-year slopes.

**(f) Against.** 2023 changed three things at once (pitch clock, bases, shift ban), and the pitch clock also affects steals through pitcher tempo. Concession: the steal shock is confounded with the clock. Use pickoff exposure, which the clock does not target as directly, and report the clock as an unremoved confounder. Year-to-year noise in a pitcher's steal credit is large, so power may be the real limit.

**(g) Testability: medium-high.** The steal part needs only Retrosheet. The shift part waits for the Savant 2022/2023 downloads.

### R3A-6 The on-deck debt (universal-DH natural experiment; a twist on lineup "gravity")

**(a)** "Before 2022 the NL #8 hitter was walked on purpose because the pitcher was next. WAR paid him for it."

**(b) Definition.**
- For each PA (Retrosheet 1998-2025), flag **pitcher on deck**: the next PA in the same half-inning has `bat_f == 1`. The better version uses the l1..l9 lineup columns to name the on-deck man even when the inning ends.
- Compute a **lineup-aware state value**: realized runs to the end of the inning from each base-out state, split by on-deck type.
- **On-deck debt** = Σ over the batter's PAs of (RE24 credit with the league table − RE24 credit with the on-deck-aware table). Report the intentional-walk part separately.

**(c) Mechanism and probe.**
- In non-DH games (2016-19), the state a batter leaves with a pitcher on deck is worth **0.133 fewer runs** than the league table says (interval −0.147 to −0.121; n 16,725). With a non-pitcher on deck the gap is +0.003.
- Slot 8 drew +0.70 to +1.22 more walks per 100 PA than slot 7 in non-DH games, nearly all intentional (+1.1 to +1.5 IBB per 100). In DH games the gap is −0.5 to +0.4. After the 2022 universal DH it is −0.3 to −0.5.
- The ordinary "protection" version is null. In 2025, a better on-deck hitter does not change the zone rate (+0.0005 per +0.100 wOBA, interval −0.004 to +0.005; 626,144 pitches, batter-demeaned, count-demeaned, clustered by game).
- So "gravity" exists only at the extreme, where the next hitter is a pitcher. There it is a **defensive choice** exploiting a teammate's weakness. A lineup-blind table pays it to the 8-hitter and charges it to the pitcher-batter.

**(d) Conservation.**
- The 8-hitter's excess credit comes out of him and goes back to the pitcher-batter. The pitcher-batter was charged for inheriting a state "worth" more than it was.
- Or it is booked as lineup-slot context, the way a park is. That is the owner's choice. The neutral reading treats it as context, since the 8-hitter's walk is a walk.
- Either way the team total is unchanged.

**(e) Test.**
- Player-level natural experiment: same NL hitters who batted 8th in 2021 and 2022. Do their walk and IBB credit fall to the AL 8th-hitter rate when the pitcher leaves the on-deck circle? Control: AL 8th hitters, same years.
- Second test: NL 8-hitters who moved to the AL before 2022 (follows-the-player, stability assumption stated).
- Play-level: realized subsequent runs vs table value, as probed.
- **Refuted if** the 2022 DiD shows no drop in the 8-hitters' walk value.

**(f) Against.** It is pre-2022 NL only and shrinking. The net per-PA credit error needs the pre-state's gap as well as the post-state's. I measured only the post-state, and the 8-hitter also *starts* from a state the table over-values, so part of it nets out. Size per player is perhaps 1 to 3 runs a season for NL #8 hitters. Concession: not large. But it is a clean, decisive, already-in-the-data case of a teammate split being wrong, and it matters for comparing pre-2022 NL catchers and shortstops (who often batted 8th) with AL ones.

**(g) Testability: high.** Retrosheet on disk; the probe took under a minute.

### R3A-7 Send/hold oracle (football's fourth-down decision models)

**(a)** "Grade every 'send him home' against what the runner, the arm and the ball said the odds were."

**(b) Definition.**
- Take every advancement opportunity on an outfield hit: runner on 2nd on a single, runner on 1st on a single or double.
- P(safe | runner sprint speed, fielder arm strength (Savant arm leaderboard), fielding distance from the plate (from hc_x/hc_y), hang time, outs), fitted on attempts.
- Break-even from RE: RE(safe) and RE(out) against RE(hold).
- **Decision value** = E[RE | chosen] − max over actions of E[RE], using P(safe), not the result.
- **Execution** = realized − expected.
- Runner states come from Retrosheet (`br*_pre/post`, `brout*`) joined to Savant by game, inning and PA order.

**(c) Mechanism.** The runner's credit (A8: 0.85 of advancement) mixes his legs and a decision usually made by the third-base coach (non-player staff). Football's fourth-down models show that systematic decision errors exist and persist [memory: e.g. Romer 2006, "Do Firms Maximize?"].

**(d) Conservation.** The decision part comes out of the runner's advancement credit and goes to the coach (named as non-player value), or stays with the runner if it follows him.

**(e) Test.**
- Follows-the-coach vs follows-the-runner. When a third-base coach changes teams (MLB Stats API coaches by season), does the team's decision loss follow him? Stability assumption stated.
- **Refuted if** team decision loss does not repeat (r < 0.1), or follows runners only.

**(f) Against.** Retrosheet does not record "held". A hold is just one base gained. Opportunities must be inferred, and the selection is severe: coaches only send when it is clearly safe, so the observed P(safe) is extrapolated for holds. The per-team stakes may be 1 to 2 runs. Concession: real but probably small; the identification is fragile.

**(g) Testability: medium** (the join and the inferred opportunities are the risk).

### R3A-8 Manager's hook by instrument (econometrics: regression discontinuity / IV)

**(a)** "Was pulling the starter at 100 pitches right? Use the days the manager *couldn't* pull him to find out."

**(b) Definition.**
- Decision: whether the starter starts the next inning, after a completed inning at 85-115 pitches.
- Outcome: next-inning runs (neutral RE).
- Instruments: the 100-pitch threshold (fuzzy regression discontinuity), and the prior day's bullpen pitches (a tired bullpen keeps the starter in).

**(c) Mechanism.** S13 found per-decision grades "mostly measure the roster". An instrument removes the roster.

**Probe** (Retrosheet 2016-19):
- The pull rate rises smoothly: 41% at 90-92 pitches, 52% at 93-95, 66% at 96-98, 74% at 99-101, 80% at 102-104. There is no cliff, so the discontinuity design has nothing to bite on.
- Next-inning runs near the threshold: 0.483 when the starter stayed (0.448, 0.520) vs 0.469 when he was pulled (0.443, 0.492). This is naive and confounded.
- The bullpen instrument moves the pull rate by −1.2 points per +30 pitches the day before (n 8,879). That is a weak first stage, needing roughly 100 times this sample for a usable run estimate.

**(d) Conservation.** The manager's value = expected runs (chosen) − expected runs (alternative). It moves out of the pitcher who threw that inning, so it is never added.

**(e) Test.** IV estimate on 1998-2025 with all fatigue instruments combined. **Refuted (as a design) if** the first-stage F < 10, as the probe suggests.

**(f) Against.** The probe already argues against it. Concession: low testability. Kept so nobody else spends a week on it.

**(g) Testability: low.**

### R3A-9 Relay-chain Shapley (network centrality: credit for the middle of the chain)

**(a)** "The cutoff man gets nothing today when a perfect relay throws out a runner at the plate."

**(b) Definition.**
- Outs on the bases on hits, using Retrosheet `fseq` (e.g. `926`, `9456`).
- Kill probability given hit location, runner speed, and outfielder arm.
- Split the runs above expected along the chain by Shapley over {outfielder, relay man, receiver}. Characteristic values come from kill probabilities, with and without each link's arm quality (Savant arm strength exists for infielders too).

**(c) Probe:** in 2019, 638 hits had an out on the play, and 232 of those had a chain of three or more fielders. That is about 8 per team-season, at roughly 0.6 runs each.

**(d) Conservation.** Out of the outfield assist credit (A16) and the receiver's putout.

**(e) Test.** Does the relay man's arm add explanatory power for kills beyond the outfielder's arm and the runner's speed? **Refuted if** not.

**(f) Against.** Tiny: perhaps 1 run for the best middle infielder. And chains also include throws that the scorer records only when an out happens. Concession: low value.

**(g) Testability: medium.**

### R3A-10 Catcher workload dose-response (epidemiology)

**(a)** "Does catching a fifth straight day cost strikes, and is that the catcher's fault or the manager's?"

**(b) Definition.**
- Per catcher-game, compute consecutive games caught, day-after-night, and innings caught in the last 7 days (Retrosheet `f2` per event; gameinfo `daynight`).
- Per pitch: framing residual from the zone model (A14), blocking from WP/PB chances, and pop time on steal throws.
- Fit a dose-response curve with catcher fixed effects.

**(c) Mechanism.** Reflective WAR rightly keeps a tired catcher's worse framing on him. The part of the loss that is *predictable from workload* reflects the manager's choice not to rest him.

**(d) Conservation.** A manager ledger (the owner's manager WAR) would take the expected fatigue loss *out* of the catcher's credit and charge the manager (non-player). The backup catcher's value as rest insurance could get a matching share.

**(e) Test.**
- Play-level: called-strike probability on borderline pitches vs workload, within catcher.
- Does the team's workload-loss total follow the manager across teams? Stability assumption stated.
- **Refuted if** the slope is ~0 per extra consecutive day.

**(f) Against.** Managers rest catchers *because* they are tired, which pushes the measured slope toward zero. Framing is a stable skill (A14 r 0.64). Concession: expect a small slope. The bias is in a known direction, so a positive finding would be conservative.

**(g) Testability: high.**

### R3A-11 Minimax gap in pitch mix (game theory)

**(a)** "In equilibrium every pitch in a pitcher's mix should be equally good. The gap shows runs left on the table, and maybe who's calling them."

**(b) Definition.**
- Per pitcher × count group × batter hand, compute the run value per pitch type (`delta_run_exp`, shrunk), fitted on other games.
- Gap = usage-weighted spread of the per-type values.
- Decompose by catcher for the same pitcher in the same season.

**(c) Mechanism.** Mixed-strategy equilibrium implies equal payoffs [memory: Kovash & Levitt 2009 found MLB pitchers deviate from minimax]. A persistent gap is a calling or execution error.

**(d) Conservation.** It moves credit between pitcher and catcher, never adds any.

**(e) Test.** A catcher term within pitcher (same pitcher, different catchers). **Refuted if** the catcher term's reliability is ~0.

**(f) Against.** Per-type run values are very noisy, needing thousands of pitches per cell. X5 and X6 (unpredictability, tunnelling) were nulls. H16 is close. Concession: this differs from X5, because it measures payoff balance, not entropy. But power is the likely killer.

**(g) Testability: medium.**

### R3A-12 Support-neutral start value (finance: the same mean with a different risk is a different asset)

**(a)** "Two starters allow the same runs per nine. One does it with steady 3-run starts, the other with shutouts and blow-ups. They didn't win the same number of games."

**(b) Definition.**
- Per start, take the starter's credited runs while in. Use the WAR v2 sequencing-neutral per-play credit, plus his share of inherited runners.
- Convert each start to a win value against a **neutral** offence and bullpen: a league-average distribution of runs scored, a neutral park, and league-average relief for the remaining outs. This is support-neutral W-L [memory: Michael Wolverton's SNWL at Baseball Prospectus].
- **Premium** = Σ per-start win values − linear runs-to-wins of his season total.

**(c) Mechanism.** Win probability is S-shaped in runs allowed. A blow-up start "wastes" runs, and a steady pitcher spends them where they decide games. Neither site's WAR converts per start [memory]. W14 found lumpier scoring explains −0.035 of the runs-per-win drift, with only a quarter of it given a mechanism. Per-start convexity is a candidate for part of the rest.

**(d) Conservation.** If team totals must be kept, renormalise inside the team: the premium comes out of teammates' linear conversion. Unrenormalised, it is a different runs-to-wins step, which *can* be graded at team level.

**(e) Test.**
- Full-season per-stint team accounting against actual wins, pooled 2015-25 (nothing fitted).
- Does the team sum of premiums explain the actual-minus-expected gap, and does it reduce the calibration over-spread (W11)?
- Player level: year-to-year r of the premium. It is reflective either way, but if it repeats it is a style.
- **Refuted if** the correlation with the luck gap is ≤ 0.05 and the team miss does not fall.

**(f) Against.** The hook caps blow-ups (the bullpen absorbs them), so the variance partly belongs to the manager and the relievers. X4 found team blowout waste is luck. Concession: it may be pure luck. Even so, a reflective WAR graded on actual wins may legitimately include luck that happened. The owner should rule.

**(g) Testability: high** (per-play credit exists; one script).

### R3A-13 Steal-pitch selection (picking your moment, as hockey players pick zone entries)

**(a)** "Great base stealers don't just run fast. They run on the right pitch."

**(b) Definition.**
- Steal attempts: Retrosheet pitch strings mark the pitch the runner went on (`>`).
- Join to Savant by game, at-bat and pitch number to get pitch type, count and location.
- P(success | runner speed, catcher pop time, pitcher time-to-plate leaderboard, pitch type, location, count).
- **Choice skill** = the runner's share of attempts on favourable pitches and counts, valued at the success-probability gain.

**(c) Mechanism.** Breaking balls and low pitches lengthen the catcher's exchange. A runner (or dugout) that times attempts to them gains success the A11 split hands to the battery.

**(d) Conservation.** Out of the pitcher and catcher steal credit, to the runner. Or to the manager, if it follows the dugout.

**(e) Test.** Play-level: does the pitch-type effect on success exist with runner and catcher fixed? Is the runner's favourable-attempt share reliable odd-even? Does it follow the runner or the manager when either moves? **Refuted if** the runner's share does not repeat.

**(f) Against.** Runners commit on first movement, before the pitch type is known, so they can only pick counts. Counts are called from the dugout. Concession: reframe as count-picking. The pitch-type part is mostly luck unless it is a pitcher tell.

**(g) Testability: medium** (the pitch-level join is fiddly).

### Considered and dropped

- Football-style EPA with opponent adjustment (W19 already refuted a per-opponent schedule).
- Cricket resource and "partnership" metrics (N11 already proposed).
- Survival analysis of the plate appearance (it is the count ledger, S5).
- Option pricing for bench flexibility (it is H18 in different words).
- Throw-decision centipawn for fielders' choices (87 no-out choices in 2019: too few to matter).
- Credibility-theory shrinkage (it is prediction, not reflection).

## Ranking (testability-weighted value) and top four

Ranked: R3A-1, R3A-6, R3A-5, R3A-12, R3A-3, R3A-10, R3A-2, R3A-7, R3A-4, R3A-11, R3A-13, R3A-9, R3A-8.

### Protocol 1: R3A-1 fielder conversion plus-minus

**Data.**
- `data/savant_pitch/{2024,2025}.parquet`, with 2023 too once present (all post-shift-ban, so alignment rules match).
- Rows: `type == "X"` and `events != "home_run"`, regular season.
- Columns: `game_pk`, `home_team`, `stand`, `launch_speed`, `launch_angle`, `hc_x`, `hc_y`, `hit_location`, `delta_run_exp`, `batter`, `pitcher`, `fielder_2..9`.
- Sprint speed: `$WARDATA/savant/sprint_<yr>.csv`, joined on MLBAM id (rows missing speed get a "unknown" tercile).

**Steps.**
1. Spray angle as in (b). Bins: EV 2 mph, LA 3°, spray 4°, stand, speed tercile. Missing EV/LA rows go to their own bin keyed by `bb_type`.
2. Cross-fit the expected value: odd `game_pk` → even and the reverse. The bin mean of `delta_run_exp` needs at least 20 balls, otherwise back off to coarser bins (EV 4, LA 6, spray 8).
3. Residual r, then subtract the cross-fitted `home_team` mean residual.
4. Build two sparse designs:
   - A: one column per fielder id, set to 1 only for the `hit_location` fielder (hit_location 1-9 maps to pitcher/fielder_2..9; balls with no hit_location go to the pitcher column).
   - B: 1 for all eight fielders plus the pitcher.
5. Ridge by `lsqr(damp=√λ)`. λ grid {10, 30, 100, 300, 1000, 3000}, chosen by 5-fold cross-validation grouped by `game_pk` (folds seeded 20261130), fitted on 2024 only.
6. Report on 2025:
   - held-out R² for A and B (λ from 2024);
   - per-fielder "help" = B − A credit;
   - odd-even game reliability of help for fielders with ≥ 300 balls on the field;
   - team sum of B vs team OAA (`oaa_2025.csv`).
7. **Planted truth.** Add +0.03 runs to r on every ball where one chosen first baseman is on the field and the ball went to the infield. Rerun and report the recovered share.

**Call it supported if** held-out ΔR² > 0 with a game-bootstrap interval excluding 0, help reliability ≥ 0.3, and the planted effect is recovered at ≥ 50%. Otherwise refuted.

**Runtime:** a few minutes, under 2 GB.

### Protocol 2: R3A-6 on-deck debt

**Data.** `$WARDATA/events/<yr>.parquet` (1998-2025; columns as in `probes.py probe_ondeck_re`) plus gameinfo `usedh`. Exclude 2020, or flag it.

**Steps.**
1. Name the on-deck batter from Retrosheet `l1..l9` and `lp` in the raw plays CSV: on-deck = l(lp mod 9 + 1). A pitcher is anyone whose `bat_f` is 1 in his own PAs that game. This fixes the probe's crude version, which saw the on-deck man only when the inning continued.
2. Build an RE table by (base-out state × on-deck-is-pitcher), fitted on 1998-2014. A pre-state's value also depends on who bats in two places, so condition on the number of batters before the pitcher's spot (0, 1, 2, 3+).
3. Per PA, debt = RE24 credit under the league table − RE24 credit under the lineup-aware table. Sum per batter-season and per pitcher-batter-season. Check the team sum is 0 to 1e-9.
4. Report the size distribution (1998-2014 fit, 2015-2021 test), the IBB share of debt, and the top and bottom 10 player-seasons (our own numbers only).
5. **Decisive DiD:** NL hitters with ≥ 150 PA in slot 8 in both 2021 and 2022, against AL slot-8 hitters, comparing walk-plus-IBB credit per PA. Bootstrap over players, seed 20261130.
6. Placebo: the same contrast for slot 6.

**Supported if** the NL slot-8 drop in 2022 exceeds the AL change with an interval excluding 0, and the slot-6 placebo is ~0.

**Owner choice to put to the lead:** book the debt as context (like a park) or move it to the pitcher-batter.

### Protocol 3: R3A-5 rule changes as planted truth (steal channel)

**Data.** Retrosheet raw plays 2021-2024: `pitches`, `br1_pre`, `sb2`, `cs2`, `pko1`, `pitcher`, `f2`. Pop time from `$WARDATA/savant` if a poptime file exists; otherwise skip that control and say so.

**Steps.**
1. 2022 exposure per pitcher = pickoff throws (pitch codes `1`, and `+1`, i.e. catcher pickoffs, kept separate) per pitch with a runner on first and second base open. Require ≥ 150 such pitches.
2. Steal credit per opportunity per pitcher and per catcher, for 2022 and 2023, under the current split (A11 catcher share 0.375) **and** at catcher shares of 0, 0.375, 0.75.
3. Regress pitcher Δ(2023 − 2022) on exposure.
4. For catchers, regress Δ on the 2023 opportunity-weighted exposure of his pitchers, with the catcher's own 2022 credit as a control for regression to the mean.
5. Placebos: the same regressions for 2021→2022 and 2023→2024.
6. A correct catcher share is one where the catcher slope is 0 in the rule year. Report the share that zeroes it, with a bootstrap over pitchers and catchers.

**State:** the stability assumption, the pitch-clock confound, and the number of shares tried (3).

**Supported (as a test) if** the rule-year pitcher slope is negative and its interval excludes the placebo slopes.

### Protocol 4: R3A-12 support-neutral start value

**Data.** The WAR v2 per-play pitcher credit (or prior `credit/` tables if v2 per-play output is not on disk), events for starters, and team_targets.

**Steps.**
1. Per start, compute runs charged = credited runs while in + inherited-runner share, and outs recorded.
2. Neutral win value of a start = P(win), under a neutral offence: league-season runs-scored distribution, built empirically from team-game runs, park-neutralised. The remaining (27 − outs) outs are pitched by a league-average bullpen at the league-season rate, with Poisson-Gamma inning runs fitted on 1998-2014.
3. Premium = Σ start win values − (season runs → wins by the linear rule used in WAR v2).
4. Team sum per stint.
5. Against actual-minus-expected wins, 2015-2025 pooled: correlation and the change in typical miss when premiums are added, with a team-season bootstrap.
6. Player year-to-year r for pitchers with ≥ 20 starts in both seasons.

**Refuted if** the correlation is ≤ 0.05 and the miss does not fall. Report also against BaseRuns+ and Pythagorean-on-runs targets (target sensitivity).

## Threats

- **Probes are exploratory.** About 15 statistics were looked at across 8 probes; nothing was held out. The R3A-6 gap is large relative to its interval, but its *net* per-PA credit effect is not yet measured (pre-state gap missing).
- **Crude probe coding.**
  - The on-deck probe used "next PA in the same half-inning", which drops inning-ending PAs.
  - The `rest` runs sum uses the event table's `runs` column, which I assumed is runs scored on that play.
  - The temperature slope is confounded with calendar.
  - Hook innings are inferred from the pitcher on the first event of each inning.
  - Some 2019 FC counts looked low (535 FC plays). The Retrosheet `fc` flag may be narrower than the scorer's FC, so the drop of the throw-decision idea is soft.
- **Overlap risks:**
  - R3A-2 may collapse onto S6.
  - R3A-11 sits near H16 and X5.
  - R3A-1 near A2 (it is built on A2's residual, so it must not re-credit what A2 already moved).
  - R3A-13 near A11.
- **Context-neutrality.** R3A-4 and part of R3A-6 depend on teammates. They are labelled team-fit and context respectively, never WAR terms by default.
- **Stability bias.** R3A-5, -7 and -10's follows-the-coach/manager arms assume stable performance across the move. Each protocol says so.

## Next

Run protocols 1 and 2 first: both are on-disk, under 15 minutes, and decisive either way. Then:
- Run protocol 3 once Savant 2022/23 land, for the shift arm.
- Put the R3A-6 booking question (context vs move to pitcher-batter) to the owner.
- Ask the owner whether a reflective WAR graded on actual wins may keep start-level convexity "luck" (R3A-12).
