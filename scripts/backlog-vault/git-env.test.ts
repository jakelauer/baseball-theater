/**
 * Git's hook variables, one list in each language (S308 AC 5, #919 from B916): git-env.ts GIT_HOOK_VARIABLES and
 * scripts/lib/backlog-dir.sh BT_GIT_HOOK_VARIABLES name the same variables, and a backlog read run with a hook's
 * GIT_DIR (another repository's) inherited still reads the backlog checkout, in the shell tools and in backlog-dir.ts.
 */
import { spawnSync } from "node:child_process";
import { join } from "node:path";
import {
	afterEach, describe, expect, it,
} from "vitest";
import type { Layout } from "./backlog-layout-fixture.ts";
import {
	gitIn, runIn, SCRIPTS, separateLayout,
} from "./backlog-layout-fixture.ts";
import { GIT_HOOK_VARIABLES, withoutHookGit } from "./git-env.ts";

let layout: Layout | undefined;
afterEach(() =>
{
	layout?.cleanup();
	layout = undefined;
});

describe("git's hook variables (S308 AC 5)", () =>
{
	it("S308 AC 5: the TypeScript and shell lists of git's hook variables are equal", () =>
	{
		const r = spawnSync("bash", ["-c", `. "${join(SCRIPTS, "lib/backlog-dir.sh")}"; printf '%s\\n' "\${BT_GIT_HOOK_VARIABLES[@]}"`], {
			encoding: "utf8",
		});
		expect(r.status, r.stderr).toBe(0);
		expect(r.stdout.trim().split("\n")).toEqual([...GIT_HOOK_VARIABLES]);
		expect(withoutHookGit({
			GIT_DIR: "x",
			GIT_INDEX_FILE: "y",
			PATH: "/bin",
		})).toEqual({
			PATH: "/bin",
		});
	});

	it("S308 AC 5: a backlog read with GIT_DIR set to another repository reads the backlog's", () =>
	{
		layout = separateLayout();
		const hook = {
			GIT_DIR: join(layout.product, ".git"),
			GIT_WORK_TREE: layout.product,
			GIT_INDEX_FILE: join(layout.product, ".git", "index"),
		};
		// What a hook's variables do to a plain `git -C <backlog>`: it answers for the product (the fixture's "base").
		expect(runIn(layout, "git", ["-C", layout.backlog!, "log", "-1", "--format=%s"], hook).stdout.trim()).toBe(gitIn(layout.product, "log", "-1", "--format=%s"));
		// The shell form: backlog_git (audit.sh, checks.sh's helpers, the debt scripts) reads the backlog's own commit.
		const shell = runIn(layout, "bash", ["-c", ". scripts/lib/backlog-dir.sh; backlog_resolve; echo \"$BT_BACKLOG_LAYOUT\"; backlog_git log -1 --format=%s"], hook);
		expect(shell.stdout.trim().split("\n"), shell.stderr).toEqual(["separate", "records"]);
		// The TypeScript form: backlog-dir.ts (gitOut) resolves the backlog checkout, not the product's repository.
		const ts = runIn(layout, process.execPath, ["scripts/backlog-vault/backlog-dir.ts", "print"], hook);
		expect(ts.stdout, ts.stderr).toContain("BT_BACKLOG_LAYOUT=separate");
		expect(ts.stdout).toContain(`BT_BACKLOG_GIT=${layout.backlog}`);
	});
});
