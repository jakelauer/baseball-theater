---
name: backlog-review
description: Re-evaluate the backlog (the story and bug GitHub issues, read through pnpm backlog:search and indexed by docs/v3/INDEX.md) against the current state of the repo and decide whether work may continue. Use when review debt is due (6 stories done since the last review, or any drift event), before starting the next story, or when a loop asks whether the plan is still right.
---

# Backlog review

`pnpm verify` proves the **code** is healthy. Nothing proves the **plan** is still healthy. Stories are written against a repo that no longer exists by the time they run: dependencies land, ADRs get accepted, a fence gets widened, a whole concern turns out to be missing. This review is the gate for that drift.

Use a fresh context. A tracker-triggered mid-run review covers its focus and the next three eligible stories. End-of-run and standalone reviews follow the full procedure.

1. [Read the trigger, scope and generated seed](start.md). Read only the listed story records and relevant product sections.
2. [Check coverage and triage unseen issues](coverage.md).
3. [Check ground truth, challenge acceptance criteria and review priorities](criteria.md).
4. [Apply the duplication and personal-data checks, then decide a verdict](sweeps.md).
5. [Record the evidence and log the review](record.md).

Follow the write limits and keep changes away from in-flight items. Product parity uses its own skill.
