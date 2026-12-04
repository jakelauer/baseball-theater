/**
 * The verification loop (S176 AC 6; owner, 2026-11-22: *"I imagine I could have the recap system write a recap AND
 * evaluate the output with a fact checker agent until it's verified"*): {@link writeVerified} is the only way any AI text
 * feature gets text. The writer drafts from the job's facts alone; the rules checker (`checkFactsByRule`) then the
 * fact-checker agent (the job's checker model) find what the facts don't support; their errors go back to the writer
 * word for word, for at most `AI_MAX_REVISIONS` revisions; then the escalation model makes one pass (owner, 2026-11-23:
 * *"if it fails after 3, it should bump the model up to Fable for a single pass. If that fails, it should email [the
 * owner's address] with a report about what happened."*: the daily report is `ai-reports.ts`). Every call goes through
 * the meter, every round is logged, and an item is cached by its key (AC 7).
 */
import type {
	AiFactPack, AiItemKey, AiJob, AiRoundKind, AiUsage, AiVerdict,
} from "@bt/domain";
import {
	AI_MAX_ATTEMPTS, AI_MAX_REVISIONS, aiItemKeyString, aiItemMayRun, aiSourceVersion, checkFactsByRule, contentHash,
} from "@bt/domain";
import type {
	AiGenerateRequest, AiItemWrite, AiJsonSchema, AiModelClient, AiOutputRepository,
} from "@bt/ports";
import { addUsage, NO_USAGE } from "../adapters/ai/common.js";
import type { AiConfig } from "./ai-config.js";
import type { AiMeterDeps, MeteredCall } from "./ai-meter.js";
import {
	aiReservationFits, meteredGenerate, requestMostCost,
} from "./ai-meter.js";

/** One item to write: its job and subject, the version of what its facts were built from, and the job's prompt. */
export interface AiWriteJob
{
	job: AiJob;
	/** A `gamePk`, a game and inning (`<gamePk>:<inning>`) or a date. */
	subject: string;
	/** ADR-022's version of the source data; a live job's key uses the fact pack's hash instead. */
	dataVersion: string;
	/** Changes whenever the job's instructions do, so a new prompt is a new key. */
	promptVersion: string;
	/** The writer's fixed instructions (cacheable). */
	writerInstructions: string;
	/** The fact checker's; {@link AI_CHECKER_INSTRUCTIONS} when absent. */
	checkerInstructions?: string;
	maxOutputTokens: number;
}

/** What a job may change about the loop (S176 AC 6). */
export interface WriteVerifiedOptions
{
	skipAgentCheck?: boolean;
	/** Lower than {@link AI_MAX_REVISIONS}; never higher. */
	maxRevisions?: number;
	skipEscalation?: boolean;
	/** A first draft got some other way (S178's batched draft), checked as round one. */
	firstDraft?: string;
}

/** What the loop needs: the meter's deps, the model client, the log and the configuration. */
export interface AiWriteDeps extends AiMeterDeps
{
	client: AiModelClient;
	outputs: AiOutputRepository;
	config: AiConfig;
}

/** What the loop answered: the item's verdict and published text (null: nothing to show), or no item when no model is configured. */
export interface WriteVerifiedResult
{
	verdict: AiVerdict;
	published: string | null;
	itemId: string;
}

/** The fact checker's fixed instructions when a job brings none. */
export const AI_CHECKER_INSTRUCTIONS = "You are a baseball fact checker. You are given a fact pack (JSON) and a draft. List every claim in the draft that the fact pack does not support, each as one specific error naming the claim and what the facts say instead. Judge only against the fact pack, never your own knowledge. Answer an empty list when every claim is supported.";

/** The writer's output: the text. */
export const AI_WRITER_SCHEMA: AiJsonSchema = {
	type: "object",
	properties: {
		text: {
			type: "string",
		},
	},
	required: ["text"],
	additionalProperties: false,
};

/** The fact checker's output: its errors. */
export const AI_CHECKER_SCHEMA: AiJsonSchema = {
	type: "object",
	properties: {
		errors: {
			type: "array",
			items: {
				type: "string",
			},
		},
	},
	required: ["errors"],
	additionalProperties: false,
};

