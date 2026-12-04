/**
 * BT's AI ports (S176; ADR-012): a language model behind one interface, so no provider's SDK or URL reaches the domain,
 * the spend meter's store, and the log every AI item and round is kept in (the cache, the owner's corrections and the
 * training export read it). Adapters: `functions/src/adapters/ai/` (Anthropic, OpenAI, Google, Workers AI, a stub),
 * `functions/src/adapters/postgres/ai-repos.ts` and `functions/src/adapters/memory/ai-repos.ts`.
 */
import type {
	AiCallMode, AiFactPack, AiJob, AiOutputLogItem, AiProvider, AiRoundLog, AiUsage, AiVerdict,
} from "@bt/domain";

/** The JSON schema a model's output must match: the subset every provider's structured output takes (object, array, string, number, integer, boolean, enum). */
export type AiJsonSchema = Readonly<Record<string, unknown>>;

/** One call to a model (S176 AC 1). */
export interface AiGenerateRequest
{
	/** The provider's model id, a key of `AI_PRICES`. */
	model: string;
	/**
	 * The fixed instructions, the same on every call of a job: marked cacheable, so a provider's prompt caching bills
	 * re-reads at its cache price (Anthropic's explicit `cache_control`; OpenAI and Gemini cache a stable prefix themselves).
	 */
	instructions: {
		text: string;
		cacheable: true;
	};
	/** What changes per call: the fact pack and, for a revision, the draft and the checks' errors. */
	input: string;
	/** The JSON schema the output must match; an adapter retries once on output that doesn't, then fails. */
	schema: AiJsonSchema;
	/** The most output the call may bill, thinking included; the meter reserves it. */
	maxOutputTokens: number;
	/** Reasoning effort, always low for these jobs (the research's caveat: thinking can double output costs). */
	effort: "low";
}

/** What a call answered (S176 AC 1): the parsed output, matching the request's schema, and what it used. */
export interface AiGenerateResult
{
	output: unknown;
	usage: AiUsage;
	/** The model that answered, as the provider names it. */
	model: string;
	provider: AiProvider;
}

/**
 * Why a call failed: `transport` (a 5xx or 529, a 408 or 429, a timeout, a network error: worth trying again later),
 * `refusal` (the model declined, or the provider blocked the content), `status` (any other refused request: a bad key, an
 * unknown model) or `schema` (output that still failed the schema after one retry). `usage` is what the failed call
 * billed, when the provider answered with any.
 */
export interface AiCallFailure
{
	readonly aiFailure: "transport" | "refusal" | "status" | "schema";
	readonly usage?: AiUsage;
}

/**
 * A language model (S176 AC 1). `generate` answers the parsed output or throws an error carrying {@link AiCallFailure}.
 * Every call goes through the spend meter (`functions/src/services/ai-meter.ts`), never straight to an adapter.
 */
export interface AiModelClient
{
	generate(request: AiGenerateRequest): Promise<AiGenerateResult>;
}

/** One reservation the meter makes before a call (S176 AC 5). */
export interface AiReservation
{
	id: string;
	/** The UTC month it counts against, `YYYY-MM`. */
	month: string;
	/** The call's most cost, US dollars. */
	amount: number;
	/** A batch call's reservation (S178) waits for its results, however long; an immediate one counts in full after 15 minutes unsettled. */
	mode: AiCallMode;
	/** ISO time it was made. */
	at: string;
}

/** A month's spend: settled calls plus stale immediate reservations (`spent`), and every reservation still open (`reserved`). */
export interface AiSpendTotals
{
	spent: number;
	reserved: number;
}

/** The owner's two budget emails a month (S176 AC 5): crossing 80%, and reaching the cap. */
export type AiBudgetAlert = "alert" | "stopped";

/**
 * The spend meter's store (S176 AC 5). A reservation is taken only when the month's spent plus reserved plus it stays
 * at or under the cap, checked and recorded in one step, so two calls racing for the last dollars can't both pass it.
 */
export interface AiSpendRepository
{
	/** Records `reservation` and answers true, or answers false (recording nothing) when it would pass `cap`. */
	reserve(reservation: AiReservation, cap: number): Promise<boolean>;
	/** Replaces a reservation's amount with what the call cost; a no-op for an unknown or settled id. */
	settle(id: string, actual: number, at: string): Promise<void>;
	/** Removes an unsettled reservation whose call billed nothing (a transport error) or whose batch was cancelled or expired. */
	release(id: string): Promise<void>;
	/** The month's totals as of `now` (an immediate reservation unsettled for 15 minutes counts as spent). */
	totals(month: string, now: Date): Promise<AiSpendTotals>;
	/** Whether the month's `alert` email went out. */
	alertSent(month: string, alert: AiBudgetAlert): Promise<boolean>;
	/** Records that it went out (after the send succeeds). */
	markAlertSent(month: string, alert: AiBudgetAlert, at: string): Promise<void>;
	/**
	 * Records a once-a-day marker (`name` on UTC `day`) and answers true the first time, false after: the Worker's
	 * warnings that `AI_ALERT_EMAIL` is unset are logged at most once a day this way.
	 */
	markOnce(name: string, day: string): Promise<boolean>;
}

/** An item as the writer stores it, before its rounds are added (S176 AC 7, AC 8). */
export interface AiItemWrite
{
	key: string;
	job: AiJob;
	subject: string;
	sourceVersion: string;
	promptVersion: string;
	writerModel: string;
	checkerModel: string;
	facts: AiFactPack;
	factsHash: string;
	verdict: AiVerdict;
	/** ISO time the verdict was reached: a failure's UTC day for the daily report is read from it. */
	verdictAt: string;
	attempts: number;
	published: string | null;
	costUsd: number;
}

/** The range the admin list and the export read: UTC days, inclusive, of each item's verdict. */
export interface AiItemQuery
{
	job?: AiJob;
	fromDay: string;
	toDay: string;
}

/**
 * The AI log and cache (S176 AC 7, AC 8): one item per key, each with its rounds, its final verdict and the owner's
 * correction. Game data and the owner's own words only: no fan's data and no user id (law L3's `none`).
 */
export interface AiOutputRepository
{
	/** The item stored under `key`, without its rounds; null when none. */
	find(key: string): Promise<(AiItemWrite & { id: string }) | null>;
	/** Stores an item's state under its key (a new key gets a new id, an existing one keeps its id and rounds); answers its id. */
	save(item: AiItemWrite): Promise<string>;
	/** Appends one round to an item, numbered after its last. */
	addRound(itemId: string, round: Omit<AiRoundLog, "seq">): Promise<void>;
	/** Items with their rounds and correction whose verdict day falls in the range, oldest first. */
	list(query: AiItemQuery): Promise<AiOutputLogItem[]>;
	/** Stores the owner's corrected text and note beside an item (a second replaces the first); answers the item, or null for an unknown id. */
	correct(id: string, correction: { text: string;
		note: string;
		at: string; }): Promise<AiOutputLogItem | null>;
	/** The UTC days in the range holding `failed` items whose daily report hasn't been sent. */
	unsentFailureDays(fromDay: string, toDay: string): Promise<string[]>;
	/** Marks a day's failure report sent (after the send succeeds). */
	markFailureDaySent(day: string, at: string): Promise<void>;
}
