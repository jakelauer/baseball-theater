/**
 * Run records (S158): what a `/run-backlog` run did, whether it counts, whether it ran clean, and what
 * that means for the next run's concurrency (`C`). The run's journal is `runs/<run id>/run.json` in the backlog
 * checkout (S295; where backlog-dir.ts runState says; claims.ts `run start|event`, {@link RunJournal}); `scripts/audit.sh
 * run` turns it into a ledger entry through
 * this file, and the next run reads those entries back (ledger.ts, the one parser) to choose `C`.
 *
 * Owner, 2026-11-20, asked whether to write up a definition of a run: "Yes"; asked what follows an unclean run at 3:
 * "Drop back to 2 (Recommended)". S156's Phase 2 exit criteria set what counts: at least four items started.
 *
 * **Clean is a judgment** (S224, folding in S227). A run is clean when it counts, no tripwire fired, and a fresh run
 * judge (`.claude/agents/run-judge.md`, started once per run, never the coordinator) answered `clean` to its one
 * question: did running this many items side by side cause problems in this run, and would running one more have?
 * Its input is the run's evidence record ({@link runEvidence}); its answer is the journal's `clean-verdict` event, and
 * the three tripwires (`stage` went red, a merged pull request reverted, an escape; claims.ts `TRIPWIRE_KINDS`) override
 * it. The owner, 2026-11-27, on the speed review's finding that the fixed bar could not be met and marked runs unclean
 * for thorough review: "Can the judgment of what is clean actually be a judgment rather than be deterministic and based
 * on outcomes? … maybe it should just be something where an agent is asked the question"; then, 2026-11-28, asked
 * whether to file the speed review's tooling stories: "Yes, all seven". That **replaced** the fixed formula: no conflict,
 * no duplicate, a drain under 3 hours, and pre-PR findings per pull request no higher than the lowest earlier counted
 * run's at C = 2 (owner, 2026-11-20: "First C=2 run sets it (Recommended)"; 2026-11-26, after Claude's in-pull-request
 * review was retired: "Count pre-PR findings (Recommended)"). Those figures stay in the entry and the evidence, for the
 * judge to weigh; they are no longer conditions.
 *
 * Everything but the CLI and what it reaches through {@link RunsIo} (`gh`, `git`, the clock: {@link readStageCi}) is pure
 * (runs.test.ts). CLI (from the repository root):
 *
 *   node scripts/backlog-vault/runs.ts concurrency [--audit <ledger>] [--run-dir <runs folder>]
 *       prints 2 or 3 from the run entries; 2, naming the run on stderr, while an ended run's journal
 *       (`runs/ended/` in the runs folder, the resolver's by default: backlog-dir.ts runState) has no entry in the ledger
 *       (oldest to newest by run ID, which is the run's start time, so a run re-recorded later keeps its place;
 *       a run recorded twice is read once, its newest entry standing)
 *   node scripts/backlog-vault/runs.ts id --journal <run.json>          prints the journal's run ID
 *   node scripts/backlog-vault/runs.ts check-end --journal <run.json> --run-dir <runs folder> [--audit <ledger>]
 *       [--abandoned] [--rerecord]   exit 1, saying why, when `audit.sh run` can't record the run truly:
 *       (a) an ended run has no entry in the ledger (its entry is missing from the bar and from `concurrency`;
 *       not checked for --abandoned, whose entry never counts; for --rerecord, only runs that started earlier);
 *       (b) this run already has an entry; (c) an item is still in flight (not checked for --abandoned); (d) a story
 *       merged in the run and its end-of-run backlog and parity reviews haven't both started after the last one and
 *       logged a verdict ({@link endReviewProblems}; not checked for --abandoned or --rerecord).
 *       When nothing refuses, it then reads `stage`'s CI runs since the run started (S281, {@link readStageCi}; owner,
 *       2026-11-30, asked whether the end-of-run check should look at CI history itself: "Yes, check CI (Recommended)"):
 *       `gh api` (REST) on ci.yml's push runs on `stage`, the repository from the checkout's `origin` remote, waiting about
 *       once a minute, for at most {@link STAGE_CI_WAIT_MS}, until each run created before it started has settled and a run
 *       exists for the commit `origin/stage` pointed at (after a `git fetch`). It logs each red run as a `red-stage`
 *       tripwire (once, refs compared by run ID, {@link ciRunId}) and prints it, writing a `stage-ci-start` record before
 *       the read and a `stage-ci` record with its result after it (claims.ts `STAGE_CI_KINDS`). Offline, unauthenticated or
 *       given a non-2xx answer it does not refuse: it warns on stderr and records "stage CI not read" with the reason, and
 *       a run still in progress at the limit "stage CI not settled"; either records the run not clean (the agent's reading:
 *       the owner chose to check CI, not what an unread history means). --rerecord and
 *       --abandoned read no CI: a re-recorded run uses the CI records its journal holds.
 *       A journal marked `"abandoned": true` (claims.ts `run end --abandoned`) counts as --abandoned here and
 *       in `fragment`. Any command that fails other than by refusing exits 2.
 *   node scripts/backlog-vault/runs.ts fragment --journal <run.json> --date <d> --stamp <s>
 *       --head <text> [--audit <ledger>] [--abandoned]   prints the run entry (`audit.sh run` writes it), its
 *       findings per pull request from the journal's `findings` events alone (no GitHub read), over the pull requests
 *       of items this run started: any with none leaves the run unmeasured, its figure unknown; carried-over ones are
 *       left out; check-end names both, and warns when no run judge's verdict is logged (the run is then recorded not clean)
 *   node scripts/backlog-vault/runs.ts evidence --journal <run.json> [--run-dir <runs folder>]
 *       the run judge's input, as JSON ({@link runEvidence}): the coordinator gives it to a fresh run-judge before
 *       `audit.sh run` and logs its answer as claims.ts `run event clean-verdict`. Its `stageCi` is one read of `stage`'s
 *       CI runs since the run started (S281, `gh api`, REST, no waiting; owner, 2026-11-30: "Yes, check CI (Recommended)"):
 *       the red runs, those in progress and the number read, or, offline or refused, that stage CI was not read and why.
 *       Includes `modelHistory` (S314 AC 4, built from `--run-dir` or `runsFolder()`) whenever any journal holds picks.
 *   node scripts/backlog-vault/runs.ts model-history [--run-dir <runs folder>]
 *       the model picker's cross-run history as JSON ({@link modelHistory}), from the open journal and `runs/ended/*.json`
 *   node scripts/backlog-vault/runs.ts turn-caps [--audit <ledger>] [--run-dir <runs folder>]
 *       one line per item with a turn-cap hit no backlog review lists: `<ID>\t<turn-cap event JSON>`, from the run
 *       entries, the open run's journal and those in `runs/ended/` (backlog-dir.ts openJournalIn reads either shape)
 *   node scripts/backlog-vault/runs.ts debt-hits --debt-json <file>     the hits a review's seed held, as its row's text
 *   node scripts/backlog-vault/runs.ts review-state --review backlog|parity --journal <run.json> [--changed <what>…]
 *       inside a run, whether that review is due by the review tracker's newest score or the hard ceiling
 *       ({@link reviewState}); `--changed` names each rule, ADR or gate change since the review last logged
 *       (the debt scripts pass `ceiling_changes`, scripts/lib/story-notes.sh). Prints the state; exit 1 when due, 0 when not
 *   node scripts/backlog-vault/runs.ts review-base --review backlog|parity --journal <run.json> [--audit <ledger>]
 *       `<base>\t<logged>` for the review's newest `review-start` that recorded a base ({@link reviewBase}), or nothing
 *       before its first start in the run (the debt scripts then count rule changes from its newest ledger entry)
 *   node scripts/backlog-vault/runs.ts progress --journal <run.json> [--now <iso>] [--usage <pct>]
 *       the run's progress bar (S221, S313), as plain text for a fenced code block ({@link renderProgress}), including
 *       mode, target, and each configured limit with how much of it is used. Planned is every item
 *       a `plan` event names plus every item with an item event, less those whose newest item event is `held` (set aside,
 *       never to be finished); finished is an item whose newest item event is `merged`, so the bar shows the share of what
 *       the run means to finish that has merged ({@link runProgress}); a `review-score` or `claim` after a merge never moves it back
 */

import {
	existsSync, readdirSync, readFileSync,
} from "node:fs";
import { execFileSync } from "node:child_process";
import { join, resolve } from "node:path";
import { isRunDirectly } from "./run-directly.ts";
import { parseArgs } from "node:util";
import type {
	RunEvent, RunJournal, TrackedReview,
} from "./claims.ts";
import {
	RUN_ITEM_KINDS, runStarted, STAGE_CI_KINDS, TRACKED_REVIEWS, withRunsLock, writeJournalFile,
} from "./claims.ts";
import type { GhRunner, Sleep } from "./github.ts";
import {
	ghRunner, GithubError, nextPage, ok, request, sleepSync,
} from "./github.ts";
import type { LedgerEntry, TurnCapHit } from "./ledger.ts";
import { formatHits, readLedger } from "./ledger.ts";
import {
	ledgerPathFor, openJournalIn, runState,
} from "./backlog-dir.ts";
import { shadowRow, type ShadowResult } from "./shadow-result.ts";
import type { LimitStatus, RunMode } from "./run-limits.ts";
import {
	limitStatuses, parseUsageReading, runItemStates, runModeOf,
} from "./run-limits.ts";
import type {
	BuildTaskKind, PickModel, PickTaskKind,
} from "./model-picker.ts";
import {
	BUILD_TASK_KINDS, PICK_MODELS, PICK_TASK_KINDS,
} from "./model-picker.ts";

/** S156's Phase 2 exit criteria: a counted run started at least this many items. (Its drain under 3 hours went with the fixed bar, S224: evidence now.) */
export const MIN_ITEMS = 4;

/** A run entry's findings per pull request, rounded to 3 places: the value the entry stores (1 finding over 3 pull requests is 0.333). */
export const roundFindings = (x: number) => Math.round(x * 1000) / 1000;

/**
 * The hard ceiling's item count (owner, 2026-11-24, asked whether the review tracker should also have a hard
 * ceiling that forces a review regardless of its judgment, "any ADR or rule change, or ~10 items since the last
 * review": "Yes, with a ceiling (Recommended)"): this many stories merged in a run since a review type last ran
 * in it forces that review, whatever the tracker scored. The one place the number is stated; the run-backlog
 * skill and the debt scripts quote it from here.
 */
export const REVIEW_CEILING_ITEMS = 10;

/**
 * Matched-trial frequency for the model picker (S314 AC 6; coordinator's starting value, listed for overturning):
 * once in every 10 picks of a task kind with a floor below Opus, the coordinator runs that task on another model
 * at or above its floor (`--trial`) so the history compares models on like tasks.
 */
export const MODEL_TRIAL_INTERVAL = 10;

/**
 * Escalation failure threshold for the model picker (S314 AC 3; coordinator's starting value, listed for overturning):
 * a worker or fix round moves up one tier after failing its grader or the full gate this many times.
 */
export const MODEL_ESCALATE_FAILURES = 2;

/**
 * Whether a merged item counts toward the ceiling and the end-of-run reviews: a story only. Bugs never need a
 * backlog review (owner, 2026-11-18), and asked whether to keep them out of the ceiling the owner chose "Keep bugs
 * out (Recommended)" (2026-11-24: "Matches your rule that bugs never need backlog reviews; the tracker can still ask
 * for one if a bug changes something reviews care about"); fix items (`F<N>`) are tooling, which the rule-change
 * part of the ceiling covers.
 */
