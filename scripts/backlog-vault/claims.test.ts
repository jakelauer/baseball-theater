/**
 * claims.ts (S156 ACs 12–14): comparing a worker's claim with the in-flight claims, the barrier check,
 * the commit-time diff against the claim, a review's edit to an in-flight note, and the overseer's
 * findings merge and question order. Pure functions get fixtures; the CLI runs in a temp root with an
 * environment built from scratch, so the real repository's `.run/` and `.pending/` are never read.
 */
import { spawn, spawnSync } from "node:child_process";
import {
	copyFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, rmSync, symlinkSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
	afterEach, beforeEach, describe, expect, it,
} from "vitest";
import type {
	Claim, RunEvent, RunJournal,
} from "./claims.ts";
import {
	branchesNaming, ClaimsError, compareClaim, hotKeys, isBarrierPath, lockDir, makeClaim, makeRunEvent, mergeFindings, orderQuestions, outsideClaim,
	isOwnRecord, parseFindings, parseQuestions, readClaims, reviewEditsToInFlight, reviewerFlags, rootScriptChange, runCapRefusal, RunError, runStarted,
	uncoveredBlocked, withClaimsLock, writeClaim, HOT_FILES, INSTALL_HOOKS,
} from "./claims.ts";
import type { CachedIssue } from "./github.ts";
import { writeCache } from "./github.ts";
import { inFlightIds, invalidInFlight } from "./in-flight.ts";
import * as runLimits from "./run-limits.ts";

const CLI = join(dirname(fileURLToPath(import.meta.url)), "claims.ts");

/** A claim with no reviewer paths (the barrier flag comes from the rule files alone). */
function claim(id: string, input: { files?: string[];
	symbols?: string[];
	docLines?: string[] }): Claim
{
	return makeClaim(id, input, (input.files ?? []).map(() => false));
}

describe("compareClaim", () =>
{
	it("a shared new symbol is a conflict", () =>
	{
		const report = compareClaim(claim("S2", {
			files: ["web/src/a.tsx"],
			symbols: ["useInningPitches"],
		}), [claim("S1", {
			files: ["web/src/b.tsx"],
			symbols: ["useInningPitches"],
		})]);
		expect(report.ok).toBe(false);
		expect(report.conflicts).toEqual(["symbol useInningPitches: also added by S1"]);
	});

	it("a shared doc line is a conflict, whitespace aside", () =>
	{
		const report = compareClaim(claim("S2", {
			docLines: ["CLAUDE.md:  Push as part of finishing"],
		}), [claim("S1", {
			docLines: ["CLAUDE.md: Push as part of\tfinishing"],
		})]);
		expect(report.ok).toBe(false);
		expect(report.conflicts).toHaveLength(1);
	});

	it("a shared hot file is recorded and orders the merge, but admits", () =>
	{
		const report = compareClaim(claim("S2", {
			files: ["functions/src/handlers/api.ts", "web/src/x.ts"],
		}), [claim("S1", {
			files: ["functions/src/handlers/"],
		})]);
		expect(report.ok).toBe(true);
		expect(report.hot).toEqual([{
			file: "functions/src/handlers/api.ts",
			with: "S1",
		}]);
		expect(report.mergeAfter).toEqual(["S1"]);
	});

	it("vitest.config.ts is hot per package, not across packages", () =>
	{
		const same = compareClaim(claim("S2", {
			files: ["web/vitest.config.ts"],
		}), [claim("S1", {
			files: ["web/vitest.config.ts"],
		})]);
		const other = compareClaim(claim("S2", {
			files: ["web/vitest.config.ts"],
		}), [claim("S1", {
			files: ["functions/vitest.config.ts"],
		})]);
		expect(same.mergeAfter).toEqual(["S1"]);
		expect(other.mergeAfter).toEqual([]);
	});

	it("an ordinary shared file is reported, not a conflict", () =>
	{
		const report = compareClaim(claim("S2", {
			files: ["web/src/a.tsx"],
		}), [claim("S1", {
			files: ["web/src/a.tsx"],
		})]);
		expect(report.ok).toBe(true);
		expect(report.shared).toEqual([{
			file: "web/src/a.tsx",
			with: "S1",
		}]);
		expect(report.mergeAfter).toEqual([]);
	});

	it("a barrier item runs alone: held while anything is in flight, and holds everything while it is", () =>
	{
		const barrier = claim("S9", {
			files: ["docs/v3/LOOP.md"],
		});
		expect(barrier.barrier).toBe(true);
		expect(compareClaim(barrier, [claim("S1", {
			files: ["web/src/a.tsx"],
		})]).ok).toBe(false);
		expect(compareClaim(barrier, []).ok).toBe(true);
		expect(compareClaim(claim("S2", {
			files: ["web/src/b.tsx"],
		}), [barrier]).barrier).toHaveLength(1);
	});

	it("re-claiming an in-flight item compares against the others only", () =>
	{
		const first = claim("S1", {
			symbols: ["thing"],
		});
		expect(compareClaim(claim("S1", {
			symbols: ["thing"],
		}), [first]).ok).toBe(true);
	});
});

describe("barrier paths", () =>
{
	it("CLAUDE.md, docs/v3/LOOP.md, .claude/ and reviewer paths are barriers; a directory reaching one is too", () =>
	{
		expect(isBarrierPath("CLAUDE.md", false)).toBe(true);
		expect(isBarrierPath(".claude/skills/run-backlog/SKILL.md", false)).toBe(true);
		expect(isBarrierPath("docs/v3/", false)).toBe(true);
		expect(isBarrierPath("scripts/lib/checks.sh", true)).toBe(true);
		expect(isBarrierPath("web/src/routes.tsx", false)).toBe(false);
	});

	it("a workspace package's own vitest.config.ts, package.json and tsconfig.json are not barriers; root, scripts/, e2e/ and nested configs still are", () =>
	{
		// Owner, 2026-11-22: "Don't count them (Recommended)". The flag passed is what is_reviewer_path says.
		for (const own of ["packages/domain/vitest.config.ts", "packages/mlb-api/package.json", "packages/ports/tsconfig.json", "functions/vitest.config.ts",
			"functions/package.json", "functions/tsconfig.json", "web/vitest.config.ts", "web/package.json", "web/tsconfig.json"])
		{
			expect(isBarrierPath(own, true), own).toBe(false);
		}
		for (const still of ["tsconfig.base.json", "vitest.config.ts", "scripts/laws/tsconfig.json", "scripts/backlog-vault/tsconfig.json",
			"scripts/backlog-vault/vitest.config.ts", "tools/vitest.config.js", "e2e/playwright.config.ts",
			"web/src/nested/package.json", "functions/src/x/drizzle.config.ts", "e2e/vitest.config.ts", "e2e/tsconfig.json", "packages/domain/src/package.json",
			"packages/domain/src/vitest.config.ts"])
		{
			expect(isBarrierPath(still, true), still).toBe(true);
		}
	});

	it("asks plan-review.py's is_reviewer_path, not a copy of its lists", () =>
	{
		expect(reviewerFlags(["scripts/lib/checks.sh", ".github/workflows/ci.yml", "web/src/routes.tsx", "web/package.json"])).toEqual([true, true, false, true]);
		expect(reviewerFlags([])).toEqual([]);
	});

	it("answers a path list larger than one command-line argument may be (#886)", () =>
	{
		// Linux caps one argument at 128 KiB (MAX_ARG_STRLEN); a large directory scope's files passed that as one JSON argument and failed with E2BIG.
		const paths = Array.from({
			length: 4000,
		}, (_, i) => `web/src/components/some-deeply-nested-folder/component-${i}/Component${i}.test.tsx`);
		paths.push("scripts/lib/checks.sh");
		expect(JSON.stringify(paths).length).toBeGreaterThan(128 * 1024);
		const flags = reviewerFlags(paths);
		expect(flags).toHaveLength(paths.length);
		expect(flags.filter(Boolean)).toHaveLength(1);
		expect(flags.at(-1)).toBe(true);
	});

	/** isBarrierPath with plan-review.py's own answer for each path, as claims.ts asks it. */
	const decide = (paths: string[]) =>
	{
		const flags = reviewerFlags(paths);
		return Object.fromEntries(paths.map((p, i) => [p, isBarrierPath(p, flags[i] ?? false)]));
	};

	it("S224 AC 1: a product package's root build configs are not barriers", () =>
	{
		const own = ["web/vite.config.ts", "web/tsconfig.sw.json", "functions/vitest.workers.config.ts", "packages/domain/tsconfig.build.json", "packages/ports/tsconfig.build.json",
			"web/tsconfig.node.json", "web/vitest.config.ts", "web/package.json", "web/tsconfig.json"];
		// Each is still a reviewer path (AC 4): only the barrier decision changes.
		expect(reviewerFlags(own).every(Boolean)).toBe(true);
		expect(Object.values(decide(own)).some(Boolean)).toBe(false);
	});

	it("S224 AC 1: root configs, scripts/, tools/, e2e/, .github/, .husky/, functions/src/scripts/, functions/src/deploy/, nested configs and the rule files stay barriers", () =>
	{
		const still = ["eslint.config.js", "tsconfig.base.json", "vitest.config.ts", "pnpm-workspace.yaml", ".size-limit.json", "scripts/lib/checks.sh", "scripts/backlog-vault/claims.ts",
			"tools/vitest.config.js", "e2e/playwright.config.ts", "e2e/tsconfig.json", ".github/workflows/ci.yml", ".husky/pre-commit", "functions/src/scripts/clip-engagement-export.ts",
			"functions/src/deploy/deploy.ts", "web/src/nested/vite.config.ts", "packages/domain/src/tsconfig.json", "functions/src/x/drizzle.config.ts", "CLAUDE.md", "docs/v3/LOOP.md",
			".claude/agents/run-judge.md"];
		expect(Object.entries(decide(still)).filter(([, b]) => !b).map(([p]) => p)).toEqual([]);
		// turbo.json: not a reviewer path, so is_reviewer_path alone never made it one; AC 1 names it among the root
		// configs that stay barriers, so claims.ts lists it beside CLAUDE.md and LOOP.md (BARRIER_FILES).
		expect(reviewerFlags(["turbo.json"])).toEqual([false]);
		expect(isBarrierPath("turbo.json", false)).toBe(true);
		// A workspace-level turbo.json extends the same graph, so one at any depth is a barrier too.
		for (const p of ["web/turbo.json", "packages/domain/turbo.json", "functions/src/turbo.json"])
		{
			expect(isBarrierPath(p, false), p).toBe(true);
		}
		expect(isBarrierPath("web/src/turbo.json.ts", false)).toBe(false);
	});

	it("S224 AC 1: the exception covers exactly the root configs is_reviewer_path names", () =>
	{
		// Names outside REVIEWER_NAMES' tsconfig[a-z.]*.json shape are no reviewer path, so neither barrier nor excepted;
		// the same name nested below a package's root is a reviewer path and still a barrier.
		const paths = ["web/tsconfig-x.json", "web/tsconfig2.json", "web/sub/tsconfig.json", "web/tsconfig.sw.json"];
		const flags = reviewerFlags(paths);
		expect(flags).toEqual([false, false, true, true]);
		expect(paths.map((p, i) => isBarrierPath(p, flags[i] ?? false))).toEqual([false, false, true, false]);
	});

	it("S224 AC 2: a package's build config is a hot file keyed by its own path", () =>
	{
		for (const p of ["web/vite.config.ts", "web/tsconfig.sw.json", "functions/vitest.workers.config.ts", "packages/domain/tsconfig.build.json", "web/tsconfig.json"])
		{
			expect(hotKeys(p), p).toEqual([p]);
		}
		// vitest.config.ts keeps its one key; a package's package.json is ordered by pnpm-lock.yaml, not keyed itself.
		expect(hotKeys("web/vitest.config.ts")).toEqual(["web/vitest.config.ts"]);
		expect(hotKeys("web/package.json")).toEqual([]);
		expect(hotKeys("web/src/nested/vite.config.ts")).toEqual([]);
	});

	it("S228 AC 5: the domain barrel is no hot file, and nothing in domain replaced it", () =>
	{
		expect(HOT_FILES).not.toContain("packages/domain/src/index.ts");
		expect(HOT_FILES.filter((h) => h.startsWith("packages/domain/"))).toEqual([]);
		// A new domain module and the package's exports pattern are ordinary files: sharing one is not ordered.
		for (const p of ["packages/domain/src/index.ts", "packages/domain/src/new-module.ts", "packages/domain/package.json"])
		{
			expect(hotKeys(p), p).toEqual([]);
		}
	});

	it("S224 AC 2: the same package's config orders the merge; different packages' don't collide", () =>
	{
		const same = compareClaim(claim("S2", {
			files: ["web/vite.config.ts"],
		}), [claim("S1", {
			files: ["web/vite.config.ts", "web/src/a.tsx"],
		})]);
		expect(same).toMatchObject({
			ok: true,
			mergeAfter: ["S1"],
			hot: [{
				file: "web/vite.config.ts",
				with: "S1",
			}],
		});
		const other = compareClaim(claim("S2", {
			files: ["functions/vitest.workers.config.ts"],
		}), [claim("S1", {
			files: ["web/vite.config.ts", "packages/domain/tsconfig.build.json"],
		})]);
		expect(other).toMatchObject({
			ok: true,
			mergeAfter: [],
			hot: [],
			shared: [],
		});
	});

	it("S224 AC 3: a claim naming the root package.json is admitted as a hot file, not a barrier", () =>
	{
		const flags = reviewerFlags(["package.json"]);
		expect(flags).toEqual([true]);
		const mine = makeClaim("S2", {
			files: ["package.json", "web/src/a.tsx"],
		}, [...flags, false]);
		expect(mine.barrier).toBe(false);
		expect(hotKeys("package.json")).toEqual(["package.json"]);
		const report = compareClaim(mine, [makeClaim("S1", {
			files: ["package.json"],
		}, flags)]);
		expect(report).toMatchObject({
			ok: true,
			mergeAfter: ["S1"],
		});
	});
});

