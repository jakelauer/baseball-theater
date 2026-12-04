/**
 * scripts/review-gate.sh's words (S156 AC 13): a due review starts beside a parallel run's in-flight
 * items, never pausing them, and a blocked one points at the ledger's fragments, not at the frozen
 * AUDIT.md. Its Stop loop guard (B481) lets a forced turn stop once per HEAD + due set in Claude Code
 * and in Cursor, which runs the same hook but sends `loop_count` instead of `stop_hook_active`, and since
 * 2026-11-24 it blocks at most once per HEAD + due set even across unforced turns (owner, 2026-11-24: "Do all 6
 * token savers"). Since S294 it never scans open pull requests for a review entry waiting to merge: records are
 * committed straight to the backlog repository, so every due review is asked for and `gh` is never called.
 * Runs the real gate in a clean throwaway repository whose debt scripts, ledger CLI and `gh` are stubs.
 */
import { spawnSync } from "node:child_process";
import {
	chmodSync, copyFileSync, existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import {
	afterEach, beforeEach, describe, expect, it,
} from "vitest";

const GATE = join(dirname(fileURLToPath(import.meta.url)), "../review-gate.sh");

let repo = "";
let bin = "";

function write(path: string, text: string, exec = false): void
{
	mkdirSync(dirname(join(repo, path)), {
		recursive: true,
	});
	writeFileSync(join(repo, path), text);
	if (exec) chmodSync(join(repo, path), 0o755);
}

/**
 * What the stub debt scripts answer: `events` (the `--json` event kinds now), `since` (those `--json --since <sha>`
 * reports), `done`, `jsonFails`, and `cantRead` (the stderr line of an exit 2: the script couldn't read its inputs).
 */
interface Debt
{
	events?: string[];
	since?: string[];
	done?: string[];
	jsonFails?: boolean;
	cantRead?: string;
}

/** A stub debt script: due with its text when `due`, else clear; `--json` (and `--since`) answer as `debt` says. */
function debtScript(due: boolean, label: string, debt: Debt): string
{
	if (debt.cantRead !== undefined) return `#!/bin/sh\necho '${debt.cantRead}' >&2\nexit 2\n`;
	if (!due) return "#!/bin/sh\nexit 0\n";
	const json = (kinds: string[]) => JSON.stringify({
		due: true,
		done: debt.done ?? [],
		events: kinds.map((kind) => ({
			kind,
		})),
	});
	const jsonBranch = debt.jsonFails
		? "if [ \"$1\" = \"--json\" ]; then exit 2; fi\n"
		: `if [ "$1" = "--json" ] && [ "$2" = "--since" ]; then echo '${json(debt.since ?? [])}'; exit 0; fi\nif [ "$1" = "--json" ]; then echo '${json(debt.events ?? ["inserted"])}'; exit 0; fi\n`;
	return `#!/bin/sh\n${jsonBranch}echo '${label}'\nexit 1\n`;
}


const git = (...args: string[]) => spawnSync("git", ["-c", "user.name=T", "-c", "user.email=t@e", "-c", "core.hooksPath=/dev/null", ...args], {
	cwd: repo,
	encoding: "utf8",
}).stdout.trim();

/** A clean repository holding the gate, stub debt scripts and a ledger CLI answering `blocked`. */
function world(reviewDue: boolean, blocked: string, debt: Debt = {}, parity?: Debt): void
{
	copyFileSync(GATE, join(mkdirOf("scripts/review-gate.sh"), "review-gate.sh"));
	copyFileSync(join(dirname(GATE), "lib/backlog-dir.sh"), join(mkdirOf("scripts/lib/backlog-dir.sh"), "backlog-dir.sh"));
	write("scripts/review-debt.sh", debtScript(reviewDue, "A backlog review is due: 6 stories done.", debt), true);
	write("scripts/parity-debt.sh", debtScript(parity !== undefined, "A doc parity review is due.", parity ?? {}), true);
	write("scripts/backlog-vault/cli.ts", `const kind = process.argv.at(-1); console.log(kind === ${JSON.stringify(blocked)} ? "blocked" : "clear");\n`);
	write("docs/v3/AUDIT.md", "# Ledger\n");
	git("init", "-q");
	git("add", "-A");
	git("commit", "-qm", "base");
}

function mkdirOf(path: string): string
{
	const dir = dirname(join(repo, path));
	mkdirSync(dir, {
		recursive: true,
	});
	return dir;
}

/** Where the stub `gh` records each call it gets: the gate must make none (S294). */
const ghLog = () => join(bin, "gh.log");

/** A stub `gh` on PATH that only records its arguments and fails, as `gh` does offline. */
function recordingGh(): void
{
	writeFileSync(join(bin, "gh"), `#!/bin/sh\necho "$@" >> ${JSON.stringify(ghLog())}\nexit 1\n`);
	chmodSync(join(bin, "gh"), 0o755);
}

/** The fake `gh` lives outside the repository, which must stay clean for the gate to speak. */
const env = () => ({
	...process.env,
	PATH: `${bin}:${process.env.PATH ?? ""}`,
});

const prompt = () => spawnSync("bash", [join(repo, "scripts/review-gate.sh"), "prompt"], {
	cwd: repo,
	encoding: "utf8",
	input: "",
	env: env(),
}).stdout;

const stop = (input: object) => spawnSync("bash", [join(repo, "scripts/review-gate.sh"), "stop"], {
	cwd: repo,
	encoding: "utf8",
	input: JSON.stringify(input),
	env: env(),
}).stdout;

beforeEach(() =>
{
	repo = mkdtempSync(join(tmpdir(), "review-gate-"));
	bin = mkdtempSync(join(tmpdir(), "review-gate-bin-"));
	recordingGh();
});

afterEach(() =>
{
	for (const dir of [repo, bin])
	{
		rmSync(dir, {
			recursive: true,
			force: true,
		});
	}
});

describe("review-gate.sh prompt", () =>
{
	it("starts a due review beside a parallel run's in-flight items instead of before any story continues", () =>
	{
		world(true, "none");
		const out = prompt();
		expect(out).toContain("BACKLOG REVIEW");
		expect(out).toContain("beside the in-flight items and never pauses them");
		expect(out).not.toContain("before starting or continuing any story");
	});

	it("points a blocked review's questions at its ledger fragment in the backlog checkout, not at the frozen AUDIT.md", () =>
	{
		world(false, "parity");
		const out = prompt();
		expect(out).toContain("Blocked, waiting for the owner's answers");
		expect(out).toContain("a fragment under the backlog checkout's audit/");
		expect(out).not.toContain("AUDIT.md");
	});
});

describe("review-gate.sh stop loop guard", () =>
{
	it("lets Claude Code stop after one forced turn that committed no review", () =>
	{
		world(true, "none");
		expect(stop({
			stop_hook_active: false,
		})).toContain("\"decision\":\"block\"");
		expect(stop({
			stop_hook_active: true,
		})).toBe("");
	});

	it("lets Cursor stop after one forced turn that committed no review (B481)", () =>
	{
		world(true, "none");
		expect(stop({
			status: "completed",
			loop_count: 0,
		})).toContain("\"decision\":\"block\"");
		expect(stop({
			status: "completed",
			loop_count: 1,
		})).toBe("");
	});

	it("still blocks a forced Cursor turn the gate has not yet blocked for this HEAD and due set", () =>
	{
		world(true, "none");
		expect(stop({
			status: "completed",
			loop_count: 3,
		})).toContain("\"decision\":\"block\"");
	});

	it("blocks at most once per HEAD and due set, not at every turn's end (owner, 2026-11-24: \"Do all 6 token savers\")", () =>
	{
		world(true, "none");
		expect(stop({
			stop_hook_active: false,
		})).toContain("\"decision\":\"block\"");
		expect(stop({
			stop_hook_active: false,
		})).toBe("");
	});
});

describe("review-gate.sh with records committed straight to the backlog repository (S294)", () =>
{
	it("asks for every due review without scanning open pull requests", () =>
	{
		world(true, "none", {
			events: ["count"],
		}, {
			events: ["inserted"],
		});
		const out = prompt();
		expect(out).toContain("BACKLOG REVIEW");
		expect(out).toContain("DOC PARITY REVIEW");
		expect(out).toContain("pushed to the backlog repository");
		expect(out).not.toContain("pull request into stage");
		expect(existsSync(ghLog())).toBe(false);
	});

	it("with no backlog checkout asks for no review, says how to clone one, and never blocks Stop", () =>
	{
		world(true, "none", {
			events: ["count"],
		});
		git("rm", "-q", "docs/v3/AUDIT.md");
		git("commit", "-qm", "no records");
		expect(prompt()).toContain("pnpm backlog:clone");
		expect(prompt()).not.toContain("BACKLOG REVIEW");
		expect(stop({
			stop_hook_active: false,
		})).toBe("");
	});
});

describe("review-gate.sh when a debt script can't read its inputs (S308 fix round 1)", () =>
{
	// S308 made both debt scripts exit 2 with no origin/stage ref; only exit 1 means a review is due.
	it("prompt warns in one line that parity debt can't be read and asks for no doc parity review", () =>
	{
		world(false, "none", {}, {
			cantRead: "parity: no origin/stage ref",
		});
		const out = prompt();
		expect(out).toContain("review-gate: doc parity debt can't be read: parity: no origin/stage ref");
		expect(out).not.toContain("DOC PARITY REVIEW");
		expect(out).not.toContain("Review debt is due");
	});

	it("prompt warns in one line that backlog review debt can't be read and asks for no backlog review", () =>
	{
		world(false, "none", {
			cantRead: "review: no origin/stage ref",
		});
		const out = prompt();
		expect(out).toContain("review-gate: backlog review debt can't be read: review: no origin/stage ref");
		expect(out).not.toContain("BACKLOG REVIEW");
		expect(out).not.toContain("Review debt is due");
	});

	it("stop never blocks on a debt script that can't read its inputs", () =>
	{
		world(false, "none", {
			cantRead: "review: no origin/stage ref",
		}, {
			cantRead: "parity: no origin/stage ref",
		});
		expect(stop({
			stop_hook_active: false,
		})).toBe("");
	});

	it("still asks for a due review beside one whose debt can't be read", () =>
	{
		world(true, "none", {}, {
			cantRead: "parity: no origin/stage ref",
		});
		const out = prompt();
		expect(out).toContain("BACKLOG REVIEW");
		expect(out).toContain("review-gate: doc parity debt can't be read");
		expect(out).not.toContain("DOC PARITY REVIEW");
	});
});
