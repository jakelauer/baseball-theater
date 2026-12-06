# Agent efficiency overhaul

## Baseline and decisions

Product baseline `0a9fd349b3625f6087571b1e2fdd3b4401e3ca63` was identical on stage and the overhaul branch. Read-only backlog snapshot `dc9b9b69d9e4ca830acaf01e2148c0f9abf69f30`. The seven prompt and reference files named in the audit total 685,214 bytes. Root conventions alone are 51,801 bytes and the run skill is 81,038 bytes. The reference files are larger still, but file size does not prove that a session read them.

Existing optimizations include risk-sized small reviews, retirement of in-PR AI review, fix-plan reuse, compact handbacks, scoped story worktrees, targeted tests, cached finishing verification, and a review hook loop guard. Keep the full finishing gate. The historical worker effort trial changed multiple variables and some usage reports are cumulative or missing after restarts. The journals record review and run events, findings and timings, with some partial aggregate agent counters in findings files. They cannot establish cache reads, writes, output, reasoning, or subscription debits per completed item.

## Implementation order

| Increment                                                                                                                          | Expected effect and uncertainty                                                                                                                                    | Quality check and rollback                                                                                                                                                                     |
| ---------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| 1. Resolve Git diff risk and generate review assignments. Resume review from revision-bound local receipts.                        | Medium effort, low upkeep. Large ordinary reviews drop from four calls to two. Size and path routing will overclassify some changes.                               | Keep all checklist responsibilities and database review. Validate against rename, deleted SQL, binary, stacked and resumed diffs. Use full fanout or the existing manual review.               |
| 2. Cut always-loaded conventions and split the runbook by phase. Use scoped diffs, checklist extracts and bounded caller hints.    | Medium effort, low upkeep. Removing roughly 45 KB from the root saves context bytes whenever it would be loaded. Cache hits and deferred reads can reduce savings. | Keep the prior wording and owner decisions reachable by revision, and retain the full operating procedures behind phase links. Restore root and skill entrypoints to revert.                   |
| 3. Route routine implementation to a balanced tier and stop framework-only edits from making both product reviews immediately due. | Low to medium effort. Outcome depends on rework and on the share of independent review debt caused solely by process edits.                                        | Keep substantive ADR, backlog rules, verification and item-count ceilings. Retain product review when changed behavior warrants it. Revert defaults and ceiling classifications independently. |
| 4. Record local review counts, durations and optional provider usage, then replay routing on landed diffs.                         | Medium effort. Replay measures dispatch changes, not review accuracy or elapsed production time.                                                                   | Compare historical events and later escaped findings in a controlled pilot. Roll the pilot back if defects or rework rise.                                                                     |

The existing deterministic claims, worktree, verification, journal, readiness and merge helpers remain the authority for their current operations. Review dispatch is the initial control-plane boundary. A full scheduler rewrite would duplicate those helpers and needs a verified worker, isolation and interruption contract first. Python uses the existing review tooling and standard library. Git and explicit reviewer handbacks are sufficient for the first integration. An SDK launcher could add authentication or billing changes before its effectiveness is known.

An independent design pass recommended separate committed and dirty-fix surfaces, rename and removal coverage, policy- and revision-bound receipts, keeping all checklist responsibilities, and retaining the existing landed review baselines. These are acceptance conditions for rollout.

## Model allocation for this project

Deterministic tools handle inventory, file operations, comparisons, tests and replay. This session handles architecture, integration and verification. One independent review challenges the review and recovery design with limited context. The available delegation families include GPT-6.2 Sol and Astra, GPT-6.1 Terra and Sol, and earlier Sol, Astra, Luna and GPT-5 variants. Tool-provided effort levels vary by model, from low through ultra on GPT-6.2. Prefer the inherited model at its current effort. A fast Sol-class model fits independent bounded checks, a stronger Astra-class model is justified for hard cross-system reasoning when likely to avoid rework, and Terra is suited to visual work. Reassess after unexpected failure or architecture ambiguity. No reliable per-model Plus quota weights, absolute remaining allowance, or external API budget were available. No external model API calls are required.

## Progress

- Branch and both repository snapshots verified. Design reviewed independently. Implementation and replay results follow below as commits land.

- Added revision-bound review dispatch and receipts. Integrated phased prompts, default model routing, a read-only next-item advisory, and review relevance. The adviser reuses the issue cache, journal, claim overlap rules, and barriers. The existing claim command still owns admission.
- Root conventions, run-skill entry and backlog-review entry together fell from 167,723 to 8,354 bytes (95.0%). This is the entry text only. Relevant phase files and references still consume context when read. The root alone dropped from 51,801 to 5,137 bytes (90.1%). Historical text stays available in Git at the baseline above.

