# Brainstorm A: hidden contributions

## Summary (max 250 words; the lead reads this first)

I propose 18 ideas for value that ends up on someone else's line or on nobody's. I ran two small probes (Retrosheet 2016-2019, 777k events, odd/even games split by a fixed hash of the game id; nothing fitted, nothing held-out touched) to check the data can carry them.

What the probes say:
- Runners **draw pickoff throws** as a stable trait (split-half r 0.94). Throws don't visibly help the batter.
- A runner held at first opens the right side. Left-handed hitters' grounders become hits 3.1 points more often with the runner held than with the bases empty. Right-handed hitters gain 1.6 points. That gap between the two is what the hole idea predicts.
- **Pitchers suppress steal attempts** (r 0.61), and so do catchers (r 0.51).
- Wild pitches plus passed balls per pitch are real for **both** pitchers and catchers (r 0.61 and 0.62). The scorer's label is not a good way to split them.
- Pitches per plate appearance (r 0.85) and two-strike foul-offs (r 0.58) are stable batter traits. A side that sees more pitches early faces the starter for less of the game (r −0.20).
- **Plate umpires' called-strike rates** are a stable trait (r 0.50). That makes them a context to remove, like a park.
- Outfield arms (r 0.12) and induced throwing errors (r 0.15) are too noisy at this sample.

Best value of information for the cost:
1. **H5**, the pitch-drain transfer.
2. **H15**, a per-ball fielder share.
3. **H3**, splitting steal deterrence between pitcher and catcher.
4. **H14**, the umpire factor.
5. **H2**, the hole maker.
6. **H7**, splitting wild pitches and passed balls with a two-way model.

Three of the ideas fail conservation as plain add-ons. Each is restated as a transfer between players or flagged as descriptive only.

## Verdict table

| id | idea | status | one-line evidence |
| --- | --- | --- | --- |
| H1 | Throw-over magnet (runner draws pickoff throws) | proposed | throws/PA by runner split-half r 0.94 (n=490); batter on-base flat across throws (0.321 / 0.322 / 0.325 / 0.316) |
| H2 | Hole maker (held runner opens right side) | proposed | LHB grounder hit rate 0.247 held vs 0.216 empty; RHB 0.257 vs 0.241 (the predicted handedness asymmetry) |
| H3 | Deterrence split (who stops runners from running) | proposed | attempts per opportunity: pitcher r 0.61 (n=543), catcher r 0.51 (n=121) |
| H4 | Arm freeze (outfield arm credit incl. runners who never try) | proposed | RF 1st-to-3rd on singles: 39.4% base rate; r 0.12 (n=26 RFs), needs multi-season pooling |
| H5 | Pitch drain transfer (tiring the starter helps teammates) | proposed | pitches/PA r 0.85, 2-strike fouls/PA r 0.58 (n=551); early pitches/PA vs share of PA vs starter r −0.20 (n=19,432 game-sides) |
| H6 | Bullpen hangover (yesterday's pitches, today's runs) | proposed | not probed |
| H7 | Two-way wild pitch / passed ball split | proposed | (WP+PB)/pitch: catcher r 0.62 (n=93), pitcher r 0.61 (n=335) |
| H8 | Throw rusher (batter-runner induces throwing errors) | proposed | IF-grounder throwing-error rate 0.9%; batter r 0.15 (n=396); weak |
| H9 | Base-path chaos ledger (errors on plays the runner is in) | proposed | not probed; prior study puts forced errors at ±1.3 runs/season |
| H10 | DP breaker (runner on first spoils the pivot) | proposed | DP rate 35.0% on qualifying grounders; runner r 0.21, batter r 0.41; runner and batter confounded by lineup adjacency |
| H11 | Situational lift (batter avoids grounders when a DP is on) | proposed | not probed |
| H12 | Starter-vs-bullpen exposure as opponent quality | proposed | not probed; mechanism shared with H5 |
| H13 | Runner-induced pitch mix (fastballs with speed on first) | proposed | not probed (needs Savant); the H1 null on batter on-base argues against a big effect |
| H14 | Umpire factor (neutralise the plate umpire like a park) | proposed | per-umpire called strikes/PA r 0.50, unintentional BB r 0.39, K r 0.22 (n=86) |
| H15 | Per-ball fielder share (φ from catch probability) | proposed | not probed; needs Savant pitch-level (only ~21 days of 2025 downloaded so far) |
| H16 | Catcher pitch-sequence (game-calling) via crossed effects on K−BB | proposed | not probed; known noisy [memory] |
| H17 | Two-strike survival (foul-offs that rescue a PA) | proposed | 0.264 two-strike fouls per PA; r 0.58 |
| H18 | Availability and flexibility ledger (descriptive) | proposed | not probed; outside WAR by design |

