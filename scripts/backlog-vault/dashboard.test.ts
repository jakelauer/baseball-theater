/**
 * dashboard.ts: the read-only backlog dashboard. The shaping is tested as a pure function over a small issue cache,
 * text records, a questions file and a run journal; the page is tested for its embedded JSON staying inside its
 * element whatever a title holds; and the CLI is run in-process against a temporary backlog checkout and cache.
 */
import { createHash } from "node:crypto";
import {
	mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
	afterEach, beforeEach, describe, expect, it, vi,
} from "vitest";
import type { Claim, RunJournal } from "./claims.ts";
import type { DashboardInput } from "./dashboard.ts";
import {
	clientScript, contentSecurityPolicy, dashboardData, embedJson, headersFile, main, newestEnded, questionOptions, renderHtml, STYLE,
} from "./dashboard.ts";
import { liveBacklog } from "./doc-index.ts";
import type { CachedIssue, IssueCache } from "./github.ts";
import { itemsFromCache } from "./github.ts";
import type { RecordInput, TextRecord } from "./text-records.ts";
import {
	parseRecord, renderFields, renderRecord,
} from "./text-records.ts";
import { triageIssues } from "./triage.ts";

const REPO = "owner/product";
const EVIL = "</script><img src=x onerror=alert(1)> & <!-- \u2028";

/** A trusted story issue with its fields block. */
function story(n: number, title: string, status: string, fields: Record<string, unknown>, extra: Partial<CachedIssue> = {}): CachedIssue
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

function bug(n: number, title: string, extra: Partial<CachedIssue> = {}): CachedIssue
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
function created(id: string, issue: number, fields: string): TextRecord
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

