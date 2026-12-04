/**
 * scripts/lib/checks.sh's own-commit helpers (S156 AC 11): `story_own_diff` and
 * `story_own_changed_files` see only the story's own first-parent commits and, while it is
 * unshipped, its working tree and untracked files, never what a merge from `stage` brought in. With
 * no output option `story_own_diff` prints the patch (as `git diff` does); any option that chooses
 * the output is left to choose it. Runs the real script in a throwaway repository with no ledger,
 * so the story is unshipped.
 */
import { spawnSync } from "node:child_process";
import {
	mkdtempSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
	afterAll, beforeAll, describe, expect, it,
} from "vitest";

const CHECKS = join(dirname(fileURLToPath(import.meta.url)), "../lib/checks.sh");

let repo = "";
let base = "";

function git(...args: string[]): string
{
	const run = spawnSync("git", ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", ...args], {
		cwd: repo,
		encoding: "utf8",
	});
	if (run.status !== 0) throw new Error(`git ${args.join(" ")}: ${run.stderr}`);
	return run.stdout.trim();
}

/** Run a checks.sh helper in the repository and return its output. */
function helper(call: string): string
{
	const run = spawnSync("bash", ["-c", `source "${CHECKS}"; ${call}`], {
		cwd: repo,
		encoding: "utf8",
	});
	if (run.status !== 0) throw new Error(`${call}: ${run.stderr}`);
	return run.stdout;
}

beforeAll(() =>
{
	repo = mkdtempSync(join(tmpdir(), "checks-own-"));
	git("init", "-q", "-b", "stage");
	writeFileSync(join(repo, "c.txt"), "c\n");
	git("add", "-A");
	git("commit", "-q", "-m", "base");
	base = git("rev-parse", "HEAD");
	git("switch", "-q", "-c", "story/S9");
	writeFileSync(join(repo, "a.txt"), "own line one\n");
	git("add", "-A");
	git("commit", "-q", "-m", "S9: a");
	// Another story lands on stage, which the branch merges in.
	git("switch", "-q", "stage");
	writeFileSync(join(repo, "b.txt"), "merged in from stage\n");
	git("add", "-A");
	git("commit", "-q", "-m", "S10: b");
	git("switch", "-q", "story/S9");
	git("merge", "-q", "--no-ff", "-m", "Merge stage", "stage");
	writeFileSync(join(repo, "a.txt"), "own line one\nown line two\n");
	git("commit", "-qam", "S9: more a");
	// Unshipped work: an edit and a new file.
	writeFileSync(join(repo, "c.txt"), "c\nworking edit\n");
	writeFileSync(join(repo, "d.txt"), "untracked\n");
});

afterAll(() => rmSync(repo, {
	recursive: true,
	force: true,
}));

describe("story_own_changed_files / story_own_diff", () =>
{
	it("list the story's own files, its working tree and untracked files, never a merged-in story's", () =>
	{
		expect(helper(`story_own_changed_files S9 ${base} .`).trim().split("\n")).toEqual(["a.txt", "c.txt", "d.txt"]);
	});

	it("print the patch by default, with the story's own lines and none of the merge's", () =>
	{
		const out = helper(`story_own_diff S9 ${base}`);
		expect(out).toContain("+own line two");
		expect(out).toContain("+working edit");
		expect(out).not.toContain("merged in from stage");
	});

	it("give numstat lines for --numstat", () =>
	{
		const out = helper(`story_own_diff S9 ${base} --numstat`);
		expect(out).toMatch(/^1\t0\ta\.txt$/m);
		expect(out).not.toContain("@@");
	});

	it("leave the output to any option that chooses it: no patch for a stat, raw or no-patch", () =>
	{
		for (const opt of ["--stat=80", "--raw", "-s", "--no-patch", "--name-status", "--compact-summary"])
		{
			expect(helper(`story_own_diff S9 ${base} ${opt}`), opt).not.toContain("@@");
		}
		expect(helper(`story_own_diff S9 ${base} --unified=0`)).toContain("+own line two");
	});

	// S308 AC 3: S223's grader, run before its commit, grepped the story's own diff and missed its new test file.
	it("S308 AC 3: with no tip, story_own_diff prints an untracked file as a new-file patch and names it once with --name-only", () =>
	{
		writeFileSync(join(repo, "e.txt"), "S308 marker line\n");
		try
		{
			const patch = helper(`story_own_diff S9 ${base}`);
			expect(patch).toContain("+++ b/e.txt");
			expect(patch).toContain("+S308 marker line");
			expect(helper(`story_own_diff S9 ${base} -- e.txt`)).toContain("+S308 marker line");
			expect(helper(`story_own_diff S9 ${base} -- a.txt`)).not.toContain("S308 marker line");
			const names = helper(`story_own_diff S9 ${base} --name-only`).split("\n");
			expect(names.filter((n) => n === "e.txt")).toHaveLength(1);
			expect(helper(`story_own_diff S9 ${base} --numstat`)).toMatch(/^1\t0\te\.txt$/m);
			// The real index is left as it was: the file is still untracked.
			expect(git("status", "--porcelain", "--", "e.txt")).toBe("?? e.txt");
		}
		finally
		{
			rmSync(join(repo, "e.txt"));
		}
	});

	it("S308 AC 3: once the story has a tip, story_own_diff leaves untracked files out", () =>
	{
		writeFileSync(join(repo, "e.txt"), "S308 marker line\n");
		try
		{
			// A shipped story: story_tip names its shipping commit (here HEAD), as the ledger would.
			const shipped = `story_tip() { git rev-parse HEAD; }; story_own_diff S9 ${base}`;
			expect(helper(shipped)).toContain("+own line two");
			expect(helper(shipped)).not.toContain("S308 marker line");
			expect(helper(`story_tip() { git rev-parse HEAD; }; story_own_diff S9 ${base} --name-only`).split("\n")).not.toContain("e.txt");
		}
		finally
		{
			rmSync(join(repo, "e.txt"));
		}
	});
});