describe("rootScriptChange (S224 AC 3)", () =>
{
	const base = `${JSON.stringify({
		name: "x",
		scripts: {
			a: "echo a",
			b: "echo b",
		},
		devDependencies: {
			t: "1",
		},
		engines: {
			node: ">=24",
		},
		packageManager: "pnpm@10",
		pnpm: {
			overrides: {},
		},
	}, null, "\t")}\n`;
	const edit = (f: (o: Record<string, Record<string, unknown>>) => void) =>
	{
		const o = JSON.parse(base) as Record<string, Record<string, unknown>>;
		f(o);
		return `${JSON.stringify(o, null, "\t")}\n`;
	};

	it("passes one added script, at the end, in the middle or first, and no change at all", () =>
	{
		expect(rootScriptChange(base, edit((o) =>
		{
			o["scripts"]!["c"] = "echo c";
		}))).toBeUndefined();
		expect(rootScriptChange(base, base.replace("\"a\": \"echo a\",", "\"a\": \"echo a\",\n\t\t\"a2\": \"echo a2\","))).toBeUndefined();
		expect(rootScriptChange(base, base.replace("\t\t\"a\": \"echo a\",", "\t\t\"_first\": \"echo f\",\n\t\t\"a\": \"echo a\","))).toBeUndefined();
		expect(rootScriptChange(base, base)).toBeUndefined();
	});

	it("reports every other change", () =>
	{
		const cases: Record<string, string> = {
			"a changed script": edit((o) =>
			{
				o["scripts"]!["a"] = "echo A";
			}),
			"a removed script": edit((o) =>
			{
				delete o["scripts"]!["b"];
			}),
			"two added scripts": edit((o) =>
			{
				o["scripts"]!["c"] = "echo c";
				o["scripts"]!["d"] = "echo d";
			}),
			"a dependency": edit((o) =>
			{
				o["devDependencies"]!["u"] = "2";
			}),
			"engines": edit((o) =>
			{
				o["engines"]!["node"] = ">=22";
			}),
			"packageManager": base.replace("pnpm@10", "pnpm@11"),
			"pnpm settings": edit((o) =>
			{
				o["pnpm"]!["overrides"] = {
					x: "1",
				};
			}),
			"another key": edit((o) =>
			{
				o["type"] = "module" as never;
			}),
			"a reformat with one added script": `${JSON.stringify({
				...JSON.parse(base),
				scripts: {
					...JSON.parse(base).scripts,
					c: "echo c",
				},
			}, null, 2)}\n`,
			"a reformat alone": `${JSON.stringify(JSON.parse(base), null, 2)}\n`,
			"a script added with another key": edit((o) =>
			{
				o["scripts"]!["c"] = "echo c";
				o["engines"]!["node"] = ">=22";
			}),
			"unparseable": "{",
		};
		for (const [what, after] of Object.entries(cases))
		{
			expect(rootScriptChange(base, after), what).toEqual(expect.any(String));
		}
		expect(rootScriptChange(undefined, base)).toEqual(expect.any(String));
		expect(rootScriptChange(base, undefined)).toEqual(expect.any(String));
	});
});

describe("rootScriptChange hooks (S280 AC 1)", () =>
{
	/** A root package.json holding these scripts, formatted as the repository's is. */
	const pkg = (scripts: Record<string, string>) => `${JSON.stringify({
		name: "bt",
		scripts,
		devDependencies: {
			t: "1",
		},
	}, null, "\t")}\n`;
	const plain = {
		lint: "eslint .",
		verify: "turbo run verify",
		a: "echo a",
	};
	/** rootScriptChange for `name` added to `scripts`. */
	const add = (scripts: Record<string, string>, name: string) => rootScriptChange(pkg(scripts), pkg({
		...scripts,
		[name]: "echo x",
	}));

	it("S280 AC 1: INSTALL_HOOKS is the seven names pnpm 9's scripts page lists for pnpm install", () =>
	{
		expect([...INSTALL_HOOKS].sort()).toEqual(["install", "pnpm:devPreinstall", "postinstall", "postprepare", "preinstall", "prepare", "preprepare"]);
	});

	it("S280 AC 1: an added install hook is reported, naming it", () =>
	{
		for (const name of ["postinstall", "install", "preprepare", "postprepare", "pnpm:devPreinstall", "prepare", "preinstall"])
		{
			expect(add(plain, name), name).toContain(`(${name})`);
			expect(add(plain, name), name).toContain("install hook");
		}
	});

	it("S280 AC 1: an added run hook beside an existing script is reported, naming it", () =>
	{
		expect(add(plain, "prelint")).toContain("a run hook added (prelint)");
		expect(add(plain, "postverify")).toContain("a run hook added (postverify)");
	});

	it("S280 AC 1: a script whose pre or post partner already exists is reported, naming it", () =>
	{
		expect(add({
			...plain,
			prefoo: "echo p",
		}, "foo")).toContain("a script added (foo) whose hook prefoo already exists");
		expect(add({
			...plain,
			postfoo: "echo p",
		}, "foo")).toContain("a script added (foo) whose hook postfoo already exists");
	});

	it("S280 AC 1: a script named like an Object.prototype key is one added script, not a hook", () =>
	{
		for (const name of ["constructor", "toString", "__proto__", "hasOwnProperty"])
		{
			expect(add(plain, name), name).toBeUndefined();
		}
	});

	it("S280 AC 1: any other one added script passes, publish-only names and a pre/post with no partner among them", () =>
	{
		for (const name of ["preview", "postfoo", "prefoo", "prepublishOnly", "prepublish", "prepack", "clips:engagement-export", "foo", "preconstructor"])
		{
			expect(add(plain, name), name).toBeUndefined();
		}
	});
});

describe("outsideClaim (commit time)", () =>
{
	it("reports a touched file outside the claim, and not the item's own records", () =>
	{
		const c = claim("S7", {
			files: ["web/src/", "packages/domain/src/pitch.ts"],
		});
		const touched = [
			"web/src/a.tsx", "packages/domain/src/pitch.ts", "packages/domain/src/inning.ts",
			"scripts/verify-S7.sh", "changelog.d/S7.md", "docs/v3/audit/2026-11-20/1200-S7-story.md", "docs/v3/audit/2026-11-20/1201-S7-edit.md",
			"docs/v3/audit/2026-11-20/1200-S8-edit.md",
			// Since S164 retired the notes, a note path is no longer the item's own record.
			"docs/v3/backlog/stories/done/S7.md",
		];
		expect(outsideClaim(c, touched)).toEqual(["packages/domain/src/inning.ts", "docs/v3/audit/2026-11-20/1200-S8-edit.md", "docs/v3/backlog/stories/done/S7.md"]);
	});
});

describe("reviewEditsToInFlight", () =>
{
	it("a review's edit to an in-flight item's note is reported; other notes are free", () =>
	{
		expect(reviewEditsToInFlight(["docs/v3/audit/2026-11-21/20261121T000000Z-S9-edit.md", "docs/v3/audit/2026-11-21/20261121T000000Z-S8-edit.md"], ["S9"]))
			.toEqual(["docs/v3/audit/2026-11-21/20261121T000000Z-S9-edit.md"]);
		const changed = ["docs/v3/backlog/stories/doing/S5.md", "docs/v3/backlog/stories/todo/S6.md", "docs/v3/backlog/bugs/todo/B87.md", "docs/v3/audit/x.md"];
		expect(reviewEditsToInFlight(changed, ["S5", "B87"])).toEqual(["docs/v3/backlog/stories/doing/S5.md", "docs/v3/backlog/bugs/todo/B87.md"]);
	});

	it("S294: reads the backlog checkout's paths too (audit/…, no docs/v3/), and isOwnRecord counts them as the item's own", () =>
	{
		expect(reviewEditsToInFlight(["audit/2026-12-03/20261203T000000Z-S9-edit.md", "audit/2026-12-03/20261203T000000Z-S8-create.md", "frame/01 Current baseline.md"], ["S9"]))
			.toEqual(["audit/2026-12-03/20261203T000000Z-S9-edit.md"]);
		expect(isOwnRecord("S9", "audit/2026-12-03/20261203T000000Z-S9-completed.md")).toBe(true);
		expect(isOwnRecord("S9", "docs/v3/audit/2026-11-21/20261121T000000Z-S9-completed.md")).toBe(true);
		expect(isOwnRecord("S9", "audit/2026-12-03/20261203T000000Z-S8-completed.md")).toBe(false);
	});
});

describe("findings and questions", () =>
{
	it("merges two items' findings of one class and file into one shared fix", () =>
	{
		const text = [
			"# Findings",
			"- S1 | 8 | scripts/lib/checks.sh:40 | sourcing runs a guard",
			"- S2 | 8 | scripts/lib/checks.sh:52 | same guard on import",
			"- S2 | 3 | web/src/a.tsx | empty list shows zero",
			"not a finding line",
		].join("\n");
		const groups = mergeFindings(parseFindings(text));
		expect(groups).toHaveLength(2);
		expect(groups[0]).toMatchObject({
			checklistClass: "8",
			file: "scripts/lib/checks.sh",
			items: ["S1", "S2"],
			shared: true,
		});
		expect(groups[0]?.findings.map((f) => f.line)).toEqual([40, 52]);
		expect(groups[1]).toMatchObject({
			file: "web/src/a.tsx",
			items: ["S2"],
			shared: false,
		});
	});

	it("names every blocked item no question's Blocks: line holds (owner, 2026-11-20)", () =>
	{
		const questions = parseQuestions("## A: q?\nBlocks: S133, B81\n\n## B: q?\n");
		expect(uncoveredBlocked(["S133", "S129", "S107", "B81", "S129"], questions)).toEqual(["S107", "S129"]);
		expect(uncoveredBlocked([], questions)).toEqual([]);
	});

	it("finds a blocked item's branches by its whole ID", () =>
	{
		const branches = ["stage", "story/S133-redraw", "story/S1330", "story/S133", "bug/B81", "work/xS133"];
		expect(branchesNaming(branches, "S133")).toEqual(["story/S133-redraw", "story/S133"]);
		expect(branchesNaming(branches, "B81")).toEqual(["bug/B81"]);
	});

	it("orders owner questions by how many items their Blocks: line holds", () =>
	{
		const text = [
			"# Needs your input",
			"",
			"## One: blocks one?",
			"Blocks: S1",
			"",
			"## None: blocks nothing?",
			"",
			"## Three: blocks three?",
			"Blocks: S1, S2, B87",
			"",
		].join("\n");
		expect(orderQuestions(parseQuestions(text)).map((q) => [q.heading, q.blocks.length])).toEqual([["Three: blocks three?", 3], ["One: blocks one?", 1], ["None: blocks nothing?", 0]]);
	});
});

