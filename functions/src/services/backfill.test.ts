/**
 * The game backfill (S122) as a local download would run it, without the network: a counting
 * fake `MlbGameSources` over in-memory repositories for the walk, the resume and the give-up
 * rule, and `HttpMlbStatsClient` paced by `PoliteFetch` over the committed 823823 recordings
 * into PGlite — the same Postgres schema the local Docker database and Neon hold — for the store
 * path. No test reaches MLB.
 */
import { readFileSync } from "node:fs";
import {
	mkdtemp, readdir, readFile, rm, writeFile,
} from "node:fs/promises";
import { tmpdir } from "node:os";
import path from "node:path";
import type { FetchedGame } from "@bt/domain/game-state";
import type {
	GameRuleSetting, GameUniforms, PlayerOfTheGame, ScheduleDay, ScheduleGameSummary,
} from "@bt/domain/types";
import type { Unversioned } from "@bt/domain/versioning";
import { GIVE_UP_AFTER_DAYS, sourceGivenUpAt } from "@bt/domain/backfill";
import { addDays } from "@bt/domain/calendar-date";
import { parseLiveFeedResponse, parseScheduleResponse } from "@bt/mlb-api";
import type {
	GameProjectionRepository, GameRepository, GameStateRepository, MlbGameSources, ScheduleRepository,
} from "@bt/ports";
import {
	afterEach, describe, expect, it,
} from "vitest";
import { FIXTURES_ROOT, FixtureMlbStatsClient } from "../adapters/fixtures/mlb.js";
import { HttpMlbStatsClient } from "../adapters/http/mlb.js";
import {
	InMemoryGameProjectionRepository, InMemoryGameRepository, InMemoryPlayerFactsRepository, memoryScheduleStores,
} from "../adapters/memory/repos.js";
import {
	PostgresGameProjectionRepository, PostgresGameStateRepository, PostgresGameRepository, PostgresScheduleRepository,
} from "../adapters/postgres/repos.js";
import type {
	BackfillDeps, BackfillState, ExtraSource, ResumeStore,
} from "./backfill.js";
import {
	BACKFILL_REMAP_VERSION, REMAP_SAVE_EVERY_DAYS, runBackfill,
} from "./backfill.js";
import { fileResumeStore } from "./backfill-state.js";
import { switchGameState } from "./game-state.js";
import { ingestGame, unversionedGame } from "./ingest.js";
import { extractDuePlayerFacts, playerFactsDueQuery } from "./player-facts.js";
import { reusedPglites } from "../test/reused-pglite.js";
import {
	OLD_GAP_MS, PoliteFetch, RECENT_GAP_MS,
} from "./polite-fetch.js";

const NOW = () => new Date("2026-11-08T17:00:00.000Z");
const TEMPLATE_SUMMARY = (JSON.parse(readFileSync(path.join(FIXTURES_ROOT, "schedule-2026-09-05.json"), "utf8")) as { games: ScheduleGameSummary[] }).games
	.find((game) => game.gamePk === 823823)!;
const TEMPLATE_FEED = (await new FixtureMlbStatsClient().fetchGameFeed(823823)).game;

/**
 * The migrated database the recorded-day cases share (S223; `reusedPglites`), in place of one opened per case (~0.6 s
 * each). A case takes it reset to a newly migrated database with no rows, so no day or game one case stored is there for
 * the next and no state passes between tests.
 */
const databases = reusedPglites(1);

const dirs: string[] = [];
afterEach(async () =>
{
	await Promise.all(dirs.splice(0).map((dir) => rm(dir, {
		recursive: true,
		force: true,
	})));
});

type Status = { codedGameState: string;
	detailedState: string;
	abstractGameState: string; };
const FINAL: Status = {
	codedGameState: "F",
	detailedState: "Final",
	abstractGameState: "Final",
};
const LIVE: Status = {
	codedGameState: "I",
	detailedState: "In Progress",
	abstractGameState: "Live",
};

/** What every fake game wore (S101), unless the fake's `fails.uniforms` says it lists none. */
const WORN: GameUniforms = {
	home: [{
		code: "mia-home-jersey",
		text: "Marlins Home White Jersey",
		type: "shirt",
	}],
};

/** The rules every fake game was played under (S100), unless the fake's `fails.ruleSettings` says it lists none. */
const RULES: GameRuleSetting[] = [{
	name: "strikeZoneTopFactor",
	label: "Strike Zone Top",
	description: "Top of strike zone as a percentage of player height",
	value: 53.5,
	unit: "percent",
}];

/** Game `n` of `date`: a stable gamePk per day and slot. */
function pkOf(date: string, n: number): number
{
	return Number(date.replaceAll("-", "")) * 10 + n;
}

/**
 * A fake MLB: `gamesPerDay` games on each day, final unless `status` says otherwise, each
 * source answering unless its `fails` says it fails for that game. Every request is counted.
 */
class FakeMlb implements MlbGameSources
{
	readonly requests: string[] = [];
	status: (date: string, n: number) => Status = () => FINAL;
	/** Each game's `gameType` as MLB sends it (S167); `undefined` sends none, as before S167's mapping. */
	gameType: (date: string) => string | undefined = () => "R";
	fails: Partial<Record<ExtraSource | "feed" | "schedule", (gamePk: number, date: string) => boolean>> = {};

	constructor(private readonly gamesPerDay = 2) {}

	private dateOf(gamePk: number): string
	{
		const digits = String(Math.floor(gamePk / 10));
		return `${digits.slice(0, 4)}-${digits.slice(4, 6)}-${digits.slice(6, 8)}`;
	}

	private failing(kind: ExtraSource | "feed" | "schedule", gamePk: number, date: string): boolean
	{
		return this.fails[kind]?.(gamePk, date) ?? false;
	}

	count(kind: string, date?: string): number
	{
		return this.requests.filter((r) => r.startsWith(`${kind} `) && (date === undefined || r.includes(date))).length;
	}

	async fetchSchedule(date: string): Promise<Unversioned<ScheduleDay>>
	{
		this.requests.push(`schedule ${date}`);
		if (this.failing("schedule", 0, date)) throw new Error("MLB Stats API 500");
		return {
			date,
			fetchedAt: NOW().toISOString(),
			windowMode: "cache",
			games: Array.from({
				length: this.gamesPerDay,
			}, (_, n) =>
			{
				const { gameType: _template, ...game } = TEMPLATE_SUMMARY;
				const gameType = this.gameType(date);
				return {
					...game,
					...(gameType === undefined ? {} : {
						gameType,
					}),
					gamePk: pkOf(date, n),
					officialDate: date,
					gameDate: `${date}T23:05:00Z`,
					status: this.status(date, n),
				};
			}),
		};
	}

	async fetchGameFeed(gamePk: number): Promise<FetchedGame>
	{
		const date = this.dateOf(gamePk);
		this.requests.push(`feed ${gamePk} ${date}`);
		if (this.failing("feed", gamePk, date)) throw new Error("MLB Stats API 404");
		return {
			game: {
				...TEMPLATE_FEED,
				gamePk,
				gameDate: date,
				officialDate: date,
				status: this.status(date, gamePk % 10),
			},
		};
	}

	async fetchGameEditorial(gamePk: number)
	{
		const date = this.dateOf(gamePk);
		this.requests.push(`content ${gamePk} ${date}`);
		return this.failing("content", gamePk, date) ? null : {
			highlights: [],
			recap: {
				headline: `Recap ${gamePk}`,
			} as never,
		};
	}

	async fetchPlayMetrics(gamePk: number)
	{
		const date = this.dateOf(gamePk);
		this.requests.push(`playMetrics ${gamePk} ${date}`);
		return this.failing("playMetrics", gamePk, date) ? null : {
			gamePk,
			atBats: [],
		} as never;
	}

	async fetchGameGraphContent(gamePk: number)
	{
		const date = this.dateOf(gamePk);
		this.requests.push(`graphContent ${gamePk} ${date}`);
		return this.failing("graphContent", gamePk, date) ? null : {
			videoPlayRefs: [],
			relatedArticles: [],
		};
	}

	/** No game here is due a pick (its feed never says so), so this is never asked; see `PickedMlb` (S99). */
	async fetchPlayerOfTheGame(): Promise<PlayerOfTheGame | null>
	{
		return null;
	}

	/** The uniforms (S101), one home jersey per game, counted like the other extras and failing by `fails.uniforms`. */
	async fetchGameUniforms(gamePk: number): Promise<GameUniforms | null>
	{
		const date = this.dateOf(gamePk);
		this.requests.push(`uniforms ${gamePk} ${date}`);
		return this.failing("uniforms", gamePk, date) ? null : WORN;
	}

	/** The rule settings (S100), counted like the other extras and failing by `fails.ruleSettings`. */
	async fetchGameRuleSettings(gamePk: number): Promise<GameRuleSetting[] | null>
	{
		const date = this.dateOf(gamePk);
		this.requests.push(`ruleSettings ${gamePk} ${date}`);
		return this.failing("ruleSettings", gamePk, date) ? null : RULES;
	}
}

/** The fake with every feed due a player of the game (S99), its pick asked and counted as `pick <gamePk>`. */
class PickedMlb extends FakeMlb
{
	override async fetchGameFeed(gamePk: number): Promise<FetchedGame>
	{
		return {
			...await super.fetchGameFeed(gamePk),
			playerOfTheGameDue: true,
		};
	}

	override async fetchPlayerOfTheGame(gamePk?: number): Promise<PlayerOfTheGame | null>
	{
		this.requests.push(`pick ${gamePk}`);
		return {
			media: {
				playerId: 666171,
				teamId: 112,
				summary: "1.2 IP, 0 ER, K, BB",
				winProbabilityAdded: 40.7,
			},
		};
	}
}

/** Repositories that count their writes. */
type Counted = { schedules: ScheduleRepository;
	games: GameRepository;
	projections: GameProjectionRepository;
	gameStates: GameStateRepository;
	writes: string[]; };

