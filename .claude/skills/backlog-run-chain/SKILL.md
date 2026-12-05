---
name: backlog-run-chain
description: "Start or resume a target backlog run that works only on a named story or bug and its transitive depends_on and design chain until that target is done, optionally with limits (--started, --resolved, --for, --until, --usage), following the run-backlog procedure. Use when the owner types /backlog-run-chain <item> [limits]."
---

# /backlog-run-chain

Start or resume a **chain** run aimed at one target story or bug (`<item>`), working only on `<item>` and the unfinished items reachable from it transitively through `depends_on` and `design` links until `<item>` is merged and `done` (or a limit is reached).

Follow `.claude/skills/run-backlog/SKILL.md` in `chain` mode:

- Resolve `<item>` with `node scripts/backlog-vault/run-target.ts resolve "<item>"` (`S<N>`, `s<N>`, `B<N>`, `#<N>`, `<N>`, a GitHub issue link, or title words) — never guess when ambiguous, and stop with the reason if refused (`done`, `superseded`, `triage`, or not a story or bug).
- Compute the eligible chain with `node scripts/backlog-vault/run-target.ts chain <ID>`, and recompute it after every merge and every applied review edit so the set grows or shrinks with the backlog.
- Accept at most one limit of each kind (`--started N`, `--resolved N`, `--for <duration>`, `--until <time>`, `--usage <pct>%`).
- Record the run with `claims.ts run start --mode chain --target <ID> --c <C>` plus each limit flag (or `claims.ts run start --resume` when resuming).
- Everything else — pre-checks, eligibility, barriers, worktrees, claims, reviews, limits, parked-items re-check, merge train, target-done stop, and end-of-run summary — lives in `.claude/skills/run-backlog/SKILL.md`.
