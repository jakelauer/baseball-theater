/**
 * BT's AI groundwork in the domain (S176): what a model call costs, the owner's monthly cap and when it stops AI, the
 * verification loop's limits, the key an AI item is cached under and the one answer shape every AI route sends. Pure:
 * no provider SDK, URL or I/O lives here (ADR-012); the provider adapters are in `functions/src/adapters/ai/`.
 *
 * The owner's decisions behind it (2026-11-22): no fine-tune (*"No fine-tune (Recommended)"*), ready-made models given
 * BT's own facts; a $100 monthly cap (*"$100/month"*, the option reading *"More room for chat use; alert at 80%."*)
 * past which AI features show nothing; and every piece checked by a fact checker until it is verified (*"I imagine I
 * could have the recap system write a recap AND evaluate the output with a fact checker agent until it's verified"*).
 */

import type { AiFactPack } from "./ai-facts.js";

/** Who serves a model. The adapter for each lives in `functions/src/adapters/ai/`. */
export type AiProvider = "anthropic" | "openai" | "google" | "workers-ai";

/**
 * One model's prices in US dollars per million tokens. `cachedInput` is a re-read of a cached prompt, `cacheWrite`
 * writing one (Anthropic's 5-minute cache and OpenAI's on GPT-5.6 and later bill it at 1.25× input; where a provider
 * bills no write surcharge it is the input price). Batch prices are null where the provider has no batch discount
 * (Workers AI): a batch call on such a model is refused, never priced at a guess.
 */
export interface AiPrice
{
	provider: AiProvider;
	input: number;
	cachedInput: number;
	cacheWrite: number;
	output: number;
	batchInput: number | null;
	batchOutput: number | null;
}

/**
 * The day the price table was checked: the research's addendum A (`docs/v3/AI-RESEARCH-2026-11.md`, prices of
 * 2026-11-22, next season's: Gemini 4 Carbon at its December price). The escalation model's row was added on
 * {@link AI_ESCALATION_PRICE_AS_OF}. A price change is a new row value and a new date, never a silent edit.
 */
export const AI_PRICES_AS_OF = "2026-11-22";

/**
 * When Claude Fable's row was looked up (S176 AC 4): the research has no row for the escalation model (the owner's
 * *"bump the model up to Fable"*), so it comes from Anthropic's published pricing on the day S176 was built: Claude
 * Fable 5.2 at $8 input and $40 output per million tokens, cache reads $0.20, a 5-minute cache write 1.25× input, and
 * batch at half price.
 */
export const AI_ESCALATION_PRICE_AS_OF = "2026-12-04";

/** The escalation model's id (the owner's *"bump the model up to Fable"*): the default `BT_AI_MODELS` names it. */
export const AI_ESCALATION_MODEL = "claude-fable-5-2";

/** A row whose cache write costs 1.25× input and whose batch prices are half (Anthropic, and OpenAI from GPT-5.6). */
function price(provider: AiProvider, input: number, cachedInput: number, output: number, writeSurcharge: boolean): AiPrice
{
	return {
		provider,
		input,
		cachedInput,
		cacheWrite: writeSurcharge ? input * 1.25 : input,
		output,
		batchInput: input / 2,
		batchOutput: output / 2,
	};
}

/**
 * Every model BT may name in its configuration, keyed by the id its provider's API takes (S176 AC 4). The Claude ids
 * are Anthropic's; the others are the research's model names as their APIs spell them, which S177's quality test
 * confirms when it sets the configuration. A model missing here is refused before any call is made ({@link aiPriceFor}).
 */
