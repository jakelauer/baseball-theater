/**
 * The temporary repository and helpers the review-debt*.test.ts files share (S225 AC 6 split the one
 * review-debt.test.ts, about 150 s alone, into files Vitest runs in parallel, every test and assertion
 * kept; the helpers, two of which assert, moved here unchanged). Each part calls {@link useTempRepo}
 * once, which gives every test a fresh repository, as the one file's hooks did. The scripts under test,
 * scripts/review-debt.sh and scripts/parity-debt.sh, run for real in that repository.
 */
/**
 * scripts/review-debt.sh decides whether a design intake review is due. The owner's rule that a
 * draft design never makes one due (owner, 2026-11-10: "So I would just avoid doing any design
 * reviews on draft designs.") is enforced only there, so these cases keep `pnpm verify` red if
 * its draft filter is deleted, inverted, matches too broadly, or misjudges a deleted amendment.
 * An amendment edit that only changes the URL on its `Source:` line doesn't make one due either
 * (owner, 2026-11-16: "Yes"); the cases below also break if that exemption grows past the URL.
 * Runs the real script in a throwaway git repository.
 */
import { spawnSync } from "node:child_process";
import {
	copyFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, symlinkSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
	afterEach, beforeEach, expect,
} from "vitest";
import { LEDGER_MARKER } from "./ledger.ts";



export const VAULT = dirname(fileURLToPath(import.meta.url));
export const SCRIPTS = join(VAULT, "..");
export const ROOT = join(SCRIPTS, "..");
/** Each case spawns git and two `node cli.ts` runs. */
export const TIMEOUT = 20_000;

export const AMENDMENT = "docs/v3/visual/surface/amendments/A2.md";
export const DRAFT = "# A2\n\nAmends the ratified design. **Draft, not ratified.**\n";
export const RATIFIED = "# A2\n\nAmends the ratified design.\n\n## Ratification\n\nRatified by: Jake Lauer\nDate: 2026-11-10\nGo-ahead: \"Ratify it\"\n";
/** A draft whose body says "ratified by" in a sentence: still a draft. */
export const DRAFT_MENTIONING = `${DRAFT}\nThe version line as ratified by A6 stays.\n`;
/** Both marks: counts as ratified, so a doubt runs the intake. */
export const DOUBT = `${DRAFT}\n## Ratification\n\nRatified by: Jake Lauer\n`;

export let repo: string;

export function git(...args: string[]): string
{
	const run = spawnSync("git", ["-c", "user.name=Test", "-c", "user.email=test@example.com", "-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", ...args], {
		cwd: repo,
		encoding: "utf8",
	});
	if (run.status !== 0) throw new Error(`git ${args.join(" ")}: ${run.stderr}`);
	return run.stdout.trim();
}

export function write(path: string, text: string): void
{
	mkdirSync(dirname(join(repo, path)), {
		recursive: true,
	});
	writeFileSync(join(repo, path), text);
}

export function commit(message: string): void
{
	git("add", "-A");
	git("commit", "-q", "-m", message);
}

/**
 * A repo with the script, the ledger tool it calls, and a ledger whose one backlog review is
 * logged by the first commit, which also holds `files`; that commit is the script's base.
 */
export function reviewed(files: Record<string, string> = {}): void
{
	git("init", "-q", "-b", "main");
	mkdirSync(join(repo, "scripts/backlog-vault"), {
		recursive: true,
	});
	copyFileSync(join(SCRIPTS, "review-debt.sh"), join(repo, "scripts/review-debt.sh"));
	copyFileSync(join(SCRIPTS, "parity-debt.sh"), join(repo, "scripts/parity-debt.sh"));
	mkdirSync(join(repo, "scripts/lib"));
	copyFileSync(join(SCRIPTS, "lib/story-notes.sh"), join(repo, "scripts/lib/story-notes.sh"));
	copyFileSync(join(SCRIPTS, "lib/backlog-dir.sh"), join(repo, "scripts/lib/backlog-dir.sh"));
	// Every module cli.ts may import; tests are left out.
	for (const name of readdirSync(VAULT).filter((f) => f.endsWith(".ts") && !f.endsWith(".test.ts")))
	{
		copyFileSync(join(VAULT, name), join(repo, "scripts/backlog-vault", name));
	}
	// The ledger tool imports `yaml`, resolved from the real repo's root dependencies.
	symlinkSync(join(ROOT, "node_modules"), join(repo, "node_modules"));
	write(".gitignore", "node_modules\n");
	write("package.json", "{\"type\":\"module\",\"scripts\":{\"verify\":\"x\"}}\n");
	write("docs/v3/AUDIT.md", `# Ledger\n\n${LEDGER_MARKER}\n\n## 2026-11-01 — backlog review (\`continue\`)\n\n## 2026-11-01 — doc parity review (\`continue\`)\n`);
	for (const [path, text] of Object.entries(files)) write(path, text);
	commit("base: a backlog review");
}

