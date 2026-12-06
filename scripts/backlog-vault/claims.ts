/**
 * Claims: what each in-flight backlog item says it will touch, so the overseer of a parallel
 * `/run-backlog` admits only items that can't collide (S156 ACs 12–14; owner, 2026-11-20: "The goal
 * is to enable agents to work in tandem on backlog items in a way that they don't conflict, and in a
 * way that is managed by an overseer").
 *
 * State lives where backlog-dir.ts {@link runState} says (S295): in the backlog repository's `runs/<run id>/` while a
 * run is open, its `runs/between/` outside any run, and, with no backlog checkout, the main checkout's own flat,
 * git-ignored run folder, as before S295. One file per in-flight item:
 *
 *   claims/<ID>.json   { "id", "files", "symbols", "docLines", "barrier", "mergeAfter", "claimedAt" }
 *
 * - `files`: repository-relative paths the item expects to touch; one ending in `/` is a directory
 *   and covers everything under it (a fence entry). A path given without the `/` that is a directory on
 *   disk is stored with it.
 * - `symbols`: the exported functions, components and hooks it will add, by name.
 * - `docLines`: the doc lines it rewrites, each `<path>: <the line's text or heading>`, compared with
 *   whitespace collapsed.
 * - `barrier`: whether it must run alone (see {@link isBarrierPath}); `mergeAfter`: the in-flight items
 *   it shares a hot file with, which merge before it.
 *
 * The file name is the in-flight record: `scripts/review-debt.sh` and `scripts/parity-debt.sh` read the
 * in-flight IDs from the claim files' names alone (in-flight.ts), so a claim is removed (`release`) once its item
 * merges or parks. A `/run-backlog` run's journal sits beside them (S158; see {@link RunJournal}):
 *
 *   runs/<run id>/run.json      the open run's journal (`run start|event`); `run start` moves the claims made
 *                               outside any run (runs/between/claims/) into the run's folder
 *   runs/ended/<run id>.json    an ended run's journal (`run end`, which `scripts/audit.sh run` calls), kept so
 *                               review-debt.sh still reads its turn-cap hits and `audit.sh run` can tell
 *                               whether its entry has been recorded; `run end` also deletes the run's reports/
 *                               (owner, 2026-12-02, asked whether a run's reports should be committed during the
 *                               run and pruned at its end: "Commit, prune at end (Recommended)"; history keeps
 *                               them) and moves any claim still held back to runs/between/claims/
 *
 * Two more files are inputs, never written here:
 *
 *   runs/<run id>/findings.md   one finding a line: `- <ID> | <checklist class> | <path>[:<line>] | <text>`
 *   pending/needs-input.md      the owner's questions (`.claude/skills/pending/SKILL.md`), each `##` section
 *                               with a `Blocks: <ID>, <ID>` line naming the items it holds
 *
 * **Committed on every run event, pushed at its checkpoints** (S295 AC 3): when the state is in the backlog
 * repository, every write here (`claim`, `release`, each `run` command) commits the current folder, which sweeps in
 * the findings, rules and reports written beside it, through `pnpm backlog:commit --no-push` (commit.ts) once the
 * claims lock is released. A run pushes at its checkpoints: `run start` (and `--resume`), the {@link CHECKPOINT_KINDS} events
 * (a park, a merge, a review starting, the run interrupted) and `run end`, each committing `pending/` too and then pushing every commit
 * waiting, after the claims lock is released (a push may wait on the network). Outside a run, `release` (the item
 * merged or parked) is the checkpoint. A container lost mid-run so loses only what happened since the last
 * checkpoint's push. A commit or push that fails (or waits longer than {@link RUN_STATE_LOCK_WAIT_MS} for the commit
 * lock) is printed, never fatal: the state is written either way, and the next event's commit, or
 * `pnpm backlog:commit`, finishes it.

 * CLI (from the repository root; `--root <dir>` points elsewhere):
 *
 *   node scripts/backlog-vault/claims.ts claim <ID> --file <p>… --symbol <s>… --doc-line "<p>: <text>"… [--dry-run]
 *       compare with the in-flight claims; exit 1 on a conflict or a barrier (nothing written),
 *       else write the claim (unless --dry-run) and exit 0. Re-claiming an in-flight ID replaces it.
 *   node scripts/backlog-vault/claims.ts list                 in-flight IDs, barrier flag and merge order
 *   node scripts/backlog-vault/claims.ts release <ID>         drop the claim (merged or parked)
 *   node scripts/backlog-vault/claims.ts touched <ID> [--file <p>…] [--base <ref>]
 *       at commit time: files touched (stdin, one a line, when no --file) that the claim doesn't cover, and, for
 *       a claim that isn't a barrier, any touched barrier path (one made after the claim, or covered only by a
 *       directory entry), the root package.json among them unless its change since the branch left --base
 *       (origin/stage when omitted; the branch below for a stacked item; their merge base with HEAD) is one added
 *       script (S224, {@link rootScriptChange}) that isn't a hook, read in the worktree the command runs in; exit 1
 *       if any, 2 for an empty --base. A hook is a script pnpm runs on its own, so it changes what every item installs
 *       or runs: an install hook ({@link INSTALL_HOOKS}), `pre<name>`/`post<name>` of a root script, or a script whose
 *       pre/post partner exists (S280; owner, 2026-11-30: "Hooks run alone (Recommended)")
 *   node scripts/backlog-vault/claims.ts review-edits [--file <p>…]
 *       a review's changed files (stdin when no --file): exit 1 if any is an in-flight item's note
 *   node scripts/backlog-vault/claims.ts findings [--findings <file>]   merge findings by class and file
 *   node scripts/backlog-vault/claims.ts questions [--pending <file>]   owner questions, most-blocking first,
 *       then `no question: <ID> is blocked` for each story or bug note in a `blocked/` folder that no
 *       question's `Blocks:` line names, with the local branches whose name holds its ID
 *
 *   node scripts/backlog-vault/claims.ts run start [--mode count --n <N> | --mode through|chain --target <ID>] --c <2|3>
 *       [--started N] [--resolved N] [--for <dur>] [--until <time>] [--usage <pct>] [--tz <IANA>] | run start --resume
 *   node scripts/backlog-vault/claims.ts run event <kind> [<ID>] [--pr <n>] [--path <p>] [--barrier] [--count <n>]
 *   node scripts/backlog-vault/claims.ts run event plan --items <ID>,<ID>…
 *   node scripts/backlog-vault/claims.ts run event review-score [<ID>] --review backlog|parity --score <0-10> --threshold <0-10> --reason "<text>"
 *   node scripts/backlog-vault/claims.ts run event review-start --review backlog|parity [--reason "<focus>"] [--base <sha>]
 *   node scripts/backlog-vault/claims.ts run event tripwire --kind red-stage|revert|escape --ref <run, pull request or issue> [--run <earlier run id>]
 *   node scripts/backlog-vault/claims.ts run event clean-verdict --verdict clean|not-clean --reason "<text>"
 *   node scripts/backlog-vault/claims.ts run event shadow <ID> --result <json>   (S226: scripts/verify.sh's shadow run logs it, verify-shadow.ts)
 *   node scripts/backlog-vault/claims.ts run event model-pick [<ID>] --task <kind> --model <m> --effort <e> --reason "<r>" [--clamped] [--escalated] [--trial]
 *   node scripts/backlog-vault/claims.ts run end <run id> [--abandoned] [--no-commit]
 *       the run journal, `runs/<run id>/run.json` (S158 AC 1; see {@link RunJournal}): `start` opens one (exit 1 naming
 *       the run when one is open), `--resume` keeps it and logs `run-resume`; `event` appends one event
 *       (`findings <ID> --count <n>`: the real findings one round of the item's pre-PR review found, which runs.ts
 *       sums onto its pull request; exit 1 on an unknown kind, a missing ID or flag, a flag its kind doesn't take, an ID that fails
 *       `ITEM_ID`, a `turn-cap` on an item that isn't a story, or any event while the run is interrupted:
 *       an `interrupted` with no later `run-resume`); `end` moves the journal to `runs/ended/<run id>.json`
 *       (exit 1 when no run, or another, is open), with `"abandoned": true` written into it for `--abandoned`; with
 *       `--no-commit` (scripts/audit.sh run, which commits them with its run entry) it prints the paths it changed, one
 *       a line, instead of committing them. `claim` appends its own `claim` or `claim-refused`
 *       event when a journal exists and it is not a `--dry-run`. A journal that doesn't parse exits 2.
 *       `review-score` and `review-start` are the review tracker's (run-backlog step 2, "Reviews inside a run"): the
 *       tracker's score for one review after a merge (the merged item's ID when there is one; a backlog pull request
 *       has none), and a review of that type starting in the run, with `base`, the `origin/stage` commit it starts from
 *       (`git fetch origin stage` first, unless `--base` names it), from which the ceiling counts again; runs.ts reads them back.
 *       `plan` (S221) names items the run plans to finish, each checked by `ITEM_ID`: logged at `run start` and again whenever the
 *       plan grows (a bug accepted mid-run), so runs.ts `runProgress` can tell what is still to come from what is finished.
 *       `tripwire` and `clean-verdict` (S224) decide whether the run is clean (runs.ts summarizeRun): a tripwire (stage
 *       went red, a merged pull request was reverted, an escape) makes it not clean whatever the run judge says, `--run`
 *       naming an earlier run when it was found after that run's entry was written; `clean-verdict` is the run judge's
 *       answer (`.claude/agents/run-judge.md`), logged before `audit.sh run`.
 *       Two more journal records are never `run event`'s (S281, {@link STAGE_CI_KINDS}): runs.ts `check-end` writes
 *       `stage-ci-start` as it starts reading `stage`'s CI runs (`gh api`, REST) and `stage-ci` with what the read gave
 *       (read, not read with the reason, or not settled), logging each red CI run as a `red-stage` tripwire between them;
 *       runs.ts summarizeRun reads only the newest of the two, so a start with no result after it (a `check-end` killed
 *       while it waited) records the run not clean. The owner, 2026-11-30, asked whether the end-of-run check should look
 *       at CI history itself: "Yes, check CI (Recommended)".
 *
 * `claim`, `release` and every journal write run under a lock, the directory `runs/claims.lock` (git-ignored) holding the holder's pid, so two
 * claims made at once can't both be admitted against an empty in-flight set. A command that can't take it
 * within 10 s exits 2 naming the holder's pid and whether that process is alive; a dead holder's lock is
 * the overseer's to remove (never broken automatically). Claims are written to a temp file and renamed,
 * so a crash never leaves a half-written claim; one that is unreadable anyway stops every command with
 * exit 2 and its name, rather than being skipped, since skipping it could admit a conflicting item. Every
 * command that takes an ID checks it against in-flight.ts's `ITEM_ID` before touching a file.
 *
 * Everything but the CLI's file and process calls is a pure exported function (claims.test.ts).
 */

import { spawnSync } from "node:child_process";
import {
	appendFileSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync,
} from "node:fs";
import {
	basename, dirname, join, resolve,
} from "node:path";
import { isRunDirectly } from "./run-directly.ts";
import { parseArgs } from "node:util";
import type { RunState } from "./backlog-dir.ts";
import {
	BETWEEN_RUNS, newJournalPath, oldStateWarnings, runState,
} from "./backlog-dir.ts";
import type { IssueCache } from "./github.ts";
import {
	cacheDir, designGate, findIssue, itemFromIssue, problemsFor, readCache, statusOf, trustedId,
} from "./github.ts";
import type { TextRecord } from "./text-records.ts";
import { fragmentsDir, readRecords } from "./text-records.ts";
import { withoutHookGit } from "./git-env.ts";
import { ITEM_ID } from "./in-flight.ts";
import { isTriage, TRIAGE_LABEL } from "./triage.ts";
import { parseShadowResult, type ShadowResult } from "./shadow-result.ts";
import type { RunLimits, RunMode } from "./run-limits.ts";
import {
	parseDuration, parseUntil, parseUsage, RUN_ITEM_KINDS, RUN_MODES, runModeOf, runStarted, startedLimitOf,
} from "./run-limits.ts";
import type {
	PickEffort, PickModel, PickTaskKind,
} from "./model-picker.ts";
import {
	PICK_EFFORTS, PICK_MODELS, PICK_TASK_KINDS, planReviewFlags,
} from "./model-picker.ts";
export {
	RUN_ITEM_KINDS, runStarted,
};

/** One in-flight item's claim, as stored in `claims/<ID>.json` in the current run folder (backlog-dir.ts runState). */
export interface Claim
{
	id: string;
	files: string[];
	symbols: string[];
	docLines: string[];
	barrier: boolean;
	mergeAfter: string[];
	claimedAt: string;
	/** The item's GitHub issue (S164): a story or bug claim resolves it through github.ts. */
	issue?: number;
}

/** What comparing a new claim with the in-flight ones found. `ok` is false on any conflict or barrier hold. */
export interface ClaimReport
{
	ok: boolean;
	conflicts: string[];
	barrier: string[];
	/** Hot files shared with an in-flight item: not a conflict, but that item merges first. */
	hot: { file: string;
		with: string }[];
	/** Ordinary files shared with an in-flight item: git merges these; reported so the overseer sees them. */
	shared: { file: string;
		with: string }[];
	mergeAfter: string[];
}

/**
 * The files almost every feature edits (S156 AC 12): sharing one fixes the merge order instead of blocking.
 * `pnpm-lock.yaml`: two items that each edit their package's package.json (no longer barriers) both rewrite it.
 * `vitest.config.ts` is keyed by the entry's own path, and so are a product package's build configs and the root
 * `package.json` (S224; {@link hotKeys}). The domain barrel left the list with S228: BT imports each domain module by
 * its own subpath export through one `./*` pattern in `packages/domain/package.json`, and the barrel is kept only for
 * the private Savant package (a new module needs no line in it), so a new module adds no line to any shared file and
 * nothing replaced it.
 */