describe("CLI in a temp root", () =>
{
	let root: string;

	/** The issue cache the claims read GitHub state from (S164): S1–S9 open `status:todo` stories unless `over` says otherwise. */
	const stubCache = (over: Record<string, Partial<CachedIssue>> = {}) =>
	{
		const issues: CachedIssue[] = Array.from({
			length: 9,
		}, (_, k): CachedIssue => ({
			number: k + 1,
			title: `S${k + 1}: story`,
			state: "open",
			state_reason: null,
			labels: [{
				name: "story",
			}, {
				name: "status:todo",
			}],
			user: {
				login: "o",
			},
			body: "### Backlog fields\n\n```yaml\npriority: 1\n```\n",
			...over[`S${k + 1}`],
		}));
		for (const [id, issue] of Object.entries(over).filter(([id]) => id.startsWith("B")))
		{
			issues.push({
				number: Number(id.slice(1)),
				title: "a bug",
				state: "open",
				labels: [{
					name: "bug",
				}],
				user: {
					login: "stranger",
				},
				body: "",
				...issue,
			});
		}
		writeCache(join(root, "cache"), {
			repo: "o/r",
			trusted: ["o"],
			syncedAt: "x",
			issues,
		});
	};

	beforeEach(() =>
	{
		root = mkdtempSync(join(tmpdir(), "claims-"));
		stubCache();
	});

	afterEach(() =>
	{
		rmSync(root, {
			recursive: true,
			force: true,
		});
	});

	const cli = (args: string[], input = "") => spawnSync(process.execPath, [CLI, "--root", root, ...args], {
		encoding: "utf8",
		input,
		env: {
			PATH: process.env["PATH"] ?? "/usr/bin:/bin",
			BT_BACKLOG_CACHE: join(root, "cache"),
			// No text records: the stub cache's bodies are the items' text, never the repository's records.
			BT_AUDIT_LEDGER: join(root, "AUDIT.md"),
		},
	});

	// The run journal (S158 AC 1).
	const journal = () => JSON.parse(readFileSync(join(root, ".run", "run.json"), "utf8")) as { id: string;
		n: number;
		c: number;
		events: { kind: string;
			id?: string;
			pr?: number;
			path?: string;
			barrier?: boolean;
			due?: boolean;
			at: string }[] };
	const started = () => expect(cli(["run", "start", "--n", "5", "--c", "2"]).status).toBe(0);

	it("run start writes run.json", () =>
	{
		started();
		const j = journal();
		expect(j).toMatchObject({
			n: 5,
			c: 2,
			events: [],
		});
		expect(j.id).toMatch(/^R\d{8}T\d{6}Z$/);
	});

	it("run start refuses a missing --n or --c", () =>
	{
		expect(cli(["run", "start", "--n", "5"]).status).toBe(1);
		expect(cli(["run", "start", "--c", "2"]).status).toBe(1);
		expect(existsSync(join(root, ".run", "run.json"))).toBe(false);
	});

	it("run start refuses a second run, naming the open one", () =>
	{
		started();
		const { id } = journal();
		const again = cli(["run", "start", "--n", "3", "--c", "3"]);
		expect(again.status).toBe(1);
		expect(again.stderr).toContain(id);
		expect(journal().n).toBe(5);
	});

	it("run start --resume keeps the journal and appends run-resume", () =>
	{
		started();
		expect(cli(["run", "event", "item-start", "S1"]).status).toBe(0);
		expect(cli(["run", "start", "--resume", "--c", "3"]).status).toBe(1);
		expect(cli(["run", "start", "--resume"]).status).toBe(0);
		const j = journal();
		expect(j.c).toBe(2);
		expect(j.events.map((e) => e.kind)).toEqual(["item-start", "run-resume"]);
	});

	const itemKinds = ["item-start", "needs-lead", "park", "resume", "held", "pr-open", "ready", "merged", "conflict", "duplicate", "turn-cap", "findings"];
	it.each([...itemKinds, "gate-open", "gate-close", "interrupted"])("run event %s is appended", (kind) =>
	{
		started();
		const item = itemKinds.includes(kind);
		const args = ["run", "event", kind, ...(item ? ["S3"] : []), ...(kind === "pr-open" ? ["--pr", "42"] : []), ...(kind === "conflict" ? ["--path", "docs/x.md"] : []),
			...(kind === "item-start" ? ["--barrier"] : []), ...(kind === "findings" ? ["--count", "3"] : [])];
		expect(cli(args).status).toBe(0);
		const [event] = journal().events;
		expect(event).toMatchObject({
			kind,
			...(item ? {
				id: "S3",
			} : {}),
			...(kind === "pr-open" ? {
				pr: 42,
			} : {}),
			...(kind === "conflict" ? {
				path: "docs/x.md",
			} : {}),
			...(kind === "item-start" ? {
				barrier: true,
			} : {}),
			...(kind === "findings" ? {
				count: 3,
			} : {}),
		});
		expect(Number.isNaN(Date.parse(event!.at))).toBe(false);
	});

	it("run event findings needs --count, a whole number of the pre-PR review's real findings (0 allowed), and no other kind takes it", () =>
	{
		started();
		expect(cli(["run", "event", "findings", "S1"]).status).toBe(1);
		expect(cli(["run", "event", "findings", "S1", "--count", "-1"]).status).toBe(1);
		expect(cli(["run", "event", "findings", "S1", "--count", "1.5"]).status).toBe(1);
		expect(cli(["run", "event", "findings", "S1", "--count", "x"]).status).toBe(1);
		expect(cli(["run", "event", "pr-open", "S1", "--pr", "3", "--count", "2"]).status).toBe(1);
		expect(cli(["run", "event", "review-start", "--review", "backlog", "--base", "abc1234", "--count", "2"]).status).toBe(1);
		expect(journal().events).toEqual([]);
		expect(cli(["run", "event", "findings", "S1", "--count", "0"]).status).toBe(0);
		expect(journal().events).toMatchObject([{
			kind: "findings",
			id: "S1",
			count: 0,
		}]);
	});

	/** Every file under the root's run state, path and content, so a refusal can be shown to change none. */
	const runFiles = (): Record<string, string> =>
	{
		const out: Record<string, string> = {};
		const walk = (dir: string) =>
		{
			for (const e of readdirSync(dir, {
				withFileTypes: true,
			}))
			{
				const p = join(dir, e.name);
				if (e.isDirectory())
				{
					walk(p);
				}
				else
				{
					out[p] = readFileSync(p, "utf8");
				}
			}
		};
		walk(join(root, ".run"));
		return out;
	};

	it("S308 AC 1: at N started, claim and run event item-start of a new item exit 1, change no file and say the run has started N of N", () =>
	{
		expect(cli(["run", "start", "--n", "2", "--c", "2"]).status).toBe(0);
		for (const [id, file] of [["S1", "a.ts"], ["S2", "b.ts"]] as const)
		{
			expect(cli(["claim", id, "--file", file]).status).toBe(0);
			expect(cli(["run", "event", "item-start", id]).status).toBe(0);
		}
		const before = runFiles();
		const claim = cli(["claim", "S3", "--file", "c.ts"]);
		expect(claim.status).toBe(1);
		expect(claim.stderr).toContain("has started 2 of 2 items");
		const start = cli(["run", "event", "item-start", "S3"]);
		expect(start.status).toBe(1);
		expect(start.stderr).toContain("has started 2 of 2 items");
		expect(runFiles()).toEqual(before);
		expect(journal().events.filter((e) => e.id === "S3")).toEqual([]);
	});

	it("S308 AC 1: at N, an item already started is accepted (a resume after a park, a repeated claim or item-start), and an item no item-start names does not count", () =>
	{
		expect(cli(["run", "start", "--n", "2", "--c", "2"]).status).toBe(0);
		// S9 was started by an earlier run and joins this one's merge order (run-backlog step 0): its pull request and
		// resume are logged here, never an item-start, so it isn't one of the 2.
		expect(cli(["run", "event", "pr-open", "S9", "--pr", "5"]).status).toBe(0);
		expect(cli(["run", "event", "resume", "S9"]).status).toBe(0);
		expect(cli(["claim", "S1", "--file", "a.ts"]).status).toBe(0);
		expect(cli(["run", "event", "item-start", "S1"]).status).toBe(0);
		expect(cli(["run", "event", "park", "S1"]).status).toBe(0);
		expect(cli(["claim", "S2", "--file", "b.ts"]).status).toBe(0);
		expect(cli(["run", "event", "item-start", "S2"]).status).toBe(0);
		// At 2 of 2: the started and carried-over items carry on.
		expect(cli(["run", "event", "resume", "S1"]).status).toBe(0);
		expect(cli(["claim", "S1", "--file", "a.ts"]).status).toBe(0);
		expect(cli(["run", "event", "item-start", "S1"]).status).toBe(0);
		expect(cli(["claim", "S9", "--file", "z.ts"]).status).toBe(0);
		expect(cli(["run", "event", "merged", "S9"]).status).toBe(0);
		// A new item still waits.
		expect(cli(["run", "event", "item-start", "S3"]).stderr).toContain("has started 2 of 2 items");
		expect(runStarted(journal() as RunJournal)).toEqual(["S1", "S2"]);
	});

	// Measured under 4-file parallel Vitest load (2-vCPU VM): split from 22 spawns (~13.5 s) into 3 focused tests
	// (~3.7 s, ~6.6 s, ~6.0 s); explicit 60_000 ms timeout keeps >= 9x headroom against vitest's 30 s default.
	it("S313 AC 4: run start rejects invalid mode, target and limit flags without writing a journal", () =>
	{
		// Refuses duplicate limits of the same kind, invalid modes, missing target, or --n on target run.
		expect(cli(["run", "start", "--mode", "bogus", "--c", "2"]).status).toBe(1);
		expect(cli(["run", "start", "--mode", "through", "--c", "2"]).status).toBe(1);
		expect(cli(["run", "start", "--mode", "through", "--target", "S264", "--n", "5", "--c", "2"]).status).toBe(1);
		expect(cli(["run", "start", "--mode", "count", "--n", "5", "--target", "S264", "--c", "2"]).status).toBe(1);
		expect(cli(["run", "start", "--mode", "through", "--target", "S264", "--c", "2", "--for", "1h", "--for", "2h"]).status).toBe(1);
		expect(cli(["run", "start", "--mode", "through", "--target", "S264", "--c", "2", "--started", "0"]).status).toBe(1);
		expect(cli(["run", "start", "--mode", "through", "--target", "S264", "--c", "2", "--resolved", "bad"]).status).toBe(1);
		expect(cli(["run", "start", "--mode", "through", "--target", "S264", "--c", "2", "--usage", "105%"]).status).toBe(1);
		expect(cli(["run", "start", "--mode", "through", "--target", "S264", "--c", "2", "--until", "bad"]).status).toBe(1);
		expect(existsSync(join(root, ".run", "run.json"))).toBe(false);

		// Usage output documents --tz <IANA> alongside --until (Finding 6) and runStarted is shared with run-limits.ts (Finding 10).
		const usage = cli(["run", "unknown"]);
		expect(usage.status).toBe(1);
		expect(usage.stderr).toContain("--tz <IANA>");
		expect(runLimits.runStarted).toBe(runStarted);
	}, 60_000);

	it("S313 AC 4: run start records mode, target and limits, and claim / item-start refuse a new item at a started-items limit writing nothing", () =>
	{
		// Start a chain run with all five limits recorded in the journal.
		const start = cli([
			"run", "start", "--mode", "chain", "--target", "s264", "--c", "2",
			"--started", "2", "--resolved", "2", "--for", "90m",
			"--until", "2026-12-05T06:00:00Z", "--usage", "90%",
		]);
		expect(start.status, start.stderr).toBe(0);
		expect(journal()).toMatchObject({
			mode: "chain",
			target: "S264",
			c: 2,
			limits: {
				started: 2,
				resolved: 2,
				forMs: 5_400_000,
				forRaw: "90m",
				until: "2026-12-05T06:00:00.000Z",
				usagePct: 90,
			},
		});

		// Resume refuses any limit or mode flag.
		expect(cli(["run", "start", "--resume", "--for", "1h"]).status).toBe(1);
		expect(cli(["run", "start", "--resume"]).status).toBe(0);

		// Start 2 items (up to --started 2), then a 3rd new item is refused by both claim and item-start writing nothing.
		for (const [id, file] of [["S1", "a.ts"], ["S2", "b.ts"]] as const)
		{
			expect(cli(["claim", id, "--file", file]).status).toBe(0);
			expect(cli(["run", "event", "item-start", id]).status).toBe(0);
		}
		const before = runFiles();
		const claim3 = cli(["claim", "S3", "--file", "c.ts"]);
		expect(claim3.status).toBe(1);
		expect(claim3.stderr).toContain("has started 2 of 2 items");
		const start3 = cli(["run", "event", "item-start", "S3"]);
		expect(start3.status).toBe(1);
		expect(start3.stderr).toContain("has started 2 of 2 items");
		expect(runFiles()).toEqual(before);

		// End the run and verify a target run with NO --started limit allows starting items freely.
		const runId = journal().id;
		expect(cli(["run", "end", runId, "--abandoned"]).status).toBe(0);
		expect(cli(["run", "start", "--mode", "through", "--target", "B962", "--c", "2"]).status).toBe(0);
		expect(cli(["claim", "S3", "--file", "c.ts"]).status).toBe(0);
		expect(cli(["run", "event", "item-start", "S3"]).status).toBe(0);
	}, 60_000);

	it("S313 AC 4: count run keeps its N with limits and enforces min(N, --started)", () =>
	{
		// Count run with --n 2 tighter than --started 5 records all limits and refuses 3rd item citing --n 2.
		const start = cli([
			"run", "start", "--mode", "count", "--n", "2", "--c", "2",
			"--started", "5", "--resolved", "2", "--for", "90m",
			"--until", "2026-12-05T06:00:00Z", "--usage", "90%",
		]);
		expect(start.status, start.stderr).toBe(0);
		expect(journal()).toMatchObject({
			mode: "count",
			n: 2,
			c: 2,
			limits: {
				started: 5,
				resolved: 2,
				forMs: 5_400_000,
				forRaw: "90m",
				until: "2026-12-05T06:00:00.000Z",
				usagePct: 90,
			},
		});
		for (const [id, file] of [["S1", "a.ts"], ["S2", "b.ts"]] as const)
		{
			expect(cli(["claim", id, "--file", file]).status).toBe(0);
			expect(cli(["run", "event", "item-start", id]).status).toBe(0);
		}
		const before = runFiles();
		const claim3 = cli(["claim", "S3", "--file", "c.ts"]);
		expect(claim3.status).toBe(1);
		expect(claim3.stderr).toContain("has started 2 of 2 items (run start --n 2)");
		const start3 = cli(["run", "event", "item-start", "S3"]);
		expect(start3.status).toBe(1);
		expect(start3.stderr).toContain("has started 2 of 2 items (run start --n 2)");
		expect(runFiles()).toEqual(before);

		// Count run with --started 1 tighter than --n 5 refuses 2nd new item citing --started 1.
		expect(cli(["run", "end", journal().id, "--abandoned"]).status).toBe(0);
		expect(cli(["run", "start", "--mode", "count", "--n", "5", "--c", "2", "--started", "1"]).status).toBe(0);
		expect(cli(["claim", "S4", "--file", "d.ts"]).status).toBe(0);
		expect(cli(["run", "event", "item-start", "S4"]).status).toBe(0);
		const before2 = runFiles();
		const claim2 = cli(["claim", "S5", "--file", "e.ts"]);
		expect(claim2.status).toBe(1);
		expect(claim2.stderr).toContain("has started 1 of 1 items (run start --started 1)");
		expect(runFiles()).toEqual(before2);
	}, 60_000);

	it("run event refuses an unknown kind", () =>
	{
		started();
		expect(cli(["run", "event", "lunch", "S1"]).status).toBe(1);
		expect(cli(["run", "event", "claim", "S1"]).status).toBe(1);
		expect(journal().events).toEqual([]);
	});

	it("run event refuses an item kind without an ID", () =>
	{
		started();
		expect(cli(["run", "event", "park"]).status).toBe(1);
	});

	it("run event refuses an ID that fails ITEM_ID", () =>
	{
		started();
		expect(cli(["run", "event", "park", "s1"]).status).toBe(1);
		expect(cli(["run", "event", "park", "../x"]).status).toBe(1);
	});

	it("S221 AC 1: run event plan --items logs a run-level plan event, each ID checked by ITEM_ID, and only plan takes --items", () =>
	{
		started();
		expect(cli(["run", "event", "plan"]).status).toBe(1);
		expect(cli(["run", "event", "plan", "--items", ","]).status).toBe(1);
		expect(cli(["run", "event", "plan", "--items", "S1,s2"]).status).toBe(1);
		expect(cli(["run", "event", "plan", "--items", "S1,../x"]).status).toBe(1);
		expect(cli(["run", "event", "plan", "S1", "--items", "S1"]).status).toBe(1);
		expect(cli(["run", "event", "plan", "--items", "S1", "--pr", "3"]).status).toBe(1);
		expect(cli(["run", "event", "plan", "--items", "S1", "--review", "backlog"]).status).toBe(1);
		expect(cli(["run", "event", "gate-open", "--items", "S1"]).status).toBe(1);
		expect(cli(["run", "event", "park", "S1", "--items", "S1"]).status).toBe(1);
		expect(cli(["run", "event", "review-start", "--review", "backlog", "--base", "abc1234", "--items", "S1"]).status).toBe(1);
		expect(journal().events).toEqual([]);
		// Comma- or space-separated; a repeat is dropped, the order kept.
		expect(cli(["run", "event", "plan", "--items", "S1,B9 F2,S1,V3"]).status).toBe(0);
		const [event] = journal().events;
		expect(event).toMatchObject({
			kind: "plan",
			items: ["S1", "B9", "F2", "V3"],
		});
		expect(event).not.toHaveProperty("id");
	});

	it("run event refuses pr-open without --pr", () =>
	{
		started();
		expect(cli(["run", "event", "pr-open", "S1"]).status).toBe(1);
		expect(cli(["run", "event", "pr-open", "S1", "--pr", "x"]).status).toBe(1);
	});

	it("run event refuses conflict without --path", () =>
	{
		started();
		expect(cli(["run", "event", "conflict", "S1"]).status).toBe(1);
	});

	it("run event refuses an ID on a run kind, and any event with no run open", () =>
	{
		expect(cli(["run", "event", "gate-open"]).status).toBe(1);
		started();
		expect(cli(["run", "event", "gate-open", "S1"]).status).toBe(1);
		expect(journal().events).toEqual([]);
	});

	describe("the review tracker's events (run-backlog step 2, \"Reviews inside a run\")", () =>
	{
		const score = (...extra: string[]) => ["run", "event", "review-score", ...extra];

		it("review-score records the score, threshold, due (score ≥ threshold) and reason, with or without the merged item's ID", () =>
		{
			started();
			expect(cli(score("S3", "--review", "backlog", "--score", "7", "--threshold", "6", "--reason", "  S3 rewrote the claims format S4 builds on.  ")).status).toBe(0);
			expect(cli(score("--review", "parity", "--score", "2", "--threshold", "6", "--reason", "a backlog pull request; no Source line moved")).status).toBe(0);
			const [a, b] = journal().events;
			expect(a).toMatchObject({
				kind: "review-score",
				id: "S3",
				review: "backlog",
				score: 7,
				threshold: 6,
				due: true,
				reason: "S3 rewrote the claims format S4 builds on.",
			});
			expect(b).toMatchObject({
				kind: "review-score",
				review: "parity",
				score: 2,
				due: false,
			});
			expect(b!.id).toBeUndefined();
		});

		it("a score equal to its threshold is due; 0 and 10 are on the scale", () =>
		{
			started();
			expect(cli(score("--review", "backlog", "--score", "5", "--threshold", "5", "--reason", "r")).status).toBe(0);
			expect(cli(score("--review", "backlog", "--score", "0", "--threshold", "10", "--reason", "r")).status).toBe(0);
			expect(journal().events.map((e) => e.due)).toEqual([true, false]);
		});

		it.each([
			["no --review", ["--score", "5", "--threshold", "5", "--reason", "r"]],
			["an unknown review", ["--review", "intake", "--score", "5", "--threshold", "5", "--reason", "r"]],
			["a score off the scale", ["--review", "backlog", "--score", "11", "--threshold", "5", "--reason", "r"]],
			["a fractional score", ["--review", "backlog", "--score", "5.5", "--threshold", "5", "--reason", "r"]],
			["a negative threshold", ["--review", "backlog", "--score", "5", "--threshold", "-1", "--reason", "r"]],
			["no threshold", ["--review", "backlog", "--score", "5", "--reason", "r"]],
			["a blank reason", ["--review", "backlog", "--score", "5", "--threshold", "5", "--reason", "  "]],
			["no reason", ["--review", "backlog", "--score", "5", "--threshold", "5"]],
			["a bad ID", ["s3", "--review", "backlog", "--score", "5", "--threshold", "5", "--reason", "r"]],
			["--pr", ["--review", "backlog", "--score", "5", "--threshold", "5", "--reason", "r", "--pr", "4"]],
		])("review-score refuses %s, writing nothing", (_, extra) =>
		{
			started();
			expect(cli(score(...extra)).status).toBe(1);
			expect(journal().events).toEqual([]);
		});

		it("review-start records the review and its focus; it takes no score", () =>
		{
			started();
			expect(cli(["run", "event", "review-start", "--review", "parity", "--reason", "the run's end", "--base", "abc1234"]).status).toBe(0);
			// No --base and no origin to fetch (the temp root is no repository): refused, never a start with no base.
			expect(cli(["run", "event", "review-start", "--review", "parity"]).status).toBe(1);
			expect(cli(["run", "event", "review-start", "--review", "parity", "--base", "not-a-sha"]).status).toBe(1);
			expect(cli(["run", "event", "review-score", "--review", "parity", "--score", "1", "--threshold", "5", "--reason", "r", "--base", "abc1234"]).status).toBe(1);
			expect(cli(["run", "event", "review-start", "--review", "backlog", "--score", "3"]).status).toBe(1);
			expect(cli(["run", "event", "review-start"]).status).toBe(1);
			expect(journal().events).toEqual([expect.objectContaining({
				kind: "review-start",
				review: "parity",
				reason: "the run's end",
				base: "abc1234",
			})]);
		});

		it("the tracker's flags are refused on every other kind", () =>
		{
			started();
			expect(cli(["run", "event", "merged", "S3", "--review", "backlog"]).status).toBe(1);
			expect(cli(["run", "event", "gate-open", "--reason", "x"]).status).toBe(1);
			expect(journal().events).toEqual([]);
		});
	});

	it("claim appends claim to the journal", () =>
	{
		started();
		expect(cli(["claim", "S1", "--file", "a.ts"]).status).toBe(0);
		expect(journal().events).toMatchObject([{
			kind: "claim",
			id: "S1",
		}]);
	});

	it("claim appends claim-refused on exit 1", () =>
	{
		started();
		expect(cli(["claim", "S1", "--file", "a.ts", "--symbol", "useX"]).status).toBe(0);
		expect(cli(["claim", "S2", "--file", "b.ts", "--symbol", "useX"]).status).toBe(1);
		expect(journal().events.map((e) => `${e.kind} ${e.id}`)).toEqual(["claim S1", "claim-refused S2"]);
	});

	it("claim without a journal writes no event", () =>
	{
		expect(cli(["claim", "S1", "--file", "a.ts"]).status).toBe(0);
		expect(existsSync(join(root, ".run", "run.json"))).toBe(false);
	});

	it("claim --dry-run writes no event", () =>
	{
		started();
		expect(cli(["claim", "S1", "--file", "a.ts", "--dry-run"]).status).toBe(0);
		expect(journal().events).toEqual([]);
	});

	it("two appends at once keep both events", async () =>
	{
		started();
		const env = {
			PATH: process.env["PATH"] ?? "/usr/bin:/bin",
		};
		const once = (id: string) => new Promise<number | null>((done) =>
		{
			spawn(process.execPath, [CLI, "--root", root, "run", "event", "item-start", id], {
				env,
			}).on("close", done);
		});
		const codes = await Promise.all(["S1", "S2", "S3", "S4"].map(once));
		expect(codes).toEqual([0, 0, 0, 0]);
		expect(journal().events.map((e) => e.id).sort()).toEqual(["S1", "S2", "S3", "S4"]);
	});

	/** Hold the claims lock as a live process (this test's own pid), as another command would. */
	const holdLock = () =>
	{
		mkdirSync(join(root, ".run", "claims.lock"), {
			recursive: true,
		});
		writeFileSync(join(root, ".run", "claims.lock", "pid"), `${process.pid}\n`);
	};
	const spawned = (args: string[]) =>
	{
		const child = spawn(process.execPath, [CLI, "--root", root, ...args], {
			env: {
				PATH: process.env["PATH"] ?? "/usr/bin:/bin",
			},
		});
		return new Promise<number | null>((done) => child.on("close", done));
	};
	const pause = (ms: number) => new Promise((done) => setTimeout(done, ms));

	it("a journal write waits for the claims lock", async () =>
	{
		started();
		holdLock();
		const exit = spawned(["run", "event", "item-start", "S1"]);
		// The child is still waiting for the lock (not exited) after 2 s, and has written nothing.
		expect(await Promise.race([exit.then(() => "exited"), pause(2000).then(() => "waiting")])).toBe("waiting");
		expect(journal().events).toEqual([]);
		rmSync(join(root, ".run", "claims.lock"), {
			recursive: true,
			force: true,
		});
		expect(await exit).toBe(0);
		expect(journal().events.map((e) => e.id)).toEqual(["S1"]);
	});

	it("run event refuses an event while the run is interrupted, until run start --resume", () =>
	{
		started();
		expect(cli(["run", "event", "interrupted"]).status).toBe(0);
		const refused = cli(["run", "event", "merged", "S1"]);
		expect(refused.status).toBe(1);
		expect(refused.stderr).toContain("run start --resume");
		expect(cli(["run", "event", "interrupted"]).status).toBe(1);
		// claim's own append is not refused: a stopped span moves no figure.
		expect(cli(["claim", "S1", "--file", "a.ts"]).status).toBe(0);
		expect(cli(["run", "start", "--resume"]).status).toBe(0);
		expect(cli(["run", "event", "merged", "S1"]).status).toBe(0);
		expect(journal().events.map((e) => e.kind)).toEqual(["interrupted", "claim", "run-resume", "merged"]);
	});

	it("run event refuses turn-cap on an item that is not a story (a bug's turn cap is never drift)", () =>
	{
		started();
		expect(cli(["run", "event", "turn-cap", "B300"]).status).toBe(1);
		expect(cli(["run", "event", "turn-cap", "F2"]).status).toBe(1);
		expect(journal().events).toEqual([]);
	});

	it("run event refuses a flag its kind doesn't take", () =>
	{
		started();
		expect(cli(["run", "event", "park", "S1", "--barrier"]).status).toBe(1);
		expect(cli(["run", "event", "park", "S1", "--path", "docs/x.md"]).status).toBe(1);
		expect(cli(["run", "event", "park", "S1", "--pr", "3"]).status).toBe(1);
		expect(journal().events).toEqual([]);
	});

	it("run start refuses a --c other than 2 or 3", () =>
	{
		expect(cli(["run", "start", "--n", "5", "--c", "1"]).status).toBe(1);
		expect(cli(["run", "start", "--n", "5", "--c", "4"]).status).toBe(1);
		expect(existsSync(join(root, ".run", "run.json"))).toBe(false);
		expect(cli(["run", "start", "--n", "5", "--c", "3"]).status).toBe(0);
	});

	it("run end moves the journal to ended/ under the lock", async () =>
	{
		expect(cli(["run", "end", "R20261121T000000Z"]).status).toBe(1);
		started();
		const { id } = journal();
		expect(cli(["run", "end", "R19990101T000000Z"]).status).toBe(1);
		holdLock();
		const exit = spawned(["run", "end", id]);
		expect(await Promise.race([exit.then(() => "exited"), pause(2000).then(() => "waiting")])).toBe("waiting");
		expect(existsSync(join(root, ".run", "run.json"))).toBe(true);
		rmSync(join(root, ".run", "claims.lock"), {
			recursive: true,
			force: true,
		});
		expect(await exit).toBe(0);
		expect(existsSync(join(root, ".run", "run.json"))).toBe(false);
		expect(JSON.parse(readFileSync(join(root, ".run", "ended", `${id}.json`), "utf8"))).toMatchObject({
			id,
			n: 5,
		});
	});

	it("run end --abandoned marks the ended journal abandoned", () =>
	{
		started();
		const { id } = journal();
		expect(cli(["run", "end", id, "--abandoned"]).status).toBe(0);
		expect(JSON.parse(readFileSync(join(root, ".run", "ended", `${id}.json`), "utf8"))).toMatchObject({
			id,
			abandoned: true,
		});
		expect(existsSync(join(root, ".run", "run.json"))).toBe(false);
	});

	it("a corrupt run.json exits 2 for run event and for claim, naming it", () =>
	{
		mkdirSync(join(root, ".run"), {
			recursive: true,
		});
		writeFileSync(join(root, ".run", "run.json"), "{");
		const event = cli(["run", "event", "park", "S1"]);
		expect(event.status).toBe(2);
		expect(event.stderr).toContain("run.json");
		expect(cli(["claim", "S1", "--file", "a.ts"]).status).toBe(2);
	});

	it("a refused claim with no journal takes no lock", () =>
	{
		stubCache({
			S5: {
				body: "**Gap:** no fields block",
			},
		});
		holdLock();
		expect(cli(["claim", "S5", "--file", "a.ts"]).status).toBe(1);
		expect(cli(["claim", "S5", "--file", "a.ts", "--dry-run"]).status).toBe(1);
	}, 30_000);

	it("claim refuses a skipped ID, quoting its problem (a story whose fields block doesn't parse)", () =>
	{
		stubCache({
			S5: {
				body: "**Gap:** no fields block",
			},
		});
		const refused = cli(["claim", "S5", "--file", "a.ts"]);
		expect(refused.status).toBe(1);
		expect(refused.stderr).toContain("S5 is skipped by the backlog");
		expect(refused.stderr).toContain("no ### Backlog fields section");
		expect(cli(["claim", "S6", "--file", "b.ts"]).status).toBe(0);
	});

	it("claim B<N> resolves the bug from GitHub state: an open status:todo issue is admitted and recorded with its issue, a closed or blocked one is refused", () =>
	{
		stubCache({
			B74: {
				labels: [{
					name: "bug",
				}, {
					name: "status:todo",
				}],
			},
			B75: {
				state: "closed",
				state_reason: "completed",
				labels: [{
					name: "bug",
				}],
			},
			B76: {
				labels: [{
					name: "bug",
				}, {
					name: "status:blocked",
				}],
			},
		});
		expect(cli(["claim", "B74", "--file", "a.ts"]).status).toBe(0);
		expect(JSON.parse(readFileSync(join(root, ".run/claims/B74.json"), "utf8")).issue).toBe(74);
		const closed = cli(["claim", "B75", "--file", "b.ts"]);
		expect(closed.status).toBe(1);
		expect(closed.stderr).toContain("closed");
		expect(cli(["claim", "B76", "--file", "c.ts"]).stderr).toContain("status:blocked");
		expect(cli(["claim", "B77", "--file", "d.ts"]).stderr).toContain("no trusted issue carries B77");
	});

	it("claim refuses a closed story and, with no cache, exits 2 saying to run pnpm backlog:sync", () =>
	{
		stubCache({
			S3: {
				state: "closed",
				state_reason: "completed",
			},
		});
		expect(cli(["claim", "S3", "--file", "a.ts"]).status).toBe(1);
		rmSync(join(root, "cache"), {
			recursive: true,
		});
		const none = cli(["claim", "S1", "--file", "a.ts"]);
		expect(none.status).toBe(2);
		expect(none.stderr).toContain("run pnpm backlog:sync");
	});

	it("writes one .run/claims/<ID>.json per admitted item and holds a conflicting one", () =>
	{
		expect(cli(["claim", "S1", "--file", "web/src/routes.tsx", "--symbol", "useThing"]).status).toBe(0);
		const held = cli(["claim", "S2", "--file", "web/src/other.tsx", "--symbol", "useThing"]);
		expect(held.status).toBe(1);
		expect(held.stdout).toContain("conflict: symbol useThing");
		expect(existsSync(join(root, ".run/claims/S2.json"))).toBe(false);
		const hot = cli(["claim", "S3", "--file", "web/src/routes.tsx"]);
		expect(hot.status).toBe(0);
		expect(readClaims(root).map((c) => [c.id, c.mergeAfter])).toEqual([["S1", []], ["S3", ["S1"]]]);
	});

	it("a claim reaching a reviewer path is a barrier", () =>
	{
		writeClaim(root, claim("S1", {
			files: ["web/src/a.tsx"],
		}));
		const r = cli(["claim", "S2", "--file", "scripts/lib/checks.sh"]);
		expect(r.status).toBe(1);
		expect(r.stdout).toContain("barrier");
	});

	it("touched and review-edits read stdin and exit 1 on a hit", () =>
	{
		writeClaim(root, claim("S1", {
			files: ["web/src/"],
		}));
		expect(cli(["touched", "S1"], "web/src/a.tsx\n").status).toBe(0);
		const out = cli(["touched", "S1"], "web/src/a.tsx\nfunctions/src/x.ts\n");
		expect(out.status).toBe(1);
		expect(out.stdout).toContain("outside the claim: functions/src/x.ts");
		expect(cli(["review-edits"], "docs/v3/backlog/stories/doing/S1.md\n").status).toBe(1);
		expect(cli(["review-edits"], "docs/v3/backlog/stories/todo/S2.md\n").status).toBe(0);
	});

	it("findings and questions read .run/findings.md and .pending/needs-input.md under the root", () =>
	{
		mkdirSync(join(root, ".run"));
		mkdirSync(join(root, ".pending"));
		writeFileSync(join(root, ".run/findings.md"), "- S1 | 8 | a.ts | x\n- S2 | 8 | a.ts:3 | y\n");
		writeFileSync(join(root, ".pending/needs-input.md"), "## A: q?\nBlocks: S1\n\n## B: q?\nBlocks: S1, S2\n");
		expect(cli(["findings"]).stdout).toContain("shared fix [8] a.ts: S1, S2");
		expect(cli(["questions"]).stdout.split("\n")[0]).toBe("2 blocked (S1, S2): B: q?");
		// Blocked items are the open issues labelled status:blocked (S164: GitHub owns state).
		const blocked = {
			labels: [{
				name: "story",
			}, {
				name: "status:blocked",
			}],
		};
		stubCache({
			S1: blocked,
			S9: blocked,
			B4: {
				labels: [{
					name: "bug",
				}, {
					name: "status:blocked",
				}],
			},
		});
		const lines = cli(["questions"]).stdout.trim().split("\n");
		expect(lines.slice(2)).toEqual(["no question: B4 is blocked", "no question: S9 is blocked"]);
		expect(cli(["release", "S1"]).status).toBe(0);
		expect(readFileSync(join(root, ".run/findings.md"), "utf8")).toContain("S1");
	});

	/** Make the temp root a git repository tracking `files` (path → text), for directory claims. */
	const repoWith = (files: Record<string, string>) =>
	{
		for (const [path, text] of Object.entries(files))
		{
			mkdirSync(dirname(join(root, path)), {
				recursive: true,
			});
			writeFileSync(join(root, path), text);
		}
		for (const args of [["init", "-q"], ["add", "-A"]])
		{
			spawnSync("git", ["-C", root, ...args]);
		}
	};

	it("a directory entry is a barrier when git tracks a reviewer path under it, with or without its trailing slash", () =>
	{
		repoWith({
			// A package's own root build config no longer counts (S224), so web/ is a barrier through a nested one.
			"web/vite.config.ts": "x",
			"web/src/nested/vite.config.ts": "x",
			"web/src/a.ts": "x",
			"functions/src/x/drizzle.config.ts": "x",
			"functions/src/y.ts": "x",
			"docs/notes/a.md": "x",
		});
		for (const entry of ["web/", "web", "functions/src/"])
		{
			const r = cli(["claim", "S1", "--file", entry, "--dry-run"]);
			expect(r.stdout, entry).toContain("(barrier item: runs alone)");
		}
		expect(cli(["claim", "S1", "--file", "docs/notes/", "--dry-run"]).stdout).not.toContain("barrier");
		// Stored with its slash, so it covers what is under it.
		cli(["claim", "S2", "--file", "docs/notes"]);
		expect(readClaims(root)[0]?.files).toEqual(["docs/notes/"]);
	});

	it("a package's own coverage-floor config, package.json and tsconfig don't make a claim a barrier, as a file or under a directory", () =>
	{
		repoWith({
			"packages/domain/vitest.config.ts": "x",
			"packages/domain/package.json": "{}",
			"packages/domain/tsconfig.json": "{}",
			"packages/domain/src/a.ts": "x",
			"functions/vitest.workers.config.ts": "x",
			"functions/src/y.ts": "x",
			"functions/src/scripts/z.ts": "x",
		});
		for (const entry of ["packages/domain/vitest.config.ts", "functions/package.json", "web/tsconfig.json", "packages/domain/", "functions/vitest.workers.config.ts", "package.json"])
		{
			expect(cli(["claim", "S1", "--file", entry, "--dry-run"]).stdout, entry).not.toContain("barrier");
		}
		// Another reviewer path under the same package still is one.
		expect(cli(["claim", "S1", "--file", "functions/", "--dry-run"]).stdout).toContain("(barrier item: runs alone)");
		expect(cli(["claim", "S1", "--file", "tsconfig.base.json", "--dry-run"]).stdout).toContain("(barrier item: runs alone)");
	});

	it("touched doesn't flag a package's own vitest.config.ts under a non-barrier claim", () =>
	{
		repoWith({
			"web/src/a.ts": "x",
		});
		cli(["claim", "S1", "--file", "web/"]);
		const r = cli(["touched", "S1"], "web/src/a.ts\nweb/vitest.config.ts\nweb/package.json\n");
		expect(r.stdout).not.toContain("reviewer path under a non-barrier claim");
		expect(r.status).toBe(0);
	});

	it("touched flags a reviewer path under a directory claim that isn't a barrier (made after the claim)", () =>
	{
		repoWith({
			"web/src/a.ts": "x",
		});
		expect(cli(["claim", "S1", "--file", "web/"]).stdout).not.toContain("barrier");
		const r = cli(["touched", "S1"], "web/src/a.ts\nweb/src/nested/vite.config.ts\n");
		expect(r.status).toBe(1);
		expect(r.stdout).toContain("reviewer path under a non-barrier claim: web/src/nested/vite.config.ts");
		expect(r.stdout).not.toContain("web/src/a.ts");
	});

	describe("the root package.json at commit time (S224 AC 3)", () =>
	{
		/** The item's worktree: a git repository apart from `root`, which holds only `.run/`, as in a real run. */
		let wt: string;
		const git = (...args: string[]) => spawnSync("git", ["-C", wt, "-c", "user.email=t@x", "-c", "user.name=t", ...args], {
			encoding: "utf8",
		});
		const pkg = (scripts: Record<string, string>, extra: Record<string, unknown> = {}) => `${JSON.stringify({
			name: "bt",
			scripts,
			...extra,
		}, null, "\t")}\n`;
		const write = (text: string) => writeFileSync(join(wt, "package.json"), text);
		const commit = (msg: string) =>
		{
			git("add", "-A");
			git("commit", "-qm", msg);
		};
		/** `touched S1` run in the worktree (its cwd), with `--root` the temp root. */
		const touched = (args: string[] = []) => spawnSync(process.execPath, [CLI, "touched", "S1", "--root", root, "--file", "package.json", ...args], {
			cwd: wt,
			encoding: "utf8",
			env: {
				PATH: process.env["PATH"] ?? "/usr/bin:/bin",
			},
		});

		beforeEach(() =>
		{
			wt = mkdtempSync(join(tmpdir(), "claims-wt-"));
			git("init", "-q");
			write(pkg({
				a: "echo a",
			}, {
				devDependencies: {
					t: "1",
				},
			}));
			commit("base");
			git("update-ref", "refs/remotes/origin/stage", "HEAD");
			writeClaim(root, claim("S1", {
				files: ["package.json"],
			}));
			// The --root checkout's own package.json is never read: a different file there changes nothing.
			writeFileSync(join(root, "package.json"), "{}\n");
		});

		afterEach(() =>
		{
			rmSync(wt, {
				recursive: true,
				force: true,
			});
		});

		it("S224 AC 3: touched passes exactly one new root script, committed", () =>
		{
			write(pkg({
				a: "echo a",
				b: "echo b",
			}, {
				devDependencies: {
					t: "1",
				},
			}));
			commit("one script");
			const r = touched();
			expect(r.stdout).toBe("");
			expect(r.status).toBe(0);
		});

		it("S224 AC 3: touched passes an uncommitted one-script change", () =>
		{
			write(pkg({
				a: "echo a",
				b: "echo b",
			}, {
				devDependencies: {
					t: "1",
				},
			}));
			expect(touched().status).toBe(0);
		});

		it("S224 AC 3: touched reports any other root package.json change", () =>
		{
			const devDependencies = {
				t: "1",
			};
			const cases: Record<string, string> = {
				"changed script": pkg({
					a: "echo A",
				}, {
					devDependencies,
				}),
				"removed script": pkg({}, {
					devDependencies,
				}),
				"second script": pkg({
					a: "echo a",
					b: "echo b",
					c: "echo c",
				}, {
					devDependencies,
				}),
				"dependency": pkg({
					a: "echo a",
				}, {
					devDependencies: {
						t: "2",
					},
				}),
				"engines": pkg({
					a: "echo a",
				}, {
					devDependencies,
					engines: {
						node: ">=24",
					},
				}),
				"packageManager": pkg({
					a: "echo a",
				}, {
					devDependencies,
					packageManager: "pnpm@10",
				}),
				"pnpm": pkg({
					a: "echo a",
				}, {
					devDependencies,
					pnpm: {
						overrides: {},
					},
				}),
				"reformat": `${JSON.stringify({
					name: "bt",
					scripts: {
						a: "echo a",
					},
					devDependencies,
				}, null, 2)}\n`,
			};
			for (const [what, text] of Object.entries(cases))
			{
				write(text);
				const r = touched();
				expect(r.status, what).toBe(1);
				expect(r.stdout, what).toMatch(/^reviewer path under a non-barrier claim: package\.json \(.+\)$/m);
			}
		});

		it("S224 AC 3: a stacked item's one script passes against the branch below and is reported against origin/stage", () =>
		{
			// The branch below added one script; this item adds one more on top of it.
			write(pkg({
				a: "echo a",
				below: "echo below",
			}, {
				devDependencies: {
					t: "1",
				},
			}));
			commit("below");
			git("branch", "story/S0");
			write(pkg({
				a: "echo a",
				below: "echo below",
				mine: "echo mine",
			}, {
				devDependencies: {
					t: "1",
				},
			}));
			commit("mine");
			expect(touched(["--base", "story/S0"]).status).toBe(0);
			const r = touched();
			expect(r.status).toBe(1);
			expect(r.stdout).toContain("reviewer path under a non-barrier claim: package.json (2 scripts added");
			expect(touched(["--base", "no-such-ref"]).stdout).toContain("--base no-such-ref is not a commit here");
		});

		it("S224 AC 3: a script another item merged to origin/stage after this branch was cut is not this item's", () =>
		{
			// This item adds `mine`; another item, cut from the same commit, adds `theirs` and merges first.
			const base = git("rev-parse", "HEAD").stdout.trim();
			write(pkg({
				a: "echo a",
				mine: "echo mine",
			}, {
				devDependencies: {
					t: "1",
				},
			}));
			commit("mine");
			const mine = git("rev-parse", "HEAD").stdout.trim();
			git("checkout", "-q", "--detach", base);
			write(pkg({
				a: "echo a",
				theirs: "echo theirs",
			}, {
				devDependencies: {
					t: "1",
				},
			}));
			commit("theirs");
			git("update-ref", "refs/remotes/origin/stage", "HEAD");
			git("checkout", "-q", mine);
			// Compared with origin/stage's tip, `theirs` would read as removed; at the point the branch left it, one script was added.
			const r = touched();
			expect(r.stdout).toBe("");
			expect(r.status).toBe(0);
			expect(touched(["--base", "refs/remotes/origin/stage"]).status).toBe(0);
		});

		it("S224 AC 3: an empty or blank --base is refused, never read as the index", () =>
		{
			// A dependency change, staged: `git show :package.json` would compare it with itself.
			write(pkg({
				a: "echo a",
			}, {
				devDependencies: {
					t: "2",
				},
			}));
			git("add", "-A");
			for (const base of ["", "  "])
			{
				const r = touched(["--base", base]);
				expect(r.status, JSON.stringify(base)).toBe(2);
				expect(r.stderr).toContain("touched --base needs a ref");
			}
			expect(touched().status).toBe(1);
		});

		it("S280 AC 2: touched reports an added postinstall, a hook, as a barrier path under a non-barrier claim", () =>
		{
			write(pkg({
				a: "echo a",
				postinstall: "echo hook",
			}, {
				devDependencies: {
					t: "1",
				},
			}));
			commit("a hook");
			const r = touched();
			expect(r.status).toBe(1);
			expect(r.stdout).toContain("reviewer path under a non-barrier claim: package.json (an install hook added (postinstall)");
		});

		it("S224 AC 1: touched reports a turbo.json, at the root or nested, under a non-barrier claim", () =>
		{
			// A claim naming one would be a barrier itself; this one reaches web/turbo.json only through its directory.
			writeClaim(root, claim("S1", {
				files: ["web/"],
			}));
			const r = spawnSync(process.execPath, [CLI, "touched", "S1", "--root", root, "--file", "turbo.json", "--file", "web/turbo.json"], {
				cwd: wt,
				encoding: "utf8",
				env: {
					PATH: process.env["PATH"] ?? "/usr/bin:/bin",
				},
			});
			expect(r.status).toBe(1);
			expect(r.stdout).toContain("reviewer path under a non-barrier claim: turbo.json");
			expect(r.stdout).toContain("reviewer path under a non-barrier claim: web/turbo.json");
		});

		it("S224 AC 5: a claim like S174's is not a barrier at claim or at commit time", () =>
		{
			// S174's touched files (git show 3aba127e's and its fixes'), less functions/src/scripts/, which stays a barrier (AC 1), plus the root package.json.
			const s174 = ["changelog.d/S174.md", "docs/v3/backlog/frame/01 Current baseline.md", "functions/src/adapters/memory/repos.ts", "functions/src/adapters/postgres/migrations/0010_clip_engagement.sql",
				"functions/src/adapters/postgres/repos.ts", "functions/src/adapters/postgres/schema.ts", "functions/src/adapters/repository-contract.ts", "functions/src/handlers/api.ts",
				"functions/src/handlers/clip-views.test.ts", "functions/src/services/openapi.ts", "functions/src/worker-app.ts", "openapi/bt-api.v1.json", "package.json",
				"packages/domain/src/clip-views.ts", "packages/domain/src/index.ts", "packages/ports/src/repositories.ts", "web/src/api/clipViews.ts", "web/src/api/generated/bt-api.v1.ts",
				"web/src/components/videos/VideoPlayer.tsx", "scripts/verify-S174.sh"];
			const flags = reviewerFlags(s174);
			expect(makeClaim("S174", {
				files: s174,
			}, flags).barrier).toBe(false);
			// Its export script, which S174 also added, is still one on its own.
			expect(isBarrierPath("functions/src/scripts/clip-engagement-export.ts", true)).toBe(true);
			// At commit time: the root package.json's only change is the one `clips:engagement-export` line.
			const real = readFileSync(join(dirname(CLI), "../../package.json"), "utf8");
			const line = real.split("\n").find((l) => l.includes("\"clips:engagement-export\""));
			expect(line).toBeDefined();
			// It sits mid-block (a comma on it and on the line above), so dropping the line is the file before S174.
			expect(line?.trimEnd().endsWith(",")).toBe(true);
			write(real.split("\n").filter((l) => l !== line).join("\n"));
			commit("before S174");
			git("update-ref", "refs/remotes/origin/stage", "HEAD");
			write(real);
			writeClaim(root, claim("S174", {
				files: s174,
			}));
			const r = spawnSync(process.execPath, [CLI, "touched", "S174", "--root", root], {
				cwd: wt,
				encoding: "utf8",
				input: `${s174.join("\n")}\n`,
				env: {
					PATH: process.env["PATH"] ?? "/usr/bin:/bin",
				},
			});
			expect(r.stdout).toBe("");
			expect(r.status).toBe(0);
		});
	});

	it("S224 AC 10: run event tripwire takes --kind red-stage|revert|escape, --ref and an optional --run, and no other kind takes them", () =>
	{
		started();
		for (const kind of ["red-stage", "revert", "escape"])
		{
			expect(cli(["run", "event", "tripwire", "--kind", kind, "--ref", "#12"]).status, kind).toBe(0);
		}
		expect(cli(["run", "event", "tripwire", "--kind", "escape", "--ref", "#700", "--run", "R20261120T000000Z"]).status).toBe(0);
		const events = (journal().events as RunEvent[]).filter((e) => e.kind === "tripwire");
		expect(events.map((e) => [e.tripwire, e.ref, e.run])).toEqual([["red-stage", "#12", undefined], ["revert", "#12", undefined], ["escape", "#12", undefined], ["escape", "#700", "R20261120T000000Z"]]);
		for (const bad of [["--kind", "flaky", "--ref", "#1"], ["--kind", "revert"], ["--kind", "revert", "--ref", "#1", "--run", "yesterday"], ["--kind", "revert", "--ref", "#1", "--reason", "x"]])
		{
			const r = cli(["run", "event", "tripwire", ...bad]);
			expect(r.status, bad.join(" ")).toBe(1);
		}
		expect(cli(["run", "event", "tripwire", "S1", "--kind", "revert", "--ref", "#1"]).stderr).toContain("takes no ID");
		expect(cli(["run", "event", "merged", "S1", "--ref", "#1"]).stderr).toContain("only tripwire does");
	});

	it("S224 AC 10: a tripwire's --ref is one line with no |, ( or ), so it can't break the entry's row or name a run", () =>
	{
		started();
		// "(for R…)" is what ledger.ts reads as an earlier run's tripwire: a ref carrying it would mark a run it doesn't name.
		for (const ref of ["  ", "#1\n#2", "#1 | #2", "see (for R20261120T000000Z)", "#1)"])
		{
			const r = cli(["run", "event", "tripwire", "--kind", "revert", "--ref", ref]);
			expect(r.status, JSON.stringify(ref)).toBe(1);
		}
		expect(cli(["run", "event", "tripwire", "--kind", "revert", "--ref", "#1\n#2"]).stderr).toContain("one line");
		expect((journal().events as RunEvent[]).filter((e) => e.kind === "tripwire")).toEqual([]);
		expect(cli(["run", "event", "tripwire", "--kind", "red-stage", "--ref", "https://github.com/o/r/actions/runs/1"]).status).toBe(0);
	});

	it("S224 AC 10: a tripwire found between runs fails loud, naming --run and the next run's journal", () =>
	{
		const r = cli(["run", "event", "tripwire", "--kind", "escape", "--ref", "#7", "--run", "R20261120T000000Z"]);
		expect(r.status).toBe(1);
		expect(r.stderr).toContain("no run is open");
		expect(r.stderr).toContain("next run's journal with --run <that run's ID>");
	});

	it("S224 AC 11: run event clean-verdict takes --verdict clean|not-clean and --reason, and no other kind takes --verdict", () =>
	{
		started();
		expect(cli(["run", "event", "clean-verdict", "--verdict", "clean", "--reason", " 0 conflicts at C 2 "]).status).toBe(0);
		expect(cli(["run", "event", "clean-verdict", "--verdict", "not-clean", "--reason", "3 claims refused"]).status).toBe(0);
		const events = (journal().events as RunEvent[]).filter((e) => e.kind === "clean-verdict");
		expect(events.map((e) => [e.verdict, e.reason])).toEqual([["clean", "0 conflicts at C 2"], ["not-clean", "3 claims refused"]]);
		expect(cli(["run", "event", "clean-verdict", "--verdict", "maybe", "--reason", "x"]).status).toBe(1);
		expect(cli(["run", "event", "clean-verdict", "--verdict", "clean"]).stderr).toContain("needs --reason");
		expect(cli(["run", "event", "gate-open", "--verdict", "clean"]).stderr).toContain("only clean-verdict does");
		// --reason stays the tracker's and the verdict's alone.
		expect(cli(["run", "event", "gate-open", "--reason", "x"]).status).toBe(1);
	});

	it("checks the ID before touching any file: release ../../package deletes nothing", () =>
	{
		writeFileSync(join(root, "package.json"), "{}\n");
		mkdirSync(join(root, ".run/claims"), {
			recursive: true,
		});
		for (const args of [["release", "../../package"], ["release", "../package"], ["touched", "../x"], ["claim", "s1"], ["release"]])
		{
			const r = cli(args);
			expect(r.status, args.join(" ")).toBe(2);
			expect(r.stderr).toContain("not an item ID");
		}
		expect(existsSync(join(root, "package.json"))).toBe(true);
		expect(() => writeClaim(root, {
			...claim("S1", {}),
			id: "../x",
		})).toThrow(ClaimsError);
	});

	it("an unreadable claim stops every command with exit 2 and its name, never a stack trace or a skip", () =>
	{
		mkdirSync(join(root, ".run/claims"), {
			recursive: true,
		});
		writeFileSync(join(root, ".run/claims/S1.json"), "{\"id\":");
		for (const args of [["list"], ["claim", "S2", "--file", "a.ts"]])
		{
			const r = cli(args);
			expect(r.status, args.join(" ")).toBe(2);
			expect(r.stderr).toContain(".run/claims/S1.json is not a valid claim");
			expect(r.stderr).not.toContain("    at ");
		}
		// Releasing it doesn't read it, so the overseer can still clear it.
		expect(cli(["release", "S1"]).status).toBe(0);
		expect(existsSync(join(root, ".run/claims/S1.json"))).toBe(false);
	});

	it("writes a claim whole, by rename, leaving no temp file", () =>
	{
		expect(cli(["claim", "S1", "--file", "a.ts"]).status).toBe(0);
		expect(readFileSync(join(root, ".run/claims/S1.json"), "utf8")).toMatch(/^\{[\s\S]*\}\n$/);
		expect(spawnSync("ls", ["-a", join(root, ".run/claims")], {
			encoding: "utf8",
		}).stdout.split("\n").filter((n) => n.endsWith(".tmp"))).toEqual([]);
	});

	it("waits for the claims lock, then compares with what the holder wrote: two claims at once can't both be admitted", async () =>
	{
		mkdirSync(lockDir(root), {
			recursive: true,
		});
		writeFileSync(join(lockDir(root), "pid"), `${process.pid}\n`);
		const child = spawn(process.execPath, [CLI, "--root", root, "claim", "S2", "--file", "b.ts", "--symbol", "useThing"], {
			env: {
				PATH: process.env["PATH"] ?? "/usr/bin:/bin",
				BT_BACKLOG_CACHE: join(root, "cache"),
				// No text records: hermetic, never the repository's.
				BT_AUDIT_LEDGER: join(root, "AUDIT.md"),
			},
		});
		let out = "";
		child.stdout.on("data", (d: Buffer) => out += d.toString());
		const exited = new Promise<number | null>((done) => child.on("exit", (code) => done(code)));
		// The holder admits S1 with the same symbol while S2 waits, then lets go.
		await new Promise((r) => setTimeout(r, 1500));
		expect(child.exitCode).toBeNull();
		writeClaim(root, claim("S1", {
			files: ["a.ts"],
			symbols: ["useThing"],
		}));
		rmSync(lockDir(root), {
			recursive: true,
		});
		expect(await exited).toBe(1);
		expect(out).toContain("conflict: symbol useThing");
		expect(existsSync(join(root, ".run/claims/S2.json"))).toBe(false);
	}, 20_000);

	it("gives up after the wait, naming the holder's pid and whether it is alive, and never breaks the lock", () =>
	{
		mkdirSync(lockDir(root), {
			recursive: true,
		});
		const dead = spawnSync(process.execPath, ["-e", "process.stdout.write(String(process.pid))"], {
			encoding: "utf8",
		}).stdout;
		writeFileSync(join(lockDir(root), "pid"), `${dead}\n`);
		expect(() => withClaimsLock(root, () => 0, 300)).toThrow(`held by pid ${dead}, which is no longer running`);
		// claims.ts and runs.ts both take this lock, so its refusal names no one command (S293's withDirLock keeps it so).
		expect(() => withClaimsLock(root, () => 0, 300)).toThrow(/no longer running; remove it \(rm -r .*\) and try again$/);
		writeFileSync(join(lockDir(root), "pid"), `${process.pid}\n`);
		expect(() => withClaimsLock(root, () => 0, 300)).toThrow(`held by pid ${process.pid}, which is still running`);
		expect(existsSync(lockDir(root))).toBe(true);
	});

	// S165 AC 5: the in-flight guards and the design gate.
	it("review-edits flags a claimed item's create and edit fragments, and only those", () =>
	{
		expect(cli(["claim", "S5", "--file", "a.ts"]).status).toBe(0);
		const changed = ["docs/v3/audit/2026-11-21/20261121T000000Z-S5-create.md", "docs/v3/audit/2026-11-21/20261121T000001Z-S5-edit.md",
			"docs/v3/audit/2026-11-21/20261121T000002Z-S6-edit.md", "docs/v3/audit/2026-11-21/20261121T000003Z-S5-review.md"].join("\n");
		const r = cli(["review-edits"], changed);
		expect(r.status).toBe(1);
		expect(r.stdout.trim().split("\n")).toEqual([
			"review edited an in-flight item's note: docs/v3/audit/2026-11-21/20261121T000000Z-S5-create.md",
			"review edited an in-flight item's note: docs/v3/audit/2026-11-21/20261121T000001Z-S5-edit.md",
		]);
		expect(cli(["review-edits"], "docs/v3/audit/2026-11-21/20261121T000002Z-S6-edit.md").status).toBe(0);
	});

	it("audit.sh edit --review refuses a claimed item (exit 1), and lets an unclaimed one through", () =>
	{
		const scripts = join(dirname(fileURLToPath(import.meta.url)), "..");
		// The backlog tool's modules too: audit.sh finds the claims through backlog-dir.ts's run state (S295).
		const vault = readdirSync(join(scripts, "backlog-vault")).filter((n) => n.endsWith(".ts") && !n.endsWith(".test.ts")).map((n) => `backlog-vault/${n}`);
		symlinkSync(join(scripts, "../node_modules"), join(root, "node_modules"));
		for (const f of ["audit.sh", "lib/reverify.sh", "lib/backlog-dir.sh", ...vault])
		{
			mkdirSync(dirname(join(root, "scripts", f)), {
				recursive: true,
			});
			copyFileSync(join(scripts, f), join(root, "scripts", f));
		}
		mkdirSync(join(root, "docs/v3"), {
			recursive: true,
		});
		writeFileSync(join(root, "docs/v3/AUDIT.md"), "# Ledger\n\n<!-- entries below; newest last; appended by scripts/audit.sh -->\n");
		writeFileSync(join(root, "body.md"), "x\n");
		spawnSync("git", ["init", "-q"], {
			cwd: root,
		});
		expect(cli(["claim", "S5", "--file", "a.ts"]).status).toBe(0);
		const audit = (id: string) => spawnSync("bash", [join(root, "scripts/audit.sh"), "edit", id, "--review", "--body-file", "body.md", "--reason", "a review's finding"], {
			cwd: root,
			encoding: "utf8",
			env: {
				...process.env,
				BT_BACKLOG_CACHE: join(root, "cache"),
			},
		});
		const held = audit("S5");
		expect(held.status).toBe(1);
		expect(held.stderr).toContain("S5 is in flight");
		const free = audit("S6");
		expect(free.stderr).not.toContain("in flight");
	});

	it("claim refuses a UI story whose design story is open, naming it, and admits it once the design story is done", () =>
	{
		const ui = "**Gap:** a screen\n\n### Backlog fields\n\n```yaml\npriority: 1\ndesign:\n  - \"S1\"\n```\n";
		stubCache({
			S2: {
				body: ui,
			},
		});
		const held = cli(["claim", "S2", "--file", "web/x.tsx"]);
		expect(held.status).toBe(1);
		expect(held.stderr).toContain("its design story S1 (#1) is not closed completed with status:done");
		stubCache({
			S1: {
				state: "closed",
				state_reason: "completed",
				labels: [{
					name: "story",
				}, {
					name: "status:done",
				}],
			},
			S2: {
				body: ui,
			},
		});
		expect(cli(["claim", "S2", "--file", "web/x.tsx"]).status).toBe(0);
	});

	it("claim refuses a UI story whose design story is closed not_planned or has no status:done", () =>
	{
		const ui = "**Gap:** a screen\n\n### Backlog fields\n\n```yaml\npriority: 1\ndesign:\n  - \"S1\"\n```\n";
		for (const design of [{
			state: "closed",
			state_reason: "not_planned",
			labels: [{
				name: "story",
			}, {
				name: "status:done",
			}],
		}, {
			state: "closed",
			state_reason: "completed",
			labels: [{
				name: "story",
			}],
		}])
		{
			stubCache({
				S1: design,
				S2: {
					body: ui,
				},
			});
			const held = cli(["claim", "S2", "--file", "web/x.tsx"]);
			expect(held.status).toBe(1);
			expect(held.stderr).toContain("its design story S1 (#1) is not closed completed with status:done");
		}
	});
});

