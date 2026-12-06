import {
	execFileSync, spawn, spawnSync,
} from "node:child_process";
import {
	mkdtempSync, readFileSync, rmSync, writeFileSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { setTimeout as delay } from "node:timers/promises";
import {
	afterEach, describe, expect, it, vi,
} from "vitest";
import { claudeAuth, claudeReviewer } from "./orchestrator/claude.ts";
import { main } from "./orchestrator/cli.ts";
import { drive } from "./orchestrator/controller.ts";
import {
	Fixture, git, initialize, ref, target,
} from "./orchestrator/fixture.ts";
import { Store } from "./orchestrator/store.ts";

const cli = join(import.meta.dirname, "orchestrator/cli.ts");
const roots: string[] = [];

function session()
{
	const root = mkdtempSync(join(tmpdir(), "bt-orchestrator-"));
	roots.push(root);
	initialize(root);
	return {
		root,
		fixture: new Fixture(root),
		store: new Store(join(root, "run.sqlite")),
	};
}

function run(root: string, command: string, ...args: string[]): string
{
	return execFileSync(process.execPath, [cli, command, "--dir", root, ...args], {
		encoding: "utf8",
		timeout: 25_000,
	});
}

function crash(root: string, checkpoint: string)
{
	const imports = ["controller", "fixture", "store"].map((file) => join(import.meta.dirname, "orchestrator", file + ".ts"));
	return spawnSync(process.execPath, ["--input-type=module", "-e", `
		const [c, f, s, root, checkpoint] = process.argv.slice(1);
		const { drive } = await import(c);
		const { Fixture } = await import(f);
		const { Store } = await import(s);
		await drive(new Fixture(root), new Store(root + "/run.sqlite"), { limit: 1, parallel: 1 }, (point) => {
			if (point === checkpoint) process.kill(process.pid, "SIGKILL");
		});
	`, ...imports, root, checkpoint], {
		encoding: "utf8",
		timeout: 25_000,
	});
}

afterEach(() =>
{
	for (const root of roots.splice(0))
	{
		rmSync(root, {
			recursive: true,
			force: true,
		});
	}
});

describe("disposable backlog controller", () =>
{
	it("exposes status and control commands and rejects unusable run options", async () =>
	{
		const root = mkdtempSync(join(tmpdir(), "bt-orchestrator-"));
		roots.push(root);
		const log = vi.spyOn(console, "log").mockImplementation(() => {});
		const command = (name: string, ...options: string[]) => main([name, "--dir", root, ...options]);
		try
		{
			await expect(main([])).rejects.toThrow("usage:");
			await command("init");
			await expect(command("init")).rejects.toThrow("empty disposable directory");
			await command("status");
			expect(JSON.parse(String(log.mock.lastCall?.[0]))).toEqual({
				run: null,
			});
			await expect(command("pause")).rejects.toThrow("no run to control");
			await expect(command("start", "--profile", "unknown")).rejects.toThrow("unsupported review profile");
			await expect(command("start", "--limit", "0")).rejects.toThrow("expected an integer");
			await expect(command("unknown")).rejects.toThrow("unknown controller command");
			await command("start");
			await expect(command("start")).rejects.toThrow("run exists");
			await command("pause");
			await command("stop");
			await command("resume", "--events");
			const result = JSON.parse(String(log.mock.lastCall?.[0]));
			expect(result.run.mode).toBe("idle");
			expect(result.events.filter((event: { kind: string }) => event.kind === "merged")).toHaveLength(1);
		}
		finally
		{
			log.mockRestore();
		}
	});

	it("runs one item from admission through an independent fix round and protected local landing", async () =>
	{
		const { fixture, store } = session();
		try
		{
			const before = git(fixture.repo, "rev-parse", target);
			await drive(fixture, store, {
				limit: 1,
				parallel: 1,
			});
			const job = store.read()!.jobs[0]!;
			expect(job).toMatchObject({
				id: "S1",
				phase: "merged",
				fixes: 1,
				verified: job.head,
			});
			expect(git(fixture.repo, "rev-parse", target)).toBe(job.head);
			expect(job.head).not.toBe(before);
			expect(ref(fixture.repo, "refs/bt-orchestrator/pr/S1")).toBe(job.head);
			expect(store.events().filter((event) => event.kind === "review-recorded")).toHaveLength(4);
		}
		finally
		{
			store.close();
		}
	});

	it.each(["review-receipt", "pr-ref", "merge-ref"])("reconciles a hard kill after %s without duplicating the effect", (point) =>
	{
		const {
			root, fixture, store,
		} = session();
		try
		{
			const result = crash(root, point);
			expect(result.signal, result.stderr).toBe("SIGKILL");
			const oldJob = store.read()!.jobs[0]!;
			run(root, "resume");
			expect(store.read()!.jobs[0]?.phase).toBe("merged");
			const events = store.events();
			expect(events.filter((event) => event.kind === "review-attempt")).toHaveLength(4);
			expect(events.filter((event) => event.kind === "pr-open")).toHaveLength(1);
			expect(events.filter((event) => event.kind === "merged")).toHaveLength(1);
			if (point === "merge-ref")
			{
				expect(git(fixture.repo, "rev-parse", target)).toBe(oldJob.head);
			}
		}
		finally
		{
			store.close();
		}
	});

	it.each(["stop", "crash"])("handles %s while a worker runs and resumes the unfinished item", async (mode) =>
	{
		const { root, store } = session();
		const child = spawn(process.execPath, [cli, "start", "--dir", root, "--delay", "15000"], {
			stdio: "ignore",
		});
		const exited = new Promise<void>((resolve) => child.once("exit", () => resolve()));
		try
		{
			for (let attempt = 0; attempt < 150 && !store.events().some((event) => event.kind === "worker-attempt"); attempt++)
			{
				await delay(25);
			}
			expect(store.events().some((event) => event.kind === "worker-attempt")).toBe(true);
			expect(() => run(root, "resume")).toThrow("runner");
			if (mode === "crash")
			{
				child.kill("SIGKILL");
			}
			else
			{
				run(root, mode);
			}
			await exited;
			expect(store.read()!.jobs[0]?.phase).toBe("implement");
			expect(store.read()!.mode).toBe(mode === "stop" ? "stopped" : "running");
			run(root, "resume");
			expect(store.read()!.jobs[0]?.phase).toBe("merged");
		}
		finally
		{
			child.kill("SIGKILL");
			await exited;
			store.close();
		}
	});

	it("drains the active worker on pause and waits for resume before starting verification", async () =>
	{
		const { fixture, store } = session();
		let markWorkerStarted!: () => void;
		let finishWorker!: () => void;
		const workerStarted = new Promise<void>((resolve) => { markWorkerStarted = resolve; });
		const workerRelease = new Promise<void>((resolve) => { finishWorker = resolve; });
		const implement = fixture.implement.bind(fixture);
		const gated = vi.spyOn(fixture, "implement").mockImplementation(async (...args) =>
		{
			markWorkerStarted();
			await workerRelease;
			return implement(...args);
		});
		const run = drive(fixture, store, {
			limit: 1,
			parallel: 1,
		});
		try
		{
			await Promise.race([workerStarted, run.then(() => { throw new Error("worker did not start"); })]);
			store.control("paused");
			finishWorker();
			await run;
			expect(store.read()).toMatchObject({
				mode: "paused",
				jobs: [{
					phase: "verify",
				}],
			});
			expect(store.events().filter((event) => event.kind === "verified")).toHaveLength(0);
			gated.mockRestore();
			await drive(fixture, store);
			expect(store.read()!.jobs[0]?.phase).toBe("merged");
		}
		finally
		{
			finishWorker();
			await run.catch(() => {});
			store.close();
		}
	});

	it("batches disjoint work while keeping an owner-blocked item and its dependency out of landing", async () =>
	{
		const { root, store } = session();
		try
		{
			await drive(new Fixture(root, 100), store, {
				limit: 5,
				parallel: 2,
			});
			expect(store.read()!.jobs.map(({ id, phase }) => [id, phase])).toEqual([
				["S1", "merged"], ["S2", "merged"], ["S3", "parked"], ["S5", "merged"],
			]);
			const events = store.events();
			const firstComplete = events.findIndex((event) => event.kind === "worker-completed" && event.item === "S1");
			expect(events.findIndex((event) => event.kind === "worker-attempt" && event.item === "S2")).toBeLessThan(firstComplete);
			expect(events.some((event) => event.kind === "retargeted")).toBe(true);
		}
		finally
		{
			store.close();
		}
	});

	it("parks a failing verification and leaves the target and PR refs untouched", async () =>
	{
		const { fixture, store } = session();
		try
		{
			const before = git(fixture.repo, "rev-parse", target);
			vi.spyOn(fixture, "verify").mockImplementation(() => { throw new Error("fixture acceptance failed"); });
			await drive(fixture, store, {
				limit: 1,
				parallel: 1,
			});
			expect(store.read()!.jobs[0]).toMatchObject({
				phase: "parked",
				reason: "fixture acceptance failed",
			});
			expect(git(fixture.repo, "rev-parse", target)).toBe(before);
			expect(ref(fixture.repo, "refs/bt-orchestrator/pr/S1")).toBeUndefined();
		}
		finally
		{
			store.close();
		}
	});

	it("pipes review assignments into an authenticated CLI and records actual usage", async () =>
	{
		const {
			root, fixture, store,
		} = session();
		try
		{
			const binary = join(root, "claude");
			const calls = join(root, "calls");
			writeFileSync(binary, `#!/bin/sh
if [ "$1" = auth ]; then
  printf '%s\n' '{"loggedIn":true,"authMethod":"claude.ai","apiProvider":"firstParty","subscriptionType":"max"}'
  exit 0
fi
case "$*" in
  *correctness*) covered='["correctness","contracts"]'; sid=behavior ;;
  *) covered='["tests","docs"]'; sid=evidence ;;
esac
printf '%s\n' "$*" >> "${calls}"
printf '{"is_error":false,"session_id":"%s","structured_output":{"complete":true,"covered":%s,"findings":[]},"usage":{"input_tokens":23},"modelUsage":{"fixture-model":{}}}\n' "$sid" "$covered"
`, {
				mode: 0o700,
			});
			await expect(claudeAuth(binary, root)).resolves.toEqual({
				loggedIn: true,
				subscription: true,
			});
			await drive(fixture, store, {
				limit: 1,
				parallel: 1,
				profile: "claude-review",
			}, undefined, claudeReviewer(binary));
			const job = store.read()!.jobs[0]!;
			expect(job.phase).toBe("merged");
			expect(readFileSync(calls, "utf8")).toContain("--restricted");
			const gitDir = git(fixture.path(job), "rev-parse", "--git-common-dir");
			const receipt = JSON.parse(readFileSync(join(gitDir, "bt-review", job.review!, "behavior.json"), "utf8")) as { report: unknown };
			expect(receipt.report).toMatchObject({
				reviewer: "behavior",
				usage: {
					input_tokens: 23,
				},
				model: "fixture-model",
			});
		}
		finally
		{
			store.close();
		}
	});

	it("runs one Claude-profile item and a fix from one start through the CLI contract", async () =>
	{
		const { root, store } = session();
		try
		{
			const binary = join(root, "claude");
			writeFileSync(binary, String.raw`#!${process.execPath}
const { randomUUID } = require("node:crypto");
const args = process.argv.slice(2);
if (args[0] === "auth") {
  console.log(JSON.stringify({loggedIn:true, authMethod:"claude.ai", apiProvider:"firstParty", subscriptionType:"max"}));
  process.exit(0);
}
const schema = JSON.parse(args[args.indexOf("--json-schema") + 1]);
const input = JSON.parse(args.at(-1).split("\n").slice(1).join("\n"));
const data = { complete: true };
if (schema.properties.content) {
  const intro = input.findings.length ? "/** Ordered values. */\n" : "";
  data.content = intro + "export const values = [\n" + Array.from({length:120}, (_, i) => i + ",\n").join("") + "];\n";
} else {
  data.covered = input.lane.job.slices;
  data.findings = data.covered.includes("docs") && !input.diff.includes("Ordered values")
    ? [{severity:"real", evidence:"features/S1.mjs:1 document the exported values"}] : [];
}
console.log(JSON.stringify({is_error:false, session_id:randomUUID(), structured_output:data, usage:{output_tokens:17}}));
`, {
				mode: 0o700,
			});
			const args = ["start", "--dir", root, "--profile", "claude", "--claude", binary];
			await expect(main(args)).rejects.toThrow("confirm the subscription");
			const log = vi.spyOn(console, "log").mockImplementation(() => {});
			try
			{
				await main(["doctor", "--claude", binary]);
				expect(JSON.parse(String(log.mock.lastCall?.[0]))).toMatchObject({
					subscription: true,
				});
				await main([...args, "--confirm-subscription"]);
			}
			finally
			{
				log.mockRestore();
			}
			expect(store.read()).toMatchObject({
				profile: "claude",
				jobs: [{
					phase: "merged",
					fixes: 1,
				}],
			});
			expect(store.events().filter((event) => event.kind === "worker-usage")).toHaveLength(2);
			expect(store.events().filter((event) => event.kind === "review-usage")).toHaveLength(4);
			expect(store.events().filter((event) => event.kind === "review-recorded")).toHaveLength(4);
		}
		finally
		{
			store.close();
		}
	});

	it("rejects executable content in a live worker handback before writing its file", async () =>
	{
		const { fixture, store } = session();
		try
		{
			const worker = vi.fn(async () => ({
				content: "export const values = globalThis.run();",
				session: "fixture-worker",
				usage: {
					output_tokens: 17,
				},
			}));
			const review = vi.fn();
			await drive(fixture, store, {
				limit: 1,
				parallel: 1,
				profile: "claude",
			}, undefined, review, worker);
			const job = store.read()!.jobs[0]!;
			expect(job).toMatchObject({
				phase: "parked",
				reason: expect.stringContaining("module grammar"),
			});
			expect(readFileSync(join(fixture.path(job), "features/S1.mjs"), "utf8")).toBe("export const values = [];\n");
			const usage = store.events().find((event) => event.kind === "worker-usage");
			expect(JSON.parse(String(usage?.detail))).toMatchObject({
				requested_model: "sonnet",
				requested_effort: "medium",
				usage: {
					output_tokens: 17,
				},
			});
			expect(review).not.toHaveBeenCalled();
		}
		finally
		{
			store.close();
		}
	});

	it("parks an uncertain live lane without starting a second external attempt", async () =>
	{
		const {
			root, fixture, store,
		} = session();
		try
		{
			const imports = ["controller", "fixture", "store"].map((file) => join(import.meta.dirname, "orchestrator", file + ".ts"));
			const result = spawnSync(process.execPath, ["--input-type=module", "-e", `
				const [c, f, s, root] = process.argv.slice(1);
				const { drive } = await import(c);
				const { Fixture } = await import(f);
				const { Store } = await import(s);
				await drive(new Fixture(root), new Store(root + "/run.sqlite"), { limit: 1, parallel: 1, profile: "claude-review" },
				  undefined, async () => process.kill(process.pid, "SIGKILL"));
			`, ...imports, root], {
				encoding: "utf8",
				timeout: 25_000,
			});
			expect(result.signal, result.stderr).toBe("SIGKILL");
			const executor = vi.fn();
			await drive(fixture, store, undefined, undefined, executor);
			expect(executor).not.toHaveBeenCalled();
			expect(store.read()!.jobs[0]).toMatchObject({
				phase: "parked",
				reason: expect.stringContaining("outcome is uncertain"),
			});
		}
		finally
		{
			store.close();
		}
	});

	it("parks a changed head instead of using the old review to land", () =>
	{
		const {
			root, fixture, store,
		} = session();
		try
		{
			const result = crash(root, "pr-ref");
			expect(result.signal, result.stderr).toBe("SIGKILL");
			const job = store.read()!.jobs[0]!;
			git(fixture.path(job), "commit", "--allow-empty", "-qm", "Advance the head outside the controller");
			run(root, "resume");
			expect(store.read()!.jobs[0]).toMatchObject({
				phase: "parked",
				reason: "review scope changed",
			});
			expect(git(fixture.repo, "rev-parse", target)).toBe(job.base);
		}
		finally
		{
			store.close();
		}
	});

	it("reports signed-out and refuses metered override credentials", async () =>
	{
		const { root, store } = session();
		try
		{
			const binary = join(root, "claude");
			writeFileSync(binary, `#!/bin/sh
  printf '%s\n' '{"loggedIn":false}'
  exit 1
`, {
				mode: 0o700,
			});
			await expect(claudeAuth(binary, root)).resolves.toEqual({
				loggedIn: false,
				subscription: false,
			});
			await expect(claudeReviewer(binary)({
				cwd: root,
				model: "sonnet",
				effort: "medium",
				prompt: "test",
			}, new AbortController().signal))
				.rejects.toThrow("subscription authentication");
			vi.stubEnv("ANTHROPIC_API_KEY", "fixture-metered-override");
			await expect(claudeAuth(binary, root)).rejects.toThrow("metered provider overrides");
		}
		finally
		{
			vi.unstubAllEnvs();
			store.close();
		}
	});

	it("refuses a checkout that acquired a remote", () =>
	{
		const {
			root, fixture, store,
		} = session();
		try
		{
			git(fixture.repo, "remote", "add", "origin", "/some/other/local/repo");
			expect(() => new Fixture(root)).toThrow("without remotes");
		}
		finally
		{
			store.close();
		}
	});
});
