/**
 * OpenAI's Responses API over plain `fetch` (S176 AC 2): the fixed instructions first (OpenAI caches a stable prefix of
 * 1,024 tokens or more by itself), the output held to the request's schema (`text.format` `json_schema`, strict), at
 * low reasoning effort. A `refusal` content part is a refusal. OpenAI's input count includes cached tokens and its output
 * count includes reasoning, so both are split apart for the port; it reports no cache writes.
 */
import type {
	AiGenerateRequest, AiGenerateResult, AiModelClient,
} from "@bt/ports";
import type { AiFetch } from "./common.js";
import {
	AiCallError, postJson, withSchemaRetry,
} from "./common.js";

export const OPENAI_RESPONSES_URL = "https://api.openai.com/v1/responses";

type OpenAiResponse = {
	model?: string;
	output?: { type: string;
		content?: { type: string;
			text?: string;
			refusal?: string; }[]; }[];
	usage?: {
		input_tokens?: number;
		input_tokens_details?: { cached_tokens?: number };
		output_tokens?: number;
		output_tokens_details?: { reasoning_tokens?: number };
	};
};

/** Calls OpenAI with the Worker's `OPENAI_API_KEY`. */
export class OpenAiModelClient implements AiModelClient
{
	constructor(private readonly apiKey: string, private readonly fetcher: AiFetch = fetch) {}

	async generate(request: AiGenerateRequest): Promise<AiGenerateResult>
	{
		let model = request.model;
		const { output, usage } = await withSchemaRetry(request, async () =>
		{
			const body = await postJson(this.fetcher, OPENAI_RESPONSES_URL, {
				authorization: `Bearer ${this.apiKey}`,
			}, {
				model: request.model,
				instructions: request.instructions.text,
				input: request.input,
				max_output_tokens: request.maxOutputTokens,
				reasoning: {
					effort: request.effort,
				},
				text: {
					format: {
						type: "json_schema",
						name: "output",
						schema: request.schema,
						strict: true,
					},
				},
			}) as OpenAiResponse;
			const parts = (body.output ?? []).filter((o) => o.type === "message").flatMap((o) => o.content ?? []);
			const refusal = parts.find((p) => p.type === "refusal");
			if (refusal) throw new AiCallError("refusal", `the model declined: ${(refusal.refusal ?? "").slice(0, 200)}`);
			model = body.model ?? model;
			const input = body.usage?.input_tokens ?? 0;
			const cached = body.usage?.input_tokens_details?.cached_tokens ?? 0;
			const out = body.usage?.output_tokens ?? 0;
			const reasoning = body.usage?.output_tokens_details?.reasoning_tokens ?? 0;
			return {
				text: parts.filter((p) => p.type === "output_text").map((p) => p.text ?? "").join(""),
				usage: {
					inputTokens: input - cached,
					cachedInputTokens: cached,
					cacheWriteTokens: 0,
					outputTokens: out - reasoning,
					thinkingTokens: reasoning,
				},
			};
		});
		return {
			output,
			usage,
			model,
			provider: "openai",
		};
	}
}
