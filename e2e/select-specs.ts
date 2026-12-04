/**
 * Which browser specs a pull request's change can affect, and whether it reaches the
 * `functions` package's tests (S152; owner, 2026-11-19: "The point would be to only build the
 * stuff that changes", and of the browser jobs: "Yes, scope them too").
 *
 * One rule decides both: a changed file under a workspace package's directory reaches that
 * package and every package that depends on it (through the `@bt/*` dependencies in each
 * `package.json`); a path on the short list no browser run reads reaches nothing; any other path
 * (the lockfile, `scripts/`, `e2e/`, `fixtures/`, `compose.yaml`, …) reaches every package, since
 * it may change how anything builds or runs. CI's `changes` job asks `reachesFunctions` whether to
 * run the functions tests in shards; the `flows` job asks `selectSpecs` which spec files to run.
 * Pushes to `stage` and `main` never ask: they run everything.
 *
 * A spec declares its direct targets on a line `// @bt-targets: web, functions`. It names `web`
 * alone only when it answers every API request itself (it routes all of `**\/api/**`), so a
 * request it forgot to mock fails instead of quietly reaching `functions`. A spec with no
 * declaration, or naming a target this file doesn't know, is selected whenever anything is.
 *
 * It also decides what one `pnpm design:capture <ID>` run selects and may write (S309): the one spec
 * `resolveDesignCapture` names, and the one story folder `captureStory` allows (see each).
 *
 * Pure apart from `readGraph` and the CLI, which read the tree and `git diff` (and start Playwright
 * for a capture). Runs under Node's own type stripping (`node e2e/select-specs.ts …`), so it imports
 * only Node built-ins; `e2e/design/helpers.ts` imports `captureStory` from it, which runs nothing.
 */
import { execFileSync, spawnSync } from "node:child_process";
import { readFileSync, readdirSync } from "node:fs";
import { basename, join } from "node:path";

/** One workspace package: its name, its directory (relative to the repo root) and its `@bt/*` dependencies. */
export interface WorkspacePackage
{
	name: string;
	dir: string;
	deps: string[];
}

/** A spec file (relative to `e2e/`) and the targets it declares, or `null` for none. */
export interface Spec
{
	file: string;
	targets: string[] | null;
}

/**
 * The app's package directories, which browser specs exercise (`pnpm-workspace.yaml` also lists the tooling units
 * scripts/backlog-vault, scripts/laws, tools and e2e, ADR-030, which no spec runs).
 */
const WORKSPACE_DIRS = ["packages/*", "functions", "web"];

/** A spec target names a package by its directory's last segment (`web`, `functions`). */
const TARGET_DIRS: Record<string, string> = {
	web: "web",
	functions: "functions",
};

/** Reads each workspace package's name and `@bt/*` dependencies from its `package.json`. */
export function readGraph(root: string): WorkspacePackage[]
{
	const dirs = WORKSPACE_DIRS.flatMap((d) => d.endsWith("/*")
		? readdirSync(join(root, d.slice(0, -2)), {
			withFileTypes: true,
		}).filter((e) => e.isDirectory()).map((e) => `${d.slice(0, -2)}/${e.name}`)
		: [d]);
	return dirs.flatMap((dir) =>
	{
		let pkg: { name?: string;
			dependencies?: Record<string, string>;
			devDependencies?: Record<string, string> };
		try
		{
			pkg = JSON.parse(readFileSync(join(root, dir, "package.json"), "utf8")) as typeof pkg;
		}
		catch
		{
			return [];
		}
		const deps = Object.keys({
			...pkg.dependencies,
			...pkg.devDependencies,
		}).filter((d) => d.startsWith("@bt/"));
		return [{
			name: pkg.name ?? dir,
			dir,
			deps,
		}];
	});
}

/**
 * Whether no browser run (and no package's build or tests) reads this path: `docs/v3/` except
 * the designs and design captures `e2e/design/helpers.ts` reads, `.claude/`, and Markdown
 * anywhere outside those two folders.
 */
export function isUnreadPath(path: string): boolean
{
	if (path.startsWith("docs/v3/visual/") || path.startsWith("docs/v3/design-checks/")) return false;
	return path.startsWith("docs/v3/") || path.startsWith(".claude/") || path.endsWith(".md");
}

/** The directories of the packages a change reaches (see the file comment for the rule). */
export function reachedPackages(changed: string[], graph: WorkspacePackage[]): Set<string>
{
	const reached = new Set<string>();
	const reach = (dir: string): void =>
	{
		if (reached.has(dir)) return;
		reached.add(dir);
		const name = graph.find((p) => p.dir === dir)?.name;
		for (const p of graph) if (name && p.deps.includes(name)) reach(p.dir);
	};
	for (const path of changed)
	{
		const owner = graph.find((p) => path.startsWith(`${p.dir}/`));
		if (owner) reach(owner.dir);
		else if (!isUnreadPath(path)) for (const p of graph) reach(p.dir);
	}
	return reached;
}

