/**
 * The one storage contract every repository adapter is held to (ADR-018, S46;
 * the cases S9 wrote for Firestore, carried over). The in-memory test doubles
 * run it today; the Postgres adapter (S50) joins by calling the same function,
 * so the two can't drift.
 *
 * A subject describes how to build a value for a key at a version. Values must
 * differ in content between versions, so "replaced" and "kept" are observable.
 * Case (d) runs only for ports that list by date (`listByDate`); the others
 * have no such read. Case (g) is the user repository's identity link (S8,
 * ADR-019), in its own suite because users carry no version for (c)/(f);
 * case (h) is its deletion (ADR-028): `deleteFor` reaches profile and links. Case (p) is its staging tier
 * override (S215), kept apart from the real tier, and (h) proves the download and deletion reach it.
 * Case (i) is the same deletion for any registered `PersonalDataStore` (S6),
 * so each new store (settings now, S50's Postgres stores) runs one shared case.
 * Case (j) is the schedule repository's month read (S124, `listGameCounts`).
 * Case (k) is the game-state repository's write rule (S150), and case (l) the schedule repository's `served_base`
 * raise, read from the game-state store of the same database (S150). Case (m) is the game repository's state-field
 * read (S150). Case (p) is the player-id repository's register sync and batched read (S209). Case (q) is the venue
 * field repository's keep rule (S105): a later ask that got no drawing never replaces a kept one. Case (r) is the clip
 * engagement repository's counting (S174): one row per key, raised by one per record, two at once ending at 2.
 * Case (t) is the game repository's keeping of an at-bat's actions (S266): written by `upsert` or `upsertMany`, they
 * read back as written. Case (u) is the Patreon members snapshot's store (S298): keyed by Patreon user id, a take that
 * reads and deletes once, an upsert that keeps the first read time, the age-out's delete and the read's progress.
 */
import {
	beforeEach, describe, expect, it,
} from "vitest";
import type { GameStateRow, StoredScheduleDay } from "@bt/domain/game-state";
import type { PatreonSnapshotMember } from "@bt/domain/patreon-snapshot";
import type { PlayerGamePitchTypeFacts } from "@bt/domain/pitch-type-facts";
import type { PlayerGameFacts } from "@bt/domain/player-facts";
import type { AtBat, AtBatAction } from "@bt/domain/plays";
import type {
	GameSnapshot, ScheduleDay, UserProfile,
} from "@bt/domain/types";
import { entitlementsForTier } from "@bt/domain/entitlements";
import { EXTRAS_REPAIR_LEASE_MS, LATE_ASKS_CLAIM_LEASE_MS } from "@bt/domain/extras-repair";
import { GAME_RECHECK_CLAIM_LEASE_MS } from "@bt/domain/past-finished";
import { emptyPitchTypeCounts } from "@bt/domain/pitch-type-facts";
import { PLAYER_FACTS_EXTRACTOR_VERSION } from "@bt/domain/player-facts";
import { projectGame } from "@bt/domain/projections";
import { SCHEDULE_MONTH_REFRESH_INTERVAL_MS } from "@bt/domain/schedule-refresh";
import type {
	ClipEngagementRepository, ClipEngagementRow, ExtrasRepairRepository,
	GameProjectionRepository, GameRepository, GameStateRepository, OwedEdgePurge, OwedEdgePurgeRepository, PatreonSnapshotRepository, PersonalDataStore,
	PlayerFactsRepository,
	PlayerFactsWrite, PlayerIdRepository, PlayerIdRow, PlayerPercentileRepository, PlayerPercentileRow,
	ScheduleRepository, UserRepository, VenueField, VenueFieldRepository,
} from "@bt/ports";
import { playerFactsDueQuery } from "../services/player-facts.js";

/** The reads and writes every keyed repository shares. */
export interface ContractRepository<K, T>
{
	upsert(value: T): Promise<void>;
	get(key: K): Promise<T | null>;
	listByDate?(date: string): Promise<T[]>;
}

export interface ContractSubject<K, T>
{
	/** A fresh repository over empty storage. */
	create(): ContractRepository<K, T>;
	/** A value for `key` at `version`, whose content depends on the version. Dated on `date` when given. */
	make(key: K, version: number, date?: string): Promise<T>;
	keyOf(value: T): K;
	/** Two keys that `make` accepts, and one that is never written. */
	keys: [K, K];
	missingKey: K;
	/** Mutate a value in place (to prove reads hand back copies). */
	mutate(value: T): void;
}

/** What Postgres `jsonb` hands back for a written value. */
function asJson<T>(value: T): T
{
	return JSON.parse(JSON.stringify(value)) as T;
}

export function describeRepositoryContract<K, T>(label: string, subject: ContractSubject<K, T>): void
{
	describe(`${label} — repository contract`, () =>
	{
		let repo: ContractRepository<K, T>;
		const [k1, k2] = subject.keys;

		beforeEach(() =>
		{
			repo = subject.create();
		});

		it("(a) a read deep-equals the JSON of what was stored and is not the same object", async () =>
		{
			const written = await subject.make(k1, 1);
			await repo.upsert(written);
			const read = await repo.get(k1);
			expect(read).toEqual(asJson(written));
			expect(read).not.toBe(written);
		});

		it("(b) reads null for a missing key", async () =>
		{
			expect(await repo.get(subject.missingKey)).toBeNull();
		});

		it("(c) an upsert with a newer version replaces the stored value", async () =>
		{
			await repo.upsert(await subject.make(k1, 1));
			const newer = await subject.make(k1, 2);
			await repo.upsert(newer);
			expect(await repo.get(k1)).toEqual(asJson(newer));
		});

		if (subject.create().listByDate)
		{
			it("(d) listByDate returns exactly that date's entries, and [] for a date with none", async () =>
			{
				await repo.upsert(await subject.make(k1, 1, "2024-07-04"));
				await repo.upsert(await subject.make(k2, 1, "2024-07-05"));
				const listed = await repo.listByDate!("2024-07-04");
				expect(listed.map((v) => subject.keyOf(v))).toEqual([k1]);
				expect(await repo.listByDate!("1999-01-01")).toEqual([]);
			});
		}

		it("(e) mutating a written or a returned value does not change the store", async () =>
		{
			const written = await subject.make(k1, 1);
			const expected = asJson(written);
			await repo.upsert(written);
			subject.mutate(written);
			const read = await repo.get(k1);
			subject.mutate(read!);
			expect(await repo.get(k1)).toEqual(expected);
		});

		it("(f) an upsert whose version is not newer than the stored one is a no-op", async () =>
		{
			const held = await subject.make(k1, 2);
			await repo.upsert(held);
			await repo.upsert(await subject.make(k1, 1));
			const sameVersion = await subject.make(k1, 2);
			subject.mutate(sameVersion);
			await repo.upsert(sameVersion);
			expect(await repo.get(k1)).toEqual(asJson(held));
		});
	});
}

/** The identity-link part of the contract, for any `UserRepository` adapter, with its deletion and tier override (S215). */
export function describeIdentityLinkContract(label: string, create: () => UserRepository): void
{
	describe(`${label} — repository contract`, () =>
	{
		it("(g) linkIdentity maps (provider, subject) to one uid, read back by getByIdentity", async () =>
		{
			const repo = create();
			expect(await repo.getByIdentity("logto", "sub-1")).toBeNull();

			await repo.linkIdentity("logto", "sub-1", "uid-1");
			await repo.linkIdentity("google", "sub-2", "uid-1");
			expect(await repo.getByIdentity("logto", "sub-1")).toBe("uid-1");
			expect(await repo.getByIdentity("google", "sub-2")).toBe("uid-1");
			// The provider is part of the key: the same subject elsewhere is a different account.
			expect(await repo.getByIdentity("google", "sub-1")).toBeNull();

			// Relinking to the same user is a no-op; to another user, it is refused and the link stands.
			await repo.linkIdentity("logto", "sub-1", "uid-1");
			await expect(repo.linkIdentity("logto", "sub-1", "uid-2")).rejects.toThrow();
			expect(await repo.getByIdentity("logto", "sub-1")).toBe("uid-1");
		});

		it("(h) deleteFor removes one user's profile and identity links and leaves another user's untouched", async () =>
		{
			const repo = create();
			for (const uid of ["uid-1", "uid-2"])
			{
				await repo.upsert(contractUser(uid));
				await repo.linkIdentity("logto", `logto-${uid}`, uid);
				await repo.linkIdentity("google", `google-${uid}`, uid);
			}
			await repo.setTierOverride("uid-1", "Star Backer");
			await repo.setTierOverride("uid-2", "Backer");
			const kept = await repo.exportFor("uid-2");
			// S215 AC 3: the download carries the tier override.
			expect((await repo.exportFor("uid-1"))?.tierOverride).toBe("Star Backer");
			expect(kept?.tierOverride).toBe("Backer");

			await repo.deleteFor("uid-1");
			expect(await repo.getTierOverride("uid-1")).toBeNull();
			expect(await repo.getByUid("uid-1")).toBeNull();
			expect(await repo.getByIdentity("logto", "logto-uid-1")).toBeNull();
			expect(await repo.getByIdentity("google", "google-uid-1")).toBeNull();
			expect(await repo.exportFor("uid-1")).toBeNull();
			expect(await repo.exportFor("uid-2")).toEqual(kept);
			expect(kept?.identities).toHaveLength(2);

			// Idempotent (ADR-028): a deletion that failed partway can run again.
			await repo.deleteFor("uid-1");
			expect(await repo.exportFor("uid-2")).toEqual(kept);
		});

		it("(p) S215 AC 3: a tier override is stored per user apart from the real tier, which setting it never changes", async () =>
		{
			const repo = create();
			await repo.upsert(contractUser("uid-1"));
			await repo.upsert(contractUser("uid-2"));
			const real = (await repo.getByUid("uid-1"))!.entitlements;
			expect(await repo.getTierOverride("uid-1")).toBeNull();

			await repo.setTierOverride("uid-1", "Premium Sponsor");
			expect(await repo.getTierOverride("uid-1")).toBe("Premium Sponsor");
			expect(await repo.getTierOverride("uid-2")).toBeNull();
			// The real tier reads back unchanged.
			expect((await repo.getByUid("uid-1"))!.entitlements).toEqual(real);

			await repo.setTierOverride("uid-1", "none");
			expect(await repo.getTierOverride("uid-1")).toBe("none");
			await repo.setTierOverride("uid-1", null);
			expect(await repo.getTierOverride("uid-1")).toBeNull();
			expect((await repo.getByUid("uid-1"))!.entitlements).toEqual(real);
			// Clearing what isn't set is a no-op.
			await repo.setTierOverride("uid-2", null);
			expect(await repo.getTierOverride("uid-2")).toBeNull();
			// A uid with no user stores nothing (Postgres's foreign key; the memory double matches it).
			await repo.setTierOverride("no-such-uid", "Backer");
			expect(await repo.getTierOverride("no-such-uid")).toBeNull();
			expect(await repo.exportFor("no-such-uid")).toBeNull();
		});
	});
}

/** A complete user record for the contract cases; content depends on `uid` so two users differ. */
function contractUser(uid: string): UserProfile
{
	return {
		uid,
		email: `${uid}@example.test`,
		displayName: uid,
		patreonUserId: null,
		role: "member",
		entitlements: entitlementsForTier("none"),
		createdAt: "2026-10-24T00:00:00.000Z",
		updatedAt: "2026-10-24T00:00:00.000Z",
	};
}

/** A registered personal data store over fresh storage, and how to write something of a user's into it. */
export interface PersonalDataSubject
{
	create(): { store: PersonalDataStore;
		write(uid: string): Promise<void> };
}

/** The deletion part of the contract for any `PersonalDataStore` (ADR-028; case (h)'s form, store-generic). */
export function describePersonalDataStoreContract(label: string, subject: PersonalDataSubject): void
{
	describe(`${label} — repository contract`, () =>
	{
		it("(i) deleteFor removes one user's data, leaves another's untouched, and is a no-op when run again", async () =>
		{
			const { store, write } = subject.create();
			await write("uid-1");
			await write("uid-2");
			const kept = await store.exportFor("uid-2");
			expect(kept).not.toBeNull();
			expect(await store.exportFor("uid-1")).not.toBeNull();

			await store.deleteFor("uid-1");
			expect(await store.exportFor("uid-1")).toBeNull();
			expect(await store.exportFor("uid-2")).toEqual(kept);

			await store.deleteFor("uid-1");
			expect(await store.exportFor("uid-1")).toBeNull();
			expect(await store.exportFor("uid-2")).toEqual(kept);
		});
	});
}

/**
 * Case (j), the schedule repository's month read (S124): `listGameCounts` returns each stored day
 * in the range, both ends included, in date order, as its game count, its teams' IDs (S136), its
 * games' types and whether it has a regular-season game (S167), and its stamps exactly as stored,
 * and leaves out days outside the range or never stored. `makeDay` builds a stored day with
 * `gameCount` games (the fixture day's, all regular season, `R`).
 */
