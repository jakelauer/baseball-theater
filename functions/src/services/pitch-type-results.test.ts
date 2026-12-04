/**
 * S230: BT's results by pitch type. Fixture game 823823 counted by hand (AC 1); the extractor version's raise (AC 2); the
 * per-game totals' statements against hand-worked rows (AC 3) and the cron step on a fake clock through the real gate
 * (AC 4), on the in-memory double and on PGlite with the committed migration (the same cases); the races; and the counted
 * cost against the estimate (AC 5).
 *
 * PGlite has one connection, so the statements of two "racing" runs execute one after the other there: the races below
 * prove the compare-and-set, the first run's `ON CONFLICT DO NOTHING` and the watermark guard only sequentially. Under
 * real concurrency they rest on READ COMMITTED's rule (S233's database review): an `UPDATE` or `ON CONFLICT` that meets
 * a row another transaction is changing waits for its lock, then re-evaluates its `WHERE` on the committed row, so the
 * loser writes nothing.
 */
import type { PitchTypeCounts, PlayerGamePitchTypeFacts } from "@bt/domain/pitch-type-facts";
import type { PlayerFactsRole, PlayerGameFacts } from "@bt/domain/player-facts";
import type { GameSnapshot } from "@bt/domain/types";
import { addDays } from "@bt/domain/calendar-date";
import {
	emptyPitchTypeCounts, PITCH_TYPE_COUNT_FIELDS, PITCH_TYPE_NONE, PITCH_TYPE_PASS_MAX_DATES, PITCH_TYPE_RETENTION_MAX_ROWS, playerGamePitchTypeFacts,
} from "@bt/domain/pitch-type-facts";
import { PLAYER_FACTS_EXTRACTOR_VERSION, playerGameFacts } from "@bt/domain/player-facts";
import type {
	PitchTypeResultsRepository, PitchTypeWrite, PitchTypeWriteResult, PlayerFactsRepository,
} from "@bt/ports";
import { readdirSync } from "node:fs";
import type { SQL } from "drizzle-orm";
import { sql } from "drizzle-orm";
import {
	afterEach, beforeAll, beforeEach, describe, expect, it,
} from "vitest";
import { FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import type { InMemoryGameStateRepository, InMemoryScheduleRepository } from "../adapters/memory/repos.js";
import {
	InMemoryGameRepository, InMemoryPitchTypeResultsRepository, InMemoryPlayerFactsRepository, memoryScheduleStores,
} from "../adapters/memory/repos.js";
import { migratedPglite } from "../adapters/postgres/migrate.js";
import type { PostgresDb } from "../adapters/postgres/repos.js";
import {
	pitchTypeCheckStatement, pitchTypeWriteStatement, PostgresGameRepository, PostgresGameStateRepository, PostgresPitchTypeResultsRepository, PostgresPlayerFactsRepository,
	PostgresScheduleRepository,
} from "../adapters/postgres/repos.js";
import type {
	GameRepository, GameStateRepository, ScheduleRepository,
} from "@bt/ports";
import { factsRow, storeFactsGame } from "../adapters/repository-contract.js";
import { contractGame } from "../adapters/storage-contract.js";
import {
	extractDuePlayerFacts, PLAYER_FACTS_CLAIM_LEASE_MS, playerFactsDueQuery,
} from "./player-facts.js";
import {
	PITCH_TYPE_CHECK_MAX_ROWS_READ, PITCH_TYPE_EXTRACTED_ROW_MAX_ENTRIES, PITCH_TYPE_IDLE_STATEMENTS, PITCH_TYPE_PASS_MAX_ROWS_READ, PITCH_TYPE_UNEXTRACTED_ROW_MAX_ENTRIES,
	readGamePitchTypes, runPitchTypeResults,
} from "./pitch-type-results.js";

const MINUTE = 60_000;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;

/** The stores S230 composes: the facts, the results by pitch type, and the games, state rows and days they read. */
export type PitchTypeStores = {
	playerFacts: PlayerFactsRepository;
	pitchTypes: PitchTypeResultsRepository;
	games: GameRepository;
	gameStates: GameStateRepository;
	schedules: ScheduleRepository;
};

function memoryStores(): PitchTypeStores
{
	const { schedules, gameStates } = memoryScheduleStores();
	const games = new InMemoryGameRepository(gameStates);
	const playerFacts = new InMemoryPlayerFactsRepository(games, gameStates, schedules);
	return {
		playerFacts,
		pitchTypes: new InMemoryPitchTypeResultsRepository(playerFacts, gameStates as InMemoryGameStateRepository, schedules as InMemoryScheduleRepository),
		games,
		gameStates,
		schedules,
	};
}

let pg: PostgresDb;
const TABLES = "games, game_states, schedule_days, player_game_facts, player_facts_games, player_facts_sweep, player_game_pitch_type_facts, game_pitch_type_totals, "
	+ "player_pitch_type_results, player_pitch_type_aggregations";

async function postgresStores(): Promise<PitchTypeStores>
{
	await run(sql.raw(`TRUNCATE ${TABLES}`));
	return {
		playerFacts: new PostgresPlayerFactsRepository(pg),
		pitchTypes: new PostgresPitchTypeResultsRepository(pg),
		games: new PostgresGameRepository(pg),
		gameStates: new PostgresGameStateRepository(pg),
		schedules: new PostgresScheduleRepository(pg),
	};
}

beforeAll(async () =>
{
	pg = (await migratedPglite()).db;
});

/**
 * One turn of the event loop. In-process PGlite runs each statement as synchronous WASM behind a promise, so statements
 * run back to back never let the worker's event loop turn, and Vitest's worker RPC (60 s timeout) can time out on a slow
 * CI runner if its reply waits behind a long run of them (PR #851's shard 2). The tests here yield after every statement
 * ({@link run}), each step and pass run, and around every test, so no stretch the test itself drives is longer than one
 * call into the code under test or one statement. A repository or service call still issues several statements without
 * yielding between them, and a single statement can't be split (up to about 9 s measured).
 */
function yieldToEventLoop(): Promise<void>
{
	return new Promise((resolve) => setImmediate(resolve));
}

beforeEach(yieldToEventLoop);
afterEach(yieldToEventLoop);

/** Runs `statement` on the shared PGlite, then lets the event loop turn ({@link yieldToEventLoop}). */
async function run(statement: SQL): Promise<unknown>
{
	const result = await pg.execute(statement);
	await yieldToEventLoop();
	return result;
}

const ADAPTERS: [string, () => Promise<PitchTypeStores>][] = [["memory", async () => memoryStores()], ["postgres", postgresStores]];

/** 16:00 UTC on `date`: noon in New York, so `mlbToday` is `date`. */
function noon(date: string): number
{
	return Date.parse(`${date}T16:00:00.000Z`);
}

/** An instant as the stores keep it. */
function iso(at: number): string
{
	return new Date(at).toISOString();
}

/** One pitch-type entry of a hand-worked game: a player, his team, role, type and counts (pitches and any others). */
type Seen = {
	player: number;
	team: number;
	type: string;
	pitches: number;
	role?: PlayerFactsRole;
	counts?: Partial<PitchTypeCounts>;
};

/** A listed game: its id, teams and type (`R` unless said). */
type Listing = {
	gamePk: number;
	home: number;
	away: number;
	gameType?: string;
};

/**
 * A world of stores with the helpers the hand-worked cases use: list games on a day, write a game's state row on a
 * date, extract a game's facts (its S233 row per player and role, and its pitch-type rows) at an instant, and run the
 * daily pass or the today step directly, reading the state row as the check would.
 */
function world(stores: PitchTypeStores)
{
	const versions = new Map<number, number>();
	const stateVersions = new Map<number, number>();
	const days = new Map<string, Listing[]>();
	return {
		...stores,
		/** Lists `games` on `date` (replacing its listing), as a stored schedule day. */
		async list(date: string, games: Listing[]): Promise<void>
		{
			days.set(date, games);
			const version = (await stores.schedules.getByDate(date))?.version ?? 0;
			await stores.schedules.upsert({
				date,
				fetchedAt: "2026-01-01T00:00:00.000Z",
				windowMode: "cache",
				version: version + 1,
				lastChangedAt: "2026-01-01T00:00:00.000Z",
				games: games.map((game) => ({
					gamePk: game.gamePk,
					gameDate: `${date}T23:05:00Z`,
					officialDate: date,
					gameType: game.gameType ?? "R",
					teams: {
						home: {
							id: game.home,
							abbreviation: "HOM",
							name: "Home",
							teamName: "Home",
						},
						away: {
							id: game.away,
							abbreviation: "AWY",
							name: "Away",
							teamName: "Away",
						},
					},
					venue: null,
				})),
			} as never);
		},
		/** Writes `gamePk`'s state row on `date` (a newer version each time, so a move is taken). */
		async state(gamePk: number, date: string, code = "F"): Promise<void>
		{
			const version = (stateVersions.get(gamePk) ?? 0) + 1;
			stateVersions.set(gamePk, version);
			await stores.gameStates.write([{
				gamePk,
				source: "schedule",
				feedTime: null,
				officialDate: date,
				startTime: `${date}T23:05:00.000Z`,
				state: {
					status: {
						abstractGameState: code === "F" ? "Final" : "Live",
						codedGameState: code,
						detailedState: code === "F" ? "Final" : "In Progress",
					},
					linescore: null,
					live: null,
					version,
					lastChangedAt: `${date}T23:00:00.000Z`,
				},
			}]);
		},
		/** Lists and states a game on `date` in one go. */
		async game(date: string, listing: Listing): Promise<void>
		{
			await this.list(date, [...(days.get(date) ?? []).filter((game) => game.gamePk !== listing.gamePk), listing]);
			await this.state(listing.gamePk, date);
		},
		/** Extracts `gamePk` with its facts filed under `date`, at `at`: a facts row per player and role, a pitch-type row per entry. */
		async extract(gamePk: number, date: string, seen: Seen[], at: number): Promise<boolean>
		{
			const version = (versions.get(gamePk) ?? 0) + 1;
			versions.set(gamePk, version);
			const facts = new Map<string, PlayerGameFacts>();
			for (const entry of seen)
			{
				const role = entry.role ?? "batter";
				const key = `${entry.player}:${role}`;
				const row = facts.get(key) ?? {
					...factsRow(entry.player, 0, role),
					teamId: entry.team,
				};
				row.pitches += entry.pitches;
				facts.set(key, row);
			}
			await yieldToEventLoop();
			return stores.playerFacts.replaceGameFacts({
				gamePk,
				season: Number(date.slice(0, 4)),
				officialDate: date,
				gameType: "R",
				homeTeamId: null,
				awayTeamId: null,
				statusCode: "F",
				version,
				extractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION,
				at: iso(at),
				facts: [...facts.values()],
				pitchTypeFacts: seen.map((entry) => ({
					playerId: entry.player,
					role: entry.role ?? "batter",
					pitchType: entry.type,
					...emptyPitchTypeCounts(),
					...entry.counts,
					pitches: entry.pitches,
				})),
				rest: false,
			});
		},
		/**
		 * The daily pass (or the today step) for `season` as of `today`, at `at`, its watermark `at`, the state row read now.
		 * A daily pass runs until it completes (each run at most `PITCH_TYPE_PASS_MAX_DATES` dates, re-reading the state row
		 * as the check would), unless `extra.read` names the state row, which makes it one statement; the result sums the
		 * runs' rows, from the first run's first date to the last run's last.
		 */
		async write(kind: "daily" | "today", today: string, at: number, extra: Partial<PitchTypeWrite> = {}): Promise<PitchTypeWriteResult>
		{
			const season = extra.season ?? Number(today.slice(0, 4));
			const once = async () => stores.pitchTypes.write({
				kind,
				season,
				year: Number(today.slice(0, 4)),
				today,
				at: iso(at),
				watermark: iso(at),
				leaseAfter: iso(at - PLAYER_FACTS_CLAIM_LEASE_MS),
				read: await stores.pitchTypes.state(season, "current"),
				earlier: null,
				...extra,
			});
			const first = await once();
			await yieldToEventLoop();
			let result = first;
			for (let run = 1; kind === "daily" && extra.read === undefined && result.written && !result.complete; run++)
			{
				expect(run, "a pass ends within ⌈366 / PITCH_TYPE_PASS_MAX_DATES⌉ runs").toBeLessThanOrEqual(Math.ceil(366 / PITCH_TYPE_PASS_MAX_DATES));
				const next = await once();
				await yieldToEventLoop();
				result = {
					...next,
					written: true,
					from: first.from,
					rows: result.rows + next.rows,
					changed: result.changed + next.changed,
					moved: result.moved + next.moved,
					otherSeasons: result.otherSeasons + next.otherSeasons,
					earlierRows: result.earlierRows + next.earlierRows,
					earlierRemoved: result.earlierRemoved + next.earlierRemoved,
					retired: result.retired + next.retired,
				};
			}
			return result;
		},
		/** A game's row as player → `role:type` → pitches (only players listed; an empty object for a player with no entries). */
		async pitchesOf(gamePk: number): Promise<Record<number, Record<string, number>> | null>
		{
			const row = await stores.pitchTypes.gameTotals(gamePk);
			if (!row) return null;
			return Object.fromEntries(row.players.map((player) => [player.playerId,
				Object.fromEntries(player.entries.map((entry) => [`${entry.role}:${entry.pitchType}`, entry.pitches]))]));
		},
	};
}

describe.each(ADAPTERS)("the per-game totals on %s (S230 AC 3)", (_label, open) =>
{
	it("S230 AC 3: a running total: facts on 04-01 of 10 and on 04-03 of 5 give a game on 04-05 15, never its own", async () =>
	{
		const w = world(await open());
		await w.game("2026-04-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.game("2026-04-03", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		await w.game("2026-04-05", {
			gamePk: 3,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-04-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 10,
		}], noon("2026-04-01"));
		await w.extract(2, "2026-04-03", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 5,
		}], noon("2026-04-03"));
		await w.extract(3, "2026-04-05", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 99,
		}], noon("2026-04-05"));
		const result = await w.write("daily", "2026-04-05", noon("2026-04-05") + HOUR);
		// A season's first run starts at its earliest extracted game's date.
		expect(result).toMatchObject({
			written: true,
			from: "2026-04-01",
			to: "2026-04-05",
			complete: true,
			rows: 3,
			changed: 3,
		});
		expect(await w.pitchesOf(1)).toEqual({
			7: {},
		});
		expect(await w.pitchesOf(2)).toEqual({
			7: {
				"batter:FF": 10,
			},
		});
		expect(await w.pitchesOf(3)).toEqual({
			7: {
				"batter:FF": 15,
			},
		});
		expect(await w.pitchTypes.gameTotals(3)).toMatchObject({
			season: 2026,
			officialDate: "2026-04-05",
			watermark: iso(noon("2026-04-05") + HOUR),
			computedAt: iso(noon("2026-04-05") + HOUR),
		});
	});

	it("S230 AC 3: every count is summed, per role and pitch type", async () =>
	{
		const w = world(await open());
		await w.game("2026-04-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.game("2026-04-02", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		const counts = Object.fromEntries(PITCH_TYPE_COUNT_FIELDS.map((field, i) => [field, i + 1])) as PitchTypeCounts;
		await w.extract(1, "2026-04-01", [{
			player: 7,
			team: 147,
			type: "SL",
			pitches: counts.pitches,
			counts,
		}, {
			player: 7,
			team: 147,
			type: PITCH_TYPE_NONE,
			pitches: 0,
			counts: {
				plateAppearances: 1,
				walks: 1,
			},
		}, {
			player: 7,
			team: 147,
			type: "SL",
			role: "pitcher",
			pitches: 4,
		}], noon("2026-04-01"));
		await w.extract(2, "2026-04-02", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 1,
		}], noon("2026-04-02"));
		await w.write("daily", "2026-04-02", noon("2026-04-02") + HOUR);
		const row = await w.pitchTypes.gameTotals(2);
		expect(row?.players).toEqual([{
			playerId: 7,
			entries: [{
				role: "batter",
				pitchType: "SL",
				...counts,
			}, {
				role: "batter",
				pitchType: PITCH_TYPE_NONE,
				...emptyPitchTypeCounts(),
				plateAppearances: 1,
				walks: 1,
			}, {
				role: "pitcher",
				pitchType: "SL",
				...emptyPitchTypeCounts(),
				pitches: 4,
			}],
		}]);
	});

	it("S230 AC 3: a doubleheader's second game doesn't count the first", async () =>
	{
		const w = world(await open());
		await w.game("2026-04-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.game("2026-04-05", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		await w.game("2026-04-05", {
			gamePk: 3,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-04-01", [{
			player: 7,
			team: 147,
			type: "CU",
			pitches: 3,
		}], noon("2026-04-01"));
		await w.extract(2, "2026-04-05", [{
			player: 7,
			team: 147,
			type: "CU",
			pitches: 4,
		}], noon("2026-04-05"));
		await w.extract(3, "2026-04-05", [{
			player: 7,
			team: 147,
			type: "CU",
			pitches: 6,
		}], noon("2026-04-05") + MINUTE);
		await w.write("daily", "2026-04-05", noon("2026-04-05") + HOUR);
		expect(await w.pitchesOf(2)).toEqual({
			7: {
				"batter:CU": 3,
			},
		});
		expect(await w.pitchesOf(3)).toEqual({
			7: {
				"batter:CU": 3,
			},
		});
	});

	it("S230 AC 3: a player changing team is absent from his new team's first game until it is extracted, then present", async () =>
	{
		const w = world(await open());
		await w.game("2026-04-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.game("2026-04-03", {
			gamePk: 2,
			home: 200,
			away: 300,
		});
		await w.extract(1, "2026-04-01", [{
			player: 7,
			team: 147,
			type: "SI",
			pitches: 8,
		}, {
			player: 8,
			team: 111,
			type: "SI",
			pitches: 2,
		}], noon("2026-04-01"));
		// Player 9 last played for 200, so he is counted with it before game 2 is extracted.
		await w.game("2026-03-30", {
			gamePk: 0,
			home: 200,
			away: 300,
		});
		await w.extract(0, "2026-03-30", [{
			player: 9,
			team: 200,
			type: "SI",
			pitches: 1,
		}], noon("2026-03-30"));
		await w.write("daily", "2026-04-03", noon("2026-04-03"));
		expect(await w.pitchesOf(2)).toEqual({
			9: {
				"batter:SI": 1,
			},
		});
		// Traded to 200, he plays game 2 for it; once it is extracted its row is rewritten from its own players.
		await w.extract(2, "2026-04-03", [{
			player: 7,
			team: 200,
			type: "SI",
			pitches: 5,
		}, {
			player: 9,
			team: 200,
			type: "SI",
			pitches: 1,
		}], noon("2026-04-03") + 4 * HOUR);
		const result = await w.write("daily", "2026-04-04", noon("2026-04-04"));
		expect(result.from).toBe("2026-04-03");
		expect(await w.pitchesOf(2)).toEqual({
			7: {
				"batter:SI": 8,
			},
			9: {
				"batter:SI": 1,
			},
		});
	});

	it("S230 AC 3: a player's first game of the season holds him with empty totals", async () =>
	{
		const w = world(await open());
		await w.game("2026-03-26", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-03-26", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 20,
		}, {
			player: 8,
			team: 111,
			type: "FF",
			pitches: 20,
			role: "pitcher",
		}], noon("2026-03-26"));
		await w.write("daily", "2026-03-26", noon("2026-03-26") + HOUR);
		expect((await w.pitchTypes.gameTotals(1))?.players).toEqual([{
			playerId: 7,
			entries: [],
		}, {
			playerId: 8,
			entries: [],
		}]);
	});

	it("S230 AC 3: a game listed on two days has one row, on its state row's date", async () =>
	{
		const w = world(await open());
		await w.list("2026-04-02", [{
			gamePk: 5,
			home: 147,
			away: 111,
		}]);
		await w.game("2026-04-04", {
			gamePk: 5,
			home: 147,
			away: 111,
		});
		await w.game("2026-04-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-04-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 2,
		}], noon("2026-04-01"));
		const result = await w.write("daily", "2026-04-04", noon("2026-04-04"));
		expect(result.rows).toBe(2);
		expect((await w.pitchTypes.gameTotals(5))?.officialDate).toBe("2026-04-04");
	});

	it("S230 AC 3: a suspended and resumed game, its facts filed under a different date from its game_states date: one row on its resumed date; its facts count for games after the date they are filed under, never for its own row", async () =>
	{
		const w = world(await open());
		// Game 5 began on 04-02 (its facts are filed there) and was resumed on 04-04, its state row's date now.
		await w.list("2026-04-02", [{
			gamePk: 5,
			home: 147,
			away: 111,
		}]);
		await w.game("2026-04-04", {
			gamePk: 5,
			home: 147,
			away: 111,
		});
		await w.game("2026-04-03", {
			gamePk: 6,
			home: 147,
			away: 111,
		});
		await w.extract(5, "2026-04-02", [{
			player: 7,
			team: 147,
			type: "CH",
			pitches: 6,
		}], noon("2026-04-04"));
		await w.extract(6, "2026-04-03", [{
			player: 7,
			team: 147,
			type: "CH",
			pitches: 2,
		}], noon("2026-04-03"));
		await w.write("daily", "2026-04-04", noon("2026-04-04") + HOUR);
		expect(await w.pitchesOf(6)).toEqual({
			7: {
				"batter:CH": 6,
			},
		});
		expect(await w.pitchesOf(5)).toEqual({
			7: {
				"batter:CH": 2,
			},
		});
		expect((await w.pitchTypes.gameTotals(5))?.officialDate).toBe("2026-04-04");
	});

	it("S230 AC 3: a game postponed from 07-01 to 07-11: the check fires on 07-01 and the today step takes its row away; on 07-11 the check fires and its row is written there", async () =>
	{
		const w = world(await open());
		await w.game("2026-06-30", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-06-30", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 3,
		}], noon("2026-06-30"));
		await w.list("2026-07-01", [{
			gamePk: 2,
			home: 147,
			away: 111,
		}]);
		await w.state(2, "2026-07-01", "S");
		await w.write("daily", "2026-07-01", noon("2026-07-01"));
		expect((await w.pitchTypes.gameTotals(2))?.officialDate).toBe("2026-07-01");
		const check = async (today: string) => (await w.pitchTypes.check({
			today,
			year: 2026,
			leaseAfter: iso(noon(today) - PLAYER_FACTS_CLAIM_LEASE_MS),
		})).todayDue;
		expect(await check("2026-07-01")).toBe(false);
		// Postponed: the 07-01 listing drops it, its state row moves to 07-11 and 07-11 lists it.
		await w.list("2026-07-01", []);
		await w.state(2, "2026-07-11", "S");
		await w.list("2026-07-11", [{
			gamePk: 2,
			home: 147,
			away: 111,
		}]);
		expect(await check("2026-07-01")).toBe(true);
		expect(await w.write("today", "2026-07-01", noon("2026-07-01") + HOUR)).toMatchObject({
			written: true,
			rows: 0,
			moved: 1,
		});
		expect(await w.pitchTypes.gameTotals(2)).toBeNull();
		expect(await check("2026-07-01")).toBe(false);
		expect(await check("2026-07-11")).toBe(true);
		expect(await w.write("today", "2026-07-11", noon("2026-07-11"))).toMatchObject({
			rows: 1,
			moved: 0,
		});
		expect(await w.pitchTypes.gameTotals(2)).toMatchObject({
			officialDate: "2026-07-11",
			players: [{
				playerId: 7,
				entries: [expect.objectContaining({
					pitchType: "FF",
					pitches: 3,
				})],
			}],
		});
		expect(await check("2026-07-11")).toBe(false);
	});

	it("S230 AC 3: a game whose row is on another date is rewritten for today; one moved past today loses its row", async () =>
	{
		const w = world(await open());
		await w.game("2026-07-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.game("2026-07-01", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-07-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 3,
		}], noon("2026-07-01") - 2 * HOUR);
		await w.write("daily", "2026-07-01", noon("2026-07-01"));
		expect((await w.pitchTypes.gameTotals(2))?.officialDate).toBe("2026-07-01");
		// Game 2 moves to 07-20, past today.
		await w.list("2026-07-01", [{
			gamePk: 1,
			home: 147,
			away: 111,
		}]);
		await w.state(2, "2026-07-20");
		const result = await w.write("today", "2026-07-01", noon("2026-07-01") + HOUR);
		expect(result).toMatchObject({
			rows: 1,
			moved: 1,
		});
		expect(await w.pitchTypes.gameTotals(2)).toBeNull();
		expect(await w.pitchTypes.gameTotals(1)).not.toBeNull();
	});

	it("S230 AC 3: a game listed with no state row has no row; a game that isn't regular season has none", async () =>
	{
		const w = world(await open());
		await w.list("2026-04-01", [{
			gamePk: 1,
			home: 147,
			away: 111,
		}, {
			gamePk: 2,
			home: 147,
			away: 111,
			gameType: "S",
		}]);
		await w.state(2, "2026-04-01");
		await w.game("2026-03-31", {
			gamePk: 3,
			home: 147,
			away: 111,
		});
		await w.extract(3, "2026-03-31", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 1,
		}], noon("2026-03-31"));
		expect((await w.write("daily", "2026-04-01", noon("2026-04-01"))).rows).toBe(1);
		expect(await w.pitchTypes.gameTotals(1)).toBeNull();
		expect(await w.pitchTypes.gameTotals(2)).toBeNull();
	});

	it("S230 AC 3: an old date re-extracted: only the rows dated from it on are rewritten (counted)", async () =>
	{
		const w = world(await open());
		const dates = ["2026-05-01", "2026-05-02", "2026-05-03", "2026-05-04", "2026-05-05"];
		for (const [i, date] of dates.entries())
		{
			await w.game(date, {
				gamePk: 10 + i,
				home: 147,
				away: 111,
			});
			await w.extract(10 + i, date, [{
				player: 7,
				team: 147,
				type: "FF",
				pitches: 1,
			}], noon(date));
		}
		const first = noon("2026-05-05") + HOUR;
		await w.write("daily", "2026-05-05", first);
		// 05-03's game re-extracted with 4 pitches (a change, so its extractedAt moves): the rows of 05-03, 05-04 and 05-05
		// are rewritten, the others kept. 05-03's own row leaves its own facts out, so its numbers stay as they were: its
		// watermark moves, its computedAt doesn't; 05-04's and 05-05's numbers change.
		await w.extract(12, "2026-05-03", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 4,
		}], first + HOUR);
		const second = first + 2 * HOUR;
		const result = await w.write("daily", "2026-05-05", second);
		expect(result).toMatchObject({
			from: "2026-05-03",
			rows: 3,
			changed: 2,
		});
		for (const gamePk of [10, 11]) expect(await w.pitchTypes.gameTotals(gamePk)).toMatchObject({
			watermark: iso(first),
			computedAt: iso(first),
		});
		expect(await w.pitchTypes.gameTotals(12)).toMatchObject({
			watermark: iso(second),
			computedAt: iso(first),
		});
		for (const gamePk of [13, 14]) expect((await w.pitchTypes.gameTotals(gamePk))?.computedAt).toBe(iso(second));
		expect(await w.pitchesOf(14)).toEqual({
			7: {
				"batter:FF": 1 + 1 + 4 + 1,
			},
		});
	});

	it("S230 AC 3: yesterday's late game extracted after today's rows: the check fires and the today step rewrites them", async () =>
	{
		const w = world(await open());
		await w.game("2026-05-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-05-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 2,
		}], noon("2026-05-01"));
		await w.list("2026-05-02", [{
			gamePk: 2,
			home: 147,
			away: 111,
		}]);
		await w.state(2, "2026-05-02", "I");
		await w.game("2026-05-03", {
			gamePk: 3,
			home: 147,
			away: 111,
		});
		await w.state(3, "2026-05-03", "S");
		// 00:30 in New York on 05-03: the pass writes today's row while 05-02's game is still unextracted.
		const early = Date.parse("2026-05-03T04:30:00.000Z");
		await w.write("daily", "2026-05-03", early);
		expect(await w.pitchesOf(3)).toEqual({
			7: {
				"batter:FF": 2,
			},
		});
		const check = async () => (await w.pitchTypes.check({
			today: "2026-05-03",
			year: 2026,
			leaseAfter: iso(early),
		})).todayDue;
		expect(await check()).toBe(false);
		await w.extract(2, "2026-05-02", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 5,
		}], early + 30 * MINUTE);
		expect(await check()).toBe(true);
		expect((await w.write("today", "2026-05-03", early + HOUR)).rows).toBe(1);
		expect(await w.pitchesOf(3)).toEqual({
			7: {
				"batter:FF": 7,
			},
		});
		expect(await check()).toBe(false);
		// Extracting today's own game never fires it.
		await w.extract(3, "2026-05-03", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 1,
		}], early + 2 * HOUR);
		expect(await check()).toBe(false);
	});

	it("S230 AC 3: a generated season extracted in shuffled order, with a daily pass between, equals a from-scratch computation in every row", async () =>
	{
		const w = world(await open());
		// A seeded shuffle, so a failure reproduces.
		let seed = 230;
		const random = () =>
		{
			seed = (seed * 1103515245 + 12345) % 2147483648;
			return seed / 2147483648;
		};
		const types = ["FF", "SL", "CH", PITCH_TYPE_NONE];
		const games: { gamePk: number;
			date: string;
			seen: Seen[]; }[] = [];
		for (let d = 0; d < 12; d++)
		{
			const date = addDays("2026-04-01", d);
			for (const [g, [home, away]] of [[147, 111], [200, 300]].entries())
			{
				const gamePk = 100 + d * 2 + g;
				await w.game(date, {
					gamePk,
					home: home!,
					away: away!,
				});
				const seen: Seen[] = [];
				for (const team of [home!, away!])
				{
					for (let p = 0; p < 3; p++)
					{
						const player = team * 10 + p;
						for (const type of types) if (random() < 0.7) seen.push({
							player,
							team,
							type,
							pitches: 1 + Math.floor(random() * 5),
							role: p === 0 ? "pitcher" : "batter",
						});
					}
				}
				games.push({
					gamePk,
					date,
					seen,
				});
			}
		}
		const order = [...games].sort(() => random() - 0.5);
		const today = addDays("2026-04-01", 11);
		let at = noon(today) - DAY;
		for (const game of order.slice(0, 12)) await w.extract(game.gamePk, game.date, game.seen, at += MINUTE);
		await w.write("daily", today, at += MINUTE);
		for (const game of order.slice(12)) await w.extract(game.gamePk, game.date, game.seen, at += MINUTE);
		await w.write("daily", today, at += DAY);
		for (const game of games)
		{
			const expected: Record<number, Record<string, number>> = {};
			for (const player of new Set(game.seen.map((entry) => entry.player)))
			{
				expected[player] = {};
				for (const other of games)
				{
					if (other.date >= game.date) continue;
					for (const entry of other.seen.filter((seen) => seen.player === player))
					{
						const key = `${entry.role ?? "batter"}:${entry.type}`;
						expected[player]![key] = (expected[player]![key] ?? 0) + entry.pitches;
					}
				}
			}
			expect(await w.pitchesOf(game.gamePk), `game ${game.gamePk} on ${game.date}`).toEqual(expected);
		}
	});
});