export const HOT_FILES = ["functions/src/handlers/api.ts", "web/src/routes.tsx", "openapi/", "web/src/api/generated/", "vitest.config.ts", "pnpm-lock.yaml"];

/**
 * The root package.json: a hot file, not a barrier, while its change is one added script that isn't a hook
 * (S224 AC 3, S280; {@link rootScriptChange}).
 */
export const ROOT_PACKAGE_JSON = "package.json";

/**
 * The rule and agent files that, besides the reviewer paths, make an item run alone (S156 AC 12). `turbo.json`
 * (S224): the task graph every unit's `pnpm verify` runs, which `is_reviewer_path` doesn't list; S224's AC 1 names
 * it among the root configs that stay barriers ("Everything else stays as it is: the root configs (`eslint.config.js`,
 * `tsconfig.base.json`, `turbo.json` and the like)"). A workspace's own `turbo.json`, at any depth, extends that same
 * graph, so {@link isBarrierPath} counts one anywhere ({@link TURBO_JSON}).
 */
const BARRIER_FILES = ["CLAUDE.md", "docs/v3/LOOP.md", "turbo.json"];
const BARRIER_DIRS = [".claude/"];
/** A `turbo.json` at any depth: the root one or a workspace's, which extends the task graph (S224). */
const TURBO_JSON = /(^|\/)turbo\.json$/;

/**
 * A workspace package's own build configs at the package's root (`pnpm-workspace.yaml`'s `packages/<name>/`,
 * `functions/`, `web/`): its `package.json` and every `*.config.*` and `tsconfig*.json` there (vitest.config.ts,
 * vite.config.ts, vitest.workers.config.ts, tsconfig.json, tsconfig.sw.json, tsconfig.build.json …). Reviewer paths
 * that don't make an item a barrier. Rule 21 has nearly every code story raise its package's floors, so counting them
 * made most stories run alone (owner, 2026-11-22, asked whether such a story should still run alone as a barrier:
 * "Don't count them (Recommended)"); S224 widened the exception from vitest.config.ts, package.json and tsconfig.json
 * to every such config, after S151 ran alone for `web/vite.config.ts` and `web/tsconfig.sw.json`, files only `web`
 * builds with (S224 is one of the speed review's tooling stories the owner approved, 2026-11-28, asked "Should I create the
 * speed review's tooling stories T1–T7 in the backlog?": "Yes, all seven"). Running them beside other
 * items is safe because each item's worktree isolates the edit, the claims fix the merge order of a config two items
 * share (a hot file, {@link hotKeys}), and CI checks each pull request's merge result. `is_reviewer_path` itself
 * is unchanged, so the pre-PR review still re-reads them. The exception covers only the product units,
 * `packages/<name>/`, `functions/` and `web/`. Every other workspace unit stays a barrier by choice, since its configs change
 * how the tooling or the checks run for every item: `scripts/backlog-vault/` (the backlog tool) and `scripts/laws/` (the law
 * tests; S225 split them from one `scripts` unit), `tools/` and `e2e/` (a unit since S168, whose vitest.config.ts runs the
 * selector tests inside `pnpm verify`), with the rest of `scripts/` (review tooling). So do the root configs (`turbo.json`
 * among them, {@link BARRIER_FILES}) and any config nested below a package's root.
 */
const PACKAGE_OWN_CONFIG = /^(packages\/[^/]+|functions|web)\/(package\.json|tsconfig[a-z.]*\.json|[a-z.-]+\.config\.[a-z]+)$/;
/** The {@link PACKAGE_OWN_CONFIG} files that are hot, each keyed by its own path: all but package.json (pnpm-lock.yaml orders those). */
const PACKAGE_BUILD_CONFIG = /^(packages\/[^/]+|functions|web)\/(tsconfig[a-z.]*\.json|[a-z.-]+\.config\.[a-z]+)$/;

/**
 * A `/run-backlog` run's journal, `runs/<run id>/run.json` (S158 AC 1; owner, 2026-11-20, asked whether to write up
 * a definition of a run: "Yes"): the run's ID (`R<stamp>`, no `-`, so a ledger fragment's name can carry
 * it), how many items it starts (`n`), its concurrency (`c`), and what happened, in order. runs.ts
 * summarizes it, and `scripts/audit.sh run` turns it into a ledger entry when the run ends.
 */
export interface RunJournal
{
	id: string;
	/** Count run's N; omitted on target runs (`through`, `chain`), always present on count runs and pre-S313 journals. */
	n?: number;
	c: number;
	startedAt: string;
	events: RunEvent[];
	/** Set by `run end --abandoned` in the ended journal, so a re-recorded run stays abandoned (runs.ts). */
	abandoned?: boolean;
	/** Run mode (S313): `count` (default for pre-S313 journals), `through`, or `chain`. */
	mode?: RunMode;
	/** Target item ID for `through` and `chain` runs (S313), e.g. `"S264"` or `"B962"`. */
	target?: string;
	/** Optional run limits (S313 AC 4): at most one each of `started`, `resolved`, `for`, `until`, `usage`. */
	limits?: RunLimits;
}

/**
 * One journal event; `id` for an item's events, `pr` for `pr-open`, `path` for `conflict`, `barrier` on a barrier's
 * `item-start`, `count` on `findings`, `items` on `plan`, and `review` (with `score`, `threshold`, `due` and `reason` on a `review-score`) on the review tracker's events.
 */
export interface RunEvent
{
	kind: string;
	id?: string;
	pr?: number;
	path?: string;
	barrier?: boolean;
	/**
	 * A `findings` event's count: the real findings one round of the item's pre-PR review found, after the coordinator
	 * merged its reviewers' reports (runs.ts prePrFindingsByPr sums them onto the item's pull request).
	 */
	count?: number;
	/** A `plan` event's items (S221): the IDs the run plans to finish, in the order it will start them (runs.ts runProgress). */
	items?: string[];
	review?: TrackedReview;
	/** The tracker's 0–10 judgment of how much this review is needed now (`review-score`). */
	score?: number;
	/** The score at which the tracker judged this review due (`review-score`). */
	threshold?: number;
	/** `score >= threshold`, written once here so every reader agrees on it. */
	due?: boolean;
	/** The tracker's one-paragraph reason and focus brief, or the focus a `review-start` was given. */
	reason?: string;
	/** A `review-start`'s `origin/stage` commit: the ceiling's rule changes count from it (runs.ts reviewBase). */
	base?: string;
	/** A `tripwire`'s kind (S224, {@link TRIPWIRE_KINDS}). */
	tripwire?: Tripwire;
	/** A `tripwire`'s reference: the CI run, pull request or issue that shows it. */
	ref?: string;
	/** A `tripwire`'s earlier run, when it was found after that run's entry was written (runs.ts runRecordOf reads it back). */
	run?: string;
	/** A `clean-verdict`'s answer, the run judge's (`reason` holds its reason). */
	verdict?: "clean" | "not-clean";
	/**
	 * A `stage-ci` record's result (S281, written by runs.ts check-end): `read` when every `stage` CI run since the run started
	 * was read and had settled, `not-read` when it could not be read (`reason` says why: offline, unauthenticated, a non-2xx
	 * answer), `not-settled` when a run was still in progress, or the head commit's run never appeared, at the wait's limit.
	 */
	ci?: "read" | "not-read" | "not-settled";
	/** A `stage-ci` record's count of the `stage` CI runs it read (S281). */
	runsRead?: number;
	/** A `shadow` event's result (S226): one finishing gate's precise and full runs, and whether they disagreed. */
	shadow?: ShadowResult;
	/** A `model-pick` event's task kind (S314 AC 4). */
	task?: PickTaskKind;
	/** A `model-pick` event's effective model (after clamping or matched trial, S314 ACs 2, 4, 6). */
	model?: PickModel;
	/** A `model-pick` event's effort level (S314 AC 4). */
	effort?: PickEffort;
	/** True when `model-pick` was raised to its floor by `modelFloor` (S314 AC 2). */
	clamped?: boolean;
	/** True when `model-pick` escalated to the next tier via `nextTier` (S314 AC 3). */
	escalated?: boolean;
	/** True when `model-pick` ran a matched trial on an alternative model (S314 AC 6). */
	trial?: boolean;
	at: string;
}

// RUN_ITEM_KINDS is defined in run-limits.ts and re-exported above (ADR-025).
/**
 * The run events `run event` takes, which name no item. `run-resume`, `claim` and `claim-refused` are written only by `run start --resume` and `claim`.
 * `plan` (S221) carries `items` instead of an ID: it names several, and naming one is no item event, so it never sets an item's state.
 */
export const RUN_KINDS = ["gate-open", "gate-close", "interrupted", "plan", "tripwire", "clean-verdict"];
/**
 * What makes a run not clean whatever the run judge says (S224 AC 10): `stage` went red during the run (a CI run on
 * `stage` failed), a pull request the run merged was reverted, or a defect in something it merged was found on staging
 * or in production (an escape).
 */
export const TRIPWIRE_KINDS = ["red-stage", "revert", "escape"] as const;
export type Tripwire = typeof TRIPWIRE_KINDS[number];
/**
 * The journal records of a run's end check reading `stage`'s CI (S281): `stage-ci-start` as runs.ts `check-end` starts
 * reading, `stage-ci` with the result ({@link RunEvent.ci}). Only `check-end` writes them, never `run event` (whose
 * unknown-kind refusal keeps them out), so a hand-written record can't make an unread history look read.
 */
export const STAGE_CI_KINDS = ["stage-ci-start", "stage-ci"];
/**
 * The review tracker's events (run-backlog step 2, "Reviews inside a run"; owner, 2026-11-24: "a super light agent
 * simply tracks how important each review type is over the lifetime of the run"). The ID is optional: a score
 * follows a merge, and a backlog pull request that merged names no item.
 */
export const RUN_REVIEW_KINDS = ["review-score", "review-start"];
/** The two reviews the tracker scores; a design intake is not one (it stays due as review-debt.sh says, in a run or not). */
export const TRACKED_REVIEWS = ["backlog", "parity"] as const;
export type TrackedReview = typeof TRACKED_REVIEWS[number];
/**
 * Model picker events (S314 AC 4): optional item ID (mid-run or end-of-run reviews/mergers have none),
 * and deliberately NOT in `RUN_ITEM_KINDS`, so logging one never adds an item to `planned`, never changes
 * item states in `runItemStates` / `summarizeRun` `setAside`, and never bypasses `runCapRefusal`.
 */
export const RUN_MODEL_KINDS = ["model-pick"];

/** A refused journal command: the CLI prints it and exits 1. */
export class RunError extends Error
{
	override name = "RunError";
}

/** The open run's journal for the product checkout `root` (backlog-dir.ts runState), or undefined when no run is open. */
export function runJournalPath(root: string): string | undefined
{
	return runState(root).journal;
}

/** The `R<stamp>` run ID for a start time: `2026-11-21T10:15:00.000Z` → `R20261121T101500Z`. */
export function runIdFor(at: string): string
{
	return `R${at.replace(/\.\d+Z$/, "Z").replace(/[-:]/g, "")}`;
}

/** The event `run event <kind>` would append, or a {@link RunError} saying what is wrong with the input. */
export function makeRunEvent(kind: string, input: { id?: string;
	pr?: string;
	path?: string;
	barrier?: boolean;
	count?: string;
	items?: string;
	review?: string;
	score?: string;
	threshold?: string;
	reason?: string;
	base?: string;
	tripwire?: string;
	ref?: string;
	run?: string;
	verdict?: string;
	result?: string;
	task?: string;
	model?: string;
	effort?: string;
	clamped?: boolean;
	escalated?: boolean;
	trial?: boolean; }, at: string): RunEvent
{
	const item = RUN_ITEM_KINDS.includes(kind);
	const tracker = RUN_REVIEW_KINDS.includes(kind);
	const modelPick = RUN_MODEL_KINDS.includes(kind);
	if (!item && !tracker && !modelPick && !RUN_KINDS.includes(kind))
	{
		throw new RunError(`unknown event kind '${kind}' (item: ${RUN_ITEM_KINDS.join(", ")}; run: ${RUN_KINDS.join(", ")}; review tracker: ${RUN_REVIEW_KINDS.join(", ")}; model picker: ${RUN_MODEL_KINDS.join(", ")})`);
	}
	if (item && !input.id)
	{
		throw new RunError(`${kind} needs an item ID`);
	}
	if (!item && !tracker && !modelPick && input.id)
	{
		throw new RunError(`${kind} is a run event and takes no ID`);
	}
	// A model-pick's flags belong to model-pick alone (S314 AC 4).
	if (!modelPick && ([input.task, input.model, input.effort].some((v) => v !== undefined) || input.clamped || input.escalated || input.trial))
	{
		throw new RunError(`${kind} takes no --task, --model, --effort, --clamped, --escalated or --trial (only model-pick does)`);
	}
	if (modelPick)
	{
		return modelPickEvent(input, at);
	}
	// Only a shadow event carries a gate's result (S226), and it needs one, a record shadow-result.ts reads, for its own item.
	if (kind !== "shadow" && input.result !== undefined)
	{
		throw new RunError(`${kind} takes no --result (only shadow does)`);
	}
	if (kind === "shadow")
	{
		return shadowEvent(input, at);
	}
	// Only a plan names items: on any other kind the list would be dropped silently.
	if (kind !== "plan" && input.items !== undefined)
	{
		throw new RunError(`${kind} takes no --items (only plan does)`);
	}
	// A tripwire's and a verdict's flags belong to them alone (S224).
	if (kind !== "tripwire" && [input.tripwire, input.ref, input.run].some((v) => v !== undefined))
	{
		throw new RunError(`${kind} takes no --kind, --ref or --run (only tripwire does)`);
	}
	if (kind !== "clean-verdict" && input.verdict !== undefined)
	{
		throw new RunError(`${kind} takes no --verdict (only clean-verdict does)`);
	}
	if (kind === "tripwire" || kind === "clean-verdict")
	{
		return judgedEvent(kind, input, at);
	}
	// The tracker's flags belong to its events alone, and are checked before the others so the message names them.
	if (!tracker && [input.review, input.score, input.threshold, input.reason, input.base].some((v) => v !== undefined))
	{
		throw new RunError(`${kind} takes no --review, --score, --threshold, --reason or --base (only ${RUN_REVIEW_KINDS.join(" and ")} do)`);
	}
	if (tracker)
	{
		return trackerEvent(kind, input, at);
	}
	if (kind === "plan")
	{
		return planEvent(input, at);
	}
	if (input.id && !ITEM_ID.test(input.id))
	{
		throw new RunError(`not an item ID: '${input.id}' (S<N>, B<N>, F<N> or V<N>)`);
	}
	// A turn cap hit on a story is a drift event (review-debt.sh reports it); a bug's never is (CLAUDE.md).
	if (kind === "turn-cap" && !/^S\d+$/.test(input.id ?? ""))
	{
		throw new RunError(`turn-cap is logged for a story only (a bug's turn cap is never drift), not '${input.id}'`);
	}
	if (kind === "pr-open" && !/^[1-9][0-9]*$/.test(input.pr ?? ""))
	{
		throw new RunError("pr-open needs --pr <n>");
	}
	if (kind === "conflict" && !input.path)
	{
		throw new RunError("conflict needs --path <p>");
	}
	// A count of findings is a whole number; 0 is a round that found nothing, still worth recording.
	if (kind === "findings" && !/^(0|[1-9][0-9]*)$/.test(input.count ?? ""))
	{
		throw new RunError("findings needs --count <n>, the pre-PR review round's real findings (0 or more)");
	}
	// A flag on a kind that doesn't take it would be dropped silently, so it is refused.
	const stray = input.pr !== undefined && kind !== "pr-open" ? "--pr"
		: input.path !== undefined && kind !== "conflict" ? "--path"
			: input.barrier && kind !== "item-start" ? "--barrier"
				: input.count !== undefined && kind !== "findings" ? "--count" : undefined;
	if (stray)
	{
		throw new RunError(`${kind} takes no ${stray}`);
	}
	return {
		kind,
		...(input.id ? {
			id: input.id,
		} : {}),
		...(kind === "pr-open" ? {
			pr: Number(input.pr),
		} : {}),
		...(input.path ? {
			path: input.path,
		} : {}),
		...(input.barrier ? {
			barrier: true,
		} : {}),
		...(kind === "findings" ? {
			count: Number(input.count),
		} : {}),
		at,
	};
}

