# Strikeout hitters versus contact hitters: is a strikeout just an out?

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

**A strikeout is not just another out, but the gap is small: 0.019 runs.** Over the states hitters actually face, a ball in play that is not a hit is worth 0.019 runs more than a strikeout (0.019 to 0.020 before 2015; 0.018 to 0.020 in 2023-2025).

- Exact ledger: runner advancement +0.021, reaching on an error or fielder's choice +0.017, double plays −0.019, the strikeout's own upside −0.003, strike-out-throw-out +0.002.
- Against outs that really were outs, a strikeout costs only 0.002 to 0.005 runs. **Almost all of the gap is reaching on an error.**
- It reverses with a man on first and fewer than two outs (a strikeout is 0.06 runs *better* with nobody out). It peaks near 0.4 runs with a man on third and one out.
- **v2 credits both styles fairly on average**: it prices strikeouts and contact outs separately. What it leaves out is situational: 1.0 runs SD per 600 plate appearances, not repeatable (odd/even r 0.01). The top strikeout quarter loses 0.1 to 0.2 runs net; the contact quarter gains 0.15 to 0.4.
- One small mispricing: ground and fly outs share one price (0.4 runs SD per hitter).
- Matchups: strikeout hitters lose a little extra against strikeout pitchers (0.4 runs per 60 plate appearances for an extreme hitter). Held out to 2015-2025; not visible in 2023-2025 alone.
- Lineup mixing: null. Team style: the only clear residual is the BaseRuns yardstick's own blind spot.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| K1 "A strikeout is just another out" | refuted, by a small amount | Non-hit ball in play minus strikeout, standardised over states: +0.0194 runs (0.0190, 0.0198) 1998-2014; +0.0194 (0.0190, 0.0199) 2015-2022; +0.0191 (0.0184, 0.0199) 2023-2025. Ledger exact to 2e-9 runs |
| K1a The gap is productive outs | refuted as the main reason | Advancement +0.021 is cancelled by double plays −0.019 (−0.017 in 2023-25). What is left is reaching on an error or fielder's choice: +0.017 (+0.014 in 2023-25) |
| K1b It reverses in double-play states | supported | Man on first: −0.056 (0 out), −0.025 (1 out); first and second, 1 out: −0.038 to −0.051. 14% of plate appearances. Against grounders alone: −0.12 with a man on first and nobody out |
| K1c The strikeout's own upside | supported, tiny | Dropped third strike 0.0017 → 0.0008 runs per strikeout, wild pitch / passed ball 0.0003 → 0.0001, steal on the pitch 0.0013 → 0.0009; strike-out-throw-out costs 0.0021 → 0.0010 |
| K1d Extra pitches pay for the strikeout | refuted | A strikeout takes 1.4 more pitches than a non-hit ball in play; at the lab's drain value that is +0.0003 runs (bound −0.003 to +0.004) |
| K2a v2 gives each style its event-average credit | confirmed from code | `K` and `OUT` are separate classes with separate season weights; sacrifice flies and reaching on error are the batter's own classes; double plays (against the usual for that out type and state) are the batter's; other leftover is 0.55 batter (v2), 0.15 (v2.1) |
| K2b Out mix × state leaves a real per-player residual | refuted as a skill; real in the games | SD 1.0 runs per 600 PA. Odd/even r 0.01 (fit), 0.02 (test); year to year 0.02 / 0.06; movers −0.03 / 0.00. Team sums match the real-runs residual with slope 0.9 to 1.2 |
| K2c High-K hitters lose with a man on third, gain in double-play spots | supported, both; net small | Top-K quarter, per 600 PA: −0.31 / −0.65 / −0.73 runs with a man on third and under two outs; +0.25 / +0.40 / +0.45 in double-play spots; net −0.14 (−0.21, −0.07) / −0.21 (−0.29, −0.13) / −0.18 (−0.32, +0.01) |
| K2d Ground outs and fly outs priced alike (new) | supported as a mispricing, small | A ground out is worth 0.008 to 0.009 runs less than v2's flat out price, a fly out 0.007 to 0.014 more. SD 0.45 / 0.38 runs per 600 PA; odd/even r 0.71 / 0.67; movers 0.76 (0.71, 0.81) / 0.72 (0.59, 0.80) |
| K2e Strikeout × strikeout matchup is non-additive | supported in runs, held out; not confirmed for 2023-25 | −0.0030 runs per PA per SD × SD (−0.0036, −0.0024) fit; −0.0024 (−0.0034, −0.0014) test; −0.0004 (−0.0029, +0.0018) 2023-25. In log-odds the product is −0.03 (−0.05, −0.00) fit, −0.03 (−0.07, +0.01) test: it is mostly how probabilities combine |
| K2f It matters in a real season | refuted | Non-additive part over a hitter's actual schedule: SD 0.14 runs (fit), 0.09 (test); extremes −1.0 to +0.6 |
| K2g It matters against top pitchers (October type) | supported, small | Against the best quarter of pitchers, a hitter loses an extra 0.0037 runs per PA per SD of his K rate (0.0022, 0.0052) fit; 0.0024 (0.0003, 0.0047) test; 0.0005 (−0.003, +0.005) 2023-25 |
| K2h Lineup mix or spread of K and contact hitters | refuted | Spread of K rate: −0.3 runs per 162 games per SD (−2.2, +1.6) fit; −1.9 (−4.0, +0.6) test. Contact behind on-base: −0.1 (−1.8, +1.6); +1.8 (−0.7, +4.0). Same within team-season |
| K2i Hidden income: errors (contact) and pitches seen (strikeout) | errors real and already credited; pitches worth nothing | Contact quarter earns 1.0 / 0.5 / 0.4 more runs per 600 PA from reaching on error than the K quarter. The K quarter sees 150 to 200 more pitches: +0.04 runs (bound 0.5) |
| K3a K-heavy offences beat their credit | only against the BaseRuns+ target (its blind spot) | Per SD of team K rate: +0.58 (0.42, 0.74) fit, +0.68 (0.49, 0.88) test wins against N2x; against real runs +0.07 (−0.20, +0.34), −0.08 (−0.40, +0.23); actual wins +0.13, 0.00 |
| K3b K staffs get more credit than their runs justify | inconclusive | Against real runs −0.23 (−0.48, +0.01) fit, −0.41 (−0.68, −0.15) test; with team quality controlled (post hoc) −0.17 (−0.45, +0.15), −0.27 (−0.63, +0.07) |
| K3c K or power offences score in lumpier bunches and win fewer games per run | refuted within a season | Lumpiness on K: +0.026 (0.000, 0.051) fit, −0.017 (−0.047, +0.013) test. Actual minus Pythagorean on K: −0.08 (−0.43, +0.26), +0.21 (−0.23, +0.67). On homer-run share: +0.37 (0.01, 0.68) fit, −0.24 (−0.69, +0.18) test (sign flips) |

