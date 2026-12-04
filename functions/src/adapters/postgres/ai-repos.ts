/**
 * The AI stores on Postgres (S176 AC 5, AC 7, AC 8; ADR-018): the spend meter's months, reservations, alert flags and
 * once-a-day markers, and the AI log (items, rounds, failure-day flags). The tables are in `schema.ts`, created by
 * migration `0017_ai_groundwork`; law L3 labels each `none` (game data and the owner's own words; no user id).
 */
import { aiSpendTotals } from "@bt/domain";
import type { AiOutputLogItem, AiRoundLog } from "@bt/domain";
import type {
	AiBudgetAlert, AiItemQuery, AiItemWrite, AiOutputRepository, AiReservation, AiSpendRepository, AiSpendTotals,
} from "@bt/ports";
import type { SQL } from "drizzle-orm";
import {
	and, asc, eq, inArray, isNull, sql,
} from "drizzle-orm";
import type { PostgresDb } from "./repos.js";
import {
	aiAlerts, aiFailureDays, aiItems, aiMarkers, aiRounds, aiSpend, aiSpendMonths,
} from "./schema.js";

/** The spend meter's store on Postgres. */
export class PostgresAiSpendRepository implements AiSpendRepository
{
	constructor(private readonly db: PostgresDb) {}

	/**
	 * Raises the month's running total only where it stays at or under `cap` (one conditional `UPDATE`, whose row lock
	 * serializes racing reservations), then records the reservation. A crash between the two leaves the month counted
	 * high, never low, so the cap still holds.
	 */
	async reserve(reservation: AiReservation, cap: number): Promise<boolean>
	{
		await this.db.insert(aiSpendMonths).values({
			month: reservation.month,
			used: 0,
		}).onConflictDoNothing();
		const raised = await this.db.update(aiSpendMonths).set({
			used: sql`${aiSpendMonths.used} + ${reservation.amount}`,
		}).where(and(eq(aiSpendMonths.month, reservation.month), sql`${aiSpendMonths.used} + ${reservation.amount} <= ${cap}`)).returning({
			month: aiSpendMonths.month,
		});
		if (raised.length === 0) return false;
		await this.db.insert(aiSpend).values({
			id: reservation.id,
			month: reservation.month,
			amount: reservation.amount,
			mode: reservation.mode,
			reservedAt: reservation.at,
		});
		return true;
	}

	async settle(id: string, actual: number, at: string): Promise<void>
	{
		const [row] = await this.db.update(aiSpend).set({
			actual,
			settledAt: at,
		}).where(and(eq(aiSpend.id, id), isNull(aiSpend.settledAt))).returning({
			month: aiSpend.month,
			amount: aiSpend.amount,
		});
		if (!row) return;
		await this.db.update(aiSpendMonths).set({
			used: sql`${aiSpendMonths.used} + ${actual - row.amount}`,
		}).where(eq(aiSpendMonths.month, row.month));
	}

	async release(id: string): Promise<void>
	{
		const [row] = await this.db.delete(aiSpend).where(and(eq(aiSpend.id, id), isNull(aiSpend.settledAt))).returning({
			month: aiSpend.month,
			amount: aiSpend.amount,
		});
		if (!row) return;
		await this.db.update(aiSpendMonths).set({
			used: sql`${aiSpendMonths.used} - ${row.amount}`,
		}).where(eq(aiSpendMonths.month, row.month));
	}

	async totals(month: string, now: Date): Promise<AiSpendTotals>
	{
		const rows = await this.db.select().from(aiSpend).where(eq(aiSpend.month, month));
		return aiSpendTotals(rows.map((r) => ({
			amount: r.amount,
			actual: r.actual,
			mode: r.mode,
			reservedAt: r.reservedAt,
		})), now);
	}

	async alertSent(month: string, alert: AiBudgetAlert): Promise<boolean>
	{
		const rows = await this.db.select({
			month: aiAlerts.month,
		}).from(aiAlerts).where(and(eq(aiAlerts.month, month), eq(aiAlerts.kind, alert)));
		return rows.length > 0;
	}

	async markAlertSent(month: string, alert: AiBudgetAlert, at: string): Promise<void>
	{
		await this.db.insert(aiAlerts).values({
			month,
			kind: alert,
			sentAt: at,
		}).onConflictDoNothing();
	}

	async markOnce(name: string, day: string): Promise<boolean>
	{
		const rows = await this.db.insert(aiMarkers).values({
			name,
			day,
		}).onConflictDoNothing().returning({
			name: aiMarkers.name,
		});
		return rows.length > 0;
	}
}

type ItemRow = typeof aiItems.$inferSelect;

