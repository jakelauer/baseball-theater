/**
 * S295: a run commits on every event and pushes at its checkpoints, two clones' appends merge, its end prunes its
 * reports in the run entry's commit, and pnpm backlog:commit commits deletions (#918). The fixture is
 * run-state-fixture.ts.
 */

import {
	appendFileSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync,
} from "node:fs";
import { spawnSync } from "node:child_process";
import { join } from "node:path";
import {
	afterEach, describe, expect, it,
} from "vitest";
import type { Layout } from "./backlog-layout-fixture.ts";
import {
	commitIn, gitIn, runIn, tmp, writeIn,
} from "./backlog-layout-fixture.ts";

import { commitBacklog } from "./commit.ts";
import {
	claims, freshLayout, HEAVY, localCount, remoteCount, start,
} from "./run-state-fixture.ts";

let layouts: Layout[] = [];
afterEach(() =>
{
	layouts.forEach((l) => l.cleanup());
	layouts = [];
});
/** A fixture this file cleans up after each test. */
function fresh(): Layout
{
	const l = freshLayout();
	layouts.push(l);
	return l;
}

describe("S295: run state commits and pushes", {
	timeout: HEAVY,
}, () =>
{
	it("S295 AC 3: a run event commits locally and pushes nothing", () =>
	{
		const l = fresh();
		const id = start(l);
		// run start is a checkpoint: everything is pushed.
		expect(remoteCount(l)).toBe(localCount(l));
		const pushed = remoteCount(l);
		expect(claims(l, "run", "event", "item-start", "S1").status).toBe(0);
		expect(localCount(l)).toBe(pushed + 1);
		expect(remoteCount(l)).toBe(pushed);
		expect(gitIn(l.backlog!, "show", "--name-only", "--format=", "HEAD")).toBe(`runs/${id}/run.json`);
		expect(gitIn(l.backlog!, "status", "--porcelain")).toBe("");
	});

	it("S295 AC 3: a checkpoint pushes every commit waiting", () =>
	{
		const l = fresh();
		const id = start(l);
		const pushed = remoteCount(l);
		expect(claims(l, "claim", "S1", "--file", "a.ts").status).toBe(0);
		expect(claims(l, "run", "event", "item-start", "S1").status).toBe(0);
		// A worker's report, written beside the journal, is swept into the next commit.
		writeIn(l.backlog!, `runs/${id}/reports/S1-report.md`, "the report\n");
		const prOpen = claims(l, "run", "event", "pr-open", "S1", "--pr", "7");
		expect(prOpen.status, prOpen.stderr).toBe(0);
		expect(remoteCount(l)).toBe(pushed);
		expect(localCount(l)).toBe(pushed + 3);
		writeIn(l.backlog!, "pending/needs-input.md", "## A question\n");
		const merged = claims(l, "run", "event", "merged", "S1");
		expect(merged.status, merged.stderr).toBe(0);
		expect(gitIn(l.remote!, "rev-parse", "main")).toBe(gitIn(l.backlog!, "rev-parse", "HEAD"));
		expect(gitIn(l.remote!, "show", `main:runs/${id}/reports/S1-report.md`)).toBe("the report");
		expect(gitIn(l.remote!, "show", "main:pending/needs-input.md")).toBe("## A question");
	});

	it("S295 AC 3: concurrent findings.md and rules-pending.md appends from two clones merge", () =>
	{
		const l = fresh();
		// The attribute S294 set in the backlog repository's .gitattributes.
		writeIn(l.backlog!, ".gitattributes", "runs/*/findings.md merge=union\nruns/*/rules-pending.md merge=union\n");
		const id = start(l);
		writeIn(l.backlog!, `runs/${id}/findings.md`, "# Findings\n");
		writeIn(l.backlog!, `runs/${id}/rules-pending.md`, "# Rules pending\n");
		commitIn(l.backlog!, "the run's files");
		gitIn(l.backlog!, "push", "-q", "origin", "main");
		const other = join(tmp("bt-other-"), "c");
		gitIn(l.product, "clone", "-q", l.remote!, other);
		for (const f of ["findings.md", "rules-pending.md"])
		{
			appendFileSync(join(l.backlog!, "runs", id, f), "- S1 | 8 | a.ts | from the first clone\n");
			appendFileSync(join(other, "runs", id, f), "- S2 | 8 | b.ts | from the second clone\n");
		}
		const commitFrom = (dir: string) => runIn(l, "node", ["scripts/backlog-vault/commit.ts", "--message", "findings", "--", join(dir, "runs", id)], {
			BT_BACKLOG_DIR: dir,
		});
		const first = commitFrom(l.backlog!);
		expect(first.status, first.stderr).toBe(0);
		const second = commitFrom(other);
		expect(second.status, second.stderr).toBe(0);
		expect(second.stdout).toContain("pushed to origin/main");
		for (const f of ["findings.md", "rules-pending.md"])
		{
			const merged = gitIn(l.remote!, "show", `main:runs/${id}/${f}`);
			expect(merged).toContain("from the first clone");
			expect(merged).toContain("from the second clone");
		}
	});

	it("S295 review: run end refuses, moving nothing, while a report is uncommitted (the commit before it failed)", () =>
	{
		const l = fresh();
		const id = start(l);
		expect(claims(l, "run", "event", "item-start", "S1").status).toBe(0);
		writeIn(l.backlog!, `runs/${id}/reports/S1-report.md`, "written after the last event\n");
		// A commit lock left by a process that no longer runs: the pre-end commit is refused at once.
		const dead = spawnSync("true").pid!;
		const lock = join(l.backlog!, ".git", "bt-backlog-commit.lock");
		mkdirSync(lock);
		writeFileSync(join(lock, "pid"), `${dead}\n`);
		const refused = runIn(l, "bash", ["scripts/audit.sh", "run", "--abandoned"]);
		expect(refused.status, `${refused.stdout}${refused.stderr}`).toBe(2);
		expect(refused.stderr).toContain("not committed yet");
		expect(refused.stderr).toContain("run scripts/audit.sh run --abandoned again");
		expect(readFileSync(join(l.backlog!, "runs", id, "reports/S1-report.md"), "utf8")).toBe("written after the last event\n");
		expect(existsSync(join(l.backlog!, "runs", id, "run.json"))).toBe(true);
		expect(gitIn(l.backlog!, "status", "--porcelain", "--untracked-files=all", "--", "audit")).toBe("");
		// With the dead lock removed, the retry ends the run, the report in the commit before the end's.
		rmSync(lock, {
			recursive: true,
		});
		const retried = runIn(l, "bash", ["scripts/audit.sh", "run", "--abandoned"]);
		expect(retried.status, `${retried.stdout}${retried.stderr}`).toBe(0);
		expect(gitIn(l.backlog!, "show", `HEAD~1:runs/${id}/reports/S1-report.md`)).toBe("written after the last event");
		expect(gitIn(l.backlog!, "show", "--name-status", "--no-renames", "--format=", "HEAD").split("\n")).toContain(`D\truns/${id}/reports/S1-report.md`);
	});

	it("S295 AC 4: audit.sh run deletes reports/ in the run entry's commit; the commit before still holds them", () =>
	{
		const l = fresh();
		const id = start(l);
		writeIn(l.backlog!, `runs/${id}/reports/S1-report.md`, "the report\n");
		expect(claims(l, "run", "event", "item-start", "S1").status).toBe(0);
		// A report written after the run's last event is committed before the end deletes it, too (review of S295).
		writeIn(l.backlog!, `runs/${id}/reports/S2-report.md`, "the last report\n");
		const r = runIn(l, "bash", ["scripts/audit.sh", "run", "--abandoned"]);
		expect(r.status, `${r.stdout}${r.stderr}`).toBe(0);
		const changed = gitIn(l.backlog!, "show", "--name-status", "--no-renames", "--format=", "HEAD").split("\n");
		expect(changed).toContain(`D\truns/${id}/reports/S1-report.md`);
		expect(changed).toContain(`D\truns/${id}/reports/S2-report.md`);
		expect(gitIn(l.backlog!, "show", `HEAD~1:runs/${id}/reports/S2-report.md`)).toBe("the last report");
		expect(changed).toContain(`D\truns/${id}/run.json`);
		expect(changed).toContain(`A\truns/ended/${id}.json`);
		expect(changed.some((c) => new RegExp(`^A\\taudit/.*-${id}-run\\.md$`).test(c))).toBe(true);
		expect(gitIn(l.backlog!, "show", `HEAD~1:runs/${id}/reports/S1-report.md`)).toBe("the report");
		expect(gitIn(l.remote!, "rev-parse", "main")).toBe(gitIn(l.backlog!, "rev-parse", "HEAD"));
		expect(existsSync(join(l.backlog!, "runs", id, "reports"))).toBe(false);
		expect(JSON.parse(readFileSync(join(l.backlog!, "runs/ended", `${id}.json`), "utf8"))).toMatchObject({
			id,
			abandoned: true,
		});
	});

	it("B918: a revert that deletes a record commits", () =>
	{
		// The rules' way to hold a story's backlog commits (`git revert --no-commit <sha>`, then pnpm backlog:commit naming
		// its paths) leaves each reverted record's deletion staged, gone from the working tree and the index: git add
		// refused it ("pathspec did not match"), so the revert had to be committed by hand (#918).
		const l = fresh();
		const commit = (paths: string[]) => commitBacklog({
			message: "m",
			paths,
			productRoot: l.product,
			env: l.env,
		});
		const path = "audit/2026-12-01/20261201T000001Z-S9-completed.md";
		writeIn(l.backlog!, path, "## 2026-12-01 — S9 completed\n\n| Captured (UTC) | `2026-12-01T00:00:01Z` |\n");
		expect(commit([path]).pushed).toBe(true);
		gitIn(l.backlog!, "revert", "--no-commit", gitIn(l.backlog!, "rev-parse", "HEAD"));
		expect(gitIn(l.backlog!, "status", "--porcelain")).toBe(`D  ${path}`);
		const r = commit([path]);
		expect(r.committed).toBeDefined();
		expect(r.pushed).toBe(true);
		expect(gitIn(l.remote!, "show", "--name-status", "--format=", "main")).toBe(`D\t${path}`);
		// A deletion not yet staged (the file only removed from disk) is staged and committed the same way.
		const second = "audit/2026-12-01/20261201T000002Z-S9-completed.md";
		writeIn(l.backlog!, second, "## 2026-12-01 — S9 completed\n\n| Captured (UTC) | `2026-12-01T00:00:02Z` |\n");
		expect(commit([second]).pushed).toBe(true);
		rmSync(join(l.backlog!, second));
		expect(commit([second]).pushed).toBe(true);
		expect(gitIn(l.remote!, "show", "--name-status", "--format=", "main")).toBe(`D\t${second}`);
	});

	it("S295 review: every checkpoint pushes what waits, and an event that isn't one pushes nothing", () =>
	{
		const l = fresh();
		const id = start(l);
		const synced = () => gitIn(l.remote!, "rev-parse", "main") === gitIn(l.backlog!, "rev-parse", "HEAD");
		expect(synced()).toBe(true);
		const run = (...args: string[]) =>
		{
			const r = claims(l, "run", ...args);
			expect(r.status, r.stderr).toBe(0);
		};
		const checkpoints: string[][] = [["park", "S1"], ["merged", "S2"], ["review-start", "--review", "backlog", "--base", "abc1234"], ["interrupted"]];
		checkpoints.forEach((checkpoint, k) =>
		{
			run("event", "item-start", `S${k + 1}`);
			expect(synced(), "item-start is no checkpoint").toBe(false);
			run("event", ...checkpoint);
			expect(synced(), `${checkpoint[0]} pushes`).toBe(true);
		});
		// Interrupted: only `run start --resume` logs now, and it pushes its own commit.
		const before = remoteCount(l);
		run("start", "--resume");
		expect(remoteCount(l)).toBe(before + 1);
		expect(synced()).toBe(true);
		// The run was started for 4 items and has started 4, so a fifth would be refused (S308 AC 1): S1, already
		// started, starts again, an event that is no checkpoint.
		run("event", "item-start", "S1");
		expect(synced()).toBe(false);
		run("end", id, "--abandoned");
		expect(synced(), "run end pushes").toBe(true);
	});
});