## Details

### Words

- **Run expectancy**: the average runs a team scores from a given bases-and-outs state to the end of the inning. A play's **run value** is the change in it, plus runs scored.
- **State**: which bases are occupied and how many are out (24 of them).
- **Non-hit ball in play**: a batted ball that was not a hit. It includes outs, sacrifice flies, reaching on an error and fielder's choices. Bunts are kept apart.
- **Plain out**: same runners, one more out. Each play's run value = plain out + **extra**.
- **Linear weight**: the season-average run value of an event, whatever the state.
- Seasons: fit 1998-2014, confirm 2015-2025 (2020 left out of everything except the ledger's 2015-2022 column, which is also shown without it in `results/`), and 2023-2025 alone.

### Question 1. The price of a strikeout, everything counted

Data: 5.1 million plate appearances, 1998-2025 (`b1_build.py`). Strikeouts: 561,043 / 299,075 / 123,685 in the three eras. Non-hit balls in play: 1.53 million / 615,000 / 250,000. Intervals: 300 resamples of games (41,295 / 17,902 / 7,289 games).

Each play's extra is booked to exactly one piece, so in every state the pieces add up to the gap. The largest ledger gap is 2e-9 runs.

**The ledger, runs per out, standardised over the states of all plate appearances** (positive = favours contact):

| piece | 1998-2014 | 2015-2022 | 2023-2025 |
| --- | --- | --- | --- |
| (a) Batter out, a run scores (sacrifice fly, run-scoring grounder) | +0.0150 | +0.0138 | +0.0145 |
| (a) Batter out, runners move up, no run | +0.0062 | +0.0060 | +0.0057 |
| (a) A runner is retired instead, batter safe (net of other movement) | +0.0027 | +0.0026 | +0.0026 |
| (b) Double and triple plays | −0.0193 | −0.0184 | −0.0173 |
| (c) Reached on an error, nobody out | +0.0162 | +0.0152 | +0.0130 |
| (c) Fielder's choice, nobody out | +0.0009 | +0.0011 | +0.0014 |
| (d) Strikeout: batter reaches on a dropped third strike | −0.0017 | −0.0014 | −0.0008 |
| (d) Strikeout: wild pitch or passed ball moves runners | −0.0003 | −0.0002 | −0.0001 |
| (f) Strikeout: runner steals on the pitch | −0.0013 | −0.0008 | −0.0009 |
| (f) Strikeout: strike him out, throw him out | +0.0021 | +0.0013 | +0.0010 |
| Strikeout: other; season-mix sliver | −0.0011 | +0.0004 | +0.0001 |
| **Net: non-hit ball in play minus strikeout** | **+0.0194** (0.0190, 0.0198) | **+0.0194** (0.0190, 0.0199) | **+0.0191** (0.0184, 0.0199) |

Every piece's interval is ±0.0005 or tighter (`results/q1_pieces.csv`).

- **(e) Pitches.** A strikeout takes 1.40 / 1.37 / 1.43 more pitches. The lab's value of an extra pitch is −0.0003 runs the same day (−0.0020, +0.0013) and about +0.0005 over later games [read: agents/pitch-drain/RESULT.md, agents/adv-drain/RESULT.md]. So +0.0003 runs per strikeout, bound −0.003 to +0.004. This sits outside the ledger (it is not in the play's run value) and does not change the answer.
- **(c) Pressure by speed.** The 0.016 is all reaching on error. The part caused by the batter's speed is about 0.4 runs a season for the fastest regulars [read: agents/play-validate-run/RESULT.md]. Not rebuilt.
- **By kind of contact** (same standardisation):

