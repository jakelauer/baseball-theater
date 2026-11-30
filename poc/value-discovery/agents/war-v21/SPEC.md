# WAR v2.1: one-page spec

Conserving, sequencing-neutral wins above replacement. It is war-v2's WAR with the adversaries' five corrections (`agents/war-v2/SPEC.md` is the base; this page replaces it). Inputs: Retrosheet play-by-play (base-out state, runners, fielders, fielding sequence, pivot, errors, batted-ball type). In Statcast seasons it also uses exit velocity, launch angle, direction, sprint speed and called pitches. Code: `v21.py` (`build21`, switches in `STEPS`), on war-v2's `v2.py` rows. Identities: `conserve21.py`.

**Words.** _Linear weight_: the season-average run value of an event, whatever the base-out state. _Leftover_: a play's run-expectancy change minus the usual change for that event in that state (extra bases, outs on the bases, double plays). _RAA_: runs above the league average. _Mirror_: the defence's side of the leftover.

## Per play: who gets what, and who gives it up

| Piece of the play | Offence credit | Defence credit (same run, opposite sign) | Changed in v2.1 |
| --- | --- | --- | --- |
| Batting event at its linear weight | Batter | Pitcher (balls in play: see the next two rows) | |
| Double-play part of the leftover | Batter, once | **Half to the starter of the play (first fielder in `fseq`), half to the pivot (`pivot`); all to one fielder if he did both** | defence side new |
| Rest of the leftover, with runners on, Retrosheet seasons | **Runners 0.85 (equal shares), batter 0.15** | **The fielder charged with an error on the play; else the outfielder who fielded the ball first; else the team's fielders by balls in play on the field** | both sides |
| Same, Statcast seasons (2024-25) | **Batter: what his measured ball (event, bases, outs, exit velocity, launch angle, direction; cross-fitted) and his own sprint speed predict. Runners: the rest.** No measured ball: 0.85 / 0.15 | as above | new |
| Leftover with nobody on | Batter | as above (error, outfielder, team) | defence side new |
| A plate-appearance play with a steal, wild pitch or passed ball on it (strikeout + wild pitch …) | Runners / batter as above | **The battery, by the running-game and wild-pitch shares below** | defence side new |
| Steal attempts, defensive indifference | The runner named | **Pitcher 0.60, catcher 0.40** | was 0.50 / 0.50 |
| Pickoffs, including pickoff-caught-stealing (read from Retrosheet's event text) | The runner | **Pitcher, all** | POCS was 50/50 |
| Wild pitches and passed balls (together) | Runners | **Pitcher 0.85, catcher 0.15** | was: half of wild pitches and all passed balls to the catcher |
| Strikeout, walk, hit batter, home run | Batter | Pitcher | |
| Ball in play beyond its type, Retrosheet seasons | | Fielders 0.465, pitcher 0.535, on the pitcher's own balls | |
| Same, Statcast seasons | | Fielders get fielder play in full (out made minus chance of an out, valued) **minus the park's part, from visiting defences pooled over 2024-25**; pitcher keeps the rest | park rate was one season |
| Called pitches (Statcast seasons) | | Catcher's fitted framing rate per taken pitch, taken from the pitcher who threw it | |
| Park, schedule | Batter debited / credited | Pitcher credited / debited | |

Every piece is booked once. Play by play, the defence's pieces add up to minus the offence's leftover.

## From runs to WAR (unchanged from v2)

1. `RAA = offence + fielding (incl. mirror) + position + pitching (incl. mirror and battery)`, each centred on the league per season (mirror pieces per plate appearance on the field, by position).
2. `wins above average = RAA / (R + h × b)`: PythagenPat runs per win plus league runs per half inning times the half innings a team pitches beyond those it bats per home win. Nothing is fitted to wins.
3. Replacement: every team-game hands out 1000/4860 wins, 57% to batters by plate appearances, 43% to pitchers by role-weighted outs.
4. `WAR = wins above average + replacement`, summed over a player's games **for that team**. A traded player has one line per team.

## Identities the code asserts (840 team-seasons, every step)

- At v2's switches, `build21` equals war-v2's `build` row for row (largest gap 1e-16 wins).
- Team offence = its events + park + schedule + its whole leftover (drift 6e-14 runs).
- Team defence = events allowed + park + schedule + battery running events + **minus the leftover its opponents were credited for** (drift 6e-14).
- Per team-season, the mirror built with no player key + the opponents' leftover = 0 (7e-15). Per play, inside `p1_plays.py`, to 1e-12.
- Batter and runner views of the per-play rule agree per team-game (9e-16). Pitcher and catcher views of every battery piece agree per team-game (4e-16). Statcast rule: pitchers' give-up = fielders' credit in each park mode (7e-14 over two seasons).
- League offence, defence, position each sum to 0; replacement wins sum to 1000 per 2,430 games; stint lines sum to a team total built with no player key.

## Still assumed, not validated

1. **Who in the field owns the mirror.** Named pieces go to the error, the outfielder who fielded the ball, the double-play starter and pivot. The split between starter and pivot (half each) is a convention. The infield rest goes to the team pot. The pitcher gets none of the non-double-play mirror (a variant giving him 0.15 found no signal: r 0.07 with his contact).
2. **Park inside the mirror** is not removed (about 1.4 runs SD per team-season for outfielders; larger for a single park's left fielder, e.g. Fenway).
3. **Runner share 0.85** where no measured ball exists (range 0.70-0.95). The measured ball explains only 1-2% of the leftover, so the per-play rule is close to a fixed 0.92-0.93.
4. **The per-play rule's speed part** charges fast batters (−0.0023 runs per ft/s per ball, stable). It is not lineup order. Whether it is running or ball detail the cells miss is unknown; either way it is the batter's.
5. **Steals 0.60 / 0.40, wild pitches and passed balls 0.85 / 0.15**: fixed shares from variance splits (battery-running, adv-battery). A fixed share cannot be clean. At 0.15 the catcher gets 0.17 runs per run of his own blocking and 0.17 per run of his pitchers' difficulty.
6. **0.465** for fielders in seasons without tracking (disputed: adv-follow), the location-free fielder rating, placement and hit detail left with the pitcher.
7. Statcast fielder play from the ball alone (no starting positions). The pooled park rate covers two seasons.
8. Replacement level, the 57/43 split, starter and reliever weights, per-game sharing, positional adjustments: conventions.
9. Runs-to-wins after 2015: real wins per run fell; slope 0.91, uncorrected.
10. One park factor; schedule coefficients fitted 1998-2014; umpire not booked; framing rests on zone-model.