function counted(base: { schedules: ScheduleRepository;
	games: GameRepository;
	projections: GameProjectionRepository;
	gameStates: GameStateRepository; }, failProjectionFor?: number): Counted
{
	const writes: string[] = [];
	let failed = false;
	return {
		writes,
		schedules: {
			getByDate: (date) => base.schedules.getByDate(date),
			getWithServedBase: (date) => base.schedules.getWithServedBase(date),
			listGameCounts: (from, to) => base.schedules.listGameCounts(from, to),
			listScheduleMonthChecks: (from, to) => base.schedules.listScheduleMonthChecks(from, to),
			recordScheduleMonthCheck: (month, checkedAt) => base.schedules.recordScheduleMonthCheck(month, checkedAt),
			claimScheduleMonth: (month, at) => base.schedules.claimScheduleMonth(month, at),
			holdScheduleMonth: (month, at) => base.schedules.holdScheduleMonth(month, at),
			listGameListings: (gamePks, from, to) => base.schedules.listGameListings(gamePks, from, to),
			upsert: async (day) =>
			{
				writes.push(`schedule ${day.date}`);
				return base.schedules.upsert(day);
			},
		},
		gameStates: base.gameStates,
		games: {
			getByPk: (pk) => base.games.getByPk(pk),
			hasHighlight: (pk, mediaId) => base.games.hasHighlight(pk, mediaId),
			getStateFields: (pks) => base.games.getStateFields(pks),
			listByDate: (date) => base.games.listByDate(date),
			listRecheckCandidates: (from, to) => base.games.listRecheckCandidates(from, to),
			claimGameRecheck: (pk, at) => base.games.claimGameRecheck(pk, at),
			recordGameRecheck: (pk, at) => base.games.recordGameRecheck(pk, at),
			holdGameRecheck: (pk, at) => base.games.holdGameRecheck(pk, at),
			markLateAsksOwed: (pks, at) => base.games.markLateAsksOwed(pks, at),
			clearLateAsksOwed: (pks, at) => base.games.clearLateAsksOwed(pks, at),
			claimLateAsksOwed: (at) => base.games.claimLateAsksOwed(at),
			upsert: async (game) =>
			{
				writes.push(`game ${game.gamePk}`);
				await base.games.upsert(game);
			},
			getMany: (pks) => base.games.getMany(pks),
			upsertMany: async (games) =>
			{
				for (const game of games) writes.push(`game ${game.gamePk}`);
				return base.games.upsertMany(games);
			},
		},
		projections: {
			getByPk: (pk) => base.projections.getByPk(pk),
			upsert: async (projection) =>
			{
				if (projection.header.gamePk === failProjectionFor && !failed)
				{
					failed = true;
					throw new Error("killed between the snapshot and projection writes");
				}
				writes.push(`projection ${projection.header.gamePk}`);
				await base.projections.upsert(projection);
			},
			upsertMany: async (projections) =>
			{
				for (const projection of projections)
				{
					if (projection.header.gamePk === failProjectionFor && !failed)
					{
						failed = true;
						throw new Error("killed between the snapshot and projection writes");
					}
					writes.push(`projection ${projection.header.gamePk}`);
				}
				return base.projections.upsertMany(projections);
			},
		},
	};
}

function memoryRepos()
{
	return {
		...memoryScheduleStores(),
		games: new InMemoryGameRepository(),
		projections: new InMemoryGameProjectionRepository(),
	};
}

/** A resume store held in memory, shared across runs like the file. */
function memoryStore(): ResumeStore & { saved: BackfillState | undefined }
{
	const store = {
		saved: undefined as BackfillState | undefined,
		async load(): Promise<BackfillState>
		{
			return structuredClone(store.saved ?? {
				sources: {},
			});
		},
		async save(state: BackfillState): Promise<void>
		{
			store.saved = structuredClone(state);
		},
	};
	return store;
}

function deps(mlb: MlbGameSources, repos: Counted, state: ResumeStore, extra: Partial<BackfillDeps> = {}): BackfillDeps
{
	return {
		mlb,
		schedules: repos.schedules,
		games: repos.games,
		projections: repos.projections,
		gameStates: repos.gameStates,
		state,
		now: NOW,
		...extra,
	};
}

/** An abort signal that fires once `days` days have been visited (read off the pacer hook). */
function stopAfter(days: number): Pick<BackfillDeps, "signal" | "pace">
{
	const controller = new AbortController();
	let seen = 0;
	return {
		signal: controller.signal,
		pace: () =>
		{
			if (++seen >= days) controller.abort();
		},
	};
}

const JULY = {
	from: "2026-07-01",
	to: "2026-07-10",
};

