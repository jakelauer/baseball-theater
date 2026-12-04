/**
 * A read-only backlog dashboard: one static page the owner opens to see the backlog's order, the current run and what
 * waits for them (owner: "Can you make an action for the backlog repository that builds a dashboard which lets me view
 * the current state of the backlog in a read only user interface that allows me to see priority order and stuff?";
 * hosted on Cloudflare Pages behind Cloudflare Access sign-in, by a workflow in the backlog repository).
 *
 *   pnpm backlog:dashboard --out <dir>   writes <dir>/index.html (one self-contained page: inline CSS and script, the
 *                                        data embedded as JSON, nothing fetched), <dir>/data.json (the same data) and
 *                                        <dir>/_headers (Cloudflare Pages: noindex and a strict CSP)
 *
 * Exit codes: 0 written; 1 a usage error (no `--out`); 2 no issue cache (run `pnpm backlog:sync`); 3 no backlog
 * records found (backlog-dir.ts NO_BACKLOG_MESSAGE). It reads only the issue cache, the backlog checkout and git, and
 * writes only into `--out`: no GitHub call, no run state, no claim.
 *
 * Where it reads (backlog-dir.ts, so it works from a main checkout, any worktree, and CI's sparse product checkout
 * with `BT_BACKLOG_DIR` pointing at a clone of the backlog repository): the issue cache through github.ts `cacheDir`
 * (`BT_BACKLOG_CACHE`, else the main checkout's `.backlog-cache/`); the text records and ledger through the resolver's
 * ledger (`ledgerPathFor`, as cli.ts reads them); the run journal, claims and the owner's questions through
 * backlog-dir.ts `runState` (claims.ts `readRunJournal`, `readClaims`).
 *
 * Reuse check (ADR-025: one implementation per calculation; this module only shapes and formats):
 * - items, their skipped problems and the triage list: doc-index.ts `liveBacklog`, what INDEX.md reads;
 * - open order: search.ts `openOrder` (doc-index.ts `compareOpen`), never a sort of its own; dependents: search.ts
 *   `dependents`;
 * - milestone and `area:*` labels: joined from the cached issue by number (github.ts `readCache`; areas.ts `AREAS`
 *   names the area labels);
 * - "ready (dependencies done)": no helper answers it over items (claims.ts `claimable` checks one ID's GitHub state and
 *   its design gate but not `depends_on`, and re-reads every item per call), so {@link readiness} is the one function
 *   composing it from the shared pieces: status `todo`, every `depends_on` done, github.ts `designGate` (the design
 *   clause `claimable` and the live check use), an accepted priority, and assemble.ts `nextCandidate`'s open-Source test
 *   (rule 19, the Next line's gate). It is not run-backlog's "eligible" (its SKILL, step 3), which also counts a
 *   dependency in flight in its run as met;
 * - the run: claims.ts `isInterrupted`, runs.ts `runProgress` (the progress bar's one computation), `reviewState` and
 *   `REVIEW_CEILING_ITEMS` (the tracker's newest score and the stories merged against the ceiling; its rule-change clause
 *   needs git, so the page shows no due/not-due verdict);
 * - questions: claims.ts `parseQuestions`, `orderQuestions` and `uncoveredBlocked` (what `claims.ts questions` prints);
 * - the As of line: doc-index.ts `asOfLine` over `recordedTexts` and the ledger, as INDEX.md builds it.
 *
 * No issue body is embedded: an item contributes its ID, title, status, fields and labels only, and a triage issue
 * (anyone can file one) its number and title only (S165). Every string reaches the page as JSON inside a
 * `<script type="application/json">` with `<`, `>`, `&` and the line separators escaped ({@link embedJson}), and the
 * page's script inserts it with `textContent`, never as HTML (dashboard-client.mjs).
 */

import { createHash } from "node:crypto";
import { execFileSync } from "node:child_process";
import {
	existsSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync,
} from "node:fs";
import { join, resolve } from "node:path";
import { parseArgs } from "node:util";
import { AREAS } from "./areas.ts";
import { nextCandidate } from "./assemble.ts";
import {
	ledgerPathFor, NO_BACKLOG_MESSAGE, realLedgerPath, resolveForLedger, runState,
} from "./backlog-dir.ts";
import type {
	Claim, Question, RunJournal,
} from "./claims.ts";
import {
	ClaimsError, isInterrupted, orderQuestions, parseQuestions, readClaims, readRunJournal, RUN_ITEM_KINDS, TRACKED_REVIEWS, uncoveredBlocked,
} from "./claims.ts";
import type { LiveBacklog } from "./doc-index.ts";
import {
	asOfLine, liveBacklog, OPEN, recordedTexts,
} from "./doc-index.ts";
import type { IssueCache } from "./github.ts";
import {
	cacheDir, designGate, NoCacheError, readCache,
} from "./github.ts";
import { fragmentsDirFor, readLedger } from "./ledger.ts";
import { isRunDirectly } from "./run-directly.ts";
import type { RunProgress } from "./runs.ts";
import {
	REVIEW_CEILING_ITEMS, reviewState, runProgress,
} from "./runs.ts";
import type { BacklogItem } from "./search.ts";
import { dependents, openOrder } from "./search.ts";
import type { TextRecord } from "./text-records.ts";
import { readRecords } from "./text-records.ts";

