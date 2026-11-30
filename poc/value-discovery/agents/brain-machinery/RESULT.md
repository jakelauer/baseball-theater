# Brainstorm B: attribution machinery

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

Nineteen ideas for splitting credit so that every run is credited once. All are **proposed**, none is tested to the lab's standard. Four small checks were run on fitting seasons only (2010–2014, or 2014 alone); they are base rates, with no held-out test and no intervals unless stated.

What the checks showed:

- **The count is the most repeatable thing a pitcher or hitter does.** Splitting each plate appearance into "getting to the final count" and "the last pitch", the first part is only 2% of the variance but repeats at r = 0.75 between halves of 2014. The last pitch repeats at 0.11 (pitchers) and 0.32 (hitters). (M1)
- **Ground balls look like the fielders' business.** A pitcher's ground-ball results, measured against his own team's, show no repeatable signal; on fly balls he shows some. One global pitcher/fielder share is probably wrong by type. (M5)
- **About two-thirds of the "over-spread" problem may be innings good teams never bat.** Teams bat 0.86 fewer half innings per extra win. (M12)
- **Batter and pitcher quality add up almost linearly.** The interaction is 0.005 to 0.010 runs per plate appearance, about one to two standard errors. Shapley splitting of that interaction is not worth building. (M8)

The idea I rate highest is not a stat but a test: **M11**, which scores a WAR on roster changes within a team. The prior test could not see within-team credit moves; this one can.

Top six: M12, M11, M5, M1, M15, M3.

## Verdict table

| Idea | Status | One-line evidence |
| --- | --- | --- |
| M1 Count-battle ledger | proposed | 2014: count part is 2% of variance, split-half r 0.75; last pitch r 0.11 / 0.32 |
| M2 Stage ledger for contact | proposed | No check; needs Savant pitch data |
| M3 Catcher's share of the count | proposed | 2014: a 300-BIP pitcher has a median 160 balls in play without his team's main catcher |
| M4 Umpire-neutral credit | proposed | No check; `umphome` and `pitches` exist |
| M5 Pot split by batted-ball type | proposed | 2010–14: pitcher signal vs own team about 0 on grounders, positive on flies |
| M6 Pot carve-outs (arms, errors, double plays) | proposed | No check |
| M7 BLUP ledger (conserving RAPM) | proposed | Additivity check supports an additive model |
| M8 Shapley duel credit | proposed | Batter-pitcher interaction 0.005–0.010 ± 0.005 runs/PA: small |
| M9 Inning Shapley (order-free sequencing) | proposed | No check |
| M10 Stretch tax (skill-only sequencing) | proposed | No check; prior clutch reliability was 0 |
| M11 Roster-change attribution test | proposed | No check; a main shortstop is absent for 25% of his team's balls in play |
| M12 Per-inning win curve | proposed | 2010–14: −0.86 half innings batted per win, r −0.94 |
| M13 Noise budget | proposed | 1998–2014: real run difference on credited runs, slope 0.936 (0.915, 0.955) |
| M14 Aumann–Shapley exact additivity audit | proposed | No check |
| M15 Replacement level from stand-ins | proposed | No check |
| M16 Estimated steal split with deterrence | proposed | No check |
| M17 Deployment-neutral baselines | proposed | No check |
| M18 Shift-ban experiment | proposed | No check |
| M19 Pitcher-paired fielder WOWY | proposed | 2014: median 80 balls in play without the main shortstop, 133 without the main centre fielder |

## Details

### Terms

- **Run expectancy (`re_pre`, `dre`):** the runs a team scores on average from a base-out state to the end of the inning; `dre` is what one play changed.
- **Linear weight:** an event's average `dre` over the season.
- **Pot:** on a ball in play, the play's value beyond the usual value for that batted-ball type. The prior study gives fielders `φ = 0.465` of it and pitchers the rest [read: poc/war/REPORT.md §3.2].
- **Split-half reliability:** measure a player in two random halves of his games; the correlation says how much of the number is the player and how much is chance.
- **Other-half test:** the prior study's headline test. WAR from half A, playing time from half B, scored against team expected wins in half B [read: poc/war/REPORT.md §4.3].
- **`$WARDATA`:** the read-only data folder named in COMMON.md.

### Exploratory checks run

Scripts: `explore1.py`, `explore2.py` (each under 10 seconds). All on seasons inside the 1998–2014 fitting window. Game halves are odd/even by a hash of `gid`. Four checks, one variant each; nothing was tuned.