describe("runBackfill (S122)", () =>
{
	it("off-season: days from November 15 through February 15 make no request", async () =>
	{
		const mlb = new FakeMlb(1);
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore()), {
			from: "2025-11-13",
			to: "2026-02-17",
		});
		expect(mlb.requests.filter((r) => r.startsWith("schedule")).map((r) => r.slice(9))).toEqual(["2026-02-17", "2026-02-16", "2025-11-14", "2025-11-13"]);
		expect(result.days).toBe(4);
	});

	it("newest: walks newest to oldest", async () =>
	{
		const mlb = new FakeMlb(1);
		await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore()), JULY);
		const days = mlb.requests.filter((r) => r.startsWith("schedule")).map((r) => r.slice(9));
		expect(days).toHaveLength(10);
		expect(days).toEqual([...days].sort().reverse());
		expect(days[0]).toBe("2026-07-10");
	});

	it("second run: a day already complete asks MLB nothing and writes nothing", async () =>
	{
		const mlb = new FakeMlb();
		const repos = counted(memoryRepos());
		const first = await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(first.gamesStored).toBe(20);
		expect(first.incomplete).toEqual([]);
		expect(mlb.requests).toHaveLength(10 + 20 * 6);
		mlb.requests.length = 0;
		repos.writes.length = 0;
		const second = await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(mlb.requests).toEqual([]);
		expect(repos.writes).toEqual([]);
		expect(second.alreadyComplete).toBe(10);
		expect(second.gamesStored).toBe(0);
	});

	it("repairs: a stop between a game's snapshot and projection writes is finished from the stored snapshot, with no MLB request", async () =>
	{
		const mlb = new FakeMlb();
		const base = memoryRepos();
		const victim = pkOf("2026-07-05", 1);
		await expect(runBackfill(deps(mlb, counted(base, victim), memoryStore()), JULY)).rejects.toThrow("killed");
		expect(await base.games.getByPk(victim)).not.toBeNull();
		expect(await base.projections.getByPk(victim)).toBeNull();

		const feedsBefore = mlb.count("feed", String(victim));
		const result = await runBackfill(deps(mlb, counted(base), memoryStore()), JULY);
		expect(mlb.count("feed", String(victim))).toBe(feedsBefore);
		expect(result.repaired).toBe(1);
		expect((await base.projections.getByPk(victim))?.header.version).toBe((await base.games.getByPk(victim))?.version);
		expect(result.incomplete).toEqual([]);

		// A projection older than its snapshot is repaired the same way.
		const snapshot = (await base.games.getByPk(victim))!;
		await base.games.upsert({
			...snapshot,
			version: snapshot.version + 1,
		});
		mlb.requests.length = 0;
		const again = await runBackfill(deps(mlb, counted(base), memoryStore()), JULY);
		expect(mlb.requests).toEqual([]);
		expect(again.repaired).toBe(1);
		expect((await base.projections.getByPk(victim))?.header.version).toBe(snapshot.version + 1);
	});

	it("unsettled: a day with a game not yet settled is checked again on the next run, until it settles", async () =>
	{
		const mlb = new FakeMlb();
		mlb.status = (date, n) => date === "2026-07-10" && n === 1 ? LIVE : FINAL;
		const repos = counted(memoryRepos());
		const first = await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(first.incomplete).toEqual(["2026-07-10"]);
		expect(mlb.count("feed", String(pkOf("2026-07-10", 1)))).toBe(0);

		mlb.requests.length = 0;
		await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(mlb.requests).toEqual(["schedule 2026-07-10"]);

		mlb.status = () => FINAL;
		mlb.requests.length = 0;
		const settled = await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(settled.incomplete).toEqual([]);
		expect(mlb.count("schedule")).toBe(1);
		expect(mlb.count("feed")).toBe(1);

		mlb.requests.length = 0;
		await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(mlb.requests).toEqual([]);
	});

	it("S150 moved: a day listing a suspended game that has since moved to another day is settled, and isn't asked about again", async () =>
	{
		const mlb = new FakeMlb();
		const suspended = {
			codedGameState: "U",
			detailedState: "Suspended",
			abstractGameState: "Live",
		};
		mlb.status = (date, n) => date === "2026-07-10" && n === 1 ? suspended : FINAL;
		const repos = counted(memoryRepos());
		// The game's row already belongs to the day it was resumed and finished on.
		await switchGameState(repos, [{
			gamePk: pkOf("2026-07-10", 1),
			source: "schedule",
			state: {
				status: FINAL,
				linescore: null,
				live: null,
			},
			officialDate: "2026-07-11",
			startTime: "2026-07-11T17:05:00Z",
		}], NOW());
		const first = await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(first.incomplete).toEqual([]);
		mlb.requests.length = 0;
		await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(mlb.requests).toEqual([]);
	});

	it("resumes: a run stopped part-way picks up at the first incomplete day, and both runs ask what one clean run asks", async () =>
	{
		const clean = new FakeMlb();
		await runBackfill(deps(clean, counted(memoryRepos()), memoryStore()), JULY);

		const mlb = new FakeMlb();
		const repos = counted(memoryRepos());
		const state = memoryStore();
		const stopped = await runBackfill(deps(mlb, repos, state, stopAfter(4)), JULY);
		expect(stopped.stopped).toBe(true);
		expect(stopped.days).toBe(4);
		const firstRun = mlb.requests.length;
		const resumed = await runBackfill(deps(mlb, repos, state), JULY);
		expect(resumed.alreadyComplete).toBe(4);
		expect(mlb.requests.slice(firstRun).filter((r) => r.startsWith("schedule"))[0]).toBe("schedule 2026-07-06");
		expect(mlb.requests).toHaveLength(clean.requests.length);
		expect([...mlb.requests].sort()).toEqual([...clean.requests].sort());

		// An MLB error on a day leaves it for the next run, which asks only for it.
		const flaky = new FakeMlb();
		flaky.fails.schedule = (_pk, date) => date === "2026-07-03" && flaky.count("schedule", date) === 1;
		const flakyRepos = counted(memoryRepos());
		const withError = await runBackfill(deps(flaky, flakyRepos, memoryStore()), JULY);
		expect(withError.incomplete).toEqual(["2026-07-03"]);
		flaky.requests.length = 0;
		await runBackfill(deps(flaky, flakyRepos, memoryStore()), JULY);
		expect(flaky.count("schedule")).toBe(1);
		expect(flaky.count("schedule", "2026-07-03")).toBe(1);
	});

	it("revisits: a run that asks again only for days it already counted saves no resume state", async () =>
	{
		const mlb = new FakeMlb();
		// Each day's second game has no live feed on the first run, so every day is counted but left incomplete.
		mlb.fails.feed = (pk) => pk % 10 === 1;
		const repos = counted(memoryRepos());
		const state = memoryStore();
		await runBackfill(deps(mlb, repos, state), JULY);
		expect(sourceGivenUpAt(state.saved?.sources.content)).toBeUndefined();
		expect(state.saved?.sources.content?.stretches).toHaveLength(1);
		mlb.fails.feed = undefined;
		let saves = 0;
		const second = await runBackfill(deps(mlb, repos, {
			load: () => state.load(),
			save: async (saved) =>
			{
				saves++;
				await state.save(saved);
			},
		}), JULY);
		// Each day's second game is fetched now and every source answers for it, but every day was already counted.
		expect(second.incomplete).toEqual([]);
		expect(mlb.count("content", "2026-07-01")).toBe(2);
		expect(saves).toBe(0);
	});

	it("gives up a source after 14 consecutive failed days of games, asking it for no older day; a day with any success resets the count", async () =>
	{
		const mlb = new FakeMlb();
		// Content fails for every game from 2026-07-25 back, except one game on 07-20.
		mlb.fails.content = (pk, date) => date <= "2026-07-25" && pk !== pkOf("2026-07-20", 0);
		const lines: string[] = [];
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore(), {
			log: (line) => lines.push(line),
		}), {
			from: "2026-06-01",
			to: "2026-07-31",
		});
		// 07-25 … 07-21 fail (5), 07-20 resets, then 07-19 back: the 14th failed day is 07-06.
		const givenUpAt = addDays("2026-07-19", -(GIVE_UP_AFTER_DAYS - 1));
		expect(result.givenUp).toEqual({
			content: givenUpAt,
		});
		expect(mlb.count("content", givenUpAt)).toBe(2);
		expect(mlb.requests.filter((r) => r.startsWith("content") && r.slice(-10) < givenUpAt)).toEqual([]);
		// The other sources kept answering and are still asked for the oldest day.
		expect(mlb.count("playMetrics", "2026-06-01")).toBe(2);
		expect(mlb.count("graphContent", "2026-06-01")).toBe(2);
		expect(lines.join("\n")).toContain(`${givenUpAt}: gave up content after 14 days`);
	});

	it("S101 uniforms: a day with none asks each game once, and 14 such days in a row give uniforms up for every older day", async () =>
	{
		const mlb = new FakeMlb();
		mlb.fails.uniforms = () => true;
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore()), {
			from: "2026-07-01",
			to: "2026-07-20",
		});
		// One ask per game, in the game's fetch: the write (`ingestGame`) asks nothing more.
		expect(mlb.count("uniforms", "2026-07-20")).toBe(2);
		const givenUpAt = addDays("2026-07-20", -(GIVE_UP_AFTER_DAYS - 1));
		expect(result.givenUp).toEqual({
			uniforms: givenUpAt,
		});
		expect(mlb.requests.filter((r) => r.startsWith("uniforms") && r.slice(-10) < givenUpAt)).toEqual([]);
		expect(mlb.count("uniforms")).toBe(2 * GIVE_UP_AFTER_DAYS);
	});

	it("S101 uniforms: a day where they answer resets the stretch, and the answering game is stored with them", async () =>
	{
		const mlb = new FakeMlb();
		mlb.fails.uniforms = (pk, date) => date <= "2026-07-25" && pk !== pkOf("2026-07-20", 0);
		const repos = counted(memoryRepos());
		const result = await runBackfill(deps(mlb, repos, memoryStore()), {
			from: "2026-07-01",
			to: "2026-07-31",
		});
		// 07-25 … 07-21 fail (5), 07-20 resets, then 07-19 back: the 14th failed day is 07-06.
		expect(result.givenUp).toEqual({
			uniforms: addDays("2026-07-19", -(GIVE_UP_AFTER_DAYS - 1)),
		});
		expect(mlb.count("uniforms", "2026-07-07")).toBe(2);
		expect((await repos.games.getByPk(pkOf("2026-07-20", 0)))?.uniforms).toEqual(WORN);
		expect((await repos.games.getByPk(pkOf("2026-07-31", 0)))?.uniforms).toEqual(WORN);
	});

	it("S101 uniforms: games stored in play with their uniforms are not asked again, and their day doesn't count toward a give-up", async () =>
	{
		const mlb = new FakeMlb();
		mlb.fails.uniforms = () => true;
		const repos = counted(memoryRepos());
		const day = "2026-07-10";
		for (const n of [0, 1])
		{
			await ingestGame(repos, {
				...TEMPLATE_FEED,
				gamePk: pkOf(day, n),
				gameDate: day,
				officialDate: day,
				status: LIVE,
				uniforms: WORN,
				fetchedAt: NOW().toISOString(),
				windowMode: "cache",
			});
		}
		const state = memoryStore();
		const result = await runBackfill(deps(mlb, repos, state), {
			from: day,
			to: day,
		});
		expect(mlb.count("feed", day)).toBe(2);
		expect(mlb.count("uniforms")).toBe(0);
		expect(state.saved?.sources.uniforms).toBeUndefined();
		expect(result.gamesStored).toBe(2);
		expect((await repos.games.getByPk(pkOf(day, 0)))?.uniforms).toEqual(WORN);
	});

	it("S100 AC 5 backfill: each game's rule settings are asked once in its fetch and stored, and 14 days with none give the source up", async () =>
	{
		const answering = new FakeMlb();
		const repos = counted(memoryRepos());
		await runBackfill(deps(answering, repos, memoryStore()), {
			from: "2026-07-20",
			to: "2026-07-20",
		});
		// One ask per game, in the game's fetch: the write (`ingestGame`) asks nothing more.
		expect(answering.count("ruleSettings", "2026-07-20")).toBe(2);
		expect((await repos.games.getByPk(pkOf("2026-07-20", 0)))?.ruleSettings).toEqual(RULES);

		const mlb = new FakeMlb();
		mlb.fails.ruleSettings = () => true;
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore()), {
			from: "2026-07-01",
			to: "2026-07-20",
		});
		const givenUpAt = addDays("2026-07-20", -(GIVE_UP_AFTER_DAYS - 1));
		expect(result.givenUp).toEqual({
			ruleSettings: givenUpAt,
		});
		expect(mlb.requests.filter((r) => r.startsWith("ruleSettings") && r.slice(-10) < givenUpAt)).toEqual([]);
		expect(mlb.count("ruleSettings")).toBe(2 * GIVE_UP_AFTER_DAYS);
		// The uniforms kept answering and are still asked for the oldest day.
		expect(mlb.count("uniforms", "2026-07-01")).toBe(2);
	});

	it("S100 AC 5 backfill: games stored in play with their rule settings are not asked them again, and their day doesn't count toward a give-up", async () =>
	{
		const mlb = new FakeMlb();
		mlb.fails.ruleSettings = () => true;
		const repos = counted(memoryRepos());
		const day = "2026-07-10";
		for (const n of [0, 1])
		{
			await ingestGame(repos, {
				...TEMPLATE_FEED,
				gamePk: pkOf(day, n),
				gameDate: day,
				officialDate: day,
				status: LIVE,
				ruleSettings: RULES,
				fetchedAt: NOW().toISOString(),
				windowMode: "cache",
			});
		}
		const state = memoryStore();
		await runBackfill(deps(mlb, repos, state), {
			from: day,
			to: day,
		});
		expect(mlb.count("ruleSettings")).toBe(0);
		expect(state.saved?.sources.ruleSettings).toBeUndefined();
		expect((await repos.games.getByPk(pkOf(day, 0)))?.ruleSettings).toEqual(RULES);
	});

	it("split run: a streak survives a stop, so 13 failed days then a resume gives up after the next failed day", async () =>
	{
		const mlb = new FakeMlb();
		mlb.fails.graphContent = () => true;
		const repos = counted(memoryRepos());
		const state = memoryStore();
		const range = {
			from: "2026-06-01",
			to: "2026-07-31",
		};
		const first = await runBackfill(deps(mlb, repos, state, stopAfter(13)), range);
		expect(first.days).toBe(13);
		expect(first.givenUp).toEqual({});
		expect(state.saved?.sources.graphContent).toEqual({
			stretches: [{
				newest: "2026-07-31",
				oldest: "2026-07-19",
				streak: 13,
				newestStreak: 13,
				allFailed: true,
				givenUp: false,
			}],
		});
		const before = mlb.count("graphContent");
		const second = await runBackfill(deps(mlb, repos, state), range);
		expect(second.givenUp).toEqual({
			graphContent: "2026-07-18",
		});
		expect(mlb.count("graphContent") - before).toBe(2);
		expect(sourceGivenUpAt(state.saved?.sources.graphContent)).toBe("2026-07-18");
	});

	it("two runs over ranges that don't touch: a newer range after a give-up counts its own streak and gives the source up again", async () =>
	{
		const mlb = new FakeMlb();
		mlb.fails.content = () => true;
		const state = memoryStore();
		const older = await runBackfill(deps(mlb, counted(memoryRepos()), state), {
			from: "2026-06-01",
			to: "2026-06-30",
		});
		expect(older.givenUp).toEqual({
			content: "2026-06-17",
		});
		mlb.requests.length = 0;
		const lines: string[] = [];
		const newer = await runBackfill(deps(mlb, counted(memoryRepos()), state, {
			log: (line) => lines.push(line),
		}), {
			from: "2026-07-01",
			to: "2026-07-31",
		});
		const gaveUp = lines.filter((line) => line.includes("gave up content"));
		expect(gaveUp).toHaveLength(1);
		expect(gaveUp[0]).toMatch(/^2026-07-18: /);
		// Content is asked for 07-31 … 07-18 (14 days, two games each) and for no older day of the newer range.
		expect(newer.givenUp).toEqual({
			content: "2026-07-18",
		});
		expect(mlb.count("content")).toBe(GIVE_UP_AFTER_DAYS * 2);
		expect(mlb.count("content", "2026-07-17")).toBe(0);
	});

	it("a newer range with fewer than 14 failed days keeps the earlier give-up and reports no new one", async () =>
	{
		const mlb = new FakeMlb();
		mlb.fails.content = () => true;
		const state = memoryStore();
		await runBackfill(deps(mlb, counted(memoryRepos()), state), {
			from: "2026-06-01",
			to: "2026-06-30",
		});
		const lines: string[] = [];
		const newer = await runBackfill(deps(mlb, counted(memoryRepos()), state, {
			log: (line) => lines.push(line),
		}), {
			from: "2026-07-20",
			to: "2026-07-31",
		});
		expect(newer.givenUp).toEqual({
			content: "2026-06-17",
		});
		expect(lines.filter((line) => line.includes("gave up"))).toEqual([]);
		expect(mlb.count("content", "2026-07-20")).toBe(2);
	});

	it("a day whose schedule MLB didn't serve is walked but not counted: it neither breaks nor adds to the streak", async () =>
	{
		const mlb = new FakeMlb();
		mlb.fails.content = () => true;
		mlb.fails.schedule = (_pk, date) => date === "2026-07-25";
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore()), {
			from: "2026-06-01",
			to: "2026-07-31",
		});
		// 07-31 … 07-26 and 07-24 … 07-17 are the 14 failed days of games.
		expect(result.givenUp).toEqual({
			content: "2026-07-17",
		});
		expect(result.incomplete).toEqual(["2026-07-25"]);
	});

	it("live feed: a game whose feed fails is never given up; its day stays incomplete and is retried next run", async () =>
	{
		const mlb = new FakeMlb(1);
		mlb.fails.feed = () => true;
		const repos = counted(memoryRepos());
		const range = {
			from: "2026-06-01",
			to: "2026-07-31",
		};
		const first = await runBackfill(deps(mlb, repos, memoryStore()), range);
		expect(first.incomplete).toHaveLength(61);
		expect(first.givenUp).toEqual({});
		expect(mlb.count("feed", "2026-06-01")).toBe(1);
		// No feed, so the extras were never asked and nothing counted toward their streaks.
		expect(mlb.count("content")).toBe(0);

		mlb.fails.feed = undefined;
		mlb.requests.length = 0;
		const second = await runBackfill(deps(mlb, repos, memoryStore()), range);
		expect(second.incomplete).toEqual([]);
		expect(mlb.count("feed")).toBe(61);
		expect(mlb.count("schedule")).toBe(0);
	});

	it("resume file: kept per database host and name, so a resumed run doesn't re-probe a given-up source and another database starts fresh", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const local = {
			host: "localhost",
			name: "bt",
		};
		const range = {
			from: "2026-06-01",
			to: "2026-07-31",
		};
		const mlb = new FakeMlb(1);
		mlb.fails.content = () => true;
		await runBackfill(deps(mlb, counted(memoryRepos()), fileResumeStore(dir, local), stopAfter(20)), range);
		expect(await readdir(dir)).toEqual(["localhost--bt.json"]);
		const saved = JSON.parse(await readFile(path.join(dir, "localhost--bt.json"), "utf8")) as BackfillState & { database: unknown };
		expect(saved.database).toEqual(local);
		expect(sourceGivenUpAt(saved.sources.content)).toBe("2026-07-18");

		// Resumed against the same database (fresh repos stand in for days not yet stored): no content request at or before 07-18.
		mlb.requests.length = 0;
		await runBackfill(deps(mlb, counted(memoryRepos()), fileResumeStore(dir, local)), {
			from: "2026-07-01",
			to: "2026-07-18",
		});
		expect(mlb.count("content")).toBe(0);

		// Another database has its own file and asks content again.
		mlb.requests.length = 0;
		await runBackfill(deps(mlb, counted(memoryRepos()), fileResumeStore(dir, {
			host: "localhost",
			name: "bt_other",
		})), {
			from: "2026-07-17",
			to: "2026-07-18",
		});
		expect(mlb.count("content")).toBe(2);
		expect((await readdir(dir)).sort()).toEqual(["localhost--bt.json", "localhost--bt_other.json"]);
	});

	it("resume file: an empty, unreadable or misshapen file fails naming the file to delete", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		const file = path.join(dir, "localhost--bt.json");
		// Each bad stretch is a good one with one thing wrong, so the check it trips is the one named.
		const good = {
			newest: "2026-07-31",
			oldest: "2026-07-01",
			streak: 1,
			newestStreak: 0,
			allFailed: false,
			givenUp: false,
		};
		const stretches = (...list: unknown[]) => JSON.stringify({
			sources: {
				content: {
					stretches: list,
				},
			},
		});
		const old = (streak: Record<string, unknown>) => JSON.stringify({
			sources: {
				content: streak,
			},
		});
		const { allFailed: _allFailed, ...noAllFailed } = good;
		const { newestStreak: _newestStreak, ...noNewestStreak } = good;
		const { givenUp: _givenUp, ...noGivenUp } = good;
		for (const text of ["", "{nope", "[]", "{\"sources\":{\"content\":{\"streak\":\"x\"}}}", "{\"sources\":{\"videos\":{\"streak\":1}}}", "{\"sources\":{\"content\":{\"streak\":1,\"givenUpAt\":\"2026-02-30\"}}}",
			"{\"sources\":{\"content\":{\"stretches\":\"x\"}}}", stretches(1),
			stretches({
				...good,
				newest: "x",
			}), stretches({
				...good,
				newest: "2026-06-30",
			}), stretches({
				...good,
				streak: -1,
			}), stretches({
				...good,
				newestStreak: 1.5,
			}), stretches(noAllFailed), stretches(noNewestStreak), stretches(noGivenUp),
			stretches({
				...good,
				streak: 0,
				newestStreak: 0,
				allFailed: true,
			}), stretches({
				...good,
				streak: 3,
				newestStreak: 2,
				allFailed: true,
			}), stretches({
				...good,
				streak: GIVE_UP_AFTER_DAYS,
			}), stretches({
				...good,
				newestStreak: GIVE_UP_AFTER_DAYS,
			}), stretches(good, {
				...good,
				newest: "2026-07-15",
				oldest: "2026-06-20",
			}), stretches(good, {
				...good,
				newest: "2026-07-01",
				oldest: "2026-06-20",
			}),
			old({
				streak: 14,
				givenUpAt: "2026-07-18",
			}), old({
				streak: 14,
				lastCountedDay: "2026-07-17",
				givenUpAt: "2026-07-18",
			}), old({
				streak: 3,
				lastCountedDay: "2026-07-18",
				givenUpAt: "2026-07-18",
			}), old({
				streak: 14,
				lastCountedDay: "2026-07-18",
			})])
		{
			await writeFile(file, text);
			await expect(fileResumeStore(dir, target).load(), text).rejects.toThrow(`${file} is not a readable backfill resume file`);
			await expect(fileResumeStore(dir, target).load(), text).rejects.toThrow("delete it");
		}
	});

	it("resume file: a file saved before streaks were kept per stretch still loads, as one stretch at its last counted day", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		await writeFile(path.join(dir, "localhost--bt.json"), JSON.stringify({
			sources: {
				content: {
					streak: 13,
					lastCountedDay: "2026-07-19",
				},
				playMetrics: {
					streak: 14,
					lastCountedDay: "2026-07-18",
					givenUpAt: "2026-07-18",
				},
				graphContent: {
					streak: 0,
				},
			},
		}));
		expect((await fileResumeStore(dir, target).load()).sources).toEqual({
			content: {
				stretches: [{
					newest: "2026-07-19",
					oldest: "2026-07-19",
					streak: 13,
					newestStreak: 0,
					allFailed: false,
					givenUp: false,
				}],
			},
			playMetrics: {
				stretches: [{
					newest: "2026-07-18",
					oldest: "2026-07-18",
					streak: 14,
					newestStreak: 0,
					allFailed: false,
					givenUp: true,
				}],
			},
			graphContent: {
				stretches: [],
			},
		});
	});

	it("old resume file: a give-up saved in the old shape still holds for older days, and a newer range gives the source up again", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		await writeFile(path.join(dir, "localhost--bt.json"), JSON.stringify({
			sources: {
				content: {
					streak: 14,
					lastCountedDay: "2026-06-17",
					givenUpAt: "2026-06-17",
				},
			},
		}));
		const mlb = new FakeMlb();
		mlb.fails.content = () => true;
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), fileResumeStore(dir, target)), {
			from: "2026-06-10",
			to: "2026-07-31",
		});
		expect(result.givenUp).toEqual({
			content: "2026-07-18",
		});
		expect(mlb.count("content")).toBe(GIVE_UP_AFTER_DAYS * 2);
	});

	it("old resume file: the owner's shape (streak 0 at 2026-09-01) doesn't stop a newer range from counting and giving up", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		await writeFile(path.join(dir, "localhost--bt.json"), JSON.stringify({
			sources: Object.fromEntries(["content", "playMetrics", "graphContent"].map((source) => [source, {
				streak: 0,
				lastCountedDay: "2026-09-01",
			}])),
		}));
		const mlb = new FakeMlb();
		mlb.fails.graphContent = () => true;
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), fileResumeStore(dir, target)), {
			from: "2026-09-10",
			to: "2026-10-10",
		});
		expect(result.givenUp).toEqual({
			graphContent: "2026-09-27",
		});
	});

	it("old resume file: a resume that recounts days above an old streak of 13 doesn't add them to it", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		await writeFile(path.join(dir, "localhost--bt.json"), JSON.stringify({
			sources: {
				content: {
					streak: 13,
					lastCountedDay: "2026-07-19",
				},
			},
		}));
		// Fresh repos: 07-31 … 07-20, which the old run counted, are incomplete and asked again.
		const mlb = new FakeMlb();
		mlb.fails.content = () => true;
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), fileResumeStore(dir, target)), {
			from: "2026-07-01",
			to: "2026-07-31",
		});
		expect(result.givenUp).toEqual({
			content: "2026-07-18",
		});
		expect(mlb.count("content", "2026-07-18")).toBe(2);
	});

	it("old resume file: a plain resume from an old streak of 13 gives up on the next failed day", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		const mlb = new FakeMlb();
		mlb.fails.content = () => true;
		const repos = counted(memoryRepos());
		const range = {
			from: "2026-06-01",
			to: "2026-07-31",
		};
		// The first run stores 07-31 … 07-19; its streak is then written as an old file would have held it.
		await runBackfill(deps(mlb, repos, memoryStore(), stopAfter(13)), range);
		await writeFile(path.join(dir, "localhost--bt.json"), JSON.stringify({
			sources: {
				content: {
					streak: 13,
					lastCountedDay: "2026-07-19",
				},
			},
		}));
		mlb.requests.length = 0;
		const resumed = await runBackfill(deps(mlb, repos, fileResumeStore(dir, target)), range);
		expect(resumed.givenUp).toEqual({
			content: "2026-07-18",
		});
		expect(mlb.count("content")).toBe(2);
	});

	it("resume file: stretches saved oldest first load newest first", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		const older = {
			newest: "2026-06-30",
			oldest: "2026-06-01",
			streak: 2,
			newestStreak: 0,
			allFailed: false,
			givenUp: false,
		};
		const newer = {
			newest: "2026-07-31",
			oldest: "2026-07-01",
			streak: 3,
			newestStreak: 3,
			allFailed: true,
			givenUp: false,
		};
		await writeFile(path.join(dir, "localhost--bt.json"), JSON.stringify({
			sources: {
				content: {
					stretches: [older, newer],
				},
			},
		}));
		expect((await fileResumeStore(dir, target).load()).sources.content?.stretches).toEqual([newer, older]);
	});

	it("resume file: a stretch counted just above a given-up one loads beside it", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		const givenUp = {
			newest: "2010-04-30",
			oldest: "2010-04-17",
			streak: GIVE_UP_AFTER_DAYS,
			newestStreak: GIVE_UP_AFTER_DAYS,
			allFailed: true,
			givenUp: true,
		};
		const above = {
			newest: "2010-05-07",
			oldest: "2010-05-01",
			streak: 7,
			newestStreak: 7,
			allFailed: true,
			givenUp: false,
		};
		await writeFile(path.join(dir, "localhost--bt.json"), JSON.stringify({
			sources: {
				content: {
					stretches: [above, givenUp],
				},
			},
		}));
		expect((await fileResumeStore(dir, target).load()).sources.content?.stretches).toEqual([above, givenUp]);
	});

	it("resume file: two saves at once to one database both finish, leaving one whole file", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "bt-backfill-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		const a = fileResumeStore(dir, target);
		const b = fileResumeStore(dir, target);
		const saving = (streak: number) => ({
			sources: {
				content: {
					stretches: [{
						newest: "2026-07-31",
						oldest: "2026-07-31",
						streak,
						newestStreak: streak,
						allFailed: true,
						givenUp: false,
					}],
				},
			},
		});
		await Promise.all([a.save(saving(1)), b.save(saving(2))]);
		expect([1, 2]).toContain((await a.load()).sources.content?.stretches[0]?.streak);
		expect(await readdir(dir)).toEqual(["localhost--bt.json"]);
	});

	it("resume: a stop after a day's games are fetched but before its answers are saved can't lose them, so a source that answered isn't given up", async () =>
	{
		const mlb = new FakeMlb(1);
		mlb.fails.content = (_pk, date) => date === "2026-07-09";
		const repos = counted(memoryRepos());
		const state = memoryStore();
		state.saved = {
			sources: {
				content: {
					stretches: [{
						newest: "2026-07-31",
						oldest: "2026-07-11",
						streak: GIVE_UP_AFTER_DAYS - 1,
						newestStreak: GIVE_UP_AFTER_DAYS - 1,
						allFailed: true,
						givenUp: false,
					}],
				},
			},
		};
		const save = state.save.bind(state);
		let saves = 0;
		state.save = async (next) =>
		{
			if (saves++ === 0) throw new Error("killed before the resume file was written");
			await save(next);
		};
		const range = {
			from: "2026-07-09",
			to: "2026-07-10",
		};
		await expect(runBackfill(deps(mlb, repos, state), range)).rejects.toThrow("killed");
		const resumed = await runBackfill(deps(mlb, repos, state), range);
		// 07-10's content answered, so the streak reset there; 07-09's failure is the first of a new one.
		expect(resumed.givenUp).toEqual({});
		expect(state.saved?.sources.content).toEqual({
			stretches: [{
				newest: "2026-07-31",
				oldest: "2026-07-09",
				streak: 1,
				newestStreak: GIVE_UP_AFTER_DAYS - 1,
				allFailed: false,
				givenUp: false,
			}],
		});
	});

	it("empty day: a day MLB lists no games for is asked again while it is MLB's today, and settled once a run's today is past it", async () =>
	{
		const mlb = new FakeMlb(0);
		const repos = counted(memoryRepos());
		const range = {
			from: "2026-11-08",
			to: "2026-11-08",
		};
		const today = await runBackfill(deps(mlb, repos, memoryStore()), range);
		expect(today.incomplete).toEqual(["2026-11-08"]);
		mlb.requests.length = 0;
		const later = await runBackfill(deps(mlb, repos, memoryStore()), range);
		expect(mlb.requests).toEqual(["schedule 2026-11-08"]);
		expect(later.incomplete).toEqual(["2026-11-08"]);
		// The stored row keeps its first fetchedAt (unchanged, ADR-022), so the run's own clock decides.
		const nextDay = () => new Date("2026-11-09T17:00:00.000Z");
		mlb.requests.length = 0;
		const after = await runBackfill(deps(mlb, repos, memoryStore(), {
			now: nextDay,
		}), range);
		expect(mlb.requests).toEqual([]);
		expect(after.alreadyComplete).toBe(1);
	});

	it("progress: a line per day with its games stored and any sources given up", async () =>
	{
		const mlb = new FakeMlb();
		mlb.fails.content = () => true;
		const lines: string[] = [];
		await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore(), {
			log: (line) => lines.push(line),
		}), {
			from: "2026-06-01",
			to: "2026-07-31",
		});
		expect(lines[0]).toBe("2026-07-31: 2 final, 2 stored");
		expect(lines).toContain("2026-07-17: 2 final, 2 stored; given up: content");
	});

	it("pacing: the pacer is told each day before its first request, and older days get the longer gap", async () =>
	{
		// Only the pacer's day and gap are read here; a request through it would be a bug. Each day asks 7: its schedule, then its game's feed and five extras.
		const polite = new PoliteFetch({
			today: "2026-11-08",
			fetchImpl: async () =>
			{
				throw new Error("no network in tests");
			},
		});
		const mlb = new FakeMlb(1);
		const seen: string[] = [];
		await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore(), {
			pace: (day) =>
			{
				polite.setDay(day);
				seen.push(`${day} ${polite.gapMs} after ${mlb.requests.length}`);
			},
		}), {
			from: "2016-11-06",
			to: "2016-11-09",
		});
		expect(seen).toEqual([
			`2016-11-09 ${RECENT_GAP_MS} after 0`,
			`2016-11-08 ${RECENT_GAP_MS} after 7`,
			`2016-11-07 ${OLD_GAP_MS} after 14`,
			`2016-11-06 ${OLD_GAP_MS} after 21`,
		]);
	});
});

