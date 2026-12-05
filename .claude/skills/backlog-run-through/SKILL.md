---
name: backlog-run-through
description: "Start or resume a target backlog run that works through the backlog in priority order until a named story or bug is done, optionally with limits (--started, --resolved, --for, --until, --usage), following the run-backlog procedure. Use when the owner types /backlog-run-through <item> [limits]."
---

# /backlog-run-through

Start or resume a **through** run aimed at one target story or bug (`<item>`), working through the whole backlog in its own priority order until that target is merged and `done` (or a limit is reached).

Follow `.claude/skills/run-backlog/SKILL.md` in `through` mode:

- Resolve `<item>` with `node scripts/backlog-vault/run-target.ts resolve "<item>"` (`S<N>`, `s<N>`, `B<N>`, `#<N>`, `<N>`, a GitHub issue link, or title words) — never guess when ambiguous, and stop with the reason if refused (`done`, `superseded`, `triage`, or not a story or bug).
- Accept at most one limit of each kind (`--started N`, `--resolved N`, `--for <duration>`, `--until <time>`, `--usage <pct>%`).
- Record the run with `claims.ts run start --mode through --target <ID> --c <C>` plus each limit flag (or `claims.ts run start --resume` when resuming).
- Everything else — pre-checks, eligibility, barriers, worktrees, claims, reviews, limits, parked-items re-check, merge train, target-done stop, and end-of-run summary — lives in `.claude/skills/run-backlog/SKILL.md`.