export function describeScheduleCountsContract(
	label: string,
	create: () => ScheduleRepository,
	makeDay: (date: string, gameCount: number, stamp: string) => Promise<ScheduleDay>,
): void
{
	describe(`${label} — repository contract`, () =>
	{
		it("(j) listGameCounts gives each stored day in the range, in order, with its game count, teams and stamps", async () =>
		{
			const repo = create();
			const days = [
				await makeDay("2024-07-06", 0, "2024-07-07T00:00:03.000Z"),
				await makeDay("2024-07-03", 1, "2024-07-07T00:00:01.000Z"),
				await makeDay("2024-07-04", 2, "2024-07-07T00:00:02.000Z"),
				await makeDay("2024-07-08", 1, "2024-07-07T00:00:04.000Z"),
			];
			for (const day of days) await repo.upsert(day);
			expect(await repo.listGameCounts("2024-07-04", "2024-07-06")).toEqual([
				{
					date: "2024-07-04",
					gameCount: 2,
					// The fixture day's two games: 121 at 120, 147 at 111.
					teamIds: [111, 120, 121, 147],
					gameTypes: ["R", "R"],
					regularSeason: true,
					regularSeasonTeamIds: [111, 120, 121, 147],
					fetchedAt: days[2]!.fetchedAt,
					lastChangedAt: days[2]!.lastChangedAt,
				},
				{
					date: "2024-07-06",
					gameCount: 0,
					teamIds: [],
					gameTypes: [],
					regularSeason: false,
					regularSeasonTeamIds: [],
					fetchedAt: days[0]!.fetchedAt,
					lastChangedAt: days[0]!.lastChangedAt,
				},
			]);
			expect(await repo.listGameCounts("1999-01-01", "1999-01-31")).toEqual([]);
		});

		it("(j) S136 AC 1 teams: each day lists its games' away and home team IDs once each, ascending, from the same read; a doubleheader's teams once, an empty day []", async () =>
		{
			const repo = create();
			const doubleheader = await makeDay("2024-07-04", 2, "2024-07-07T00:00:01.000Z");
			const [first, second] = doubleheader.games;
			// Game two of a doubleheader: the first game's teams again, under its own gamePk.
			doubleheader.games = [first!, second!, {
				...first!,
				gamePk: first!.gamePk + 1,
			}];
			await repo.upsert(doubleheader);
			await repo.upsert(await makeDay("2024-07-05", 0, "2024-07-07T00:00:02.000Z"));
			const tallies = await repo.listGameCounts("2024-07-01", "2024-07-31");
			// The fixture day's games are 121 at 120 and 147 at 111; game two repeats 121 at 120.
			expect(tallies.map((day) => [day.date, day.gameCount, day.teamIds])).toEqual([
				["2024-07-04", 3, [111, 120, 121, 147]],
				["2024-07-05", 0, []],
			]);
		});

		it("(j) S136 AC 1 teams: a stored game whose team ID isn't a number (null, or a string) adds no team, never 0 or NaN", async () =>
		{
			const repo = create();
			const day = await makeDay("2024-07-04", 2, "2024-07-07T00:00:01.000Z");
			const [first, second] = day.games;
			// The stored document is whatever was written; its type can't vouch for a hand-edited or
			// older row, so the read holds only what is a real team ID.
			day.games = [
				{
					...first!,
					teams: {
						away: {
							...first!.teams.away,
							id: null as unknown as number,
						},
						home: first!.teams.home,
					},
				},
				{
					...second!,
					teams: {
						away: second!.teams.away,
						home: {
							...second!.teams.home,
							id: "111" as unknown as number,
						},
					},
				},
			];
			await repo.upsert(day);
			// The fixture day's games are 121 at 120 and 147 at 111; 121 and 111 are the bad IDs here.
			expect((await repo.listGameCounts("2024-07-04", "2024-07-04")).map((d) => [d.gameCount, d.teamIds])).toEqual([
				[2, [120, 147]],
			]);
		});

		// S167 AC 3: each stored day's game types, one per game (`null` for an untyped one), and its
		// regular-season answer, from the same read. `typed` stores the fixture day's two games under
		// the given types, `undefined` leaving a game's key out as a day stored before S167 has it.
		const typed = async (date: string, types: (string | undefined)[]) =>
		{
			const day = await makeDay(date, types.length, "2024-07-07T00:00:01.000Z");
			day.games = day.games.map((game, i) =>
			{
				const { gameType: _dropped, ...untyped } = game;
				const type = types[i];
				return type === undefined ? untyped : {
					...untyped,
					gameType: type,
				};
			});
			return day;
		};
		const answers = async (types: (string | undefined)[]) =>
		{
			const repo = create();
			await repo.upsert(await typed("2024-07-04", types));
			return (await repo.listGameCounts("2024-07-04", "2024-07-04")).map((d) => [d.gameCount, d.gameTypes, d.regularSeason]);
		};

		it("(j) S167 AC 3 R and S: a day with a regular-season game and a spring game is regularSeason true", async () =>
		{
			expect(await answers(["R", "S"])).toEqual([[2, ["R", "S"], true]]);
		});

		it("(j) S167 AC 3 all-star: the All-Star Game's day is regularSeason false", async () =>
		{
			expect(await answers(["A"])).toEqual([[1, ["A"], false]]);
		});

		it("(j) S167 AC 3 untyped: a day stored without types (before S167) is regularSeason null, one null type per game", async () =>
		{
			expect(await answers([undefined, undefined])).toEqual([[2, [null, null], null]]);
		});

		it("(j) S167 AC 3 R and untyped: a day with an R game and an untyped one is regularSeason true", async () =>
		{
			expect(await answers(["R", undefined])).toEqual([[2, ["R", null], true]]);
		});

		it("(j) S167 AC 3 S and untyped: a day with an S game and an untyped one keeps both entries and is regularSeason null", async () =>
		{
			expect(await answers(["S", undefined])).toEqual([[2, ["S", null], null]]);
		});

		it("(j) S167 AC 3 non-string type: a stored gameType that isn't a string (82) counts as untyped, [null] and regularSeason null", async () =>
		{
			const repo = create();
			const day = await typed("2024-07-04", ["S"]);
			day.games = day.games.map((game) => ({
				...game,
				gameType: 82 as never,
			}));
			await repo.upsert(day);
			expect((await repo.listGameCounts("2024-07-04", "2024-07-04")).map((d) => [d.gameTypes, d.regularSeason])).toEqual([[[null], null]]);
		});

		// S191 AC 1: the teams of each day's regular-season games, from the same read. The fixture
		// day's games are 121 at 120 (the first) and 147 at 111 (the second).
		const regularTeams = async (types: (string | undefined)[]) =>
		{
			const repo = create();
			await repo.upsert(await typed("2024-07-04", types));
			return (await repo.listGameCounts("2024-07-04", "2024-07-04")).map((d) => [d.regularSeason, d.regularSeasonTeamIds]);
		};

		it("(j) S191 AC 1 regular only: a day of only regular-season games lists every team, once each, ascending", async () =>
		{
			expect(await regularTeams(["R", "R"])).toEqual([[true, [111, 120, 121, 147]]]);
		});

		it("(j) S191 AC 1 mixed: a spring-and-regular day lists only the regular-season game's teams", async () =>
		{
			expect(await regularTeams(["S", "R"])).toEqual([[true, [111, 147]]]);
			expect(await regularTeams(["R", "S"])).toEqual([[true, [120, 121]]]);
		});

		it("(j) S191 AC 1 untyped: an untyped day is null, as regularSeason is; a typed day without an R game is []", async () =>
		{
			expect(await regularTeams([undefined, undefined])).toEqual([[null, null]]);
			expect(await regularTeams(["S", undefined])).toEqual([[null, null]]);
			expect(await regularTeams(["S", "S"])).toEqual([[false, []]]);
		});
	});
}

/** A `game_states` row for the contract: final at `version`, its score naming the version so content differs. */
function gameStateRow(gamePk: number, version: number, fields: Partial<GameStateRow> = {}): GameStateRow
{
	return {
		gamePk,
		source: "schedule",
		feedTime: null,
		officialDate: "2024-07-04",
		startTime: "2024-07-04T23:05:00.000Z",
		state: {
			status: {
				abstractGameState: "Final",
				codedGameState: "F",
				detailedState: "Final",
			},
			linescore: null,
			live: null,
			version,
			lastChangedAt: `2024-07-05T00:00:0${version}.000Z`,
		},
		...fields,
	};
}

/**
 * Case (k): the game-state repository (S150 AC 3), for any `GameStateRepository` adapter: a batch is written in one
 * call, which returns the gamePks it took. A row is taken when its version is newer, or the same with an equal state
 * (all of it, `version` and `lastChangedAt` included) and a newer feed time, which moves only the feed time and the
 * source; the accepted feed time never moves back, and a write without a first pitch keeps the stored one.
 */
export function describeGameStateContract(label: string, create: () => GameStateRepository): void
{
	describe(`${label} — game state repository contract`, () =>
	{
		let repo: GameStateRepository;

		beforeEach(() =>
		{
			repo = create();
		});

		it("(k) game state: reads null for a missing game, and a written row deep-equals what was written", async () =>
		{
			expect(await repo.getByPk(1)).toBeNull();
			const row = gameStateRow(1, 1);
			expect(await repo.write([row])).toEqual([1]);
			const read = await repo.getByPk(1);
			expect(read).toEqual(row);
			expect(read).not.toBe(row);
			expect(await repo.getMany([1, 2])).toEqual([row]);
			expect(await repo.getMany([])).toEqual([]);
			expect(await repo.write([])).toEqual([]);
		});

		it("S161 game state line: a row's win-probability line reads back as written, a newer line replaces it, a newer row without one keeps it", async () =>
		{
			const line = {
				points: [50, 44.5, 61.25],
				current: 61.25,
			};
			const lined = gameStateRow(1, 1, {
				winProbability: line,
			});
			await repo.write([lined]);
			expect(await repo.getByPk(1)).toEqual(lined);
			// The same version with a newer feed time moves only the feed time, never the line.
			await repo.write([gameStateRow(1, 1, {
				feedTime: "2026-09-06T00:00:00.000Z",
			})]);
			expect((await repo.getByPk(1))?.winProbability).toEqual(line);
			// A newer version without a line keeps the stored one: a line never clears.
			await repo.write([gameStateRow(1, 2)]);
			expect((await repo.getByPk(1))?.winProbability).toEqual(line);
			// A newer version with a line replaces it.
			const next = {
				points: [50, 70],
				current: 70,
			};
			await repo.write([gameStateRow(1, 3, {
				winProbability: next,
			})]);
			expect((await repo.getByPk(1))?.winProbability).toEqual(next);
			// A row never given one reads back without the field.
			await repo.write([gameStateRow(2, 1)]);
			expect(await repo.getByPk(2)).not.toHaveProperty("winProbability");
		});

		it("(k) game state: a batch is written in one call, which returns the gamePks it took", async () =>
		{
			await repo.write([gameStateRow(2, 2)]);
			const taken = await repo.write([gameStateRow(3, 1), gameStateRow(2, 1), gameStateRow(1, 1)]);
			expect([...taken].sort((a, b) => a - b)).toEqual([1, 3]);
			expect((await repo.getMany([1, 2, 3])).map((row) => [row.gamePk, row.state.version]).sort((a, b) => a[0]! - b[0]!)).toEqual([[1, 1], [2, 2], [3, 1]]);
		});

		it("(k) game state: a newer version replaces the row; the same or an older one is refused", async () =>
		{
			await repo.write([gameStateRow(1, 2)]);
			expect(await repo.write([gameStateRow(1, 1)])).toEqual([]);
			expect(await repo.write([gameStateRow(1, 2, {
				officialDate: "2024-07-05",
			})])).toEqual([]);
			expect((await repo.getByPk(1))?.officialDate).toBe("2024-07-04");
			expect(await repo.write([gameStateRow(1, 3)])).toEqual([1]);
			expect((await repo.getByPk(1))?.state.version).toBe(3);
		});

		it("(k) game state: the same version with a newer feed time moves the time and marks the row feed; the time never moves back", async () =>
		{
			await repo.write([gameStateRow(1, 2, {
				source: "feed",
				feedTime: "2024-07-04T23:00:00.000Z",
			})]);
			expect(await repo.write([gameStateRow(1, 2, {
				source: "feed",
				feedTime: "2024-07-04T22:00:00.000Z",
			})])).toEqual([]);
			await repo.write([gameStateRow(1, 2, {
				source: "schedule",
			})]);
			expect((await repo.getByPk(1))?.feedTime).toBe("2024-07-04T23:00:00.000Z");
			expect(await repo.write([gameStateRow(1, 2, {
				source: "feed",
				feedTime: "2024-07-04T23:30:00.000Z",
			})])).toEqual([1]);
			expect((await repo.getByPk(1))).toMatchObject({
				source: "feed",
				feedTime: "2024-07-04T23:30:00.000Z",
			});
			// A newer schedule state keeps the accepted feed time.
			await repo.write([gameStateRow(1, 3)]);
			expect((await repo.getByPk(1))).toMatchObject({
				source: "schedule",
				feedTime: "2024-07-04T23:30:00.000Z",
			});
		});

		it("(k) game state: one version never holds two states: a same-version write with another state is refused, whatever its feed time (ADR-022)", async () =>
		{
			const first = gameStateRow(1, 6, {
				source: "feed",
				feedTime: "2024-07-04T23:00:00.000Z",
			});
			await repo.write([first]);
			// Another writer's v6, a run different, with a later feed time.
			const other = gameStateRow(1, 6, {
				source: "feed",
				feedTime: "2024-07-04T23:00:15.000Z",
			});
			other.state.linescore = {
				teams: {
					home: {
						runs: 9,
					},
				},
			} as NonNullable<GameStateRow["state"]["linescore"]>;
			expect(await repo.write([other])).toEqual([]);
			expect((await repo.getByPk(1))?.state).toEqual(first.state);
			expect((await repo.getByPk(1))?.feedTime).toBe("2024-07-04T23:00:00.000Z");
			// The same content but another change time is another state too.
			expect(await repo.write([gameStateRow(1, 6, {
				source: "feed",
				feedTime: "2024-07-04T23:00:30.000Z",
				state: {
					...first.state,
					lastChangedAt: "2024-07-05T01:00:00.000Z",
				},
			})])).toEqual([]);
			expect((await repo.getByPk(1))?.state).toEqual(first.state);
			// The very same state with a later feed time moves only the time; the state stays as it was.
			expect(await repo.write([gameStateRow(1, 6, {
				source: "feed",
				feedTime: "2024-07-04T23:00:45.000Z",
				officialDate: "2024-07-05",
			})])).toEqual([1]);
			expect(await repo.getByPk(1)).toEqual({
				...first,
				feedTime: "2024-07-04T23:00:45.000Z",
			});
		});

		it("(k) game state: a write without a first pitch never clears a stored one", async () =>
		{
			await repo.write([gameStateRow(1, 1)]);
			await repo.write([gameStateRow(1, 2, {
				startTime: null,
			})]);
			expect((await repo.getByPk(1))?.startTime).toBe("2024-07-04T23:05:00.000Z");
			await repo.write([gameStateRow(1, 3, {
				startTime: "2024-07-05T17:05:00.000Z",
			})]);
			expect((await repo.getByPk(1))?.startTime).toBe("2024-07-05T17:05:00.000Z");
		});
	});
}