/** A linked ID with the status it has now (null when no item carries it), for the dependency and design chips. */
export interface LinkedId
{
	id: string;
	status: string | null;
	url: string | null;
}

/** One open story or bug as the Order tab shows it. */
export interface OpenRow
{
	/** Its place in the open order, from 1. */
	position: number;
	id: string;
	kind: "story" | "bug";
	/** Its priority, or null for a bug not accepted yet (no fields record: github.ts itemFromIssue sorts it last). */
	priority: number | null;
	title: string;
	status: string;
	url: string | null;
	dependsOn: LinkedId[];
	design: LinkedId[];
	/** The open items whose `depends_on` names it (search.ts dependents). */
	dependents: string[];
	/** Ready, dependencies done ({@link readiness}); not run-backlog's "eligible", which counts a dependency in flight in its run. */
	ready: boolean;
	/** What it waits for, one plain phrase each; empty when ready or in progress (`doing`). */
	waitingOn: string[];
	group: string | null;
	milestone: string | null;
	areas: string[];
}

/** A finished (`done`) or dropped (`superseded`) story or bug: ID and title only. */
export interface ClosedRow
{
	id: string;
	kind: "story" | "bug";
	title: string;
	url: string | null;
	milestone: string | null;
}

/** One `##` question of `pending/needs-input.md`, most-blocking first. */
export interface QuestionView
{
	heading: string;
	blocks: LinkedId[];
	/** The bullets under its `Options:` line. */
	options: string[];
	/** The section's text after its heading line, Markdown shown as escaped text by the page. */
	text: string;
}

/** One item of a run, in planned order. */
export interface RunItemView
{
	id: string;
	/** Where runs.ts runProgress puts it (its `next`, planned with no item event yet, is "not started"). */
	state: "finished" | "in flight" | "parked" | "set aside" | "not started";
	/**
	 * Its newest item event (claims.ts RUN_ITEM_KINDS, `shadow` aside), or null before its first. A parked item shows its
	 * newest `park`: runProgress keeps it parked through later events that don't end a park (a `pr-open`, a `findings`),
	 * and one of those beside "parked" would read as work restarted.
	 */
	latest: { kind: string;
		at: string } | null;
	/** Its newest pull request (`pr-open`). */
	pr: number | null;
	prUrl: string | null;
	issueUrl: string | null;
}

/**
 * A tracked review inside a run (runs.ts reviewState), without a due/not-due verdict: the verdict's ceiling also counts
 * rule, ADR and gate changes since the review's base, which need git there, so the page shows the parts it can read.
 */
export interface RunReviewView
{
	review: string;
	/** The tracker's newest score and the threshold it judged against, if it has scored this review since it last ran. */
	score: number | null;
	threshold: number | null;
	at: string | null;
	reason: string | null;
	/** Stories merged since it last ran in the run (runs.ts reviewState counts stories only). */
	merged: string[];
	/** The stories-merged count that makes the review due on its own (runs.ts REVIEW_CEILING_ITEMS). */
	ceiling: number;
}

/** A run journal as the Run tab shows it. */
export interface RunView
{
	id: string;
	n: number;
	c: number;
	startedAt: string;
	/** The newest event's time (an ended run's end). */
	lastEventAt: string;
	abandoned: boolean;
	interrupted: boolean;
	/**
	 * Whether no new story may start because a review is due or running: the newest of `gate-open` (the hold starts) and
	 * `gate-close` (it lifts) is a `gate-open` (run-backlog step 2). Bugs may still start.
	 */
	newStoryHold: boolean;
	progress: RunProgress;
	items: RunItemView[];
	reviews: RunReviewView[];
}

/** An in-flight claim, without its symbol and doc-line lists. */
export interface ClaimView
{
	id: string;
	claimedAt: string;
	files: number;
	barrier: boolean;
	mergeAfter: string[];
	url: string | null;
}

/** Everything the page shows; also written as data.json. */
export interface DashboardData
{
	generatedAt: string;
	repo: string;
	/** The repository's GitHub URL, or null when the cache's repo isn't `owner/name`. */
	repoUrl: string | null;
	syncedAt: string;
	productCommit: string | null;
	backlogCommit: string | null;
	/** INDEX.md's As of line (Markdown), or null when the ledger can't be read. */
	asOf: string | null;
	counts: {
		doing: number;
		todo: number;
		blocked: number;
		ready: number;
		done: number;
		superseded: number;
		openStories: number;
		openBugs: number;
	};
	open: OpenRow[];
	done: ClosedRow[];
	superseded: ClosedRow[];
	/**
	 * Issues the backlog skipped (github.ts itemsFromCache), each with a generic reason ({@link problemReason}), never the
	 * tool's message, which can quote the issue's own text (a fields block's YAML error line).
	 */
	problems: { issue: number;
		id: string | null;
		message: string;
		url: string | null }[];
	triage: { number: number;
		title: string;
		url: string | null }[];
	questions: QuestionView[];
	/** Blocked items no question names (claims.ts uncoveredBlocked). */
	blockedWithoutQuestion: LinkedId[];
	run: RunView | null;
	/** The newest ended run, shown when none is open. */
	lastRun: RunView | null;
	claims: ClaimView[];
	/** Why the run state couldn't be read (a journal or claim that doesn't parse), shown instead of it. */
	runError: string | null;
}

