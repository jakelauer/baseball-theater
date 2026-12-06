import { execFileSync } from "node:child_process";
import type { ExecFileSyncOptionsWithStringEncoding } from "node:child_process";
import {
	existsSync, mkdirSync, readFileSync, readdirSync, realpathSync, writeFileSync,
} from "node:fs";
import { join, resolve } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import { randomUUID } from "node:crypto";
import type { BacklogItem } from "../search.ts";
import type { Job } from "./store.ts";

const product = resolve(import.meta.dirname, "../../..");
export const target = "refs/heads/pilot-target";
const shell: ExecFileSyncOptionsWithStringEncoding = {
	encoding: "utf8",
	timeout: 15_000,
	stdio: ["ignore", "pipe", "pipe"],
};
// Fixture tools need the local toolchain but no inherited service credentials.
const env = {
	PATH: process.env.PATH,
	LANG: process.env.LANG,
	GIT_CONFIG_NOSYSTEM: "1",
	GIT_CONFIG_GLOBAL: "/dev/null",
};
const itemIds = ["S1", "S2", "S3", "S4", "S5"];

export function git(repo: string, ...args: string[]): string
{
	return execFileSync("git", ["-c", "core.hooksPath=/dev/null", "-C", repo, ...args], {
		...shell,
		env,
	}).trim();
}

export function ref(repo: string, name: string): string | undefined
{
	try
	{
		return git(repo, "rev-parse", "--verify", "--quiet", name);
	}
	catch (error)
	{
		if ((error as { status?: number }).status === 1)
		{
			return undefined;
		}
		throw error;
	}
}

export function ancestors(repo: string, older: string, newer: string): boolean
{
	try
	{
		git(repo, "merge-base", "--is-ancestor", older, newer);
		return true;
	}
	catch (error)
	{
		if ((error as { status?: number }).status === 1)
		{
			return false;
		}
		throw error;
	}
}

export function initialize(path: string): string
{
	const root = resolve(path);
	mkdirSync(root, {
		recursive: true,
		mode: 0o700,
	});
	if (readdirSync(root).length)
	{
		throw new Error("init requires an empty disposable directory");
	}
	const repo = join(root, "repo");
	mkdirSync(repo);
	git(repo, "init", "-q", "--initial-branch", "bootstrap");
	git(repo, "config", "user.name", "Baseball Theater Fixture");
	git(repo, "config", "user.email", "fixture@example.test");
	git(repo, "config", "commit.gpgsign", "false");
	const marker = randomUUID();
	git(repo, "config", "bt.fixture", marker);
	writeFileSync(join(repo, ".gitignore"), ".claude/worktrees/\n.env.worktree\n");
	mkdirSync(join(repo, "features"));
	for (const id of itemIds)
	{
		writeFileSync(join(repo, fileFor(id)), "export const values = [];\n");
	}
	writeFileSync(join(repo, "acceptance.mjs"), `
import assert from "node:assert/strict";
import test from "node:test";
const id = process.env.BT_FIXTURE_ITEM;
test("provides 120 unique, ordered values", async () => {
  const { values } = await import(\`./features/\${id}.mjs\`);
  assert.deepEqual(values, Array.from({length: 120}, (_, index) => index));
});
`.trimStart());
	git(repo, "add", ".");
	git(repo, "commit", "-qm", "Initialize disposable test product");
	git(repo, "branch", "pilot-target");
	writeFileSync(join(root, "fixture-id"), marker, {
		mode: 0o600,
	});
	return root;
}

function fileFor(id: string): string
{
	if (!itemIds.includes(id))
	{
		throw new Error(`unknown fixture item ${id}`);
	}
	return `features/${id}.mjs`;
}

/** A deterministic stand-in for the backlog source. Admission still evaluates these items. */
export function items(): BacklogItem[]
{
	return itemIds.map((id, index) => ({
		id,
		kind: "story",
		status: "todo",
		priority: index,
		title: `Prepare ${id}`,
		dependsOn: id === "S4" ? ["S3"] : [],
		preferAfter: [],
		design: [],
		scopeFiles: [fileFor(id)],
		source: null,
		note: "fixture",
		body: "Export exactly the integers 0 through 119 in order and document the exported values.",
	}));
}