/** Whether a change reaches the `functions` package, so CI runs its tests in shards (S152 AC 4). */
export function reachesFunctions(changed: string[], graph: WorkspacePackage[]): boolean
{
	return reachedPackages(changed, graph).has("functions");
}

/** The targets a spec's source declares on its `// @bt-targets:` line, or `null` without one (or with a blank one). */
export function specTargets(source: string): string[] | null
{
	const line = /^\/\/ @bt-targets:(.*)$/m.exec(source);
	const targets = line ? line[1]!.split(",").map((t) => t.trim()).filter(Boolean) : [];
	// A blank declaration names nothing, so it counts as none and runs whenever anything does.
	return targets.length > 0 ? targets : null;
}

/** The specs a change selects: each one with a reached target, plus undeclared ones whenever anything is reached. */
export function selectSpecs(changed: string[], specs: Spec[], graph: WorkspacePackage[]): string[]
{
	const reached = reachedPackages(changed, graph);
	if (reached.size === 0) return [];
	return specs.filter((s) => s.targets === null
		|| s.targets.some((t) => !Object.hasOwn(TARGET_DIRS, t) || reached.has(TARGET_DIRS[t]!)))
		.map((s) => s.file);
}

/**
 * The flows job's spec pool, relative to `e2e/`: `flows/` plus the harness spec, as `pnpm e2e`
 * runs. The design-capture specs have no CI job (owner, 2026-11-20: "We don't need to do this in
 * CI; it can be something we run manually.").
 */
export function flowSpecs(root: string): string[]
{
	const flows = readdirSync(join(root, "e2e", "flows")).filter((f) => f.endsWith(".spec.ts")).map((f) => `flows/${f}`).sort();
	return [...flows, "design/harness.spec.ts"];
}

/**
 * The environment variable that names a capture run's story: `pnpm design:capture` sets it for Playwright, and
 * `capture` in `e2e/design/helpers.ts` hands it to `captureStory`.
 */
export const DESIGN_STORY_ENV = "BT_DESIGN_STORY";

/** One `pnpm design:capture` run: its story, and the arguments after `playwright test` that run that story's spec alone. */
export interface DesignCapture
{
	story: string;
	playwrightArgs: string[];
}

/** A story ID as the command takes it: `S` and digits, any case. */
const STORY_ARG = /^s\d+$/i;
/** A design spec's path as the command takes it, from the checkout's root (`./` allowed). */
const DESIGN_SPEC_ARG = /^(?:\.\/)?e2e\/design\/(s\d+)\.spec\.ts$/i;

/**
 * What `pnpm design:capture <ID>` runs (S309 AC 1, AC 2): exactly `e2e/design/<ID>.spec.ts`, given `<ID>` (`S` and
 * digits, any case) or that path, wherever the checkout is. `designSpecs` are the spec files in `e2e/design/` (file
 * names, `S10.spec.ts`). Every other argument starting with `-` goes to Playwright after the spec.
 *
 * Playwright reads each bare argument as a pattern on every spec's full path, so `S10` alone matched `S106.spec.ts` and,
 * in a worktree at `.claude/worktrees/S204/`, every spec there (S204's run rewrote 113 other stories' captures). So
 * the spec goes to Playwright as one regular expression anchored to the end of the path, `/\/e2e\/design\/S10\.spec\.ts$/`
 * (Playwright reads an argument written `/…/` as that expression), and no other bare argument reaches it: Playwright ORs
 * its file patterns, so one more would widen the run again. That is why an option's value must be joined to it
 * (`--project=mobile`, `--grep=recap`): a value standing alone reads as a second spec and is refused.
 *
 * Returns an `error` (and nothing runs) for no ID, more than one ID or spec, an argument that is neither, or an ID
 * whose spec doesn't exist, each saying which.
 */
export function resolveDesignCapture(args: string[], designSpecs: string[]): DesignCapture | { error: string }
{
	const options = args.filter((a) => a.startsWith("-") && a !== "--");
	const named = args.filter((a) => !a.startsWith("-"));
	const stray = named.find((a) => !STORY_ARG.test(a) && !DESIGN_SPEC_ARG.test(a));
	const story = named.length === 1 && stray === undefined ? `S${(DESIGN_SPEC_ARG.exec(named[0]!)?.[1] ?? named[0]!).slice(1)}` : "";
	let error = "";
	if (named.length === 0) error = "no story ID: run pnpm design:capture <ID> (S and digits) or pnpm design:capture e2e/design/<ID>.spec.ts";
	else if (stray !== undefined) error = `${stray} is neither a story ID nor e2e/design/<ID>.spec.ts (give a Playwright option its value as --option=value)`;
	else if (named.length > 1) error = `more than one story ID or spec (${named.join(", ")}): a capture run takes exactly one`;
	else if (!designSpecs.includes(`${story}.spec.ts`)) error = `e2e/design/${story}.spec.ts does not exist`;
	if (error)
	{
		return {
			error,
		};
	}
	return {
		story,
		playwrightArgs: ["--config", "e2e/playwright.config.ts", `/\\/e2e\\/design\\/${story}\\.spec\\.ts$/`, ...options],
	};
}