/** A schedule store and the game-state store it reads, over one database. */
export type ServedBaseStores = {
	schedules: ScheduleRepository;
	gameStates: GameStateRepository;
};

/**
 * Case (l): a schedule day's `served_base` (S150 AC 6), for any `ScheduleRepository` adapter with the game-state store
 * of its database: a write that drops games raises it by their stored state versions, read by the adapter itself in
 * the same write; a write the version guard refuses raises nothing; a new day starts at 0. S216: the upsert reports
 * the base it left, or null when refused.
 */
export function describeServedBaseContract(label: string, create: () => ServedBaseStores): void
{
	describe(`${label} — served base contract`, () =>
	{
		/** A stored day at `version` listing `gamePks` (only what the raise reads of its games). */
		const day = (version: number, gamePks: number[]) => ({
			date: "2024-07-04",
			games: gamePks.map((gamePk) => ({
				gamePk,
			})),
			fetchedAt: "2024-07-05T00:00:00.000Z",
			windowMode: "cache",
			version,
			lastChangedAt: `2024-07-05T00:00:0${version}.000Z`,
		}) as unknown as StoredScheduleDay;

		it("(l) served base: a write that drops games raises it by their state versions; a refused write raises nothing", async () =>
		{
			const { schedules, gameStates } = create();
			await gameStates.write([gameStateRow(1, 5), gameStateRow(2, 2)]);
			const base = async () => (await schedules.getWithServedBase("2024-07-04"))?.servedBase;
			await schedules.upsert(day(1, [1, 2]));
			expect(await base()).toBe(0);
			// Game 1 (state v5) dropped.
			await schedules.upsert(day(2, [2]));
			expect(await base()).toBe(5);
			// The same version again, dropping game 2: refused, nothing raised.
			await schedules.upsert(day(2, []));
			expect(await base()).toBe(5);
			expect((await schedules.getByDate("2024-07-04"))?.games.map((game) => game.gamePk)).toEqual([2]);
			// Game 2 (state v2) dropped.
			await schedules.upsert(day(3, []));
			expect(await base()).toBe(7);
		});

		it("(l) served base: the raise reads each dropped game's state version as stored when the day is written", async () =>
		{
			const { schedules, gameStates } = create();
			await gameStates.write([gameStateRow(1, 1)]);
			await schedules.upsert(day(1, [1, 3]));
			// The game's state moves on between a refresh's reads and its write; game 3 has no row.
			await gameStates.write([gameStateRow(1, 4)]);
			await schedules.upsert(day(2, []));
			expect((await schedules.getWithServedBase("2024-07-04"))?.servedBase).toBe(4);
		});

		it("S216 AC 1 schedules upsert reports its served base: the base it left on a write (raised or not), null when refused", async () =>
		{
			const { schedules, gameStates } = create();
			await gameStates.write([gameStateRow(1, 5), gameStateRow(2, 2)]);
			expect(await schedules.upsert(day(1, [1, 2]))).toBe(0);
			// Game 1 (state v5) dropped: the write reports the raised base, which a fresh read returns too.
			expect(await schedules.upsert(day(2, [2]))).toBe(5);
			expect((await schedules.getWithServedBase("2024-07-04"))?.servedBase).toBe(5);
			// The same version again: refused, reported as null, nothing raised.
			expect(await schedules.upsert(day(2, []))).toBeNull();
			expect(await schedules.upsert(day(1, []))).toBeNull();
			expect(await schedules.upsert(day(3, [2]))).toBe(5);
		});

		it("S212 review listing dates: every listing of the games asked for by a stored day of the range, in date then gamePk order", async () =>
		{
			const { schedules } = create();
			const on = (date: string, gamePks: number[]) => ({
				...day(1, gamePks),
				date,
			});
			await schedules.upsert(on("2024-07-06", [7, 8]));
			await schedules.upsert(on("2024-07-04", [7]));
			await schedules.upsert(on("2024-07-05", [8]));
			await schedules.upsert(on("2025-04-01", [7]));
			expect(await schedules.listGameListings([8, 7], "2024-01-01", "2024-12-31")).toEqual([{
				date: "2024-07-04",
				gamePk: 7,
			}, {
				date: "2024-07-05",
				gamePk: 8,
			}, {
				date: "2024-07-06",
				gamePk: 7,
			}, {
				date: "2024-07-06",
				gamePk: 8,
			}]);
			expect(await schedules.listGameListings([9], "2024-01-01", "2024-12-31")).toEqual([]);
			expect(await schedules.listGameListings([], "2024-01-01", "2024-12-31")).toEqual([]);
		});
	});
}

/** The stores S216's batched contract writes to: one database's games and projections. */
export type BatchedWriteStores = {
	games: GameRepository;
	projections: GameProjectionRepository;
};

/**
 * S216 AC 2: a game repository's batched read (`getMany`) and the games' and projections' multi-row upserts
 * (`upsertMany`), for any adapter: a read of 0, 1 or 15 keys returns the stored ones and leaves the missing out; a
 * multi-row upsert writes each row only when its version is newer and reports which it took, so a refused row is left
 * out per key, as one row's upsert (case f) refuses it.
 */
export function describeBatchedWritesContract(label: string, create: () => BatchedWriteStores, make: (gamePk: number, version: number) => Promise<GameSnapshot>): void
{
	describe(`${label} — batched writes contract`, () =>
	{
		const keys = Array.from({
			length: 15,
		}, (_, i) => 800_001 + i);

		it("S216 AC 2 games getMany 0, 1 and 15 keys: the stored ones, missing keys left out", async () =>
		{
			const { games } = create();
			for (const gamePk of keys.slice(0, 14)) await games.upsert(await make(gamePk, 1));
			expect(await games.getMany([])).toEqual([]);
			expect((await games.getMany([keys[0]!])).map((game) => game.gamePk)).toEqual([keys[0]]);
			const many = await games.getMany(keys);
			expect(many.map((game) => game.gamePk).sort((a, b) => a - b)).toEqual(keys.slice(0, 14));
			const made = await make(keys[3]!, 1);
			const found = many.find((game) => game.gamePk === keys[3]);
			expect([found?.version, found?.status, found?.plays.length]).toEqual([made.version, made.status, made.plays.length]);
			expect(await games.getMany([1, 2])).toEqual([]);
		});

		it("S216 AC 2 games upsertMany reports refusals: rows newer than the stored are taken, the rest refused per key", async () =>
		{
			const { games } = create();
			const [a, b, c] = keys;
			await games.upsert(await make(a!, 2));
			await games.upsert(await make(b!, 1));
			const taken = await games.upsertMany([await make(a!, 2), await make(b!, 3), await make(c!, 1)]);
			expect([...taken].sort((x, y) => x - y)).toEqual([b, c]);
			expect((await games.getByPk(a!))?.version).toBe(2);
			expect((await games.getByPk(b!))?.version).toBe(3);
			expect((await games.getByPk(c!))?.version).toBe(1);
			expect(await games.upsertMany([await make(a!, 1)])).toEqual([]);
			expect(await games.upsertMany([])).toEqual([]);
			// One gamePk twice: its newest version is written.
			expect(await games.upsertMany([await make(a!, 4), await make(a!, 5)])).toEqual([a]);
			expect((await games.getByPk(a!))?.version).toBe(5);
		});

		it("S216 AC 2 projections upsertMany reports refusals: rows newer than the stored are taken, the rest refused per key", async () =>
		{
			const { projections } = create();
			const [a, b] = keys;
			await projections.upsert(projectGame(await make(a!, 3)));
			const taken = await projections.upsertMany([projectGame(await make(a!, 2)), projectGame(await make(b!, 1))]);
			expect(taken).toEqual([b]);
			expect((await projections.getByPk(a!))?.header.version).toBe(3);
			expect((await projections.getByPk(b!))?.header.version).toBe(1);
			expect(await projections.upsertMany([])).toEqual([]);
		});
	});
}

/**
 * Case (m): a game repository's state fields (S150 AC 6, `getStateFields`), for any `GameRepository` adapter: what
 * `gameStateFromGame` reads of each stored game asked for (status, linescore, live moment, last at-bat's matchup), and
 * nothing for a game not stored.
 */
export function describeGameStateFieldsContract(label: string, create: () => GameRepository, make: (gamePk: number) => Promise<GameSnapshot>): void
{
	describe(`${label} — game state fields contract`, () =>
	{
		it("(m) state fields: each stored game asked for, its status, linescore, live moment and last at-bat's matchup; nothing for one not stored", async () =>
		{
			const repo = create();
			const live = {
				...await make(11),
				live: {
					runners: {
						first: 1,
						second: null,
						third: null,
					},
					batterId: 2,
					pitcherId: 3,
				},
			} as GameSnapshot;
			const bare = {
				...await make(12),
				linescore: null,
				live: null,
				plays: [],
			} as GameSnapshot;
			await repo.upsert(live);
			await repo.upsert(bare);
			const fields = [...await repo.getStateFields([12, 11, 99])].sort((a, b) => a.gamePk - b.gamePk);
			expect(fields).toEqual([{
				gamePk: 11,
				status: live.status,
				linescore: live.linescore,
				live: live.live,
				plays: [{
					matchup: live.plays.at(-1)!.matchup,
				}],
			}, {
				gamePk: 12,
				status: bare.status,
				linescore: null,
				live: null,
				plays: [],
			}]);
			expect(await repo.getStateFields([])).toEqual([]);
		});
	});
}

/** A game store and the game-state store of its database, as the re-check read joins them (S212 AC 5). */
export type GameRecheckStores = {
	games: GameRepository;
	gameStates: GameStateRepository;
};

/**
 * Case (n): the recent-game re-check record (S212 AC 5), for any `GameRepository` adapter with the game-state store of
 * its database: the one read lists each stored game of the dates with its `windowMode`, its served status (its row's,
 * else its snapshot's) and its record; a claim holds for the lease and refuses a game re-checked under 6 h ago; a
 * recorded check only moves forward.
 */