export class Fixture
{
	readonly root: string;
	readonly repo: string;
	readonly delayMs: number;

	constructor(path: string, delayMs = 0)
	{
		this.root = realpathSync(path);
		this.repo = join(this.root, "repo");
		this.delayMs = delayMs;
		const marker = readFileSync(join(this.root, "fixture-id"), "utf8");
		if (!marker || git(this.repo, "rev-parse", "--show-toplevel") !== this.repo || git(this.repo, "config", "--get", "bt.fixture") !== marker
			|| git(this.repo, "remote") || !ref(this.repo, target))
		{
			throw new Error("the controller requires its own disposable Git repository without remotes");
		}
	}

	path(job: Job): string
	{
		return join(this.repo, ".claude/worktrees", job.id);
	}

	head(job: Job): string
	{
		const path = this.path(job);
		if (git(path, "status", "--porcelain"))
		{
			throw new Error("item worktree is dirty; inspect it before retrying");
		}
		return git(path, "rev-parse", "HEAD");
	}

	worktree(job: Job): string
	{
		execFileSync("bash", [join(product, "scripts/worktree-for.sh"), "--no-install", job.id, job.base], {
			...shell,
			cwd: this.repo,
			env,
		});
		return this.head(job);
	}

	workerKey(job: Job): string
	{
		return `fixture:${job.id}:${job.fixes}:${job.head}`;
	}

	completedWork(job: Job): string | undefined
	{
		const path = this.path(job);
		const head = this.head(job);
		if (head === job.head)
		{
			return undefined;
		}
		if (git(path, "log", "-1", "--format=%b") === this.workerKey(job) && git(path, "rev-parse", "HEAD^") === job.head)
		{
			return head;
		}
		throw new Error("worker head changed without a matching attempt");
	}

	workRequest(job: Job): ReviewRequest
	{
		return {
			cwd: this.path(job),
			model: "sonnet",
			effort: "medium",
			prompt: JSON.stringify({
				path: fileFor(job.id),
				before: readFileSync(join(this.path(job), fileFor(job.id)), "utf8"),
				acceptance: items().find((item) => item.id === job.id)!.body,
				findings: job.findings ?? [],
			}),
		};
	}

	async implement(job: Job, signal: AbortSignal, proposed?: string): Promise<string>
	{
		const already = this.completedWork(job);
		if (already)
		{
			return already;
		}
		await delay(this.delayMs, undefined, {
			signal,
		});
		if (job.id === "S3")
		{
			throw new Error("owner decision required for S3");
		}
		const path = this.path(job);
		const introduction = job.fixes ? "/** Ordered values exposed to the fixture. */\n" : "";
		const content = proposed ?? introduction + "export const values = [\n"
			+ Array.from({
				length: 120,
			}, (_, index) => `  ${index},\n`).join("") + "];\n";
		// The acceptance test imports this module. Only allow a comment and a literal array, never executable expressions.
		if (content.length > 16_384 || !/^\s*(?:\/\*\* [\w .,;:!?-]+ \*\/\s*)?export\s+const\s+values\s*=\s*\[[\d,\s]*\]\s*;?\s*$/.test(content))
		{
			throw new Error("worker replacement is outside the fixture module grammar");
		}
		writeFileSync(join(path, fileFor(job.id)), content);
		git(path, "add", "--", fileFor(job.id));
		git(path, "commit", "-qm", job.fixes ? "Document exported values" : "Implement fixture acceptance criterion", "-m", this.workerKey(job));
		return this.head(job);
	}

	verify(job: Job): void
	{
		const path = this.path(job);
		if (this.head(job) !== job.head)
		{
			throw new Error("verification head moved");
		}
		execFileSync(process.execPath, ["--test", "acceptance.mjs"], {
			...shell,
			cwd: path,
			env: {
				...env,
				BT_FIXTURE_ITEM: job.id,
			},
		});
		if (this.head(job) !== job.head)
		{
			throw new Error("worktree changed during verification");
		}
	}

