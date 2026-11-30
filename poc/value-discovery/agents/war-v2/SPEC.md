# WAR v2: one-page spec

Conserving, sequencing-neutral wins above replacement. Inputs: play-by-play with base-out state, runners, fielders and batted-ball type (Retrosheet today; the MLB feed carries the same). Statcast seasons add exit velocity, launch angle, hit coordinates and called pitches. Code: `v2.py` (`build`), switches in `STEPS`; identities in `conserve.py`.

**Words.** *Linear weight*: the season-average run value of an event (single, walk, out…), whatever the base-out state. *Leftover*: a play's run-expectancy change minus the usual change for that event in that state. *RAA*: runs above the league average.

## Per play: who gets what, and who gives it up

| Piece of the play | v2 credit | Gives it up | Status |
| --- | --- | --- | --- |
| The batting event at its linear weight | Batter | (league baseline, by batter type: pitchers batting vs everyone else) | as v1 |
| Double-play part of the leftover (a grounder that became a double play, or did not) | **Batter, once** | v1 booked it on the runners *and* charged the batter again | changed |
| Rest of the leftover on a batted ball with runners on (extra bases taken, outs on the bases, advances on errors) | **0.45 to the runners on base (equal shares), 0.55 to the batter** | v1: all to runners | changed |
| Leftover with nobody on (reaching on an error included) | Batter | | as v1 |
| Steals, caught stealing, pickoffs, advances on wild pitches and balks | The runner named (else runners on base) | | as v1 |
| Strikeout, walk, hit batter, home run allowed | Pitcher | | as v1 |
| Ball in play, at the average value of its type (grounder, fly, liner, bunt) | Pitcher | | as v1 |
| Ball in play, result beyond its type. Seasons without tracking | Fielders 0.465, pitcher 0.535, **on that pitcher's own balls**. Fielders' pool shared by the location-free plays-made rating, scaled to the team pool | v1 took the fielders' share off every pitcher at the team-average rate, so a pitcher kept the plays made behind him | changed |
| Same, Statcast seasons | **Fielders get fielder play in full**: (out made − chance of an out) × (value of a hit − value of an out), chance from exit velocity, launch angle, direction; the fielder who makes the out gets all of (1 − chance), on a ball that falls each fielder is debited his own chance. The park's part (rate on visiting defences, shrunk) is removed from fielders. **Pitcher keeps the rest** (contact, placement, hit detail, the park part) | The pitcher on the mound, ball by ball | new |
| Steal attempt against the battery | Pitcher 0.5, catcher 0.5 | | as v1 (see "assumed") |
| Passed ball | Catcher | | as v1 |
| Wild pitch | **Pitcher 0.5, catcher 0.5** | The pitcher (v1: all his) | changed |
| Called strike or ball above the zone map (Statcast seasons) | **Catcher gets his fitted framing rate on every taken pitch he receives** | The pitcher who threw it, same amount | new |
| Park | Batter debited, pitcher credited `PA × league runs per PA × (game park factor − 1)` | league-neutral | as v1 |
| Schedule | Batter `+0.62 × PA × opponent's run-prevention rate`; pitcher `+0.60 × BF × opponent's offence rate` (rates from the opponent's other games; coefficients fitted 1998-2014) | sums to zero over the league | as v1 |
| Umpire | Not booked | | exposure SD 0.1-0.4 runs a player-season |

## From runs to WAR

1. `RAA = offence + fielding + position + pitching`, each centred on the league that season. Positional adjustments are the conventional ones, re-centred per league so they sum to zero.
2. `wins above average = RAA / (R + h × b)`. `R` = PythagenPat runs per win at the league run level, `2·RPG / RPG^0.287`. `h` = league runs per half inning. `b` = half innings a team pitches beyond those it bats, per home win (0.93, counted from the season's games). No constant is fitted to wins. v1 used `0.93 × RAA / R` with 0.93 fitted to real wins.
3. `replacement wins`: every team-game hands out `1000/4860 = 0.2058` wins. 57% goes to that game's non-pitcher batters by plate appearances; 43% to its pitchers by role-weighted outs (starter 0.12 per nine innings, reliever 0.03). v1 shared one league pool by plate appearances and outs.
4. `WAR = wins above average + replacement wins`, summed over the games a player played **for that team**. A traded player has one line per team.

## Identities the code asserts (840 team-seasons, every switch)

- Team offence credit = the team's events at linear weight + park + schedule + its whole leftover. Largest drift 6e-14 runs.
- Team pitchers + fielders + catchers = events allowed at linear weight + park + schedule + steals, wild pitches, passed balls. Largest drift 6e-14 runs.
- League offence, defence and position each sum to zero; replacement wins sum to 1000 per 2,430 games; each team-game hands out exactly 0.2058.
- Each seam is a pure move: batter's and runners' views of the leftover agree per team-game; pitchers' give-up equals fielders' and catchers' gain per ball and per pitch.
- A team total built with no player key equals the sum of its stint lines.

## Still assumed, not validated

1. **Runner share 0.45.** Physical floor 0.45 (0.50-0.55 on recheck); follows-the-player estimate 0.75. The 90% of the leftover nothing explains is split by the same number.
2. **Steals 50/50.** Estimates run from 0.35 to 0.75 for the catcher depending on the criterion.
3. **Wild pitches 50/50.** Direction is supported; the size is not. The right charge is actual minus expected from pitch difficulty, per pitch.
4. **0.465** for seasons without tracking, and the location-free fielder rating, which absorbs some of its pitchers' quality.
5. **Placement and hit detail stay with the pitcher** in Statcast seasons (no physical owner).
6. **Fielder play is "from the ball alone"**: no starting positions, one flat park rate per park from one season. Individual fielders can sit 10-20 runs from Statcast's own count.
7. **Replacement level** .294, the 57/43 split, starter and reliever rates, positional adjustments: conventions.
8. **Per-game replacement shares** make a starter's replacement credit depend on how deep he goes and on his bullpen.
9. **Runs-to-wins after 2015.** Real wins per run have fallen; nothing here follows that.
10. Park: one run factor. Home field left in. No league-specific baseline.