/** What {@link dashboardData} shapes: everything read from disk, so the shaping is pure. */
export interface DashboardInput
{
	live: LiveBacklog;
	/** The raw issue cache, for each issue's milestone and labels and the design gate. */
	cache: IssueCache;
	pending: string;
	journal: RunJournal | undefined;
	lastJournal: RunJournal | undefined;
	claims: Claim[];
	runError?: string | undefined;
	asOf?: string | undefined;
	generatedAt: string;
	productCommit?: string | undefined;
	backlogCommit?: string | undefined;
}

/** `owner/name` only, so a URL built from it can't leave github.com. */
const REPO = /^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/;

/** The GitHub URL of an issue (or pull request: GitHub redirects) in `repo`, or null when the repo isn't `owner/name`. */
function issueUrl(repo: string, n: number | undefined, kind: "issues" | "pull" = "issues"): string | null
{
	return n !== undefined && Number.isInteger(n) && REPO.test(repo) ? `https://github.com/${repo}/${kind}/${n}` : null;
}

/** The bullets of a question's `Options:` list: the `- ` lines after it, up to the first other non-blank line. */
export function questionOptions(body: string): string[]
{
	const lines = body.split("\n");
	const start = lines.findIndex((l) => /^Options:\s*$/.test(l.trim()));
	if (start < 0)
	{
		return [];
	}
	const out: string[] = [];
	for (const line of lines.slice(start + 1))
	{
		const bullet = /^\s*[-*]\s+(.*)$/.exec(line);
		if (bullet)
		{
			out.push((bullet[1] ?? "").trim());
		}
		else if (line.trim() !== "")
		{
			break;
		}
	}
	return out;
}

/** A run journal as the Run tab shows it. */
export function runView(journal: RunJournal, repo: string, issueOf: (id: string) => number | undefined = () => undefined): RunView
{
	const progress = runProgress(journal);
	const latest = new Map<string, { kind: string;
		at: string }>();
	const prs = new Map<string, number>();
	const parkedAt = new Map<string, { kind: string;
		at: string }>();
	let newStoryHold = false;
	for (const e of journal.events)
	{
		// The same item events runs.ts reads for an item's state; a `shadow` records a gate, not a step of the item.
		if (e.id && RUN_ITEM_KINDS.includes(e.kind) && e.kind !== "shadow")
		{
			latest.set(e.id, {
				kind: e.kind,
				at: e.at,
			});
			if (e.kind === "park")
			{
				parkedAt.set(e.id, {
					kind: e.kind,
					at: e.at,
				});
			}
		}
		if (e.kind === "pr-open" && e.id && e.pr !== undefined)
		{
			prs.set(e.id, e.pr);
		}
		if (e.kind === "gate-open" || e.kind === "gate-close")
		{
			newStoryHold = e.kind === "gate-open";
		}
	}
	const stateOf = (id: string): RunItemView["state"] =>
	{
		if (progress.finished.includes(id))
		{
			return "finished";
		}
		if (progress.parked.includes(id))
		{
			return "parked";
		}
		if (progress.setAside.includes(id))
		{
			return "set aside";
		}
		return progress.inFlight.includes(id) ? "in flight" : "not started";
	};
	return {
		id: journal.id,
		n: journal.n,
		c: journal.c,
		startedAt: journal.startedAt,
		lastEventAt: journal.events.at(-1)?.at ?? journal.startedAt,
		abandoned: journal.abandoned === true,
		interrupted: isInterrupted(journal),
		newStoryHold,
		progress,
		items: progress.planned.map((id) =>
		{
			const state = stateOf(id);
			return {
				id,
				state,
				latest: (state === "parked" ? parkedAt.get(id) : latest.get(id)) ?? null,
				pr: prs.get(id) ?? null,
				prUrl: issueUrl(repo, prs.get(id), "pull"),
				issueUrl: issueUrl(repo, issueOf(id)),
			};
		}),
		reviews: TRACKED_REVIEWS.map((review) =>
		{
			// No changed rule files are passed: they need git at the review's base, which a dashboard doesn't read.
			const s = reviewState(journal, review, []);
			return {
				review,
				score: s.latest?.score ?? null,
				threshold: s.latest?.threshold ?? null,
				at: s.latest?.at ?? null,
				reason: s.latest?.reason ?? null,
				merged: s.merged,
				ceiling: REVIEW_CEILING_ITEMS,
			};
		}),
	};
}