describe("playerGamePitchTypeFacts on fixture game 823823 (S230 AC 1)", () =>
{
	let game: GameSnapshot;
	let rows: PlayerGamePitchTypeFacts[];

	beforeAll(async () =>
	{
		game = {
			...(await new FixtureMlbStatsClient().fetchGame(823823)).game,
			version: 1,
			lastChangedAt: "2025-09-06T03:00:00.000Z",
		};
		rows = playerGamePitchTypeFacts(game);
	});

	/** A player's rows in a role as `type` → counts, every count written out (zeros left out). */
	function counted(playerId: number, role: PlayerFactsRole): Record<string, Partial<PitchTypeCounts>>
	{
		return Object.fromEntries(rows.filter((row) => row.playerId === playerId && row.role === role).map((row) => [row.pitchType,
			Object.fromEntries(PITCH_TYPE_COUNT_FIELDS.filter((field) => row[field] !== 0).map((field) => [field, row[field]]))]));
	}

	/**
	 * Hand-counted from `fixtures/plays-823823.json` (the fixture client's plays for 823823). Michael Busch's at-bat 2
	 * (CH, SL, CH, CU to 2–2, then "Automatic Strike - Batter Timeout Violation") is a strikeout no pitch decided, so it is
	 * credited to PITCH_TYPE_NONE and is no put-away for the curveball; Alex Bregman's at-bat 20 ends on a hit-by-pitch
	 * four-seamer from 1–2 to 2–2, a real two-strike pitch.
	 */
	it("S230 AC 1: Michael Busch (batter) — his at-bat 2's strikeout is credited to PITCH_TYPE_NONE", () =>
	{
		const busch = counted(683737, "batter");
		expect(busch[PITCH_TYPE_NONE]).toEqual({
			plateAppearances: 1,
			atBats: 1,
			strikeouts: 1,
		});
		// The curveball thrown at 2–1 is no two-strike pitch and no put-away.
		expect(busch.CU).not.toHaveProperty("putAways");
	});

	it("S230 AC 1: three players hand-counted, every count", () =>
	{
		for (const [playerId, role, expected] of HAND_COUNTED) expect(counted(playerId, role), `${playerId} ${role}`).toEqual(expected);
	});

	it("S230 AC 1: for every player and role the sums over pitch types equal playerGameFacts' totals", () =>
	{
		const facts = playerGameFacts(game);
		expect(facts.length).toBeGreaterThan(20);
		for (const row of facts)
		{
			const ofPlayer = rows.filter((candidate) => candidate.playerId === row.playerId && candidate.role === row.role);
			const sum = (field: keyof PitchTypeCounts) => ofPlayer.reduce((total, candidate) => total + candidate[field], 0);
			expect({
				pitches: sum("pitches"),
				swings: sum("swings"),
				whiffs: sum("whiffs"),
				plateAppearances: sum("plateAppearances"),
				strikeouts: sum("strikeouts"),
				walks: sum("walks"),
				battedBalls: sum("battedBalls"),
				hardHitBalls: sum("hardHitBalls"),
			}, `${row.playerId} ${row.role}`).toEqual({
				pitches: row.pitches,
				swings: row.swings,
				whiffs: row.whiffs,
				plateAppearances: row.plateAppearances,
				strikeouts: row.strikeouts,
				walks: row.walks,
				battedBalls: row.battedBalls,
				hardHitBalls: row.hardHitBalls,
			});
		}
	});

	/**
	 * The estimate (AC 5) said 156 rows; the measure is 158: the 156 player, role and pitch-type keys of the pitches
	 * thrown, plus at-bat 2's strikeout credited to PITCH_TYPE_NONE, a row for Busch and one for his pitcher.
	 */
	it("S230 AC 1: 158 rows (22 batters, 10 pitchers, 339 pitches): 156 pitch-type keys and at-bat 2's two PITCH_TYPE_NONE rows", () =>
	{
		expect(rows).toHaveLength(158);
		expect(rows.filter((row) => row.pitchType === PITCH_TYPE_NONE).map((row) => [row.playerId, row.role, row.pitches])).toEqual([[683737, "batter", 0], [687473, "pitcher", 0]]);
		expect(new Set(rows.filter((row) => row.role === "batter").map((row) => row.playerId)).size).toBe(22);
		expect(new Set(rows.filter((row) => row.role === "pitcher").map((row) => row.playerId)).size).toBe(10);
		expect(rows.filter((row) => row.role === "pitcher").reduce((sum, row) => sum + row.pitches, 0)).toBe(339);
	});
});