export const AI_PRICES: Readonly<Record<string, AiPrice>> = {
	"claude-haiku-5-5": price("anthropic", 0.10, 0.01, 0.50, true),
	"claude-sonnet-5-5": price("anthropic", 2.00, 0.10, 10.00, true),
	"claude-opus-5-5": price("anthropic", 4.00, 0.20, 20.00, true),
	[AI_ESCALATION_MODEL]: price("anthropic", 8.00, 0.20, 40.00, true),
	"gpt-6-luna": price("openai", 0.10, 0.01, 0.50, true),
	// GPT-5.4 predates the write surcharge (it arrived with GPT-5.6).
	"gpt-5.4-nano": price("openai", 0.20, 0.02, 1.25, false),
	"gpt-6.2-sol": price("openai", 2.00, 0.10, 10.00, true),
	"gpt-6.2-astra": price("openai", 8.00, 0.40, 40.00, true),
	// Gemini 4 caches automatically, with no write surcharge.
	"gemini-3.5-flash-lite": price("google", 0.30, 0.03, 2.50, false),
	"gemini-3.1-pro-preview": price("google", 2.00, 0.20, 12.00, false),
	"gemini-4-carbon": price("google", 4.00, 0.20, 20.00, false),
	// Workers AI lists no cache or batch discount: a cached read costs full input, and batch is refused.
	"@cf/google/gemma-4-26b": {
		provider: "workers-ai",
		input: 0.10,
		cachedInput: 0.10,
		cacheWrite: 0.10,
		output: 0.30,
		batchInput: null,
		batchOutput: null,
	},
};

/** The price row for `model`, or null when the table has none, which refuses the call before it is made. */
export function aiPriceFor(model: string): AiPrice | null
{
	return Object.hasOwn(AI_PRICES, model) ? AI_PRICES[model]! : null;
}

/**
 * What one call used, as every adapter maps its provider's answer (the port's `AiUsage`). `inputTokens` are the
 * uncached input tokens, `cachedInputTokens` the cached prompt re-read, `cacheWriteTokens` the prompt written to the
 * cache; `outputTokens` the visible output and `thinkingTokens` any reasoning a provider counts apart from it (OpenAI's
 * reasoning tokens, Gemini's thoughts), which every provider bills as output.
 */
export interface AiUsage
{
	inputTokens: number;
	cachedInputTokens: number;
	cacheWriteTokens: number;
	outputTokens: number;
	thinkingTokens: number;
}

/** A call made at once, or through a provider's batch API (S178) at its batch price. */
export type AiCallMode = "immediate" | "batch";

const PER_MILLION = 1_000_000;

/**
 * What a call cost in US dollars (S176 AC 4), the one calculation of it (ADR-025): each kind of token at its price,
 * thinking billed as output. A batch call bills input and output at the batch prices (cached reads and cache writes keep
 * theirs); one on a model with no batch price throws, as the call should never have been made.
 */
export function aiCallCost(usage: AiUsage, rates: AiPrice, mode: AiCallMode = "immediate"): number
{
	const batch = mode === "batch";
	if (batch && (rates.batchInput === null || rates.batchOutput === null)) throw new Error(`no batch price for a ${rates.provider} model`);
	const input = batch ? rates.batchInput! : rates.input;
	const output = batch ? rates.batchOutput! : rates.output;
	return (usage.inputTokens * input
		+ usage.cachedInputTokens * rates.cachedInput
		+ usage.cacheWriteTokens * rates.cacheWrite
		+ (usage.outputTokens + usage.thinkingTokens) * output) / PER_MILLION;
}

/**
 * A generous count of the tokens `text` can be (S176 AC 5): one per two characters, above what any provider's
 * tokenizer makes of English or JSON, so a reservation is never smaller than the call it covers.
 */
export function aiInputTokenBound(text: string): number
{
	return Math.ceil(text.length / 2);
}

/**
 * The most a call can cost (S176 AC 5), what the meter reserves before it is made: every input token at the dearer of
 * the input and cache-write prices (a cacheable prompt may be written), plus the maximum output at the output price
 * (thinking counts within it). Batch calls price input and output at the batch prices.
 */
export function aiMostCost(inputTokens: number, maxOutputTokens: number, rates: AiPrice, mode: AiCallMode = "immediate"): number
{
	const batch = mode === "batch";
	if (batch && (rates.batchInput === null || rates.batchOutput === null)) throw new Error(`no batch price for a ${rates.provider} model`);
	const input = Math.max(batch ? rates.batchInput! : rates.input, rates.cacheWrite);
	return (inputTokens * input + maxOutputTokens * (batch ? rates.batchOutput! : rates.output)) / PER_MILLION;
}

/**
 * The owner's monthly AI cap in US dollars (owner, 2026-11-22, asked for a monthly cap, chose *"$100/month"*, the
 * option reading *"More room for chat use; alert at 80%."*). AI features show nothing once it is reached.
 */
