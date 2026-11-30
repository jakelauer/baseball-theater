# Known stories, part 3: Cal Raleigh 2026

## Summary (max 250 words; the lead reads this first)

**2026 bat.** I built Cal Raleigh's 2026 season from Baseball Savant's public pitch-level export (one request, 2,284 pitches, 530 plate appearances, 126 games, Mar 26 to Sep 27). With simple linear-weight runs (2025 event weights, so an approximation) he was **-12.9 runs** below an average hitter: -15.0 runs in his first 63 games, **+2.1** in his last 63. A first-half rate carried to the second half would have predicted -14.3 and missed by **+16.5 runs (about 1.7 wins)**. That is on the edge of noise: a 90% bootstrap interval is +0.4 to +32.9, and randomly splitting the same 530 plate appearances into two halves misses by an SD of 10 runs. His own 2025 was the opposite shape (hot Apr to Jun, flat Jul to Aug).

**Catcher seam.** Public 2026 data cannot be filtered by catcher, so I used the lab's partial 2025 file (161 game days, through Sep 5; 106 of his games). Framing proxy: **+34 called strikes above a league location table = +3.9 runs** (90% interval +0.1 to +7.8), +5.9 after pitcher mix. The running game (steals, caught stealing, wild pitches and passed balls, as seen in runner moves): about +0.7 runs for his battery (interval -3.3 to +4.6), but runners moved up after dirt balls twice the league rate (10 vs about 4.4 expected). The prior study credits him **+1.3 runs for all of 2025** and nothing for framing: the 50/50 steal split and missing framing hide a few runs.

## Verdict table

| idea id | status | one-line evidence |
|---|---|---|
| K3-1 a 2026 season can be built honestly from one public request | supported | 2025 check: same Savant mapping reproduces his Retrosheet counts (PA 564/564, HR 49/49, K 153/153, 1B 51/51, 2B 19/19, BB 75/75 through Aug 24) |
| K3-2 first-half rate carried to second half misses | inconclusive | miss +16.5 runs, interval +0.4 to +32.9; same-PA random-split noise SD 10 runs |
| K3-3 framing proxy shows value | weakly supported | +3.9 runs, interval +0.06 to +7.8; first/second half of his games both positive (+1.9, +1.4 strikes per 100 edge pitches) |
| K3-4 running-game credit | inconclusive | +0.7 runs, interval -3.3 to +4.6; dirt-ball advances 10 vs 4.4 expected (P=0.016) |
| K3-5 prior 50/50 steals split fits his own numbers | inconclusive | his pitchers' own rates say they gave up more advances than average (-1.4 runs), leaving +2.2 to him; one player, intervals too wide |

## Details

**Data and method (2026 bat).** `s1_batting.py`. Savant batter export filtered to MLBAM 663728 (`player_type=batter`, `hfSea=2026|`, regular season), one request, 3.5 s rule respected, raw file in `scratch/` only. Each plate appearance's last pitch (`events`) maps to the prior study's categories, valued with the **2025** season weights in `poc/war/results/linear_weights_by_season.csv` (runs above an average plate appearance). Approximation: no 2026 run-expectancy table, no park/league/pitcher context, no baserunning or fielding. Batter quality was not tuned on anything: one weight set, one mapping, one run.

Scale check: the same simple weights applied to his 2025 Retrosheet gives +40.8 runs for the full year; the prior study's richer `bat_lw_raa` says +52.1. So the simple scale reads about 11 runs low for a slugger in 2025; read 2026 numbers on the simple scale only.