/**
 * A `model-pick` event (S314 AC 4): logs the picker's chosen (or clamped/escalated/trial) model and effort for a task,
 * with an optional item ID (mid-run or end-of-run reviews/mergers have no single item ID). Rejects stray flags from
 * other event kinds so nothing is silently dropped.
 */
function modelPickEvent(input: Parameters<typeof makeRunEvent>[1], at: string): RunEvent
{
	if (input.id !== undefined && !ITEM_ID.test(input.id))
	{
		throw new RunError(`not an item ID: '${input.id}' (S<N>, B<N>, F<N> or V<N>)`);
	}
	const allowed = new Set(["id", "task", "model", "effort", "reason", "clamped", "escalated", "trial"]);
	const stray = Object.entries(input).filter(([k, v]) => !allowed.has(k) && v !== undefined && v !== false);
	if (stray.length > 0)
	{
		throw new RunError(`model-pick takes no --${stray.map(([k]) => (k === "tripwire" ? "kind" : k)).join(", --")}`);
	}
	if (!(PICK_TASK_KINDS as readonly string[]).includes(input.task ?? ""))
	{
		throw new RunError(`model-pick needs --task <kind> (${PICK_TASK_KINDS.join("|")})`);
	}
	if (!(PICK_MODELS as readonly string[]).includes(input.model ?? ""))
	{
		throw new RunError(`model-pick needs --model ${PICK_MODELS.join("|")}`);
	}
	if (!(PICK_EFFORTS as readonly string[]).includes(input.effort ?? ""))
	{
		throw new RunError(`model-pick needs --effort ${PICK_EFFORTS.join("|")}`);
	}
	if (!input.reason?.trim())
	{
		throw new RunError("model-pick needs --reason, the picker's one-sentence reason");
	}
	return {
		kind: "model-pick",
		...(input.id !== undefined ? {
			id: input.id,
		} : {}),
		task: input.task as PickTaskKind,
		model: input.model as PickModel,
		effort: input.effort as PickEffort,
		reason: input.reason.trim(),
		...(input.clamped ? {
			clamped: true,
		} : {}),
		...(input.escalated ? {
			escalated: true,
		} : {}),
		...(input.trial ? {
			trial: true,
		} : {}),
		at,
	};
}

/**
 * A `shadow` event (S226): the finishing gate's shadow result `--result` holds (JSON, a {@link ShadowResult} for this
 * item), or a {@link RunError}. It takes no other flag.
 */
function shadowEvent(input: Parameters<typeof makeRunEvent>[1], at: string): RunEvent
{
	if (!ITEM_ID.test(input.id ?? ""))
	{
		throw new RunError(`not an item ID: '${input.id}' (S<N>, B<N>, F<N> or V<N>)`);
	}
	const others = Object.entries(input).filter(([k, v]) => k !== "id" && k !== "result" && v !== undefined && v !== false);
	if (others.length > 0)
	{
		throw new RunError(`shadow takes only --result (not --${others.map(([k]) => k).join(", --")})`);
	}
	let shadow: ShadowResult | undefined;
	try
	{
		shadow = parseShadowResult(JSON.parse(input.result ?? ""));
	}
	catch
	{
		shadow = undefined;
	}
	if (!shadow || shadow.item !== input.id)
	{
		throw new RunError(`shadow needs --result <json>, a shadow gate's result for ${input.id} (verify-shadow.ts writes it)`);
	}
	return {
		kind: "shadow",
		id: input.id,
		shadow,
		at,
	};
}

/**
 * A `plan` event (S221): the items `--items` names, comma- or space-separated, each an item ID ({@link ITEM_ID}), repeats
 * dropped in the order given, or a {@link RunError}. It takes no other flag.
 */
function planEvent(input: Parameters<typeof makeRunEvent>[1], at: string): RunEvent
{
	const items = [...new Set((input.items ?? "").split(/[\s,]+/).filter(Boolean))];
	if (items.length === 0)
	{
		throw new RunError("plan needs --items <ID>,<ID>…, the items the run plans to finish");
	}
	const wrong = items.filter((i) => !ITEM_ID.test(i));
	if (wrong.length > 0)
	{
		throw new RunError(`not an item ID: ${wrong.map((w) => `'${w}'`).join(", ")} (S<N>, B<N>, F<N> or V<N>)`);
	}
	if (input.pr !== undefined || input.path !== undefined || input.barrier || input.count !== undefined)
	{
		throw new RunError("plan takes no --pr, --path, --barrier or --count");
	}
	return {
		kind: "plan",
		items,
		at,
	};
}

/**
 * A `tripwire` or `clean-verdict` event (S224 ACs 10–11), or a {@link RunError}: a tripwire needs `--kind` (one of
 * {@link TRIPWIRE_KINDS}) and `--ref` (one line, no `|`, `(` or `)`), and `--run` only as an earlier run's ID; a verdict needs `--verdict clean|not-clean`
 * and `--reason`. Neither takes any other flag.
 */
function judgedEvent(kind: string, input: Parameters<typeof makeRunEvent>[1], at: string): RunEvent
{
	if ([input.pr, input.path, input.count, input.review, input.score, input.threshold, input.base].some((v) => v !== undefined) || input.barrier)
	{
		throw new RunError(`${kind} takes no --pr, --path, --barrier, --count, --review, --score, --threshold or --base`);
	}
	if (kind === "tripwire")
	{
		if (!(TRIPWIRE_KINDS as readonly string[]).includes(input.tripwire ?? ""))
		{
			throw new RunError(`tripwire needs --kind ${TRIPWIRE_KINDS.join("|")}`);
		}
		if (!input.ref?.trim())
		{
			throw new RunError("tripwire needs --ref <run, pull request or issue>, what shows it");
		}
		// The ref lands in a table row of the run entry, and ledger.ts reads "(for R<stamp>)" there as an earlier run's
		// tripwire: a line break or `|` would break the row, a parenthesis could name a run the event doesn't.
		if (/[\r\n|()]/.test(input.ref))
		{
			throw new RunError("tripwire --ref is one line with no |, ( or ): a run ID, #<pull request>, or a URL");
		}
		if (input.run !== undefined && !/^R\d{8}T\d{6}Z$/.test(input.run))
		{
			throw new RunError(`tripwire --run takes a run ID (R<stamp>), not '${input.run}'`);
		}
		if (input.reason !== undefined)
		{
			throw new RunError("tripwire takes no --reason");
		}
		return {
			kind,
			tripwire: input.tripwire as Tripwire,
			ref: input.ref.trim(),
			...(input.run ? {
				run: input.run,
			} : {}),
			at,
		};
	}
	if (input.verdict !== "clean" && input.verdict !== "not-clean")
	{
		throw new RunError("clean-verdict needs --verdict clean|not-clean, the run judge's answer");
	}
	if (!input.reason?.trim())
	{
		throw new RunError("clean-verdict needs --reason, the run judge's reason");
	}
	return {
		kind,
		verdict: input.verdict,
		reason: input.reason.trim(),
		at,
	};
}

/** A `review-score` or `review-start` event (see {@link RUN_REVIEW_KINDS}), or a {@link RunError}. */
function trackerEvent(kind: string, input: Parameters<typeof makeRunEvent>[1], at: string): RunEvent
{
	if (input.id && !ITEM_ID.test(input.id))
	{
		throw new RunError(`not an item ID: '${input.id}' (S<N>, B<N>, F<N> or V<N>)`);
	}
	if (!(TRACKED_REVIEWS as readonly string[]).includes(input.review ?? ""))
	{
		throw new RunError(`${kind} needs --review ${TRACKED_REVIEWS.join("|")}`);
	}
	if (input.pr !== undefined || input.path !== undefined || input.barrier || input.count !== undefined)
	{
		throw new RunError(`${kind} takes no --pr, --path, --barrier or --count`);
	}
	const review = input.review as TrackedReview;
	if (kind === "review-start")
	{
		if (input.score !== undefined || input.threshold !== undefined)
		{
			throw new RunError("review-start takes no --score or --threshold (log the tracker's decision as review-score)");
		}
		// The CLI fills it from origin/stage; a start with no base would let the ceiling count from nowhere.
		if (!/^[0-9a-f]{7,40}$/.test(input.base ?? ""))
		{
			throw new RunError(`review-start needs its base, a commit sha (got '${input.base ?? ""}')`);
		}
		return {
			kind,
			...(input.id ? {
				id: input.id,
			} : {}),
			review,
			...(input.reason ? {
				reason: input.reason,
			} : {}),
			base: input.base!,
			at,
		};
	}
	if (input.base !== undefined)
	{
		throw new RunError("review-score takes no --base (only review-start records one)");
	}
	// 0–10 whole numbers, as the tracker's agent definition asks for: a score outside it would be read as anything.
	const scale = (v: string | undefined) => (/^(?:[0-9]|10)$/.test(v ?? "") ? Number(v) : undefined);
	const score = scale(input.score);
	const threshold = scale(input.threshold);
	if (score === undefined || threshold === undefined)
	{
		throw new RunError("review-score needs --score and --threshold, each a whole number from 0 to 10");
	}
	if (!input.reason?.trim())
	{
		throw new RunError("review-score needs --reason, the tracker's reason and focus brief");
	}
	return {
		kind,
		...(input.id ? {
			id: input.id,
		} : {}),
		review,
		score,
		threshold,
		due: score >= threshold,
		reason: input.reason.trim(),
		at,
	};
}

/** The open run's journal, or undefined when no run is open. A journal that doesn't parse throws {@link ClaimsError} (exit 2), never a refusal's exit 1. */
export function readRunJournal(root: string): RunJournal | undefined
{
	const path = runJournalPath(root);
	if (path === undefined)
	{
		return undefined;
	}
	try
	{
		return JSON.parse(readFileSync(path, "utf8")) as RunJournal;
	}
	catch (e)
	{
		throw new ClaimsError(`${path} is not a run journal: ${(e as Error).message}`);
	}
}

/** Whether the run is interrupted: its newest `interrupted` has no later `run-resume` (run-backlog step 6). */
export function isInterrupted(journal: RunJournal): boolean
{
	const last = [...journal.events].reverse().find((e) => e.kind === "interrupted" || e.kind === "run-resume");
	return last?.kind === "interrupted";
}

/**
 * Why `id` may not start in this run, or undefined when it may (S308 AC 1, S313 AC 4): a count run stops at `n`
 * (or `--started`, whichever is smaller), and a target run (`through` or `chain`) stops when `--started` is set
 * and reached (run-backlog step 3, "Stop at target or limits"). Once {@link runStarted} reaches the effective started-items
 * limit ({@link startedLimitOf}), a new item is refused; an item with any item event in this run already (started,
 * parked, resumed, carried over from an earlier run) is still accepted, and so is one holding a claim in the run's
 * folder when `claimed` says so (`claim` passes it: a carried-over item's claim moved in at `run start`; `run event
 * item-start` doesn't, since a claim made before the run reached the cap doesn't make its item started). `claim` and
 * `run event item-start` ask it before anything is written, so a refusal changes no file.
 */
