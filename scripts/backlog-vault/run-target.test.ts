import { spawnSync } from "node:child_process";
import {
	mkdirSync, mkdtempSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
	describe, expect, it,
} from "vitest";
import type { CachedIssue, IssueCache } from "./github.ts";
import {
	main as targetMain, resolveTarget, targetChain,
} from "./run-target.ts";
import type { TextRecord } from "./text-records.ts";
import { renderRecord } from "./text-records.ts";

const CLI = join(dirname(fileURLToPath(import.meta.url)), "run-target.ts");

function storyIssue(num: number, id: string, title: string, opts: {
	state?: string;
	state_reason?: string | null;
	labels?: string[];
	user?: string;
	priority?: number;
	dependsOn?: string[];
	design?: string[];
} = {}): CachedIssue
{
	const labels = opts.labels ?? ["story", "status:todo"];
	const pri = opts.priority ?? num * 10;
	const depsYaml = (opts.dependsOn ?? []).length > 0 ? `\n${opts.dependsOn!.map((d) => `  - "${d}"`).join("\n")}` : " []";
	const designYaml = (opts.design ?? []).length > 0 ? `\n${opts.design!.map((d) => `  - "${d}"`).join("\n")}` : " []";
	return {
		number: num,
		title: `${id}: ${title}`,
		state: opts.state ?? "open",
		state_reason: opts.state_reason ?? null,
		labels: labels.map((name) => ({
			name,
		})),
		user: {
			login: opts.user ?? "jakelauer",
		},
		body: `**Gap:** gap\n\n### Backlog fields\n\n\`\`\`yaml\npriority: ${pri}\ndepends_on:${depsYaml}\nprefer_after: []\ndesign:${designYaml}\nsource: "feature"\nturn_cap: 10\nscope_files: []\n\`\`\`\n`,
	};
}

function bugIssue(num: number, title: string, opts: {
	state?: string;
	state_reason?: string | null;
	labels?: string[];
	user?: string;
} = {}): CachedIssue
{
	const labels = opts.labels ?? ["bug", "status:todo"];
	return {
		number: num,
		title,
		state: opts.state ?? "open",
		state_reason: opts.state_reason ?? null,
		labels: labels.map((name) => ({
			name,
		})),
		user: {
			login: opts.user ?? "jakelauer",
		},
		body: "Symptoms here",
	};
}

function bugRecord(id: string, priority: number, dependsOn: string[] = []): TextRecord
{
	const depsYaml = dependsOn.length > 0 ? `\n${dependsOn.map((d) => `  - "${d}"`).join("\n")}` : " []";
	return {
		file: `audit/2026-12-04/20261204T000000Z-${id}-create.md`,
		id,
		kind: "create",
		body: `### Backlog fields\n\n\`\`\`yaml\npriority: ${priority}\ndepends_on:${depsYaml}\n\`\`\`\n`,
		hash: "abc",
		rewrites: [],
	};
}

function makeCache(issues: CachedIssue[]): IssueCache
{
	return {
		repo: "jakelauer/baseball-theater",
		trusted: ["jakelauer"],
		syncedAt: "2026-12-04T00:00:00Z",
		fullSyncedAt: "2026-12-04T00:00:00Z",
		issues,
	};
}