/** Every count of three players, hand-counted at-bat by at-bat from `fixtures/plays-823823.json` (zeros left out). */
const HAND_COUNTED: [number, PlayerFactsRole, Record<string, Partial<PitchTypeCounts>>][] = [
	// Michael Busch, batter. At-bat 2: CH C, SL B, CH B, CU C to 2–2, then an automatic strike (none). 19: CH C, CU X
	// (89.1). 38: CH B, FF C, FF F (1–2), CH B, FF F, CU F (2–2 each), CH D (103.2, a double). 53: SL E (62.5, a single).
	// 71: SI C, SL X (99.1).
	[683737, "batter", {
		CH: {
			pitches: 6,
			swings: 1,
			battedBalls: 1,
			hardHitBalls: 1,
			twoStrikePitches: 2,
			plateAppearances: 1,
			atBats: 1,
			hits: 1,
			totalBases: 2,
		},
		SL: {
			pitches: 3,
			swings: 2,
			battedBalls: 2,
			hardHitBalls: 1,
			plateAppearances: 2,
			atBats: 2,
			hits: 1,
			totalBases: 1,
		},
		CU: {
			pitches: 3,
			swings: 2,
			battedBalls: 1,
			twoStrikePitches: 1,
			plateAppearances: 1,
			atBats: 1,
		},
		FF: {
			pitches: 3,
			swings: 2,
			twoStrikePitches: 1,
		},
		SI: {
			pitches: 1,
		},
		[PITCH_TYPE_NONE]: {
			plateAppearances: 1,
			atBats: 1,
			strikeouts: 1,
		},
	}],
	// Alex Bregman, batter. 3: ST X (89.9, a double play). 20: FF B, FC F, ST F (1–2), FF F (1–2), FF H (2–2, hit by
	// pitch). 39: SI C, FF B, SI X (54.1). 54: SI B, FC C, FC F (1–2), FF T (1–3, a strikeout put away). 76: FF C, ST B,
	// SI B, SL B, SL C (3–2), FF F (3–2), FF B (4–2, a walk).
	[608324, "batter", {
		ST: {
			pitches: 3,
			swings: 2,
			battedBalls: 1,
			plateAppearances: 1,
			atBats: 1,
		},
		FF: {
			pitches: 8,
			swings: 3,
			whiffs: 1,
			twoStrikePitches: 5,
			putAways: 1,
			plateAppearances: 3,
			atBats: 1,
			strikeouts: 1,
			walks: 1,
		},
		FC: {
			pitches: 3,
			swings: 2,
		},
		SI: {
			pitches: 4,
			swings: 1,
			battedBalls: 1,
			plateAppearances: 1,
			atBats: 1,
		},
		SL: {
			pitches: 2,
		},
	}],
	// Ryan Rolison, pitcher. 68: SI B, SI C, SI B, SI X (77). 72: SL C, ST C (0–2), FF C (0–3, a strikeout put away).
	// 73: SL D (100.7, a double).
	[669020, "pitcher", {
		SI: {
			pitches: 4,
			swings: 1,
			battedBalls: 1,
			plateAppearances: 1,
			atBats: 1,
		},
		SL: {
			pitches: 2,
			swings: 1,
			battedBalls: 1,
			hardHitBalls: 1,
			plateAppearances: 1,
			atBats: 1,
			hits: 1,
			totalBases: 2,
		},
		ST: {
			pitches: 1,
		},
		FF: {
			pitches: 1,
			twoStrikePitches: 1,
			putAways: 1,
			plateAppearances: 1,
			atBats: 1,
			strikeouts: 1,
		},
	}],
];

/** `stores` with every repository call counted (one statement each), for the step's statement counts. */
function counted(stores: PitchTypeStores): PitchTypeStores & { statements: () => number;
	reset: () => void; }
{
	let statements = 0;
	const wrap = <T extends object>(target: T): T => new Proxy(target, {
		get(object, key, receiver)
		{
			const value = Reflect.get(object, key, receiver) as unknown;
			if (typeof value !== "function") return value;
			return (...args: unknown[]) =>
			{
				statements++;
				return (value as (...a: unknown[]) => unknown).apply(object, args);
			};
		},
	});
	return {
		...stores,
		playerFacts: wrap(stores.playerFacts),
		pitchTypes: wrap(stores.pitchTypes),
		statements: () => statements,
		reset: () =>
		{
			statements = 0;
		},
	};
}

/** One run of the step at `at` over `stores`, counting its statements. */
async function step(stores: ReturnType<typeof counted>, at: number): Promise<Awaited<ReturnType<typeof runPitchTypeResults>>>
{
	stores.reset();
	const result = await runPitchTypeResults({
		pitchTypes: stores.pitchTypes,
		playerFacts: stores.playerFacts,
		now: () => new Date(at),
	});
	expect(stores.statements()).toBe(result.statements);
	await yieldToEventLoop();
	return result;
}

describe.each(ADAPTERS)("the pitch-type-results step on %s, on a fake clock through the real gate (S230 AC 4)", (_label, open) =>
{
	/** A world whose 2026 season has game 1 (07-09) extracted at `t` − 1 hour, game 2 listed for 07-10, and a finished sweep pass. */
	async function ready(t: number)
	{
		const stores = counted(await open());
		const w = world(stores);
		await w.game("2026-07-09", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-07-09", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 4,
		}], t - HOUR);
		await w.list("2026-07-10", [{
			gamePk: 2,
			home: 147,
			away: 111,
		}]);
		await w.state(2, "2026-07-10", "S");
		await stores.playerFacts.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION, iso(t - HOUR));
		return {
			stores,
			w,
		};
	}

	it("S230 AC 4 idle: nothing stored, two statements and no write", async () =>
	{
		const stores = counted(await open());
		expect(await step(stores, noon("2026-07-10"))).toEqual({
			season: 2025,
			ran: "none",
			statements: 2,
		});
	});

	it("S230 AC 4: a season never run is due at once; within the day, none; facts changed and a day passed, one daily pass", async () =>
	{
		const t = noon("2026-07-10");
		const { stores, w } = await ready(t);
		const first = await step(stores, t);
		expect(first).toMatchObject({
			season: 2026,
			ran: "daily",
			statements: 3,
			write: {
				written: true,
				rows: 2,
			},
		});
		expect(await stores.pitchTypes.state(2026, "current")).toEqual({
			season: 2026,
			kind: "current",
			watermark: iso(t - HOUR),
			ranAt: iso(t),
			todayWatermark: iso(t - HOUR),
			todayDate: "2026-07-10",
			resumeDate: null,
			writtenAt: iso(t),
		});
		expect((await step(stores, t + HOUR)).ran).toBe("none");
		// Today's own game extracted: no today step, and the pass waits a day.
		await w.state(2, "2026-07-10");
		await w.extract(2, "2026-07-10", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 2,
		}], t + 2 * HOUR);
		expect((await step(stores, t + 3 * HOUR)).ran).toBe("none");
		expect((await step(stores, t + DAY - MINUTE)).ran).toBe("none");
		const next = await step(stores, t + DAY + MINUTE);
		expect(next).toMatchObject({
			ran: "daily",
			statements: 3,
			write: {
				from: "2026-07-10",
			},
		});
		expect((await step(stores, t + DAY + 2 * MINUTE)).ran).toBe("none");
	});

	it("S230 AC 4: a game claimed inside its lease delays the daily pass until the lease ends", async () =>
	{
		const t = noon("2026-07-10");
		const { stores, w } = await ready(t);
		await step(stores, t);
		await w.extract(1, "2026-07-09", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 5,
		}], t + HOUR);
		// A final game of the season due for extraction, claimed by the player-facts step a minute before the next day's run.
		const due = t + DAY;
		await storeFactsGame(stores, contractGame, 9, "2026-07-11", {
			gameType: "R",
		});
		await stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(due)));
		expect((await stores.playerFacts.gameRecord(9))?.claimedAt).toBe(iso(due));
		// Inside the lease the gate holds the daily pass; the today step (game 9's day has no row yet) is tried and its
		// write holds back too, changing nothing.
		const state = await stores.pitchTypes.state(2026, "current");
		for (const at of [due + MINUTE, due + PLAYER_FACTS_CLAIM_LEASE_MS - MINUTE])
		{
			const held = await step(stores, at);
			expect(held.ran).toBe("today");
			expect(held.write?.written).toBe(false);
		}
		expect(await stores.pitchTypes.state(2026, "current")).toEqual(state);
		expect((await step(stores, due + PLAYER_FACTS_CLAIM_LEASE_MS + MINUTE)).ran).toBe("daily");
	});

	it("S230 AC 4: a new day with no rows for its games: one today step; then none", async () =>
	{
		const t = noon("2026-07-10");
		const { stores, w } = await ready(t);
		await step(stores, t);
		await w.list("2026-07-11", [{
			gamePk: 3,
			home: 147,
			away: 111,
		}]);
		await w.state(3, "2026-07-11", "S");
		// 08:00 in New York on 07-11, within a day of the pass.
		const morning = Date.parse("2026-07-11T12:00:00.000Z");
		expect(await step(stores, morning)).toMatchObject({
			ran: "today",
			statements: 3,
			write: {
				from: "2026-07-11",
				rows: 1,
			},
		});
		expect(await w.pitchesOf(3)).toEqual({
			7: {
				"batter:FF": 4,
			},
		});
		expect((await step(stores, morning + MINUTE)).ran).toBe("none");
	});

	it("S230 AC 4: a game the write can't cover (listed with no game_states row) never fires the today step", async () =>
	{
		const t = noon("2026-07-10");
		const { stores, w } = await ready(t);
		await step(stores, t);
		await w.list("2026-07-11", [{
			gamePk: 3,
			home: 147,
			away: 111,
		}]);
		for (let minute = 0; minute < 5; minute++) expect((await step(stores, Date.parse("2026-07-11T12:00:00.000Z") + minute * MINUTE)).ran).toBe("none");
	});

	it("S230 AC 4: Opening Day: until 2027's first final game is extracted the check is false every run; then one pass at once, 2026's totals written and its per-game rows deleted in it, its games before-game until then and full-season after", async () =>
	{
		const t = noon("2026-09-27");
		const stores = counted(await open());
		const w = world(stores);
		await w.game("2026-09-26", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.game("2026-09-27", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-09-26", [{
			player: 7,
			team: 147,
			type: "SL",
			pitches: 3,
		}], t - 2 * HOUR);
		await w.extract(2, "2026-09-27", [{
			player: 7,
			team: 147,
			type: "SL",
			pitches: 4,
		}], t - HOUR);
		await stores.playerFacts.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION, iso(t - HOUR));
		expect((await step(stores, t)).ran).toBe("daily");
		const answer = async (gamePk: number, at: number) => (await readGamePitchTypes(stores.pitchTypes, gamePk, new Date(at)))?.body;
		// Opening Day, 2027-03-26: its games listed and stated, none final.
		await w.list("2027-03-26", [{
			gamePk: 10,
			home: 147,
			away: 111,
		}]);
		await w.state(10, "2027-03-26", "S");
		for (const at of [noon("2027-03-26") - 3 * HOUR, noon("2027-03-26"), noon("2027-03-26") + 3 * HOUR])
		{
			const run = await step(stores, at);
			expect(run).toEqual({
				season: 2026,
				ran: "none",
				statements: 2,
			});
			expect((await stores.pitchTypes.check({
				today: "2027-03-26",
				year: 2027,
				leaseAfter: iso(at),
			})).todayDue).toBe(false);
		}
		expect(await answer(2, noon("2027-03-26"))).toMatchObject({
			kind: "before-game",
			season: 2026,
		});
		expect(await answer(10, noon("2027-03-26"))).toMatchObject({
			kind: "unavailable",
			players: [],
		});
		// The first final game of 2027 extracted: the season turns, and its first pass is due at once.
		await w.state(10, "2027-03-26");
		const extracted = noon("2027-03-26") + 4 * HOUR;
		await w.extract(10, "2027-03-26", [{
			player: 7,
			team: 147,
			type: "SL",
			pitches: 6,
		}], extracted);
		const turned = await step(stores, extracted + MINUTE);
		expect(turned).toMatchObject({
			season: 2027,
			ran: "daily",
			write: {
				written: true,
				rows: 1,
				otherSeasons: 2,
				earlierRows: 1,
			},
		});
		expect(await stores.pitchTypes.state(2026, "earlier")).toMatchObject({
			watermark: iso(t - HOUR),
		});
		expect(await stores.pitchTypes.gameTotals(2)).toBeNull();
		expect(await answer(2, extracted + 2 * MINUTE)).toMatchObject({
			kind: "full-season",
			season: 2026,
			players: [{
				playerId: 7,
				entries: [expect.objectContaining({
					role: "batter",
					pitchType: "SL",
					pitches: 7,
				})],
			}],
		});
		expect(await answer(10, extracted + 2 * MINUTE)).toMatchObject({
			kind: "before-game",
			season: 2027,
			players: [{
				playerId: 7,
				entries: [],
			}],
		});
	});
});