| vs strikeout | 1998-2014 | 2015-2022 | 2023-2025 |
| --- | --- | --- | --- |
| Ground ball | +0.0190 (0.0184, 0.0196) | +0.0187 (0.0179, 0.0195) | +0.0175 (0.0161, 0.0188) |
| Outfield fly | +0.0311 (0.0307, 0.0314) | +0.0296 (0.0291, 0.0302) | +0.0296 (0.0288, 0.0303) |
| Infield fly / pop | +0.0006 (0.0003, 0.0010) | −0.0019 (−0.0025, −0.0013) | +0.0015 (0.0006, 0.0022) |
| Line drive | +0.0003 (−0.0007, 0.0012) | +0.0146 (0.0135, 0.0156) | +0.0156 (0.0141, 0.0171) |

A pop-up is a strikeout. A grounder buys errors (+0.029) and advancement (+0.020) and pays for it in double plays (−0.034). The line-drive jump after 2014 is a change in how sources label liners, not baseball.

- **With each hitter's own state mix** (not standardised) the gap is 0.014 / 0.013 / 0.014 runs. Strikeouts happen a little more often in states where they cost less.

**By state** (non-hit ball in play minus strikeout; positive = the strikeout is worse; last two columns 2023-2025):

| state | share of PA | 1998-2014 | 2015-2022 | 2023-2025 | grounder | fly |
| --- | --- | --- | --- | --- | --- | --- |
| empty, 0 out | 24.4% | +0.009 | +0.011 | +0.009 | +0.018 | +0.001 |
| empty, 1 out | 17.8% | +0.006 | +0.007 | +0.006 | +0.012 | +0.001 |
| empty, 2 out | 14.3% | +0.003 | +0.004 | +0.003 | +0.006 | +0.001 |
| 1st, 0 out | 5.3% | **−0.056** (−0.058, −0.053) | **−0.057** | **−0.061** (−0.066, −0.056) | −0.123 | +0.004 |
| 1st, 1 out | 6.5% | **−0.025** (−0.027, −0.024) | **−0.024** | **−0.027** (−0.029, −0.024) | −0.053 | +0.002 |
| 1st, 2 out | 6.4% | +0.007 | +0.008 | +0.006 | +0.011 | +0.001 |
| 2nd, 0 out | 2.0% | +0.133 | +0.130 | +0.127 | +0.188 | +0.110 |
| 2nd, 1 out | 2.8% | +0.022 | +0.034 | +0.022 | +0.043 | +0.008 |
| 2nd, 2 out | 3.7% | +0.014 | +0.014 | +0.014 | +0.025 | +0.003 |
| 1st+2nd, 0 out | 1.4% | +0.014 (0.006, 0.020) | +0.005 (−0.005, 0.014) | +0.020 (0.005, 0.036) | −0.027 | +0.115 |
| 1st+2nd, 1 out | 2.4% | **−0.038** (−0.041, −0.035) | **−0.046** | **−0.051** (−0.058, −0.043) | −0.099 | +0.014 |
| 1st+2nd, 2 out | 2.9% | +0.017 | +0.020 | +0.012 | +0.023 | +0.001 |
| 3rd, 0 out | 0.2% | +0.160 | +0.141 | +0.143 | +0.132 | +0.208 |
| 3rd, 1 out | 0.9% | +0.362 (0.355, 0.369) | +0.372 | +0.385 (0.368, 0.404) | +0.343 | +0.546 |
| 3rd, 2 out | 1.5% | +0.015 | +0.016 | +0.015 | +0.029 | +0.001 |
| 1st+3rd, 0 out | 0.5% | +0.176 | +0.179 | +0.182 | +0.196 | +0.253 |
| 1st+3rd, 1 out | 1.0% | +0.270 | +0.280 | +0.295 | +0.170 | +0.568 |
| 1st+3rd, 2 out | 1.3% | +0.020 | +0.022 | +0.020 | +0.040 | −0.000 |
| 2nd+3rd, 0 out | 0.4% | +0.236 | +0.241 | +0.231 | +0.248 | +0.279 |
| 2nd+3rd, 1 out | 0.9% | +0.444 (0.435, 0.453) | +0.465 | +0.484 (0.463, 0.506) | +0.550 | +0.554 |
| 2nd+3rd, 2 out | 1.1% | +0.030 | +0.033 | +0.028 | +0.048 | +0.001 |
| loaded, 0 out | 0.4% | +0.179 | +0.196 | +0.219 | +0.201 | +0.373 |
| loaded, 1 out | 0.8% | +0.189 | +0.199 | +0.244 | +0.078 | +0.530 |
| loaded, 2 out | 1.1% | +0.037 | +0.038 | +0.042 | +0.084 | +0.005 |