const isStory = (id: string | undefined) => /^S\d+$/.test(id ?? "");

/** A journal time as a ledger fragment's stamp (`2026-11-24T09:00:00.000Z` → `20261124T090000Z`), so the two compare as strings. */
export const stampOf = (at: string) => at.replace(/\.\d+Z$/, "Z").replace(/[-:]/g, "");

/** A ledger fragment's stamp from its path (`audit/<date>/<stamp>-…`); undefined for an AUDIT.md entry, which predates every run. */
const fragmentStamp = (e: LedgerEntry) => /(?:^|\/)(\d{8}T\d{6}Z)-/.exec(e.file ?? "")?.[1];

/** The review's newest `review-start` in the journal, if any. */
function lastStart(events: RunEvent[], review: TrackedReview): RunEvent | undefined
{
	return [...events].reverse().find((e) => e.kind === "review-start" && e.review === review);
}

/** Whether the ledger holds a verdict entry of that review (not a skip or answers) stamped after `at`. */
function loggedAfter(ledger: LedgerEntry[], review: TrackedReview, at: string): boolean
{
	return ledger.some((e) => e.kind === "review" && e.review === review && (fragmentStamp(e) ?? "") > stampOf(at));
}

/**
 * Where the ceiling's rule changes count from for one review inside a run (run-backlog step 2, "Reviews inside a
 * run"): the `origin/stage` commit its newest `review-start` recorded, and whether that review has since logged
 * its verdict. Undefined before its first start in the run (or for a start written before starts carried a base):
 * the debt scripts then count from the review's newest ledger entry. Once it has logged, the scripts count only
 * what changed both since the start and since that entry, so the review's own rule edits never force it again.
 */
export function reviewBase(journal: RunJournal, review: TrackedReview, ledger: LedgerEntry[]): { base: string;
	logged: boolean } | undefined
{
	const start = lastStart(journal.events, review);
	return start?.base ? {
		base: start.base,
		logged: loggedAfter(ledger, review, start.at),
	} : undefined;
}

/**
 * Why a run can't end yet (run-backlog step 6; owner, 2026-11-24: "Then in addition to any mid-run reviews, we always
 * run the reviews at the end too"): once a story has merged in it, each of the backlog and parity reviews needs a
 * `review-start` after the last story's merge and a verdict entry (a review, never a skip or answers) stamped after
 * that start. Empty when no story merged. `audit.sh run --abandoned` and `--rerecord` don't ask (runs.ts check-end).
 */
export function endReviewProblems(journal: RunJournal, ledger: LedgerEntry[]): string[]
{
	const last = [...journal.events].reverse().find((e) => e.kind === "merged" && isStory(e.id));
	if (!last)
	{
		return [];
	}
	const problems: string[] = [];
	for (const review of TRACKED_REVIEWS)
	{
		const name = review === "backlog" ? "backlog review" : "doc parity review";
		const start = [...journal.events].reverse().find((e) => e.kind === "review-start" && e.review === review && e.at > last.at);
		if (!start)
		{
			problems.push(`the end-of-run ${name} has not started since ${last.id} merged (${last.at}): run it and log run event review-start --review ${review} (run-backlog step 6), or record the run with --abandoned`);
		}
		else if (!loggedAfter(ledger, review, start.at))
		{
			problems.push(`the end-of-run ${name} started (${start.at}) but its verdict entry is not in the backlog's ledger (a skip or answers entry doesn't count): push it with pnpm backlog:commit first`);
		}
	}
	return problems;
}

/** What one item did in a run, every duration active time in milliseconds. */
export interface ItemTimes
{
	id: string;
	barrier: boolean;
	/** `item-start` → its first `ready`; null when it never got there. */
	build: number | null;
	/** Its first `ready` → `merged`; null when it never merged. */
	mergeWait: number | null;
	/** Each `park` → its `resume`, or the run's end when none. */
	ownerWait: number;
	stillParked: boolean;
}

/** A run, as its ledger entry records it: what {@link concurrencyFromRuns} reads for `C` ({@link runRecordOf}). */
export interface RunRecord
{
	id?: string;
	c: number;
	counted: boolean;
	clean: boolean;
	findingsPerPr: number | null;
}

/** {@link summarizeRun}'s result: what the run entry records. */
export interface RunSummary extends RunRecord
{
	id: string;
	n?: number;
	startedAt: string;
	abandoned: boolean;
	itemsStarted: number;
	/** The most non-barrier items in flight at once. */
	peak: number;
	items: ItemTimes[];
	gate: number;
	/** The first `ready` → the last `merged`; null when nothing merged. */
	drain: number | null;
	merged: number;
	conflicts: number;
	duplicates: number;
	prs: number[];
	/** Pull requests for items this run started with no recorded pre-PR findings ({@link prePrFindingsByPr}); any leaves the run unmeasured. */
	unknownFindingsPrs: number;
	/** Pull requests for items an earlier run started (joined in step 0): listed, never measured. */
	carriedOverPrs: number;
	turnCaps: TurnCapHit[];
	/** Items still in flight at the journal's end (`audit.sh run` refuses to record such a run unless it is abandoned). */
	inFlightAtEnd: string[];
	/** `claim-refused` events: the admission check holding an item (evidence, S224). */
	claimsRefused: number;
	/** Items with a `park`, and items whose newest item event is `held` (set aside), in first-seen order. */
	parks: string[];
	setAside: string[];
	/** This run's tripwires (no `--run`, or this run's ID): any makes it not clean. */
	tripwires: TripwireHit[];
	/** Tripwires logged here for an earlier run (`--run`): recorded in this entry, read back against that run ({@link runRecordOf}). */
	lateTripwires: TripwireHit[];
	/** The run judge's newest `clean-verdict`, if any; with none the run is not clean. */
	verdict: "clean" | "not-clean" | null;
	verdictReason: string | null;
	/**
	 * What the run's end check read of `stage`'s CI (S281), from the journal's newest `stage-ci-start` or `stage-ci` record
	 * ({@link stageCiOf}); null when it holds neither (a run recorded before S281, or an abandoned one), which changes nothing.
	 * Anything but `read` makes the run not clean.
	 */
	stageCi: StageCiRecord | null;
	/**
	 * The run's shadow gate results (S226 AC 4), from its `shadow` events in journal order: one per finishing gate an item
	 * ran under the run, a bug's included, so the result outlives the item's worktree. The run entry gives each its
	 * `Shadow gate` row (shadow-result.ts shadowRow); they move no figure. Each whose item opened a pull request in the
	 * run (its first `pr-open`) carries that `pullRequest`, which counts the item toward the trial's pull requests
	 * observed (verify-shadow.ts shadowReport); one whose item opened none here carries none.
	 */
	shadows: ShadowResult[];
}

/** A run's end-check CI result, as {@link summarizeRun} reads it from the journal (S281). */
export interface StageCiRecord
{
	result: "read" | "not-read" | "not-settled";
	/** Why it was not read or not settled; null when read. */
	reason: string | null;
	/** The `stage` CI runs it read; null when it read none. */
	runsRead: number | null;
}

/** One `tripwire` event: its kind, what shows it, and the earlier run it marks when `run` is set. */
export interface TripwireHit
{
	kind: string;
	ref: string;
	run?: string;
}

/**
 * The run judge's input (S224 AC 9): the run's own record, every figure a number or a list it can cite. Findings per
 * pull request map each measured pull request to its count, or to `"unknown"` when its item logged none.
 */
export interface RunEvidence
{
	run: string;
	c: number;
	peak: number;
	itemsStarted: number;
	merged: number;
	conflicts: number;
	claimsRefused: number;
	duplicates: number;
	turnCaps: TurnCapHit[];
	parks: string[];
	setAside: string[];
	/** Active minutes from the first `ready` to the last `merged`; null when nothing merged. */
	drainMinutes: number | null;
	findingsByPr: Record<number, number | "unknown">;
	findingsPerPr: number | null;
	unknownFindingsPrs: number;
	carriedOverPrs: number;
	tripwires: TripwireHit[];
	/**
	 * `stage`'s CI runs since the run started, read once when the evidence is printed (S281): the red runs, those still in
	 * progress and the number read, or `notRead` saying why they couldn't be read. Absent when the caller read none.
	 */
	stageCi?: StageCiEvidence;
	/**
	 * Cross-run model-picker history (S314 AC 4, {@link modelHistory}): picks, escalations, matched trials, and
	 * item-scoped build outcomes. Absent when no journal holds `model-pick` events (pre-S314 journals add nothing).
	 */
	modelHistory?: ModelHistory;
}

/** Per-(task, model) counters in {@link ModelHistory} (S314 ACs 4 & 6). */
export interface ModelStats
{
	/** How many tasks ran under this `(task, model)` bucket. */
	tasks: number;
	/** How many picks in this bucket were escalations (`--escalated`). */
	escalations: number;
	/** How many picks in this bucket were clamped to a floor (`--clamped`). */
	clamps: number;
	/** For build tasks (`story`, `bug`, `design-story`): measured pull requests attributed to this bucket. */
	prs: number;
	/** For build tasks: total real pre-PR findings across those measured pull requests. */
	findings: number;
	/** For build tasks: real findings per measured pull request (`roundFindings`), or `null` when `prs === 0`. */
	findingsPerPr: number | null;
	/** For build tasks: total fix rounds (`max(0, findingsEvents - 1)` per item) attributed to this bucket. */
	fixRounds: number;
	/** For build tasks: total `turn-cap` hits attributed to this bucket. */
	turnCaps: number;
}

/**
 * Cross-run model-picker history built from the open run journal and `runs/ended/*.json` (S314 ACs 4 & 6).
 * Regular picks and matched trials (`--trial`) are reported apart so the picker and summary compare models
 * on like tasks rather than only on what the picker chose.
 */
export interface ModelHistory
{
	/** Total `model-pick` events counted across all deduplicated journals (regular + trial). */
	picks: number;
	/** Non-trial picks grouped by task kind, then by model. */
	picked: Partial<Record<PickTaskKind, Partial<Record<PickModel, ModelStats>>>>;
	/** Matched-trial (`--trial`) picks reported apart, grouped by task kind, then by model. */
	trials: Partial<Record<PickTaskKind, Partial<Record<PickModel, ModelStats>>>>;
}

/** {@link RunEvidence.stageCi}: one read of `stage`'s CI runs, or why there is none. */
export type StageCiEvidence = { read: number;
	red: CiRun[];
	inProgress: CiRun[] } | { notRead: string };

const ms = (at: string) => Date.parse(at);

/**
 * The spans the run was stopped: each `interrupted` → the next `run-resume`, or `end` when none.
 * Every duration in a summary leaves these out (active time).
 */
function stoppedSpans(events: RunEvent[], end: number): [number, number][]
{
	const spans: [number, number][] = [];
	let from: number | undefined;
	for (const e of events)
	{
		if (e.kind === "interrupted" && from === undefined)
		{
			from = ms(e.at);
		}
		else if (e.kind === "run-resume" && from !== undefined)
		{
			spans.push([from, ms(e.at)]);
			from = undefined;
		}
	}
	if (from !== undefined)
	{
		spans.push([from, end]);
	}
	return spans;
}