export function runCapRefusal(journal: RunJournal, id: string, claimed = false): string | undefined
{
	const limit = startedLimitOf(journal);
	if (limit === undefined)
	{
		return undefined;
	}
	const started = runStarted(journal);
	if (started.length < limit)
	{
		return undefined;
	}
	const inRun = journal.events.some((e) => e.id === id && RUN_ITEM_KINDS.includes(e.kind) && e.kind !== "shadow");
	if (inRun || claimed)
	{
		return undefined;
	}
	const source = journal.limits?.started !== undefined && journal.limits.started === limit
		? `run start --started ${limit}`
		: `run start --n ${limit}`;
	return `run ${journal.id} has started ${started.length} of ${limit} items (${source}), so ${id} is not started: `
		+ "nothing was written. The in-flight items finish and merge, then the run ends (run-backlog step 3)";
}

/**
 * Write the journal through a temp file and a rename, so a crash never leaves half a journal. Hold the claims lock. `path`
 * is the open run's journal unless given (a run starting writes its own: backlog-dir.ts newJournalPath); runs.ts
 * `check-end` (S281) writes its CI records to the journal it was given.
 */
export function writeRunJournal(root: string, journal: RunJournal, path?: string): void
{
	writeJournalFile(path ?? runJournalPath(root) ?? newJournalPath(runState(root), journal.id), journal);
}

/** {@link writeRunJournal} to the file `path`. */
export function writeJournalFile(path: string, journal: RunJournal): void
{
	mkdirSync(dirname(path), {
		recursive: true,
	});
	const tmp = join(dirname(path), `.${basename(path)}.${process.pid}.tmp`);
	writeFileSync(tmp, `${JSON.stringify(journal, null, "\t")}\n`);
	renameSync(tmp, path);
}

/** Append `event` to the open run's journal; false (nothing written) when no run is open. Hold the claims lock. */
export function appendRunEvent(root: string, event: RunEvent): boolean
{
	const journal = readRunJournal(root);
	if (!journal)
	{
		return false;
	}
	journal.events.push(event);
	writeRunJournal(root, journal);
	return true;
}

/** The claims folder for the product checkout `root`: the current run folder's claims/ (backlog-dir.ts runState). */
function claimsDir(root: string): string
{
	return runState(root).claims;
}

/**
 * Whether two path entries meet: equal, or one is a directory entry (trailing `/`) the other lies under.
 * A file entry never covers anything but itself.
 */
export function pathsOverlap(a: string, b: string): boolean
{
	return a === b || (a.endsWith("/") && b.startsWith(a)) || (b.endsWith("/") && a.startsWith(b));
}

/**
 * The hot files a claim entry reaches, by their {@link HOT_FILES} name, except those keyed by the entry's
 * own path, so two items' different packages don't collide while two that change one file merge in claim order (the
 * earlier claim merges first): `vitest.config.ts` at any depth, a product package's root build configs
 * (`*.config.*` and `tsconfig*.json` at `packages/<name>/`, `functions/` or `web/`, S224 AC 2), and the root
 * `package.json`, which is no barrier while its change is one added script that isn't a hook (S224 AC 3, S280). Each item's worktree isolates
 * the edit and CI checks each pull request's merge result, so sharing one orders the merge instead of holding the item.
 * A directory entry that merely contains such a file isn't counted: a worker names the config it changes.
 */
export function hotKeys(entry: string): string[]
{
	const keys: string[] = [];
	for (const hot of HOT_FILES)
	{
		if (hot === "vitest.config.ts")
		{
			if (entry === hot || entry.endsWith(`/${hot}`))
			{
				keys.push(entry);
			}
		}
		else if (pathsOverlap(entry, hot))
		{
			keys.push(hot);
		}
	}
	if ((PACKAGE_BUILD_CONFIG.test(entry) || entry === ROOT_PACKAGE_JSON) && !keys.includes(entry))
	{
		keys.push(entry);
	}
	return keys;
}

/**
 * Whether a claimed or touched path makes its item a barrier (runs alone): `CLAUDE.md`, `docs/v3/LOOP.md`, a `turbo.json` at any depth,
 * anything under `.claude/`, or a reviewer path other than a workspace package's own package.json or build config
 * (`*.config.*`, `tsconfig*.json` at its root; {@link PACKAGE_OWN_CONFIG}) and the root `package.json`. The root
 * package.json is a hot file at claim time; at commit time `claims.ts touched` reports it as a barrier path unless its
 * change is one added script that isn't a hook ({@link rootScriptChange}). `isReviewer` is plan-review.py's `is_reviewer_path` for that
 * path (graders are excepted there, not here: one implementation, ADR-025), so the pre-PR review still re-reads every
 * one of them. A directory entry is a barrier when it reaches a barrier file, e.g. `docs/v3/` contains LOOP.md.
 */
export function isBarrierPath(path: string, isReviewer: boolean): boolean
{
	const excepted = PACKAGE_OWN_CONFIG.test(path) || path === ROOT_PACKAGE_JSON;
	return (isReviewer && !excepted) || TURBO_JSON.test(path) || BARRIER_FILES.some((f) => pathsOverlap(path, f)) || BARRIER_DIRS.some((d) => pathsOverlap(path, d));
}

/**
 * The scripts `pnpm install` runs on its own (S280), as pnpm 9's scripts page lists them (`https://pnpm.io/9.x/scripts`,
 * read 2026-11-30; the root pins pnpm 9): `preinstall`, `install`, `postinstall`, `preprepare`, `prepare` and
 * `postprepare` in every project, and `pnpm:devPreinstall` in the root project only. Publish-only names (`prepublish`,
 * `prepublishOnly`, `prepack` …) are not here: no item publishes. {@link rootScriptChange} reports any of these added.
 */
export const INSTALL_HOOKS: readonly string[] = ["preinstall", "install", "postinstall", "preprepare", "prepare", "postprepare", "pnpm:devPreinstall"];

/**
 * Why one added root script is a hook (S280), or undefined when it isn't: an install hook ({@link INSTALL_HOOKS}), a run
 * hook (`pre<name>` or `post<name>` where `<name>` is a script in `scripts`, which holds the added one too: pnpm's
 * `enablePrePostScripts`, default true, runs `prelint` before every `pnpm lint`), or a `<name>` whose `pre<name>` or
 * `post<name>` already exists (adding it wakes a hook that never ran). `preview` with no `view` script is no hook.
 */
function hookReason(name: string, scripts: Record<string, unknown>): string | undefined
{
	if (INSTALL_HOOKS.includes(name))
	{
		return `an install hook added (${name}): pnpm install runs it in every item`;
	}
	const target = /^(?:pre|post)(.+)$/.exec(name)?.[1];
	if (target !== undefined && Object.hasOwn(scripts, target))
	{
		return `a run hook added (${name}): pnpm runs it with every pnpm ${target}`;
	}
	const partner = [`pre${name}`, `post${name}`].find((p) => Object.hasOwn(scripts, p));
	return partner === undefined ? undefined : `a script added (${name}) whose hook ${partner} already exists: pnpm ${name} now runs it`;
}

/**
 * Commit time (S224 AC 3): why a change to the root `package.json` makes its item a barrier, or undefined when it
 * doesn't. `before` is the file where the branch left `--base` (its merge base with `origin/stage`, or with the branch
 * below for a stacked item, so a script that branch added isn't counted as this item's, nor one another item merged
 * since), `after` the file in the worktree `touched` runs in, committed and uncommitted changes alike; undefined for
 * either means the file is missing there. It passes only when the change is exactly one new entry under `"scripts"` and
 * nothing else: the parsed objects differ only by that key, and the text only by its line (and a comma added to the line
 * above it), so an existing script changed or removed, a second script, a dependency, `engines`,
 * `packageManager`, `pnpm` settings, any other key, or a reformat is reported. No change at all passes. One added script is
 * safe beside other items: the worktree isolates the edit, two items' scripts merge in claim order (the root package.json is
 * a hot file), and CI checks each pull request's merge result; anything else changes what every item installs or runs.
 *
 * Unless the added script is a hook (S280; owner, 2026-11-30, asked whether a story adding an install or run hook should
 * still run beside others: "Hooks run alone (Recommended)"), which pnpm runs on its own and so also changes what every
 * item installs or runs: an install hook (`postinstall`, `prepare` and the rest of {@link INSTALL_HOOKS}), a run hook
 * (`pre<name>` or `post<name>` of a script the root has, such as `prelint`), or a script whose `pre`/`post` partner
 * already exists. That one is reported, naming the script ({@link hookReason}); any other added name passes as before.
 */
export function rootScriptChange(before: string | undefined, after: string | undefined): string | undefined
{
	if (before === after)
	{
		return undefined;
	}
	if (before === undefined || after === undefined)
	{
		return before === undefined ? "the root package.json is new or unreadable at the base" : "the root package.json was removed";
	}
	let b: Record<string, unknown>;
	let a: Record<string, unknown>;
	try
	{
		b = JSON.parse(before) as Record<string, unknown>;
		a = JSON.parse(after) as Record<string, unknown>;
	}
	catch
	{
		return "the root package.json does not parse";
	}
	const scripts = (o: Record<string, unknown>) => (o["scripts"] && typeof o["scripts"] === "object" ? o["scripts"] as Record<string, unknown> : {});
	// Own keys only: `in` would see Object.prototype's, so an added script named `toString` read as no script added.
	const added = Object.keys(scripts(a)).filter((k) => !Object.hasOwn(scripts(b), k));
	const changed = Object.keys(scripts(b)).filter((k) => JSON.stringify(scripts(a)[k]) !== JSON.stringify(scripts(b)[k]));
	if (changed.length > 0)
	{
		return `an existing script changed or was removed (${changed.join(", ")})`;
	}
	if (added.length !== 1)
	{
		return added.length === 0 ? "a change other than one added script" : `${added.length} scripts added (${added.join(", ")}), not one`;
	}
	const rest = (o: Record<string, unknown>) => JSON.stringify({
		...o,
		scripts: undefined,
	});
	if (rest(a) !== rest(b))
	{
		return "a key besides \"scripts\" changed";
	}
	const hook = hookReason(added[0] ?? "", scripts(a));
	if (hook)
	{
		return hook;
	}
	// The text: the same lines but the added one, and at most the line above it gaining a comma (a reformat fails here).
	const bl = before.split("\n");
	const al = after.split("\n");
	let p = 0;
	while (p < bl.length && p < al.length && bl[p] === al[p])
	{
		p++;
	}
	let s = 0;
	while (s < bl.length - p && s < al.length - p && bl[bl.length - 1 - s] === al[al.length - 1 - s])
	{
		s++;
	}
	const midB = bl.slice(p, bl.length - s);
	const midA = al.slice(p, al.length - s);
	const key = JSON.stringify(added[0]);
	const entry = (line: string | undefined) => line !== undefined && line.trimStart().startsWith(key) && line.trimStart().slice(key.length).trimStart().startsWith(":");
	const oneLine = midB.length === 0 && midA.length === 1 && entry(midA[0]);
	const withComma = midB.length === 1 && midA.length === 2 && midA[0] === `${midB[0]},` && entry(midA[1]);
	return oneLine || withComma ? undefined : "the root package.json was reformatted beyond the one added script's line";
}

/**
 * plan-review.py's `is_reviewer_path` for each path, in order, from one `python3` call. Its lists are
 * never copied here (ADR-025), so a change to what the reviewer always re-reads changes the barrier too.
 * The environment is built from scratch, with `PYTHONDONTWRITEBYTECODE=1` so importing the module never
 * rewrites its tracked `__pycache__`. The paths go on standard input, not as an argument: Linux caps one
 * argument at 128 KiB (`MAX_ARG_STRLEN`), which a large directory scope's file list passes (E2BIG, #886).
 */
export function reviewerFlags(paths: string[]): boolean[]
{
	return planReviewFlags("is_reviewer_path", paths);
}

/** A doc line's comparison key: whitespace collapsed, so a re-wrapped claim still matches. */
export function docLineKey(line: string): string
{
	return line.trim().replace(/\s+/g, " ");
}

/**
 * The claim entries as stored: an entry naming a directory on disk without its trailing `/` gets one,
 * so it covers what is under it ({@link pathsOverlap}).
 */
export function normalizeEntries(root: string, files: string[]): string[]
{
	return files.map((f) => !f.endsWith("/") && existsSync(join(root, f)) && statSync(join(root, f)).isDirectory() ? `${f}/` : f);
}

/** The files git tracks under a directory entry, repository-relative. */
function trackedUnder(root: string, dir: string): string[]
{
	const run = spawnSync("git", ["-C", root, "ls-files", "-z", "--", dir], {
		encoding: "utf8",
		maxBuffer: 64 * 1024 * 1024,
	});
	return run.status === 0 ? run.stdout.split("\0").filter(Boolean) : [];
}

/**
 * Barrier flags for claim entries (already {@link normalizeEntries normalized}), from one {@link reviewerFlags}
 * call for every path: a file entry is flagged when it is a barrier path ({@link isBarrierPath}), and a
 * directory entry when it is one itself or any file git tracks under it is. `functions/` holds
 * `functions/src/scripts/` and is flagged; `packages/domain/` and `web/`, whose only reviewer paths are their own
 * package.json and root build configs, are not (S224).
 */
export function claimBarrierFlags(root: string, files: string[]): boolean[]
{
	const groups = files.map((f) => f.endsWith("/") ? [f, ...trackedUnder(root, f)] : [f]);
	const flags = reviewerFlags(groups.flat());
	let i = 0;
	return groups.map((g) =>
	{
		const mine = flags.slice(i, i + g.length);
		i += g.length;
		return mine.some((flag, j) => isBarrierPath(g[j] ?? "", flag));
	});
}

/**
 * Build a claim from a worker's lists; `flags` is {@link claimBarrierFlags} of `files`, in order (a file's
 * `is_reviewer_path` flag also works: {@link isBarrierPath} decides either way).
 */
