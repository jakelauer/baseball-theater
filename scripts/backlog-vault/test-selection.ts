/**
 * Which tests a change reaches (S226 AC 1, ADR-025): the one selection the commit hook (pre-commit-tests.ts, on its
 * staged files) and the precise gate (verify-shadow.ts, on the files that differ from the merge base with `stage`)
 * both call, so the trial measures exactly what the hook already trusts.
 *
 * "Reaches" is Vitest's own import graph, not a separate build system. Workspace packages export their TypeScript
 * source (`"import": "./src/index.ts"`; `@bt/domain` one subpath per module, `"./*"` → `./src/*.ts`, since S228), so
 * `vitest related` in a unit follows imports across unit boundaries: a change to a `packages/domain` module reaches
 * the `functions` and `web` tests that import that module, and a change to a `web` component runs only the `web`
 * tests that import it.
 *
 * The units and their dependents are read once, from the workspace itself (verify-plan.ts {@link readUnits}:
 * pnpm-workspace.yaml and each unit's manifest), so a unit added later is selected like any other. For a file:
 * - in a unit: that unit and every unit depending on it, transitively, run the related tests of each changed file
 *   Vitest can place in its graph ({@link GRAPH_FILE}); a change to the unit's own package.json or Vitest config runs
 *   that unit's whole suite instead (its dependents run nothing for it);
 * - a root file that changes how any test resolves or runs ({@link RUN_EVERYTHING}): every unit's whole suite;
 * - under `fixtures/`: files read from disk, not imported, are invisible to the graph, so the whole suite of
 *   {@link FIXTURE_READER} runs (as the hook always did; the other units whose tests read fixtures are left to the
 *   full gate and CI, the trial's evidence if that misses);
 * - the repo-tooling units ({@link WHOLE_SUITE_UNITS}, S225; owner, 2026-11-28, asked whether the law tests should move
 *   into a unit of their own: "Yes, their own unit (Recommended)") never run through the graph: their tests read
 *   shell scripts, docs and configs, so each runs whole when a file lies in it or in a unit it depends on, is a root
 *   file above, a turbo.json global dependency, or a file its `test` task declares in turbo.json (`<name>#test`, else
 *   the generic `test`: the files its tests read, ADR-030 rule 6), so turbo.json stays the one list of what each reads.
 *
 * What it leaves to the full gate and CI: coverage floors (law L6), functions' workerd suite
 * (`vitest.workers.config.ts`), lint, type checks and builds (the precise gate adds the narrowed lint and type
 * checks itself), and whatever a test reads from disk that no rule above names. {@link selectTests} is pure (the
 * caller reads the units and turbo.json, {@link readWorkspace}); {@link testCommand} looks on disk for a unit's Vitest
 * config.
 */
import { existsSync } from "node:fs";
import { join, resolve } from "node:path";
import {
	inputCovers, readTurbo, readUnits, type TurboConfig, type Unit, unitOf,
} from "./verify-plan.ts";

/** The workspace under `root` as {@link selectTests} reads it: its units ({@link readUnits}) and turbo.json. */
export function readWorkspace(root: string): { units: Unit[];
	turbo: TurboConfig }
{
	return {
		units: readUnits(root),
		turbo: readTurbo(root),
	};
}

/** The repo-tooling units (ADR-030 rule 1) run whole, never through Vitest's import graph (see the module comment). */
export const WHOLE_SUITE_UNITS = ["@bt/backlog-vault", "@bt/laws", "@bt/tools"];

/** The unit whose whole suite a `fixtures/` change runs: its tests read the recorded MLB payloads from disk. */
export const FIXTURE_READER = "@bt/functions";

/** Root files whose change can alter how any test resolves or runs: every unit's whole suite. */
export const RUN_EVERYTHING = /^(package\.json|pnpm-lock\.yaml|pnpm-workspace\.yaml|tsconfig[^/]*\.json|vitest\.config\.ts)$/;

/** Files Vitest can place in its import graph. */
const GRAPH_FILE = /\.(ts|tsx|js|jsx|mjs|cjs|json)$/;

/** One unit's tests a change reaches: its whole suite, or the tests related to `files` (repository paths). */
export interface TestRun
{
	unit: Unit;
	mode: "full" | "related";
	files: string[];
}

