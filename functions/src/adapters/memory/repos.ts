import type { ClipViewEvent } from "@bt/domain/clip-views";
import type { ExtrasHeld } from "@bt/domain/extras-repair";
import type {
	GameStateFields, GameStateRow, StoredScheduleDay,
} from "@bt/domain/game-state";
import type { GameRecheckCandidate } from "@bt/domain/past-finished";
import type { PatreonSnapshotMember, PatreonSnapshotRow } from "@bt/domain/patreon-snapshot";
import type { PlayerGamePitchTypeFacts } from "@bt/domain/pitch-type-facts";
import type { PlayerGameFacts } from "@bt/domain/player-facts";
import type { ScheduleDayTally } from "@bt/domain/schedule-month";
import type { ScheduleMonthCheck } from "@bt/domain/schedule-refresh";
import type { AccountSettings } from "@bt/domain/settings";
import type { GameProjection } from "@bt/domain/store";
import type {
	Entitlements, GameSnapshot, PatronTier, UserProfile,
} from "@bt/domain/types";
import { PG_INTEGER_MAX, PG_INTEGER_MIN } from "@bt/domain/api-routes";
import { addDays } from "@bt/domain/calendar-date";
import { contentHash } from "@bt/domain/content-hash";
import { downloadExpired } from "@bt/domain/downloads";
import { entitlementsForTier } from "@bt/domain/entitlements";
import { LATE_ASKS_CLAIM_LEASE_MS } from "@bt/domain/extras-repair";
import { GAME_RECHECK_CLAIM_LEASE_MS } from "@bt/domain/past-finished";
import {
	emptyPitchTypeCounts, PITCH_TYPE_COUNT_FIELDS, PITCH_TYPE_PASS_MAX_DATES, PITCH_TYPE_RETENTION_MAX_ROWS,
} from "@bt/domain/pitch-type-facts";
import { factsGameType } from "@bt/domain/player-facts";
import { PERSON_ID_MAX } from "@bt/domain/player-links";
import { scheduleDayTally } from "@bt/domain/schedule-month";
import { SCHEDULE_MONTH_CLAIM_LEASE_MS, SCHEDULE_MONTH_REFRESH_INTERVAL_MS } from "@bt/domain/schedule-refresh";
import type {
	ClipEngagementRepository,
	ClipEngagementRow,
	DataDownload,
	ExportStore,
	ExtrasRepairCursor,
	ExtrasRepairRepository,
	GameProjectionRepository,
	GameRepository,
	GameStateRepository,
	ReplayArtifact,
	ReplayArtifactRepository,
	DeletionLog,
	DeletionLogEntry,
	MailMessage,
	Mailer,
	OwedEdgePurge,
	OwedEdgePurgeRepository,
	PatreonSnapshotProgress,
	PatreonSnapshotRepository,
	PitchTypeAggregationKind,
	PitchTypeAggregationState,
	PitchTypeCheckQuery,
	PitchTypeCheckReading,
	PitchTypeEntry,
	PitchTypeGameReading,
	PitchTypeGameTotals,
	PitchTypePlayerTotals,
	PitchTypeResultsRepository,
	PitchTypeWrite,
	PitchTypeWriteResult,
	PlayerFactsClaim,
	PlayerFactsClaimedGame,
	PlayerFactsDueQuery,
	PlayerFactsGameRecord,
	PlayerFactsGateReading,
	PlayerFactsRepository,
	PlayerFactsSweep,
	PlayerFactsWrite,
	PlayerIdRepository,
	PlayerPercentileCheckReading,
	PlayerPercentileRankResult,
	PlayerPercentileRankWrite,
	PlayerPercentileRepository,
	PlayerPercentileRow,
	PlayerPercentileState,
	PlayerIdRow,
	RegisterFileState,
	RegisterFileWrite,
	ScheduleRepository,
	SettingsRepository,
	UserDataExport,
	UserRepository,
	VenueField,
	VenueFieldRepository,
} from "@bt/ports";

/** A JSON round-trip: what a Postgres `jsonb` column hands back, and never the caller's object. */
function jsonCopy<T>(value: T): T
{
	return JSON.parse(JSON.stringify(value)) as T;
}

/**
 * The behavior every in-memory test double shares, so they match the Postgres
 * adapter (S50) under the shared contract (S46): values are stored and read as
 * JSON copies (no aliasing — mutating a written or returned value never changes
 * the store), and a write applies only if its version is newer — the
 * `applyIfNewer` rule (ADR-022), over a version read by `versionOf` because a
 * projection carries it on its header.
 */
class VersionedMemoryStore<K, T>
{
	private readonly entries = new Map<K, T>();

	constructor(private readonly versionOf: (value: T) => number) {}

	get(key: K): T | null
	{
		const value = this.entries.get(key);
		return value === undefined ? null : jsonCopy(value);
	}

	/** Stores `value` if it is newer than what `key` holds; says whether it did (S216: an upsert reports a refusal). */
	put(key: K, value: T): boolean
	{
		const current = this.entries.get(key);
		if (current !== undefined && this.versionOf(value) <= this.versionOf(current)) return false;
		this.entries.set(key, jsonCopy(value));
		return true;
	}

	/** Stores each of `values` under `keyOf` as {@link put} does, the newest of one key's values only; returns the keys it took. */
	putMany(values: readonly T[], keyOf: (value: T) => K): K[]
	{
		const newest = new Map<K, T>();
		for (const value of values)
		{
			const held = newest.get(keyOf(value));
			if (held === undefined || this.versionOf(value) > this.versionOf(held)) newest.set(keyOf(value), value);
		}
		return [...newest].filter(([key, value]) => this.put(key, value)).map(([key]) => key);
	}

	values(): T[]
	{
		return [...this.entries.values()].map(jsonCopy);
	}

	clear(): void
	{
		this.entries.clear();
	}

	delete(key: K): void
	{
		this.entries.delete(key);
	}
}

/**
 * Schedule days in memory. It reads the games' state versions for `served_base` (S150 AC 6) from `gameStates`, the
 * game-state store beside it, as the Postgres statement reads `game_states`: required, so no double ever raises it by 0
 * for a game whose row it can't see.
 */
export class InMemoryScheduleRepository implements ScheduleRepository
{
	private readonly store = new VersionedMemoryStore<string, StoredScheduleDay>((d) => d.version);
	private readonly servedBases = new Map<string, number>();

	constructor(private readonly gameStates: InMemoryGameStateRepository) {}

	async getByDate(date: string): Promise<StoredScheduleDay | null>
	{
		return this.store.get(date);
	}

	async getWithServedBase(date: string): Promise<{ day: StoredScheduleDay;
		servedBase: number; } | null>
	{
		const day = this.store.get(date);
		return day ? {
			day,
			servedBase: this.servedBases.get(date) ?? 0,
		} : null;
	}

	/**
	 * The version-guarded write, and with it the `served_base` raise: the stored state versions of the games the stored
	 * day lists and `day` doesn't, read in the same synchronous step, as the Postgres statement reads them. Returns the
	 * `served_base` it left, or null when refused (S216).
	 */
	async upsert(day: StoredScheduleDay): Promise<number | null>
	{
		const before = this.store.get(day.date);
		if (before !== null && day.version <= before.version) return null;
		const listed = new Set(day.games.map((game) => game.gamePk));
		const raise = (before?.games ?? []).filter((game) => !listed.has(game.gamePk)).reduce((sum, game) => sum + this.gameStates.versionOf(game.gamePk), 0);
		this.store.put(day.date, day);
		const servedBase = (this.servedBases.get(day.date) ?? 0) + raise;
		this.servedBases.set(day.date, servedBase);
		return servedBase;
	}

	async listGameCounts(from: string, to: string): Promise<ScheduleDayTally[]>
	{
		return this.store.values()
			.filter((day) => day.date >= from && day.date <= to)
			.sort((a, b) => a.date.localeCompare(b.date))
			.map(scheduleDayTally);
	}

	async listGameListings(gamePks: readonly number[], from: string, to: string): Promise<{ date: string;
		gamePk: number; }[]>
	{
		const wanted = new Set(gamePks);
		return this.store.values()
			.filter((day) => day.date >= from && day.date <= to)
			.flatMap((day) => [...new Set(day.games.map((game) => game.gamePk).filter((gamePk) => wanted.has(gamePk)))].map((gamePk) => ({
				date: day.date,
				gamePk,
			})))
			.sort((a, b) => a.date.localeCompare(b.date) || a.gamePk - b.gamePk);
	}

	/** Each month's record (S194), the Postgres adapter's `schedule_months` rows. */
	private readonly months = new Map<string, ScheduleMonthCheck>();

	async listScheduleMonthChecks(from: string, to: string): Promise<ScheduleMonthCheck[]>
	{
		return [...this.months.values()]
			.filter((check) => check.month >= from && check.month <= to)
			.sort((a, b) => a.month.localeCompare(b.month))
			.map(jsonCopy);
	}

	/** Moves `checkedAt` forward only, as the Postgres adapter's guarded update does. */
	async recordScheduleMonthCheck(month: string, checkedAt: string): Promise<void>
	{
		const stored = this.months.get(month);
		if (stored?.checkedAt && !(Date.parse(checkedAt) > Date.parse(stored.checkedAt))) return;
		this.months.set(month, {
			month,
			checkedAt,
			claimedAt: stored?.claimedAt ?? null,
		});
	}

	/**
	 * Takes the claim only when the month is still due (unchecked, or checked at least the refresh
	 * interval before `at`) and unclaimed or claimed at least the lease before, as the Postgres
	 * adapter's conditional write does.
	 */
	async claimScheduleMonth(month: string, at: string): Promise<boolean>
	{
		const stored = this.months.get(month);
		if (stored?.claimedAt && Date.parse(at) - Date.parse(stored.claimedAt) < SCHEDULE_MONTH_CLAIM_LEASE_MS) return false;
		if (stored?.checkedAt && Date.parse(at) - Date.parse(stored.checkedAt) < SCHEDULE_MONTH_REFRESH_INTERVAL_MS) return false;
		this.months.set(month, {
			month,
			checkedAt: stored?.checkedAt ?? null,
			claimedAt: at,
		});
		return true;
	}

