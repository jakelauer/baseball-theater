import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { AI_ESCALATION_MODEL, aiPriceFor } from "@bt/domain";
import {
	describe, expect, it,
} from "vitest";
import {
	aiConfiguredModels, NO_AI_CONFIG, readAiConfig,
} from "./ai-config.js";

/** Every `BT_AI_MODELS` value `wrangler.jsonc` sets, parsed from its JSON string literal. */
function wranglerAiModels(): string[]
{
	const text = readFileSync(fileURLToPath(new URL("../../../wrangler.jsonc", import.meta.url)), "utf8");
	return [...text.matchAll(/"BT_AI_MODELS": ("(?:[^"\\]|\\.)*")/g)].map((m) => JSON.parse(m[1]!) as string);
}

describe("S176 AC 3 readAiConfig", () =>
{
	it("S176 AC 3 reads each job's writer and checker and the escalation model from one var", () =>
	{
		const warnings: string[] = [];
		expect(readAiConfig({
			BT_AI_MODELS: JSON.stringify({
				escalation: AI_ESCALATION_MODEL,
				jobs: {
					recap: {
						writer: "claude-sonnet-5-5",
						checker: "gpt-6.2-sol",
					},
				},
			}),
		}, (m) => warnings.push(m))).toEqual({
			jobs: {
				recap: {
					writer: "claude-sonnet-5-5",
					checker: "gpt-6.2-sol",
				},
			},
			escalation: AI_ESCALATION_MODEL,
		});
		expect(warnings).toEqual([]);
	});

	it("S176 AC 3 still runs a job whose writer and checker share a provider, warning with the job's name", () =>
	{
		const warnings: string[] = [];
		const config = readAiConfig({
			BT_AI_MODELS: JSON.stringify({
				jobs: {
					digest: {
						writer: "claude-haiku-5-5",
						checker: "claude-sonnet-5-5",
					},
				},
			}),
		}, (m) => warnings.push(m));
		expect(config.jobs.digest).toBeDefined();
		expect(warnings).toEqual(["ai config: job digest's writer and checker both come from anthropic; the owner asked for a different provider where possible"]);
	});

	it("S176 AC 3 leaves out what it can't use: no var, bad JSON, an unknown job, an unpriced model", () =>
	{
		const warnings: string[] = [];
		const warn = (m: string) => warnings.push(m);
		expect(readAiConfig({}, warn)).toBe(NO_AI_CONFIG);
		expect(readAiConfig({
			BT_AI_MODELS: "{",
		}, warn)).toBe(NO_AI_CONFIG);
		expect(readAiConfig({
			BT_AI_MODELS: JSON.stringify({
				escalation: "nope",
				jobs: {
					chat: {
						writer: "claude-haiku-5-5",
						checker: "gpt-6-luna",
					},
					recap: {
						writer: "nope",
						checker: "gpt-6-luna",
					},
					package: null,
				},
			}),
		}, warn)).toEqual(NO_AI_CONFIG);
		expect(readAiConfig({
			BT_AI_MODELS: "null",
		}, warn)).toEqual(NO_AI_CONFIG);
		expect(warnings).toHaveLength(5);
	});

	it("S176 AC 3 is set in every deployed env of wrangler.jsonc, naming the escalation model and no job until S177", () =>
	{
		const values = wranglerAiModels();
		expect(values.length).toBeGreaterThanOrEqual(3);
		for (const value of values) expect(readAiConfig({
			BT_AI_MODELS: value,
		})).toEqual({
			jobs: {},
			escalation: AI_ESCALATION_MODEL,
		});
	});
});

describe("S176 AC 4 every configured model is priced", () =>
{
	it("S176 AC 4 prices every model the config names, the escalation model included", () =>
	{
		const models = wranglerAiModels().flatMap((value) => aiConfiguredModels(readAiConfig({
			BT_AI_MODELS: value,
		})));
		expect(models).toContain(AI_ESCALATION_MODEL);
		for (const model of models) expect(aiPriceFor(model), model).not.toBeNull();
		expect(aiConfiguredModels({
			jobs: {
				recap: {
					writer: "a",
					checker: "b",
				},
			},
			escalation: null,
		})).toEqual(["a", "b"]);
	});
});
