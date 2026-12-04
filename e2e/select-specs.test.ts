/**
 * The spec selector and the functions decision (S152 AC 4, AC 5): one rule over the changed-file
 * list and the workspace graph. Each case below is one AC 4 or AC 5 names, or one the pre-PR
 * review found the selector got wrong (an empty declaration, a target named like an `Object`
 * method, a file renamed out of a package, a crash that must fail CI's step rather than select
 * nothing).
 */
import { spawnSync } from "node:child_process";
import {
	mkdtempSync, mkdirSync, readFileSync, readdirSync, rmSync, symlinkSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import {
	afterEach, describe, expect, it,
} from "vitest";
import type { DesignCapture, Spec } from "./select-specs.ts";
import {
	captureStory, changedFiles, isUnreadPath, reachesFunctions, readGraph, resolveDesignCapture, selectSpecs, specTargets, flowSpecs,
} from "./select-specs.ts";

const ROOT = join(import.meta.dirname, "..");
const GRAPH = readGraph(ROOT);

/** One synthetic spec per kind of declaration, handed to the selector as input (no file written). */
const SPECS: Spec[] = [
	{
		file: "syn/web.spec.ts",
		targets: ["web"],
	},
	{
		file: "syn/functions.spec.ts",
		targets: ["functions"],
	},
	{
		file: "syn/both.spec.ts",
		targets: ["web", "functions"],
	},
	{
		file: "syn/none.spec.ts",
		targets: null,
	},
	{
		file: "syn/unknown.spec.ts",
		targets: ["domain"],
	},
	{
		file: "syn/proto.spec.ts",
		targets: ["toString"],
	},
];
const ALL = SPECS.map((s) => s.file);
/** What a change reaching only `web` selects: the specs naming it, and the undeclared or unknown ones. */
const WEB = ["syn/web.spec.ts", "syn/both.spec.ts", "syn/none.spec.ts", "syn/unknown.spec.ts", "syn/proto.spec.ts"];

const pick = (changed: string[]): string[] => selectSpecs(changed, SPECS, GRAPH).slice().sort();

describe("selectSpecs (S152 AC 5)", () =>
{
	it("a packages/ports/ change selects the specs whose targets depend on @bt/ports, and the undeclared ones", () =>
	{
		expect(pick(["packages/ports/src/index.ts"])).toEqual(["syn/both.spec.ts", "syn/functions.spec.ts", "syn/none.spec.ts", "syn/proto.spec.ts", "syn/unknown.spec.ts"]);
	});

	it("a web/src/ change selects every spec naming web, and the undeclared or unknown ones", () =>
	{
		expect(pick(["web/src/main.tsx"])).toEqual(WEB.slice().sort());
	});

	it.each([
		"pnpm-lock.yaml",
		"scripts/backlog-vault/design-reference.ts",
		"compose.yaml",
		"e2e/flows/main.spec.ts",
		"docs/v3/visual/game-shell/RATIFIED.md",
		"docs/v3/design-checks/S2.json",
		"tools/eslint-rules/no-mlb-in-web.js",
		"wrangler.jsonc",
		"package.json",
		"fixtures/schedule-2025-07-04.json",
	])("%s selects every spec", (path) =>
	{
		expect(pick([path])).toEqual(ALL.slice().sort());
	});

	it.each([
		[["CHANGELOG.md"]],
		[["docs/v3/AUDIT.md", "docs/v3/audit.jsonl", "docs/v3/INDEX.md", "docs/v3/backlog/stories/todo/S1.md"]],
		[[".claude/agents/x.md"]],
	])("%j selects none", (changed) =>
	{
		expect(pick(changed)).toEqual([]);
	});

	it("the generated docs plus a web/src/ file select exactly what web/src/ alone does", () =>
	{
		expect(pick(["docs/v3/AUDIT.md", "docs/v3/audit.jsonl", "docs/v3/INDEX.md", "docs/v3/backlog/stories/todo/S1.md", "web/src/main.tsx"])).toEqual(WEB.slice().sort());
	});

	it("the real specs: a web/src/ change selects exactly those naming web", () =>
	{
		const real = flowSpecs(ROOT).map((file) => ({
			file,
			targets: specTargets(readFileSync(join(ROOT, "e2e", file), "utf8")),
		}));
		expect(selectSpecs(["web/src/main.tsx"], real, GRAPH)).toEqual(real.filter((s) => s.targets?.includes("web")).map((s) => s.file));
	});
});

describe("specTargets", () =>
{
	it("reads the declared targets", () =>
	{
		expect(specTargets("import x;\n// @bt-targets: web, functions\n")).toEqual(["web", "functions"]);
	});

	it.each(["", "// @bt-targets:\n", "// @bt-targets:  \n", "// @bt-targets: , \n"])("treats %j as no declaration", (source) =>
	{
		expect(specTargets(source)).toBeNull();
	});
});

describe("reachesFunctions (S152 AC 4)", () =>
{
	it.each([
		["web/src/main.tsx", false],
		["CHANGELOG.md", false],
		[".claude/agents/x.md", false],
		["packages/domain/src/plays.ts", true],
		["packages/ports/src/index.ts", true],
		["functions/src/index.ts", true],
		["fixtures/x.json", true],
		["scripts/preview-pr-open.sh", true],
		["tools/eslint-rules/no-mlb-in-web.js", true],
	] as const)("%s → %s", (path, yes) =>
	{
		expect(reachesFunctions([path], GRAPH)).toBe(yes);
	});
});

describe("readGraph, isUnreadPath, flowSpecs", () =>
{
	it("reads functions' @bt dependencies from its package.json", () =>
	{
		expect(GRAPH.find((p) => p.dir === "functions")?.deps.slice().sort()).toEqual(["@bt/domain", "@bt/mlb-api", "@bt/ports", "@bt/savant"]);
	});

	it("keeps the designs and design checks out of the unread list", () =>
	{
		expect(isUnreadPath("docs/v3/visual/x.png")).toBe(false);
		expect(isUnreadPath("docs/v3/design-checks/x.json")).toBe(false);
		expect(isUnreadPath("docs/v3/LAWS.md")).toBe(true);
	});

	it("runs the harness spec in the flows job", () =>
	{
		expect(flowSpecs(ROOT)).toContain("design/harness.spec.ts");
	});
});

/** The design specs as `pnpm design:capture` finds them: the file names in `e2e/design/`. */
const DESIGN_SPECS = readdirSync(join(import.meta.dirname, "design")).filter((f) => f.endsWith(".spec.ts"));

/** The resolver's run, or a failed expectation naming its refusal. */
function capturing(args: string[]): DesignCapture
{
	const run = resolveDesignCapture(args, DESIGN_SPECS);
	if ("error" in run) throw new Error(`refused: ${run.error}`);
	return run;
}

/**
 * The spec files under `<checkout>/e2e/design/` that a capture run's Playwright arguments select, judged as Playwright
 * judges them: each bare argument is a file pattern on the spec's full path, and one written `/…/` is that regular
 * expression (`forceRegExp` in playwright/lib/common), any other a case-insensitive expression of its text.
 */
function selected(run: DesignCapture, checkout: string): string[]
{
	const patterns = run.playwrightArgs.filter((a, i) => !a.startsWith("-") && run.playwrightArgs[i - 1] !== "--config").map((a) =>
	{
		const literal = /^\/(.*)\/([gi]*)$/.exec(a);
		return literal ? new RegExp(literal[1]!, literal[2]) : new RegExp(a, "gi");
	});
	return DESIGN_SPECS.filter((f) => patterns.some((re) =>
	{
		re.lastIndex = 0;
		return re.test(`${checkout}/e2e/design/${f}`);
	}));
}

describe("resolveDesignCapture (S309 AC 1, AC 2)", () =>
{
	it("S309 AC 1: S10 resolves to S10.spec.ts alone, never S106.spec.ts", () =>
	{
		const run = capturing(["S10"]);
		expect(run.story).toBe("S10");
		expect(DESIGN_SPECS).toContain("S106.spec.ts");
		expect(selected(run, "/repo")).toEqual(["S10.spec.ts"]);
	});

	it("S309 AC 1: the ID in any case and the spec's path resolve to the same one spec", () =>
	{
		const want = capturing(["S10"]);
		for (const arg of ["s10", "e2e/design/S10.spec.ts", "./e2e/design/S10.spec.ts"]) expect(capturing([arg])).toEqual(want);
	});

	it("S309 AC 1: a checkout path holding the ID changes nothing", () =>
	{
		expect(selected(capturing(["S204"]), "/Users/x/repo/.claude/worktrees/S204")).toEqual(["S204.spec.ts"]);
		expect(selected(capturing(["S10"]), "/Users/x/repo/.claude/worktrees/S10")).toEqual(["S10.spec.ts"]);
		expect(selected(capturing(["S10"]), "/tmp/S10.spec.ts/e2e/design/S106.spec.ts/x")).toEqual(["S10.spec.ts"]);
	});

	it("S309 AC 1: Playwright's options follow the spec, and no bare argument but the spec reaches Playwright", () =>
	{
		const run = capturing(["--list", "S10", "--project=mobile", "--", "--grep=recap"]);
		expect(run.playwrightArgs).toEqual(["--config", "e2e/playwright.config.ts", "/\\/e2e\\/design\\/S10\\.spec\\.ts$/", "--list", "--project=mobile", "--grep=recap"]);
	});

	it("S309 AC 2: no ID, two IDs or specs, a stray argument and an ID with no spec are refused, each saying which", () =>
	{
		const refusal = (args: string[]): string =>
		{
			const run = resolveDesignCapture(args, DESIGN_SPECS);
			return "error" in run ? run.error : "ran";
		};
		expect(refusal([])).toMatch(/^no story ID/);
		expect(refusal(["--list"])).toMatch(/^no story ID/);
		expect(refusal(["S10", "S11"])).toMatch(/^more than one story ID or spec \(S10, S11\)/);
		expect(refusal(["S10", "e2e/design/S106.spec.ts"])).toMatch(/^more than one/);
		expect(refusal(["S10", "S10"])).toMatch(/^more than one/);
		expect(refusal(["S10", "--project", "mobile"])).toBe("mobile is neither a story ID nor e2e/design/<ID>.spec.ts (give a Playwright option its value as --option=value)");
		expect(refusal(["design/S10.spec.ts"])).toMatch(/^design\/S10\.spec\.ts is neither/);
		expect(refusal(["S9999"])).toBe("e2e/design/S9999.spec.ts does not exist");
		expect(refusal(["e2e/design/S9999.spec.ts"])).toBe("e2e/design/S9999.spec.ts does not exist");
	});

	it("S309 AC 2: the capture command refuses before starting Playwright, exiting 2 and saying nothing ran", () =>
	{
		for (const [args, says] of [[[], "no story ID"], [["S10", "S11"], "more than one"], [["S9999", "--list"], "S9999.spec.ts does not exist"]] as const)
		{
			const run = spawnSync(process.execPath, [join(import.meta.dirname, "select-specs.ts"), "capture", ...args], {
				cwd: ROOT,
				encoding: "utf8",
				// No Playwright on the PATH: had the command not refused, it would fail differently (could not start).
				env: {
					...process.env,
					PATH: "",
				},
			});
			expect(run.status).toBe(2);
			expect(run.stderr).toContain(says);
			expect(run.stderr).toContain("nothing ran");
			expect(run.stdout).toBe("");
		}
	});
});

describe("captureStory (S309 AC 3)", () =>
{
	it("S309 AC 3: a capture run writes only its own story's folder", () =>
	{
		expect(captureStory("design/S10.spec.ts", "S10")).toBe("docs/v3/design-checks/S10");
		expect(captureStory("/Users/x/.claude/worktrees/S204/e2e/design/S204.spec.ts", "S204")).toBe("docs/v3/design-checks/S204");
	});

	it("S309 AC 3: a test of another story's spec, of a spec that is no story's, or in a run naming no story throws", () =>
	{
		expect(() => captureStory("design/S106.spec.ts", "S10")).toThrow("S106's test ran in S10's capture run, which writes only docs/v3/design-checks/S10/");
		expect(() => captureStory("design/S10.spec.ts", "S106")).toThrow(/^S10's test ran in S106's/);
		expect(() => captureStory("design/harness.spec.ts", "S10")).toThrow("design captures run from e2e/design/<story ID>.spec.ts, not harness");
		expect(() => captureStory("design/S10.spec.ts", undefined)).toThrow(/names no story \(BT_DESIGN_STORY\)/);
		expect(() => captureStory("design/S10.spec.ts", "")).toThrow(/names no story/);
	});

	it("S309 AC 3: importing select-specs.ts, as e2e/design/helpers.ts does, runs nothing", () =>
	{
		const run = spawnSync(process.execPath, ["--input-type=module", "-e", "await import(process.argv[1]);", join(import.meta.dirname, "select-specs.ts")], {
			cwd: ROOT,
			encoding: "utf8",
		});
		expect(run.status).toBe(0);
		expect(run.stdout).toBe("");
		expect(run.stderr).toBe("");
	});
});

describe("changedFiles", () =>
{
	let repo = "";
	afterEach(() =>
	{
		if (repo) rmSync(repo, {
			recursive: true,
			force: true,
		});
		repo = "";
	});

	// A file moved out of a package (here to an unread Markdown path) must still list its old
	// path, as scripts/ci-changes.sh does, or the change would select nothing.
	it("lists both sides of a rename", () =>
	{
		repo = mkdtempSync(join(tmpdir(), "select-specs-"));
		const git = (...args: string[]): string =>
		{
			const r = spawnSync("git", ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", ...args], {
				cwd: repo,
				encoding: "utf8",
			});
			if (r.status !== 0) throw new Error(`git ${args.join(" ")}: ${r.stderr}`);
			return r.stdout.trim();
		};
		mkdirSync(join(repo, "web/src"), {
			recursive: true,
		});
		writeFileSync(join(repo, "web/src/a.ts"), "export const a = 1;\n".repeat(20));
		git("init", "-q");
		git("add", "-A");
		git("commit", "-qm", "base");
		const base = git("rev-parse", "HEAD");
		mkdirSync(dirname(join(repo, "docs/a.md")), {
			recursive: true,
		});
		git("mv", "web/src/a.ts", "docs/a.md");
		git("commit", "-qm", "move");
		expect(changedFiles(repo, base, "HEAD").sort()).toEqual(["docs/a.md", "web/src/a.ts"]);
	});
});

