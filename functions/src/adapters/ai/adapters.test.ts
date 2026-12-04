import { readdirSync, readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import type {
	AiGenerateRequest, AiJsonSchema, AiModelClient,
} from "@bt/ports";
import {
	describe, expect, it,
} from "vitest";
import { AI_FIXTURE_PROVIDERS, aiFixturePath } from "../../scripts/ai-record-fixtures.js";
import { AI_WRITER_SCHEMA } from "../../services/ai-write.js";
import { ANTHROPIC_MESSAGES_URL, AnthropicModelClient } from "./anthropic.js";
import type { AiFetch } from "./common.js";
import {
	AiCallError, isAiFailure, schemaErrors,
} from "./common.js";
import { GEMINI_API_URL, GeminiModelClient } from "./gemini.js";
import { providerClients, RoutingAiModelClient } from "./index.js";
import { OPENAI_RESPONSES_URL, OpenAiModelClient } from "./openai.js";
import { StubAiModelClient } from "./stub.js";
import { WORKERS_AI_URL, WorkersAiModelClient } from "./workers-ai.js";

type Stem = keyof typeof AI_FIXTURE_PROVIDERS;
type Fixture = {
	model: string;
	request: { instructions: string;
		input: string; };
	success: { status: number;
		body: unknown; };
	error: { status: number;
		body: unknown; };
};

const fixture = (stem: Stem) => JSON.parse(readFileSync(aiFixturePath(stem), "utf8")) as Fixture;

/** A `fetch` answering `answers` in turn (the last repeating), keeping each request. */
function fakeFetch(answers: { status: number;
	body: unknown; }[])
{
	const calls: { url: string;
		init: RequestInit; }[] = [];
	const fetcher: AiFetch = async (url, init) =>
	{
		calls.push({
			url,
			init: init!,
		});
		const answer = answers[Math.min(calls.length - 1, answers.length - 1)]!;
		return new Response(JSON.stringify(answer.body), {
			status: answer.status,
		});
	};
	return {
		fetcher,
		calls,
	};
}

const KEY = "test-key-not-real";
const build: Record<Stem, (f: AiFetch) => AiModelClient> = {
	anthropic: (f) => new AnthropicModelClient(KEY, f),
	openai: (f) => new OpenAiModelClient(KEY, f),
	gemini: (f) => new GeminiModelClient(KEY, f),
	"workers-ai": (f) => new WorkersAiModelClient("acct", KEY, f),
};
const URLS: Record<Stem, string> = {
	anthropic: ANTHROPIC_MESSAGES_URL,
	openai: OPENAI_RESPONSES_URL,
	gemini: GEMINI_API_URL,
	"workers-ai": WORKERS_AI_URL,
};
/** What each recorded success's usage maps to. */
const USAGE: Record<Stem, object> = {
	anthropic: {
		inputTokens: 52,
		cachedInputTokens: 0,
		cacheWriteTokens: 0,
		outputTokens: 18,
		thinkingTokens: 0,
	},
	openai: {
		inputTokens: 61,
		cachedInputTokens: 0,
		cacheWriteTokens: 0,
		outputTokens: 18,
		thinkingTokens: 16,
	},
	gemini: {
		inputTokens: 48,
		cachedInputTokens: 0,
		cacheWriteTokens: 0,
		outputTokens: 18,
		thinkingTokens: 12,
	},
	"workers-ai": {
		inputTokens: 55,
		cachedInputTokens: 0,
		cacheWriteTokens: 0,
		outputTokens: 20,
		thinkingTokens: 0,
	},
};

const request = (f: Fixture, schema: AiJsonSchema = AI_WRITER_SCHEMA): AiGenerateRequest => ({
	model: f.model,
	instructions: {
		text: f.request.instructions,
		cacheable: true,
	},
	input: f.request.input,
	schema,
	maxOutputTokens: 200,
	effort: "low",
});

describe.each(Object.keys(AI_FIXTURE_PROVIDERS) as Stem[])("S176 AC 2 the %s adapter against its fixture", (stem) =>
{
	const f = fixture(stem);

	it(`S176 AC 2 S176 AC 1 ${stem}: answers the parsed output, its usage in the port's fields, the model and the provider`, async () =>
	{
		const { fetcher, calls } = fakeFetch([f.success]);
		const result = await build[stem](fetcher).generate(request(f));
		expect(result.output).toEqual({
			text: "The Yankees beat the Orioles 5-3.",
		});
		expect(result.usage).toEqual(USAGE[stem]);
		expect(result.model).toBe(f.model);
		expect(result.provider).toBe(AI_FIXTURE_PROVIDERS[stem]);
		expect(calls).toHaveLength(1);
		expect(calls[0]!.url.startsWith(URLS[stem])).toBe(true);
		expect(JSON.stringify(calls[0]!.init.headers)).toContain(KEY);
		expect(String(calls[0]!.init.body)).not.toContain(KEY);
	});

	it(`S176 AC 2 ${stem}: an error status is a refused request, its message without the key`, async () =>
	{
		const { fetcher } = fakeFetch([f.error]);
		const error = await build[stem](fetcher).generate(request(f)).catch((e: unknown) => e);
		expect(isAiFailure(error, "status")).toBe(true);
		expect((error as Error).message).not.toContain(KEY);
	});

	it(`S176 AC 2 ${stem}: output that fails the schema is retried once, then an error carrying both calls' usage`, async () =>
	{
		const { fetcher, calls } = fakeFetch([f.success]);
		const strict = {
			...AI_WRITER_SCHEMA,
			required: ["text", "headline"],
		};
		const error = await build[stem](fetcher).generate(request(f, strict)).catch((e: unknown) => e);
		expect(calls).toHaveLength(2);
		expect(isAiFailure(error, "schema")).toBe(true);
		expect((error as AiCallError).usage?.inputTokens).toBe((USAGE[stem] as { inputTokens: number }).inputTokens * 2);
	});

	it(`S176 AC 2 ${stem}: a 529, a 429 and a network error are transport failures`, async () =>
	{
		for (const status of [529, 429, 503])
		{
			const { fetcher } = fakeFetch([{
				status,
				body: {},
			}]);
			expect(isAiFailure(await build[stem](fetcher).generate(request(f)).catch((e: unknown) => e), "transport")).toBe(true);
		}
		const down = build[stem](async () =>
		{
			throw new TypeError("fetch failed");
		});
		expect(isAiFailure(await down.generate(request(f)).catch((e: unknown) => e), "transport")).toBe(true);
	});
});

describe("S176 AC 2 refusals and odd answers", () =>
{
	it("S176 AC 2 reads Anthropic's refusal stop reason, OpenAI's refusal part and Gemini's block as refusals", async () =>
	{
		const cases: [Stem, unknown][] = [
			["anthropic", {
				stop_reason: "refusal",
				content: [],
			}],
			["openai", {
				output: [{
					type: "message",
					content: [{
						type: "refusal",
						refusal: "no",
					}],
				}],
			}],
			["gemini", {
				promptFeedback: {
					blockReason: "SAFETY",
				},
			}],
			["gemini", {
				candidates: [{
					finishReason: "PROHIBITED_CONTENT",
				}],
			}],
		];
		for (const [stem, body] of cases)
		{
			const { fetcher } = fakeFetch([{
				status: 200,
				body,
			}]);
			expect(isAiFailure(await build[stem](fetcher).generate(request(fixture(stem))).catch((e: unknown) => e), "refusal")).toBe(true);
		}
	});

	it("S176 AC 2 takes an answer that isn't JSON as a transport failure, and a non-JSON draft as a schema retry", async () =>
	{
		const notJson: AiFetch = async () => new Response("<html>", {
			status: 200,
		});
		expect(isAiFailure(await new AnthropicModelClient(KEY, notJson).generate(request(fixture("anthropic"))).catch((e: unknown) => e), "transport")).toBe(true);
		const { fetcher, calls } = fakeFetch([{
			status: 200,
			body: {
				content: [{
					type: "text",
					text: "not json",
				}],
			},
		}]);
		expect(isAiFailure(await new AnthropicModelClient(KEY, fetcher).generate(request(fixture("anthropic"))).catch((e: unknown) => e), "schema")).toBe(true);
		expect(calls).toHaveLength(2);
	});

	it("S176 AC 2 takes Workers AI's already-parsed JSON answer", async () =>
	{
		const { fetcher } = fakeFetch([{
			status: 200,
			body: {
				success: true,
				result: {
					response: {
						text: "ok",
					},
				},
			},
		}]);
		expect((await new WorkersAiModelClient("acct", KEY, fetcher).generate(request(fixture("workers-ai")))).output).toEqual({
			text: "ok",
		});
	});
});

describe("S176 AC 2 the schema check", () =>
{
	it("S176 AC 2 checks types, required and extra properties, items and enums", () =>
	{
		const schema = {
			type: "object",
			properties: {
				n: {
					type: "number",
				},
				tags: {
					type: "array",
					items: {
						type: "string",
						enum: ["a", "b"],
					},
				},
			},
			required: ["n"],
			additionalProperties: false,
		};
		expect(schemaErrors({
			n: 1,
			tags: ["a"],
		}, schema)).toEqual([]);
		expect(schemaErrors({
			tags: ["c", 2],
			x: null,
		}, schema)).toEqual(["$.n: missing", "$.tags[0]: not one of [\"a\",\"b\"]", "$.tags[1]: expected string, got integer", "$.x: not allowed"]);
		expect(schemaErrors(null, schema)).toEqual(["$: expected object, got null"]);
		expect(schemaErrors(3, {
			type: ["string", "null"],
		})).toEqual(["$: expected string or null, got integer"]);
	});
});

describe("S176 AC 2 the fixtures and the composition", () =>
{
	it("S176 AC 2 keeps no key-shaped string in fixtures/ai/", () =>
	{
		const dir = fileURLToPath(new URL("../../../../fixtures/ai/", import.meta.url));
		for (const file of readdirSync(dir))
		{
			const text = readFileSync(`${dir}${file}`, "utf8");
			expect(text, file).not.toMatch(/sk-[A-Za-z0-9_-]{16,}|sk-ant-[A-Za-z0-9_-]{10,}|AIza[0-9A-Za-z_-]{30,}|Bearer [A-Za-z0-9_-]{20,}|x-api-key|authorization/i);
		}
	});

	it("S176 AC 2 S176 AC 1 routes a request to its model's provider, and refuses one whose key isn't set", async () =>
	{
		const anthropic = new StubAiModelClient(() => ({
			text: "a",
		}));
		const router = new RoutingAiModelClient({
			anthropic,
		});
		expect((await router.generate(request(fixture("anthropic")))).output).toEqual({
			text: "a",
		});
		expect(isAiFailure(await router.generate(request(fixture("openai"))).catch((e: unknown) => e), "status")).toBe(true);
		expect(isAiFailure(await router.generate({
			...request(fixture("openai")),
			model: "unknown",
		}).catch((e: unknown) => e), "status")).toBe(true);
	});

	it("S176 AC 2 builds an adapter only for each provider whose secrets are set (local dev and CI set none)", () =>
	{
		expect(Object.keys(providerClients({}))).toEqual([]);
		expect(Object.keys(providerClients({
			ANTHROPIC_API_KEY: "k",
			OPENAI_API_KEY: "k",
			GEMINI_API_KEY: "k",
			CLOUDFLARE_AI_TOKEN: "k",
		}))).toEqual(["anthropic", "openai", "google"]);
		expect(Object.keys(providerClients({
			CLOUDFLARE_AI_TOKEN: "k",
			CLOUDFLARE_ACCOUNT_ID: "a",
		}))).toEqual(["workers-ai"]);
	});

	it("S176 AC 1 the stub answers a scripted output with the port's usage and keeps each request", async () =>
	{
		const stub = new StubAiModelClient((_r, n) => ({
			n,
		}));
		const result = await stub.generate(request(fixture("gemini")));
		expect(result).toMatchObject({
			output: {
				n: 1,
			},
			provider: "google",
		});
		expect(Object.keys(result.usage).sort()).toEqual(["cacheWriteTokens", "cachedInputTokens", "inputTokens", "outputTokens", "thinkingTokens"]);
		expect(stub.calls).toHaveLength(1);
		expect((await new StubAiModelClient(() => null).generate({
			...request(fixture("gemini")),
			model: "unknown",
		})).provider).toBe("anthropic");
		expect(new AiCallError("status", "x").name).toBe("AiCallError");
	});
});
