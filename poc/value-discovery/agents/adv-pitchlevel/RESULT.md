# Adversarial check of zone-model, deception and game-ledger

All numbers below come from my own code in this folder (`a1`-`a9` scripts, `a*.json` outputs), written without running the targets' code. Data: Savant 2025 full-season file, Savant 2024 from the raw daily files (they end 2024-08-22, so **2024 is a partial season: 1,916 games**), Retrosheet `gameinfo`, the prior study's `events` table. No rWAR/fWAR was read or written.

## Summary (max 250 words)

Most headline claims survive. Nothing was overturned. Three things were weakened or need a label.

- **zone-model.** The RESULT.md still has unfilled placeholders (`__SEASONS__`, `__N2024__`, `__YOY__`, `__MOVERS__`, `__YOYV__`, `__MOVV__`, `__MOVE__`, `__YOYSECTION__`, `__MOVERSYOY__`). Its `out/` folder has no 2024 or year-to-year file, so those were never run. **No headline number depends on them**; they are just missing. I filled them: 2024-to-2025 catcher framing r = 0.64 [0.46, 0.79] (n = 48), movers 0.68 (n = 13). Catcher SD 5.1 runs: mine 5.5 (n = 43). Odd/even reliability 0.64: mine 0.73 (higher). "17% is his pitchers": mine 20% (2025), 12% (2024 partial). Count prices match to three decimals.
- **deception.** The fast-runner effect replicates: +2.67 fastball points [1.43, 3.96] with pitcher and batter fixed effects, count and outs controlled. A runner-label permutation puts it at about 4 SD. The "surprising pitches do worse" result is robust in sign but shrinks by half under tighter controls.
- **game-ledger.** The +0.5/-0.5 identity holds in 2,425 of 2,430 games, but it is a telescoping identity of win-probability change, not a test of the credit split. The intentional-walk cost is 0.13 to 0.20 runs each depending on the counterfactual, not a fixed 0.18.

## Verdict table

| claim (target) | grade | my number next to theirs |
|---|---|---|
| zone: catcher framing SD 5.1 runs among 43 regulars | confirmed | 5.5 runs, same 43 catchers (4,000+ takes); raw catcher-only SD 8.76 vs their 8.7 |
| zone: odd/even reliability 0.64 | confirmed (mine higher) | 0.73 [0.55, 0.83] (n = 59); raw 0.56 vs their 0.57 |
| zone: 17% of catcher-only variance is pitchers | weakened (range) | 20% (2025), 12% (2024 partial); catcher share 60% / 62% vs their 57% |
| zone: framing is a repeatable skill year to year | confirmed (new; they never ran it) | 2024 (to Aug 22) to 2025, r = 0.64 [0.46, 0.79], n = 48 |
| zone: framing travels with the player | supported, new | movers r = 0.68 [0.41, 0.91] (n = 13); stayers 0.64 (n = 35). Raw catcher-only does equally well, so this does not favour the joint model |
| zone: placeholders do not hide a headline | confirmed | see above |
| zone: umpire join complete | confirmed | 2,430 of 2,430 games matched in 2025; 1,916 of 1,916 in 2024; 28 doubleheader games rely on game_pk order |
| zone: count price sane (0.58 at 3-2) | confirmed | 0.584 at 3-2, 0.072 at 0-0, every count within 0.001 |
| deception: unpredictability does not pay (refuted) | confirmed in sign, weakened in size | -0.55 / -0.44 / -0.27 runs per 100 pitches per nat under three control sets, all CIs exclude zero |
| deception: fast-runner fastball +2.7 per 100 | confirmed | +2.67 [1.43, 3.96]; pitcher FE only +2.75; plus inning +2.73 |
| deception: tunnelling does not predict whiffs | could not check | not re-run |
| ledger: +0.5/-0.5 identity | confirmed, with a label | 2,425 of 2,430 exact; the 5 misses are the same shortened games they name |
| ledger: IBB cost 0.18 runs | weakened (a range) | 0.20 runs (batter-quality shifted), 0.20 with on-deck batter; 0.13 runs on a win-probability basis |

## Details

### 1. zone-model

