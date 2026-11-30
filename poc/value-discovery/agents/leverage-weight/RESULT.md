# Leverage weighting, blowout filters and opponent quality, as steps on top of v2.1

> The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

## Summary (max 250 words; the lead reads this first)

Each play's credit, every party's, was weighted by the state before the play. Fit 1998-2014; held out 2015-2025 without 2020 (300 team-seasons). v2.1 misses by 2.20 / 2.72 / 4.82 wins (neutral BaseRuns+ / neutral Pythagorean / actual).

- **The blowout taper (W1), leverage (W2), team-normalised leverage (W6) and filter-and-rescale (W5) all trade run accuracy for actual wins.** W2 (k 0.75): actual 4.82 → 2.69, neutral targets +1.6 and +0.6. W1: −0.30 actual, +0.5 / +0.6. W5: −0.39, +0.6 / +0.7.
- **The gain is game-timing luck.** W2's team change explains the same games' miss (r 0.85), not the other games' (0.06). W1 and W5 are about 0. Player differences do not repeat (year to year 0.04 to 0.08), except a reliever's role leverage (0.35), which buys nothing held out.
- **The bad-team worry does not show.** Differences are unrelated to team quality (r −0.03 to +0.003) and do not change when a player moves. A blowout discounts both teams. W6-team equals W2.
- **W3-full (per-PA opponent quality both ways, replacing most of the schedule term) is real context.** Players repeat at 0.49 and teams at 0.64. It predicts other games as well as same games. Misses stay flat. Calibration rises 0.907 → 0.927, and the top-tenth over-credit falls 0.78 (0.25 to 1.31). Sheltered lefty platoon hitters lose; lefty sluggers who draw lefty relievers gain.
- **The adversary reproduced W1 and W2,** except the bottom-tenth gain, which is withdrawn.

## Verdict table

