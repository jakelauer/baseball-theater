# Known stories: what split tests do to real seasons (Jake Arrieta 2015 and others)

All numbers are our own credit (the prior study's sequencing-neutral version, `war_seq`), 2015-2025, from Retrosheet play-by-play. No rWAR or fWAR is used anywhere. "Wins" are wins of credit, with replacement included (WAR) unless a table says WAA (wins above average).

## Summary (max 250 words)

**The owner is right that the other-half test misses individual seasons, but the size of the miss is moderate, and most of the test's team error is luck, not changed performance.**

- **Arrieta 2015.** Our credit gives him 3.35 WAR in the first half and 5.22 in the second, a 3.2-win swing per 180 innings. His first-half rate times his second-half innings projects 2.9 wins against 5.2 earned: a **2.3-win miss**, about **4.3 wins on the test's 162-game team scale**. The reverse direction overshoots by 2.5. Random game splits miss by ±1.3 wins (sd), and only 2 of 40 draws miss by as much as the chronological split did.
- **Three more cases** (Buxton 2017, Kershaw 2016, Soler 2021) show the same pattern. Buxton and Soler are in the top 1% of 2,205 hitter swings.
- **How general.** Hitters swing by 2.2 wins per full season between halves on average (sd 2.7). The same spread appears under random splits (sd 2.6). Half-to-half correlation is only 0.33 for hitters and 0.28 for pitchers, **random or chronological alike**. Real change explains about 7% of the hitter spread; the rest is luck.
- **The ~9-win team error.** Same-half accounting gives a floor of 3.0 wins. The other-half projection gives 9.1 (random) and 10.6 (chronological). About 89% of the squared error is player rates not carrying over. Real within-season change adds about 26% of the chronological squared error.
- Cumulative monthly credit lines for every story player are in Details.

## Verdict table

| id | idea | status | evidence |
| --- | --- | --- | --- |
| K1 | Chronological other-half test misprojects Arrieta 2015 | **supported (moderate)** | raw: −2.3 wins (first→second) and +2.5 (second→first); 4.3 / 4.1 wins on the test's team scale; ballast: −2.6 / +1.5 |
| K2 | Random splits are fine for him | **inconclusive/partly refuted** | spread of his miss is sd 1.28 wins (range −3.6 to +3.0), team scale sd 2.2; the ballast adds a bias of −0.7 wins for stars |
| K3 | Other stories show the same effect | **supported** | Buxton ∓2.8, Soler −3.5/+3.3, Kershaw small (0.1–0.6 raw) but −2.3 with the ballast |
| K4 | Within-season swings are large in general | **supported, but mostly luck** | sd 2.7 (hitters) / 2.6 (pitchers) wins per season; random splits give 2.6 / 2.6; 7% / 0.3% of variance is real change |
| K5 | Within-season variance explains the 9-win team error | **mostly supported, with a twist** | 89% of squared error is beyond same-half accounting; of that, luck dominates (random 9.1 vs chronological 10.6) |
| K6 | Reflective play-by-play credit shows the season as it happened | **supported (descriptive)** | monthly cumulative tables below; sums exactly match the prior study's season WAR (max diff 1.8e-15) |

## Details

### Method and what was reused

- `lib.py` rebuilds the prior study's `war_seq` **per player-game**: the same formulas as `poc/war/assemble.py`, with season-team constants fixed from the full season. Check: per-game credits sum back to `build()`'s `war_seq` per player-team-season, **max abs difference 1.8e-15** over 2015-2025. Context (RE24) pitching credit checks the same way for 2015.
- `engine.py` re-implements the prior study's A1 test (`project`, `half_targets`, the fitted ballast of 200 PA / 50 outs and the regression map `60.17 + 0.972·pos + 0.862·pit` from `a1_settings.json`, fitted on 1998-2014 only). Target: BaseRuns expected wins in the other half, per 162 games.
- **Validation.** Random splits over the 300 test team-seasons (2015-2025 less 2020): RMSE 9.14 (95% CI 8.88–9.38, 10 seeds ×2 directions) against the prior study's published 8.98 (8.71–9.28) on the same raw target. The gap comes from my team constants being season-wide rather than per half and from different random splits. It is inside the interval, so the engine is a fair stand-in.
- The two owner objections apply to this whole panel. The test **assumes each player performs the same in both halves** and biases toward systems whose components are stable. It does take the player's actual half-B playing time, so the "as often" part is handled mechanically. What it assumes away is "as well", and for players with no half-A time it assumes replacement level (rate 0).
- Seeds are fixed. Case splits: 20 random seeds ×2 directions per story player. Population: 10 seeds. No tuning on held-out seasons.

### 1. Jake Arrieta, 2015 Cubs (Retrosheet `arrij001`)

First half = games through the All-Star Game on 14 July [memory] (18 starts); second half = 15 starts.

| half | outs | WAA | WAR | box-score runs per 9 | WAA per 180 IP |
| --- | --- | --- | --- | --- | --- |
| first | 365 | 1.72 | 3.35 | 2.88 | 2.7 |
| second | 322 | 3.78 | 5.22 | 0.92 | 5.9 |

**Season as it happened** (cumulative WAR, our credit; `results/monthly_arrij001_2015.csv`, per start in `arrieta_2015_per_game.csv`):

| month | outs | cum WAR | cum WAA | pitching only, cum, sequencing-neutral | pitching only, cum, RE24 context |
| --- | --- | --- | --- | --- | --- |
| Apr | 80 | 0.83 | 0.48 | 0.95 | 0.90 |
| May | 115 | 1.13 | 0.26 | 1.40 | 0.92 |
| Jun | 99 | 2.05 | 0.74 | 2.35 | 2.01 |
| Jul | 128 | 3.74 | 1.85 | 3.81 | 3.46 |
| Aug | 127 | 5.93 | 3.47 | 5.84 | 5.58 |
| Sep/Oct | 138 | 8.58 | 5.50 | 8.38 | 7.94 |

His credit rises in a straight line from June. The sequencing-neutral version flattens the "0.75 ERA" feel (box-score 0.92 runs per 9 in the second half) into a 3.2-win swing per 180 IP. About 24% of qualified pitchers swing by 3 wins or more, so 3.2 is roughly top-quarter; with the league-median cut his swing is 3.9, which only 13.6% match. Nothing here is extreme next to the hitters below.

**(a) Chronological other-half test** (rates from one half, playing time and actual credit from the other; "wins" = wins in that half; "team scale" = effect on the Cubs' test prediction, per 162 games, after the test's regression map):

| rates from | rate used | projected | actual | miss | effect on Cubs prediction (team scale) |
| --- | --- | --- | --- | --- | --- |
| first half → second | raw | 2.94 | 5.22 | **−2.28** | −4.33 |
| first half → second | test's ballast | 2.65 | 5.22 | −2.57 | −4.86 |
| second half → first | raw | 5.86 | 3.35 | **+2.51** | +4.10 |
| second half → first | test's ballast | 4.89 | 3.35 | +1.54 | +2.50 |

Cubs team totals through the test (per 162, ballast version): second half predicted 86.7 against BaseRuns expected 100.7 (error −14.0, of which −4.9 is Arrieta's miss); first half predicted 92.2 against 88.4 (error +3.8, of which +2.5 is his). Same-half accounting gets both within 3 wins (second half +2.8, first half −2.2).

**(b) Twenty random game splits** (40 draws, both directions), raw rate: his miss has mean −0.06, sd 1.28, mean |miss| 1.00, range −3.57 to +3.00; team-scale effect sd 2.23, mean |effect| 1.73. **2 of 40 draws (5%) miss by as much as the chronological split did.** So a chronological split on Arrieta is unusual, but not exotic.

**(c) With the test's ballast:** mean miss −0.69 (sd 1.22; range −4.21 to +1.69; mean |effect| 1.88 on the team scale). The ballast shrinks everyone toward replacement. That fits the average player and **systematically under-projects stars by about 0.7 wins per half**. Arrieta's ballasted chronological error (−2.6 wins) is about twice this random spread (sd 1.22).

### 2. Three more cases, picked from the data

Search: largest chronological first/second-half swings among qualified hitters (≥150 PA per half; 2,205 player-seasons) and pitchers (≥150 outs per half; 969), the largest swings among players with two clubs, and the longest in-season gaps among high-value players (`t2.py`, `t3.py`). I read about 60 names across five lists and chose recognisable ones; the facts in quotes come from [memory] and are checked against the numbers.

| case | why | rate per 650 PA, first → second half | share of qualified hitters with a swing this big |
| --- | --- | --- | --- |
| Byron Buxton 2017 (MIN) | second-half breakout [memory] | −1.57 → +5.65 (swing 7.2) | 0.8% |
| Jorge Soler 2021 (KC → ATL) | mover whose bat changed with the new team | −4.37 → +2.96 (swing 7.3) | 0.7% |
| Clayton Kershaw 2016 (LAN) | injury-shortened: back injury [memory], 62 team games missed | not applicable (7 PA, 84 outs after the gap) | none |

Monthly cumulative WAR (our credit; zero-game months carry the total forward):

| month | Buxton 2017 | Soler 2021 | Kershaw 2016 |
| --- | --- | --- | --- |
| Apr | −0.18 | 0.11 | 1.51 |
| May | 0.42 | −0.66 | 4.23 |
| Jun | 0.16 | −0.87 | 5.33 |
| Jul | 0.79 | −0.42 | 5.33 (no games) |
| Aug | 2.40 | 0.42 | 5.33 (no games) |
| Sep/Oct | 3.22 | 1.42 | 6.44 |

Test results (miss in wins in that half, raw rate; the sum across a mover's teams; 20 random seeds ×2 directions):

| case | chronological, first → second | chronological, second → first | random sd (|mean|) | random draws as large |
| --- | --- | --- | --- | --- |
| Buxton | −2.83 (team scale −5.44) | +2.84 (+5.60) | 1.25 (0.99) | 5% |
| Soler | −3.53 (−6.9) | +3.26 (+6.42) | 1.09 (0.81) | 0% |
| Kershaw | +0.12 (+0.22) | −0.58 (−1.04) | 0.89 (0.73) | n/a |

- **Buxton:** Twins' BaseRuns expected wins were 70.5 per 162 in the first half and 90.4 in the second. The test's projected total is wrong by 8.4 and 21.9 respectively, of which his own miss is −5.4 and +5.6.
- **Soler:** in the first→second direction, his KC-earned rate is carried to ATL (242 PA) and to KC (71 PA). In the second→first direction his rate pools **ATL and KC games** and is carried back to KC's first half. This is a rate carried over, not WAR credited to KC. It is exactly the use the traded-player rule says must be labelled, and it makes this case's miss partly a team-change artefact. No per-team re-run was done.
- **Kershaw:** the raw rate projects him fine (misses under 0.6 wins), because the test uses his actual short playing time. The damage is the ballast: when his rate comes from 84 outs, shrinking by 50 outs of ballast under-projects his 363-out half by 2.3 wins (43% of what he earned). Missing time is not what breaks the test. Thin evidence for a high rate does, and so does using the **replacement pitchers'** half-A rates for the innings he did not pitch.

### 3. How general (2015-2025 less 2020; `general.py`)

Rate = WAA per 650 PA (hitters) or per 180 IP (pitchers), so differences are wins per full season. Same player-seasons for chronological and random splits.

| group | split | n | sd of (2nd − 1st) | mean abs | median abs | 90th pct abs | share |diff| > 3 | corr between halves |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| hitters (≥150 PA/half) | chronological | 2,205 | 2.73 (2.64–2.81) | 2.17 | 1.86 | 4.50 | 26.5% | 0.33 (0.29–0.37) |
| hitters | random, 10 seeds | 2,205 | 2.64 | 2.10 | n/a | 4.33 | 25.5% | 0.36 |
| pitchers (≥50 IP/half) | chronological | 969 | 2.60 (2.47–2.73) | 2.08 | 1.70 | 4.37 | 24.4% | 0.28 (0.22–0.33) |
| pitchers | random, 10 seeds | 969 | 2.60 | 2.05 | n/a | 4.25 | 24.0% | 0.28 |

- **Reading it.** A typical regular's first and second half differ by about 2 wins per full season. The same happens in random splits, so it is mostly **luck within a sample of about 300 PA**, not changed ability. Estimated real change: hitters sd 0.7 wins, 6.6% of the variance; pitchers about 0.1 wins, 0.3%. Hitters in a given season really do change a bit (Buxton, Soler), but they are rare.
- The chronological mean of the swing is −0.15 (hitters) and −0.35 (pitchers): second halves are slightly worse, probably fatigue and September call-ups.

**Team error, 300 team-seasons, 95% bootstrap over team-seasons** (`general_team_error.csv`):

| error of | random splits (10 seeds) | chronological split |
| --- | --- | --- |
| other-half projection with ballast and the test's map | 9.14 (8.88–9.38) | 10.62 (9.98–11.26) |
| same-half accounting (every player gets what he earned in that half) | 3.03 (2.87–3.20) | 3.21 (3.02–3.39) |
| raw projection, no ballast, no map | 10.75 (10.47–11.03) | 15.91 (14.85–17.01) |
| squared error beyond same-half accounting | 89% | 91% |
| half-B playing time from players with no half-A time | 0.3% | 6.2% |

- **How much of the ~9 wins does within-season variance explain?** Nearly all of it is what players did in one half versus the other, **but mostly the unlucky kind**: 9.1² = 83 under random splits, where there is no systematic change at all. Chronological splits add 10.6² − 9.1² = 29 squared wins, about 26% of the chronological error. That extra comes from real change, call-ups (6% of half-B playing time with no half-A record) and one half-direction bias (second→first half averages −3.3 wins).
- The 3-win floor is team accounting: what the credits add up to against expected wins, which is a different thing.

### Tried and dropped

- Re-running `build()` on each half for exact fidelity (Baselines needs several GB and a minute per half; the per-game version was validated to RMSE instead).
- Per-team rates for traded players: not done; flagged under Threats.

### Files (run from the worktree root, in this order)

`names.py` → `t0.py` (per-game credit, check) → `t1.py` (engine validation) → `t2.py`, `t3.py` (case search) → `cases.py`, `summarize.py` → `general.py` → `arrieta_extra.py` (needs Baselines) → `pct.py`. Outputs in `results/`: `monthly_*`, `halves_*`, `arrieta_2015_*`, `case_summary.csv`, `general_halves.csv`, `general_team_error.csv`. `scratch/` holds a 54 MB per-game table (regenerable with `t0.py`).

## Threats

- **Cases were selected for being extreme.** Buxton and Soler are in the top 1% of swings. Their misses are upper-tail illustrations, not typical. Arrieta was given, not found. About 60 names were read, and the multiple-comparison cost is that "the test fails on known stories" is a statement about chosen stories only; K3 cannot be read as a rate.
- **Fidelity.** Constants are season-wide rather than per half; RMSE 9.14 against the published 8.98 (inside the interval). The chronological row is one split, so its interval covers team-seasons only, not split-to-split variation.
- **Luck versus real change is separated only crudely** (variance difference between chronological and random halves, with unequal halves in the chronological case adding some noise).
- **Rate pooling across teams** for movers (Soler): a rate carried over, never WAR credited to a team, but the second→first direction still carries ATL-influenced rates back to KC.
- **Sequencing-neutral credit flattens "what happened."** Arrieta's 0.92 runs per 9 in the second half shows only partly in `war_seq`, and for other stories the reflective record (RE24 context or play-by-play with timing) may swing further. I checked this only for Arrieta's pitching (context credit gives 2.9 → 5.1 WAR, sequencing-neutral 3.4 → 4.9).
- **Half boundaries differ** (All-Star Game for Arrieta; league-median date elsewhere, including the population).
- **The test's regression map and ballast** were fitted on 1998-2014 random splits and applied unchanged to chronological splits, so some chronological error is miscalibration, not performance.

## Next

- Run the whole panel at full fidelity (rebuild each half) and per team for traded players, so a mover's carried rate is never pooled over teams.
- Replace "half A rate × half B time" with a within-player, games-as-they-happened design: credit follows the play, so a second half like Arrieta's is credited as it happened and the test is whole-season.
- Re-estimate the real within-season change with bigger samples (rolling 150-PA windows) and a mixed model, so real change and luck are separated properly.
- Show the same panel for the context (RE24) credit and for any new play-by-play stat the lab produces.