describe("the CLI", () =>
{
	const cli = (...args: string[]): ReturnType<typeof spawnSync> => spawnSync(process.execPath, [join(import.meta.dirname, "select-specs.ts"), ...args], {
		cwd: ROOT,
		encoding: "utf8",
	});

	it("prints nothing selected and false for an empty diff", () =>
	{
		expect(cli("specs", "flows", "HEAD", "HEAD").stdout).toBe("\n");
		expect(cli("functions", "HEAD", "HEAD").stdout).toBe("false\n");
	});

	// CI's steps assign the output before writing it, so this exit fails the step instead of
	// running no specs (the pre-PR review of S152).
	it("exits nonzero when git can't diff", () =>
	{
		expect(cli("specs", "flows", "0000000000000000000000000000000000000001", "HEAD").status).not.toBe(0);
		expect(cli("functions", "0000000000000000000000000000000000000001", "HEAD").status).not.toBe(0);
	});

	it("exits 2 on a bad command line", () =>
	{
		expect(cli("specs", "nope", "a", "b").status).toBe(2);
	});

	// S169 (issue #315): started through a symlinked folder, the old `import.meta.filename ===
	// process.argv[1]` guard was false (Node resolves the module's path, not argv[1]), so the script
	// printed nothing and exited 0, which CI would read as "no browser specs to run".
	it("started through a symlinked folder with no arguments, prints its usage and exits 2", () =>
	{
		const dir = mkdtempSync(join(tmpdir(), "bt-select-specs-"));
		try
		{
			const link = join(dir, "e2e");
			symlinkSync(import.meta.dirname, link, "dir");
			const run = spawnSync(process.execPath, [join(link, "select-specs.ts")], {
				cwd: ROOT,
				encoding: "utf8",
			});
			expect(run.stderr).toContain("usage: node e2e/select-specs.ts");
			expect(run.status).toBe(2);
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	});
});