All intervals are in `results/q1_price_by_state.csv`, with every piece by state.

**Plainly:** with nobody on (57% of plate appearances) a strikeout costs under 0.01 runs more than putting the ball in play for an out. With a man on first and fewer than two outs (12%) it is the better out, because it cannot be a double play. With a man on third and fewer than two outs (5%) it is 0.14 to 0.48 runs worse. A hitter who strikes out 80 more times than a contact hitter and makes the same number of outs gives away about 1.5 runs a season. In 2023-2025 nothing differs: the shift limits, clock and bigger bases did not move the price (double plays cost a little less, errors pay a little less, and they cancel).

### Question 2. Are the two styles credited fairly?

**What v2 does (read from `agents/war-v2/s1_extras.py`, `v2.py`, `poc/war/credit.py`).** The batter gets the season linear weight of his event. The classes are separate: strikeout, other out, sacrifice fly, sacrifice bunt, fielder's choice, reached on error. So a strikeout is already priced apart from a contact out, and the contact hitter keeps his sacrifice flies and errors reached. On top: the double-play part of the play (against the usual for that out type in that state) goes to the batter, all of it. The rest of what the play did beyond the usual (runners moved or not) goes 0.55 to the batter in v2 and 0.15 in v2.1, the remainder to the runners. The *usual* value of his out type in that state, minus its flat price, goes to **nobody**: that is the sequencing v2 strips by design.

So a contact hitter's productive outs are booked like this: the league-average amount is in his out price; more or less than usual for that state is split between him and the runners; the fact that he made the out in a state where it helps is nobody's.

**The per-player residual** (`q2_player.py`; regulars with 400+ plate appearances: 3,625 player-seasons fit, 2,078 confirm, 634 in 2023-2025). For every out: actual run value − flat price = type gap + situation + leftover. Runs per 600 plate appearances:

| piece | who holds it in v2 | SD (fit / confirm) | odd/even games r | year to year r | after changing team r | 2023-25 SD |
| --- | --- | --- | --- | --- | --- | --- |
| Type gap (ground out vs fly out vs liner, one flat price) | nobody | 0.45 / 0.38 | 0.71 / 0.67 | 0.76 / 0.71 | 0.76 (0.71, 0.81) / 0.72 (0.59, 0.80) | 0.40 |
| Situation, all (the states his outs came in) | nobody | 5.0 / 4.5 | 0.39 / 0.27 | 0.40 / 0.25 | 0.34 / 0.16 | 4.3 |
| of which exposure (the states themselves, priced at an average out) | nobody | 4.5 / 3.9 | 0.43 / 0.30 | 0.43 / 0.26 | 0.35 / 0.13 | 3.9 |
| of which out mix × state ("style") | nobody | 1.01 / 1.03 | 0.01 / 0.02 | 0.02 / 0.06 | −0.03 / 0.00 | 1.01 |
| ... style from his season mix applied to his states | nobody | 0.22 / 0.25 | 0.39 / 0.47 | 0.38 / 0.46 | 0.45 / 0.46 | 0.24 |
| ... style from changing his mix by state | nobody | 0.98 / 0.98 | 0.00 / −0.02 | 0.00 / 0.01 | −0.06 / −0.04 | 0.96 |
| Leftover (beyond the usual for that out and state) | batter and runners | 2.8 / 2.7 | 0.17 / 0.19 | 0.30 / 0.26 | 0.26 / 0.19 | 2.6 |