/** `unit` plus every unit that depends on it, transitively, through each unit's workspace dependencies ({@link Unit.deps}). */
export function withDependents(unit: Unit, units: Unit[]): Unit[]
{
	const reached = [unit];
	for (let i = 0; i < reached.length; i++)
	{
		for (const u of units) if (!reached.includes(u) && (u.deps ?? []).includes(reached[i]!.name)) reached.push(u);
	}
	return reached;
}

/** Whether a tooling unit's `test` task declares `file` as an input outside its own folder. */
function declares(unit: Unit, file: string, turbo: TurboConfig): boolean
{
	const inputs = (turbo.tasks[`${unit.name}#test`] ?? turbo.tasks.test)?.inputs ?? [];
	return inputs.some((i) => i.startsWith("$TURBO_ROOT$/") && inputCovers(i, file));
}

/**
 * The tests `changed` (repository paths) reach, one {@link TestRun} per unit, in the order of `units` (see the
 * module comment for the rules). A unit both whole and related runs whole.
 */
export function selectTests(changed: string[], units: Unit[], turbo: TurboConfig): TestRun[]
{
	const whole = (u: Unit) => WHOLE_SUITE_UNITS.includes(u.name);
	const full = new Set<Unit>();
	const related = new Map<Unit, string[]>();
	for (const file of changed)
	{
		if (RUN_EVERYTHING.test(file))
		{
			units.forEach((u) => full.add(u));
			continue;
		}
		for (const u of units.filter(whole))
		{
			if ((turbo.globalDependencies ?? []).some((g) => inputCovers(g, file)) || declares(u, file, turbo)) full.add(u);
		}
		if (file.startsWith("fixtures/"))
		{
			units.filter((u) => u.name === FIXTURE_READER).forEach((u) => full.add(u));
			continue;
		}
		const own = unitOf(units, file);
		if (!own) continue;
		const local = file.slice(own.dir.length + 1);
		const ownSetup = local === "package.json" || local.startsWith("vitest.config");
		for (const u of withDependents(own, units))
		{
			if (whole(u) || (u === own && ownSetup)) full.add(u);
			else if (!ownSetup && GRAPH_FILE.test(file)) related.set(u, [...new Set([...related.get(u) ?? [], file])]);
		}
	}
	return units.flatMap((unit): TestRun[] =>
	{
		if (full.has(unit)) return [{
			unit,
			mode: "full",
			files: [],
		}];
		const files = related.get(unit);
		return files ? [{
			unit,
			mode: "related",
			files,
		}] : [];
	});
}

/** One Vitest command: what to print, where to run it and its `pnpm exec` arguments. */
export interface TestCommand
{
	label: string;
	mode: "full suite" | "related";
	cwd: string;
	args: string[];
}

/**
 * The command for one run under `root`: a tooling unit's whole suite from the root with its own Vitest config
 * (`vitest run --config <dir>/vitest.config.*`), another unit's whole suite from its folder (`vitest run`), and
 * related tests from its folder (`vitest related --run --passWithNoTests <absolute paths>`). Coverage is never
 * asked for (left to the full gate and CI). `extra` goes after the Vitest command (the precise gate's reporter).
 */
export function testCommand(run: TestRun, root: string, extra: string[] = []): TestCommand
{
	const label = run.unit.dir;
	if (run.mode === "related") return {
		label,
		mode: "related",
		cwd: join(root, run.unit.dir),
		args: ["vitest", "related", "--run", "--passWithNoTests", ...extra, ...run.files.map((f) => resolve(root, f))],
	};
	const config = ["vitest.config.ts", "vitest.config.js", "vitest.config.mjs"].find((c) => existsSync(join(root, run.unit.dir, c)));
	if (WHOLE_SUITE_UNITS.includes(run.unit.name) && config) return {
		label,
		mode: "full suite",
		cwd: root,
		args: ["vitest", "run", "--config", `${run.unit.dir}/${config}`, ...extra],
	};
	return {
		label,
		mode: "full suite",
		cwd: join(root, run.unit.dir),
		args: ["vitest", "run", ...extra],
	};
}