/**
 * Each pull request the run opened (`pr-open`), mapped to the real findings its item's pre-PR review found in this
 * run: the sum of the item's `findings` events (one per review round, claims.ts `run event findings <ID> --count <n>`),
 * or null (unknown) when it has none, never 0: a run that logged no findings must not read as a run that found none,
 * or it would set the bar at 0 for every later run. An item an earlier run started (joined in step 0) has its events
 * in that run's journal, so its pull request is null here, and summarizeRun leaves it out as carried over. An item's findings go to the first pull request the
 * journal opened for it, so two `pr-open`s never count them twice (a later one is unknown); a `findings` event for an
 * item with no `pr-open` in this run adds nothing (no pull request to divide by). Owner, 2026-11-26, asked what should replace the retired Claude review's findings: "Count pre-PR
 * findings (Recommended)".
 */
export function prePrFindingsByPr(journal: RunJournal): Record<number, number | null>
{
	const byItem = new Map<string, number>();
	for (const e of journal.events)
	{
		if (!e || typeof e !== "object")
		{
			continue;
		}
		if (e.kind === "findings" && e.id !== undefined)
		{
			byItem.set(e.id, (byItem.get(e.id) ?? 0) + (e.count ?? 0));
		}
	}
	const out: Record<number, number | null> = {};
	const credited = new Set<string>();
	for (const e of journal.events)
	{
		if (!e || typeof e !== "object")
		{
			continue;
		}
		if (e.kind !== "pr-open" || e.pr === undefined || e.pr in out)
		{
			continue;
		}
		const id = e.id ?? "";
		out[e.pr] = credited.has(id) ? null : byItem.get(id) ?? null;
		credited.add(id);
	}
	return out;
}

/**
 * Summarize a run's journal (S158 ACs 2, 3 and 7; S224 AC 11), pure: the one computation of every figure a run entry
 * and the run judge's evidence ({@link runEvidence}) carry. `findingsByPr` maps a pull request number to its
 * findings ({@link prePrFindingsByPr}: its item's pre-PR review findings), a pull request it leaves out or maps to
 * null being unknown: one unknown pull request leaves the run unmeasured (no findings figure); `abandoned`
 * is a run the owner chose not to finish, which never counts. Active time leaves out every span from
 * `interrupted` to the next `run-resume`; an item is in flight from `item-start` to its `merged`, `park` or
 * `held`, and again from each `resume` (one with no `item-start` never is). Only items this run started count
 * toward its merges and drain: a previous run's pull request that step 0 joins to the merge train never does.
 *
 * **Clean** is: counted (at least {@link MIN_ITEMS} started, the non-barrier peak reached `C`, one merge, not abandoned),
 * no tripwire of this run's, the run judge's newest `clean-verdict` is `clean` (a run with no verdict is not clean), and
 * `stage`'s CI was read (S281). Conflicts, duplicates, the drain and the pre-PR findings are the judge's evidence, not
 * conditions: the owner's question (2026-11-27, "Can the judgment of what is clean actually be a judgment rather than be
 * deterministic and based on outcomes?") replaced the fixed findings bar of 2026-11-20 and 2026-11-26 (the file's header).
 *
 * **Stage's CI** (S281; owner, 2026-11-30, asked whether the end-of-run check should look at CI history itself instead of
 * relying on someone logging a tripwire: "Yes, check CI (Recommended)"): `check-end` reads `stage`'s CI runs through
 * `gh api` (REST) and logs each red one as a `red-stage` tripwire, which this reads like any other; it makes no GitHub
 * read of its own (`fragment` reads the journal alone). Only the newest CI record counts ({@link stageCiOf}): a `stage-ci`
 * result of `read` leaves the run clean of it, `not-read` (offline, unauthenticated, a non-2xx answer) is "stage CI not
 * read" with its reason, `not-settled` is "stage CI not settled", and a `stage-ci-start` with no result after it is
 * "stage CI not read: check-end did not finish"; each of those makes the run not clean, as no verdict does (the agent's
 * reading: the owner chose to check CI, not what an unread history means). A journal with neither record, a run recorded
 * before S281, is summarized as before. The records' own times never move the run's end, since `check-end` may wait up
 * to {@link STAGE_CI_WAIT_MS} after the run's last event.
 */
export function summarizeRun(journal: RunJournal, findingsByPr: Record<number, number | null>, opts: { abandoned: boolean }): RunSummary
{
	const events = journal.events;
	const end = Math.max(ms(journal.startedAt), ...events.filter((e) => !STAGE_CI_KINDS.includes(e.kind)).map((e) => ms(e.at)));
	const stopped = stoppedSpans(events, end);
	const active = (a: number, b: number) => Math.max(0, b - a - stopped.reduce((sum, [x, y]) => sum + Math.max(0, Math.min(b, y) - Math.max(a, x)), 0));

	const started = new Set<string>();
	const barrier = new Set<string>();
	const open = new Set<string>();
	const firstStart = new Map<string, number>();
	const firstReady = new Map<string, number>();
	const mergedAt = new Map<string, number>();
	const parkedAt = new Map<string, number>();
	const ownerWait = new Map<string, number>();
	let peak = 0;
	let gateFrom: number | undefined;
	let gate = 0;
	const prs: number[] = [];
	/** Each pull request's item, from its first `pr-open`. */
	const prItem = new Map<number, string>();
	const turnCaps: TurnCapHit[] = [];
	let conflicts = 0;
	let duplicates = 0;
	let merged = 0;
	let drainFrom: number | undefined;
	let drainTo: number | undefined;
	let claimsRefused = 0;
	const parks: string[] = [];
	/** Each item's newest item event, for the set-aside list. */
	const newest = new Map<string, string>();
	const tripwires: TripwireHit[] = [];
	const lateTripwires: TripwireHit[] = [];
	let verdict: RunEvent | undefined;
	for (const e of events)
	{
		// A `shadow` (S226) records a gate, not a step of the item, so it never makes a held item look picked up again.
		if (e.id && RUN_ITEM_KINDS.includes(e.kind) && e.kind !== "shadow")
		{
			newest.set(e.id, e.kind);
		}
		const t = ms(e.at);
		const id = e.id ?? "";
		switch (e.kind)
		{
			case "item-start":
				started.add(id);
				if (e.barrier)
				{
					barrier.add(id);
				}
				if (!firstStart.has(id))
				{
					firstStart.set(id, t);
				}
				open.add(id);
				break;
			case "resume":
				if (started.has(id))
				{
					open.add(id);
				}
				if (parkedAt.has(id))
				{
					ownerWait.set(id, (ownerWait.get(id) ?? 0) + active(parkedAt.get(id)!, t));
					parkedAt.delete(id);
				}
				break;
			case "park":
				open.delete(id);
				if (!parks.includes(id))
				{
					parks.push(id);
				}
				if (!parkedAt.has(id))
				{
					parkedAt.set(id, t);
				}
				break;
			case "held":
				open.delete(id);
				break;
			case "ready":
				if (!started.has(id))
				{
					break;
				}
				if (!firstReady.has(id))
				{
					firstReady.set(id, t);
				}
				drainFrom ??= t;
				break;
			case "merged":
				open.delete(id);
				if (!started.has(id))
				{
					break;
				}
				mergedAt.set(id, t);
				merged++;
				drainTo = t;
				break;
			case "pr-open":
				// Every `pr-open` is listed among the run's pull requests (AC 2: "the --pr numbers of pr-open events"), an
				// item started by an earlier run included. Findings per pull request measure only those whose item this run
				// started (below): a carried-over item's `findings` events are in the earlier run's journal.
				if (e.pr !== undefined && !prs.includes(e.pr))
				{
					prs.push(e.pr);
					prItem.set(e.pr, id);
				}
				break;
			case "conflict":
				conflicts++;
				break;
			case "duplicate":
				duplicates++;
				break;
			case "turn-cap":
				turnCaps.push({
					id,
					at: e.at,
				});
				break;
			case "gate-open":
				gateFrom ??= t;
				break;
			case "gate-close":
				if (gateFrom !== undefined)
				{
					gate += active(gateFrom, t);
					gateFrom = undefined;
				}
				break;
			case "claim-refused":
				// The admission check working: evidence for the judge, never a duplicate.
				claimsRefused++;
				break;
			case "tripwire":
			{
				const hit: TripwireHit = {
					kind: e.tripwire ?? "",
					ref: e.ref ?? "",
					...(e.run && e.run !== journal.id ? {
						run: e.run,
					} : {}),
				};
				(hit.run ? lateTripwires : tripwires).push(hit);
				break;
			}
			case "clean-verdict":
				verdict = e;
				break;
			default:
				// claim, needs-lead, interrupted, run-resume, plan (runProgress reads it), the review tracker's review-score and
				// review-start, findings (read by prePrFindingsByPr, whose result comes in as findingsByPr), model-pick (S314:
				// read by modelHistoryFromJournals / modelHistory), check-end's CI records (read by stageCiOf below) and shadow
				// (S226: a finishing gate's shadow result, gathered into shadows below for the entry's rows) move no figure here.
				break;
		}
		peak = Math.max(peak, [...open].filter((i) => !barrier.has(i)).length);
	}
	if (gateFrom !== undefined)
	{
		gate += active(gateFrom, end);
	}
	const items: ItemTimes[] = [...started].map((id) =>
	{
		const s = firstStart.get(id)!;
		const r = firstReady.get(id);
		const m = mergedAt.get(id);
		const parked = parkedAt.get(id);
		return {
			id,
			barrier: barrier.has(id),
			build: r === undefined ? null : active(s, r),
			mergeWait: r === undefined || m === undefined ? null : active(r, m),
			ownerWait: (ownerWait.get(id) ?? 0) + (parked === undefined ? 0 : active(parked, end)),
			stillParked: parked !== undefined,
		};
	});
	const drain = drainFrom === undefined || drainTo === undefined ? null : active(drainFrom, drainTo);
	// Only pull requests whose item this run started are measured; a carried-over one (an item an earlier run started,
	// joined in step 0) is listed but left out of both the average and the unknown count, since its findings were
	// logged in the earlier run's journal and would always read unknown here.
	const measured = prs.filter((pr) => started.has(prItem.get(pr) ?? ""));
	const carriedOverPrs = prs.length - measured.length;
	const known = measured.map((pr) => findingsByPr[pr]).filter((n): n is number => typeof n === "number");
	const unknownFindingsPrs = measured.length - known.length;
	// Any unknown measured pull request leaves the whole run unmeasured: averaging only the known ones would let one
	// `--count 0` among twelve unrecorded pull requests read 0 and become the bar for every later run.
	const findingsPerPr = measured.length === 0 || unknownFindingsPrs > 0 ? null : roundFindings(known.reduce((a, b) => a + b, 0) / known.length);
	const counted = started.size >= MIN_ITEMS && peak >= journal.c && merged >= 1 && !opts.abandoned;
	// S224 AC 11: the judge's verdict decides, the tripwires override it, and no verdict is not clean. S281: nor is a
	// `stage` CI history the end check couldn't read or that never settled.
	const stageCi = stageCiOf(journal);
	const clean = counted && tripwires.length === 0 && verdict?.verdict === "clean" && (stageCi === null || stageCi.result === "read");
	return {
		id: journal.id,
		...(journal.n !== undefined ? {
			n: journal.n,
		} : {}),
		c: journal.c,
		startedAt: journal.startedAt,
		abandoned: opts.abandoned,
		itemsStarted: started.size,
		peak,
		items,
		gate,
		drain,
		merged,
		conflicts,
		duplicates,
		prs,
		findingsPerPr,
		unknownFindingsPrs,
		carriedOverPrs,
		turnCaps,
		inFlightAtEnd: [...open],
		claimsRefused,
		parks,
		setAside: [...newest].filter(([, kind]) => kind === "held").map(([id]) => id),
		tripwires,
		lateTripwires,
		verdict: verdict?.verdict ?? null,
		verdictReason: verdict?.reason ?? null,
		stageCi,
		shadows: events.filter((e) => e.kind === "shadow" && e.shadow !== undefined).map((e) =>
		{
			// The pull request is the run's own word (the item's first `pr-open`), never one the event carried.
			const { pullRequest: _carried, ...gate } = e.shadow!;
			const pr = [...prItem].find(([, item]) => item === gate.item)?.[0];
			return pr === undefined ? gate : {
				...gate,
				pullRequest: pr,
			};
		}),
		counted,
		clean,
	};
}

