# Adversarial check of: roster-change, deadline-ledger

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

Both agents' arithmetic holds up. I re-ran their key numbers with my own code and got the same values. Two claims hold up as numbers but not as evidence about who should get credit, and one claim is wrong.

1. **"FanGraphs-design credit travels better for arrivals" is the stability bias, not better attribution.** I built synthetic seasons on the real rosters where our split is correct by construction. Talent is fixed, and noise is matched to each credit piece. The same test still favours the FanGraphs design. The encompassing coefficient (whether the FanGraphs version adds anything to ours; 0 = no, 1 = it should replace ours) is +0.68 in the synthetic seasons and +0.89 in the real ones. The sign is positive in 97.5% of the synthetic runs. A world where the pitcher's ball-in-play credit really belongs to his fielders gives +0.95, so the test cannot tell the two worlds apart.
2. **A direct player-level check points the other way.** If a pitcher's ball-in-play credit really belonged to his fielders, it would stop carrying over when he changed teams. It doesn't: year-to-year r is 0.127 for pitchers who changed teams and 0.108 for those who stayed. The small part of that credit that repeats goes with the pitcher.
3. **The deadline "placebo slope 0.25 = a third of the slope is trend" is overturned.** The placebo slope swings from −0.13 to +0.55 depending only on how regression to the mean is corrected. Its fixed correction (0.76) was fitted for longer blocks; the placebo blocks need about 0.40. There is no pre-trend: correlation −0.06. The real slope survives team-quality controls: movers' part 0.92 (0.47, 1.34).
4. Per-stint rules were followed everywhere. The smear control loses for the right reason, but the bar it clears is low.

## Verdict table

| Claim (agent) | Grade | One-line evidence |
| --- | --- | --- |
| R1-a: arrivals' WAR travels at the stayer slope (roster-change) | confirmed numerically; weakened as attribution evidence | mine 1.16 (0.79, 1.51) vs 1.03, same as theirs; synthetic "ours right" 0.83 vs 0.95, synthetic "ours wrong" 0.91 vs 0.88: both worlds pass |
| R1-b: team smear loses, so the test sees individual credit (roster-change) | confirmed | mine −0.0685 (−0.130, −0.013); franchise-clustered (−0.124, −0.013); smear also loses in both synthetic worlds (−0.03, −0.04) |
| R1-c: the test can't separate realistic variants (roster-change) | confirmed | the synthetic encompassing intervals for "ours right" and "ours wrong" overlap almost entirely |
| FanGraphs-design credit travels better for arrivals (roster-change) | confirmed as a carry-over fact; **overturned as attribution evidence** | real +0.89 (0.34, 1.39), clustered (0.43, 1.39); synthetic with ours correct +0.68 (0.15, 1.25), held-out +0.91 (−0.81, 1.93) vs real +1.75 |
| R3: pitcher ball-in-play credit "not shown to travel" (roster-change) | confirmed, but it is what correct attribution gives | synthetic "ours right": stayers 0.44 (0.03, 1.16), arrivals 0.19 (−0.68, 0.79); real 0.09 and 0.27 lie inside |
| R2: deadline test fails its negative control (roster-change) | a design weakness, not a property of the data | an event-based change design beats the smear: deadline-ledger ΔR² −0.039; mine smear slope −0.26 vs ours 1.01 |
| C11: ledger tracks real change, β ≈ 0.8–0.9 (deadline-ledger) | confirmed (mine slightly higher) | mine 1.01 (0.66, 1.33) all, 1.09 (0.63, 1.53) held-out, on 324 events |
| C11: placebo β 0.25, about a third of the slope is trend, corrected slope ≈ 0.55–0.6 (deadline-ledger) | **overturned** | placebo β: −0.13 uncorrected, +0.13 fixed b (theirs 0.25), +0.55 free; pre-trend corr −0.06; β with pre-trend 1.06, with quality controls 0.98 |
| C11: team-smear control fails (deadline-ledger) | confirmed | mine smear β −0.26 (−1.03, +0.59); movers-only smear part −0.20 with controls |
| C11: systems cannot be ranked (deadline-ledger) | not re-run (needs rWAR stints); plausible | the stability simulation shows such tests favour whichever system is most repeatable |
| C10: hitters, ours carries over better than rWAR stints (deadline-ledger) | **weakened** | the outcome is our own batting runs; ours' non-batting part correlates −0.12 (−0.23, 0.00) with it, so any WAR with a larger or differently built fielding/position part loses for reasons unrelated to attribution |
| C10: pitchers, FIP-only rate most portable (deadline-ledger) | confirmed as fact; not attribution evidence | same stability bias; the part of ball-in-play credit that does persist goes with movers (r 0.127 vs 0.108) |
| Per-stint team sums everywhere (both) | confirmed | no season total is ever credited to a team; carried-over rates are labelled as rates; rWAR enters only through stint rows (100% matched) |