describe("runBackfill re-stores days stored before S167's game types (S167 AC 4)", () =>
{
	const DAY = {
		from: "2026-07-04",
		to: "2026-07-04",
	};

	it("S167 AC 4 untyped re-stored: a settled day stored without game types is fetched and re-stored with them, its games not asked again, and then asks nothing", async () =>
	{
		const mlb = new FakeMlb();
		mlb.gameType = () => undefined;
		const repos = counted(memoryRepos());
		await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect((await repos.schedules.listGameCounts("2026-07-04", "2026-07-04"))[0]!.regularSeason).toBeNull();

		// MLB now sends the types (S167's mapping): each stored day is asked for once and re-stored.
		mlb.gameType = () => "R";
		mlb.requests.length = 0;
		repos.writes.length = 0;
		const second = await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(mlb.count("schedule")).toBe(10);
		expect(mlb.requests.filter((r) => !r.startsWith("schedule "))).toEqual([]);
		expect(repos.writes.filter((w) => w.startsWith("schedule "))).toHaveLength(10);
		expect(second.incomplete).toEqual([]);
		const day = (await repos.schedules.getByDate("2026-07-04"))!;
		expect(day.games.map((game) => game.gameType)).toEqual(["R", "R"]);
		expect(day.version).toBe(2);
		expect((await repos.schedules.listGameCounts("2026-07-04", "2026-07-04"))[0]!.regularSeason).toBe(true);

		mlb.requests.length = 0;
		const third = await runBackfill(deps(mlb, repos, memoryStore()), JULY);
		expect(mlb.requests).toEqual([]);
		expect(third.alreadyComplete).toBe(10);
	});

	it("S167 AC 4 typed asks nothing: a settled day stored with its game types asks MLB nothing", async () =>
	{
		const mlb = new FakeMlb();
		const repos = counted(memoryRepos());
		await runBackfill(deps(mlb, repos, memoryStore()), DAY);
		mlb.requests.length = 0;
		repos.writes.length = 0;
		const again = await runBackfill(deps(mlb, repos, memoryStore()), DAY);
		expect(mlb.requests).toEqual([]);
		expect(repos.writes).toEqual([]);
		expect(again.alreadyComplete).toBe(1);
	});

	it("S167 AC 4 MLB sends none: a day MLB still sends with no gameType is fetched once in a run, counted complete, and asked once again by the next run", async () =>
	{
		const mlb = new FakeMlb();
		mlb.gameType = () => undefined;
		const repos = counted(memoryRepos());
		await runBackfill(deps(mlb, repos, memoryStore()), DAY);
		mlb.requests.length = 0;
		const second = await runBackfill(deps(mlb, repos, memoryStore()), DAY);
		// One schedule request for the day, its stored finals not asked again, and the day complete.
		expect(mlb.requests).toEqual(["schedule 2026-07-04"]);
		expect(second.incomplete).toEqual([]);
		mlb.requests.length = 0;
		const third = await runBackfill(deps(mlb, repos, memoryStore()), DAY);
		expect(mlb.requests).toEqual(["schedule 2026-07-04"]);
		expect(third.incomplete).toEqual([]);
	});

	it("S167 AC 4 request fails: a settled day stored without types whose schedule request fails is not left incomplete, and its out-of-date projection is still repaired", async () =>
	{
		const mlb = new FakeMlb();
		mlb.gameType = () => undefined;
		const repos = memoryRepos();
		await runBackfill(deps(mlb, counted(repos), memoryStore()), DAY);
		// A projection older than its snapshot (S122 AC 4's repair), on the untyped day.
		const victim = pkOf("2026-07-04", 1);
		const snapshot = (await repos.games.getByPk(victim))!;
		await repos.games.upsert({
			...snapshot,
			version: snapshot.version + 1,
		});

		mlb.fails.schedule = () => true;
		mlb.requests.length = 0;
		const second = await runBackfill(deps(mlb, counted(repos), memoryStore()), DAY);
		expect(second.incomplete).toEqual([]);
		expect(second.repaired).toBe(1);
		expect((await repos.projections.getByPk(victim))?.header.version).toBe(snapshot.version + 1);
		// One failed schedule request, the stored finals not fetched again, the day still untyped.
		expect(mlb.count("schedule")).toBe(1);
		expect(mlb.count("feed")).toBe(0);
		expect((await repos.schedules.getByDate("2026-07-04"))!.games.map((game) => game.gameType)).toEqual([undefined, undefined]);
	});
});

