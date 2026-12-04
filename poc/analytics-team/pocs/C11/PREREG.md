# C11 pre-registration: tonight's zone by the third inning

Frozen 2026-12-04, before anyone opens 2026 data. The lead commits this file before judging. Judge season: **2026** (Stats API extract), on the umpire's **original** call. Development: Statcast 2023, 2024 and 2025 (2025 was already used by the screen; it is development here, never a judge).

The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711.

Terms used once and then reused:

- **Take:** a pitch the batter did not swing at, so the umpire called it a ball or a strike.
- **Surplus:** called strikes beyond a league model of location, count and batter side, in logit units, summed as Σ(y − p) / Σp(1 − p). One unit is about 25 percentage points on a 50/50 pitch.
- **Half:** the top or bottom of the inning. Each half has its own battery (pitcher and catcher) and its own hitters.
- **Cross-half:** early calls from one half compared with late calls from the other half. The two share only the umpire, the night, the venue and the series.

## Claim

The strike zone called in innings 1 to 3 for one team's battery persists into innings 4 to 9 for the **other** team's battery, beyond the umpire's own level. Under the 2026 challenge system, it still adds to a forecast of later original calls built from the umpire's career, his last three games, the venue's recent games, the earlier games of this series and the score margin.

## Metric

Code: `poc/analytics-team/pocs/C11/zone.py`. The judge runs it unchanged.