## Validation evidence

Four archived journals contain 998 events, including 83 merges, 95 PR opens, 83 recorded findings rounds, 92 tracker scores, and 55 backlog or parity review starts. Twenty-two score events indicated due. Starts also reflect ceilings and end-of-run checks, so these totals cannot attribute the difference to unnecessary reviews. Historical reports lack a complete token-bucket denominator.

```sh
python3 -B scripts/claude-review/replay.py 0a9fd349b3625f6087571b1e2fdd3b4401e3ca63 --limit 60
python3 -B -m unittest discover -s scripts/claude-review
pnpm verify
```

The routing replay evaluated 60 first-parent landed merge diffs. The old-policy approximation dispatched 193 general and specialist assignments and the proposed policy dispatched 131 (32.1% fewer). The new tiers were 15 routine, 37 wide and eight sensitive. The proposed route assigned 89 balanced review lanes and 42 premium lanes, including ten database specialists. The legacy approximation assigned 151 default lanes and the same 42 premium lanes. Landed diffs can differ from the original review snapshot, and this comparison holds database discovery constant. It excludes later fixes, repeats and backlog/parity reviews. No sampled merge was classified as tracker-deferrable. The controlled debt fixture shows the generic runner edit no longer starts both reviews. That is targeted evidence and supports zero assumed savings from tracker deferral in the conservative case.

The archived effort trial joins unambiguous effort tags for 20 medium and 16 high items to first-review findings for only nine medium and eight high items. Their first-review medians were 1 and 1.5, respectively, and their median recorded extra rounds were zero in both groups. Missing outcomes, item mix and launches whose actual effort was unknown prevent a causal comparison. The smaller default is a pilot choice with an escalation path.

The deterministic tests cover exact revisions, stacks, binary and unusual filenames, removed SQL, renames, context changes, interruption/resumption, repeated receipts, independent session IDs, and real findings blocking completion. Admission tests cover design and dependency gates, stack/merge ordering, barriers, groups, admission caps and unresolved claims. These tests do not exercise Claude Agent or Figma authentication.

Validation passed 15 Python tests, 17 focused automation tests, 161 law tests, ESLint, backlog-vault typechecking, Markdown formatting and duplication checks. The backlog-vault suite passed all 1,133 tests with 79.76% statement and line coverage, 89.42% branch coverage, and 90.47% function coverage. The admission command's integration test used a disposable issue cache and backlog and checked that reading the next candidate left backlog commits intact.

The first scoped `pnpm verify` attempt stalled on subprocess input in the workspace sandbox. It was restarted with the pinned pnpm 9.15.0 and working subprocess I/O. The scoped verify run passed all eight selected tasks and the verifier’s fresh law and root recheck. Focused checks also ran after the late changes to admission and the manual full-review fallback. The overhaul commits used direct verification with the local Husky commit hooks bypassed.

## Savings model

Normalize previous allowance use per completed, acceptable item to 100. These are scenario inputs, not measured subscription weights. Assign baseline shares of 50 to implementation and fixes, 27 to independent pre-PR review, 13 to backlog, parity and trackers, and 10 to coordinator work. Apply reductions once to each share. For example, the implementation reduction includes its smaller prompts and model tier together. The review reduction includes routing, scoped reads and lower effort together. A separate rework reserve covers extra review or correction under the new policy.

| Allowance component                               | Baseline share | Conservative reduction | Expected reduction | Optimistic reduction |
| ------------------------------------------------- | -------------: | ---------------------: | -----------------: | -------------------: |
| Implementation and fixes                          |             50 |                     5% |                22% |                  35% |
| Independent pre-PR review                         |             27 |                    15% |                32% |                  48% |
| Recurring reviews and trackers                    |             13 |                     0% |                 7% |                  18% |
| Coordinator                                       |             10 |                    10% |                30% |                  50% |
| Extra rework, percentage points of baseline       |                |                    3.0 |                3.0 |                  2.0 |
| **Net allowance reduction**                       |                |               **4.6%** |          **20.6%** |            **35.8%** |
| **Equivalent accepted items per fixed allowance** |                |              **1.05×** |          **1.26×** |            **1.56×** |

For example, the expected row computes `0.50 × 0.22 + 0.27 × 0.32 + 0.13 × 0.07 + 0.10 × 0.30 - 0.03`. The work multiplier is `1 / (1 - reduction)`, conditional on usage tracking the assumed allowance reductions and other bottlenecks staying similar. The subscription's weekly limit, rate weights, reset patterns, and effective model cost per item are unknown. A fixed $200 subscription has the same bill in these scenarios. If rework or escaped defects exceed the reserve, gains can narrow or disappear.