export function describeGameRecheckContract(label: string, create: () => GameRecheckStores, make: (gamePk: number, date: string) => Promise<GameSnapshot>): void
{
	describe(`${label} — game re-check contract`, () =>
	{
		const T = "2024-07-10T12:00:00.000Z";
		const later = (ms: number) => new Date(Date.parse(T) + ms).toISOString();

		it("S212 AC 5 recheck candidates: each stored game of the dates, its windowMode, first pitch and suspension, its served status and its record", async () =>
		{
			const { games, gameStates } = create();
			await games.upsert({
				...await make(3, "2024-07-04"),
				windowMode: "cache",
			});
			await games.upsert({
				...await make(1, "2024-07-05"),
				windowMode: "active",
			});
			await games.upsert(await make(2, "2024-07-09"));
			await gameStates.write([gameStateRow(1, 2, {
				officialDate: "2024-07-05",
				state: {
					...gameStateRow(1, 2).state,
					status: {
						abstractGameState: "Live",
						codedGameState: "U",
						detailedState: "Suspended: Rain",
					},
				},
			})]);
			await games.recordGameRecheck(3, T);
			const listed = await games.listRecheckCandidates("2024-07-04", "2024-07-05");
			expect(listed).toEqual([{
				gamePk: 1,
				officialDate: "2024-07-05",
				windowMode: "active",
				startTime: (await make(1, "2024-07-05")).startTime ?? null,
				suspendedAt: null,
				status: {
					codedGameState: "U",
					detailedState: "Suspended: Rain",
				},
				checkedAt: null,
				claimedAt: null,
			}, {
				gamePk: 3,
				officialDate: "2024-07-04",
				windowMode: "cache",
				startTime: (await make(3, "2024-07-04")).startTime ?? null,
				suspendedAt: null,
				status: {
					codedGameState: (await make(3, "2024-07-04")).status.codedGameState,
					detailedState: (await make(3, "2024-07-04")).status.detailedState,
				},
				checkedAt: T,
				claimedAt: null,
			}]);
			expect(await games.listRecheckCandidates("2024-08-01", "2024-08-07")).toEqual([]);
		});

		it("S212 AC 5 recheck claim: held for the lease, refused under 6 h after a check, and a check only moves forward", async () =>
		{
			const { games } = create();
			expect(await games.claimGameRecheck(7, T)).toBe(true);
			expect(await games.claimGameRecheck(7, later(GAME_RECHECK_CLAIM_LEASE_MS - 1))).toBe(false);
			expect(await games.claimGameRecheck(7, later(GAME_RECHECK_CLAIM_LEASE_MS))).toBe(true);
			await games.recordGameRecheck(7, later(GAME_RECHECK_CLAIM_LEASE_MS));
			await games.recordGameRecheck(7, T);
			const after = later(GAME_RECHECK_CLAIM_LEASE_MS);
			expect(await games.claimGameRecheck(7, new Date(Date.parse(after) + SCHEDULE_MONTH_REFRESH_INTERVAL_MS - 1).toISOString())).toBe(false);
			expect(await games.claimGameRecheck(7, new Date(Date.parse(after) + SCHEDULE_MONTH_REFRESH_INTERVAL_MS).toISOString())).toBe(true);
		});

		it("S212 review recheck hold: a hold moves the claim forward only, and a claim is refused until the hold plus the lease", async () =>
		{
			const { games } = create();
			expect(await games.claimGameRecheck(8, T)).toBe(true);
			const until = later(SCHEDULE_MONTH_REFRESH_INTERVAL_MS - GAME_RECHECK_CLAIM_LEASE_MS);
			await games.holdGameRecheck(8, until);
			await games.holdGameRecheck(8, T);
			expect(await games.claimGameRecheck(8, later(SCHEDULE_MONTH_REFRESH_INTERVAL_MS - 1))).toBe(false);
			expect(await games.claimGameRecheck(8, later(SCHEDULE_MONTH_REFRESH_INTERVAL_MS))).toBe(true);
			// A game never claimed is held too.
			await games.holdGameRecheck(9, until);
			expect(await games.claimGameRecheck(9, later(SCHEDULE_MONTH_REFRESH_INTERVAL_MS - 1))).toBe(false);
		});
	});
}

/**
 * Case (o): the purges BT still owes the edge (S212 review), for any `OwedEdgePurgeRepository` adapter: listed oldest
 * owed first up to the limit and only once their retry time has come; a settle or a deferral touches a row only while it
 * is at its listed version, so a URL owed again after the listing stays owed.
 */
export function describeOwedEdgePurgeContract(label: string, create: () => OwedEdgePurgeRepository): void
{
	describe(`${label} — owed edge purge contract`, () =>
	{
		const T = "2024-07-10T12:00:00.000Z";
		const later = (ms: number) => new Date(Date.parse(T) + ms).toISOString();

		const urlsAndFailures = (purges: readonly OwedEdgePurge[]) => purges.map((purge) => [purge.url, purge.owedAt, purge.failures]);

		it("S212 review owed list: oldest owed first, up to the limit, each owe with a version of its own", async () =>
		{
			const owed = create();
			await owed.owe(["https://a/2", "https://a/1"], later(1000));
			await owed.owe(["https://a/0"], T);
			const first = (await owed.listDue(later(5000), 10)).find((purge) => purge.url === "https://a/1")!;
			await owed.owe(["https://a/1"], later(2000));
			const due = await owed.listDue(later(5000), 2);
			expect(urlsAndFailures(due)).toEqual([["https://a/0", T, 0], ["https://a/2", later(1000), 0]]);
			const all = await owed.listDue(later(5000), 10);
			expect(urlsAndFailures(all)).toEqual([["https://a/0", T, 0], ["https://a/2", later(1000), 0], ["https://a/1", later(2000), 0]]);
			expect(new Set(all.map((purge) => purge.version)).size).toBe(3);
			expect(all[2]!.version).not.toBe(first.version);
		});

		it("S212 review owed settle: settling a listing drops only the rows still at their listed version", async () =>
		{
			const owed = create();
			await owed.owe(["https://a/x", "https://a/y"], T);
			const listed = await owed.listDue(T, 10);
			// A write fails to purge x again after the listing.
			await owed.owe(["https://a/x"], later(1000));
			await owed.settle(listed);
			expect(urlsAndFailures(await owed.listDue(later(1000), 10))).toEqual([["https://a/x", later(1000), 0]]);
		});

		it("S212 review owed race: two ticks list the same owe, one settles, a write owes the URL again, the other's settle leaves it owed", async () =>
		{
			const owed = create();
			await owed.owe(["https://a/x"], T);
			const tickA = await owed.listDue(T, 10);
			const tickB = await owed.listDue(T, 10);
			await owed.settle(tickA);
			await owed.owe(["https://a/x"], later(1000));
			await owed.settle(tickB);
			await owed.defer(tickB, later(60_000));
			expect(urlsAndFailures(await owed.listDue(later(1000), 10))).toEqual([["https://a/x", later(1000), 0]]);
		});

		it("S212 review owed defer: a deferred row counts the failure and is not listed before its retry time; a re-owe clears both", async () =>
		{
			const owed = create();
			await owed.owe(["https://a/x"], T);
			const listed = await owed.listDue(T, 10);
			await owed.defer(listed, later(60_000));
			expect(await owed.listDue(later(59_999), 10)).toEqual([]);
			expect(await owed.listDue(later(60_000), 10)).toEqual([{
				...listed[0]!,
				failures: 1,
			}]);
			// A deferral of another version changes nothing.
			await owed.defer([{
				url: "https://a/x",
				version: listed[0]!.version + 1000,
			}], later(120_000));
			expect((await owed.listDue(later(60_000), 10))[0]?.failures).toBe(1);
			await owed.owe(["https://a/x"], later(1000));
			expect(urlsAndFailures(await owed.listDue(later(1000), 10))).toEqual([["https://a/x", later(1000), 0]]);
		});
	});
}

/**
 * Case (p): MLB's players' outside ids (S209 AC 3), for any `PlayerIdRepository` adapter. A register file's rows are
 * replaced at once, writing only what changed and deleting what the file dropped; the read takes many ids and leaves
 * out what has no row, an id past Postgres's integer range included, never failing; a file's claim holds it for one run.
 */
export function describePlayerIdContract(label: string, create: () => PlayerIdRepository): void
{
	describe(`${label} — player id contract (S209)`, () =>
	{
		const T = "2026-11-27T12:00:00.000Z";
		const later = (ms: number) => new Date(Date.parse(T) + ms).toISOString();
		const row = (personId: number, fangraphsId: string | null, bbrefId: string | null): PlayerIdRow => ({
			personId,
			fangraphsId,
			bbrefId,
		});

		it("S209 AC 3: getMany answers the rows it holds, leaving out repeats, unknown ids, 0 and an id past 2147483647", async () =>
		{
			const ids = create();
			await ids.replaceRegisterFile("people-0.csv", [row(665871, "21741", "assadja01"), row(691788, "29780", "mackjo02")], "\"e1\"", T);
			expect(await ids.getMany([691788, 665871, 665871, 1, 0, 99999999999, 2147483648])).toEqual([row(665871, "21741", "assadja01"), row(691788, "29780", "mackjo02")]);
			expect(await ids.getMany([99999999999])).toEqual([]);
			expect(await ids.getMany([])).toEqual([]);
		});

		it("S209 AC 3: a file's re-sync writes only changed rows, deletes the rows it dropped, and keeps other files' rows", async () =>
		{
			const ids = create();
			expect(await ids.replaceRegisterFile("people-0.csv", [row(1, "f1", "b1"), row(2, "f2", null), row(3, null, "b3")], "\"e1\"", T)).toEqual({
				inserted: 3,
				updated: 0,
				deleted: 0,
			});
			await ids.replaceRegisterFile("people-1.csv", [row(9, "f9", "b9")], "\"x1\"", T);
			// The same rows again: nothing written.
			expect(await ids.replaceRegisterFile("people-0.csv", [row(1, "f1", "b1"), row(2, "f2", null), row(3, null, "b3")], "\"e2\"", later(1))).toEqual({
				inserted: 0,
				updated: 0,
				deleted: 0,
			});
			// One id changed, one row dropped, one new.
			expect(await ids.replaceRegisterFile("people-0.csv", [row(1, "f1", "b1"), row(2, "f2", "b2"), row(4, "f4", null)], "\"e3\"", later(2))).toEqual({
				inserted: 1,
				updated: 1,
				deleted: 1,
			});
			expect(await ids.getMany([1, 2, 3, 4, 9])).toEqual([row(1, "f1", "b1"), row(2, "f2", "b2"), row(4, "f4", null), row(9, "f9", "b9")]);
			expect((await ids.registerFiles()).find((state) => state.file === "people-0.csv")).toEqual({
				file: "people-0.csv",
				etag: "\"e3\"",
				syncedAt: later(2),
				triedAt: later(2),
			});
		});

		it("S209 AC 3: a row whose MLB id is past 2147483647 is skipped, and the file's other rows are still written", async () =>
		{
			const ids = create();
			expect((await ids.replaceRegisterFile("people-0.csv", [row(99999999999, "f", "b"), row(5, "f5", "b5")], null, T)).inserted).toBe(1);
			expect(await ids.getMany([5])).toEqual([row(5, "f5", "b5")]);
		});

		it("S209 AC 3: a person id given twice counts once and its last row wins", async () =>
		{
			const ids = create();
			expect(await ids.replaceRegisterFile("people-0.csv", [row(1, "f1", null), row(2, "f2", "b2"), row(1, "f1", "b1")], "\"e1\"", T)).toEqual({
				inserted: 2,
				updated: 0,
				deleted: 0,
			});
			expect(await ids.getMany([1, 2])).toEqual([row(1, "f1", "b1"), row(2, "f2", "b2")]);
		});

		it("S209 AC 3: a claim takes a never-tried file once, then holds it until the retry time; a synced file waits until it is due", async () =>
		{
			const ids = create();
			const hour = 3_600_000;
			expect(await ids.claimRegisterFile("people-0.csv", T, T, T)).toBe(true);
			// Tried at T and not synced: refused within the retry window, taken after it.
			expect(await ids.claimRegisterFile("people-0.csv", later(1000), later(1000), T)).toBe(false);
			expect(await ids.claimRegisterFile("people-0.csv", later(hour + 1), later(hour + 1), later(1))).toBe(true);
			// Synced (written) at later(2 h): not due until the sync interval has passed.
			await ids.replaceRegisterFile("people-0.csv", [row(1, "f1", null)], "\"e\"", later(2 * hour));
			expect(await ids.claimRegisterFile("people-0.csv", later(3 * hour), later(2 * hour - 1), later(3 * hour - hour))).toBe(false);
			expect(await ids.claimRegisterFile("people-0.csv", later(30 * hour), later(2 * hour + 1), later(29 * hour))).toBe(true);
			// An unchanged answer moves the sync time on, keeping the ETag.
			await ids.markRegisterFileUnchanged("people-0.csv", later(30 * hour));
			expect((await ids.registerFiles())[0]).toEqual({
				file: "people-0.csv",
				etag: "\"e\"",
				syncedAt: later(30 * hour),
				triedAt: later(30 * hour),
			});
		});
	});
}

/**
 * Case (q), the venue field repository's keep rule (S105): newer only by `fetchedAt` (ADR-022), and a kept drawing is
 * never replaced by none. A later ask that timed out or failed stores null with a later `fetchedAt`; were it to win,
 * the park would answer 404 until the week's retry. A null still replaces a null (the retry clock moves on), and a
 * later drawing replaces either.
 */
export function describeVenueFieldContract(label: string, create: () => VenueFieldRepository): void
{
	describe(`${label} — repository contract`, () =>
	{
		/** A field for venue 4169 asked at second `second` of 2026-11-27, with a drawing naming that second or none. */
		const field = (second: number, drawn: boolean): VenueField => ({
			venueId: 4169,
			svg: drawn ? `<svg xmlns="http://www.w3.org/2000/svg"><path id="s${second}" d="M0,0"/></svg>` : null,
			fetchedAt: new Date(Date.UTC(2026, 10, 27) + second * 1000).toISOString(),
		});

		it("(q) a later null never replaces a kept drawing; a later null replaces a null, and a later drawing replaces either", async () =>
		{
			const kept = create();
			await kept.upsert(field(1, true));
			await kept.upsert(field(2, false));
			expect(await kept.get(4169)).toEqual(field(1, true));
			await kept.upsert(field(3, true));
			expect(await kept.get(4169)).toEqual(field(3, true));
			await kept.upsert(field(4, false));
			expect(await kept.get(4169)).toEqual(field(3, true));

			const none = create();
			await none.upsert(field(1, false));
			await none.upsert(field(2, false));
			expect(await none.get(4169)).toEqual(field(2, false));
			await none.upsert(field(3, true));
			expect(await none.get(4169)).toEqual(field(3, true));
			// Newer only still holds: an older drawing never replaces a newer one.
			await none.upsert(field(2, true));
			expect(await none.get(4169)).toEqual(field(3, true));
		});
	});
}

