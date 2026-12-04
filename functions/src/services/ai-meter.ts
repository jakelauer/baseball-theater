/**
 * The spend meter (S176 AC 5): every model call goes through it. Before a call it reserves the most the call can cost
 * (its input priced, plus its maximum output priced); after, it settles what the call cost. A reservation that would
 * take the month (UTC) past the owner's cap (*"$100/month"*) is refused, and that one call is not made; a refusal is not
 * a state of the month. Crossing 80% emails the owner once that month, and reaching the cap once more, through the
 * existing `Mailer` port to the address in the secret `AI_ALERT_EMAIL`; with it unset, the Worker logs a warning at most
 * once a UTC day (never an address) and sets no flag, so the email goes out once the secret is set.
 */
import type { AiCallMode, AiUsage } from "@bt/domain";
import {
	AI_MONTHLY_CAP_USD, aiBudgetState, aiCallCost, aiInputTokenBound, aiMostCost, aiPriceFor, aiUtcDay, aiUtcMonth,
} from "@bt/domain";
import type {
	AiCallFailure, AiGenerateRequest, AiGenerateResult, AiModelClient, AiSpendRepository, Mailer,
} from "@bt/ports";
import { isAiFailure, NO_USAGE } from "../adapters/ai/common.js";

/** Whose mail the owner's AI emails are, for a mailer that keeps what it sent (no fan's: `MailMessage.uid`). */
export const AI_MAIL_UID = "bt-ai-alerts";

/** The once-a-day marker of the warning that `AI_ALERT_EMAIL` is unset (shared by the budget and failure emails). */
export const AI_ALERT_EMAIL_UNSET = "ai-alert-email-unset";

/** What the meter needs: its store, the clock, the owner's address and a mailer (each absent locally), and the cap. */
export interface AiMeterDeps
{
	spend: AiSpendRepository;
	now: () => Date;
	mailer?: Mailer;
	/** The secret `AI_ALERT_EMAIL`: set by hand by the owner (`wrangler secret put`), never in code, config or docs. */
	alertEmail?: string;
	cap?: number;
	warn?: (message: string) => void;
}

/** How a metered call ended. A `failed` call's cost is what it billed before failing (a schema retry's tokens). */
export type MeteredCall =
	| { kind: "ok";
		result: AiGenerateResult;
		costUsd: number; }
	| { kind: "refused";
		reason: "budget" | "unpriced"; }
	| { kind: "failed";
		failure: AiCallFailure["aiFailure"];
		message: string;
		usage: AiUsage;
		costUsd: number; };

/** The most `request` can cost, or null when its model isn't priced. */
export function requestMostCost(request: AiGenerateRequest, mode: AiCallMode = "immediate"): number | null
{
	const rates = aiPriceFor(request.model);
	if (!rates) return null;
	const tokens = aiInputTokenBound(request.instructions.text + request.input + JSON.stringify(request.schema));
	return aiMostCost(tokens, request.maxOutputTokens, rates, mode);
}

/** Whether a reservation of `amount` would fit this month: spent plus reserved plus it at or under the cap. */
export async function aiReservationFits(deps: AiMeterDeps, amount: number): Promise<boolean>
{
	const { spent, reserved } = await deps.spend.totals(aiUtcMonth(deps.now()), deps.now());
	return spent + reserved + amount <= (deps.cap ?? AI_MONTHLY_CAP_USD);
}

/**
 * Makes one call through the meter (S176 AC 5): an unpriced model is refused (the call is not made), as is a
 * reservation past the cap; otherwise the call is made and settled at its cost, or released when a failure billed
 * nothing. Budget emails are checked after each reservation and settle.
 */
export async function meteredGenerate(deps: AiMeterDeps, client: AiModelClient, request: AiGenerateRequest): Promise<MeteredCall>
{
	const rates = aiPriceFor(request.model);
	const amount = requestMostCost(request);
	if (!rates || amount === null) return {
		kind: "refused",
		reason: "unpriced",
	};
	const now = deps.now();
	const id = crypto.randomUUID();
	const cap = deps.cap ?? AI_MONTHLY_CAP_USD;
	if (!await deps.spend.reserve({
		id,
		month: aiUtcMonth(now),
		amount,
		mode: "immediate",
		at: now.toISOString(),
	}, cap))
	{
		return {
			kind: "refused",
			reason: "budget",
		};
	}
	await checkBudgetEmails(deps);
	try
	{
		const result = await client.generate(request);
		const costUsd = aiCallCost(result.usage, rates);
		await deps.spend.settle(id, costUsd, deps.now().toISOString());
		await checkBudgetEmails(deps);
		return {
			kind: "ok",
			result,
			costUsd,
		};
	}
	catch (error)
	{
		const usage = isAiFailure(error) && error.usage ? error.usage : NO_USAGE;
		const costUsd = aiCallCost(usage, rates);
		if (costUsd > 0) await deps.spend.settle(id, costUsd, deps.now().toISOString());
		else await deps.spend.release(id);
		return {
			kind: "failed",
			// Anything that isn't a known call failure is treated as a transport error: tried again, at most AI_MAX_ATTEMPTS times.
			failure: isAiFailure(error) ? error.aiFailure : "transport",
			message: error instanceof Error ? error.message : String(error),
			usage,
			costUsd,
		};
	}
}

/**
 * Sends the month's budget emails due (S176 AC 5): `alert` once spent plus reserved reaches 80% of the cap, `stopped`
 * once it reaches the cap, each at most once a month (a stored flag, set only after the send succeeds).
 */
export async function checkBudgetEmails(deps: AiMeterDeps): Promise<void>
{
	const now = deps.now();
	const month = aiUtcMonth(now);
	const cap = deps.cap ?? AI_MONTHLY_CAP_USD;
	const { spent, reserved } = await deps.spend.totals(month, now);
	const state = aiBudgetState(spent, reserved, cap);
	if (state === "open") return;
	const due = state === "stopped" ? ["alert", "stopped"] as const : ["alert"] as const;
	for (const kind of due)
	{
		if (await deps.spend.alertSent(month, kind)) continue;
		if (!deps.alertEmail || !deps.mailer)
		{
			await warnEmailUnset(deps, "a budget email");
			return;
		}
		try
		{
			await deps.mailer.send({
				uid: AI_MAIL_UID,
				to: deps.alertEmail,
				subject: kind === "alert" ? `BT AI spend passed 80% of $${cap} for ${month}` : `BT AI spend reached $${cap} for ${month}: AI is stopped`,
				text: `BT's AI calls have spent $${spent.toFixed(2)} with $${reserved.toFixed(2)} reserved this month (${month}, UTC), against the $${cap} cap.${kind === "stopped" ? " Every AI feature now shows nothing until the month changes." : ""}`,
			});
		}
		catch (error)
		{
			(deps.warn ?? console.warn)(`ai budget email not sent: ${error instanceof Error ? error.name : "error"}`);
			return;
		}
		await deps.spend.markAlertSent(month, kind, now.toISOString());
	}
}

/** Logs, at most once a UTC day, that `AI_ALERT_EMAIL` is unset (never an address). */
export async function warnEmailUnset(deps: Pick<AiMeterDeps, "spend" | "now" | "warn">, what: string): Promise<void>
{
	if (await deps.spend.markOnce(AI_ALERT_EMAIL_UNSET, aiUtcDay(deps.now())))
	{
		(deps.warn ?? console.warn)(`ai: AI_ALERT_EMAIL is not set, so ${what} was not sent; set it with wrangler secret put`);
	}
}