/**
 * The run's end-check CI result (S281): its newest `stage-ci-start` or `stage-ci` record, so only the newest read decides
 * (a `check-end` that recorded "not settled" and is run again once `stage` settled green leaves the run clean of it). A
 * start with no result after it is `not-read`, "check-end did not finish" (killed while it waited); null with neither.
 */
export function stageCiOf(journal: RunJournal): StageCiRecord | null
{
	const last = [...journal.events].reverse().find((e) => STAGE_CI_KINDS.includes(e.kind));
	if (!last)
	{
		return null;
	}
	if (last.kind === "stage-ci-start")
	{
		return {
			result: "not-read",
			reason: "check-end did not finish",
			runsRead: null,
		};
	}
	return {
		result: last.ci ?? "not-read",
		reason: last.ci === "read" ? null : last.reason ?? "no reason recorded",
		runsRead: last.runsRead ?? null,
	};
}

/** A CI record as a run entry's row and `check-end`'s warning say it: "read: …", "stage CI not read: …" or "stage CI not settled: …". */
export function stageCiText(ci: StageCiRecord | null): string
{
	if (ci === null)
	{
		return "—";
	}
	if (ci.result === "read")
	{
		return `read: ${ci.runsRead ?? 0} stage CI run${ci.runsRead === 1 ? "" : "s"} since the run started`;
	}
	return `stage CI ${ci.result === "not-settled" ? "not settled" : "not read"}: ${ci.reason ?? "no reason recorded"}`;
}

/**
 * The run judge's input (S224 AC 9; ADR-025: one builder, which `runs.ts evidence` prints): the figures of
 * {@link summarizeRun}, the one computation, that bear on whether running this many items side by side caused trouble.
 * `C` and the peak in flight, items started and merged, merge conflicts, refused claims, duplicates, turn-cap hits, parks
 * and set-asides, the drain, pre-PR findings per pull request (a pull request whose item logged none named `"unknown"`,
 * never 0), this run's tripwires, `stageCi`, the caller's one read of `stage`'s CI runs (S281, {@link readStageCi}),
 * or why it couldn't read them, and the optional `history` ({@link ModelHistory}, S314), emitted as `modelHistory`
 * whenever `history.picks > 0`. They are its evidence, not the verdict: the owner asked (2026-11-27),
 * "Can the judgment of what is clean actually be a judgment rather than be deterministic and based on outcomes? … maybe
 * it should just be something where an agent is asked the question".
 */
export function runEvidence(journal: RunJournal, findingsByPr: Record<number, number | null>, stageCi?: StageCiEvidence, history?: ModelHistory): RunEvidence
{
	const s = summarizeRun(journal, findingsByPr, {
		abandoned: false,
	});
	const started = new Set(s.items.map((i) => i.id));
	const firstItem = new Map<number, string>();
	journal.events.filter((e) => e.kind === "pr-open" && e.pr !== undefined && !firstItem.has(e.pr)).forEach((e) => firstItem.set(e.pr!, e.id ?? ""));
	const byPr: Record<number, number | "unknown"> = {};
	for (const [pr, id] of firstItem)
	{
		if (started.has(id))
		{
			byPr[pr] = findingsByPr[pr] ?? "unknown";
		}
	}
	return {
		run: s.id,
		c: s.c,
		peak: s.peak,
		itemsStarted: s.itemsStarted,
		merged: s.merged,
		conflicts: s.conflicts,
		claimsRefused: s.claimsRefused,
		duplicates: s.duplicates,
		turnCaps: s.turnCaps,
		parks: s.parks,
		setAside: s.setAside,
		drainMinutes: s.drain === null ? null : Math.round(s.drain / 60000),
		findingsByPr: byPr,
		findingsPerPr: s.findingsPerPr,
		unknownFindingsPrs: s.unknownFindingsPrs,
		carriedOverPrs: s.carriedOverPrs,
		tripwires: s.tripwires,
		...(stageCi ? {
			stageCi,
		} : {}),
		...(history && history.picks > 0 ? {
			modelHistory: history,
		} : {}),
	};
}

/**
 * Pure core of {@link modelHistory} (S314 ACs 4 & 6): deduplicates `journals` by `journal.id` (first seen wins),
 * then aggregates regular and `--trial` picks apart by task kind and model.
 *
 * For item-scoped build tasks (`story`, `bug`, `design-story`), each `findings` event (both its finding count and its
 * fix-round tally, `max(0, findingsEvents - 1)`), each item's first `pr-open`, and each `turn-cap` hit are attributed
 * strictly to the build pick instance active on that item at that event (requiring a non-empty string `e.id`), so
 * pre-pick `findings` are ignored, a reviewer or fix-round pick is never charged with the worker's defects, a PR with
 * no `findings` logged under its build pick stays unknown (uncounted, never 0), and a second build pick on the same
 * item tracks its own tally apart from the earlier build pick. A journal written before S314 has no `model-pick`
 * events and adds nothing.
 */
export function modelHistoryFromJournals(journals: readonly RunJournal[]): ModelHistory
{
	const picked: ModelHistory["picked"] = {};
	const trials: ModelHistory["trials"] = {};
	let picks = 0;

	const getBucket = (trial: boolean, task: PickTaskKind, model: PickModel): ModelStats =>
	{
		const root = trial ? trials : picked;
		let byModel = root[task];
		if (!byModel)
		{
			byModel = {};
			root[task] = byModel;
		}
		let stats = byModel[model];
		if (!stats)
		{
			stats = {
				tasks: 0,
				escalations: 0,
				clamps: 0,
				prs: 0,
				findings: 0,
				findingsPerPr: null,
				fixRounds: 0,
				turnCaps: 0,
			};
			byModel[model] = stats;
		}
		return stats;
	};

	const seenRuns = new Set<string>();
	for (const j of journals)
	{
		if (!j || typeof j.id !== "string" || seenRuns.has(j.id) || !Array.isArray(j.events))
		{
			continue;
		}
		seenRuns.add(j.id);

		interface BuildPickInstance
		{
			task: BuildTaskKind;
			model: PickModel;
			trial: boolean;
			findingsEvents: number;
			findingsSum: number;
			hasPr: boolean;
		}
		const buildPicks: BuildPickInstance[] = [];
		const latestBuildPick = new Map<string, BuildPickInstance>();
		const seenPrs = new Set<number>();
		const creditedPrIds = new Set<string>();

		for (const e of j.events)
		{
			if (!e || typeof e !== "object")
			{
				continue;
			}
			const itemId = typeof e.id === "string" && e.id !== "" ? e.id : undefined;
			if (e.kind === "model-pick"
				&& e.task !== undefined && (PICK_TASK_KINDS as readonly string[]).includes(e.task)
				&& e.model !== undefined && (PICK_MODELS as readonly string[]).includes(e.model))
			{
				const trial = e.trial === true;
				const bucket = getBucket(trial, e.task, e.model);
				picks++;
				bucket.tasks++;
				if (e.escalated === true)
				{
					bucket.escalations++;
				}
				if (e.clamped === true)
				{
					bucket.clamps++;
				}
				if (itemId !== undefined && (BUILD_TASK_KINDS as readonly string[]).includes(e.task))
				{
					const inst: BuildPickInstance = {
						task: e.task as BuildTaskKind,
						model: e.model,
						trial,
						findingsEvents: 0,
						findingsSum: 0,
						hasPr: false,
					};
					buildPicks.push(inst);
					latestBuildPick.set(itemId, inst);
				}
			}
			else if (e.kind === "turn-cap" && itemId !== undefined)
			{
				const bp = latestBuildPick.get(itemId);
				if (bp)
				{
					getBucket(bp.trial, bp.task, bp.model).turnCaps++;
				}
			}
			else if (e.kind === "findings" && itemId !== undefined)
			{
				const bp = latestBuildPick.get(itemId);
				if (bp)
				{
					bp.findingsEvents++;
					bp.findingsSum += e.count ?? 0;
				}
			}
			else if (e.kind === "pr-open" && e.pr !== undefined && !seenPrs.has(e.pr))
			{
				seenPrs.add(e.pr);
				if (itemId !== undefined && !creditedPrIds.has(itemId))
				{
					creditedPrIds.add(itemId);
					const bp = latestBuildPick.get(itemId);
					if (bp)
					{
						bp.hasPr = true;
					}
				}
			}
		}

		for (const bp of buildPicks)
		{
			const bucket = getBucket(bp.trial, bp.task, bp.model);
			if (bp.findingsEvents > 1)
			{
				bucket.fixRounds += bp.findingsEvents - 1;
			}
			if (bp.hasPr && bp.findingsEvents > 0)
			{
				bucket.prs++;
				bucket.findings += bp.findingsSum;
			}
		}
	}

	for (const root of [picked, trials])
	{
		for (const byModel of Object.values(root))
		{
			if (!byModel)
			{
				continue;
			}
			for (const stats of Object.values(byModel))
			{
				if (stats)
				{
					stats.findingsPerPr = stats.prs > 0 ? roundFindings(stats.findings / stats.prs) : null;
				}
			}
		}
	}

	return {
		picks,
		picked,
		trials,
	};
}

/** Read a single run journal file, returning undefined if missing or unreadable. */
function readJournalSafe(path: string): RunJournal | undefined
{
	try
	{
		return JSON.parse(readFileSync(path, "utf8")) as RunJournal;
	}
	catch
	{
		return undefined;
	}
}

/**
 * Build the cross-run model-picker history from `runsDir` (S314 ACs 4 & 6): reads any `extraJournals`
 * (such as an explicit `--journal` passed to `runs.ts evidence`), then the open run journal via
 * {@link openJournalIn} (skipping `runs/between/`), then every ended journal in `<runsDir>/ended/*.json`.
 * Deduplicates by `journal.id` with precedence `extraJournals` > open journal > `ended/*.json` so a stale
 * ended copy never shadows a fresher explicit or open journal.
 */
export function modelHistory(runsDir: string, extraJournals: readonly RunJournal[] = []): ModelHistory
{
	const journals: RunJournal[] = [...extraJournals];
	const open = openJournalIn(runsDir);
	if (open !== undefined)
	{
		const j = readJournalSafe(open);
		if (j)
		{
			journals.push(j);
		}
	}
	const ended = join(runsDir, "ended");
	if (existsSync(ended))
	{
		for (const f of readdirSync(ended).filter((name) => name.endsWith(".json")).sort())
		{
			const j = readJournalSafe(join(ended, f));
			if (j)
			{
				journals.push(j);
			}
		}
	}
	return modelHistoryFromJournals(journals);
}

/**
 * How long `check-end` waits for `stage`'s CI to settle (S281): 30 minutes. The run's last merge usually leaves `stage`'s CI
 * running when `check-end` starts, and a `stage` push's CI (every task, fresh) took 5 to 12 minutes in late November 2026, so
 * 30 minutes covers one run queued behind another; past it the run is recorded "stage CI not settled", not clean, rather
 * than waiting on a stuck runner. A foreground Bash call is stopped well before it, so run-backlog step 6 runs
 * `scripts/audit.sh run` (which calls `check-end`) in the background.
 */