	/** Moves the claim forward only, as the Postgres adapter's guarded update does. */
	async holdScheduleMonth(month: string, claimedAt: string): Promise<void>
	{
		const stored = this.months.get(month);
		if (stored?.claimedAt && !(Date.parse(claimedAt) > Date.parse(stored.claimedAt))) return;
		this.months.set(month, {
			month,
			checkedAt: stored?.checkedAt ?? null,
			claimedAt,
		});
	}

	clear(): void
	{
		this.store.clear();
		this.servedBases.clear();
		this.months.clear();
	}
}

/**
 * `game_states` in memory (S150 AC 3), under the same write rule as the Postgres adapter. A state is "the same" as the
 * stored one only when the whole of it is, `version` and `lastChangedAt` included, as jsonb `=` compares the document
 * (`contentHash` of each, independent of key order like jsonb).
 */
export class InMemoryGameStateRepository implements GameStateRepository
{
	private readonly rows = new Map<number, GameStateRow>();

	async getByPk(gamePk: number): Promise<GameStateRow | null>
	{
		const row = this.rows.get(gamePk);
		return row ? jsonCopy(row) : null;
	}

	async getMany(gamePks: readonly number[]): Promise<GameStateRow[]>
	{
		return gamePks.flatMap((gamePk) => this.rows.has(gamePk) ? [jsonCopy(this.rows.get(gamePk)!)] : []);
	}

	/** The stored state version of `gamePk`, 0 when it has no row (what `served_base` adds for it). */
	versionOf(gamePk: number): number
	{
		return this.rows.get(gamePk)?.state.version ?? 0;
	}

	async write(rows: readonly GameStateRow[]): Promise<number[]>
	{
		const taken: number[] = [];
		for (const row of rows)
		{
			const stored = this.rows.get(row.gamePk);
			const feedTime = [stored?.feedTime ?? null, row.feedTime].filter((t): t is string => t !== null).sort().at(-1) ?? null;
			const startTime = row.startTime ?? stored?.startTime ?? null;
			if (!stored || row.state.version > stored.state.version)
			{
				// S161: a newer version with a line replaces the stored one; one without keeps it (a line never clears), as the
				// Postgres write's COALESCE does. No line at all is left out, as Postgres reads a null column.
				const winProbability = row.winProbability ?? stored?.winProbability;
				const { winProbability: _incoming, ...rest } = row;
				this.rows.set(row.gamePk, jsonCopy({
					...rest,
					feedTime,
					startTime,
					...winProbability && {
						winProbability,
					},
				}));
			}
			else if (row.state.version === stored.state.version && contentHash(row.state) === contentHash(stored.state)
				&& row.feedTime !== null && row.feedTime > (stored.feedTime ?? ""))
			{
				// The same state polled later: only the accepted feed time and the source move.
				this.rows.set(row.gamePk, {
					...stored,
					source: row.source,
					feedTime,
					startTime,
				});
			}
			else continue;
			taken.push(row.gamePk);
		}
		return taken;
	}

	clear(): void
	{
		this.rows.clear();
	}
}

/** A memory schedule store and the game-state store it reads `served_base` raises from (S150), linked as one database. */
export function memoryScheduleStores(): { schedules: InMemoryScheduleRepository;
	gameStates: InMemoryGameStateRepository; }
{
	const gameStates = new InMemoryGameStateRepository();
	return {
		schedules: new InMemoryScheduleRepository(gameStates),
		gameStates,
	};
}

/**
 * Game snapshots in memory. Given the game-state store beside it (`gameStates`), its re-check read (S212 AC 5) serves
 * each game's status from its row, as the Postgres statement joins `game_states`; without one, from the snapshot. Each
 * game's mark of owed late asks (S260) is kept apart from its snapshot, as the Postgres adapter keeps it beside the document.
 */
export class InMemoryGameRepository implements GameRepository
{
	private readonly store = new VersionedMemoryStore<number, GameSnapshot>((g) => g.version);
	/** Each game's mark (S260 AC 2), the Postgres adapter's `late_asks_owed_at`. */
	private readonly marks = new Map<number, string>();
	/** Each game's re-check record (S212 AC 5), the Postgres adapter's `game_rechecks` rows. */
	private readonly rechecks = new Map<number, { checkedAt: string | null;
		claimedAt: string | null; }>();

	constructor(private readonly gameStates?: InMemoryGameStateRepository) {}

	async getByPk(gamePk: number): Promise<GameSnapshot | null>
	{
		return this.store.get(gamePk);
	}

	async hasHighlight(gamePk: number, mediaId: string): Promise<boolean>
	{
		return (await this.store.get(gamePk))?.highlights.some((highlight) => highlight.id === mediaId) ?? false;
	}

	async upsert(game: GameSnapshot): Promise<void>
	{
		this.store.put(game.gamePk, game);
	}

	async getMany(gamePks: readonly number[]): Promise<GameSnapshot[]>
	{
		return [...new Set(gamePks)].flatMap((gamePk) => this.store.get(gamePk) ?? []);
	}

	async upsertMany(games: readonly GameSnapshot[]): Promise<number[]>
	{
		return this.store.putMany(games, (game) => game.gamePk);
	}

	async getStateFields(gamePks: readonly number[]): Promise<GameStateFields[]>
	{
		return gamePks.flatMap((gamePk) =>
		{
			const game = this.store.get(gamePk);
			const last = game?.plays.at(-1);
			return game ? [{
				gamePk,
				status: game.status,
				linescore: game.linescore,
				live: game.live,
				plays: last ? [{
					matchup: last.matchup,
				}] : [],
			}] : [];
		});
	}

	async listByDate(date: string): Promise<GameSnapshot[]>
	{
		return this.store.values().filter((g) => g.officialDate === date);
	}

	async listRecheckCandidates(from: string, to: string): Promise<GameRecheckCandidate[]>
	{
		const games = this.store.values().filter((g) => g.officialDate >= from && g.officialDate <= to).sort((a, b) => a.gamePk - b.gamePk);
		const rows = new Map((await this.gameStates?.getMany(games.map((g) => g.gamePk)) ?? []).map((row) => [row.gamePk, row]));
		return games.map((game) =>
		{
			const status = rows.get(game.gamePk)?.state.status ?? game.status;
			return {
				gamePk: game.gamePk,
				officialDate: game.officialDate,
				windowMode: game.windowMode,
				startTime: game.startTime ?? null,
				suspendedAt: game.suspendedAt ?? null,
				status: {
					codedGameState: status.codedGameState,
					detailedState: status.detailedState,
				},
				checkedAt: this.rechecks.get(game.gamePk)?.checkedAt ?? null,
				claimedAt: this.rechecks.get(game.gamePk)?.claimedAt ?? null,
			};
		});
	}

	/** Takes the claim only when the game is still due and unclaimed (or its claim has lapsed), as the Postgres adapter's conditional write does. */
	async claimGameRecheck(gamePk: number, at: string): Promise<boolean>
	{
		const stored = this.rechecks.get(gamePk);
		if (stored?.claimedAt && Date.parse(at) - Date.parse(stored.claimedAt) < GAME_RECHECK_CLAIM_LEASE_MS) return false;
		if (stored?.checkedAt && Date.parse(at) - Date.parse(stored.checkedAt) < SCHEDULE_MONTH_REFRESH_INTERVAL_MS) return false;
		this.rechecks.set(gamePk, {
			checkedAt: stored?.checkedAt ?? null,
			claimedAt: at,
		});
		return true;
	}

	/** Moves `checkedAt` forward only, as the Postgres adapter's guarded update does. */
	async recordGameRecheck(gamePk: number, checkedAt: string): Promise<void>
	{
		const stored = this.rechecks.get(gamePk);
		if (stored?.checkedAt && !(Date.parse(checkedAt) > Date.parse(stored.checkedAt))) return;
		this.rechecks.set(gamePk, {
			checkedAt,
			claimedAt: stored?.claimedAt ?? null,
		});
	}

	/** Moves the claim forward only, as the Postgres adapter's guarded update does. */
	async holdGameRecheck(gamePk: number, claimedAt: string): Promise<void>
	{
		const stored = this.rechecks.get(gamePk);
		if (stored?.claimedAt && !(Date.parse(claimedAt) > Date.parse(stored.claimedAt))) return;
		this.rechecks.set(gamePk, {
			checkedAt: stored?.checkedAt ?? null,
			claimedAt,
		});
	}

	/** S260 AC 2: the mark beside each game, outside its snapshot (the Postgres adapter's `late_asks_owed_at`). */
	async markLateAsksOwed(gamePks: readonly number[], at: string): Promise<void>
	{
		for (const gamePk of gamePks)
		{
			if (this.store.get(gamePk)) this.marks.set(gamePk, at);
		}
	}

	/** Clears the marks of `gamePks` still at `at` (the Postgres adapter's rule). */
	async clearLateAsksOwed(gamePks: readonly number[], at: string): Promise<void>
	{
		for (const gamePk of gamePks)
		{
			if (this.marks.get(gamePk) === at) this.marks.delete(gamePk);
		}
	}

	/** The oldest mark at least `LATE_ASKS_CLAIM_LEASE_MS` older than `at`, moved to `at` (the Postgres adapter's rule). */
	async claimLateAsksOwed(at: string): Promise<number | null>
	{
		const cutoff = new Date(Date.parse(at) - LATE_ASKS_CLAIM_LEASE_MS).toISOString();
		const oldest = [...this.marks].filter(([, mark]) => mark <= cutoff).sort(([, a], [, b]) => (a < b ? -1 : a > b ? 1 : 0))[0];
		if (!oldest) return null;
		this.marks.set(oldest[0], at);
		return oldest[0];
	}