describe.each(ADAPTERS)("the season's edges in New York time on %s (S230 AC 4)", (_label, open) =>
{
	/** A world with a 2025 game and a 2026 game extracted, and a finished sweep pass. */
	async function twoSeasons()
	{
		const stores = counted(await open());
		const w = world(stores);
		await w.game("2025-09-28", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2025-09-28", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 3,
		}], noon("2025-09-28"));
		await w.game("2026-09-27", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		await w.extract(2, "2026-09-27", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 4,
		}], noon("2026-09-27"));
		await stores.playerFacts.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION, iso(noon("2026-09-27")));
		return stores;
	}

	it("S230 AC 4: at 03:00 UTC on 2027-01-01 it is still 2026-12-31 in New York: 2026 is current, 2025 the earlier season, its facts kept and totalled", async () =>
	{
		const stores = await twoSeasons();
		const run = await step(stores, Date.parse("2027-01-01T03:00:00.000Z"));
		expect(run).toMatchObject({
			season: 2026,
			ran: "daily",
			write: {
				earlierRows: 1,
				retired: 0,
			},
		});
		expect(await stores.playerFacts.pitchTypeFactsOf(1)).toHaveLength(1);
		expect(await stores.pitchTypes.state(2025, "earlier")).not.toBeNull();
	});

	it("S230 AC 4: at 06:00 UTC on 2027-01-01 (01:00 in New York) 2026 stays current until 2027's first final game, and 2025, before the year before, is deleted", async () =>
	{
		const stores = await twoSeasons();
		const run = await step(stores, Date.parse("2027-01-01T06:00:00.000Z"));
		expect(run).toMatchObject({
			season: 2026,
			ran: "daily",
			write: {
				earlierRows: 0,
				retired: 1,
			},
		});
		expect(await stores.playerFacts.pitchTypeFactsOf(1)).toEqual([]);
		expect(await stores.playerFacts.pitchTypeFactsOf(2)).toHaveLength(1);
	});
});

describe.each(ADAPTERS)("races on %s (S230 AC 4)", (_label, open) =>
{
	/** A world with two games (04-01 extracted, 04-02 listed) and the season's first pass already run at 04-02 noon. */
	async function base()
	{
		const w = world(await open());
		await w.game("2026-04-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.game("2026-04-02", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-04-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 2,
		}], noon("2026-04-01"));
		return w;
	}

	it("S230 AC 4: a game claimed between the check and the write: the write holds back with its state row unchanged, and the next run writes", async () =>
	{
		const w = await base();
		await w.write("daily", "2026-04-02", noon("2026-04-02"));
		const before = await w.pitchTypes.state(2026, "current");
		await w.extract(1, "2026-04-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 3,
		}], noon("2026-04-02") + HOUR);
		const at = noon("2026-04-03") + MINUTE;
		const read = await w.pitchTypes.check({
			today: "2026-04-03",
			year: 2026,
			leaseAfter: iso(at - PLAYER_FACTS_CLAIM_LEASE_MS),
		});
		await storeFactsGame(w, contractGame, 9, "2026-04-03", {
			gameType: "R",
		});
		await w.playerFacts.claimDueGames(playerFactsDueQuery(new Date(at)));
		const held = await w.write("daily", "2026-04-03", at, {
			watermark: read.newestExtractedAt[2026]!,
		});
		expect(held).toMatchObject({
			written: false,
			rows: 0,
		});
		expect(await w.pitchTypes.state(2026, "current")).toEqual(before);
		const later = at + PLAYER_FACTS_CLAIM_LEASE_MS + MINUTE;
		expect((await w.write("daily", "2026-04-03", later)).written).toBe(true);
	});

	it("S230 AC 4: two first runs for a season racing: one writes, the other changes nothing", async () =>
	{
		const w = await base();
		const write = (at: number): PitchTypeWrite => ({
			kind: "daily",
			season: 2026,
			year: 2026,
			today: "2026-04-02",
			at: iso(at),
			watermark: iso(at),
			leaseAfter: iso(at - PLAYER_FACTS_CLAIM_LEASE_MS),
			read: null,
			earlier: null,
		});
		const results = await Promise.all([w.pitchTypes.write(write(noon("2026-04-02"))), w.pitchTypes.write(write(noon("2026-04-02") + 1000))]);
		expect(results.map((result) => result.written).sort()).toEqual([false, true]);
		const loser = results.find((result) => !result.written)!;
		expect(loser).toMatchObject({
			rows: 0,
			moved: 0,
			otherSeasons: 0,
		});
		const winner = results.indexOf(results.find((result) => result.written)!);
		expect((await w.pitchTypes.state(2026, "current"))?.ranAt).toBe(iso(noon("2026-04-02") + winner * 1000));
	});

	it("S230 AC 4: two write statements built from the same check: the second writes nothing", async () =>
	{
		const w = await base();
		await w.write("daily", "2026-04-02", noon("2026-04-02"));
		const read = await w.pitchTypes.state(2026, "current");
		const at = noon("2026-04-03");
		const write = (kind: "daily" | "today"): PitchTypeWrite => ({
			kind,
			season: 2026,
			year: 2026,
			today: "2026-04-03",
			at: iso(at),
			watermark: iso(at),
			leaseAfter: iso(at - PLAYER_FACTS_CLAIM_LEASE_MS),
			read,
			earlier: null,
		});
		expect((await w.pitchTypes.write(write("daily"))).written).toBe(true);
		expect(await w.pitchTypes.write(write("daily"))).toMatchObject({
			written: false,
			rows: 0,
		});
		expect((await w.pitchTypes.write(write("today"))).written).toBe(false);
	});

	it("S230 AC 4: an upsert from an older watermark after a newer one keeps the newer row", async () =>
	{
		const w = await base();
		const newer = noon("2026-04-02") + HOUR;
		await w.write("daily", "2026-04-02", noon("2026-04-02"), {
			watermark: iso(newer),
		});
		const older = await w.write("today", "2026-04-02", noon("2026-04-02") + 2 * HOUR, {
			watermark: iso(noon("2026-04-02")),
		});
		expect(older).toMatchObject({
			written: true,
			rows: 0,
		});
		expect((await w.pitchTypes.gameTotals(2))?.watermark).toBe(iso(newer));
	});

	it("S230 AC 4: the retention deletes: the daily pass removes the pitch-type facts, totals and state rows of seasons before the year before", async () =>
	{
		const w = world(await open());
		await w.game("2024-09-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2024-09-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 2,
		}], noon("2024-09-01"));
		await w.game("2025-09-01", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		await w.extract(2, "2025-09-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 3,
		}], noon("2025-09-01"));
		// In 2025: 2025 current, 2024's totals as the earlier season.
		const at2025 = noon("2025-09-02");
		await w.write("daily", "2025-09-02", at2025, {
			earlier: {
				season: 2024,
				watermark: iso(noon("2024-09-01")),
				read: null,
			},
		});
		expect(await w.pitchTypes.state(2024, "earlier")).not.toBeNull();
		expect((await w.playerFacts.pitchTypeFactsOf(1)).length).toBe(1);
		// In 2026, with 2025 still current (before 2026's first final game): 2024 is before the year before.
		const at2026 = noon("2026-02-01");
		await w.extract(2, "2025-09-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 4,
		}], at2026 - HOUR);
		const result = await w.write("daily", "2026-02-01", at2026, {
			season: 2025,
		});
		expect(result).toMatchObject({
			written: true,
			retired: 3,
		});
		expect(await w.playerFacts.pitchTypeFactsOf(1)).toEqual([]);
		expect(await w.pitchTypes.state(2024, "earlier")).toBeNull();
		expect(await w.pitchTypes.seasonTotals(2024, 2)).toEqual([{
			playerId: 7,
			entries: [],
		}]);
		expect((await w.playerFacts.pitchTypeFactsOf(2)).length).toBe(1);
	});
});

describe.each(ADAPTERS)("the per-game totals' review cases on %s (S230 AC 3)", (_label, open) =>
{
	it("S230 AC 3: a game dated three days back re-extracted after today's rows leaves the check false; the next daily pass rewrites from its date", async () =>
	{
		const w = world(await open());
		for (const [i, date] of ["2026-05-01", "2026-05-02", "2026-05-03"].entries())
		{
			await w.game(date, {
				gamePk: 1 + i,
				home: 147,
				away: 111,
			});
			await w.extract(1 + i, date, [{
				player: 7,
				team: 147,
				type: "FF",
				pitches: 1,
			}], noon(date));
		}
		await w.list("2026-05-04", [{
			gamePk: 4,
			home: 147,
			away: 111,
		}]);
		await w.state(4, "2026-05-04", "S");
		const early = Date.parse("2026-05-04T04:30:00.000Z");
		await w.write("daily", "2026-05-04", early);
		const check = async () => (await w.pitchTypes.check({
			today: "2026-05-04",
			year: 2026,
			leaseAfter: iso(early),
		})).todayDue;
		expect(await check()).toBe(false);
		// 05-01's game re-extracted with a change (a re-check, a Savant re-store): not yesterday's, so no today step.
		await w.extract(1, "2026-05-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 3,
		}], early + 30 * MINUTE);
		expect(await check()).toBe(false);
		const result = await w.write("daily", "2026-05-04", early + HOUR);
		expect(result).toMatchObject({
			from: "2026-05-01",
			to: "2026-05-04",
			complete: true,
		});
		expect(await w.pitchesOf(4)).toEqual({
			7: {
				"batter:FF": 3 + 1 + 1,
			},
		});
	});

	it("S230 AC 3: an untyped listing beside an R game counts as regular season, one on a day with no R game doesn't, and a game or team id outside Postgres's integer range is no id", async () =>
	{
		const w = world(await open());
		const listing = (gamePk: unknown, gameType?: string, home: unknown = 147) => ({
			gamePk,
			gameDate: "2026-06-01T23:05:00Z",
			officialDate: "2026-06-01",
			...gameType === undefined ? {} : {
				gameType,
			},
			teams: {
				home: {
					id: home,
				},
				away: {
					id: 111,
				},
			},
			venue: null,
		});
		await w.schedules.upsert({
			date: "2026-06-01",
			fetchedAt: "2026-01-01T00:00:00.000Z",
			windowMode: "cache",
			version: 1,
			lastChangedAt: "2026-01-01T00:00:00.000Z",
			games: [listing(1, "R"), listing(2), listing(1.5, "R"), listing(3000000000, "R"), listing(3, "R", 4294967296)],
		} as never);
		await w.schedules.upsert({
			date: "2026-06-02",
			fetchedAt: "2026-01-01T00:00:00.000Z",
			windowMode: "cache",
			version: 1,
			lastChangedAt: "2026-01-01T00:00:00.000Z",
			games: [{
				...listing(4),
				officialDate: "2026-06-02",
			}],
		} as never);
		await w.state(1, "2026-06-01");
		await w.state(2, "2026-06-01");
		await w.state(3, "2026-06-01");
		await w.state(4, "2026-06-02");
		await w.extract(1, "2026-06-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 1,
		}], noon("2026-06-01"));
		expect(await w.pitchTypes.check({
			today: "2026-06-01",
			year: 2026,
			leaseAfter: iso(noon("2026-06-01")),
		})).toMatchObject({
			newestFactsSeason: 2026,
		});
		await w.write("daily", "2026-06-02", noon("2026-06-02"));
		// Game 2 untyped beside game 1's R: kept; game 3's out-of-range home team is no team, so only the away side's players.
		expect((await w.pitchTypes.gameTotals(1))?.officialDate).toBe("2026-06-01");
		expect((await w.pitchTypes.gameTotals(2))?.officialDate).toBe("2026-06-01");
		expect(await w.pitchTypes.gameTotals(3)).toMatchObject({
			officialDate: "2026-06-01",
			players: [],
		});
		// Game 4 untyped on a day with no R game: not regular season, no row.
		expect(await w.pitchTypes.gameTotals(4)).toBeNull();
	});

	it("S230 AC 3: a game whose facts are filed under another season counts as not extracted for this one: its players are the stints', its own facts never taken out", async () =>
	{
		const w = world(await open());
		await w.game("2026-04-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-04-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 2,
		}], noon("2026-04-01"));
		await w.game("2026-04-02", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		// Game 2's facts filed under 2025's last day (season 2025), though it is listed and stated on 2026-04-02.
		await w.extract(2, "2025-12-31", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 5,
		}], noon("2026-04-02"));
		await w.write("daily", "2026-04-03", noon("2026-04-03"));
		expect(await w.pitchesOf(2)).toEqual({
			7: {
				"batter:FF": 2,
			},
		});
	});

	it("S230 AC 3: a game never extracted holds the players whose latest facts dated on or before its date are for its teams, not those who joined later", async () =>
	{
		const w = world(await open());
		await w.game("2026-07-01", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-07-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 2,
		}, {
			player: 8,
			team: 120,
			type: "SL",
			pitches: 1,
		}], noon("2026-07-01"));
		// 07-03's game is final but its facts never came (a failed extraction).
		await w.game("2026-07-03", {
			gamePk: 2,
			home: 147,
			away: 111,
		});
		// Player 7 moves to team 120 on 07-05; player 8 to team 147.
		await w.game("2026-07-05", {
			gamePk: 3,
			home: 120,
			away: 121,
		});
		await w.extract(3, "2026-07-05", [{
			player: 7,
			team: 120,
			type: "FF",
			pitches: 1,
		}], noon("2026-07-05"));
		await w.game("2026-07-05", {
			gamePk: 4,
			home: 147,
			away: 121,
		});
		await w.extract(4, "2026-07-05", [{
			player: 8,
			team: 147,
			type: "SL",
			pitches: 1,
		}], noon("2026-07-05"));
		await w.write("daily", "2026-07-06", noon("2026-07-06"));
		expect(await w.pitchesOf(2)).toEqual({
			7: {
				"batter:FF": 2,
			},
		});
	});
});