## Details

### Conventions used below

- **Retrosheet columns** are the ones in COMMON.md. "Runner on first, second open" means `br1_pre` is set and `br2_pre` is empty.
- **Pitch codes** are read from the `pitches` string [memory: Retrosheet event-file spec]:
  - `1`, `2`, `3` are pickoff throws by the pitcher to that base. A `+` before one marks a catcher's throw.
  - `P` is a pitchout.
  - `F` is a foul and `C` a called strike.
  - `.`, `>` and `*` are markers, not pitches.
- **"The pot"** is the prior study's ball-in-play residual. Fielders get φ = 0.465 of it [read: poc/war/REPORT.md §3.2].
- **"Presence"** is the prior runner-presence credit [read: poc/war/REPORT.md App. B].
- **Split-half r** compares each player's rate in odd games against even games (hash of `gid`). It is not Spearman-Brown-adjusted, so a full-season r would be higher.

**A conservation template for every transfer.** For each play, credit(offense) + credit(defense) stays as it is in the carry-forward version. A new component only re-routes part of one player's credit to another player on the same side, *within the same play or the same game*. The test sums the new credits per team-season and checks they equal the old ones exactly. The prior `conservation.py` identities just get one more line.

---

### H1. Throw-over magnet

- **Pitch.** Some runners make pitchers throw over again and again. That costs the pitcher stress and distraction, and since 2023 a disengagement limit [memory: 2023 rule caps pickoff attempts/step-offs at two per PA without penalty].
- **Definition.**
  - Opportunities are PAs with a runner on first and second open.
  - `throws = count of '1' not preceded by '+'` in `pitches`, summed over every row while the runner is on first. Steal rows have `pa=0` and are included.
  - The runner's rate is throws per opportunity, adjusted for the pitcher with a two-way additive model on the rate.
  - The value channel: the batter's run value in that PA regressed on throws (instrumented by the runner's rate, not the realised throws), plus, from 2023, the run value of the balk-forcing third disengagement.
- **Why WAR misses it.** In the presence credit it hides as part of "team does better with him on". Separating it lets us see whether a runner's value comes through steals, the batter or the pitcher's workload.
- **Conservation.** It is a decomposition *inside* the presence credit, a batter-to-runner move within the play. No new runs.
- **Cheapest test.** Regress batter dRE (the change in run expectancy on the play) on the runner's *other-half* throw-draw rate, controlling for batter and pitcher quality. **Refuted** if the slope is ≤ 0 or indistinguishable from 0 at 1998-2014 sample size.
- **Probe.** 0.41 throws per opportunity; split-half r 0.94 by runner (n=490), 0.79 by pitcher. Raw batter on-base by throws in the PA is 0.321 / 0.322 / 0.325 / 0.316 for 0 / 1 / 2 / 3+ throws. That is flat, and a likely null for the batter channel, though throws are endogenous to the batter's count. The workload channel (H5) may be where it lives.
- **Confounders.** The pitcher's habits, the score, the count, and who is batting (good hitters see fewer throws?).
- **Data.** Retrosheet only. Throws are reliable in `pitches` from about 2000 on; check coverage per season.
- **Novelty.** Pickoff-throw counts are known [memory: Statcast "pickoff attempts", runner disruption]. Valuing them as a channel of runner presence is my twist.

### H2. Hole maker

- **Pitch.** A dangerous runner forces the first baseman to hold him. That opens the hole between first and second for a left-handed hitter. The *runner* created that single, not only the batter.
- **Definition.**
  - Ground balls (`ground=1 & bip=1`) with a runner on first, second open, split by `bathand`.
  - The expected hit probability comes from a model fitted on bases-empty grounders for the same batter (or batter-speed tier) and pitcher hand.
  - Excess = hit − expected on held-runner grounders.
  - Assign the excess's run value (single minus out) to the runner on first, in proportion to his "hold-worthiness". That is his steal-attempt rate, or 1 for everyone in the simplest version.
  - Falsification: the effect must be larger for LHB than RHB, and larger on balls located right side (`loc` 3/4/34) than left.