/**
 * Case (r), the clip engagement repository (S174 AC 3): `record` adds one to the row its five values key, making it at 1;
 * two records of one key at once end at 2 (the Postgres adapter's one atomic upsert); a different day, event, place or
 * clip is its own row. `countsFor` reads one game's rows over every day; `exportRange` the rows of an inclusive range of
 * days, across games. Both answer in day, game, media id, event, shown-position order.
 */
export function describeClipEngagementContract(label: string, create: () => ClipEngagementRepository): void
{
	describe(`${label} — clip engagement contract (r)`, () =>
	{
		/** A row as the port answers it. */
		const row = (mediaId: string, gamePk: number, viewDay: string, event: ClipEngagementRow["event"], shownPosition: number, count: number): ClipEngagementRow => ({
			mediaId,
			gamePk,
			viewDay,
			event,
			shownPosition,
			count,
		});

		it("(r) two records of one key at once end at 2, and each other key is its own row", async () =>
		{
			const counts = create();
			await Promise.all([counts.record("hl-1", 823823, "2026-11-22", "start", 3), counts.record("hl-1", 823823, "2026-11-22", "start", 3)]);
			await counts.record("hl-1", 823823, "2026-11-22", "complete", 3);
			await counts.record("hl-1", 823823, "2026-11-23", "start", 3);
			await counts.record("hl-1", 823823, "2026-11-22", "start", 0);
			await counts.record("hl-2", 823823, "2026-11-22", "start", 1);
			await counts.record("hl-1", 744834, "2026-11-22", "start", 3);
			expect(await counts.countsFor(823823)).toEqual([
				row("hl-1", 823823, "2026-11-22", "complete", 3, 1),
				row("hl-1", 823823, "2026-11-22", "start", 0, 1),
				row("hl-1", 823823, "2026-11-22", "start", 3, 2),
				row("hl-2", 823823, "2026-11-22", "start", 1, 1),
				row("hl-1", 823823, "2026-11-23", "start", 3, 1),
			]);
			expect(await counts.countsFor(1)).toEqual([]);
		});

		it("(r) many records of one key at once are each counted", async () =>
		{
			const counts = create();
			await Promise.all(Array.from({
				length: 10,
			}, () => counts.record("hl-1", 823823, "2026-11-22", "complete", 2)));
			expect(await counts.countsFor(823823)).toEqual([row("hl-1", 823823, "2026-11-22", "complete", 2, 10)]);
		});

		it("(r) exportRange reads an inclusive range of days across games, and nothing outside it", async () =>
		{
			const counts = create();
			await counts.record("hl-a", 2, "2026-11-21", "start", 1);
			await counts.record("hl-b", 2, "2026-11-22", "start", 1);
			await counts.record("hl-c", 1, "2026-11-23", "complete", 4);
			await counts.record("hl-d", 1, "2026-11-24", "start", 0);
			expect(await counts.exportRange("2026-11-22", "2026-11-23")).toEqual([
				row("hl-b", 2, "2026-11-22", "start", 1, 1),
				row("hl-c", 1, "2026-11-23", "complete", 4, 1),
			]);
			expect(await counts.exportRange("2026-11-23", "2026-11-23")).toEqual([row("hl-c", 1, "2026-11-23", "complete", 4, 1)]);
			expect(await counts.exportRange("2026-12-01", "2026-12-31")).toEqual([]);
			// A reversed range holds no day.
			expect(await counts.exportRange("2026-11-24", "2026-11-21")).toEqual([]);
		});

		it("(r) answers copies: changing a row it answered changes nothing stored", async () =>
		{
			const counts = create();
			await counts.record("hl-1", 823823, "2026-11-22", "start", 1);
			const [first] = await counts.countsFor(823823);
			first!.count = 99;
			expect(await counts.countsFor(823823)).toEqual([row("hl-1", 823823, "2026-11-22", "start", 1, 1)]);
		});
	});
}

/**
 * Case (s), a game repository's clip check (S174 AC 4, `hasHighlight`), for any `GameRepository` adapter: whether a
 * media id is the `id` of one of a stored game's highlights, answered without the game's document. Only an exact `id`
 * of that game's own highlights is true: another id, a highlight's play id or title, another game's clip or a game not
 * stored is false, and an id holding JSON's quote, bracket and backslash is data, never part of the query.
 */
export function describeGameHighlightContract(label: string, create: () => GameRepository, make: (gamePk: number, date: string) => Promise<GameSnapshot>): void
{
	describe(`${label} — game highlight contract`, () =>
	{
		it("S174 AC 4 hasHighlight: true only for an id of the stored game's own highlights", async () =>
		{
			const games = create();
			const one = await make(1, "2024-07-04");
			const [clip] = one.highlights;
			expect(clip).toBeDefined();
			await games.upsert(one);
			await games.upsert({
				...await make(2, "2024-07-04"),
				highlights: [],
			});
			expect(await games.hasHighlight(1, clip!.id)).toBe(true);
			expect(await games.hasHighlight(1, "hl-404")).toBe(false);
			if (clip!.playId) expect(await games.hasHighlight(1, clip!.playId)).toBe(false);
			expect(await games.hasHighlight(1, clip!.title)).toBe(false);
			expect(await games.hasHighlight(2, clip!.id)).toBe(false);
			expect(await games.hasHighlight(3, clip!.id)).toBe(false);
			expect(await games.hasHighlight(1, "\"}]\\")).toBe(false);
		});
	});
}

/** A run scored on a wild pitch mid at-bat (S266), as the live mapper keeps it; the ids and words are made up. */
export const CONTRACT_WILD_PITCH: AtBatAction = {
	index: 1,
	actionPlayId: "00120486-0926-0043-000c-f08cd117d70a",
	event: "Wild Pitch",
	eventType: "wild_pitch",
	description: "With Jarren Duran batting, wild pitch by Carlos Rodón. Ceddanne Rafaela scores.",
	awayScore: 2,
	homeScore: 2,
	outs: null,
};

/** `game` with one at-bat of its own (S266), carrying `actions` when given and no `actions` key otherwise. */
export function withOneAtBat(game: GameSnapshot, actions?: AtBatAction[]): GameSnapshot
{
	const atBat: AtBat = {
		about: {
			atBatIndex: 0,
			halfInning: "bottom",
			inning: 3,
			isComplete: true,
			isScoringPlay: true,
		},
		result: {
			event: "Strikeout",
			description: "Jarren Duran strikes out swinging.",
			eventType: "strikeout",
			isOut: true,
			rbi: 0,
			awayScore: 2,
			homeScore: 2,
		},
		matchup: {
			batter: {
				id: 1,
				fullName: "Jarren Duran",
			},
			pitcher: {
				id: 2,
				fullName: "Carlos Rodón",
			},
			batSide: "L",
			pitchHand: "L",
		},
		count: {
			balls: 1,
			strikes: 3,
			outs: 2,
		},
		pitches: [],
		...actions && {
			actions,
		},
	};
	return {
		...game,
		plays: [atBat],
	};
}

/**
 * Case (t), a game repository's at-bat actions (S266 AC 5), for any `GameRepository` adapter: a game written with
 * `actions` by `upsert` or by `upsertMany` reads back with them through `getByPk` and `getMany`, and one written with
 * none reads with no `actions` key, as games stored before S266 do.
 */
export function describeGameActionsContract(label: string, create: () => GameRepository, make: (gamePk: number, date: string) => Promise<GameSnapshot>): void
{
	describe(`${label} — game actions contract`, () =>
	{
		it("S266 AC 5: a game written with actions by upsert or upsertMany reads back with them; one with none reads none", async () =>
		{
			const games = create();
			await games.upsert(withOneAtBat(await make(1, "2024-07-04"), [CONTRACT_WILD_PITCH]));
			await games.upsertMany([withOneAtBat(await make(2, "2024-07-04"), [CONTRACT_WILD_PITCH]), withOneAtBat(await make(3, "2024-07-04"))]);
			for (const gamePk of [1, 2]) expect((await games.getByPk(gamePk))?.plays[0]?.actions, `game ${gamePk}`).toEqual([CONTRACT_WILD_PITCH]);
			const many = await games.getMany([1, 2, 3]);
			expect(many.filter((game) => game.gamePk !== 3).map((game) => game.plays[0]?.actions)).toEqual([[CONTRACT_WILD_PITCH], [CONTRACT_WILD_PITCH]]);
			const none = many.find((game) => game.gamePk === 3)?.plays[0];
			expect(none).toBeDefined();
			expect("actions" in none!).toBe(false);
		});
	});
}

/**
 * Case (s): the mark of a game owing its after-response asks (S260 AC 2), for any `GameRepository` adapter: one statement
 * sets it on the keys given and one clears it, neither touching the game's version or document; the versioned writes
 * neither set nor clear it; the lookup claims the oldest mark at least `LATE_ASKS_CLAIM_LEASE_MS` old, moving it forward,
 * so a second caller doesn't get the same game until the lease runs out again.
 */
export function describeLateAsksMarkContract(label: string, create: () => GameRepository, make: (gamePk: number, date: string) => Promise<GameSnapshot>): void
{
	describe(`${label} — late asks mark contract`, () =>
	{
		const T = "2026-11-10T12:00:00.000Z";
		const later = (ms: number) => new Date(Date.parse(T) + ms).toISOString();

		it("S260 AC 2 mark contract: markLateAsksOwed and clearLateAsksOwed change neither version nor document, and the versioned upsert neither sets nor clears the mark", async () =>
		{
			const games = create();
			const one = await make(21, "2026-11-01");
			const two = await make(22, "2026-11-01");
			await games.upsertMany([one, two]);
			await games.markLateAsksOwed([21, 22, 99], T);
			expect(await games.getMany([21, 22])).toEqual([one, two]);
			// A newer version written over a marked game keeps the mark: the lookup still finds it.
			await games.upsertMany([{
				...one,
				version: one.version + 1,
			}]);
			await games.clearLateAsksOwed([22], T);
			expect(await games.getByPk(22)).toEqual(two);
			expect(await games.claimLateAsksOwed(later(LATE_ASKS_CLAIM_LEASE_MS))).toBe(21);
			expect(await games.claimLateAsksOwed(later(LATE_ASKS_CLAIM_LEASE_MS))).toBeNull();
			expect((await games.getByPk(21))?.version).toBe(one.version + 1);
		});

		it("S260 AC 2 lookup contract: claimLateAsksOwed takes the oldest mark at least the lease old, once per lease, and never a cleared one", async () =>
		{
			const games = create();
			for (const gamePk of [31, 32, 33]) await games.upsert(await make(gamePk, "2026-11-01"));
			await games.markLateAsksOwed([32], T);
			await games.markLateAsksOwed([31], later(1_000));
			await games.markLateAsksOwed([33], later(2_000));
			await games.clearLateAsksOwed([33], later(2_000));
			expect(await games.claimLateAsksOwed(later(LATE_ASKS_CLAIM_LEASE_MS - 1))).toBeNull();
			const at = later(LATE_ASKS_CLAIM_LEASE_MS + 1_000);
			expect(await games.claimLateAsksOwed(at)).toBe(32);
			expect(await games.claimLateAsksOwed(at)).toBe(31);
			expect(await games.claimLateAsksOwed(at)).toBeNull();
			// A claim whose clear never came lapses after the lease: the game is asked at most once more.
			const again = new Date(Date.parse(at) + LATE_ASKS_CLAIM_LEASE_MS).toISOString();
			expect(await games.claimLateAsksOwed(again)).toBe(32);
			await games.clearLateAsksOwed([31], at);
			await games.clearLateAsksOwed([32], again);
			expect(await games.claimLateAsksOwed(later(10 * LATE_ASKS_CLAIM_LEASE_MS))).toBeNull();
		});

		it("S260 AC 2 clear contract: clearLateAsksOwed clears only a mark still at the time given, so a game marked again after a claim keeps its newer mark", async () =>
		{
			const games = create();
			for (const gamePk of [51, 52]) await games.upsert(await make(gamePk, "2026-11-01"));
			await games.markLateAsksOwed([51], T);
			await games.markLateAsksOwed([52], later(1));
			const claimed = later(LATE_ASKS_CLAIM_LEASE_MS);
			expect(await games.claimLateAsksOwed(claimed)).toBe(51);
			// A later digest marks 51 again after the claim; the claim's clear leaves that mark, and clears 52's own.
			await games.markLateAsksOwed([51], later(LATE_ASKS_CLAIM_LEASE_MS + 1_000));
			await games.clearLateAsksOwed([51], claimed);
			await games.clearLateAsksOwed([52], later(1));
			const next = later(3 * LATE_ASKS_CLAIM_LEASE_MS);
			expect(await games.claimLateAsksOwed(next)).toBe(51);
			expect(await games.claimLateAsksOwed(next)).toBeNull();
		});
	});
}

