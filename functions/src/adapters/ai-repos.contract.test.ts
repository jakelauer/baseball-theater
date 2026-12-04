/**
 * The AI stores' contract (S176 AC 5, AC 8), run on both adapters: the Postgres one on a migrated PGlite, the memory one
 * beside it. The spend meter's reservations, racing included, its totals, flags and markers; the log's items, rounds,
 * corrections and failure days.
 */
import { fileURLToPath } from "node:url";
import { PGlite } from "@electric-sql/pglite";
import { sql } from "drizzle-orm";
import { drizzle } from "drizzle-orm/pglite";
import { migrate } from "drizzle-orm/pglite/migrator";
import {
	beforeEach, describe, expect, it,
} from "vitest";
import type {
	AiItemWrite, AiOutputRepository, AiSpendRepository,
} from "@bt/ports";
import { InMemoryAiOutputRepository, InMemoryAiSpendRepository } from "./memory/ai-repos.js";
import { PostgresAiOutputRepository, PostgresAiSpendRepository } from "./postgres/ai-repos.js";
import type { PostgresDb } from "./postgres/repos.js";

const db: PostgresDb = drizzle(new PGlite());
const migrated = migrate(db as Parameters<typeof migrate>[0], {
	migrationsFolder: fileURLToPath(new URL("./postgres/migrations", import.meta.url)),
});

const NOW = new Date("2026-11-20T12:00:00.000Z");
const at = (minutesAgo: number) => new Date(NOW.getTime() - minutesAgo * 60_000).toISOString();

const ITEM: AiItemWrite = {
	key: "recap|1|v1|p1|claude-haiku-5-5|gpt-6-luna",
	job: "recap",
	subject: "1",
	sourceVersion: "v1",
	promptVersion: "p1",
	writerModel: "claude-haiku-5-5",
	checkerModel: "gpt-6-luna",
	facts: {
		teams: [{
			name: "Yankees",
		}],
		players: [],
	},
	factsHash: "h1",
	verdict: "verified",
	verdictAt: "2026-11-20T10:00:00.000Z",
	attempts: 0,
	published: "A recap.",
	costUsd: 0.01,
};

const USAGE = {
	inputTokens: 10,
	cachedInputTokens: 0,
	cacheWriteTokens: 0,
	outputTokens: 5,
	thinkingTokens: 0,
};

