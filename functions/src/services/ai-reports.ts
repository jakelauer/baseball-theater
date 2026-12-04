/**
 * The owner's daily report of failed AI items (S176 AC 6; owner, 2026-11-23: *"If that fails, it should email [the
 * owner's address] with a report about what happened"*). So that a bad day can't flood the inbox, failures go out as
 * one email per UTC day (the agent's reading of the owner's words, which name one report per failure; the owner may ask
 * for one each): on each cron tick, each completed UTC day of the last 7 with `failed` items and no sent flag is sent,
 * and its flag is set only after the send succeeds. An item's day is the UTC day its verdict became `failed`. With
 * `AI_ALERT_EMAIL` unset nothing is sent and no flag is set (a warning at most once a UTC day), so the days still in the
 * lookback go out once it is set.
 */
import type { AiOutputLogItem } from "@bt/domain";
import { aiItemKeyString, aiUtcDay } from "@bt/domain";
import type { AiOutputRepository } from "@bt/ports";
import type { AiMeterDeps } from "./ai-meter.js";
import { AI_MAIL_UID, warnEmailUnset } from "./ai-meter.js";

/** How many completed UTC days back a failure is still reported. */
export const AI_FAILURE_LOOKBACK_DAYS = 7;

/** The report of one failed item: its job, subject, key, every round's errors, and the escalation's errors and cost. */
export function failureReport(item: AiOutputLogItem): string
{
	const key = aiItemKeyString({
		job: item.job,
		subject: item.subject,
		sourceVersion: item.sourceVersion,
		promptVersion: item.promptVersion,
		writerModel: item.writerModel,
		checkerModel: item.checkerModel,
	});
	const rounds = item.rounds.map((r) =>
	{
		const errors = [...r.ruleErrors.map((e) => `rules: ${e}`), ...r.agentErrors.map((e) => `checker: ${e}`)];
		const what = r.failure ? `call failed (${r.failure})` : errors.length === 0 ? "no errors" : errors.join("\n    ");
		return `  ${r.kind === "escalation" ? `Escalation (${r.model}, $${r.costUsd.toFixed(4)})` : `Round ${r.seq} ${r.kind} (${r.model})`}:\n    ${what}`;
	});
	return [`${item.job} for ${item.subject} (item ${item.id})`, `  Key: ${key}`, ...rounds, `  Total cost: $${item.costUsd.toFixed(4)}`].join("\n");
}

/**
 * Sends each completed UTC day's failures of the last {@link AI_FAILURE_LOOKBACK_DAYS} not yet sent, one email a day;
 * answers how many days went out. A send that fails leaves its day unflagged for a later tick.
 */
export async function sendAiFailureReports(deps: Pick<AiMeterDeps, "spend" | "now" | "mailer" | "alertEmail" | "warn"> & { outputs: AiOutputRepository }): Promise<number>
{
	const now = deps.now();
	const day = (daysAgo: number) => aiUtcDay(new Date(now.getTime() - daysAgo * 86_400_000));
	const days = await deps.outputs.unsentFailureDays(day(AI_FAILURE_LOOKBACK_DAYS), day(1));
	if (days.length === 0) return 0;
	if (!deps.alertEmail || !deps.mailer)
	{
		await warnEmailUnset(deps, "the daily AI failure report");
		return 0;
	}
	let sent = 0;
	for (const failedDay of days)
	{
		const items = (await deps.outputs.list({
			fromDay: failedDay,
			toDay: failedDay,
		})).filter((i) => i.verdict === "failed");
		try
		{
			await deps.mailer.send({
				uid: AI_MAIL_UID,
				to: deps.alertEmail,
				subject: `BT AI: ${items.length} item${items.length === 1 ? "" : "s"} failed verification on ${failedDay} (UTC)`,
				text: `Nothing was published for these. Each round's errors follow.\n\n${items.map(failureReport).join("\n\n")}`,
			});
		}
		catch (error)
		{
			(deps.warn ?? console.warn)(`ai failure report for ${failedDay} not sent: ${error instanceof Error ? error.name : "error"}`);
			continue;
		}
		await deps.outputs.markFailureDaySent(failedDay, deps.now().toISOString());
		sent++;
	}
	return sent;
}