**Check A, pot by batted-ball type (2010–2014, 150 team-seasons).** Pot per ball in play, by `bbt`. "Covariance" is between a unit's two halves, in units of 10⁻⁴ runs² per ball; it estimates the real spread.

| Type | Team covariance (r) | Pitcher minus his team, covariance (r, n) | Rough fielders' share |
| --- | --- | --- | --- |
| Ground (G) | 0.80 (0.32) | −0.07 (0.00, n = 667) | about 1.0 |
| Fly (F) | 1.33 (0.39) | 0.62 (0.04, n = 433) | about 0.7 |
| Line (L) | 1.15 (0.18) | −4.33 (−0.16, n = 48) | unusable, too few |

Limits: pitchers needed only 60 balls of the type per half; the team mean includes the pitcher; no intervals; the "share" treats all team signal as fielding, which also holds park and positioning.

**Check B, unplayed half innings (2010–2014).** Half innings batted minus fielded, per team-season: SD 10.2, correlation with wins −0.94, slope −0.86 per win.

**Check C, additivity (2010–2014, non-pitcher batters).** Batters and pitchers sorted into thirds by linear weights per PA in one half (150+ PA); outcomes read in the other half. The gap between good and weak hitters widens against bad pitchers by 0.0104 ± 0.0055 runs per PA one way and 0.0051 ± 0.0053 the other. Main effects are about 0.03 to 0.05. The interaction is at most a fifth of a main effect and barely detectable.

**Check D, count battle (2014, 182,944 PA, intentional walks dropped).** Parsed Retrosheet's `pitches` string into the counts each PA passed through. A count's value is the mean final value of every PA that reached it (0-2: −0.105 runs; 3-0: +0.181). Event values are rough fixed weights [memory], so sizes are approximate.

| | Share of PA variance | Split-half r, pitchers (n = 133, 200+ PA per half) | Split-half r, hitters (n = 191) | SD per PA |
| --- | --- | --- | --- | --- |
| Count battle (start to final count) | 2% | 0.75 | 0.75 | 0.007–0.008 runs |
| Finishing pitch (final count to result) | 96% | 0.11 | 0.32 | 0.027–0.030 (mostly noise) |
| Whole PA | 100% | 0.22 | 0.35 | |

A player's count battle in one half correlates 0.07 with his finishing value in the other. They are close to separate skills.

**Check F, how fixed is the defence (2014).** Share of a team's balls in play with its most-used man at the position: catcher 0.63, shortstop 0.75, centre field 0.65. Among 143 pitchers with 300+ balls in play, the median number without that man: 160, 80, 133.

**Check G, team totals (1998–2014, 510 team-seasons).** Real run difference regressed on summed credited runs (`off_lw`-type batting, running, double plays, `pit_seq`, `fld_seq` from `player_season.parquet`): slope 0.936 (0.915, 0.955; bootstrap over team-seasons). The gap has SD 28.4 runs and correlates −0.25 with the credit. Variance of team sums by role, runs²: batting 4,520; pitching 4,107; fielding 369; baserunning 188; double plays 26. I also ran each side alone (slopes about 0.8); offence credit correlates with runs allowed, which says the side baselines are not comparable to a raw runs-scored target. I set those per-side numbers aside as uninterpretable.

### The ideas

Each has: (a) pitch, (b) definition, (c) why, (d) conservation, (e) cheapest test and what refutes it, (f) confounders, (g) data.

---

**M1. Count-battle ledger.** *Believed unpublished in this form.*

- (a) "Who wins the count?" Every pitch moves the plate appearance toward the pitcher or the hitter. Add those moves up.
- (b) From `pitches` in `retrosheet/<year>plays.zip`, rebuild the count before each pitch (balls `B I P V`; strikes `C S M Q T`; fouls `F L O R`, which add a strike below two; ignore other characters). `V(b,k)` = season mean linear weight of all PAs that reached count `(b,k)`. For each PA: `battle = V(final count) − V(0,0)`; `finish = linear weight − V(final count)`. The two sum to the PA's value exactly (a telescoping sum).
- (c) The battle part is small but very repeatable (check D). Current WAR lumps it with the noisy last pitch. Separating them says which part of a pitcher's line is his and gives each part its own error bar.
- (d) Inside batter-vs-pitcher it is zero-sum and moves nothing. It moves credit at two seams: pitcher vs catcher/umpire on called pitches (M3, M4), and pitcher vs fielders, because the battle part of a ball in play is settled before contact and should never enter the pot. Otherwise a descriptive stat.
- (e) Rerun check D on 1998–2014 with proper linear weights and bootstrap intervals, then on 2015–2025. Refuted if battle reliability falls below the whole-PA reliability. Second test: does keeping the battle part out of the pot change the other-half error? No change means it is descriptive only.
- (f) Intentional and semi-intentional walks; pitchers batting; pitch strings missing or truncated in some years; batter and pitcher quality mixed into `V` (better hitters reach better counts by selection); the pitch clock's automatic balls and strikes from 2023.
- (g) Retrosheet only.