/** A game store, its state rows and the extras repair cursor of its database (S260 AC 4). */
export type ExtrasRepairStores = {
	games: GameRepository;
	gameStates: GameStateRepository;
	repair: ExtrasRepairRepository;
};

/**
 * Case (t): the extras repair cursor (S260 AC 4), for any adapter: the scan claims the walk and returns the games before
 * the cursor (an earlier day's, or its own day's with a lower gamePk), newest first, at or before the cutoff (a game on
 * the cutoff's date included), each's extras held and its status as served (its state row's over its snapshot's); a second
 * scan while the claim holds gets nothing; the move frees the claim only for the claim's holder, and a done walk scans
 * nothing.
 */
export function describeExtrasRepairContract(label: string, create: () => ExtrasRepairStores, make: (gamePk: number, date: string) => Promise<GameSnapshot>): void
{
	describe(`${label} — extras repair cursor contract`, () =>
	{
		const T = "2026-11-28T12:00:00.000Z";
		const until = (from: string) => new Date(Date.parse(from) + EXTRAS_REPAIR_LEASE_MS).toISOString();

		it("S260 AC 4 cursor contract: scan newest first from the cutoff, held extras read, one claim at a time, moved by its holder only, done scans nothing", async () =>
		{
			const { games, repair } = create();
			const whole = {
				...await make(41, "2026-11-02"),
				uniforms: {
					home: [],
				},
				ruleSettings: [],
				playerOfTheGame: {
					media: {
						playerId: 1,
						teamId: 2,
						summary: "",
						winProbabilityAdded: 0,
					},
				},
				playMetrics: {
					atBats: [],
				},
			} as GameSnapshot;
			const {
				uniforms: _u, ruleSettings: _r, playerOfTheGame: _p, playMetrics: _m, ...bare
			} = await make(42, "2026-11-02");
			// 45 sits on the cutoff's date (scanned), 44 after it (never); 40 shares the cursor's day below its gamePk.
			await games.upsertMany([whole, bare as GameSnapshot, await make(40, "2026-11-02"), await make(43, "2026-11-01"), await make(44, "2026-12-01"), await make(45, "2026-11-29")]);
			const first = await repair.claimAndScan(T, until(T), "2026-11-29", 3);
			expect(first?.cursor).toEqual({
				beforeDate: null,
				beforeGamePk: null,
				state: {
					sources: {},
				},
			});
			expect(first?.games.map((game) => game.gamePk)).toEqual([45, 42, 41]);
			expect(first?.games[1]).toMatchObject({
				officialDate: "2026-11-02",
				uniforms: false,
				ruleSettings: false,
				pickMedia: false,
				pickFan: false,
				playMetrics: false,
			});
			expect(first?.games[2]).toMatchObject({
				uniforms: true,
				ruleSettings: true,
				pickMedia: true,
				pickFan: false,
				playMetrics: true,
			});
			// Held: a racing tick gets nothing; a move by a stale claim is refused.
			expect(await repair.claimAndScan(T, until(T), "2026-11-29", 2)).toBeNull();
			expect(await repair.move("1999-01-01T00:00:00.000Z", {
				beforeDate: "2026-11-02",
				beforeGamePk: 41,
				state: {
					sources: {},
				},
			}, false)).toBe(false);
			expect(await repair.move(until(T), {
				beforeDate: "2026-11-02",
				beforeGamePk: 41,
				state: {
					sources: {},
					day: {
						date: "2026-11-02",
						answered: {
							uniforms: true,
						},
					},
				},
			}, false)).toBe(true);
			const second = await repair.claimAndScan(T, until(T), "2026-11-29", 2);
			expect(second?.cursor.beforeGamePk).toBe(41);
			expect(second?.cursor.state.day?.answered.uniforms).toBe(true);
			// The rest of the cursor's day (a lower gamePk) comes before the day before it.
			expect(second?.games.map((game) => game.gamePk)).toEqual([40, 43]);
			// A claim lapses after the lease: a later tick takes the walk over.
			const lapsed = until(T);
			expect(await repair.claimAndScan(lapsed, until(lapsed), "2026-11-29", 2)).not.toBeNull();
			expect(await repair.move(until(lapsed), second!.cursor, true)).toBe(true);
			expect(await repair.claimAndScan(until(lapsed), until(until(lapsed)), "2026-11-29", 2)).toBeNull();
		});

		it("S260 AC 4 cursor contract: each scanned game's status is its state row's, served over its snapshot's, either way round", async () =>
		{
			const {
				games, gameStates, repair,
			} = create();
			const final = await make(61, "2026-11-03");
			const liveSnapshot = {
				...final,
				status: {
					abstractGameState: "Live",
					codedGameState: "I",
					detailedState: "In Progress",
				},
			};
			await games.upsertMany([liveSnapshot, await make(62, "2026-11-03"), await make(63, "2026-11-03")]);
			// 61: snapshot live, row final. 62: snapshot final, row live. 63: no row, served from its snapshot.
			await gameStates.write([gameStateRow(61, 1, {
				officialDate: "2026-11-03",
			}), gameStateRow(62, 1, {
				officialDate: "2026-11-03",
				state: {
					...gameStateRow(62, 1).state,
					status: liveSnapshot.status,
				},
			})]);
			const scan = await repair.claimAndScan(T, until(T), "2026-11-29", 5);
			expect(scan?.games.map((game) => [game.gamePk, game.codedGameState])).toEqual([[63, final.status.codedGameState], [62, "I"], [61, "F"]]);
		});
	});
}

/** The stores the player-facts contract (S233 AC 4) and the step's tests compose: the facts, and the games, state rows and days they read. */
export type PlayerFactsStores = {
	playerFacts: PlayerFactsRepository;
	games: GameRepository;
	gameStates: GameStateRepository;
	schedules: ScheduleRepository;
};

/** A minimal stored schedule day listing `games` (each with its type, or none: `undefined`). */
export function factsScheduleDay(date: string, games: readonly { gamePk: number;
	gameType?: string; }[], version = 1): StoredScheduleDay
{
	return {
		date,
		fetchedAt: "2026-01-01T00:00:00.000Z",
		windowMode: "cache",
		version,
		lastChangedAt: "2026-01-01T00:00:00.000Z",
		games: games.map((game) => ({
			gamePk: game.gamePk,
			gameDate: `${date}T23:05:00Z`,
			officialDate: date,
			...game.gameType !== undefined && {
				gameType: game.gameType,
			},
			teams: {
				home: {
					id: 147,
					abbreviation: "HOM",
					name: "Home",
					teamName: "Home",
				},
				away: {
					id: 111,
					abbreviation: "AWY",
					name: "Away",
					teamName: "Away",
				},
			},
			venue: null,
		})),
	} as unknown as StoredScheduleDay;
}

/**
 * Stores game `gamePk` on `date` at `version` (`make`'s fixture game, re-keyed), its state row with `code`, and, unless
 * `gameType` is `false`, its schedule day listing it with `gameType` (`undefined`: untyped, as before S167).
 */
export async function storeFactsGame(stores: PlayerFactsStores, make: (gamePk: number, date: string) => Promise<GameSnapshot>, gamePk: number, date: string, options: {
	version?: number;
	code?: string;
	gameType?: string | false;
	stateRow?: boolean;
} = {}): Promise<GameSnapshot>
{
	const version = options.version ?? 1;
	const game = {
		...await make(gamePk, date),
		version,
		lastChangedAt: new Date(Date.parse("2026-01-01T00:00:00.000Z") + version * 1000).toISOString(),
	};
	await stores.games.upsert(game);
	if (options.stateRow !== false)
	{
		await stores.gameStates.write([gameStateRow(gamePk, version, {
			officialDate: date,
			state: {
				...gameStateRow(gamePk, version).state,
				status: {
					abstractGameState: "Final",
					codedGameState: options.code ?? "F",
					detailedState: "Final",
				},
			},
		})]);
	}
	if (options.gameType !== false)
	{
		const stored = await stores.schedules.getByDate(date);
		const listed = (stored?.games ?? []).filter((listedGame) => listedGame.gamePk !== gamePk).map((listedGame) => ({
			gamePk: listedGame.gamePk,
			...listedGame.gameType !== undefined && {
				gameType: listedGame.gameType,
			},
		}));
		await stores.schedules.upsert(factsScheduleDay(date, [...listed, {
			gamePk,
			...options.gameType !== undefined && {
				gameType: options.gameType,
			},
		}], (stored?.version ?? 0) + 1));
	}
	return game;
}

/** One batter's row with `pitches` pitches (the rest zero), for the contract's writes. */
export function factsRow(playerId: number, pitches: number, role: PlayerGameFacts["role"] = "batter"): PlayerGameFacts
{
	return {
		playerId,
		role,
		teamId: 147,
		plateAppearances: 1,
		strikeouts: 0,
		walks: 0,
		battedBalls: 0,
		launchSpeedSum: 0,
		launchSpeedMax: null,
		hardHitBalls: 0,
		barrels: 0,
		pitches,
		swings: 0,
		whiffs: 0,
		zonePitches: 0,
		outOfZonePitches: 0,
		chases: 0,
		trackedSwings: 0,
		batSpeedSum: 0,
		fourSeamPitches: 0,
		fourSeamSpeedSum: 0,
		fourSeamSpinPitches: 0,
		fourSeamSpinSum: 0,
		curveballSpinPitches: 0,
		curveballSpinSum: 0,
		extensionPitches: 0,
		extensionSum: 0.5,
	};
}

/**
 * Case (S233 AC 4): BT's own player facts, for any `PlayerFactsRepository` adapter over the stores it reads. A game's
 * facts and record are replaced together, only by a newer game version or a higher extractor version; a write that
 * fails part-way leaves the old facts and versions; finishing or failing a game clears its claim; the due statement
 * claims a final game with a state row once, and two racing claims never take one game.
 */
