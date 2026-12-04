/**
 * Every in-memory repository against the shared storage contract (S46, `storage-contract.ts`),
 * seeded from the committed fixtures, plus the registry's deletion case for the stores only
 * the in-memory doubles back here: data downloads (R2 in production) and the mailer.
 */
import { downloadExpiresAt } from "@bt/domain/downloads";
import {
	describe, expect, it,
} from "vitest";
import {
	DOWNLOADS_STORE, MAIL_STORE, personalDataStores,
} from "../../services/personal-data.js";
import {
	describeClipEngagementContract, describeGameActionsContract, describeGameHighlightContract,
	describeExtrasRepairContract, describeGameRecheckContract, describeGameStateContract,
	describeLateAsksMarkContract, describeOwedEdgePurgeContract,
	describePatreonSnapshotContract, describePersonalDataStoreContract, describePlayerFactsContract, describePlayerIdContract, describePlayerPercentileContract,
	describeServedBaseContract,
} from "../repository-contract.js";
import { contractGame, describeStorageContract } from "../storage-contract.js";
import {
	InMemoryClipEngagementRepository,
	InMemoryExportStore,
	InMemoryGameProjectionRepository,
	InMemoryOwedEdgePurgeRepository,
	InMemoryExtrasRepairRepository,
	InMemoryGameRepository,
	InMemoryGameStateRepository,
	InMemoryMailer,
	InMemoryPatreonSnapshotRepository,
	InMemoryPlayerFactsRepository,
	InMemoryPlayerIdRepository,
	InMemoryPlayerPercentileRepository,
	InMemoryReplayArtifactRepository,
	InMemorySettingsRepository,
	InMemoryUserRepository,
	InMemoryVenueFieldRepository,
	memoryScheduleStores,
} from "./repos.js";

describeStorageContract("InMemory", {
	schedules: () => memoryScheduleStores().schedules,
	games: () => new InMemoryGameRepository(),
	projections: () => new InMemoryGameProjectionRepository(),
	replays: () => new InMemoryReplayArtifactRepository(),
	venueFields: () => new InMemoryVenueFieldRepository(),
	users: () => new InMemoryUserRepository(),
	settings: () => new InMemorySettingsRepository(),
	patreonSnapshot: () => new InMemoryPatreonSnapshotRepository(),
});

// S298 AC 4–6: the Patreon members snapshot's store, the cases Postgres runs on PGlite.
describePatreonSnapshotContract("InMemoryPatreonSnapshotRepository", () => new InMemoryPatreonSnapshotRepository());

describeGameStateContract("InMemoryGameStateRepository", () => new InMemoryGameStateRepository());

describeServedBaseContract("InMemoryScheduleRepository", memoryScheduleStores);

describeGameRecheckContract("InMemoryGameRepository", () =>
{
	const gameStates = new InMemoryGameStateRepository();
	return {
		games: new InMemoryGameRepository(gameStates),
		gameStates,
	};
}, contractGame);

describeOwedEdgePurgeContract("InMemoryOwedEdgePurgeRepository", () => new InMemoryOwedEdgePurgeRepository());
describePlayerIdContract("InMemoryPlayerIdRepository", () => new InMemoryPlayerIdRepository());

// S174 AC 3: the clip counts' one contract, which the Postgres adapter runs on PGlite too.
describeGameHighlightContract("S174 AC 4 InMemoryGameRepository", () => new InMemoryGameRepository(), contractGame);
// S266 AC 5: an at-bat's actions survive the in-memory double's writes, as they do Postgres's.
describeGameActionsContract("S266 AC 5 InMemoryGameRepository", () => new InMemoryGameRepository(), contractGame);
describeClipEngagementContract("S174 AC 3 InMemoryClipEngagementRepository", () => new InMemoryClipEngagementRepository());

type RegistryDeps = {
	users: InMemoryUserRepository;
	settings: InMemorySettingsRepository;
	downloads: InMemoryExportStore;
	mailer: InMemoryMailer;
	patreonSnapshot: InMemoryPatreonSnapshotRepository;
};

/** Every registered store runs the shared deletion case (i), through the registry itself. */
function registeredStore(name: string, write: (deps: RegistryDeps, uid: string) => Promise<void>)
{
	return () =>
	{
		const deps: RegistryDeps = {
			users: new InMemoryUserRepository(),
			settings: new InMemorySettingsRepository(),
			downloads: new InMemoryExportStore(),
			mailer: new InMemoryMailer(),
			patreonSnapshot: new InMemoryPatreonSnapshotRepository(),
		};
		const store = personalDataStores(deps).find((s) => s.name === name)!;
		return {
			store,
			write: (uid: string) => write(deps, uid),
		};
	};
}

describePersonalDataStoreContract(DOWNLOADS_STORE, {
	create: registeredStore(DOWNLOADS_STORE, (deps, uid) => deps.downloads.put({
		id: `download-${uid}`,
		uid,
		createdAt: "2026-10-27T12:00:00.000Z",
		expiresAt: downloadExpiresAt(new Date("2026-10-27T12:00:00.000Z")),
	}, {
		stores: {},
	})),
});

describePersonalDataStoreContract(MAIL_STORE, {
	create: registeredStore(MAIL_STORE, (deps, uid) => deps.mailer.send({
		uid,
		to: `${uid}@example.test`,
		subject: "Your Baseball Theater data download is ready",
		text: "Sign in and open Settings.",
	})),
});

describe("InMemoryScheduleRepository.clear (S194)", () =>
{
	it("drops the month records with the days, so a cleared double starts with no checks or claims", async () =>
	{
		const repo = memoryScheduleStores().schedules;
		await repo.recordScheduleMonthCheck("2026-04", "2026-04-10T12:00:00.000Z");
		await repo.claimScheduleMonth("2026-05", "2026-04-10T12:00:00.000Z");
		repo.clear();
		expect(await repo.listScheduleMonthChecks("2026-01", "2026-12")).toEqual([]);
	});
});

// S260 AC 2 and AC 4: the late asks mark and the extras repair cursor, as the Postgres adapter runs them on PGlite.
describeLateAsksMarkContract("InMemoryGameRepository", () => new InMemoryGameRepository(), contractGame);
describeExtrasRepairContract("InMemoryExtrasRepairRepository", () =>
{
	const games = new InMemoryGameRepository();
	const gameStates = new InMemoryGameStateRepository();
	return {
		games,
		gameStates,
		repair: new InMemoryExtrasRepairRepository(games, gameStates),
	};
}, contractGame);

// S237 AC 6–7: BT's own percentile rankings; the double never ranks, so the contract stages what the statement ranks.
describePlayerPercentileContract("InMemoryPlayerPercentileRepository", () =>
{
	const { schedules, gameStates } = memoryScheduleStores();
	const playerFacts = new InMemoryPlayerFactsRepository(new InMemoryGameRepository(gameStates), gameStates, schedules);
	const percentiles = new InMemoryPlayerPercentileRepository(playerFacts);
	return {
		playerFacts,
		percentiles,
		stage: (season, rows) => percentiles.stageRanking(season, rows),
	};
});

// S233 AC 4: BT's own player facts, the same cases the Postgres adapter runs on PGlite.
describePlayerFactsContract("InMemoryPlayerFactsRepository", () =>
{
	const { schedules, gameStates } = memoryScheduleStores();
	const games = new InMemoryGameRepository(gameStates);
	return {
		playerFacts: new InMemoryPlayerFactsRepository(games, gameStates, schedules),
		games,
		gameStates,
		schedules,
	};
}, contractGame);