**M2. Stage ledger for contact.** *Known pieces; the conserving chain is the twist.*

- (a) A batted ball's value is settled in stages: the count, how hard and high it was hit, where it went, and what the fielders did. Give each stage to whoever controls it.
- (b) With Savant pitch rows: `E1 = V(count)`; `E2 = mean value given count, launch_speed, launch_angle` (binned); `E3 = mean value given those plus spray angle from hc_x, hc_y`; `E4 = actual`. Increments `E2−E1` (contact quality), `E3−E2` (placement), `E4−E3` (fielding and luck) sum to the PA value. Estimate each side's share of each increment from split-half covariance: batter side, pitcher side, fielder side.
- (c) Expected-outcome stats exist (xwOBA, Outs Above Average [memory]), but each site bolts them on separately, which is how runs get dropped or counted twice [read: poc/war/REPORT.md §3.3]. A chain cannot leak.
- (d) Defence book: pitcher gets his share of `E2−E1` and `E3−E2`; fielders get `E4−E3` less a luck share; shares sum to one per stage. Offence book: all to the batter, less runners' advancement.
- (e) On 2021–2024 odd game-days, estimate stage shares; on even days check each side's increments repeat. Refuted if the pitcher's contact-quality increment has reliability near zero (then FIP-style crediting was right for that stage).
- (f) Park and weather in `E3→E4`; missing tracking on some batted balls; fielder positioning sits in `E4−E3`.
- (g) Savant pitch-level.

**M3. Catcher's share of the count.**

- (a) Some catchers steal strikes and call better games. Measure it as the count battle their pitchers win with them and lose without them.
- (b) Per pitch that is taken (`B` or `C` in `pitches`), outcome = called strike. Fit pitcher, catcher (`f2`), batter and umpire (`umphome`) effects by ridge regression (numpy normal equations, sparse). Catcher effect × run value of a called strike vs ball at that count (`V` from M1) = catcher runs. Wider version: the pitcher's whole `battle` per PA with and without each catcher, solved over the network of pitcher-catcher pairs.
- (c) The prior study has no framing at all [read: poc/war/REPORT.md §3.2]. Marchi estimated framing from play-by-play without pitch locations using multilevel models [memory]. The twist is doing it in count-value units so it drops into the ledger.
- (d) Moves credit from pitcher to catcher, PA by PA. Team total unchanged.
- (e) Catcher effect fitted on odd games vs even games, and one season to the next for catchers who changed teams. Compare with Savant framing leaderboards 2016+ as a check on meaning, not as a yardstick. Refuted if split-half r < 0.3 with 3,000+ taken pitches, or if moving the credit does nothing to the M11 test.
- (f) Personal catchers (one pitcher, one catcher: not separable); umpire assignment; batter's take decisions; ABS challenge rules from 2026.
- (g) Retrosheet only for the base version; Savant locations sharpen it.

**M4. Umpire-neutral credit.**

- (a) The plate umpire is a context like the park. Take him out.
- (b) Umpire effect on called-strike probability from the M3 regression (`umphome`), times count run values, summed over each player's taken pitches. Subtract from the pitcher, add to the batter (or the reverse), zero-sum within each game and league-wide.
- (c) The owner's rule is that park, schedule, league and era are removed. The umpire is the same kind of thing and no public WAR removes it [memory].
- (d) Pure move between that game's batters and pitchers, like the park term; the team target must be neutralised with the same umpire terms.
- (e) A player's season umpire term should have zero split-half reliability (it is context, not skill) and a measurable SD. Refuted as worthwhile if SD is under about 1 run per season for a starter.
- (f) Umpires' zones may differ by pitcher handedness; catchers and umpires are not randomly paired over short spans.
- (g) Retrosheet only; Savant locations for a better version.

**M5. Pot split by batted-ball type (and pitcher type).**

