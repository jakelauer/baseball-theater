/**
 * Records each AI provider's answers into `fixtures/ai/<provider>-generate.json` once (S176 AC 2), for the adapters'
 * tests: one small call that succeeds and one naming a model that doesn't exist (an error status). Runs only with
 * `BT_USE_LIVE_AI=1`, and only for the providers whose key is in the shell's environment (`ANTHROPIC_API_KEY`,
 * `OPENAI_API_KEY`, `GEMINI_API_KEY`, `CLOUDFLARE_AI_TOKEN` with `CLOUDFLARE_ACCOUNT_ID`): keys are never written to a
 * file, and a recording keeps only the response's status and body, never the request's headers. Costs well under a cent.
 *
 * Usage: `BT_USE_LIVE_AI=1 ANTHROPIC_API_KEY=… pnpm --filter @bt/functions exec tsx src/scripts/ai-record-fixtures.ts`
 */
import { readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import type { AiModelClient } from "@bt/ports";
import type { AiFetch } from "../adapters/ai/common.js";
import type { AiSecrets } from "../adapters/ai/index.js";
import { providerClients } from "../adapters/ai/index.js";
import { AI_WRITER_SCHEMA } from "../services/ai-write.js";

/** Each fixture's file stem → the provider key `providerClients` builds. */
export const AI_FIXTURE_PROVIDERS = {
	anthropic: "anthropic",
	openai: "openai",
	gemini: "google",
	"workers-ai": "workers-ai",
} as const;

/** The fixture file of a provider. */
export function aiFixturePath(stem: keyof typeof AI_FIXTURE_PROVIDERS): string
{
	return fileURLToPath(new URL(`../../../fixtures/ai/${stem}-generate.json`, import.meta.url));
}

/** A `fetch` that keeps the last answer's status and body. */
function recording(): { fetcher: AiFetch;
	last: () => { status: number;
		body: unknown; }; }
{
	let last = {
		status: 0,
		body: null as unknown,
	};
	return {
		fetcher: async (input, init) =>
		{
			const response = await fetch(input, init);
			const text = await response.clone().text();
			last = {
				status: response.status,
				body: JSON.parse(text) as unknown,
			};
			return response;
		},
		last: () => last,
	};
}

async function record(stem: keyof typeof AI_FIXTURE_PROVIDERS, secrets: AiSecrets): Promise<boolean>
{
	const tape = recording();
	const client: AiModelClient | undefined = providerClients(secrets, tape.fetcher)[AI_FIXTURE_PROVIDERS[stem]];
	if (!client) return false;
	const fixture = JSON.parse(await readFile(aiFixturePath(stem), "utf8")) as { model: string;
		request: { instructions: string;
			input: string;
			errorModel: string; }; };
	const request = (model: string) => ({
		model,
		instructions: {
			text: fixture.request.instructions,
			cacheable: true as const,
		},
		input: fixture.request.input,
		schema: AI_WRITER_SCHEMA,
		maxOutputTokens: 200,
		effort: "low" as const,
	});
	await client.generate(request(fixture.model));
	const success = tape.last();
	await client.generate(request(stem === "workers-ai" ? "@cf/bt/no-such-model" : fixture.request.errorModel)).catch(() => undefined);
	const error = tape.last();
	await writeFile(aiFixturePath(stem), `${JSON.stringify({
		recordedLive: true,
		note: "Recorded live with BT_USE_LIVE_AI=1 (src/scripts/ai-record-fixtures.ts); the request's headers, and so its key, were never kept.",
		recordedAt: new Date().toISOString(),
		...fixture,
		success,
		error,
	}, null, "\t")}\n`);
	return true;
}

if (import.meta.main)
{
	if (process.env.BT_USE_LIVE_AI !== "1")
	{
		console.error("ai-record-fixtures: set BT_USE_LIVE_AI=1 (and a provider's key) to call the providers");
		process.exit(2);
	}
	for (const stem of Object.keys(AI_FIXTURE_PROVIDERS) as (keyof typeof AI_FIXTURE_PROVIDERS)[])
	{
		console.log(`${stem}: ${await record(stem, process.env as AiSecrets) ? "recorded" : "skipped (no key in the environment)"}`);
	}
}