describe("runBackfill on the recordings through PGlite (S122 AC 3)", () =>
{
	/** The recorded 2026-09-05 day and 823823's sources, by URL; a 404 for every other game. */
	function recordedFetch(asked: string[]): typeof fetch
	{
		const raw = path.join(FIXTURES_ROOT, "raw");
		return async (input) =>
		{
			const url = new URL(String(input));
			asked.push(url.toString());
			const file = url.hostname === "data-graph.mlb.com" ? "graphql-content-823823.json"
				: url.pathname.endsWith("/bdfed/playMetrics/823823") ? "playmetrics-823823.json"
					: url.pathname === "/api/v1/schedule" && url.searchParams.get("date") === "2026-09-05" ? "schedule-2026-09-05.json"
						: url.pathname === "/api/v1.1/game/823823/feed/live" ? "live-823823.json"
							: url.pathname === "/api/v1/game/823823/content" ? "content-823823.json" : null;
			return file ? new Response(readFileSync(path.join(raw, file))) : new Response("{}", {
				status: 404,
			});
		};
	}

	it("823823: stores the day and its game through the version-guarded path, and a game stored unchanged is not rewritten", async () =>
	{
		const { db } = await databases.migrated();
		const asked: string[] = [];
		const polite = new PoliteFetch({
			today: "2026-11-08",
			recentGapMs: 0,
			oldGapMs: 0,
			fetchImpl: recordedFetch(asked),
		});
		const mlb = new HttpMlbStatsClient({
			fetchImpl: polite.fetch,
			now: NOW,
		});
		const repos = counted({
			schedules: new PostgresScheduleRepository(db),
			games: new PostgresGameRepository(db),
			projections: new PostgresGameProjectionRepository(db),
			gameStates: new PostgresGameStateRepository(db),
		});
		const day = {
			from: "2026-09-05",
			to: "2026-09-05",
		};
		const first = await runBackfill(deps(mlb, repos, memoryStore(), {
			pace: (d) => polite.setDay(d),
		}), day);
		// 823823 is the one game with a recorded feed; the other 14 leave the day for the next run.
		expect(first.gamesStored).toBe(1);
		expect(first.incomplete).toEqual(["2026-09-05"]);
		const stored = (await repos.games.getByPk(823823))!;
		expect(stored.version).toBe(1);
		expect(stored.highlights.length).toBeGreaterThan(0);
		expect(stored.playMetrics).toBeDefined();
		expect(stored.videoPlayRefs?.length).toBeGreaterThan(0);
		expect((await repos.projections.getByPk(823823))?.header.version).toBe(1);
		expect((await repos.schedules.getByDate("2026-09-05"))?.games).toHaveLength(15);
		// The same game the adapter's fetchGame builds (one assembly, both paths).
		const whole = (await mlb.fetchGame(823823)).game;
		expect(stored.highlights.map((h) => h.id)).toEqual(whole.highlights.map((h) => h.id));
		expect(stored.recap).toEqual(whole.recap);

		// Unchanged content through ingest's guard writes nothing.
		repos.writes.length = 0;
		expect((await ingestGame(repos, {
			...whole,
			fetchedAt: NOW().toISOString(),
			windowMode: "cache",
		})).changed).toBe(false);
		expect(repos.writes).toEqual([]);

		// The next run doesn't ask for the stored, final 823823 or the settled day again.
		asked.length = 0;
		await runBackfill(deps(mlb, repos, memoryStore()), day);
		expect(asked.filter((u) => u.includes("823823"))).toEqual([]);
		expect(asked.filter((u) => u.includes("/schedule"))).toEqual([]);
		expect(asked.filter((u) => u.includes("/feed/live"))).toHaveLength(14);
		expect(repos.writes).toEqual([]);
	});
});