/**
 * The one folder a capture may write (S309 AC 3): `docs/v3/design-checks/<runStory>/`, relative to the checkout, for a
 * test whose spec is that story's. `spec` is the spec that loaded the test (the root of its title path, which is the
 * spec file even when a shared module such as `shell-frames.ts` registered the test); `runStory` is the run's story,
 * which `pnpm design:capture` sets in {@link DESIGN_STORY_ENV}. Throws, so the caller writes nothing, for a spec that
 * isn't `<story ID>.spec.ts`, a run that names no story (Playwright started some other way) or a spec of any other
 * story: whatever a run selects, it never rewrites captures another story's design match was judged on.
 */
export function captureStory(spec: string, runStory: string | undefined): string
{
	const story = basename(spec).replace(/\.spec\.ts$/, "");
	if (!/^S\d+$/.test(story)) throw new Error(`design captures run from e2e/design/<story ID>.spec.ts, not ${story}`);
	if (!runStory) throw new Error(`this capture run names no story (${DESIGN_STORY_ENV}): take captures with pnpm design:capture <ID>`);
	if (story !== runStory) throw new Error(`${story}'s test ran in ${runStory}'s capture run, which writes only docs/v3/design-checks/${runStory}/`);
	return `docs/v3/design-checks/${story}`;
}

/**
 * The files a pull request changes, `git diff --no-renames --name-only <base>...<head>`, read as
 * `scripts/ci-changes.sh` reads them: paths unquoted, and no rename detection, so a file moved out
 * of a package (to `docs/`, say) still lists its old path and reaches that package. Throws when git
 * can't diff, so CI's step fails instead of selecting nothing.
 */
export function changedFiles(root: string, base: string, head: string): string[]
{
	return execFileSync("git", ["-c", "core.quotepath=false", "diff", "--no-renames", "--name-only", `${base}...${head}`], {
		cwd: root,
	}).toString().split("\n").filter(Boolean);
}

/**
 * `node e2e/select-specs.ts specs flows <base> <head>` prints the selected spec files
 * (relative to `e2e/`, space-separated, nothing when none); `… functions <base> <head>` prints
 * `true` or `false`; `… capture <ID> [playwright options…]` (`pnpm design:capture`, which sets
 * `BT_DESIGN_CAPTURE=1`) runs `playwright test` on that story's one spec from the checkout's root,
 * with the story in {@link DESIGN_STORY_ENV}, and exits as Playwright does, or exits 2 having run
 * nothing when `resolveDesignCapture` refuses. `playwright` is found on the PATH `pnpm` gives a script.
 */
function main(argv: string[]): void
{
	const root = join(import.meta.dirname, "..");
	const [command, ...rest] = argv;
	if (command === "specs" && rest[0] === "flows" && rest.length === 3)
	{
		const specs = flowSpecs(root).map((file) => ({
			file,
			targets: specTargets(readFileSync(join(root, "e2e", file), "utf8")),
		}));
		process.stdout.write(`${selectSpecs(changedFiles(root, rest[1]!, rest[2]!), specs, readGraph(root)).join(" ")}\n`);
	}
	else if (command === "functions" && rest.length === 2)
	{
		process.stdout.write(`${reachesFunctions(changedFiles(root, rest[0]!, rest[1]!), readGraph(root))}\n`);
	}
	else if (command === "capture")
	{
		const run = resolveDesignCapture(rest, readdirSync(join(root, "e2e", "design")).filter((f) => f.endsWith(".spec.ts")));
		if ("error" in run)
		{
			process.stderr.write(`design:capture: ${run.error}; nothing ran\n`);
			process.exitCode = 2;
			return;
		}
		const playwright = spawnSync("playwright", ["test", ...run.playwrightArgs], {
			cwd: root,
			stdio: "inherit",
			env: {
				...process.env,
				[DESIGN_STORY_ENV]: run.story,
			},
		});
		if (playwright.error) process.stderr.write(`design:capture: could not start playwright: ${playwright.error.message}\n`);
		process.exitCode = playwright.status ?? 1;
	}
	else
	{
		process.stderr.write("usage: node e2e/select-specs.ts specs flows <base> <head> | functions <base> <head> | capture <ID> [playwright options…]\n");
		process.exitCode = 2;
	}
}

// `import.meta.main` (Node 24), not a comparison of the typed script path (`argv[1]`) with this file's: Node
// leaves argv[1] as typed but resolves the module's own path through symlinks, so started through a
// linked folder (every macOS temp path is one) that comparison was false, `main` never ran, and an
// empty answer read as "no browser specs to run" (S169, issue #315).
if (import.meta.main) main(process.argv.slice(2));
