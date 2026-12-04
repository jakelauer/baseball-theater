/**
 * S228's measurement (scripts/backlog-vault/domain-reach.ts): which modules it samples, where it points each imported
 * name, how it rewrites an import, and that the counting and the copy go through S226's selection and leave the
 * measured tree as it was. Each case builds a small workspace in a temporary folder; `pnpm` is a stand-in that
 * records what it was asked to run, so no test installs or runs Vitest.
 */
import { execFileSync } from "node:child_process";
import {
	existsSync, mkdirSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import {
	afterEach, describe, expect, it,
} from "vitest";
import {
	DOMAIN, domainModules, exportHomes, isCountedModule, main, makeCopy, measureReach, median, NO_TEST, rewriteDomainImports, sampleModules, subpathExports,
	type Run,
} from "./domain-reach.ts";

// Built, never written out whole, so no source file here holds a bare import of the package (S228 AC 4's search).
const D = DOMAIN;

const made: string[] = [];
afterEach(() =>
{
	for (const d of made.splice(0)) rmSync(d, {
		recursive: true,
		force: true,
	});
});

/** Writes `files` (repository path → text) under a new temporary folder and returns it. */
function tree(files: Record<string, string>): string
{
	const root = realpathSync(mkdtempSync(join(tmpdir(), "domain-reach-test-")));
	made.push(root);
	for (const [path, text] of Object.entries(files))
	{
		mkdirSync(dirname(join(root, path)), {
			recursive: true,
		});
		writeFileSync(join(root, path), text);
	}
	return root;
}

/** A workspace with a domain package (two modules, one re-exporting the other), functions and web. */
function workspace(extra: Record<string, string> = {}): string
{
	return tree({
		"pnpm-workspace.yaml": "packages:\n  - packages/*\n  - functions\n  - web\n",
		"turbo.json": JSON.stringify({
			tasks: {
				test: {},
			},
		}),
		"package.json": "{\"name\":\"root\"}\n",
		"packages/domain/package.json": JSON.stringify({
			name: D,
			exports: {
				".": {
					types: "./src/index.ts",
					import: "./src/index.ts",
				},
			},
		}),
		"packages/domain/src/index.ts": "export * from \"./a.js\";\nexport * from \"./b.js\";\n",
		"packages/domain/src/a.ts": "export const A = 1;\nexport interface AType { a: number }\n",
		"packages/domain/src/b.ts": "export { A } from \"./a.js\";\nexport function b(): number { return 2; }\n",
		"packages/domain/src/b.test.ts": "export {};\n",
		"functions/package.json": JSON.stringify({
			name: "@bt/functions",
			dependencies: {
				[D]: "workspace:*",
			},
		}),
		"web/package.json": JSON.stringify({
			name: "@bt/web",
			dependencies: {
				[D]: "workspace:*",
			},
		}),
		...extra,
	});
}

const homes = new Map([["A", "a"], ["AType", "a"], ["b", "b"]]);

describe("S228 AC 1: what the measurement samples", () =>
{
	it("counts domain source modules only: never a test, never the barrel, never another package", () =>
	{
		expect(isCountedModule("packages/domain/src/plays.ts")).toBe(true);
		expect(isCountedModule("packages/domain/src/plays.test.ts")).toBe(false);
		expect(isCountedModule("packages/domain/src/index.ts")).toBe(false);
		expect(isCountedModule("packages/ports/src/plays.ts")).toBe(false);
		expect(isCountedModule("packages/domain/package.json")).toBe(false);
	});

	it("samples the last n non-merge commits touching domain source and the modules they changed that still exist", () =>
	{
		const root = workspace();
		const git = (...args: string[]) => execFileSync("git", args, {
			cwd: root,
			encoding: "utf8",
		}).trim();
		git("init", "-q", "-b", "main");
		git("add", "-A");
		git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "root");
		const commit = (path: string, text: string) =>
		{
			writeFileSync(join(root, path), text);
			git("add", "-A");
			git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", path);
			return git("rev-parse", "HEAD");
		};
		commit("packages/domain/src/gone.ts", "export const G = 1;\n");
		git("rm", "-q", "packages/domain/src/gone.ts");
		git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "gone");
		const a = commit("packages/domain/src/a.ts", "export const A = 2;\n");
		const index = commit("packages/domain/src/index.ts", "export * from \"./a.js\";\n");
		commit("functions/x.ts", "export {};\n");
		const s = sampleModules(root, "HEAD", 2);
		expect(s.commits).toEqual([index, a]);
		expect(s.modules).toEqual(["packages/domain/src/a.ts"]);
		// The root commit adds b.ts and b.test.ts; gone.ts was deleted since, so it can't be measured.
		expect(sampleModules(root, "HEAD", 10).modules).toEqual(["packages/domain/src/a.ts", "packages/domain/src/b.ts"]);
	});

	it("takes the median of an odd and an even count, and 0 for none", () =>
	{
		expect(median([5, 1, 3])).toBe(3);
		expect(median([4, 1, 3, 10])).toBe(3.5);
		expect(median([])).toBe(0);
	});
});