describe("the in-memory double's retention batch (S230 AC 4)", () =>
{
	it("S230 AC 4: takes at most its limit of rows, part of a game's when the limit falls inside it, the rest on the next call", async () =>
	{
		const stores = memoryStores();
		const w = world(stores);
		for (const gamePk of [1, 2]) await w.extract(gamePk, "2024-07-01", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 1,
		}, {
			player: 7,
			team: 147,
			type: "SL",
			pitches: 1,
		}], noon("2024-07-01"));
		const playerFacts = stores.playerFacts as InMemoryPlayerFactsRepository;
		expect(playerFacts.retirePitchTypeFacts(2025, 3)).toBe(3);
		const left = [...(await playerFacts.pitchTypeFactsOf(1)), ...(await playerFacts.pitchTypeFactsOf(2))];
		expect(left).toHaveLength(1);
		expect(playerFacts.retirePitchTypeFacts(2025, 3)).toBe(1);
		expect([...(await playerFacts.pitchTypeFactsOf(1)), ...(await playerFacts.pitchTypeFactsOf(2))]).toEqual([]);
	});
});

describe.each(ADAPTERS)("a pass of many dates on %s (S230 AC 4)", (_label, open) =>
{
	/** One game a day from `first` through `last`, player 7 (team 147) seeing one four-seamer each, extracted at `at`; then a finished sweep pass. */
	async function days(w: ReturnType<typeof world>, first: string, last: string, at: number): Promise<Map<string, number>>
	{
		const games = new Map<string, number>();
		for (let date = first, i = 0; date <= last; date = addDays(date, 1), i++)
		{
			games.set(date, 1000 + i);
			await w.game(date, {
				gamePk: 1000 + i,
				home: 147,
				away: 111,
			});
			await w.extract(1000 + i, date, [{
				player: 7,
				team: 147,
				type: "FF",
				pitches: 1,
			}], at);
		}
		await w.playerFacts.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION, iso(at));
		return games;
	}

	/** Runs the step a minute apart from `at` until a run completes its pass; each run's dates. */
	async function toEnd(stores: ReturnType<typeof counted>, at: number, most: number): Promise<{ spans: [string, string][];
		at: number; }>
	{
		const spans: [string, string][] = [];
		for (let run = 0; ; run++, at += MINUTE)
		{
			expect(run, "a pass ends within its runs").toBeLessThan(most);
			const result = await step(stores, at);
			expect(result.ran, `run ${run + 1}`).toBe("daily");
			spans.push([result.write!.from!, result.write!.to!]);
			if (result.write!.complete) return {
				spans,
				at,
			};
		}
	}

	it("S230 AC 4: a span longer than PITCH_TYPE_PASS_MAX_DATES dates is written over several runs through the cron step, a game dated before the resume date re-extracted mid-pass is rewritten again, and the today step waits for the pass's end", async () =>
	{
		expect(PITCH_TYPE_PASS_MAX_DATES).toBe(30);
		const stores = counted(await open());
		const w = world(stores);
		const t = noon("2026-07-15");
		const games = await days(w, "2026-05-01", "2026-07-14", t - DAY);
		await w.list("2026-07-15", [{
			gamePk: 2000,
			home: 147,
			away: 111,
		}]);
		await w.state(2000, "2026-07-15", "S");
		const spans: [string, string][] = [];
		for (const [i, at] of [t, t + MINUTE].entries())
		{
			const result = await step(stores, at);
			expect(result.ran).toBe("daily");
			expect(result.write!.complete).toBe(false);
			spans.push([result.write!.from!, result.write!.to!]);
			// The season's first run sets ranAt; a later unfinished one keeps it.
			expect(await stores.pitchTypes.state(2026, "current")).toMatchObject({
				ranAt: iso(t),
				writtenAt: iso(at),
				resumeDate: i === 0 ? "2026-05-31" : "2026-06-30",
			});
		}
		// 05-10's game re-extracted with a change, mid-pass: the next run starts again from it.
		await w.extract(games.get("2026-05-10")!, "2026-05-10", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 3,
		}], t + 2 * MINUTE);
		const rest = await toEnd(stores, t + 3 * MINUTE, 4);
		expect([...spans, ...rest.spans]).toEqual([["2026-05-01", "2026-05-30"], ["2026-05-31", "2026-06-29"], ["2026-05-10", "2026-06-08"], ["2026-06-09", "2026-07-08"],
			["2026-07-09", "2026-07-15"]]);
		expect(await stores.pitchTypes.state(2026, "current")).toMatchObject({
			ranAt: iso(rest.at),
			resumeDate: null,
			todayDate: "2026-07-15",
		});
		// Every row as a from-scratch count: each earlier game one pitch, 05-10's three.
		for (const [date, gamePk] of [...games, ["2026-07-15", 2000] as const])
		{
			const before = [...games.keys()].filter((d) => d < date).length + (date > "2026-05-10" ? 2 : 0);
			expect(await w.pitchesOf(gamePk), date).toEqual({
				7: before === 0 ? {} : {
					"batter:FF": before,
				},
			});
		}
		expect((await step(stores, rest.at + MINUTE)).ran).toBe("none");
	});

	it("S230 AC 4: a season that is over, re-extracted in January, completes at its last day within its runs, then idles", async () =>
	{
		const stores = counted(await open());
		const w = world(stores);
		const games = await days(w, "2026-09-01", "2026-09-30", noon("2026-09-30"));
		await toEnd(stores, noon("2026-10-01"), 3);
		// A re-store in January changes 09-20's game; 2026 is still the served season (2027 has no facts).
		await w.extract(games.get("2026-09-20")!, "2026-09-20", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 2,
		}], noon("2027-01-15") - HOUR);
		const january = await toEnd(stores, noon("2027-01-15"), Math.ceil(103 / PITCH_TYPE_PASS_MAX_DATES));
		expect(january.spans).toEqual([["2026-09-20", "2026-10-19"], ["2026-10-20", "2026-11-18"], ["2026-11-19", "2026-12-18"], ["2026-12-19", "2026-12-31"]]);
		expect((await stores.pitchTypes.state(2026, "current"))?.resumeDate).toBeNull();
		expect((await step(stores, january.at + MINUTE)).ran).toBe("none");
		expect((await step(stores, january.at + HOUR)).ran).toBe("none");
	});

	it("S230 AC 4: two unfinished daily runs built from one read: the second writes nothing, the state row as the first left it", async () =>
	{
		const stores = counted(await open());
		const w = world(stores);
		const t = noon("2026-07-15");
		await days(w, "2026-05-01", "2026-07-14", t - DAY);
		expect((await step(stores, t)).write?.complete).toBe(false);
		const read = await stores.pitchTypes.state(2026, "current");
		const run = (at: number) => stores.pitchTypes.write({
			kind: "daily",
			season: 2026,
			year: 2026,
			today: "2026-07-15",
			at: iso(at),
			watermark: iso(t - DAY),
			leaseAfter: iso(at - PLAYER_FACTS_CLAIM_LEASE_MS),
			read,
			earlier: null,
		});
		const first = await run(t + MINUTE);
		expect(first).toMatchObject({
			written: true,
			complete: false,
			from: "2026-05-31",
		});
		const after = await stores.pitchTypes.state(2026, "current");
		expect(await run(t + MINUTE)).toMatchObject({
			written: false,
			rows: 0,
		});
		expect(await stores.pitchTypes.state(2026, "current")).toEqual(after);
	});

	it("S230 AC 4: two today steps built from one read when only today's listing changed: the second writes nothing", async () =>
	{
		const stores = counted(await open());
		const w = world(stores);
		const t = noon("2026-07-10");
		await days(w, "2026-07-08", "2026-07-09", t - HOUR);
		await w.list("2026-07-10", [{
			gamePk: 50,
			home: 147,
			away: 111,
		}]);
		await w.state(50, "2026-07-10", "S");
		expect((await step(stores, t)).ran).toBe("daily");
		// A second game listed today: today's rows are due, the stored today watermark and date already the new ones.
		await w.list("2026-07-10", [{
			gamePk: 50,
			home: 147,
			away: 111,
		}, {
			gamePk: 51,
			home: 147,
			away: 111,
		}]);
		await w.state(51, "2026-07-10", "S");
		const read = await stores.pitchTypes.state(2026, "current");
		const today = (at: number) => stores.pitchTypes.write({
			kind: "today",
			season: 2026,
			year: 2026,
			today: "2026-07-10",
			at: iso(at),
			watermark: read!.todayWatermark!,
			leaseAfter: iso(at - PLAYER_FACTS_CLAIM_LEASE_MS),
			read,
			earlier: null,
		});
		expect(await today(t + MINUTE)).toMatchObject({
			written: true,
			rows: 2,
		});
		expect(await today(t + MINUTE)).toMatchObject({
			written: false,
			rows: 0,
		});
	});
});

describe.each(ADAPTERS)("the extractor version's raise on %s (S230 AC 2)", (_label, open) =>
{
	it("S230 AC 2: a game extracted before the raise gets its pitch-type rows on the new pass, and the daily pass waits for it", async () =>
	{
		const stores = counted(await open());
		const t = noon("2026-07-10");
		const game = await storeFactsGame(stores, contractGame, 501, "2026-07-01", {
			gameType: "R",
		});
		// As the step stored it at extractor version 1, before S230: facts, no results by pitch type, a finished pass.
		await stores.playerFacts.replaceGameFacts({
			gamePk: 501,
			season: 2026,
			officialDate: "2026-07-01",
			gameType: "R",
			homeTeamId: game.teams.home.id,
			awayTeamId: game.teams.away.id,
			statusCode: "F",
			version: game.version,
			extractorVersion: 1,
			at: iso(t - DAY),
			facts: playerGameFacts(game),
			pitchTypeFacts: [],
			rest: false,
		});
		await stores.playerFacts.finishPass(1, iso(t - DAY));
		// Any version past 1 (S230 raised it to 2, S237 to 3): the game was stored before the raise either way.
		expect(PLAYER_FACTS_EXTRACTOR_VERSION).toBeGreaterThanOrEqual(2);
		expect(await stores.playerFacts.pitchTypeFactsOf(501)).toEqual([]);
		// The season's state row from a pass before the raise, and a game listed today with no row: the today step's check
		// is due through the whole new pass, so only the sweep's guard holds it back (S230 review, T4).
		const w = world(stores);
		await w.list("2026-07-10", [{
			gamePk: 502,
			home: game.teams.home.id,
			away: game.teams.away.id,
		}]);
		await w.state(502, "2026-07-10", "S");
		expect((await stores.pitchTypes.write({
			kind: "daily",
			season: 2026,
			year: 2026,
			today: "2026-07-09",
			at: iso(t - 2 * DAY),
			watermark: iso(t - DAY),
			leaseAfter: iso(t - 2 * DAY),
			read: null,
			earlier: null,
		})).written).toBe(true);
		expect((await stores.pitchTypes.check({
			today: "2026-07-10",
			year: 2026,
			leaseAfter: iso(t),
		})).todayDue).toBe(true);
		let at = t;
		let extracted = false;
		for (let i = 0; i < 900; i++, at += MINUTE)
		{
			await extractDuePlayerFacts({
				playerFacts: stores.playerFacts,
				games: stores.games,
				now: () => new Date(at),
			});
			const sweep = await stores.playerFacts.sweep();
			if ((await stores.playerFacts.pitchTypeFactsOf(501)).length > 0) extracted = true;
			if (sweep?.passExtractorVersion === PLAYER_FACTS_EXTRACTOR_VERSION && sweep.passesFinished >= 1) break;
			// Until the new pass ends, the gate holds the daily pass back.
			expect((await step(stores, at + 1000)).ran, `run at ${iso(at)}`).toBe("none");
		}
		expect(extracted).toBe(true);
		expect(await stores.playerFacts.pitchTypeFactsOf(501)).toHaveLength(playerGamePitchTypeFacts(game).length);
		expect((await stores.playerFacts.gameRecord(501))?.extractorVersion).toBe(PLAYER_FACTS_EXTRACTOR_VERSION);
		expect((await step(stores, at + MINUTE)).ran).toBe("daily");
	});
});

