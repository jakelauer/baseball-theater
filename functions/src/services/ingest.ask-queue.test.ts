/**
 * S260 AC 1 (B720, #720): on the cron's ingest (`tickIngest` → `ingestGame`), the cron re-check (`recheckDueGame`) and the
 * game ingest object's poll (`GameIngest.alarm`), an extra's bounded ask no longer runs out its limit while it waits for
 * one of the Worker's six connections. Each test's fake MLB holds six slots as the Worker's queue does: six slow requests
 * fill them for 2 s, then the uniforms, rule-settings and player-of-the-game asks queue behind, each answering 100 ms after
 * it is sent. Before S260 each ask's `PLAY_METRICS_LIMIT_MS` (750 ms) ran from before its request was sent, so all three
 * were dropped; now they are asked after the game's write within `LATE_ASK_LIMIT_MS`, and the stored game keeps all three.
 */
import type { FetchedGame } from "@bt/domain/game-state";
import type {
	GameRuleSetting, GameSnapshot, GameUniforms, PlayerOfTheGame, ScheduleDay,
} from "@bt/domain/types";
import type { Unversioned } from "@bt/domain/versioning";
import type { MlbStatsClient } from "@bt/ports";
import {
	afterEach, beforeEach, describe, expect, it, vi,
} from "vitest";
import { FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import {
	InMemoryGameProjectionRepository, InMemoryGameRepository, memoryScheduleStores,
} from "../adapters/memory/repos.js";
import { finalGame, memoryDeps } from "../test/past-data.js";
import { FakeDurableStorage } from "./fake-durable-storage.js";
import { GameIngest } from "./game-ingest.js";
import { recheckDueGame } from "./game-recheck.js";
import type { IngestDeps } from "./ingest.js";
import { ingestGame, tickIngest } from "./ingest.js";
import { LATE_ASK_LIMIT_MS } from "./player-of-the-game.js";

/** How many requests the Worker holds open at once; the rest wait in its queue. */
const SLOTS = 6;

const UNIFORMS: GameUniforms = {
	home: [{
		code: "1_jersey",
		text: "Home Jersey",
		type: "Jersey",
	}],
};
const RULES: GameRuleSetting[] = [{
	name: "pitchClock",
	value: "true",
} as never];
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

/**
 * A fake MLB whose extra asks go through `SLOTS` slots, as the Worker's connection queue does: an ask waits for a free
 * slot, is sent when it gets one (`sentAt`), and answers `after` ms later; `fill` holds slots with slow requests. The
 * game itself (`game`), and anything else, answers at once from what the test loaded before its timers were faked.
 */
class SlottedMlb
{
	private free = SLOTS;
	private readonly waiting: (() => void)[] = [];
	readonly sentAt: Record<string, number> = {};
	readonly asked: string[] = [];

	constructor(private readonly start: number) {}

	/** Holds `count` slots for `ms`, as other requests of the same Worker invocation do. */
	fill(count: number, ms: number): void
	{
		for (let i = 0; i < count; i++) void this.send("slow", ms, null);
	}

	/** One request: waits for a slot, then answers `value` after `ms`, freeing its slot. */
	async send<T>(what: string, ms: number, value: T): Promise<T>
	{
		this.asked.push(what);
		if (this.free > 0) this.free--;
		else await new Promise<void>((resolve) => this.waiting.push(resolve));
		this.sentAt[what] = Date.now() - this.start;
		await new Promise((resolve) => setTimeout(resolve, ms));
		const next = this.waiting.shift();
		if (next) next();
		else this.free++;
		return value;
	}

	/** `client` with the three extras asked through the slots, each answering 100 ms after it is sent (`never`: never). */
	client(base: MlbStatsClient, game: () => FetchedGame, never?: "fetchGameUniforms"): MlbStatsClient
	{
		const answer = <T>(what: string, value: T) => (never === what ? new Promise<T>(() => undefined) : this.send(what, 100, value));
		return Object.assign(Object.create(base) as MlbStatsClient, {
			fetchGame: async () => game(),
			fetchGameUniforms: () => answer("fetchGameUniforms", UNIFORMS),
			fetchGameRuleSettings: () => answer("fetchGameRuleSettings", RULES),
			fetchPlayerOfTheGame: () => answer("fetchPlayerOfTheGame", PICK),
			fetchPlayMetrics: async () => null,
		});
	}
}

/** `game` without the three extras, so each is due. */
function bare(game: Unversioned<GameSnapshot>): Unversioned<GameSnapshot>
{
	const {
		uniforms: _uniforms, ruleSettings: _rules, playerOfTheGame: _pick, ...rest
	} = game;
	return rest;
}

beforeEach(() =>
{
	vi.spyOn(console, "warn").mockImplementation(() => undefined);
});

afterEach(() =>
{
	vi.useRealTimers();
	vi.restoreAllMocks();
});

/**
 * Records each snapshot write to `games` from now on: when it landed (ms after `start`) and whether it carried uniforms,
 * so a test can tell the extras-free write landed before any extra was sent (S260 review).
 */
function recordWrites(games: IngestDeps["games"], start: number): { at: number;
	uniforms: boolean; }[]
{
	const writes: { at: number;
		uniforms: boolean; }[] = [];
	const upsertMany = games.upsertMany.bind(games);
	games.upsertMany = async (batch) =>
	{
		writes.push({
			at: Date.now() - start,
			uniforms: batch.some((game) => game.uniforms !== undefined),
		});
		return upsertMany(batch);
	};
	return writes;
}

/** Runs `work` on fake timers with the six slots filled for 2 s, advancing until it settles. */
async function queued<T>(mlb: SlottedMlb, work: () => Promise<T>): Promise<T>
{
	mlb.fill(SLOTS, 2_000);
	let settled = false;
	const run = work().finally(() =>
	{
		settled = true;
	});
	for (let i = 0; i < 40 && !settled; i++) await vi.advanceTimersByTimeAsync(500);
	return run;
}

describe("S260 AC 1: a bounded ask's limit no longer runs out in the Worker's queue (B720)", () =>
{
	it("S260 AC 1 cron's ingest (tickIngest → ingestGame): the uniforms, rule settings and pick queued 2 s behind six slow requests are all stored", async () =>
	{
		const NOW = new Date("2024-07-04T23:00:00.000Z");
		const fixture = new FixtureMlbStatsClient();
		const day = await fixture.fetchSchedule("2024-07-04");
		const first = day.games[0]!;
		const live: Unversioned<ScheduleDay> = {
			...day,
			games: [{
				...first,
				gamePk: 744834,
				officialDate: "2024-07-04",
				gameDate: "2024-07-04T22:30:00.000Z",
			}],
		};
		const game = bare((await fixture.fetchGame(744834)).game);
		vi.useFakeTimers({
			toFake: ["setTimeout", "clearTimeout", "Date"],
			now: NOW,
		});
		const slots = new SlottedMlb(Date.now());
		const base = Object.assign(Object.create(fixture) as MlbStatsClient, {
			fetchSchedule: async (date: string) => (date === live.date ? live : {
				...live,
				date,
				games: [],
			}),
		});
		const games = new InMemoryGameRepository();
		const deps: IngestDeps = {
			mlb: slots.client(base, () => ({
				game,
				playerOfTheGameDue: true,
			})),
			...memoryScheduleStores(),
			games,
			projections: new InMemoryGameProjectionRepository(),
		};
		const writes = recordWrites(games, Date.now());
		const result = await queued(slots, () => tickIngest(deps, NOW));
		expect(result.ingested).toEqual([744834]);
		const stored = await games.getByPk(744834);
		expect(stored?.uniforms).toEqual(UNIFORMS);
		expect(stored?.ruleSettings).toEqual(RULES);
		expect(stored?.playerOfTheGame).toEqual(PICK);
		// Each was sent only once the slow requests freed their slots, 2 s in: past the old 750 ms limit.
		expect(slots.sentAt.fetchGameUniforms).toBeGreaterThanOrEqual(2_000);
		// Asked after the write: the game was stored without them before the first was sent.
		expect(writes[0]?.uniforms).toBe(false);
		expect(writes[0]!.at).toBeLessThan(Math.min(...Object.entries(slots.sentAt).filter(([what]) => what !== "slow").map(([, at]) => at)));
	});

	it("S260 AC 1 cron re-check (recheckDueGame): the uniforms, rule settings and pick queued 2 s behind six slow requests are all stored", async () =>
	{
		const deps = memoryDeps();
		const game = bare((await finalGame(823823, "2026-11-12")).game);
		await ingestGame({
			...deps,
			mlb: undefined,
		}, {
			...game,
			fetchedAt: "2026-11-13T06:00:00.000Z",
			windowMode: "cache",
		});
		vi.useFakeTimers({
			toFake: ["setTimeout", "clearTimeout", "Date"],
		});
		const slots = new SlottedMlb(Date.now());
		// MLB corrected the game since it was stored, so the re-check writes it (the correction it exists to pick up).
		deps.mlb = slots.client(new FixtureMlbStatsClient(), () => ({
			game: {
				...game,
				status: {
					...game.status,
					detailedState: "Final (corrected)",
				},
			},
			playerOfTheGameDue: true,
		}));
		const writes = recordWrites(deps.games, Date.now());
		expect(await queued(slots, () => recheckDueGame(deps))).toBe(823823);
		const stored = await deps.games.getByPk(823823);
		expect(stored?.uniforms).toEqual(UNIFORMS);
		expect(stored?.ruleSettings).toEqual(RULES);
		expect(stored?.playerOfTheGame).toEqual(PICK);
		expect(slots.sentAt.fetchPlayerOfTheGame).toBeGreaterThanOrEqual(2_000);
		// Asked after the write: the re-check's write of the correction landed without them before the first was sent.
		expect(writes[0]?.uniforms).toBe(false);
		expect(writes[0]!.at).toBeLessThan(Math.min(...Object.entries(slots.sentAt).filter(([what]) => what !== "slow").map(([, at]) => at)));
	});

	it("S260 AC 1 game ingest object (GameIngest.alarm): the uniforms, rule settings and pick queued 2 s behind six slow requests are all stored and published", async () =>
	{
		const IN = new Date("2026-09-05T23:30:00Z");
		const game = bare((await new FixtureMlbStatsClient().fetchGame(823823)).game);
		vi.useFakeTimers({
			toFake: ["setTimeout", "clearTimeout", "Date"],
		});
		const slots = new SlottedMlb(Date.now());
		const games = new InMemoryGameRepository();
		const deps: IngestDeps = {
			mlb: slots.client(new FixtureMlbStatsClient(), () => ({
				game,
				playerOfTheGameDue: true,
			})),
			...memoryScheduleStores(),
			games,
			projections: new InMemoryGameProjectionRepository(),
		};
		const published: GameSnapshot[] = [];
		const ingest = new GameIngest(new FakeDurableStorage(), deps, async (_hub, snapshot) =>
		{
			published.push(snapshot);
		});
		await ingest.hubs.register("hub-a", IN);
		await ingest.ensureRunning(823823, IN);
		await queued(slots, () => ingest.alarm(IN));
		const stored = await games.getByPk(823823);
		expect(stored?.uniforms).toEqual(UNIFORMS);
		expect(stored?.ruleSettings).toEqual(RULES);
		expect(stored?.playerOfTheGame).toEqual(PICK);
		expect(published.at(-1)?.playerOfTheGame).toEqual(PICK);
		expect(slots.sentAt.fetchGameRuleSettings).toBeGreaterThanOrEqual(2_000);
	});

	it("S260 AC 1 late write throwing: the first write's projection and edge purge still run, and the ingest rejects with the late write's error", async () =>
	{
		const mlb = Object.assign(Object.create(new FixtureMlbStatsClient()) as MlbStatsClient, {
			fetchGameUniforms: async () => UNIFORMS,
			fetchGameRuleSettings: async () => null,
			fetchPlayerOfTheGame: async () => null,
			fetchPlayMetrics: async () => null,
		});
		const deps = memoryDeps(mlb);
		const hubCalls: string[][] = [];
		deps.dayHubs = async (dates) =>
		{
			hubCalls.push([...dates]);
		};
		const game = bare((await finalGame(823823, "2026-11-12")).game);
		// The first write lands; the late write (the uniforms' version) hits a database error.
		const upsertMany = deps.games.upsertMany.bind(deps.games);
		let calls = 0;
		deps.games.upsertMany = async (batch) =>
		{
			if (++calls === 2) throw new Error("database blip");
			return upsertMany(batch);
		};
		await expect(ingestGame(deps, {
			...game,
			fetchedAt: "2026-11-13T06:00:00.000Z",
			windowMode: "cache",
		})).rejects.toThrow("database blip");
		const stored = await deps.games.getByPk(823823);
		expect(stored).not.toHaveProperty("uniforms");
		expect((await deps.projections.getByPk(823823))?.header.version).toBe(stored?.version);
		expect(deps.purger.calls.flat().some((url) => String(url).includes("823823"))).toBe(true);
		// A one-game write queues no day hub call (only a schedule write does, `addHubChecks`): none is owed, none made.
		expect(hubCalls).toEqual([]);
	});

	it("S260 AC 1 late projection write throwing: the late snapshot's projection is written by the after-work in place of the first write's, and its purge is still sent", async () =>
	{
		const mlb = Object.assign(Object.create(new FixtureMlbStatsClient()) as MlbStatsClient, {
			fetchGameUniforms: async () => UNIFORMS,
			fetchGameRuleSettings: async () => null,
			fetchPlayerOfTheGame: async () => null,
			fetchPlayMetrics: async () => null,
		});
		const deps = memoryDeps(mlb);
		const game = bare((await finalGame(823823, "2026-11-12")).game);
		const fetched = {
			...game,
			fetchedAt: "2026-11-13T06:00:00.000Z",
			windowMode: "cache" as const,
		};
		// Stored already as fetched, so this write changes nothing and purges nothing: only the late write's purge, handed
		// over after it throws, reaches the edge.
		await ingestGame({
			...deps,
			mlb: undefined,
		}, fetched);
		deps.purger.calls.length = 0;
		const upsertMany = deps.projections.upsertMany.bind(deps.projections);
		let calls = 0;
		deps.projections.upsertMany = async (batch) =>
		{
			if (++calls === 1) throw new Error("projection write failed");
			return upsertMany(batch);
		};
		await expect(ingestGame(deps, fetched)).rejects.toThrow("projection write failed");
		const stored = await deps.games.getByPk(823823);
		expect(stored?.uniforms).toEqual(UNIFORMS);
		expect(stored?.version).toBe(2);
		expect((await deps.projections.getByPk(823823))?.header.version).toBe(2);
		expect(deps.purger.calls.flat().some((url) => String(url).includes("823823"))).toBe(true);
	});

	it("S260 AC 1 still bounded: an ask that never answers is left out at LATE_ASK_LIMIT_MS and logged, the others stored, nothing already stored lost", async () =>
	{
		const deps = memoryDeps();
		const game = bare((await finalGame(823823, "2026-11-12")).game);
		// Stored with its rule settings: the re-check asks only the uniforms and the pick.
		await ingestGame({
			...deps,
			mlb: undefined,
		}, {
			...game,
			ruleSettings: RULES,
			fetchedAt: "2026-11-13T06:00:00.000Z",
			windowMode: "cache",
		});
		vi.useFakeTimers({
			toFake: ["setTimeout", "clearTimeout", "Date"],
		});
		const slots = new SlottedMlb(Date.now());
		deps.mlb = slots.client(new FixtureMlbStatsClient(), () => ({
			game,
			playerOfTheGameDue: true,
		}), "fetchGameUniforms");
		const started = Date.now();
		expect(await queued(slots, () => recheckDueGame(deps))).toBe(823823);
		expect(Date.now() - started).toBeGreaterThanOrEqual(LATE_ASK_LIMIT_MS);
		expect(Date.now() - started).toBeLessThan(LATE_ASK_LIMIT_MS + 1_000);
		expect(vi.mocked(console.warn).mock.calls.some(([line]) => String(line).includes("uniforms of game 823823 had no answer within 15000 ms"))).toBe(true);
		const stored = await deps.games.getByPk(823823);
		expect(stored).not.toHaveProperty("uniforms");
		expect(stored?.ruleSettings).toEqual(RULES);
		expect(stored?.playerOfTheGame).toEqual(PICK);
		expect(slots.asked).not.toContain("fetchGameRuleSettings");
	});
});