| idea id | status | one-line evidence |
| --- | --- | --- |
| LW1 Blowout taper (pre-play leading-side WE; fade from .90, chosen on fit) | refuted as value | Held out: actual −0.30 (−0.46, −0.12), N2x +0.50 (+0.35, +0.66), N0 +0.64 (+0.43, +0.85); top tenth −0.13 (adversary −0.34); team change predicts other games' miss r −0.01; player difference year-to-year r 0.08 |
| LW2 Leverage weight 1 + k(LI − 1), k 0.75 chosen on fit | refuted as value: it rebuilds win probability added | Actual −2.13 (−2.49, −1.76), N2x +1.63 (+1.28, +1.99), N0 +0.64 (+0.29, +1.01); top tenth −2.01 (−3.39, −0.17), adversary −1.69. Same-games r 0.85, other games 0.06 (−0.01, +0.13); player difference r 0.04 |
| LW2a Reliever role part of leverage (mean LI × own rate) | supported as a repeatable role; not as team value | Relievers 150+ BF: odd/even 0.34, year-to-year 0.35, SD 0.47 wins. Held out it buys nothing on actual wins (−0.00) and costs +0.83 / +0.41 on the run targets |
| LW5 Filter-and-rescale (.90, shrink 100 chosen on fit) | refuted as value | Actual −0.39 (−0.61, −0.16), N2x +0.63, N0 +0.69; other games 0.00; year-to-year 0.02. It does not conserve: role resets of 60-165 runs per league-season |
| LW6 Team-normalised leverage | refuted; same as LW2 | Every number within 0.05 of W2 (k = 1). A blowout docks both teams, so team-normalising changes nothing |
| LW6p Player-normalised leverage | refuted as value: pure timing | Fixes both ends (top +0.50, bottom +0.23, slope 1.00) and actual −2.17, but its difference repeats at 0.07 and the team change at 0.06 in other games. Rewards when a player's good plays fell |
| LW7 Team-quality bias of a leverage multiplier (owner's concern) | refuted | Player difference per 600 PA against team quality without him: r −0.005 (W1), −0.002 (W2), +0.003 (W6). Movers: slope ≤ 0.0025 wins per 600 per team win, intervals spanning 0 |
| LW3pp Position players pitching as a per-play context | supported, small | Zero-sum inside the play. N2x −0.016 (−0.036, +0.005), actual −0.028 (−0.049, −0.009); top tenth −0.25; 0.08 to 0.14 runs per PA off a position player |
| LW3 W3-full: per-PA opponent quality both ways (log5, platoon within hand, other-games rates) | supported as context; target-neutral | Held out: N2x −0.03 (−0.14, +0.07), N0 +0.03 (−0.10, +0.15), actual −0.02 (−0.14, +0.10); slope 0.907 → 0.927; top tenth −0.78 (−1.31, −0.25). Fit: run targets +0.25. Player year-to-year 0.49; team odd/even 0.64; other games 0.10 (0.04, 0.15) ≥ same 0.08 |
| LW3s The schedule term after W3-full | supported: mostly absorbed | Pitchers' schedule fully absorbed (refit coefficient 0.02); batters' 0.30 remains (runner and lineup parts W3 does not see) |
| LW3k KC8 (strikeout-on-strikeout) is separate from W3's main effect | supported | log5-minus-additive per PA SD 0.005 runs vs W3 0.022; its link to the strikeout-rate product r −0.15. KC8's mechanism sits inside log5's arithmetic |
| LW8 Best combination | W3-full alone for three-target balance; W5 + W3-full moves both ends | W5+W3 top −1.21 (−2.10, −0.13), bottom +1.93 (−0.00, +2.68), but N0 +0.73 and its gain on actual wins is luck. W2+W3 is best on actual wins (2.73), also luck |

## Details

### What was built

Scripts, run from the worktree root in this order. Each runs under `nice -n 19` on one core, under 3 GB and 8 minutes.

```
python3 -I poc/value-discovery/agents/leverage-weight/w3_choose.py   # W3 model choice on 1998-2014
python3 -I poc/value-discovery/agents/leverage-weight/ledger.py      # one pass over the plays: weighted sums per v2.1 row
python3 -I poc/value-discovery/agents/leverage-weight/variants.py    # every variant from v2.1's rows (asserts v2.1 rebuilt to 2e-14)
python3 -I poc/value-discovery/agents/leverage-weight/grade.py       # team grade (grade21's harness)
python3 -I poc/value-discovery/agents/leverage-weight/players.py     # who moves, repeatability, team-quality bias, movers
python3 -I poc/value-discovery/agents/leverage-weight/timing.py      # same-games vs other-games luck test
python3 -I poc/value-discovery/agents/leverage-weight/role.py        # the reliever-role piece of leverage
python3 -I poc/value-discovery/agents/leverage-weight/adversary.py   # independent re-derivation of W1/W2
```

`parts.py` copies `build21`'s per-row arithmetic (war-v21) without grouping. Grouped, it equals `build21` to 2e-15 wins. Nothing upstream was rebuilt.

**How a play is weighted.** v2.1 credits rows (player × game × role), not plays. So each row is split in two:

- **The batting event at its linear weight** (batter's side and pitcher's side). This is summed play by play with each play's own weight. It is exact, and it conserves inside the play: the batter and the pitcher get the same weight.
- **Everything else** (leftover advancement, running, double plays, park, schedule, fielding, battery, mirror, framing, positional). This is priced at the mean weight of the plays the row was earned on: batter-plus-runner plays, plays pitched, plays on the field.

This hybrid does not conserve exactly. Each weighted variant is therefore re-centred per role and league-season to its unweighted total, spread by weighted opportunities. That makes "above average" mean above the weighted average. Section "Units and conservation" gives the cost.

**Weights** (pre-play state only):

- d = the leading side's win expectancy before the play, from the prior study's season tables (`we_pre_bat`).
- **W1:** step (0 past τ) or linear fade (1 at τ, 0 at d = 1), τ = .90 / .95 / .98.
- **W2:** 1 + k(LI − 1), k = 0.25 / 0.5 / 0.75 / 1.
- **W6 team:** LI ÷ that team-season's mean LI. The offence's rows use the batting team's mean, the defence's the fielding team's.
- **W6 player:** LI ÷ the player-season's own mean LI, shrunk toward 1 with 50 plays.
- W1 and W2 are rescaled to mean 1 over each league-season's plate appearances.

**W5** (filter and rescale):

- A representative play is one with d ≤ τ where the pitcher is not a position player.
- Per stint and role, the credit rate per opportunity on representative plays is shrunk toward his overall rate with k5 opportunities. It is then credited at his full playing time.
- Opportunities: PA for the batting event; batter-or-runner plays for running and the leftover; batters faced and plays pitched for pitchers; plays on the field for fielders and catchers.
- Each run is then no longer credited once inside a game. Each role's league-season total is reset to v2.1's.

**W3-full** (`ledger.py`):

- Six event classes (K, BB+HBP, HR, 1B, 2B+3B, other) are combined by odds ratios (log5) and valued at the season's class linear weights.
- Rates come from the player's **other games** that season (leave one game out). They are shrunk with 200 PA toward his group: pitchers batting or everyone else; position players pitching or pitchers.
- Platoon: the matchup cell (batter's listed hand × pitcher's hand), relative to the player's own hand group's average. A left-handed hitter is not docked for being left-handed in a right-handed league. Only facing more or fewer same-side opponents than his group usually does counts.
- A hitter gets −(expected with this pitcher − expected against an average pitcher). The pitcher gets +(expected with this batter − expected against his group's average batter).
- Coefficients are fitted on 1998-2014 rows, like the schedule term: 0.81 hitters, 0.96 pitchers.
- The schedule term is replaced by its refitted remainder (0.30 for batters, 0.02 for pitchers). A variant that drops it entirely is also shown.

**Model choice for W3** (`results/w3_choose.json`, 3.2M fit-season PAs). Share of plate-appearance variance explained, per mille, at k = 200:

| Model | Per mille explained |
| --- | --- |
| log5 + platoon | 7.87 |
| additive + platoon | 7.83 |
| log5 | 7.49 |
| additive | 7.44 |

k = 100 to 400 are all within 0.5 of the best; 50 and 1,600 are worse. I chose log5 because it fits best and its probabilities stay valid at the extremes, such as a position player on the mound. The margin over additive is small.

The platoon form was changed after the first run. In that run the cell was relative to the league, and switch hitters as a class were docked, because their cell was being compared with left-handed hitters' rates. I saw this in the named 2025 list (Raleigh, Ramírez, Lindor, Perdomo, Polanco) and fixed it before grading again. It is a design change made after seeing results; it is not tuned to any target.

### Team grade, full seasons, per stint

Typical miss in wins, 2015-2025 without 2020 (300 team-seasons). Tenths are of each system's own prediction. "Over" is mean predicted minus actual.

| System | N2x | N0 | Actual | Slope | Top tenth over | Bottom tenth over |
| --- | --- | --- | --- | --- | --- | --- |
| v2.1 | 2.20 | 2.72 | 4.82 | 0.91 (0.87, 0.95) | +3.68 | −2.12 |
| W1 linear .90 (selected) | 2.70 | 3.36 | 4.52 | 0.91 | +3.55 | −1.05 |
| W1 step .95 | 2.93 | 3.55 | 4.64 | 0.90 | +3.23 | −0.83 |
| W2 k = 0.75 (selected) | 3.83 | 3.36 | 2.69 | 0.94 (0.92, 0.97) | +1.66 | −0.99 |
| W2 k = 1 | 4.75 | 4.15 | 2.56 | 0.93 | +1.73 | −1.68 |
| W6 team | 4.80 | 4.19 | 2.67 | 0.92 | +2.22 | −2.03 |
| W6 player | 4.31 | 3.90 | 2.64 | 1.00 (0.97, 1.02) | +0.50 | +0.23 |
| W5 .90, k 100 (selected) | 2.83 | 3.41 | 4.43 | 0.92 | +3.30 | −0.98 |
| W2 role only | 3.03 | 3.13 | 4.81 | 0.86 | +4.86 | −3.30 |
| W3pp | 2.18 | 2.73 | 4.79 | 0.91 | +3.43 | −1.68 |
| **W3-full** | **2.17** | 2.74 | 4.80 | 0.93 (0.89, 0.97) | +2.90 | −0.91 |
| W3-full, schedule dropped | 2.27 | 2.82 | 4.80 | 0.93 | +2.83 | −0.97 |
| W2 0.75 + W3-full | 3.83 | 3.39 | 2.73 | 0.96 | +1.50 | −0.83 |
| W5 + W3-full | 2.84 | 3.44 | 4.44 | 0.94 | +2.47 | −0.19 |
| W6 team + W3-full | 4.80 | 4.20 | 2.71 | 0.93 | +1.73 | −1.88 |
| W6 player + W3-full | 4.33 | 3.94 | 2.71 | 1.01 | +0.17 | +0.46 |

Paired against v2.1, held out (95% interval; negative means the variant is closer). Every variant's rows are in `results/grade.json`.

| | N2x | N0 | Actual | Top tenth change | Bottom tenth change |
| --- | --- | --- | --- | --- | --- |
| W1 linear .90 | +0.50 (+0.35, +0.66) | +0.64 (+0.43, +0.85) | −0.30 (−0.46, −0.12) | −0.13 (−1.21, +0.62) | +1.07 (−0.57, +2.21) |
| W2 0.75 | +1.63 (+1.28, +1.99) | +0.64 (+0.29, +1.01) | −2.13 (−2.49, −1.76) | −2.01 (−3.39, −0.17) | +1.13 (−1.02, +2.15) |
| W6 team | +2.60 | +1.48 | −2.14 | −1.46 | +0.09 |
| W5 | +0.63 (+0.46, +0.80) | +0.69 (+0.48, +0.91) | −0.39 (−0.61, −0.16) | −0.38 (−1.56, +0.30) | +1.14 (−0.52, +2.07) |
| W3pp | −0.02 (−0.04, +0.01) | +0.01 (−0.01, +0.03) | −0.03 (−0.05, −0.01) | −0.25 (−0.36, +0.10) | +0.44 (−0.15, +0.72) |
| W3-full | −0.03 (−0.14, +0.07) | +0.03 (−0.10, +0.15) | −0.02 (−0.14, +0.10) | **−0.78 (−1.31, −0.25)** | +1.21 (−0.35, +1.78) |
| W5 + W3-full | +0.65 | +0.73 | −0.37 (−0.63, −0.14) | −1.21 (−2.10, −0.13) | +1.93 (−0.00, +2.68) |

**Fit seasons (1998-2014)** move the same way for W1, W2, W5 and W6:

- W1 −0.41 on actual wins.
- W2 −1.92 on actual wins.

W3-full is different there. It is worse on both run targets by +0.25 and flat on actual wins (−0.01). It halves the top tenth (+1.87 → +0.76) and the bottom (−0.99 → −0.35).

The neutral targets remove schedule with team-level opponent ratings, the same arithmetic as v2.1's schedule term. A per-PA opponent term departs from it, which is the target-sharing effect the lab rules warn about. Held out, the gap is 0.

**Slope by era** (actual wins on predicted):

| System | 1998-2005 | 2006-14 | 2015-19 | 2021-25 |
| --- | --- | --- | --- | --- |
| v2.1 | 1.01 | 0.96 | 0.91 | 0.91 |
| W3-full | 1.04 | 1.00 | 0.94 | 0.92 |
| W2 0.75 | 0.99 | 0.97 | 0.97 | 0.92 |
| W1 | 1.02 | 0.96 | 0.92 | 0.90 |

### Is it value or luck? (`results/timing.json`)

These are 810 team-seasons. For each variant, d is its team change from v2.1.

| Variant | SD of d (wins) | d vs v2.1's actual miss, same games | Odd/even r of d | d (odd games) vs miss in even games, and the reverse |
| --- | --- | --- | --- | --- |
| W1 | 1.76 | 0.42 | −0.00 | −0.01 (−0.06, +0.04) |
| W2 0.75 | 3.21 | 0.85 | 0.09 | 0.06 (−0.01, +0.13) |
| W6 team | 4.28 | 0.84 | 0.09 | 0.06 |
| W6 player | 3.84 | 0.81 | 0.08 | 0.06 |
| W5 | 1.91 | 0.21 | (artifact) | 0.00 |
| W2 role only | | 0.33 | 0.32 | 0.03 |
| W3pp | 0.11 | 0.10 | 0.15 | 0.03 |
| **W3-full** | 1.12 | 0.08 | **0.64** | **0.10 (0.04, 0.15)** |

**What the leverage variants are.** The leverage variants' team change correlates 0.71 with run-to-win luck (actual wins minus Pythagorean on own runs). It explains the same games' miss at 0.85 and the other games' at 0.06.

Pricing each event's average run value by the pre-play leverage index is close to win probability added. The weight is fixed before the play. The product of the weight and the event's value is not: it says whether the hits came in big spots.

This is the timing the owner ruled out, re-created without using the outcome's own swing. W1 and W5 are the same kind, smaller.

W3-full behaves the opposite way. Its team change repeats (0.64), and it predicts the other games' miss as well as the same games'. That is what a real context should do.

The W5 odd/even r of −0.76 is mechanical. W5 gives every game in a stint the stint's rate, so its difference in odd games mirrors the even games'.

### The good and bad team tilt, and blowouts

Residual per team-season by final margin, 2015-2025 (by-quality's split; positive means won more than credited). The per-game split cannot be made for W5, which prices a stint, not a game.

| | v2.1 | W1 step .95 | W2 k = 1 | W6 team | W3-full |
| --- | --- | --- | --- | --- | --- |
| Top tenth, wins by 5+ | −4.93 | −2.28 | −0.96 | −1.24 | −3.99 |
| Bottom tenth, losses by 5+ | +4.91 | +1.27 | +0.76 | +1.10 | +4.53 |
| Middle, wins by 5+ | −2.28 | −0.76 | −0.61 | −0.61 | −1.95 |

**What happens to the blowout residual.** Weighting empties the blowout cells, as the owner expected. The same residual reappears in closer games, so the tenth totals move much less than the blowout cells do:

- W2 moves the top tenth by −2.0 (adversary −1.7).
- W1 moves it by −0.1 (adversary −0.3).
- No leverage weighting reliably fixes the bottom: the adversary's bottom-tenth changes are +0.08 (W1) and +0.03 (W2).

W3-full narrows the top (−0.78) without any use of results. Its bottom-tenth gain (+1.21) is not significant.

### Who moves (2015-2025 without 2020, stints, wins; `results/who_moves.csv`)

| Group (n) | v2.1 mean | W1 | W2 k = 1 | W6 team | W6 player | W5 | W3-full |
| --- | --- | --- | --- | --- | --- | --- | --- |
| High-leverage relievers, mean LI 1.5+ (442) | 1.00 | −0.09 | **+0.65** | +0.65 | +0.13 | +0.02 | −0.00 |
| Low-leverage relievers, LI under 0.8 (414) | 0.22 | −0.05 | −0.13 | −0.13 | −0.16 | −0.06 | −0.04 |
| Starters 100+ IP (1,217) | 2.38 | +0.06 | −0.20 | −0.20 | +0.00 | +0.07 | +0.09 |
| Starters on top-tenth teams (126) | 3.34 | +0.26 | −0.15 | −0.13 | +0.10 | +0.15 | +0.04 |
| Starters on bottom-tenth teams (108) | 1.13 | −0.15 | −0.17 | −0.18 | +0.00 | +0.01 | +0.13 |
| Hitters on top-tenth teams (269) | 3.24 | −0.04 | −0.06 | −0.02 | −0.26 | −0.05 | −0.01 |
| Hitters on bottom-tenth teams (249) | 0.94 | +0.09 | +0.12 | +0.11 | +0.19 | +0.11 | −0.00 |
| Best hitters on bottom-two-tenth teams (37) | 3.76 | −0.01 | +0.14 | +0.16 | −0.23 | −0.02 | +0.05 |
| "Mop-up" hitters: top tenth by share of PAs in decided games or against position players (268) | 1.06 | +0.03 | −0.02 | −0.02 | +0.05 | +0.01 | −0.04 |
| SD of the change, all hitters 300+ PA | | 0.38 | 0.86 | 0.86 | 0.77 | 0.45 | 0.19 |

**What moves under each variant.**

- Leverage moves relievers: closers gain about two thirds of a win, starters give it back. That is the sites' reliever leverage rule, re-derived [memory: both sites scale reliever value by leverage].
- The blowout taper moves almost nobody by more than half a win. In a blowout, both teams' players are discounted.
- "Mop-up sluggers" do not stand out. Their blowout plate appearances were not, on average, better than their others.

**Named, 2025** (our numbers, v2.1 → variant, wins; `results/named_2025.csv`):

- **W2 (0.75), largest gains:** Freddie Freeman +1.79, Andrés Muñoz +1.75, Jorge Polanco +1.72, Javier Sanoja +1.67, Aroldis Chapman +1.64.
- **W2, largest losses:** Tyler Alexander −2.29, Luke Jackson −1.75, Lenyn Sosa −1.71, Matt McLain −1.63, Austin Riley −1.61.
- **W5:** Nick Kurtz −1.30 (his rate in decided games was far above his rate elsewhere), Anthony Volpe −1.10, Ozzie Albies −0.95. Oneil Cruz +1.52, Pete Alonso +1.19, Ryan O'Hearn +1.11.
- **W3-full, gains:** Kyle Schwarber +0.46, Shohei Ohtani +0.43, Jake Irvin +0.38, Jacob deGrom +0.32, Bryce Harper +0.32.
- **W3-full, losses:** Kerry Carpenter −0.31, Rowdy Tellez −0.24, Colt Keith −0.24, Nathan Lukes −0.21, Addison Barger −0.20.

The W3 losers are left-handed hitters kept away from left-handed pitching. The gainers are left-handed sluggers who see many left-handed relievers, and starters who faced strong lineups [memory: the hitters' handedness].

### Repeatability of each player's difference (`results/players.json`)

Regulars (400+ PA or batters faced), 1998-2025 without 2020, 9,761 player-seasons. For scale, v2.1's own WAR has odd/even r 0.48 and year-to-year r 0.51.

| Difference from v2.1 | Odd/even r | Year-to-year r | SD (wins) |
| --- | --- | --- | --- |
| W1 linear .90 | 0.04 | 0.08 | 0.37 |
| W2 0.75 | 0.03 | 0.04 | 0.61 |
| W6 team / W6 player | 0.03 / 0.03 | 0.04 / 0.07 | 0.82 / 0.75 |
| W5 | (artifact, see above) | 0.02 | 0.43 |
| W3pp | 0.13 | 0.21 | 0.01 |
| **W3-full** | **0.47** | **0.49** | 0.12 |

**Relievers (150+ BF, 4,979 seasons).** W2 (k = 1) splits into two parts:

- **Role** (his mean leverage times his rate): odd/even 0.34, year-to-year 0.35, SD 0.47 wins.
- **Timing** (when inside his games his plays fell): 0.02 and 0.01, SD 0.62.

So the leverage difference is not a trait, except a reliever's role. The role is the manager's deployment as much as the pitcher's skill; by-quality's T3 is the open lead on that.

### The team-quality bias check (owner's follow-up)

Stints of 300+ PA or BF, 1998-2025 without 2020. Team quality means his team's v2.1 wins per 162 minus his own.

| Variant | Corr(difference per 600, team quality) | Slope, own rate held fixed (wins per 600 per team win) | Movers: change per team win (1,896 moves) |
| --- | --- | --- | --- |
| W1 linear .90 | −0.005 (−0.022, +0.014) | −0.0008 (−0.0015, −0.0002) | −0.0011 (−0.0028, +0.0006) |
| W2 0.75 | −0.001 | −0.0005 (−0.0017, +0.0006) | −0.0009 (−0.0035, +0.0018) |
| W6 team | +0.003 | −0.0004 | −0.0009 |
| W6 player | −0.031 | +0.0007 | −0.0006 |
| W5 | −0.024 | −0.0011 | −0.0010 |
| W3-full | −0.163 (−0.18, −0.15) | −0.0020 | −0.0017 (−0.0021, −0.0013) |

A slope of −0.001 means a move to a team 20 wins better changes his difference by 0.02 wins per 600 PA.

**Why the owner's worry does not show.** The plain multipliers do not punish players on bad (or good) teams:

- A bad team's lopsided games are lopsided for its opponent too.
- A bad team holds good and bad players alike.

That is why W6-team adds nothing to W2.

W3-full's small negative link is the schedule fact itself: a good team's hitters never face their own good pitchers. The schedule term has the same sign.

### W3-full: size, conservation, what is left of schedule

**Size per player-season:**

| Players | W3-full SD (runs) | Without platoon | Schedule term SD | Correlation with the schedule term |
| --- | --- | --- | --- | --- |
| Hitters 400+ PA (5,703) | 1.07 | 0.86 | 0.89 | 0.11 |
| Pitchers 400+ BF (4,061) | 1.33 | 1.20 | 1.08 | 0.60 |

Team-season SD: 11.9 runs, against the schedule term's 9.2 (correlation 0.30).

**What is left of the schedule term.** Held out, batting value regressed on the schedule term gives a slope of −1.10 without either term and −0.44 with W3-full. The refit keeps 0.30 of the batters' schedule term: runners and the lineup's non-PA parts, which W3 does not see. Pitchers' schedule is absorbed (slope −0.004).

**Conservation.**

- **Per play is impossible here.** When both sides are adjusted for the other, the two adjustments in a plate appearance sum to (batter's expected effect − pitcher's), not zero.
- **Over the league it holds.** Each term is centred per league-season, as the schedule term is. The largest league-season total is 40 runs, all from the batters' schedule remainder.
- **W3pp is zero-sum inside the play.** The batter loses what the position player is spared.

**Fielders and catchers.**

- Retrosheet seasons: fielders are already rated against plays of the same batted-ball type and batter hand.
- Statcast seasons: the fielder rule prices each ball's difficulty. That is the opponent-quality term for fielders.
- Steals and wild pitches: the running-game shares (A11) split each play by fixed shares. Neither the catcher's credit nor the runner's is adjusted for the other's quality, and that was not built here.

### Units and conservation (W1, W2, W5, W6)

**Units.** Weights are scaled so each league-season's plate appearances average 1. Credit is in "runs at typical weight" and goes to wins through v2.1's runs per win.

**Re-centring.** Weighted totals are re-centred per role to the unweighted total. Mean league-season gaps before re-centring (batters, pitchers, fielders, in runs):

| Variant | Batters | Pitchers | Fielders |
| --- | --- | --- | --- |
| W1 linear .90 | +77 | −77 | +119 |
| W2 0.75 | −84 | +217 | +143 |

Most of this is the weighted average being a different average: closers' batters faced carry high weight and low run values.

**Game-level drift.** Both teams' credit summed per game has SD 0.99 runs in v2.1, against 1.07 (W1), 1.29 (W2), 1.48 (W6) and 1.62 (W5). Those are the hybrid's and W5's departures from one-run-once-per-game.

**Team totals against runs.** Weighted totals no longer add up to run differential; that is what the +0.5 to +1.6 on the run targets measures.

**The adversary.** It weights each play exactly on both sides. Its league sums are 0 to 1e-12 runs.

### Adversary (`adversary.py`, independent code from the raw plays)

The adversary uses its own team ledger:

- the event's linear weight plus its state leftover, the fielding team charged the exact negative;
- its own park term;
- no schedule term;
- PythagenPat runs per win.

It reproduces the changes. Held out, paired against its own unweighted version:

| | N2x | N0 | Actual | Top tenth | Bottom tenth |
| --- | --- | --- | --- | --- | --- |
| W1 linear .90, adversary | +0.57 (+0.38, +0.74) | +0.67 (+0.48, +0.86) | −0.27 (−0.49, −0.06) | −0.34 | +0.08 |
| W1, main pipeline | +0.50 | +0.64 | −0.30 | −0.13 | +1.07 |
| W2 0.75, adversary | +1.83 (+1.45, +2.25) | +0.87 (+0.49, +1.26) | −1.93 (−2.35, −1.51) | −1.69 | +0.03 |
| W2 0.75, main pipeline | +1.63 | +0.64 | −2.13 | −2.01 | +1.13 |

**Correction folded in.** The main pipeline's bottom-tenth improvements for W1 and W2 (+1.1) do not reproduce (+0.0 to +0.1). They come from the hybrid's per-role re-centring, and they are withdrawn. The claim "weighting fixes the bad-team end" is refuted.

The top-tenth gain of W2 and every RMSE change reproduce within their intervals.

### What was tried (multiple comparisons)

**Variants tried:**

| Group | Variants |
| --- | --- |
| W1 | 6 (3 thresholds × 2 shapes) |
| W2 | 4 values of k |
| W5 | 9 (3 thresholds × 3 shrinkages) |
| W6 | 2 normalisations |
| W3 | 3 (position players only; full; full with the schedule dropped) |
| W3 models | 24, scored only on fit-season plate-appearance fit |
| Combinations | 4, plus the role-only split |

**Selection.** It was by fit-season actual-wins RMSE only (the target the idea serves), never on 2015-2025. The table shows every candidate, so a reader can see that the threshold choice matters little. About 150 intervals are reported, uncorrected.

**Considered and rejected:**

- half-season tests (owner's ruling);
- weighting by the play's own win-probability swing (that is WPA, ruled out);
- a reliever leverage rule fitted to wins.

## Threats

- **The hybrid ledger.** Only the batting event is weighted play by play. Advancement, running, fielding, park and the battery are priced at each row's mean weight, and each role is then re-centred. That is why the per-game drift rises and why the bottom-tenth result failed the adversary. Team-level changes in RMSE and the top tenth reproduce in exact code; player-level numbers for runners and fielders under W1, W2 and W6 are approximations.
- **The re-centring choice.** I re-centred per role (above the weighted average of the role). The alternative, re-centring only the league total, would move credit between hitters and pitchers as classes, by up to 200 runs a season. That is a modelling choice, stated rather than tested.
- **Win expectancy and leverage** come from the prior study's season tables (`events.py`). A different win model would move the decided-game line a little; the thresholds were insensitive (.90 to .98 all show the same pattern).
- **W3 rates use the player's other games in the same season.** Later games inform earlier ones. That is fine for a reflective stat, but an opponent's rate partly carries his luck in other games; shrinkage (200 PA) limits it.
- **Changes after looking.** The platoon form changed after a first run exposed the switch-hitter artifact, and so did the pitcher side's group baseline (the first run double-counted pitchers batting, coefficient 0.19 → 0.96). Both are fixes to definitions, not tuning to a target, but they were made after seeing outputs.
- **Target sharing.** The neutral targets remove schedule by team ratings, as v2.1's schedule term does. That favours v2.1 against W3-full, and explains W3's +0.25 in the fit seasons.
- **Era.**
    - Position players pitching is a current-game issue: 0.14 runs per PA in 2025, 62 such pitchers.
    - Pitchers batting, which W3 handles as a group, ends in 2021. Since 2022 every lineup has a DH, so W3's batter side is cleaner today.
    - The platoon part still applies today, with the three-batter minimum (2020) reducing single-batter matchups [memory].

## Next

1. **W3-full as a v2.2 candidate**, replacing the schedule term (keeping the batters' 0.30 remainder), for the owner's ruling. Pre-register 2026 for its top-tenth and slope gains.
2. **Split W3's platoon part out for the owner.** Docking sheltered platoon hitters is context-neutral, but it touches how managers deploy players.
3. **Reliever role leverage** (repeatable, r 0.35) as deployment: does it follow the pitcher or the manager across teams? Under conservation it must come out of someone (by-quality T3).
4. **An exact per-play ledger** for every v2.1 piece would remove the hybrid's re-centring and settle the player-level W1/W2 numbers. Given the timing result, it is low priority.
5. **Extend W3 to the running game** (catcher's arm against the runner's speed, and back), where A11's fixed shares now stand in.
