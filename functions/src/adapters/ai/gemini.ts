/**
 * Google's Gemini API (`generateContent`) over plain `fetch` (S176 AC 2): the fixed instructions as the system
 * instruction (Gemini 4 caches a stable prefix by itself), JSON output held to the request's schema
 * (`responseJsonSchema`), low thinking. A blocked prompt or a safety stop is a refusal. Gemini's prompt count includes
 * cached tokens, and its thoughts are counted apart from the answer, so both are split for the port.
 */
import type {
	AiGenerateRequest, AiGenerateResult, AiModelClient,
} from "@bt/ports";
import type { AiFetch } from "./common.js";
import {
	AiCallError, postJson, withSchemaRetry,
} from "./common.js";

export const GEMINI_API_URL = "https://generativelanguage.googleapis.com/v1beta/models";

/** Finish reasons that mean the content was blocked rather than written. */
const BLOCKED = new Set(["SAFETY", "RECITATION", "PROHIBITED_CONTENT", "BLOCKLIST", "SPII"]);

type GeminiResponse = {
	modelVersion?: string;
	promptFeedback?: { blockReason?: string };
	candidates?: { finishReason?: string;
		content?: { parts?: { text?: string;
			thought?: boolean; }[]; }; }[];
	usageMetadata?: {
		promptTokenCount?: number;
		cachedContentTokenCount?: number;
		candidatesTokenCount?: number;
		thoughtsTokenCount?: number;
	};
};

/** Calls Gemini with the Worker's `GEMINI_API_KEY`. */
export class GeminiModelClient implements AiModelClient
{
	constructor(private readonly apiKey: string, private readonly fetcher: AiFetch = fetch) {}

	async generate(request: AiGenerateRequest): Promise<AiGenerateResult>
	{
		let model = request.model;
		const { output, usage } = await withSchemaRetry(request, async () =>
		{
			const body = await postJson(this.fetcher, `${GEMINI_API_URL}/${encodeURIComponent(request.model)}:generateContent`, {
				"x-goog-api-key": this.apiKey,
			}, {
				systemInstruction: {
					parts: [{
						text: request.instructions.text,
					}],
				},
				contents: [{
					role: "user",
					parts: [{
						text: request.input,
					}],
				}],
				generationConfig: {
					maxOutputTokens: request.maxOutputTokens,
					responseMimeType: "application/json",
					responseJsonSchema: request.schema,
					thinkingConfig: {
						thinkingLevel: request.effort,
					},
				},
			}) as GeminiResponse;
			const candidate = body.candidates?.[0];
			const blocked = body.promptFeedback?.blockReason ?? (BLOCKED.has(candidate?.finishReason ?? "") ? candidate?.finishReason : undefined);
			if (blocked) throw new AiCallError("refusal", `the content was blocked (${blocked})`);
			model = body.modelVersion ?? model;
			const prompt = body.usageMetadata?.promptTokenCount ?? 0;
			const cached = body.usageMetadata?.cachedContentTokenCount ?? 0;
			return {
				text: (candidate?.content?.parts ?? []).filter((p) => !p.thought).map((p) => p.text ?? "").join(""),
				usage: {
					inputTokens: prompt - cached,
					cachedInputTokens: cached,
					cacheWriteTokens: 0,
					outputTokens: body.usageMetadata?.candidatesTokenCount ?? 0,
					thinkingTokens: body.usageMetadata?.thoughtsTokenCount ?? 0,
				},
			};
		});
		return {
			output,
			usage,
			model,
			provider: "google",
		};
	}
}