describe("one item ID pattern (in-flight.ts ITEM_ID)", () =>
{
	it("takes stories, bugs, shared fixes and vault stages, and nothing else", () =>
	{
		expect(inFlightIds("/nonexistent", "F1,S2,X3,B4,V5")).toEqual(["F1", "S2", "B4", "V5"]);
		expect(makeClaim("F1", {}, []).id).toBe("F1");
		expect(() => makeClaim("X1", {}, [])).toThrow(ClaimsError);
		expect(parseFindings("- F2 | 8 | a.ts | x\n- X2 | 8 | a.ts | y\n").map((f) => f.item)).toEqual(["F2"]);
	});

	it("check is strict: comma-separated IDs exactly, or empty for none", () =>
	{
		expect(invalidInFlight("")).toEqual([]);
		expect(invalidInFlight("S9,F1,B2")).toEqual([]);
		expect(invalidInFlight("s9")).toEqual(["s9"]);
		expect(invalidInFlight("S9, B2")).toEqual([" B2"]);
		expect(invalidInFlight("S9,,B2")).toEqual([""]);
		const check = (value: string) => spawnSync(process.execPath, [join(dirname(CLI), "in-flight.ts"), "check", value], {
			encoding: "utf8",
		});
		expect(check("S9,F1").status).toBe(0);
		expect(check("").status).toBe(0);
		expect(check("S9, B2").status).toBe(2);
		expect(check("S9, B2").stderr).toContain("' B2'");
	});
});