- (a) Pitchers own their fly balls more than their grounders. Stop using one split for everything.
- (b) Replace the single `φ` with `φ_t` for `bbt` ∈ {G, F, L, bunt}, and optionally by first-fielder zone (`firstf`, `loc`). `φ_t = team-defence variance / (team-defence variance + pitcher variance)` for that type, using the prior study's estimator (`phi.py`: pitchers vs teammates, team road games) per type. Extension: let the pitcher variance depend on pitcher class (ground-ball rate third, strikeout third).
- (c) Check A: on grounders a pitcher adds no repeatable signal beyond his team; on flies he does (pop-ups and weak flies are his). A global 0.465 over-credits ground-ball pitchers for their infield and under-credits infielders.
- (d) Moves credit between pitchers and fielders on the same team. Total unchanged. Infielders gain; fly-ball pitchers keep more than ground-ball pitchers.
- (e) Fit `φ_t` on 1998–2014 with bootstrap intervals. Refuted if the intervals for G and F overlap heavily. Then run the M11 test (the prior other-half test cannot see this move).
- (f) Scorer's G/F/L labels vary by park; line drives are too few per pitcher; positioning and park sit in the team term.
- (g) Retrosheet only.

**M6. Pot carve-outs: arms, errors, double-play turns.**

- (a) Some plays have an obvious owner. An outfielder's throw is not the pitcher's doing.
- (b) Before the pot is split, remove three classes and assign them by rule: (1) runner advancement on hits and fly outs beyond the usual for `(event, s_pre)`, defence side: 100% to the fielder who handled the ball (`firstf`, `f7..f9`); (2) the cost of an error (`e1..e9`): 100% to the charged fielder; (3) double plays turned vs expected on ground balls with a force: split between pivot men (`fseq`) and the pitcher by estimated shares. Each rule's share is checked by reliability on both sides.
- (c) Today the pitcher receives 53.5% of every one of these [read: poc/war/REPORT.md §3.2]. If a pitcher's "arm residual" has zero reliability and the outfielder's does not, the pitcher's share is a misattribution.
- (d) Pitcher to named fielder, same team. Total unchanged. Arm ratings are known (UZR, DRS [memory]); the twist is that they come out of the pitcher's share rather than being added.
- (e) Split-half reliability of the advancement residual for outfielders and, separately, for pitchers. Refuted if pitchers' reliability is as high as fielders'.
- (f) Runner speed faced; hit depth (unknown without tracking); third-base coaches; scorer's error judgement.
- (g) Retrosheet only.

**M7. BLUP ledger: adjusted plus-minus that still adds up.** *The allocation rule is believed unpublished.*

