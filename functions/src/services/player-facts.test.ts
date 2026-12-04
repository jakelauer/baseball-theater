/**
 * S233: the player-facts step, its cost and the batch gate, run on the in-memory double and on PGlite with the committed
 * migration (the same cases), on a fake clock; the extraction of fixture game 823823 against figures hand-counted from
 * the raw feeds; and the plans of the due and gate statements at two season sizes.
 */
import type { PlayerGameFacts } from "@bt/domain/player-facts";
import type { GameSnapshot } from "@bt/domain/types";
import { addDays } from "@bt/domain/calendar-date";
import { isBarrelByMlbRule, isBattedBall } from "@bt/domain/play-predicates";
import { PLAYER_FACTS_EXTRACTOR_VERSION, playerGameFacts } from "@bt/domain/player-facts";
import { mergeSavantPitches, readSavantField } from "@bt/domain/savant";
import { sql } from "drizzle-orm";
import {
	afterEach, beforeAll, describe, expect, it, vi,
} from "vitest";
import { FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import {
	InMemoryGameRepository, InMemoryPlayerFactsRepository, memoryScheduleStores,
} from "../adapters/memory/repos.js";
import { migratedPglite } from "../adapters/postgres/migrate.js";
import type { PostgresDb } from "../adapters/postgres/repos.js";
import {
	playerFactsDueStatement, playerFactsGateStatement, PostgresGameRepository, PostgresGameStateRepository, PostgresPlayerFactsRepository, PostgresScheduleRepository,
} from "../adapters/postgres/repos.js";
import type { PlayerFactsStores } from "../adapters/repository-contract.js";
import { factsScheduleDay, storeFactsGame } from "../adapters/repository-contract.js";
import { contractGame } from "../adapters/storage-contract.js";
import {
	extractDuePlayerFacts, FACTS_BATCH_GATE_MAX_ROWS_READ, FACTS_BATCH_INTERVAL_MS, factsBatchDue, PLAYER_FACTS_CLAIM_LEASE_MS, PLAYER_FACTS_DUE_MAX_ROWS_READ,
	PLAYER_FACTS_GAMES_PER_RUN, PLAYER_FACTS_LOOKBACK_DAYS, PLAYER_FACTS_RETRY_MS, PLAYER_FACTS_STATEMENTS_PER_RUN, PLAYER_FACTS_SWEEP_INTERVAL_MS,
	PLAYER_FACTS_UNKNOWN_TYPE_RETRY_MS, playerFactsDueQuery,
} from "./player-facts.js";

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

/** What a run did to the database, counted at the repository: statements, documents read and their bytes. */
type RunCount = {
	statements: number;
	documents: number;
	bytes: number;
};

/** A world of stores, with the run counted, a way to fail one game's read or have the database refuse its write, and the clock. */
type World = PlayerFactsStores & {
	count: RunCount;
	failing: Set<number>;
	refusing: Set<number>;
	run: (at: number, extractorVersion?: number) => ReturnType<typeof extractDuePlayerFacts>;
};

/**
 * `stores` wrapped so a run's statements, documents and bytes are counted, a game in `failing` can't be read, and a game
 * in `refusing` has its write refused as the database refuses a row it can't hold (a NOT NULL or CHECK violation).
 */
function world(stores: PlayerFactsStores): World
{
	const count: RunCount = {
		statements: 0,
		documents: 0,
		bytes: 0,
	};
	const failing = new Set<number>();
	const refusing = new Set<number>();
	const playerFacts = new Proxy(stores.playerFacts, {
		get(target, key, receiver)
		{
			const value = Reflect.get(target, key, receiver) as unknown;
			if (typeof value !== "function") return value;
			return async (...args: unknown[]) =>
			{
				count.statements++;
				if (key === "replaceGameFacts" && refusing.has((args[0] as { gamePk: number }).gamePk))
				{
					throw new Error("null value in column \"team_id\" of relation \"player_game_facts\" violates not-null constraint");
				}
				return (value as (...a: unknown[]) => unknown).apply(target, args);
			};
		},
	});
	const games = {
		getByPk: async (gamePk: number) =>
		{
			count.statements++;
			count.documents++;
			if (failing.has(gamePk)) throw new Error("the stored document can't be read");
			const game = await stores.games.getByPk(gamePk);
			count.bytes += JSON.stringify(game).length;
			return game;
		},
	};
	return {
		...stores,
		count,
		failing,
		refusing,
		run: (at, extractorVersion) =>
		{
			count.statements = 0;
			count.documents = 0;
			count.bytes = 0;
			return extractDuePlayerFacts({
				playerFacts,
				games,
				now: () => new Date(at),
				...extractorVersion !== undefined && {
					extractorVersion,
				},
			});
		},
	};
}

function memoryStores(): PlayerFactsStores
{
	const { schedules, gameStates } = memoryScheduleStores();
	const games = new InMemoryGameRepository(gameStates);
	return {
		playerFacts: new InMemoryPlayerFactsRepository(games, gameStates, schedules),
		games,
		gameStates,
		schedules,
	};
}

let pg: PostgresDb;
const TABLES = "games, game_states, schedule_days, player_game_facts, player_facts_games, player_facts_sweep";

async function postgresStores(): Promise<PlayerFactsStores>
{
	await pg.execute(sql.raw(`TRUNCATE ${TABLES}`));
	return {
		playerFacts: new PostgresPlayerFactsRepository(pg),
		games: new PostgresGameRepository(pg),
		gameStates: new PostgresGameStateRepository(pg),
		schedules: new PostgresScheduleRepository(pg),
	};
}

beforeAll(async () =>
{
	pg = (await migratedPglite()).db;
});

afterEach(() =>
{
	vi.restoreAllMocks();
});

const ADAPTERS: [string, () => Promise<PlayerFactsStores>][] = [["memory", async () => memoryStores()], ["postgres", postgresStores]];

/** 16:00 UTC on `date` (noon in New York, so `mlbToday` is `date`). */
function noon(date: string): number
{
	return Date.parse(`${date}T16:00:00.000Z`);
}

/** Runs the step until the sweep finishes a pass (at most `limit` runs a minute apart from `at`); the time of the last run. */
async function untilPassEnds(w: World, at: number, extractorVersion?: number, limit = 900): Promise<number>
{
	let t = at;
	const before = (await w.playerFacts.sweep())?.passesFinished ?? 0;
	for (let i = 0; i < limit; i++)
	{
		await w.run(t, extractorVersion);
		const sweep = await w.playerFacts.sweep();
		if ((sweep?.passesFinished ?? 0) > before && sweep?.restUntil !== null) return t;
		t += MINUTE;
	}
	throw new Error("the sweep never finished a pass");
}

describe.each(ADAPTERS)("the player-facts step on %s (S233 AC 5)", (_label, open) =>
{
	it("S233 AC 5 idle: one statement, no documents (S233 AC 6)", async () =>
	{
		const w = world(await open());
		const result = await w.run(noon("2026-07-10"));
		expect(result.games).toEqual([]);
		expect(w.count).toEqual({
			statements: 1,
			documents: 0,
			bytes: 0,
		});
	});

	it("S233 AC 5: a new final game: one document read and its facts stored", async () =>
	{
		const w = world(await open());
		const game = await storeFactsGame(w, contractGame, 101, "2026-07-09", {
			gameType: "R",
		});
		const result = await w.run(noon("2026-07-10"));
		expect(result.games).toEqual([{
			gamePk: 101,
			outcome: "extracted",
			rows: playerGameFacts(game).length,
		}]);
		expect(w.count.documents).toBe(1);
		expect(w.count.statements).toBe(3);
		expect((await w.playerFacts.factsOf(101)).length).toBe(playerGameFacts(game).length);
		expect(await w.playerFacts.gameRecord(101)).toMatchObject({
			season: 2026,
			gameType: "R",
			homeTeamId: game.teams.home.id,
			awayTeamId: game.teams.away.id,
			statusCode: "F",
			extractedVersion: 1,
			extractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION,
			claimedAt: null,
		});
		await w.run(noon("2026-07-10") + MINUTE);
		expect(w.count.documents).toBe(0);
	});

	it("S233 AC 5: the first final game of a new season (2027-04-01, only 2026 facts stored) is extracted", async () =>
	{
		const w = world(await open());
		await storeFactsGame(w, contractGame, 201, "2026-09-28", {
			gameType: "R",
		});
		await w.run(noon("2026-09-28"));
		await storeFactsGame(w, contractGame, 202, "2027-04-01", {
			gameType: "R",
		});
		const result = await w.run(noon("2027-04-01"));
		expect(result.games.map((game) => [game.gamePk, game.outcome])).toEqual([[202, "extracted"]]);
		expect((await w.playerFacts.gameRecord(202))?.season).toBe(2027);
	});

	it("S233 AC 5: a live game re-stored every minute for three hours is never read until final, then once", async () =>
	{
		const w = world(await open());
		const start = noon("2026-07-10");
		let documents = 0;
		for (let minute = 0; minute < 180; minute++)
		{
			await storeFactsGame(w, contractGame, 301, "2026-07-10", {
				version: minute + 1,
				code: "I",
				gameType: "R",
			});
			await w.run(start + minute * MINUTE);
			documents += w.count.documents;
		}
		expect(documents).toBe(0);
		await storeFactsGame(w, contractGame, 301, "2026-07-10", {
			version: 181,
			gameType: "R",
		});
		await w.run(start + 180 * MINUTE);
		expect(w.count.documents).toBe(1);
		await w.run(start + 181 * MINUTE);
		expect(w.count.documents).toBe(0);
	});

	it("S233 AC 5: the same game re-stored with S103's figures after its final is extracted again", async () =>
	{
		const w = world(await open());
		const game = await storeFactsGame(w, contractGame, 401, "2026-07-09", {
			gameType: "R",
		});
		await w.run(noon("2026-07-10"));
		expect((await w.playerFacts.factsOf(401)).every((row) => row.trackedSwings === 0)).toBe(true);
		const swing = game.plays.flatMap((play) => play.pitches).find((pitch) => ["F", "S", "X"].includes(pitch.details.call ?? ""))!;
		await w.games.upsert({
			...game,
			version: 2,
			savant: [{
				playId: swing.playId,
				atBatIndex: 0,
				version: 1,
				batSpeed: 71.5,
			}],
		});
		await w.gameStates.write([{
			...(await w.gameStates.getByPk(401))!,
			state: {
				...(await w.gameStates.getByPk(401))!.state,
				version: 2,
			},
		}]);
		const result = await w.run(noon("2026-07-10") + 2 * HOUR);
		expect(result.games.map((g) => g.outcome)).toEqual(["extracted"]);
		expect((await w.playerFacts.factsOf(401)).some((row) => row.trackedSwings === 1 && row.batSpeedSum === 71.5)).toBe(true);
		expect((await w.playerFacts.gameRecord(401))?.extractedVersion).toBe(2);
	});

	it("S233 AC 5: a game extracted at extractor version 1 is extracted again by the new pass at 2, and passes_finished is 0 until that pass ends", async () =>
	{
		const w = world(await open());
		const t0 = noon("2026-01-20");
		await storeFactsGame(w, contractGame, 501, "2025-12-20", {
			gameType: "R",
		});
		const ended = await untilPassEnds(w, t0, 1);
		expect((await w.playerFacts.gameRecord(501))?.extractorVersion).toBe(1);
		expect((await w.playerFacts.sweep())?.passesFinished).toBe(1);
		// The constant raised: a new pass starts at once, at version 2, with none finished.
		let t = ended + MINUTE;
		let found = false;
		for (let i = 0; i < 900 && !found; i++, t += MINUTE)
		{
			await w.run(t, 2);
			found = (await w.playerFacts.gameRecord(501))?.extractorVersion === 2;
			expect((await w.playerFacts.sweep())).toMatchObject({
				passExtractorVersion: 2,
				passesFinished: 0,
			});
		}
		expect(found).toBe(true);
		await untilPassEnds(w, t, 2);
		expect((await w.playerFacts.sweep())?.passesFinished).toBe(1);
	});

	it("S233 AC 5: a spring-training game is recorded and never extracted", async () =>
	{
		const w = world(await open());
		await storeFactsGame(w, contractGame, 601, "2026-03-10", {
			gameType: "S",
		});
		const result = await w.run(noon("2026-03-11"));
		expect(result.games).toEqual([{
			gamePk: 601,
			outcome: "not-regular-season",
		}]);
		expect(w.count.documents).toBe(0);
		expect(await w.playerFacts.factsOf(601)).toEqual([]);
		// Its teams from its schedule day's listing (147 and 111), not its unread document (120 and 121).
		expect(await w.playerFacts.gameRecord(601)).toMatchObject({
			gameType: "S",
			homeTeamId: 147,
			awayTeamId: 111,
			extractedAt: null,
		});
		for (let i = 1; i <= 3; i++)
		{
			expect((await w.run(noon("2026-03-11") + i * DAY)).games).toEqual([]);
		}
	});

	it("S233 AC 5: a game of unknown type is recorded, logged and not extracted; its schedule day refreshed with R, it is extracted on the next retry after a day", async () =>
	{
		const w = world(await open());
		const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
		await storeFactsGame(w, contractGame, 701, "2026-07-09");
		const t = noon("2026-07-10");
		const first = await w.run(t);
		expect(first.games).toEqual([{
			gamePk: 701,
			outcome: "unknown-type",
		}]);
		expect(w.count.documents).toBe(0);
		expect(warn).toHaveBeenCalledWith(expect.stringContaining("game 701"));
		expect(await w.playerFacts.gameRecord(701)).toMatchObject({
			gameType: null,
			extractedVersion: 1,
			triedAt: new Date(t).toISOString(),
		});
		await w.schedules.upsert(factsScheduleDay("2026-07-09", [{
			gamePk: 701,
			gameType: "R",
		}], 9));
		expect((await w.run(t + 2 * HOUR)).games).toEqual([]);
		const retried = await w.run(t + DAY + MINUTE);
		expect(retried.games.map((game) => game.outcome)).toEqual(["extracted"]);
		expect(w.count.documents).toBe(1);
		expect((await w.playerFacts.gameRecord(701))?.gameType).toBe("R");
	});

	it("S233 AC 5: a failed game is rested, then retried", async () =>
	{
		const w = world(await open());
		const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
		await storeFactsGame(w, contractGame, 801, "2026-07-09", {
			gameType: "R",
		});
		w.failing.add(801);
		const t = noon("2026-07-10");
		expect((await w.run(t)).games).toEqual([{
			gamePk: 801,
			outcome: "failed",
		}]);
		expect(warn).toHaveBeenCalledWith(expect.stringMatching(/game 801 .*can't be read/));
		expect(await w.playerFacts.gameRecord(801)).toMatchObject({
			claimedAt: null,
			triedAt: new Date(t).toISOString(),
			extractedVersion: null,
		});
		w.failing.delete(801);
		expect((await w.run(t + 30 * MINUTE)).games).toEqual([]);
		expect((await w.run(t + PLAYER_FACTS_RETRY_MS + MINUTE)).games.map((game) => game.outcome)).toEqual(["extracted"]);
	});

	it("S233 AC 5: a game whose write the database refuses is rested and logged, and the run goes on to the next game", async () =>
	{
		const w = world(await open());
		const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
		for (const gamePk of [1601, 1602]) await storeFactsGame(w, contractGame, gamePk, "2026-07-09", {
			gameType: "R",
		});
		w.refusing.add(1601);
		const t = noon("2026-07-10");
		const result = await w.run(t);
		expect(result.games.map((game) => [game.gamePk, game.outcome])).toEqual([[1601, "failed"], [1602, "extracted"]]);
		// The claim, then a read, a refused write and the failure record, then a read and a write.
		expect(w.count.statements).toBe(6);
		expect(warn).toHaveBeenCalledWith(expect.stringMatching(/game 1601 .*not-null constraint/));
		expect(await w.playerFacts.gameRecord(1601)).toMatchObject({
			claimedAt: null,
			triedAt: new Date(t).toISOString(),
			extractedVersion: null,
		});
		w.refusing.delete(1601);
		expect((await w.run(t + 30 * MINUTE)).games).toEqual([]);
		expect((await w.run(t + PLAYER_FACTS_RETRY_MS + MINUTE)).games.map((game) => game.outcome)).toEqual(["extracted"]);
	});

	it("S233 AC 5: five refused writes stay within PLAYER_FACTS_STATEMENTS_PER_RUN (S233 AC 6): the games that no longer fit are left claimed, and a run after their lease rests them", async () =>
	{
		const w = world(await open());
		const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
		const pks = [1611, 1612, 1613, 1614, 1615];
		for (const gamePk of pks) await storeFactsGame(w, contractGame, gamePk, "2026-07-09", {
			gameType: "R",
		});
		for (const gamePk of pks) w.refusing.add(gamePk);
		const t = noon("2026-07-10");
		const first = await w.run(t);
		expect(w.count.statements).toBeLessThanOrEqual(PLAYER_FACTS_STATEMENTS_PER_RUN);
		// 1 + 3 × (read, refused write, failure record) = 10; a fourth game's read and write would make 12.
		expect(first.games.map((game) => [game.gamePk, game.outcome])).toEqual([[1611, "failed"], [1612, "failed"], [1613, "failed"], [1614, "deferred"], [1615, "deferred"]]);
		expect(w.count.statements).toBe(10);
		for (const gamePk of [1611, 1612, 1613]) expect((await w.playerFacts.gameRecord(gamePk))?.triedAt).toBe(new Date(t).toISOString());
		for (const gamePk of [1614, 1615]) expect((await w.playerFacts.gameRecord(gamePk))?.claimedAt).toBe(new Date(t).toISOString());
		for (const gamePk of pks.slice(0, 3)) expect(warn).toHaveBeenCalledWith(expect.stringMatching(new RegExp(`game ${gamePk} .*not-null constraint`)));
		// Inside the lease nothing is due; after it, the two left over are claimed and rested, and the three rested wait their hour.
		expect((await w.run(t + MINUTE)).games).toEqual([]);
		const later = await w.run(t + PLAYER_FACTS_CLAIM_LEASE_MS + MINUTE);
		expect(later.games.map((game) => [game.gamePk, game.outcome])).toEqual([[1614, "failed"], [1615, "failed"]]);
		expect(w.count.statements).toBe(7);
		for (const gamePk of [1614, 1615]) expect(await w.playerFacts.gameRecord(gamePk)).toMatchObject({
			claimedAt: null,
			triedAt: new Date(t + PLAYER_FACTS_CLAIM_LEASE_MS + MINUTE).toISOString(),
		});
	});

	it("S233 AC 5: a game recorded with an unknown type whose read then fails rests an hour, not a day", async () =>
	{
		const w = world(await open());
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		await storeFactsGame(w, contractGame, 1701, "2026-07-09");
		const t = noon("2026-07-10");
		expect((await w.run(t)).games.map((game) => game.outcome)).toEqual(["unknown-type"]);
		await w.schedules.upsert(factsScheduleDay("2026-07-09", [{
			gamePk: 1701,
			gameType: "R",
		}], 9));
		w.failing.add(1701);
		const retried = t + DAY + MINUTE;
		expect((await w.run(retried)).games.map((game) => game.outcome)).toEqual(["failed"]);
		expect(await w.playerFacts.gameRecord(1701)).toMatchObject({
			gameType: "R",
			extractedVersion: null,
			triedAt: new Date(retried).toISOString(),
		});
		w.failing.delete(1701);
		expect((await w.run(retried + 30 * MINUTE)).games).toEqual([]);
		expect((await w.run(retried + PLAYER_FACTS_RETRY_MS + MINUTE)).games.map((game) => game.outcome)).toEqual(["extracted"]);
	});

	it("S233 AC 5: a games row with no state row is no candidate and nothing is logged, until its state row is written", async () =>
	{
		const w = world(await open());
		const warn = vi.spyOn(console, "warn").mockImplementation(() => undefined);
		const game = await storeFactsGame(w, contractGame, 1801, "2026-07-09", {
			gameType: "R",
			stateRow: false,
		});
		const t = noon("2026-07-10");
		expect((await w.run(t)).games).toEqual([]);
		expect(w.count.documents).toBe(0);
		expect(warn).not.toHaveBeenCalled();
		expect(await w.playerFacts.gameRecord(1801)).toBeNull();
		await storeFactsGame(w, contractGame, 1801, "2026-07-09", {
			version: game.version,
			gameType: "R",
		});
		expect((await w.run(t + MINUTE)).games.map((g) => [g.gamePk, g.outcome])).toEqual([[1801, "extracted"]]);
	});

	it("S233 AC 5: the sweep reaches January 1 of the year before today's, and no further", async () =>
	{
		const w = world(await open());
		await storeFactsGame(w, contractGame, 1501, "2025-01-01", {
			gameType: "R",
		});
		await storeFactsGame(w, contractGame, 1502, "2024-12-31", {
			gameType: "R",
		});
		await untilPassEnds(w, noon("2026-01-20"));
		expect((await w.playerFacts.gameRecord(1501))?.extractedVersion).toBe(1);
		expect(await w.playerFacts.gameRecord(1502)).toBeNull();
		expect(await w.playerFacts.sweep()).toMatchObject({
			sweepDate: null,
			passesFinished: 1,
			restUntil: expect.any(String),
		});
	});

	it("S233 AC 5: a resting game on the sweep's date doesn't pin the cursor", async () =>
	{
		const w = world(await open());
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		const t = noon("2026-07-10");
		const edge = playerFactsDueQuery(new Date(t)).sweepEdge;
		await storeFactsGame(w, contractGame, 901, edge, {
			gameType: "R",
		});
		w.failing.add(901);
		const first = await w.run(t);
		expect(first.games.map((game) => game.outcome)).toEqual(["failed"]);
		expect(first.sweepMoved).toBe(true);
		expect((await w.playerFacts.sweep())?.sweepDate).toBe(new Date(Date.parse(`${edge}T00:00:00Z`) - DAY).toISOString().slice(0, 10));
	});

	it("S233 AC 5: a 12-game date takes three runs (5, 5, then 2 and the move)", async () =>
	{
		const w = world(await open());
		const t = noon("2026-07-10");
		const edge = playerFactsDueQuery(new Date(t)).sweepEdge;
		for (let i = 0; i < 12; i++) await storeFactsGame(w, contractGame, 1000 + i, edge, {
			gameType: "R",
		});
		const runs = [];
		for (let i = 0; i < 3; i++)
		{
			const result = await w.run(t + i * MINUTE);
			runs.push([result.from, result.games.length, result.sweepMoved]);
			expect(w.count.statements).toBeLessThanOrEqual(PLAYER_FACTS_STATEMENTS_PER_RUN);
		}
		expect(runs).toEqual([["sweep", 5, false], ["sweep", 5, false], ["sweep", 2, true]]);
	});

	it("S233 AC 5: an old game re-stored is extracted on the sweep's next pass", async () =>
	{
		const w = world(await open());
		const t0 = noon("2026-01-20");
		const game = await storeFactsGame(w, contractGame, 1101, "2025-11-02", {
			gameType: "R",
		});
		const ended = await untilPassEnds(w, t0);
		expect((await w.playerFacts.gameRecord(1101))?.extractedVersion).toBe(1);
		await w.games.upsert({
			...game,
			version: 2,
		});
		// The pass rests a week: nothing reads it before then.
		expect((await w.run(ended + DAY)).games).toEqual([]);
		await untilPassEnds(w, ended + PLAYER_FACTS_SWEEP_INTERVAL_MS + MINUTE);
		expect((await w.playerFacts.gameRecord(1101))?.extractedVersion).toBe(2);
	});
});

describe("the step's clock and rests (S233 AC 5, AC 7)", () =>
{
	it("S233 AC 5: the dates follow mlbToday in New York: at 03:00 UTC on 2027-01-01 it is still 2026-12-31", async () =>
	{
		const now = new Date("2027-01-01T03:00:00.000Z");
		expect(playerFactsDueQuery(now)).toMatchObject({
			recentFrom: "2026-12-29",
			recentTo: "2026-12-31",
			sweepEdge: "2026-12-28",
			seasonFloor: "2025-01-01",
		});
		const stores = memoryStores();
		await storeFactsGame(stores, contractGame, 1901, "2026-12-31", {
			gameType: "R",
		});
		const claim = await stores.playerFacts.claimDueGames(playerFactsDueQuery(now));
		expect([claim.from, claim.games.map((game) => game.gamePk)]).toEqual(["recent", [1901]]);
	});

	it("S233 AC 5: a failed game rests an hour, the sweep a week after a pass, an unknown type a day", () =>
	{
		expect(PLAYER_FACTS_RETRY_MS).toBe(3_600_000);
		expect(PLAYER_FACTS_SWEEP_INTERVAL_MS).toBe(604_800_000);
		expect(PLAYER_FACTS_UNKNOWN_TYPE_RETRY_MS).toBe(86_400_000);
	});

	it("S233 AC 7: a daily batch runs at most once a day", () =>
	{
		expect(FACTS_BATCH_INTERVAL_MS).toBe(86_400_000);
	});
});

describe("two racing runs (S233 AC 5)", () =>
{
	it("S233 AC 5: on the memory double, which interleaves them: each game is read once, and the cursor moved once", async () =>
	{
		const stores = memoryStores();
		const a = world(stores);
		const b = world(stores);
		const t = noon("2026-07-10");
		const edge = playerFactsDueQuery(new Date(t)).sweepEdge;
		for (const gamePk of [1201, 1202, 1203]) await storeFactsGame(stores, contractGame, gamePk, edge, {
			gameType: "R",
		});
		const [first, second] = await Promise.all([a.run(t), b.run(t)]);
		expect(a.count.documents + b.count.documents).toBe(3);
		expect([...first.games, ...second.games].map((game) => game.gamePk).sort()).toEqual([1201, 1202, 1203]);
		expect([first.sweepMoved, second.sweepMoved].filter(Boolean)).toHaveLength(1);
		expect((await stores.playerFacts.sweep())?.sweepDate).toBe(new Date(Date.parse(`${edge}T00:00:00Z`) - DAY).toISOString().slice(0, 10));
	});

	/**
	 * PGlite has one connection, so the two runs' due statements execute one after the other: this proves Postgres's
	 * claim re-check (`ON CONFLICT … WHERE playerFactsDue`) and the cursor's compare-and-set only sequentially. Under
	 * real concurrency they rest on READ COMMITTED's rule, which the S233 database review confirmed: an `ON CONFLICT DO
	 * UPDATE` that meets a row another transaction is changing waits for its lock, then re-evaluates its `WHERE` on the
	 * committed row, so the loser of a claim or a cursor move writes nothing. The interleaved case runs on the memory
	 * double above.
	 */
	it("S233 AC 5: on PGlite (one connection, so the statements run one after the other): each game is read once, and the cursor never skips a date", async () =>
	{
		const stores = await postgresStores();
		const a = world(stores);
		const b = world(stores);
		const t = noon("2026-07-10");
		const edge = playerFactsDueQuery(new Date(t)).sweepEdge;
		for (const gamePk of [1201, 1202, 1203]) await storeFactsGame(stores, contractGame, gamePk, edge, {
			gameType: "R",
		});
		const [first, second] = await Promise.all([a.run(t), b.run(t)]);
		expect(a.count.documents + b.count.documents).toBe(3);
		const results = [first, second].sort((x, y) => y.games.length - x.games.length);
		expect(results[0]!.games.map((game) => game.gamePk)).toEqual([1201, 1202, 1203]);
		expect(results[1]!.games).toEqual([]);
		// One after the other, each run moves the cursor once: the first past the edge it emptied, the second past the
		// date before it, which holds nothing. No date with a due game is skipped.
		expect([first.sweepMoved, second.sweepMoved]).toEqual([true, true]);
		expect((await stores.playerFacts.sweep())?.sweepDate).toBe(addDays(edge, -2));
	});
});

describe("cost, counted (S233 AC 6)", () =>
{
	it("S233 AC 6: a run with k due games reads k ≤ PLAYER_FACTS_GAMES_PER_RUN documents in at most PLAYER_FACTS_STATEMENTS_PER_RUN statements, its bytes recorded", async () =>
	{
		expect(PLAYER_FACTS_STATEMENTS_PER_RUN).toBe(1 + 2 * PLAYER_FACTS_GAMES_PER_RUN);
		const w = world(await postgresStores());
		for (let i = 0; i < 7; i++) await storeFactsGame(w, contractGame, 1300 + i, "2026-07-09", {
			gameType: "R",
		});
		const counts: RunCount[] = [];
		for (let i = 0; i < 3; i++)
		{
			const started = performance.now();
			await w.run(noon("2026-07-10") + i * MINUTE);
			counts.push({
				...w.count,
			});
			console.info(`S233 AC 6: run ${i + 1}: ${w.count.statements} statements, ${w.count.documents} documents, ${w.count.bytes} bytes parsed, ${(performance.now() - started).toFixed(1)} ms`);
		}
		expect(counts.map((count) => count.documents)).toEqual([5, 2, 0]);
		expect(counts.map((count) => count.statements)).toEqual([11, 5, 1]);
		for (const count of counts) expect(count.statements).toBeLessThanOrEqual(PLAYER_FACTS_STATEMENTS_PER_RUN);
		expect(counts[0]!.bytes).toBeGreaterThan(0);
	});

	/** Rows each plan node read from `tables` (its rows out plus those its filters removed, times its loops), summed. */
	function rowsRead(plan: Record<string, unknown>, tables: readonly string[]): number
	{
		const relation = plan["Relation Name"] as string | undefined;
		const own = relation !== undefined && tables.includes(relation)
			? ((plan["Actual Rows"] as number) + ((plan["Rows Removed by Filter"] as number | undefined) ?? 0) + ((plan["Rows Removed by Index Recheck"] as number | undefined) ?? 0))
				* ((plan["Actual Loops"] as number | undefined) ?? 1)
			: 0;
		return own + ((plan.Plans as Record<string, unknown>[] | undefined) ?? []).reduce((sum, child) => sum + rowsRead(child, tables), 0);
	}

	/** Every index a plan's nodes scan. */
	function indexes(plan: Record<string, unknown>): string[]
	{
		const own = plan["Index Name"] as string | undefined;
		return [...own ? [own] : [], ...((plan.Plans as Record<string, unknown>[] | undefined) ?? []).flatMap(indexes)];
	}

	const NOW = new Date(noon("2026-09-30"));

	/**
	 * A generated database of `dates` dates up to today, 13 and 14 games a date alternately (2,430 games over 180 dates),
	 * every game final and already extracted at the current version, small stand-in documents, and the sweep active on
	 * the tenth date back; then `ANALYZE`.
	 */
	async function generated(dates: number): Promise<void>
	{
		await pg.execute(sql.raw(`TRUNCATE ${TABLES}`));
		await pg.execute(sql`WITH d AS (
			SELECT i, to_char(${NOW.toISOString().slice(0, 10)}::date - i, 'YYYY-MM-DD') AS day, 13 + (i % 2) AS n FROM generate_series(0, ${dates - 1}) i
		), g AS (
			SELECT i * 100 + j AS game_pk, day FROM d, generate_series(1, n) j
		), ins_games AS (
			INSERT INTO games (game_pk, official_date, version, document)
			SELECT game_pk, day, 1, jsonb_build_object('gamePk', game_pk, 'teams', jsonb_build_object('home', jsonb_build_object('id', 1), 'away', jsonb_build_object('id', 2))) FROM g
		), ins_states AS (
			INSERT INTO game_states (game_pk, version, source, official_date, document)
			SELECT game_pk, 1, 'schedule', day, jsonb_build_object('status', jsonb_build_object('codedGameState', 'F')) FROM g
		)
		INSERT INTO player_facts_games (game_pk, season, official_date, game_type, status_code, extracted_version, extractor_version, extracted_at)
		SELECT game_pk, substr(day, 1, 4)::integer, day, 'R', 'F', 1, ${PLAYER_FACTS_EXTRACTOR_VERSION}, ${NOW.toISOString()} FROM g`);
		await pg.execute(sql`INSERT INTO player_facts_sweep (id, sweep_date, pass_extractor_version, passes_finished, pass_started_at, rest_until)
			VALUES (1, to_char(${NOW.toISOString().slice(0, 10)}::date - 10, 'YYYY-MM-DD'), ${PLAYER_FACTS_EXTRACTOR_VERSION}, 1, ${NOW.toISOString()}, NULL)`);
		const counted = await pg.execute(sql`SELECT count(*)::integer AS n FROM games`) as unknown as { rows: { n: number }[] };
		expect(counted.rows[0]!.n).toBe(Math.floor(dates / 2) * 27);
		await pg.execute(sql`ANALYZE`);
	}

	async function explain(statement: ReturnType<typeof sql>): Promise<Record<string, unknown>>
	{
		const result = await pg.execute(sql`EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ${statement}`) as unknown as { rows: Record<string, unknown>[] };
		const cell = Object.values(result.rows[0]!)[0];
		const parsed = (typeof cell === "string" ? JSON.parse(cell) : cell) as { Plan: Record<string, unknown> }[];
		return parsed[0]!.Plan;
	}

	it("S233 AC 6: the due statement with nothing due reads the same rows at 2,430 and 4,860 games, through games_official_date, within PLAYER_FACTS_DUE_MAX_ROWS_READ", async () =>
	{
		expect(PLAYER_FACTS_DUE_MAX_ROWS_READ).toBe(3 * 20 * (PLAYER_FACTS_LOOKBACK_DAYS + 2) + 1);
		const reads: number[] = [];
		for (const dates of [180, 360])
		{
			await generated(dates);
			const started = performance.now();
			const plan = await explain(playerFactsDueStatement(playerFactsDueQuery(NOW)));
			const ms = performance.now() - started;
			expect(indexes(plan)).toContain("games_official_date");
			const read = rowsRead(plan, ["games", "game_states", "player_facts_games", "player_facts_sweep"]);
			console.info(`S233 AC 6: the due statement over ${dates} dates (${Math.floor(dates / 2) * 27} games), nothing due: ${read} rows read, ${ms.toFixed(1)} ms`);
			reads.push(read);
		}
		expect(reads[0]).toBe(reads[1]);
		expect(reads[0]).toBeLessThanOrEqual(PLAYER_FACTS_DUE_MAX_ROWS_READ);
		expect(reads[0]).toBeGreaterThan(0);
	});

	/** Every node of a plan, depth first. */
	function nodes(plan: Record<string, unknown>): Record<string, unknown>[]
	{
		return [plan, ...((plan.Plans as Record<string, unknown>[] | undefined) ?? []).flatMap(nodes)];
	}

	it("S233 AC 5: the due statement never reads a game's document: no plan node outputs games.document, however many games are due", async () =>
	{
		await pg.execute(sql.raw(`TRUNCATE ${TABLES}`));
		const stores = await postgresStores();
		// Ten due final games on one recent date, each document padded with about 200 KB of hex digits (which, unlike a
		// repeated letter, barely compress), so each lies in TOAST pages as a stored game's does.
		for (let i = 0; i < 10; i++)
		{
			const game = await storeFactsGame(stores, contractGame, 2001 + i, "2026-09-29", {
				gameType: "R",
			});
			await pg.execute(sql`UPDATE games SET document = document || jsonb_build_object('padding', (SELECT string_agg(md5((${game.gamePk} * 10000 + n)::text), '') FROM generate_series(1, 6250) n))
				WHERE game_pk = ${game.gamePk}`);
		}
		await pg.execute(sql`ANALYZE`);
		const statement = playerFactsDueStatement(playerFactsDueQuery(NOW));
		const verbose = await pg.execute(sql`EXPLAIN (VERBOSE, FORMAT JSON) ${statement}`) as unknown as { rows: Record<string, unknown>[] };
		const cell = Object.values(verbose.rows[0]!)[0];
		const plan = ((typeof cell === "string" ? JSON.parse(cell) : cell) as { Plan: Record<string, unknown> }[])[0]!.Plan;
		const all = nodes(plan);
		const scans = all.filter((node) => node["Relation Name"] === "games");
		expect(scans.length).toBeGreaterThan(0);
		// A scan may pass its whole row up as it lies on the page (the bare column, its TOAST pointer unread); no node may
		// apply anything to the document, which is what reads and decompresses it, nor carry it above the scan.
		for (const alias of scans.map((node) => node.Alias as string))
		{
			const document = new RegExp(`(^|[^\\w])${alias}\\.document\\b`);
			const used = all.flatMap((node) => ((node.Output as string[] | undefined) ?? [])
				.filter((output) => document.test(output) && !(scans.includes(node) && output === `${alias}.document`)));
			expect(used).toEqual([]);
		}
		// The buffers it touches, recorded (never asserted): the documents' TOAST pages would show here.
		const analyzed = await explain(statement);
		const blocks = Number(analyzed["Shared Hit Blocks"] ?? 0) + Number(analyzed["Shared Read Blocks"] ?? 0);
		console.info(`S233 AC 5: the due statement claiming 5 of 10 due games of about 200 KB: ${blocks} shared blocks`);
	});

	it("S233 AC 4: player_game_facts has a season index for S237's and S230's season reads", async () =>
	{
		const { rows } = await pg.execute(sql`SELECT indexdef FROM pg_indexes WHERE tablename = 'player_game_facts' AND indexname = 'player_game_facts_season'`) as unknown as { rows: { indexdef: string }[] };
		expect(rows.map((row) => row.indexdef)).toEqual([expect.stringMatching(/USING btree \(season\)$/)]);
	});

	it("S233 AC 4: every instant column refuses text that isn't a toISOString instant, so text order stays time order", async () =>
	{
		await pg.execute(sql.raw(`TRUNCATE ${TABLES}`));
		const good = "2026-07-10T16:00:00.000Z";
		await pg.execute(sql`INSERT INTO player_facts_games (game_pk, season, official_date, extracted_at, claimed_at, tried_at) VALUES (1, 2026, '2026-07-09', ${good}, ${good}, ${good})`);
		await pg.execute(sql`INSERT INTO player_facts_sweep (id, sweep_date, pass_extractor_version, passes_finished, pass_started_at, rest_until) VALUES (1, NULL, 1, 0, ${good}, ${good})`);
		for (const [table, column] of [["player_facts_games", "extracted_at"], ["player_facts_games", "claimed_at"], ["player_facts_games", "tried_at"],
			["player_facts_sweep", "pass_started_at"], ["player_facts_sweep", "rest_until"]] as const)
		{
			for (const value of ["now()::text", "'2026-07-10 16:00:00+00'"])
			{
				const refused = await pg.execute(sql.raw(`UPDATE ${table} SET ${column} = ${value}`)).then(() => "", (error: unknown) => String((error as { cause?: unknown }).cause ?? error));
				expect(refused).toContain(`${table}_${column}_instant`);
			}
		}
	});

	it("S233 AC 7: the gate's statement reads the same rows at 2,430 and 4,860 games, through both indexes, within FACTS_BATCH_GATE_MAX_ROWS_READ", async () =>
	{
		expect(FACTS_BATCH_GATE_MAX_ROWS_READ).toBe(3 + PLAYER_FACTS_GAMES_PER_RUN * Math.ceil(PLAYER_FACTS_CLAIM_LEASE_MS / MINUTE));
		const reads: number[] = [];
		for (const dates of [180, 360])
		{
			await generated(dates);
			// Three live claims and one long lapsed, as a minute's runs leave them.
			await pg.execute(sql`UPDATE player_facts_games SET claimed_at = ${new Date(NOW.getTime() - MINUTE).toISOString()} WHERE game_pk IN (101, 102, 103)`);
			await pg.execute(sql`UPDATE player_facts_games SET claimed_at = ${new Date(NOW.getTime() - DAY).toISOString()} WHERE game_pk = 104`);
			await pg.execute(sql`ANALYZE player_facts_games`);
			const started = performance.now();
			const plan = await explain(playerFactsGateStatement(2026, new Date(NOW.getTime() - PLAYER_FACTS_CLAIM_LEASE_MS).toISOString()));
			const ms = performance.now() - started;
			expect(indexes(plan)).toEqual(expect.arrayContaining(["player_facts_games_season_extracted", "player_facts_games_claimed"]));
			const read = rowsRead(plan, ["player_facts_games", "player_facts_sweep"]);
			console.info(`S233 AC 7: the gate over ${dates} dates: ${read} rows read, ${ms.toFixed(1)} ms`);
			reads.push(read);
		}
		expect(reads[0]).toBe(reads[1]);
		expect(reads[0]).toBeLessThanOrEqual(FACTS_BATCH_GATE_MAX_ROWS_READ);
	});
});

describe.each(ADAPTERS)("the batch gate on %s (S233 AC 7)", (_label, open) =>
{
	/** A world whose season 2026 has one game extracted at `t` and a finished pass at the current version. */
	async function ready(t: number): Promise<World>
	{
		const w = world(await open());
		await storeFactsGame(w, contractGame, 1401, "2026-07-09", {
			gameType: "R",
		});
		await w.run(t);
		await w.playerFacts.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION, new Date(t).toISOString());
		return w;
	}

	it("S233 AC 7: a batch that has never run is due once the other conditions hold", async () =>
	{
		const t = noon("2026-07-10");
		const w = await ready(t);
		expect(await factsBatchDue(w.playerFacts, 2026, null, new Date(t + MINUTE))).toEqual({
			due: true,
			watermark: new Date(t).toISOString(),
		});
	});

	it("S233 AC 7: facts changed and a day passed, due; within the day, not; nothing changed, not", async () =>
	{
		const t = noon("2026-07-10");
		const w = await ready(t);
		const ran = {
			watermark: new Date(t).toISOString(),
			ranAt: new Date(t + MINUTE).toISOString(),
		};
		await storeFactsGame(w, contractGame, 1402, "2026-07-10", {
			gameType: "R",
		});
		await w.run(t + 2 * HOUR);
		expect((await factsBatchDue(w.playerFacts, 2026, ran, new Date(t + 3 * HOUR))).due).toBe(false);
		expect(await factsBatchDue(w.playerFacts, 2026, ran, new Date(t + MINUTE + FACTS_BATCH_INTERVAL_MS))).toEqual({
			due: true,
			watermark: new Date(t + 2 * HOUR).toISOString(),
		});
		const caughtUp = {
			watermark: new Date(t + 2 * HOUR).toISOString(),
			ranAt: new Date(t + 2 * DAY).toISOString(),
		};
		expect((await factsBatchDue(w.playerFacts, 2026, caughtUp, new Date(t + 4 * DAY))).due).toBe(false);
	});

	it("S233 AC 7: a failed game resting is no reason to wait: due all the same", async () =>
	{
		const t = noon("2026-07-10");
		const w = await ready(t);
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		await storeFactsGame(w, contractGame, 1403, "2026-07-10", {
			gameType: "R",
		});
		w.failing.add(1403);
		await w.run(t + MINUTE);
		expect((await w.playerFacts.gameRecord(1403))?.triedAt).not.toBeNull();
		expect((await factsBatchDue(w.playerFacts, 2026, null, new Date(t + 2 * MINUTE))).due).toBe(true);
	});

	it("S233 AC 7: a game claimed inside its lease holds the batch until the lease ends", async () =>
	{
		const t = noon("2026-07-10");
		const w = await ready(t);
		await storeFactsGame(w, contractGame, 1404, "2026-07-10", {
			gameType: "R",
		});
		await w.playerFacts.claimDueGames(playerFactsDueQuery(new Date(t + MINUTE)));
		expect((await factsBatchDue(w.playerFacts, 2026, null, new Date(t + 2 * MINUTE))).due).toBe(false);
		expect((await factsBatchDue(w.playerFacts, 2026, null, new Date(t + MINUTE + PLAYER_FACTS_CLAIM_LEASE_MS + 1000))).due).toBe(true);
	});

	it("S233 AC 7: a game of unknown type retried every day, and a spring game recorded, change no facts: not due", async () =>
	{
		const t = noon("2026-07-10");
		const w = await ready(t);
		vi.spyOn(console, "warn").mockImplementation(() => undefined);
		const ran = {
			watermark: new Date(t).toISOString(),
			ranAt: new Date(t + MINUTE).toISOString(),
		};
		// On a date with no regular-season game listed, so 1406's own missing type leaves it unknown, and recent through
		// both retries (a game older than the recent dates is retried when the sweep reaches it).
		await storeFactsGame(w, contractGame, 1406, "2026-07-10");
		await storeFactsGame(w, contractGame, 1407, "2026-07-10", {
			gameType: "S",
		});
		expect((await w.run(t + 2 * HOUR)).games.map((game) => game.outcome).sort()).toEqual(["not-regular-season", "unknown-type"]);
		for (let day = 1; day <= 2; day++)
		{
			expect((await w.run(t + 2 * HOUR + day * DAY + MINUTE)).games.map((game) => game.outcome)).toEqual(["unknown-type"]);
		}
		expect(await factsBatchDue(w.playerFacts, 2026, ran, new Date(t + 3 * DAY))).toEqual({
			due: false,
			watermark: ran.watermark,
		});
	});

	it("S233 AC 7: a finished pass at an older extractor version is no finished pass: not due", async () =>
	{
		const t = noon("2026-07-10");
		const w = await ready(t);
		await w.playerFacts.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION - 1, new Date(t + MINUTE).toISOString());
		expect(await w.playerFacts.sweep()).toMatchObject({
			passesFinished: 1,
			passExtractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION - 1,
		});
		expect((await factsBatchDue(w.playerFacts, 2026, null, new Date(t + 2 * MINUTE))).due).toBe(false);
	});

	it("S233 AC 7: a pass unfinished at the current extractor version, not due", async () =>
	{
		const t = noon("2026-07-10");
		const w = world(await open());
		await storeFactsGame(w, contractGame, 1405, "2026-07-09", {
			gameType: "R",
		});
		await w.run(t);
		expect((await w.playerFacts.sweep())?.passesFinished).toBe(0);
		expect((await factsBatchDue(w.playerFacts, 2026, null, new Date(t + MINUTE))).due).toBe(false);
	});
});

describe("playerGameFacts on fixture game 823823 with S103's Savant figures (S233 AC 2)", () =>
{
	let rows: PlayerGameFacts[];
	let snapshot: GameSnapshot;

	beforeAll(async () =>
	{
		const { game } = await new FixtureMlbStatsClient().fetchGame(823823);
		// Savant's figures as the recorder projected them into the game file (S103; the raw recording itself moved to the
		// private Savant package with the parser, ADR-031), each stamped version 1 as one pull.
		const pulled = ((await new FixtureMlbStatsClient().fetchSavantGameFeed(823823)) ?? []).map((pitch) => ({
			...pitch,
			version: 1,
		}));
		snapshot = {
			...game,
			version: 1,
			lastChangedAt: "2025-09-06T03:00:00.000Z",
			savant: mergeSavantPitches(undefined, pulled, "2025-09-06T03:00:00.000Z").pitches,
		};
		rows = playerGameFacts(snapshot);
	});

	/**
	 * Every figure of one player, hand-counted from the raw live feed (`fixtures/raw/live-823823.json`) and Savant's raw
	 * game feed (recorded as `savant-gf-823823.json`, now kept in the private Savant package, ADR-031, whose projection
	 * `fixtures/game-823823.json` keeps); the snapshot they are checked against is the fixture client's game 823823
	 * (`fixtures/game-823823.json` with `fixtures/plays-823823.json`), Savant's figures merged in.
	 */
	const HAND_COUNTED: [string, number, "batter" | "pitcher", Omit<PlayerGameFacts, "playerId" | "role">][] = [
		["Pete Crow-Armstrong", 691718, "batter", {
			teamId: 112,
			plateAppearances: 5,
			strikeouts: 2,
			walks: 1,
			battedBalls: 2,
			launchSpeedSum: 221.3,
			launchSpeedMax: 111.5,
			hardHitBalls: 2,
			barrels: 1,
			pitches: 23,
			swings: 8,
			whiffs: 2,
			zonePitches: 23,
			outOfZonePitches: 12,
			chases: 3,
			trackedSwings: 8,
			batSpeedSum: 579.1,
			fourSeamPitches: 4,
			fourSeamSpeedSum: 381.4,
			fourSeamSpinPitches: 4,
			fourSeamSpinSum: 10002,
			curveballSpinPitches: 3,
			curveballSpinSum: 8781,
			extensionPitches: 23,
			extensionSum: 146.81050426099728,
		}],
		["Ryan Gusto", 687473, "pitcher", {
			teamId: 146,
			plateAppearances: 24,
			strikeouts: 5,
			walks: 2,
			battedBalls: 16,
			launchSpeedSum: 1428.6,
			launchSpeedMax: 111.5,
			hardHitBalls: 7,
			barrels: 2,
			pitches: 100,
			swings: 47,
			whiffs: 5,
			zonePitches: 100,
			outOfZonePitches: 44,
			chases: 12,
			trackedSwings: 45,
			batSpeedSum: 3078,
			fourSeamPitches: 27,
			fourSeamSpeedSum: 2557.5,
			fourSeamSpinPitches: 27,
			fourSeamSpinSum: 63803,
			curveballSpinPitches: 13,
			curveballSpinSum: 31022,
			extensionPitches: 100,
			extensionSum: 650.8715742794724,
		}],
		["Javier Assad", 665871, "pitcher", {
			teamId: 112,
			plateAppearances: 20,
			strikeouts: 3,
			walks: 5,
			battedBalls: 12,
			launchSpeedSum: 1054.4,
			launchSpeedMax: 107.4,
			hardHitBalls: 6,
			barrels: 0,
			pitches: 88,
			swings: 35,
			whiffs: 5,
			zonePitches: 88,
			outOfZonePitches: 46,
			chases: 8,
			trackedSwings: 35,
			batSpeedSum: 2488,
			fourSeamPitches: 13,
			fourSeamSpeedSum: 1218.5,
			fourSeamSpinPitches: 13,
			fourSeamSpinSum: 27047,
			curveballSpinPitches: 5,
			curveballSpinSum: 12784,
			extensionPitches: 88,
			extensionSum: 563.8945341594397,
		}],
	];

	it.each(HAND_COUNTED)("S233 AC 2: %s's every figure matches the hand count", (_name, playerId, role, expected) =>
	{
		const row = rows.find((candidate) => candidate.playerId === playerId && candidate.role === role);
		expect(row).toBeDefined();
		for (const [field, value] of Object.entries(expected))
		{
			const actual = row![field as keyof PlayerGameFacts];
			// Sums of measurements are compared to a millionth: adding them up in another order rounds the last bit.
			if (typeof value === "number") expect(actual, field).toBeCloseTo(value, 6);
			else expect(actual, field).toBe(value);
		}
	});

	it("S237 AC 1a: BT's barrel count by MLB's rule beside S103's recorded Savant isBarrel flags (recorded, not graded: SAVANT-DATA lists any disagreement)", () =>
	{
		const disagreements: string[] = [];
		let ours = 0;
		let savants = 0;
		for (const play of snapshot.plays)
		{
			for (const pitch of play.pitches)
			{
				if (!isBattedBall(pitch)) continue;
				const barrel = isBarrelByMlbRule(pitch.hitData!.launchSpeed, pitch.hitData!.launchAngle);
				const flag = readSavantField(snapshot.savant, pitch.playId, "isBarrel");
				const savant = flag.arrived && flag.value === true;
				if (barrel) ours++;
				if (savant) savants++;
				if (barrel !== savant) disagreements.push(`${pitch.playId}: ${pitch.hitData!.launchSpeed} mph at ${pitch.hitData!.launchAngle}°, BT ${barrel}, Savant ${flag.arrived ? String(flag.value) : "no figure"}`);
			}
		}
		console.info(`S237 AC 1a: 823823's barrels: BT ${ours} by MLB's rule, Savant ${savants}; disagreements: ${disagreements.length === 0 ? "none" : disagreements.join("; ")}`);
		// The batters' rows count the same barrels the plays hold (a pitcher's row counts those he allowed).
		expect(rows.filter((row) => row.role === "batter").reduce((sum, row) => sum + row.barrels, 0)).toBe(ours);
		expect(rows.filter((row) => row.role === "pitcher").reduce((sum, row) => sum + row.barrels, 0)).toBe(ours);
	});

	it("S233 AC 2: a row per player and role, every one a count or a sum", () =>
	{
		const keys = rows.map((row) => `${row.role}:${row.playerId}`);
		expect(new Set(keys).size).toBe(keys.length);
		expect(rows.filter((row) => row.role === "pitcher").reduce((sum, row) => sum + row.pitches, 0))
			.toBe(rows.filter((row) => row.role === "batter").reduce((sum, row) => sum + row.pitches, 0));
	});
});

describe("S292 AC 4: the extractor version rises so every kept game is extracted again", () =>
{
	it("S292 AC 4: PLAYER_FACTS_EXTRACTOR_VERSION is 4, and a game extracted at 3 is due again and extracted by the new pass", async () =>
	{
		expect(PLAYER_FACTS_EXTRACTOR_VERSION).toBe(4);
		const w = world(memoryStores());
		const t0 = noon("2026-01-20");
		await storeFactsGame(w, contractGame, 2921, "2025-12-20", {
			gameType: "R",
		});
		const ended = await untilPassEnds(w, t0, PLAYER_FACTS_EXTRACTOR_VERSION - 1);
		expect((await w.playerFacts.gameRecord(2921))?.extractorVersion).toBe(3);
		// Due again at the current version (extractDuePlayerFacts claims through playerFactsDueQuery, whose default is the
		// constant): the new pass starts at once and extracts it, with none finished until it ends.
		let t = ended + MINUTE;
		let found = false;
		for (let i = 0; i < 900 && !found; i++, t += MINUTE)
		{
			await w.run(t);
			found = (await w.playerFacts.gameRecord(2921))?.extractorVersion === PLAYER_FACTS_EXTRACTOR_VERSION;
		}
		expect(playerFactsDueQuery(new Date(t)).extractorVersion).toBe(4);
		expect((await w.playerFacts.gameRecord(2921))?.extractorVersion).toBe(PLAYER_FACTS_EXTRACTOR_VERSION);
	});
});
