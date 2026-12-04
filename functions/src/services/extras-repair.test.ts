/**
 * S260 AC 4 (#721, #619): the extras repair pass. Its cost is counted, never assumed (the owner's rule, 2026-11-28: "I
 * don't want to end up spending a ton on compute"): every database statement through the counting double
 * (`countingDeps`, the cursor's two statements among them) and every MLB request on a counting fake. The scan's plan is
 * read on PGlite with `EXPLAIN (ANALYZE, BUFFERS)` at 2,430 and 4,860 generated games, and its milliseconds and buffers
 * are printed, never asserted.
 */
import type {
	GameSnapshot, GameUniforms, PlayerOfTheGame, ScheduleDay,
} from "@bt/domain/types";
import type { Unversioned } from "@bt/domain/versioning";
import { EXTRAS_REPAIR_LEASE_MS } from "@bt/domain/extras-repair";
import { toStoredScheduleDay } from "@bt/domain/game-state";
import type { MlbStatsClient } from "@bt/ports";
import { sql } from "drizzle-orm";
import {
	afterEach, beforeEach, describe, expect, it, vi,
} from "vitest";
import { FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import type { InMemoryGameRepository, InMemoryGameStateRepository } from "../adapters/memory/repos.js";
import { InMemoryExtrasRepairRepository } from "../adapters/memory/repos.js";
import { migratedPglite } from "../adapters/postgres/migrate.js";
import { extrasRepairScan, lateAsksClaim } from "../adapters/postgres/repos.js";
import { countingDeps } from "../test/counting-repos.js";
import { memoryDeps, NOW } from "../test/past-data.js";
import {
	EXTRAS_REPAIR_ASKS_PER_TICK, EXTRAS_REPAIR_SCAN_PER_TICK, EXTRAS_REPAIR_STATEMENTS_PER_TICK, repairStoredExtras,
} from "./extras-repair.js";
import { ingestGame } from "./ingest.js";

const FINAL = {
	abstractGameState: "Final",
	codedGameState: "F",
	detailedState: "Final",
};
const UNIFORMS: GameUniforms = {
	home: [{
		code: "1_jersey",
		text: "Home Jersey",
		type: "Jersey",
	}],
};
const PICK: PlayerOfTheGame = {
	media: {
		playerId: 666171,
		teamId: 112,
		summary: "1.2 IP, 0 ER, K, BB",
		winProbabilityAdded: 40.7,
	},
	fan: {
		playerId: 664285,
		teamId: 146,
		summary: "2-4, 2B, RBI",
		winProbabilityAdded: 18.2,
	},
};
const WHOLE = {
	uniforms: UNIFORMS,
	ruleSettings: [],
	playerOfTheGame: PICK,
	playMetrics: {
		atBats: [],
	},
};

let template: { day: Unversioned<ScheduleDay>;
	game: Unversioned<GameSnapshot>; };

beforeEach(async () =>
{
	const fixture = new FixtureMlbStatsClient();
	const {
		uniforms: _u, ruleSettings: _r, playerOfTheGame: _p, playMetrics: _m, ...bare
	} = (await fixture.fetchGame(744834)).game;
	template = {
		day: await fixture.fetchSchedule("2024-07-04"),
		game: bare,
	};
	vi.spyOn(console, "warn").mockImplementation(() => undefined);
});

afterEach(() =>
{
	vi.restoreAllMocks();
});

/** One stored game: on `date`, final unless `status` says otherwise, holding `extras`, regular season on its stored day. */
type Stored = { gamePk: number;
	date: string;
	status?: typeof FINAL;
	extras?: Partial<typeof WHOLE>; };

/** The pass's stores with `games` stored (uncounted), counted, and a fake MLB counting every ask; `answer` its answers. */
async function setup(stored: readonly Stored[], answer: Partial<Record<"uniforms" | "ruleSettings" | "pick" | "playMetrics", (gamePk: number) => Promise<unknown>>> = {})
{
	const asks: string[] = [];
	const ask = (what: keyof typeof answer, fallback: unknown) => async (gamePk: number) =>
	{
		asks.push(`${what} ${gamePk}`);
		return answer[what] ? answer[what](gamePk) : fallback;
	};
	const mlb = {
		fetchGameUniforms: ask("uniforms", UNIFORMS),
		fetchGameRuleSettings: ask("ruleSettings", []),
		fetchPlayerOfTheGame: ask("pick", PICK),
		fetchPlayMetrics: ask("playMetrics", {
			atBats: [],
		}),
	} as unknown as MlbStatsClient;
	const stores = memoryDeps(mlb);
	stores.extrasRepair = new InMemoryExtrasRepairRepository(stores.games as InMemoryGameRepository, stores.gameStates as InMemoryGameStateRepository);
	const quiet = {
		...stores,
		mlb: undefined,
	};
	for (const date of new Set(stored.map((game) => game.date)))
	{
		await stores.schedules.upsert({
			...toStoredScheduleDay({
				...template.day,
				date,
				games: stored.filter((game) => game.date === date).map((game) => ({
					...template.day.games[0]!,
					gamePk: game.gamePk,
					officialDate: date,
					gameType: "R",
					status: FINAL,
				})),
			}),
			fetchedAt: "2026-11-01T00:00:00.000Z",
			windowMode: "cache",
			version: 1,
			lastChangedAt: "2026-11-01T00:00:00.000Z",
		} as never);
	}
	for (const game of stored)
	{
		await ingestGame(quiet, {
			...template.game,
			...game.extras,
			gamePk: game.gamePk,
			officialDate: game.date,
			status: game.status ?? FINAL,
			fetchedAt: "2026-11-01T00:00:00.000Z",
			windowMode: "cache",
		});
	}
	const { deps, log } = countingDeps(stores);
	return {
		stores,
		deps,
		log,
		asks,
		games: stores.games as InMemoryGameRepository,
		repair: stores.extrasRepair as InMemoryExtrasRepairRepository,
		tick: async (at: Date = NOW) =>
		{
			const from = log.count;
			const asked = asks.length;
			const result = await repairStoredExtras({
				...deps,
				now: () => at,
			});
			return {
				...result,
				statements: log.count - from,
				requests: asks.length - asked,
			};
		},
	};
}

describe("S260 AC 4: the extras repair pass, its cost counted", () =>
{
	it("S260 AC 4 constants: at most 20 games read, 1 asked and 10 statements a tick", () =>
	{
		expect(EXTRAS_REPAIR_SCAN_PER_TICK).toBeLessThanOrEqual(20);
		expect(EXTRAS_REPAIR_ASKS_PER_TICK).toBe(1);
		// S260 review: the ceiling the cost tests hold a tick to, stated.
		expect(EXTRAS_REPAIR_STATEMENTS_PER_TICK).toBe(10);
	});

	it("S260 AC 4 game missing everything: one tick asks its 4 extras (at most 4 MLB requests) within EXTRAS_REPAIR_STATEMENTS_PER_TICK statements, and stores them (#619: a game stored before S99 gets its pick)", async () =>
	{
		const t = await setup([{
			gamePk: 1,
			date: "2025-06-01",
		}]);
		const tick = await t.tick();
		expect(tick.asked).toBe(1);
		expect(tick.requests).toBeLessThanOrEqual(4);
		expect(t.asks.sort()).toEqual(["pick 1", "playMetrics 1", "ruleSettings 1", "uniforms 1"]);
		expect(tick.statements, t.log.names().join(", ")).toBeLessThanOrEqual(EXTRAS_REPAIR_STATEMENTS_PER_TICK);
		const stored = await t.games.getByPk(1);
		expect(stored?.uniforms).toEqual(UNIFORMS);
		expect(stored?.ruleSettings).toEqual([]);
		expect(stored?.playerOfTheGame).toEqual(PICK);
		expect(stored?.playMetrics).toBeDefined();
	});

	it("S260 AC 4 marked game: a tick asks it first, at most 4 MLB requests within EXTRAS_REPAIR_STATEMENTS_PER_TICK statements, and clears its mark", async () =>
	{
		const t = await setup([{
			gamePk: 2,
			date: "2026-11-10",
		}]);
		await t.games.markLateAsksOwed([2], "2026-11-01T00:00:00.000Z");
		const tick = await t.tick();
		expect(tick).toMatchObject({
			asked: 2,
			marked: true,
		});
		expect(tick.requests).toBeLessThanOrEqual(4);
		expect(tick.statements, t.log.names().join(", ")).toBeLessThanOrEqual(EXTRAS_REPAIR_STATEMENTS_PER_TICK);
		expect(t.games.lateAsksOwedAt(2)).toBeUndefined();
	});

	it("S260 AC 4 complete games: a tick with no game marked whose games all hold every extra makes at most 3 statements and 0 MLB requests", async () =>
	{
		const t = await setup(Array.from({
			length: 25,
		}, (_, i) => ({
			gamePk: 100 + i,
			date: "2025-06-01",
			extras: WHOLE,
		})));
		const tick = await t.tick();
		expect(tick.requests).toBe(0);
		expect(tick.statements, t.log.names().join(", ")).toBeLessThanOrEqual(3);
	});

	it("S260 AC 4 walk ended: once the cursor passes the oldest stored game, a tick with no game marked makes at most 2 statements and 0 MLB requests, and the walk asks no game again", async () =>
	{
		const t = await setup([{
			gamePk: 3,
			date: "2025-06-01",
		}, {
			gamePk: 4,
			date: "2025-05-01",
			extras: WHOLE,
		}]);
		await t.tick();
		const ended = await t.tick();
		expect(ended.ended).toBe(true);
		for (let i = 0; i < 3; i++)
		{
			const idle = await t.tick();
			expect(idle.requests).toBe(0);
			expect(idle.statements, t.log.names().join(", ")).toBeLessThanOrEqual(2);
		}
		expect(t.asks.filter((ask) => ask.endsWith(" 3"))).toHaveLength(4);
	});

	it("S260 AC 4 a game whose stored document still says live but whose state row says final is asked the uniforms and rule settings the pass judged it missing, and stores them", async () =>
	{
		const t = await setup([{
			gamePk: 8,
			date: "2025-06-01",
			status: {
				abstractGameState: "Live",
				codedGameState: "I",
				detailedState: "In Progress",
			},
		}]);
		// The game is served final: its state row moved on, its document didn't.
		const row = (await t.stores.gameStates.getByPk(8))!;
		await t.stores.gameStates.write([{
			...row,
			state: {
				...row.state,
				status: FINAL,
				version: row.state.version + 1,
			},
		}]);
		expect((await t.tick()).asked).toBe(8);
		expect(t.asks).toEqual(expect.arrayContaining(["uniforms 8", "ruleSettings 8"]));
		const stored = await t.games.getByPk(8);
		expect(stored?.uniforms).toEqual(UNIFORMS);
		expect(stored?.ruleSettings).toEqual([]);
	});

	it("S260 AC 4 a game holding every extra is never asked", async () =>
	{
		const t = await setup([{
			gamePk: 5,
			date: "2025-06-01",
			extras: WHOLE,
		}]);
		for (let i = 0; i < 3; i++) await t.tick();
		expect(t.asks).toEqual([]);
	});

	it("S260 AC 4 a source given up after its run of empty days is not asked again (GIVE_UP_AFTER_DAYS, recordSourceDay)", async () =>
	{
		// Sixteen days of 2021 games (no pick: MLB names none before 2024) missing only their uniforms, which MLB never has.
		const days = Array.from({
			length: 16,
		}, (_, i) => ({
			gamePk: 200 + i,
			date: `2021-06-${String(20 - i).padStart(2, "0")}`,
			extras: {
				ruleSettings: [],
				playMetrics: {
					atBats: [],
				},
			},
		}));
		const t = await setup(days, {
			uniforms: async () => null,
		});
		for (let i = 0; i < 20; i++) await t.tick(new Date(NOW.getTime() + i * 60_000));
		// Asked through the 15th day (its answer closes the 14th, giving the source up); the 16th day's game is not asked.
		expect(t.asks).toHaveLength(15);
		expect(t.asks).not.toContain("uniforms 215");
		expect(t.repair.done).toBe(true);
	});

	it("S260 AC 4 two racing ticks ask the game once", async () =>
	{
		const t = await setup([{
			gamePk: 6,
			date: "2025-06-01",
		}]);
		const [first, second] = await Promise.all([t.tick(), t.tick()]);
		expect([first.asked, second.asked].filter((gamePk) => gamePk !== null)).toEqual([6]);
		expect(t.asks.filter((ask) => ask.startsWith("uniforms"))).toEqual(["uniforms 6"]);
	});

	it("S260 AC 4 a stop between the ask and the cursor move asks the game at most once more", async () =>
	{
		const t = await setup([{
			gamePk: 7,
			date: "2025-06-01",
			extras: {
				ruleSettings: [],
				playerOfTheGame: PICK,
				playMetrics: {
					atBats: [],
				},
			},
		}], {
			uniforms: async () => null,
		});
		const move = t.repair.move.bind(t.repair);
		let stopped = false;
		t.repair.move = async (...args) =>
		{
			if (!stopped)
			{
				stopped = true;
				throw new Error("Worker stopped");
			}
			return move(...args);
		};
		await expect(t.tick()).rejects.toThrow("Worker stopped");
		// Held until the lease runs out, then walked again.
		expect((await t.tick(new Date(NOW.getTime() + 60_000))).asked).toBeNull();
		const later = new Date(NOW.getTime() + EXTRAS_REPAIR_LEASE_MS);
		await t.tick(later);
		for (let i = 1; i <= 5; i++) await t.tick(new Date(later.getTime() + i * 60_000));
		expect(t.asks).toEqual(["uniforms 7", "uniforms 7"]);
	});
});

describe("S260 AC 4: the scan's plan on PGlite", () =>
{
	/** `count` small stand-in games, 15 a day back from 2026-11-28, then `ANALYZE`. */
	async function generated(count: number)
	{
		const { db } = await migratedPglite();
		await db.execute(sql`INSERT INTO games (game_pk, official_date, version, document)
			SELECT i, to_char(date '2026-11-28' - (i / 15), 'YYYY-MM-DD'), 1,
				jsonb_build_object('gamePk', i, 'status', jsonb_build_object('codedGameState', 'F'), 'uniforms', jsonb_build_object('home', '[]'::jsonb))
			FROM generate_series(1, ${count}) AS i`);
		await db.execute(sql`UPDATE games SET late_asks_owed_at = '2026-11-01T00:00:00.000Z' WHERE game_pk % 500 = 0`);
		await db.execute(sql`ANALYZE games`);
		return db;
	}

	type PlanNode = { "Node Type": string;
		"Index Name"?: string;
		"Relation Name"?: string;
		"Actual Rows"?: number;
		"Actual Loops"?: number;
		"Function Name"?: string;
		"Shared Hit Blocks"?: number;
		"Shared Read Blocks"?: number;
		Plans?: PlanNode[]; };

	/** Every node of `plan`. */
	function nodes(plan: PlanNode): PlanNode[]
	{
		return [plan, ...(plan.Plans ?? []).flatMap(nodes)];
	}

	/** The scan's (or lookup's) plan with `EXPLAIN (ANALYZE, BUFFERS)`: its index nodes, rows read, buffers and time. */
	async function explain(db: Awaited<ReturnType<typeof generated>>, query: ReturnType<typeof sql>)
	{
		const result = await db.execute(sql`EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ${query}`) as unknown as { rows: { "QUERY PLAN": [{ Plan: PlanNode;
			"Execution Time": number; }]; }[]; };
		const [top] = result.rows[0]!["QUERY PLAN"];
		const all = nodes(top.Plan);
		return {
			indexes: all.filter((node) => node["Index Name"]).map((node) => `${node["Node Type"]} ${node["Index Name"]} rows ${node["Actual Rows"]}`),
			// Every read of `games` in the plan, by how it reads it.
			gamesReads: all.filter((node) => node["Relation Name"] === "games").map((node) => `${node["Node Type"]} ${node["Index Name"] ?? ""}`.trim()),
			rows: all.filter((node) => node["Index Name"] === "games_official_date").reduce((sum, node) => sum + (node["Actual Rows"] ?? 0), 0),
			// How many documents the statement unpacked: one `jsonb_each` call per game it read a document of.
			documents: all.filter((node) => node["Function Name"] === "jsonb_each").reduce((sum, node) => sum + (node["Actual Loops"] ?? 0), 0),
			buffers: top.Plan["Shared Hit Blocks"] ?? 0,
			ms: top["Execution Time"],
		};
	}

	it("S260 AC 4 scan plan: the walk's scan uses games_official_date and reads the same rows at 2,430 and 4,860 games, each returned game's document once and no other's; the marked-game lookup uses its partial index", async () =>
	{
		const measured: string[] = [];
		const read: number[] = [];
		for (const count of [2_430, 4_860])
		{
			const db = await generated(count);
			const scan = await explain(db, extrasRepairScan("2026-11-28T12:00:00.000Z", "2026-11-28T12:05:00.000Z", "2026-11-29", EXTRAS_REPAIR_SCAN_PER_TICK));
			expect(scan.indexes.join("; ")).toContain("games_official_date");
			read.push(scan.rows);
			// S260 review: the documents read are the games returned, once each, though the index reads their whole days.
			expect(scan.documents).toBe(EXTRAS_REPAIR_SCAN_PER_TICK);
			// And `games` is read only through that index: no second pass over the table to find the documents.
			expect(scan.gamesReads).toEqual(["Index Scan games_official_date"]);
			const lookup = await explain(db, lateAsksClaim("2026-11-28T12:00:00.000Z"));
			expect(lookup.indexes.join("; ")).toContain("games_late_asks_owed");
			measured.push(`${count} games: scan ${scan.rows} rows, ${scan.documents} documents, ${scan.buffers} buffers, ${scan.ms.toFixed(2)} ms (${scan.indexes.join("; ")}); lookup ${lookup.buffers} buffers, ${lookup.ms.toFixed(2)} ms (${lookup.indexes.join("; ")})`);
		}
		expect(read[0]).toBe(read[1]);
		expect(read[0]).toBeGreaterThanOrEqual(EXTRAS_REPAIR_SCAN_PER_TICK);
		console.info(`S260 AC 4 measured: ${measured.join(" | ")}`);
	});
});
