/**
 * The small backlog dashboard.test.ts and dashboard-client.test.ts share: an issue cache with every status, dependency
 * and design case the Order tab shows, a bug's create record, a questions file and a run journal. A test helper only.
 */
import type { Claim, RunJournal } from "./claims.ts";
import type { DashboardInput } from "./dashboard.ts";
import type { CachedIssue, IssueCache } from "./github.ts";
import { itemsFromCache } from "./github.ts";
import type { RecordInput, TextRecord } from "./text-records.ts";
import {
	parseRecord, renderFields, renderRecord,
} from "./text-records.ts";
import { triageIssues } from "./triage.ts";

export const REPO = "owner/product";
/** A string that would break out of a script element or add markup if it were ever inserted as HTML. */
export const EVIL = "</script><img src=x onerror=alert(1)> & <!-- \u2028 \u2029";

/** A trusted story issue with its fields block. */
export function story(n: number, title: string, status: string, fields: Record<string, unknown>, extra: Partial<CachedIssue> = {}): CachedIssue
{
	const closed = status === "done" || status === "superseded";
	return {
		number: 100 + n,
		title: `S${n}: ${title}`,
		state: closed ? "closed" : "open",
		state_reason: status === "superseded" ? "not_planned" : closed ? "completed" : null,
		labels: [{
			name: "story",
		}, {
			name: `status:${status}`,
		}],
		user: {
			login: "owner",
		},
		body: `**Gap:** g\n\n**Source:** Feature: X\n\n${renderFields({
			priority: 5,
			depends_on: [],
			scope_files: ["web/x.ts"],
			...fields,
		})}`,
		...extra,
	};
}

/** A trusted bug issue, open and `todo` unless `extra` says otherwise. */
export function bug(n: number, title: string, extra: Partial<CachedIssue> = {}): CachedIssue
{
	return {
		number: n,
		title,
		state: "open",
		labels: [{
			name: "bug",
		}, {
			name: "status:todo",
		}],
		user: {
			login: "owner",
		},
		body: "steps",
		...extra,
	};
}

/** A bug's create record, which accepts it with a priority (github.ts itemText). */
export function created(id: string, issue: number, fields: string): TextRecord
{
	const input: RecordInput = {
		kind: "create",
		id,
		date: "2026-11-21",
		stamp: "2026-11-21T00:00:01Z",
		head: "h",
		body: fields,
		issue,
	};
	return parseRecord(renderRecord(input), `2026-11-21/20261121T000001Z-${id}-create.md`);
}

const closedBug = (n: number, title: string) => bug(n, title, {
	state: "closed",
	state_reason: "completed",
	labels: [{
		name: "bug",
	}, {
		name: "status:done",
	}],
});

export function fixtureCache(): IssueCache
{
	return {
		repo: REPO,
		trusted: ["owner"],
		syncedAt: "2026-12-03T00:00:00Z",
		issues: [
			story(1, "Shipped base", "done", {}),
			story(20, "Shipped later", "done", {}),
			// Done, and depends on an open item: never listed among that item's dependents.
			story(13, "Done, after S2", "done", {
				depends_on: ["S2"],
			}),
			closedBug(60, "Fixed bug"),
			story(2, "Ready next", "todo", {
				priority: 2,
				depends_on: ["S1"],
			}, {
				milestone: {
					number: 1,
					title: "v3.4.0",
				},
				labels: [{
					name: "story",
				}, {
					name: "status:todo",
				}, {
					name: "area:web",
				}],
			}),
			story(3, "Waits for S2", "todo", {
				priority: 3,
				depends_on: ["S2"],
			}),
			story(4, "In progress", "doing", {
				priority: 9,
			}),
			story(5, "Stuck on a question", "blocked", {
				priority: 1,
			}),
			story(6, "Stuck with no question", "blocked", {
				priority: 1,
			}),
			story(31, "A design", "todo", {
				priority: 4,
			}),
			story(7, "UI waits on design", "todo", {
				priority: 1,
				design: ["S31"],
			}),
			story(8, "Dropped", "superseded", {}),
			story(9, EVIL, "todo", {
				priority: 6,
			}),
			story(14, "Waits on every other kind of dependency", "todo", {
				priority: 10,
				depends_on: ["S5", "S4", "S8", "S404"],
			}),
			story(15, "Its design is done", "todo", {
				priority: 11,
				design: ["S1"],
			}),
			bug(70, "Accepted bug"),
			bug(71, "Unaccepted bug"),
			{
				number: 80,
				title: `Outside ${EVIL} <b>x</b>`,
				state: "open",
				labels: [],
				user: {
					login: "stranger",
				},
				body: "SECRET-BODY-TEXT must never be embedded",
			},
		],
	};
}

