import {
	mkdtempSync, readFileSync, rmSync,
} from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import {
	describe, expect, it,
} from "vitest";
import { InMemoryAiOutputRepository } from "../adapters/memory/ai-repos.js";
import { runAiTrainingExport } from "./ai-export-training.js";

async function seeded(): Promise<InMemoryAiOutputRepository>
{
	const outputs = new InMemoryAiOutputRepository();
	const id = await outputs.save({
		key: "k1",
		job: "recap",
		subject: "823823",
		sourceVersion: "v1",
		promptVersion: "p1",
		writerModel: "claude-haiku-5-5",
		checkerModel: "gpt-6-luna",
		facts: {
			teams: [{
				name: "Yankees",
			}],
			players: [],
		},
		factsHash: "h",
		verdict: "verified",
		verdictAt: "2026-11-20T10:00:00.000Z",
		attempts: 0,
		published: "A recap.",
		costUsd: 0.01,
	});
	await outputs.addRound(id, {
		kind: "draft",
		model: "claude-haiku-5-5",
		draft: "A recap.",
		ruleErrors: [],
		agentErrors: [],
		usage: {
			inputTokens: 1,
			cachedInputTokens: 0,
			cacheWriteTokens: 0,
			outputTokens: 1,
			thinkingTokens: 0,
		},
		costUsd: 0.01,
		at: "2026-11-20T10:00:00.000Z",
	});
	await outputs.correct(id, {
		text: "A better recap.",
		note: "tone",
		at: "2026-11-21T00:00:00.000Z",
	});
	await outputs.save({
		key: "k2",
		job: "digest",
		subject: "2026-11-25",
		sourceVersion: "v1",
		promptVersion: "p1",
		writerModel: "claude-haiku-5-5",
		checkerModel: "gpt-6-luna",
		facts: {
			teams: [],
			players: [],
		},
		factsHash: "h2",
		verdict: "failed",
		verdictAt: "2026-11-25T10:00:00.000Z",
		attempts: 0,
		published: null,
		costUsd: 0.02,
	});
	return outputs;
}

describe("S176 AC 8 pnpm ai:export-training", () =>
{
	it("S176 AC 8 writes one JSON line per item in the range: facts, prompt version, models, every round, verdict, published text, correction", async () =>
	{
		let out = "";
		expect(await runAiTrainingExport(await seeded(), ["--from", "2026-11-19", "--to=2026-11-21"], {
			cwd: "/",
			stdout: (t) =>
			{
				out += t;
			},
			error: () => undefined,
		})).toBe(0);
		const lines = out.trim().split("\n").map((l) => JSON.parse(l) as Record<string, unknown>);
		expect(lines).toHaveLength(1);
		expect(lines[0]).toMatchObject({
			job: "recap",
			facts: {
				teams: [{
					name: "Yankees",
				}],
			},
			promptVersion: "p1",
			models: {
				writer: "claude-haiku-5-5",
				checker: "gpt-6-luna",
			},
			verdict: "verified",
			published: "A recap.",
			correction: {
				text: "A better recap.",
				note: "tone",
			},
		});
		expect(lines[0]!.rounds).toHaveLength(1);
	});

	it("S176 AC 8 writes to --out from where the command was typed, and refuses bad arguments with exit 2", async () =>
	{
		const dir = mkdtempSync(join(tmpdir(), "ai-export-"));
		try
		{
			expect(await runAiTrainingExport(await seeded(), ["--from", "2026-11-01", "--to", "2026-11-30", "--out", "x.jsonl"], {
				cwd: dir,
				stdout: () => undefined,
				error: () => undefined,
			})).toBe(0);
			expect(readFileSync(join(dir, "x.jsonl"), "utf8").trim().split("\n")).toHaveLength(2);
		}
		finally
		{
			rmSync(dir, {
				recursive: true,
				force: true,
			});
		}
		const errors: string[] = [];
		expect(await runAiTrainingExport(await seeded(), ["--from", "2026-11-02"], {
			cwd: "/",
			stdout: () => undefined,
			error: (t) => errors.push(t),
		})).toBe(2);
		expect(errors[0]).toContain("pnpm ai:export-training");
	});
});
