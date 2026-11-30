# Play-level validation 1: balls in play. Does credit land where the physics says?

## Summary (max 250 words; the lead reads this first)

One season (2025; 2024 still downloading). 124,281 batted balls with exit velocity, launch angle and direction were joined to the prior study's plays (99.9% match). Each ball in play was cut into pieces that add up exactly: type, contact beyond type, placement, fielder play (out made minus the chance of an out from the ball alone), hit detail.

- **The prior split does not land where the physical record says.** Per ball, 64% of the shared "pot" is fielder play (71% grounders, 59% flies, 57% liners), not 46.5%. At team level fielders are credited 45 cents per run of fielder play (interval 37 to 51).
- **Worse, the prior rule as coded never takes a pitcher's own fielding luck off him.** It hands back the team-average rate, so a regular starter keeps 6.3 runs (RMS) of his fielders' plays (no split: 7.0; per-play split at 0.465: 3.8).
- **Batted-ball type is a weak stand-in for contact.** Contact beyond type is 3.5 runs (SD) per starter and 11 per team; the prior rating books it on fielders nearly one for one before scaling.
- **Individual fielders:** the prior credit moves 0.30 runs per run of Statcast OAA. A ball-based rating tracks OAA better (0.61 vs 0.51, interval of the gain −0.01 to +0.21: suggestive, not proven) and would move 29% of regulars by 3+ runs.
- **Supported rule:** pitcher gets expected value from exit velocity and launch angle; fielders get plays against difficulty, in full, per play.

## Verdict table

| Idea | Status | One-line evidence |
| --- | --- | --- |
| Prior rule: pitcher credit tracks contact quality allowed | refuted | Starter-season correlation 0.68 (0.54–0.78); 7.6 runs RMS gap, of which 6.3 is his fielders' plays |
| Prior rule: fielders' credit tracks what fielders did | partly | Team-season correlation 0.89 but slope 0.45; 16 runs RMS of fielder play per team stays on pitchers |
| The team-average hand-back (as coded) is as good as a per-play split | refuted | Same φ: fielder-play runs left on a starter 6.3 (5.6–7.0) as coded vs 3.8 (3.3–4.2) per play |
| φ = 0.465 is the right share for a reflective stat | refuted | Per-ball share of the pot that is fielder play: 0.636 odd dates, 0.639 even dates |
| φ by batted-ball type helps | inconclusive | Shares differ (G 0.71, F 0.59, L 0.57, bunt 0.89) but misallocation is the same as one φ of 0.64 |
| Any single φ can be right | refuted | Raising φ gives fielders their plays but also other people's contact: best φ for starters ≈ 0.75, still 3.4 runs off |
| "Pitcher gets contact, fielders get plays vs difficulty" | supported (with a caveat) | Zero misallocation on its own definitions by construction; independent check: team fielder-play runs vs Statcast team OAA 0.63 (0.37–0.79), slope 1.06 |
| Prior location-free fielder rating matches who had the play | refuted | Same most-responsible fielder on 55% of balls that fell; 40% of its missed chances are balls with under a 25% chance of an out |
| A ball-based fielder rating beats the prior rating against OAA | inconclusive, leaning yes | 0.61 vs 0.51; outfield 0.65 vs 0.48; intervals of the difference include zero |
| Replacing the fielder rating moves material WAR | supported | SD 2.8 runs per regular in the same team pool, 5.8 runs if fielders get plays in full |
| Luck is small enough to ignore | refuted | Placement 9.4, hit detail 7.8, fence 20 runs (SD) per team-season; about a third of fielder-play spread is not a stable trait |

## Details

### Data and join