export const AI_MONTHLY_CAP_USD = 100;

/** The share of the cap at which the owner is emailed once that month (the same option: *"alert at 80%"*). */
export const AI_ALERT_SHARE = 0.8;

/** Where the month stands against the cap: `open`, `alert` from 80% of it, `stopped` at or past it. */
export type AiBudgetState = "open" | "alert" | "stopped";

/**
 * The month's budget state from its numbers alone (S176 AC 5): `stopped` when spent plus reserved is at or past the
 * cap, `alert` when at or past {@link AI_ALERT_SHARE} of it, otherwise `open`.
 */
export function aiBudgetState(spent: number, reserved: number, cap: number = AI_MONTHLY_CAP_USD): AiBudgetState
{
	const used = spent + reserved;
	if (used >= cap) return "stopped";
	if (used >= cap * AI_ALERT_SHARE) return "alert";
	return "open";
}

/** The UTC calendar month an instant falls in, `YYYY-MM` (S176 AC 5: the cap's month is UTC's). */
export function aiUtcMonth(at: Date): string
{
	return at.toISOString().slice(0, 7);
}

/** The UTC calendar day an instant falls in, `YYYY-MM-DD` (a failure's day for the daily report, S176 AC 6). */
export function aiUtcDay(at: Date): string
{
	return at.toISOString().slice(0, 10);
}

/**
 * An immediate call's reservation left unsettled this long (a crash between call and settle) counts at its full amount
 * for good (S176 AC 5): it is treated as spent. A batch reservation (S178) is exempt and stays reserved until settled.
 */
export const AI_RESERVATION_STALE_MS = 15 * 60 * 1000;

/** A reservation as the month's totals read it: its most cost, what it cost once settled, its mode and when it was made. */
export interface AiSpendRow
{
	amount: number;
	actual: number | null;
	mode: AiCallMode;
	reservedAt: string;
}

/**
 * A month's spent and reserved dollars from its reservations (S176 AC 5), the one calculation both stores use: settled
 * calls at what they cost, and immediate reservations unsettled for {@link AI_RESERVATION_STALE_MS} at their full amount,
 * are spent; every other reservation (a fresh immediate one, any batch one) is reserved.
 */
export function aiSpendTotals(rows: readonly AiSpendRow[], now: Date): { spent: number;
	reserved: number; }
{
	let spent = 0;
	let reserved = 0;
	for (const row of rows)
	{
		if (row.actual !== null) spent += row.actual;
		else if (row.mode === "immediate" && now.getTime() - Date.parse(row.reservedAt) >= AI_RESERVATION_STALE_MS) spent += row.amount;
		else reserved += row.amount;
	}
	return {
		spent,
		reserved,
	};
}

/**
 * Revisions after the first draft before the escalation pass (owner, 2026-11-23, quoted on one line:
 * *"The number of revisions should be more than 2. I'd say if it fails after 3, it should bump the model up to Fable for a single pass"*).
 */
export const AI_MAX_REVISIONS = 3;

/**
 * How many times an item ended by a transport error (a provider's 5xx or 529, a timeout, an outage) is tried before it
 * is `failed` (S176 AC 7). A budget refusal never counts toward it.
 */
export const AI_MAX_ATTEMPTS = 3;

/** The text jobs BT's AI writes (S176 AC 3): each names a writer and a checker model in the configuration. */
export const AI_JOBS = ["recap", "package", "digest", "inning-notes", "explainers"] as const;

export type AiJob = (typeof AI_JOBS)[number];

/** The jobs written while a game is live, whose source version is the fact pack's hash (S176 AC 7). */
export const AI_LIVE_JOBS: readonly AiJob[] = ["inning-notes", "explainers"];

/** Whether `value` names a job. */
export function isAiJob(value: unknown): value is AiJob
{
	return typeof value === "string" && (AI_JOBS as readonly string[]).includes(value);
}

/**
 * Where an item ended: `verified` (published), `failed` (its checks never passed; never tried again), `budget_stopped`
 * (the meter refused a call; tried again once a reservation would fit) or `retryable` (a transport error; tried again
 * up to {@link AI_MAX_ATTEMPTS} times).
 */
export type AiVerdict = "verified" | "failed" | "budget_stopped" | "retryable";