/**
 * Whether an open item is ready with its dependencies done, and what it waits for, one plain phrase each (read as
 * "Waits for …"). Ready means: `todo`, accepted (a priority recorded), every `depends_on` item `done`, every design story
 * done (github.ts designGate, the design clause claims.ts claimable and the live check apply, rule 18), and its reason
 * to exist settled (assemble.ts nextCandidate's open-Source test, the Next line's rule 19 gate). This is stricter than
 * run-backlog's "eligible", which also counts a dependency in flight in its own run as met (its SKILL, step 3), so the
 * page calls it "ready (dependencies done)". A `doing` item waits for nothing and is not ready: it has started. `asked`
 * maps an item ID to the heading of the first question that blocks it.
 */
export function readiness(item: BacklogItem, byId: Map<string, BacklogItem>, cache: IssueCache, asked: Map<string, string>): { ready: boolean;
	waitingOn: string[] }
{
	const out: string[] = [];
	if (item.status === "doing")
	{
		return {
			ready: false,
			waitingOn: out,
		};
	}
	if (item.status === "blocked")
	{
		const q = asked.get(item.id);
		out.push(q === undefined ? "the owner (blocked, with no question asked yet)" : `the owner's answer to “${q}”`);
	}
	if (!Number.isFinite(item.priority))
	{
		out.push("the owner to accept it (no priority recorded yet)");
	}
	const state = (d: string) => `${d} (${byId.get(d)?.status ?? "unknown"})`;
	const unmet = item.dependsOn.filter((d) => byId.get(d)?.status !== "done");
	if (unmet.length > 0)
	{
		out.push(unmet.map(state).join(", "));
	}
	if (designGate(cache, item.id, item.design).length > 0)
	{
		// A design story whose item reads done but whose issue isn't closed completed with status:done is named too.
		const gated = item.design.filter((d) => byId.get(d)?.status !== "done");
		out.push(`design ${(gated.length > 0 ? gated : item.design).map(state).join(", ")}`);
	}
	if (item.kind === "story" && nextCandidate(item).openSource === true)
	{
		out.push("the owner to say what it is for");
	}
	return {
		ready: item.status === "todo" && out.length === 0,
		waitingOn: out,
	};
}

/**
 * A skipped issue's reason in words the page can show: github.ts itemsFromCache reports one problem per issue, and two
 * or more problems naming one ID are its "carried by more than one trusted issue" case; anything else is an item whose
 * text doesn't read (its fields block, most often). Its own message isn't shown, since it can quote the issue's text.
 */
export function problemReason(p: { id?: string }, all: { id?: string }[]): string
{
	return p.id !== undefined && all.filter((q) => q.id === p.id).length > 1
		? `more than one issue carries ${p.id}; retitle or close the extra one`
		: "its text doesn't read as a backlog item (most often its fields block); pnpm backlog:sync prints why";
}

/** The dashboard's data from what was read (pure: no I/O). */
export function dashboardData(input: DashboardInput): DashboardData
{
	const { live, cache } = input;
	const repo = live.repo;
	const items = live.items;
	const byId = new Map(items.map((i) => [i.id, i]));
	const issueByNumber = new Map(cache.issues.map((i) => [i.number, i]));
	const issueOf = (id: string) => byId.get(id)?.issue;
	const linked = (id: string): LinkedId => ({
		id,
		status: byId.get(id)?.status ?? null,
		url: issueUrl(repo, byId.get(id)?.issue),
	});
	// Every item read from the cache carries its issue (github.ts itemFromIssue).
	const cachedIssue = (i: BacklogItem) => issueByNumber.get(i.issue!);
	const milestoneOf = (i: BacklogItem) => cachedIssue(i)?.milestone?.title ?? null;
	const questions = orderQuestions(parseQuestions(input.pending));
	const asked = new Map<string, string>();
	for (const q of questions)
	{
		for (const id of q.blocks)
		{
			if (!asked.has(id))
			{
				asked.set(id, q.heading);
			}
		}
	}

	const open: OpenRow[] = openOrder(items).map((i, index) =>
	{
		const { ready, waitingOn } = readiness(i, byId, cache, asked);
		const labels = cachedIssue(i)!.labels.map((l) => l.name);
		return {
			position: index + 1,
			id: i.id,
			kind: i.kind,
			priority: Number.isFinite(i.priority) ? i.priority : null,
			title: i.title,
			status: i.status,
			url: issueUrl(repo, i.issue),
			dependsOn: i.dependsOn.map(linked),
			design: i.design.map(linked),
			dependents: dependents(items, i.id).filter((d) => OPEN.includes(d.status)).map((d) => d.id),
			ready,
			waitingOn,
			group: i.group ?? null,
			milestone: milestoneOf(i),
			areas: labels.filter((l) => (AREAS as readonly string[]).includes(l)).map((l) => l.slice("area:".length)),
		};
	});

	const closed = (status: string): ClosedRow[] => items.filter((i) => i.status === status)
		.sort((a, b) => Number(b.id.slice(1)) - Number(a.id.slice(1)) || a.id.localeCompare(b.id))
		.map((i) => ({
			id: i.id,
			kind: i.kind,
			title: i.title,
			url: issueUrl(repo, i.issue),
			milestone: milestoneOf(i),
		}));
	const count = (status: string) => items.filter((i) => i.status === status).length;
	// A journal the shape check passed can still hold events the run's summaries can't read: the run's place on the
	// page then says why, and the rest of the backlog still shows.
	let runError = input.runError ?? null;
	const view = (journal: RunJournal): RunView | null =>
	{
		try
		{
			return runView(journal, repo, issueOf);
		}
		catch (error)
		{
			runError ??= `run ${journal.id} couldn't be summarized: ${(error as Error).message}`;
			return null;
		}
	};
	const blocked = items.filter((i) => i.status === "blocked").map((i) => i.id);

	return {
		generatedAt: input.generatedAt,
		repo,
		repoUrl: REPO.test(repo) ? `https://github.com/${repo}` : null,
		syncedAt: cache.syncedAt,
		productCommit: input.productCommit ?? null,
		backlogCommit: input.backlogCommit ?? null,
		asOf: input.asOf ?? null,
		counts: {
			doing: count("doing"),
			todo: count("todo"),
			blocked: count("blocked"),
			ready: open.filter((r) => r.ready).length,
			done: count("done"),
			superseded: count("superseded"),
			openStories: open.filter((r) => r.kind === "story").length,
			openBugs: open.filter((r) => r.kind === "bug").length,
		},
		open,
		done: closed("done"),
		superseded: closed("superseded"),
		problems: (live.problems ?? []).map((p, _, all) => ({
			issue: p.issue,
			id: p.id ?? null,
			message: problemReason(p, all),
			url: issueUrl(repo, p.issue),
		})),
		triage: (live.triage ?? []).map((t) => ({
			number: t.number,
			title: t.title,
			url: issueUrl(repo, t.number),
		})),
		questions: questions.map((q: Question) => ({
			heading: q.heading,
			blocks: q.blocks.map(linked),
			options: questionOptions(q.body),
			text: q.body.split("\n").slice(1).join("\n").trim(),
		})),
		blockedWithoutQuestion: uncoveredBlocked(blocked, questions).map(linked),
		run: input.journal === undefined ? null : view(input.journal),
		lastRun: input.journal !== undefined || input.lastJournal === undefined ? null : view(input.lastJournal),
		claims: input.claims.map((c) => ({
			id: c.id,
			claimedAt: c.claimedAt,
			files: c.files.length,
			barrier: c.barrier,
			mergeAfter: c.mergeAfter,
			url: issueUrl(repo, byId.get(c.id)?.issue ?? c.issue),
		})),
		runError,
	};
}