For scale, K share of outs itself: odd/even r 0.85, movers 0.83 to 0.88.

Reading it:

- **Exposure** is where the runs are (4 to 5 runs SD), and it is the lineup slot and the teammates, not the hitter's style. It half-follows the hitter because lineup slots do.
- **Style (out mix × state)** is 1 run SD and pure noise at player level. Hitters do not repeatably strike out less when it matters: the "changes his mix by state" part has reliability 0.00. This agrees with the lab's clutch null [read: ../../IDEAS.md X1].
- The small repeatable part (0.2 runs SD) is just K share meeting the states: −0.14 runs per 10 points of K share (fit), −0.20 (confirm).

**By state, by quarter of K share** (runs per 600 PA beyond flat pricing; intervals by resampling players):

| | contact quarter (K on 16-21% of outs) | top-K quarter (36-42%) |
| --- | --- | --- |
| Man on third, under two outs. 1998-2014 / 2015-2025 / 2023-2025 | +0.68 / +0.49 / +0.42 | −0.31 / −0.65 / −0.73 |
| Double play in order | −0.43 / −0.23 / −0.22 | +0.25 / +0.40 / +0.45 |
| Everything else | −0.11 / +0.13 / +0.12 | −0.08 / +0.05 / +0.10 |
| **Net over the season's states** | +0.15 (0.08, 0.21) / +0.38 (0.31, 0.47) / +0.32 (0.16, 0.47) | −0.14 (−0.21, −0.07) / −0.21 (−0.29, −0.13) / −0.18 (−0.32, +0.01) |

Yes to both halves of the question, and the net is not quite zero: about half a run per 600 plate appearances separates the extreme quarters. It is real, tiny, and in the direction "contact is slightly under-credited".

**Who holds credit he did not earn: the out-type gap.** v2 prices every non-strikeout out alike. But the season-average ground out is worth 0.008 to 0.009 runs less than that price (double plays), the fly out 0.007 to 0.014 more, and the liner −0.02 to +0.02 depending on the labelling era (`results/q2_out_type_price_by_season.csv`). v2's double-play credit does not cover it: that credit is measured against the usual *grounder* in that state, so it sums to zero over grounders. Ground-out hitters therefore hold a little credit they did not earn, and fly-out hitters are short.

- Size: 0.4 runs SD per 600 PA; 2025 extremes Chandler Simpson −1.4 and Cal Raleigh +1.0 runs.
- **Conserving correction:** price the batter's out by its type (grounder, fly, liner), as v2 already does for the pitcher. It sums to zero over the league each season. It moves no credit between teammates: it moves 0.15 wins SD between teams.
- Player-level test: it follows the player to a new team (r 0.76; 0.72 confirm), the same as for those who stay (0.76; 0.71). **Stability assumption stated:** this test assumes he hits the same way after the move and rewards anything stable; a ground-ball habit is stable, so the test confirms it is *his*, not that the price is right. The price is right by arithmetic: it is the measured season average.
- Team test: the team sum against the real-runs residual has slope 0.6 (−1.1, 2.2) fit and 1.2 (−1.1, 3.3) confirm. Consistent with 1 (a true missing credit) and with 0. Too small to tell.

