/**
 * The storage contract (S46) over real stored shapes, for any adapter: every repository port
 * an adapter implements runs the same cases, seeded from the committed fixtures (`2024-07-04`,
 * game 744834) rather than toy objects, plus the registry's deletion case (i) for the
 * personal stores it backs. The in-memory doubles and the Postgres adapter (S50) both call
 * `describeStorageContract`, so their case counts match by construction.
 */
import type { StoredScheduleDay } from "@bt/domain/game-state";
import type { AccountSettings } from "@bt/domain/settings";
import type { GameProjection } from "@bt/domain/store";
import type { GameSnapshot } from "@bt/domain/types";
import { entitlementsForTier } from "@bt/domain/entitlements";
import { projectGame } from "@bt/domain/projections";
import type {
	GameProjectionRepository, GameRepository, PatreonSnapshotRepository, ReplayArtifact, ReplayArtifactRepository, ScheduleRepository, SettingsRepository,
	UserRepository, VenueField, VenueFieldRepository,
} from "@bt/ports";
import { FixtureMlbStatsClient } from "./fixtures/mlb.js";
import { InMemoryExportStore, InMemoryMailer } from "./memory/repos.js";
import {
	PATREON_SNAPSHOT_STORE, personalDataStores, SETTINGS_STORE, USERS_STORE,
} from "../services/personal-data.js";
import {
	handWrittenPatreonMember,
	describeBatchedWritesContract, describeGameStateFieldsContract, describeIdentityLinkContract, describePersonalDataStoreContract, describeRepositoryContract,
	describeScheduleCountsContract, describeVenueFieldContract,
} from "./repository-contract.js";

/** A fresh, empty instance of each repository an adapter implements. */
export interface StoreFactories
{
	schedules: () => ScheduleRepository;
	games: () => GameRepository;
	projections: () => GameProjectionRepository;
	replays: () => ReplayArtifactRepository;
	/** Each venue's field drawing (S105). */
	venueFields: () => VenueFieldRepository;
	users: () => UserRepository;
	settings: () => SettingsRepository;
	/** The Patreon members snapshot (S298), built beside `users`, whose Patreon user id reaches its rows. */
	patreonSnapshot: () => PatreonSnapshotRepository;
}

const fixtures = new FixtureMlbStatsClient();

/** The fixture game re-keyed and versioned; its detailed state names the version so content differs. */
async function game(gamePk: number, version: number, date = "2024-07-04"): Promise<GameSnapshot>
{
	const { game: fetched } = await fixtures.fetchGame(744834);
	return {
		...fetched,
		gamePk,
		officialDate: date,
		status: {
			...fetched.status,
			detailedState: `Final (v${version})`,
		},
		version,
		lastChangedAt: `2024-07-05T00:00:0${version}.000Z`,
	};
}

/** The fixture game re-keyed for another contract (S212's re-check record), at version 1 on `date`. */
export function contractGame(gamePk: number, date: string): Promise<GameSnapshot>
{
	return game(gamePk, 1, date);
}

/** A settings document stored under `uid`, as the keyed contract sees it. */
type StoredSettings = { uid: string;
	settings: AccountSettings };

/**
 * Every keyed repository contract, the identity-link contract, and the registry's deletion
 * case for `BT database: users` and `BT database: settings`, under `<prefix><Repository>`
 * labels. The registry's other stores (data downloads in R2, the mailer) aren't database
 * tables, so they stay in-memory here and their own cases live with the in-memory doubles.
 */