describe("model-pick run event (S314 AC 4)", () =>
{
	const AT = "2026-12-06T04:00:00.000Z";

	it("S314 AC 4: model-pick logs with optional ID and --task/--model/--effort/--reason/--clamped/--escalated/--trial and rejects bad input", () =>
	{
		// With item ID and optional boolean flags.
		expect(makeRunEvent("model-pick", {
			id: "S314",
			task: "story",
			model: "sonnet",
			effort: "medium",
			reason: "small bounded module with clear tests",
			clamped: true,
			escalated: true,
			trial: true,
		}, AT)).toEqual({
			kind: "model-pick",
			id: "S314",
			task: "story",
			model: "sonnet",
			effort: "medium",
			reason: "small bounded module with clear tests",
			clamped: true,
			escalated: true,
			trial: true,
			at: AT,
		});

		// Without item ID (e.g. mid-run or end-of-run review/merger).
		expect(makeRunEvent("model-pick", {
			task: "backlog-reviewer",
			model: "opus",
			effort: "high",
			reason: "backlog review has an Opus floor",
		}, AT)).toEqual({
			kind: "model-pick",
			task: "backlog-reviewer",
			model: "opus",
			effort: "high",
			reason: "backlog review has an Opus floor",
			at: AT,
		});

		// Rejects bad IDs (including explicit empty string), missing/invalid fields, stray flags, and model-pick flags on other events.
		expect(() => makeRunEvent("model-pick", {
			id: "bad-id",
			task: "story",
			model: "sonnet",
			effort: "medium",
			reason: "x",
		}, AT)).toThrow(RunError);
		expect(() => makeRunEvent("model-pick", {
			id: "",
			task: "story",
			model: "sonnet",
			effort: "medium",
			reason: "x",
		}, AT)).toThrow(RunError);
		expect(() => makeRunEvent("model-pick", {
			task: "review-tracker",
			model: "haiku",
			effort: "low",
			reason: "x",
		}, AT)).toThrow(RunError);
		expect(() => makeRunEvent("model-pick", {
			task: "story",
			model: "gpt4",
			effort: "medium",
			reason: "x",
		}, AT)).toThrow(RunError);
		expect(() => makeRunEvent("model-pick", {
			task: "story",
			model: "sonnet",
			effort: "ultra",
			reason: "x",
		}, AT)).toThrow(RunError);
		expect(() => makeRunEvent("model-pick", {
			task: "story",
			model: "sonnet",
			effort: "medium",
			reason: "   ",
		}, AT)).toThrow(RunError);
		expect(() => makeRunEvent("model-pick", {
			task: "story",
			model: "sonnet",
			effort: "medium",
			reason: "x",
			tripwire: "revert",
		}, AT)).toThrow(/--kind/);
		expect(() => makeRunEvent("item-start", {
			id: "S314",
			task: "story",
		}, AT)).toThrow(/only model-pick/);

		// End-to-end CLI round trip in an isolated temp root.
		const root = mkdtempSync(join(tmpdir(), "s314-claims-"));
		try
		{
			const run = (args: string[]) => spawnSync(process.execPath, [CLI, ...args, "--root", root], {
				encoding: "utf8",
				env: {
					PATH: process.env["PATH"] ?? "/usr/bin:/bin",
				},
			});
			expect(run(["run", "start", "--n", "5", "--c", "2"]).status).toBe(0);
			const p1 = run(["run", "event", "model-pick", "S314", "--task", "story", "--model", "sonnet", "--effort", "medium", "--reason", "good fit", "--trial"]);
			expect(p1.status, p1.stderr).toBe(0);
			const p2 = run(["run", "event", "model-pick", "--task", "design-intake-merger", "--model", "haiku", "--effort", "low", "--reason", "merge step", "--clamped"]);
			expect(p2.status, p2.stderr).toBe(0);
			const p3 = run(["run", "event", "model-pick", "S314", "--task", "fix-round", "--model", "opus", "--effort", "high", "--reason", "escalated after repeat", "--escalated"]);
			expect(p3.status, p3.stderr).toBe(0);
			// Explicit empty string ID (e.g. unset "$ID" in bash) must be rejected rather than logged with id: undefined.
			const badEmpty = run(["run", "event", "model-pick", "", "--task", "story", "--model", "sonnet", "--effort", "medium", "--reason", "empty id"]);
			expect(badEmpty.status).toBe(1);
			expect(badEmpty.stderr).toMatch(/not an item ID/);
			const journal = JSON.parse(readFileSync(join(root, ".run/run.json"), "utf8")) as RunJournal;
			expect(journal.events.map((e) => ({
				kind: e.kind,
				id: e.id,
				task: e.task,
				model: e.model,
				effort: e.effort,
				reason: e.reason,
				trial: e.trial,
				clamped: e.clamped,
				escalated: e.escalated,
			}))).toEqual([
				{
					kind: "model-pick",
					id: "S314",
					task: "story",
					model: "sonnet",
					effort: "medium",
					reason: "good fit",
					trial: true,
					clamped: undefined,
					escalated: undefined,
				},
				{
					kind: "model-pick",
					id: undefined,
					task: "design-intake-merger",
					model: "haiku",
					effort: "low",
					reason: "merge step",
					trial: undefined,
					clamped: true,
					escalated: undefined,
				},
				{
					kind: "model-pick",
					id: "S314",
					task: "fix-round",
					model: "opus",
					effort: "high",
					reason: "escalated after repeat",
					trial: undefined,
					clamped: undefined,
					escalated: true,
				},
			]);
		}
		finally
		{
			rmSync(root, {
				recursive: true,
				force: true,
			});
		}
	});

	it("S314 AC 4: model-pick does not bypass runCapRefusal when logged before item-start", () =>
	{
		const j: RunJournal = {
			id: "R20261206T040000Z",
			mode: "count",
			n: 1,
			c: 2,
			startedAt: AT,
			events: [
				{
					kind: "item-start",
					id: "S1",
					at: AT,
				},
				{
					kind: "model-pick",
					id: "S2",
					task: "story",
					model: "haiku",
					effort: "medium",
					reason: "logged before dispatch",
					at: AT,
				},
			],
		};
		// S2 was picked before item-start, but cap n=1 is already reached by S1: S2 must still be refused.
		expect(runCapRefusal(j, "S2")).toContain("has started 1 of 1 items");
		// Same with explicit --started cap on a through run.
		const throughJournal: RunJournal = {
			id: "R20261206T040100Z",
			mode: "through",
			target: "S10",
			c: 2,
			limits: {
				started: 1,
			},
			startedAt: AT,
			events: j.events,
		};
		expect(runCapRefusal(throughJournal, "S2")).toContain("run start --started 1");
		// S1 (already started) is still allowed.
		expect(runCapRefusal(j, "S1")).toBeUndefined();
	});
});