function fixtureCache(): IssueCache
{
	return {
		repo: REPO,
		trusted: ["owner"],
		syncedAt: "2026-12-03T00:00:00Z",
		issues: [
			story(1, "Shipped base", "done", {}),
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
			bug(70, "Accepted bug"),
			bug(71, "Unaccepted bug"),
			{
				number: 80,
				title: `Outside ${EVIL}`,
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

const RECORDS = [created("B70", 70, "### Backlog fields\n\n```yaml\npriority: 2\ngroup: \"g1\"\n```\n")];

const PENDING = [
	"# Needs your input",
	"",
	"## Which way for S5?",
	"",
	"Blocks: S5",
	"",
	"Some **context** with `code` and <b>html</b>.",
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

const at = (m: number) => `2026-12-03T10:${String(m).padStart(2, "0")}:00.000Z`;
const JOURNAL: RunJournal = {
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
		{
			kind: "interrupted",
			at: at(8),
		},
	],
};

const CLAIM: Claim = {
	id: "S2",
	files: ["web/a.ts", "web/b.ts"],
	symbols: [],
	docLines: [],
	barrier: false,
	mergeAfter: ["S4"],
	claimedAt: at(6),
	issue: 102,
};

function input(over: Partial<DashboardInput> = {}): DashboardInput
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

describe("dashboardData", () =>
{
	it("lists open items in compareOpen order, with eligibility and what each waits for", () =>
	{
		const d = dashboardData(input());
		expect(d.open.map((r) => r.id)).toEqual(["S4", "S7", "B70", "S2", "S3", "S31", "S9", "B71", "S5", "S6"]);
		expect(d.open.map((r) => r.position)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]);
		const row = (id: string) => d.open.find((r) => r.id === id)!;
		expect(row("S2")).toMatchObject({
			eligible: true,
			waitingOn: [],
			milestone: "v3.4.0",
			areas: ["web"],
			url: `https://github.com/${REPO}/issues/102`,
			dependsOn: [{
				id: "S1",
				status: "done",
				url: `https://github.com/${REPO}/issues/101`,
			}],
			dependents: ["S3"],
		});
		expect(row("S3")).toMatchObject({
			eligible: false,
			waitingOn: ["S2 (todo)"],
		});
		expect(row("S7")).toMatchObject({
			eligible: false,
			waitingOn: ["design S31 (todo)"],
			design: [{
				id: "S31",
				status: "todo",
			}],
		});
		expect(row("S4")).toMatchObject({
			eligible: false,
			waitingOn: [],
		});
		expect(row("S5").waitingOn).toEqual(["the owner's answer to “Which way for S5?”"]);
		expect(row("S6").waitingOn).toEqual(["the owner (blocked, with no question asked yet)"]);
		expect(row("B70")).toMatchObject({
			kind: "bug",
			priority: 2,
			group: "g1",
			eligible: true,
		});
		expect(row("B71")).toMatchObject({
			priority: null,
			eligible: false,
			waitingOn: ["acceptance (no recorded fields block yet)"],
		});
	});

	it("counts, closed lists and statuses", () =>
	{
		const d = dashboardData(input());
		expect(d.counts).toEqual({
			doing: 1,
			todo: 7,
			blocked: 2,
			eligible: 4,
			done: 1,
			superseded: 1,
			openStories: 8,
			openBugs: 2,
		});
		expect(d.done.map((r) => r.id)).toEqual(["S1"]);
		expect(d.superseded.map((r) => r.id)).toEqual(["S8"]);
		expect(d.statuses.S31).toBe("todo");
		expect(d.repoUrl).toBe(`https://github.com/${REPO}`);
	});

	it("orders questions most-blocking first, reads their options, and lists blocked items no question names", () =>
	{
		const d = dashboardData(input());
		expect(d.questions.map((q) => q.heading)).toEqual(["Which way for S5?", "A question blocking nothing"]);
		expect(d.questions[0]).toMatchObject({
			blocks: [{
				id: "S5",
				status: "blocked",
			}],
			options: ["Keep it (Recommended)", "Drop it"],
		});
		expect(d.questions[0]!.text.startsWith("Blocks: S5")).toBe(true);
		expect(d.blockedWithoutQuestion.map((b) => b.id)).toEqual(["S6"]);
	});

	it("summarizes the open run and its claims", () =>
	{
		const d = dashboardData(input());
		expect(d.run).toMatchObject({
			id: JOURNAL.id,
			gateOpen: true,
			interrupted: true,
			lastEventAt: at(8),
		});
		expect(d.run!.items).toEqual([
			{
				id: "S4",
				state: "finished",
				latest: {
					kind: "merged",
					at: at(4),
				},
				pr: 900,
				prUrl: `https://github.com/${REPO}/pull/900`,
				issueUrl: `https://github.com/${REPO}/issues/104`,
			},
			expect.objectContaining({
				id: "S2",
				state: "parked",
			}),
			expect.objectContaining({
				id: "S3",
				state: "next",
				latest: null,
			}),
		]);
		expect(d.run!.reviews[0]).toMatchObject({
			review: "backlog",
			due: true,
			score: 7,
			threshold: 6,
		});
		expect(d.lastRun).toBeNull();
		expect(d.claims).toEqual([{
			id: "S2",
			claimedAt: at(6),
			files: 2,
			barrier: false,
			mergeAfter: ["S4"],
			url: `https://github.com/${REPO}/issues/102`,
		}]);
	});

	it("shows the newest ended run only when none is open", () =>
	{
		const d = dashboardData(input({
			journal: undefined,
			lastJournal: {
				...JOURNAL,
				events: [...JOURNAL.events, {
					kind: "gate-close",
					at: at(9),
				}],
			},
		}));
		expect(d.run).toBeNull();
		expect(d.lastRun).toMatchObject({
			id: JOURNAL.id,
			gateOpen: false,
		});
	});

	it("reads an item started and not parked as in flight, and a journal with no events as ending at its start", () =>
	{
		const d = dashboardData(input({
			journal: {
				...JOURNAL,
				events: [...JOURNAL.events, {
					kind: "item-start",
					id: "S3",
					at: at(9),
				}],
			},
		}));
		expect(d.run!.items.find((i) => i.id === "S3")).toMatchObject({
			state: "in flight",
			issueUrl: `https://github.com/${REPO}/issues/103`,
			prUrl: null,
		});
		expect(dashboardData(input({
			journal: {
				...JOURNAL,
				events: [],
			},
		})).run).toMatchObject({
			lastEventAt: JOURNAL.startedAt,
			gateOpen: false,
			interrupted: false,
			items: [],
		});
	});

	it("names a design story no issue carries, an open Source, and the issues the backlog skipped", () =>
	{
		const cache = fixtureCache();
		cache.issues.push(
			story(10, "Waits for a missing design", "todo", {
				priority: 7,
				design: ["S99"],
			}),
			{
				...story(11, "Why is this?", "todo", {
					priority: 8,
				}),
				body: `**Gap:** g\n\n**Source:** Open: ask the owner\n\n${renderFields({
					priority: 8,
				})}`,
			},
			// Two trusted issues carrying one ID: github.ts itemsFromCache skips both and reports them.
			story(12, "Twin one", "todo", {}, {
				number: 500,
			}),
			story(12, "Twin two", "todo", {}, {
				number: 501,
			}),
		);
		const { items, problems } = itemsFromCache(cache, RECORDS);
		const d = dashboardData(input({
			cache,
			live: {
				items,
				repo: REPO,
				problems,
			},
			productCommit: undefined,
			asOf: undefined,
		}));
		const row = (id: string) => d.open.find((r) => r.id === id)!;
		expect(row("S10").waitingOn).toEqual(["design S99 (unknown)"]);
		expect(row("S10").design).toEqual([{
			id: "S99",
			status: null,
			url: null,
		}]);
		expect(row("S11").waitingOn).toEqual(["the owner to settle its Source (rule 19)"]);
		expect(d.problems.map((p) => [p.issue, p.id])).toEqual([[500, "S12"], [501, "S12"]]);
		expect(d.triage).toEqual([]);
		expect(d.productCommit).toBeNull();
		expect(d.asOf).toBeNull();
	});

	it("never embeds an issue body, and gives triage issues their number and title only", () =>
	{
		const d = dashboardData(input());
		expect(JSON.stringify(d)).not.toContain("SECRET-BODY-TEXT");
		expect(JSON.stringify(d)).not.toContain("**Gap:**");
		expect(d.triage).toEqual([{
			number: 80,
			title: `Outside ${EVIL}`,
			url: `https://github.com/${REPO}/issues/80`,
		}]);
	});

	it("builds no link when the cache's repo isn't owner/name", () =>
	{
		const base = input();
		const d = dashboardData({
			...base,
			live: {
				...base.live,
				repo: "evil.example/x/y",
			},
		});
		expect(d.repoUrl).toBeNull();
		expect(d.open.every((r) => r.url === null)).toBe(true);
	});
});

describe("questionOptions", () =>
{
	it("reads the bullets after Options:, and none without the line", () =>
	{
		expect(questionOptions("Options:\n\n- a\n* b\n\nOn answer: x\n- c")).toEqual(["a", "b"]);
		expect(questionOptions("- a\n- b")).toEqual([]);
	});
});

describe("the page", () =>
{
	it("embeds the data as JSON that can't end its element, and reads back unchanged", () =>
	{
		const data = dashboardData(input());
		const html = renderHtml(data);
		const json = /<script type="application\/json" id="dashboard-data">(.*?)<\/script>/s.exec(html)![1]!;
		expect(json).not.toMatch(/[<>&\u2028\u2029]/);
		expect(JSON.parse(json)).toEqual(data);
		// The only closing script tags are the two elements' own.
		expect(html.match(/<\/script/gi)).toHaveLength(2);
		expect(html).not.toContain("<img");
		expect(embedJson({
			t: EVIL,
		})).toBe("{\"t\":\"\\u003c/script\\u003e\\u003cimg src=x onerror=alert(1)\\u003e \\u0026 \\u003c!-- \\u2028\"}");
	});

	it("allows its one inline script and style by hash, in the meta tag and in _headers", () =>
	{
		const script = clientScript();
		const html = renderHtml(dashboardData(input()), script);
		const hash = (t: string) => createHash("sha256").update(t).digest("base64");
		const inlineScript = /<script>(.*?)<\/script>/s.exec(html)![1]!;
		const inlineStyle = /<style>(.*?)<\/style>/s.exec(html)![1]!;
		expect(inlineScript).toBe(script);
		expect(inlineStyle).toBe(STYLE);
		const meta = contentSecurityPolicy(script, STYLE, false);
		expect(html).toContain(`content="${meta}"`);
		expect(meta).toContain(`script-src 'sha256-${hash(script)}'`);
		expect(meta).toContain(`style-src 'sha256-${hash(STYLE)}'`);
		expect(meta).not.toContain("unsafe-inline");
		expect(meta).not.toContain("frame-ancestors");
		const headers = headersFile(script, STYLE);
		expect(headers).toContain("X-Robots-Tag: noindex");
		expect(headers).toContain(`Content-Security-Policy: ${contentSecurityPolicy(script, STYLE)}`);
		expect(headers).toContain("frame-ancestors 'none'");
	});

	it("refuses an inline script or style that would close its own element", () =>
	{
		expect(() => renderHtml(dashboardData(input()), "x = '</script>'")).toThrow(/closing tag/);
		expect(() => renderHtml(dashboardData(input()), "x", "</style>")).toThrow(/closing tag/);
	});

	it("ships a client script that parses and inserts data only as text", () =>
	{
		const script = clientScript();
		expect(() => new Function(script)).not.toThrow();
		expect(script).not.toMatch(/innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(/);
	});
});

describe("the CLI", () =>
{
	let dir = "";
	beforeEach(() =>
	{
		dir = mkdtempSync(join(tmpdir(), "dashboard-"));
		// A separate backlog checkout (outside git, so never the product's own repository) and a cache of the test's own.
		mkdirSync(join(dir, "backlog/pending"), {
			recursive: true,
		});
		mkdirSync(join(dir, "backlog/runs/ended"), {
			recursive: true,
		});
		writeFileSync(join(dir, "backlog/AUDIT.md"), "# Audit\n");
		writeFileSync(join(dir, "backlog/pending/needs-input.md"), PENDING);
		writeFileSync(join(dir, "backlog/runs/ended/R20261203T100000Z.json"), JSON.stringify(JOURNAL));
		vi.stubEnv("BT_BACKLOG_DIR", join(dir, "backlog"));
		vi.stubEnv("BT_BACKLOG_CACHE", join(dir, "cache"));
		vi.stubEnv("BT_AUDIT_LEDGER", undefined);
		vi.spyOn(console, "error").mockImplementation(() => undefined);
		vi.spyOn(console, "log").mockImplementation(() => undefined);
	});
	afterEach(() =>
	{
		vi.unstubAllEnvs();
		vi.restoreAllMocks();
		rmSync(dir, {
			recursive: true,
			force: true,
		});
	});

	it("exits 1 without --out", () =>
	{
		expect(main([])).toBe(1);
	});

	it("exits 2 with no issue cache, naming the sync", () =>
	{
		expect(main(["--out", join(dir, "site")])).toBe(2);
		expect(vi.mocked(console.error).mock.calls.flat().join("\n")).toMatch(/pnpm backlog:sync/);
	});

	it("exits 3 with no backlog records", () =>
	{
		vi.stubEnv("BT_BACKLOG_DIR", join(dir, "nowhere"));
		// The product root is a folder with no docs/v3/AUDIT.md and no .backlog, so nothing is found.
		expect(main(["--out", join(dir, "site")], dir)).toBe(3);
	});

	it("writes index.html, data.json and _headers from the cache and the backlog checkout", () =>
	{
		mkdirSync(join(dir, "cache"));
		writeFileSync(join(dir, "cache/issues.json"), JSON.stringify(fixtureCache()));
		expect(liveBacklog(dir)).toBeDefined();
		expect(main(["--out", join(dir, "site")], undefined, () => new Date("2026-12-03T12:00:00Z"))).toBe(0);
		const data = JSON.parse(readFileSync(join(dir, "site/data.json"), "utf8"));
		expect(data.generatedAt).toBe("2026-12-03T12:00:00.000Z");
		expect(data.questions).toHaveLength(2);
		expect(data.lastRun.id).toBe(JOURNAL.id);
		expect(data.run).toBeNull();
		const html = readFileSync(join(dir, "site/index.html"), "utf8");
		expect(html).toContain("<!doctype html>");
		expect(html).not.toContain("SECRET-BODY-TEXT");
		expect(readFileSync(join(dir, "site/_headers"), "utf8")).toContain("X-Robots-Tag: noindex");
	});

	it("shows an unreadable open journal as the run's error, and no questions file as none", () =>
	{
		mkdirSync(join(dir, "cache"));
		writeFileSync(join(dir, "cache/issues.json"), JSON.stringify(fixtureCache()));
		mkdirSync(join(dir, "backlog/runs/R20261204T100000Z"));
		writeFileSync(join(dir, "backlog/runs/R20261204T100000Z/run.json"), "{");
		rmSync(join(dir, "backlog/pending/needs-input.md"));
		expect(main(["--out", join(dir, "site")])).toBe(0);
		const data = JSON.parse(readFileSync(join(dir, "site/data.json"), "utf8"));
		expect(data.runError).toMatch(/is not a run journal/);
		expect(data.run).toBeNull();
		expect(data.questions).toEqual([]);
	});

	it("reads no journal from an ended folder that has none, or whose newest doesn't parse", () =>
	{
		expect(newestEnded(join(dir, "missing"))).toBeUndefined();
		expect(newestEnded(join(dir, "backlog/pending"))).toBeUndefined();
		writeFileSync(join(dir, "backlog/runs/ended/R20261204T100000Z.json"), "{");
		expect(newestEnded(join(dir, "backlog/runs/ended"))).toBeUndefined();
	});
});