describe("cost, counted against the estimate (S230 AC 5)", () =>
{
	/** Rows each plan node read from `tables` (its rows out plus those its filters removed, times its loops), summed: S233 AC 6's count. */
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

	async function explain(statement: ReturnType<typeof sql>): Promise<Record<string, unknown>>
	{
		const result = await run(sql`EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) ${statement}`) as unknown as { rows: Record<string, unknown>[] };
		const cell = Object.values(result.rows[0]!)[0];
		return ((typeof cell === "string" ? JSON.parse(cell) : cell) as { Plan: Record<string, unknown> }[])[0]!.Plan;
	}

	async function count(query: string): Promise<number>
	{
		const result = await run(sql.raw(query)) as unknown as { rows: { n: number }[] };
		return Number(result.rows[0]!.n);
	}

	/** A `player_game_facts` row's 23 counts and sums after its team: one plate appearance and 10 pitches, the rest zero (no launch speed). */
	const FACTS_ROW_COUNTS = "1, 0, 0, 0, 0, NULL, 0, 10, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0";

	/** Every table the statements read. */
	const READ_TABLES = ["player_game_pitch_type_facts", "player_facts_games", "player_game_facts", "player_facts_sweep", "schedule_days", "game_states",
		"game_pitch_type_totals", "player_pitch_type_results", "player_pitch_type_aggregations"];

	const NOW = new Date(noon("2026-09-30"));
	const TODAY = "2026-09-30";
	const YESTERDAY = "2026-09-29";
	/** The state row's watermark: before yesterday's games were extracted. */
	const WATERMARK = iso(noon(YESTERDAY) - HOUR);
	const PLAYERS_PER_GAME = 4;
	const TYPES_PER_PLAYER = 6;
	/**
	 * The timeout of each test here that builds a {@link generated} database of 180 or 360 dates (#874). Alone each takes
	 * 3 to 7 s, but the Deploy job's full run (every unit's tests at once, with coverage) timed the daily pass's test out
	 * at `functions`' 20 s default, and with the cores held busy (as that run holds them) these tests measured up to 17 s:
	 * this is over three times that, so a slow runner isn't read as a failure. Nothing here asserts on time. Since #891 a
	 * test builds one only when the tables don't already hold it: they took 0.7 to 2 s each alone, and 0.8 to 2.3 s in
	 * the functions unit's full parallel run.
	 */
	const GENERATED_TEST_TIMEOUT_MS = 60_000;

	/**
	 * A generated database of `dates` dates up to today, built as S233 AC 6's (13 and 14 games a date alternately, 2,430
	 * games over 180 dates), each game listed on its schedule day with two teams and its state row final, every game
	 * before yesterday extracted long ago and yesterday's just now (today's listed, not yet final): per game, two players
	 * a side with S233's facts row and 6 pitch types each; each game before yesterday with a per-game row; the current
	 * season's state row at a watermark before yesterday's extractions; a finished sweep; then `ANALYZE`.
	 */
	async function generated(dates: number): Promise<void>
	{
		await run(sql.raw(`TRUNCATE ${TABLES}`));
		// Each pitch-type row's 13 counts: one pitch and one plate appearance, the rest zero, inserted as they stay (#891).
		const counts = "1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0";
		await run(sql.raw("CREATE TEMP TABLE IF NOT EXISTS gen_games (game_pk integer, day text, home integer, away integer, i integer)"));
		await run(sql.raw("TRUNCATE gen_games"));
		await run(sql.raw(`INSERT INTO gen_games
			SELECT i * 100 + j, to_char('${TODAY}'::date - i, 'YYYY-MM-DD'), 2 * j, 2 * j + 1, i FROM generate_series(0, ${dates - 1}) i, generate_series(1, 13 + (i % 2)) j`));
		await run(sql.raw(`INSERT INTO schedule_days (date, version, served_base, document)
			SELECT day, 1, 0, jsonb_build_object('date', day, 'games', jsonb_agg(jsonb_build_object('gamePk', game_pk, 'gameType', 'R',
				'teams', jsonb_build_object('home', jsonb_build_object('id', home), 'away', jsonb_build_object('id', away)))))
			FROM gen_games GROUP BY day`));
		await run(sql.raw(`INSERT INTO game_states (game_pk, version, source, official_date, document)
			SELECT game_pk, 1, 'schedule', day, jsonb_build_object('status', jsonb_build_object('codedGameState', CASE WHEN i = 0 THEN 'S' ELSE 'F' END)) FROM gen_games`));
		await run(sql.raw(`INSERT INTO player_facts_games (game_pk, season, official_date, game_type, status_code, extracted_version, extractor_version, extracted_at)
			SELECT game_pk, substr(day, 1, 4)::integer, day, 'R', 'F', 1, ${PLAYER_FACTS_EXTRACTOR_VERSION},
				CASE WHEN i = 1 THEN '${iso(noon(YESTERDAY) + 8 * HOUR)}' ELSE to_char(('${TODAY}'::date - i)::timestamp + interval '20 hours', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"') END
			FROM gen_games WHERE i > 0`));
		// The season before, as production always keeps it: one extracted game of 2025's, so both sizes hold two seasons.
		await run(sql.raw(`INSERT INTO player_facts_games (game_pk, season, official_date, game_type, status_code, extracted_version, extractor_version, extracted_at)
			VALUES (1, 2025, '2025-09-28', 'R', 'F', 1, ${PLAYER_FACTS_EXTRACTOR_VERSION}, '2025-09-29T03:00:00.000Z') ON CONFLICT DO NOTHING`));
		await run(sql.raw(`INSERT INTO player_game_facts
			SELECT substr(g.day, 1, 4)::integer, g.game_pk, t.team * 1000 + k, 'batter', t.team, ${FACTS_ROW_COUNTS}
			FROM gen_games g, LATERAL (VALUES (g.home), (g.away)) t(team), generate_series(0, ${PLAYERS_PER_GAME / 2 - 1}) k WHERE g.i > 0`));
		await run(sql.raw(`INSERT INTO player_game_pitch_type_facts
			SELECT substr(g.day, 1, 4)::integer, g.game_pk, t.team * 1000 + k, 'batter', 'T' || p, ${counts}
			FROM gen_games g, LATERAL (VALUES (g.home), (g.away)) t(team), generate_series(0, ${PLAYERS_PER_GAME / 2 - 1}) k, generate_series(1, ${TYPES_PER_PLAYER}) p WHERE g.i > 0`));
		await run(sql.raw(`INSERT INTO game_pitch_type_totals (game_pk, season, official_date, watermark, computed_at, totals)
			SELECT game_pk, substr(day, 1, 4)::integer, day, '${WATERMARK}', '${WATERMARK}', '{}'::jsonb FROM gen_games WHERE i > 1`));
		await run(sql.raw(`INSERT INTO player_pitch_type_aggregations (season, kind, watermark, ran_at, today_watermark, today_date, written_at)
			VALUES (2026, 'current', '${WATERMARK}', '${iso(noon(YESTERDAY) - HOUR)}', '${WATERMARK}', '${YESTERDAY}', '${iso(noon(YESTERDAY) - HOUR)}')`));
		await run(sql`INSERT INTO player_facts_sweep (id, sweep_date, pass_extractor_version, passes_finished, pass_started_at, rest_until)
			VALUES (1, NULL, ${PLAYER_FACTS_EXTRACTOR_VERSION}, 1, ${NOW.toISOString()}, NULL)`);
		expect(await count("SELECT count(*)::integer AS n FROM gen_games")).toBe(Math.floor(dates / 2) * 27);
		await run(sql`ANALYZE`);
	}

	const query = {
		today: TODAY,
		year: 2026,
		leaseAfter: iso(NOW.getTime() - PLAYER_FACTS_CLAIM_LEASE_MS),
	};

	/** The daily pass or the today step as the step would build it now, from the state row as stored. */
	async function writeAt(kind: "daily" | "today", at: number): Promise<PitchTypeWrite>
	{
		return {
			kind,
			season: 2026,
			year: 2026,
			today: TODAY,
			at: iso(at),
			watermark: iso(noon(YESTERDAY) + 8 * HOUR),
			leaseAfter: iso(at - PLAYER_FACTS_CLAIM_LEASE_MS),
			read: await new PostgresPitchTypeResultsRepository(pg).state(2026, "current"),
			earlier: null,
		};
	}

	/**
	 * The tests that read a {@link generated} database of 180 or 360 dates. Each size is built only when the tables don't
	 * already hold it, and each test's changes are rolled back, so the next test reads the same database (#891: rebuilt
	 * for each test, they were the file's slowest part). Every test passes in any order (run shuffled); the order below, and the
	 * cross-size tests taking the built size first ({@link bothSizes}), only keep the builds to four rather than seven.
	 */
	describe("on a generated database kept between tests (#891)", () =>
	{
		/** The size the tables hold, as {@link generated} built it (any test's changes rolled back), or null. */
		let built: number | null = null;
		/** Whether a test's transaction is open, to roll back before the next build or after the test. */
		let open = false;

		/** Rolls back the open test transaction, if any. */
		async function rollBack(): Promise<void>
		{
			if (!open) return;
			open = false;
			await run(sql`ROLLBACK`);
		}

		/**
		 * The generated database of `dates` dates, built unless the tables hold it already, then a transaction opened that
		 * the next call or the test's end rolls back. The build itself runs outside any transaction, so it stays for the
		 * next test.
		 */
		async function onGenerated(dates: number): Promise<void>
		{
			await rollBack();
			if (built !== dates)
			{
				built = null;
				await generated(dates);
				built = dates;
			}
			await run(sql`BEGIN`);
			open = true;
		}

		/** Both sizes, the one the tables hold first, so a test over both builds at most one. */
		function bothSizes(): number[]
		{
			return built === 360 ? [360, 180] : [180, 360];
		}

		// Anything else in the file may have changed the tables since this block last ran.
		beforeAll(() =>
		{
			built = null;
		});
		afterEach(rollBack);

		it("S230 AC 5: the check reads the same rows at 2,430 and 4,860 games, through the season indexes, within PITCH_TYPE_CHECK_MAX_ROWS_READ", async () =>
		{
			expect(PITCH_TYPE_CHECK_MAX_ROWS_READ).toBe(4 + 2 + 1 + 2 + 1 + 2 * 2 * 20);
			expect(PITCH_TYPE_CHECK_MAX_ROWS_READ).toBe(90);
			const reads: number[] = [];
			for (const dates of bothSizes())
			{
				await onGenerated(dates);
				const started = performance.now();
				const plan = await explain(pitchTypeCheckStatement(query));
				const ms = performance.now() - started;
				expect(indexes(plan)).toEqual(expect.arrayContaining(["player_game_pitch_type_facts_season", "player_facts_games_season_extracted", "game_pitch_type_totals_season_date"]));
				const read = rowsRead(plan, READ_TABLES);
				console.info(`S230 AC 5: the check over ${dates} dates (${Math.floor(dates / 2) * 27} games): ${read} rows read, ${ms.toFixed(1)} ms`);
				reads.push(read);
			}
			expect(reads[0]).toBe(reads[1]);
			expect(reads[0]).toBeLessThanOrEqual(PITCH_TYPE_CHECK_MAX_ROWS_READ);
			expect(reads[0]).toBeGreaterThan(0);
		}, GENERATED_TEST_TIMEOUT_MS);

		// One test per size (2,430 and 4,860 games), so each reads one generated database rather than two: together they took
		// about 9 s alone, 14 s in the functions unit's run, and over 20 s in the Deploy job's full parallel run, which timed
		// them out (#874). The larger first, which the test before left built (#891).
		for (const dates of [360, 180])
		{
			it(`S230 AC 5: an ordinary day's daily pass and a today step, at ${(Math.floor(dates / 2) * 27).toLocaleString("en-US")} games: rows written within the dates covered, rows read within PITCH_TYPE_PASS_MAX_ROWS_READ`, async () =>
			{
				await onGenerated(dates);
				const factRows = await count("SELECT count(*)::integer AS n FROM player_game_pitch_type_facts WHERE season = 2026");
				const otherRows = await count("SELECT count(*)::integer AS n FROM game_pitch_type_totals WHERE season <> 2026");
				const covered = (await count(`SELECT count(*)::integer AS n FROM gen_games WHERE day >= '${YESTERDAY}'`)) + 2 + 1;
				const kept = await count(`SELECT count(*)::integer AS n FROM gen_games WHERE day >= '${YESTERDAY}'`);
				const at = noon(TODAY);
				const started = performance.now();
				const plan = await explain(pitchTypeWriteStatement(await writeAt("daily", at)));
				const ms = performance.now() - started;
				const written = await count(`SELECT count(*)::integer AS n FROM game_pitch_type_totals WHERE computed_at = '${iso(at)}'`);
				const read = rowsRead(plan, READ_TABLES);
				const ceiling = PITCH_TYPE_PASS_MAX_ROWS_READ({
					factRows,
					written,
					deleted: otherRows,
					coveredRows: covered,
				});
				console.info(`S230 AC 5: the daily pass over ${dates} dates: ${written} rows written (from ${YESTERDAY}), ${otherRows} other seasons' rows deleted, ${read} rows read of ${ceiling} allowed (${factRows} fact rows), ${ms.toFixed(1)} ms`);
				expect(written).toBe(kept);
				expect(await count("SELECT count(*)::integer AS n FROM game_pitch_type_totals WHERE season <> 2026")).toBe(0);
				expect(read).toBeLessThanOrEqual(ceiling);
				// The today step, from the state row the pass left: today's games only.
				const todays = await count(`SELECT count(*)::integer AS n FROM gen_games WHERE day = '${TODAY}'`);
				const later = at + HOUR;
				const todayPlan = await explain(pitchTypeWriteStatement({
					...await writeAt("today", later),
					watermark: iso(at),
				}));
				// Rows it wrote: each moves its watermark to the step's, though equal numbers keep their computedAt.
				const todayWritten = await count(`SELECT count(*)::integer AS n FROM game_pitch_type_totals WHERE watermark = '${iso(at)}'`);
				const todayRead = rowsRead(todayPlan, READ_TABLES);
				const todayCeiling = PITCH_TYPE_PASS_MAX_ROWS_READ({
					factRows,
					written: todayWritten,
					deleted: 0,
					coveredRows: todays + 1 + 1,
				});
				console.info(`S230 AC 5: the today step over ${dates} dates: ${todayWritten} rows written, ${todayRead} rows read of ${todayCeiling} allowed`);
				expect(todayWritten).toBe(todays);
				expect(todayRead).toBeLessThanOrEqual(todayCeiling);
			}, GENERATED_TEST_TIMEOUT_MS);
		}

		it("S230 AC 5: a season's first daily pass at 2,430 games writes every kept game's row, PITCH_TYPE_PASS_MAX_DATES dates a run, each run's rows read within PITCH_TYPE_PASS_MAX_ROWS_READ", async () =>
		{
			await onGenerated(180);
			await run(sql.raw("TRUNCATE player_pitch_type_aggregations, game_pitch_type_totals"));
			const factRows = await count("SELECT count(*)::integer AS n FROM player_game_pitch_type_facts WHERE season = 2026");
			const games = await count("SELECT count(*)::integer AS n FROM gen_games");
			const at = noon(TODAY);
			let runs = 0;
			let written = 0;
			for (let complete = false; !complete; runs++)
			{
				expect(runs).toBeLessThan(Math.ceil(180 / PITCH_TYPE_PASS_MAX_DATES) + 1);
				const write = {
					...await writeAt("daily", at + runs * MINUTE),
					read: runs === 0 ? null : await new PostgresPitchTypeResultsRepository(pg).state(2026, "current"),
				};
				const started = performance.now();
				const plan = await explain(pitchTypeWriteStatement(write));
				const ms = performance.now() - started;
				const state = await new PostgresPitchTypeResultsRepository(pg).state(2026, "current");
				complete = state?.resumeDate === null;
				const runWritten = await count(`SELECT count(*)::integer AS n FROM game_pitch_type_totals WHERE computed_at = '${iso(at + runs * MINUTE)}'`);
				const dates = await count(`SELECT count(DISTINCT official_date)::integer AS n FROM game_pitch_type_totals WHERE computed_at = '${iso(at + runs * MINUTE)}'`);
				const read = rowsRead(plan, READ_TABLES);
				// What it covers: each written game's schedule-day listing and state row read, its dates' schedule days, and the state row.
				const ceiling = PITCH_TYPE_PASS_MAX_ROWS_READ({
					factRows,
					written: runWritten,
					deleted: 0,
					coveredRows: runWritten + dates + 1,
				});
				console.info(`S230 AC 5: a first daily pass, run ${runs + 1}: ${runWritten} rows over ${dates} dates written, ${read} rows read of ${ceiling} allowed, ${ms.toFixed(1)} ms`);
				expect(dates).toBeLessThanOrEqual(PITCH_TYPE_PASS_MAX_DATES);
				expect(read).toBeLessThanOrEqual(ceiling);
				written += runWritten;
			}
			const bytes = await count("SELECT pg_total_relation_size('game_pitch_type_totals')::integer AS n");
			console.info(`S230 AC 5: a first daily pass over 180 dates: ${written} rows written in ${runs} runs; game_pitch_type_totals ${bytes} bytes`);
			expect(runs).toBe(Math.ceil(180 / PITCH_TYPE_PASS_MAX_DATES));
			expect(written).toBe(games);
		}, GENERATED_TEST_TIMEOUT_MS);

		it("S230 AC 5: the check with today's and yesterday's rows present and 120 older games re-extracted after the today watermark reads yesterday's games by key, within PITCH_TYPE_CHECK_MAX_ROWS_READ at both sizes", async () =>
		{
			const reads: number[] = [];
			for (const dates of bothSizes())
			{
				await onGenerated(dates);
				// Today's and yesterday's rows present (conditions 1 and 2 false), yesterday's games extracted before the today
				// watermark, and 120 older games (dates 2 to 10 back) re-extracted after it: condition 3 is evaluated in full.
				await run(sql.raw(`INSERT INTO game_pitch_type_totals (game_pk, season, official_date, watermark, computed_at, totals)
					SELECT game_pk, 2026, day, '${WATERMARK}', '${WATERMARK}', '{}'::jsonb FROM gen_games WHERE i <= 1`));
				await run(sql.raw(`UPDATE player_facts_games SET extracted_at = '${iso(Date.parse(WATERMARK) - HOUR)}'
					WHERE game_pk IN (SELECT game_pk FROM gen_games WHERE i = 1)`));
				await run(sql.raw(`UPDATE player_facts_games SET extracted_at = '${iso(Date.parse(WATERMARK) + HOUR)}'
					WHERE game_pk IN (SELECT game_pk FROM gen_games WHERE i BETWEEN 2 AND 10)`));
				expect(await count(`SELECT count(*)::integer AS n FROM player_facts_games WHERE extracted_at > '${WATERMARK}'`)).toBeGreaterThanOrEqual(100);
				await run(sql`ANALYZE`);
				const reading = await new PostgresPitchTypeResultsRepository(pg).check(query);
				expect(reading.todayDue).toBe(false);
				const plan = await explain(pitchTypeCheckStatement(query));
				const read = rowsRead(plan, READ_TABLES);
				console.info(`S230 AC 5: the check with 120 older games re-extracted, over ${dates} dates: ${read} rows read of ${PITCH_TYPE_CHECK_MAX_ROWS_READ} allowed`);
				reads.push(read);
			}
			expect(reads[0]).toBe(reads[1]);
			expect(reads[0]).toBeLessThanOrEqual(PITCH_TYPE_CHECK_MAX_ROWS_READ);
		}, GENERATED_TEST_TIMEOUT_MS);
	});

	it("S230 AC 5: the pass's ceiling is 1.5 × its fact rows, rows written, rows deleted and covered rows", () =>
	{
		expect(PITCH_TYPE_PASS_MAX_ROWS_READ({
			factRows: 100,
			written: 10,
			deleted: 4,
			coveredRows: 6,
		})).toBe(180);
	});

	it("S230 AC 5: fact rows per game on every committed fixture game, at no more than 2 × 160", async () =>
	{
		const client = new FixtureMlbStatsClient();
		// Every committed fixture game, read from the folder, so a new one is counted too.
		const gamePks = readdirSync(new URL("../../../fixtures/", import.meta.url)).map((name) => /^game-(\d+)\.json$/.exec(name)?.[1]).filter((id) => id !== undefined).map(Number);
		expect(gamePks.length).toBeGreaterThanOrEqual(7);
		for (const gamePk of gamePks)
		{
			const { game } = await client.fetchGame(gamePk);
			const rows = playerGamePitchTypeFacts(game).length;
			console.info(`S230 AC 5: fixture game ${gamePk}: ${rows} pitch-type fact rows`);
			expect(rows).toBeLessThanOrEqual(2 * 160);
		}
	});

	/**
	 * A generated season for two teams, 162 games a day apart, each side's 25 batters (10 pitch types each, `IN`, `PO`,
	 * `SC` and `none` among them) and 25 pitchers (6 each) taking turns, 11 batters and 5 pitchers a side a game, so by the
	 * end every player has played and has every key; a 163rd game listed today, not yet final.
	 */
	async function lateSeason(): Promise<{ last: number;
		next: number;
		today: string; }>
	{
		await run(sql.raw(`TRUNCATE ${TABLES}`));
		const start = "2026-04-01";
		const today = addDays(start, 162);
		const batterTypes = "ARRAY['FF','SI','FC','SL','CU','CH','IN','PO','SC','none']";
		const pitcherTypes = "ARRAY['FF','SI','SL','CU','CH','none']";
		await run(sql.raw("CREATE TEMP TABLE IF NOT EXISTS late_games (game_pk integer, day text, g integer)"));
		await run(sql.raw("TRUNCATE late_games"));
		await run(sql.raw(`INSERT INTO late_games SELECT 5000 + g, to_char('${start}'::date + g, 'YYYY-MM-DD'), g FROM generate_series(0, 162) g`));
		await run(sql.raw(`INSERT INTO schedule_days (date, version, served_base, document)
			SELECT day, 1, 0, jsonb_build_object('date', day, 'games', jsonb_build_array(jsonb_build_object('gamePk', game_pk, 'gameType', 'R',
				'teams', jsonb_build_object('home', jsonb_build_object('id', 1), 'away', jsonb_build_object('id', 2))))) FROM late_games`));
		await run(sql.raw(`INSERT INTO game_states (game_pk, version, source, official_date, document)
			SELECT game_pk, 1, 'schedule', day, jsonb_build_object('status', jsonb_build_object('codedGameState', 'F')) FROM late_games`));
		await run(sql.raw(`INSERT INTO player_facts_games (game_pk, season, official_date, game_type, status_code, extracted_version, extractor_version, extracted_at)
			SELECT game_pk, 2026, day, 'R', 'F', 1, ${PLAYER_FACTS_EXTRACTOR_VERSION}, '${iso(noon(today) - HOUR)}' FROM late_games WHERE g < 162`));
		await run(sql.raw("CREATE TEMP TABLE IF NOT EXISTS late_players (game_pk integer, player integer, team integer, role text)"));
		await run(sql.raw("TRUNCATE late_players"));
		await run(sql.raw(`INSERT INTO late_players
			SELECT l.game_pk, team * 1000 + (l.g * 11 + k) % 25, team, 'batter' FROM late_games l, generate_series(1, 2) team, generate_series(0, 10) k WHERE l.g < 162
			UNION ALL
			SELECT l.game_pk, team * 1000 + 100 + (l.g * 5 + k) % 25, team, 'pitcher' FROM late_games l, generate_series(1, 2) team, generate_series(0, 4) k WHERE l.g < 162`));
		await run(sql.raw(`INSERT INTO player_game_facts
			SELECT 2026, game_pk, player, role, team, ${FACTS_ROW_COUNTS} FROM late_players`));
		await run(sql.raw(`INSERT INTO player_game_pitch_type_facts
			SELECT 2026, p.game_pk, p.player, p.role, t, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0
			FROM late_players p, LATERAL unnest(CASE WHEN p.role = 'batter' THEN ${batterTypes} ELSE ${pitcherTypes} END) t`));
		await run(sql`ANALYZE`);
		return {
			last: 5000 + 161,
			next: 5000 + 162,
			today,
		};
	}

	it("S230 AC 5: a late-season row's entries, extracted and not yet extracted, within PITCH_TYPE_EXTRACTED_ROW_MAX_ENTRIES and PITCH_TYPE_UNEXTRACTED_ROW_MAX_ENTRIES", async () =>
	{
		expect(PITCH_TYPE_EXTRACTED_ROW_MAX_ENTRIES).toBe(2 * 280);
		expect(PITCH_TYPE_UNEXTRACTED_ROW_MAX_ENTRIES).toBe(2 * 800);
		const {
			last, next, today,
		} = await lateSeason();
		const repo = new PostgresPitchTypeResultsRepository(pg);
		const at = noon(today);
		// The season's first pass, run to its end (PITCH_TYPE_PASS_MAX_DATES dates a run).
		let rows = 0;
		for (let run = 0, complete = false; !complete; run++)
		{
			expect(run).toBeLessThanOrEqual(Math.ceil(163 / PITCH_TYPE_PASS_MAX_DATES));
			const result = await repo.write({
				kind: "daily",
				season: 2026,
				year: 2026,
				today,
				at: iso(at),
				watermark: iso(at),
				leaseAfter: iso(at),
				read: await repo.state(2026, "current"),
				earlier: null,
			});
			rows += result.rows;
			complete = result.complete;
		}
		expect(rows).toBe(163);
		const entries = async (gamePk: number) => ((await repo.gameTotals(gamePk))?.players ?? []).reduce((sum, player) => sum + player.entries.length, 0);
		const extracted = await entries(last);
		const unextracted = await entries(next);
		const bytes = async (gamePk: number) => count(`SELECT octet_length(totals::text)::integer AS n FROM game_pitch_type_totals WHERE game_pk = ${gamePk}`);
		console.info(`S230 AC 5: the generated season's last game holds ${extracted} entries (${await bytes(last)} bytes as JSON text), today's unextracted game ${unextracted} (${await bytes(next)} bytes)`);
		expect(extracted).toBe(22 * 10 + 10 * 6);
		expect(unextracted).toBe(2 * (25 * 10 + 25 * 6));
		expect(extracted).toBeLessThanOrEqual(PITCH_TYPE_EXTRACTED_ROW_MAX_ENTRIES);
		expect(unextracted).toBeLessThanOrEqual(PITCH_TYPE_UNEXTRACTED_ROW_MAX_ENTRIES);
	});

	it("S230 AC 5: an idle run is 2 statements (the check and the gate), a due run 3", async () =>
	{
		expect(PITCH_TYPE_IDLE_STATEMENTS).toBe(2);
		const stores = counted(await postgresStores());
		expect((await step(stores, noon("2026-07-10"))).statements).toBe(2);
		const w = world(stores);
		await w.game("2026-07-09", {
			gamePk: 1,
			home: 147,
			away: 111,
		});
		await w.extract(1, "2026-07-09", [{
			player: 7,
			team: 147,
			type: "FF",
			pitches: 1,
		}], noon("2026-07-09"));
		await stores.playerFacts.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION, iso(noon("2026-07-09")));
		expect(await step(stores, noon("2026-07-10"))).toMatchObject({
			ran: "daily",
			statements: 3,
		});
		expect((await step(stores, noon("2026-07-10") + MINUTE)).statements).toBe(2);
	});

	it("S230 AC 5: extraction with the sibling table makes the same statements and document reads a run as S233's alone (1 + 2k, k documents)", async () =>
	{
		const stores = await postgresStores();
		for (let i = 0; i < 3; i++) await storeFactsGame(stores, contractGame, 1300 + i, "2026-07-09", {
			gameType: "R",
		});
		let statements = 0;
		let documents = 0;
		const playerFacts = new Proxy(stores.playerFacts, {
			get(target, key, receiver)
			{
				const value = Reflect.get(target, key, receiver) as unknown;
				if (typeof value !== "function") return value;
				return (...args: unknown[]) =>
				{
					statements++;
					return (value as (...a: unknown[]) => unknown).apply(target, args);
				};
			},
		});
		const result = await extractDuePlayerFacts({
			playerFacts,
			games: {
				getByPk: (gamePk: number) =>
				{
					statements++;
					documents++;
					return stores.games.getByPk(gamePk);
				},
			},
			now: () => new Date(noon("2026-07-10")),
		});
		expect(result.games.map((game) => game.outcome)).toEqual(["extracted", "extracted", "extracted"]);
		expect([statements, documents]).toEqual([1 + 2 * 3, 3]);
		for (let i = 0; i < 3; i++) expect((await stores.playerFacts.pitchTypeFactsOf(1300 + i)).length).toBeGreaterThan(0);
	});

	it("S230 AC 4: the retention delete takes at most PITCH_TYPE_RETENTION_MAX_ROWS rows a run, the rest on the next runs", async () =>
	{
		expect(PITCH_TYPE_RETENTION_MAX_ROWS).toBe(50_000);
		await generated(4);
		// 60,000 fact rows of 2024, before the year before 2026's.
		await run(sql.raw(`INSERT INTO player_game_pitch_type_facts
			SELECT 2024, 900000 + g / 100, g % 100, 'batter', 'T' || g, 1, 0, 0, 0, 0, 0, 0, 1, 0, 0, 0, 0, 0 FROM generate_series(1, 60000) g`));
		const repo = new PostgresPitchTypeResultsRepository(pg);
		const pass = async (at: number) => (await repo.write({
			...await writeAt("daily", at),
			watermark: iso(noon(YESTERDAY) + 8 * HOUR),
		})).retired;
		expect(await pass(noon(TODAY))).toBe(PITCH_TYPE_RETENTION_MAX_ROWS);
		expect(await count("SELECT count(*)::integer AS n FROM player_game_pitch_type_facts WHERE season = 2024")).toBe(10_000);
		expect(await pass(noon(TODAY) + MINUTE)).toBe(10_000);
		expect(await count("SELECT count(*)::integer AS n FROM player_game_pitch_type_facts WHERE season = 2024")).toBe(0);
	});

	/**
 * Each write statement at a realistic season's shape (S230 AC 5; the database review's generator): 2,430 games of 2026
 * (15 a date over 162 dates up to 2026-09-30, today's not yet final), 150 pitch-type fact rows a game (11 batters with 5
 * types and 5 pitchers with 4 a side) over 1,500 players of 30 teams, and 2025 stored at the same size. Each case sets
 * its own state row, runs its statement under `EXPLAIN (ANALYZE …)` inside `BEGIN` … `ROLLBACK` (so the cases don't
 * depend on their order) and asserts that it reads each CTE once (no plan node at or above a CTE scan, an InitPlan
 * aside, runs more than once) and writes at most `PITCH_TYPE_PASS_MAX_DATES` dates' games; its milliseconds are logged
 * for `docs/v3/SAVANT-DATA.md`, never asserted.
 */
	describe("each statement at a realistic season (S230 AC 5)", () =>
	{
		const TODAY = "2026-09-30";
		const AT = noon(TODAY);
		/** The newest extraction of 2026: yesterday's games, at 23:00 UTC on their day. */
		const NEWEST = "2026-09-29T23:00:00.000Z";

		beforeAll(async () =>
		{
			await run(sql.raw(`TRUNCATE ${TABLES}`));
			const exec = async (statement: string) => run(sql.raw(statement));
			await exec("CREATE TEMP TABLE IF NOT EXISTS real_games (game_pk integer, day text, home integer, away integer, i integer)");
			await exec("TRUNCATE real_games");
			await exec(`INSERT INTO real_games SELECT 2026 * 100000 + i * 100 + j, to_char('${TODAY}'::date - i, 'YYYY-MM-DD'), (2 * j + i) % 30 + 1, (2 * j + 1 + i) % 30 + 1, i
			FROM generate_series(0, 161) i, generate_series(0, 14) j`);
			await exec(`INSERT INTO schedule_days (date, version, served_base, document)
			SELECT day, 1, 0, jsonb_build_object('date', day, 'games', jsonb_agg(jsonb_build_object('gamePk', game_pk, 'gameType', 'R',
				'teams', jsonb_build_object('home', jsonb_build_object('id', home), 'away', jsonb_build_object('id', away))))) FROM real_games GROUP BY day`);
			await exec(`INSERT INTO game_states (game_pk, version, source, official_date, document)
			SELECT game_pk, 1, 'schedule', day, jsonb_build_object('status', jsonb_build_object('codedGameState', CASE WHEN i = 0 THEN 'S' ELSE 'F' END)) FROM real_games`);
			await exec(`INSERT INTO player_facts_games (game_pk, season, official_date, game_type, status_code, extracted_version, extractor_version, extracted_at)
			SELECT game_pk, 2026, day, 'R', 'F', 1, ${PLAYER_FACTS_EXTRACTOR_VERSION}, to_char(day::date + interval '23 hours', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"') FROM real_games WHERE i > 0`);
			await exec("CREATE TEMP TABLE IF NOT EXISTS real_players (game_pk integer, i integer, team integer, player integer, role text, k integer)");
			await exec("TRUNCATE real_players");
			await exec(`INSERT INTO real_players SELECT g.game_pk, g.i, t.team, t.team * 100 + (g.i + k) % 25, 'batter', k
			FROM real_games g, LATERAL (VALUES (g.home), (g.away)) t(team), generate_series(0, 10) k WHERE g.i > 0`);
			await exec(`INSERT INTO real_players SELECT g.game_pk, g.i, t.team, t.team * 100 + 50 + (g.i * 5 + k) % 25, 'pitcher', k
			FROM real_games g, LATERAL (VALUES (g.home), (g.away)) t(team), generate_series(0, 4) k WHERE g.i > 0`);
			await exec(`INSERT INTO player_game_facts SELECT 2026, game_pk, player, role, team, ${FACTS_ROW_COUNTS} FROM real_players`);
			await exec(`INSERT INTO player_game_pitch_type_facts
			SELECT 2026, game_pk, player, role, 'T' || ((i + k + t * 2) % 10), 3, 2, 1, 1, 0, 1, 0, 1, 1, 0, 0, 0, 0 FROM real_players, generate_series(0, 4) t WHERE role = 'batter'
			UNION ALL
			SELECT 2026, game_pk, player, role, 'P' || ((i + k + t) % 6), 15, 7, 2, 4, 1, 5, 1, 4, 4, 1, 1, 1, 0 FROM real_players, generate_series(0, 3) t WHERE role = 'pitcher'`);
			// 2025 at the same size: the same games a year earlier.
			await exec(`INSERT INTO player_facts_games (game_pk, season, official_date, game_type, status_code, extracted_version, extractor_version, extracted_at)
			SELECT game_pk - 100000, 2025, to_char(official_date::date - interval '1 year', 'YYYY-MM-DD'), 'R', 'F', 1, extractor_version,
				to_char(official_date::date - interval '1 year' + interval '23 hours', 'YYYY-MM-DD"T"HH24:MI:SS.MS"Z"') FROM player_facts_games WHERE season = 2026`);
			await exec("CREATE TEMP TABLE IF NOT EXISTS real_2025 AS SELECT * FROM player_game_pitch_type_facts WHERE false");
			await exec("TRUNCATE real_2025");
			await exec("INSERT INTO real_2025 SELECT * FROM player_game_pitch_type_facts WHERE season = 2026");
			await exec("UPDATE real_2025 SET season = 2025, game_pk = game_pk - 100000");
			await exec("INSERT INTO player_game_pitch_type_facts SELECT * FROM real_2025");
			await run(sql`INSERT INTO player_facts_sweep (id, sweep_date, pass_extractor_version, passes_finished, pass_started_at, rest_until)
			VALUES (1, NULL, ${PLAYER_FACTS_EXTRACTOR_VERSION}, 1, ${iso(AT)}, NULL)`);
			expect(await count("SELECT count(*)::integer AS n FROM player_game_pitch_type_facts WHERE season = 2026")).toBeGreaterThanOrEqual(150 * 2415);
			expect(await count("SELECT count(DISTINCT player_id)::integer AS n FROM player_game_pitch_type_facts WHERE season = 2026")).toBe(1500);
			await run(sql`ANALYZE`);
		}, 300_000);

		/** Every plan node that runs more than once with a CTE scan at or below it (InitPlans, which run once, aside). */
		function repeatedCteWork(plan: Record<string, unknown>): string[]
		{
			const found: string[] = [];
			const walk = (node: Record<string, unknown>): boolean =>
			{
				const children = (node.Plans as Record<string, unknown>[] | undefined) ?? [];
				let below = node["Node Type"] === "CTE Scan";
				for (const child of children)
				{
					const reached = walk(child);
					if (child["Parent Relationship"] !== "InitPlan") below = reached || below;
				}
				if (below && ((node["Actual Loops"] as number | undefined) ?? 1) > 1)
				{
					found.push(`${node["Node Type"] as string} ${(node["CTE Name"] as string | undefined) ?? ""} × ${node["Actual Loops"] as number}`);
				}
				return below;
			};
			walk(plan);
			return found;
		}

		/** Runs `write`, given `setup` first, inside a transaction it rolls back: its plan, ms, and what it wrote. */
		async function measured(label: string, setup: string[], write: () => Promise<PitchTypeWrite>,
			inside?: (plan: Record<string, unknown>) => Promise<void>): Promise<{ written: number;
			dates: number;
			retired: number; }>
		{
			await run(sql`BEGIN`);
			try
			{
				for (const statement of setup) await run(sql.raw(statement));
				const built = await write();
				const started = performance.now();
				const plan = await explain(pitchTypeWriteStatement(built));
				const ms = performance.now() - started;
				const written = await count(`SELECT count(*)::integer AS n FROM game_pitch_type_totals WHERE watermark = '${built.watermark}' AND season = ${built.season}`);
				const dates = await count(`SELECT count(DISTINCT official_date)::integer AS n FROM game_pitch_type_totals WHERE watermark = '${built.watermark}' AND season = ${built.season}`);
				const retired = 2 * 362_250 - await count("SELECT count(*)::integer AS n FROM player_game_pitch_type_facts WHERE season < 2027");
				console.info(`S230 AC 5 (realistic): ${label}: ${written} rows over ${dates} dates written, ${retired} fact rows retired, ${ms.toFixed(0)} ms`);
				expect(repeatedCteWork(plan), label).toEqual([]);
				expect(dates, label).toBeLessThanOrEqual(PITCH_TYPE_PASS_MAX_DATES);
				expect(written, label).toBeLessThanOrEqual(dates * 15);
				expect(retired, label).toBeLessThanOrEqual(PITCH_TYPE_RETENTION_MAX_ROWS);
				await inside?.(plan);
				return {
					written,
					dates,
					retired,
				};
			}
			finally
			{
				await run(sql`ROLLBACK`);
			}
		}

		const repo = () => new PostgresPitchTypeResultsRepository(pg);
		/** The `current` state row of `season`: watermark, resume date and today's values as given. */
		const state = (season: number, watermark: string, resume: string | null) => `INSERT INTO player_pitch_type_aggregations
		(season, kind, watermark, ran_at, today_watermark, today_date, resume_date, written_at)
		VALUES (${season}, 'current', '${watermark}', '${watermark}', '${watermark}', '${TODAY}', ${resume === null ? "NULL" : `'${resume}'`}, '${watermark}')`;
		const base = {
			kind: "daily" as const,
			season: 2026,
			year: 2026,
			today: TODAY,
			at: iso(AT),
			leaseAfter: iso(AT - PLAYER_FACTS_CLAIM_LEASE_MS),
			earlier: null,
		};

		it("S230 AC 5: at a realistic season, an ordinary day's daily pass reads each CTE once", async () =>
		{
			const result = await measured("an ordinary day's daily pass (yesterday and today)", [state(2026, "2026-09-29T12:00:00.000Z", null)], async () => ({
				...base,
				watermark: NEWEST,
				read: await repo().state(2026, "current"),
			}));
			expect(result.dates).toBe(2);
		}, 300_000);

		it("S230 AC 5: at a realistic season, a today step reads each CTE once", async () =>
		{
			const result = await measured("a today step", [state(2026, NEWEST, null)], async () => ({
				...base,
				kind: "today",
				watermark: NEWEST,
				read: await repo().state(2026, "current"),
			}));
			expect(result.written).toBe(15);
		}, 300_000);

		it("S230 AC 5: at a realistic season, a first pass's first run reads each CTE once and stops at PITCH_TYPE_PASS_MAX_DATES dates", async () =>
		{
			const result = await measured("a first pass's first run", [], async () => ({
				...base,
				watermark: NEWEST,
				read: null,
			}));
			expect(result.dates).toBe(PITCH_TYPE_PASS_MAX_DATES);
		}, 300_000);

		it("S230 AC 5: at a realistic season, a first pass's last run (the whole season read, 30 dates written) reads each CTE once", async () =>
		{
			const result = await measured("a first pass's last run", [state(2026, NEWEST, addDays(TODAY, -(PITCH_TYPE_PASS_MAX_DATES - 1)))], async () => ({
				...base,
				watermark: NEWEST,
				read: await repo().state(2026, "current"),
			}));
			expect(result.dates).toBe(PITCH_TYPE_PASS_MAX_DATES);
		}, 300_000);

		it("S230 AC 5: at a realistic season, the season's turn (2026's totals written, its per-game rows deleted, a retention batch of 2025) reads each CTE once", async () =>
		{
			const blob = "(SELECT jsonb_object_agg(p::text, (SELECT jsonb_agg(jsonb_build_array('batter', 'T' || e, 3, 2, 1, 1, 0, 1, 0, 1, 1, 0, 0, 0, 0)) FROM generate_series(1, 8) e)) FROM generate_series(1, 32) p)";
			const today = "2027-03-26";
			const result = await measured("the season's turn", [
				`INSERT INTO game_pitch_type_totals (game_pk, season, official_date, watermark, computed_at, totals)
				SELECT game_pk, 2026, official_date, '${NEWEST}', '${NEWEST}', ${blob} FROM player_facts_games WHERE season = 2026`,
				`INSERT INTO schedule_days (date, version, served_base, document) VALUES ('${today}', 1, 0,
				'{"date": "${today}", "games": [{"gamePk": 700001, "gameType": "R", "teams": {"home": {"id": 1}, "away": {"id": 2}}}]}')`,
				`INSERT INTO game_states (game_pk, version, source, official_date, document) VALUES (700001, 1, 'schedule', '${today}', '{"status": {"codedGameState": "F"}}')`,
				`INSERT INTO player_facts_games (game_pk, season, official_date, game_type, status_code, extracted_version, extractor_version, extracted_at)
				VALUES (700001, 2027, '${today}', 'R', 'F', 1, ${PLAYER_FACTS_EXTRACTOR_VERSION}, '2027-03-26T20:00:00.000Z')`,
				"INSERT INTO player_game_pitch_type_facts SELECT 2027, 700001, player_id, role, pitch_type, pitches, swings, whiffs, batted_balls, hard_hit_balls, two_strike_pitches, "
				+ "put_aways, plate_appearances, at_bats, hits, total_bases, strikeouts, walks FROM player_game_pitch_type_facts WHERE game_pk = 2026 * 100000 + 100",
			], async () => ({
				...base,
				season: 2027,
				year: 2027,
				today,
				at: "2027-03-26T21:00:00.000Z",
				watermark: "2027-03-26T20:00:00.000Z",
				leaseAfter: "2027-03-26T20:55:00.000Z",
				read: null,
				earlier: {
					season: 2026,
					watermark: NEWEST,
					read: null,
				},
			}), async () =>
			{
				// 2026's full totals written (1,500 players' keys) and its per-game rows gone, in the same statement.
				expect(await count("SELECT count(*)::integer AS n FROM player_pitch_type_results WHERE season = 2026")).toBeGreaterThan(1500);
				expect(await count("SELECT count(*)::integer AS n FROM game_pitch_type_totals WHERE season = 2026")).toBe(0);
			});
			expect(result.written).toBe(1);
			expect(result.retired).toBe(PITCH_TYPE_RETENTION_MAX_ROWS);
		}, 300_000);

		it("S230 AC 5: at a realistic season, the January case (a 30-date run of the full served season with a retention batch) reads each CTE once", async () =>
		{
		// 2026 served in January 2027, a game of 08-20 re-extracted: a 30-date run, and 2025 (before the year before 2027) retired in a batch.
			const result = await measured("the January case", [
				state(2026, "2026-10-01T12:00:00.000Z", null),
				"UPDATE player_facts_games SET extracted_at = '2027-01-15T15:00:00.000Z' WHERE game_pk = 2026 * 100000 + 41 * 100",
			], async () => ({
				...base,
				year: 2027,
				today: "2027-01-15",
				at: "2027-01-15T16:00:00.000Z",
				watermark: "2027-01-15T15:00:00.000Z",
				leaseAfter: "2027-01-15T15:55:00.000Z",
				read: await repo().state(2026, "current"),
			}));
			expect(result.dates).toBe(PITCH_TYPE_PASS_MAX_DATES);
			expect(result.retired).toBe(PITCH_TYPE_RETENTION_MAX_ROWS);
		}, 300_000);

		it("S230 AC 5: at a realistic season, an off-season run over dates that list no game reads no fact rows", async () =>
		{
			// 2026 served in January 2027, its pass resumed at 10-20: 30 dates with no game listed.
			const result = await measured("an off-season run over dates with no game", [state(2026, NEWEST, "2026-10-20")], async () => ({
				...base,
				year: 2027,
				today: "2027-01-15",
				at: "2027-01-15T16:00:00.000Z",
				watermark: NEWEST,
				leaseAfter: "2027-01-15T15:55:00.000Z",
				read: await repo().state(2026, "current"),
			}), async (plan) =>
			{
				// The rows the season's facts CTEs read (the retention batch's own read of 2025 aside).
				const cte = (node: Record<string, unknown>, name: string): Record<string, unknown>[] => [
					...node["Subplan Name"] === `CTE ${name}` ? [node] : [],
					...((node.Plans as Record<string, unknown>[] | undefined) ?? []).flatMap((child) => cte(child, name)),
				];
				const facts = [...cte(plan, "facts"), ...cte(plan, "teams")];
				expect(facts.length).toBeGreaterThan(0);
				expect(facts.reduce((sum, node) => sum + rowsRead(node, ["player_game_pitch_type_facts", "player_game_facts"]), 0)).toBe(0);
			});
			expect(result.written).toBe(0);
		}, 300_000);
	});
});