	/** The mark of `gamePk`, if any (tests; no port reads it). */
	lateAsksOwedAt(gamePk: number): string | undefined
	{
		return this.marks.get(gamePk);
	}

	/** Every stored snapshot, for the in-memory extras repair cursor's scan (S260 AC 4). */
	snapshots(): GameSnapshot[]
	{
		return this.store.values();
	}

	clear(): void
	{
		this.store.clear();
		this.rechecks.clear();
		this.marks.clear();
	}
}

/**
 * The extras repair cursor in memory (S260 AC 4), under the Postgres adapter's rules (`extras_repair`): its scan reads
 * `games`' snapshots for what `ExtrasHeld` says of each, as the Postgres statement reads them out of the documents.
 */
export class InMemoryExtrasRepairRepository implements ExtrasRepairRepository
{
	private cursor: ExtrasRepairCursor & { done: boolean;
		leaseUntil: string | null; } = {
		beforeDate: null,
		beforeGamePk: null,
		state: {
			sources: {},
		},
		done: false,
		leaseUntil: null,
	};

	/** `gameStates`, when given, serves each game's status from its row, as the Postgres scan joins `game_states`. */
	constructor(private readonly games: InMemoryGameRepository, private readonly gameStates?: InMemoryGameStateRepository) {}

	async claimAndScan(now: string, until: string, cutoff: string, limit: number): Promise<{ cursor: ExtrasRepairCursor;
		games: ExtrasHeld[]; } | null>
	{
		if (this.cursor.done || (this.cursor.leaseUntil !== null && this.cursor.leaseUntil > now)) return null;
		this.cursor.leaseUntil = until;
		const { beforeDate, beforeGamePk } = this.cursor;
		const before = (game: GameSnapshot) => beforeDate === null
			? game.officialDate <= cutoff
			: game.officialDate < beforeDate || (game.officialDate === beforeDate && game.gamePk < (beforeGamePk ?? 0));
		const rows = new Map((this.gameStates ? await this.gameStates.getMany(this.games.snapshots().map((game) => game.gamePk)) : []).map((row) => [row.gamePk, row]));
		const games = this.games.snapshots().filter(before)
			.sort((a, b) => (a.officialDate === b.officialDate ? b.gamePk - a.gamePk : a.officialDate < b.officialDate ? 1 : -1))
			.slice(0, limit)
			.map((game) => ({
				gamePk: game.gamePk,
				officialDate: game.officialDate,
				codedGameState: rows.get(game.gamePk)?.state.status.codedGameState ?? game.status.codedGameState,
				uniforms: game.uniforms !== undefined,
				ruleSettings: game.ruleSettings !== undefined,
				pickMedia: game.playerOfTheGame?.media !== undefined,
				pickFan: game.playerOfTheGame?.fan !== undefined,
				playMetrics: game.playMetrics !== undefined,
			}));
		return {
			cursor: structuredClone({
				beforeDate,
				beforeGamePk,
				state: this.cursor.state,
			}),
			games,
		};
	}

	async move(until: string, cursor: ExtrasRepairCursor, done: boolean): Promise<boolean>
	{
		if (this.cursor.leaseUntil !== until) return false;
		this.cursor = {
			...structuredClone(cursor),
			done,
			leaseUntil: null,
		};
		return true;
	}

	/** Whether the walk has ended (tests; no port reads it). */
	get done(): boolean
	{
		return this.cursor.done;
	}
}

/** The purges BT still owes the edge, in memory (S212), under the Postgres adapter's rules (`owed_edge_purges`). */
export class InMemoryOwedEdgePurgeRepository implements OwedEdgePurgeRepository
{
	private readonly rows = new Map<string, OwedEdgePurge & { retryAt: string | null }>();
	/** The last version handed out: one counter for the store's life, as the Postgres adapter's sequence. */
	private lastVersion = 0;

	async owe(urls: readonly string[], at: string): Promise<void>
	{
		for (const url of new Set(urls))
		{
			this.rows.set(url, {
				url,
				owedAt: at,
				version: ++this.lastVersion,
				failures: 0,
				retryAt: null,
			});
		}
	}

	async listDue(at: string, limit: number): Promise<OwedEdgePurge[]>
	{
		return [...this.rows.values()]
			.filter((row) => row.retryAt === null || Date.parse(row.retryAt) <= Date.parse(at))
			.sort((a, b) => Date.parse(a.owedAt) - Date.parse(b.owedAt) || a.url.localeCompare(b.url))
			.slice(0, limit)
			.map(({ retryAt: _retryAt, ...owed }) => jsonCopy(owed));
	}

	async settle(purges: readonly Pick<OwedEdgePurge, "url" | "version">[]): Promise<void>
	{
		for (const purge of purges)
		{
			if (this.rows.get(purge.url)?.version === purge.version) this.rows.delete(purge.url);
		}
	}

	async defer(purges: readonly Pick<OwedEdgePurge, "url" | "version">[], retryAt: string): Promise<void>
	{
		for (const purge of purges)
		{
			const row = this.rows.get(purge.url);
			if (row?.version !== purge.version) continue;
			this.rows.set(purge.url, {
				...row,
				failures: row.failures + 1,
				retryAt,
			});
		}
	}
}

export class InMemoryGameProjectionRepository implements GameProjectionRepository
{
	private readonly store = new VersionedMemoryStore<number, GameProjection>((p) => p.header.version);

	async getByPk(gamePk: number): Promise<GameProjection | null>
	{
		return this.store.get(gamePk);
	}

	async upsert(projection: GameProjection): Promise<void>
	{
		this.store.put(projection.header.gamePk, projection);
	}

	async upsertMany(projections: readonly GameProjection[]): Promise<number[]>
	{
		return this.store.putMany(projections, (projection) => projection.header.gamePk);
	}

	clear(): void
	{
		this.store.clear();
	}
}

export class InMemoryReplayArtifactRepository implements ReplayArtifactRepository
{
	private readonly store = new VersionedMemoryStore<number, ReplayArtifact>((a) => a.version);

	async getByPk(gamePk: number): Promise<ReplayArtifact | null>
	{
		return this.store.get(gamePk);
	}

	async upsert(artifact: ReplayArtifact): Promise<void>
	{
		this.store.put(artifact.gamePk, artifact);
	}

	clear(): void
	{
		this.store.clear();
	}
}

/**
 * Each venue's field drawing (S105), versioned by when BT asked Savant (`fetchedAt`), newer only (ADR-022), and a kept
 * drawing never replaced by a later ask that got none, as the Postgres adapter's `setWhere` does.
 */
export class InMemoryVenueFieldRepository implements VenueFieldRepository
{
	private readonly store = new VersionedMemoryStore<number, VenueField>((field) => Date.parse(field.fetchedAt));

	async get(venueId: number): Promise<VenueField | null>
	{
		return this.store.get(venueId);
	}

	async upsert(field: VenueField): Promise<void>
	{
		if (field.svg === null && this.store.get(field.venueId)?.svg) return;
		this.store.put(field.venueId, field);
	}
}

/** Text compared by code unit, as Postgres's `COLLATE "C"` compares it, not by locale. */
function codeUnitOrder(a: string, b: string): number
{
	return a < b ? -1 : a > b ? 1 : 0;
}

/**
 * Orders clip engagement rows as both adapters answer them: by day, game, media id, event and shown position, text by
 * code unit (the Postgres adapter orders `COLLATE "C"`).
 */
function byEngagementKey(a: ClipEngagementRow, b: ClipEngagementRow): number
{
	return codeUnitOrder(a.viewDay, b.viewDay) || a.gamePk - b.gamePk || codeUnitOrder(a.mediaId, b.mediaId) || codeUnitOrder(a.event, b.event)
		|| a.shownPosition - b.shownPosition;
}

/**
 * The anonymous daily clip counts (S174), the Postgres adapter's test double: one row per key, its count raised by one per
 * `record`. JavaScript runs one call at a time, so two records of one key always end at 2, as Postgres's upsert does.
 */
export class InMemoryClipEngagementRepository implements ClipEngagementRepository
{
	private readonly rows = new Map<string, ClipEngagementRow>();

	async record(mediaId: string, gamePk: number, viewDay: string, event: ClipViewEvent, shownPosition: number): Promise<void>
	{
		const key = JSON.stringify([mediaId, gamePk, viewDay, event, shownPosition]);
		const row = this.rows.get(key);
		if (row) row.count += 1;
		else this.rows.set(key, {
			mediaId,
			gamePk,
			viewDay,
			event,
			shownPosition,
			count: 1,
		});
	}

	async countsFor(gamePk: number): Promise<ClipEngagementRow[]>
	{
		return [...this.rows.values()].filter((row) => row.gamePk === gamePk).map((row) => ({
			...row,
		})).sort(byEngagementKey);
	}

	async exportRange(fromDay: string, toDay: string): Promise<ClipEngagementRow[]>
	{
		return [...this.rows.values()].filter((row) => row.viewDay >= fromDay && row.viewDay <= toDay).map((row) => ({
			...row,
		})).sort(byEngagementKey);
	}
}

/**
 * Users, their identity links (ADR-019) and staging's tier overrides (S215, kept apart from the
 * real entitlements), stored as JSON copies like the
 * other doubles. Users carry no version: a user record changes by explicit
 * edits (profile, Patreon sync), not by ingest re-deliveries, so last write wins.
 */
export class InMemoryUserRepository implements UserRepository
{
	private readonly byUid = new Map<string, UserProfile>();
	/** `"<provider>\u0000<subject>"` → uid; NUL can't occur in either part, so keys can't collide. */
	private readonly links = new Map<string, string>();
	/** Staging's tier overrides (S215), apart from `byUid`'s real entitlements. */
	private readonly tierOverrides = new Map<string, PatronTier>();