describe("resolveTarget (S313 AC 2)", () =>
{
	const baseCache = makeCache([
		storyIssue(100, "S264", "Scoreboard dark theme polish", {
			priority: 1000,
		}),
		storyIssue(101, "S270", "Scoreboard live filter bar", {
			priority: 1100,
		}),
		bugIssue(962, "Player mute button loses state on refresh"),
		storyIssue(200, "S10", "Done story", {
			state: "closed",
			state_reason: "completed",
			labels: ["story", "status:done"],
		}),
		storyIssue(201, "S11", "Superseded story", {
			state: "closed",
			state_reason: "not_planned",
			labels: ["story", "status:superseded"],
		}),
		{
			number: 300,
			title: "Outside feature request",
			state: "open",
			state_reason: null,
			labels: [{
				name: "triage",
			}],
			user: {
				login: "stranger",
			},
			body: "Please add this",
		},
		{
			number: 301,
			title: "Owner enhancement idea",
			state: "open",
			state_reason: null,
			labels: [{
				name: "enhancement",
			}],
			user: {
				login: "jakelauer",
			},
			body: "Some enhancement",
		},
		{
			number: 302,
			title: "Untrusted story title",
			state: "open",
			state_reason: null,
			labels: [{
				name: "story",
			}],
			user: {
				login: "stranger",
			},
			body: "S999: injected",
		},
		{
			number: 303,
			title: "S998: untrusted story prefix",
			state: "open",
			state_reason: null,
			labels: [{
				name: "story",
			}],
			user: {
				login: "stranger",
			},
			body: "injected",
		},
		{
			number: 304,
			title: "Pull request cached entry",
			state: "open",
			state_reason: null,
			labels: [],
			user: {
				login: "jakelauer",
			},
			body: "",
			pull_request: {
				url: "https://example.com",
			},
		},
	]);

	it("S313 AC 2: resolves exact story ID (upper and lower case), bug ID, issue number (#N and N), and GitHub issue link", () =>
	{
		// Story ID uppercase & lowercase
		expect(resolveTarget(baseCache, "S264")).toEqual({
			ok: true,
			item: {
				id: "S264",
				kind: "story",
				issue: 100,
				status: "todo",
				title: "Scoreboard dark theme polish",
			},
		});
		expect(resolveTarget(baseCache, "s264")).toEqual({
			ok: true,
			item: {
				id: "S264",
				kind: "story",
				issue: 100,
				status: "todo",
				title: "Scoreboard dark theme polish",
			},
		});

		// Bug ID uppercase & lowercase
		expect(resolveTarget(baseCache, "B962")).toEqual({
			ok: true,
			item: {
				id: "B962",
				kind: "bug",
				issue: 962,
				status: "todo",
				title: "Player mute button loses state on refresh",
			},
		});
		expect(resolveTarget(baseCache, "b962")).toEqual({
			ok: true,
			item: {
				id: "B962",
				kind: "bug",
				issue: 962,
				status: "todo",
				title: "Player mute button loses state on refresh",
			},
		});

		// Issue number (#N and N) for both a bug and a story
		expect(resolveTarget(baseCache, "#962")).toMatchObject({
			ok: true,
			item: {
				id: "B962",
				issue: 962,
			},
		});
		expect(resolveTarget(baseCache, "962")).toMatchObject({
			ok: true,
			item: {
				id: "B962",
				issue: 962,
			},
		});
		expect(resolveTarget(baseCache, "#100")).toMatchObject({
			ok: true,
			item: {
				id: "S264",
				issue: 100,
			},
		});
		expect(resolveTarget(baseCache, "100")).toMatchObject({
			ok: true,
			item: {
				id: "S264",
				issue: 100,
			},
		});

		// GitHub issue link (including trailing slash / anchor)
		expect(resolveTarget(baseCache, "https://github.com/jakelauer/baseball-theater/issues/962")).toMatchObject({
			ok: true,
			item: {
				id: "B962",
				issue: 962,
			},
		});
		expect(resolveTarget(baseCache, "https://github.com/jakelauer/baseball-theater/issues/100#issuecomment-5")).toMatchObject({
			ok: true,
			item: {
				id: "S264",
				issue: 100,
			},
		});
	});

	it("S313 AC 2: resolves words matching a single open story or bug title, and returns every candidate when ambiguous", () =>
	{
		// Single open story title match
		expect(resolveTarget(baseCache, "dark theme polish")).toEqual({
			ok: true,
			item: {
				id: "S264",
				kind: "story",
				issue: 100,
				status: "todo",
				title: "Scoreboard dark theme polish",
			},
		});

		// Single open bug title match (case-insensitive, non-adjacent words)
		expect(resolveTarget(baseCache, "MUTE refresh")).toEqual({
			ok: true,
			item: {
				id: "B962",
				kind: "bug",
				issue: 962,
				status: "todo",
				title: "Player mute button loses state on refresh",
			},
		});

		// Ambiguous words matching multiple open items: returns every candidate without guessing
		const amb = resolveTarget(baseCache, "scoreboard");
		expect(amb.ok).toBe(false);
		if (!amb.ok)
		{
			expect(amb.kind).toBe("ambiguous");
			if (amb.kind === "ambiguous")
			{
				expect(amb.candidates.map((c) => c.id)).toEqual(["S264", "S270"]);
			}
		}

		// Mixed open + done/superseded/triage items sharing the same words resolve uniquely to the open item (Finding 14)
		const mixedCache = makeCache([
			storyIssue(100, "S264", "Widget refresh", {
				priority: 1000,
			}),
			storyIssue(200, "S10", "Widget refresh legacy", {
				state: "closed",
				state_reason: "completed",
				labels: ["story", "status:done"],
			}),
			storyIssue(201, "S11", "Widget refresh old", {
				state: "closed",
				state_reason: "not_planned",
				labels: ["story", "status:superseded"],
			}),
			{
				number: 300,
				title: "Widget refresh request",
				state: "open",
				state_reason: null,
				labels: [{
					name: "triage",
				}],
				user: {
					login: "stranger",
				},
				body: "Please add",
			},
		]);
		expect(resolveTarget(mixedCache, "widget refresh")).toMatchObject({
			ok: true,
			item: {
				id: "S264",
				issue: 100,
			},
		});
	});

	it("S313 AC 2: refuses targets that are done, superseded, triage, or not a story or bug, with the reason", () =>
	{
		// done
		const doneRes = resolveTarget(baseCache, "S10");
		expect(doneRes).toMatchObject({
			ok: false,
			kind: "refused",
		});
		if (!doneRes.ok)
		{
			expect(doneRes.reason).toContain("done");
		}

		// superseded
		const supRes = resolveTarget(baseCache, "#201");
		expect(supRes).toMatchObject({
			ok: false,
			kind: "refused",
		});
		if (!supRes.ok)
		{
			expect(supRes.reason).toContain("superseded");
		}

		// triage (by issue number and by title words and by untrusted story prefix)
		const triageRes = resolveTarget(baseCache, "#300");
		expect(triageRes).toMatchObject({
			ok: false,
			kind: "refused",
		});
		if (!triageRes.ok)
		{
			expect(triageRes.reason).toContain("triage");
		}
		const untrustedStory = resolveTarget(baseCache, "S998");
		expect(untrustedStory).toMatchObject({
			ok: false,
			kind: "refused",
		});
		if (!untrustedStory.ok)
		{
			expect(untrustedStory.reason).toContain("triage");
		}

		// not a story or bug (enhancement issue, pull request, wrong-repo link)
		const enhRes = resolveTarget(baseCache, "#301");
		expect(enhRes).toMatchObject({
			ok: false,
			kind: "refused",
		});
		if (!enhRes.ok)
		{
			expect(enhRes.reason).toContain("not a story or bug");
		}

		const prRes = resolveTarget(baseCache, "#304");
		expect(prRes).toMatchObject({
			ok: false,
			kind: "refused",
		});
		if (!prRes.ok)
		{
			expect(prRes.reason).toContain("pull request");
		}

		const wrongRepo = resolveTarget(baseCache, "https://github.com/other/repo/issues/100");
		expect(wrongRepo).toMatchObject({
			ok: false,
			kind: "refused",
		});

		// B<N> when issue #N is actually a story, not a bug
		const bugForStory = resolveTarget(baseCache, "B100");
		expect(bugForStory).toMatchObject({
			ok: false,
			kind: "refused",
		});
		if (!bugForStory.ok)
		{
			expect(bugForStory.reason).toContain("S264");
		}

		// Title words matching only a done / refused item are refused with reason
		const doneWords = resolveTarget(baseCache, "Done story");
		expect(doneWords).toMatchObject({
			ok: false,
			kind: "refused",
		});
		if (!doneWords.ok)
		{
			expect(doneWords.reason).toContain("done");
		}

		// Empty / nonexistent targets return not-found
		expect(resolveTarget(baseCache, "   ")).toMatchObject({
			ok: false,
			kind: "not-found",
		});
		expect(resolveTarget(baseCache, "S9999")).toMatchObject({
			ok: false,
			kind: "not-found",
		});
		expect(resolveTarget(baseCache, "B9999")).toMatchObject({
			ok: false,
			kind: "not-found",
		});
		expect(resolveTarget(baseCache, "#9999")).toMatchObject({
			ok: false,
			kind: "not-found",
		});
		expect(resolveTarget(baseCache, "https://github.com/jakelauer/baseball-theater/issues/9999")).toMatchObject({
			ok: false,
			kind: "not-found",
		});
		expect(resolveTarget(baseCache, "nonexistent xyz")).toMatchObject({
			ok: false,
			kind: "not-found",
		});
	});

	it("accepts an outside bug labelled triage once its create record exists, and refuses duplicate story IDs", () =>
	{
		const outsideBug = bugIssue(450, "Outside bug accepted in place", {
			labels: ["bug", "triage", "status:todo"],
			user: "stranger",
		});
		const cache = makeCache([outsideBug]);
		// Without create record, triage label refuses it
		expect(resolveTarget(cache, "B450")).toMatchObject({
			ok: false,
			kind: "refused",
		});
		// With create record, accepted in place
		expect(resolveTarget(cache, "B450", [bugRecord("B450", 500)])).toMatchObject({
			ok: true,
			item: {
				id: "B450",
				issue: 450,
			},
		});

		const dupCache = makeCache([
			storyIssue(501, "S50", "First copy"),
			storyIssue(502, "S50", "Second copy"),
		]);
		for (const query of ["S50", "#501", "501", "https://github.com/jakelauer/baseball-theater/issues/501", "First copy"])
		{
			const res = resolveTarget(dupCache, query);
			expect(res, `duplicate query ${query}`).toMatchObject({
				ok: false,
				kind: "refused",
			});
			if (!res.ok)
			{
				expect(res.reason).toContain("more than one trusted issue");
			}
		}

		// Story with missing or malformed Backlog fields block is refused for all forms (Finding 1)
		const brokenStory: CachedIssue = {
			number: 600,
			title: "S60: Broken fields story",
			state: "open",
			state_reason: null,
			labels: [{
				name: "story",
			}, {
				name: "status:todo",
			}],
			user: {
				login: "jakelauer",
			},
			body: "No backlog fields block here",
		};
		const brokenCache = makeCache([brokenStory]);
		for (const query of ["S60", "#600", "600", "https://github.com/jakelauer/baseball-theater/issues/600", "Broken fields"])
		{
			const res = resolveTarget(brokenCache, query);
			expect(res, `broken fields query ${query}`).toMatchObject({
				ok: false,
				kind: "refused",
			});
			if (!res.ok)
			{
				expect(res.reason).toContain("Backlog fields");
			}
		}
	});

	it("rejects zero and leading-zero ID/number/URL forms before word search and matches words against stripped titles only", () =>
	{
		const cache = makeCache([
			storyIssue(100, "S260", "Dark theme", {
				priority: 1000,
			}),
		]);
		for (const malformed of [
			"0",
			"#0",
			"0100",
			"#0100",
			"S0",
			"s0",
			"S0260",
			"B0",
			"b0",
			"B0100",
			"https://github.com/jakelauer/baseball-theater/issues/0",
			"https://github.com/jakelauer/baseball-theater/issues/0100",
		])
		{
			expect(resolveTarget(cache, malformed), `malformed target ${malformed}`).toMatchObject({
				ok: false,
				kind: "refused",
			});
		}
		// Word search matches stripped title only, never the "S260: " prefix
		expect(resolveTarget(cache, "S260:")).toMatchObject({
			ok: false,
			kind: "not-found",
		});
	});

	it("skips pull requests in S<N> untrusted fallback so PRs never hide triage issues or fake refusals", () =>
	{
		const prOnlyCache = makeCache([{
			number: 400,
			title: "S997: PR only",
			state: "open",
			state_reason: null,
			labels: [],
			user: {
				login: "jakelauer",
			},
			body: "",
			pull_request: {
				url: "https://example.com/pr/400",
			},
		}]);
		expect(resolveTarget(prOnlyCache, "S997")).toMatchObject({
			ok: false,
			kind: "not-found",
		});

		const prBeforeTriageCache = makeCache([
			{
				number: 400,
				title: "S998: PR title",
				state: "open",
				state_reason: null,
				labels: [],
				user: {
					login: "jakelauer",
				},
				body: "",
				pull_request: {
					url: "https://example.com/pr/400",
				},
			},
			{
				number: 401,
				title: "S998: Untrusted triage issue",
				state: "open",
				state_reason: null,
				labels: [{
					name: "story",
				}],
				user: {
					login: "stranger",
				},
				body: "untrusted",
			},
		]);
		const res = resolveTarget(prBeforeTriageCache, "S998");
		expect(res).toMatchObject({
			ok: false,
			kind: "refused",
		});
		if (!res.ok)
		{
			expect(res.reason).toContain("#401");
			expect(res.reason).toContain("triage");
		}
	});

	it("computes itemsFromCache at most once per resolveTarget call on broad multi-match word queries", () =>
	{
		const issues: CachedIssue[] = [];
		for (let i = 1; i <= 30; i++)
		{
			issues.push(storyIssue(i, `S${i}`, `Shared word item ${i}`, {
				priority: 1000 + i,
			}));
		}
		// Include one broken story sharing the word so problems lookup is exercised too.
		issues.push({
			number: 99,
			title: "S99: Shared word broken story",
			state: "open",
			state_reason: null,
			labels: [{
				name: "story",
			}, {
				name: "status:todo",
			}],
			user: {
				login: "jakelauer",
			},
			body: "No backlog fields block here",
		});
		let issuesReads = 0;
		const cache: IssueCache = {
			...makeCache(issues),
			get issues()
			{
				issuesReads++;
				return issues;
			},
		};
		const res = resolveTarget(cache, "shared word");
		expect(res).toMatchObject({
			ok: false,
			kind: "ambiguous",
		});
		if (!res.ok && res.kind === "ambiguous")
		{
			expect(res.candidates).toHaveLength(30);
			expect(res.candidates.map((c) => c.id)).toEqual(Array.from({
				length: 30,
			}, (_, idx) => `S${idx + 1}`));
		}
		// 1 read for step 5's loop + 2 reads inside a single itemsFromCache pass = 3 reads total (not O(matches)).
		expect(issuesReads).toBeLessThanOrEqual(3);
	});
});