export function describePlayerFactsContract(label: string, create: () => PlayerFactsStores, make: (gamePk: number, date: string) => Promise<GameSnapshot>): void
{
	describe(`${label} — player facts contract (S233)`, () =>
	{
		const T = "2026-07-10T16:00:00.000Z";
		const write = (version: number, facts: PlayerGameFacts[], extra: Partial<PlayerFactsWrite> = {}): PlayerFactsWrite => ({
			gamePk: 71,
			season: 2026,
			officialDate: "2026-07-09",
			gameType: "R",
			homeTeamId: 147,
			awayTeamId: 111,
			statusCode: "F",
			version,
			extractorVersion: 1,
			at: T,
			facts,
			pitchTypeFacts: [],
			rest: false,
			...extra,
		});
		const sorted = (rows: PlayerGameFacts[]) => [...rows].sort((a, b) => a.playerId - b.playerId);

		it("S233 AC 4: a game's facts and record are replaced together, only by a newer version or a higher extractor version", async () =>
		{
			const { playerFacts } = create();
			expect(await playerFacts.replaceGameFacts(write(2, [factsRow(1, 4), factsRow(2, 5)]))).toBe(true);
			expect(sorted(await playerFacts.factsOf(71))).toEqual([factsRow(1, 4), factsRow(2, 5)]);
			expect(await playerFacts.gameRecord(71)).toMatchObject({
				season: 2026,
				gameType: "R",
				homeTeamId: 147,
				awayTeamId: 111,
				statusCode: "F",
				extractedVersion: 2,
				extractorVersion: 1,
				extractedAt: T,
				claimedAt: null,
				triedAt: null,
			});
			// The same version again, or an older one: refused, the stored facts kept.
			expect(await playerFacts.replaceGameFacts(write(2, [factsRow(9, 1)]))).toBe(false);
			expect(await playerFacts.replaceGameFacts(write(1, [factsRow(9, 1)]))).toBe(false);
			expect(sorted(await playerFacts.factsOf(71))).toEqual([factsRow(1, 4), factsRow(2, 5)]);
			// A newer version replaces them: a player it no longer holds is gone.
			expect(await playerFacts.replaceGameFacts(write(3, [factsRow(2, 6), factsRow(3, 1, "pitcher")]))).toBe(true);
			expect(sorted(await playerFacts.factsOf(71))).toEqual([factsRow(2, 6), factsRow(3, 1, "pitcher")]);
			// The same game version at a higher extractor version replaces them too.
			expect(await playerFacts.replaceGameFacts(write(3, [factsRow(2, 7)], {
				extractorVersion: 2,
			}))).toBe(true);
			expect(await playerFacts.factsOf(71)).toEqual([factsRow(2, 7)]);
			expect((await playerFacts.gameRecord(71))?.extractorVersion).toBe(2);
		});

		it("S233 AC 4: a write that fails part-way leaves the old facts, extracted_version and extractor_version", async () =>
		{
			const { playerFacts } = create();
			await playerFacts.replaceGameFacts(write(2, [factsRow(1, 4)]));
			const bad = {
				...factsRow(2, 5),
				role: "umpire",
			} as unknown as PlayerGameFacts;
			await expect(playerFacts.replaceGameFacts(write(3, [factsRow(1, 9), bad], {
				extractorVersion: 2,
			}))).rejects.toThrow();
			expect(await playerFacts.factsOf(71)).toEqual([factsRow(1, 4)]);
			expect(await playerFacts.gameRecord(71)).toMatchObject({
				extractedVersion: 2,
				extractorVersion: 1,
			});
		});

		it("S230 AC 2: a game's results by pitch type are written in the same statement as its facts and record: replaced together, refused together, all or none", async () =>
		{
			const { playerFacts } = create();
			const pitchType = (playerId: number, pitchTypeCode: string, pitches: number, role: PlayerGameFacts["role"] = "batter"): PlayerGamePitchTypeFacts => ({
				playerId,
				role,
				pitchType: pitchTypeCode,
				...emptyPitchTypeCounts(),
				pitches,
			});
			const byKey = (rows: PlayerGamePitchTypeFacts[]) => [...rows].sort((a, b) => a.playerId - b.playerId || (a.pitchType < b.pitchType ? -1 : 1));
			expect(await playerFacts.replaceGameFacts(write(2, [factsRow(1, 4)], {
				pitchTypeFacts: [pitchType(1, "FF", 3), pitchType(1, "none", 0), pitchType(2, "SL", 1, "pitcher")],
			}))).toBe(true);
			expect(byKey(await playerFacts.pitchTypeFactsOf(71))).toEqual([pitchType(1, "FF", 3), pitchType(1, "none", 0), pitchType(2, "SL", 1, "pitcher")]);
			// A refused write (the same version) leaves them; a newer one replaces them, a key it no longer holds gone.
			expect(await playerFacts.replaceGameFacts(write(2, [factsRow(1, 4)], {
				pitchTypeFacts: [pitchType(9, "CU", 1)],
			}))).toBe(false);
			expect(await playerFacts.pitchTypeFactsOf(71)).toHaveLength(3);
			expect(await playerFacts.replaceGameFacts(write(3, [factsRow(1, 4)], {
				pitchTypeFacts: [pitchType(1, "FF", 5)],
			}))).toBe(true);
			expect(await playerFacts.pitchTypeFactsOf(71)).toEqual([pitchType(1, "FF", 5)]);
			// A failing pitch-type row (a role the CHECK refuses) fails the whole write: facts, record and pitch types kept.
			const bad = {
				...pitchType(1, "SL", 1),
				role: "umpire",
			} as unknown as PlayerGamePitchTypeFacts;
			await expect(playerFacts.replaceGameFacts(write(4, [factsRow(1, 9)], {
				pitchTypeFacts: [pitchType(1, "FF", 9), bad],
			}))).rejects.toThrow();
			expect(await playerFacts.pitchTypeFactsOf(71)).toEqual([pitchType(1, "FF", 5)]);
			expect(await playerFacts.factsOf(71)).toEqual([factsRow(1, 4)]);
			expect((await playerFacts.gameRecord(71))?.extractedVersion).toBe(3);
			// A re-extraction that comes out equal leaves extractedAt (S230 review); one that changes only the results by pitch
			// type moves it.
			const before = (await playerFacts.gameRecord(71))?.extractedAt;
			const later = "2026-07-11T16:00:00.000Z";
			expect(await playerFacts.replaceGameFacts(write(5, [factsRow(1, 4)], {
				pitchTypeFacts: [pitchType(1, "FF", 5)],
				at: later,
			}))).toBe(true);
			expect((await playerFacts.gameRecord(71))?.extractedAt).toBe(before);
			const latest = "2026-07-12T16:00:00.000Z";
			expect(await playerFacts.replaceGameFacts(write(6, [factsRow(1, 4)], {
				pitchTypeFacts: [pitchType(1, "FF", 6)],
				at: latest,
			}))).toBe(true);
			expect((await playerFacts.gameRecord(71))?.extractedAt).toBe(latest);
			expect(await playerFacts.pitchTypeFactsOf(71)).toEqual([pitchType(1, "FF", 6)]);
		});

		it("S233 AC 4: finishing or failing a game clears its claim; failing keeps its facts and sets triedAt", async () =>
		{
			const stores = create();
			await storeFactsGame(stores, make, 71, "2026-07-09", {
				gameType: "R",
			});
			const claimed = await stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(T)));
			expect(claimed.games.map((game) => game.gamePk)).toEqual([71]);
			expect((await stores.playerFacts.gameRecord(71))?.claimedAt).toBe(T);
			await stores.playerFacts.replaceGameFacts(write(1, [factsRow(1, 4)]));
			expect((await stores.playerFacts.gameRecord(71))?.claimedAt).toBeNull();
			// A newer version of the game, claimed again and failed.
			await storeFactsGame(stores, make, 71, "2026-07-09", {
				version: 2,
				gameType: "R",
			});
			const later = new Date(Date.parse(T) + 60_000).toISOString();
			expect((await stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(later)))).games.map((game) => game.gamePk)).toEqual([71]);
			await stores.playerFacts.failGame(71, later, "R");
			expect(await stores.playerFacts.gameRecord(71)).toMatchObject({
				claimedAt: null,
				triedAt: later,
				extractedVersion: 1,
			});
			expect(await stores.playerFacts.factsOf(71)).toEqual([factsRow(1, 4)]);
			// A refused write clears the claim too.
			const third = new Date(Date.parse(T) + 2 * 3_600_000).toISOString();
			expect((await stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(third)))).games).toHaveLength(1);
			expect(await stores.playerFacts.replaceGameFacts(write(1, []))).toBe(false);
			expect((await stores.playerFacts.gameRecord(71))?.claimedAt).toBeNull();
		});

		it("S233 AC 4: the due statement claims a final game with a state row once, with its day's types; not a live one, nor one without a state row", async () =>
		{
			const stores = create();
			await storeFactsGame(stores, make, 71, "2026-07-09", {
				gameType: "R",
			});
			await storeFactsGame(stores, make, 72, "2026-07-09", {
				gameType: "R",
				code: "I",
			});
			await storeFactsGame(stores, make, 73, "2026-07-10", {
				stateRow: false,
			});
			const claim = await stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(T)));
			expect(claim.from).toBe("recent");
			expect(claim.games).toEqual([{
				gamePk: 71,
				officialDate: "2026-07-09",
				version: 1,
				statusCode: "F",
				recordedType: null,
				dayGames: [{
					gamePk: 71,
					gameType: "R",
					homeTeamId: 147,
					awayTeamId: 111,
				}, {
					gamePk: 72,
					gameType: "R",
					homeTeamId: 147,
					awayTeamId: 111,
				}],
			}]);
			// Inside its lease, nothing more is due.
			expect((await stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(T)))).games).toEqual([]);
		});

		it("S233 AC 4: two racing claims never take one game", async () =>
		{
			const stores = create();
			for (const gamePk of [81, 82, 83]) await storeFactsGame(stores, make, gamePk, "2026-07-09", {
				gameType: "R",
			});
			const [a, b] = await Promise.all([
				stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(T))),
				stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(T))),
			]);
			const taken = [...a.games, ...b.games].map((game) => game.gamePk).sort();
			expect(taken).toEqual([81, 82, 83]);
		});

		it("S233 AC 4: the gate reads the season's newest extraction, a live claim and the sweep's passes", async () =>
		{
			const stores = create();
			expect(await stores.playerFacts.gateReading(2026, T)).toEqual({
				newestExtractedAt: null,
				claimed: false,
				passesFinished: 0,
				passExtractorVersion: null,
			});
			await stores.playerFacts.replaceGameFacts(write(1, [factsRow(1, 4)]));
			// At the current extractor version, as the claim below runs (raised to 2 by S230), so the pass stays finished.
			await stores.playerFacts.finishPass(PLAYER_FACTS_EXTRACTOR_VERSION, T);
			await storeFactsGame(stores, make, 72, "2026-07-09", {
				gameType: "R",
			});
			await stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(T)));
			expect(await stores.playerFacts.gateReading(2026, new Date(Date.parse(T) - 1000).toISOString())).toEqual({
				newestExtractedAt: T,
				claimed: true,
				passesFinished: 1,
				passExtractorVersion: PLAYER_FACTS_EXTRACTOR_VERSION,
			});
			expect((await stores.playerFacts.gateReading(2026, T)).claimed).toBe(false);
			expect((await stores.playerFacts.gateReading(2025, new Date(Date.parse(T) - 1000).toISOString())).newestExtractedAt).toBeNull();
		});

		it("S233 AC 4: a row missing a required fact (a null team) is refused whole, leaving the old facts and versions", async () =>
		{
			const { playerFacts } = create();
			await playerFacts.replaceGameFacts(write(2, [factsRow(1, 4)]));
			const teamless = {
				...factsRow(2, 5),
				teamId: null,
			} as unknown as PlayerGameFacts;
			await expect(playerFacts.replaceGameFacts(write(3, [factsRow(1, 9), teamless]))).rejects.toThrow();
			expect(await playerFacts.factsOf(71)).toEqual([factsRow(1, 4)]);
			expect((await playerFacts.gameRecord(71))?.extractedVersion).toBe(2);
		});

		it("S233 AC 4: extractedAt moves only when a write changes the stored rows (S230 review): an equal re-extraction and a factless record leave it", async () =>
		{
			const { playerFacts } = create();
			const at = (minutes: number) => new Date(Date.parse(T) + minutes * 60_000).toISOString();
			// A factless first record (not regular season): recorded, never extracted.
			expect(await playerFacts.replaceGameFacts(write(1, [], {
				gameType: "S",
				at: at(0),
			}))).toBe(true);
			expect(await playerFacts.gameRecord(71)).toMatchObject({
				extractedVersion: 1,
				extractedAt: null,
			});
			// Rows stored: it moves; a re-extraction holding the same rows leaves it; one that changes a value moves it again.
			await playerFacts.replaceGameFacts(write(2, [factsRow(1, 4)], {
				at: at(1),
			}));
			expect((await playerFacts.gameRecord(71))?.extractedAt).toBe(at(1));
			expect(await playerFacts.replaceGameFacts(write(3, [factsRow(1, 4)], {
				at: at(2),
			}))).toBe(true);
			expect(await playerFacts.gameRecord(71)).toMatchObject({
				extractedVersion: 3,
				extractedAt: at(1),
			});
			await playerFacts.replaceGameFacts(write(3, [factsRow(1, 5)], {
				extractorVersion: 9,
				at: at(2),
			}));
			expect((await playerFacts.gameRecord(71))?.extractedAt).toBe(at(2));
			// The same rows filed under another date (a game moved, re-extracted equal): it moves, since the pass dates rows by it.
			await playerFacts.replaceGameFacts(write(3, [factsRow(1, 5)], {
				extractorVersion: 10,
				officialDate: "2026-07-10",
				at: at(2.5),
			}));
			expect(await playerFacts.gameRecord(71)).toMatchObject({
				officialDate: "2026-07-10",
				extractedAt: at(2.5),
			});
			// Its stored rows removed by a factless write: it moves.
			await playerFacts.replaceGameFacts(write(4, [], {
				gameType: null,
				rest: true,
				at: at(3),
			}));
			expect(await playerFacts.factsOf(71)).toEqual([]);
			expect((await playerFacts.gameRecord(71))?.extractedAt).toBe(at(3));
			// A factless re-record with nothing stored (an unknown type's daily retry): kept.
			await playerFacts.replaceGameFacts(write(4, [], {
				gameType: null,
				rest: true,
				at: at(4),
			}));
			expect(await playerFacts.gameRecord(71)).toMatchObject({
				extractedAt: at(3),
				triedAt: at(4),
			});
		});

		it("S237 AC 1a: barrels join the change comparison: a re-extraction whose only difference is the barrel count moves extractedAt, one storing the same count leaves it", async () =>
		{
			const { playerFacts } = create();
			const at = (minutes: number) => new Date(Date.parse(T) + minutes * 60_000).toISOString();
			const barrels = (count: number): PlayerGameFacts => ({
				...factsRow(1, 4),
				barrels: count,
			});
			await playerFacts.replaceGameFacts(write(1, [barrels(1)], {
				at: at(0),
			}));
			expect(await playerFacts.factsOf(71)).toEqual([barrels(1)]);
			// The same count again (a newer game version): stored as it was, extractedAt kept.
			expect(await playerFacts.replaceGameFacts(write(2, [barrels(1)], {
				at: at(1),
			}))).toBe(true);
			expect((await playerFacts.gameRecord(71))?.extractedAt).toBe(at(0));
			// Only the barrel count differs: it moves, and the new count is stored.
			expect(await playerFacts.replaceGameFacts(write(3, [barrels(2)], {
				at: at(2),
			}))).toBe(true);
			expect((await playerFacts.gameRecord(71))?.extractedAt).toBe(at(2));
			expect(await playerFacts.factsOf(71)).toEqual([barrels(2)]);
		});

		it("S233 AC 4: an instant that isn't a toISOString one is refused, writing nothing", async () =>
		{
			const stores = create();
			const bad = "2026-07-10 16:00:00+00";
			await expect(stores.playerFacts.replaceGameFacts(write(1, [factsRow(1, 4)], {
				at: bad,
			}))).rejects.toThrow();
			expect(await stores.playerFacts.gameRecord(71)).toBeNull();
			await stores.playerFacts.replaceGameFacts(write(1, [factsRow(1, 4)]));
			await expect(stores.playerFacts.failGame(71, bad, "R")).rejects.toThrow();
			expect((await stores.playerFacts.gameRecord(71))?.triedAt).toBeNull();
			await expect(stores.playerFacts.finishPass(1, bad)).rejects.toThrow();
			expect(await stores.playerFacts.sweep()).toBeNull();
			await expect(stores.playerFacts.claimDueGames({
				...playerFactsDueQuery(new Date(T)),
				at: bad,
			})).rejects.toThrow();
			expect(await stores.playerFacts.sweep()).toBeNull();
		});

		it("S233 AC 4: a run at an older extractor version never moves a newer pass's cursor", async () =>
		{
			const stores = create();
			await stores.playerFacts.finishPass(2, T);
			const claim = await stores.playerFacts.claimDueGames(playerFactsDueQuery(new Date(T), 1));
			expect(claim.sweepMoved).toBe(false);
			expect(await stores.playerFacts.sweep()).toMatchObject({
				sweepDate: null,
				passExtractorVersion: 2,
				passesFinished: 1,
			});
		});

		it("S233 AC 4: failing a game recorded with an unknown type, with the type the run resolved, records that type as not yet extracted", async () =>
		{
			const stores = create();
			await stores.playerFacts.replaceGameFacts(write(1, [], {
				gameType: null,
				rest: true,
			}));
			const later = new Date(Date.parse(T) + 86_400_000).toISOString();
			await stores.playerFacts.failGame(71, later, "R");
			expect(await stores.playerFacts.gameRecord(71)).toMatchObject({
				gameType: "R",
				extractedVersion: null,
				extractorVersion: null,
				triedAt: later,
				claimedAt: null,
			});
			// A failure whose type is still unknown keeps the unknown record, resting it a day.
			await stores.playerFacts.replaceGameFacts(write(2, [], {
				gameType: null,
				rest: true,
			}));
			await stores.playerFacts.failGame(71, later, null);
			expect(await stores.playerFacts.gameRecord(71)).toMatchObject({
				gameType: null,
				extractedVersion: 2,
				extractorVersion: 1,
				triedAt: later,
			});
			// A failure on a game recorded with a known type keeps its type and versions.
			await stores.playerFacts.replaceGameFacts(write(3, [factsRow(1, 4)]));
			await stores.playerFacts.failGame(71, later, "R");
			expect(await stores.playerFacts.gameRecord(71)).toMatchObject({
				gameType: "R",
				extractedVersion: 3,
				extractorVersion: 1,
				triedAt: later,
			});
		});
	});
}