/** A stored item without its rounds, as `find` answers it. */
function toItem(row: ItemRow): AiItemWrite & { id: string }
{
	return {
		id: row.id,
		key: row.key,
		job: row.job as AiItemWrite["job"],
		subject: row.subject,
		sourceVersion: row.sourceVersion,
		promptVersion: row.promptVersion,
		writerModel: row.writerModel,
		checkerModel: row.checkerModel,
		facts: row.facts,
		factsHash: row.factsHash,
		verdict: row.verdict,
		verdictAt: row.verdictAt,
		attempts: row.attempts,
		published: row.published,
		costUsd: row.costUsd,
	};
}

/** An item without its key, as the log lists it. */
function withoutKey({ key: _key, ...item }: AiItemWrite & { id: string }): Omit<AiItemWrite, "key"> & { id: string }
{
	return item;
}

/** The UTC day of a stored verdict time. */
const VERDICT_DAY = sql`substring(${aiItems.verdictAt} from 1 for 10)`;

/** The AI log on Postgres. */
export class PostgresAiOutputRepository implements AiOutputRepository
{
	constructor(private readonly db: PostgresDb) {}

	async find(key: string): Promise<(AiItemWrite & { id: string }) | null>
	{
		const [row] = await this.db.select().from(aiItems).where(eq(aiItems.key, key));
		return row ? toItem(row) : null;
	}

	async save(item: AiItemWrite): Promise<string>
	{
		const { key, ...rest } = item;
		const [row] = await this.db.insert(aiItems).values({
			id: crypto.randomUUID(),
			key,
			...rest,
		}).onConflictDoUpdate({
			target: aiItems.key,
			set: rest,
		}).returning({
			id: aiItems.id,
		});
		return row!.id;
	}

	async addRound(itemId: string, round: Omit<AiRoundLog, "seq">): Promise<void>
	{
		const [last] = await this.db.select({
			seq: sql<number>`coalesce(max(${aiRounds.seq}), 0)`,
		}).from(aiRounds).where(eq(aiRounds.itemId, itemId));
		await this.db.insert(aiRounds).values({
			itemId,
			seq: Number(last?.seq ?? 0) + 1,
			kind: round.kind,
			model: round.model,
			draft: round.draft,
			ruleErrors: round.ruleErrors,
			agentErrors: round.agentErrors,
			usage: round.usage,
			costUsd: round.costUsd,
			at: round.at,
			failure: round.failure ?? null,
		});
	}

	async list(query: AiItemQuery): Promise<AiOutputLogItem[]>
	{
		return this.itemsWhere(and(
			sql`${VERDICT_DAY} BETWEEN ${query.fromDay} AND ${query.toDay}`,
			query.job ? eq(aiItems.job, query.job) : undefined,
		));
	}

	/** The items `where` picks, oldest verdict first, each with its rounds and correction. */
	private async itemsWhere(where: SQL | undefined): Promise<AiOutputLogItem[]>
	{
		const items = await this.db.select().from(aiItems).where(where).orderBy(asc(aiItems.verdictAt), asc(aiItems.id));
		if (items.length === 0) return [];
		const rounds = await this.db.select().from(aiRounds).where(inArray(aiRounds.itemId, items.map((i) => i.id))).orderBy(asc(aiRounds.seq));
		return items.map((row) => ({
			...withoutKey(toItem(row)),
			rounds: rounds.filter((r) => r.itemId === row.id).map((r): AiRoundLog => ({
				seq: r.seq,
				kind: r.kind,
				model: r.model,
				draft: r.draft,
				ruleErrors: r.ruleErrors,
				agentErrors: r.agentErrors,
				usage: r.usage,
				costUsd: r.costUsd,
				at: r.at,
				...r.failure !== null && {
					failure: r.failure,
				},
			})),
			correction: row.correctionText === null ? null : {
				text: row.correctionText,
				note: row.correctionNote ?? "",
				at: row.correctedAt ?? "",
			},
		}));
	}

	async correct(id: string, correction: { text: string;
		note: string;
		at: string; }): Promise<AiOutputLogItem | null>
	{
		await this.db.update(aiItems).set({
			correctionText: correction.text,
			correctionNote: correction.note,
			correctedAt: correction.at,
		}).where(eq(aiItems.id, id));
		const [item] = await this.itemsWhere(eq(aiItems.id, id));
		return item ?? null;
	}

	async unsentFailureDays(fromDay: string, toDay: string): Promise<string[]>
	{
		const rows = await this.db.selectDistinct({
			day: sql<string>`${VERDICT_DAY}`,
		}).from(aiItems).where(and(
			eq(aiItems.verdict, "failed"),
			sql`${VERDICT_DAY} BETWEEN ${fromDay} AND ${toDay}`,
			sql`NOT EXISTS (SELECT 1 FROM ${aiFailureDays} WHERE ${aiFailureDays.day} = ${VERDICT_DAY})`,
		)).orderBy(sql`1`);
		return rows.map((r) => r.day);
	}

	async markFailureDaySent(day: string, at: string): Promise<void>
	{
		await this.db.insert(aiFailureDays).values({
			day,
			sentAt: at,
		}).onConflictDoNothing();
	}
}
