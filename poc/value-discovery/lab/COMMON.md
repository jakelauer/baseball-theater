# Value-discovery lab: common brief for every agent

You are one agent in a research lab studying new ways to measure baseball player value for Baseball Theater (a fan site). A research lead coordinates; you do ONE assignment and write your results to files. Read this whole brief first.

## What the owner wants (their rules, binding)

- An improved WAR that is demonstrably better at **attribution**: a group of players' WAR should add up to their team's *expected* wins. WAR is **reflective, not predictive**.
- Success is judged only against **team expected wins from team performance** (luck-stripped, e.g. BaseRuns + PythagenPat), in a **neutral park against a neutral schedule**. Real wins only when pooled over all teams. **Never judge against rWAR/fWAR or any other WAR.**
- **No double dipping:** every run credited to exactly one player, exactly once (e.g. pitchers can't be credited via runs allowed for what fielders were already credited).
- Context-neutral: park, schedule, league, era removed, because WAR must be directly comparable between any two players.
- The owner wants **inventiveness**: new stats gleaned from play-by-play and pitch data (their own example: "extra bases created above average" by a team while a given runner is on base, with credit depending on which bases are occupied/open; "PCA causing fielding errors on the base paths"), and anything interesting **besides WAR**.

## What exists

- Prior single-analyst study: `poc/war/REPORT.md` (read it unless your assignment says not to), code `poc/war/*.py`, tables `poc/war/results/`.
- Worktree root: `/home/user/baseball-theater/.claude/worktrees/poc-value-discovery` (branch `poc/value-discovery`).
- **Read-only data** (never write there, never re-download): `/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/` (call it `$WARDATA`):
  - `retrosheet/<year>plays.zip` (1998-2025): Retrosheet play-by-play CSV, one row per event. Columns include gid, event, inning, top_bot, site, batteam, pitteam, score_v, score_h, batter, pitcher, lp (lineup slot), bat_f (batter's fielding position), bathand, pithand, balls, strikes, count, **pitches (pitch-by-pitch sequence string)**, nump, event flags (single/double/triple/hr/walk/k/hbp/roe/fc/sh/sf/gdp/wp/pb/bk/sb2../cs2../pko1..), e1..e9 (errors by position), outs_pre/post, br1_pre..br3_post (runner ids), run_b/run1.. (who scored), l1..l9 (batting lineup), f2..f9 (fielders by position), po/a by position, fseq, firstf, **loc (hit location code)**, hittype, umphome/ump1b.., date, gametype. Also `gameinfo.zip`, `allplayers.zip`, `biodata.zip`.
  - `events/<year>.parquet`: the prior study's processed plays with run expectancy (`re_pre`, `dre`), win expectancy (`we_pre_bat`, `dwe`, `li`), state ids (`s_pre`, `s_post`), event-type flags, `half` (random half assignment), fielders.
  - `credit/{bat,fld,def_means}.parquet`, `player_season.parquet` (per player-season components and WAR variants of the prior study: `war_seq` is the carried-forward "sequencing-neutral" version, `war_neutral` adds park/schedule), `team_season.parquet`, `team_targets.parquet` (w, l, rs, ra, BaseRuns `bsr_rs/bsr_ra`, expected wins `w_bsr`, `w_pyth`, `w_third`), `presence.parquet`, `attribution_splits.parquet`, `adjust_splits.parquet`.
  - `savant/` Statcast leaderboard CSVs (OAA 2016-25, sprint speed, etc.), `register/` Chadwick people register (id crosswalk: key_retro, key_mlbam, key_bbref, key_fangraphs), `bbref/war_daily_{bat,pitch}.txt` (Baseball-Reference's published WAR files: **competitor only, never a yardstick**), `jeffbagwell/` (second-hand fWAR; same rule).
- **Savant pitch-level data** (being downloaded by the lead, in season order 2025, 2024, 2023, 2022, 2021): `poc/value-discovery/data/savant_pitch/<season>.parquet` when a season is complete (check which exist; `raw/<date>.parquet` holds the days so far). Standard Statcast search CSV columns (pitch_type, release_speed, plate_x, plate_z, sz_top, sz_bot, balls, strikes, description, events, launch_speed, launch_angle, hc_x, hc_y, delta_run_exp, on_1b.., batter, pitcher, fielder_2.., game_pk, at_bat_number, pitch_number, ...). Player ids are MLBAM; crosswalk via the register.
- Python 3 with pandas 3, numpy, scipy, pyarrow only. No sklearn/statsmodels (write the linear algebra yourself with numpy/scipy; `pip install` of small pure packages is acceptable if truly needed). Machine: 4 cores, 15 GB RAM, shared with other agents: **use at most 1 core and ~3 GB**, load only the columns and seasons you need, and keep single runs under ~15 minutes.

## Rules (strict)

1. **Your write area is only `poc/value-discovery/agents/<your-name>/`** (given in your assignment). Scratch data goes in its `scratch/` subfolder (git-ignored); delete large scratch files you no longer need. Do not edit other agents' folders, `poc/war/`, or anything else. **Do not run any git command that changes state** (no commit, add, checkout, stash, push). The lead commits.
2. **Public data only.** Do not download anything unless your assignment says so. If it does: respect robots.txt and terms, at most one request per 3.5 seconds, header `User-Agent: BaseballTheater (+https://baseball.theater/about)` on every request to an MLB host; never touch `fastball-clips.mlb.com`; FanGraphs blocks automated clients, so do not try it or work around any block, paywall or rate limit. Never put the owner's name, email or project details in outside requests.
3. **Public repo hygiene.** Your folder (except `scratch/`) is committed. Put no third-party data files there, and **no tables quoting rWAR or fWAR values per player or per team**. Small result tables of our own derived metrics are fine (leaderboards of our own stats: top/bottom 10 at most).
4. **Honesty over excitement.** Report null and negative results plainly. State sample sizes, the train/test split, how many variants you tried (multiple comparisons), and intervals (bootstrap over team-seasons or players). Distinguish "real and repeatable" (split-half / odd-even reliability) from "moves team totals". Never tune on the held-out seasons: **fit on 1998-2014, test on 2015-2025** (2020 excluded or flagged) unless your data only exists for recent seasons, in which case hold out by a pre-declared rule (e.g. fit odd game-days, test even, or fit earlier seasons test last) and say so.
5. **Cite or mark.** Any claim about the sites' methods, the literature or baseball history is marked either `[read: <url or file>]` or `[memory]`.
6. Write code as plain scripts in your folder that run from the worktree root. Seed all randomness.
7. Plain language. The final reader is a smart baseball fan, not a statistician. Short sentences; define each term once.

## What to hand back

Write `poc/value-discovery/agents/<your-name>/RESULT.md` with this shape:

```
# <assignment title>
## Summary (max 250 words; the lead reads this first)
## Verdict table   (idea id | status: supported / refuted / inconclusive | one-line evidence)
## Details         (definitions, method, results with intervals, what was tried and dropped)
## Threats         (what could make this wrong: leakage, circularity, double counting, overfitting, coding risk)
## Next            (what further work would buy)
```

Your final chat reply should be 5 lines at most: the path of RESULT.md and the one-sentence headline. Everything of substance goes in the file.

## Owner correction (added mid-program; binding on every assignment)

The owner, verbatim: "the prior version said the value discovered by things like forced errors was net neutral because the value transitioned between teammates and thus didn't affect the team total, but that's assuming the only goal is the actual total. That's a very naive view; it MATTERS A LOT who gets credit for what because it helps us understand the impact of gaining or losing a player".

So: **a team-total test cannot judge a redistribution of credit among teammates, and "no change in team-total error" must never be reported as "does not matter".** REPORT.md 4.4's conclusions of that form (forced errors / runner presence moved from batter to runner; the pitcher/fielder split beyond "fielders get something"; steals split; leverage) are withdrawn as wrong in kind. Within-team credit is judged by **player-level tests**: does a player's credited value tell you what a team gains or loses when he arrives or leaves? (roster-change tests that account for the actual replacement's own credited value; player-follows-value tests: does the credited component travel with the player to a new team; portability / invariance tests: a correctly split credit should not change when only the player's teammates change). Conservation still holds: redistribution stays inside the team total. If your assignment touches any credit split, evaluate it with a player-level test, not only team totals.

## Owner rule on traded players (added mid-program; binding)

The owner, verbatim: "using the record to measure only works if you make sure not to include WAR earned with another team so make sure you don't do that for traded players and stuff".

- Any comparison of a team's summed WAR with that team's record or expected wins counts **only the WAR each player earned in that team's games, while on that team** (split traded, waived, claimed and called-up players by team stint; Retrosheet's per-game team makes this exact). Never count a season total toward a team he played part of the season for.
- In roster-change tests, WAR earned with the old team stays on the old team's side; the new team's side counts only what he earned after joining; a prior rate used to predict the new team is labelled **a rate carried over**, never WAR credited to the new team.
- The same applies to the sites' published numbers: use their per-stint rows, never season totals.