describe("S228 AC 1: one home per name, and the rewrite", () =>
{
	it("points each exported name at the module that declares it, not one that re-exports it", () =>
	{
		const root = workspace();
		expect(domainModules(root)).toEqual(["a", "b"]);
		expect(Object.fromEntries(exportHomes(root))).toEqual({
			A: "a",
			AType: "a",
			b: "b",
		});
	});

	it("refuses a name two modules declare, and one declared outside the package", () =>
	{
		expect(() => exportHomes(workspace({
			"packages/domain/src/c.ts": "export const A = 3;\n",
		}))).toThrow(/A is declared in both/);
		expect(() => exportHomes(workspace({
			"packages/domain/src/c.ts": "export { X } from \"../../other/x.js\";\n",
			"packages/other/x.ts": "export const X = 1;\n",
		}))).toThrow(/declared outside/);
	});

	it("splits a named import into one import per home, keeping type markers and renames", () =>
	{
		const text = `// lead\nimport { b, A as Alpha, type AType } from "${D}";\nimport type { AType as T } from "${D}";\nexport { b } from "${D}";\nexport type { AType } from "${D}";\nconst x = 1;\n`;
		expect(rewriteDomainImports(text, "f.ts", homes)).toBe(`// lead\nimport { A as Alpha, type AType } from "${D}/a";\nimport { b } from "${D}/b";\nimport type { AType as T } from "${D}/a";\nexport { b } from "${D}/b";\nexport type { AType } from "${D}/a";\nconst x = 1;\n`);
	});

	it("points an awaited dynamic import whose names share one home at that home", () =>
	{
		const text = `async function f() {\n\tconst { A, AType: T } = await import("${D}");\n}\n`;
		expect(rewriteDomainImports(text, "f.tsx", homes)).toBe(`async function f() {\n\tconst { A, AType: T } = await import("${D}/a");\n}\n`);
	});

	it("throws on any other use of the bare package, naming the file and line", () =>
	{
		for (const text of [
			`import * as d from "${D}";`,
			`import d from "${D}";`,
			`import "${D}";`,
			`export * from "${D}";`,
			`type T = import("${D}").AType;`,
			`const m = import("${D}");`,
			`async function f() { const { A, b } = await import("${D}"); }`,
			`import { Missing } from "${D}";`,
		])
		{
			expect(() => rewriteDomainImports(text, "f.ts", homes), text).toThrow(/f\.ts/);
		}
	});

	it("leaves a file that never names the package, or names only a subpath, as it was", () =>
	{
		const text = `import { A } from "${D}/a";\nimport { x } from "./x.js";\n`;
		expect(rewriteDomainImports(text, "f.ts", homes)).toBe(text);
		expect(rewriteDomainImports("const y = 1;\n", "f.ts", homes)).toBe("const y = 1;\n");
	});

	it("exports one subpath per module at its source, with no \".\"", () =>
	{
		const root = workspace({
			"packages/domain/src/v.tsx": "export const V = 1;\n",
		});
		expect(subpathExports(["a", "v"], root)).toEqual({
			"./a": {
				types: "./src/a.ts",
				import: "./src/a.ts",
			},
			"./v": {
				types: "./src/v.tsx",
				import: "./src/v.tsx",
			},
		});
	});
});

/** A stand-in `pnpm`: records each call, makes a copy's install look done, and answers Vitest with `files`' counts. */
function fakePnpm(files: (cwd: string) => number): { run: Run;
	calls: { args: string[];
		cwd: string }[] }
{
	const calls: { args: string[];
		cwd: string }[] = [];
	return {
		calls,
		run: (args, cwd) =>
		{
			calls.push({
				args,
				cwd,
			});
			if (args[0] === "install") mkdirSync(join(cwd, "node_modules", ".pnpm"), {
				recursive: true,
			});
			return args[0] === "exec" ? ` Test Files  ${files(cwd)} skipped (${files(cwd)})\n` : "";
		},
	};
}