| 2026 | games | PA | HR | BB | K | LW runs | per 600 PA |
|---|---|---|---|---|---|---|---|
| Mar (6 games) | 6 | 24 | 0 | 3 | 13 | -2.3 | -56 |
| Apr | 26 | 118 | 7 | 12 | 28 | -1.9 | -10 |
| May | 9 | 39 | 0 | 3 | 16 | -7.4 | -114 |
| Jun | 14 | 58 | 1 | 12 | 18 | -1.5 | -16 |
| Jul | 23 | 93 | 3 | 11 | 32 | -3.8 | -25 |
| Aug | 26 | 100 | 9 | 17 | 29 | +3.9 | +23 |
| Sep | 22 | 98 | 3 | 14 | 28 | +0.3 | +2 |
| **First 63 of his games** | 63 | 271 | 9 | 32 | 88 | -15.0 | -33 |
| **Last 63** | 63 | 259 | 14 | 40 | 76 | +2.1 | +5 |
| **Season** | 126 | 530 | 23 | 72 | 164 | -12.9 | -15 |

The pitch file shows him in only 9 games in May and 14 in June, so he missed time (the file cannot say why). Months are small samples (May is 39 PA); read the halves, not the months.

Carried-rate test (first-half runs per PA times second-half PA): predicted -14.3, actual +2.1, miss +16.5 runs, about 1.65 wins at 10 runs per win. Split by plate appearances instead of games: -13.9 predicted vs +1.1 actual, miss +15.0. Bootstrap over games, 4,000 draws, 90% interval +0.4 to +32.9. Noise yardstick: shuffling his 530 PA into two random halves gives a "miss" SD of 10.0 runs (5th to 95th percentile -16 to +16.6), so a 16.5-run miss is about what the top of chance produces. Owner objection applies: this assumes he is the same hitter in both halves; his case is exactly where he may not be, so the miss is partly real change, and partly noise; the test cannot separate them.

His 2025 for shape (Savant days through Sep 3, 603 PA, simple LW +32.4): Mar -1.3 (20 PA), Apr +7.5, May +14.5, Jun +11.5, Jul -0.3, Aug +0.1, Sep +0.3 (13 PA). A hot first half and a flat second half in 2025, and the reverse in 2026.

**Catcher seam, 2025 (partial file).** `s2_catcher.py`; `out_2025_catcher.json/.txt` hold every number. 161 game days through Sep 5, 15,271 pitches he caught (`fielder_2` = 663728), 106 games, against 2,119 league games. 2026 by-catcher data is not obtainable: the public export filters by batter, pitcher and team, not by catcher, so the 2026 seam was not attempted. Results move slightly as more days land in the lab file (an earlier run through Aug 30 gave +3.9 framing and +1.2 running runs).

1. **Framing proxy.** Taken pitches (called strike / ball / blocked ball), binned by horizontal location (0.1 ft), height as a share of that batter's zone (0.1), batter hand, and count class (two strikes / three balls / other). League called-strike rate per bin excludes his own pitches; bins under 30 league pitches dropped. Edge pitches: bins where the league rate is between 5% and 95%. Value of a called strike over a ball on those pitches, from the file's own `delta_run_exp`: 0.116 runs.