**What was actually run.** Only 2025 (368,845 taken pitches; I get the same count). The `out/` folder holds 2025 files and `summary_2025.json` only; `yoy.py` exists but produced no `yoy_*.json`. The raw 2024 daily files exist in `data/savant_pitch/raw/` (to 2024-08-22), so a year-to-year check was possible.

**My model (independent).** Cross-fitted (5 folds by game) smoothed strike-rate map by batter side over plate_x and a height scaled to the batter's zone, a count shift, then catcher, umpire, pitcher and batter effects fitted together by ridge block-Newton with their penalties (90, 90, 30, 10; I took their values, which makes my comparison a test of the code and the claims, not of the tuning). Shares of p(full) - p(map) split by log-odds shift. Prices: mean `delta_run_exp` of balls minus called strikes by count. Per-pitch shares sum to p(full) - p(map) to 1e-16.

- Catcher framing, 2025, 43 catchers with 4,000+ takes: SD **5.5 runs** (6.6 per 8,000 takes) vs their 5.1 (6.1). Mine is a cruder map, so a slightly larger spread is expected; the claim "about 5 runs" stands.
- Odd/even days, effects refitted inside each half, 1,000+ takes per half: joint **0.73 [0.55, 0.83]**, raw **0.56 [0.30, 0.75]** (n = 59). Theirs 0.64 and 0.57. Joint minus raw is not bootstrapped as a paired difference by me; the intervals overlap.
- Variance split of the raw catcher-only number (covariance shares, 2,000+ takes, n = 64): catcher 0.60, **pitcher 0.20**, umpire 0.02, batter -0.01, luck 0.19. 2024 partial (n = 58): catcher 0.62, pitcher 0.12, umpire 0.00, batter 0.01, luck 0.25. So "17%" is inside a 12-20% range; the direction (pitchers contaminate the raw number, ranking barely moves, corr 0.95) is confirmed.
- Year to year (`a5_yoy.py`): 2024 partial vs 2025, rate per take, both seasons 1,500+ takes: joint r 0.64 [0.46, 0.79], raw r 0.64 [0.42, 0.79] (n = 48). 3,000+ takes: joint 0.59, raw 0.61 (n = 33). Movers (main fielding team differs) 0.68 [0.41, 0.91] (n = 13) vs stayers 0.64 (n = 35). The 2024 file stops in August, so a 2024 rate comes from about 60% of a season; that adds noise, not bias, to r. **Stability assumption:** this test assumes a catcher frames the same in both years, so it rewards a stable skill. For framing a stable skill is plausible, but treat it as supporting evidence only.
- Joint vs raw: in my year-to-year test the joint model is **not better** than the raw number for ranking (0.64 vs 0.64). Their claim that the joint model is "more invariant to teammates" was already inconclusive; I agree. Its value is in size (level), not in ranking.
- Umpire join: independent code (team-code map learned from date overlap, order within day). 100% matched both seasons. Doubleheader order (28 games in 2025) is the one soft spot; I did not verify those 28 against lineups.
- Strike/ball value sanity: 3-2 count 0.584, 0-0 0.072; these are `delta_run_exp` differences that include the walk or strikeout at the end of the count, so they are right.

### 2. deception