export const RECORDS = [created("B70", 70, "### Backlog fields\n\n```yaml\npriority: 2\ngroup: \"g1\"\n```\n")];

export const PENDING = [
	"# Needs your input",
	"",
	"## Which way for S5?",
	"",
	"Blocks: S5",
	"",
	"Some **context** with `code`, <b>html</b>, [a link](javascript:alert(1)) and [a real one](https://example.com/x).",
	"",
	"Options:",
	"",
	"- Keep it (Recommended)",
	"- Drop it",
	"",
	"On answer: do it.",
	"",
	"## A question blocking nothing",
	"",
	"Text.",
	"",
].join("\n");

export const at = (m: number) => `2026-12-03T10:${String(m).padStart(2, "0")}:00.000Z`;

export const JOURNAL: RunJournal = {
	id: "R20261203T100000Z",
	n: 3,
	c: 2,
	startedAt: at(0),
	events: [
		{
			kind: "plan",
			items: ["S4", "S2", "S3"],
			at: at(0),
		},
		{
			kind: "gate-open",
			at: at(1),
		},
		{
			kind: "item-start",
			id: "S4",
			at: at(2),
		},
		{
			kind: "pr-open",
			id: "S4",
			pr: 900,
			at: at(3),
		},
		{
			kind: "merged",
			id: "S4",
			at: at(4),
		},
		{
			kind: "review-score",
			id: "S4",
			review: "backlog",
			score: 7,
			threshold: 6,
			due: true,
			reason: "S4 changed the order",
			at: at(5),
		},
		{
			kind: "item-start",
			id: "S2",
			at: at(6),
		},
		{
			kind: "park",
			id: "S2",
			at: at(7),
		},
		// After the park, which a pull request does not end (runs.ts runProgress).
		{
			kind: "pr-open",
			id: "S2",
			pr: 901,
			at: at(8),
		},
		{
			kind: "interrupted",
			at: at(9),
		},
	],
};

export const CLAIM: Claim = {
	id: "S2",
	files: ["web/a.ts", "web/b.ts"],
	symbols: [],
	docLines: [],
	barrier: false,
	mergeAfter: ["S4"],
	claimedAt: at(6),
	issue: 102,
};

/** The dashboard's input for {@link fixtureCache}, with `over` laid over it. */
export function fixtureInput(over: Partial<DashboardInput> = {}): DashboardInput
{
	const cache = fixtureCache();
	const { items, problems } = itemsFromCache(cache, RECORDS);
	return {
		live: {
			items,
			repo: cache.repo,
			problems,
			triage: triageIssues(cache).map((i) => ({
				number: i.number,
				title: i.title,
			})),
		},
		cache,
		pending: PENDING,
		journal: JOURNAL,
		lastJournal: undefined,
		claims: [CLAIM],
		generatedAt: "2026-12-03T12:00:00.000Z",
		productCommit: "abc1234",
		backlogCommit: "def5678",
		asOf: "**As of:** 2026-12-03 (HEAD `abc1234`) — **S1** landed: it works.",
		...over,
	};
}

/** An input with nothing in it: no items, questions, run or claims. */
export function emptyInput(): DashboardInput
{
	return {
		live: {
			items: [],
			repo: REPO,
			problems: [],
			triage: [],
		},
		cache: {
			repo: REPO,
			trusted: ["owner"],
			syncedAt: "2026-12-03T00:00:00Z",
			issues: [],
		},
		pending: "",
		journal: undefined,
		lastJournal: undefined,
		claims: [],
		generatedAt: "2026-12-03T12:00:00.000Z",
	};
}
