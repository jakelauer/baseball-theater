---
name: backlog-run-count
description: "Start or resume a count backlog run of N items (default 10), optionally with limits (--started, --resolved, --for, --until, --usage), following the run-backlog procedure. Use when the owner types /backlog-run-count [N] [limits] or asks to loop the next N stories and bugs."
---

# /backlog-run-count

Start or resume a **count** run of `N` backlog items (default `10`), in the backlog's own priority order, optionally bounded by at most one limit of each kind (`--started N`, `--resolved N`, `--for <duration>`, `--until <time>`, `--usage <pct>%`).

Follow `.claude/skills/run-backlog/SKILL.md` in `count` mode:

- Parse `N` (positive whole number, default `10`; refuse invalid arguments with usage `/backlog-run-count [N] [--started N] [--resolved N] [--for <duration>] [--until <time>] [--usage <pct>%]`) and any optional limits.
- Record the run with `claims.ts run start --mode count --n <N> --c <C>` plus each limit flag (or `claims.ts run start --resume` when an unfinished run is open).
- Everything else — pre-checks, eligibility, barriers, worktrees, claims, reviews, limits, parked-items re-check, merge train, and end-of-run summary — lives in `.claude/skills/run-backlog/SKILL.md`.