- **Why WAR misses it.** All of the excess goes to the batter now.
- **Conservation.** Batter → runner, same play. The defense side is unchanged (the pot still absorbs it).
- **Cheapest test.**
  - Is the LHB−RHB difference in excess positive and stable across 1998-2014 seasons?
  - Is the per-runner excess reliable (split-half)?
  - **Refuted** if the asymmetry vanishes after controlling for infield depth proxies (outs, score) or if per-runner reliability is ~0. The second would mean it is a situation effect that belongs to nobody, and so stays with the batter.
- **Probe.**
  - LHB grounder hit rate is 0.247 with the runner held (n=14,310) vs 0.216 bases empty (n=39,826), +3.1 points. RHB is 0.257 vs 0.241, +1.6 points.
  - The right-side share of LHB grounders is 0.694 vs 0.681.
  - Direction matches. The RHB gain is not zero, so part of it is something else (DP depth, the middle infielders cheating toward second).
- **Confounders.**
  - Selection: who bats with a runner on.
  - Infield at DP depth with < 2 outs.
  - A pitcher out of the stretch pitches worse.
  - `loc` is filled for only 64% of rows in 2016-19.
- **Data.** Retrosheet. Savant would add infield alignment (`if_fielding_alignment`).
- **Novelty.** The "hole" is folk wisdom [memory]. Pricing it and crediting the runner is, I believe, unpublished.

### H3. Deterrence split