## Details

### What I re-ran with my own code

1. **R1 level design** (`r1_replicate.py`).
   - Written from roster-change's RESULT.md, not by running its code.
   - Input: their credit table (`scratch/ps_full.parquet`, built with the prior study's code) and their ballasts.
   - Held-out seasons, ours vs theirs:

     | Number | Theirs | Mine |
     | --- | --- | --- |
     | Stayers' slope | 1.03 | 1.028 (0.874, 1.188) |
     | Arrivals' slope | 1.16 | 1.160 (0.788, 1.513) |
     | Arrivals' partial R² | 0.121 | 0.1206 |
     | Smear's partial R² | 0.052 | 0.0521 |
     | Smear minus ours | −0.068 | −0.0685 (−0.130, −0.013) |
     | FanGraphs-design encompassing, held-out | +1.75 | +1.746 (0.82, 2.72) |
     | FanGraphs-design encompassing, all seasons | +0.89 | +0.889 (0.34, 1.39) |

   - The numbers match to the digit.
   - Each club's seasons share players and front offices, so I also resampled whole franchises (a clustered bootstrap). The intervals barely change: encompassing, all seasons (0.43, 1.39); smear (−0.124, −0.013).
2. **Conservation identity.** The prior study gives fielders a share φ = 0.465 of the team's leftover ball-in-play result, and takes the same share from its pitchers. I checked that both sides add up to the team's leftover (t_res) in every team-season: Σ (fielders' plays-made rating + their share of the leftover) = t_res, and Σ (amount prorated to pitchers) = t_res. The largest error is 3e-14 runs, where the mean |t_res| is 30 runs. So there is no double count at that seam.
3. **Deadline ledger** (`deadline_check.py`).
   - Written independently, with my own rule for who counts as an arrival or departure.
   - Pre-deadline rates come from roster-change's credit up to the deadline day. To keep post-deadline games out of the rates, I used only events with D ≥ deadline − 3 days: 412 of 491 events, 324 of them in the primary set and 143 held out.
   - The neutral BaseRuns target is re-implemented from deadline-ledger's per-game batting lines.
   - Regression-to-the-mean slope b: mine 0.772, theirs 0.763.
4. **Hitter carry-over** (`q1_hitter_check.py`).
   - Same 285 movers as deadline-ledger.
   - ρ for ours: mine 0.230, theirs 0.23.

### Worry 1: how much is component repeatability alone? (`stability_sim.py`, `sim_discriminator.py`)

**Set-up.**
- Every real season, team, player and playing time from 1998 to 2025 is kept.
- Each player gets a fixed true talent for three credit pieces:
  - H: position-player credit per PA;
  - F: pitchers' FIP-type credit per out;
  - D: what ours gives a pitcher beyond FIP-type, i.e. his ball-in-play share, per out.
- Talent is drawn from its posterior given his real career. That keeps the real sorting of good players onto good teams.
- Each stint's result is talent × playing time plus noise. The noise per unit of playing time is calibrated from real consecutive seasons. Year-to-year r is 0.41 for H, 0.40 for F and 0.11 for D, as in the real data.
- The team's result is the sum of its players' realised credit, plus team noise of SD 2.3 wins. That is the real gap between the target and the team sum of ours.
- Then I ran roster-change's R1 statistics: ballast grid chosen on 1998–2014, level design with playing-time controls, partial R², encompassing test, and R3-style component slopes.
- 40 runs per world, seed 20261130.

**The two worlds.**
- **World A, "ours is right":** D belongs to the pitcher, so ours is the correct split.
- **World B, "D belongs to the fielders":** D's repeatable part is the fielders' talent, handed to the team's pitchers by their share of outs. Here the FanGraphs-like split is right.

**Results.** Each synthetic cell is the mean, with the middle 95% of runs in brackets.

| Statistic | Real | World A (ours right) | World B (ours wrong) |
| --- | --- | --- | --- |
| Encompassing, FanGraphs-like minus ours, all seasons | +0.89 | +0.68 (0.15, 1.25); positive in 97.5% of runs | +0.95 (0.49, 1.63) |
| Same, held-out | +1.75 | +0.91 (−0.81, 1.93) | +1.07 (−0.16, 3.14) |
| Partial R², FanGraphs-like minus ours, held-out | +0.017 | +0.007 (−0.015, 0.037) | +0.015 |
| Stayers / arrivals slope, ours, held-out | 1.03 / 1.16 | 0.95 / 0.83 | 0.88 / 0.91 |
| Smear minus ours, partial R², held-out | −0.068 | −0.029 (−0.074, +0.010) | −0.040 |
| D piece: stayers / arrivals, all seasons | 0.09 / 0.27 (their "own ball-in-play" row) | 0.44 / 0.19 (wide) | 0.20 / 0.08 (wide) |
| Pitcher D year-to-year r: stayed with club / changed club (player level) | 0.108 (0.081, 0.136) / 0.127 (0.068, 0.186) | 0.094 / 0.094 | 0.001 / 0.006 |

**How to read it.**
- Even when ours is right by construction, the roster-change test reports the FanGraphs-like split as better. Repeatability alone reproduces about three-quarters of the real all-seasons coefficient: 0.68 of 0.89, and the real value lies inside the World A range.
- The team-level R1 numbers cannot tell World A from World B.
- The player-level carry-over can. In World B, D stops repeating for pitchers who change clubs, and even within a club it barely repeats. The real data look like World A: D's modest persistence is just as strong after a move.
- Limits of that check:
  - D is credit *after* the prior study moved 0.465 of the team's ball-in-play result to fielders, so this speaks to the leftover split.
  - It says nothing about the non-repeating part of D, which no persistence test can assign.
- A simpler version with random talent, so no roster sorting, gives the same direction: World A encompassing +0.42, World B +0.88 (`results/stability_sim_iid.json`).

**Answer to worry 1.** The FanGraphs-design result, the pitcher ball-in-play slopes in R3, and deadline-ledger's "FIP-only rate is most portable" are all what a correct attribution with a low-repeatability component produces. None of them is evidence that ball-in-play credit belongs elsewhere. Roster-change said "this test cannot say" in its prose. But its verdict row says "supported", and its Next section says the pitcher's ball-in-play credit is "the piece under most doubt". Neither is warranted by this evidence.

### Worry 2: per-stint sums

- **Roster-change.**
  - Destination pieces use only the playing time each player had with that franchise.
  - No season WAR total is ever compared with a team.
  - Rates measured on other clubs are rates carried over, and are described that way.
  - Two small labelling issues:
    - A "stayer" whose last-season rate was partly earned with another club (he joined mid-season) still counts as a stayer.
    - "No prior" includes veterans who missed the previous season, not only rookies.
  - Neither breaks the owner's rule.
- **Deadline-ledger.**
  - Pre-D rates are pooled over a player's pre-D teams, and are labelled as carried over.
  - rWAR enters only through per-stint rows: an arrival's earlier stints, or a departure's stint with the team. 2,275 mover rows, 100% matched.
  - Q1 uses only stint-1 rows.
- **Verdict: compliant.**

### Worry 3: does the smear lose for the right reason?

**Mostly yes.**
- The smear is *more* repeatable than individual credit, because team averages are stable. So its loss is not a stability artefact.
- It loses because, for an arrival, his old team's average says little about him. That is the individual signal the test is meant to see.

**The limits.**
- The smear also loses in World B, so beating it shows only that credit carries individual information. It does not show that any particular split is right.
- Blends of 25–75% smear are not detected, as roster-change itself reports.
- On the inconclusive R2 result: I checked for a coding failure. A design built on concentrated deadline events does beat the smear: deadline-ledger, and mine (smear slope −0.26 vs ours 1.01). R2's failure comes from its level design pooled over all team-seasons, with an arrivals' piece SD of only 1.5 wins. It is not a property of the data.

### Worry 4: is the deadline placebo's trend correction right? (`deadline_check.py`)

**No.**
- The correction subtracts (b − 1)(T_pre − 81), with b = 0.76. That b was fitted on season halves of about 100 and 60 games. The placebo blocks average 46 and 55 games, and their own regression-to-the-mean slope is 0.40.
- Meanwhile the predictor is itself a proxy for team quality: corr(pred, T_pre) = 0.33, because good teams buy. So the placebo slope mostly measures how regression to the mean is modelled:

  | RTM handling | Placebo slope |
  | --- | --- |
  | None | −0.13 (SD across seeds 0.12) |
  | Fixed b (their method) | +0.13 (mine; theirs 0.25) |
  | Free coefficient on the first block | +0.55 |

- Almost all placebo pivots fall in the pre-deadline segment. The post segment has only about 14 eligible events.

**What would show a real trend.**
- A team improving inside the pre-deadline stretch would show a positive pre-trend. Corr(pred, pre-trend) is −0.06.
- Adding the pre-trend to the real regression moves β from 1.01 to 1.06.
- Adding T_pre as a free term, last season's neutral wins, and the pre-deadline roster's credited quality gives β 0.98 (0.59, 1.36).
- The movers' own part (prediction minus the league-average-movers prediction, with that and the quality terms controlled) is 0.92 (0.47, 1.34) on all seasons, and 0.98 (0.35, 1.56) held out.

**Corrected statement.** The ledger's slope is about 0.9–1.0, with no measurable trend contamination. The "placebo-corrected 0.55–0.6" should be withdrawn. One caveat remains, shared by both agents: the deadline test carries pre-deadline rates across the move. That is the owner's stated assumption that a player plays the same before and after, and it favours repeatable credit.

### Deadline Q1, hitters

The outcome is "batting + running runs per PA", which is exactly ours' batting component.

| Rate used for the same 285 movers | ρ |
| --- | --- |
| Ours, full | 0.230 |
| Ours, batting + running only | 0.273 (difference +0.04, interval −0.01 to +0.09) |
| Ours' non-batting part (fielding, position, replacement) | −0.12 |

The non-batting part of a WAR works *against* this outcome. rWAR's per-stint rate carries Baseball-Reference's own run values, its DRS-based fielding and positional terms. So its deficit (−0.07) is what you would expect from those definitional differences alone. It is not evidence that ours attributes better. I quote no rWAR values; only the published aggregate was compared.

### Multiple comparisons and forking paths

- **Roster-change** made one design change after seeing held-out results (adding the playing-time controls). It disclosed this, and the change made every variant's test stricter. Its count of about 13 variants × 3 targets is honest. The FanGraphs finding "holds on all three targets", but the targets correlate highly, so that is not three independent replications.
- **Deadline-ledger** fixed its choices before seeing results, as it says.
- **My own runs:**
  - one replication;
  - one simulation design with two worlds and two talent models (random and posterior; posterior is primary, chosen before seeing results);
  - five RTM/control variants of the deadline regression;
  - one hitter check.
  The placebo variants were chosen to diagnose, not to pick a winner.

## Threats

- **The simulation is a model.** Its noise is Gaussian, talent is fixed (no ageing), and noise is calibrated from year-to-year pairs, so talent change counts as noise. Its team spread is lower than the real one (SD 8.9 vs 12.0 wins), so its signal is weaker than the real data's. World B is one specific misattribution (team fielding talent handed to pitchers by outs). Other forms might show other signatures. The simulation shows that stability *can* fully produce the FanGraphs result. It does not show that misattribution is absent. The player-level stayed/changed check is the evidence on that, and it covers only the repeating part of D.
- **My deadline sample differs from theirs:** 324 vs 476 events, rates cut at the deadline day rather than D − 3, and my own arrival and departure rule. So my β is a check, not a substitute.
- **I relied on the two agents' scratch tables** (credit built with the prior study's code). My code is independent from that point on, but an error inside the prior credit build would be shared. The conservation identity and roster-change's exact rebuild match against the prior table limit that risk.
- **Bootstraps** are over team-seasons, or franchises for R1, as a check. Players recur across team-seasons, so the true intervals are a little wider.

## Next

- Replace team-level carry-over tests of the pitcher/fielder seam with **player-level portability on a larger scale**. For example: a pitcher's ball-in-play leftover in seasons with the same fielders vs new fielders, using fielder-overlap share as a continuous dose. Then add **play-level validation**: pitcher ball-in-play credit against Statcast exit velocity and expected wOBA, and fielders' share against OAA, for 2016–25. Neither needs the stability assumption.
- Any future carry-over test should **report the simulated stability-only benchmark** next to each variant comparison, using `stability_sim.py` with the variant's own components. A variant should count as "better" only above that benchmark.
- For the deadline ledger, drop the placebo, or redo it with RTM fitted on placebo-length blocks *and* the predictor's quality proxy controlled. Report the movers-only part with quality controls as the headline.

Files: `r1_replicate.py`, `stability_sim.py` (World A/B simulation; `BT_SIM_TALENT=iid` for random talent), `sim_discriminator.py`, `deadline_check.py`, `q1_hitter_check.py`; outputs in `results/*.json`. Logs are in `scratch/`.