/**
 * `value` as JSON safe inside a `<script type="application/json">`: `<`, `>` and `&` as `<`, `>` and
 * `&`, so no `</script>` or `<!--` in any string ends or bends the element, and U+2028/U+2029 escaped too.
 * JSON.parse reads it back unchanged.
 */
export function embedJson(value: unknown): string
{
	return JSON.stringify(value)
		.replace(/</g, "\\u003c")
		.replace(/>/g, "\\u003e")
		.replace(/&/g, "\\u0026")
		.replace(/\u2028/g, "\\u2028")
		.replace(/\u2029/g, "\\u2029");
}

/** The CSP source for an inline element's exact text. */
const hashOf = (text: string) => `'sha256-${createHash("sha256").update(text, "utf8").digest("base64")}'`;

/**
 * The page's Content-Security-Policy. The one inline script and the one inline style are allowed by their SHA-256
 * hashes rather than `'unsafe-inline'`, so markup that somehow got into the page could run no script and add no style;
 * nothing may be fetched, framed, posted or loaded (no images, fonts or connections: the page needs none). The JSON
 * data element is not script and needs no source. `frame-ancestors` only works as a header, so the `<meta>` copy (which
 * keeps the policy when the file is opened from disk) leaves it out.
 */
export function contentSecurityPolicy(script: string, style: string, header = true): string
{
	return [
		"default-src 'none'",
		`script-src ${hashOf(script)}`,
		`style-src ${hashOf(style)}`,
		"img-src 'none'",
		"connect-src 'none'",
		"base-uri 'none'",
		"form-action 'none'",
		...(header ? ["frame-ancestors 'none'"] : []),
	].join("; ");
}

/** Cloudflare Pages' `_headers` for every path: never indexed, the CSP, and no framing, sniffing or referrer. */
export function headersFile(script: string, style: string): string
{
	return [
		"/*",
		"  X-Robots-Tag: noindex, nofollow",
		`  Content-Security-Policy: ${contentSecurityPolicy(script, style)}`,
		"  X-Content-Type-Options: nosniff",
		"  X-Frame-Options: DENY",
		"  Referrer-Policy: no-referrer",
		"",
	].join("\n");
}