- **Pitch.** The best way to stop the running game is to make runners not try. Whose doing is it: the pitcher's move or the catcher's arm?
- **Definition.**
  - For each runner-on-first, second-open opportunity, set `att = sb2+cs2 > 0` over its rows.
  - Fit a crossed logistic model: logit P(att) = runner + pitcher + catcher (`f2`) + score/inning/outs terms.
  - Pitcher and catcher deterrence = the expected attempts given their effects minus league-average attempts, times the expected run value *of an attempt by those runners* (that runner's success probability × SB value + (1 − p) × CS value).
- **Why WAR misses it.** The prior study splits steal outcomes 50/50 between pitcher and catcher by assumption [read: poc/war/REPORT.md §3.2].
- **Conservation.**
  - Suppressed attempts never happened. Their value is already in the team total as "nothing happened". So deterrence **cannot be an added credit**: that would be a double count.
  - Its legitimate use is to **replace the 50/50 split**. The pitcher's and catcher's estimated shares of attempt suppression *and* of the caught-stealing rate set the split of the actual SB/CS run value.
  - Pure within-defense move.
- **Cheapest test.**
  - Split-half reliability of the pitcher and catcher effects from the crossed model.
  - Then the other-half team reconstruction with the fitted split vs 50/50. Expect a tiny effect, since steals are small.
  - **Refuted for the split** if catcher effects are ~0 once the pitcher is controlled (then pitcher gets ~100%).
- **Probe.** Attempt rate 0.072 per opportunity. Raw split-half r is 0.61 for pitchers (n=543, ≥40 opps per half) and 0.51 for catchers (n=121), not yet controlled for each other.
- **Confounders.**
  - The team's running philosophy and the manager.
  - Catchers paired with the same staff, which is exactly why the crossed model is needed.
  - The 2023 rule change.
- **Data.** Retrosheet. Savant pop time is an optional prior.
- **Novelty.** Attempt suppression is known [memory: Statcast catcher "caught stealing above average", BP's SRAA]. Using it to set the conserving split is my twist.

### H4. Arm freeze

- **Pitch.** A right fielder whose arm keeps runners at second on a single saves runs without a single assist.
- **Definition.**
  - Take singles to RF (`event ~ ^S9`) with a runner on first, second open, < 2 outs. Score a 1 if the runner reaches third or scores.
  - Also do the same for CF and LF, and for doubles with a runner on first (scores or not), and fly balls with a runner on third (tag attempt or not).
  - Expected advance rate depends on runner speed (sprint, or a Retrosheet speed proxy), outs, and hit type.
  - Arm runs = Σ (expected − actual) × (RE with the runner on third − RE with him on second).
- **Why WAR misses it.** The prior fielding has no ball locations and no arm. The runner's advancement leftover currently all goes to runners.
- **Conservation.**
  - It moves the defensive mirror of the advancement leftover. That part is in the pot, split φ between pitcher and fielders by team.
  - The move is from the team pot to the specific outfielder, and the sum stays fixed by subtracting the team mean.
  - The offense side is untouched.
- **Cheapest test.** Pooled split-half reliability over 3 seasons, then a check that team arm runs predict other-half team "extra bases allowed". **Refuted** if r < 0.2 even with 3-year pooling.
- **Probe.** Base rate 0.394 (n=5,095 over 4 seasons). Only 26 RFs had ≥25 chances per half; r 0.12. The sample is thin: an arm needs years.
- **Confounders.** Field geometry (park), batted-ball depth, the third-base coach.
- **Data.** Retrosheet. `loc` or Savant `hc_x/hc_y` for depth.
- **Novelty.** Known: DRS/UZR arm, Statcast arm strength [memory]. The twist is counting holds rather than kills, and the conserving source of the credit.

### H5. Pitch drain transfer (top pick)

- **Pitch.** A batter who fouls off pitches and runs deep counts doesn't just help his own PA. He drives the starter out early. His *teammates* then face the bullpen, which may be worse, or tired. Today those teammates get the credit for hitting a worse pitcher.
- **Definition.**
  1. For each game-side, compute the starter's exit time in batters faced, and each batter's pitches before the exit, `n_pitch` from `pitches`.
  2. Model the hazard of the starter leaving after each PA as a function of his cumulative pitch count (fitted on 1998-2014, by era). This gives ∂(exit)/∂(pitch).
  3. For each PA after the exit, the opponent-quality gap = (the reliever's sequencing-neutral rate − the starter's rate), both from other games (no leakage).
  4. "Drain value" of batter *b* = Σ over his pitches seen of ∂(PA vs bullpen)/∂pitch × the mean quality gap.
  5. Fund it by debiting the later batters who faced the weaker pitcher, through a per-PA opponent-quality adjustment at the *pitcher* level.
- **Why WAR misses it.**
  - It credits the batter only for his own PA's outcome.
  - The prior schedule adjustment works at team level [read: poc/war/REPORT.md §3.4], so facing a tired or weak reliever is invisible.
- **Conservation.**
  - Offense → offense, same game. Credited to the drainer, debited from the teammates who benefited.
  - On defense nothing moves: the bullpen's runs are still the bullpen's.
  - Note: if relievers are *better* than starters (common since ~2010 [memory]), the drain is negative. Fouling off pitches would then hurt the team. That is a striking, testable claim.
- **Cheapest test.**
  - (a) Use the existing r 0.85 trait.
  - (b) Check that the gap is non-zero: in 1998-2014, is the opponent-pitcher-quality faced by a lineup's later PAs lower when its early pitches per PA is higher? Probe: the early pitches-per-PA vs share-of-PA-vs-starter correlation is −0.20.
  - (c) Other-half reconstruction with and without the transfer.
  - **Refuted** if the reliever−starter gap averages ~0. Then the transfer is ~0 and it is a descriptive "pitches drained" stat only.
- **Confounders.**
  - Starters leave for reasons other than pitches (score, injury, times through the order).
  - Bullpen quality varies by team and by day (ties to H6).
  - Good hitters also see more pitches, so separate the drain from their outcome value.
- **Data.** Retrosheet only.
- **Novelty.** Pitches per PA is known [memory]. **A conserving transfer from beneficiary teammates to the drainer is, I believe, unpublished.**

### H6. Bullpen hangover

- **Pitch.** Making the other team's bullpen throw 60 pitches tonight wins tomorrow's game a bit.
- **Definition.**
  - For consecutive games between the same two teams (same series; `date` and `gid` doubleheader digit), let X = the defending team's reliever pitches in game t, and Y = the batting team's run value against relievers in game t+1.
  - A fixed-effects regression of Y on X with team-season effects gives runs per bullpen pitch (k).
  - A batter's hangover credit = his share of reliever pitches seen in game t × k.
- **Why WAR misses it.** Spillover across games is invisible to any per-play metric.
- **Conservation.**
  - Funded in game t+1 by the batters who scored off the tired pen. It is the same debit mechanism as H5, so it moves across games within one team-season.
  - The team total is unchanged.
- **Cheapest test.**
  - k's interval on 1998-2014.
  - Falsification: X in game t should *not* predict Y in game t+1 against a *different* opponent. Shuffle the opponent as a placebo.
  - **Refuted** if k is ≈ 0, or equal to the placebo.
- **Confounders.** Bullpen churn (call-ups), off days (`date` gaps), and the extra-inning runner after 2020.
- **Data.** Retrosheet only.
- **Novelty.** Bullpen fatigue effects are studied [memory, vaguely]. Crediting the batters who caused it is my twist; I believe it is unpublished.

### H7. Two-way wild pitch / passed ball split

- **Pitch.** Is that ball in the dirt the pitcher's fault or the catcher's? Let the data say, not the scorer.
- **Definition.**
  - Over pitches with runners on, fit Poisson log-rate(WP+PB) = pitcher + catcher.
  - Each WP/PB's run value is split in proportion to exp(pitcher effect) : exp(catcher effect) (or a Shapley split of the two effects).
  - With Savant: expected WP+PB per pitch given `plate_x/plate_z` and `pitch_type`. The catcher gets expected − actual (blocking), and the pitcher gets the expected part.
- **Why WAR misses it.** It routes WP to the pitcher and PB to the catcher [read: poc/war/REPORT.md §3.2]. That is the official scorer's call.
- **Conservation.** A within-defense move of the same run value.
- **Cheapest test.**
  - The split-half reliability of the effects in the crossed model.
  - Does catcher blocking from Retrosheet (1998-2014) correlate with the Statcast blocking leaderboard where they overlap? That is a sanity check, not a yardstick.
  - **Refuted** if catcher effects vanish once the pitcher is in.
- **Probe.** WP+PB 0.024 per event with runners on. Raw split-half r 0.62 for catchers (n=93, ≥1500 pitches per half) and 0.61 for pitchers (n=335). Both are real before controls, and they are partly confounded by battery pairings.
- **Data.** Retrosheet (crossed). Savant for the location version.
- **Novelty.** Blocking metrics exist [memory: BP, Statcast]. A Retrosheet-only crossed split back to 1998 that keeps conservation is the twist.

### H8. Throw rusher

- **Pitch.** Fast batters make infielders rush throws and throw the ball away.
- **Definition.**
  - Infield grounders (`loc ~ ^(5|6|56|4)`).
  - Throwing error = `event` contains `/TH`.
  - Expected rate from fielder (`f5`/`f6`/`f4`) and location. The batter's excess × the value of the error over an out goes to the batter (from the batter's own play) and is debited from the fielder's error (within defense: the fielder is charged only the unforced part).
- **Conservation.** A batter-vs-teammates question is not involved. On the offense side it is already the batter's play, so nothing moves. On the defense side it moves from the fielder to the pot (pitcher). Effectively it un-charges the fielder.
- **Test and probe.** The base rate is 0.92%. Split-half r by batter is 0.15 (n=396), vs 0.25 for the infield-hit rate. **Likely refuted as a separate trait**, consistent with the prior study's ±1.3 runs [read: poc/war/REPORT.md App. B].
- **Data.** Retrosheet.

### H9. Base-path chaos ledger (the owner's "PCA effect")

- **Pitch.** Count every error made on a play where *this* runner was moving. Then split the blame fairly between his pressure and the fielder's sloppiness.
- **Definition.**
  - Parse advance notations in `event` (e.g. `1-3(E9/TH)`, `2-H(E2)`) to get errors attributable to a specific runner's advance.
  - For each, take P(error | fielder, play type) from the fielder's own rate on plays with *other* runners.
  - The runner keeps (1 − P_expected) of the error's run value only for the part above that fielder's baseline. The fielder is charged his baseline.
- **Why WAR misses it.** It credits error value to the runner without asking whether that fielder errs on everyone.
- **Conservation.** Offense: batter ↔ runner (already handled by the prior code). Defense: fielder ↔ pot. Both are moves.
- **Cheapest test.** The split-half of runner excess after fielder adjustment. **Refuted** if r < 0.15; then it is noise and belongs to nobody.
- **Data.** Retrosheet (advance parsing is a coding risk).
- **Novelty.** The owner's idea. The twist is the fielder-baseline adjustment.

### H10. DP breaker

- **Pitch.** A hard slide or fast runner on first breaks up double plays. Today the batter gets that credit.
- **Definition.**
  - Grounders, runner on first, second open, < 2 outs; `dp = event contains DP`.
  - Crossed logistic with runner + batter + fielders (`f4`, `f6`).
  - The runner's effect × (value(no DP) − value(DP)) moves from the batter to the runner on that play.
- **Conservation.** Batter → runner, same play.
- **Probe.** DP rate 0.350 (n=29,909). Split-half r 0.21 by runner (n=262) and 0.41 by batter. The runner on first is usually the previous lineup slot, so the two are confounded. The crossed model is mandatory.
- **Test.** **Refuted** if the runner effect is ~0 once the batter is in. The 2016 slide rule [memory: "Utley rule"] gives a natural experiment: the runner effect should shrink after 2016.
- **Data.** Retrosheet + sprint speed (2015+) for validation.

### H11. Situational lift

- **Pitch.** Some hitters stop hitting grounders when a double play is on.
- **Definition.** The batter's GB rate (`ground/bip`) in DP situations minus his GB rate otherwise, against a league norm of the same difference. Value = Δ GB × (DP value − average BIP value).
- **Conservation.** **Descriptive only.** It is already in the batter's events. WAR is situation-neutral by design [read: poc/war/REPORT.md §2], so pulling it out as credit would double count.
- **Test.** Split-half reliability. **Refuted** if r ≈ 0, which is my prior, given that clutch is r ≈ 0 [read: poc/war/REPORT.md App. C].
- **Data.** Retrosheet. Savant launch angle for a cleaner version.

### H12. Starter-vs-bullpen exposure as opponent quality

- **Pitch.** Hitters who mostly face tired starters in their third time through, or mop-up relievers, look better than they are.
- **Definition.** A per-PA opponent adjustment at the individual pitcher level (the pitcher's sequencing-neutral rate from other games, regressed). It replaces the team-level schedule term.
- **Conservation.** It replaces an existing adjustment. It must still sum to zero by league-season, like the prior term [read: poc/war/REPORT.md §3.3].
- **Test.** Other-half reconstruction vs the team-level term. Also the held-out slope of player value on the mean quality of pitchers faced (should be ≈ 0).
- **Note.** H5 and H6 *require* this. Build it first.
- **Data.** Retrosheet.
- **Novelty.** Known [memory: BP DRC+ opponent adjustment]. Not hidden value by itself; it is the plumbing.

### H13. Runner-induced pitch mix

- **Pitch.** With a burner on first, pitchers throw more fastballs and slide-steps, and the batter feasts.
- **Definition.** Savant pitch-level data, runner on first (`on_1b`, sprint speed > 28.5 ft/s vs < 26). The batter's `delta_run_exp` per pitch, decomposed into a mix effect (fastball share × per-type value) and a within-type effect.
- **Conservation.** Batter → runner for the mix-effect part. The prior study rejected a "batter does better with this runner on" *layer* as a double count [read: poc/war/REPORT.md §3.3]. Done as a debit from the batter's own play value, it is a move. Still, presence already shares the leftover, so it must come *out of* presence, not on top.
- **Test.** Is the mix shift real? Fastball share by runner speed, controlled for pitcher and count. **Refuted** if the batter's per-pitch value doesn't rise. H1's flat on-base rate is weak evidence against.
- **Data.** Savant pitch-level (2021-25 once downloaded).

### H14. Umpire factor

- **Pitch.** Some plate umpires have big strike zones. A pitcher who drew them all year looks better than he is. Neutralise the umpire like a park.
- **Definition.**
  - `umphome` per game. Each umpire's K, BB and called-strike rates come from his *other* games (leave-one-out), regressed toward the mean.
  - Expected run impact = Σ over PAs (umpire's K and BB deltas × linear weights).
  - Debit the pitcher and credit the batter (or the reverse), as the park term is booked [read: poc/war/REPORT.md §3.4].
- **Why WAR misses it.** No WAR I know adjusts for the plate umpire [memory]. Umpire assignment is close to random, so this is pure context noise in player values.
- **Conservation.** A context adjustment that sums to zero over the league-season by construction, and is booked once on each side (batter vs pitcher), like park.
- **Cheapest test.**
  - Before vs after: the slope of pitcher K−BB on the umpire term in held-out seasons (should go from ~1 to ~0).
  - Attribution: other-half reconstruction. Expect ≈ no change, as for schedule; it earns its place through comparability.
  - **Refuted** if umpire reliability shrinks to ≈ 0 after regression, or if the effect per pitcher-season has an SD < 0.3 runs.
- **Probe.** Per-umpire split-half r: called strikes per PA 0.50, unintentional walks 0.39, strikeouts 0.22 (n=86 umpires, ≥1500 PA per half). Real, but each pitcher sees ~30 different umpires, so it averages out a lot. **The size per pitcher-season is the open question.** It may matter for relievers and short samples, which are more lopsided.
- **Confounders.** Umpires aren't perfectly random (crews rotate with series), and since 2022 the zone has tightened league-wide.
- **Data.** Retrosheet only. Savant `plate_x/z` gives a direct zone size.
- **Novelty.** Umpire zone studies exist [memory]. Using one as a WAR neutralisation term is, I believe, unpublished.

### H15. Per-ball fielder share (second pick)

- **Pitch.** On a ball any fielder catches 99% of the time, a hit is the fielder's fault. On a 5% chance, it's the pitcher's. Split each ball by its own catch probability, not a flat 46.5%.
- **Definition.**
  - Savant: for each batted ball, take xOut = P(out | `launch_speed`, `launch_angle`, spray from `hc_x/hc_y`, sprint speed), fitted on other seasons.
  - Residual = actual − xOut, valued in runs, credited to the fielder (OAA-style).
  - The pitcher gets xOut-based contact value (the batted-ball quality he allowed).
  - Per ball, pitcher share + fielder share = the full ball-in-play value, with no flat φ.
- **Why WAR misses it.** The prior φ is a team-level constant and fielding has no locations [read: poc/war/REPORT.md §3.2, App. C, where OAA tracks team BIP at 1.14 runs per run].
- **Conservation.** Exact per ball, by construction.
- **Cheapest test.** Other-half reconstruction on 2021-25 with the per-ball split vs flat φ. Pre-declared holdout: fit the xOut model on 2021-23, test 2024-25. **Refuted** if no better than flat φ (the prior already found the split "does not matter" beyond zero vs non-zero, so this is a real risk).
- **Data.** Savant pitch-level (rows with `events` and `launch_speed`).
- **Novelty.** xOut/OAA is known [memory]. Using it to make the pitcher/fielder split exactly conserving per ball is my twist.

### H16. Catcher game-calling

- **Pitch.** Does the catcher make his pitchers strike out more and walk fewer, beyond framing?
- **Definition.** Crossed model on K−BB per PA: pitcher + catcher + batter + umpire (H14), with `f2` from Retrosheet. With Savant, add framing (called-strike probability by location) and see whether a residual catcher effect remains.
- **Conservation.** Pitcher → catcher move of K/BB credit.
- **Test.** The split-half of the catcher effect *net of framing*. **Refuted** if ≈ 0. My prior is that it will be: "game-calling" has historically tested as noise [memory].
- **Data.** Retrosheet / Savant.
- **Novelty.** Known (CERA and successors) [memory].

### H17. Two-strike survival

- **Pitch.** The hitter down 0-2 who spoils four pitches and then walks or singles. How many runs come from surviving, not hitting?
- **Definition.**
  - From the `pitches` string, reconstruct counts.
  - For each two-strike foul, value = RE(the PA continues at this count) − RE(the K that league-average batters suffer from that count with that probability). This means a count-based run-value table per pitch (two-strike foul value ≈ + P(K avoided) × K cost).
  - Sum per batter.
- **Conservation.** **Descriptive only.** Its value is already inside his PA outcomes. It explains them; it adds nothing. It also feeds H5 (drain).
- **Probe.** 0.264 two-strike fouls per PA; split-half r 0.58 (n=551).
- **Test.** Reliability (passed). Then: does it predict the batter's *other-half* K rate better than his K rate does? If not, it adds nothing to the description.
- **Data.** Retrosheet (Savant `description` = foul with strikes = 2 for a cleaner version).

### H18. Availability and flexibility ledger (descriptive)

- **Pitch.** A utility player who covers five positions lets the team carry an extra arm. A player who never misses a week saves call-ups.
- **Definition.** From `f2..f9` and `l1..l9` per game, count positions played, games started at each, and the replacement-level innings his flexibility avoided: the innings at a position where the team's alternative was a below-replacement player (by the prior's WAR rate).
- **Conservation.** Not a WAR term. Playing time is already in WAR through PA and innings. Counting flexibility as runs would double count the replacement baseline. It belongs in a separate "roster value" card.
- **Test.** None decisive against team totals. Purely descriptive.
- **Data.** Retrosheet.

---

### Ranking: top 6 by (expected value of information) / cost

| rank | idea | why |
| --- | --- | --- |
| 1 | **H5** pitch drain (with H12 as plumbing) | Retrosheet only. The trait is strong (r 0.85). The sign itself (is fouling off pitches *bad* in the high-leverage-bullpen era?) is news either way. H12 is needed anyway for better opponent adjustment. |
| 2 | **H15** per-ball fielder share | Directly attacks the weakest part of the carry-forward WAR (location-free fielding and flat φ). Savant data is coming; the cost is waiting for it. |
| 3 | **H3** deterrence split | Cheap (one crossed logistic). Replaces an assumption (50/50) with an estimate. Both effects are clearly real. |
| 4 | **H14** umpire factor | Cheap. Real trait (r 0.50). Nobody does it. The open question is size, answerable in an hour. |
| 5 | **H2** hole maker | Cheap. The asymmetry is a built-in falsification test, and the raw data already lean the right way. |
| 6 | **H7** two-way WP/PB split | Cheap. Both sides are real (r ~0.6). Replaces a scorer's label with evidence. |

My novelty guesses, all [memory] and unchecked:
- Probably unpublished: H2 priced and credited, H5 as a transfer, H6 as credit, H14 as a WAR term, H15 as an exact per-ball split, H1 as a presence channel.
- Twists on known stats: H3, H4, H7, H9.

### Considered and rejected

- **Pitcher pace / works fast.** Retrosheet and the Savant search CSV have no pitch timestamps, and the 2023 clock made it moot.
- **Lineup protection.** A known null [memory: _The Book_]. And it is the batter-boost layer the prior study rejected as a double count.
- **Durability as WAR runs.** Already in WAR through playing time (see H18).
- **Pinch-hit cold penalty** [memory: _The Book_]. It is a manager or role effect. Crediting the bench player back would mean debiting someone for a decision, not a play.
- **Deterrence as an added credit.** A double count (see H3). Kept only as the split.
- **"Got the starter out early" as a separate stat.** That is H5's mechanism. On its own it counts the cause without the effect.
- **Inherited-runner stranding for relievers.** The sequencing-neutral version values events state-free, so there is nothing hidden to give out.
- **Productive outs / moving the runner over.** Situational. WAR is situation-neutral by the owner's definition.

## Threats

- **Probes are raw.** Every r above is before controlling for partner players (battery pairings, the runner and batter in adjacent lineup slots, team), so some are inflated:
  - H3 catchers
  - H7 both sides
  - H10 runners
  - H1 runners, who share teams, and teams share pitchers
- **The odd/even split by game** keeps a player's season context (park, teammates) in both halves. Reliability is an upper bound.
- **Pitch-string parsing.**
  - I counted a `1` not preceded by `+` as a pitcher throw to first, and `n_pitch` as uppercase letters minus `N`. The latter counts some non-pitch letters (e.g. pickoff-related codes); check this against `nump` before building on it.
  - My two-strike foul counter is approximate.
- **`loc` is missing for 36% of 2016-19 rows**, so H2 and H4 location filters lose data non-randomly. I used the event's first fielder for H4 instead.
- **Multiple comparisons.** I looked at 17 split-half statistics and 2 conditional rates. No interval is reported, and the n are given. Treat each as a feasibility check, not evidence. No held-out season was used for anything.
- **Conservation traps.** H3, H11, H17 and H18 are only legitimate as splits or descriptions. H13 must come out of presence, not on top. Each transfer (H2, H5, H6, H9, H10) needs a new identity line in `conservation.py`.
- **Circularity.** H5 and H6 fund credit by debiting teammates using opponent quality. If that quality is estimated from the same games, it leaks. Use other-game (leave-one-game-out) pitcher rates.

## Next

1. **H12 + H5:** pitcher-level opponent adjustment, then the starter-exit hazard and the drain transfer. Fit on 1998-2014, test other-half reconstruction 2015-2025. About a day.
2. **H14 size check:** the per-pitcher-season SD of the umpire term. If it is under 0.5 runs, drop it.
3. **H3 / H7 crossed models** in one script (shared code). Reliability of the controlled effects, then plug into the split.
4. **H2** with batter-speed controls and the LHB/RHB asymmetry test across 1998-2014.
5. **H15** once Savant 2021-25 lands: fit xOut on 2021-23, test 2024-25 against flat φ.
6. Validate the pitch-string parsing against `nump` and a hand-checked sample of 50 PAs before any of the above.

Scripts: `explore.py`, `explore2.py` in this folder (Retrosheet 2016-2019, under 2 minutes each, no randomness beyond a fixed crc32 hash of `gid`).
