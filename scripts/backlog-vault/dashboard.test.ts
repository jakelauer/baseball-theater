/**
 * dashboard.ts: the read-only backlog dashboard. The shaping is tested as a pure function over a small issue cache
 * (dashboard-fixture.ts), text records, a questions file and a run journal; the page is tested for its embedded JSON
 * staying inside its element whatever a title holds; and the CLI is run in-process against a temporary backlog
 * checkout and cache. dashboard-client.test.ts runs the page's script in jsdom.
 */
import { createHash } from "node:crypto";
import {
	existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { basename, join } from "node:path";
import {
	afterEach, beforeEach, describe, expect, it, vi,
} from "vitest";
import {
	clientScript, contentSecurityPolicy, dashboardData, embedJson, headersFile, isRunJournal, main, newestEnded, problemReason, questionOptions, readiness,
	renderHtml, SITE_FILES, STYLE, writeSite,
} from "./dashboard.ts";
import {
	CLAIM, emptyInput, EVIL, fixtureCache, fixtureInput, JOURNAL, PENDING, RECORDS, REPO, at, story,
} from "./dashboard-fixture.ts";
import type { RunJournal } from "./claims.ts";
import { itemsFromCache } from "./github.ts";
import { REVIEW_CEILING_ITEMS } from "./runs.ts";
import { renderFields } from "./text-records.ts";

const url = (n: number) => `https://github.com/${REPO}/issues/${n}`;

describe("dashboardData", () =>
{
	it("lists open items in compareOpen order, with readiness and what each waits for", () =>
	{
		const d = dashboardData(fixtureInput());
		expect(d.open.map((r) => r.id)).toEqual(["S4", "S7", "B70", "S2", "S3", "S31", "S9", "S14", "S15", "B71", "S5", "S6"]);
		expect(d.open.map((r) => r.position)).toEqual([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]);
		const row = (id: string) => d.open.find((r) => r.id === id)!;
		expect(row("S2")).toMatchObject({
			ready: true,
			waitingOn: [],
			milestone: "v3.4.0",
			areas: ["web"],
			url: url(102),
			dependsOn: [{
				id: "S1",
				status: "done",
				url: url(101),
			}],
			// S13 depends on S2 too, but it is done: only open dependents are listed.
			dependents: ["S3"],
		});
		expect(row("S3")).toMatchObject({
			ready: false,
			waitingOn: ["S2 (todo)"],
		});
		expect(row("S7")).toMatchObject({
			ready: false,
			waitingOn: ["design S31 (todo)"],
			design: [{
				id: "S31",
				status: "todo",
			}],
		});
		expect(row("S4")).toMatchObject({
			ready: false,
			waitingOn: [],
		});
		expect(row("S5").waitingOn).toEqual(["the owner's answer to “Which way for S5?”"]);
		expect(row("S6").waitingOn).toEqual(["the owner (blocked, with no question asked yet)"]);
		expect(row("B70")).toMatchObject({
			kind: "bug",
			priority: 2,
			group: "g1",
			ready: true,
		});
		expect(row("B71")).toMatchObject({
			priority: null,
			ready: false,
			waitingOn: ["the owner to accept it (no priority recorded yet)"],
		});
	});

	it("waits on a dependency that is blocked, doing, superseded or no item at all, and is ready once its design is done", () =>
	{
		const d = dashboardData(fixtureInput());
		const row = (id: string) => d.open.find((r) => r.id === id)!;
		expect(row("S14")).toMatchObject({
			ready: false,
			waitingOn: ["S5 (blocked), S4 (doing), S8 (superseded), S404 (unknown)"],
		});
		expect(row("S14").dependsOn.map((x) => x.status)).toEqual(["blocked", "doing", "superseded", null]);
		expect(row("S15")).toMatchObject({
			ready: true,
			waitingOn: [],
			design: [{
				id: "S1",
				status: "done",
			}],
		});
	});

	it("counts, and lists closed items highest ID first", () =>
	{
		const d = dashboardData(fixtureInput());
		expect(d.counts).toEqual({
			doing: 1,
			todo: 9,
			blocked: 2,
			ready: 5,
			done: 4,
			superseded: 1,
			openStories: 10,
			openBugs: 2,
		});
		expect(d.done.map((r) => [r.id, r.kind, r.title])).toEqual([
			["B60", "bug", "Fixed bug"],
			["S20", "story", "Shipped later"],
			["S13", "story", "Done, after S2"],
			["S1", "story", "Shipped base"],
		]);
		expect(d.superseded.map((r) => r.id)).toEqual(["S8"]);
		expect(d.repoUrl).toBe(`https://github.com/${REPO}`);
		expect(d).not.toHaveProperty("statuses");
	});

	it("orders questions most-blocking first, reads their options, and lists blocked items no question names", () =>
	{
		const d = dashboardData(fixtureInput());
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

	it("summarizes the open run, shows a parked item's park as its latest event, and gives no review verdict", () =>
	{
		const d = dashboardData(fixtureInput());
		expect(d.run).toMatchObject({
			id: JOURNAL.id,
			newStoryHold: true,
			interrupted: true,
			lastEventAt: at(9),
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
				issueUrl: url(104),
			},
			{
				id: "S2",
				state: "parked",
				latest: {
					kind: "park",
					at: at(7),
				},
				pr: 901,
				prUrl: `https://github.com/${REPO}/pull/901`,
				issueUrl: url(102),
			},
			expect.objectContaining({
				id: "S3",
				state: "not started",
				latest: null,
			}),
		]);
		expect(d.run!.reviews).toEqual([{
			review: "backlog",
			score: 7,
			threshold: 6,
			at: at(5),
			reason: "S4 changed the order",
			merged: ["S4"],
			ceiling: REVIEW_CEILING_ITEMS,
		}, {
			review: "parity",
			score: null,
			threshold: null,
			at: null,
			reason: null,
			merged: ["S4"],
			ceiling: REVIEW_CEILING_ITEMS,
		}]);
		expect(d.lastRun).toBeNull();
		expect(d.claims).toEqual([{
			id: "S2",
			claimedAt: at(6),
			files: 2,
			barrier: false,
			mergeAfter: ["S4"],
			url: url(102),
		}]);
	});

	it("links a claim for an ID no item carries through its own issue, or not at all", () =>
	{
		const d = dashboardData(fixtureInput({
			claims: [{
				...CLAIM,
				id: "B555",
				issue: 555,
			}, {
				...CLAIM,
				id: "F1",
				issue: undefined,
			}],
		}));
		expect(d.claims.map((c) => c.url)).toEqual([url(555), null]);
	});

	it("shows the newest ended run only when none is open", () =>
	{
		const d = dashboardData(fixtureInput({
			journal: undefined,
			lastJournal: {
				...JOURNAL,
				events: [...JOURNAL.events, {
					kind: "gate-close",
					at: at(10),
				}],
			},
		}));
		expect(d.run).toBeNull();
		expect(d.lastRun).toMatchObject({
			id: JOURNAL.id,
			newStoryHold: false,
		});
	});

	it("reads an item started and not parked as in flight, and a journal with no events as ending at its start", () =>
	{
		const d = dashboardData(fixtureInput({
			journal: {
				...JOURNAL,
				events: [...JOURNAL.events, {
					kind: "item-start",
					id: "S3",
					at: at(10),
				}],
			},
		}));
		expect(d.run!.items.find((i) => i.id === "S3")).toMatchObject({
			state: "in flight",
			latest: {
				kind: "item-start",
			},
			issueUrl: url(103),
			prUrl: null,
		});
		expect(dashboardData(fixtureInput({
			journal: {
				...JOURNAL,
				events: [],
			},
		})).run).toMatchObject({
			lastEventAt: JOURNAL.startedAt,
			newStoryHold: false,
			interrupted: false,
			items: [],
		});
	});

	it("shows a journal the run's summaries can't read as the run's error, keeping the rest", () =>
	{
		const broken = {
			...JOURNAL,
			events: [{
				kind: "plan",
				items: "S1",
				at: at(1),
			}],
		} as unknown as RunJournal;
		const d = dashboardData(fixtureInput({
			journal: broken,
		}));
		expect(d.run).toBeNull();
		expect(d.runError).toMatch(/run R20261203T100000Z couldn't be summarized/);
		expect(d.open.length).toBeGreaterThan(0);
		// An error already read (the journal file) is the one kept.
		expect(dashboardData(fixtureInput({
			journal: broken,
			runError: "first",
		})).runError).toBe("first");
	});

	it("is empty, not broken, with nothing in the backlog", () =>
	{
		const d = dashboardData(emptyInput());
		expect(d).toMatchObject({
			open: [],
			done: [],
			superseded: [],
			problems: [],
			triage: [],
			questions: [],
			blockedWithoutQuestion: [],
			run: null,
			lastRun: null,
			claims: [],
			runError: null,
			asOf: null,
			productCommit: null,
			backlogCommit: null,
		});
		expect(Object.values(d.counts).every((n) => n === 0)).toBe(true);
	});

	it("names a design story no issue carries, an open Source, and skipped issues without quoting them", () =>
	{
		const cache = fixtureCache();
		cache.issues.push(
			story(10, "Waits for a missing design", "todo", {
				priority: 7,
				design: ["S99"],
			}),
			{
				...story(11, "Why is this?", "todo", {}),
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
			// A fields block that doesn't parse: its YAML error can quote the issue's text, which the page must not show.
			{
				...story(16, "Broken", "todo", {}),
				body: "### Backlog fields\n\n```yaml\npriority: [SECRET-YAML-TEXT\n```\n",
			},
		);
		const { items, problems } = itemsFromCache(cache, RECORDS);
		const d = dashboardData(fixtureInput({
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
		expect(row("S11").waitingOn).toEqual(["the owner to say what it is for"]);
		expect(d.problems.map((p) => [p.issue, p.id, p.message])).toEqual([
			[500, "S12", "more than one issue carries S12; retitle or close the extra one"],
			[501, "S12", "more than one issue carries S12; retitle or close the extra one"],
			[116, "S16", problemReason({}, [])],
		]);
		expect(JSON.stringify(d)).not.toContain("SECRET-YAML-TEXT");
		expect(d.triage).toEqual([]);
		expect(d.productCommit).toBeNull();
		expect(d.asOf).toBeNull();
	});

	it("never embeds an issue body, and gives triage issues their number and title only", () =>
	{
		const d = dashboardData(fixtureInput());
		expect(JSON.stringify(d)).not.toContain("SECRET-BODY-TEXT");
		expect(JSON.stringify(d)).not.toContain("**Gap:**");
		expect(d.triage).toEqual([{
			number: 80,
			title: `Outside ${EVIL} <b>x</b>`,
			url: url(80),
		}]);
	});

	it("builds no link when the cache's repo isn't owner/name", () =>
	{
		const base = fixtureInput();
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

describe("readiness", () =>
{
	it("is not ready and waits for nothing while an item is in progress", () =>
	{
		const cache = fixtureCache();
		const { items } = itemsFromCache(cache, RECORDS);
		const byId = new Map(items.map((i) => [i.id, i]));
		expect(readiness(byId.get("S4")!, byId, cache, new Map())).toEqual({
			ready: false,
			waitingOn: [],
		});
		expect(readiness(byId.get("S2")!, byId, cache, new Map())).toEqual({
			ready: true,
			waitingOn: [],
		});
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

describe("isRunJournal", () =>
{
	it("accepts a journal's shape and refuses anything else", () =>
	{
		expect(isRunJournal(JOURNAL)).toBe(true);
		expect(isRunJournal(null)).toBe(false);
		expect(isRunJournal({
			id: "R1",
			startedAt: at(0),
		})).toBe(false);
		const base = {
			id: "R1",
			n: 1,
			c: 1,
			startedAt: at(0),
		};
		expect(isRunJournal({
			...base,
			events: [{
				at: at(1),
			}],
		})).toBe(false);
		expect(isRunJournal({
			...base,
			n: "10",
			events: [],
		})).toBe(false);
		expect(isRunJournal({
			...base,
			c: undefined,
			events: [],
		})).toBe(false);
		expect(isRunJournal({
			...base,
			events: [{
				kind: "plan",
				items: "S1",
				at: at(1),
			}],
		})).toBe(false);
		expect(isRunJournal({
			...base,
			events: [{
				kind: "merged",
				id: 7,
				at: at(1),
			}],
		})).toBe(false);
		expect(isRunJournal({
			...base,
			events: [{
				kind: "plan",
				items: ["S1"],
				at: at(1),
			}],
		})).toBe(true);
	});
});

describe("the page", () =>
{
	it("embeds the data as JSON that can't end its element, and reads back unchanged", () =>
	{
		const data = dashboardData(fixtureInput());
		const html = renderHtml(data);
		const json = /<script type="application\/json" id="dashboard-data">(.*?)<\/script>/s.exec(html)![1]!;
		expect(json).not.toMatch(/[<>&\u2028\u2029]/);
		expect(JSON.parse(json)).toEqual(data);
		// The only closing script tags are the two elements' own.
		expect(html.match(/<\/script/gi)).toHaveLength(2);
		expect(html).not.toContain("<img");
		expect(html).not.toContain("<b>");
		expect(embedJson({
			t: EVIL,
		})).toBe("{\"t\":\"\\u003c/script\\u003e\\u003cimg src=x onerror=alert(1)\\u003e \\u0026 \\u003c!-- \\u2028 \\u2029\"}");
	});

	it("allows its one inline script and style by hash, in the meta tag and in _headers", () =>
	{
		const script = clientScript();
		const html = renderHtml(dashboardData(fixtureInput()), script);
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
		expect(() => renderHtml(dashboardData(fixtureInput()), "x = '</script>'")).toThrow(/closing tag/);
		expect(() => renderHtml(dashboardData(fixtureInput()), "x", "</style>")).toThrow(/closing tag/);
	});

	it("ships a client script that parses, has LF line ends, and inserts data only as text", () =>
	{
		const script = clientScript();
		expect(() => new Function(script)).not.toThrow();
		expect(script).not.toContain("\r");
		expect(script).not.toMatch(/innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(/);
	});
});

describe("the CLI", () =>
{
	let dir = "";
	const site = () => join(dir, "site");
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
	const writeCache = () =>
	{
		mkdirSync(join(dir, "cache"));
		writeFileSync(join(dir, "cache/issues.json"), JSON.stringify(fixtureCache()));
	};

	it("exits 1 without --out, writing nothing", () =>
	{
		writeCache();
		expect(main([])).toBe(1);
		expect(existsSync(site())).toBe(false);
	});

	it("exits 2 with no issue cache, naming the sync and writing nothing", () =>
	{
		expect(main(["--out", site()])).toBe(2);
		expect(vi.mocked(console.error).mock.calls.flat().join("\n")).toMatch(/pnpm backlog:sync/);
		expect(existsSync(site())).toBe(false);
	});

	it("exits 3 with no backlog records, writing nothing", () =>
	{
		vi.stubEnv("BT_BACKLOG_DIR", join(dir, "nowhere"));
		// The product root is a folder with no docs/v3/AUDIT.md and no .backlog, so nothing is found.
		expect(main(["--out", site()], dir)).toBe(3);
		expect(existsSync(site())).toBe(false);
	});

	it("writes index.html, data.json and _headers from the cache and the backlog checkout, the hash in _headers the page's", () =>
	{
		writeCache();
		expect(main(["--out", site()], undefined, () => new Date("2026-12-03T12:00:00Z"))).toBe(0);
		const data = JSON.parse(readFileSync(join(site(), "data.json"), "utf8"));
		expect(data.generatedAt).toBe("2026-12-03T12:00:00.000Z");
		expect(data.questions).toHaveLength(2);
		expect(data.lastRun.id).toBe(JOURNAL.id);
		expect(data.run).toBeNull();
		// Through the real liveBacklog path: a triage issue is its number, title and link, nothing else.
		expect(data.triage).toHaveLength(1);
		expect(Object.keys(data.triage[0]).sort()).toEqual(["number", "title", "url"]);
		const html = readFileSync(join(site(), "index.html"), "utf8");
		expect(html).toContain("<!doctype html>");
		expect(html).not.toContain("SECRET-BODY-TEXT");
		const headers = readFileSync(join(site(), "_headers"), "utf8");
		expect(headers).toContain("X-Robots-Tag: noindex");
		const inlineScript = /<script>(.*?)<\/script>/s.exec(html)![1]!;
		const written = /script-src '(sha256-[^']+)'/.exec(headers)![1];
		expect(written).toBe(`sha256-${createHash("sha256").update(inlineScript).digest("base64")}`);
	});

	it("removes its old files before writing, and writes _headers first", () =>
	{
		mkdirSync(site());
		for (const name of SITE_FILES)
		{
			writeFileSync(join(site(), name), "stale");
		}
		writeFileSync(join(site(), "other.txt"), "not ours");
		const written: string[] = [];
		// A writer that fails at data.json: _headers is already new, and the stale page is gone rather than left beside it.
		expect(() => writeSite(site(), {
			"_headers": "new headers",
			"data.json": "{}",
			"index.html": "<!doctype html>",
		}, (path, text) =>
		{
			written.push(basename(path));
			if (path.endsWith("data.json"))
			{
				throw new Error("disk full");
			}
			writeFileSync(path, text);
		})).toThrow("disk full");
		expect(written).toEqual(["_headers", "data.json"]);
		expect(readFileSync(join(site(), "_headers"), "utf8")).toBe("new headers");
		expect(existsSync(join(site(), "data.json"))).toBe(false);
		expect(existsSync(join(site(), "index.html"))).toBe(false);
		expect(readFileSync(join(site(), "other.txt"), "utf8")).toBe("not ours");
	});

	it("logs a skipped issue's generic reason, never its message", () =>
	{
		const cache = fixtureCache();
		cache.issues.push({
			...story(16, "Broken", "todo", {}),
			body: "### Backlog fields\n\n```yaml\npriority: [SECRET-YAML-TEXT\n```\n",
		});
		mkdirSync(join(dir, "cache"));
		writeFileSync(join(dir, "cache/issues.json"), JSON.stringify(cache));
		expect(main(["--out", site()])).toBe(0);
		const logged = vi.mocked(console.error).mock.calls.flat().join("\n");
		expect(logged).toContain(`skipped issue #116 (S16): ${problemReason({}, [])}`);
		expect(logged).not.toContain("fields block does not parse");
	});

	it("shows an unreadable open journal as the run's error, and no questions file as none", () =>
	{
		writeCache();
		mkdirSync(join(dir, "backlog/runs/R20261204T100000Z"));
		writeFileSync(join(dir, "backlog/runs/R20261204T100000Z/run.json"), "{");
		rmSync(join(dir, "backlog/pending/needs-input.md"));
		expect(main(["--out", site()])).toBe(0);
		const data = JSON.parse(readFileSync(join(site(), "data.json"), "utf8"));
		expect(data.runError).toMatch(/is not a run journal/);
		expect(data.run).toBeNull();
		expect(data.questions).toEqual([]);
	});

	it("shows an open journal of the wrong shape as the run's error rather than failing", () =>
	{
		writeCache();
		mkdirSync(join(dir, "backlog/runs/R20261204T100000Z"));
		writeFileSync(join(dir, "backlog/runs/R20261204T100000Z/run.json"), JSON.stringify({
			id: "R20261204T100000Z",
		}));
		expect(main(["--out", site()])).toBe(0);
		const data = JSON.parse(readFileSync(join(site(), "data.json"), "utf8"));
		expect(data.runError).toMatch(/is not a run journal/);
		expect(data.run).toBeNull();
	});

	it("reads no journal from an ended folder that has none, or whose newest doesn't parse or has the wrong shape", () =>
	{
		expect(newestEnded(join(dir, "missing"))).toBeUndefined();
		expect(newestEnded(join(dir, "backlog/pending"))).toBeUndefined();
		expect(newestEnded(join(dir, "backlog/runs/ended"))!.id).toBe(JOURNAL.id);
		writeFileSync(join(dir, "backlog/runs/ended/R20261204T100000Z.json"), "{\"id\":\"R20261204T100000Z\"}");
		expect(newestEnded(join(dir, "backlog/runs/ended"))).toBeUndefined();
		writeFileSync(join(dir, "backlog/runs/ended/R20261205T100000Z.json"), "{");
		expect(newestEnded(join(dir, "backlog/runs/ended"))).toBeUndefined();
	});
});