describe("targetChain (S313 AC 3)", () =>
{
	it("S313 AC 3: targetChain follows depends_on and design links three links deep, leaves done items out, and uses openOrder", () =>
	{
		// S4 (target, pri 400) --depends_on--> S3 (pri 300) --design--> S2 (pri 200) --depends_on--> S1 (pri 100)
		// S3 also depends_on S0 (done) — left out. S99 is unrelated (pri 50) — left out.
		// B80 (pri 200, equal to S2) is a dependency of S3 — openOrder puts bugs before stories at equal priority.
		const cache = makeCache([
			storyIssue(1, "S0", "Already done dep", {
				state: "closed",
				state_reason: "completed",
				labels: ["story", "status:done"],
				priority: 10,
			}),
			storyIssue(2, "S1", "Link 3 foundation", {
				priority: 100,
			}),
			storyIssue(3, "S2", "Link 2 design story", {
				priority: 200,
				dependsOn: ["S1"],
			}),
			bugIssue(80, "Bug at equal priority to S2"),
			storyIssue(4, "S3", "Link 1 UI story", {
				priority: 300,
				dependsOn: ["S0", "B80"],
				design: ["S2"],
			}),
			storyIssue(5, "S4", "Target story", {
				priority: 400,
				dependsOn: ["S3"],
			}),
			storyIssue(6, "S99", "Unrelated urgent story", {
				priority: 50,
			}),
		]);
		const records = [bugRecord("B80", 200)];
		const chain = targetChain(cache, "S4", records);
		expect(chain.map((i) => i.id)).toEqual(["S1", "B80", "S2", "S3", "S4"]);
		expect(chain.some((i) => i.id === "S0")).toBe(false);
		expect(chain.some((i) => i.id === "S99")).toBe(false);
	});

	it("S313 AC 3: targetChain shrinks when a dependency is dropped and grows when one is added", () =>
	{
		const s1 = storyIssue(1, "S1", "Dep A", {
			priority: 100,
		});
		const s2 = storyIssue(2, "S2", "Dep B", {
			priority: 200,
		});
		const s3 = storyIssue(3, "S3", "Added dep C", {
			priority: 150,
		});
		const targetInitial = storyIssue(4, "S4", "Target", {
			priority: 400,
			dependsOn: ["S1", "S2"],
		});

		const initial = targetChain(makeCache([s1, s2, s3, targetInitial]), "S4");
		expect(initial.map((i) => i.id)).toEqual(["S1", "S2", "S4"]);

		// Shrink: review drops S2 from S4's depends_on
		const targetShrunk = storyIssue(4, "S4", "Target", {
			priority: 400,
			dependsOn: ["S1"],
		});
		const shrunk = targetChain(makeCache([s1, s2, s3, targetShrunk]), "S4");
		expect(shrunk.map((i) => i.id)).toEqual(["S1", "S4"]);

		// Grow: review adds S3 as a design link on S1
		const s1WithDesign = storyIssue(1, "S1", "Dep A", {
			priority: 100,
			design: ["S3"],
		});
		const grown = targetChain(makeCache([s1WithDesign, s2, s3, targetShrunk]), "S4");
		expect(grown.map((i) => i.id)).toEqual(["S1", "S3", "S4"]);
	});

	it("handles cycles safely and returns empty when the target itself is done", () =>
	{
		const cache = makeCache([
			storyIssue(1, "S1", "Cycle A", {
				priority: 100,
				dependsOn: ["S2"],
			}),
			storyIssue(2, "S2", "Cycle B", {
				priority: 200,
				dependsOn: ["S1"],
			}),
			storyIssue(3, "S3", "Already done target", {
				state: "closed",
				state_reason: "completed",
				labels: ["story", "status:done"],
				priority: 300,
				dependsOn: ["S1"],
			}),
		]);
		expect(targetChain(cache, "S2").map((i) => i.id)).toEqual(["S1", "S2"]);
		expect(targetChain(cache, "S3")).toEqual([]);
	});
});

