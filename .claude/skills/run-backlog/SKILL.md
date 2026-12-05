---
name: run-backlog
description: Work through the backlog in priority order — the next N stories and bugs (default 10) — two or three at a time in their own worktrees, parking any that gets blocked and moving on to the next one whose dependencies are all done. Use when the owner types /run-backlog [N], or asks to loop the next stories or bugs and skip past blocked ones.
---

# Run backlog

Run the next N items in priority order (default 10). Count new starts, including bugs. Resume existing items separately. Work in isolated item worktrees with fresh implementers and reviewers.

Read only the procedure for your current phase. Keep the run journal as the durable source of progress.

| Step              | Procedure                                              |
| ----------------- | ------------------------------------------------------ |
| 0–1               | [Start, resume, and owner answers](start.md)           |
| 2                 | [Backlog and parity review debt](debt.md)              |
| 3, admission      | [Schedule, check dependencies, and claim](dispatch.md) |
| 3, implementation | [Brief a worker and verify its handback](workers.md)   |
| 3, review         | [Review, fix, and open the PR](review.md)              |
| 4–6               | [Park, merge, and complete the run](finish.md)         |

Use the run's recorded progress and claim tools after an interruption. For an item awaiting committed review, the review planner returns unfinished assignments for its exact revision. Follow the existing verified fix and merge procedures.

For model selection see [model routing](../../../docs/engineering/model-routing.md). Preserve the full finishing verification. Read only the relevant rules and acceptance evidence for the current item.
