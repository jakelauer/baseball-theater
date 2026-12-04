/**
 * Anthropic's Messages API over plain `fetch` (S176 AC 2): the fixed instructions as a system block marked for prompt
 * caching (`cache_control`, a 5-minute cache), the output held to the request's schema by structured outputs
 * (`output_config.format`) at low effort. A `refusal` stop reason is a refusal; usage maps Anthropic's uncached input,
 * cache reads and cache writes straight to the port's fields (its output tokens already include any thinking).
 */
import type {
	AiGenerateRequest, AiGenerateResult, AiModelClient,
} from "@bt/ports";
import type { AiFetch } from "./common.js";
import {
	AiCallError, postJson, withSchemaRetry,
} from "./common.js";

export const ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages";

type AnthropicResponse = {
	model?: string;
	stop_reason?: string;
	content?: { type: string;
		text?: string; }[];
	usage?: {
		input_tokens?: number;
		cache_read_input_tokens?: number;
		cache_creation_input_tokens?: number;
		output_tokens?: number;
	};
};

/** Calls Claude with the Worker's `ANTHROPIC_API_KEY`. */
export class AnthropicModelClient implements AiModelClient
{
	constructor(private readonly apiKey: string, private readonly fetcher: AiFetch = fetch) {}

	async generate(request: AiGenerateRequest): Promise<AiGenerateResult>
	{
		let model = request.model;
		const { output, usage } = await withSchemaRetry(request, async () =>
		{
			const body = await postJson(this.fetcher, ANTHROPIC_MESSAGES_URL, {
				"x-api-key": this.apiKey,
				"anthropic-version": "2023-06-01",
			}, {
				model: request.model,
				max_tokens: request.maxOutputTokens,
				system: [{
					type: "text",
					text: request.instructions.text,
					cache_control: {
						type: "ephemeral",
					},
				}],
				messages: [{
					role: "user",
					content: request.input,
				}],
				output_config: {
					effort: request.effort,
					format: {
						type: "json_schema",
						schema: request.schema,
					},
				},
			}) as AnthropicResponse;
			if (body.stop_reason === "refusal") throw new AiCallError("refusal", "the model declined (stop_reason refusal)");
			model = body.model ?? model;
			return {
				text: (body.content ?? []).filter((b) => b.type === "text").map((b) => b.text ?? "").join(""),
				usage: {
					inputTokens: body.usage?.input_tokens ?? 0,
					cachedInputTokens: body.usage?.cache_read_input_tokens ?? 0,
					cacheWriteTokens: body.usage?.cache_creation_input_tokens ?? 0,
					outputTokens: body.usage?.output_tokens ?? 0,
					thinkingTokens: 0,
				},
			};
		});
		return {
			output,
			usage,
			model,
			provider: "anthropic",
		};
	}
}