export const STAGE_CI_WAIT_MS = 30 * 60_000;
/** How often `check-end` reads `stage`'s CI again while it waits (S281): about once a minute. */
export const STAGE_CI_POLL_MS = 60_000;

/** The conclusions that make a `stage` CI run red (S281), the latest attempt's as REST reports it; `cancelled`, `skipped`, `neutral` and the rest are not. */
const RED_CONCLUSIONS = ["failure", "timed_out", "startup_failure"];

/** One workflow run as GitHub's REST API lists it: the fields {@link stageCiRuns} reads. */
export interface RestWorkflowRun
{
	id: number;
	html_url?: string;
	head_branch?: string | null;
	head_sha?: string;
	event?: string;
	status?: string | null;
	conclusion?: string | null;
	run_attempt?: number;
	created_at?: string;
}

/** One page of `GET /repos/{owner}/{repo}/actions/workflows/ci.yml/runs`. */
export interface RestRunsPage
{
	total_count?: number;
	workflow_runs?: RestWorkflowRun[];
}

/** A `stage` CI run as a run's evidence and tripwires name it. */
export interface CiRun
{
	id: number;
	url: string;
	headSha: string;
	createdAt: string;
	/** `completed` once settled; `queued`, `in_progress`, `waiting` and the like while not. */
	status: string;
	/** The latest attempt's conclusion; null while it runs. */
	conclusion: string | null;
	attempt: number;
}

/** What {@link stageCiRuns} read: the red runs, those not settled, and how many runs it read. */
export interface StageCiRuns
{
	red: CiRun[];
	inProgress: CiRun[];
	read: number;
}

/**
 * The start of the second `startedAt` falls in: GitHub's `created_at` has whole seconds, so a run created in the run's
 * first second is read, never passed over for the milliseconds the journal's time carries.
 */
const startSecond = (startedAt: string) => Math.floor(ms(startedAt) / 1000) * 1000;

/**
 * `stage`'s CI runs since a run started (S281 AC 1; ADR-025: the one reading, which `check-end` and `evidence` both call).
 * The owner, 2026-11-30, asked whether the end-of-run check should look at CI history itself instead of relying on someone
 * logging a tripwire: "Yes, check CI (Recommended)". Pure: it takes GitHub's REST answer for the CI workflow's runs, every
 * page of `GET /repos/{owner}/{repo}/actions/workflows/ci.yml/runs?branch=stage&event=push&created=>=<start>` as
 * {@link readStageCi} fetches it through `gh api` (REST; Claude Code sessions reach no GraphQL), and the run's `startedAt`.
 * It reads a run that is on `stage`, a push, and created at or after `startedAt` (to the second, `created_at` having no
 * milliseconds; a run created a second before is not read), each once by its ID (a run that moved between two pages while
 * they were read counts once, its later copy standing). Red is a settled run whose conclusion is `failure`, `timed_out` or
 * `startup_failure`: the latest attempt's, as REST reports it, so a run re-run to green reads green. A `cancelled` or
 * `skipped` run is not red; a run not yet `completed` is in progress, never green. Offline handling is the caller's: this
 * reads only what it is given.
 */
export function stageCiRuns(pages: RestRunsPage[], startedAt: string): StageCiRuns
{
	const from = startSecond(startedAt);
	const byId = new Map<number, CiRun>();
	for (const run of pages.flatMap((p) => p?.workflow_runs ?? []))
	{
		if (run.head_branch !== "stage" || run.event !== "push" || !(ms(run.created_at ?? "") >= from))
		{
			continue;
		}
		byId.set(run.id, {
			id: run.id,
			url: run.html_url ?? String(run.id),
			headSha: run.head_sha ?? "",
			createdAt: run.created_at ?? "",
			status: run.status ?? "",
			conclusion: run.conclusion ?? null,
			attempt: run.run_attempt ?? 1,
		});
	}
	const runs = [...byId.values()];
	return {
		red: runs.filter((r) => r.status === "completed" && RED_CONCLUSIONS.includes(r.conclusion ?? "")),
		inProgress: runs.filter((r) => r.status !== "completed"),
		read: runs.length,
	};
}

/**
 * The CI run a tripwire's ref names (S281 AC 3), as its ID: a bare ID, or a URL ending `/actions/runs/<id>`, with or
 * without an `/attempts/<n>` or `/job/<n>` tail (a query or fragment ignored). Undefined for any other ref (`#<pull request>`),
 * so `check-end` logs a red run once whether it was logged by hand or by an earlier `check-end`.
 */
