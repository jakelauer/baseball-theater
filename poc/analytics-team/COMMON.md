# Analytics team: the brief every agent reads first

You are one member of a research team for Baseball Theater, a fan site. A lead (the coordinating session) assigns you ONE job and merges everyone's work. Read this whole brief, then your assignment.

## What the owner wants (binding)

The owner, verbatim: "I want a fable agent to do a deep dive on ways we could provide new, inventive ways of calculating, analyzing, and combining statistics with could reveal new information about players. This would be especially cool if we could tie them to actual observed outcomes in a way that explains those things better than any alternative. What I actually really want is to maximize how much data we have and really supercharge our analysis creativity. Anyone can get the raw numbers, and analysis pore over these their whole lives, but I want to build an intelligent superpower which can derive value in new ways."

And for this round: the full team version, with "SUPER CREATIVE ideation so if that means a big team then so be it".

So the measure of success is twofold:

1. **Genuinely new.** Not a renamed version of something FanGraphs, Baseball Savant, Baseball Prospectus or Retrosheet already publishes.
2. **True.** A new measure must explain real outcomes better than the best existing alternative, on data it was not built on. A beautiful idea that fails is reported as failed.

## What the first pass learned (don't repeat it, build on it)

Read `poc/analytics/SUMMARY.md`. In short:

- Most popular "fun facts" barely carry forward:
  - batter versus pitcher history keeps about 2% of its face value;
  - hot streaks keep about 1%;
  - clutch splits keep 0;
  - runners in scoring position and home/away splits vanish under a fair baseline.
- Two facts are real: the third time through the order, and a pitcher's own platoon split.
- "Strikeouts, not hits": a pitcher short of his usual strikeouts through about 12 batters allows about 20 more points of wOBA for the rest of the outing. This was pre-registered and confirmed on 2026.
- Fastball velocity today, compared with his own normal, also held up.
- Two things failed:
  - a five-part "stuff" index failed on 2026;
  - a tournament of 420 auto-generated season stats found nothing new.

  Season-long player numbers are crowded ground. The open ground is inside the game: dynamics, interactions, sequencing, decisions, fatigue, information, and how true popular facts are.
- The earlier value-discovery study (`poc/value-discovery` branch, files under `/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/`) covers WAR attribution, credit splits, baserunning, fielding and roster changes. Its `IDEAS.md` and `REPORT.md` list what was tried. Don't re-propose those unless your angle is genuinely different, and say how it differs.

## Data (all read-only; never write into these folders, never re-download)

| Name | Path | What |
|---|---|---|
| `$WARDATA` | `/home/user/baseball-theater/.claude/worktrees/poc-war-research/poc/war/data/` | `retrosheet/<year>plays.zip` 1998–2025 (play-by-play, one row per event, includes the pitch sequence string `pitches`, counts, runners, fielders, hit location `loc`, umpires); `events/<year>.parquet` 1998–2025 (processed plays with run and win expectancy, leverage, state ids); `player_season.parquet`, `team_season.parquet`, `team_targets.parquet`; `savant/` leaderboards (OAA, sprint speed …); `register/` (id crosswalk). `bbref/` and `jeffbagwell/` are published WAR files: competitor only, never a yardstick, never quoted per player |
| `$PITCH` | `/home/user/baseball-theater/.claude/worktrees/poc-value-discovery/poc/value-discovery/data/savant_pitch/` | Statcast pitch-level, 119 columns (release, movement, spin, location, bat tracking, launch, `delta_run_exp`, fielders …): `2023.parquet`, `2024.parquet`, `2025.parquet` (about 710k pitches each) |
| `$LAB` | `/home/user/baseball-theater/.claude/worktrees/poc-analytics/poc/analytics/data/` | `unified_2023/24/25.parquet` (pitch-level, 35 tidy columns incl. `dre`, `xwoba`, `bat_speed`, ages); `retro_pa_residuals.parquet` (5M plate appearances 1998–2025 with baseline residuals); **`unified_2026.parquet` and `statsapi_1_2026/` are the 2026 season: LOCKED, see below** |

The shared building blocks are in `poc/analytics/lib/`: `harness.py` (earlier-days-only features, bootstrap, multiple-comparison correction), `pa_baseline.py`, `pitches.py`. Use them so every study counts a plate appearance the same way and can't peek at the future.

Python 3 with pandas, numpy, scipy and pyarrow. lightgbm, sklearn and statsmodels are NOT installed: write the linear algebra yourself, or `pip install` a small pure package only if truly needed. The machine has 4 cores and 15 GB of memory, shared with other agents:

- use at most 1 core and about 3 GB;
- load only the columns and seasons you need;
- keep any single run under about 15 minutes.

## The 2026 lock (how we stay honest)

The 2026 season is the final judge, so:

- **Nobody opens 2026 data** (`unified_2026.parquet`, `statsapi_1_2026/`, anything else dated 2026) unless the assignment explicitly says it is the judging step.
- Develop and tune on 2025 and earlier: Retrosheet 1998–2025, Statcast 2023–2025.
- Before judging, every hypothesis is **pre-registered**: the exact metric, the exact test, the comparison, the pass mark, and the number of variants tried. The pre-registration is committed before anyone looks at 2026.

Some first-pass hypotheses were already judged on 2026. A new hypothesis that is a near-copy of one of those is not fresh on 2026; say so.

## Rules

1. **Write only in your assigned folder** under `poc/analytics-team/`. Scratch data goes in its `scratch/` subfolder (git-ignored); delete big scratch files you no longer need. Run no git command that changes state (no add, commit, checkout, stash, push). The lead commits.
2. **Public data only.** Download nothing unless your assignment says so. If it does:
   - respect robots.txt and terms;
   - make at most one request per 3.5 seconds;
   - send `User-Agent: BaseballTheater (+https://baseball.theater/about)` to MLB hosts;
   - never touch `fastball-clips.mlb.com`;
   - never work around a block, paywall or rate limit;
   - never put the owner's name, email or project details in an outside request.
3. **Public repo hygiene.** Everything outside `scratch/` is committed to a public repository. So:
   - no third-party data files;
   - no per-player tables of published WAR values;
   - small tables of our own derived measures are fine (top or bottom 10 at most).

   A write-up using Retrosheet data carries this notice: "The information used here was obtained free of charge from and is copyrighted by Retrosheet. Interested parties may contact Retrosheet at 20 Sunset Rd., Newark, DE 19711." Never write any Savant video key, URL key or secret anywhere.
4. **Honesty over excitement.** In every result, state:
   - the sample size and the train/test split;
   - how many variants you tried;
   - intervals (bootstrap over games, players or team-seasons).

   Separate "real and repeatable" (split-half reliability) from "predicts outcomes" from "explains outcomes better than the best alternative". Report nulls plainly.
5. **Name the alternative.** Every new measure is compared with the strongest existing public measure for the same job (named), not with a strawman.
6. **Cite or mark.** Mark any claim about other sites' methods, the literature or baseball history either `[read: <url or file>]` or `[memory]`.
7. **Plain language.** The final reader is a smart baseball fan who listens to reports through text to speech. Use short sentences and define each term once.
8. Code is plain scripts in your folder that run from the worktree root (`/home/user/baseball-theater/.claude/worktrees/poc-analytics-team`). Seed all randomness.

Your final chat reply is short; the substance goes in the files your assignment names.