- Savant pitch file, 2025 regular season only. `2024` was still in `raw/` (reached mid-May) at the final run, so it was not used.
- Join key: date + the first pitcher of the top of the 1st (identifies the game, doubleheaders included) + inning + half + batter + his k-th plate appearance in that half-inning. Ids crossed with the Chadwick register.
- Match rate: 182,731 of 182,926 plate appearances (99.89%); 124,763 of 124,886 batted balls (99.90%). 124,281 of those (99.6%) have exit velocity, launch angle and hit coordinates. The two sources agree on hit or no hit 100% of the time and on the first fielder 99.86% of the time.
- Units: 2,430 games, 30 team-seasons, 1,014 pitcher-team stints, 98 "regular starters" (330+ balls in play with one team, median 450), 185 "regular fielders" (on the field for 2,000+ balls in play with one team, about 80 full games).
- Per stint throughout: a traded player's balls stay with the team he was on.

### The pieces

Value of a play = the season's average run value of that event (the prior study's sequencing-neutral "linear weight"), seen from the defence, against the league average. For every ball that stayed in the park:

| Piece | What it is | Share of a ball's value | Share of the pot | SD per starter | SD per team-season |
| --- | --- | --- | --- | --- | --- |
| T, type | average for grounder / fly / liner / bunt (the prior rule's pitcher part) | 18% | not in pot | 4.4 | 14.4 |
| CB, contact beyond type | what exit velocity and launch angle say beyond the label | 16% | 19% | 3.5 | 11.0 |
| M, placement | what direction adds (same contact, hit toward or away from fielders) | 11% | 14% | 2.7 | 9.4 |
| RF, fielder play | (out made − chance of an out) × (value of a hit − value of an out) | 50% | 61% | 6.9 | 31.3 |
| RO, hit detail | single vs double on a ball that fell, and similar | 2% | 3% | 1.5 | 7.8 |

- The pieces add up exactly on every play. Their variances sum to 0.98 of the total, so they barely overlap.
- The "pot" is the prior study's name for everything beyond type. Its SD is 8.8 runs per starter and 34.2 per team-season.
- All expectations are averages over the k most similar balls taken only from other games (five game-folds, seeded), so no ball informs its own expectation. No fielder positions are used.
- Own contact table vs Savant's xwOBA: per ball 0.992 correlation; per starter 0.992, 1.1 runs RMS apart on a spread of 8.3. They measure the same thing. Out-of-sample fit, all batted balls: own table 43.5%, xwOBA 43.6%.
- In-park balls: type label explains 18% of value, exit velocity plus launch angle 35%, plus direction 47%. The out model beats the type label 48% to 19% (Brier skill).
- Home runs belong to the pitcher under every rule tested, so they are outside the pieces (see Luck).

### Q1. Pitcher vs fielders

**The rules tested** (16 in all):
- *Prior, as coded* (`assemble.py`, `pit_seq`): the pitcher is charged his own full outcome, then given back φ × his team's average pot per ball. Fielders share φ × the team pot.
- *Per play*: pitcher gets type + (1 − φ) of each ball's pot; fielders get φ of it. Same team totals as the prior, different pitchers.
- φ at 0, 0.25, 0.465, 0.64 (fitted on odd dates), 0.75, 1, and by type.
- *Physics-1*: pitcher gets T + CB only. *Physics-2*: fielders get RF only, pitcher the rest. *Physics-3*: fielders get RF + placement.

**Targets.** Pitcher credit should track contact allowed (T + CB). Fielders' credit should track fielder play (RF). Placement and hit detail have no physical owner; the table shows where each rule puts them.

Runs are RMS over 98 regular starters or 30 team-seasons.

| Rule | Pitcher credit vs contact: play / game / season correlation | Fielder-play runs left on a starter | Contact runs taken off a starter | Starter's total gap to contact | Fielders vs fielder play: team-season slope | Fielder-play runs missing from a team's fielders | Contact runs on a team's fielders | Fielders' total gap to fielder play |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| No split (φ = 0) | 0.59 / 0.58 / 0.68 | 7.0 | 0 | 8.2 | 0 | 30.7 | 0 | 30.7 |
| **Prior as coded, 0.465** | 0.59 / 0.58 / 0.68 | 6.3 | 0.6 | 7.6 | 0.45 | 16.4 | 5.0 | 18.3 |
| Per play, 0.465 | 0.72 / 0.71 / 0.79 | 3.8 | 1.6 | 4.7 | 0.45 | 16.4 | 5.0 | 18.3 |
| Per play, 0.64 | 0.77 / 0.76 / 0.83 | 2.6 | 2.2 | 3.7 | 0.62 | 11.2 | 6.9 | 15.3 |
| Per play, by type | 0.77 / 0.76 / 0.83 | 2.6 | 2.2 | 3.8 | 0.63 | 11.2 | 6.9 | 15.5 |
| Per play, 0.75 | 0.79 / 0.79 / 0.86 | 1.8 | 2.6 | 3.4 | 0.73 | 7.7 | 8.1 | 14.2 |
| Per play, 1 | 0.73 / 0.74 / 0.84 | 0 | 3.5 | 3.5 | 0.97 | 0 | 10.8 | 15.4 |
| Physics-1 | 1 / 1 / 1 | 0 | 0 | 0 | 0.97 | 0 | 0 | 11.5 |
| Physics-2 | 0.84 / 0.83 / 0.90 | 0 | 0 | 3.3 | 1 | 0 | 0 | 0 |
| Physics-3 | 0.97 / 0.96 / 0.98 | 0 | 0 | 1.5 | 0.90 | 0 | 0 | 9.2 |

Intervals (bootstrap, 1,000 draws). Prior as coded: starter correlation 0.54–0.78, fielder-play runs on a starter 5.6–7.0, total gap 6.7–8.5, team fielders' gap 12.9–23.7. Per play at 0.465: 0.68–0.86, 3.3–4.2, 4.1–5.3. Full table: `results/q1_rules.csv`.

**What this says, in fan terms.**
- A regular starter's season carries about 7 runs (two thirds of a win) of his fielders' good or bad plays. The prior rule removes only a tenth of that, because it gives every pitcher on a staff the same per-ball refund. The pitcher who happened to be on the mound for the great catches keeps them.
- For a team, fielders make or cost about 31 runs (SD) in a season by this measure. The prior rule credits them with 16 (SD) and leaves 16 runs RMS of fielder play on the pitching staff.
- φ cannot fix both sides. A bigger φ returns the fielders' plays but also gives them the pitcher's contact, the placement and the hit detail. The best single φ for starters is about 0.75 and still misses by 3.4 runs.
- The physics rules score zero on their own targets by construction. That is a definition, not a finding. The findings are the sizes above and the outside check below.

**Outside check that "fielder play" is the fielders'.** Team fielder-play runs against the sum of Statcast OAA runs for the same team: correlation 0.63 (0.37–0.79), slope 1.06, n = 30. Team contact beyond type against team OAA: 0.15. So OAA sees the fielder-play piece and not the contact piece, as it should. The fielder-play SD (31 runs) is much larger than team OAA's (18): the difference is positioning, catchers and pitchers fielding (not in OAA), and luck.

**Play and game level.** The prior rating, summed over a team's fielders in one game, correlates 0.81 with fielder play in that game but also 0.44 with contact beyond type and 0.29 with placement. Its slope on contact beyond type is 0.96: nearly every run of unusually hard or soft contact is booked on the fielders' ratings before scaling.

### Q2. Which fielder

Ball-based rating, per fielder and per play: he made the out → plus; the ball fell → each fielder is debited his own chance of making that out, taken from who makes outs on similar balls. Two allocation variants were tried:
- **A**: every fielder gets (made − own chance) on every ball. A fielder is debited when a teammate makes a play he sometimes makes.
- **B** (the UZR idea [memory]): the fielder who makes the out gets the whole (1 − chance); debits only on balls that fall.

Both sum to the same team total. B is much less noisy (SD 7.5 runs per regular vs 11.3) and is the one reported.

**Who had the play.** On 32,412 balls that fell for hits:
- The prior rule and the ball-based model name the same most-responsible fielder 55% of the time (flies 70%, grounders 55%, liners 52%).
- The prior rule counts every miss as one full missed chance. 9% of them had under a 5% chance of being caught and 40% under 25%. The ball-based model puts only 12% of its debits there.
- Same fielder, same ball: correlation 0.56 between the two.

**Fielder-seasons (185 regulars).**

| | Value |
| --- | --- |
| Correlation, prior rating vs ball-based B | 0.63 |
| Correlation, prior rating vs variant A | 0.46 (0.34–0.56) |
| SD of the prior rating / of the prior credit after φ and team scaling | 7.7 / 3.7 runs |
| SD of ball-based B | 7.5 runs |
| Change in credit if B replaces the rating, same team pool | SD 2.8 runs, largest 7.2; 29% of regulars move 3+ runs |
| Change if fielders get B in full instead of the prior credit | SD 5.8 runs; 36% move 5+ runs |

At roughly ten runs per win [memory], that is about 0.3 wins (SD) reshuffled among teammates with the pool unchanged and about 0.6 wins if fielders are paid in full.

**Against Statcast OAA** (192 regular player-seasons; OAA knows where the fielder started, so it is the better physical record):

| | All | Infield (115) | Outfield (77) |
| --- | --- | --- | --- |
| Prior rating vs OAA runs | 0.51 (0.41–0.61) | 0.54 | 0.48 |
| Ball-based B vs OAA runs | 0.61 | 0.59 | 0.65 |
| Variant A vs OAA runs | 0.52 | 0.43 | 0.64 |
| Difference B − prior (interval) | −0.01 to +0.21 | −0.09 to +0.18 | −0.02 to +0.34 |
| Slope of prior **credit** on OAA runs | 0.30 | 0.30 | 0.30 |
| Slope of B on OAA runs | 0.76 | 0.73 | 0.78 |

- The prior rating is not far from the physical record in ranking (0.51), and the ball-based rating is better but not provably so in one season.
- The larger problem is scale. A fielder Statcast says saved 10 runs gets about 3 in the prior credit. The other 7 land on his pitchers.
- **Typical shortstop** (35 regulars): prior credit SD 3.8 runs; ball-based B SD 7.4; swapping the rating moves him 3.0 runs (SD).

Leaderboards of our own stat: `results/fielders_physics_top_bottom10.csv`, `results/fielders_biggest_credit_change_top_bottom10.csv`, `results/starters_contact_beyond_type_top_bottom10.csv`.

### Q3. Luck

| Piece no one clearly controls | SD per starter | SD per team-season | Where each rule puts it |
| --- | --- | --- | --- |
| Placement (M) | 2.7 | 9.4 | Prior as coded: the pitcher on the mound keeps his own, fielders get 46.5% of the team total. Physics-1 and -3: fielders. Physics-2: pitcher |
| Hit detail (RO) | 1.5 | 7.8 | Same pattern; physics-2 and -3: pitcher |
| Fence: same contact and direction, out or not | 3.5 | 20.2 | The pitcher, under every rule |
| The unstable part of fielder play | – | about a third of 31 | Prior as coded: the pitcher on the mound. Physics: the fielders |

- Fielder play, odd dates vs even dates: team correlation 0.47, which implies about 64% of the full-season spread is a steady trait of that defence. Individual regulars: the same 64%. This says the piece is real. It is not evidence of correct credit.
- Fence luck by team correlates 0.68 between odd and even dates. Most of it is the home park, which the park adjustment should carry. It is not pitcher luck and not pitcher skill.
- Starter-level odd/even correlations: type 0.23, contact beyond type 0.07, placement −0.04, fielder play 0.19, hit detail 0.09. Contact beyond type barely repeats within a season. For a reflective stat that does not matter: he did allow that contact in those games.

### Which rule the physical record supports

1. **Pitcher:** expected value of each ball from exit velocity and launch angle, not the type label. Correlation with contact allowed goes from 0.68 to 0.90 or better.
2. **Fielders:** plays made against difficulty, **in full and per play**, allocated to the fielder with variant B. Not 46.5%, and never as a team-average refund.
3. **Placement and hit detail:** no physical owner. Placement to fielders (physics-3) leaves the pitcher closest to his contact (1.5 runs); placement to the pitcher (physics-2) leaves fielders exactly on their plays. This is the owner's call. I would give placement to the pitcher, since the batter and pitch decide direction and fielders' positioning is already inside fielder play.
4. If the φ structure must stay: apply it per play and raise it to about 0.64 (0.7 grounders, 0.6 air balls). That halves the fielder-play runs left on a starter (6.3 → 2.6).

### What the site needs to run it nightly

- Exit velocity, launch angle, distance and hit coordinates per ball. The live feed the site already parses carries them (`launchSpeed`, `launchAngle`, `totalDistance`, `coordX`) [read: packages/mlb-api/src/live.ts lines 399–409]. Whether the fielders on the field are in the same payload was not checked.
- Two lookup tables rebuilt from the trailing season's roughly 125,000 balls: contact → expected run value; contact + direction → chance of an out by fielder and the value of a hit vs an out. The nearest-neighbour build takes about a minute on one core; a fixed grid would make the nightly step a lookup.
- A fallback for the 0.4% of balls with no tracking: the type average.
- Early in a season the tables come from the previous year, so a play's credit can shift slightly when they are rebuilt. A reflective stat should say so.

### Tried and dropped

- First decomposition included home runs in the pieces. The type piece then contained the outcome and the pieces overlapped (variances summed to 1.35). Replaced by in-park pieces with fence luck sized separately. Numbers above are all from the second version.
- Neighbour counts chosen by out-of-fold error from 4 and 3 options (400 for contact, 50 with direction).
- Starter threshold moved from 350 batted balls to 330 balls in play when home runs were removed.
- Variant A of the fielder rating (kept in the tables, not recommended).

## Threats

- **One season.** 30 team-seasons; team-level intervals are wide. Not replicated on 2024.
- **Defined truth.** "Contact" and "fielder play" are my definitions. The physics rules win on them by construction. The independent evidence is OAA, and it supports the direction more firmly than the exact sizes.
- **Fielder play is not pure fielder skill.** With no starting positions it contains positioning, bad hops and model error. Its team SD is 1.7 times OAA's. Paying it in full gives fielders that luck; the 64% share and slope near 1 on OAA are per-ball averages.
- **Direction comes from where the ball was fielded**, not its launch direction. This can leak a little outcome into the out model, most on infield hits and bunts.
- **Scorer labels.** Grounder / fly / liner come from Retrosheet and are partly judged after the result.
- **OAA comparison.** Traded players' OAA was split by time on the field for the team check. OAA excludes catchers and pitchers.
- **Model choice.** Variant B was preferred partly because it is closer to OAA; two variants were tried.
- **Value scale.** Linear weights only. The base-out (RE24) version of the pot was not tested.
- **Stability.** No split or transfer assumption is used for any attribution claim. Odd/even correlations appear only as a reality check.
- **Coding.** The prior per-play rating was re-derived and matches the stored per-game table exactly (maximum difference 0.0 over 49,332 rows). The physics pipeline has no second implementation.

## Next

- Rerun on 2024 and earlier seasons once complete (`01_join.py`, `02_prior_tz.py`, `03_stages.py`, `04_analysis.py` all take season arguments) to tighten team-level intervals.
- Download Savant's per-play catch probability or fielder starting positions and replace the from-the-ball out model, which would split positioning from range.
- Rebuild per-stint WAR with physics-2 or -3 and hand it to the full-season and roster-change agents.
- Move fence luck into the park adjustment explicitly and test it.
- Repeat on the base-out version of the pot.