| | his edge pitches | called strikes | expected | above expected | runs | 90% interval (games bootstrap) |
|---|---|---|---|---|---|---|
| framing | 2,045 | 989 | 955.0 | +34.0 | +3.9 | +0.1 to +7.8 |
| same, pitcher-mix adjusted | | | | +50.5 (pitchers' part -16.5) | +5.9 | not bootstrapped |

   Pitcher adjustment: each pitcher's average residual with other catchers, shrunk by 150 edge pitches; his pitchers get fewer called strikes than the table says with other catchers, so the adjustment raises him. Weak points: it is estimated from the same table, and umpires are not modelled.

2. **Running game.** Savant labels no mid-plate-appearance steals, so I read runner moves between consecutive pitches of one plate appearance (opportunity: runner on first with second open, or on second with third open; advance = a runner on a higher base or scored on the next pitch; out = runner gone and outs up). This misses steals that end a plate appearance and cannot tell a steal from a wild pitch, so "advance" is a mix. Run values: +0.18 per advance, -0.43 per out (average over outs of the battery-running run values `[read: agents/battery-running/out/steal.txt]`).

| | his | league |
|---|---|---|
| opportunity pitches | 5,509 | |
| advances per 1,000 | 17.4 (96) | 19.1 |
| runners out per 1,000 | 2.0 (11) | 2.4 |
| runs vs league, whole battery | +0.7 (interval -3.3 to +4.6) | |
| of which his pitchers' own rates with other catchers | -1.4 (advances -1.1, outs -0.4) | |
| of which left to him | +2.2 (advances +2.7, outs -0.5) | |
| dirt balls (blocked / blocked swinging) with a runner on | 320 (5.0% of pitches on, league 5.5%) | |
| runner moved right after a dirt ball | 10 (3.1%) | 1.4%, so about 4.4 expected, P=0.016 |
| runs from that | -1.0 | |

   The dirt-ball result is the one number here that stands out: runners advanced after dirt balls at twice the league rate. Ten events, a Poisson tail of 1.6% before counting that I looked at four things; do not call it real.

3. **Prior study.** `cat_raa` for his 2025 (Retrosheet, full season) = **+1.26 runs**, `fld_seq` +1.23. It comes from `credit.py`: on a steal or caught stealing the catcher gets half of the play's run value, a passed ball goes wholly to him, wild pitches to the pitcher, minus a league per-PA mean, and no framing at all `[read: poc/war/credit.py lines 140, assemble.py 225-226]`. Our public seam, same direction: framing +3.9 to +5.9, running +0.7 for the battery, dirt-ball advances -1.0. If the 50/50 split were exact he would own half of +0.7 = +0.4 of the running game; with his pitchers' own rates netted out he would own about +2.2. On these numbers the split moves his credit by about one to two runs: small next to framing, which the prior study does not count. `agents/play-validate-run/RESULT.md` and `agents/battery-running/RESULT.md` did not exist when I finished, so no validated split is cited; battery-running's partial `out/steal.txt` shows catcher and pitcher steal-success spreads of nearly the same size (0.045 vs 0.046), which argues against assuming all of it is the pitcher's or the catcher's.

**Variants tried.** One weight set; one framing table (0.1 ft bins, picked before looking, not tuned); shrinkage constants 500 (running) and 150 (framing) fixed in advance; one definition each of advance, out, dirt ball. The 2026 batting run was done once, plus a 2025 scale check. No held-out tuning: nothing here was fitted to outcomes.

## Threats

- **2026 weights are 2025's.** Run values differ by season by a few hundredths of a run per event; the 11-run scale gap against the prior study's richer batting credit shows the simple method is rough.
- **A half-season test assumes he hits the same in both halves.** For a player who missed weeks and changed shape, the "miss" mixes real change with noise; the shuffled-halves SD (10 runs) says noise alone gives most of it.
- **Framing** ignores umpire, park, pitch type, velocity and pitcher quality beyond a crude adjustment; his pitchers' location habits are partly in his number. The league table includes other catchers' skill. A catcher's framing also changes batter behaviour (taken vs swung), not modelled.
- **Running game** from state changes: no labels, mixes steals with wild pitches and passed balls, misses plate-appearance-ending plays. A dirt ball that a catcher "fails to block" is separated only by description text.
- **Partial 2025 file (through Sep 5)** and a file that was still growing while I worked; numbers drift slightly with each rerun.
- **Shrunk pitcher adjustments** use the same data used to estimate the catcher number, and backups on the same staff are in the "other catcher" pool.
- **Circularity:** none against rWAR/fWAR; only prior-study credit is quoted as ours.

## Next

- Build the same panel for 2026 once a by-catcher 2026 file exists (the lead's full-pitch download would allow it); recompute with 2026 weights.
- Replace the state-change running-game proxy with Retrosheet labels for 2025 once the file is complete, and compare to the validated battery split when `battery-running` lands.
- A real framing model (umpire, pitcher, pitch type, count) would shrink the +3.9 to +5.9 range; check repeatability with odd/even game days and across seasons.
- Per owner rule: the 2026 first half/second half result is shown here as a single case, not a test of any system.