	async getByUid(uid: string): Promise<UserProfile | null>
	{
		const user = this.byUid.get(uid);
		// S209 AC 9: derived from the tier as the Postgres adapter derives it, whatever the stored copy held.
		return user === undefined ? null : {
			...jsonCopy(user),
			entitlements: {
				...jsonCopy(user.entitlements),
				statsProviderChoice: entitlementsForTier(user.entitlements.tier).statsProviderChoice,
			},
		};
	}

	async upsert(user: UserProfile): Promise<void>
	{
		this.byUid.set(user.uid, jsonCopy(user));
	}

	async setEntitlements(uid: string, entitlements: Entitlements): Promise<void>
	{
		const existing = this.byUid.get(uid);
		if (!existing) return;
		this.byUid.set(uid, {
			...existing,
			entitlements: jsonCopy(entitlements),
			updatedAt: new Date().toISOString(),
		});
	}

	async getTierOverride(uid: string): Promise<PatronTier | null>
	{
		return this.tierOverrides.get(uid) ?? null;
	}

	async setTierOverride(uid: string, tier: PatronTier | null): Promise<void>
	{
		// Only for an existing user, as Postgres's foreign key and setEntitlements have it.
		if (!this.byUid.has(uid)) return;
		if (tier === null) this.tierOverrides.delete(uid);
		else this.tierOverrides.set(uid, tier);
	}

	async linkIdentity(provider: string, subject: string, uid: string): Promise<void>
	{
		const key = `${provider}\u0000${subject}`;
		const linked = this.links.get(key);
		if (linked !== undefined && linked !== uid)
		{
			throw new Error(`${provider} account ${subject} is already linked to another user`);
		}
		this.links.set(key, uid);
	}

	async getByIdentity(provider: string, subject: string): Promise<string | null>
	{
		return this.links.get(`${provider}\u0000${subject}`) ?? null;
	}

	async exportFor(uid: string): Promise<UserDataExport | null>
	{
		const profile = await this.getByUid(uid);
		const identities = this.linkKeysFor(uid).map((key) =>
		{
			const [provider = "", subject = ""] = key.split("\u0000");
			return {
				provider,
				subject,
			};
		});
		const tierOverride = this.tierOverrides.get(uid);
		return profile === null && identities.length === 0 && tierOverride === undefined ? null : {
			profile,
			identities,
			...tierOverride !== undefined && {
				tierOverride,
			},
		};
	}

	async deleteFor(uid: string): Promise<void>
	{
		this.byUid.delete(uid);
		this.tierOverrides.delete(uid);
		for (const key of this.linkKeysFor(uid)) this.links.delete(key);
	}

	/** Every link key that resolves to `uid`. A scan is fine for a test double; Postgres indexes it (S50). */
	private linkKeysFor(uid: string): string[]
	{
		return [...this.links].filter(([, linked]) => linked === uid).map(([key]) => key);
	}
}

/**
 * The deletion log (ADR-028): uid and time only, kept after a deletion so a
 * restored backup can be cleaned again. Append-only; nothing here deletes from it.
 */
export class InMemoryDeletionLog implements DeletionLog
{
	private readonly entries: DeletionLogEntry[] = [];

	async record(entry: DeletionLogEntry): Promise<void>
	{
		this.entries.push(jsonCopy(entry));
	}

	async list(): Promise<DeletionLogEntry[]>
	{
		return jsonCopy(this.entries);
	}
}

/**
 * Data downloads in memory (ADR-028; R2 in production, with the Worker runtime).
 * Honours the 14-day expiry the bucket's lifecycle rule enforces: reads skip an
 * aged-out download, and each new download sweeps the ones aged out by then.
 */
export class InMemoryExportStore implements ExportStore
{
	private downloads: { record: DataDownload;
		file: unknown }[] = [];

	async put(download: DataDownload, file: unknown): Promise<void>
	{
		const now = new Date(download.createdAt);
		this.downloads = this.downloads.filter((d) => !downloadExpired(d.record.expiresAt, now));
		this.downloads.push({
			record: jsonCopy(download),
			file: jsonCopy(file),
		});
	}

	async list(uid: string, now: Date): Promise<DataDownload[]>
	{
		return this.downloads
			.filter((d) => d.record.uid === uid && !downloadExpired(d.record.expiresAt, now))
			.map((d) => jsonCopy(d.record));
	}

	async file(uid: string, id: string, now: Date): Promise<unknown>
	{
		const found = this.downloads.find((d) => d.record.id === id && d.record.uid === uid && !downloadExpired(d.record.expiresAt, now));
		return found ? jsonCopy(found.file) : null;
	}

	async exportFor(uid: string): Promise<DataDownload[] | null>
	{
		const records = this.downloads.filter((d) => d.record.uid === uid).map((d) => jsonCopy(d.record));
		return records.length > 0 ? records : null;
	}

	async deleteFor(uid: string): Promise<void>
	{
		this.downloads = this.downloads.filter((d) => d.record.uid !== uid);
	}
}

/**
 * The dev mailer (Cloudflare Email in production, with the Worker runtime):
 * sends nothing, keeps every message in {@link sent} for tests to read. Each
 * holds an address, so it is personal data deleted with the account.
 */
export class InMemoryMailer implements Mailer
{
	readonly sent: MailMessage[] = [];

	async send(message: MailMessage): Promise<void>
	{
		this.sent.push(jsonCopy(message));
	}

	async exportFor(uid: string): Promise<MailMessage[] | null>
	{
		const mine = this.sent.filter((m) => m.uid === uid).map((m) => jsonCopy(m));
		return mine.length > 0 ? mine : null;
	}

	async deleteFor(uid: string): Promise<void>
	{
		// In place: `sent` is a readonly reference tests hold.
		for (let i = this.sent.length - 1; i >= 0; i--) if (this.sent[i]!.uid === uid) this.sent.splice(i, 1);
	}
}

/**
 * MLB's players and their outside ids (S209), the Postgres adapter's `player_ids` and `player_register_files`: each
 * register file's rows replaced at once, an unchanged row left as it was, and the same claim rule for a file's sync.
 */
export class InMemoryPlayerIdRepository implements PlayerIdRepository
{
	private readonly rows = new Map<number, PlayerIdRow & { registerFile: string }>();
	private readonly files = new Map<string, RegisterFileState>();

	async getMany(personIds: readonly number[]): Promise<PlayerIdRow[]>
	{
		const wanted = [...new Set(personIds)].filter((id) => Number.isInteger(id) && id > 0 && id <= PERSON_ID_MAX).sort((a, b) => a - b);
		return wanted.flatMap((id) =>
		{
			const row = this.rows.get(id);
			return row ? [{
				personId: row.personId,
				fangraphsId: row.fangraphsId,
				bbrefId: row.bbrefId,
			}] : [];
		});
	}

	async registerFiles(): Promise<RegisterFileState[]>
	{
		return [...this.files.values()].map((state) => ({
			...state,
		}));
	}

	async claimRegisterFile(file: string, at: string, dueBefore: string, retryBefore: string): Promise<boolean>
	{
		const state = this.files.get(file);
		if (state)
		{
			const due = state.syncedAt === null || Date.parse(state.syncedAt) < Date.parse(dueBefore);
			const resting = state.triedAt !== null && Date.parse(state.triedAt) >= Date.parse(retryBefore);
			if (!due || resting) return false;
		}
		this.files.set(file, {
			file,
			etag: state?.etag ?? null,
			syncedAt: state?.syncedAt ?? null,
			triedAt: at,
		});
		return true;
	}

	async markRegisterFileUnchanged(file: string, at: string): Promise<void>
	{
		const state = this.files.get(file);
		if (state) this.files.set(file, {
			...state,
			syncedAt: at,
		});
	}

	async replaceRegisterFile(file: string, rows: readonly PlayerIdRow[], etag: string | null, at: string): Promise<RegisterFileWrite>
	{
		const write: RegisterFileWrite = {
			inserted: 0,
			updated: 0,
			deleted: 0,
		};
		const kept = new Set<number>();
		// One row per person id, the last given, as the Postgres adapter does (the port's rule).
		const unique = new Map(rows.map((row) => [row.personId, row]));
		for (const row of unique.values())
		{
			if (row.personId <= 0 || row.personId > PERSON_ID_MAX) continue;
			kept.add(row.personId);
			const stored = this.rows.get(row.personId);
			if (stored && stored.fangraphsId === row.fangraphsId && stored.bbrefId === row.bbrefId && stored.registerFile === file) continue;
			if (stored) write.updated++;
			else write.inserted++;
			this.rows.set(row.personId, {
				personId: row.personId,
				fangraphsId: row.fangraphsId,
				bbrefId: row.bbrefId,
				registerFile: file,
			});
		}
		for (const [id, stored] of this.rows)
		{
			if (stored.registerFile !== file || kept.has(id)) continue;
			this.rows.delete(id);
			write.deleted++;
		}
		this.files.set(file, {
			file,
			etag,
			syncedAt: at,
			triedAt: at,
		});
		return write;
	}
}

/** Settings documents by uid (ADR-027), apply-if-newer on `version` like the other doubles. */
export class InMemorySettingsRepository implements SettingsRepository
{
	private readonly store = new VersionedMemoryStore<string, AccountSettings>((s) => s.version);

	async get(uid: string): Promise<AccountSettings | null>
	{
		return this.store.get(uid);
	}

	async upsert(uid: string, settings: AccountSettings): Promise<void>
	{
		this.store.put(uid, settings);
	}

	async exportFor(uid: string): Promise<AccountSettings | null>
	{
		return this.store.get(uid);
	}

	async deleteFor(uid: string): Promise<void>
	{
		this.store.delete(uid);
	}
}

/**
 * Each `PlayerGameFacts` number as its `player_game_facts` column holds it (S233 AC 4): an integer, or a double (only
 * `launchSpeedMax` may be null). The memory double refuses a row Postgres would, before writing any of it.
 */