describe("S228 AC 1: counting through S226's selection, in the tree and in a copy", () =>
{
	it("counts each module's functions and web related runs, with a test-name filter no test matches", () =>
	{
		const root = workspace();
		const { run, calls } = fakePnpm((cwd) => cwd.endsWith("functions") ? 7 : 3);
		const lines: string[] = [];
		expect(measureReach(root, ["packages/domain/src/a.ts"], run, (l) => lines.push(l))).toEqual([{
			module: "a.ts",
			functions: 7,
			web: 3,
			reach: 10,
		}]);
		expect(calls.map((c) => c.cwd)).toEqual([join(root, "functions"), join(root, "web")]);
		for (const c of calls)
		{
			expect(c.args.slice(0, 4)).toEqual(["exec", "vitest", "related", "--run"]);
			expect(c.args).toContain(NO_TEST);
			expect(c.args.at(-1)).toBe(join(root, "packages/domain/src/a.ts"));
		}
		expect(lines).toEqual([`${root}: a.ts functions 7 + web 3 = 10`]);
	});

	it("counts Vitest's own 'no test files' as 0, and refuses a run that printed no count", () =>
	{
		const root = workspace();
		expect(measureReach(root, ["packages/domain/src/a.ts"], () => "No test files found, exiting with code 0\n")[0]!.reach).toBe(0);
		expect(() => measureReach(root, ["packages/domain/src/a.ts"], () => "Error: Failed to resolve import\n")).toThrow(/@bt\/functions printed no test-file count for packages\/domain\/src\/a\.ts:\nError: Failed to resolve/);
	});

	it("makes a copy with its own install, subpath exports and rewritten imports, and writes nothing in the tree", () =>
	{
		const consumer = `import { A, b } from "${D}";\nexport const x = A + b();\n`;
		const root = workspace({
			"functions/src/x.ts": consumer,
			"web/src/y.js": "export const y = 1;\n",
			"packages/domain/src/inner.ts": `// a domain file is never rewritten, even naming the package\nexport const I = "${D}";\n`,
		});
		execFileSync("git", ["init", "-q"], {
			cwd: root,
		});
		const before = readFileSync(join(root, "packages/domain/package.json"), "utf8");
		const { run, calls } = fakePnpm(() => 0);
		const copy = makeCopy(root, run);
		made.push(copy);
		expect(calls).toEqual([{
			args: ["install", "--frozen-lockfile", "--offline", "--ignore-scripts"],
			cwd: copy,
		}]);
		expect(readFileSync(join(copy, "functions/src/x.ts"), "utf8")).toBe(`import { A } from "${D}/a";\nimport { b } from "${D}/b";\nexport const x = A + b();\n`);
		expect(readFileSync(join(copy, "web/src/y.js"), "utf8")).toBe("export const y = 1;\n");
		expect(Object.keys(JSON.parse(readFileSync(join(copy, "packages/domain/package.json"), "utf8")).exports)).toEqual(["./a", "./b", "./inner"]);
		expect(readFileSync(join(root, "functions/src/x.ts"), "utf8")).toBe(consumer);
		expect(readFileSync(join(root, "packages/domain/package.json"), "utf8")).toBe(before);
	});

	it("throws when the copy's install leaves no workspace, and removes the copy", () =>
	{
		const root = workspace();
		execFileSync("git", ["init", "-q"], {
			cwd: root,
		});
		const copies: string[] = [];
		const run: Run = (args, cwd) =>
		{
			copies.push(cwd);
			made.push(cwd);
			return "ERR_PNPM_NO_OFFLINE_TARBALL";
		};
		expect(() => makeCopy(root, run)).toThrow(/install failed:\nERR_PNPM_NO_OFFLINE_TARBALL/);
		// The half-made copy is removed with the error.
		expect(copies.length).toBe(1);
		expect(existsSync(copies[0]!)).toBe(false);
	});

	it("measure prints the sample, each tree's counts and medians, and removes the copy unless kept", () =>
	{
		const root = workspace();
		const git = (...args: string[]) => execFileSync("git", args, {
			cwd: root,
			encoding: "utf8",
		}).trim();
		git("init", "-q", "-b", "main");
		git("add", "-A");
		git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", "all");
		const { run, calls } = fakePnpm((cwd) => cwd.startsWith(root) ? 4 : 1);
		const out: string[] = [];
		expect(main(["measure", "--copy", "--here", "--ref", "HEAD", "--count", "5"], root, run, (l) => out.push(l), () => undefined)).toBe(0);
		const result = JSON.parse(out[0]!) as Record<string, unknown>;
		expect(result.commits).toEqual([git("rev-parse", "HEAD")]);
		expect(result.modules).toEqual(["packages/domain/src/a.ts", "packages/domain/src/b.ts"]);
		expect(result.medianHere).toBe(8);
		expect(result.medianCopy).toBe(2);
		const copy = calls.find((c) => c.args[0] === "install")!.cwd;
		expect(existsSync(copy)).toBe(false);
		out.length = 0;
		expect(main(["measure", "--ref", "HEAD"], root, run, (l) => out.push(l), () => undefined)).toBe(0);
		expect(Object.keys(JSON.parse(out[0]!) as object)).toEqual(["ref", "commits", "modules", "here", "medianHere"]);
	});

	it("measure refuses an unknown command or a bad count", () =>
	{
		expect(main(["count"], "/nowhere")).toBe(2);
		expect(main(["measure", "--count", "0"], "/nowhere")).toBe(2);
	});
});