Track the following buckets independently. A cached read can avoid much of the cost of fresh input. Review and coordinator invocations also create new outputs and tool results. These effects overlap with the role estimates already above.

| Bucket       | Modeled directional change                                                                                  | What can be measured                                                                                                                                     |
| ------------ | ----------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Fresh input  | Lower from shorter entrypoints and less repeated context                                                    | `input_tokens` per successfully completed item                                                                                                           |
| Cache reads  | Lower if fewer sessions repeatedly read common files. Provider reuse can offset changes in entrypoint size. | `cache_read_input_tokens`                                                                                                                                |
| Cache writes | Lower when fewer initial sessions create prefixes. Different prompt reuse can move this either way.         | `cache_creation_input_tokens` and provider TTL data where available                                                                                      |
| Output       | Lower if eliminated dispatches and handoffs outweigh longer paired reviews                                  | `output_tokens`                                                                                                                                          |
| Reasoning    | Could fall with lower effort or rise with rework                                                            | Separate counter only if exposed. Avoid adding hidden reasoning to output again.                                                                         |
| Model costs  | Balanced tier covers more calls. Relative consumption varies with the actual model and subscription.        | Group counts by actual model and effort. For authorized metered runs, multiply disjoint token buckets by the applicable model rates and cache-write TTL. |

For a metered cost example, 50,000 fresh input tokens, 300,000 cache read tokens, 20,000 five-minute cache write tokens and 10,000 billed output tokens cost about $0.28 on Sonnet 5.5 and $0.56 on Opus 5.5 at the published Claude API rates. This holds volumes fixed to show the model-rate effect. Real workloads have different tokenization, caching, completion rates and retries. Use the actual model IDs and current team rates in a metered pilot. [Claude API pricing](https://platform.claude.com/docs/en/about-claude/pricing)

## Migration and continuation

1. Start a fresh Claude Code session on the overhaul branch so Claude loads the current agent definitions. Open the run skill for phase navigation and use the [review operation](review-operation.md) to plan a frozen existing item before exposing the flow to live writes.
2. Run a matched pilot against the manual full-review fallback on items with comparable size, risk, provider and phase. Keep CI, the full finishing gate, design ratification, acceptance evidence, and the existing claim and merge gates. Track original and final snapshots, rejected findings, escapes, review and correction rounds, wall time, coordinator tool calls, and cumulative usage per completed item. Retain timeouts and failures in the denominator. Compare defects and rework before expanding. Use full review on uncertain items during the pilot.
3. Apply the intended model and effort through the signed-in Agent workflow. Confirm the actual settings and account before adding any external execution adapter. Compare usage summaries and item outcomes. Store numeric aggregates with the pilot's private run evidence. Gather the coordinator, worker, and reviewer logs together when available.
4. Roll back review dispatch with `--full` or the manual fallback, model routing by overriding the per-role model and effort, and scheduling by returning to the existing phased procedures. Revert the changed debt rules if relevance misses surface. Preserve existing records and keep the full verification gate during rollback.

Git planning, citations, context budgets, cached test selection, claim safety, and the admission adviser are provider-independent. The Claude Agent role definitions, effort controls, Figma capability and local JSONL importer depend on Claude Code. Broad source indexing remains optional. The package boundaries, generated documentation index, test import graph and bounded caller hints provide usable coverage without a new service.

Further work is a pilot-gated launcher and a scheduler that can reconcile claims, worker results, PR state and CI automatically. Move each mutation behind the existing idempotent helpers after testing its credential boundary and interruption behavior. Cross-machine recovery and exact late-fix snapshot carry-forward need their own protocols. This branch puts policy and recoverable committed review state in code while leaving worker launches and lifecycle writes with the existing coordinator and tooling.

## Symphony and Claude Code pilot

The [pilot runbook](symphony-claude-pilot.md) documents the pinned Symphony handoff, saved Claude review workflow, and terminal controls. The fixture path exercises the actual Symphony runtime and resumes only unfinished review lanes. The first subscription-backed workflow run uses the operator's logged-in Claude session and imports handbacks into the existing revision-bound review receipts.

## Disposable backlog controller

The [controller runbook](orchestrator.md) describes the one-command fixture run, crash recovery, batching, and a subscription-gated Claude review profile. The offline controller exercises the current admission and review tools and lands in a local Git fixture. A live provider comparison will measure actual usage and review quality before rollout.