const FACT_NUMBERS: Record<Exclude<keyof PlayerGameFacts, "role">, "integer" | "double" | "double or null"> = {
	playerId: "integer",
	teamId: "integer",
	plateAppearances: "integer",
	strikeouts: "integer",
	walks: "integer",
	battedBalls: "integer",
	launchSpeedSum: "double",
	launchSpeedMax: "double or null",
	hardHitBalls: "integer",
	barrels: "integer",
	pitches: "integer",
	swings: "integer",
	whiffs: "integer",
	zonePitches: "integer",
	outOfZonePitches: "integer",
	chases: "integer",
	trackedSwings: "integer",
	batSpeedSum: "double",
	fourSeamPitches: "integer",
	fourSeamSpeedSum: "double",
	fourSeamSpinPitches: "integer",
	fourSeamSpinSum: "double",
	curveballSpinPitches: "integer",
	curveballSpinSum: "double",
	extensionPitches: "integer",
	extensionSum: "double",
};

/** Postgres's `player_facts_*` instant CHECK: an instant as `toISOString` writes it, so text order is time order. */
const ISO_INSTANT = /^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[.][0-9]{3}Z$/;

/** Throws as the CHECK on `column` does when `value` is set and isn't such an instant. */
function assertInstant(column: string, value: string | null): void
{
	if (value !== null && !ISO_INSTANT.test(value)) throw new Error(`${column}_instant: ${JSON.stringify(value)} is not a toISOString instant`);
}

/**
 * BT's own player facts in memory (S233 AC 4), held to the Postgres adapter's contract: the due-and-claim rules read the
 * stored games, their state rows and their schedule days as the statement joins them, and every write applies all of
 * itself or nothing (each call reads first, then writes with no `await` in between, so a racing call sees it whole).
 */
export class InMemoryPlayerFactsRepository implements PlayerFactsRepository
{
	private readonly records = new Map<number, PlayerFactsGameRecord>();
	private readonly facts = new Map<number, PlayerGameFacts[]>();
	/** S230 AC 2: each game's results by pitch type, with the season its write filed them under. */
	private readonly pitchTypes = new Map<number, { season: number;
		rows: PlayerGamePitchTypeFacts[]; }>();
	private cursor: PlayerFactsSweep | null = null;

	constructor(
		private readonly games: InMemoryGameRepository,
		private readonly gameStates: InMemoryGameStateRepository,
		private readonly schedules?: InMemoryScheduleRepository,
	) {}

	/** The Postgres statement's due rule (`playerFactsDue`), on a record and the game's version. */
	private due(record: PlayerFactsGameRecord | undefined, version: number, q: PlayerFactsDueQuery): boolean
	{
		if (record?.claimedAt != null && record.claimedAt > q.leaseAfter) return false;
		const byVersion = record?.extractedVersion == null || version > record.extractedVersion || (record.extractorVersion ?? 0) < q.extractorVersion;
		const resting = record?.triedAt != null && record.triedAt > q.retryAfter;
		const unknownDue = record?.extractedVersion != null && record.gameType === null && record.triedAt != null && record.triedAt <= q.unknownRetryBefore;
		return (byVersion && !resting) || unknownDue;
	}

	async claimDueGames(q: PlayerFactsDueQuery): Promise<PlayerFactsClaim>
	{
		// The instants it would write, checked as Postgres's CHECKs do, before anything is.
		assertInstant("claimed_at", q.at);
		assertInstant("rest_until", q.restUntil);
		// The cursor as this call first saw it, as a statement's snapshot does: a racing call that moved it since wins the
		// compare-and-set below.
		const prior = this.cursor;
		const snapshots = this.games.snapshots();
		const states = new Map((await this.gameStates.getMany(snapshots.map((game) => game.gamePk))).map((row) => [row.gamePk, row]));
		const days = new Map<string, StoredScheduleDay | null>();
		for (const date of new Set(snapshots.map((game) => game.officialDate))) days.set(date, await this.schedules?.getByDate(date) ?? null);
		// No await from here on: the claim and the cursor move apply whole, as one statement does.
		const fresh = prior === null || prior.passExtractorVersion < q.extractorVersion;
		const base = fresh ? {
			sweepDate: null,
			passExtractorVersion: q.extractorVersion,
			passesFinished: 0,
			passStartedAt: q.at,
			restUntil: null,
		} : prior;
		const day = [base.sweepDate ?? q.sweepEdge, q.sweepEdge].sort()[0]!;
		const candidates = (inDates: (date: string) => boolean) => snapshots
			.filter((game) => inDates(game.officialDate) && game.officialDate >= q.seasonFloor)
			.filter((game) =>
			{
				const code = states.get(game.gamePk)?.state.status.codedGameState;
				return code !== undefined && q.finalCodes.includes(code) && this.due(this.records.get(game.gamePk), game.version, q);
			})
			.sort((a, b) => (a.officialDate === b.officialDate ? a.gamePk - b.gamePk : a.officialDate < b.officialDate ? -1 : 1))
			.slice(0, q.limit);
		const recent = candidates((date) => date >= q.recentFrom && date <= q.recentTo);
		const active = recent.length === 0 && (base.restUntil === null || base.restUntil <= q.at);
		const swept = active ? candidates((date) => date === day) : [];
		const picked = recent.length > 0 ? recent : swept;
		const games: PlayerFactsClaimedGame[] = [];
		for (const game of picked)
		{
			const record = this.records.get(game.gamePk);
			if (!this.due(record, game.version, q)) continue;
			this.records.set(game.gamePk, {
				...record ?? {
					gamePk: game.gamePk,
					season: Number(game.officialDate.slice(0, 4)),
					officialDate: game.officialDate,
					gameType: null,
					homeTeamId: null,
					awayTeamId: null,
					statusCode: null,
					extractedVersion: null,
					extractorVersion: null,
					extractedAt: null,
					triedAt: null,
				},
				claimedAt: q.at,
			});
			const dayGames = days.get(game.officialDate)?.games;
			games.push({
				gamePk: game.gamePk,
				officialDate: game.officialDate,
				version: game.version,
				statusCode: states.get(game.gamePk)!.state.status.codedGameState,
				recordedType: record?.gameType ?? null,
				// As the statement reads them from the stored day: whatever its listing holds, absent as null.
				dayGames: dayGames ? dayGames.map((listed) => ({
					gamePk: listed.gamePk,
					gameType: listed.gameType ?? null,
					homeTeamId: listed.teams?.home?.id ?? null,
					awayTeamId: listed.teams?.away?.id ?? null,
				})) : null,
			});
		}
		const move = active && swept.length < q.limit;
		let sweepMoved = false;
		// A run at an older extractor version than the stored pass's never writes the cursor (Postgres's compare-and-set).
		if ((fresh || move) && this.cursor === prior && (prior === null || prior.passExtractorVersion <= q.extractorVersion))
		{
			const movedDay = addDays(day, -1);
			const ends = move && movedDay < q.seasonFloor;
			this.cursor = {
				sweepDate: !move ? base.sweepDate : ends ? null : movedDay,
				passExtractorVersion: q.extractorVersion,
				passesFinished: ends ? base.passesFinished + 1 : base.passesFinished,
				passStartedAt: move && base.restUntil !== null ? q.at : base.passStartedAt,
				restUntil: ends ? q.restUntil : move ? null : base.restUntil,
			};
			sweepMoved = move;
		}
		return {
			from: games.length === 0 ? "none" : recent.length > 0 ? "recent" : "sweep",
			games: jsonCopy(games),
			sweepMoved,
		};
	}