describe("ship-time snapshot helpers (S164 AC 5)", () =>
{
	/** Writes a snapshot fragment of `body` (stating `stated` as its hash, by default the body's own) into the throwaway repository. */
	async function snapshot(id: string, body: string, stamp: string, stated?: string): Promise<void>
	{
		const { renderRecord, sha256 } = await import("./text-records.ts");
		const { mkdirSync } = await import("node:fs");
		mkdirSync(join(repo, "docs/v3/audit/2026-11-21"), {
			recursive: true,
		});
		let text = renderRecord({
			kind: "snapshot",
			id,
			date: "2026-11-21",
			stamp,
			head: "abc",
			body,
			status: "done",
			record: "2026-11-21/x-S9-migration.md",
		});
		if (stated)
		{
			text = text.replace(sha256(body), stated);
		}
		writeFileSync(join(repo, `docs/v3/audit/2026-11-21/${stamp}-${id}-snapshot.md`), text);
	}

	it("story_snapshot prints the newest snapshot's body byte-exact, and nothing for a story without one", async () =>
	{
		await snapshot("S41", "old\n", "20261121T000001Z");
		await snapshot("S41", "**Gap:** g\n\n**Baseline:** b\n```text\n/goal S41 (S41). x\n```", "20261121T000002Z");
		expect(helper("story_snapshot S41")).toBe("**Gap:** g\n\n**Baseline:** b\n```text\n/goal S41 (S41). x\n```");
		expect(helper("story_snapshot S42 || echo none").trim()).toBe("none");
	});

	it("story_snapshot_status prints the status the story ships with", async () =>
	{
		await snapshot("S43", "x", "20261121T000003Z");
		expect(helper("story_snapshot_status S43").trim()).toBe("done");
		expect(helper("story_snapshot_status S44")).toBe("");
	});

	it("story_snapshot_file reads the fragments folder beside BT_AUDIT_LEDGER, as audit.sh writes it", async () =>
	{
		const { renderRecord } = await import("./text-records.ts");
		const { mkdirSync } = await import("node:fs");
		mkdirSync(join(repo, "alt/audit/2026-11-21"), {
			recursive: true,
		});
		writeFileSync(join(repo, "alt/audit/2026-11-21/20261121T000009Z-S46-snapshot.md"), renderRecord({
			kind: "snapshot",
			id: "S46",
			date: "2026-11-21",
			stamp: "20261121T000009Z",
			head: "abc",
			body: "x",
			status: "done",
		}));
		expect(helper("export BT_AUDIT_LEDGER=alt/AUDIT.md; story_snapshot_status S46").trim()).toBe("done");
		expect(helper("story_snapshot_status S46")).toBe("");
	});

	it("story_snapshot refuses a snapshot whose body doesn't match the hash it states", async () =>
	{
		await snapshot("S45", "body", "20261121T000004Z", "0".repeat(64));
		expect(helper("story_snapshot S45 || echo refused").trim()).toBe("refused");
	});
});
