/**
 * How many `functions` and `web` test files one domain module's change reaches (S228 AC 1 and AC 6): measured in the
 * tree as it is (`--here`) and in a temporary copy converted to import domain by subpath (`--copy`). Run on the tree
 * before S228's conversion, the copy predicted what importing by subpath (`@bt/domain/<module>`) would narrow (AC 1);
 * on a converted tree, where no file imports the bare package, the copy rewrites nothing and counts what `--here`
 * counts, so `--here` alone gives the counts after a conversion (AC 6).
 *
 * What it rewrites, and where: `measure --copy` copies the working tree's files (tracked and untracked, not ignored)
 * into a new temporary folder, installs that copy's own workspace there (`pnpm install --frozen-lockfile --offline
 * --ignore-scripts`, so Vitest resolves the copy's packages, never this tree's), gives the copy's
 * `packages/domain/package.json` one subpath export per domain module in place of its `exports`, and rewrites every
 * import of the bare package outside `packages/domain/` to the subpaths of the modules that declare each imported name
 * ({@link exportHomes}, {@link rewriteDomainImports}). It writes only into the copy: the working tree is left as it
 * was, and the copy is deleted afterwards unless `--keep` is given.
 *
 * What it counts: the modules are every non-test domain module other than `index.ts` that the last 30 non-merge
 * commits on `origin/stage` touching `packages/domain/src/` changed and that still exists ({@link sampleModules});
 * the barrel is left out because those commits touch it only to add an export, and nothing in BT imports it in the
 * copy (or, since S228, in the tree: it is kept only for the private Savant package).
 * For each module, the runs S226's shared selection makes for that one path ({@link selectTests} with
 * {@link readWorkspace}, then {@link testCommand}), the `@bt/functions` and `@bt/web` related runs only, are counted
 * as Vitest reports them ({@link countTestFiles}). Each run is given a test-name filter no test matches, so Vitest
 * picks the same files from its import graph and reports them skipped without running a test body; the count is the
 * one a full run reports, in a fraction of the time. A module's reach is its two counts summed.
 */
