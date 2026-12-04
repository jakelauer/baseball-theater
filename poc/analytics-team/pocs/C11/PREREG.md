# C11 pre-registration: tonight's zone by the third inning

Frozen 2026-12-04, before anyone opens 2026 data. Amended the same day, still before 2026 was opened, with the lead's decisions on umpire and overturn sources and on test (b)'s ratio leg (marked **Amended**). The lead commits this file before judging. Judge season: **2026** (Stats API extract), on the umpire's **original** call. Development: Statcast 2023, 2024 and 2025 (2025 was already used by the screen; it is development here, never a judge).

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
| Original call (**Amended**) | `load_feeds` → `feed_info`, `flip_from_feeds`; fallback `original_calls` | `call` is the final call. **Preferred source:** each game's raw feed (`statsapi_raw_1_2026/<game_pk>.json.gz`). Every pitch with `reviewDetails.isOverturned` true that is a take is flipped back. Keys are `at_bat` = atBatIndex and `pitch_n` = 1-based index among isPitch events, the extract's own keys. **Fallback,** only for a game with no feed: the ABS study's challenge table (`.../abs-challenge/scratch/challenges2026.parquet`), joined on game, inning, batter, pitcher, count and location. A reviewed take neither source resolves is `known` = False and left out of the original-call read. |
| League model | `league_p` | Fitted inside the judged season only, 2-fold out of game. It has location bins by batter side (1.2 in by 5% of the batter's zone height), smoothed; one logit shift per count group; and one offset per ISO week × height band. |
| Plate umpire (**Amended**) | `feed_info` | The `liveData.boxscore.officials` entry with officialType "Home Plate" (MLBAM id) from each raw feed. Fallback for a feedless game: the extract's `ump`. A game with neither is dropped and counted. |
| Game cells | `game_cells` | Surplus and info for each game × half × period (E = innings 1–3, L = innings 4–9). Also the low tilt: low-region surplus (normalized height < 0.3) minus the overall surplus. |
| Live alternatives | `add_priors`, `ump_prior`, `last_k` | All from strictly earlier dates. The umpire prior is a faded mean (half-life 30 of his games) shrunk with τ²_ump. The others are the umpire's last 3 games; the venue's previous 3 games under other umpires; and the earlier games of this series. Series (`series_ids`) means the same venue, a gap of at most 2 days and at least 4 shared visiting batters; it matched Statcast `away_team` series 100% in 2023–25. |
| (a) | `test_a` → `cov_pairs(ref="loo")`, `cross_cov`, `same_cov` | Deviation = cell surplus minus the umpire's season mean from his **other** games, with odd and even games used for the early and late sides, so no estimation noise is shared. Cross-half = the mean of cov(early T, late B) and cov(early B, late T) over games. Same-half uses T with T and B with B. |
| (b) | `test_b` → `late_calls`, `crossfit_ll`; floor `zone.RATIO_FLOOR` = 0.15 | Late edge takes: innings 4–9, league p between 0.1 and 0.9. Logistic offsets on the league logit, coefficients cross-fitted 2-fold by game inside the season. Alternative = `ALT["th"]`: prior, ump3, park3, ser, margin (min(\|margin\|, 8) / 8). Full = alternative + `early`, the other half's innings 1–3 surplus minus the prior, shrunk by τ²/(τ² + 1/I). Gain = mean per-call log loss (alternative − full). Career gain = (league + intercept) − (league + intercept + prior) on the same calls. |

Frozen constants (`zone.FROZEN`), from development seasons only:

- τ²_ump = 0.040: umpire season spread, method of moments, the mean of 0.049, 0.041 and 0.031.
- τ²_game,cross = 0.077: cross-half covariance against the live prior, 2024–25.
- τ²_tilt,cross = 0.10.
- Half-life = 30 umpire games.

## Data for the judge

- **Extract:** `$LAB/statsapi_1_2026/*.parquet`. Columns used: `game_pk`, `game_date`, `venue`, `at_bat`, `inning`, `top`, `batter`, `pitcher`, `stand`, `event`, `outs_end`, `on1`–`on3`, `ump`, `pitch_n`, `last`, `balls`, `strikes`, `call`, `px`, `pz`, `sz_top`, `sz_bot`, `review`, `speed`. All are written by `lib/fetch_statsapi_season.py`.
- **Raw feeds (Amended):** `$LAB/statsapi_raw_1_2026/<game_pk>.json.gz`, the full v1.1 game feeds the lead is fetching (a DONE file marks completion). From each, the judge reads only the plate umpire and the pitches' `reviewDetails`, and caches them in `scratch/feed_info_2026.json`. The extract's own `ump` is probably empty, because `lib/fetch_statsapi_season.py` writes `ump=None`. If DONE is absent when judging, the judge warns, and feedless games use the fallbacks. `fetch_plate_umps.py` was deleted: no new download.
- **Parser test:** `test_feed_info.py` ran on the three 2024 sample feeds only (`round2/scratch/data/feeds`), and never on a 2026 file.
  - The plate umpire was found in all three.
  - The (at_bat, pitch_n) keys equal Savant's numbering on both MLB games (297 of 297 pitches each).
  - A real Triple-A game (752239) gave two overturned `MJ` challenges with final calls `C` and `B`.
  - A replay review on a foul gave type `NO`, confirming that the extract's `review` flag also counts non-challenge reviews.
  - An injected overturn on a called strike came back with the right key.
- **Fallback overturns:** the ABS study's challenge table, which also feeds the plane check, and the judge prints how often it agrees with the feeds.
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
- **(b) Forecast beyond the alternative (Amended):**
  - log-loss gain on late edge calls > 0, with the 95% paired game-bootstrap interval excluding zero;
  - **and** gain ÷ career gain on the same calls ≥ **0.15** (a materiality floor).
  - **The floor was set after development.** Development showed ratios of 0.20, 0.24 and 0.38 against the screen's 0.50. The lead replaced 0.50 with 0.15 on 2026-12-04, before 2026 was opened. That is a post-hoc change to the pass mark and should be read as such.
  - The original rule is still printed as a description: "would it be half as useful as the umpire's career?" (gain ÷ career ≥ 0.50).

## Power

Power = the chance of passing if 2026's true effect equals the development estimate. It comes from 500 game-resamples of a development season, applying the pass rule to each resample. "PASS" applies (a) and (b) to the same resample.

| Part | 2024 | 2025 |
|---|---|---|
| (a) | 0.93 | 0.99 |
| (b), floor 0.15 | 0.70 | 0.83 |
| **PASS** | **0.63** | **0.87** |
| (b) under the original 0.50 rule (description) | 0.03 | 0.21 |

**About 0.75 overall.** (b) is the weaker part. Its interval leg passed in every development season (gain 4.3, 3.9 and 5.0 × 10⁻⁴ per edge call), and the ratio cleared 0.15 each year.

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

- **PASS (the expected outcome, power about 0.75):** under challenges, tonight's zone persists across batteries. It improves a forecast of later original calls by a material amount: at least 15% of what the umpire's whole career adds. It becomes a live callout with shrunk numbers.
  - The description line says whether it also reaches half the career's value. In development it never did.
- **(a) passes, (b)'s interval excludes zero but its ratio is under 0.15: "Describe."** Tonight's zone is real, and night to night it varies more than umpires differ from each other. But its forecast value is too small to headline. Fans can be told it; it is not a forecast.
- **(a) passes, (b)'s interval includes zero: "Describe."** The persistence exists but adds nothing a forecast can use beyond the umpire's career, form, venue and series.
- **(a) fails:** under challenges and the new zone, the night-specific part shrank or vanished, or it was always the battery. Report it as a casualty of ABS.
- **S3 passes where the primary fails, or the reverse:** challenges change which calls stand. Report it as an ABS finding, not as C11's.
- **Strikeouts minus walks (S2):** expected null, as in development (cross-battery +0.20, +0.06, −0.06 points per SD). A null is reported as a result: tonight's zone does not move K−BB for the other team; the screen's 0.38 was the battery.

## Judge command

```
taskset -c 0 python3 poc/analytics-team/pocs/C11/judge.py 2026
```

- **Before any outcome:** it prints where umpires and overturns came from (games with a feed, the fallback counts, games dropped with no umpire, review types, feed-against-table agreement) and the plane check.
- **The verdict:** the last line is `PASS:` or `FAIL:` with (a) and (b), printed after the secondary reads and the placebos. The full output goes to `scratch/judge_2026.json`.
- **Dry runs, after the amendment:**
  - `judge.py 2025` (Statcast reader) printed PASS in 199 s at 0.80 GB: (a) cross-half 0.066, ratio 0.77; (b) gain 5.04e-4 [1.78, 8.26], gain/career 0.38 (description: not half).
  - `judge.py 2025 --mock` printed PASS in 228 s at 0.95 GB, with 100% original-call accuracy (606 flips from feeds, 575 from the table, the 59 expected unknowns). It is the 2026 reader on 2025 rewritten into the extract format: mock raw feeds for even games, which carry the umpire and overturns; the extract `ump` plus the challenge table for odd games.
