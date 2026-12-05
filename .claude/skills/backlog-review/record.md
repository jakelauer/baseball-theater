# Evidence and records

## Evidence requirement (anti-rubber-stamp)

A `continue` verdict is only valid if the log entry records, for each of the next 3 stories, that check 2 was actually performed — the paths and commands looked at, and the dependency statuses — and, for every story in check 2b's scope, the checklist items applied and what was checked, check 1b's **Issue triage** section, and the review's `query:` lines. A review with no findings and no cited evidence is not a review; treat it as not having happened.

Findings that are real but out of scope to fix now become **backlog amendments**, not chat commentary. Chat-only conclusions die at compaction.

## Log it

Write an entry to the verification ledger (a new fragment under `audit/<date>/` in the backlog checkout; the `AUDIT.md` there is frozen history), after the amendment's records are pushed; the script commits and pushes it itself (`pnpm backlog:commit`), naming the product HEAD it read as its `Product commit`:

```bash
scripts/audit.sh review \
  --trigger "6 stories done since last review" \
  --since "S23, S21, S13" \
  --verdict amended \
  --findings - \
  --in-flight S160,S161 \
  --debt-json "${TMPDIR:-/tmp}/review-debt.json"
```

The findings body comes from stdin; pass `--in-flight` only while items are in flight, and `--debt-json` the report saved with the seed. `--debt-json` copies each turn-cap hit in the saved report onto the entry's `Turn-cap hits read` row (S158 AC 7): only a review that lists a hit stops it making a review due, so a seeded `turn-cap` story is read like any other pick (a design intake passes none and clears none).

The script records date, HEAD short SHA, tree state, trigger, stories `done` since, the in-flight items, the turn-cap hits read, and the verdict; you supply the findings. It refuses a verdict with no findings, and exits nonzero on `blocked`.

That ledger defines "since the last review" — it holds the story completion entries too, so the counter reads off it (through `scripts/backlog-vault/ledger.ts`). Without the entry the next review has no baseline and the story counter cannot be trusted.

Then record the review's summary as the new **Last review:** entry of `frame/00 review log.md` in the backlog checkout (the previous one becoming an **Earlier review:**), committed with `pnpm backlog:commit --message "<m>" -- "frame/00 review log.md"`, then `pnpm backlog:build` (owner, 2026-12-02: "Rules stay, log moves (Recommended)"). The forward-looking scheduling notes (**Next review due**, **Pending drift**: what is now due next, and any drift the following review must weigh) stay in frame note 00 with its rules, in the product repository, so a change to them is a rule change that goes up as the review's pull request into `stage`.

## Write scope vs. the doc parity review

This review never edits `docs/v3/INTENT.md`, `docs/v3/FEATURES.md`, or an existing story's `**Source:**` line. Those belong to the [doc parity review](../doc-parity-review/SKILL.md), and keeping the two scopes apart is what stops the reviews from triggering each other in a loop. A story this review **inserts** still needs a `**Source:**` line that passes rule 19: cite a feature FEATURES already names. If none fits, write `Open:` with the question for the owner. A pillar needs the owner's approval in this session. Inserting or removing a story, or re-scoping one that cites a pillar, makes a parity review due, which is intended. Other story edits don't.

## What this does not cover

- Code correctness — that is `pnpm verify` plus the pre-PR review in `LOOP.md` §7. Whether a story's acceptance criteria hold up _is_ covered, by check 2b.
- Product decisions (what an item is for, what it builds). Surface them as `blocked`; do not decide them. Priority and order are not among them: the review places each item by check 3's triage on its own, asks the owner in `/pending` where an item with no ruling belongs, never moves an item the owner placed without asking, and never stops for an answer.
- Whether the product docs still match the backlog: that is the [doc parity review](../doc-parity-review/SKILL.md) (`pnpm parity:debt`).

## Recipe maintenance

If a drift class slips through — a review said `continue` and the next story still went sideways — add the signal to the drift-event list above and to check 2, then note it in the review log entry that caught it. If a real problem is found later (by a later review, CI, the backlog repository's CI or the owner) in backlog records this review passed, that is a miss of check 2b: add its class to the checklist in `docs/v3/LOOP.md` §7 in the same pull request as the fix (a rules pull request of its own when the fix is a record, which is pushed, not opened as a pull request).