import { spawnSync } from "node:child_process";
import {
	cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import {
	basename, dirname, join,
} from "node:path";
import ts from "typescript";
import { isRunDirectly } from "./run-directly.ts";
import {
	readWorkspace, selectTests, testCommand,
} from "./test-selection.ts";
import { countTestFiles } from "./verify-shadow.ts";

/** The bare package name every consumer imported before S228; a subpath is `${DOMAIN}/<module>`. */
export const DOMAIN = "@bt/domain";

/** The domain package's source folder, as a repository path. */
export const DOMAIN_SRC = "packages/domain/src";

/** The units whose test files a module's reach counts. */
export const COUNTED_UNITS = ["@bt/functions", "@bt/web"];

/** A test-name filter no test matches: Vitest still picks the related files and reports them skipped. */
export const NO_TEST = "^S228 reach count: no test has this name$";

/** The sampled commits (full shas, newest first) and the modules they changed (repository paths, sorted). */
export interface Sample
{
	commits: string[];
	modules: string[];
}

/** Whether `path` (a repository path) is a domain module the measurement counts: source, not a test, not the barrel. */
export function isCountedModule(path: string): boolean
{
	return path.startsWith(`${DOMAIN_SRC}/`) && /\.tsx?$/.test(path) && !/\.test\.tsx?$/.test(path) && basename(path) !== "index.ts";
}

/**
 * The last `count` non-merge commits on `ref` that touched `packages/domain/src/`, and the counted modules
 * ({@link isCountedModule}) they changed that still exist under `root`. Merge commits are left out: on `stage` each
 * repeats a pull request's own commits, which are already in the list.
 */
export function sampleModules(root: string, ref: string, count: number): Sample
{
	const git = (args: string[]) => spawnSync("git", args, {
		cwd: root,
		encoding: "utf8",
	}).stdout;
	const commits = git(["log", ref, "--no-merges", "-n", String(count), "--format=%H", "--", `${DOMAIN_SRC}/`]).split("\n").filter(Boolean);
	const modules = new Set<string>();
	for (const c of commits)
	{
		for (const f of git(["diff-tree", "--root", "--no-commit-id", "--name-only", "-r", c, "--", `${DOMAIN_SRC}/`]).split("\n"))
		{
			if (isCountedModule(f) && existsSync(join(root, f))) modules.add(f);
		}
	}
	return {
		commits,
		modules: [...modules].sort(),
	};
}

/** The domain modules under `root`, by name without extension (`plays`), every non-test source file but the barrel. */
export function domainModules(root: string): string[]
{
	return readdirSync(join(root, DOMAIN_SRC)).filter((f) => isCountedModule(`${DOMAIN_SRC}/${f}`)).map((f) => f.replace(/\.tsx?$/, "")).sort();
}

/**
 * Each name a domain module exports, mapped to the module that declares it (its one home, ADR-025): a name a module
 * only re-exports from another belongs to the module that declares it. Throws when two modules declare one name, or
 * a module re-exports a name declared outside the package, since an import of it could then not be pointed at one
 * domain subpath.
 */
export function exportHomes(root: string): Map<string, string>
{
	const files = domainModules(root).map((m) => join(root, DOMAIN_SRC, existsSync(join(root, DOMAIN_SRC, `${m}.ts`)) ? `${m}.ts` : `${m}.tsx`));
	const program = ts.createProgram(files, {
		module: ts.ModuleKind.ESNext,
		moduleResolution: ts.ModuleResolutionKind.Bundler,
		target: ts.ScriptTarget.ES2022,
		noEmit: true,
		skipLibCheck: true,
	});
	const checker = program.getTypeChecker();
	const homes = new Map<string, string>();
	for (const file of files)
	{
		const source = program.getSourceFile(file);
		const symbol = source && checker.getSymbolAtLocation(source);
		if (!symbol) continue;
		for (const exported of checker.getExportsOfModule(symbol))
		{
			const target = exported.flags & ts.SymbolFlags.Alias ? checker.getAliasedSymbol(exported) : exported;
			const declared = target.declarations?.[0]?.getSourceFile().fileName ?? file;
			if (dirname(declared) !== dirname(file)) throw new Error(`${exported.name} is declared outside ${DOMAIN_SRC} (${declared})`);
			const home = basename(declared).replace(/\.tsx?$/, "");
			const had = homes.get(exported.name);
			if (had !== undefined && had !== home) throw new Error(`${exported.name} is declared in both ${had} and ${home}`);
			homes.set(exported.name, home);
		}
	}
	return homes;
}

/** One imported or exported name: what the domain calls it, what the file calls it, and whether it is type-only. */
interface Name
{
	imported: string;
	local: string;
	typeOnly: boolean;
}

/** `{ a, b as c, type D }`, one subpath's names in a statement. */
function braces(names: Name[]): string
{
	return `{ ${names.map((n) => `${n.typeOnly ? "type " : ""}${n.imported === n.local ? n.local : `${n.imported} as ${n.local}`}`).join(", ")} }`;
}

/** The home of `name`, or a thrown error naming the file (a name no domain module exports can't be pointed anywhere). */
function homeOf(homes: Map<string, string>, name: string, file: string): string
{
	const home = homes.get(name);
	if (!home) throw new Error(`${file}: ${name} is not exported by any domain module`);
	return home;
}

/** One statement per home, in home order, each `<keyword> [type ]{ … } from "<DOMAIN>/<home>";`. */
function split(keyword: "import" | "export", wholeType: boolean, names: Name[], homes: Map<string, string>, file: string): string
{
	const byHome = new Map<string, Name[]>();
	for (const n of names)
	{
		const home = homeOf(homes, n.imported, file);
		byHome.set(home, [...byHome.get(home) ?? [], n]);
	}
	return [...byHome.keys()].sort().map((home) => `${keyword} ${wholeType ? "type " : ""}${braces(byHome.get(home)!)} from "${DOMAIN}/${home}";`).join("\n");
}

/**
 * `text` (the source of `file`) with every import of the bare domain package rewritten to subpaths: a named import or
 * re-export becomes one statement per home module, keeping `type` markers and renames; an `await import()` of the
 * bare package destructured into names that share one home gets that home's subpath. Anything else that names the
 * bare package (a default, namespace or side-effect import, `export *`, an import type, a dynamic import whose names
 * span homes) throws, naming the file, so nothing is left pointing at the barrel unnoticed. Unchanged text comes back
 * as it was.
 */
export function rewriteDomainImports(text: string, file: string, homes: Map<string, string>): string
{
	if (!text.includes(DOMAIN)) return text;
	const source = ts.createSourceFile(file, text, ts.ScriptTarget.Latest, true, file.endsWith("x") ? ts.ScriptKind.TSX : ts.ScriptKind.TS);
	const edits: { start: number;
		end: number;
		text: string }[] = [];
	const isBare = (node: ts.Node | undefined): node is ts.StringLiteral => !!node && ts.isStringLiteral(node) && node.text === DOMAIN;
	const unsupported = (node: ts.Node) => new Error(`${file}:${source.getLineAndCharacterOfPosition(node.getStart()).line + 1}: unsupported use of ${DOMAIN}: ${node.getText().slice(0, 80)}`);
	const visit = (node: ts.Node): void =>
	{
		if (ts.isImportDeclaration(node) && isBare(node.moduleSpecifier))
		{
			const clause = node.importClause;
			if (!clause || clause.name || !clause.namedBindings || !ts.isNamedImports(clause.namedBindings)) throw unsupported(node);
			const names = clause.namedBindings.elements.map((e): Name => ({
				imported: (e.propertyName ?? e.name).text,
				local: e.name.text,
				typeOnly: e.isTypeOnly,
			}));
			edits.push({
				start: node.getStart(),
				end: node.end,
				text: split("import", clause.isTypeOnly, names, homes, file),
			});
			return;
		}
		if (ts.isExportDeclaration(node) && isBare(node.moduleSpecifier))
		{
			if (!node.exportClause || !ts.isNamedExports(node.exportClause)) throw unsupported(node);
			const names = node.exportClause.elements.map((e): Name => ({
				imported: (e.propertyName ?? e.name).text,
				local: e.name.text,
				typeOnly: e.isTypeOnly,
			}));
			edits.push({
				start: node.getStart(),
				end: node.end,
				text: split("export", node.isTypeOnly, names, homes, file),
			});
			return;
		}
		if (ts.isImportTypeNode(node) && ts.isLiteralTypeNode(node.argument) && isBare(node.argument.literal)) throw unsupported(node);
		if (ts.isCallExpression(node) && node.expression.kind === ts.SyntaxKind.ImportKeyword && isBare(node.arguments[0]))
		{
			const awaited = node.parent;
			const declaration = awaited && ts.isAwaitExpression(awaited) ? awaited.parent : undefined;
			if (!declaration || !ts.isVariableDeclaration(declaration) || !ts.isObjectBindingPattern(declaration.name)) throw unsupported(node);
			const wanted = declaration.name.elements.map((e) => (e.propertyName ?? e.name).getText());
			const found = [...new Set(wanted.map((n) => homeOf(homes, n, file)))];
			if (found.length !== 1) throw unsupported(node);
			const literal = node.arguments[0]!;
			edits.push({
				start: literal.getStart(),
				end: literal.end,
				text: `"${DOMAIN}/${found[0]}"`,
			});
			return;
		}
		ts.forEachChild(node, visit);
	};
	visit(source);
	return edits.sort((a, b) => b.start - a.start).reduce((out, e) => out.slice(0, e.start) + e.text + out.slice(e.end), text);
}

/** The domain package manifest's `exports` with one subpath per module (`./<m>` → its source) and no `"."`. */
export function subpathExports(modules: string[], root: string): Record<string, { types: string;
	import: string }>
{
	return Object.fromEntries(modules.map((m) =>
	{
		const src = existsSync(join(root, DOMAIN_SRC, `${m}.ts`)) ? `./src/${m}.ts` : `./src/${m}.tsx`;
		return [`./${m}`, {
			types: src,
			import: src,
		}];
	}));
}

/** The middle value of `xs` (the mean of the middle two for an even count), or 0 for none. */
export function median(xs: number[]): number
{
	const s = [...xs].sort((a, b) => a - b);
	const h = s.length >> 1;
	if (s.length === 0) return 0;
	return s.length % 2 ? s[h]! : (s[h - 1]! + s[h]!) / 2;
}

/** One module's counted test files: `functions`, `web`, and their sum. */
export interface Reach
{
	module: string;
	functions: number;
	web: number;
	reach: number;
}

/** Where a line of output goes. */
export type Log = (line: string) => void;

/** Runs `pnpm <args>` in `cwd` and returns its combined output; the measurement's one process boundary. */
export type Run = (args: string[], cwd: string) => string;

const realRun: Run = (args, cwd) =>
{
	const r = spawnSync("pnpm", args, {
		cwd,
		encoding: "utf8",
		maxBuffer: 64 * 1024 * 1024,
	});
	return `${r.stdout ?? ""}${r.stderr ?? ""}`;
};

/**
 * The reach of each of `modules` (repository paths) in the tree at `tree` (see the module comment): S226's selection
 * for the one path, its `@bt/functions` and `@bt/web` related runs, each counted from Vitest's summary.
 */
export function measureReach(tree: string, modules: string[], run: Run = realRun, log: Log = () => undefined): Reach[]
{
	// Vitest places files in its graph by real path, so the related paths are given through the tree's real path.
	const root = realpathSync(tree);
	const { units, turbo } = readWorkspace(root);
	return modules.map((module) =>
	{
		const counts: Record<string, number> = {};
		for (const t of selectTests([module], units, turbo).filter((t) => t.mode === "related" && COUNTED_UNITS.includes(t.unit.name)))
		{
			const c = testCommand(t, root, ["--reporter=dot", "-t", NO_TEST]);
			const output = run(["exec", ...c.args], c.cwd);
			// A run that failed before its summary (a module Vitest could not resolve) would read as 0 and pull the
			// median down without any narrowing, so only a summary or Vitest's own "no test files" counts.
			if (!/Test Files\s/.test(output) && !/No test files found/.test(output)) throw new Error(`${root}: ${t.unit.name} printed no test-file count for ${module}:\n${output.slice(-2000)}`);
			counts[t.unit.name] = countTestFiles(output);
		}
		const r = {
			module: basename(module),
			functions: counts["@bt/functions"] ?? 0,
			web: counts["@bt/web"] ?? 0,
			reach: (counts["@bt/functions"] ?? 0) + (counts["@bt/web"] ?? 0),
		};
		log(`${root}: ${r.module} functions ${r.functions} + web ${r.web} = ${r.reach}`);
		return r;
	});
}

/** The files to copy: the working tree's tracked and untracked files git doesn't ignore, as they are now. */
function treeFiles(root: string): string[]
{
	return spawnSync("git", ["ls-files", "-z", "--cached", "--others", "--exclude-standard"], {
		cwd: root,
		encoding: "utf8",
	}).stdout.split("\0").filter((f) => f && existsSync(join(root, f)));
}

/**
 * Makes the converted copy of `root` in a new temporary folder and returns its path: the files ({@link treeFiles}),
 * its own installed workspace, the subpath exports and the rewritten imports. Throws when the install fails or an import
 * can't be rewritten ({@link rewriteDomainImports}). Writes nothing under `root`.
 */
export function makeCopy(root: string, run: Run = realRun, log: Log = () => undefined): string
{
	// Its real path: Vitest places files in its graph by real path, so a related path through a symlinked temporary
	// folder (macOS's /var → /private/var) matches nothing and reads as 0.
	const copy = realpathSync(mkdtempSync(join(tmpdir(), "domain-reach-")));
	// A copy that fails halfway (an install that can't run offline, an import the rewrite refuses) is removed, so
	// only a finished copy is ever left behind (and only by `--keep`).
	try
	{
		const files = treeFiles(root);
		for (const f of files)
		{
			mkdirSync(dirname(join(copy, f)), {
				recursive: true,
			});
			cpSync(join(root, f), join(copy, f), {
				verbatimSymlinks: true,
			});
		}
		log(`copy: ${copy}`);
		const install = run(["install", "--frozen-lockfile", "--offline", "--ignore-scripts"], copy);
		if (!existsSync(join(copy, "node_modules", ".pnpm"))) throw new Error(`the copy's install failed:\n${install}`);
		const homes = exportHomes(copy);
		const manifest = join(copy, "packages/domain/package.json");
		const pkg = JSON.parse(readFileSync(manifest, "utf8")) as { exports: unknown };
		pkg.exports = subpathExports(domainModules(copy), copy);
		writeFileSync(manifest, `${JSON.stringify(pkg, null, "\t")}\n`);
		let rewritten = 0;
		// The copy has no git directory, so the files to rewrite are the ones copied, not a listing of the copy.
		for (const f of files)
		{
			if (f.startsWith("packages/domain/") || !/\.(ts|tsx|js|mjs)$/.test(f)) continue;
			const before = readFileSync(join(copy, f), "utf8");
			const after = rewriteDomainImports(before, f, homes);
			if (after === before) continue;
			writeFileSync(join(copy, f), after);
			rewritten++;
		}
		log(`copy: ${rewritten} files rewritten`);
		return copy;
	}
	catch (e)
	{
		rmSync(copy, {
			recursive: true,
			force: true,
		});
		throw e;
	}
}

/** The arguments `measure` takes: where to count (here, a converted copy, or both), the sample, and the output. */
interface Options
{
	here: boolean;
	copy: boolean;
	keep: boolean;
	ref: string;
	count: number;
}

function parse(argv: string[]): Options | undefined
{
	const at = (flag: string) => argv.indexOf(flag);
	const value = (flag: string) => at(flag) === -1 ? undefined : argv[at(flag) + 1];
	const count = Number(value("--count") ?? 30);
	if (!Number.isInteger(count) || count <= 0) return undefined;
	const here = argv.includes("--here");
	const copy = argv.includes("--copy");
	return {
		here: here || !copy,
		copy,
		keep: argv.includes("--keep"),
		ref: value("--ref") ?? "origin/stage",
		count,
	};
}

/**
 * `measure [--here] [--copy [--keep]] [--ref <ref>] [--count <n>]`: samples the modules, counts their reach in this
 * tree (`--here`, the default) and in a converted copy (`--copy`), and prints one JSON object: the commits, each
 * module's counts per tree and each tree's median.
 */
export function main(argv: string[], root: string = process.cwd(), run: Run = realRun, out: Log = console.log, log: Log = console.error): number
{
	const [command, ...rest] = argv;
	const o = command === "measure" ? parse(rest) : undefined;
	if (!o)
	{
		console.error("usage: domain-reach.ts measure [--here] [--copy [--keep]] [--ref <ref>] [--count <n>]");
		return 2;
	}
	const sample = sampleModules(root, o.ref, o.count);
	const result: Record<string, unknown> = {
		ref: o.ref,
		commits: sample.commits,
		modules: sample.modules,
	};
	if (o.here)
	{
		const here = measureReach(root, sample.modules, run, log);
		result.here = here;
		result.medianHere = median(here.map((r) => r.reach));
	}
	if (o.copy)
	{
		const dir = makeCopy(root, run, log);
		try
		{
			const copy = measureReach(dir, sample.modules, run, log);
			result.copy = copy;
			result.medianCopy = median(copy.map((r) => r.reach));
		}
		finally
		{
			if (!o.keep) rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
	}
	out(JSON.stringify(result, null, "\t"));
	return 0;
}

if (isRunDirectly(import.meta.url))
{
	process.exit(main(process.argv.slice(2)));
}