/** The key of an item (S176 AC 7). */
export function aiItemKey(job: AiWriteJob, factsHash: string, models: { writer: string;
	checker: string; }): AiItemKey
{
	return {
		job: job.job,
		subject: job.subject,
		sourceVersion: aiSourceVersion(job.job, job.dataVersion, factsHash),
		promptVersion: job.promptVersion,
		writerModel: models.writer,
		checkerModel: models.checker,
	};
}

/** How a run of the loop stopped short of a verdict of its checks: a budget refusal, or a failed call. */
type Stop = { verdict: "budget_stopped" } | { verdict: "retryable" | "failed";
	failure: string; };

/**
 * Writes one item, verified, or nothing (S176 AC 6, AC 7). With no models configured for the job it makes no call and
 * answers null. A key whose item is `verified` or `failed` is answered from the log without a call; a `retryable` one is
 * tried again under `AI_MAX_ATTEMPTS`, a `budget_stopped` one only when its first reservation would now fit. A budget
 * refusal mid-loop ends the item `budget_stopped`, publishing nothing; a transport error `retryable`; any other failed
 * call `failed`.
 */
export async function writeVerified(job: AiWriteJob, facts: AiFactPack, options: WriteVerifiedOptions, deps: AiWriteDeps): Promise<WriteVerifiedResult | null>
{
	const models = deps.config.jobs[job.job];
	if (!models) return null;
	const factsHash = contentHash(facts);
	const key = aiItemKeyString(aiItemKey(job, factsHash, models));
	const existing = await deps.outputs.find(key);
	const writerRequest = (input: string, model = models.writer): AiGenerateRequest => ({
		model,
		instructions: {
			text: job.writerInstructions,
			cacheable: true,
		},
		input,
		schema: AI_WRITER_SCHEMA,
		maxOutputTokens: job.maxOutputTokens,
		effort: "low",
	});
	if (existing)
	{
		const fits = existing.verdict === "budget_stopped" ? await aiReservationFits(deps, requestMostCost(writerRequest(JSON.stringify({
			facts,
		}))) ?? Infinity) : true;
		if (!aiItemMayRun(existing, fits)) return {
			verdict: existing.verdict,
			published: existing.verdict === "verified" ? existing.published : null,
			itemId: existing.id,
		};
	}
	const item: AiItemWrite = {
		key,
		job: job.job,
		subject: job.subject,
		sourceVersion: aiSourceVersion(job.job, job.dataVersion, factsHash),
		promptVersion: job.promptVersion,
		writerModel: models.writer,
		checkerModel: models.checker,
		facts,
		factsHash,
		verdict: existing?.verdict ?? "retryable",
		verdictAt: deps.now().toISOString(),
		attempts: existing?.attempts ?? 0,
		published: null,
		costUsd: existing?.costUsd ?? 0,
	};
	const itemId = await deps.outputs.save(item);
	let cost = item.costUsd;

	/** Logs one round: the writer's (or escalation's) call and the checker's together. */
	const logRound = async (kind: AiRoundKind, model: string, draft: string | null, ruleErrors: string[], agentErrors: string[], usage: AiUsage, roundCost: number,
		failure?: string) =>
	{
		cost += roundCost;
		await deps.outputs.addRound(itemId, {
			kind,
			model,
			draft,
			ruleErrors,
			agentErrors,
			usage,
			costUsd: roundCost,
			at: deps.now().toISOString(),
			...failure && {
				failure,
			},
		});
	};
	/** The item's end: stored with its verdict, its time and its cost. */
	const finish = async (verdict: AiVerdict, published: string | null, attempts = item.attempts): Promise<WriteVerifiedResult> =>
	{
		await deps.outputs.save({
			...item,
			verdict,
			verdictAt: deps.now().toISOString(),
			attempts,
			published,
			costUsd: cost,
		});
		return {
			verdict,
			published,
			itemId,
		};
	};
	/** A call that didn't answer, as the item's end. */
	const stopFor = (call: Exclude<MeteredCall, { kind: "ok" }>): Stop =>
	{
		if (call.kind === "refused") return call.reason === "budget" ? {
			verdict: "budget_stopped",
		} : {
			verdict: "failed",
			failure: "the model is not in AI_PRICES",
		};
		return {
			verdict: call.failure === "transport" ? "retryable" : "failed",
			failure: `${call.failure}: ${call.message}`,
		};
	};
	const end = async (stop: Stop): Promise<WriteVerifiedResult> =>
	{
		if (stop.verdict !== "retryable") return finish(stop.verdict, null);
		const attempts = item.attempts + 1;
		return finish(attempts >= AI_MAX_ATTEMPTS ? "failed" : "retryable", null, attempts);
	};

	/** Writes (or takes) a draft and checks it; answers its errors, or how the round stopped. */
	const round = async (kind: AiRoundKind, model: string, input: string | null, given?: string): Promise<{ draft: string;
		ruleErrors: string[];
		agentErrors: string[]; } | Stop> =>
	{
		let usage = NO_USAGE;
		let roundCost = 0;
		let draft = given ?? "";
		if (input !== null)
		{
			const written = await meteredGenerate(deps, deps.client, writerRequest(input, model));
			if (written.kind !== "ok")
			{
				const stop = stopFor(written);
				await logRound(kind, model, null, [], [], written.kind === "failed" ? written.usage : NO_USAGE, written.kind === "failed" ? written.costUsd : 0, "failure" in stop ? stop.failure : "budget refused");
				return stop;
			}
			usage = written.result.usage;
			roundCost = written.costUsd;
			draft = (written.result.output as { text: string }).text;
		}
		const ruleErrors = checkFactsByRule(draft, facts);
		let agentErrors: string[] = [];
		if (!options.skipAgentCheck)
		{
			const checked = await meteredGenerate(deps, deps.client, {
				model: models.checker,
				instructions: {
					text: job.checkerInstructions ?? AI_CHECKER_INSTRUCTIONS,
					cacheable: true,
				},
				input: JSON.stringify({
					facts,
					draft,
				}),
				schema: AI_CHECKER_SCHEMA,
				maxOutputTokens: 1024,
				effort: "low",
			});
			if (checked.kind !== "ok")
			{
				const stop = stopFor(checked);
				await logRound(kind, model, draft, ruleErrors, [], checked.kind === "failed" ? addUsage(usage, checked.usage) : usage, roundCost + (checked.kind === "failed" ? checked.costUsd : 0),
					"failure" in stop ? stop.failure : "budget refused");
				return stop;
			}
			agentErrors = (checked.result.output as { errors: string[] }).errors;
			usage = addUsage(usage, checked.result.usage);
			roundCost += checked.costUsd;
		}
		await logRound(kind, model, draft, ruleErrors, agentErrors, usage, roundCost);
		return {
			draft,
			ruleErrors,
			agentErrors,
		};
	};

	const revisions = Math.min(options.maxRevisions ?? AI_MAX_REVISIONS, AI_MAX_REVISIONS);
	let last: { draft: string;
		ruleErrors: string[];
		agentErrors: string[]; } | null = null;
	for (let n = 0; n <= revisions; n++)
	{
		const input = n === 0 ? (options.firstDraft === undefined ? JSON.stringify({
			facts,
		}) : null) : JSON.stringify({
			facts,
			previousDraft: last!.draft,
			errors: [...last!.ruleErrors, ...last!.agentErrors],
		});
		const result = await round(n === 0 ? "draft" : "revision", models.writer, input, n === 0 ? options.firstDraft : undefined);
		if ("verdict" in result) return end(result);
		if (result.ruleErrors.length === 0 && result.agentErrors.length === 0) return finish("verified", result.draft);
		last = result;
	}
	if (options.skipEscalation || !deps.config.escalation) return finish("failed", null);
	const escalated = await round("escalation", deps.config.escalation, JSON.stringify({
		facts,
		lastDraft: last!.draft,
		ruleErrors: last!.ruleErrors,
		agentErrors: last!.agentErrors,
	}));
	if ("verdict" in escalated) return end(escalated);
	return escalated.ruleErrors.length === 0 && escalated.agentErrors.length === 0 ? finish("verified", escalated.draft) : finish("failed", null);
}