| Step | Function | Definition |
|---|---|---|
| Takes | `load_statsapi` (2026), `load_savant` (2023–25) | Call codes `C` (strike), `B` and `*B` (ball). For 2023–25, location is rebuilt at **mid-plate** from the 9-parameter path (`mid_plate`). For 2026, `px` and `pz` are used as reported. |
| Original call | `original_calls` | `review` is only bool(reviewDetails) and `call` is the final call. Each reviewed take is joined to the ABS study's challenge table (`.../abs-challenge/scratch/challenges2026.parquet`, columns `ot`, `orig_strike`) on game, inning, batter, pitcher and pre-pitch count, nearest location first. Overturned takes are flipped back. Reviewed takes with no challenge row are `known` = False and left out of the original-call read. |
| League model | `league_p` | Fitted inside the judged season only, 2-fold out of game. It has location bins by batter side (1.2 in by 5% of the batter's zone height), smoothed; one logit shift per count group; and one offset per ISO week × height band. |
| Game cells | `game_cells` | Surplus and info for each game × half × period (E = innings 1–3, L = innings 4–9). Also the low tilt: low-region surplus (normalized height < 0.3) minus the overall surplus. |
| Live alternatives | `add_priors`, `ump_prior`, `last_k` | All from strictly earlier dates. The umpire prior is a faded mean (half-life 30 of his games) shrunk with τ²_ump. The others are the umpire's last 3 games; the venue's previous 3 games under other umpires; and the earlier games of this series. Series (`series_ids`) means the same venue, a gap of at most 2 days and at least 4 shared visiting batters; it matched Statcast `away_team` series 100% in 2023–25. |
| (a) | `test_a` → `cov_pairs(ref="loo")`, `cross_cov`, `same_cov` | Deviation = cell surplus minus the umpire's season mean from his **other** games, with odd and even games used for the early and late sides, so no estimation noise is shared. Cross-half = the mean of cov(early T, late B) and cov(early B, late T) over games. Same-half uses T with T and B with B. |
| (b) | `test_b` → `late_calls`, `crossfit_ll` | Late edge takes: innings 4–9, league p between 0.1 and 0.9. Logistic offsets on the league logit, coefficients cross-fitted 2-fold by game inside the season. Alternative = `ALT["th"]`: prior, ump3, park3, ser, margin (min(\|margin\|, 8) / 8). Full = alternative + `early`, the other half's innings 1–3 surplus minus the prior, shrunk by τ²/(τ² + 1/I). Gain = mean per-call log loss (alternative − full). Career gain = (league + intercept) − (league + intercept + prior) on the same calls. |

Frozen constants (`zone.FROZEN`), from development seasons only:

- τ²_ump = 0.040: umpire season spread, method of moments, the mean of 0.049, 0.041 and 0.031.
- τ²_game,cross = 0.077: cross-half covariance against the live prior, 2024–25.
- τ²_tilt,cross = 0.10.
- Half-life = 30 umpire games.

## Data for the judge

- **Extract:** `$LAB/statsapi_1_2026/*.parquet`. Columns used: `game_pk`, `game_date`, `venue`, `at_bat`, `inning`, `top`, `batter`, `pitcher`, `stand`, `event`, `outs_end`, `on1`–`on3`, `ump`, `pitch_n`, `last`, `balls`, `strikes`, `call`, `px`, `pz`, `sz_top`, `sz_bot`, `review`, `speed`. All are written by `lib/fetch_statsapi_season.py`.
- **`ump`:** that fetch code writes `ump=None` for every row, so the column is probably empty. If it is under 90% filled, the judge **stops before computing anything** and names the fix: `fetch_plate_umps.py 2026` (schedule `hydrate=officials`, about 7 requests plus boxscores for gaps, at the lab's polite rate), then rerun with `--umps`. The lead decides whether to allow that download.
- **Overturns:** the ABS study's challenge table, which lives in another worktree's scratch. If it is missing, every reviewed take is dropped from the original-call read (about 4 per game), and the output says so.
- **History:** Statcast 2023–25, Retrosheet `umphome` and the Chadwick register (Retrosheet → MLBAM umpire ids). These carry umpire priors into 2026 by MLBAM id.
- **Not needed:** catcher id (absent in 2026; the cross-half design needs none), spray, xwOBA, bat tracking, and non-pitch events.
- **Score margin:** the extract has no score. `rebuild_margin` rebuilds it from base-out states, at 95.3% exact and 99.4% within one run on mock 2025.
- **Plane:** Stats API `pX`/`pZ` equal Savant `plate_x`/`plate_z` to 0.001 ft (two 2024 feeds), so Stats API was front-of-plate through 2025. Savant says 2026 locations are at mid-plate [read: https://baseballsavant.mlb.com/changelog/2026-02-19-new-strike-zone-images, via C12]. The judge prints a **plane check** before any outcome: the median of |px − plate_X| + |pz − plate_Z| against the ABS drawer's challenge locations. Under 0.02 ft means the ABS mid-plate plane, which is the plane the development seasons were rebuilt to. If 2026 turns out front-plane, the test still holds, because the league model is refit inside the season, but report it.
- **2026 zone change (shorter top, fixed per-batter ABS `sz_top`/`sz_bot`, challenge-era edge calls):**
  - A league-wide shift cannot pass as a game effect. The league model, including the week × height-band offsets, is fitted on 2026 alone. (a) removes each umpire's 2026 level with leave-out game means, so a 2026 rescaling of umpire tendencies cannot leak into the covariance. (b)'s coefficients are refit inside 2026.
  - Height is normalized per pitch by that pitch's `sz_top`/`sz_bot`.
- **Freshness:** the earlier ABS studies (ABS1–10) read 2026's season-level zone and challenges, not within-game persistence. 2026 is fresh for this question.

## Primary test (overall variant, cross-half, original calls)

**PASS** requires both (a) and (b); otherwise FAIL.

- **(a) Persistence beyond the battery:**
  - cross-half covariance > 0, with the 95% game-bootstrap interval (1,000 resamples, seed 11) excluding zero;
  - **and** cross-half ≥ **0.50 ×** the same-half covariance.
- **(b) Forecast beyond the alternative:**
  - log-loss gain on late edge calls > 0, with the 95% paired game-bootstrap interval excluding zero;
  - **and** gain ≥ **0.50 ×** the career gain on the same calls.

## Power

Power = the chance of passing if 2026's true effect equals the development estimate. It comes from 500 game-resamples of a development season, applying the pass rule to each.

| Part | 2024 | 2025 |
|---|---|---|
| (a) | 0.93 | 0.99 |
| (b) | 0.03 | 0.21 |
| PASS overall | about 0.03 | about 0.2 |

**About 0.1 overall.** (b)'s interval leg alone passes in every development season. The ratio leg (binding change 3 of the screen) is what fails: the cross-half gain was 20–38% of the career gain. The ratio rose as the umpire spread shrank (SD 0.22, then 0.20, then 0.18). If challenges compress umpires further in 2026, the ratio could rise, but no estimate supports a pass.

## Secondary reads (labelled; they do not change the verdict)

1. **S1, low-zone tilt** (variant ii), with the same (a) and (b) rules. The (b) alternative adds the tilt prior, last-3, venue and series terms; the gain is measured on low-region late edge calls.
2. **S2, strikeouts minus walks:** PA-weighted slope of innings 4–9 K−BB per PA in one half on the shrunk cross-half early read, with the umpire prior, all demeaned within venue-season (`test_c`). Pass: the 95% interval is above zero. Reported in points per SD of the read. The callout may mention strikeouts only if S2 passes.
3. **S3, final calls:** the primary (a) and (b) rerun with `call` as recorded (challenges applied), all takes kept.

## Placebos and negative controls

These are printed by the judge, with the expected result.

- **P1a, same series, next game, other plate umpire** (the series environment): cross-half covariance expected below the primary estimate.
- **P1b, same venue within 4 days, another series and umpire** (venue and tracking calibration): expected below 0.5 × the primary.
- **P2, same umpire, his next game** (umpire form beyond his season level): expected below the primary.
- **N1, late pitch speed against each pitcher's own season mean** (leave-game-out), against the cross-half early read. The umpire cannot move speed; radar calibration and the night can. The 95% interval is expected to include zero.

A FLAG on any of these is reported beside the verdict and weakens the interpretation, but does not change PASS or FAIL.

## Variants tried in development

There were **12** analysis configurations, all on 2023–25.

- plane: mid against front;
- (a) reference: season leave-out against live prior;
- metric: overall against low tilt;
- alternative: faded prior against plain career, and with against without the series term;
- early-read source in (b): cross-, same- and both-halves;
- K−BB: cross- against same-half.

Windows 4–6 and 7–9 are description only. The primary configuration was set by the screen's binding changes and the lead's notes before outcomes were seen, except the (a) reference. That was chosen after stage 1 showed the umpire spread shrinking by season; both references pass (a) in every season.

## What each outcome would mean

- **PASS:** under challenges, tonight's zone forecasts later original calls across batteries, at least half as well as the umpire's whole career does. It becomes a live callout with shrunk numbers.
- **(a) passes, (b) fails only on its ratio leg (the expected outcome): "Describe."** Tonight's zone is real: a night-specific part persists across batteries, and night to night it varies more than umpires differ from each other. It adds a small, real amount to a forecast, but it is too small, measured from the other battery only, to be a forecast worth headlining. Fans can be told it; it is not a betting edge.
- **(a) fails:** under challenges and the new zone, the night-specific part shrank or vanished, or it was always the battery. Report it as a casualty of ABS.
- **S3 passes where the primary fails, or the reverse:** challenges change which calls stand. Report it as an ABS finding, not as C11's.

## Judge command

```
taskset -c 0 python3 poc/analytics-team/pocs/C11/judge.py 2026
# only if it stops for an empty `ump` column, and the lead approves the download:
python3 poc/analytics-team/pocs/C11/fetch_plate_umps.py 2026
taskset -c 0 python3 poc/analytics-team/pocs/C11/judge.py 2026 --umps poc/analytics-team/pocs/C11/scratch/plate_umps_2026.csv
```

The last line printed is `PASS:` or `FAIL:` with the (a) and (b) results, after the plane check, the secondary reads and the placebos. The full output is written to `scratch/judge_2026.json`. Dry runs: `judge.py 2025` took 135 s at 0.80 GB, and `judge.py 2025 --mock` (the 2026 reader on 2025 rewritten into the extract format, with mock challenges) took 301 s at 0.92 GB. Both printed FAIL: (a) passed and (b) failed on its ratio leg.