/**
 * What an AI item is cached under (S176 AC 7): one key is sent to a model until it is `verified` or `failed`, and new
 * source data is a new key. `subject` is a `gamePk`, a game and inning (`<gamePk>:<inning>`) or a date.
 */
export interface AiItemKey
{
	job: AiJob;
	subject: string;
	sourceVersion: string;
	promptVersion: string;
	writerModel: string;
	checkerModel: string;
}

/**
 * The source version of an item's key (S176 AC 7): for a postgame or daily job, ADR-022's version of what the facts
 * were built from; for a live job, the fact pack's hash, since a live game's version moves on every pitch.
 */
export function aiSourceVersion(job: AiJob, dataVersion: string, factsHash: string): string
{
	return AI_LIVE_JOBS.includes(job) ? factsHash : dataVersion;
}

/** The key as one string, its parts in a fixed order, the store's unique column. */
export function aiItemKeyString(key: AiItemKey): string
{
	return [key.job, key.subject, key.sourceVersion, key.promptVersion, key.writerModel, key.checkerModel].map(encodeURIComponent).join("|");
}

/** What the cache knows of an item before a tick works on it. */
export interface AiItemState
{
	verdict: AiVerdict;
	/** Tries that ended `retryable`. */
	attempts: number;
}

/**
 * Whether a tick may send an item to a model (S176 AC 7): a new key always; `verified` and `failed` never again;
 * `retryable` while its attempts are under {@link AI_MAX_ATTEMPTS}; `budget_stopped` only when its reservation would
 * now fit (`fits`, spent plus reserved plus its most cost at or under the cap), which never counts as an attempt.
 */
export function aiItemMayRun(item: AiItemState | null, fits: boolean): boolean
{
	if (item === null) return true;
	if (item.verdict === "verified" || item.verdict === "failed") return false;
	if (item.verdict === "retryable") return item.attempts < AI_MAX_ATTEMPTS;
	return fits;
}

/**
 * The one answer shape every AI route sends (S176 AC 9; S178 onward): `output` is what was published, or null whenever
 * nothing is (not written yet, failed, budget stopped, retryable, or no model configured), so a client never learns why.
 */
export interface AiOutputResponse<T>
{
	output: T | null;
}

/** What {@link toAiOutputResponse} reads of a stored item: its verdict and what was published. */
export interface AiPublishable<T>
{
	verdict: AiVerdict;
	published: T | null;
}

/** An item's answer (S176 AC 9): its published output only when it is `verified`; null for no item or any other verdict. */
export function toAiOutputResponse<T>(item: AiPublishable<T> | null): AiOutputResponse<T>
{
	return {
		output: item?.verdict === "verified" ? item.published : null,
	};
}

/** Which call a round was: the first draft, a revision after the checks' errors, or the escalation model's one pass. */
export type AiRoundKind = "draft" | "revision" | "escalation";

/**
 * One round of the verification loop as the log keeps it (S176 AC 8): the draft, each check's errors, and the round's
 * tokens and cost (the writer's call and the checker's together). `failure` names a call that failed instead (a refusal,
 * a schema failure, a transport error, a budget refusal); `draft` is then null.
 */
export interface AiRoundLog
{
	seq: number;
	kind: AiRoundKind;
	model: string;
	draft: string | null;
	ruleErrors: string[];
	agentErrors: string[];
	usage: AiUsage;
	costUsd: number;
	at: string;
	failure?: string;
}

/** The owner's correction of an item (S176 AC 8): the text it should have said and why. */
export interface AiCorrection
{
	text: string;
	note: string;
	at: string;
}

/**
 * One AI item as the log keeps it (S176 AC 8): its key's parts, its fact pack and hash, its verdict and when it was
 * reached, what was published (null unless verified), its total cost, every round and the owner's correction.
 */
export interface AiOutputLogItem
{
	id: string;
	job: AiJob;
	subject: string;
	sourceVersion: string;
	promptVersion: string;
	writerModel: string;
	checkerModel: string;
	facts: AiFactPack;
	factsHash: string;
	verdict: AiVerdict;
	verdictAt: string;
	attempts: number;
	published: string | null;
	costUsd: number;
	rounds: AiRoundLog[];
	correction: AiCorrection | null;
}
