/**
 * What the four provider adapters share (S176 AC 2): the failure they throw, the JSON-schema check of a model's output,
 * the one retry on output that fails it, and the HTTP call over plain `fetch` (no provider SDK, no new dependency).
 */
import type { AiUsage } from "@bt/domain";
import type {
	AiCallFailure, AiGenerateRequest, AiJsonSchema,
} from "@bt/ports";

/** A failed call (the port's {@link AiCallFailure}): its kind, what it billed if anything, and a message naming no key. */
export class AiCallError extends Error implements AiCallFailure
{
	constructor(readonly aiFailure: AiCallFailure["aiFailure"], message: string, readonly usage?: AiUsage)
	{
		super(message);
		this.name = "AiCallError";
	}
}

/** Whether `error` is a call failure of `kind` (the meter and the loop tell transport errors from the rest by it). */
export function isAiFailure(error: unknown, kind?: AiCallFailure["aiFailure"]): error is AiCallFailure
{
	if (typeof error !== "object" || error === null || !("aiFailure" in error)) return false;
	return kind === undefined || (error as AiCallFailure).aiFailure === kind;
}

/** No usage: a call that billed nothing. */
export const NO_USAGE: AiUsage = {
	inputTokens: 0,
	cachedInputTokens: 0,
	cacheWriteTokens: 0,
	outputTokens: 0,
	thinkingTokens: 0,
};

/** Two calls' usage together (a schema retry bills both). */
export function addUsage(a: AiUsage, b: AiUsage): AiUsage
{
	return {
		inputTokens: a.inputTokens + b.inputTokens,
		cachedInputTokens: a.cachedInputTokens + b.cachedInputTokens,
		cacheWriteTokens: a.cacheWriteTokens + b.cacheWriteTokens,
		outputTokens: a.outputTokens + b.outputTokens,
		thinkingTokens: a.thinkingTokens + b.thinkingTokens,
	};
}

/**
 * Where `value` breaks `schema`, as paths and reasons; empty when it matches. Reads the subset BT's schemas use and every
 * provider's structured output takes: `type` (one or a list), `properties`, `required`, `additionalProperties: false`,
 * `items`, `enum`. A provider that enforces the schema itself still has its answer checked here, since not all do.
 */
export function schemaErrors(value: unknown, schema: AiJsonSchema, path = "$"): string[]
{
	const errors: string[] = [];
	const types = schema.type === undefined ? [] : [schema.type].flat() as string[];
	const typeOf = (v: unknown) => (v === null ? "null" : Array.isArray(v) ? "array" : Number.isInteger(v) ? "integer" : typeof v);
	const actual = typeOf(value);
	if (types.length > 0 && !types.some((t) => t === actual || (t === "number" && actual === "integer")))
	{
		return [`${path}: expected ${types.join(" or ")}, got ${actual}`];
	}
	if (Array.isArray(schema.enum) && !schema.enum.includes(value)) errors.push(`${path}: not one of ${JSON.stringify(schema.enum)}`);
	if (actual === "object")
	{
		const object = value as Record<string, unknown>;
		const properties = (schema.properties ?? {}) as Record<string, AiJsonSchema>;
		for (const name of (schema.required ?? []) as string[]) if (!(name in object)) errors.push(`${path}.${name}: missing`);
		for (const [name, v] of Object.entries(object))
		{
			if (properties[name]) errors.push(...schemaErrors(v, properties[name], `${path}.${name}`));
			else if (schema.additionalProperties === false) errors.push(`${path}.${name}: not allowed`);
		}
	}
	if (actual === "array" && schema.items) (value as unknown[]).forEach((v, i) => errors.push(...schemaErrors(v, schema.items as AiJsonSchema, `${path}[${i}]`)));
	return errors;
}

/** What one provider call answered: the output's raw text and what it used. */
export interface RawAnswer
{
	text: string;
	usage: AiUsage;
}

/**
 * Runs `call` and parses its text as JSON matching the request's schema; on output that isn't JSON or fails the schema,
 * calls once more (S176 AC 2: one retry, then an error), the failed answer's usage added, since it was billed.
 */
export async function withSchemaRetry(request: AiGenerateRequest, call: () => Promise<RawAnswer>): Promise<{ output: unknown;
	usage: AiUsage; }>
{
	let usage = NO_USAGE;
	let reason = "";
	for (let attempt = 0; attempt < 2; attempt++)
	{
		const answer = await call();
		usage = addUsage(usage, answer.usage);
		let parsed: unknown;
		try
		{
			parsed = JSON.parse(answer.text);
		}
		catch
		{
			reason = "output is not JSON";
			continue;
		}
		const errors = schemaErrors(parsed, request.schema);
		if (errors.length === 0) return {
			output: parsed,
			usage,
		};
		reason = errors.slice(0, 3).join("; ");
	}
	throw new AiCallError("schema", `output failed the schema twice: ${reason}`, usage);
}

/** The `fetch` an adapter calls: the Worker's own, or a test's. */
export type AiFetch = (input: string, init?: RequestInit) => Promise<Response>;

/** How long a call may take before it counts as a transport failure (a long Fable pass included). */
export const AI_CALL_TIMEOUT_MS = 120_000;

/**
 * POSTs `body` as JSON and answers the parsed response body. A network error, a timeout, a 408, a 429 or any 5xx (529,
 * Anthropic's overload, among them) throws a `transport` failure, worth trying later; any other non-2xx a `status` one.
 * The message carries the status and the provider's own error text, never the request's headers (which hold the key).
 */
export async function postJson(fetcher: AiFetch, url: string, headers: Record<string, string>, body: unknown): Promise<unknown>
{
	let response: Response;
	try
	{
		response = await fetcher(url, {
			method: "POST",
			headers: {
				"content-type": "application/json",
				...headers,
			},
			body: JSON.stringify(body),
			signal: AbortSignal.timeout(AI_CALL_TIMEOUT_MS),
		});
	}
	catch (error)
	{
		throw new AiCallError("transport", `request failed: ${error instanceof Error ? error.name : "unknown"}`);
	}
	const text = await response.text();
	if (!response.ok)
	{
		const kind = response.status === 408 || response.status === 429 || response.status >= 500 ? "transport" : "status";
		throw new AiCallError(kind, `HTTP ${response.status}: ${text.slice(0, 300)}`);
	}
	try
	{
		return JSON.parse(text) as unknown;
	}
	catch
	{
		throw new AiCallError("transport", `HTTP ${response.status}: the body is not JSON`);
	}
}