/** The page's styles: tokens on :root, redefined for dark mode; the Order table turns into cards on a phone. */
export const STYLE = `
:root {
	color-scheme: light dark;
	--bg: #f6f6f3; --surface: #ffffff; --text: #1c1c1e; --muted: #5d6066; --border: #dadad5; --accent: #1f5fbf;
	--todo: #5d6066; --doing: #1f5fbf; --blocked: #b3261e; --done: #1e7b34; --superseded: #7d7d7d; --unknown: #9a6700;
	--bug: #a3401c; --story: #4b4fa8; --hl-focus: #1f5fbf; --hl-dep: #1e7b34; --hl-dependent: #9a6700;
}
@media (prefers-color-scheme: dark) {
	:root {
		--bg: #131416; --surface: #1c1d20; --text: #ececec; --muted: #a2a5ab; --border: #34363b; --accent: #7fb0ff;
		--todo: #a2a5ab; --doing: #7fb0ff; --blocked: #ff8a80; --done: #6fd08a; --superseded: #8f8f8f; --unknown: #e0b252;
		--bug: #ff9b73; --story: #aeb1ff; --hl-focus: #7fb0ff; --hl-dep: #6fd08a; --hl-dependent: #e0b252;
	}
}
* { box-sizing: border-box; }
[hidden] { display: none !important; }
html { -webkit-text-size-adjust: 100%; }
body {
	margin: 0; background: var(--bg); color: var(--text);
	font: 14px/1.45 system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
}
a { color: var(--accent); }
.wrap { max-width: 1280px; margin: 0 auto; padding: 16px; }
header h1 { font-size: 20px; margin: 0 0 4px; }
.meta { color: var(--muted); font-size: 12.5px; margin: 0; }
.meta span + span::before { content: " · "; }
.asof { margin: 8px 0 0; font-size: 13px; overflow-wrap: anywhere; }
.asof summary { font-weight: 400; color: var(--muted); }
.asof p { margin: 4px 0 0; }
.counts { display: flex; flex-wrap: wrap; gap: 6px; list-style: none; margin: 10px 0 0; padding: 0; }
.counts li { background: var(--surface); border: 1px solid var(--border); border-radius: 999px; padding: 2px 10px; font-size: 12.5px; }
.counts b { font-variant-numeric: tabular-nums; }
nav[role=tablist] { display: flex; gap: 4px; margin: 16px 0 12px; border-bottom: 1px solid var(--border); overflow-x: auto; }
nav button {
	font: inherit; background: none; border: 0; border-bottom: 2px solid transparent; color: var(--muted);
	padding: 8px 10px; cursor: pointer; white-space: nowrap;
}
nav button[aria-selected=true] { color: var(--text); border-bottom-color: var(--accent); font-weight: 600; }
.filters { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin-bottom: 8px; }
.filters input[type=search] { flex: 1 1 200px; min-width: 0; }
.filters input, .filters select {
	font: inherit; color: var(--text); background: var(--surface); border: 1px solid var(--border); border-radius: 6px; padding: 5px 8px;
}
.filters label { display: inline-flex; gap: 4px; align-items: center; }
.hint { color: var(--muted); font-size: 12.5px; margin: 0 0 8px; }
.focusbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 6px 10px; margin-bottom: 8px; }
.focusbar button { font: inherit; }
.scroller { overflow-x: auto; background: var(--surface); border: 1px solid var(--border); border-radius: 8px; }
table { border-collapse: collapse; width: 100%; }
th, td { text-align: left; vertical-align: top; padding: 6px 8px; border-bottom: 1px solid var(--border); }
th { font-size: 12px; color: var(--muted); font-weight: 600; position: sticky; top: 0; background: var(--surface); }
tr:last-child td { border-bottom: 0; }
td.num { font-variant-numeric: tabular-nums; white-space: nowrap; }
.pos button { font: inherit; font-variant-numeric: tabular-nums; background: none; border: 1px solid var(--border); border-radius: 6px; color: var(--muted); padding: 0 6px; cursor: pointer; }
.pos button[aria-pressed=true] { border-color: var(--hl-focus); color: var(--hl-focus); }
.idlink { font-weight: 600; white-space: nowrap; }
.title { overflow-wrap: anywhere; }
.sub { color: var(--muted); font-size: 12px; margin-top: 2px; }
.sub span + span::before { content: " · "; }
.chip, .badge {
	--c: var(--todo); display: inline-block; border-radius: 999px; padding: 0 7px; font-size: 12px; line-height: 18px; white-space: nowrap;
	color: var(--c); border: 1px solid color-mix(in srgb, var(--c) 45%, transparent); background: color-mix(in srgb, var(--c) 12%, transparent);
	text-decoration: none; font-family: inherit;
}
button.chip { cursor: pointer; }
.chips { display: flex; flex-wrap: wrap; gap: 3px; }
.s-todo { --c: var(--todo); } .s-doing { --c: var(--doing); } .s-blocked { --c: var(--blocked); }
.s-done { --c: var(--done); } .s-superseded { --c: var(--superseded); text-decoration: line-through; } .s-unknown { --c: var(--unknown); }
.k-bug { --c: var(--bug); } .k-story { --c: var(--story); }
.is-ready { color: var(--done); font-weight: 600; white-space: nowrap; }
.waiting { color: var(--muted); font-size: 12.5px; }
tr.focus td { background: color-mix(in srgb, var(--hl-focus) 14%, transparent); }
tr.is-dep td { background: color-mix(in srgb, var(--hl-dep) 14%, transparent); }
tr.is-dependent td { background: color-mix(in srgb, var(--hl-dependent) 16%, transparent); }
.card { background: var(--surface); border: 1px solid var(--border); border-radius: 8px; padding: 12px; margin-bottom: 10px; }
.card h2, .card h3 { margin: 0 0 6px; font-size: 15px; }
.card h3 { overflow-wrap: anywhere; }
.kv { display: flex; flex-wrap: wrap; gap: 4px 14px; margin: 0 0 8px; color: var(--muted); font-size: 12.5px; }
.kv b { color: var(--text); font-weight: 600; }
progress { width: 100%; height: 10px; }
.empty { color: var(--muted); }
.md { font-size: 13px; overflow-wrap: anywhere; }
.md p { margin: 6px 0; white-space: pre-wrap; }
.md ul { margin: 6px 0; padding-left: 20px; }
.md h4 { margin: 8px 0 4px; font-size: 13px; }
.md pre { white-space: pre-wrap; background: var(--bg); padding: 6px; border-radius: 6px; }
code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 0.92em; background: color-mix(in srgb, var(--muted) 14%, transparent); border-radius: 4px; padding: 0 3px; }
details { margin-bottom: 8px; }
summary { cursor: pointer; font-weight: 600; }
.idlist { list-style: none; padding: 8px 0 0; margin: 0; }
.idlist li { padding: 2px 0; overflow-wrap: anywhere; }
.note { color: var(--muted); font-size: 12px; margin: 4px 0 8px; }
.problems { border-color: var(--blocked); }
.options li { margin: 2px 0; }
@media (max-width: 760px) {
	table.order thead { display: none; }
	table.order, table.order tbody, table.order tr, table.order td { display: block; }
	table.order tr { border-bottom: 1px solid var(--border); padding: 6px 4px; }
	table.order td { border: 0; padding: 2px 6px; }
	table.order td[data-label]::before { content: attr(data-label) ": "; color: var(--muted); font-size: 12px; }
	table.order td.pos, table.order td.pri { display: inline-block; }
	.scroller { overflow-x: visible; }
}
`;

