/**
 * The one AI client the Worker composes (S176 AC 2, AC 3): each request goes to the adapter of its model's provider
 * (`AI_PRICES`), built from the Worker's secrets. A provider whose key isn't set has no adapter, and a call to one of
 * its models fails as a refused request; a model the price table doesn't know never reaches here (the meter refuses it).
 */
import { aiPriceFor } from "@bt/domain";
import type { AiProvider } from "@bt/domain";
import type {
	AiGenerateRequest, AiGenerateResult, AiModelClient,
} from "@bt/ports";
import { AnthropicModelClient } from "./anthropic.js";
import type { AiFetch } from "./common.js";
import { AiCallError } from "./common.js";
import { GeminiModelClient } from "./gemini.js";
import { OpenAiModelClient } from "./openai.js";
import { WorkersAiModelClient } from "./workers-ai.js";

/** The Worker secrets the adapters read; the owner sets each with `wrangler secret put`, never in a file. */
export type AiSecrets = {
	ANTHROPIC_API_KEY?: string;
	OPENAI_API_KEY?: string;
	GEMINI_API_KEY?: string;
	CLOUDFLARE_AI_TOKEN?: string;
	CLOUDFLARE_ACCOUNT_ID?: string;
};

/** The adapter for each provider whose secrets are set. */
export function providerClients(secrets: AiSecrets, fetcher?: AiFetch): Partial<Record<AiProvider, AiModelClient>>
{
	return {
		...secrets.ANTHROPIC_API_KEY && {
			anthropic: new AnthropicModelClient(secrets.ANTHROPIC_API_KEY, fetcher),
		},
		...secrets.OPENAI_API_KEY && {
			openai: new OpenAiModelClient(secrets.OPENAI_API_KEY, fetcher),
		},
		...secrets.GEMINI_API_KEY && {
			google: new GeminiModelClient(secrets.GEMINI_API_KEY, fetcher),
		},
		...secrets.CLOUDFLARE_AI_TOKEN && secrets.CLOUDFLARE_ACCOUNT_ID && {
			"workers-ai": new WorkersAiModelClient(secrets.CLOUDFLARE_ACCOUNT_ID, secrets.CLOUDFLARE_AI_TOKEN, fetcher),
		},
	};
}

/** Routes each request to its model's provider. */
export class RoutingAiModelClient implements AiModelClient
{
	constructor(private readonly clients: Partial<Record<AiProvider, AiModelClient>>) {}

	generate(request: AiGenerateRequest): Promise<AiGenerateResult>
	{
		const provider = aiPriceFor(request.model)?.provider;
		const client = provider ? this.clients[provider] : undefined;
		if (!client) return Promise.reject(new AiCallError("status", `no adapter for model ${request.model} (its provider's key is not set)`));
		return client.generate(request);
	}
}