export function makeClaim(id: string, input: { files?: string[];
	symbols?: string[];
	docLines?: string[] }, flags: boolean[], now = new Date()): Claim
{
	if (!ITEM_ID.test(id))
	{
		throw new ClaimsError(`not an item ID: ${id}`);
	}
	const files = [...new Set(input.files ?? [])];
	return {
		id,
		files,
		symbols: [...new Set(input.symbols ?? [])],
		docLines: [...new Set((input.docLines ?? []).map(docLineKey))],
		barrier: files.some((f, i) => isBarrierPath(f, flags[i] ?? false)),
		mergeAfter: [],
		claimedAt: now.toISOString(),
	};
}

/**
 * Compare a new claim with the in-flight ones (its own earlier claim, if any, excluded). A shared new
 * symbol or doc line is a conflict (two items would write two implementations or two versions of one
 * rule). A barrier holds either way: a barrier item starts only with nothing in flight, and nothing starts
 * while one is in flight. A shared hot file only orders the merge: the earlier claim merges first.
 */
export function compareClaim(claim: Claim, inFlight: Claim[]): ClaimReport
{
	const others = inFlight.filter((c) => c.id !== claim.id);
	const report: ClaimReport = {
		ok: true,
		conflicts: [],
		barrier: [],
		hot: [],
		shared: [],
		mergeAfter: [],
	};
	if (claim.barrier && others.length > 0)
	{
		report.barrier.push(`${claim.id} is a barrier item and must run alone; in flight: ${others.map((c) => c.id).join(", ")}`);
	}
	for (const other of others)
	{
		if (other.barrier)
		{
			report.barrier.push(`${other.id} is a barrier item in flight; nothing new starts until it merges`);
		}
		for (const symbol of claim.symbols.filter((s) => other.symbols.includes(s)))
		{
			report.conflicts.push(`symbol ${symbol}: also added by ${other.id}`);
		}
		const theirs = new Set(other.docLines.map(docLineKey));
		for (const line of claim.docLines.filter((l) => theirs.has(docLineKey(l))))
		{
			report.conflicts.push(`doc line "${line}": also rewritten by ${other.id}`);
		}
		const theirHot = new Set(other.files.flatMap(hotKeys));
		const hot = [...new Set(claim.files.flatMap(hotKeys).filter((k) => theirHot.has(k)))];
		for (const file of hot)
		{
			report.hot.push({
				file,
				with: other.id,
			});
		}
		if (hot.length > 0)
		{
			report.mergeAfter.push(other.id);
		}
		for (const mine of claim.files)
		{
			const meet = other.files.find((t) => pathsOverlap(mine, t));
			if (meet && hotKeys(mine).length === 0)
			{
				report.shared.push({
					file: mine,
					with: other.id,
				});
			}
		}
	}
	report.ok = report.conflicts.length === 0 && report.barrier.length === 0;
	return report;
}

/**
 * The item's own records, which only it writes and so never need claiming: its grader, its changelog
 * fragment and its ledger fragments (named for its ID, S156 ACs 5–6), its text records among them
 * since S164 retired the notes. A fragment's path is `docs/v3/audit/…` in a tree from before S294's cut and
 * `audit/…` in the backlog checkout since, so both forms count.
 */
export function isOwnRecord(id: string, path: string): boolean
{
	const own = [
		new RegExp(`^scripts/verify-${id}\\.sh$`),
		new RegExp(`^changelog\\.d/${id}\\.md$`),
		new RegExp(`^(?:docs/v3/)?audit/[0-9-]+/[^/]*-${id}-[a-z-]+\\.md$`),
	];
	return own.some((re) => re.test(path));
}

/** Commit time: touched files the claim doesn't cover (its own records excepted), for the overseer to look at. */
export function outsideClaim(claim: Claim, touched: string[]): string[]
{
	return touched.filter((t) => t !== "" && !isOwnRecord(claim.id, t) && !claim.files.some((f) => pathsOverlap(f, t)));
}

/**
 * Commit time: touched files that would have made a claim that isn't a barrier one (`flags` is
 * {@link reviewerFlags} of `touched`): a reviewer or barrier path created after the claim, or covered only by
 * a directory entry. A barrier claim already runs alone, so it has none.
 */
export function barrierTouches(claim: Claim, touched: string[], flags: boolean[]): string[]
{
	return claim.barrier ? [] : touched.filter((t, i) => t !== "" && isBarrierPath(t, flags[i] ?? false));
}

/**
 * S156 AC 13: a review running beside in-flight items edits only notes of items not in flight. Returns
 * the changed paths that are an in-flight item's story or bug note. A text record's path is `docs/v3/audit/…`
 * before S294's cut and, in the backlog checkout's diff the review pipes in since, `audit/…`.
 */
export function reviewEditsToInFlight(changed: string[], inFlightIds: string[]): string[]
{
	const ids = new Set(inFlightIds);
	return changed.filter((p) =>
	{
		// A story's note before S164, or since then a text record (create, edit) of its text.
		const m = /^docs\/v3\/backlog\/(?:stories|bugs)\/[a-z]+\/([A-Z]+[0-9]+)\.md$/.exec(p)
			?? /^(?:docs\/v3\/)?audit\/[0-9-]+\/[^/]*-([A-Z]+[0-9]+)-(?:create|edit)\.md$/.exec(p);
		return m !== null && ids.has(m[1] ?? "");
	});
}

/** One line of a run's `findings.md`. */
export interface Finding
{
	item: string;
	checklistClass: string;
	file: string;
	line?: number;
	text: string;
}

/** Findings that share a checklist class and file: one fix when more than one item has them. */
export interface FindingGroup
{
	checklistClass: string;
	file: string;
	items: string[];
	findings: Finding[];
	/** Shared by two or more items: becomes its own fix item (S156 AC 14). */
	shared: boolean;
}

/** Parse a run's `findings.md`; lines that aren't `- <ID> | <class> | <path>[:<line>] | <text>` are ignored (headings, notes). */
export function parseFindings(text: string): Finding[]
{
	const out: Finding[] = [];
	for (const raw of text.split("\n"))
	{
		const m = /^\s*[-*]\s+([A-Z]+[0-9]+)\s*\|\s*([^|]+?)\s*\|\s*([^|\s]+?)(?::([0-9]+))?\s*\|\s*(.+?)\s*$/.exec(raw);
		if (!m || !ITEM_ID.test(m[1] ?? ""))
		{
			continue;
		}
		const finding: Finding = {
			item: m[1] ?? "",
			checklistClass: (m[2] ?? "").toLowerCase(),
			file: m[3] ?? "",
			text: m[5] ?? "",
		};
		if (m[4] !== undefined)
		{
			finding.line = Number(m[4]);
		}
		out.push(finding);
	}
	return out;
}

/** Group findings by checklist class and file (line numbers aside), shared groups first, then in first-seen order. */
export function mergeFindings(findings: Finding[]): FindingGroup[]
{
	const groups = new Map<string, FindingGroup>();
	for (const f of findings)
	{
		const key = `${f.checklistClass}\u0000${f.file}`;
		const group = groups.get(key) ?? {
			checklistClass: f.checklistClass,
			file: f.file,
			items: [],
			findings: [],
			shared: false,
		};
		group.findings.push(f);
		if (!group.items.includes(f.item))
		{
			group.items.push(f.item);
		}
		group.shared = group.items.length > 1;
		groups.set(key, group);
	}
	const all = [...groups.values()];
	return [...all.filter((g) => g.shared), ...all.filter((g) => !g.shared)];
}

/** One `##` section of `pending/needs-input.md` and the items its `Blocks:` line names. */
export interface Question
{
	heading: string;
	blocks: string[];
	body: string;
}