/**
 * The page's script (dashboard-client.mjs, linted with the unit), with CRLF read as LF before it is hashed or embedded:
 * a Windows checkout's line ends would otherwise change the script, and with it the hash the page's CSP and _headers
 * allow, between machines.
 */
export function clientScript(): string
{
	return readFileSync(join(import.meta.dirname, "dashboard-client.mjs"), "utf8").replace(/\r\n/g, "\n");
}

/** The whole page for `data`: the data as JSON in a non-executing script element, then the client script, both inline. */
export function renderHtml(data: DashboardData, script = clientScript(), style = STYLE): string
{
	if (/<\/script/i.test(script) || /<\/style/i.test(style))
	{
		throw new Error("dashboard: the inline script or style contains a closing tag, which would end its element early");
	}
	return [
		"<!doctype html>",
		"<html lang=\"en\">",
		"<head>",
		"<meta charset=\"utf-8\">",
		"<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
		"<meta name=\"robots\" content=\"noindex, nofollow\">",
		"<meta name=\"referrer\" content=\"no-referrer\">",
		`<meta http-equiv="Content-Security-Policy" content="${contentSecurityPolicy(script, style, false)}">`,
		"<title>Backlog dashboard</title>",
		`<style>${style}</style>`,
		"</head>",
		"<body>",
		"<div class=\"wrap\" id=\"app\"><p>Loading the backlog… (this page needs JavaScript)</p></div>",
		`<script type="application/json" id="dashboard-data">${embedJson(data)}</script>`,
		`<script>${script}</script>`,
		"</body>",
		"</html>",
		"",
	].join("\n");
}

/** The short sha of HEAD in `dir`, or undefined outside git. */
function shortHead(dir: string): string | undefined
{
	try
	{
		return execFileSync("git", ["rev-parse", "--short", "HEAD"], {
			cwd: dir,
			encoding: "utf8",
			stdio: ["ignore", "pipe", "ignore"],
		}).trim();
	}
	catch
	{
		return undefined;
	}
}

/**
 * Whether `value` has the run journal shape the page reads (claims.ts RunJournal): an ID, a start time, `n` and `c` as
 * numbers (shown as the run's items and concurrency), and events each with a kind, a time, a string ID if any, and, on a
 * `plan`, a list of string IDs (runs.ts runProgress iterates it).
 */
export function isRunJournal(value: unknown): value is RunJournal
{
	const j = value as Partial<RunJournal> | null;
	const strings = (x: unknown) => Array.isArray(x) && x.every((v) => typeof v === "string");
	return typeof j === "object" && j !== null && typeof j.id === "string" && typeof j.startedAt === "string" && typeof j.n === "number"
		&& typeof j.c === "number" && Array.isArray(j.events)
		&& j.events.every((e) => typeof e === "object" && e !== null && typeof e.kind === "string" && typeof e.at === "string"
			&& (e.id === undefined || typeof e.id === "string") && (e.kind !== "plan" || e.items === undefined || strings(e.items)));
}