	review(job: Job): ReviewState
	{
		return JSON.parse(this.planner(job, "next")) as ReviewState;
	}

	reviewer(job: Job, state: ReviewState, slot: string): ReviewReport
	{
		const assignment = state.jobs.find((item) => item.id === slot)!;
		const source = readFileSync(join(this.path(job), fileFor(job.id)), "utf8");
		const findings: ReviewReport["findings"] = assignment.slices.includes("docs") && !source.startsWith("/**")
			? [{
				severity: "real",
				evidence: `${fileFor(job.id)}:1 exported values need documentation`,
			}]
			: [];
		return {
			reviewer: `fixture:${state.id}:${slot}`,
			covered: assignment.slices,
			findings,
		};
	}

	request(job: Job, state: ReviewState, slot: string): ReviewRequest
	{
		const lane = JSON.parse(this.planner(job, "brief", slot)) as { job: ReviewState["jobs"][number];
			files: { path: string }[] };
		const paths = slot === "database" ? lane.files.map((file) => file.path) : [];
		const path = this.path(job);
		return {
			cwd: path,
			model: lane.job.model,
			effort: lane.job.effort,
			prompt: JSON.stringify({
				lane,
				acceptance: items().find((item) => item.id === job.id)!.body,
				diff: git(path, "--literal-pathspecs", "diff", "--no-ext-diff", "--no-textconv", state.base, state.head, "--", ...paths),
				rules: readFileSync(join(product, ".claude/agents", slot === "database" ? "db-reviewer.md" : "pre-pr-reviewer.md"), "utf8"),
			}),
		};
	}

	record(job: Job, state: ReviewState, slot: string, report: ReviewReport): void
	{
		const path = join(this.root, `report-${job.id}.json`);
		writeFileSync(path, JSON.stringify({
			...report,
			plan: state.id,
			slot,
		}), {
			mode: 0o600,
		});
		this.planner(job, "record", slot, path);
	}

	mergeBase(job: Job): string
	{
		const path = this.path(job);
		const gitDir = git(path, "rev-parse", "--absolute-git-dir");
		if (existsSync(join(gitDir, "MERGE_HEAD")))
		{
			git(path, "merge", "--abort");
		}
		const next = job.retarget!;
		const head = this.head(job);
		if (ancestors(path, next, head))
		{
			return head;
		}
		if (head !== job.head)
		{
			throw new Error("unexpected head while integrating updated target");
		}
		try
		{
			git(path, "merge", "--no-edit", next);
		}
		catch (error)
		{
			if (existsSync(join(gitDir, "MERGE_HEAD")))
			{
				git(path, "merge", "--abort");
			}
			throw error;
		}
		return this.head(job);
	}

	private planner(job: Job, action: string, ...args: string[]): string
	{
		const brief = join(this.root, `brief-${job.id}.txt`);
		writeFileSync(brief, items().find((item) => item.id === job.id)!.body, {
			mode: 0o600,
		});
		return execFileSync("python3", ["-B", join(product, "scripts/claude-review/review.py"), "--repo", this.path(job),
			"--context", brief, action, job.base, ...args], shell);
	}
}

export interface ReviewState
{
	id: string;
	head: string;
	base: string;
	pending: string[];
	reports: Record<string, ReviewReport>;
	jobs: { id: string;
		model: string;
		effort: string;
		slices: string[] }[];
	state: "pending" | "complete" | "changes-requested";
}

export interface ReviewRequest
{
	cwd: string;
	model: string;
	effort: string;
	prompt: string;
}
export interface ModelEvidence
{
	usage?: Record<string, number>;
	duration_ms?: number;
	model?: string;
}
export interface ReviewReport extends ModelEvidence
{
	reviewer: string;
	covered: string[];
	findings: { severity: "real" | "nit" | "later";
		evidence: string }[];
}
export type ReviewExecutor = (request: ReviewRequest, signal: AbortSignal) => Promise<ReviewReport>;
export type WorkExecutor = (request: ReviewRequest, signal: AbortSignal) => Promise<ModelEvidence & { content: string;
	session: string }>;