	async replaceGameFacts(write: PlayerFactsWrite): Promise<boolean>
	{
		// The Postgres CHECK's rule, applied before anything is written, so a failing row writes none of it.
		if (write.facts.some((row) => row.role !== "batter" && row.role !== "pitcher")) throw new Error("player_game_facts_role: a row's role is neither batter nor pitcher");
		// Its NOT NULL and integer columns' rules too: a missing, null or fractional count is refused as Postgres refuses it.
		for (const row of write.facts)
		{
			for (const [field, kind] of Object.entries(FACT_NUMBERS) as [keyof typeof FACT_NUMBERS, (typeof FACT_NUMBERS)[keyof typeof FACT_NUMBERS]][])
			{
				const value: unknown = row[field];
				if (value === null && kind === "double or null") continue;
				if (kind === "integer" ? !Number.isInteger(value) : typeof value !== "number" || !Number.isFinite(value)) throw new Error(`player_game_facts: ${field} is ${String(value)}, which its column refuses`);
			}
		}
		// The same for the results by pitch type (S230 AC 2): a role the CHECK refuses or a count that isn't an integer.
		for (const row of write.pitchTypeFacts)
		{
			if (row.role !== "batter" && row.role !== "pitcher") throw new Error("player_game_pitch_type_facts_role: a row's role is neither batter nor pitcher");
			if (typeof row.pitchType !== "string" || !Number.isInteger(row.playerId)) throw new Error("player_game_pitch_type_facts: a key column is null");
			for (const field of PITCH_TYPE_COUNT_FIELDS)
			{
				if (!Number.isInteger(row[field])) throw new Error(`player_game_pitch_type_facts: ${field} is ${String(row[field])}, which its column refuses`);
			}
		}
		assertInstant("extracted_at", write.at);
		const stored = this.records.get(write.gamePk);
		const newer = stored?.extractedVersion == null || write.version > stored.extractedVersion || (stored.extractorVersion ?? 0) < write.extractorVersion
			|| (stored.gameType === null && write.version >= stored.extractedVersion);
		if (!newer)
		{
			this.records.set(write.gamePk, {
				...stored,
				claimedAt: null,
			});
			return false;
		}
		// The facts change when the write's rows differ from the stored ones (a row added, removed or with another value), or
		// when it files stored rows under another season or date; only then does extractedAt move (Postgres's `changed`).
		const storedFacts = this.facts.get(write.gamePk) ?? [];
		const storedTypes = this.pitchTypes.get(write.gamePk);
		const keyed = <T>(rows: readonly T[], key: (row: T) => string) => new Map(rows.map((row) => [key(row), JSON.stringify(row)]));
		const sameRows = <T>(a: readonly T[], b: readonly T[], key: (row: T) => string) =>
		{
			const left = keyed(a, key);
			const right = keyed(b, key);
			return left.size === right.size && [...left].every(([k, v]) => right.get(k) === v);
		};
		const factKey = (row: PlayerGameFacts) => `${row.playerId}:${row.role}`;
		const typeKey = (row: PlayerGamePitchTypeFacts) => `${row.playerId}:${row.role}:${row.pitchType}`;
		const holdsRows = write.facts.length > 0 || storedFacts.length > 0 || write.pitchTypeFacts.length > 0 || (storedTypes?.rows ?? []).length > 0;
		const normalized = <T extends object>(row: T) => Object.fromEntries(Object.entries(row).sort(([a], [b]) => (a < b ? -1 : a > b ? 1 : 0))) as T;
		const touches = !sameRows(storedFacts.map(normalized), write.facts.map(normalized), factKey)
			|| !sameRows((storedTypes?.rows ?? []).map(normalized), write.pitchTypeFacts.map(normalized), typeKey)
			|| (holdsRows && stored !== undefined && (stored.season !== write.season || stored.officialDate !== write.officialDate))
			|| (write.pitchTypeFacts.length > 0 && storedTypes !== undefined && storedTypes.season !== write.season);
		this.records.set(write.gamePk, {
			gamePk: write.gamePk,
			season: write.season,
			officialDate: write.officialDate,
			gameType: write.gameType,
			homeTeamId: write.homeTeamId,
			awayTeamId: write.awayTeamId,
			statusCode: write.statusCode,
			extractedVersion: write.version,
			extractorVersion: write.extractorVersion,
			extractedAt: touches ? write.at : stored?.extractedAt ?? null,
			claimedAt: null,
			triedAt: write.rest ? write.at : null,
		});
		this.facts.set(write.gamePk, jsonCopy([...write.facts]));
		this.pitchTypes.set(write.gamePk, {
			season: write.season,
			rows: jsonCopy([...write.pitchTypeFacts]),
		});
		return true;
	}

	async failGame(gamePk: number, at: string, gameType: string | null): Promise<void>
	{
		assertInstant("tried_at", at);
		const stored = this.records.get(gamePk);
		// A record holding no type takes the resolved one, forgetting an unknown type's recorded versions (Postgres's rule).
		const resolves = stored?.gameType === null && gameType !== null;
		if (stored) this.records.set(gamePk, {
			...stored,
			...resolves && {
				gameType,
				extractedVersion: null,
				extractorVersion: null,
			},
			triedAt: at,
			claimedAt: null,
		});
	}

	async finishPass(extractorVersion: number, at: string): Promise<void>
	{
		assertInstant("pass_started_at", at);
		this.cursor = {
			sweepDate: null,
			passExtractorVersion: extractorVersion,
			passesFinished: this.cursor?.passExtractorVersion === extractorVersion ? this.cursor.passesFinished + 1 : 1,
			passStartedAt: at,
			restUntil: null,
		};
	}

	async gateReading(season: number, leaseAfter: string): Promise<PlayerFactsGateReading>
	{
		const ofSeason = [...this.records.values()].filter((record) => record.season === season);
		const extracted = ofSeason.map((record) => record.extractedAt).filter((at) => at !== null).sort();
		return {
			newestExtractedAt: extracted.at(-1) ?? null,
			claimed: ofSeason.some((record) => record.claimedAt !== null && record.claimedAt > leaseAfter),
			passesFinished: this.cursor?.passesFinished ?? 0,
			passExtractorVersion: this.cursor?.passExtractorVersion ?? null,
		};
	}

	async gameRecord(gamePk: number): Promise<PlayerFactsGameRecord | null>
	{
		const record = this.records.get(gamePk);
		return record ? jsonCopy(record) : null;
	}

	async factsOf(gamePk: number): Promise<PlayerGameFacts[]>
	{
		return jsonCopy(this.facts.get(gamePk) ?? []);
	}

	async pitchTypeFactsOf(gamePk: number): Promise<PlayerGamePitchTypeFacts[]>
	{
		return jsonCopy(this.pitchTypes.get(gamePk)?.rows ?? []);
	}

	async sweep(): Promise<PlayerFactsSweep | null>
	{
		return this.cursor ? jsonCopy(this.cursor) : null;
	}

	/**
	 * What `InMemoryPitchTypeResultsRepository` reads, as the Postgres statements read the facts tables (S230): every
	 * record, every game's facts rows and results by pitch type with their season, and the sweep. Live references, read
	 * synchronously by a caller that never writes them.
	 */
	factsTables(): {
		records: ReadonlyMap<number, PlayerFactsGameRecord>;
		facts: ReadonlyMap<number, readonly PlayerGameFacts[]>;
		pitchTypes: ReadonlyMap<number, { season: number;
			rows: readonly PlayerGamePitchTypeFacts[]; }>;
		cursor: PlayerFactsSweep | null;
	}
	{
		return {
			records: this.records,
			facts: this.facts,
			pitchTypes: this.pitchTypes,
			cursor: this.cursor,
		};
	}

	/**
	 * Deletes at most `limit` results-by-pitch-type rows of seasons before `season` (the daily pass's retention batch,
	 * S230 AC 4); how many rows.
	 */
	retirePitchTypeFacts(season: number, limit: number): number
	{
		let removed = 0;
		for (const [gamePk, stored] of this.pitchTypes)
		{
			if (stored.season >= season || removed >= limit) continue;
			const taken = Math.min(limit - removed, stored.rows.length);
			removed += taken;
			if (taken === stored.rows.length) this.pitchTypes.delete(gamePk);
			else this.pitchTypes.set(gamePk, {
				season: stored.season,
				rows: stored.rows.slice(taken),
			});
		}
		return removed;
	}
}

/** A listed game that should have a per-game row (S230 AC 3), as `PITCH_TYPE_TOTALS_GAMES` answers it. */
type PitchTypeListedGame = {
	gamePk: number;
	officialDate: string;
	homeTeamId: number | null;
	awayTeamId: number | null;
};

/** Code-point order, as the Postgres adapter sorts entries (`COLLATE "C"`), so both adapters list them alike. */
function codePointOrder(a: string, b: string): number
{
	return a < b ? -1 : a > b ? 1 : 0;
}

/**
 * BT's results by pitch type in memory (S230 AC 3–6), held to the Postgres adapter's contract: it reads the facts the
 * player-facts double holds (`factsTables`), the stored days and the state rows as the statements join them, and each
 * write applies all of itself or nothing (it reads first, then writes with no `await` in between, as one statement
 * does). A game's totals are summed directly over the player's games dated before it, leaving the game itself out,
 * which is what the Postgres statement's running sums give.
 */
export class InMemoryPitchTypeResultsRepository implements PitchTypeResultsRepository
{
	private readonly states = new Map<string, PitchTypeAggregationState>();
	private readonly totals = new Map<number, PitchTypeGameTotals>();
	private readonly results = new Map<string, PitchTypeEntry & { season: number;
		playerId: number; }>();

	constructor(
		private readonly playerFacts: InMemoryPlayerFactsRepository,
		private readonly gameStates: InMemoryGameStateRepository,
		private readonly schedules: InMemoryScheduleRepository,
	) {}

	/** `PITCH_TYPE_TOTALS_GAMES`: the kept games of `season` listed from `from` through `to`, each on its state row's date. */
	private async listed(season: number, from: string, to: string): Promise<PitchTypeListedGame[]>
	{
		const games: PitchTypeListedGame[] = [];
		for (let date = from; date <= to; date = addDays(date, 1))
		{
			if (Number(date.slice(0, 4)) !== season) continue;
			const day = await this.schedules.getByDate(date);
			const listings = (day?.games ?? []) as unknown as { gamePk: unknown;
				gameType?: unknown;
				teams?: { home?: { id?: unknown };
					away?: { id?: unknown }; }; }[];
			for (const listing of listings)
			{
				// An id is an integer inside Postgres's `integer` range, else none (`jsonInteger`'s rule).
				const id = (value: unknown) => (typeof value === "number" && Number.isInteger(value) && value >= PG_INTEGER_MIN && value <= PG_INTEGER_MAX ? value : null);
				const gamePk = id(listing.gamePk);
				if (gamePk === null) continue;
				const state = await this.gameStates.getByPk(gamePk);
				if (state?.officialDate !== date || factsGameType(gamePk, listings) !== "R") continue;
				games.push({
					gamePk,
					officialDate: date,
					homeTeamId: id(listing.teams?.home?.id),
					awayTeamId: id(listing.teams?.away?.id),
				});
			}
		}
		return games;
	}

	/** The newest season holding pitch-type facts, as `max(season)` reads it. */
	private newestFactsSeason(): number | null
	{
		const seasons = [...this.playerFacts.factsTables().pitchTypes.values()].filter((stored) => stored.rows.length > 0).map((stored) => stored.season);
		return seasons.length === 0 ? null : Math.max(...seasons);
	}

	/** The season's newest `extractedAt`. */
	private newestExtractedAt(season: number): string | null
	{
		const extracted = [...this.playerFacts.factsTables().records.values()].filter((record) => record.season === season && record.extractedAt !== null)
			.map((record) => record.extractedAt!).sort();
		return extracted.at(-1) ?? null;
	}

