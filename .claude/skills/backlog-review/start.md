# Scope and seed

## When it is due

Due when **either** condition holds — whichever comes first:

| Trigger                                | Threshold                                                    |
| -------------------------------------- | ------------------------------------------------------------ |
| **Story count** (backstop)             | **6** stories flipped to `done` since the last logged review |
| **Drift event** (any one, immediately) | see below                                                    |

The story count was doubled from 3 by the owner on 2026-10-21; a single drift event still makes a review due at once.

**Drift events** — any of these means the backlog has already diverged from reality, so review before the next story rather than waiting for the count:

1. A **scope fence was widened** mid-run, or rule 10 stop-and-report fired.
2. A **turn cap** was hit or exceeded.
3. A story's **acceptance criteria had to be rewritten** to be runnable (LOOP.md §4: tighten the backlog, not just the code).
4. A **new ADR** was accepted in `docs/v3/ARCHITECTURE.md`, or an existing one materially changed.
5. A **new workspace package** appeared.
6. A story was **inserted or re-prioritized** outside a review — unless the owner directed it in the session and then said it needs no review (see below).
7. **`pnpm verify` itself changed** — the gate moved.

**A backlog change the owner directs in the session asks the owner whether it needs a review** (owner, 2026-10-29: "Change it so owner directed backlog changes trigger question about whether review is needed or not"). Apply and commit it with the owner's words, then decide: when you are confident a skip is right, log the skip yourself without asking, quoting that rule and saying why no review is needed; ask only when there is a good argument either way (owner, 2026-11-19: "I also want you to start skipping reviews when you're confident in the choice. Ask when you can see a good argument either way"). Never ask and never skip when a review is already due by story count: run that one review and let it cover the change. When asked: if yes, it is a drift event and the reviews run. If no, log it with `scripts/audit.sh skip backlog --commit <sha> --answers -` (and `skip parity` when it adds a story or changes a Source line), quoting the answer, so the debt scripts measure drift from it; the next review still checks it. A skip never resets the count of stories done since the last review — only a review does (owner, 2026-11-03: "Skip notes should not reset the counter").

**Applying the owner's answers to a review's questions is not a drift event.** It finishes that review. Log it with `scripts/audit.sh answers backlog --review <date of the review> --commit <sha> --answers -`, quoting the owner and naming what was applied. Only a change that goes beyond what the owner answered counts as drift. Without this rule, every review that asks a question would set up the next one.

Count triggers are cheap to satisfy and easy to ignore; the event list is the part that actually catches drift. Prefer over-reviewing to discovering a missing concern four stories later.

## Beside the items in flight

A review runs beside the items a `/run-backlog` run has in flight, never pausing them (S156; owner, 2026-11-20, asked "Should backlog and doc parity reviews run in parallel with in-flight items? …": _"Run them in parallel (Recommended)"_). `scripts/review-debt.sh` reads the in-flight items from the claims in the backlog checkout (the open run's `runs/<run id>/claims/`, else `runs/between/claims/`, S295; or `--in-flight <IDs>`) and prints the `done` count and the in-flight count; a drift event an in-flight item raises (a turn cap hit, a fence widened) makes a review due the same way outside a run, and goes to the review tracker inside one. Inside a `/run-backlog` run a review the review tracker or its ceiling made due is **focused** (owner, 2026-11-24: "it inserts it into the plan with an explanation of the reasoning and focus of the review(s)"): its brief carries the tracker's reason and focus, and it reviews that focus plus the next 3 items, not a full sweep; the review at the run's end is full (`.claude/skills/run-backlog/SKILL.md` step 2, "Reviews inside a run"). While items are in flight:

- **Edit only the text of items not in flight** (not claimed in `runs/<run id>/claims/`, or `runs/between/claims/` outside a run): record each edit with `scripts/audit.sh edit <ID> --review …`, which refuses a claimed item (exit 1, S165). Each `audit.sh edit` pushes its record to the backlog repository at once (`pnpm backlog:commit`); no later check is needed, since `--review` refuses an in-flight item before anything is written. Report what that item needs as a finding instead.
- **Findings on an in-flight item go to the overseer**, in the reply, not into its text: the overseer hands each to that item's worker as an acceptance-criteria update before it ships (rule 7).
- **`blocked` stops new dispatches only**: in-flight items finish.
- **Log the in-flight IDs**: `scripts/audit.sh review … --in-flight <IDs>`.

## Fresh context is required

Run this **without** the transcript that produced the stories being reviewed — a separate agent, a subagent (the `backlog-reviewer` agent type, `.claude/agents/backlog-reviewer.md`, which loads this skill), or a new session. An agent reviewing its own recent plan will confirm it. This mirrors the fresh-context reviewer pass in `docs/v3/LOOP.md` §7.

## Start from the seed

The review reads what changed, not the whole backlog (S163; owner, 2026-11-20: "It makes more sense for agents to search issues or something"). First step:

```bash
pnpm backlog:search seed backlog --since "$(node scripts/backlog-vault/cli.ts review-base backlog)"
scripts/review-debt.sh --json > "${TMPDIR:-/tmp}/review-debt.json"   # saved beside the seed, for --debt-json below
```

It lists each item to read and why (an in-flight item's findings go to the overseer). Checks 1, 2, 2b and 3 read only those and what further `pnpm backlog:search` queries reach from them; check 1b also lists the open `enhancement` and `bug` issues changed since the last review's triage. Copy every `query:` line into the findings; `scripts/audit.sh review` requires one.
