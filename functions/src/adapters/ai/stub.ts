/**
 * A scripted model for tests and local development (S176 AC 2): each call is answered by `script`, which returns a
 * result's output (with fixed small usage) or throws, and every request is kept in `calls`. Local development and CI use
 * it; no real AI call is ever made there.
 */
import type { AiUsage } from "@bt/domain";
import { aiPriceFor } from "@bt/domain";
import type {
	AiGenerateRequest, AiGenerateResult, AiModelClient,
} from "@bt/ports";

/** The usage every stub answer reports: a small call. */
export const STUB_USAGE: AiUsage = {
	inputTokens: 1000,
	cachedInputTokens: 0,
	cacheWriteTokens: 0,
	outputTokens: 200,
	thinkingTokens: 0,
};

export class StubAiModelClient implements AiModelClient
{
	readonly calls: AiGenerateRequest[] = [];

	constructor(private readonly script: (request: AiGenerateRequest, call: number) => unknown) {}

	async generate(request: AiGenerateRequest): Promise<AiGenerateResult>
	{
		this.calls.push(request);
		const output = this.script(request, this.calls.length);
		return {
			output,
			usage: STUB_USAGE,
			model: request.model,
			provider: aiPriceFor(request.model)?.provider ?? "anthropic",
		};
	}
}
