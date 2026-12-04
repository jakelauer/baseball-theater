/**
 * Cloudflare Workers AI over its REST API and plain `fetch` (S176 AC 2), not the `AI` binding, so it runs the same in
 * the Worker, under Node and in tests: system and user messages, JSON output held to the request's schema
 * (`response_format` `json_schema`). Workers AI lists no cache or batch discount and reports only prompt and completion
 * tokens. An answer with `success: false` is a refused request.
 */
import type {
	AiGenerateRequest, AiGenerateResult, AiModelClient,
} from "@bt/ports";
import type { AiFetch } from "./common.js";
import {
	AiCallError, postJson, withSchemaRetry,
} from "./common.js";

export const WORKERS_AI_URL = "https://api.cloudflare.com/client/v4/accounts";

type WorkersAiResponse = {
	success?: boolean;
	errors?: { message?: string }[];
	result?: {
		response?: unknown;
		usage?: { prompt_tokens?: number;
			completion_tokens?: number; };
	};
};

/** Calls Workers AI with the Worker's `CLOUDFLARE_AI_TOKEN` on the account `CLOUDFLARE_ACCOUNT_ID`. */
export class WorkersAiModelClient implements AiModelClient
{
	constructor(private readonly accountId: string, private readonly apiToken: string, private readonly fetcher: AiFetch = fetch) {}

	async generate(request: AiGenerateRequest): Promise<AiGenerateResult>
	{
		const { output, usage } = await withSchemaRetry(request, async () =>
		{
			const body = await postJson(this.fetcher, `${WORKERS_AI_URL}/${encodeURIComponent(this.accountId)}/ai/run/${request.model}`, {
				authorization: `Bearer ${this.apiToken}`,
			}, {
				messages: [{
					role: "system",
					content: request.instructions.text,
				}, {
					role: "user",
					content: request.input,
				}],
				max_tokens: request.maxOutputTokens,
				response_format: {
					type: "json_schema",
					json_schema: request.schema,
				},
			}) as WorkersAiResponse;
			if (body.success === false) throw new AiCallError("status", `refused: ${(body.errors ?? []).map((e) => e.message).join("; ").slice(0, 300)}`);
			const response = body.result?.response;
			return {
				// A JSON-mode answer may come back already parsed.
				text: typeof response === "string" ? response : JSON.stringify(response ?? null),
				usage: {
					inputTokens: body.result?.usage?.prompt_tokens ?? 0,
					cachedInputTokens: 0,
					cacheWriteTokens: 0,
					outputTokens: body.result?.usage?.completion_tokens ?? 0,
					thinkingTokens: 0,
				},
			};
		});
		return {
			output,
			usage,
			model: request.model,
			provider: "workers-ai",
		};
	}
}