	async check(q: PitchTypeCheckQuery): Promise<PitchTypeCheckReading>
	{
		const listed = await this.listed(q.year, q.today, q.today);
		const tables = this.playerFacts.factsTables();
		const current = this.states.get(`${q.year}:current`);
		const dated = [...this.totals.values()].filter((row) => row.season === q.year && row.officialDate === q.today).map((row) => row.gamePk);
		const listedPks = listed.map((game) => game.gamePk);
		// Yesterday's kept games, each one's record by key (`PITCH_TYPE_TOTALS_GAMES` for yesterday, as Postgres reads it).
		const yesterday = await this.listed(q.year, addDays(q.today, -1), addDays(q.today, -1));
		const lateExtraction = current?.todayWatermark != null && yesterday.some((game) =>
		{
			const record = tables.records.get(game.gamePk);
			return record?.extractedAt != null && record.extractedAt > current.todayWatermark!;
		});
		return jsonCopy({
			newestFactsSeason: this.newestFactsSeason(),
			states: [...this.states.values()].filter((state) => state.season >= q.year - 1 && state.season <= q.year),
			passesFinished: tables.cursor?.passesFinished ?? 0,
			passExtractorVersion: tables.cursor?.passExtractorVersion ?? null,
			newestExtractedAt: {
				[q.year]: this.newestExtractedAt(q.year),
				[q.year - 1]: this.newestExtractedAt(q.year - 1),
			},
			todayDue: current !== undefined && (listedPks.some((gamePk) => !dated.includes(gamePk)) || dated.some((gamePk) => !listedPks.includes(gamePk))
				|| (listed.length > 0 && lateExtraction)),
		});
	}

	/** Each member of each listed game with his totals before it (S230 AC 3), as `PitchTypePlayerTotals` by game. */
	private computeTotals(season: number, listed: readonly PitchTypeListedGame[]): Map<number, PitchTypePlayerTotals[]>
	{
		const tables = this.playerFacts.factsTables();
		const dated: (PlayerGamePitchTypeFacts & { gamePk: number;
			date: string; })[] = [];
		for (const [gamePk, stored] of tables.pitchTypes)
		{
			if (stored.season !== season) continue;
			const date = tables.records.get(gamePk)?.officialDate;
			if (date === undefined) continue;
			for (const row of stored.rows) dated.push({
				...row,
				gamePk,
				date,
			});
		}
		// Each player's teams through the season (S233's facts), for the games not yet extracted: his latest game dated on or
		// before a game's date says which team he is with then.
		const played: { playerId: number;
			date: string;
			gamePk: number;
			teamId: number; }[] = [];
		for (const [gamePk, rows] of tables.facts)
		{
			const record = tables.records.get(gamePk);
			if (record?.season !== season) continue;
			for (const row of rows) played.push({
				playerId: row.playerId,
				date: record.officialDate,
				gamePk,
				teamId: row.teamId,
			});
		}
		const latestOn = (date: string) =>
		{
			const latest = new Map<number, { date: string;
				gamePk: number;
				teamId: number; }>();
			for (const seen of played)
			{
				if (seen.date > date) continue;
				const before = latest.get(seen.playerId);
				if (!before || seen.date > before.date || (seen.date === before.date && seen.gamePk > before.gamePk)) latest.set(seen.playerId, seen);
			}
			return latest;
		};
		const result = new Map<number, PitchTypePlayerTotals[]>();
		for (const game of listed)
		{
			const own = dated.filter((row) => row.gamePk === game.gamePk);
			const members = own.length > 0
				? [...new Set(own.map((row) => row.playerId))]
				: [...latestOn(game.officialDate)].filter(([, seen]) => seen.teamId === game.homeTeamId || seen.teamId === game.awayTeamId).map(([playerId]) => playerId);
			result.set(game.gamePk, members.sort((a, b) => a - b).map((playerId) =>
			{
				const entries = new Map<string, PitchTypeEntry>();
				for (const row of dated)
				{
					if (row.playerId !== playerId || row.date >= game.officialDate || row.gamePk === game.gamePk) continue;
					const key = `${row.role}:${row.pitchType}`;
					const entry = entries.get(key) ?? {
						role: row.role,
						pitchType: row.pitchType,
						...emptyPitchTypeCounts(),
					};
					for (const field of PITCH_TYPE_COUNT_FIELDS) entry[field] += row[field];
					entries.set(key, entry);
				}
				return {
					playerId,
					entries: [...entries.values()].filter((entry) => entry.pitches > 0 || entry.plateAppearances > 0)
						.sort((a, b) => codePointOrder(a.role, b.role) || codePointOrder(a.pitchType, b.pitchType)),
				};
			}));
		}
		return result;
	}

	async write(w: PitchTypeWrite): Promise<PitchTypeWriteResult>
	{
		if (w.kind === "today" && w.read === null) throw new Error("the today step runs only after the season's first daily pass");
		for (const [column, value] of [["watermark", w.watermark], ["ran_at", w.at], ["computed_at", w.at]] as const) assertInstant(column, value);
		const tables = this.playerFacts.factsTables();
		const nothing: PitchTypeWriteResult = {
			written: false,
			from: null,
			to: null,
			complete: false,
			rows: 0,
			changed: 0,
			moved: 0,
			otherSeasons: 0,
			earlierRows: 0,
			earlierRemoved: 0,
			retired: 0,
		};
		const daily = w.kind === "daily";
		const seasonStart = `${w.season}-01-01`;
		// The span's end: today, or the season's last day for a season that is over; a run reaching it completes the pass.
		const bound = [w.today, `${w.season}-12-31`].sort()[0]!;
		const least = (...dates: string[]) => dates.sort()[0]!;
		const extracted = [...tables.records.values()].filter((record) => record.season === w.season && record.extractedAt !== null);
		const changed = (w.read === null ? extracted : extracted.filter((record) => record.extractedAt! > w.read!.watermark)).map((record) => record.officialDate);
		const from = !daily ? w.today : [least(w.read?.resumeDate ?? bound, least(...changed, bound), bound), seasonStart].sort()[1]!;
		const to = !daily ? w.today : least(addDays(from, PITCH_TYPE_PASS_MAX_DATES - 1), bound);
		const complete = to === bound;
		const listed = await this.listed(w.season, from, to);
		// No await from here on: the guard, the rows and the state apply whole, as one statement does.
		const claimed = [...tables.records.values()].some((record) => record.season === w.season && record.claimedAt !== null && record.claimedAt > w.leaseAfter);
		const key = `${w.season}:current`;
		const stored = this.states.get(key);
		const matches = w.read === null ? stored === undefined
			: stored !== undefined && stored.watermark === w.read.watermark && stored.ranAt === w.read.ranAt && stored.todayWatermark === w.read.todayWatermark
				&& stored.todayDate === w.read.todayDate && stored.resumeDate === w.read.resumeDate && stored.writtenAt === w.read.writtenAt;
		if (claimed || !matches) return nothing;
		// The state row as the statement's guard sets it: every write sets writtenAt; a daily run moves the watermark and the
		// resume date, sets ranAt only when it completes (or first runs), and the today watermark and date only when it completes.
		this.states.set(key, !daily ? {
			...stored!,
			todayWatermark: w.watermark,
			todayDate: w.today,
			writtenAt: w.at,
		} : {
			season: w.season,
			kind: "current",
			watermark: w.watermark,
			ranAt: complete || stored === undefined ? w.at : stored.ranAt,
			todayWatermark: complete ? w.watermark : stored?.todayWatermark ?? null,
			todayDate: complete ? w.today : stored?.todayDate ?? null,
			resumeDate: complete ? null : addDays(to, 1),
			writtenAt: w.at,
		});
		const computed = this.computeTotals(w.season, listed);
		let rows = 0;
		let changedRows = 0;
		for (const game of listed)
		{
			const existing = this.totals.get(game.gamePk);
			if (existing && w.watermark < existing.watermark) continue;
			const players = computed.get(game.gamePk) ?? [];
			// The watermark always moves; the date, totals and computedAt only when the date or totals differ.
			const differs = !existing || existing.officialDate !== game.officialDate || JSON.stringify(existing.players) !== JSON.stringify(players);
			this.totals.set(game.gamePk, jsonCopy({
				gamePk: game.gamePk,
				season: w.season,
				officialDate: differs ? game.officialDate : existing.officialDate,
				watermark: w.watermark,
				computedAt: differs ? w.at : existing.computedAt,
				players: differs ? players : existing.players,
			}));
			rows++;
			if (differs) changedRows++;
		}
		const result = {
			...nothing,
			written: true,
			from,
			to,
			complete,
			rows,
			changed: changedRows,
		};
		for (const row of [...this.totals.values()])
		{
			if (row.season === w.season && row.officialDate >= from && row.officialDate <= to && !listed.some((game) => game.gamePk === row.gamePk))
			{
				this.totals.delete(row.gamePk);
				result.moved++;
			}
			else if (daily && row.season !== w.season)
			{
				this.totals.delete(row.gamePk);
				result.otherSeasons++;
			}
		}
		if (!daily) return result;
		const earlier = w.earlier;
		if (earlier !== null)
		{
			const earlierKey = `${earlier.season}:earlier`;
			const earlierStored = this.states.get(earlierKey);
			const earlierMatches = earlier.read === null ? earlierStored === undefined
				: earlierStored !== undefined && earlierStored.watermark === earlier.read.watermark && earlierStored.ranAt === earlier.read.ranAt
					&& earlierStored.writtenAt === earlier.read.writtenAt;
			if (earlierMatches)
			{
				this.states.set(earlierKey, {
					season: earlier.season,
					kind: "earlier",
					watermark: earlier.watermark,
					ranAt: w.at,
					todayWatermark: null,
					todayDate: null,
					resumeDate: null,
					writtenAt: w.at,
				});
				const summed = new Map<string, PitchTypeEntry & { season: number;
					playerId: number; }>();
				for (const stored of tables.pitchTypes.values())
				{
					if (stored.season !== earlier.season) continue;
					for (const row of stored.rows)
					{
						const resultKey = `${earlier.season}:${row.playerId}:${row.role}:${row.pitchType}`;
						const entry = summed.get(resultKey) ?? {
							season: earlier.season,
							playerId: row.playerId,
							role: row.role,
							pitchType: row.pitchType,
							...emptyPitchTypeCounts(),
						};
						for (const field of PITCH_TYPE_COUNT_FIELDS) entry[field] += row[field];
						summed.set(resultKey, entry);
					}
				}
				for (const [resultKey, entry] of this.results)
				{
					if (entry.season === earlier.season && !summed.has(resultKey))
					{
						this.results.delete(resultKey);
						result.earlierRemoved++;
					}
				}
				for (const [resultKey, entry] of summed) this.results.set(resultKey, entry);
				result.earlierRows = summed.size;
			}
		}
		const floor = w.year - 1;
		result.retired += this.playerFacts.retirePitchTypeFacts(floor, PITCH_TYPE_RETENTION_MAX_ROWS);
		for (const [resultKey, entry] of this.results)
		{
			if (entry.season < floor)
			{
				this.results.delete(resultKey);
				result.retired++;
			}
		}
		for (const [stateKey, state] of this.states)
		{
			if (state.season < floor)
			{
				this.states.delete(stateKey);
				result.retired++;
			}
		}
		return result;
	}

