/**
 * S260 AC 2 (#719): a digest's past, finished game whose after-response asks are cut off is marked on its stored row
 * before the response, the follow-up clears the mark of each game whose late step ended cleanly, and only the extras
 * repair pass (`repairStoredExtras`) asks a marked game again: once. Every case runs a digest of a past day (2026-11-10,
 * MLB's today being 2026-11-15) on the memory stores, counted (`countingDeps`), with a fake MLB that counts every ask; the
 * deferred work runs only where a test flushes it (`RecordedBackgroundWork`), so an unflushed follow-up is one cut off.
 * The pass runs with its walk's cutoff before these games (they were stored after it), so only their marks bring it to them.
 */
import type { FetchedGame } from "@bt/domain/game-state";
import type {
	GameSnapshot, GameUniforms, PlayerOfTheGame, ScheduleDay,
} from "@bt/domain/types";
import type { Unversioned } from "@bt/domain/versioning";
import { LATE_ASKS_CLAIM_LEASE_MS } from "@bt/domain/extras-repair";
import type { MlbStatsClient } from "@bt/ports";
import {
	afterEach, beforeEach, describe, expect, it, vi,
} from "vitest";
import { RecordedBackgroundWork } from "../adapters/background-work.js";
import { FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import type { InMemoryGameRepository, InMemoryGameStateRepository } from "../adapters/memory/repos.js";
import { InMemoryExtrasRepairRepository } from "../adapters/memory/repos.js";
import { countingDeps } from "../test/counting-repos.js";
import { memoryDeps, NOW } from "../test/past-data.js";
import { getDayDigest } from "./digest.js";
import { repairStoredExtras } from "./extras-repair.js";
import { readServedGame } from "./game-state.js";
import { LATE_ASK_LIMIT_MS } from "./player-of-the-game.js";

const DATE = "2026-11-10";
const FINAL = {
	abstractGameState: "Final",
	codedGameState: "F",
	detailedState: "Final",
};
const LIVE = {
	abstractGameState: "Live",
	codedGameState: "I",
	detailedState: "In Progress",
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
/** A tick after a mark's lease: the pass may claim a mark the digest set at {@link NOW}. */
const LATER = new Date(NOW.getTime() + LATE_ASKS_CLAIM_LEASE_MS + 60_000);
/** The pass's walk starts before the test's games, so it never walks to them. */
const CUTOFF = "2000-01-01";

type Answer<T> = (gamePk: number) => Promise<T | null>;

/** What the fake MLB answers each extra (default: uniforms answered, the rest none) and the game it sends. */
type Plan = {
	count?: number;
	status?: typeof FINAL;
	date?: string;
	pickDue?: boolean;
	/** The fetched game's own extras: by default it carries its rule settings and play metrics, so only the uniforms are owed. */
	carries?: Partial<Pick<GameSnapshot, "uniforms" | "ruleSettings" | "playMetrics">>;
	uniforms?: Answer<GameUniforms>;
	ruleSettings?: Answer<GameSnapshot["ruleSettings"]>;
	pick?: Answer<PlayerOfTheGame>;
	playMetrics?: Answer<NonNullable<GameSnapshot["playMetrics"]>>;
};

let template: { day: Unversioned<ScheduleDay>;
	game: Unversioned<GameSnapshot>; };

beforeEach(async () =>
{
	const fixture = new FixtureMlbStatsClient();
	template = {
		day: await fixture.fetchSchedule("2024-07-04"),
		game: (await fixture.fetchGame(744834)).game,
	};
	vi.spyOn(console, "warn").mockImplementation(() => undefined);
	vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() =>
{
	vi.useRealTimers();
	vi.restoreAllMocks();
});

/** A digest's stores, counted, with a fake MLB answering `plan`; `asks` lists every extra asked, `<extra> <gamePk>`. */
function setup(plan: Plan = {})
{
	const count = plan.count ?? 1;
	const date = plan.date ?? DATE;
	const status = plan.status ?? FINAL;
	const pks = Array.from({
		length: count,
	}, (_, i) => 950_001 + i);
	const asks: string[] = [];
	const {
		uniforms: _u, ruleSettings: _r, playerOfTheGame: _p, playMetrics: _m, ...bare
	} = template.game;
	const carries = plan.carries ?? {
		ruleSettings: [],
		playMetrics: {
			atBats: [],
		},
	};
	const game = (gamePk: number): Unversioned<GameSnapshot> => ({
		...bare,
		...carries,
		gamePk,
		officialDate: date,
		status,
		...status === LIVE && {
			startTime: NOW.toISOString(),
		},
	});
	const ask = <T>(what: string, answer: Answer<T> | undefined, fallback: T | null) => async (gamePk: number) =>
	{
		asks.push(`${what} ${gamePk}`);
		return answer ? answer(gamePk) : fallback;
	};
	const mlb = {
		fetchSchedule: async (on: string) => ({
			...template.day,
			date: on,
			windowMode: "cache",
			games: on === date ? pks.map((gamePk) => ({
				...template.day.games[0]!,
				gamePk,
				officialDate: date,
				// As the feed says (`pickDue`): MLB picks for a regular-season game, not a spring-training one.
				gameType: plan.pickDue ? "R" : "S",
				status,
				...status === LIVE && {
					gameDate: NOW.toISOString(),
				},
			})) : [],
		}),
		fetchGame: async (gamePk: number): Promise<FetchedGame> => ({
			game: game(gamePk),
			...plan.pickDue && {
				playerOfTheGameDue: true,
			},
		}),
		fetchGameUniforms: ask("uniforms", plan.uniforms, UNIFORMS),
		fetchGameRuleSettings: ask("ruleSettings", plan.ruleSettings, null),
		fetchPlayerOfTheGame: ask("pick", plan.pick, null),
		fetchPlayMetrics: ask("playMetrics", plan.playMetrics, null),
	} as unknown as MlbStatsClient;
	const stores = memoryDeps(mlb);
	const background = new RecordedBackgroundWork();
	stores.background = background;
	stores.extrasRepair = new InMemoryExtrasRepairRepository(stores.games as InMemoryGameRepository, stores.gameStates as InMemoryGameStateRepository);
	const { deps, log } = countingDeps(stores);
	const games = stores.games as InMemoryGameRepository;
	return {
		stores,
		deps,
		log,
		background,
		asks,
		pks,
		games,
		/** One tick of the pass at `at`, its walk ended before these games. */
		tick: (at: Date = LATER) => repairStoredExtras({
			...deps,
			now: () => at,
		}, CUTOFF),
		marks: () => pks.filter((gamePk) => games.lateAsksOwedAt(gamePk) !== undefined),
		count: (name: string) => log.names().filter((call) => call === name).length,
	};
}

describe("S260 AC 2: a cut-off game is marked and asked once more", () =>
{
	it("S260 AC 2 late write cut off before it lands: the mark is set, reads meanwhile make 0 MLB requests, and one pass tick re-asks, fills the extras and clears it", async () =>
	{
		const t = setup();
		await getDayDigest(t.deps, DATE);
		// The follow-up is cut off: never flushed.
		expect(t.marks()).toEqual(t.pks);
		t.asks.length = 0;
		await getDayDigest(t.deps, DATE);
		await readServedGame(t.deps, t.pks[0]!, NOW);
		expect(t.asks).toEqual([]);
		expect(await t.tick()).toMatchObject({
			asked: t.pks[0],
			marked: true,
		});
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
		expect((await t.games.getByPk(t.pks[0]!))?.uniforms).toEqual(UNIFORMS);
		expect(t.marks()).toEqual([]);
	});

	it("S260 AC 2 follow-up never runs: the game is marked before the response", async () =>
	{
		const t = setup();
		await getDayDigest(t.deps, DATE);
		expect(t.background.pending.length).toBeGreaterThan(0);
		expect(t.marks()).toEqual(t.pks);
		expect(t.asks).toEqual([]);
	});

	it("S260 AC 2 owing nothing: a past, finished game with its uniforms and rule settings, no pick due and its play metrics is never marked, asks nothing late, and no pass tick asks it", async () =>
	{
		const t = setup({
			carries: {
				uniforms: UNIFORMS,
				ruleSettings: [],
				playMetrics: {
					atBats: [],
				},
			},
		});
		await getDayDigest(t.deps, DATE);
		await t.background.flush();
		expect(t.marks()).toEqual([]);
		expect(t.asks).toEqual([]);
		expect(t.count("games.markLateAsksOwed") + t.count("games.clearLateAsksOwed")).toBe(0);
		expect(await t.tick()).toMatchObject({
			asked: null,
		});
		expect(t.asks).toEqual([]);
	});

	it("S260 AC 2 owing only uniforms: marked, exactly 1 late ask", async () =>
	{
		const t = setup();
		await getDayDigest(t.deps, DATE);
		expect(t.marks()).toEqual(t.pks);
		await t.background.flush();
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
		expect(t.marks()).toEqual([]);
	});

	it("S260 AC 2 live game owing asks: never marked, and no pass tick asks it", async () =>
	{
		const t = setup({
			status: LIVE,
			date: "2026-11-15",
		});
		await getDayDigest(t.deps, "2026-11-15");
		expect(t.marks()).toEqual([]);
		await t.background.flush();
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
		t.asks.length = 0;
		expect(await t.tick()).toMatchObject({
			asked: null,
		});
		expect(t.asks).toEqual([]);
	});

	it("S260 AC 2 final today owing asks: never marked, since the next read that finds it stale asks again (not past, so not isPastFinishedGame)", async () =>
	{
		const t = setup({
			date: "2026-11-15",
		});
		await getDayDigest(t.deps, "2026-11-15");
		expect(t.marks()).toEqual([]);
		expect(t.count("games.markLateAsksOwed")).toBe(0);
		await t.background.flush();
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
	});

	it("S260 AC 2 past-date live game owing asks: never marked, since it isn't finished (not isPastFinishedGame)", async () =>
	{
		const t = setup({
			status: LIVE,
		});
		await getDayDigest(t.deps, DATE);
		expect(t.marks()).toEqual([]);
		expect(t.count("games.markLateAsksOwed")).toBe(0);
		await t.background.flush();
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
	});

	it("S260 AC 2 live day's digest: no mark or clear statement, so its statement count doesn't move", async () =>
	{
		const t = setup({
			status: LIVE,
			date: "2026-11-15",
			count: 3,
		});
		await getDayDigest(t.deps, "2026-11-15");
		await t.background.flush();
		expect(t.count("games.markLateAsksOwed")).toBe(0);
		expect(t.count("games.clearLateAsksOwed")).toBe(0);
	});

	it("S260 AC 2 every late ask runs out its limit: the late step ends, the mark stays, and one pass tick re-asks and clears it", async () =>
	{
		let hang = true;
		const t = setup({
			pickDue: true,
			uniforms: async () => (hang ? new Promise<GameUniforms | null>(() => undefined) : UNIFORMS),
			pick: async () => (hang ? new Promise<PlayerOfTheGame | null>(() => undefined) : PICK),
		});
		vi.useFakeTimers({
			toFake: ["setTimeout", "clearTimeout"],
		});
		await getDayDigest(t.deps, DATE);
		const flushed = t.background.flush();
		await vi.advanceTimersByTimeAsync(LATE_ASK_LIMIT_MS);
		await flushed;
		vi.useRealTimers();
		expect(t.marks()).toEqual(t.pks);
		hang = false;
		await t.tick();
		const stored = await t.games.getByPk(t.pks[0]!);
		expect(stored?.uniforms).toEqual(UNIFORMS);
		expect(stored?.playerOfTheGame).toEqual(PICK);
		expect(t.marks()).toEqual([]);
	});

	it("S260 AC 2 uniforms run out their limit inside askDueExtras while the pick answers: the pick is stored, the mark stays", async () =>
	{
		const t = setup({
			pickDue: true,
			uniforms: () => new Promise<GameUniforms | null>(() => undefined),
			pick: async () => PICK,
		});
		vi.useFakeTimers({
			toFake: ["setTimeout", "clearTimeout"],
		});
		await getDayDigest(t.deps, DATE);
		const flushed = t.background.flush();
		await vi.advanceTimersByTimeAsync(LATE_ASK_LIMIT_MS);
		await flushed;
		expect((await t.games.getByPk(t.pks[0]!))?.playerOfTheGame).toEqual(PICK);
		expect(t.marks()).toEqual(t.pks);
	});

	it("S260 AC 2 a late ask that throws counts as answered, since a failure can't be told from none: the mark is cleared", async () =>
	{
		const t = setup({
			uniforms: async () =>
			{
				throw new Error("MLB 503");
			},
		});
		await getDayDigest(t.deps, DATE);
		await t.background.flush();
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
		expect(t.marks()).toEqual([]);
	});

	it("S260 AC 2 a late ask whose client returns null, as a failing adapter does, counts as answered, since a failure can't be told from none: the mark is cleared", async () =>
	{
		const t = setup({
			uniforms: async () => null,
		});
		await getDayDigest(t.deps, DATE);
		await t.background.flush();
		expect(t.marks()).toEqual([]);
	});

	it("S260 AC 2 every owed ask answered with nothing new: no write, no new version, the mark cleared", async () =>
	{
		const t = setup({
			uniforms: async () => null,
		});
		await getDayDigest(t.deps, DATE);
		const version = (await t.games.getByPk(t.pks[0]!))?.version;
		const writes = t.count("games.upsertMany");
		await t.background.flush();
		expect(t.count("games.upsertMany")).toBe(writes);
		expect((await t.games.getByPk(t.pks[0]!))?.version).toBe(version);
		expect(t.marks()).toEqual([]);
	});

	it("S260 AC 2 a late write refused twice by newer stored versions: nothing written, the mark stays", async () =>
	{
		const t = setup();
		await getDayDigest(t.deps, DATE);
		// Another writer stores a newer version before each late write.
		t.log.beforeWrite = async (call) =>
		{
			if (call.repo !== "games" || call.method !== "upsertMany") return;
			const stored = (await t.games.getByPk(t.pks[0]!))!;
			await t.games.upsert({
				...stored,
				version: stored.version + 10,
			});
		};
		await t.background.flush();
		expect((await t.games.getByPk(t.pks[0]!))?.uniforms).toBeUndefined();
		expect(t.marks()).toEqual(t.pks);
	});

	it("S260 AC 2 one game's late write throwing: the batch's other games are cleared and the follow-up still reports the failure", async () =>
	{
		const t = setup({
			count: 3,
		});
		await getDayDigest(t.deps, DATE);
		const upsertMany = t.games.upsertMany.bind(t.games);
		t.games.upsertMany = async (batch) =>
		{
			if (batch.some((game) => game.gamePk === t.pks[1])) throw new Error("database down");
			return upsertMany(batch);
		};
		await t.background.flush();
		expect(t.marks()).toEqual([t.pks[1]]);
		expect(vi.mocked(console.error).mock.calls.some(([line, error]) => String(line).includes("failed") && String((error as Error).message).includes("late writes of 1 games failed"))).toBe(true);
	});

	it("S260 AC 2 MLB answering nothing: cleared after one re-ask, then no more asks over ten further reads and ten further ticks", async () =>
	{
		const t = setup({
			uniforms: async () => null,
		});
		await getDayDigest(t.deps, DATE);
		// Cut off: the re-ask is the pass's.
		expect(t.marks()).toEqual(t.pks);
		await t.tick();
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
		expect(t.marks()).toEqual([]);
		for (let i = 1; i <= 10; i++)
		{
			await getDayDigest(t.deps, DATE);
			await t.tick(new Date(LATER.getTime() + i * 60_000));
		}
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
	});

	it("S260 AC 2 a late write that lands: no mark is left and no pass tick re-asks", async () =>
	{
		const t = setup();
		await getDayDigest(t.deps, DATE);
		await t.background.flush();
		expect((await t.games.getByPk(t.pks[0]!))?.uniforms).toEqual(UNIFORMS);
		expect(t.marks()).toEqual([]);
		t.asks.length = 0;
		await t.tick();
		expect(t.asks).toEqual([]);
	});

	it("S260 AC 2 setting and clearing the mark: the game's version and served body are the same before and after, and no purge is asked for", async () =>
	{
		const t = setup({
			carries: {
				uniforms: UNIFORMS,
				ruleSettings: [],
				playMetrics: {
					atBats: [],
				},
			},
		});
		await getDayDigest(t.deps, DATE);
		await t.background.flush();
		t.stores.purger.calls.length = 0;
		const before = await readServedGame(t.stores, t.pks[0]!, NOW);
		await t.games.markLateAsksOwed(t.pks, NOW.toISOString());
		const marked = await readServedGame(t.stores, t.pks[0]!, NOW);
		await t.games.clearLateAsksOwed(t.pks, NOW.toISOString());
		expect(t.marks()).toEqual([]);
		expect(marked).toEqual(before);
		expect(await readServedGame(t.stores, t.pks[0]!, NOW)).toEqual(before);
		expect(t.stores.purger.calls).toEqual([]);
	});

	it("S260 AC 2 20-game cold past day: one mark statement before the response", async () =>
	{
		const t = setup({
			count: 20,
		});
		await getDayDigest(t.deps, DATE);
		expect(t.count("games.markLateAsksOwed")).toBe(1);
		expect(t.marks()).toEqual(t.pks);
		await t.background.flush();
		expect(t.count("games.clearLateAsksOwed")).toBe(1);
		expect(t.marks()).toEqual([]);
	});

	it("S260 AC 2 two racing ticks on one marked game: one ask", async () =>
	{
		const t = setup();
		await getDayDigest(t.deps, DATE);
		const [first, second] = await Promise.all([t.tick(), t.tick()]);
		expect([first.asked, second.asked].filter((gamePk) => gamePk !== null)).toEqual([t.pks[0]]);
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
	});

	it("S260 AC 2 a game marked after the walk has ended is re-asked once", async () =>
	{
		const t = setup();
		// The walk ends first: nothing is stored before its cutoff.
		expect(await t.tick(NOW)).toMatchObject({
			ended: true,
		});
		expect(t.stores.extrasRepair && (t.stores.extrasRepair as InMemoryExtrasRepairRepository).done).toBe(true);
		await getDayDigest(t.deps, DATE);
		expect(await t.tick()).toMatchObject({
			asked: t.pks[0],
			marked: true,
		});
		await t.tick(new Date(LATER.getTime() + LATE_ASKS_CLAIM_LEASE_MS * 2));
		expect(t.asks).toEqual([`uniforms ${t.pks[0]}`]);
	});
});