/** An issue cache holding `issues` (none by default), as pnpm backlog:sync writes it; returns its folder. */
export function cache(issues: unknown[] = []): string
{
	const dir = join(repo, ".test-cache");
	mkdirSync(dir, {
		recursive: true,
	});
	writeFileSync(join(dir, "issues.json"), JSON.stringify({
		repo: "o/r",
		trusted: ["o"],
		syncedAt: "x",
		issues,
	}));
	return dir;
}

/**
 * Runs a debt script in the repository. Both read what has landed on origin/stage (S308 AC 2: all of parity-debt.sh,
 * review-debt.sh's ceiling inside a run), so unless `land` is false the repository's HEAD is put there first, as if
 * every commit a test made had landed: these tests are about what the scripts count, not where it landed.
 */
export function debt(script = "review-debt.sh", args: string[] = [], extra: Record<string, string> = {}, land = true): { status: number | null;
	stdout: string }
{
	if (land)
	{
		git("update-ref", "refs/remotes/origin/stage", "HEAD");
	}
	const env: Record<string, string | undefined> = {
		...process.env,
		// The test's own issue cache (empty unless a test fills it), never the developer's .backlog-cache.
		BT_BACKLOG_CACHE: existsSync(join(repo, ".test-cache")) ? join(repo, ".test-cache") : cache(),
		...extra,
	};
	delete env.BT_AUDIT_LEDGER;
	const run = spawnSync("bash", [join(repo, "scripts", script), ...args], {
		cwd: repo,
		encoding: "utf8",
		env,
	});
	return {
		status: run.status,
		stdout: `${run.stdout}${run.stderr}`,
	};
}

/** Registers the hooks that give each test of the calling file its own temporary repository. */
export function useTempRepo(): void
{
	beforeEach(() =>
	{
		repo = mkdtempSync(join(tmpdir(), "review-debt-"));
	});

	afterEach(() =>
	{
		rmSync(repo, {
			recursive: true,
			force: true,
		});
	});
}

export function note(status: string, { ac = "1. It works.", source = "Feature: Standings" } = {}): string
{
	return `---\nid: S7\npriority: 3\nstatus: ${status}\n---\n\n**Gap:** none.\n\n**Source:** ${source}\n\n**Acceptance criteria**\n\n${ac}\n\n**Turn cap:** 5\n`;
}

export const STORIES = "docs/v3/backlog/stories";
export const BUGS = "docs/v3/backlog/bugs";
/** A bug note for issue #74 (bugs.ts): a status and a priority, nothing a debt script reads. */
export const bugNote = (status: string, priority: number) => `---\nid: B74\nissue: 74\ntitle: A bug\npriority: ${priority}\nstatus: ${status}\n---\n\nhttps://github.com/o/r/issues/74\n`;

/** `git mv`, as `pnpm backlog:build` moves a note: into its status folder, made if missing. */
export function move(from: string, to: string): void
{
	mkdirSync(dirname(join(repo, to)), {
		recursive: true,
	});
	git("mv", from, to);
}

/**
 * Story notes sit in status folders and move when their status changes (owner, 2026-11-17: "I would
 * like the backlog folder organization to put stories into folders by state"). Both debt scripts
 * match notes by story ID, so a move alone is not a story added or removed, while an edit made with
 * a move still counts, including from a base that still had the flat layout.
 */

export interface Report
{
	due: boolean;
	base: string;
	done: string[];
	inFlight: string[];
	events: { kind: string;
		id?: string;
		path?: string;
		adrs?: string[];
		done?: string[] }[];
}

export function report(script: string, args: string[] = []): Report
{
	const run = debt(script, ["--json", ...args]);
	expect(run.status, run.stdout).toBe(0);
	return JSON.parse(run.stdout) as Report;
}

/**
 * The debt scripts as they were at S163's base commit (9bebb01f), committed as fixtures (README there):
 * their text output must not change. Read from files, not `git show`, which fails in CI's depth-1 checkout.
 */
export const S163_BASE = join(VAULT, "fixtures/s163-base");
