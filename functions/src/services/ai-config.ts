/**
 * Which model does what (S176 AC 3): one read of the Worker's `BT_AI_MODELS` var (`wrangler.jsonc`), never in code.
 * Each job names a writer and a checker model, and one escalation model serves every job (the owner's *"bump the model
 * up to Fable"*). S177's quality test sets the values; until then no job is named, so no call is made and every AI
 * feature shows nothing.
 *
 * `BT_AI_MODELS` is JSON: `{ "escalation": "<model>", "jobs": { "<job>": { "writer": "<model>", "checker": "<model>" } } }`.
 */
import type { AiJob } from "@bt/domain";
import { aiPriceFor, isAiJob } from "@bt/domain";

/** A job's two models. */
export interface AiJobModels
{
	writer: string;
	checker: string;
}

/** What the configuration names: the jobs that may run, and the escalation model (null: no escalation pass). */
export interface AiConfig
{
	jobs: Partial<Record<AiJob, AiJobModels>>;
	escalation: string | null;
}

/** No job and no escalation: what a Worker with nothing configured runs with. */
export const NO_AI_CONFIG: AiConfig = {
	jobs: {},
	escalation: null,
};

/**
 * Reads `env.BT_AI_MODELS` once (S176 AC 3). Anything it can't use is left out with a warning, never guessed: unreadable
 * JSON (no AI at all), an unknown job, or a job or escalation naming a model the price table doesn't price (the meter
 * would refuse its every call). A job whose writer and checker come from the same provider still runs, with a warning
 * naming it, since the owner asked for a different provider where possible.
 */
export function readAiConfig(env: { BT_AI_MODELS?: string }, warn: (message: string) => void = console.warn): AiConfig
{
	if (!env.BT_AI_MODELS) return NO_AI_CONFIG;
	let raw: unknown;
	try
	{
		raw = JSON.parse(env.BT_AI_MODELS);
	}
	catch
	{
		warn("ai config: BT_AI_MODELS is not JSON; no AI job runs");
		return NO_AI_CONFIG;
	}
	const value = (typeof raw === "object" && raw !== null ? raw : {}) as { escalation?: unknown;
		jobs?: unknown; };
	const priced = (model: unknown): model is string => typeof model === "string" && aiPriceFor(model) !== null;
	let escalation: string | null = null;
	if (value.escalation !== undefined)
	{
		if (priced(value.escalation)) escalation = value.escalation;
		else warn(`ai config: the escalation model ${JSON.stringify(value.escalation)} is not in AI_PRICES; no escalation pass runs`);
	}
	const jobs: AiConfig["jobs"] = {};
	for (const [job, models] of Object.entries((typeof value.jobs === "object" && value.jobs !== null ? value.jobs : {}) as Record<string, unknown>))
	{
		const { writer, checker } = (models ?? {}) as { writer?: unknown;
			checker?: unknown; };
		if (!isAiJob(job))
		{
			warn(`ai config: ${job} is not a job; left out`);
			continue;
		}
		if (!priced(writer) || !priced(checker))
		{
			warn(`ai config: job ${job} names a model not in AI_PRICES; it does not run`);
			continue;
		}
		const provider = aiPriceFor(writer)!.provider;
		if (provider === aiPriceFor(checker)!.provider)
		{
			warn(`ai config: job ${job}'s writer and checker both come from ${provider}; the owner asked for a different provider where possible`);
		}
		jobs[job] = {
			writer,
			checker,
		};
	}
	return {
		jobs,
		escalation,
	};
}

/** Every model the configuration names, the escalation model included (the price table's test reads it). */
export function aiConfiguredModels(config: AiConfig): string[]
{
	const models = Object.values(config.jobs).flatMap((m) => [m.writer, m.checker]);
	return [...new Set(config.escalation ? [...models, config.escalation] : models)];
}