describe("run-target.ts CLI", () =>
{
	it("resolves targets and prints chains from an issue cache directory", () =>
	{
		const dir = mkdtempSync(join(tmpdir(), "s313-target-cli-"));
		try
		{
			const cacheDirPath = join(dir, "cache");
			const backlogDirPath = join(dir, "backlog");
			mkdirSync(cacheDirPath, {
				recursive: true,
			});
			mkdirSync(backlogDirPath, {
				recursive: true,
			});
			writeFileSync(join(backlogDirPath, "AUDIT.md"), "# Ledger\n");
			const cache = makeCache([
				storyIssue(10, "S10", "Base feature", {
					priority: 100,
				}),
				storyIssue(20, "S20", "Target feature", {
					priority: 200,
					dependsOn: ["S10"],
				}),
			]);
			writeFileSync(join(cacheDirPath, "issues.json"), JSON.stringify(cache));
			const env = {
				...process.env,
				BT_BACKLOG_CACHE: cacheDirPath,
				BT_BACKLOG_DIR: backlogDirPath,
			};

			const r1 = spawnSync(process.execPath, [CLI, "resolve", "s20"], {
				encoding: "utf8",
				env,
			});
			expect(r1.status, r1.stderr).toBe(0);
			expect(r1.stdout).toContain("S20 #20");

			const r2 = spawnSync(process.execPath, [CLI, "resolve", "feature", "--json"], {
				encoding: "utf8",
				env,
			});
			expect(r2.status).toBe(1);
			expect(JSON.parse(r2.stdout)).toMatchObject({
				ok: false,
				kind: "ambiguous",
			});

			const r3 = spawnSync(process.execPath, [CLI, "chain", "S20", "--json"], {
				encoding: "utf8",
				env,
			});
			expect(r3.status, r3.stderr).toBe(0);
			expect((JSON.parse(r3.stdout) as { id: string }[]).map((x) => x.id)).toEqual(["S10", "S20"]);

			// Direct in-process invocation covers usage error and non-json chain output for coverage.
			expect(targetMain(["chain", "S20"], dir, env)).toBe(0);
			expect(targetMain(["resolve", "feature"], dir, env)).toBe(1);
			expect(targetMain(["chain"], dir, env)).toBe(2);
			expect(targetMain(["unknown"], dir, env)).toBe(2);
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	});

	it("derives fragmentsDir from --root when BT_BACKLOG_DIR and BT_AUDIT_LEDGER are unset", () =>
	{
		const tmpDir = mkdtempSync(join(tmpdir(), "s313-target-root-"));
		const otherDir = mkdtempSync(join(tmpdir(), "s313-target-other-"));
		try
		{
			mkdirSync(join(tmpDir, ".backlog-cache"), {
				recursive: true,
			});
			mkdirSync(join(tmpDir, "docs/v3/audit/2026-12-04"), {
				recursive: true,
			});
			writeFileSync(join(tmpDir, "docs/v3/AUDIT.md"), "# Ledger\n");
			writeFileSync(
				join(tmpDir, "docs/v3/audit/2026-12-04/20261204T000000Z-B450-create.md"),
				renderRecord({
					kind: "create",
					id: "B450",
					date: "2026-12-04",
					stamp: "2026-12-04T00:00:00Z",
					head: "abc1234",
					issue: 450,
					body: "### Backlog fields\n\n```yaml\npriority: 500\ndepends_on: []\n```\n",
				}),
			);
			const cache = makeCache([
				bugIssue(450, "Outside bug accepted in place", {
					labels: ["bug", "triage", "status:todo"],
					user: "stranger",
				}),
			]);
			writeFileSync(join(tmpDir, ".backlog-cache/issues.json"), JSON.stringify(cache));

			// Pass distinct otherDir as root param so ignoring --root would also fail
			expect(targetMain(["resolve", "B450", "--root", tmpDir], otherDir, {})).toBe(0);
		}
		finally
		{
			rmSync(tmpDir, {
				recursive: true,
				force: true,
			});
			rmSync(otherDir, {
				recursive: true,
				force: true,
			});
		}
	});
});