	async gameReading(gamePk: number): Promise<PitchTypeGameReading>
	{
		const tables = this.playerFacts.factsTables();
		const state = await this.gameStates.getByPk(gamePk);
		const record = tables.records.get(gamePk);
		const date = state?.officialDate ?? record?.officialDate;
		const day = record?.gameType == null && date !== undefined ? await this.schedules.getByDate(date) : null;
		return jsonCopy({
			stateDate: state?.officialDate ?? null,
			record: record ? {
				season: record.season,
				officialDate: record.officialDate,
				gameType: record.gameType,
				extracted: (tables.pitchTypes.get(gamePk)?.rows.length ?? 0) > 0,
				extractedAt: record.extractedAt,
			} : null,
			earlierTotals: record !== undefined && this.states.has(`${record.season}:earlier`),
			listedType: record?.gameType ?? factsGameType(gamePk, day?.games ?? null),
			totals: this.totals.get(gamePk) ?? null,
			newestFactsSeason: this.newestFactsSeason(),
		});
	}

	async seasonTotals(season: number, gamePk: number): Promise<PitchTypePlayerTotals[]>
	{
		const players = [...new Set((this.playerFacts.factsTables().pitchTypes.get(gamePk)?.rows ?? []).map((row) => row.playerId))].sort((a, b) => a - b);
		return jsonCopy(players.map((playerId) => ({
			playerId,
			entries: [...this.results.values()].filter((entry) => entry.season === season && entry.playerId === playerId)
				.sort((a, b) => codePointOrder(a.role, b.role) || codePointOrder(a.pitchType, b.pitchType))
				.map(({
					season: _season, playerId: _playerId, ...entry
				}) => entry),
		})));
	}

	async state(season: number, kind: PitchTypeAggregationKind): Promise<PitchTypeAggregationState | null>
	{
		const state = this.states.get(`${season}:${kind}`);
		return state ? jsonCopy(state) : null;
	}

	async gameTotals(gamePk: number): Promise<PitchTypeGameTotals | null>
	{
		const row = this.totals.get(gamePk);
		return row ? jsonCopy(row) : null;
	}
}

/**
 * BT's own percentile rankings in memory (S237), held to the Postgres adapter's contract for everything but the ranking
 * itself: the double never ranks, since a percentile is computed only by the ranking statement (no TypeScript copy of the
 * formula, S237 AC 2). A test stages the rows a season's ranking writes (`stageRanking`), and `rank` applies them as the
 * statement applies its own: only when the state row's compare-and-set (or a season's first insert) wins, the season's
 * rows and its state row replaced together, or neither (no `await` between its read and its writes). Its check reads
 * the facts double's newest season with facts.
 */
export class InMemoryPlayerPercentileRepository implements PlayerPercentileRepository
{
	private readonly rows = new Map<number, PlayerPercentileRow[]>();
	private readonly states = new Map<number, PlayerPercentileState>();
	private readonly staged = new Map<number, Omit<PlayerPercentileRow, "season">[]>();

	constructor(private readonly playerFacts?: InMemoryPlayerFactsRepository) {}

	/** The rows the next rankings of `season` write (a test's stand-in for the ranking statement's result). */
	stageRanking(season: number, rows: readonly Omit<PlayerPercentileRow, "season">[]): void
	{
		this.staged.set(season, jsonCopy([...rows]));
	}

	async check(year: number): Promise<PlayerPercentileCheckReading>
	{
		const tables = this.playerFacts?.factsTables();
		const seasons = tables === undefined ? [] : [...tables.facts].filter(([, rows]) => rows.length > 0)
			.map(([gamePk]) => tables.records.get(gamePk)?.season).filter((season) => season !== undefined);
		return {
			newestFactsSeason: seasons.length === 0 ? null : Math.max(...seasons),
			states: [year - 1, year].map((season) => this.states.get(season)).filter((state) => state !== undefined).map((state) => ({
				...state,
			})),
		};
	}

	async rank(write: PlayerPercentileRankWrite): Promise<PlayerPercentileRankResult>
	{
		for (const instant of [write.watermark, write.at]) assertInstant("player_percentile_rankings", instant);
		const stored = this.states.get(write.season);
		const wins = write.read === null ? stored === undefined : stored !== undefined && stored.watermark === write.read.watermark && stored.rankedAt === write.read.rankedAt;
		if (!wins) return {
			written: false,
			rows: 0,
			removed: 0,
		};
		const next = (this.staged.get(write.season) ?? []).map((row) => ({
			...row,
			season: write.season,
		}));
		const before = this.rows.get(write.season) ?? [];
		const key = (row: Pick<PlayerPercentileRow, "personId" | "metric">) => `${row.personId}:${row.metric}`;
		const old = new Map(before.map((row) => [key(row), row]));
		const kept = new Set(next.map(key));
		this.states.set(write.season, {
			season: write.season,
			watermark: write.watermark,
			rankedAt: write.at,
		});
		this.rows.set(write.season, next);
		return {
			written: true,
			rows: next.filter((row) => old.get(key(row))?.value !== row.value || old.get(key(row))?.percentile !== row.percentile).length,
			removed: before.filter((row) => !kept.has(key(row))).length,
		};
	}

	async newestSeason(): Promise<number | null>
	{
		const seasons = [...this.rows].filter(([, rows]) => rows.length > 0).map(([season]) => season);
		return seasons.length === 0 ? null : Math.max(...seasons);
	}

	async percentilesOf(season: number, personIds: readonly number[]): Promise<PlayerPercentileRow[]>
	{
		const wanted = new Set(personIds.filter((id) => Number.isInteger(id) && id > 0 && id <= PERSON_ID_MAX));
		return jsonCopy((this.rows.get(season) ?? []).filter((row) => wanted.has(row.personId))
			.sort((a, b) => a.personId - b.personId || (a.metric < b.metric ? -1 : a.metric > b.metric ? 1 : 0)));
	}

	async state(season: number): Promise<PlayerPercentileState | null>
	{
		const found = this.states.get(season);
		return found ? {
			...found,
		} : null;
	}
}

/**
 * The Patreon members snapshot in memory (S298 AC 4), under the Postgres adapter's rules (`patreon_members` and
 * `patreon_snapshot`): rows keyed by Patreon user id, each keeping its first read time, read back as copies, and one
 * progress record. The double the job's tests and local composition use; the shared contract
 * (`describePatreonSnapshotContract`) holds it to the same answers as Postgres.
 */
export class InMemoryPatreonSnapshotRepository implements PatreonSnapshotRepository
{
	private readonly rows = new Map<string, PatreonSnapshotRow>();
	private state: PatreonSnapshotProgress = {
		cursor: null,
		completedAt: null,
		memberCount: null,
		notBefore: null,
		refusedStatus: null,
		refusedFingerprint: null,
	};

	async upsertMembers(members: readonly PatreonSnapshotMember[], readAt: string): Promise<void>
	{
		for (const member of members)
		{
			this.rows.set(member.patreonUserId, jsonCopy({
				...member,
				readAt: this.rows.get(member.patreonUserId)?.readAt ?? readAt,
			}));
		}
	}

	async find(patreonUserId: string): Promise<PatreonSnapshotRow | null>
	{
		const row = this.rows.get(patreonUserId);
		return row ? jsonCopy(row) : null;
	}

	async take(patreonUserId: string): Promise<PatreonSnapshotRow | null>
	{
		const row = await this.find(patreonUserId);
		this.rows.delete(patreonUserId);
		return row;
	}

	async deleteReadBefore(line: string): Promise<number>
	{
		let deleted = 0;
		for (const [id, row] of this.rows)
		{
			if (row.readAt < line)
			{
				this.rows.delete(id);
				deleted++;
			}
		}
		return deleted;
	}

	async progress(): Promise<PatreonSnapshotProgress>
	{
		return {
			...this.state,
		};
	}

	async advance(cursor: string): Promise<void>
	{
		this.state = {
			...this.state,
			cursor,
			notBefore: null,
			refusedStatus: null,
			refusedFingerprint: null,
		};
	}

	async complete(at: string): Promise<number>
	{
		this.state = {
			...this.state,
			completedAt: at,
			memberCount: this.rows.size,
			notBefore: null,
			refusedStatus: null,
			refusedFingerprint: null,
		};
		return this.rows.size;
	}

	async waitUntil(notBefore: string): Promise<void>
	{
		this.state = {
			...this.state,
			notBefore,
		};
	}

	async refuse(status: number, fingerprint: string): Promise<boolean>
	{
		if (this.state.refusedFingerprint === fingerprint) return false;
		this.state = {
			...this.state,
			refusedStatus: status,
			refusedFingerprint: fingerprint,
		};
		return true;
	}
}