export function describeStorageContract(prefix: string, stores: StoreFactories): void
{
	describeRepositoryContract<string, StoredScheduleDay>(`${prefix}ScheduleRepository`, {
		create: () =>
		{
			const repo = stores.schedules();
			return {
				upsert: async (day) =>
				{
					await repo.upsert(day);
				},
				get: (date) => repo.getByDate(date),
			};
		},
		make: async (date, version) => ({
			...(await fixtures.fetchSchedule(date)),
			fetchedAt: `2024-07-05T00:00:0${version}.000Z`,
			games: (await fixtures.fetchSchedule(date)).games.slice(0, version),
			version,
			lastChangedAt: `2024-07-05T00:00:0${version}.000Z`,
		}),
		keyOf: (day) => day.date,
		keys: ["2024-07-04", "2024-07-05"],
		missingKey: "1999-01-01",
		mutate: (day) =>
		{
			day.games.length = 0;
			day.windowMode = "active";
		},
	});

	describeScheduleCountsContract(`${prefix}ScheduleRepository`, () => stores.schedules(), async (date, gameCount, stamp) => ({
		...(await fixtures.fetchSchedule("2024-07-04")),
		date,
		games: (await fixtures.fetchSchedule("2024-07-04")).games.slice(0, gameCount),
		fetchedAt: stamp,
		version: 1,
		// A change before the fetch, so the two stamps differ and each is checked on its own.
		lastChangedAt: new Date(Date.parse(stamp) - 60_000).toISOString(),
	}));

	describeRepositoryContract<number, GameSnapshot>(`${prefix}GameRepository`, {
		create: () =>
		{
			const repo = stores.games();
			return {
				upsert: (g) => repo.upsert(g),
				get: (pk) => repo.getByPk(pk),
				listByDate: (date) => repo.listByDate(date),
			};
		},
		make: (pk, version, date) => game(pk, version, date),
		keyOf: (g) => g.gamePk,
		keys: [744834, 745001],
		missingKey: 1,
		mutate: (g) =>
		{
			g.plays.length = 0;
			g.teams.home.abbreviation = "XXX";
		},
	});

	describeGameStateFieldsContract(`${prefix}GameRepository`, () => stores.games(), (pk) => game(pk, 1));
	describeBatchedWritesContract(`${prefix}GameRepository`, () => ({
		games: stores.games(),
		projections: stores.projections(),
	}), (pk, version) => game(pk, version));

	describeRepositoryContract<number, GameProjection>(`${prefix}GameProjectionRepository`, {
		create: () =>
		{
			const repo = stores.projections();
			return {
				upsert: (p) => repo.upsert(p),
				get: (pk) => repo.getByPk(pk),
			};
		},
		make: async (pk, version) => projectGame(await game(pk, version)),
		keyOf: (p) => p.header.gamePk,
		keys: [744834, 745001],
		missingKey: 1,
		mutate: (p) =>
		{
			p.plays.plays.length = 0;
			p.header.teams.home.abbreviation = "XXX";
		},
	});

	describeRepositoryContract<number, ReplayArtifact>(`${prefix}ReplayArtifactRepository`, {
		create: () =>
		{
			const repo = stores.replays();
			return {
				upsert: (a) => repo.upsert(a),
				get: (pk) => repo.getByPk(pk),
			};
		},
		// A replay's version is its retained patch count, so each version has that many patches.
		make: async (pk, version) =>
		{
			const patches = Array.from({
				length: version,
			}, (_, i) => ({
				startTimecode: `20240704_2300${i}0`,
				endTimecode: `20240704_2300${i + 1}0`,
				diff: [{
					op: "replace" as const,
					path: "/liveData/plays/currentPlay/count/balls",
					value: i,
				}],
			}));
			return {
				gamePk: pk,
				baseTimecode: "20240704_230000",
				timecodes: patches.map((p) => p.endTimecode),
				patches,
				version,
			};
		},
		keyOf: (a) => a.gamePk,
		keys: [744834, 745001],
		missingKey: 1,
		mutate: (a) =>
		{
			a.patches.length = 0;
			a.baseTimecode = "mutated";
		},
	});

	describeRepositoryContract<number, VenueField>(`${prefix}VenueFieldRepository`, {
		create: () => stores.venueFields(),
		// A drawing's version is when BT asked for it (`fetchedAt`), a second per version; its outline names the version.
		make: async (venueId, version) => ({
			venueId,
			svg: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 250 250"><path id="v${version}" d="M0,0L${version},1"/></svg>`,
			fetchedAt: new Date(Date.UTC(2026, 10, 27) + version * 1000).toISOString(),
		}),
		keyOf: (field) => field.venueId,
		keys: [4169, 3313],
		missingKey: 1,
		mutate: (field) =>
		{
			field.svg = "mutated";
		},
	});
	describeVenueFieldContract(`${prefix}VenueFieldRepository`, () => stores.venueFields());

	describeIdentityLinkContract(`${prefix}UserRepository`, () => stores.users());

	describeRepositoryContract<string, StoredSettings>(`${prefix}SettingsRepository`, {
		create: () =>
		{
			const repo = stores.settings();
			return {
				upsert: (v) => repo.upsert(v.uid, v.settings),
				get: async (uid) =>
				{
					const settings = await repo.get(uid);
					return settings && {
						uid,
						settings,
					};
				},
			};
		},
		// Favorites grow with the version, so each version's content differs.
		make: async (uid, version) => ({
			uid,
			settings: {
				favoriteTeamIds: [147, 111, 121].slice(0, version),
				opensFirst: version % 2 === 0 ? "live" : "box",
				gameRowSlot: "status",
				collapseNonFavorites: false,
				hideScores: false,
				videoPlayer: "dialog",
				statsProvider: "mlb",
				version,
			},
		}),
		keyOf: (v) => v.uid,
		keys: ["uid-1", "uid-2"],
		missingKey: "nobody",
		mutate: (v) =>
		{
			v.settings.favoriteTeamIds.length = 0;
			v.settings.opensFirst = "videos";
		},
	});

	/** A registered store's deletion case (i), through the registry itself, over this adapter's users, settings and Patreon snapshot. */
	function registered(name: string, write: (deps: { users: UserRepository;
		settings: SettingsRepository;
		patreonSnapshot: PatreonSnapshotRepository; }, uid: string) => Promise<void>)
	{
		return () =>
		{
			const deps = {
				users: stores.users(),
				settings: stores.settings(),
				patreonSnapshot: stores.patreonSnapshot(),
				downloads: new InMemoryExportStore(),
				mailer: new InMemoryMailer(),
			};
			const store = personalDataStores(deps).find((s) => s.name === name)!;
			return {
				store,
				write: (uid: string) => write(deps, uid),
			};
		};
	}

	describePersonalDataStoreContract(SETTINGS_STORE, {
		create: registered(SETTINGS_STORE, (deps, uid) => deps.settings.upsert(uid, {
			favoriteTeamIds: [147],
			opensFirst: "live",
			gameRowSlot: "status",
			collapseNonFavorites: false,
			hideScores: false,
			videoPlayer: "dialog",
			statsProvider: "mlb",
			version: 1,
		})),
	});

	describePersonalDataStoreContract(USERS_STORE, {
		create: registered(USERS_STORE, async (deps, uid) =>
		{
			await deps.users.upsert({
				uid,
				email: `${uid}@example.test`,
				displayName: uid,
				patreonUserId: null,
				role: "member",
				entitlements: entitlementsForTier("none"),
				createdAt: "2026-10-24T00:00:00.000Z",
				updatedAt: "2026-10-24T00:00:00.000Z",
			});
			await deps.users.linkIdentity("dev", uid, uid);
		}),
	});

	// S298 AC 7: a BT user's own snapshot row, reached through the Patreon user id their account holds.
	describePersonalDataStoreContract(PATREON_SNAPSHOT_STORE, {
		create: registered(PATREON_SNAPSHOT_STORE, async (deps, uid) =>
		{
			await deps.users.upsert({
				uid,
				email: `${uid}@example.test`,
				displayName: uid,
				patreonUserId: `patreon-${uid}`,
				role: "member",
				entitlements: entitlementsForTier("none"),
				createdAt: "2026-12-03T00:00:00.000Z",
				updatedAt: "2026-12-03T00:00:00.000Z",
			});
			await deps.patreonSnapshot.upsertMembers([handWrittenPatreonMember(`patreon-${uid}`)], "2026-12-03T00:00:00.000Z");
		}),
	});
}