export function ciRunId(ref: string): string | undefined
{
	const t = ref.trim();
	if (/^\d+$/.test(t))
	{
		return t;
	}
	return /\/actions\/runs\/(\d+)(?:\/(?:attempts|job)\/\d+)?\/?(?:[?#].*)?$/.exec(t)?.[1];
}

/** `owner/repo` from a GitHub remote URL (`https://github.com/owner/repo(.git)`, `git@github.com:owner/repo.git`, `ssh://git@github.com/…`), or undefined. */
export function repoFromRemote(url: string): string | undefined
{
	const m = /^(?:https?:\/\/(?:[^@/]+@)?github\.com\/|git@github\.com:|ssh:\/\/git@github\.com\/)([^/\s]+)\/([^/\s]+?)(?:\.git)?\/?$/.exec(url.trim());
	return m ? `${m[1]}/${m[2]}` : undefined;
}

/** What the CLI reaches the world through (S281), injected so tests never reach GitHub, git's remote or the clock. */
export interface RunsIo
{
	/** `gh` itself (github.ts `ghRunner`). */
	gh: GhRunner;
	/** `git` in the checkout the command runs in; its stdout, trimmed. Throws when git fails. */
	git: (args: string[]) => string;
	now: () => number;
	sleep: Sleep;
}

/** The real world: `gh`, `git`, the wall clock and a blocking sleep (the CLI is a sequential script). */
export const realIo: RunsIo = {
	gh: ghRunner,
	// A fetch that hangs on the network fails after two minutes instead of holding the end check (read as not read).
	git: (args) => execFileSync("git", args, {
		encoding: "utf8",
		stdio: ["ignore", "pipe", "pipe"],
		timeout: 120_000,
	}).trim(),
	now: () => Date.now(),
	sleep: sleepSync,
};

/** Why `stage`'s CI could not be read; its message is the reason the journal records. */
class StageCiUnread extends Error
{
	override name = "StageCiUnread";
}

/** An error's first meaningful line: a failed command's stderr when it has one, else its message. */
function firstLine(e: unknown): string
{
	const err = e as { stderr?: unknown;
		message?: unknown };
	const text = (typeof err.stderr === "string" && err.stderr.trim()) || (typeof err.message === "string" ? err.message : String(e));
	return text.split("\n").map((l) => l.trim()).find(Boolean) ?? text;
}

/** The reason a read failed: a non-2xx answer as github.ts `ok` names it, ours as written, anything else as `gh failed: …`. */
function unreadReason(e: unknown): string
{
	return e instanceof GithubError || e instanceof StageCiUnread ? e.message : `gh failed: ${firstLine(e)}`;
}

/** The repository the checkout's `origin` remote names (never a hard-coded name). */
function originRepo(io: RunsIo): string
{
	let url: string;
	try
	{
		url = io.git(["remote", "get-url", "origin"]);
	}
	catch (e)
	{
		throw new StageCiUnread(`the checkout has no origin remote (${firstLine(e)})`);
	}
	const repo = repoFromRemote(url);
	if (!repo)
	{
		throw new StageCiUnread(`origin (${url}) is not a GitHub repository`);
	}
	return repo;
}

/** The commit `origin/stage` points at after a `git fetch`. */
function stageHead(io: RunsIo): string
{
	try
	{
		io.git(["fetch", "--quiet", "origin", "stage"]);
		return io.git(["rev-parse", "origin/stage"]);
	}
	catch (e)
	{
		throw new StageCiUnread(`git fetch origin stage failed (${firstLine(e)})`);
	}
}

/** Every page of ci.yml's push runs on `stage` created since the run's start (github.ts `request`, `ok` and `nextPage`). */
function stagePages(io: RunsIo, repo: string, startedAt: string): RestRunsPage[]
{
	const since = new Date(startSecond(startedAt)).toISOString().replace(/\.\d+Z$/, "Z");
	let path: string | undefined = `repos/${repo}/actions/workflows/ci.yml/runs?branch=stage&event=push&created=${encodeURIComponent(`>=${since}`)}&per_page=100`;
	const pages: RestRunsPage[] = [];
	while (path)
	{
		const response = request(io.gh, "GET", path, [], io.sleep);
		pages.push(ok<RestRunsPage | null>(response, "reading stage's CI runs") ?? {});
		path = nextPage(response.headers);
	}
	return pages;
}

/** Whether ci.yml has a push run on `stage` for `sha`, whenever it was created. */
function headRunExists(io: RunsIo, repo: string, sha: string): boolean
{
	const page = ok<RestRunsPage | null>(request(io.gh, "GET", `repos/${repo}/actions/workflows/ci.yml/runs?branch=stage&event=push&head_sha=${sha}&per_page=100`, [], io.sleep),
		"reading the CI run of stage's head");
	return (page?.workflow_runs ?? []).some((r) => r.head_sha === sha);
}

/** {@link readStageCi}'s answer: read (every run counted), not settled at the limit (with the reason), or not read (with the reason). */
export type StageCiRead = ({ result: "read" } & StageCiRuns) | ({ result: "not-settled";
	reason: string } & StageCiRuns) | { result: "not-read";
		reason: string;
		/** The red runs an earlier read in the same wait found, still logged. */
		red: CiRun[] };

/**
 * Read `stage`'s CI runs since `startedAt` through `gh api` (S281 ACs 2 and 4): the repository from the checkout's `origin`
 * remote, every page through github.ts `request` (which waits out a secondary rate limit) and `nextPage`, read by
 * {@link stageCiRuns}. With `settle` (`check-end`) it first fetches `origin/stage` and notes its head commit, then reads
 * again every {@link STAGE_CI_POLL_MS} until every run created before it began has settled and a run exists for that head
 * commit (looked up by its `head_sha`, whenever created: GitHub creates a push's run a few seconds after the push, and
 * without the wait a run whose last merge landed just before `check-end` would read green before that merge's CI
 * existed); at {@link STAGE_CI_WAIT_MS} it gives up, `not-settled`, naming each run still in progress or the head commit.
 * Without `settle` (`evidence`) it reads once. `gh` missing or unauthenticated, the network refusing, a non-2xx answer,
 * or no GitHub `origin` gives `not-read` with the reason: never an exception, since the run can still be recorded offline.
 */
export function readStageCi(io: RunsIo, startedAt: string, opts: { settle: boolean;
	waitMs?: number;
	pollMs?: number }): StageCiRead
{
	const waitMs = opts.waitMs ?? STAGE_CI_WAIT_MS;
	const begin = io.now();
	let red: CiRun[] = [];
	try
	{
		const repo = originRepo(io);
		const head = opts.settle ? stageHead(io) : undefined;
		let headSeen = head === undefined;
		for (;;)
		{
			const runs = stageCiRuns(stagePages(io, repo, startedAt), startedAt);
			red = runs.red;
			headSeen ||= headRunExists(io, repo, head!);
			// A run created after `check-end` began is not waited for (a later push isn't this run's), unless it is the head's.
			const pending = opts.settle ? runs.inProgress.filter((r) => ms(r.createdAt) <= begin || r.headSha === head) : [];
			if (headSeen && pending.length === 0)
			{
				return {
					result: "read",
					...runs,
				};
			}
			if (io.now() - begin >= waitMs)
			{
				const why = [
					...pending.map((r) => `run ${r.id} ${r.url} still ${r.status}`),
					...(headSeen ? [] : [`no CI run for origin/stage's head ${head}`]),
				];
				return {
					result: "not-settled",
					reason: `${why.join("; ")} after ${Math.round(waitMs / 60_000)} minutes`,
					...runs,
				};
			}
			io.sleep(opts.pollMs ?? STAGE_CI_POLL_MS);
		}
	}
	catch (e)
	{
		return {
			result: "not-read",
			reason: unreadReason(e),
			red,
		};
	}
}

/** A read as the judge's evidence (S281 AC 5): the runs, or `notRead` with the reason. */
export function stageCiEvidence(read: StageCiRead): StageCiEvidence
{
	return read.result === "not-read" ? {
		notRead: read.reason,
	} : {
		read: read.read,
		red: read.red,
		inProgress: read.inProgress,
	};
}

/**
 * The journal records one finished read adds (S281 AC 3), pure: a `red-stage` tripwire for each red run the journal doesn't
 * already hold one for this run (refs compared by {@link ciRunId}, so a run logged by hand as its bare ID or its URL with a
 * tail is not logged twice), stamped `at` (when `check-end` began reading: the wait never moves the run's end, though a
 * tripwire, like one logged by hand then, moves it to that moment), then the `stage-ci` result record, stamped `now`. A read
 * that found no `stage` run at all in a run that merged something is recorded `not-read`, since each merge pushes to `stage`
 * and starts a CI run: a wrong filter or a token that can't see the runs must not pass as a green history. `read` is the
 * result as recorded.
 */
export function stageCiEvents(journal: RunJournal, read: StageCiRead, at: string, now: string): { logged: CiRun[];
	events: RunEvent[];
	read: StageCiRead }
{
	if (read.result === "read" && read.read === 0 && journal.events.some((e) => e.kind === "merged"))
	{
		read = {
			result: "not-read",
			reason: "no stage CI run read since the run started, though the run merged into stage",
			red: [],
		};
	}
	// Only this run's own: a red-stage logged here for an earlier run (`--run`) marks that run, not this one.
	const held = new Set(journal.events.filter((e) => e.kind === "tripwire" && e.tripwire === "red-stage" && (e.run === undefined || e.run === journal.id))
		.map((e) => ciRunId(e.ref ?? "")).filter(Boolean));
	const logged = read.red.filter((r) => !held.has(String(r.id)));
	return {
		logged,
		read,
		events: [
			...logged.map((r): RunEvent => ({
				kind: "tripwire",
				tripwire: "red-stage",
				ref: r.url,
				at,
			})),
			{
				kind: "stage-ci",
				ci: read.result,
				...(read.result === "read" ? {} : {
					reason: read.reason,
				}),
				...(read.result === "not-read" ? {} : {
					runsRead: read.read,
				}),
				at: now,
			},
		],
	};
}

/**
 * `check-end`'s CI read (S281 ACs 3–4): a `stage-ci-start` record, the read ({@link readStageCi} with `settle`), then the
 * tripwires and result record ({@link stageCiEvents}), each write under the claims lock on a freshly read journal, so an
 * event logged meanwhile is kept. Prints each tripwire it logged; warns on stderr when the history was not read or not settled.
 */
function checkStageCi(journalPath: string, runs: string, startedAt: string, io: RunsIo): void
{
	// The claims lock is the runs folder's (`runs`), whichever run's journal this is.
	const append = (add: (j: RunJournal) => RunEvent[]) => withRunsLock(runs, () =>
	{
		const j = JSON.parse(readFileSync(journalPath, "utf8")) as RunJournal;
		j.events.push(...add(j));
		writeJournalFile(journalPath, j);
	});
	const at = new Date(io.now()).toISOString();
	append(() => [{
		kind: "stage-ci-start",
		at,
	}]);
	const read = readStageCi(io, startedAt, {
		settle: true,
	});
	let logged: CiRun[] = [];
	let recorded: StageCiRead = read;
	append((j) =>
	{
		const out = stageCiEvents(j, read, at, new Date(io.now()).toISOString());
		logged = out.logged;
		recorded = out.read;
		return out.events;
	});
	logged.forEach((r) => console.log(`runs.ts check-end: logged a red-stage tripwire for stage CI run ${r.id} (${r.conclusion}): ${r.url}`));
	if (recorded.result === "read")
	{
		console.log(`runs.ts check-end: read ${recorded.read} stage CI run${recorded.read === 1 ? "" : "s"} since the run started; ${recorded.red.length} red`);
	}
}

/**
 * The next run's `C` from the run entries, newest first (S158 AC 5): 3 when the newest counted run was at 3
 * and clean, or the newest two counted runs were both at 2 and clean; otherwise 2. So an unclean run at 3
 * sends the next run back to 2, and it climbs again only after two more clean counted runs at 2 (owner,
 * 2026-11-20: "Drop back to 2 (Recommended)"). Uncounted runs are passed over; never above 3.
 */
export function concurrencyFromRuns(newestFirst: RunRecord[]): 2 | 3
{
	const [a, b] = newestFirst.filter((r) => r.counted);
	if (a?.c === 3 && a.clean)
	{
		return 3;
	}
	return a?.c === 2 && a.clean && b?.c === 2 && b.clean ? 3 : 2;
}

/**
 * A run entry's record, from its ledger entry. `all` are the run entries read beside it: one that records a tripwire for
 * this run (a revert or escape found after this entry was written, logged in a later run with `--run`; ledger.ts
 * `lateTripwireRuns`) makes this record not clean, so a later run never rises to 3 on it (S224 AC 10).
 */
export function runRecordOf(entry: LedgerEntry, all: LedgerEntry[] = []): RunRecord
{
	const tripped = entry.run !== undefined && all.some((e) => e.lateTripwireRuns?.includes(entry.run!));
	return {
		id: entry.run,
		c: entry.runC ?? 2,
		counted: entry.counted ?? false,
		clean: (entry.clean ?? false) && !tripped,
		findingsPerPr: entry.findingsPerPr ?? null,
	};
}

const minutes = (d: number | null) => (d === null ? "—" : String(Math.round(d / 60000)));
const yesNo = (b: boolean) => (b ? "yes" : "no");

/** One table cell's text: a pipe escaped and line breaks folded, so a judge's reason can't break the row. */
const cell = (text: string) => text.replace(/\s*\n\s*/g, " ").replace(/\|/g, "\\|");
/**
 * Tripwires as a row's text: `<kind> <ref>`, with `(for <run>)` for an earlier run's; "none" when there are none. The ref
 * goes through {@link cell}: `run event tripwire` refuses a line break or `|` in one, but a journal can be edited by hand.
 */
const tripwireList = (hits: TripwireHit[]) => hits.map((h) => `${h.kind} ${cell(h.ref)}${h.run ? ` (for ${h.run})` : ""}`).join("; ") || "none";

/**
 * The run entry's Markdown, from its heading down (`audit.sh run` writes it). Rows ledger.ts reads: C, Counted, Clean,
 * Findings per pull request ("none" with no pull request, "unknown" with no recorded findings), Turn-cap hits, and
 * Tripwires for earlier runs (S224). The judge's verdict and reason and the evidence rows sit beside the older figures,
 * and Stage CI (S281, {@link stageCiText}): what the end check read of `stage`'s CI, "—" for a run recorded before it.
 * Last, one `Shadow gate` row per finishing gate the run's items ran (S226, shadow-result.ts shadowRow), which ledger.ts
 * reads back for the shadow trial's report (verify-shadow.ts); none when no gate logged one.
 */
export function renderRunEntry(s: RunSummary, meta: { date: string;
	stamp: string;
	head: string }): string
{
	const total = (pick: (i: ItemTimes) => number | null) => s.items.reduce((sum, i) => sum + (pick(i) ?? 0), 0);
	const lines = [
		`## ${meta.date} — run ${s.id}`,
		"",
		"| | |",
		"|---|---|",
		"| Entry | a /run-backlog run's record (S158): what it ran side by side, where its time went, and whether it ran clean |",
		`| Captured (UTC) | \`${meta.stamp}\` |`,
		`| HEAD at capture | ${meta.head} |`,
		`| Started | \`${s.startedAt}\` |`,
		`| N | ${s.n ?? "—"} |`,
		`| C | ${s.c} |`,
		`| Items started | ${s.itemsStarted} |`,
		`| Peak in flight (non-barrier) | ${s.peak} |`,
		`| Merged | ${s.merged} |`,
		`| Pull requests | ${s.prs.map((p) => `#${p}`).join(", ") || "none"} |`,
		`| Findings per pull request | ${s.findingsPerPr !== null ? String(s.findingsPerPr) : s.prs.length > s.carriedOverPrs ? "unknown" : "none"} |`,
		`| Pull requests with unknown findings | ${s.unknownFindingsPrs} |`,
		`| Carried-over pull requests (not measured) | ${s.carriedOverPrs} |`,
		`| Record conflicts | ${s.conflicts} |`,
		`| Duplicate implementations | ${s.duplicates} |`,
		`| Claims refused | ${s.claimsRefused} |`,
		`| Parked | ${s.parks.join(", ") || "none"} |`,
		`| Set aside | ${s.setAside.join(", ") || "none"} |`,
		`| Drain (active minutes) | ${minutes(s.drain)} |`,
		`| Build (active minutes, all items) | ${minutes(total((i) => i.build))} |`,
		`| Merge wait (active minutes, all items) | ${minutes(total((i) => i.mergeWait))} |`,
		`| Owner wait (active minutes, all items) | ${minutes(total((i) => i.ownerWait))} |`,
		`| Gate (active minutes) | ${minutes(s.gate)} |`,
		`| Turn-cap hits | ${formatHits(s.turnCaps)} |`,
		`| Tripwires | ${tripwireList(s.tripwires)} |`,
		`| Tripwires for earlier runs | ${tripwireList(s.lateTripwires)} |`,
		`| Stage CI | ${cell(stageCiText(s.stageCi))} |`,
		`| Judge's verdict | ${s.verdict ?? "none"} |`,
		`| Judge's reason | ${s.verdictReason === null ? "—" : cell(s.verdictReason)} |`,
		`| Abandoned | ${yesNo(s.abandoned)} |`,
		`| Counted | ${yesNo(s.counted)} |`,
		`| Clean | ${yesNo(s.clean)} |`,
		...s.shadows.map(shadowRow),
		"",
		"**Items** (active minutes)",
		"",
		"| Item | Build | Merge wait | Owner wait | Note |",
		"|---|---|---|---|---|",
		...s.items.map((i) => `| ${i.id} | ${minutes(i.build)} | ${minutes(i.mergeWait)} | ${minutes(i.ownerWait)} | ${[i.barrier ? "barrier" : "", i.stillParked ? "still parked" : ""].filter(Boolean).join(", ") || "—"} |`),
	];
	return `${lines.join("\n")}\n`;
}

/** What {@link reviewState} found for one review inside a run. */
export interface ReviewState
{
	review: TrackedReview;
	due: boolean;
	/** The tracker's newest `review-score` for this review since it last started in the run, if any. */
	latest?: RunEvent;
	/** Stories merged since this review last started in the run, or since the run started. */
	merged: string[];
	/** Why the ceiling forces the review: the item count reached, and each rule, ADR or gate change passed in. */
	ceiling: string[];
}

/**
 * Whether a review is due inside a `/run-backlog` run (run-backlog step 2, "Reviews inside a run"), where the
 * review tracker's judgment replaces the 6-story count (owner, 2026-11-24: "rather than scheduling them by event
 * or item count, a super light agent simply tracks how important each review type is over the lifetime of the
 * run. Then if it exceeds its own judged threshold for the importance of a given review, it inserts it into the
 * plan"). Due when the newest `review-score` for it since its last `review-start` crossed its threshold, or the
 * ceiling holds: {@link REVIEW_CEILING_ITEMS} stories merged since that start (or the run's), or any entry in
 * `changed` (a rule, ADR or `pnpm verify` change since that start, {@link reviewBase}, which the caller reads from git).
 * Only a story's merge counts (see isStory).
 */
export function reviewState(journal: RunJournal, review: TrackedReview, changed: string[]): ReviewState
{
	const events = journal.events;
	let from = 0;
	events.forEach((e, i) =>
	{
		if (e.kind === "review-start" && e.review === review)
		{
			from = i + 1;
		}
	});
	const since = events.slice(from);
	const latest = [...since].reverse().find((e) => e.kind === "review-score" && e.review === review);
	const merged = [...new Set(since.filter((e) => e.kind === "merged" && isStory(e.id)).map((e) => e.id!))];
	const ceiling = [
		...(merged.length >= REVIEW_CEILING_ITEMS ? [`${merged.length} stories merged since the ${review} review last ran in this run (the ceiling is ${REVIEW_CEILING_ITEMS})`] : []),
		...changed.map((c) => `${c} changed`),
	];
	return {
		review,
		due: ceiling.length > 0 || latest?.due === true,
		...(latest ? {
			latest,
		} : {}),
		merged,
		ceiling,
	};
}

/** {@link reviewState} as the debt scripts print it, one line each. */
export function formatReviewState(journalId: string, s: ReviewState): string
{
	const name = s.review === "backlog" ? "backlog review" : "doc parity review";
	const score = s.latest
		? `the review tracker's newest score is ${s.latest.score}/10 against its threshold ${s.latest.threshold}${s.latest.id ? `, after ${s.latest.id}` : ""} (${s.latest.at}): ${s.latest.due ? "due" : "not due"}. Its reason and focus: ${s.latest.reason}`
		: "the review tracker has scored nothing since it last ran (or since the run started)";
	return [
		`${s.review === "backlog" ? "review" : "parity"}: inside run ${journalId}, the ${name} is ${s.due ? "due" : "not due"} by the review tracker and its ceiling (run-backlog step 2, "Reviews inside a run"), not by the 6-story count.`,
		`  - ${score}`,
		`  - ceiling: ${s.merged.length} of ${REVIEW_CEILING_ITEMS} stories merged since it last ran in this run${s.merged.length > 0 ? ` (${s.merged.join(", ")})` : ""}`,
		...s.ceiling.map((c) => `  - ceiling reached: ${c}`),
	].join("\n");
}

/**
 * How far a run has got through its plan (S221; owner, 2026-11-25: "During run-backlog runs, can you print out an
 * ASCII-style progress bar … which makes it easy for me to see progress % based on the number of things finished so far").
 * Every list keeps planned order: the order the `plan` events named the items, then any item never planned in the order
 * its first item event came.
 */
export interface RunProgress
{
	/** Every item the run plans to finish, set-aside ones included: each a `plan` event named, and each with any item event. */
	planned: string[];
	/** Newest item event `merged`. */
	finished: string[];
	/** Newest item event any other than `merged`, `park` or `held` (`item-start`, `resume`, `pr-open`, `ready`, `turn-cap`, …), with no park holding. */
	inFlight: string[];
	/**
	 * Parked, with no `resume`, `item-start`, `merged` or `held` since: still in the total, since a parked item is still the
	 * run's to finish once the owner answers.
	 */
	parked: string[];
	/** Newest item event `held` (an arbiter's hold, or a bug found closed): out of the total, since the run won't finish it. */
	setAside: string[];
	/** Planned, with no item event yet, in the order the `plan` events named them. */
	next: string[];
	/** The percentage's denominator: planned less set aside. */
	total: number;
	/** finished ÷ total, rounded down to a whole number; 0 when the total is 0. */
	percent: number;
	/** The items this run started (claims.ts runStarted, S308 AC 1): what the run's `n` or `--started` caps. */
	started: string[];
	/** How many items a count run was started for (`run start --n`), omitted on target runs. */
	n?: number;
	/** Run mode (S313): `count` (default for pre-S313 journals), `through`, or `chain`. */
	mode: RunMode;
	/** Target item ID for `through` and `chain` runs (S313). */
	target?: string;
	/** Configured limits with how much of each is used (S313 AC 4, run-limits.ts limitStatuses). */
	limits: LimitStatus[];
}

/**
 * The run's progress from its journal (S221 AC 1; ADR-025: the one computation, which `runs.ts progress` only prints).
 * Delegates item-state grouping to `run-limits.ts runItemStates` so progress display and `--resolved` enforcement never
 * diverge. **Planned** is every ID a `plan` event names (logged at `run start` and whenever the plan grows) plus every
 * ID with an item event (a kind in `RUN_ITEM_KINDS`), so a `merged` for an item never planned (a pull request carried
 * over from an earlier run) still counts once on both sides of the fraction, and finished can never exceed planned.
 * **Finished** is an item whose newest item event is `merged`. Only item events set an item's state: `claim`,
 * `claim-refused` and the review tracker's `review-score` and `review-start` also carry an item's ID, but the journal logs a
 * `review-score` for an item right after its `merged` (and a `claim` can follow a `resume`), so reading them as the item's
 * newest event would move a finished item back to in flight. Nor does a `shadow` (S226): verify.sh logs it for whatever
 * item branch ran a finishing gate while the run was open, a record of the gate rather than a step of the item, so it
 * neither plans an item nor moves one. The one exception is a **park**, which holds until a `resume`,
 * `item-start`, `merged` or `held`: a parked design match is reviewed, its `findings` logged and its checkpoint's pull
 * request opened (`pr-open`) after the park (run-backlog step 4), and a `turn-cap`, `needs-lead`, `ready`, `conflict` or
 * `duplicate` can follow one too, none of which means work has restarted. A `resume` moves the item back to in flight; a `held` item
 * leaves the total, so a run whose other items all merge reaches 100%.
 */
export function runProgress(journal: RunJournal, opts: { now?: string | Date;
	usagePct?: number } = {}): RunProgress
{
	const {
		planned, finished, inFlight, parked, setAside, next,
	} = runItemStates(journal);
	const total = planned.length - setAside.length;
	return {
		planned,
		finished,
		inFlight,
		parked,
		setAside,
		next,
		total,
		percent: total === 0 ? 0 : Math.floor((finished.length * 100) / total),
		started: runStarted(journal),
		...(journal.n !== undefined ? {
			n: journal.n,
		} : {}),
		mode: runModeOf(journal),
		...(journal.target !== undefined ? {
			target: journal.target,
		} : {}),
		limits: limitStatuses(journal, opts.now ?? new Date(), opts.usagePct),
	};
}

/** The progress bar's width in cells: one cell per 5%, so the bar fills a cell only when the percentage reaches it. */
const BAR_CELLS = 20;

/**
 * {@link runProgress} as `runs.ts progress` prints it (S221 AC 2, S313 AC 4): plain text the coordinator puts in a
 * fenced code block, so it reads the same in a terminal and in the Claude app. The look is the owner's for this run
 * (2026-11-25: "Use ▶, a █/░ bar, merged/total and %, then ✅ done, 🔨 now, ⏸ parked and ⏳ next"): a ▶ marker line
 * naming the mode and target when present, the 20-cell bar with finished / total and the percentage, each configured
 * limit with how much of it is used (`started X of N`, `resolved X of N`, `elapsed …`, `until …`, `usage …`, or
 * `started X` when a target run has no limits), a line each for done, in flight, parked and set aside only when it
 * has items, the next items (`none` when nothing is left to start), and a closing rule line that sets it apart while
 * scrolling. No ANSI colour codes, which the Claude app shows as text.
 */
export function renderProgress(runId: string, p: RunProgress): string
{
	const full = Math.floor(p.percent / (100 / BAR_CELLS));
	const list = (label: string, ids: string[]) => (ids.length > 0 ? [`${label}: ${ids.join(", ")}`] : []);
	const limitLines = p.limits.length > 0 ? p.limits.map((l) => l.text) : [`started ${p.started.length}`];
	return [
		`▶ run ${runId} (${p.mode}${p.target ? ` → ${p.target}` : ""})`,
		`${"█".repeat(full)}${"░".repeat(BAR_CELLS - full)}  ${p.finished.length} / ${p.total} merged  ${p.percent}%`,
		...limitLines,
		...list("✅ done", p.finished),
		...list("🔨 now", p.inFlight),
		...list("⏸ parked", p.parked),
		...list("➖ set aside", p.setAside),
		`⏳ next: ${p.next.length > 0 ? p.next.join(", ") : "none"}`,
		"─".repeat(40),
		"",
	].join("\n");
}

/** The key one turn-cap hit is matched by, wherever it is read: the item and the event's time. */
const hitKey = (h: TurnCapHit) => `${h.id}@${h.at}`;

/**
 * The turn-cap hits still making a backlog review due (S158 AC 7): every hit read (run entries, the live
 * journal, ended journals; the same `(id, at)` from more than one place is one hit) that no backlog review
 * entry lists, grouped by item in first-seen order. Only a review clears a hit: a skip or answers entry never does.
 * Only a story's hit counts: a bug's turn cap is never drift (CLAUDE.md), so one read from anywhere is passed over.
 */
export function unlistedTurnCaps(read: TurnCapHit[], reviews: LedgerEntry[]): Map<string, string[]>
{
	const listed = new Set(reviews.filter((e) => e.kind === "review" && e.review === "backlog").flatMap((e) => e.turnCaps ?? []).map(hitKey));
	const seen = new Set<string>();
	const due = new Map<string, string[]>();
	for (const h of read)
	{
		const key = hitKey(h);
		if (!/^S\d+$/.test(h.id) || seen.has(key) || listed.has(key))
		{
			continue;
		}
		seen.add(key);
		due.set(h.id, [...(due.get(h.id) ?? []), h.at]);
	}
	return due;
}

/** The turn-cap hits in a journal file, or none when it is unreadable. */
function journalHits(path: string): TurnCapHit[]
{
	try
	{
		const j = JSON.parse(readFileSync(path, "utf8")) as RunJournal;
		return j.events.filter((e) => e.kind === "turn-cap" && e.id).map((e) => ({
			id: e.id!,
			at: e.at,
		}));
	}
	catch
	{
		return [];
	}
}

/** The run IDs of the ended journals in `<runs>/ended/` that `recorded` lacks, oldest first. */
function unrecordedEnded(runs: string, recorded: Set<string | undefined>): string[]
{
	const ended = join(runs, "ended");
	return existsSync(ended) ? readdirSync(ended).filter((f) => f.endsWith(".json")).map((f) => f.slice(0, -".json".length)).filter((id) => !recorded.has(id)).sort() : [];
}

/** The runs folder for the product checkout at the working directory (backlog-dir.ts runState: the backlog's, or the container's own). */
function runsFolder(): string
{
	return runState(process.cwd()).runs;
}

/** The hits a `review-debt.sh --json` report holds, from its `turn-cap` events. */
export function debtHits(report: { events?: { kind: string;
	id?: string;
	hits?: string[] }[] }): TurnCapHit[]
{
	return (report.events ?? []).filter((e) => e.kind === "turn-cap" && e.id).flatMap((e) => (e.hits ?? []).map((at) => ({
		id: e.id!,
		at,
	})));
}

/** The CLI (the file's header); `io` is injected so tests drive `check-end` and `evidence` with no network (S281). */
export function main(argv: string[], io: RunsIo = realIo): number
{
	const { values, positionals } = parseArgs({
		args: argv,
		allowPositionals: true,
		options: {
			"audit": {
				type: "string",
			},
			"journal": {
				type: "string",
			},
			"date": {
				type: "string",
			},
			"stamp": {
				type: "string",
			},
			"head": {
				type: "string",
			},
			"abandoned": {
				type: "boolean",
			},
			"run-dir": {
				type: "string",
			},
			"debt-json": {
				type: "string",
			},
			"rerecord": {
				type: "boolean",
			},
			"review": {
				type: "string",
			},
			"changed": {
				type: "string",
				multiple: true,
			},
			"now": {
				type: "string",
			},
			"usage": {
				type: "string",
			},
		},
	});
	// The resolver's ledger when no --audit names one (S293): today's docs/v3/AUDIT.md, or the backlog checkout's.
	const audit = values.audit ?? ledgerPathFor(process.cwd());
	// The run entries oldest first by run ID (`R<start stamp>`), one per run, its newest entry standing.
	const runs = () =>
	{
		const byRun = new Map<string, LedgerEntry>();
		for (const e of readLedger(audit).filter((x) => x.kind === "run"))
		{
			byRun.set(e.run ?? "", e);
		}
		return [...byRun.values()].sort((a, b) => (a.run ?? "").localeCompare(b.run ?? ""));
	};
	const readJournal = () => JSON.parse(readFileSync(values.journal ?? "", "utf8")) as RunJournal;
	switch (positionals[0])
	{
		case "concurrency":
		{
			const entries = runs();
			// A run that ended without its entry in the backlog's ledger (its entry commit unpushed or set aside, or never
			// written) may be the newest: never move to 3 without it.
			const missing = unrecordedEnded(values["run-dir"] ?? runsFolder(), new Set(entries.map((e) => e.run)));
			if (missing.length > 0)
			{
				console.error(`runs.ts concurrency: 2, since ended run ${missing.join(", ")} has no entry in the ledger`);
				console.log(2);
				return 0;
			}
			console.log(concurrencyFromRuns([...entries].reverse().map((e) => runRecordOf(e, entries))));
			return 0;
		}
		case "id":
			console.log(readJournal().id);
			return 0;
		case "check-end":
		{
			const journal = readJournal();
			const abandoned = values.abandoned === true || journal.abandoned === true;
			const recorded = new Set(runs().map((e) => e.run));
			const problems: string[] = [];
			if (recorded.has(journal.id))
			{
				problems.push(values.rerecord ? `run ${journal.id} already has an entry in the ledger` : `run ${journal.id} already has an entry in the ledger; if its journal is still open, finish moving it with node scripts/backlog-vault/claims.ts run end ${journal.id} --root <main checkout>${abandoned ? " --abandoned" : ""}`);
			}
			if (!abandoned)
			{
				// A re-recorded run is judged only against runs that started before it, so only those must be in.
				for (const id of unrecordedEnded(values["run-dir"] ?? runsFolder(), recorded).filter((x) => !values.rerecord || x < journal.id))
				{
					problems.push(`run ${id} ended but its entry is not in the backlog's ledger: if its entry commit is waiting in the backlog checkout unpushed (or set aside on a set-aside/<sha> branch by a failed fast check), push it with pnpm backlog:commit; otherwise re-record it with scripts/audit.sh run --journal <runs folder>/ended/${id}.json (several such runs re-record oldest first)`);
				}
			}
			const inFlight = summarizeRun(journal, {}, {
				abandoned: false,
			}).inFlightAtEnd;
			if (!abandoned && inFlight.length > 0)
			{
				problems.push(`still in flight: ${inFlight.join(", ")} (log each one's merged, park or held first, or record the run with --abandoned)`);
			}
			// A re-recorded run was checked when it first ended (or predates the end-of-run reviews).
			if (!abandoned && !values.rerecord)
			{
				problems.push(...endReviewProblems(journal, readLedger(audit)));
			}
			problems.forEach((p) => console.error(`runs.ts check-end: ${p}`));
			// S281: a live end check reads stage's CI once nothing above refuses (a refused run is checked again, and reading it
			// first could wait STAGE_CI_WAIT_MS for nothing). --rerecord reads none: a fresh read, bounded only below by
			// startedAt, would take a later run's red stage as this one's; --abandoned reads none: its entry never counts.
			if (!abandoned && !values.rerecord)
			{
				if (problems.length === 0)
				{
					checkStageCi(values.journal ?? "", resolve(values["run-dir"] ?? runsFolder()), journal.startedAt, io);
				}
				else
				{
					console.error("runs.ts check-end: stage's CI is read once nothing above refuses");
				}
			}
			const ci = abandoned ? null : stageCiOf(readJournal());
			if (ci !== null && ci.result !== "read")
			{
				console.error(`runs.ts check-end: ${stageCiText(ci)}, so the run is recorded not clean (the agent's reading; scripts/audit.sh run writes the entry so; `
					+ "to wait for stage's CI first, run runs.ts check-end alone before audit.sh run: the newest read decides)");
			}
			// Not a refusal: a pull request for an item this run started with no findings event leaves the run unmeasured
			// (its findings read unknown in the judge's evidence, never a condition of clean), and a carried-over one is left
			// out (summarizeRun); the coordinator should know before the entry is written, while it can still log the counts.
			const findings = prePrFindingsByPr(journal);
			const startedIds = new Set(summarizeRun(journal, findings, {
				abandoned: false,
			}).items.map((i) => i.id));
			const firstItem = new Map<number, string>();
			journal.events.filter((e) => e.kind === "pr-open" && e.pr !== undefined && !firstItem.has(e.pr)).forEach((e) => firstItem.set(e.pr!, e.id ?? ""));
			const ours = [...firstItem].filter(([, id]) => startedIds.has(id)).map(([pr]) => pr);
			const carried = [...firstItem].filter(([, id]) => !startedIds.has(id)).map(([pr]) => `#${pr}`);
			const unknown = ours.filter((pr) => findings[pr] === null).map((pr) => `#${pr}`);
			if (unknown.length > 0)
			{
				console.error(`runs.ts check-end: ${unknown.length} of ${ours.length} pull requests for items this run started have no recorded pre-PR findings (${unknown.join(", ")}): `
					+ "the run is recorded unmeasured (findings per pull request unknown in the judge's evidence, runs.ts evidence); log run event findings <ID> --count <n> for each item first if the counts are known");
			}
			if (carried.length > 0)
			{
				console.error(`runs.ts check-end: ${carried.length} pull request${carried.length === 1 ? "" : "s"} carried over from an earlier run (${carried.join(", ")}) left out of the findings measure`);
			}
			// Not a refusal either (S224 AC 11): a run with no verdict is recorded not clean.
			if (!abandoned && !journal.events.some((e) => e.kind === "clean-verdict"))
			{
				console.error("runs.ts check-end: no run judge's verdict is logged, so the run is recorded not clean: give a fresh run-judge runs.ts evidence's output and log "
					+ "claims.ts run event clean-verdict --verdict clean|not-clean --reason \"<its reason>\" first (run-backlog step 6)");
			}
			return problems.length > 0 ? 1 : 0;
		}
		case "evidence":
		{
			const journal = readJournal();
			// S281 AC 5: one read of stage's CI, no waiting; offline it says why it could not read.
			const ci = stageCiEvidence(readStageCi(io, journal.startedAt, {
				settle: false,
			}));
			const history = modelHistory(values["run-dir"] ?? runsFolder(), [journal]);
			console.log(JSON.stringify(runEvidence(journal, prePrFindingsByPr(journal), ci, history), null, "\t"));
			return 0;
		}
		case "model-history":
		{
			console.log(JSON.stringify(modelHistory(values["run-dir"] ?? runsFolder()), null, "\t"));
			return 0;
		}
		case "fragment":
		{
			const journal = readJournal();
			const summary = summarizeRun(journal, prePrFindingsByPr(journal), {
				abandoned: values.abandoned === true || journal.abandoned === true,
			});
			process.stdout.write(renderRunEntry(summary, {
				date: values.date ?? "",
				stamp: values.stamp ?? "",
				head: values.head ?? "",
			}));
			return 0;
		}
		case "turn-caps":
		{
			const ledger = readLedger(audit);
			const read = ledger.filter((e) => e.kind === "run").flatMap((e) => e.turnCaps ?? []);
			if (values["run-dir"])
			{
				const open = openJournalIn(values["run-dir"]);
				if (open !== undefined)
				{
					read.push(...journalHits(open));
				}
				const ended = join(values["run-dir"], "ended");
				if (existsSync(ended))
				{
					readdirSync(ended).filter((f) => f.endsWith(".json")).sort().forEach((f) => read.push(...journalHits(join(ended, f))));
				}
			}
			for (const [id, hits] of unlistedTurnCaps(read, ledger))
			{
				console.log(`${id}\t${JSON.stringify({
					kind: "turn-cap",
					id,
					hits,
				})}`);
			}
			return 0;
		}
		case "debt-hits":
			console.log(formatHits(debtHits(JSON.parse(readFileSync(values["debt-json"] ?? "", "utf8")))));
			return 0;
		case "review-base":
		{
			if (!(TRACKED_REVIEWS as readonly string[]).includes(values.review ?? ""))
			{
				throw new Error(`review-base needs --review ${TRACKED_REVIEWS.join("|")}`);
			}
			const b = reviewBase(readJournal(), values.review as TrackedReview, readLedger(audit));
			if (b)
			{
				console.log(`${b.base}\t${b.logged ? 1 : 0}`);
			}
			return 0;
		}
		case "progress":
		{
			const journal = readJournal();
			const usagePct = values.usage === undefined ? undefined : parseUsageReading(values.usage);
			process.stdout.write(renderProgress(journal.id, runProgress(journal, {
				...(values.now !== undefined ? {
					now: values.now,
				} : {}),
				...(usagePct !== undefined ? {
					usagePct,
				} : {}),
			})));
			return 0;
		}
		case "review-state":
		{
			if (!(TRACKED_REVIEWS as readonly string[]).includes(values.review ?? ""))
			{
				throw new Error(`review-state needs --review ${TRACKED_REVIEWS.join("|")}`);
			}
			const journal = readJournal();
			const state = reviewState(journal, values.review as TrackedReview, values.changed ?? []);
			console.log(formatReviewState(journal.id, state));
			return state.due ? 1 : 0;
		}
		default:
			console.error("usage: runs.ts concurrency|id|check-end|evidence|model-history|fragment|turn-caps|debt-hits|review-state|review-base|progress … (see the file's header)");
			return 2;
	}
}

if (isRunDirectly(import.meta.url))
{
	// Exit 1 is a refusal (check-end) or a review due (review-state); anything else that fails (a fragment that doesn't parse, a missing file) is 2.
	try
	{
		process.exitCode = main(process.argv.slice(2));
	}
	catch (e)
	{
		console.error(`runs.ts: ${(e as Error).message}`);
		process.exitCode = 2;
	}
}