- (a) Let a regression untangle everyone on the field, then make the answer balance to the cent.
- (b) Rows = plays; target = play value beyond the event's linear weight (offence) or the pot (defence). Columns = indicators for batter, each runner by base (`br1_pre..br3_pre`), pitcher, catcher, each fielder (`f3..f9`) by batted-ball type, park, umpire. Ridge penalties per role set from variance components (the mixed-model "best linear unbiased predictor"). Then, per play, the unexplained residual is handed to the participants in proportion to `prior variance of role × exposure`, so credits on every play sum to the play's value.
- (c) Opponent quality is handled at the level of the man actually faced, which the prior study lists as not done [read: poc/war/REPORT.md §6]. Mixed models for pitcher value exist (Baseball Prospectus's DRA [memory]); openWAR regresses fielding [memory]. Neither keeps the play-by-play identity.
- (d) Conserving by construction on each play. Credit moves toward roles with more real spread.
- (e) One season (about 190,000 rows, 3,000 columns: a few seconds with sparse normal equations via scipy). Compare player effects between halves, and run M11. Refuted if it does no better than the simple pot split on M11.
- (f) Collinearity of fixed defences (check F: 75% of a team's balls in play have the same shortstop); the residual rule rewards roles by assumption; check C says additivity is a fair model, which this needs.
- (g) Retrosheet only.

**M8. Shapley duel credit on joint plays.**

- (a) When a fast runner takes third on a weak arm, who earned it? Split the difference fairly.
- (b) For advancement plays, define `v(S)` = expected play value when the players in set `S` (batter, runner, outfielder) keep their own season rates and the rest are league average, from conditional tables by `(event, s_pre, loc)`. Each player gets his Shapley value: his average marginal contribution over all orders. Offence and defence books are each closed separately.
- (c) The current rule gives the runner the whole surplus whatever arm he ran on, and the fielder a generic share.
- (d) Runner's credit is discounted against good arms and raised against weak ones; the difference goes to the batter's side only as an opponent adjustment (league zero-sum).
- (e) Check C already says the main batter-pitcher interaction is small (0.005–0.010 ± 0.005 runs per PA). First test the runner-arm interaction the same way; if it is equally small, drop this and use a plain additive opponent adjustment. I expect that outcome.
- (f) Small cells; arms are known by reputation, so runners do not test good arms (selection).
- (g) Retrosheet only.

**M9. Inning Shapley: order-free sequencing credit.** *Believed unpublished.*

- (a) A single before a double scores a run; a single after it may not. That is luck of the order. Credit each event as if the inning's order had been shuffled.
- (b) For each half inning, take its ordered events as transition matrices on the 24 base-out states (from that season's observed transitions per event type). `v(S)` = expected runs of the inning when events in `S` are the real ones and the others are replaced by the league-average transition. Each event's credit is its Shapley value over the inning's events (sample 50 random orders). Credits sum to the inning's runs above average.
- (c) It sits between linear weights (league-average context) and RE24 (actual context, order-dependent). It keeps "my teammates got on base" and drops "I happened to bat after them rather than before".
- (d) Conserving to actual runs within the inning. Compared with the sequencing-neutral version it moves the team total toward real runs, so it is a different total, like RE24.
- (e) Compute `Shapley − linear weight` per batter on 2010–2014; split-half reliability, and the correlation with teammates' on-base rate. Refuted as a skill if reliability is about zero or it is all teammates (I expect the latter). Still useful as a fan stat and as a measured size for "order luck" = RE24 − Shapley.
- (f) Teammate quality; lineup slot; the extra-inning runner.
- (g) Retrosheet only. Cost: moderate (about 45,000 half innings a season × 50 orders).

**M10. Stretch tax: re-adding sequencing only where it is a skill.**

- (a) Some pitchers get worse with men on because they lose stuff from the stretch. That is theirs, not luck.
- (b) Per pitcher-season: linear weights per PA with bases empty vs runners on (`s_pre`), relative to the league gap. Shrink by its measured reliability. With Savant: the same split in `release_speed` and whiff rate by `on_1b/on_2b/on_3b`, which is a physical reason to believe it. Credit = shrunk gap × PAs with runners on × the extra run value of events with men on.
- (c) The prior study rejected sequencing as a whole and found clutch reliability of zero [read: poc/war/REPORT.md App. C]. A named mechanism is a narrower, more testable claim than "clutch".
- (d) Zero-sum across the league (pitchers with a small gap gain what others lose). Team totals move toward real runs by the skilled part only.
- (e) Split-half and year-to-year reliability of the gap on 1998–2014. Refuted if r < 0.1 at 300 PAs with men on. Then: does adding it lower other-half error against the neutral target? It should not hurt if it is skill.
- (f) Intentional walks and pitching around; who is on base (holding runners); defence positioning with runners on.
- (g) Retrosheet; Savant pitch-level for the mechanism.

**M11. Roster-change attribution test.** *Believed unpublished; a test, not a stat.*

- (a) The real exam for a WAR: when a player leaves the lineup, does his team change by what his WAR said?
- (b) Cut each team-season into blocks (calendar months, or 27-game blocks). For each pair of blocks of the same team, compute `ΔT` = change in neutral expected win rate (BaseRuns + PythagenPat on the block's own lines) and `ΔC` = change in summed credited WAR rate of the men who played, where each man's rate comes only from games **outside both blocks** (and for traded players, from all his games elsewhere). Regress `ΔT` on `ΔC`; score each WAR version by slope (should be 1) and error. Run it separately for defence, using only changes in who stood at each position (`f2..f9`) behind the same pitchers.
- (c) The prior test shares the team in both halves, so it "cannot say which player on the team owns a run", and the pitcher/fielder split "does not matter" there [read: poc/war/REPORT.md §4.3, §4.4]. Differencing removes everything fixed about the team (park, coaches, the regular defence) and leaves only what changed: who played. That is exactly what within-team credit moves predict.
- (d) None; it is a yardstick. It stays within the owner's rule: the target is still team expected wins from team performance.
- (e) Power check first: SD of `ΔC` across block pairs (if rosters barely change, no power). Check F suggests enough turnover at single positions. Refuted as a tool if two deliberately different versions (fielders' share 0 vs 1) score the same within noise on 1998–2014.
- (f) Injuries cluster with slumps; opponents differ by block (use the neutralised target); call-ups have little outside-block data (ballast toward replacement, as before); players are rested against tough opponents.
- (g) Retrosheet only (the prior `events/` files suffice).

**M12. Per-inning win curve: fixing the over-spread.** *Believed unpublished as a WAR calibration.*

- (a) A good home team skips the bottom of the ninth. Its hitters never got those at-bats, and the usual runs-to-wins rule quietly assumes they did.
- (b) Fit, on 1998–2014 team-seasons, win rate as a function of credited runs above average **per half inning batted** and **per half inning fielded** (PythagenPat form with rates per inning in place of season totals). Convert each player's runs to wins with the slope of that curve at the league-average point, which is one number per season. Team check: sum of player wins + replacement wins vs real wins pooled, as in the prior §4.5.
- (c) Check B: −0.86 half innings batted per win. At about half a run per half inning [memory], a team with 100 extra credited runs (about ten wins) bats about four runs' worth fewer innings. Check G: such a team's real run difference falls about 6.4 runs short of its credit. So unplayed innings may be about two-thirds of the over-spread. The prior report named this cause but did not size it against the slope [read: poc/war/REPORT.md §4.5]. Those missing runs cost no wins, so the fix belongs in the runs-to-wins step, not in anyone's credit.
- (d) No credit moves between players. One league-wide conversion changes. Context-neutral: the same number for every player in a season.
- (e) Fit on 1998–2014; on 2015–2025 (2020 flagged) repeat the pooled real-wins table. Refuted if the slope of real on predicted wins does not move from 0.89 toward 1 by at least half the gap.
- (f) Extra innings and the free runner; seven-inning doubleheaders (2020–21); walk-off innings cut short mid-rally; the remaining third is unexplained (M13, M14).
- (g) Retrosheet only.

**M13. Noise budget: is the over-spread just measurement error?**

- (a) Every stat is part player, part dice. Publish how much of each is dice, and stop blaming the WAR for what the dice did.
- (b) For each component (strikeouts, walks, homers, ball-in-play batting, running, pitching, fielding, catcher), estimate noise variance from split halves at team level. Predict the slope that a regression of real team results on summed credit *should* show if credit were perfect but noisy (errors-in-variables: slope = signal variance / total variance). Compare with the observed 0.936. Whatever is left after M12 and this is true over-crediting. For scoring, use Deming regression (which allows error on both sides) in place of ordinary least squares.
- (c) The prior fitted a scale (0.93) and watched it drift to 0.86 without a cause [read: poc/war/REPORT.md §4.5]. A scale fitted by least squares shrinks a noisy predictor automatically; that is not evidence that players were over-credited.
- (d) None. It decides whether a scale belongs in WAR at all. If the gap is noise, the conserving WAR should **not** be scaled.
- (e) Simulation: add noise of the measured size to a perfect ledger and see what slope comes out. Refuted if predicted attenuation is under a third of the observed gap.
- (f) Noise and signal are correlated with playing time; the recent drift may be a real change in the game (fewer balls in play).
- (g) Prior study's parquet files only.

**M14. Aumann–Shapley exact additivity, used as an audit.** *The audit use is believed unpublished.*

- (a) Is a team more than the sum of its parts? Measure exactly how much.
- (b) Team neutral expected wins is a formula `F` of the team's event totals (BaseRuns, then PythagenPat). Price each event at the average of `∂F/∂event` along the straight line from the league-average team to the actual team (numerical integration, 20 steps). With those prices, player credits sum to `F(team) − F(average)` **exactly**. Compare with league-price credit. The difference, per team, is the "synergy remainder".
- (c) It answers the assignment's question of how to be additive by construction. But team-specific prices break the owner's rule that any two players be comparable, and a same-season match would be arithmetic. So use it to measure the remainder, not as the WAR. Team-custom linear weights are known [memory: Tango]; the path integral and the remainder audit are the twist.
- (d) If shipped, it would move credit toward hitters on good offences. Not recommended. As an audit it moves nothing.
- (e) SD of the remainder over 1998–2014 team-seasons. If under about 1 win, linear prices are fine and non-linearity is not the over-spread. If larger, it is the missing third in M12.
- (f) BaseRuns' own fit by era.
- (g) `team_targets.parquet` and event totals only.

**M15. Replacement level from stand-ins, by role.**

- (a) What does a fill-in actually produce? Count it instead of assuming it.
- (b) In the other-half design, a "stand-in" is a player with fewer than `N` PA (or batters faced) in half A. His half-B production per PA, by role (`bat_f` position group, DH, starter by `sp_outs`, reliever), measured on our own ledger, is the empirical replacement rate for that role. Equivalent test: add half-B stand-in playing time by role as regressors in the team reconstruction; the coefficients are the replacement levels the team totals imply.
- (c) The prior study said replacement level "cannot be tested with team totals" [read: poc/war/REPORT.md §4.4]. That holds for full seasons. In a split design, teams differ in how much time stand-ins get, so the level is identifiable. It also gives the hitter/pitcher split of replacement wins from data rather than convention.
- (d) Moves the zero point by role: credit shifts between roles (for example starters vs relievers, catchers vs first basemen). League total fixed by the .294 convention.
- (e) Fit on 1998–2014 with intervals over team-seasons; check on 2015–2025. Refuted if role intervals are wider than the differences between roles (then keep the convention).
- (f) Stand-ins include top prospects (not freely available) and injured stars returning; `N` is a choice (report three values, declared in advance: 20, 50, 100).
- (g) Prior study's parquet files only.

**M16. Estimated steal split, with deterrence.**

- (a) Is a stolen base on the pitcher or the catcher? And who gets credit when nobody dares run?
- (b) Steal opportunities = runner on first, second open (`br1_pre`, `br2_pre`). Outcomes: attempt, and success given attempt (`sb2`, `cs2`, `pko1`). Variance components for pitcher, catcher (`f2`) and runner by split-half covariances: a pitcher's rate across different catchers, a catcher's across different pitchers. Shares replace the assumed half and half. Deterrence credit = (expected attempts − actual) × net run value of the average attempt against that battery.
- (c) The split is assumed, and listed as untested [read: poc/war/REPORT.md §4.4]. Published work says pitchers matter more than catchers [memory]. Attempts not made are invisible to a ledger that only prices events.
- (d) Pitcher vs catcher, same team. Deterrence credit is zero-sum across batteries in the league and comes out of the event-based steal credit.
- (e) Variance shares on 1998–2014 with bootstrap. Refuted (keep 50/50) if the interval for the pitcher share includes 0.5.
- (f) Runner speed mix faced; score and inning; pitch-clock disengagement rules from 2023 (fit eras separately).
- (g) Retrosheet only.

**M17. Deployment-neutral baselines.**

- (a) A platoon hitter only sees pitchers he can hit. Grade him against that, so he can be compared with an everyday player.
- (b) Baseline per PA = league mean linear weight for the cell `(bathand × pithand, times through the order, pinch-hit or not, DH or not)` rather than one league mean. Cells from `bathand`, `pithand`, `lp`, `bat_f`, and a per-game count of the pitcher's batters faced. Value = event value − cell mean. Zero-sum league-wide.
- (c) Context-neutrality is the owner's rule; how a manager deploys a player is context. The platoon advantage, the times-through-the-order effect and the pinch-hit penalty are documented [memory: *The Book*]. No public WAR removes them [memory].
- (d) Moves credit from sheltered players (platoon bats, one-inning relievers, openers) to exposed ones (everyday hitters, starters who go deep). The team target needs the same terms.
- (e) Before: a hitter's rate vs his share of PAs with the platoon advantage should show a positive slope; after: about zero (the prior's park check design). Refuted as worthwhile if the SD of the adjustment is under 1 run per 600 PA.
- (f) It is arguable that being hard to platoon is a real value; this removes it by definition. State that choice to the owner.
- (g) Retrosheet only.

**M18. The shift ban as a natural experiment.**

- (a) How much of infield defence was the coaches' positioning chart and not the fielders? The 2023 shift ban lets us measure it.
- (b) Team ground-ball pot per ball, by `bathand`, per season. Compare the between-team spread (split-half covariance, as in check A) in 2016–2022 with 2023–2025. The drop is the size of team-system value under free positioning. Also compare how well the summed individual fielder ratings explain the team figure in each era.
- (c) Positioning value has no player owner. The prior study guessed it explains Baseball-Reference's 14–20 run conservation gap [read: poc/war/REPORT.md §3.3]. Our ledger gives it to the fielders by default; if it is large, that inflates infielders on well-coached teams.
- (d) If large: a named rule is needed (spread over the infielders pro rata, which keeps conservation, and flagged). If small: nothing changes.
- (e) The before/after spread with bootstrap over team-seasons. Refuted (no system value) if intervals overlap.
- (f) Other 2023 changes (bigger bases, pitch clock); only three post-ban seasons; these are held-out seasons, so this is descriptive and must not tune anything.
- (g) Retrosheet only.

**M19. Pitcher-paired fielder with-or-without-you.**

- (a) Same pitcher, different shortstop behind him: what changed?
- (b) For each pitcher-season and position, pot per ball in play (of the types that position handles) with fielder X vs with anyone else. Each pitcher is his own control. Solve all fielders at a position together as a network (X's stand-in is himself a node with his own estimate), by ridge regression with pitcher-season fixed effects.
- (c) The prior study dropped with-or-without-you because bench depth drives it [read: poc/war/REPORT.md §6 item 11]. Solving the stand-ins jointly, and using pitchers who change teams to link teams, removes that problem in principle. Tango's WOWY for catchers and fielders is the known ancestor [memory]; the joint solve inside a conserving ledger is the twist. It is the restricted, cheaper cousin of M7.
- (d) Replaces the location-free plays-made rating as the way a team's fielders' share is divided among them. Team fielders' total unchanged.
- (e) Split-half reliability vs the current rating; agreement with Statcast OAA 2016+ as a meaning check. Refuted if reliability is below the plays-made rating's.
- (f) Check F: a median 80 balls in play without the main shortstop per pitcher, so single seasons are thin; stand-ins play in chosen matchups; day/night and park.
- (g) Retrosheet only.

### My ranking: top six by value of information per unit cost

1. **M12 per-inning win curve.** A day's work, and it attacks the one result the prior report calls a shipping blocker.
2. **M11 roster-change test.** Everything about within-team credit (M3, M5, M6, M7, M16, M19) is untestable without it. Its own first step, a power check, is cheap.
3. **M5 pot split by type.** The prior code already has the estimator; the check shows a clear contrast.
4. **M1 count-battle ledger.** Already half done; a fan-friendly stat and the base for M3 and M4.
5. **M15 replacement from stand-ins.** Uses existing split files; overturns a "cannot be tested".
6. **M3 catcher's share of the count.** Fills the largest named hole (no framing) from data in hand.

### Considered and rejected

- **A "luck" account per team** holding the part of each player's credit that shrinkage removes. It makes player numbers steadier but breaks the owner's rule that every run goes to a player.
- **Team-specific event prices as the WAR itself** (M14 shipped). Breaks comparability between players and makes the same-season test arithmetic.
- **Shapley split of the batter-pitcher interaction.** Check C: too small to matter.
- **Outs as a second conserved currency** (every out assigned once). Linear weights already price outs; it adds bookkeeping, not information.
- **Leave-one-player-out run tables** so a player cannot shape his own baseline. The effect is tiny outside historical freaks.
- **A manager or coach credit line.** No data that separates it from the players, except possibly M18.
- **"Batter hits better with this runner on."** The prior report showed it double counts [read: poc/war/REPORT.md §3.3].
- **Component-specific shrinkage inside WAR.** That is the disqualified carry-over version under another name.
- **Swing/take decision values.** A good stat, but it is the pitch-data brainstorm's territory, and Savant publishes one [memory].

## Threats

- **These are ideas, not findings.** The four checks used fitting seasons, one variant each, mostly without intervals. Several used loose thresholds (60 balls per half in check A).
- **Check D's sizes rest on rough event weights from memory.** The reliabilities should survive proper weights; the run values per count may shift.
- **Check A treats all team-level signal as fielding.** It also contains park and positioning, so "fielders' share about 1.0 on grounders" overstates the fielders.
- **The two-thirds figure in M12 is arithmetic on two slopes,** using half a run per half inning from memory. It is not a test.
- **Selection in count values (M1).** Good hitters reach good counts; `V(count)` mixes the count with who gets there.
- **Novelty claims are from memory.** I did not search the literature; "believed unpublished" means I do not recall seeing it.
- **M11 could simply lack power.** If so, within-team splits stay untestable by team totals and must be argued from reliability alone.
- **Double-counting risks:** M3 and M4 overlap (fit jointly); M6 and M19 both divide the fielders' share (use one); M10 and M9 both re-add sequencing (never both).
- **Coding risk:** scripts were written once and not reviewed. Pitch-string parsing ignores rare codes.

## Next

- Run M12 and the M13 simulation together: one script, existing files, settles whether a scale belongs in the WAR.
- Build the M11 power check (SD of roster-driven credit change between blocks). If it has power, re-ask the prior report's "does the split matter" questions with it.
- Promote check A to a proper `φ` by type with intervals (M5), and check D to 1998–2014 with real linear weights (M1).
- M15 from the existing split files.
- When Savant pitch seasons are complete: M2, and the location-based versions of M3 and M4.