/**
 * #359: older MLB records stored almost no games. Each day here is a real recording (2026-11-23),
 * trimmed to its one game, with that game's live feed: the 2002 All-Star Game, whose schedule
 * linescore names no team for its All-Star sides, and a 1995 and a 1985 regular-season game, whose
 * feeds (like every pre-Statcast feed recorded) send `null` spray-chart coordinates for each hit.
 */
describe("runBackfill on records before 2005 (#359)", () =>
{
	const OLD_DAYS = [
		["2002-07-09", 12048],
		["1995-07-09", 209865],
		["1985-07-07", 189236],
	] as const;

	/** The day's trimmed schedule and its game's feed from fixtures/raw; a 404 for everything else. */
	function oldDayFetch(): typeof fetch
	{
		const raw = path.join(FIXTURES_ROOT, "raw");
		return async (input) =>
		{
			const url = new URL(String(input));
			const date = url.searchParams.get("date");
			const feed = /^\/api\/v1\.1\/game\/(\d+)\/feed\/live$/.exec(url.pathname)?.[1];
			const file = url.pathname === "/api/v1/schedule" && date ? `schedule-${date}.json`
				: feed && OLD_DAYS.some(([, pk]) => String(pk) === feed) ? `live-${feed}.json` : null;
			return file ? new Response(readFileSync(path.join(raw, file))) : new Response("{}", {
				status: 404,
			});
		};
	}

	it.each(OLD_DAYS)("%s: the day and its final game %i are stored (#359)", async (date, gamePk) =>
	{
		// The parsers first, so a failure names the field MLB's older record left out.
		const raw = path.join(FIXTURES_ROOT, "raw");
		parseScheduleResponse(JSON.parse(readFileSync(path.join(raw, `schedule-${date}.json`), "utf8")));
		parseLiveFeedResponse(JSON.parse(readFileSync(path.join(raw, `live-${gamePk}.json`), "utf8")));
		const { db } = await databases.migrated();
		const mlb = new HttpMlbStatsClient({
			fetchImpl: oldDayFetch(),
			now: NOW,
		});
		const repos = counted({
			schedules: new PostgresScheduleRepository(db),
			games: new PostgresGameRepository(db),
			projections: new PostgresGameProjectionRepository(db),
			gameStates: new PostgresGameStateRepository(db),
		});
		const result = await runBackfill(deps(mlb, repos, memoryStore()), {
			from: date,
			to: date,
		});
		expect(result.incomplete).toEqual([]);
		expect(result.gamesStored).toBe(1);
		expect((await repos.schedules.getByDate(date))?.games.map((game) => game.gamePk)).toEqual([gamePk]);
		const stored = await repos.games.getByPk(gamePk);
		expect(stored?.status.codedGameState).toBe("F");
		expect(stored?.plays.length).toBeGreaterThan(0);
		expect((await repos.projections.getByPk(gamePk))?.header.version).toBe(1);
	});

	it("a game whose feed the parser rejects logs its gamePk and each rejected field once, and leaves its day for the next run (#359)", async () =>
	{
		const raw = path.join(FIXTURES_ROOT, "raw");
		const feed = JSON.parse(readFileSync(path.join(raw, "live-189236.json"), "utf8")) as { liveData: { plays: { playsByInning: { hits: Record<"away" | "home", { coordinates: { x: unknown;
			y: unknown; }; }[]>; }[]; }; }; };
		// Only the away hits' x is wrong; the home hits get placed numbers, so the one rejected path is the one the log must name.
		for (const inning of feed.liveData.plays.playsByInning)
		{
			for (const hit of inning.hits.away) hit.coordinates.x = "left field";
			for (const hit of inning.hits.home) hit.coordinates = {
				x: 100,
				y: 150,
			};
		}
		const fetchImpl = oldDayFetch();
		const mlb = new HttpMlbStatsClient({
			fetchImpl: async (input, init) => String(input).includes("/feed/live") ? new Response(JSON.stringify(feed)) : fetchImpl(input, init),
			now: NOW,
		});
		const lines: string[] = [];
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore(), {
			log: (line) => lines.push(line),
		}), {
			from: "1985-07-07",
			to: "1985-07-07",
		});
		expect(result.incomplete).toEqual(["1985-07-07"]);
		expect(lines).toContain(
			"1985-07-07: game 189236's live feed failed (liveData.plays.playsByInning.*.hits.away.*.coordinates.x: Expected number, received string); left for the next run",
		);
	});

	it("a schedule day the parser rejects logs one line naming each rejected field, and is left for the next run (#359)", async () =>
	{
		const raw = path.join(FIXTURES_ROOT, "raw");
		const day = JSON.parse(readFileSync(path.join(raw, "schedule-2002-07-09.json"), "utf8")) as { dates: { games: { linescore: { offense: { team: { name?: unknown } } } }[] }[] };
		day.dates[0]!.games[0]!.linescore.offense.team.name = 7;
		const mlb = new HttpMlbStatsClient({
			fetchImpl: async () => new Response(JSON.stringify(day)),
			now: NOW,
		});
		const lines: string[] = [];
		const result = await runBackfill(deps(mlb, counted(memoryRepos()), memoryStore(), {
			log: (line) => lines.push(line),
		}), {
			from: "2002-07-09",
			to: "2002-07-09",
		});
		expect(result.incomplete).toEqual(["2002-07-09"]);
		expect(lines).toEqual([
			"2002-07-09: the schedule fetch or store failed (dates.*.games.*.linescore.offense.team.name: Expected string, received number); left for the next run",
		]);
	});
});

