/**
 * The two record layouts S293's tests run every tool against (test-only; nothing outside tests imports it):
 * today's, a product repository holding its records in docs/v3/, and the separate one, a pair of repositories,
 * product and backlog, with a bare repository standing in for the backlog's origin. Each copies the real tools
 * (scripts/audit.sh, the debt and gate scripts, scripts/lib/, the backlog tool's modules) into the product
 * repository, so they run as they would in a checkout, and resolves `yaml` through the real repository's
 * node_modules. No network: every remote is a local path.
 */

import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import {
	chmodSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, readdirSync, readFileSync, realpathSync, rmSync, symlinkSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { FROZEN_AUDIT_SHA256, LEDGER_MARKER } from "./ledger.ts";
import { scrubBacklogEnv } from "./test-setup.ts";

export const VAULT = import.meta.dirname;
export const SCRIPTS = join(VAULT, "..");
export const ROOT = join(SCRIPTS, "..");

/** The frozen ledger a fixture starts from: its marker and nothing below it. */
export const FROZEN = `# Ledger\n\n${LEDGER_MARKER}\n`;
/**
 * Its SHA-256, which a fixture's copy of ledger.ts pins as FROZEN_AUDIT_SHA256 ({@link copyTools}), so the fast check
 * (`cli.ts check --backlog-only`) passes on the fixture's own frozen ledger with no test seam in the real tools.
 */
export const FROZEN_SHA256 = createHash("sha256").update(FROZEN).digest("hex");
/** A frame note every fixture's notes folder holds, so `cli.ts build` and `check` have notes to read. */
export const FRAME_NOTE = "## Current baseline\n\nThe baseline.\n";
/** Frame note 00, the backlog's rules, which stays in the product tree in both layouts (only its review log moves). */
export const RULES_NOTE = "# Rules\n\nThe rules.\n";

/** A fresh temporary folder (real path, so git's and node's answers name it alike). */
export function tmp(prefix: string): string
{
	return realpathSync(mkdtempSync(join(tmpdir(), prefix)));
}

/** The identity and quiet settings every git call in a fixture uses, as environment (so commit.ts's own git calls have them too). */
export const GIT_ENV: Record<string, string> = {
	GIT_AUTHOR_NAME: "T",
	GIT_AUTHOR_EMAIL: "t@e",
	GIT_COMMITTER_NAME: "T",
	GIT_COMMITTER_EMAIL: "t@e",
	GIT_CONFIG_NOSYSTEM: "1",
	GIT_CONFIG_GLOBAL: "/dev/null",
};

/** Runs git in `cwd`; throws with its stderr on failure. */
export function gitIn(cwd: string, ...args: string[]): string
{
	const r = spawnSync("git", ["-c", "core.hooksPath=/dev/null", "-c", "commit.gpgsign=false", "-c", "init.defaultBranch=main", ...args], {
		cwd,
		encoding: "utf8",
		env: {
			...process.env,
			...GIT_ENV,
		},
	});
	if (r.status !== 0)
	{
		throw new Error(`git ${args.join(" ")} in ${cwd}: ${r.stderr}`);
	}
	return r.stdout.trim();
}

/** Writes `text` at `path` under `dir`, making folders. */
export function writeIn(dir: string, path: string, text: string): void
{
	mkdirSync(dirname(join(dir, path)), {
		recursive: true,
	});
	writeFileSync(join(dir, path), text);
}

/** Commits everything in `dir`; returns the commit's full sha. */
export function commitIn(dir: string, message: string): string
{
	gitIn(dir, "add", "-A");
	gitIn(dir, "commit", "-q", "--allow-empty", "-m", message);
	return gitIn(dir, "rev-parse", "HEAD");
}

/** Copies the tools under test into `product` (scripts/…), with node_modules linked to the real repository's. */
export function copyTools(product: string): void
{
	mkdirSync(join(product, "scripts/lib"), {
		recursive: true,
	});
	mkdirSync(join(product, "scripts/backlog-vault"), {
		recursive: true,
	});
	for (const f of ["audit.sh", "review-debt.sh", "parity-debt.sh", "review-gate.sh"])
	{
		copyFileSync(join(SCRIPTS, f), join(product, "scripts", f));
	}
	for (const f of readdirSync(join(SCRIPTS, "lib")))
	{
		copyFileSync(join(SCRIPTS, "lib", f), join(product, "scripts/lib", f));
	}
	for (const f of readdirSync(VAULT).filter((n) => n.endsWith(".ts") && !n.endsWith(".test.ts")))
	{
		copyFileSync(join(VAULT, f), join(product, "scripts/backlog-vault", f));
	}
	// The copy's frozen ledger is the fixture's (FROZEN), so its pinned hash is FROZEN's.
	const ledgerTs = join(product, "scripts/backlog-vault/ledger.ts");
	const source = readFileSync(ledgerTs, "utf8");
	if (!source.includes(FROZEN_AUDIT_SHA256))
	{
		throw new Error("ledger.ts no longer holds FROZEN_AUDIT_SHA256's value to pin");
	}
	writeFileSync(ledgerTs, source.replace(FROZEN_AUDIT_SHA256, FROZEN_SHA256));
	symlinkSync(join(ROOT, "node_modules"), join(product, "node_modules"));
	// The repository's own .backlog ignore lines (S293), so a fixture ignores the backlog checkout as a checkout does.
	const backlogIgnores = readFileSync(join(ROOT, ".gitignore"), "utf8").split("\n").filter((line) => line.startsWith(".backlog"));
	writeIn(product, ".gitignore", `node_modules\n${backlogIgnores.join("\n")}\n`);
	writeIn(product, "package.json", "{\"type\":\"module\",\"scripts\":{\"verify\":\"x\"}}\n");
	writeIn(product, "docs/v3/FEATURES.md", "# Features\n\n| Feature |\n|---|\n| Standings |\n");
	writeIn(product, "docs/v3/INTENT.md", "# Intent\n");
	writeIn(product, "docs/v3/backlog/frame/00 Rules.md", RULES_NOTE);
}

/** A fixture: where the product checkout is, the backlog checkout and its origin (separate only), and the environment tools run with. */
export interface Layout
{
	kind: "inline" | "separate";
	product: string;
	/** The folder holding AUDIT.md: docs/v3 under `product`, or the backlog checkout. */
	records: string;
	backlog?: string;
	remote?: string;
	env: Record<string, string | undefined>;
	/** Everything to remove afterwards. */
	cleanup: () => void;
}

/** The environment a fixture's tools run with: no developer settings leak in. */
function baseEnv(cache: string): Record<string, string | undefined>
{
	const env: Record<string, string | undefined> = {
		...process.env,
		...GIT_ENV,
		BT_BACKLOG_CACHE: cache,
		BT_BACKLOG_PUSH_BACKOFF_MS: "10",
	};
	delete env.BT_STAGE_REF;
	return scrubBacklogEnv(env);
}

/** An empty issue cache, so no reader touches the developer's. */
function emptyCache(dir: string): string
{
	writeIn(dir, "cache/issues.json", JSON.stringify({
		repo: "o/r",
		trusted: ["o"],
		syncedAt: "x",
		issues: [],
	}));
	return join(dir, "cache");
}

/** Today's layout: one product repository (branch `stage`) holding the tools and docs/v3/AUDIT.md. */
export function inlineLayout(files: Record<string, string> = {}): Layout
{
	const root = tmp("bt-inline-");
	const product = join(root, "product");
	mkdirSync(product);
	gitIn(product, "init", "-q", "-b", "stage");
	copyTools(product);
	writeIn(product, "docs/v3/AUDIT.md", FROZEN);
	writeIn(product, "docs/v3/backlog/frame/01 Current baseline.md", FRAME_NOTE);
	for (const [p, t] of Object.entries(files))
	{
		writeIn(product, `docs/v3/${p}`, t);
	}
	commitIn(product, "base");
	return {
		kind: "inline",
		product,
		records: join(product, "docs/v3"),
		env: baseEnv(emptyCache(root)),
		cleanup: () => rmSync(root, {
			recursive: true,
			force: true,
		}),
	};
}

/**
 * The separate layout: a product repository (branch `stage`) with the tools and docs but no records, and a backlog
 * checkout (branch `main`, AUDIT.md at its top) cloned from a bare origin, found through `BT_BACKLOG_DIR`. `files`
 * are written in the backlog checkout (paths as there: `audit/…`, `frame/…`). Writers run with
 * `BT_BACKLOG_TOOL_DEV=1` unless a test drops it to test the guard.
 */
export function separateLayout(files: Record<string, string> = {}): Layout
{
	const root = tmp("bt-separate-");
	const product = join(root, "product");
	const remote = join(root, "backlog.git");
	const backlog = join(root, "backlog");
	mkdirSync(product);
	gitIn(product, "init", "-q", "-b", "stage");
	copyTools(product);
	commitIn(product, "base");
	gitIn(root, "init", "-q", "--bare", "-b", "main", remote);
	gitIn(root, "clone", "-q", remote, backlog);
	gitIn(backlog, "checkout", "-q", "-b", "main");
	writeIn(backlog, "AUDIT.md", FROZEN);
	writeIn(backlog, "frame/01 Current baseline.md", FRAME_NOTE);
	for (const [p, t] of Object.entries(files))
	{
		writeIn(backlog, p, t);
	}
	commitIn(backlog, "records");
	gitIn(backlog, "push", "-q", "-u", "origin", "main");
	return {
		kind: "separate",
		product,
		records: backlog,
		backlog,
		remote,
		env: {
			...baseEnv(emptyCache(root)),
			BT_BACKLOG_DIR: backlog,
			BT_BACKLOG_TOOL_DEV: "1",
		},
		cleanup: () => rmSync(root, {
			recursive: true,
			force: true,
		}),
	};
}

/** A command's outcome. */
export interface Ran
{
	status: number | null;
	stdout: string;
	stderr: string;
}

/** Runs `cmd args` in the fixture's product checkout with its environment (plus `extra`; an undefined value removes a variable). */
export function runIn(layout: Layout, cmd: string, args: string[], extra: Record<string, string | undefined> = {}, input?: string): Ran
{
	const env = {
		...layout.env,
		...extra,
	};
	for (const [k, v] of Object.entries(extra))
	{
		if (v === undefined)
		{
			delete env[k];
		}
	}
	const r = spawnSync(cmd, args, {
		cwd: layout.product,
		encoding: "utf8",
		env,
		...(input === undefined ? {} : {
			input,
		}),
	});
	return {
		status: r.status,
		stdout: r.stdout,
		stderr: r.stderr,
	};
}

/** `bash -c '<script>'` in the product checkout, with scripts/lib's helpers sourced first. */
export function shellIn(layout: Layout, script: string, extra: Record<string, string | undefined> = {}): Ran
{
	return runIn(layout, "bash", ["-c", `. scripts/lib/checks.sh; ${script}`], extra);
}

/**
 * S294's cut, as a test performs it on today's layout (`inline`): a backlog repository whose history replays each
 * product commit that touched the records (docs/v3/AUDIT.md and docs/v3/audit/, `docs/v3/` dropped from their
 * paths), in order, and a migration/anchors.tsv naming, for each fragment, the product commit that added it. The
 * product repository is left as it is, so the same product commits answer in both layouts; the separate fixture
 * finds the backlog through BT_BACKLOG_DIR, which comes first. Returns the separate layout (sharing `inline`'s
 * product checkout and cleanup).
 */
export function cut(inline: Layout): Layout
{
	const root = dirname(inline.product);
	const remote = join(root, "cut.git");
	const backlog = join(root, "cut");
	gitIn(root, "init", "-q", "--bare", "-b", "main", remote);
	gitIn(root, "clone", "-q", remote, backlog);
	gitIn(backlog, "checkout", "-q", "-b", "main");
	const commits = gitIn(inline.product, "log", "--reverse", "--format=%H", "--", "docs/v3/AUDIT.md", "docs/v3/audit").split("\n").filter(Boolean);
	const anchors: string[] = [];
	for (const c of commits)
	{
		for (const f of readdirSync(backlog).filter((n) => n !== ".git"))
		{
			rmSync(join(backlog, f), {
				recursive: true,
				force: true,
			});
		}
		const tar = spawnSync("bash", ["-c", `git -C ${JSON.stringify(inline.product)} archive ${c} docs/v3/AUDIT.md $(git -C ${JSON.stringify(inline.product)} ls-tree --name-only ${c} -- docs/v3/audit) | tar -x --strip-components=2 -C ${JSON.stringify(backlog)}`], {
			encoding: "utf8",
		});
		if (tar.status !== 0)
		{
			throw new Error(`replaying ${c}: ${tar.stderr}`);
		}
		commitIn(backlog, `records at ${c.slice(0, 8)}`);
	}
	for (const path of gitIn(inline.product, "ls-tree", "-r", "--name-only", "HEAD", "--", "docs/v3/audit").split("\n").filter(Boolean))
	{
		const added = gitIn(inline.product, "log", "--diff-filter=A", "--format=%H", "--", path).split("\n").filter(Boolean).at(-1);
		anchors.push(`${path.slice("docs/v3/".length)}\t${added}`);
	}
	writeIn(backlog, "migration/anchors.tsv", `# fragment\tproduct commit\n${anchors.join("\n")}\n`);
	commitIn(backlog, "the cut's anchors");
	gitIn(backlog, "push", "-q", "-u", "origin", "main");
	return {
		kind: "separate",
		product: inline.product,
		records: backlog,
		backlog,
		remote,
		env: {
			...inline.env,
			BT_BACKLOG_DIR: backlog,
			BT_BACKLOG_TOOL_DEV: "1",
		},
		cleanup: inline.cleanup,
	};
}

/**
 * Puts the product checkout's HEAD at origin/stage, as if it had landed (S308 AC 2): parity-debt.sh, and review-debt.sh's
 * ceiling inside a run, count only what is on origin/stage, so a test running them on the fixture's own commits calls
 * this first.
 */
export function landed(layout: Layout): void
{
	gitIn(layout.product, "update-ref", "refs/remotes/origin/stage", "HEAD");
}

/** A story body with a fields block, as audit.sh records it. */
export function storyBody(text: string, priority = 4): string
{
	return `**Gap:** ${text}\n\n**Source:** Feature: Standings\n\n**Acceptance criteria**\n\n1. ${text}\n\n### Backlog fields\n\n\`\`\`yaml\npriority: ${priority}\nscope_files:\n  - "x/"\n\`\`\`\n`;
}

/** Writes a passing grader for `id` into the product checkout (committed by the caller). */
export function passingGrader(layout: Layout, id: string): void
{
	writeIn(layout.product, `scripts/verify-${id}.sh`, `#!/usr/bin/env bash\ncd "$(dirname "$0")/.."\nsource scripts/lib/checks.sh\ncheck 1 "it holds"\nreport "verify-${id}"\nexit $?\n`);
	chmodSync(join(layout.product, `scripts/verify-${id}.sh`), 0o755);
}

/** The newest file under the fixture's records folder whose name ends `-<id>-<kind>.md`, as a path relative to `records`. */
export function newestRecord(layout: Layout, id: string, kind: string): string | undefined
{
	const dir = join(layout.records, "audit");
	if (!existsSync(dir))
	{
		return undefined;
	}
	const all = readdirSync(dir, {
		recursive: true,
	}).map(String).filter((p) => p.endsWith(`-${id}-${kind}.md`)).sort((a, b) => (a.split("/").at(-1)! < b.split("/").at(-1)! ? -1 : 1));
	return all.at(-1) === undefined ? undefined : `audit/${all.at(-1)}`;
}

/**
 * A time zone whose calendar date differs from UTC's at `now` (B938, #938): UTC+14 from 11:00 UTC on (its date is
 * tomorrow's from 10:00), UTC−12 before then (yesterday's until 12:00), so whatever the hour local and UTC dates
 * disagree, and the chosen zone's own midnight is at least an hour away, so a test's date doesn't turn mid-run. A
 * test that runs `scripts/audit.sh` with `TZ` set to it reproduces, on any machine at any time of day, the
 * evening-on-Pacific-time mismatch the issue saw; CI runs in UTC, where the two dates always agree and a test mixing
 * them passes by luck.
 */
export function offDateZone(now = new Date()): string
{
	return now.getUTCHours() >= 11 ? "Etc/GMT-14" : "Etc/GMT+12";
}

/**
 * The date `scripts/audit.sh` heads an entry with: the UTC date, whatever `TZ` it runs under, as its fragment folder
 * and `Captured (UTC)` stamp are (B948, #948; until then the heading took the local date). `answers --review <date>`
 * looks a review up by that heading, so a test passes this date.
 */
export function ledgerDate(now = new Date()): string
{
	return now.toISOString().slice(0, 10);
}