- **Fast-runner effect** (`a6b_runner.py`): lone runner on first, fast runner (sprint speed 28.5+ ft/s) vs slow (26.5 or less), 2025, pitchers with 100+ such pitches (37,806 pitches, 214 pitchers, 597 batters, 292 runners). Fastball (FF, SI, FC) share, pitcher and batter fixed effects, count, outs and handedness controlled: **+2.67 points [1.43, 3.96]** (bootstrap over pitchers, 100 draws). Their +2.7 [1.4, 3.9]. Pitcher FE only +2.75; adding inning +2.73. Count and batter are controlled and the result does not move. Placebo: shuffling the fast/slow label across the 292 runners (60 shuffles) gives mean 0.13, SD 0.63; the real value is 4.2 SD out (two-sided permutation p = 0.016, the minimum possible with 60 shuffles is 0.016, so this is a resolution limit). Runner-level check: correlation of each runner's residual fastball share with his sprint speed is 0.34 (179 runners with 60+ pitches). The effect is real and graded in speed.
- **Surprisal "does not pay"** (`a9_surprisal.py`, 631,624 pitches, 475 pitchers with 500+). I rebuilt the forecast (count, side, previous pitch type, shrinkage 10, cross-fitted by date parity) and did NOT reuse their stuff model; instead I tightened the controls. Outcome is pitcher run value (confirmed `delta_pitcher_run_exp` = minus `delta_run_exp`, so positive is good for the pitcher). Coefficient per nat of surprise, runs per 100 pitches: A pitcher FE + pitch type + count + side: **-0.55 [-0.61, -0.49]**; B pitcher x pitch-type FE + count + side + location and speed: **-0.44 [-0.51, -0.34]**; C pitcher x type x count FE + side + location + speed: **-0.27 [-0.35, -0.16]**. The sign never flips and never reaches zero. Their -0.34 sits between A and C, so the stuff/location control being "over-fitted" does not rescue the hypothesis. D (context gain as the regressor): +0.51 [+0.43, +0.65], the same finding the other way round. The intervals use only 40 bootstrap draws (time) over pitchers. The reading "rare pitches are partly mistakes" cannot be excluded; I did not test that.
- **Tunnelling:** not re-run (could not check).
- **P4, P8 not run by deception**, confirmed from their RESULT.md.

### 3. game-ledger

- **Identity** (`a7_ledger.py`, `events/2025.parquet`): sum of the home team's win-probability changes `dwe` over each game is +0.5 or -0.5 in **2,425 of 2,430** games (max error about 1e-15); the 5 others (rain-shortened, sums 0.29, -0.46, 0.32, -0.43, -0.49) match their count of 5. First-event win probability is 0.5 everywhere. **Label:** this is a telescoping sum of one table; it holds regardless of how credit is split. Their stronger claim, that the *per-player* credits sum to the same, rests on a rule ("each play's split sums to dwe by construction") that I did not re-derive from their ledger code; I checked the table underneath, not the split.
- **Intentional walks** (`a8_ibb.py`, 2015-2025 excluding 2020, 7,251 IBB): value of the walk (change in run expectancy, batting team) minus the average non-IBB plate appearance in the same base-out state: 0.215 runs; shifting the alternative for the walked batter's prior-season quality (shrunk, 250 PA): **0.200**; also adding the on-deck batter's quality: 0.202 (CI 0.200-0.204, but this interval treats the quality shifts as fixed). Their 0.176. The on-deck worry is small on average (mean on-deck quality +0.002 runs/PA); it matters when the pitcher spot is on deck (0.18 vs 0.21 elsewhere, 1,206 cases). On a **win-probability** basis, comparing with non-IBB plate appearances in the same state and the same 10%-wide win-probability bucket, the walk costs the defence **0.013 wins** per IBB (about 0.13 runs at 10 runs/win; CI 0.0130-0.0136, coarse bucket). The mean leverage index of IBBs is 2.0, so the run price times leverage would predict 0.04 wins; the win-based figure is a third of that. So 0.18 is fair as a run number, but the cost in wins is lower than runs times leverage suggests, probably because intentional walks are chosen in spots where the next out matters more than run expectancy shows (a run-based cost overstates it).

## Threats

- My zone map is cruder than theirs (deviance about 10% worse by my arithmetic), so differences of 10% in SD or r between us are within what that alone explains.
- I used their effect penalties (tuned on 2025 odd/even days) so the reliability test shares their tuning; mine is not a clean holdout either.
- 2024 is partial (to Aug 22); year-to-year r mixes a 60% season with a full one.
- Movers n = 13 is small; "main team" assignment ignores mid-season trades.
- The surprisal forecast uses fixed shrinkage 10 and nine pitch types; surprisal and mistakes cannot be separated.
- IBB counterfactual quality uses my own prior-season run value per PA (a different measure from theirs); on-deck effect uses a rough 0.85 factor.
- The ledger identity check does not test the credit split.
- Forking: I tried 3 control sets for surprisal and 3 runner specifications; all are reported.

## Next

- Zone-model: fill the placeholders from a real 2024 and 2023 run (the raw files will soon cover full seasons); keep the joint vs raw comparison honest: ranking is the same, size differs.
- Ledger: test the per-player split sum from the ledger's own code, and the runner-share convention with a player-level test.
- Deception: re-run tunnelling with an independent release/plate geometry.