/**
 * #79, #323: the backfill judges a stored day's window the way the cron does for the days the cron
 * still polls (MLB's today and the day before), and by the clock alone for older ones.
 */
describe("runBackfill and suspended games (#79, #323)", () =>
{
	const SUSPENDED: Status = {
		codedGameState: "U",
		detailedState: "Suspended: Rain",
		abstractGameState: "Live",
	};

	async function storeGame(repos: Counted, gamePk: number, status: Status, changedAt: string, suspendedAt?: string)
	{
		await repos.games.upsert({
			...TEMPLATE_FEED,
			gamePk,
			status,
			windowMode: "active",
			fetchedAt: changedAt,
			version: 1,
			lastChangedAt: changedAt,
			...(suspendedAt ? {
				suspendedAt,
			} : {}),
		});
	}

	it("the day before: a game suspended at 12:00Z keeps its day active at 17:00Z, long past its first pitch", async () =>
	{
		const mlb = new FakeMlb(1);
		mlb.status = () => SUSPENDED;
		const repos = counted(memoryRepos());
		await storeGame(repos, pkOf("2026-11-07", 0), SUSPENDED, "2026-11-08T12:00:00.000Z", "2026-11-08T12:00:00.000Z");
		await runBackfill(deps(mlb, repos, memoryStore()), {
			from: "2026-11-07",
			to: "2026-11-07",
		});
		expect((await repos.schedules.getByDate("2026-11-07"))?.windowMode).toBe("active");
	});

	it("the day before yesterday is judged by the clock alone: a game suspended there at 12:00Z today leaves its day cache", async () =>
	{
		const mlb = new FakeMlb(1);
		mlb.status = () => SUSPENDED;
		const repos = counted(memoryRepos());
		await storeGame(repos, pkOf("2026-11-06", 0), SUSPENDED, "2026-11-08T12:00:00.000Z", "2026-11-08T12:00:00.000Z");
		await runBackfill(deps(mlb, repos, memoryStore()), {
			from: "2026-11-06",
			to: "2026-11-06",
		});
		expect((await repos.schedules.getByDate("2026-11-06"))?.windowMode).toBe("cache");
	});

	it("an older day still listing a suspended game, resumed since under the same gamePk (stored in progress, active), stays cache", async () =>
	{
		const mlb = new FakeMlb(1);
		mlb.status = () => SUSPENDED;
		const repos = counted(memoryRepos());
		await storeGame(repos, pkOf("2026-07-01", 0), LIVE, new Date(NOW().getTime() - 60 * 60 * 1000).toISOString());
		await runBackfill(deps(mlb, repos, memoryStore()), {
			from: "2026-07-01",
			to: "2026-07-01",
		});
		expect((await repos.schedules.getByDate("2026-07-01"))?.windowMode).toBe("cache");
	});

	it("S99 review backfill pick: a backfilled game due a player of the game is asked once and stored with it", async () =>
	{
		const mlb = new PickedMlb(1);
		const repos = counted(memoryRepos());
		await runBackfill(deps(mlb, repos, memoryStore()), {
			from: "2026-07-01",
			to: "2026-07-01",
		});
		const gamePk = pkOf("2026-07-01", 0);
		expect(mlb.count("pick")).toBe(1);
		expect((await repos.games.getByPk(gamePk))?.playerOfTheGame?.media?.playerId).toBe(666171);
	});
});

/**
 * S292 AC 5: the re-map. The fake's feed is 823823's (`TEMPLATE_FEED`), whose at-bat 2 ends on an automatic strike
 * (`AB`); `stripped` sends it without the at-bats' automatic calls, as BT stored every game before S292.
 */
class RemapMlb extends FakeMlb
{
	stripped = false;
	/** Changes the feed's game before it is sent (a feed MLB now sends differently). */
	alter: ((game: FetchedGame["game"]) => FetchedGame["game"]) | undefined;

	override async fetchGameFeed(gamePk: number): Promise<FetchedGame>
	{
		const fetched = await super.fetchGameFeed(gamePk);
		const game = this.stripped ? {
			...fetched.game,
			plays: fetched.game.plays.map(({ automaticCalls: _calls, ...play }) => play),
		} : fetched.game;
		return {
			...fetched,
			game: this.alter?.(game) ?? game,
		};
	}
}

/** Memory repositories sharing one game-state store, with S233's player-facts double over them. */
function factsRepos()
{
	const { schedules, gameStates } = memoryScheduleStores();
	const games = new InMemoryGameRepository(gameStates);
	return {
		...counted({
			schedules,
			games,
			projections: new InMemoryGameProjectionRepository(),
			gameStates,
		}),
		playerFacts: new InMemoryPlayerFactsRepository(games, gameStates, schedules),
		rawGames: games,
	};
}

/** At-bat 2's automatic calls' codes in a stored game. */
function atBat2Calls(game: { plays: { about: { atBatIndex: number };
	automaticCalls?: { call: string }[]; }[]; } | null): string[] | undefined
{
	return game?.plays.find((play) => play.about.atBatIndex === 2)?.automaticCalls?.map((call) => call.call);
}

/** The stored game's extras: everything a re-map must carry over as stored. */
function extrasOf(game: Awaited<ReturnType<GameRepository["getByPk"]>>)
{
	return {
		highlights: game?.highlights,
		recap: game?.recap,
		playMetrics: game?.playMetrics,
		videoPlayRefs: game?.videoPlayRefs,
		relatedArticles: game?.relatedArticles,
		uniforms: game?.uniforms,
		ruleSettings: game?.ruleSettings,
		playerOfTheGame: game?.playerOfTheGame,
		savant: game?.savant,
		windowMode: game?.windowMode,
	};
}

