# Agent efficiency overhaul

## Baseline and decisions

Product baseline `0a9fd349b3625f6087571b1e2fdd3b4401e3ca63` was identical on stage and the overhaul branch. Read-only backlog snapshot `dc9b9b69d9e4ca830acaf01e2148c0f9abf69f30`. The seven prompt and reference files named in the audit total 685,214 bytes. Root conventions alone are 51,801 bytes and the run skill is 81,038 bytes. The reference files are larger still, but file size does not prove that a session read them.

Existing optimizations include risk-sized small reviews, retirement of in-PR AI review, fix-plan reuse, compact handbacks, scoped story worktrees, targeted tests, cached finishing verification, and a review hook loop guard. Keep the full finishing gate. The historical worker effort trial changed multiple variables and some usage reports are cumulative or missing after restarts. The journals record review and run events, findings and timings, with some partial aggregate agent counters in findings files. They cannot establish cache reads, writes, output, reasoning, or subscription debits per completed item.

## Implementation order

| Increment | Expected effect and uncertainty | Quality check and rollback |
| --- | --- | --- |
| 1. Resolve Git diff risk and generate review assignments. Resume review from revision-bound local receipts. | Medium effort, low upkeep. Large ordinary reviews drop from four calls to two. Size and path routing will overclassify some changes. | Keep all checklist responsibilities and database review. Validate against rename, deleted SQL, binary, stacked and resumed diffs. Use full fanout or the existing manual review. |
| 2. Cut always-loaded conventions and split the runbook by phase. Use scoped diffs, checklist extracts and bounded caller hints. | Medium effort, low upkeep. Removing roughly 45 KB from the root saves context bytes whenever it would be loaded. Cache hits and deferred reads can reduce savings. | Keep the prior wording and owner decisions reachable by revision, and retain the full operating procedures behind phase links. Restore root and skill entrypoints to revert. |
| 3. Route routine implementation to a balanced tier and stop framework-only edits from making both product reviews immediately due. | Low to medium effort. Outcome depends on rework and on the share of independent review debt caused solely by process edits. | Keep substantive ADR, backlog rules, verification and item-count ceilings. Retain product review when changed behavior warrants it. Revert defaults and ceiling classifications independently. |
| 4. Record local review counts, durations and optional provider usage, then replay routing on landed diffs. | Medium effort. Replay measures dispatch changes, not review accuracy or elapsed production time. | Compare historical events and later escaped findings in a controlled pilot. Roll the pilot back if defects or rework rise. |

The existing deterministic claims, worktree, verification, journal, readiness and merge helpers remain the authority for their current operations. Review dispatch is the initial control-plane boundary. A full scheduler rewrite would duplicate those helpers and needs a verified worker, isolation and interruption contract first. Python uses the existing review tooling and standard library. Git and explicit reviewer handbacks are sufficient for the first integration. An SDK launcher could add authentication or billing changes before its effectiveness is known.

An independent design pass recommended separate committed and dirty-fix surfaces, rename and removal coverage, policy- and revision-bound receipts, keeping all checklist responsibilities, and retaining the existing landed review baselines. These are acceptance conditions for rollout.

## Model allocation for this project

Deterministic tools handle inventory, file operations, comparisons, tests and replay. This session handles architecture, integration and verification. One independent review challenges the review and recovery design with limited context. The available delegation families include GPT-6.2 Sol and Astra, GPT-6.1 Terra and Sol, and earlier Sol, Astra, Luna and GPT-5 variants. Tool-provided effort levels vary by model, from low through ultra on GPT-6.2. Prefer the inherited model at its current effort. A fast Sol-class model fits independent bounded checks, a stronger Astra-class model is justified for hard cross-system reasoning when likely to avoid rework, and Terra is suited to visual work. Reassess after unexpected failure or architecture ambiguity. No reliable per-model Plus quota weights, absolute remaining allowance, or external API budget were available. No external model API calls are required.

## Progress

- Branch and both repository snapshots verified. Design reviewed independently. Implementation and replay results follow below as commits land.
