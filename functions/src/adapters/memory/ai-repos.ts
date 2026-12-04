/**
 * The AI stores in memory (S176 AC 5, AC 8): test doubles of the Postgres ones, held to the same contract
 * (`ai-repos.contract.test.ts`). A reservation's check and record happen in one synchronous step, so two racing for the
 * last dollars can't both pass the cap.
 */
import type {
	AiOutputLogItem, AiRoundLog, AiSpendRow,
} from "@bt/domain";
import { aiSpendTotals } from "@bt/domain";
import type {
	AiBudgetAlert, AiItemQuery, AiItemWrite, AiOutputRepository, AiReservation, AiSpendRepository, AiSpendTotals,
} from "@bt/ports";

/** The spend meter's store in memory. */
export class InMemoryAiSpendRepository implements AiSpendRepository
{
	private readonly rows = new Map<string, AiSpendRow & { month: string }>();
	private readonly alerts = new Set<string>();
	private readonly markers = new Set<string>();

	async reserve(reservation: AiReservation, cap: number): Promise<boolean>
	{
		const used = [...this.rows.values()].filter((r) => r.month === reservation.month).reduce((sum, r) => sum + (r.actual ?? r.amount), 0);
		if (used + reservation.amount > cap) return false;
		this.rows.set(reservation.id, {
			month: reservation.month,
			amount: reservation.amount,
			actual: null,
			mode: reservation.mode,
			reservedAt: reservation.at,
		});
		return true;
	}

	async settle(id: string, actual: number): Promise<void>
	{
		const row = this.rows.get(id);
		if (row && row.actual === null) row.actual = actual;
	}

	async release(id: string): Promise<void>
	{
		if (this.rows.get(id)?.actual === null) this.rows.delete(id);
	}

	async totals(month: string, now: Date): Promise<AiSpendTotals>
	{
		return aiSpendTotals([...this.rows.values()].filter((r) => r.month === month), now);
	}

	async alertSent(month: string, alert: AiBudgetAlert): Promise<boolean>
	{
		return this.alerts.has(`${month}|${alert}`);
	}

	async markAlertSent(month: string, alert: AiBudgetAlert): Promise<void>
	{
		this.alerts.add(`${month}|${alert}`);
	}

	async markOnce(name: string, day: string): Promise<boolean>
	{
		const key = `${name}|${day}`;
		if (this.markers.has(key)) return false;
		this.markers.add(key);
		return true;
	}
}

/** The AI log in memory. */
export class InMemoryAiOutputRepository implements AiOutputRepository
{
	private readonly items = new Map<string, AiItemWrite & { id: string;
		rounds: AiRoundLog[];
		correction: AiOutputLogItem["correction"]; }>();
	private readonly sentDays = new Set<string>();

	async find(key: string): Promise<(AiItemWrite & { id: string }) | null>
	{
		const item = this.items.get(key);
		if (!item) return null;
		const {
			rounds: _rounds, correction: _correction, ...rest
		} = item;
		return structuredClone(rest);
	}

	async save(item: AiItemWrite): Promise<string>
	{
		const existing = this.items.get(item.key);
		const id = existing?.id ?? crypto.randomUUID();
		this.items.set(item.key, {
			...structuredClone(item),
			id,
			rounds: existing?.rounds ?? [],
			correction: existing?.correction ?? null,
		});
		return id;
	}

	async addRound(itemId: string, round: Omit<AiRoundLog, "seq">): Promise<void>
	{
		const item = [...this.items.values()].find((i) => i.id === itemId);
		if (!item) throw new Error(`no AI item ${itemId}`);
		item.rounds.push({
			...structuredClone(round),
			seq: item.rounds.length + 1,
		});
	}

	async list(query: AiItemQuery): Promise<AiOutputLogItem[]>
	{
		return [...this.items.values()]
			.filter((i) => i.verdictAt.slice(0, 10) >= query.fromDay && i.verdictAt.slice(0, 10) <= query.toDay && (!query.job || i.job === query.job))
			.sort((a, b) => (a.verdictAt === b.verdictAt ? (a.id < b.id ? -1 : 1) : a.verdictAt < b.verdictAt ? -1 : 1))
			.map(({ key: _key, ...item }) => structuredClone(item));
	}

	async correct(id: string, correction: { text: string;
		note: string;
		at: string; }): Promise<AiOutputLogItem | null>
	{
		const item = [...this.items.values()].find((i) => i.id === id);
		if (!item) return null;
		item.correction = {
			...correction,
		};
		const { key: _key, ...rest } = item;
		return structuredClone(rest);
	}

	async unsentFailureDays(fromDay: string, toDay: string): Promise<string[]>
	{
		const days = [...this.items.values()].filter((i) => i.verdict === "failed").map((i) => i.verdictAt.slice(0, 10));
		return [...new Set(days)].filter((d) => d >= fromDay && d <= toDay && !this.sentDays.has(d)).sort();
	}

	async markFailureDaySent(day: string): Promise<void>
	{
		this.sentDays.add(day);
	}
}
