# Season 2026: WAR v2.1 and v2.2 from the MLB Stats API game feeds

## Summary

Retrosheet stops at 2025, so the 2026 season is rebuilt here from MLB's public game feeds (every one of the 2,429 completed regular-season games) and the Savant pitch export, in exactly the row shape the lab's v2.1 code reads. The rest of the chain then runs unchanged: the prior study's run expectancy, weights, park and schedule; war-v2.1's pieces and conservation asserts; the Statcast fielder rule and framing; and leverage-weight's W3-full opponent-quality ledger for v2.2.

- **The plays are complete.** 2,429 games, 183,849 plate appearances and 129,239 outs pitched, the same totals Baseball-Reference's 2026 file carries. Every game's rebuilt runs equal its final score; every play's rebuilt runners and outs equal the feed's own.
- **The path matches Retrosheet on 2025.** On 601 randomly sampled 2025 games (a quarter of the season, 29 to 50 per team) rebuilt from their feeds inside Retrosheet's 2025, 97.9% of team-games have every event count identical; the feed shows 2% fewer errors (608 vs 621). v2.1 per team over those games differs by 0.15 wins RMS (team SD 3.85), 0.61 wins RMS scaled to 162 games (largest 1.37); per regular player (222 with 100+ PA or 150+ outs) by 0.05 wins RMS (largest 0.22, Duran and Judge; correlation 0.997). The gap sits in the defensive mirror's outfield-arm and double-play pieces, where the feed's fielder credits differ from Retrosheet's scoring. Small: the 2026 demo is not marked down.
- **v2.1 conserves on 2026** (war-v2.1's own asserts, largest drift 4e-14 runs). League WAR 999.6.
- **v2.2 = v2.1 + W3-full** with leverage-weight's frozen 1998-2014 coefficients (hitters 0.806, pitchers 0.962; schedule remainder 0.296 and 0.024). The W3 parts sum to zero over the season; the league total moves only by the schedule term removed (+8.3 runs). v2.2 − v2.1 per regular: SD 0.085 wins for hitters (502+ PA), 0.076 for pitchers (150+ IP); per team SD 0.72 wins (largest +1.3, −1.6).

## Verdict table

| Idea | Status | Evidence |
| --- | --- | --- |
| Feed-built plays reproduce Retrosheet's | supported | 601 sampled 2025 games: 97.9% of team-games identical on every count; v2.1 team gap 0.61 wins RMS per 162 games, player gap 0.05 wins RMS (r 0.997) |
| 2026 plays are complete | supported | 2,429 games, 183,849 PA, 129,239 outs; 0 games whose runs differ from the final score; 0 post-play state mismatches in 141,328 checked plays |
| v2.1 conserves on a feed-built season | supported | conserve21 asserts pass; mirror + opponents' leftover 5e-15 runs |
| v2.2 conserves | supported | W3 parts sum to 0.0 per role; league change = schedule term removed exactly |

## Details

Pipeline (run from the worktree root, each under `nice -n 19 python3 -I`):

1. `fetch.py` — polite fetcher (one request start per 3.5 s across processes, the lab's User-Agent, no retry on 4xx, long back-off on 429/5xx; nothing was refused). Schedule, Savant pitch export per game day, Savant boards (sprint speed, OAA, expected stats), game feeds for 2026 (all) and 2025 (a seeded random order, for the validation).
2. `p0_feed.py 2026` — feeds + Savant fielders → Retrosheet-shaped plays (`scratch/run_2026/retrosheet/2026plays.zip`). Checks: `scratch/run_2026/check_2026.json` (fielders from Savant on 190,030 of 190,069 rows; tracked lineup agrees with Savant on 1,520,237 of 1,520,240 positions).
3. `p1_pipeline.py 2026` — the prior study's code unchanged: 2026's own RE24 table and linear weights, park factors (three-season home/road, so 2026 is regressed with 2025 Retrosheet; the feed's venues are mapped to Retrosheet park codes), schedule term (coefficients 0.624/0.602, the 1998-2014 fit, asserted unchanged), war-v2 and v2.1 pieces.
4. `p2_statcast.py 2026` — Savant join (183,849 of 183,849 PA; hit/no-hit agreement 1.0), cross-fitted contact stages, the Statcast fielder rule with the park rate pooled over 2024-26, the per-play runner rule with 2026 sprint speed, and zone-model framing on 371,385 taken pitches (calls that stood after ABS challenges).
5. `p3_grade.py 2026` — war-v2.1's conservation asserts and the one-season team grade (`scratch/run_2026/grade.json`).
6. `p7_v22.py 2026` — v2.2 (`results/v22_2026.json`).
7. `p0_feed.py 2025 2025h`, `p1_pipeline.py 2025h`, `p6_validate.py` — the 2025 validation (`results/validate_2025.json`).

2026 season constants: runs per win 9.55 (wins per run 1 / (rpw + r_hi × b) ≈ 1/10.0), league runs per PA 0.118, RE(empty, 0 out) 0.501. Park factors range from SEA 0.86 and TEX 0.87 to PHI 1.14 and COL 1.24.

2026 team grade (one season, 30 teams; v2.1 Statcast configuration): RMSE 2.23 wins against neutral BaseRuns+, 2.72 against neutral PythagenPat on real runs, 5.34 against actual wins.

**Validation design (pre-declared by the earlier run of this folder).** "2025h" is Retrosheet's 2025 with a seeded random sample of games replaced by their feed-built rows (player ids mapped back to Retrosheet ids through the Chadwick register). Both seasons then go through the same code, so their RE24 tables, weights and baselines are nearly identical, and any gap on the sampled games is the conversion's. Results (`results/validate_2025.json`): every sampled game has the same final score in both sources and every feed player maps to a Retrosheet id. Totals over the sampled games, feed vs Retrosheet: plate appearances, outs, runs, hits by type, walks, strikeouts, steals, caught stealing, wild pitches, passed balls, balks and balls in play are identical; reached on error 268 vs 267, fielder's choices 175 vs 178, double plays 749 vs 752, pickoffs 96 vs 95, errors charged 608 vs 621; switch hitters coded "B" on 4,947 vs 4,921 plate appearances. Season constants are identical to five decimals. v2.1 (Retrosheet-rule configuration on both sides, per-play runner rule off) per team over the sampled games: WAR mean +0.05, RMS 0.15, largest 0.33 wins; offence RMS 1.2 runs, fielding RMS 1.0, pitching 0.2. Of 2025's v2.1 top ten, the sampled-game gaps are Judge −0.21, Witt +0.21, every other one within 0.06.

One coding fix was made during this run, before any comparison with the sites: the feed gives a switch hitter's side for each plate appearance, while Retrosheet codes him "B" on all of them. W3-full's platoon cell is built on Retrosheet's coding (leverage-weight had already fixed the same class of error), and with the feed's coding every switch hitter looked like he always had the platoon edge and was docked (the five largest 2026 losers were all switch hitters). `p0_feed.py` now codes listed switch hitters "B"; 2026 was rebuilt from the start. v2.1 is unchanged by it (league WAR 999.593 both times); v2.2's spread among regular hitters fell from 0.14 to 0.085 wins.

**v2.2 leaders 2026** (our own numbers, WAR): Crow-Armstrong 10.06, Turang 6.99, Misiorowski 6.87, Alvarez 6.77, Schlittler 6.75, C. Sánchez 6.54, O. Lopez 6.49, Ohtani 6.49, De La Cruz 6.44, B. Lowe 6.36. Largest v2.2 − v2.1 among 502+ PA hitters: Schwarber +0.35, Harper +0.34, Rice +0.30, Olson +0.30, Bellinger +0.22 (left-handed sluggers who faced more left-handed and better pitching than their group); Tovar −0.13, Hicks −0.13, Happ −0.11. The same pattern leverage-weight found in 2025.

What is NOT committed: the raw downloads (`scratch/raw/`), the derived play tables (`scratch/run_*`; they are MLB's play-by-play reshaped, so they stay out of git under the lab's no-third-party-data rule) and any comparison with the sites' published WAR. `p4_history.py`, `p5_cubs.py` and `results/history*` belong to an earlier, stopped assignment in this folder and are not part of this result.

## Threats

- **Feed coding.** Runner movements, the extra-inning runner and pinch runners are rebuilt from the feed; the post-play check catches state errors, and the 2025 validation measures what is left.
- **One season.** The team grade is 30 team-seasons; intervals are wide.
- **W3 coefficients are frozen** from 1998-2014. In 2026 the universal DH and the ABS challenge system change the run environment; nothing was refitted.
- **Park for 2026** uses only 2025-26 (no 2027 yet), as for any last season.

## Next

Rebuild the full 2025 season from feeds (all 2,430 games) for a whole-season comparison, and pre-register 2026's W3-full checks as leverage-weight proposed.