/** Split the pending file into its `##` questions; a section with no `Blocks:` line blocks nothing. */
export function parseQuestions(text: string): Question[]
{
	const out: Question[] = [];
	for (const section of text.split(/^(?=## )/m).filter((s) => s.startsWith("## ")))
	{
		const heading = (section.split("\n")[0] ?? "").slice(3).trim();
		const line = /^Blocks:\s*(.*)$/m.exec(section);
		const blocks = line ? [...new Set((line[1] ?? "").split(/[\s,]+/).filter((id) => ITEM_ID.test(id)))] : [];
		out.push({
			heading,
			blocks,
			body: section.trimEnd(),
		});
	}
	return out;
}

/** Most-blocking first (S156 AC 14); equal counts keep the file's order. */
export function orderQuestions(questions: Question[]): Question[]
{
	return questions.map((q, i) => ({
		q,
		i,
	})).sort((a, b) => b.q.blocks.length - a.q.blocks.length || a.i - b.i).map(({ q }) => q);
}

/**
 * The blocked items no question names, by ID. `/pending` writes a question for each before it asks anything,
 * so the owner never learns by chance that something is stuck (owner, 2026-11-20: "I want to stop finding out
 * things are blocked by chance. Pending should never show as empty as long as something is blocked.").
 */
export function uncoveredBlocked(blocked: string[], questions: Question[]): string[]
{
	const named = new Set(questions.flatMap((q) => q.blocks));
	return [...new Set(blocked)].filter((id) => !named.has(id)).sort((a, b) => a.localeCompare(b, "en", {
		numeric: true,
	}));
}

/** The issue cache for `root` (github.ts), or a {@link ClaimsError} saying to run `pnpm backlog:sync`. */
function cacheOf(root: string): IssueCache
{
	const dir = cacheDir(root);
	const cache = readCache(dir);
	if (!cache)
	{
		throw new ClaimsError(`no issue cache in ${dir}: run pnpm backlog:sync`);
	}
	return cache;
}

/** The IDs of the open stories and bugs whose issues are labelled `status:blocked` (S164: GitHub owns state), from the issue cache. */
export function blockedItems(root: string): string[]
{
	const cache = cacheOf(root);
	return cache.issues.filter((i) => i.state === "open" && statusOf(i) === "blocked")
		.map((i) => trustedId(i, cache.trusted)).filter((id): id is string => id !== undefined);
}

/**
 * Whether a story or bug may be claimed, from GitHub state alone (S164): its trusted issue must exist,
 * be open and be labelled `status:todo` or `status:doing`, never `triage`, and a UI story's design
 * stories must be done (github.ts designGate; S165). Returns its issue number, or why not. A fix
 * item (`F<n>`) or a vault item (`V<n>`) has no issue and is always claimable. An item the backlog
 * skipped (github.ts itemsFromCache: a broken fields block, two issues carrying one ID) is refused,
 * quoting its problem; `records` are the text records its text is read from.
 */
export function claimable(cache: IssueCache, id: string, records: TextRecord[] = []): { issue?: number;
	error?: string }
{
	if (!/^[SB]/.test(id))
	{
		return {};
	}
	const problems = problemsFor(cache, records, id);
	if (problems.length > 0)
	{
		return {
			error: `${id} is skipped by the backlog, so it can't be claimed: ${problems.join("; ")}`,
		};
	}
	const issue = findIssue(cache, id);
	if (!issue)
	{
		// S165: an issue someone else filed carries no ID until the owner accepts it (triage.ts).
		const outside = /^B[1-9][0-9]*$/.test(id) ? cache.issues.find((i) => i.number === Number(id.slice(1)) && isTriage(i, cache.trusted)) : undefined;
		return {
			error: outside
				? `${id}: issue #${outside.number} is a triage issue someone else filed; nothing is built from one until the owner accepts it (a priority and a Source)`
				: `no trusted issue carries ${id} (pnpm backlog:sync, then try again)`,
		};
	}
	// An outside bug accepted in place (its create record exists) may still carry the triage label it
	// had before; only an unaccepted one is refused.
	const accepted = records.some((r) => r.kind === "create" && r.id.toLowerCase() === id.toLowerCase());
	if (issue.labels.some((l) => l.name === TRIAGE_LABEL) && !accepted)
	{
		return {
			error: `${id} (#${issue.number}) is labelled ${TRIAGE_LABEL}: nothing is built from it until the owner accepts it and the label comes off`,
		};
	}
	const status = statusOf(issue);
	if (issue.state !== "open" || (status !== "todo" && status !== "doing"))
	{
		return {
			error: `${id} (#${issue.number}) is ${issue.state === "open" ? `labelled status:${status}` : "closed"}: only an open item labelled status:todo or status:doing can be claimed`,
		};
	}
	// S165: law L9's design clause, moved here and to the live check by the owner's "GitHub owns state (Recommended)".
	const design = designGate(cache, id, itemFromIssue(issue, cache.trusted, records)?.design ?? []);
	if (design.length > 0)
	{
		return {
			error: design.join("; "),
		};
	}
	return {
		issue: issue.number,
	};
}

/**
 * The local branches whose name holds `id` as a whole ID (`story/S133-redraw` for S133, never S1330), so a
 * blocked item's question can say where its stranded work is (S107, S123, S129 and S133 sat ratified on
 * unpushed branches for a day).
 */
export function branchesNaming(branches: string[], id: string): string[]
{
	const whole = new RegExp(`(^|[^A-Za-z0-9])${id}($|[^0-9])`);
	return branches.filter((b) => whole.test(b));
}

/** A claim file that can't be read as a claim: every command stops on it rather than skip it. */
export class ClaimsError extends Error
{
}

/** Throw unless `id` is an item ID ({@link ITEM_ID}), so it is safe as a file name. */
function checkId(id: string): void
{
	if (!ITEM_ID.test(id))
	{
		throw new ClaimsError(`not an item ID: '${id}' (S<N>, B<N>, F<N> or V<N>)`);
	}
}

/**
 * Every in-flight claim for the product checkout `root` (the current run folder's claims/), by ID. A missing claims folder means nothing is in flight. A file that
 * isn't a claim throws {@link ClaimsError} naming it (an interrupted write, a hand edit).
 */
export function readClaims(root: string): Claim[]
{
	let names: string[];
	try
	{
		names = readdirSync(claimsDir(root));
	}
	catch
	{
		return [];
	}
	return names.filter((n) => n.endsWith(".json")).sort().map((n) =>
	{
		const path = join(claimsDir(root), n);
		let claim: Claim;
		try
		{
			claim = JSON.parse(readFileSync(path, "utf8")) as Claim;
		}
		catch (e)
		{
			throw new ClaimsError(`${path} is not a valid claim (${(e as Error).message}): fix it, or delete it and claim again`);
		}
		if (typeof claim?.id !== "string" || !Array.isArray(claim.files) || !Array.isArray(claim.symbols) || !Array.isArray(claim.docLines))
		{
			throw new ClaimsError(`${path} is not a valid claim (missing id, files, symbols or docLines): fix it, or delete it and claim again`);
		}
		return claim;
	});
}

/** Write (or replace) one claim's file: to a temp file first, then renamed into place, so it is never half-written. */
export function writeClaim(root: string, claim: Claim): void
{
	checkId(claim.id);
	mkdirSync(claimsDir(root), {
		recursive: true,
	});
	// Not ending in .json, so readClaims and in-flight.ts never read it.
	const tmp = join(claimsDir(root), `.${claim.id}.json.${process.pid}.tmp`);
	writeFileSync(tmp, `${JSON.stringify(claim, null, "\t")}\n`);
	renameSync(tmp, join(claimsDir(root), `${claim.id}.json`));
}

/** Drop one claim (its item merged or parked). */
export function removeClaim(root: string, id: string): void
{
	checkId(id);
	rmSync(join(claimsDir(root), `${id}.json`), {
		force: true,
	});
}

/**
 * The lock `claim` and `release` hold: a directory, so taking it is one atomic mkdir. It sits in the runs folder,
 * above every run's own (backlog-dir.ts runState), so a run starting or ending never moves it.
 */
export function lockDir(root: string): string
{
	return runState(root).lock;
}

/**
 * Run `fn` holding the claims lock. Waits up to `waitMs` for another holder; then throws
 * {@link ClaimsError} naming the holder's pid and whether it is still alive. A lock is never broken
 * automatically: a dead holder's is the overseer's to remove.
 */
export function withClaimsLock<T>(root: string, fn: () => T, waitMs = 10_000): T
{
	return withRunsLock(runState(root).runs, fn, waitMs);
}

/**
 * The run events at which a run pushes (S295 AC 3): an item parked, a pull request merged, a review starting, the run
 * interrupted. With `run start`, `run start --resume` and `run end` they are the run's checkpoints: a container lost
 * mid-run loses what happened since the last checkpoint's push (the commits made since then were local).
 */
export const CHECKPOINT_KINDS = ["park", "merged", "review-start", "interrupted"];

/**
 * How long a run-state commit or push waits for the commit lock (S295): short, since a checkpoint runs commit.ts twice
 * and a caller's own time limit (a Bash call's two minutes) must not kill it mid-rebase, leaving a dead holder's lock.
 * Waiting longer gains nothing: the commit is never fatal, and the next event or checkpoint commits what is left.
 */
export const RUN_STATE_LOCK_WAIT_MS = 20_000;

/**
 * Commits `paths` (folders name everything under them, deletions included; one missing from disk is left out) to the
 * backlog repository through `pnpm backlog:commit --no-push` (commit.ts), when `state` is committed; otherwise does
 * nothing (no backlog checkout: the state is the container's own). Call it after the claims lock is released: the
 * commit helper takes its own lock, which a writer pushing over the network may hold for a while, and the claims lock
 * must never wait on it. The journal and claims are written as a rename of a finished temporary file (the backlog's
 * .gitignore keeps the temporary files out, from S295's carry-over on), so those are whole when committed; but a folder
 * commit also takes what agents write there with plain writes (findings.md, a report), which a commit can catch half
 * written, and the next event's commit then takes the rest. A sequence another command is half through (a run ending)
 * is finished by that command's own commit. A failure is printed, never thrown: the state is written either way, and
 * the message names the command that commits it.
 */
export function commitRunState(state: RunState, paths: string[], message: string): void
{
	if (!state.committed)
	{
		return;
	}
	const named = paths.filter((p) => existsSync(p));
	if (named.length === 0)
	{
		return;
	}
	backlogCommit(state, ["--message", message, "--no-push", "--", ...named], `committing the run state (${named.join(", ")})`);
}

/**
 * Pushes every backlog commit waiting (`pnpm backlog:commit` with no paths), when `state` is committed: a checkpoint.
 * Call it after the claims lock is released, since a push may wait on the network. A failure is printed, never thrown.
 */
export function pushRunState(state: RunState): void
{
	if (state.committed)
	{
		backlogCommit(state, [], "pushing the run state");
	}
}

/**
 * Runs this folder's commit.ts with `args` and a {@link RUN_STATE_LOCK_WAIT_MS} wait for the commit lock, printing its
 * lines to stderr (stdout is the command's own answer). The child gets `BT_BACKLOG_DIR` as the backlog checkout
 * `state` was read from (absolute), so a relative one can't resolve to another folder from the child's directory.
 */
function backlogCommit(state: RunState, args: string[], what: string): void
{
	// BT_RUN_STATE_LOCK_WAIT_MS is a test seam (milliseconds), so a test can see the wait is short without waiting 20 s.
	const wait = /^[0-9]+$/.test(process.env.BT_RUN_STATE_LOCK_WAIT_MS ?? "") ? process.env.BT_RUN_STATE_LOCK_WAIT_MS! : String(RUN_STATE_LOCK_WAIT_MS);
	const r = spawnSync(process.execPath, [join(import.meta.dirname, "commit.ts"), "--lock-wait", wait, ...args], {
		encoding: "utf8",
		env: {
			...process.env,
			BT_BACKLOG_DIR: dirname(state.runs),
		},
	});
	const out = `${r.stdout ?? ""}${r.stderr ?? ""}`.trim();
	if (r.status !== 0)
	{
		console.error(`claims.ts: ${what} failed, so it waits in the backlog checkout (the state itself is written): ${out}`
			+ "\nclaims.ts: pnpm backlog:commit --message \"<what>\" -- <the paths above> commits it; pnpm backlog:commit with no paths pushes what is committed");
	}
	else if (out !== "")
	{
		console.error(out);
	}
}

/**
 * Moves every claim file in `from` into `to` (S295): `run start` takes the claims made outside any run into the run's
 * folder, and `run end` puts any still held back, so the in-flight set is always one folder. Returns whether any moved.
 */
function moveClaims(from: string, to: string): boolean
{
	let names: string[];
	try
	{
		names = readdirSync(from).filter((n) => n.endsWith(".json"));
	}
	catch
	{
		return false;
	}
	if (names.length === 0)
	{
		return false;
	}
	mkdirSync(to, {
		recursive: true,
	});
	names.forEach((n) => renameSync(join(from, n), join(to, n)));
	return true;
}

/**
 * While a run is open, takes any claim left in runs/between/claims/ into the run's folder (S295): `run start` writes the
 * journal before it moves them, and `run end` moves a run's claims out before its journal, so a command interrupted
 * between the two leaves them where this finds them, and the next claims command under the lock repairs it. Returns
 * the between-runs folder when it moved any (its deletions to commit).
 */
function settleClaims(state: RunState): string | undefined
{
	if (!state.committed || state.journal === undefined)
	{
		return undefined;
	}
	const between = join(state.runs, BETWEEN_RUNS);
	return moveClaims(join(between, "claims"), state.claims) ? between : undefined;
}

/**
 * The files under `path` (in the backlog checkout) git doesn't hold as committed: changed, new or deleted, read from
 * the repository's state (`git status --porcelain`), with git's hook variables a hook set dropped (git-env.ts, the
 * one list, S308) so the question goes to the backlog checkout. A folder that doesn't exist holds none.
 */
function uncommittedIn(path: string): string[]
{
	if (!existsSync(path))
	{
		return [];
	}
	const r = spawnSync("git", ["-C", path, "status", "--porcelain", "--untracked-files=all", "--", "."], {
		encoding: "utf8",
		env: withoutHookGit(process.env) as NodeJS.ProcessEnv,
	});
	if (r.status !== 0)
	{
		throw new RunError(`could not ask git whether ${path} is committed: ${(r.stderr ?? "").trim()}`);
	}
	return r.stdout.split("\n").filter(Boolean).map((line) => line.slice(3));
}

/** The file name of the rule changes waiting for the next rules pull request (backlog-dir.ts RunState.rulesPending). */
const RULES_PENDING = "rules-pending.md";

/**
 * Moves the rule changes waiting for the next rules pull request (`rules-pending.md`) from `from` to `to` (S295): they
 * belong across runs, so `run start` takes them into the run's folder and `run end` puts them back in runs/between/.
 * Text already at `to` (written there while the other copy existed) is kept, `from`'s appended after it.
 */
function moveRulesPending(from: string, to: string): void
{
	if (!existsSync(from))
	{
		return;
	}
	mkdirSync(dirname(to), {
		recursive: true,
	});
	if (existsSync(to))
	{
		// A target without a final newline would run its last line into the first appended one.
		const held = readFileSync(to, "utf8");
		appendFileSync(to, `${held === "" || held.endsWith("\n") ? "" : "\n"}${readFileSync(from, "utf8")}`);
		rmSync(from);
	}
	else
	{
		renameSync(from, to);
	}
}

/** A commit a command stages under the claims lock and makes after releasing it ({@link commitRunState}). */
interface StagedCommit
{
	state: RunState;
	paths: string[];
	message: string;
}

/** Makes each staged commit, in order (after the claims lock is released). */
function commitStaged(staged: StagedCommit[]): void
{
	staged.forEach((c) => commitRunState(c.state, c.paths, c.message));
}

/** {@link withClaimsLock} for the runs folder `runs` itself (runs.ts `check-end`, given `--run-dir`). */
export function withRunsLock<T>(runs: string, fn: () => T, waitMs = 10_000): T
{
	mkdirSync(runs, {
		recursive: true,
	});
	return withDirLock(join(runs, "claims.lock"), fn, {
		waitMs,
	});
}

/** How {@link withDirLock} waits and what its refusal names. */
export interface DirLockOptions
{
	/** How long to wait for another holder (default 10 s). */
	waitMs?: number;
	/**
	 * The command that takes this lock, named in a refusal (the commit helper's `pnpm backlog:commit`). Without one the
	 * refusal reads as it always did (claims.ts's lock is taken by claims.ts and, through withClaimsLock, runs.ts).
	 */
	tool?: string;
	/**
	 * Refuse at once, without waiting, when the holder's pid is no longer running: a holder interrupted by Ctrl-C (which
	 * skips Node's `finally`) leaves its lock behind, and waiting for it only delays the same refusal. The commit
	 * helper (commit.ts) sets it; claims.ts keeps waiting, as before.
	 */
	failWhenHolderDead?: boolean;
}

/**
 * Run `fn` holding the lock directory `lock` (its parent must exist): taking it is one atomic mkdir, so it works on
 * every platform without `flock` (missing on macOS). {@link withClaimsLock} and the backlog commit helper (commit.ts,
 * S293) both lock this way. Waits up to `opts.waitMs`, then throws {@link ClaimsError} naming the holder and the
 * `opts.tool` that takes this lock; never broken automatically.
 */
export function withDirLock<T>(lock: string, fn: () => T, opts: DirLockOptions = {}): T
{
	const deadline = Date.now() + (opts.waitMs ?? 10_000);
	for (;;)
	{
		try
		{
			mkdirSync(lock);
			break;
		}
		catch (e)
		{
			if ((e as NodeJS.ErrnoException).code !== "EEXIST")
			{
				throw e;
			}
			const held = lockHolder(lock);
			if (Date.now() >= deadline || (opts.failWhenHolderDead === true && held.alive === false))
			{
				throw new ClaimsError(lockHeldMessage(lock, held, opts.tool));
			}
			Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 100);
		}
	}
	try
	{
		writeFileSync(join(lock, "pid"), `${process.pid}\n`);
		return fn();
	}
	finally
	{
		rmSync(lock, {
			recursive: true,
			force: true,
		});
	}
}

/** A lock's holder: its pid, and whether it still runs (undefined with no pid written yet). */
function lockHolder(lock: string): { pid: number;
	alive: boolean | undefined }
{
	let pid = Number.NaN;
	try
	{
		pid = Number(readFileSync(join(lock, "pid"), "utf8").trim());
	}
	catch
	{
		// A holder that died between mkdir and writing its pid leaves none.
	}
	if (!Number.isInteger(pid) || pid <= 0)
	{
		return {
			pid,
			alive: undefined,
		};
	}
	let alive = true;
	try
	{
		process.kill(pid, 0);
	}
	catch (e)
	{
		alive = (e as NodeJS.ErrnoException).code === "EPERM";
	}
	return {
		pid,
		alive,
	};
}

function lockHeldMessage(lock: string, held: { pid: number;
	alive: boolean | undefined }, tool: string | undefined): string
{
	if (held.alive === undefined)
	{
		return `${lock} is held by an unknown process (no pid in it); if no ${tool ?? "claims.ts"} is running, remove it (rm -r ${lock})`;
	}
	return held.alive
		? `${lock} is held by pid ${held.pid}, which is still running; try again when it finishes`
		: `${lock} is held by pid ${held.pid}, which is no longer running; remove it (rm -r ${lock}) and ${tool === undefined ? "try again" : `run ${tool} again`}`;
}

function formatReport(claim: Claim, report: ClaimReport): string
{
	const lines = [`claim ${claim.id}: ${report.ok ? "admitted" : "held"}${claim.barrier ? " (barrier item: runs alone)" : ""}`];
	lines.push(...report.conflicts.map((c) => `conflict: ${c}`));
	lines.push(...report.barrier.map((b) => `barrier: ${b}`));
	lines.push(...report.hot.map((h) => `hot file ${h.file}: shared with ${h.with}, which merges first`));
	lines.push(...report.shared.map((s) => `shared file ${s.file}: also claimed by ${s.with}`));
	return lines.join("\n");
}

/**
 * `touched`'s root package.json check (S224 AC 3): {@link rootScriptChange} of the file where this branch left `base`
 * (`git merge-base <base> HEAD`, as `story_own_diff` reads its base as `base..HEAD`) and the file in the worktree the
 * command runs in (its working directory's top level), or why neither could be read. Never `base`'s tip: once another
 * item that added a script merges to `origin/stage`, its script would read as this item's removal. Never the `--root`
 * checkout, whose package.json is the main checkout's. `base` is never empty (`touched` refuses one, so
 * `git show :package.json`, the index, can't stand in for it).
 */
function rootPackageProblem(base: string): string | undefined
{
	const git = (...args: string[]) => spawnSync("git", args, {
		encoding: "utf8",
	});
	const top = git("rev-parse", "--show-toplevel");
	if (top.status !== 0)
	{
		return "touched runs outside a git worktree, so the root package.json can't be compared";
	}
	const dir = top.stdout.trim();
	const sha = git("-C", dir, "rev-parse", "--verify", "--quiet", `${base}^{commit}`);
	if (sha.status !== 0)
	{
		return `--base ${base} is not a commit here`;
	}
	const fork = git("-C", dir, "merge-base", sha.stdout.trim(), "HEAD");
	if (fork.status !== 0)
	{
		return `--base ${base} shares no history with HEAD`;
	}
	const shown = git("-C", dir, "show", `${fork.stdout.trim()}:${ROOT_PACKAGE_JSON}`);
	const path = join(dir, ROOT_PACKAGE_JSON);
	return rootScriptChange(shown.status === 0 ? shown.stdout : undefined, existsSync(path) ? readFileSync(path, "utf8") : undefined);
}

/**
 * `origin/stage` after a fetch, the commit a review starting now reviews (run-backlog step 2): the main checkout's
 * HEAD may lag behind what has merged. A failed fetch or read is a {@link RunError} naming `--base`.
 */
function fetchedStage(root: string): string
{
	const git = (...args: string[]) => spawnSync("git", ["-C", root, ...args], {
		encoding: "utf8",
	});
	const sha = git("fetch", "-q", "origin", "stage").status === 0 ? git("rev-parse", "origin/stage").stdout.trim() : "";
	if (!/^[0-9a-f]{40}$/.test(sha))
	{
		throw new RunError("review-start: could not fetch origin/stage; pass --base <sha>");
	}
	return sha;
}

/** Extract at most one value for a limit flag, refusing duplicates (S313 AC 4). */
function singleLimit(vals: string[] | undefined, flag: string): string | undefined
{
	if (!vals || vals.length === 0)
	{
		return undefined;
	}
	if (vals.length > 1)
	{
		throw new RunError(`at most one ${flag} limit may be given`);
	}
	return vals[0];
}

/** Parse optional limit flags for `run start` (S313 AC 4), returning `undefined` when no limits are given. */
function parseRunLimits(values: { started?: string[];
	resolved?: string[];
	for?: string[];
	until?: string[];
	usage?: string[];
	tz?: string }, at: string): RunLimits | undefined
{
	const limits: RunLimits = {};
	const started = singleLimit(values.started, "--started");
	if (started !== undefined)
	{
		if (!/^[1-9][0-9]*$/.test(started))
		{
			throw new RunError(`--started needs a positive whole number, not '${started}'`);
		}
		limits.started = Number(started);
	}
	const resolved = singleLimit(values.resolved, "--resolved");
	if (resolved !== undefined)
	{
		if (!/^[1-9][0-9]*$/.test(resolved))
		{
			throw new RunError(`--resolved needs a positive whole number, not '${resolved}'`);
		}
		limits.resolved = Number(resolved);
	}
	const forRaw = singleLimit(values.for, "--for");
	if (forRaw !== undefined)
	{
		try
		{
			limits.forMs = parseDuration(forRaw);
			limits.forRaw = forRaw.trim();
		}
		catch (e)
		{
			throw new RunError((e as Error).message);
		}
	}
	const untilRaw = singleLimit(values.until, "--until");
	if (untilRaw !== undefined)
	{
		try
		{
			limits.until = parseUntil(untilRaw, at, values.tz);
		}
		catch (e)
		{
			throw new RunError((e as Error).message);
		}
	}
	const usageRaw = singleLimit(values.usage, "--usage");
	if (usageRaw !== undefined)
	{
		try
		{
			limits.usagePct = parseUsage(usageRaw);
		}
		catch (e)
		{
			throw new RunError((e as Error).message);
		}
	}
	return Object.keys(limits).length > 0 ? limits : undefined;
}

/** `run start`, `run event` and `run end`, under the claims lock; throws {@link RunError} on refused input. */
function runCommand(root: string, sub: string, rest: string[], staged: StagedCommit[], values: { n?: string;
	c?: string;
	mode?: string;
	target?: string;
	started?: string[];
	resolved?: string[];
	for?: string[];
	until?: string[];
	usage?: string[];
	tz?: string;
	resume?: boolean;
	pr?: string;
	path?: string;
	barrier?: boolean;
	count?: string;
	items?: string;
	abandoned?: boolean;
	review?: string;
	score?: string;
	threshold?: string;
	reason?: string;
	base?: string;
	kind?: string;
	ref?: string;
	run?: string;
	verdict?: string;
	result?: string;
	"no-commit"?: boolean;
	task?: string;
	model?: string;
	effort?: string;
	clamped?: boolean;
	escalated?: boolean;
	trial?: boolean; }): RunOutcome
{
	const at = new Date().toISOString();
	const open = readRunJournal(root);
	const settledFolder = settleClaims(runState(root));
	const settled = settledFolder === undefined ? [] : [settledFolder];
	// What the command changed is committed (S295 AC 3): the current run folder, and pending/ at a checkpoint.
	const commit = (state: RunState, message: string, paths: string[]) => staged.push({
		state,
		paths: [...paths, ...settled],
		message: `run ${message}`,
	});
	if (sub === "start" && values.resume)
	{
		const hasStartFlags = values.n !== undefined || values.c !== undefined || values.mode !== undefined || values.target !== undefined
			|| values.tz !== undefined || (values.started?.length ?? 0) > 0 || (values.resolved?.length ?? 0) > 0
			|| (values.for?.length ?? 0) > 0 || (values.until?.length ?? 0) > 0 || (values.usage?.length ?? 0) > 0;
		if (hasStartFlags)
		{
			throw new RunError("run start --resume takes no --n, --c, --mode, --target or limit flags: the journal's stand");
		}
		if (!open)
		{
			throw new RunError("run start --resume: no run is open (no run.json in the runs folder)");
		}
		appendRunEvent(root, {
			kind: "run-resume",
			at,
		});
		const state = runState(root);
		commit(state, `${open.id}: resume`, [state.folder, state.pending]);
		const mode = runModeOf(open);
		const detail = mode === "count" ? `mode ${mode}, n ${open.n}, c ${open.c}` : `mode ${mode}, target ${open.target}, c ${open.c}`;
		console.log(`run ${open.id} resumed (${detail})`);
		return {
			code: 0,
			push: true,
		};
	}
	if (sub === "start")
	{
		if (open)
		{
			throw new RunError(`run ${open.id} is already open (started ${open.startedAt}): resume it (run start --resume) or record it (scripts/audit.sh run [--abandoned])`);
		}
		const modeRaw = values.mode ?? "count";
		if (!(RUN_MODES as readonly string[]).includes(modeRaw))
		{
			throw new RunError(`unknown --mode '${modeRaw}' (expected ${RUN_MODES.join("|")})`);
		}
		const mode = modeRaw as RunMode;
		// C is 2 or 3 (run-backlog step 3, **Concurrency**; runs.ts concurrency prints one of them).
		if (!/^[23]$/.test(values.c ?? ""))
		{
			throw new RunError("run start needs --c <C>, 2 or 3");
		}
		const c = Number(values.c);
		let n: number | undefined;
		let target: string | undefined;
		if (mode === "count")
		{
			if (values.target !== undefined)
			{
				throw new RunError("count run takes no --target (use --mode through or --mode chain)");
			}
			if (!/^[1-9][0-9]*$/.test(values.n ?? ""))
			{
				throw new RunError("run start needs --n <N>, a positive whole number, and --c <C>, 2 or 3");
			}
			n = Number(values.n);
		}
		else
		{
			if (values.n !== undefined)
			{
				throw new RunError(`${mode} run takes no --n (use --started <N> for a started-items limit)`);
			}
			if (!/^[SB][1-9][0-9]*$/i.test(values.target ?? ""))
			{
				throw new RunError(`${mode} run needs --target <ID>, a story or bug ID (e.g. S264 or B962)`);
			}
			target = values.target!.toUpperCase();
		}
		const limits = parseRunLimits(values, at);
		const journal: RunJournal = {
			id: runIdFor(at),
			mode,
			...(n !== undefined ? {
				n,
			} : {}),
			...(target !== undefined ? {
				target,
			} : {}),
			c,
			...(limits !== undefined ? {
				limits,
			} : {}),
			startedAt: at,
			events: [],
		};
		const before = runState(root);
		const path = newJournalPath(before, journal.id);
		// The claims made outside any run (runs/between/claims/) join the run, so its in-flight set is one folder.
		const between = join(before.runs, BETWEEN_RUNS);
		// The journal first: a start interrupted before the move leaves the claims for settleClaims to take in.
		writeJournalFile(path, journal);
		if (before.committed)
		{
			moveClaims(join(between, "claims"), join(dirname(path), "claims"));
			// The rule changes waiting for the next rules pull request outlive a run (run-backlog step 0 keeps them): the run
			// takes them in, and its end puts them back.
			moveRulesPending(join(between, RULES_PENDING), join(dirname(path), RULES_PENDING));
		}
		commit(before, `${journal.id}: start`, [dirname(path), between, before.pending]);
		const detail = mode === "count" ? `mode ${mode}, n ${n}, c ${c}` : `mode ${mode}, target ${target}, c ${c}`;
		console.log(`run ${journal.id} started (${detail})`);
		return {
			code: 0,
			push: true,
		};
	}
	if (sub === "event")
	{
		const [kind = "", id] = rest;
		const event = makeRunEvent(kind, {
			id,
			pr: values.pr,
			path: values.path,
			barrier: values.barrier,
			count: values.count,
			items: values.items,
			review: values.review,
			score: values.score,
			threshold: values.threshold,
			reason: values.reason,
			base: kind === "review-start" ? values.base ?? fetchedStage(root) : values.base,
			tripwire: values.kind,
			ref: values.ref,
			run: values.run,
			verdict: values.verdict,
			result: values.result,
			task: values.task,
			model: values.model,
			effort: values.effort,
			clamped: values.clamped,
			escalated: values.escalated,
			trial: values.trial,
		}, at);
		if (!open)
		{
			// A revert or escape is often found after its run ended (S224 AC 10): it waits for the next run's journal.
			throw new RunError(kind === "tripwire"
				? "no run is open (no run.json in the runs folder): a tripwire found between runs is logged in the next run's journal with --run <that run's ID>"
				: "no run is open (no run.json in the runs folder): run start first");
		}
		// An interrupted run's time is stopped until `run start --resume` (AC 2's active time), so nothing is
		// logged inside that span. Only `run event` refuses: `run start --resume` and `claim` still append.
		if (isInterrupted(open))
		{
			throw new RunError(`run ${open.id} is interrupted: run start --resume first`);
		}
		// A run stops at its started-items limit (S308 AC 1, S313 AC 4: n or --started): a new item's start is refused once reached, before anything is written.
		const capped = kind === "item-start" ? runCapRefusal(open, id!) : undefined;
		if (capped !== undefined)
		{
			throw new RunError(capped);
		}
		appendRunEvent(root, event);
		const state = runState(root);
		const checkpoint = CHECKPOINT_KINDS.includes(kind);
		commit(state, `${open.id}: ${kind}${id ? ` ${id}` : ""}`, checkpoint ? [state.folder, state.pending] : [state.folder]);
		return {
			code: 0,
			push: checkpoint,
		};
	}
	if (sub === "end")
	{
		const [runId] = rest;
		if (!open || open.id !== runId)
		{
			throw new RunError(open ? `run ${open.id} is open, not ${runId ?? "(none named)"}` : "no run is open (no run.json in the runs folder)");
		}
		const state = runState(root);
		// Nothing moves while a report is uncommitted: the commit before the end (main, outside the lock) can fail (the
		// commit lock busy past RUN_STATE_LOCK_WAIT_MS, or left by a dead process), and pruning then would lose a report
		// written after the run's last event from every commit (S295 review; owner, 2026-12-02: "Commit, prune at end
		// (Recommended)").
		const unsaved = state.committed ? uncommittedIn(state.reports) : [];
		if (unsaved.length > 0)
		{
			throw new RunError(`run ${open.id} not ended: ${unsaved.length} report${unsaved.length === 1 ? " is" : "s are"} not committed yet (${unsaved.slice(0, 3).join(", ")}`
				+ `${unsaved.length > 3 ? ", …" : ""}), and the end deletes reports/; nothing was moved. Once the backlog commit lock is free (a dead holder's lock removed, `
				+ "as pnpm backlog:commit's message says), run scripts/audit.sh run again");
		}
		const journalPath = state.journal!;
		const ended = state.ended;
		const between = join(state.runs, BETWEEN_RUNS);
		if (state.committed)
		{
			// A claim still held (an abandoned run's) goes back to the between-runs folder, before the journal moves, so an
			// end interrupted between the two leaves the run open, and settleClaims takes the claim back in.
			moveClaims(state.claims, join(between, "claims"));
			moveRulesPending(state.rulesPending, join(between, RULES_PENDING));
		}
		mkdirSync(ended, {
			recursive: true,
		});
		if (values.abandoned)
		{
			// The abandonment travels with the journal: re-recording it later (audit.sh run --journal) stays abandoned.
			const tmp = join(ended, `.${open.id}.${process.pid}.tmp`);
			writeFileSync(tmp, `${JSON.stringify({
				...open,
				abandoned: true,
			}, null, "\t")}\n`);
			renameSync(tmp, join(ended, `${open.id}.json`));
			rmSync(journalPath);
		}
		else
		{
			renameSync(journalPath, join(ended, `${open.id}.json`));
		}
		if (state.committed)
		{
			// The run's reports are pruned in the commit that ends it, history keeping them (owner, 2026-12-02, asked
			// whether a run's reports/ should be committed during the run and pruned when it ends: "Commit, prune at end
			// (Recommended)").
			rmSync(state.reports, {
				recursive: true,
				force: true,
			});
		}
		const changed = [state.folder, join(ended, `${open.id}.json`), between, state.pending].filter((p) => existsSync(p));
		if (values["no-commit"])
		{
			// scripts/audit.sh run commits these with the run's entry, in one commit (S295 AC 4).
			changed.forEach((p) => console.log(p));
			return {
				code: 0,
				push: false,
			};
		}
		commit(state, `${open.id}: end`, changed);
		console.log(`run ${open.id} ended: its journal is ${join(ended, `${open.id}.json`)}`);
		return {
			code: 0,
			push: true,
		};
	}
	throw new RunError("usage: claims.ts run start [--mode count --n <N> | --mode through|chain --target <ID>] --c <C> [--started N] [--resolved N] [--for <dur>] [--until <time>] [--tz <IANA>] [--usage <pct>] | run start --resume | run event <kind> [<ID>] [--pr <n>] [--path <p>] [--barrier] [--count <n>] "
		+ "| run event shadow <ID> --result <json> | run event plan --items <ID>,<ID>… | run event tripwire --kind red-stage|revert|escape --ref <ref> [--run <run id>] | run event clean-verdict --verdict clean|not-clean --reason <text> | run event review-score [<ID>] --review backlog|parity --score <0-10> --threshold <0-10> --reason <text> | run event review-start --review backlog|parity [--reason <focus>] [--base <sha>] | run event model-pick [<ID>] --task <kind> --model <m> --effort <e> --reason <text> [--clamped] [--escalated] [--trial] | run end <run id> [--abandoned] [--no-commit]");
}

/** What a `run` command did: its exit code, and whether it is a checkpoint, which pushes once the claims lock is released. */
interface RunOutcome
{
	code: number;
	push: boolean;
}

function main(argv: string[]): number
{
	const { values, positionals } = parseArgs({
		args: argv,
		allowPositionals: true,
		options: {
			"root": {
				type: "string",
			},
			"file": {
				type: "string",
				multiple: true,
			},
			"symbol": {
				type: "string",
				multiple: true,
			},
			"doc-line": {
				type: "string",
				multiple: true,
			},
			"dry-run": {
				type: "boolean",
			},
			"findings": {
				type: "string",
			},
			"pending": {
				type: "string",
			},
			"n": {
				type: "string",
			},
			"c": {
				type: "string",
			},
			"mode": {
				type: "string",
			},
			"target": {
				type: "string",
			},
			"started": {
				type: "string",
				multiple: true,
			},
			"resolved": {
				type: "string",
				multiple: true,
			},
			"for": {
				type: "string",
				multiple: true,
			},
			"until": {
				type: "string",
				multiple: true,
			},
			"usage": {
				type: "string",
				multiple: true,
			},
			"tz": {
				type: "string",
			},
			"resume": {
				type: "boolean",
			},
			"pr": {
				type: "string",
			},
			"path": {
				type: "string",
			},
			"barrier": {
				type: "boolean",
			},
			"count": {
				type: "string",
			},
			"items": {
				type: "string",
			},
			"abandoned": {
				type: "boolean",
			},
			"review": {
				type: "string",
			},
			"score": {
				type: "string",
			},
			"threshold": {
				type: "string",
			},
			"reason": {
				type: "string",
			},
			"base": {
				type: "string",
			},
			"kind": {
				type: "string",
			},
			"ref": {
				type: "string",
			},
			"run": {
				type: "string",
			},
			"verdict": {
				type: "string",
			},
			"result": {
				type: "string",
			},
			"no-commit": {
				type: "boolean",
			},
			"task": {
				type: "string",
			},
			"model": {
				type: "string",
			},
			"effort": {
				type: "string",
			},
			"clamped": {
				type: "boolean",
			},
			"escalated": {
				type: "boolean",
			},
			"trial": {
				type: "boolean",
			},
		},
	});
	const root = resolve(values.root ?? process.cwd());
	// S295 AC 5: the main checkout's old run state is no longer read once the state is committed; said once a command.
	oldStateWarnings(root, runState(root)).forEach((w) => console.error(w));
	const [command, id = ""] = positionals;
	const listInput = (): string[] => values.file ?? readFileSync(0, "utf8").split("\n").map((l) => l.trim()).filter(Boolean);
	// Before any file is touched: an ID names a file under the run folder's claims/.
	if (["claim", "release", "touched"].includes(command ?? "") && !ITEM_ID.test(id))
	{
		console.error(`claims.ts ${command}: not an item ID: '${id}' (S<N>, B<N>, F<N> or V<N>)`);
		return 2;
	}
	switch (command)
	{
		case "claim":
		{
			// A run stops at its started-items limit (S308 AC 1, S313 AC 4: n or --started): checked first, so a refused claim logs no event and writes no file.
			try
			{
				const open = readRunJournal(root);
				const capped = open && runCapRefusal(open, id, existsSync(join(claimsDir(root), `${id}.json`)));
				if (capped)
				{
					console.error(`claims.ts claim: ${capped}`);
					return 1;
				}
			}
			catch (error)
			{
				console.error(`claims.ts claim: ${(error as Error).message}`);
				return 2;
			}
			let state: { issue?: number;
				error?: string };
			try
			{
				state = claimable(cacheOf(root), id, readRecords(fragmentsDir()));
			}
			catch (error)
			{
				console.error(`claims.ts claim: ${(error as Error).message}`);
				return 2;
			}
			// The journal (S158 AC 1): a claim logs itself, refused or admitted, unless it is a dry run.
			const log = (kind: "claim" | "claim-refused") => values["dry-run"] || appendRunEvent(root, {
				kind,
				id,
				at: new Date().toISOString(),
			});
			if (state.error)
			{
				console.error(`claims.ts claim: ${state.error}`);
				// The lock only when there is something to log: a dry run, or no run, refuses as it did before S158.
				if (!values["dry-run"] && runJournalPath(root) !== undefined)
				{
					withClaimsLock(root, () => log("claim-refused"));
					commitRunState(runState(root), [runState(root).folder], `claim ${id}: refused`);
				}
				return 1;
			}
			const files = normalizeEntries(root, values.file ?? []);
			// The python call runs before the lock is taken, so the lock is held only for the compare and write.
			const claim = makeClaim(id, {
				files,
				symbols: values.symbol,
				docLines: values["doc-line"],
			}, claimBarrierFlags(root, files));
			const settledClaim: string[] = [];
			const code = withClaimsLock(root, () =>
			{
				const moved = values["dry-run"] ? undefined : settleClaims(runState(root));
				if (moved !== undefined)
				{
					settledClaim.push(moved);
				}
				const report = compareClaim(claim, readClaims(root));
				console.log(formatReport(claim, report));
				if (!report.ok)
				{
					log("claim-refused");
					return 1;
				}
				log("claim");
				if (!values["dry-run"])
				{
					writeClaim(root, {
						...claim,
						mergeAfter: report.mergeAfter,
						...(state.issue === undefined ? {} : {
							issue: state.issue,
						}),
					});
				}
				return 0;
			});
			// The claim, or the refusal the journal logs, is committed (S295 AC 3) once the lock is released; a dry run writes nothing.
			if (!values["dry-run"])
			{
				const after = runState(root);
				commitRunState(after, [after.folder, ...settledClaim], `claim ${id}${code === 0 ? "" : ": refused"}`);
			}
			return code;
		}
		case "run":
			try
			{
				const staged: StagedCommit[] = [];
				if (id === "end")
				{
					// Everything the run wrote is committed before its end deletes reports/ (S295 AC 4; owner, 2026-12-02: "Commit,
					// prune at end (Recommended)"), so the end's commit (with the run entry, under audit.sh run) is the deletion and
					// its parent holds every report, one written after the last event included. Outside the lock, as every commit.
					const pre = runState(root);
					if (pre.journal !== undefined)
					{
						commitRunState(pre, [pre.folder, pre.pending], `run ${pre.runId ?? ""}: before its end`);
					}
				}
				const outcome = withClaimsLock(root, () => runCommand(root, id, positionals.slice(2), staged, values));
				// The commits, then at a checkpoint the push of every commit waiting, outside the lock (both may wait).
				commitStaged(staged);
				if (outcome.push)
				{
					pushRunState(runState(root));
				}
				return outcome.code;
			}
			catch (e)
			{
				if (!(e instanceof RunError))
				{
					throw e;
				}
				console.error(`claims.ts run: ${e.message}`);
				return 1;
			}
		case "list":
			for (const c of readClaims(root))
			{
				console.log(`${c.id}${c.barrier ? " barrier" : ""}${c.mergeAfter.length ? ` merges after ${c.mergeAfter.join(", ")}` : ""}`);
			}
			return 0;
		case "release":
		{
			const moved = withClaimsLock(root, () =>
			{
				const settled = settleClaims(runState(root));
				removeClaim(root, id);
				return settled;
			});
			commitRunState(runState(root), [runState(root).folder, ...(moved === undefined ? [] : [moved])], `release ${id}`);
			// Outside a run, an item merging or parking is the checkpoint (a run's own are its merged and park events).
			const after = runState(root);
			if (after.journal === undefined)
			{
				pushRunState(after);
			}
			return 0;
		}
		case "touched":
		{
			const claim = readClaims(root).find((c) => c.id === id);
			if (!claim)
			{
				console.error(`no claim for ${id} in ${claimsDir(root)}`);
				return 2;
			}
			// An empty --base would make `git show :package.json` read the index, comparing the change with itself.
			if (values.base !== undefined && values.base.trim() === "")
			{
				console.error("touched --base needs a ref (omit it for origin/stage)");
				return 2;
			}
			const touched = listInput();
			const outside = outsideClaim(claim, touched);
			outside.forEach((f) => console.log(`outside the claim: ${f}`));
			const barrier = barrierTouches(claim, touched, claim.barrier ? [] : reviewerFlags(touched));
			barrier.forEach((f) => console.log(`reviewer path under a non-barrier claim: ${f}`));
			// S224 AC 3: the root package.json passes only as one added script, read in this worktree (cwd, never --root,
			// which holds no product change) against where the branch left --base: origin/stage, or the branch below for a stacked item.
			// S280: not a hook (an install hook, or a pre/post script pnpm runs with another), which changes what every item
			// installs or runs, so its item runs alone (owner, 2026-11-30: "Hooks run alone (Recommended)").
			let rootPackage: string | undefined;
			if (!claim.barrier && touched.includes(ROOT_PACKAGE_JSON))
			{
				rootPackage = rootPackageProblem(values.base ?? "origin/stage");
				if (rootPackage)
				{
					console.log(`reviewer path under a non-barrier claim: ${ROOT_PACKAGE_JSON} (${rootPackage})`);
				}
			}
			return outside.length + barrier.length + (rootPackage ? 1 : 0) > 0 ? 1 : 0;
		}
		case "review-edits":
		{
			const hits = reviewEditsToInFlight(listInput(), readClaims(root).map((c) => c.id));
			hits.forEach((f) => console.log(`review edited an in-flight item's note: ${f}`));
			return hits.length > 0 ? 1 : 0;
		}
		case "findings":
		{
			let text = "";
			try
			{
				text = readFileSync(values.findings ?? runState(root).findings, "utf8");
			}
			catch
			{
				// No findings file yet: nothing to merge.
			}
			for (const g of mergeFindings(parseFindings(text)))
			{
				console.log(`${g.shared ? "shared fix" : "item fix"} [${g.checklistClass}] ${g.file}: ${g.items.join(", ")}`);
				g.findings.forEach((f) => console.log(`  - ${f.item}${f.line === undefined ? "" : ` line ${f.line}`}: ${f.text}`));
			}
			return 0;
		}
		case "questions":
		{
			let text = "";
			try
			{
				text = readFileSync(values.pending ?? runState(root).needsInput, "utf8");
			}
			catch
			{
				// No pending file: no questions.
			}
			const questions = parseQuestions(text);
			for (const q of orderQuestions(questions))
			{
				console.log(`${q.blocks.length} blocked (${q.blocks.join(", ") || "none"}): ${q.heading}`);
			}
			const refs = spawnSync("git", ["-C", root, "for-each-ref", "--format=%(refname:short)", "refs/heads/"], {
				encoding: "utf8",
			});
			const branches = refs.status === 0 ? refs.stdout.split("\n").filter(Boolean) : [];
			let blocked: string[] = [];
			try
			{
				blocked = blockedItems(root);
			}
			catch (error)
			{
				console.log(`(blocked items unknown: ${(error as Error).message})`);
			}
			for (const id of uncoveredBlocked(blocked, questions))
			{
				const named = branchesNaming(branches, id);
				console.log(`no question: ${id} is blocked${named.length ? ` (local branches: ${named.join(", ")})` : ""}`);
			}
			return 0;
		}
		default:
			console.error("usage: claims.ts claim|list|release|touched|review-edits|findings|questions|run … (see the file's header)");
			return 2;
	}
}

if (isRunDirectly(import.meta.url))
{
	try
	{
		process.exitCode = main(process.argv.slice(2));
	}
	catch (e)
	{
		if (!(e instanceof ClaimsError))
		{
			throw e;
		}
		console.error(`claims.ts: ${e.message}`);
		process.exitCode = 2;
	}
}
