/**
 * The Husky pre-commit test gate: a commit is refused unless the tests touched by its staged
 * files pass.
 *
 * Which tests: the one import-graph selection the precise gate shares (test-selection.ts
 * {@link selectTests}, S226): the staged files' units and their dependents through `vitest related`, a
 * unit's whole suite when its own manifest or Vitest config changed, the whole `functions` suite for a
 * `fixtures/` change, every suite for a root toolchain file, and the repo-tooling units (the backlog
 * tool's, the law tests', the tools') whole when a staged file reaches their `test` task. The units and
 * their dependents are read from the workspace itself (verify-plan.ts readUnits), so every unit, `e2e`
 * and any added later included, runs the tests a change reaches. Its module comment says what each rule
 * assumes and what it leaves out.
 *
 * Assumptions, and what is left to `pnpm verify` and CI:
 * - Each product unit runs from its own folder (`pnpm exec`), so tools a unit installs (e.g.
 *   `oasdiff` in `functions`) are on PATH, as under `pnpm test`; a tooling unit runs from the root
 *   with its own Vitest config.
 * - Coverage thresholds (law L6) and the workerd suite (`functions/vitest.workers.config.ts`) are left
 *   to `pnpm verify` and CI, to keep a commit fast.
 * - It tests the working tree, so unstaged edits to a staged file are tested too.
 *
 * `BT_SKIP_PRECOMMIT_TESTS=1` skips it (for a commit that must land red on purpose, say so in it).
 *
 * It also skips, printing one line naming the stamp, when the working tree is the one a passing finishing
 * gate just checked (S222): `pnpm verify --all` or `--full` leaves a stamp in the worktree's own git
 * directory, a manifest of every tracked and untracked, not ignored, file's path, mode and content hash
 * (scripts/backlog-vault/verify-stamp.ts, the one function that takes it, here and in the gate). The only difference
 * allowed is the completion fragment of the item the branch is named for (`story/S<N>`, `bug/B<N>`), added
 * since under docs/v3/audit/ (an own record, isOwnRecord, named `<stamp>-<ID>-completed.md`), the one
 * fragment `scripts/audit.sh story` writes after its gate. It is safe because the full graph the gate ran holds every test this hook would select, on the
 * same files; any other difference (an edit, an added or deleted file, a changed fragment, a frame note the
 * notes step rewrote, lint-staged's fixes) runs the tests below as before. Only this test step skips:
 * lint-staged and the notes step in .husky/pre-commit run first on every commit.
 */

import { execFileSync, spawnSync } from "node:child_process";
import { resolve } from "node:path";
import { withoutHookGit } from "./git-env.ts";
import { isRunDirectly } from "./run-directly.ts";
import {
	readWorkspace, selectTests, testCommand,
} from "./test-selection.ts";
import { stampSkip } from "./verify-stamp.ts";

const repoRoot = resolve(import.meta.dirname, "../..");

/** Runs the hook: the stamp skip, then the tests the staged files reach (see the module comment). */
export function main(): number
{
	if (process.env.BT_SKIP_PRECOMMIT_TESTS === "1")
	{
		console.log("pre-commit tests: skipped (BT_SKIP_PRECOMMIT_TESTS=1)");
		return 0;
	}

	const stamped = stampSkip(repoRoot);
	if (stamped.skip)
	{
		console.log(stamped.line);
		return 0;
	}

	const staged = execFileSync("git", ["diff", "--cached", "--name-only", "--diff-filter=ACMR"], {
		cwd: repoRoot,
		encoding: "utf8",
	}).split("\n").filter(Boolean);

	const { units, turbo } = readWorkspace(repoRoot);
	const runs = selectTests(staged, units, turbo).map((run) => testCommand(run, repoRoot));

	if (runs.length === 0)
	{
		console.log("pre-commit tests: no staged file reaches a test");
		return 0;
	}

	for (const {
		label, cwd, mode, args,
	} of runs)
	{
		console.log(`pre-commit tests: ${label} (${mode})`);
		// Git exports its hook variables to this hook, pointing at this repo's index and directory. Tests that make their
		// own temporary repos (the backlog tool's) would then read and write this repo's index, so each suite runs
		// without them (git-env.ts, the one list), as it does under `pnpm verify`.
		const result = spawnSync("pnpm", ["exec", ...args], {
			cwd,
			env: withoutHookGit(process.env) as NodeJS.ProcessEnv,
			stdio: "inherit",
		});
		if (result.status !== 0)
		{
			console.error(`\npre-commit tests failed in ${label}; commit refused. Fix them, or BT_SKIP_PRECOMMIT_TESTS=1 to land red on purpose.`);
			return result.status ?? 1;
		}
	}
	return 0;
}

if (isRunDirectly(import.meta.url))
{
	process.exit(main());
}