function describeAiContract(label: string, stores: () => Promise<{ spend: AiSpendRepository;
	outputs: AiOutputRepository; }>): void
{
	describe(label, () =>
	{
		let spend: AiSpendRepository;
		let outputs: AiOutputRepository;
		beforeEach(async () =>
		{
			({ spend, outputs } = await stores());
		});

		it("S176 AC 5 reserves under the cap, refuses past it, and settles and releases", async () =>
		{
			expect(await spend.reserve({
				id: "a",
				month: "2026-11",
				amount: 60,
				mode: "immediate",
				at: at(1),
			}, 100)).toBe(true);
			expect(await spend.reserve({
				id: "b",
				month: "2026-11",
				amount: 41,
				mode: "immediate",
				at: at(1),
			}, 100)).toBe(false);
			expect(await spend.totals("2026-11", NOW)).toEqual({
				spent: 0,
				reserved: 60,
			});
			await spend.settle("a", 10, at(0));
			await spend.settle("a", 50, at(0));
			expect(await spend.totals("2026-11", NOW)).toEqual({
				spent: 10,
				reserved: 0,
			});
			expect(await spend.reserve({
				id: "c",
				month: "2026-11",
				amount: 90,
				mode: "immediate",
				at: at(1),
			}, 100)).toBe(true);
			await spend.release("c");
			await spend.release("a");
			expect(await spend.totals("2026-11", NOW)).toEqual({
				spent: 10,
				reserved: 0,
			});
			expect(await spend.reserve({
				id: "d",
				month: "2026-11",
				amount: 90,
				mode: "immediate",
				at: at(1),
			}, 100)).toBe(true);
			expect(await spend.totals("2026-12", NOW)).toEqual({
				spent: 0,
				reserved: 0,
			});
		});

		it("S176 AC 5 lets only one of two reservations racing for the last dollars through", async () =>
		{
			await spend.reserve({
				id: "base",
				month: "2026-11",
				amount: 99,
				mode: "immediate",
				at: at(1),
			}, 100);
			await spend.settle("base", 99, at(0));
			const results = await Promise.all(["x", "y"].map((id) => spend.reserve({
				id,
				month: "2026-11",
				amount: 0.6,
				mode: "immediate",
				at: at(0),
			}, 100)));
			expect(results.filter(Boolean)).toHaveLength(1);
		});

		it("S176 AC 5 counts an immediate reservation unsettled for 15 minutes as spent, never a batch one", async () =>
		{
			await spend.reserve({
				id: "old",
				month: "2026-11",
				amount: 2,
				mode: "immediate",
				at: at(15),
			}, 100);
			await spend.reserve({
				id: "fresh",
				month: "2026-11",
				amount: 3,
				mode: "immediate",
				at: at(14),
			}, 100);
			await spend.reserve({
				id: "batch",
				month: "2026-11",
				amount: 5,
				mode: "batch",
				at: at(60 * 24),
			}, 100);
			expect(await spend.totals("2026-11", NOW)).toEqual({
				spent: 2,
				reserved: 8,
			});
		});

		it("S176 AC 5 keeps the month's alert flags and once-a-day markers", async () =>
		{
			expect(await spend.alertSent("2026-11", "alert")).toBe(false);
			await spend.markAlertSent("2026-11", "alert", at(0));
			await spend.markAlertSent("2026-11", "alert", at(0));
			expect(await spend.alertSent("2026-11", "alert")).toBe(true);
			expect(await spend.alertSent("2026-11", "stopped")).toBe(false);
			expect(await spend.alertSent("2026-12", "alert")).toBe(false);
			expect(await spend.markOnce("warn", "2026-11-20")).toBe(true);
			expect(await spend.markOnce("warn", "2026-11-20")).toBe(false);
			expect(await spend.markOnce("warn", "2026-11-21")).toBe(true);
		});

		it("S176 AC 8 keeps one item per key with its rounds, lists by day and job, and stores a correction", async () =>
		{
			expect(await outputs.find(ITEM.key)).toBeNull();
			const id = await outputs.save({
				...ITEM,
				verdict: "retryable",
				attempts: 1,
				published: null,
			});
			await outputs.addRound(id, {
				kind: "draft",
				model: "claude-haiku-5-5",
				draft: "A draft.",
				ruleErrors: ["Says 6-3; the facts give no 6-3 score"],
				agentErrors: [],
				usage: USAGE,
				costUsd: 0.001,
				at: at(2),
			});
			expect(await outputs.save(ITEM)).toBe(id);
			await outputs.addRound(id, {
				kind: "revision",
				model: "claude-haiku-5-5",
				draft: null,
				ruleErrors: [],
				agentErrors: [],
				usage: USAGE,
				costUsd: 0,
				at: at(1),
				failure: "transport",
			});
			expect(await outputs.find(ITEM.key)).toEqual({
				...ITEM,
				id,
			});
			const other = await outputs.save({
				...ITEM,
				key: "digest|2026-11-21",
				job: "digest",
				verdictAt: "2026-11-21T00:00:00.000Z",
			});
			const [listed] = await outputs.list({
				job: "recap",
				fromDay: "2026-11-20",
				toDay: "2026-11-20",
			});
			expect(listed?.id).toBe(id);
			expect(listed?.rounds.map((r) => [r.seq, r.kind, r.draft, r.failure])).toEqual([[1, "draft", "A draft.", undefined], [2, "revision", null, "transport"]]);
			expect(listed?.rounds[0]?.ruleErrors).toEqual(["Says 6-3; the facts give no 6-3 score"]);
			expect(listed?.correction).toBeNull();
			expect((await outputs.list({
				fromDay: "2026-11-19",
				toDay: "2026-11-21",
			})).map((i) => i.id)).toEqual([id, other]);
			expect(await outputs.list({
				fromDay: "2026-11-22",
				toDay: "2026-11-23",
			})).toEqual([]);
			const corrected = await outputs.correct(id, {
				text: "Better.",
				note: "wrong hit",
				at: at(0),
			});
			expect(corrected?.id).toBe(id);
			expect(corrected?.rounds).toHaveLength(2);
			expect(corrected?.correction?.text).toBe("Better.");
			expect(await outputs.correct("nope", {
				text: "",
				note: "",
				at: at(0),
			})).toBeNull();
			expect((await outputs.list({
				fromDay: "2026-11-20",
				toDay: "2026-11-20",
			}))[0]?.correction).toEqual({
				text: "Better.",
				note: "wrong hit",
				at: at(0),
			});
		});

		it("S176 AC 8 answers the days with failed items whose report wasn't sent", async () =>
		{
			await outputs.save({
				...ITEM,
				key: "a",
				verdict: "failed",
				verdictAt: "2026-11-18T23:59:59.000Z",
			});
			await outputs.save({
				...ITEM,
				key: "b",
				verdict: "failed",
				verdictAt: "2026-11-19T01:00:00.000Z",
			});
			await outputs.save({
				...ITEM,
				key: "c",
				verdict: "verified",
				verdictAt: "2026-11-17T01:00:00.000Z",
			});
			expect(await outputs.unsentFailureDays("2026-11-13", "2026-11-19")).toEqual(["2026-11-18", "2026-11-19"]);
			await outputs.markFailureDaySent("2026-11-18", at(0));
			expect(await outputs.unsentFailureDays("2026-11-13", "2026-11-19")).toEqual(["2026-11-19"]);
			expect(await outputs.unsentFailureDays("2026-11-13", "2026-11-18")).toEqual([]);
		});
	});
}

describeAiContract("S176 AC 5 S176 AC 8 PostgresAi repositories", async () =>
{
	await migrated;
	await db.execute(sql.raw("TRUNCATE ai_spend_months, ai_spend, ai_alerts, ai_markers, ai_rounds, ai_items, ai_failure_days CASCADE"));
	return {
		spend: new PostgresAiSpendRepository(db),
		outputs: new PostgresAiOutputRepository(db),
	};
});

describeAiContract("S176 AC 5 S176 AC 8 InMemoryAi repositories", async () => ({
	spend: new InMemoryAiSpendRepository(),
	outputs: new InMemoryAiOutputRepository(),
}));