describe("S292 AC 3: the committed fixture games count the same with and without their automatic calls", () =>
{
	it("S292 AC 3: every fixtures/plays-*.json gives the same rows with and without the at-bats' automatic calls; 823823's AB is still PITCH_TYPE_NONE's", async () =>
	{
		const dir = new URL("../../../fixtures/", import.meta.url);
		const files = readdirSync(dir).filter((name) => /^plays-\d+\.json$/.test(name));
		expect(files.length).toBeGreaterThan(1);
		// Imported here so the story's diff only adds lines to this file (S292 AC 3).
		const { readFileSync } = await import("node:fs");
		let calls = 0;
		for (const file of files)
		{
			const plays = JSON.parse(readFileSync(new URL(file, dir), "utf8")) as GameSnapshot["plays"];
			calls += plays.reduce((sum, play) => sum + (play.automaticCalls?.length ?? 0), 0);
			const without = plays.map(({ automaticCalls: _calls, ...play }) => play);
			expect(playerGamePitchTypeFacts({
				plays,
			}), file).toEqual(playerGamePitchTypeFacts({
				plays: without,
			}));
		}
		// 823823's at-bat 2 keeps its AB, so the comparison has a call in it; its strikeout stays credited to no pitch type.
		expect(calls).toBeGreaterThan(0);
		const { game } = await new FixtureMlbStatsClient().fetchGame(823823);
		const atBat = game.plays.find((play) => play.about.atBatIndex === 2)!;
		expect(atBat.automaticCalls?.map((call) => call.call)).toEqual(["AB"]);
		const batter = playerGamePitchTypeFacts({
			plays: [atBat],
		}).find((row) => row.role === "batter" && row.pitchType === PITCH_TYPE_NONE);
		expect(batter?.strikeouts).toBe(1);
	});
});