describe("runBackfill --remap (S292 AC 5)", () =>
{
	const DAY = {
		from: "2026-07-05",
		to: "2026-07-05",
	};

	it("S292 AC 5: a game stored without automatic calls but with highlights, a recap and play metrics gains at-bat 2's AB, keeps every extra, gets a new version and is due to be extracted again", async () =>
	{
		const mlb = new RemapMlb(1);
		mlb.stripped = true;
		const repos = factsRepos();
		const state = memoryStore();
		await runBackfill(deps(mlb, repos, state), DAY);
		const pk = pkOf("2026-07-05", 0);
		const first = (await repos.games.getByPk(pk))!;
		expect(atBat2Calls(first)).toBeUndefined();
		// A highlight, and a pick and Savant figures, stored beside it later (as the content path and the ingest object store them).
		const highlight = (await new FixtureMlbStatsClient().fetchGame(823823)).game.highlights[0]!;
		await ingestGame(repos, {
			...unversionedGame(first),
			highlights: [highlight],
			playerOfTheGame: {
				media: {
					playerId: 666171,
					teamId: 112,
					summary: "1.2 IP, 0 ER, K, BB",
					winProbabilityAdded: 40.7,
				},
			},
		});
		const stored = (await repos.games.getByPk(pk))!;
		expect(stored.highlights).toHaveLength(1);
		expect(stored.recap).toBeDefined();
		expect(stored.playMetrics).toBeDefined();
		expect(stored.uniforms).toBeDefined();
		expect(stored.ruleSettings).toBeDefined();
		// S233's sweep extracted it at its stored version.
		await extractDuePlayerFacts({
			playerFacts: repos.playerFacts,
			games: repos.rawGames,
			now: () => new Date("2026-07-06T16:00:00.000Z"),
		});
		expect((await repos.playerFacts.gameRecord(pk))?.extractedVersion).toBe(stored.version);

		mlb.stripped = false;
		mlb.requests.length = 0;
		repos.writes.length = 0;
		const result = await runBackfill(deps(mlb, repos, state, {
			remap: true,
		}), DAY);
		// One feed request, no schedule (the day is stored and settled) and no extra source.
		expect(mlb.requests).toEqual([`feed ${pk} 2026-07-05`]);
		const after = (await repos.games.getByPk(pk))!;
		expect(atBat2Calls(after)).toEqual(["AB"]);
		expect(after.version).toBe(stored.version + 1);
		expect(extrasOf(after)).toEqual(extrasOf(stored));
		expect(after.plays.map(({ automaticCalls: _calls, ...play }) => play)).toEqual(stored.plays);
		expect(result.remapped).toBe(1);
		expect(result.gamesStored).toBe(1);
		expect((await repos.projections.getByPk(pk))?.header.version).toBe(after.version);
		// Due again: its snapshot version is newer than its extracted one.
		const claim = await repos.playerFacts.claimDueGames(playerFactsDueQuery(new Date("2026-07-06T18:00:00.000Z")));
		expect(claim.games.map((game) => game.gamePk)).toEqual([pk]);

		// A second --remap run over the range asks MLB nothing, and so does a run without the option.
		mlb.requests.length = 0;
		repos.writes.length = 0;
		await runBackfill(deps(mlb, repos, state, {
			remap: true,
		}), DAY);
		await runBackfill(deps(mlb, repos, state), DAY);
		expect(mlb.requests).toEqual([]);
		expect(repos.writes).toEqual([]);
		expect(state.saved?.remap).toEqual({
			version: BACKFILL_REMAP_VERSION,
			days: ["2026-07-05"],
		});
	});

	it("S292 AC 5: a game whose re-mapped feed adds nothing is not rewritten; the run asks one feed per stored final game and no extra source", async () =>
	{
		const mlb = new RemapMlb();
		const repos = counted(memoryRepos());
		const state = memoryStore();
		await runBackfill(deps(mlb, repos, state), JULY);
		const before = await Promise.all(Array.from({
			length: 10,
		}, (_, d) => repos.games.getByPk(pkOf(`2026-07-${String(d + 1).padStart(2, "0")}`, 0))));
		mlb.requests.length = 0;
		repos.writes.length = 0;
		const result = await runBackfill(deps(mlb, repos, state, {
			remap: true,
		}), JULY);
		expect(mlb.requests).toHaveLength(20);
		expect(mlb.requests.every((request) => request.startsWith("feed "))).toBe(true);
		expect(repos.writes).toEqual([]);
		expect(result.remapped).toBe(0);
		expect(result.gamesStored).toBe(0);
		expect(result.incomplete).toEqual([]);
		for (const game of before) expect((await repos.games.getByPk(game!.gamePk))?.version).toBe(game!.version);
	});

	it("S292 AC 5: a --remap run stopped part-way and resumed makes the same requests as one clean run; then a run without the option asks nothing", async () =>
	{
		const stored = async () =>
		{
			const mlb = new RemapMlb();
			mlb.stripped = true;
			const repos = counted(memoryRepos());
			const state = memoryStore();
			await runBackfill(deps(mlb, repos, state), JULY);
			mlb.stripped = false;
			mlb.requests.length = 0;
			return {
				mlb,
				repos,
				state,
			};
		};
		const clean = await stored();
		const cleanResult = await runBackfill(deps(clean.mlb, clean.repos, clean.state, {
			remap: true,
		}), JULY);
		expect(cleanResult.remapped).toBe(20);

		const split = await stored();
		const stopped = await runBackfill(deps(split.mlb, split.repos, split.state, {
			remap: true,
			...stopAfter(4),
		}), JULY);
		expect(stopped.stopped).toBe(true);
		expect(split.state.saved?.remap?.days).toEqual(["2026-07-07", "2026-07-08", "2026-07-09", "2026-07-10"]);
		const resumed = await runBackfill(deps(split.mlb, split.repos, split.state, {
			remap: true,
		}), JULY);
		expect(stopped.remapped + resumed.remapped).toBe(20);
		expect([...split.mlb.requests].sort()).toEqual([...clean.mlb.requests].sort());

		split.mlb.requests.length = 0;
		await runBackfill(deps(split.mlb, split.repos, split.state), JULY);
		await runBackfill(deps(split.mlb, split.repos, split.state, {
			remap: true,
		}), JULY);
		expect(split.mlb.requests).toEqual([]);
	});

	it("S292 AC 5: a stored game whose feed fails keeps its stored snapshot, its day is logged and left for the next run, which asks only that day", async () =>
	{
		const mlb = new RemapMlb();
		mlb.stripped = true;
		const repos = counted(memoryRepos());
		const state = memoryStore();
		await runBackfill(deps(mlb, repos, state), JULY);
		const victim = pkOf("2026-07-05", 1);
		const kept = await repos.games.getByPk(victim);
		mlb.stripped = false;
		mlb.fails.feed = (gamePk) => gamePk === victim;
		mlb.requests.length = 0;
		const lines: string[] = [];
		const result = await runBackfill(deps(mlb, repos, state, {
			remap: true,
			log: (line) => lines.push(line),
		}), JULY);
		expect(await repos.games.getByPk(victim)).toEqual(kept);
		expect(result.incomplete).toEqual(["2026-07-05"]);
		expect(result.remapped).toBe(19);
		expect(lines.some((line) => line.includes(`game ${victim}'s live feed failed`))).toBe(true);
		expect(state.saved?.remap?.days).not.toContain("2026-07-05");

		mlb.fails.feed = undefined;
		mlb.requests.length = 0;
		const retry = await runBackfill(deps(mlb, repos, state, {
			remap: true,
		}), JULY);
		expect([...mlb.requests].sort()).toEqual([`feed ${pkOf("2026-07-05", 0)} 2026-07-05`, `feed ${victim} 2026-07-05`]);
		expect(retry.remapped).toBe(1);
		expect(atBat2Calls(await repos.games.getByPk(victim))).toEqual(["AB"]);
	});

	it("S292 AC 5: the resume file keeps the re-mapped days with their version, and refuses a misshapen remap", async () =>
	{
		const dir = await mkdtemp(path.join(tmpdir(), "backfill-remap-"));
		dirs.push(dir);
		const target = {
			host: "localhost",
			name: "bt",
		};
		const store = fileResumeStore(dir, target);
		const saved: BackfillState = {
			sources: {},
			remap: {
				version: BACKFILL_REMAP_VERSION,
				days: ["2026-07-04", "2026-07-05"],
			},
		};
		await store.save(saved);
		expect(await store.load()).toEqual(saved);
		const file = (await readdir(dir)).find((name) => name.endsWith(".json"))!;
		for (const remap of [[], {
			version: 0,
			days: [],
		}, {
			version: 1,
			days: ["July"],
		}])
		{
			await writeFile(path.join(dir, file), JSON.stringify({
				sources: {},
				remap,
			}));
			await expect(store.load()).rejects.toThrow("remap");
		}
		// A re-map kept at another version is re-mapped again.
		const mlb = new RemapMlb(1);
		const repos = counted(memoryRepos());
		const state = memoryStore();
		await runBackfill(deps(mlb, repos, state), DAY);
		state.saved = {
			...state.saved!,
			remap: {
				version: BACKFILL_REMAP_VERSION + 1,
				days: ["2026-07-05"],
			},
		};
		mlb.requests.length = 0;
		await runBackfill(deps(mlb, repos, state, {
			remap: true,
		}), DAY);
		expect(mlb.requests).toEqual([`feed ${pkOf("2026-07-05", 0)} 2026-07-05`]);
	});

	it("S292 AC 5: a re-mapped feed that is not final, or has no plays where plays are stored, keeps the stored game and leaves its day for the next run", async () =>
	{
		const notFinal = (game: FetchedGame["game"]) => ({
			...game,
			status: {
				...game.status,
				abstractGameState: "Live",
				codedGameState: "I",
				detailedState: "In Progress",
			},
		});
		const noPlays = (game: FetchedGame["game"]) => ({
			...game,
			plays: [],
		});
		for (const [alter, reason] of [[noPlays, "has no plays"], [notFinal, "is not final"]] as const)
		{
			const mlb = new RemapMlb(1);
			const repos = counted(memoryRepos());
			const state = memoryStore();
			await runBackfill(deps(mlb, repos, state), DAY);
			const pk = pkOf("2026-07-05", 0);
			const kept = await repos.games.getByPk(pk);
			expect(kept?.plays.length).toBeGreaterThan(0);
			mlb.alter = alter;
			const lines: string[] = [];
			const result = await runBackfill(deps(mlb, repos, state, {
				remap: true,
				log: (line) => lines.push(line),
			}), DAY);
			expect(await repos.games.getByPk(pk)).toEqual(kept);
			expect(result.remapped).toBe(0);
			expect(result.incomplete).toEqual(["2026-07-05"]);
			expect(state.saved?.remap?.days ?? []).not.toContain("2026-07-05");
			expect(lines.some((line) => line.includes(`game ${pk}'s live feed failed`) && line.includes(reason))).toBe(true);
		}

		// A game stored with no plays (MLB has none for old games) is re-mapped as usual.
		const mlb = new RemapMlb(1);
		mlb.alter = noPlays;
		const repos = counted(memoryRepos());
		const state = memoryStore();
		await runBackfill(deps(mlb, repos, state), DAY);
		const result = await runBackfill(deps(mlb, repos, state, {
			remap: true,
		}), DAY);
		expect(result.incomplete).toEqual([]);
		expect(state.saved?.remap?.days).toEqual(["2026-07-05"]);
	});

	it("S292 AC 5: a long --remap run saves its re-mapped days every REMAP_SAVE_EVERY_DAYS days and at its end", async () =>
	{
		const LONG = {
			from: "2026-05-27",
			to: "2026-07-05",
		};
		expect(REMAP_SAVE_EVERY_DAYS).toBeLessThan(40);
		const mlb = new RemapMlb(1);
		const repos = counted(memoryRepos());
		const memory = memoryStore();
		await runBackfill(deps(mlb, repos, memory), LONG);
		const saves: number[] = [];
		const state: ResumeStore = {
			load: () => memory.load(),
			save: async (saved) =>
			{
				saves.push(saved.remap?.days.length ?? 0);
				await memory.save(saved);
			},
		};
		await runBackfill(deps(mlb, repos, state, {
			remap: true,
		}), LONG);
		expect(saves).toEqual([REMAP_SAVE_EVERY_DAYS, 40]);
		expect(memory.saved?.remap?.days).toHaveLength(40);
	});

	it("S292 AC 5: the re-mapped days finished before a store error are still saved", async () =>
	{
		const mlb = new RemapMlb(1);
		const base = memoryRepos();
		const state = memoryStore();
		await runBackfill(deps(mlb, counted(base), state), JULY);
		// The re-map's 4th day (07-07, newest first) fails to read its stored schedule.
		const repos = counted(base);
		const failing: Counted = {
			...repos,
			schedules: {
				...repos.schedules,
				getByDate: async (date) =>
				{
					if (date === "2026-07-07") throw new Error("store down");
					return repos.schedules.getByDate(date);
				},
				getWithServedBase: async (date) =>
				{
					if (date === "2026-07-07") throw new Error("store down");
					return repos.schedules.getWithServedBase(date);
				},
			},
		};
		await expect(runBackfill(deps(mlb, failing, state, {
			remap: true,
		}), JULY)).rejects.toThrow("store down");
		expect(state.saved?.remap?.days).toEqual(["2026-07-08", "2026-07-09", "2026-07-10"]);
	});

	it("S292 AC 5: a re-map repairs a stored final game's missing projection even when its feed is unchanged", async () =>
	{
		const mlb = new RemapMlb();
		const base = memoryRepos();
		const victim = pkOf("2026-07-05", 1);
		await expect(runBackfill(deps(mlb, counted(base, victim), memoryStore()), JULY)).rejects.toThrow("killed");
		expect(await base.projections.getByPk(victim)).toBeNull();
		const result = await runBackfill(deps(mlb, counted(base), memoryStore(), {
			remap: true,
		}), DAY);
		expect(result.repaired).toBe(1);
		expect(result.remapped).toBe(0);
		expect((await base.projections.getByPk(victim))?.header.version).toBe((await base.games.getByPk(victim))?.version);
	});
});