/** The stores the percentile contract (S237) composes: the facts it ranks, the rankings, and a double's staged ranking. */
export type PlayerPercentileStores = {
	playerFacts: PlayerFactsRepository;
	percentiles: PlayerPercentileRepository;
	/**
	 * The in-memory double never ranks (no TypeScript copy of the formula, S237 AC 2): it stages the rows a ranking of
	 * `season` writes. Absent for Postgres, whose statement ranks the stored facts itself.
	 */
	stage?: (season: number, rows: Omit<PlayerPercentileRow, "season">[]) => void;
};

/**
 * Case (S237 AC 6–7): BT's own percentile rankings, for any `PlayerPercentileRepository` adapter. A ranking replaces the
 * season's rows and its state row together, or neither: only when its state row's compare-and-set (or a season's first
 * insert) wins. The route's reads: the newest ranked season, and the asked ids' rows, each once, an id past
 * `PERSON_ID_MAX` (2147483648) answering no row rather than failing. Two batters' max exit velocities (a pool of every
 * batter with a batted ball) rank them 1 and 100; with one left the pool ranks no one, and both rows are deleted.
 */
export function describePlayerPercentileContract(label: string, create: () => PlayerPercentileStores): void
{
	describe(`${label} — player percentile contract (S237)`, () =>
	{
		const T = "2026-07-10T16:00:00.000Z";
		const LATER = "2026-07-11T16:00:00.000Z";
		const batter = (playerId: number, launchSpeedMax: number | null): PlayerGameFacts => ({
			...factsRow(playerId, 4),
			battedBalls: launchSpeedMax === null ? 0 : 1,
			launchSpeedSum: launchSpeedMax ?? 0,
			launchSpeedMax,
		});
		const extract = (playerFacts: PlayerFactsRepository, version: number, facts: PlayerGameFacts[], at: string) => playerFacts.replaceGameFacts({
			gamePk: 81,
			season: 2026,
			officialDate: "2026-07-09",
			gameType: "R",
			homeTeamId: 147,
			awayTeamId: 111,
			statusCode: "F",
			version,
			extractorVersion: 1,
			at,
			facts,
			pitchTypeFacts: [],
			rest: false,
		});
		const RANKED: Omit<PlayerPercentileRow, "season">[] = [{
			personId: 1,
			metric: "batter_exit_velocity_max",
			value: 100,
			percentile: 1,
		}, {
			personId: 2,
			metric: "batter_exit_velocity_max",
			value: 110,
			percentile: 100,
		}];

		it("S237 AC 7: a ranking replaces the season's rows and its state row together, only when its compare-and-set wins; S237 AC 6: the route's reads", async () =>
		{
			const {
				playerFacts, percentiles, stage,
			} = create();
			expect(await percentiles.newestSeason()).toBeNull();
			await extract(playerFacts, 1, [batter(1, 100), batter(2, 110)], T);
			stage?.(2026, RANKED);
			expect(await percentiles.check(2026)).toEqual({
				newestFactsSeason: 2026,
				states: [],
			});
			expect(await percentiles.rank({
				season: 2026,
				watermark: T,
				at: T,
				read: null,
			})).toEqual({
				written: true,
				rows: 2,
				removed: 0,
			});
			const state = {
				season: 2026,
				watermark: T,
				rankedAt: T,
			};
			expect(await percentiles.state(2026)).toEqual(state);
			expect((await percentiles.check(2026)).states).toEqual([state]);
			// A second first-ranking, or one from a stale reading: nothing changes, the state row included.
			for (const read of [null, {
				...state,
				rankedAt: LATER,
			}])
			{
				expect((await percentiles.rank({
					season: 2026,
					watermark: LATER,
					at: LATER,
					read,
				})).written).toBe(false);
			}
			expect(await percentiles.state(2026)).toEqual(state);
			// The route's reads: the newest season; each asked id once, by id; an id past PERSON_ID_MAX is no row.
			expect(await percentiles.newestSeason()).toBe(2026);
			const rows = RANKED.map((row) => ({
				season: 2026,
				...row,
			}));
			expect(await percentiles.percentilesOf(2026, [2, 1, 2, 2147483648])).toEqual(rows);
			expect(await percentiles.percentilesOf(2026, [2147483648])).toEqual([]);
			expect(await percentiles.percentilesOf(2025, [1, 2])).toEqual([]);
			// The facts change (player 1 no longer has a batted ball): a pool of one ranks no one, so both rows are deleted.
			await extract(playerFacts, 2, [batter(1, null), batter(2, 110)], LATER);
			stage?.(2026, []);
			expect(await percentiles.rank({
				season: 2026,
				watermark: LATER,
				at: LATER,
				read: state,
			})).toEqual({
				written: true,
				rows: 0,
				removed: 2,
			});
			expect(await percentiles.percentilesOf(2026, [1, 2])).toEqual([]);
			expect(await percentiles.state(2026)).toEqual({
				season: 2026,
				watermark: LATER,
				rankedAt: LATER,
			});
		});
	});
}

/**
 * A hand-written snapshot member (never a real member's data): `id` names it, and its figures are made up.
 * Exported for the job's and the personal-data store's tests, which write the same shape.
 */
export function handWrittenPatreonMember(id: string, cents = 6000): PatreonSnapshotMember
{
	return {
		patreonUserId: id,
		tiers: [{
			id: "tier-hand-written",
			title: "Hand-written tier",
			amountCents: 500,
		}],
		patronStatus: "former_patron",
		campaignLifetimeSupportCents: cents,
		pledgeRelationshipStart: "2020-04-01T00:00:00.000Z",
	};
}

/** Case (u): the Patreon members snapshot's store (S298 AC 4–6), the same answers from every adapter. */
export function describePatreonSnapshotContract(label: string, create: () => PatreonSnapshotRepository): void
{
	describe(`${label} — Patreon snapshot contract (S298)`, () =>
	{
		const T = "2026-12-03T12:00:00.000Z";
		const later = (ms: number) => new Date(Date.parse(T) + ms).toISOString();

		it("S298 AC 4: a row written is found; a take answers it and a second take answers none; another member's row is untouched", async () =>
		{
			const repo = create();
			await repo.upsertMembers([handWrittenPatreonMember("p-1"), handWrittenPatreonMember("p-2", 1200)], T);
			const first = {
				...handWrittenPatreonMember("p-1"),
				readAt: T,
			};
			expect(await repo.find("p-1")).toEqual(first);
			expect(await repo.find("nobody")).toBeNull();
			expect(await repo.take("p-1")).toEqual(first);
			expect(await repo.take("p-1")).toBeNull();
			expect(await repo.find("p-1")).toBeNull();
			expect(await repo.find("p-2")).toEqual({
				...handWrittenPatreonMember("p-2", 1200),
				readAt: T,
			});
			expect(await repo.take("nobody")).toBeNull();
		});

		it("S298 AC 5: a page written again changes nothing, its rows' read time included; a changed member keeps its first read time", async () =>
		{
			const repo = create();
			const page = [handWrittenPatreonMember("p-1"), handWrittenPatreonMember("p-2")];
			await repo.upsertMembers(page, T);
			await repo.upsertMembers(page, later(60_000));
			for (const member of page)
			{
				expect(await repo.find(member.patreonUserId)).toEqual({
					...member,
					readAt: T,
				});
			}
			await repo.upsertMembers([handWrittenPatreonMember("p-1", 9000)], later(120_000));
			expect(await repo.find("p-1")).toEqual({
				...handWrittenPatreonMember("p-1", 9000),
				readAt: T,
			});
			await repo.upsertMembers([], later(180_000));
		});

		it("S298 AC 6: deleteReadBefore deletes only rows first read before the line and counts them", async () =>
		{
			const repo = create();
			await repo.upsertMembers([handWrittenPatreonMember("old")], T);
			await repo.upsertMembers([handWrittenPatreonMember("line")], later(1000));
			await repo.upsertMembers([handWrittenPatreonMember("new")], later(2000));
			expect(await repo.deleteReadBefore(later(1000))).toBe(1);
			expect(await repo.find("old")).toBeNull();
			expect(await repo.find("line")).not.toBeNull();
			expect(await repo.find("new")).not.toBeNull();
			expect(await repo.deleteReadBefore(later(1000))).toBe(0);
		});

		it("S298 AC 5: the read's progress starts empty, moves its cursor, waits, completes with a count and records one refusal", async () =>
		{
			const repo = create();
			expect(await repo.progress()).toEqual({
				cursor: null,
				completedAt: null,
				memberCount: null,
				notBefore: null,
				refusedStatus: null,
				refusedFingerprint: null,
			});
			await repo.waitUntil(later(30_000));
			expect((await repo.progress()).notBefore).toBe(later(30_000));
			await repo.advance("cursor-2");
			expect(await repo.progress()).toMatchObject({
				cursor: "cursor-2",
				notBefore: null,
			});
			await repo.upsertMembers([handWrittenPatreonMember("p-1"), handWrittenPatreonMember("p-2")], T);
			expect(await repo.complete(later(60_000))).toBe(2);
			expect(await repo.progress()).toEqual({
				cursor: "cursor-2",
				completedAt: later(60_000),
				memberCount: 2,
				notBefore: null,
				refusedStatus: null,
				refusedFingerprint: null,
			});
			// The completion record outlives the rows it counted.
			expect(await repo.deleteReadBefore(later(60_000))).toBe(2);
			expect((await repo.progress()).memberCount).toBe(2);
		});

		it("S298 AC 5: a refusal is recorded once per credentials, a new pair's refusal replaces it, and a page or the completion clears it", async () =>
		{
			const repo = create();
			expect(await repo.refuse(401, "fingerprint-a")).toBe(true);
			expect(await repo.refuse(403, "fingerprint-a")).toBe(false);
			expect(await repo.progress()).toMatchObject({
				refusedStatus: 401,
				refusedFingerprint: "fingerprint-a",
			});
			expect(await repo.refuse(404, "fingerprint-b")).toBe(true);
			expect(await repo.progress()).toMatchObject({
				refusedStatus: 404,
				refusedFingerprint: "fingerprint-b",
			});
			await repo.advance("cursor-2");
			expect(await repo.progress()).toMatchObject({
				cursor: "cursor-2",
				refusedStatus: null,
				refusedFingerprint: null,
			});
			expect(await repo.refuse(401, "fingerprint-b")).toBe(true);
			await repo.complete(T);
			expect(await repo.progress()).toMatchObject({
				completedAt: T,
				refusedStatus: null,
				refusedFingerprint: null,
			});
		});

		it("S298 AC 5: a first write of any kind makes the progress record", async () =>
		{
			const completed = create();
			expect(await completed.complete(T)).toBe(0);
			expect(await completed.progress()).toMatchObject({
				completedAt: T,
				memberCount: 0,
			});
			const refused = create();
			expect(await refused.refuse(403, "fingerprint-a")).toBe(true);
			expect((await refused.progress()).refusedStatus).toBe(403);
		});
	});
}