/** The newest ended run's journal in `ended` (`R<stamp>.json`; IDs sort by start time), or undefined. */
export function newestEnded(ended: string): RunJournal | undefined
{
	if (!existsSync(ended))
	{
		return undefined;
	}
	const newest = readdirSync(ended).filter((n) => /^R\d{8}T\d{6}Z\.json$/.test(n)).sort().at(-1);
	if (newest === undefined)
	{
		return undefined;
	}
	try
	{
		const journal: unknown = JSON.parse(readFileSync(join(ended, newest), "utf8"));
		return isRunJournal(journal) ? journal : undefined;
	}
	catch
	{
		// An ended journal that doesn't parse is history, not the current state: the page shows no last run.
		return undefined;
	}
}

/** The files the CLI owns in `--out`, in the order it writes them: _headers first (see {@link writeSite}). */
export const SITE_FILES = ["_headers", "data.json", "index.html"] as const;

/**
 * Writes the site into `out`: every file in {@link SITE_FILES} is removed first, then each is written in that order, so a
 * run that stops part way never leaves a new page beside an old _headers whose CSP hash would block its script, nor old
 * files that look current. `write` is the file writer (tests pass one that fails part way).
 */
export function writeSite(out: string, files: Record<(typeof SITE_FILES)[number], string>, write: (path: string, text: string) => void = writeFileSync): void
{
	mkdirSync(out, {
		recursive: true,
	});
	for (const name of SITE_FILES)
	{
		rmSync(join(out, name), {
			force: true,
		});
	}
	for (const name of SITE_FILES)
	{
		write(join(out, name), files[name]);
	}
}

const repoRoot = resolve(import.meta.dirname, "../..");

/** The CLI (this module's header): reads, shapes and writes the three files; returns its exit code. */
export function main(argv: string[], root = repoRoot, now: () => Date = () => new Date()): number
{
	const { values } = parseArgs({
		args: argv,
		options: {
			out: {
				type: "string",
			},
		},
	});
	if (values.out === undefined || values.out === "")
	{
		console.error("usage: node scripts/backlog-vault/dashboard.ts --out <dir>");
		return 1;
	}
	const paths = resolveForLedger(root);
	paths.warnings.forEach((w) => console.error(w));
	if (paths.layout === "none")
	{
		console.error(`dashboard: ${NO_BACKLOG_MESSAGE}`);
		return 3;
	}
	const dir = cacheDir(root);
	const cache = readCache(dir);
	if (cache === undefined)
	{
		console.error(`dashboard: ${new NoCacheError(dir).message}`);
		return 2;
	}
	// The ledger and text records as cli.ts reads them for INDEX.md (the resolver's ledger, its folder by its real path).
	const auditPath = realLedgerPath(resolve(root, ledgerPathFor(root)));
	const records: TextRecord[] = readRecords(fragmentsDirFor(auditPath));
	const live = liveBacklog(root, records);
	if (live === undefined)
	{
		console.error(`dashboard: ${new NoCacheError(dir).message}`);
		return 2;
	}
	// The generic reason, as the page shows it: the tool's own message can quote the issue's text (problemReason).
	for (const p of live.problems ?? [])
	{
		console.error(`dashboard: skipped issue #${p.issue}${p.id ? ` (${p.id})` : ""}: ${problemReason(p, live.problems ?? [])}`);
	}
	const productCommit = shortHead(root);
	let asOf: string | undefined;
	try
	{
		asOf = existsSync(auditPath) ? asOfLine(recordedTexts(records), {
			entries: readLedger(auditPath),
			head: productCommit ?? "unknown",
		}) : undefined;
	}
	catch (error)
	{
		console.error(`dashboard: no As of line (${(error as Error).message})`);
	}
	const state = runState(root);
	let journal: RunJournal | undefined;
	let claims: Claim[] = [];
	let runError: string | undefined;
	try
	{
		journal = readRunJournal(root);
		if (journal !== undefined && !isRunJournal(journal))
		{
			throw new ClaimsError(`${state.journal} is not a run journal: it has no id, startedAt or list of events`);
		}
		claims = readClaims(root);
	}
	catch (error)
	{
		// Whatever failed (a journal or claim that doesn't parse, or one of the wrong shape), the page still shows the
		// backlog, and the run's place says why the run couldn't be read.
		journal = undefined;
		runError = (error as Error).message;
	}
	let pending = "";
	try
	{
		pending = readFileSync(state.needsInput, "utf8");
	}
	catch
	{
		// No questions file: nothing waits for the owner.
	}
	const data = dashboardData({
		live,
		cache,
		pending,
		journal,
		lastJournal: journal === undefined ? newestEnded(state.ended) : undefined,
		claims,
		runError,
		asOf,
		generatedAt: now().toISOString(),
		productCommit,
		// In today's layout the records are the product's own, at its commit.
		backlogCommit: paths.layout === "separate" ? shortHead(paths.git!) : productCommit,
	});
	const out = resolve(values.out);
	const script = clientScript();
	writeSite(out, {
		"_headers": headersFile(script, STYLE),
		"data.json": `${JSON.stringify(data, null, "\t")}\n`,
		"index.html": renderHtml(data, script),
	});
	console.log(`dashboard: wrote ${join(out, "index.html")} (${data.open.length} open, ${data.done.length} done, ${data.questions.length} question(s))`);
	return 0;
}

if (isRunDirectly(import.meta.url))
{
	process.exitCode = main(process.argv.slice(2));
}