**Matchups** (`q2c_matchup.py`; 2.31 million plate appearances fit, 1.27 million confirm, 382,000 in 2023-2025; both men 200+ PA; rates from each man's other games; intervals by resampling dates).

- *Strikeout probability.* Log-odds model: batter 0.90, pitcher 0.86, product −0.031 (−0.055, −0.003) fit; −0.034 (−0.068, +0.014) confirm; −0.066 (−0.117, +0.017) 2023-25. The odds-ratio rule (coefficients 1, product 0) [memory] nearly holds. The product term improves held-out likelihood by 0.001 per 1,000 PA (−0.002, +0.003): nothing. An extreme pair (hitter +2 SD, pitcher +1.3 SD) strikes out 40.1% of the time against 40.4% without the product.
- *Run value.* In runs, which is what a linear credit system adds up, the product is real: **−0.0030 runs per PA per SD × SD (−0.0036, −0.0024) fit; −0.0024 (−0.0034, −0.0014) confirm**; −0.0004 (−0.0029, +0.0018) in 2023-2025. A high-K hitter loses more than batter + pitcher says against high-K pitchers, and a contact hitter loses less. Most of it is how probabilities combine (two high rates multiply in odds), not a special skill. The general quality × quality term is zero, as the lab found [read: ../../IDEAS.md T9]: +0.0006 fit, −0.00003 confirm (per 1,000 units).
- Power: batter home-run rate × pitcher K rate is −0.0017 (−0.0023, −0.0009) fit, −0.0028 (−0.0039, −0.0018) confirm. Power hitters also lose extra against strikeout pitchers, so they hold value better against contact pitchers.
- *Size.* Over a hitter's real schedule the pitchers average out: SD 0.14 runs a season (fit), 0.09 (confirm), extremes −1.0 to +0.6. If an extreme strikeout hitter (+2 SD) faced only strikeout pitchers (+1.3 SD): −4.7 runs per 600 PA (−5.6, −3.8) fit, −3.8 (−5.3, −2.2) confirm. Over 60 October plate appearances: −0.4 to −0.5 runs; the contact hitter gains the same.
- *Best quarter of pitchers.* With the hitter's overall quality held fixed, each SD of his K rate costs an extra 0.0037 runs per PA (0.0022, 0.0052) fit and 0.0024 (0.0003, 0.0047) confirm against the best quarter, compared with the rest. 2023-2025: 0.0005 (−0.0035, +0.0047), not confirmed alone.
- *Conservation.* A reflective WAR already books this: each strikeout that happened is charged to the man who struck out. Nothing moves. It matters only for a schedule adjustment (v2's is additive, so it misses 0.1 runs SD) and for October forecasts, which are prediction and not WAR.

**Lineup mixing** (`q2d_lineup.py`; 82,600 team-games fit, 48,600 confirm, 14,600 in 2023-2025; intervals by resampling team-seasons). Outcome: the lineup's run value beyond the sum of its hitters' linear weights, per game. Runs per 162 games per SD of the feature:

| feature | 1998-2014 | 2015-2025 | 2023-2025 | within team-season, 2015-2025 |
| --- | --- | --- | --- | --- |
| Mean K rate of the nine | +0.7 (−1.3, +2.7) | −0.8 (−3.0, +1.5) | −1.5 (−5.8, +2.7) | +1.1 (−3.1, +5.0) |
| Spread of K rate across the nine | −0.3 (−2.2, +1.6) | −1.9 (−4.0, +0.6) | −2.4 (−7.1, +2.4) | −2.7 (−5.9, +0.6) |
| Contact hitters behind on-base hitters | −0.1 (−1.8, +1.6) | +1.8 (−0.7, +4.0) | +3.6 (−1.6, +9.1) | +1.9 (−0.5, +4.7) |

Every interval covers zero. "Contact behind on-base" has the expected sign in three of four later cells and is worth watching, but it is at most 2 to 4 runs a team-season, and any such synergy would have to come out of those hitters' own credit. One historical note: lineups with a pitcher batting ran 11 runs per 162 below their linear weights before 2015 (−14.7, −7.2). That is probably the sacrifice bunt and where pitchers' outs fall (not tested), and it is gone since 2022.

**Hidden income, net per style** (per 600 PA, contact quarter vs top-K quarter):

- Reaching on error: 4.7 vs 3.7 runs (fit), 3.4 vs 2.8 (confirm), 2.6 vs 2.1 (2023-25). Real, shrinking, and v2 already books it on the batter. A system that scores reaching on error as an out hides it.
- Infield hits: 13.6 vs 9.2 runs, 12.5 vs 9.8, 12.5 vs 9.3. Already credited as singles everywhere.
- Double plays: the contact quarter grounds into 12 to 14 per 600, the K quarter 9 to 11. Already charged to the batter in v2.
- Pitches: the K quarter sees 0.25 to 0.34 more per PA, 150 to 200 a season: +0.04 to +0.05 runs, at most 0.5.
- Net hidden, uncredited difference between styles: under half a run.

### Question 3. Team residuals by style

`q3a_preds.py` rebuilds per-stint team totals with war-v21's own code (it reproduces 2.02 / 2.85 / 4.90 for v2 and 2.20 / 2.72 / 4.82 for v2.1) and target-principles' targets. 510 team-seasons fit, 300 confirm, 90 in 2023-2025. Residual = target − credited wins. Slopes are wins per SD of the season-centred team rate (1 SD of K rate = 1.7 points). Intervals: 1,000 resamples of team-seasons.

| v2 residual against | K offence: fit / confirm / 2023-25 | K staff: fit / confirm / 2023-25 |
| --- | --- | --- |
| N2x (neutral BaseRuns+) | +0.58 (0.42, 0.74) / +0.68 (0.49, 0.88) / +0.73 (0.33, 1.16) | −0.44 (−0.65, −0.28) / −0.77 (−0.96, −0.59) / −1.29 (−1.71, −0.75) |
| N0 (neutral, real runs) | +0.07 (−0.20, 0.34) / −0.08 (−0.40, 0.23) / −0.05 (−0.59, 0.48) | −0.23 (−0.48, 0.01) / −0.41 (−0.68, −0.15) / −0.60 (−1.09, 0.03) |
| Actual wins | +0.13 (−0.28, 0.54) / 0.00 (−0.55, 0.46) / −0.22 (−1.05, 0.74) | +0.26 (−0.11, 0.62) / −0.67 (−1.14, −0.23) / −1.00 (−1.79, −0.13) |

v2.1 gives the same picture (`results/q3_style_slopes.csv`): offence K +0.62 / +0.82 / +0.82 against N2x and +0.10 / +0.06 / +0.04 against real runs.

- **Offences.** A K-heavy offence "beats" its v2 credit by 0.6 to 0.8 wins per SD against N2x and by nothing against real runs. That is the yardstick: BaseRuns+ treats every out alike, v2 does not. Style terms remove 13% (7, 18) fit and 26% (18, 33) confirm of the N2x residual, and 1.3% (−0.7, 3.5) and 1.1% (−2.3, 4.3) of the real-runs residual. This repeats residual-team's finding [read: agents/residual-team/RESULT.md T2] and names the K part of it. **Against real runs and actual wins, neither style beats or misses its credit.** Adding power (K given isolated power) changes nothing: K and power are uncorrelated across teams (r 0.11, 0.00).
- **Staffs.** Strikeout staffs look over-credited against real runs by 0.2 to 0.4 wins per SD. But K staffs are good teams (r with credited wins 0.53 fit, 0.73 confirm), and since 2015 v2 over-spreads good teams. With the team's own credited wins as a control (declared after seeing the slope), the staff slope is −0.17 (−0.45, +0.15) fit and −0.27 (−0.63, +0.07) confirm, and against actual wins +0.44 (0.01, 0.90) and +0.07 (−0.60, +0.69). No stable sign. Inconclusive; if real it is a quarter of a win per SD.
- **Power offences** won 0.8 fewer games than credited per SD after 2015 (−1.38, −0.27) and not before (−0.25; −0.62, +0.17). With quality controlled the sign flips (+0.89). This is the post-2015 over-spread, not a style effect.

**Team sums of the player terms** as candidate missing credit (a true missing credit has slope 1 against the real-runs residual):

- Out mix × state ("style"): 0.30 wins SD per team. Slope 0.86 (−0.02, 1.72) fit and 1.06 (−0.02, 2.20) confirm for v2; 1.09 (0.33, 1.87) and 1.16 (0.12, 2.16) for v2.1. Against N2x: 0.06 and −0.14. So it is real runs in those games, sitting in the gap between the event-count target and real runs. It is 0.3 wins a team, and not a repeatable player trait.
- Out-type gap: 0.15 wins SD. Slopes 0.6 and 1.2 with intervals from −1.1 to +3.3.

**Run distribution** (within season):

- Scoring lumpiness (variance over mean of runs per game) on offence K rate: +0.026 (0.000, 0.051) fit; −0.017 (−0.047, +0.013) confirm. On homer share of runs: −0.029 fit, −0.004 confirm. No.
- Actual minus Pythagorean wins on offence K: −0.08 (−0.43, +0.26) fit; +0.21 (−0.23, +0.67) confirm. On homer share of runs: +0.37 (0.01, 0.68) fit; −0.24 (−0.69, +0.18) confirm. The fit-era hit does not survive. Four terms together make held-out error *worse* (−4.8% of variance).
- Lumpiness itself does drive wins per run, as the lab knew: −1.37 wins per SD of own-scoring lumpiness (−1.67, −1.07) fit, −1.36 confirm; +1.17 / +0.92 for runs allowed. Team K rate or homer share just does not predict which teams are lumpy.
- Strikeout staffs allow runs in slightly lumpier bunches (+0.066 fit, +0.036 confirm, both clear of zero), which should help them a little. The direct test on wins per run does not confirm it (+0.29 fit, −0.33 confirm).
- League level: K rate rose 17.7% → 22.0% → 22.5%, homer share of runs 35% → 41% → 41%, lumpiness 2.11 → 2.21 → 2.22. So the game got lumpier as homers rose, in line with the drift the lab found [read: ../../IDEAS.md W14]. But that is three era averages, not a test, and within a season the K-heavy or homer-heavy club is not the one losing wins per run.

### Fan-facing stats (2025, 400+ PA; full top and bottom 10 in `results/q2_2025_*.csv`)

- **Strikeout tax**: for each of his strikeouts, what an average non-hit ball in play was worth in that state, minus a strikeout. League regular: 2.3 runs a season. Most paid: Dansby Swanson 6.2, James Wood 6.1, Kyle Schwarber 5.4, Pete Alonso 5.1, Spencer Steer 4.9. Least: Jacob Wilson 0.1, Luis Arráez 0.2, Caleb Durbin 0.2, Royce Lewis 0.2, Miguel Vargas 0.3. Odd/even r 0.28 to 0.34: it describes what happened; it is half strikeout count and half where they fell.
- **Productive-out runs**: what his non-hit balls in play were worth beyond plain outs (advancement + errors reached − double plays). League regular: 5.0. Top: Otto Lopez 14.2, Oneil Cruz 13.9, Geraldo Perdomo 13.8, Michael Harris 13.3, Pete Crow-Armstrong 13.1. Bottom: Logan O'Hoppe −2.9, Ben Rice −2.8, Michael Conforto −2.5, Willi Castro −2.3, Tyler Soderstrom −2.0. Pete Alonso: +6.7 from advancement, −9.4 from 23 double plays. Odd/even r 0.08 to 0.14 overall; the double-play part 0.30, the advancement part 0.15, the error part 0.06.
- **Out quality** (all outs against an average out in the same state): top Oneil Cruz +7.7, Otto Lopez +7.4; bottom Pete Alonso −9.2, Tyler Soderstrom −8.1.

These describe a season. Only the double-play part and the strikeout count are traits.

### Counted: what was tried

- Question 1: one ledger definition, five contact families, four era cuts. Nothing tuned.
- Question 2, player: 17 components × 3 eras; one quartile cut.
- Matchups: 3 models (K probability; run value with 4 product terms; best-quarter split) × 3 eras.
- Lineup: 3 features × 2 designs × 3 eras.
- Question 3: 7 pre-declared regressions × 6 residuals × 3 eras (126 slopes); 3 post hoc quality-control sets × 6; 4 candidate credit terms × 6; 7 run-distribution regressions.
- Dropped: Retrosheet's own pop-up label (not used consistently; replaced by "fly first handled by an infielder"). Savant pitch files were not needed and not used.

## Threats

- **"Contact out" includes reaching on error.** That is deliberate (the alternative to a strikeout is a ball in play, and errors are part of that), but it is most of the gap. Against outs that were outs the gap is 0.002 to 0.005.
- **The comparison is between events, not hitters.** It does not say what a strikeout hitter would do if he "just made contact": his contact might be weaker. The ledger prices outcomes, not a change of approach.
- **Hit-and-run and runners going on contact** are invisible in Retrosheet. Their effect is inside the advancement and double-play pieces, not separated.
- **Era labels.** Line drives and pop-ups are labelled differently over time. The all-contact number does not depend on labels; the by-type rows do.
- **Run expectancy is a season average**, the same for every hitter and pitcher. A strikeout's cost with a man on third depends on who bats next; not modelled.
- **Style residual is defined against v2's tables.** Its reliability near zero could hide a real skill smaller than about 0.1 r. At 1 run SD that bounds any skill at roughly 0.3 runs.
- **Follows-the-player** tests assume the hitter performs the same after moving and favour stable traits. Used only to show the out-type gap is the hitter's own.
- **Matchup model.** Rates come from the same season (other games), so shared-season effects remain. The run-value product partly reflects curvature a linear model cannot hold; I report it as that. 2023-2025 alone does not confirm it (wide interval that includes both zero and the earlier value).
- **Team regressions**: the staff-K and power findings are tangled with the post-2015 over-spread. The quality control was added after seeing the slopes and is marked post hoc. 126 + 49 slopes were looked at; isolated "significant" cells among them are expected by chance.
- **Lineup features use season rates of the nine starters**; substitutions are ignored.
- **Coding risk.** The ledger identity is checked (2e-9). Team totals reproduce war-v2 and war-v21 to the third decimal. The player decomposition was not independently rebuilt.

## Next

- **Adopt or reject the out-type price for batters** (0.4 runs SD; mirrors the pitcher side). Cheap: one table lookup. Needs the lead's call because it moves 0.15 wins SD between teams.
- **Owner ruling:** the out mix × state term is real runs in the games played (slope 1 against real runs, 0.3 wins a team) and not a repeatable trait. Under "reflective, luck-stripped" it stays out, as now. If the owner wants it in, it belongs to the batter and comes from "nobody", so team totals move.
- **Contact behind on-base hitters**: the one lineup cell with a steady sign. A design with batting-order changes inside a team-season (injuries, trades) on 2026 data would settle it.
- **Statcast split of the contact side** (2023-2025 pitch files): price a weak grounder, a hard grounder and a pop-up separately against a strikeout, and ask whether two-strike "protect" swings produce the cheap kind of contact. That would answer the "what if he just made contact" question the ledger cannot.
- **Staff side**: redo the K-staff residual after the runs-to-wins drift is fixed, so quality and style separate cleanly.
